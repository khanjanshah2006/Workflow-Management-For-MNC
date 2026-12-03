"""White-box basis-path and defect-regression tests (Group 2 Testing).

Covers:
  1. ``app.features.auth.service._record_failed_attempt`` (all 4 independent basis paths + expired lockout)
  2. ``app.features.leave.service.LeaveService.validate_leave_application`` (all 10 independent basis paths)
  3. ``app.features.tasks.service.TaskReviewService.review_task`` (basis paths + WB-DEF-01, WB-DEF-02, WB-DEF-03)
  4. Regressions for WB-DEF-04 (CSV MIME resolution), WB-DEF-05 (CLIENT task read guard),
     WB-DEF-06 (submission/resubmission notification links), WB-DEF-07 (SYSTEM_ADMIN leave review parity).
"""

import uuid
from datetime import date, datetime, timedelta, timezone

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401
from app.core.config import settings
from app.core.deps import get_current_user
from app.core.files import save_file
from app.core.notification_types import LEAVE_APPROVED, SECURITY_ALERT
from app.db.base import Base
from app.db.session import get_db
from app.features.auth.service import _record_failed_attempt
from app.features.leave.review_service import LeaveReviewService
from app.features.leave.schemas import LeaveRequestCreate
from app.features.leave.service import LeaveService
from app.features.tasks.schemas import ReviewDecision, TaskResubmitSchema, TaskReviewDecisionSchema
from app.features.tasks.service import TaskReviewService, TaskService, TaskSubmissionService
from app.main import app
from app.models.client import Client
from app.models.elevated_access_grant import ElevatedAccessGrant
from app.models.employee import Employee
from app.models.enums import (
    CommonStatus,
    LeaveStatus,
    MilestoneStatus,
    PriorityLevel,
    ProjectStatus,
    TaskStatus,
    TeamStatus,
    UserType,
)
from app.models.leave import LeaveRequest, LeaveType
from app.models.milestone import ProjectMilestone
from app.models.notification import Notification
from app.models.project import Project
from app.models.project_manager import ProjectManager
from app.models.task import Task
from app.models.team import Team, TeamMember
from app.models.user_account import UserAccount


@pytest.fixture
def wb_env():
    """Isolated in-memory SQLite session and FastAPI TestClient per test."""
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    db = sessionmaker(autocommit=False, autoflush=False, bind=engine)()
    app.dependency_overrides[get_db] = lambda: db
    try:
        yield {"db": db, "client": TestClient(app)}
    finally:
        app.dependency_overrides.clear()
        db.close()
        Base.metadata.drop_all(bind=engine)


def _uid() -> str:
    return uuid.uuid4().hex[:8]


def _make_user(
    db,
    user_type: UserType,
    *,
    is_active: bool = True,
    failed_login_count: int = 0,
    locked_until: datetime | None = None,
) -> UserAccount:
    u = UserAccount(
        email=f"{user_type.value.lower()}-{_uid()}@worksync.test",
        password_hash="hashed",
        user_type=user_type,
        is_active=is_active,
        failed_login_count=failed_login_count,
        locked_until=locked_until,
    )
    db.add(u)
    db.flush()
    return u


def _make_emp(db, user: UserAccount, name: str = "Test Employee") -> Employee:
    emp = Employee(
        account_id=user.account_id,
        emp_code=f"EMP-{_uid()}",
        full_name=name,
        email=user.email,
        designation="Engineer",
        date_of_joining=date(2025, 1, 10),
        status=CommonStatus.ACTIVE,
    )
    db.add(emp)
    db.flush()
    return emp


def _make_pm(db, user: UserAccount, name: str = "Test PM") -> ProjectManager:
    pm = ProjectManager(
        account_id=user.account_id,
        emp_code=f"PM-{_uid()}",
        full_name=name,
        email=user.email,
        date_of_joining=date(2024, 5, 1),
        status=CommonStatus.ACTIVE,
    )
    db.add(pm)
    db.flush()
    return pm


def _make_client_profile(db, user: UserAccount) -> Client:
    c = Client(
        account_id=user.account_id,
        company_name=f"Client Co {_uid()}",
        contact_person="Client Contact",
        email=user.email,
        status=CommonStatus.ACTIVE,
    )
    db.add(c)
    db.flush()
    return c


def _make_project(db, client: Client, pm: ProjectManager) -> Project:
    proj = Project(
        client_id=client.client_id,
        pm_id=pm.pm_id,
        project_code=f"PRJ-{_uid()}",
        name="WhiteBox Core Project",
        start_date=date(2026, 1, 1),
        status=ProjectStatus.ACTIVE,
    )
    db.add(proj)
    db.flush()
    return proj


def _make_team(
    db,
    *,
    project_id: int | None,
    lead_emp_id: int | None,
    status: TeamStatus = TeamStatus.ACTIVE,
    name: str | None = None,
) -> Team:
    team = Team(
        project_id=project_id,
        lead_emp_id=lead_emp_id,
        name=name or f"Team-{_uid()}",
        status=status,
    )
    db.add(team)
    db.flush()
    return team


def _make_task_world(db):
    """Build baseline PM, Client, Project, Team, Team Lead, Assignee, Milestone, and IN_REVIEW Task."""
    pm_user = _make_user(db, UserType.PM)
    pm = _make_pm(db, pm_user, "Primary PM")

    client_user = _make_user(db, UserType.CLIENT)
    client_row = _make_client_profile(db, client_user)

    proj = _make_project(db, client_row, pm)

    lead_user = _make_user(db, UserType.TEAM_LEAD)
    lead_emp = _make_emp(db, lead_user, "Lead One")

    emp_user = _make_user(db, UserType.EMPLOYEE)
    emp = _make_emp(db, emp_user, "Assignee One")

    team = _make_team(db, project_id=proj.project_id, lead_emp_id=lead_emp.emp_id)
    db.add(TeamMember(team_id=team.team_id, emp_id=emp.emp_id))

    milestone = ProjectMilestone(
        project_id=proj.project_id,
        title="Release Milestone",
        target_date=date(2026, 12, 20),
        status=MilestoneStatus.PENDING,
    )
    db.add(milestone)
    db.flush()

    task = Task(
        project_id=proj.project_id,
        team_id=team.team_id,
        milestone_id=milestone.id,
        assigned_to=emp.emp_id,
        created_by=lead_emp.emp_id,
        title="Implement security patch",
        priority=PriorityLevel.HIGH,
        status=TaskStatus.IN_REVIEW,
        progress_pct=90,
    )
    db.add(task)
    db.commit()

    return {
        "pm_user": pm_user,
        "pm": pm,
        "client_user": client_user,
        "client_row": client_row,
        "proj": proj,
        "lead_user": lead_user,
        "lead_emp": lead_emp,
        "emp_user": emp_user,
        "emp": emp,
        "team": team,
        "milestone": milestone,
        "task": task,
    }


# ---------------------------------------------------------------------------
# 1. Target Function 1: _record_failed_attempt (V(G) = 4 -> Paths P1..P4 + edge)
# ---------------------------------------------------------------------------


def test_record_failed_attempt_p1_below_threshold(wb_env):
    """P1: failed_count < failed_login_threshold returns {} and does not lock."""
    db = wb_env["db"]
    user = _make_user(db, UserType.EMPLOYEE, failed_login_count=0)
    db.commit()
    now = datetime(2026, 6, 15, 12, 0, tzinfo=timezone.utc)

    for attempt in range(1, settings.failed_login_threshold):
        res = _record_failed_attempt(db, user, now)
        assert res == {}
        assert user.failed_login_count == attempt
        assert user.locked_until is None


def test_record_failed_attempt_p2_already_locked(wb_env):
    """P2 (Group Guide missing test): at threshold when already locked -> returns {} without re-alerting."""
    db = wb_env["db"]
    _make_user(db, UserType.ADMIN, is_active=True)
    now = datetime(2026, 6, 15, 12, 0, tzinfo=timezone.utc)
    existing_lock = now + timedelta(minutes=10)
    user = _make_user(
        db,
        UserType.EMPLOYEE,
        failed_login_count=settings.failed_login_threshold - 1,
        locked_until=existing_lock,
    )
    db.commit()

    res = _record_failed_attempt(db, user, now)
    assert res == {}
    assert user.failed_login_count == settings.failed_login_threshold
    assert user.locked_until.replace(tzinfo=timezone.utc) == existing_lock
    assert db.query(Notification).filter(Notification.type == SECURITY_ALERT).count() == 0


def test_record_failed_attempt_p3_no_active_admins(wb_env):
    """P3 (Group Guide missing test): locks account cleanly when zero active admins exist."""
    db = wb_env["db"]
    # Add an INACTIVE admin to prove the loop filter skips non-active platform admins.
    _make_user(db, UserType.ADMIN, is_active=False)
    user = _make_user(
        db,
        UserType.EMPLOYEE,
        failed_login_count=settings.failed_login_threshold - 1,
        locked_until=None,
    )
    db.commit()
    now = datetime(2026, 6, 15, 12, 0, tzinfo=timezone.utc)

    res = _record_failed_attempt(db, user, now)
    expected_until = now + timedelta(minutes=settings.lockout_minutes)
    assert res == {
        "account_locked": True,
        "locked_until": expected_until.isoformat(),
    }
    assert user.locked_until == expected_until
    assert db.query(Notification).count() == 0


def test_record_failed_attempt_p4_locks_and_notifies_active_admins(wb_env):
    """P4: at threshold when unlocked and active admins exist -> locks and notifies all active admins."""
    db = wb_env["db"]
    admin1 = _make_user(db, UserType.ADMIN, is_active=True)
    admin2 = _make_user(db, UserType.SYSTEM_ADMIN, is_active=True)
    _make_user(db, UserType.ADMIN, is_active=False)  # inactive admin must NOT be alerted
    user = _make_user(
        db,
        UserType.EMPLOYEE,
        failed_login_count=settings.failed_login_threshold - 1,
        locked_until=None,
    )
    db.commit()
    now = datetime(2026, 6, 15, 12, 0, tzinfo=timezone.utc)

    res = _record_failed_attempt(db, user, now)
    assert res["account_locked"] is True
    alerts = db.query(Notification).filter(Notification.type == SECURITY_ALERT).all()
    assert len(alerts) == 2
    alerted_ids = {n.account_id for n in alerts}
    assert alerted_ids == {admin1.account_id, admin2.account_id}
    assert user.email in alerts[0].message


def test_record_failed_attempt_expired_lock_relocks(wb_env):
    """Edge: expired locked_until (<= now) is treated as unlocked and triggers a fresh lock."""
    db = wb_env["db"]
    _make_user(db, UserType.ADMIN, is_active=True)
    now = datetime(2026, 6, 15, 12, 0, tzinfo=timezone.utc)
    user = _make_user(
        db,
        UserType.EMPLOYEE,
        failed_login_count=settings.failed_login_threshold,
        locked_until=now - timedelta(minutes=1),
    )
    db.commit()

    res = _record_failed_attempt(db, user, now)
    expected_until = now + timedelta(minutes=settings.lockout_minutes)
    assert res == {"account_locked": True, "locked_until": expected_until.isoformat()}
    assert db.query(Notification).filter(Notification.type == SECURITY_ALERT).count() == 1


# ---------------------------------------------------------------------------
# 2. Target Function 2: LeaveService.validate_leave_application (V(G) = 10 -> P1..P10)
# ---------------------------------------------------------------------------


def _setup_leave_fixture(db, *, quota: int = 5, active: bool = True):
    emp_user = _make_user(db, UserType.EMPLOYEE)
    emp = _make_emp(db, emp_user, "Leave Applicant")
    lt = LeaveType(name=f"Leave-{_uid()}", yearly_quota=quota, is_paid=True, is_active=active)
    db.add(lt)
    db.commit()
    return emp, lt


def test_validate_leave_p1_not_found(wb_env):
    """P1: unknown leave_type_id raises 404."""
    db = wb_env["db"]
    emp, _ = _setup_leave_fixture(db)
    payload = LeaveRequestCreate(
        leave_type_id=999999,
        start_date=date(2026, 6, 15),
        end_date=date(2026, 6, 15),
        reason="Planned personal errand day",
    )
    with pytest.raises(HTTPException) as exc:
        LeaveService.validate_leave_application(db, emp.emp_id, payload, today=date(2026, 6, 15))
    assert exc.value.status_code == 404
    assert "Leave type not found" in exc.value.detail


def test_validate_leave_p2_inactive_type(wb_env):
    """P2: inactive leave type raises 400."""
    db = wb_env["db"]
    emp, lt = _setup_leave_fixture(db, active=False)
    payload = LeaveRequestCreate(
        leave_type_id=lt.leave_type_id,
        start_date=date(2026, 6, 15),
        end_date=date(2026, 6, 15),
        reason="Planned personal errand day",
    )
    with pytest.raises(HTTPException) as exc:
        LeaveService.validate_leave_application(db, emp.emp_id, payload, today=date(2026, 6, 15))
    assert exc.value.status_code == 400
    assert "not active" in exc.value.detail


def test_validate_leave_p3_end_before_start(wb_env):
    """P3: end_date < start_date raises 400."""
    db = wb_env["db"]
    emp, lt = _setup_leave_fixture(db)
    payload = LeaveRequestCreate(
        leave_type_id=lt.leave_type_id,
        start_date=date(2026, 6, 18),
        end_date=date(2026, 6, 16),
        reason="Planned personal errand day",
    )
    with pytest.raises(HTTPException) as exc:
        LeaveService.validate_leave_application(db, emp.emp_id, payload, today=date(2026, 6, 15))
    assert exc.value.status_code == 400
    assert "End date must be greater than or equal to start date" in exc.value.detail


def test_validate_leave_p4_today_none_past_date(wb_env):
    """P4: today=None resolves date.today() and rejects past start_date with 400."""
    db = wb_env["db"]
    emp, lt = _setup_leave_fixture(db)
    yesterday = date.today() - timedelta(days=1)
    payload = LeaveRequestCreate(
        leave_type_id=lt.leave_type_id,
        start_date=yesterday,
        end_date=yesterday,
        reason="Backdated leave request attempt",
    )
    with pytest.raises(HTTPException) as exc:
        LeaveService.validate_leave_application(db, emp.emp_id, payload, today=None)
    assert exc.value.status_code == 400
    assert "past" in exc.value.detail


def test_validate_leave_p5_explicit_today_past_date(wb_env):
    """P5: explicit today rejects start_date < today with 400."""
    db = wb_env["db"]
    emp, lt = _setup_leave_fixture(db)
    payload = LeaveRequestCreate(
        leave_type_id=lt.leave_type_id,
        start_date=date(2026, 6, 14),
        end_date=date(2026, 6, 14),
        reason="Past day request against explicit today",
    )
    with pytest.raises(HTTPException) as exc:
        LeaveService.validate_leave_application(db, emp.emp_id, payload, today=date(2026, 6, 15))
    assert exc.value.status_code == 400
    assert "past" in exc.value.detail


def test_validate_leave_p6_cross_year_span(wb_env):
    """P6: leave spanning Dec 31 -> Jan 2 raises 400."""
    db = wb_env["db"]
    emp, lt = _setup_leave_fixture(db)
    payload = LeaveRequestCreate(
        leave_type_id=lt.leave_type_id,
        start_date=date(2026, 12, 30),
        end_date=date(2027, 1, 2),
        reason="New Year break across years",
    )
    with pytest.raises(HTTPException) as exc:
        LeaveService.validate_leave_application(db, emp.emp_id, payload, today=date(2026, 12, 1))
    assert exc.value.status_code == 400
    assert "calendar years" in exc.value.detail


def test_validate_leave_p7_weekend_no_working_days(wb_env):
    """P7: Saturday-Sunday range yields 0 business days and raises 400."""
    db = wb_env["db"]
    emp, lt = _setup_leave_fixture(db)
    # 2026-06-20 is Saturday, 2026-06-21 is Sunday
    payload = LeaveRequestCreate(
        leave_type_id=lt.leave_type_id,
        start_date=date(2026, 6, 20),
        end_date=date(2026, 6, 21),
        reason="Weekend only leave submission",
    )
    with pytest.raises(HTTPException) as exc:
        LeaveService.validate_leave_application(db, emp.emp_id, payload, today=date(2026, 6, 19))
    assert exc.value.status_code == 400
    assert "no working days" in exc.value.detail


def test_validate_leave_p8_overlapping_request(wb_env):
    """P8: overlapping PENDING leave raises 409."""
    db = wb_env["db"]
    emp, lt = _setup_leave_fixture(db, quota=10)
    db.add(
        LeaveRequest(
            emp_id=emp.emp_id,
            leave_type_id=lt.leave_type_id,
            start_date=date(2026, 6, 16),
            end_date=date(2026, 6, 17),
            total_days=2,
            reason="Existing pending leave",
            status=LeaveStatus.PENDING,
        )
    )
    db.commit()

    payload = LeaveRequestCreate(
        leave_type_id=lt.leave_type_id,
        start_date=date(2026, 6, 17),
        end_date=date(2026, 6, 18),
        reason="Overlapping second leave request",
    )
    with pytest.raises(HTTPException) as exc:
        LeaveService.validate_leave_application(db, emp.emp_id, payload, today=date(2026, 6, 15))
    assert exc.value.status_code == 409
    assert "Overlapping" in exc.value.detail


def test_validate_leave_p9_insufficient_balance(wb_env):
    """P9: approved + pending + requested > yearly_quota raises 400."""
    db = wb_env["db"]
    emp, lt = _setup_leave_fixture(db, quota=5)
    db.add(
        LeaveRequest(
            emp_id=emp.emp_id,
            leave_type_id=lt.leave_type_id,
            start_date=date(2026, 3, 2),
            end_date=date(2026, 3, 4),
            total_days=3,
            reason="Approved spring leave",
            status=LeaveStatus.APPROVED,
        )
    )
    db.add(
        LeaveRequest(
            emp_id=emp.emp_id,
            leave_type_id=lt.leave_type_id,
            start_date=date(2026, 4, 6),
            end_date=date(2026, 4, 6),
            total_days=1,
            reason="Pending single day leave",
            status=LeaveStatus.PENDING,
        )
    )
    db.commit()

    # 2026-06-15 (Mon) to 2026-06-16 (Tue) = 2 working days; 3 + 1 + 2 = 6 > 5
    payload = LeaveRequestCreate(
        leave_type_id=lt.leave_type_id,
        start_date=date(2026, 6, 15),
        end_date=date(2026, 6, 16),
        reason="Exceeding yearly leave quota",
    )
    with pytest.raises(HTTPException) as exc:
        LeaveService.validate_leave_application(db, emp.emp_id, payload, today=date(2026, 6, 15))
    assert exc.value.status_code == 400
    assert "Insufficient leave balance (Available: 1 days)" in exc.value.detail


def test_validate_leave_p10_valid_exact_boundary_ignores_cancelled(wb_env):
    """P10: exact remaining quota (== quota) passes even if an earlier CANCELLED/REJECTED request shares dates."""
    db = wb_env["db"]
    emp, lt = _setup_leave_fixture(db, quota=5)
    # Earlier APPROVED consumes 3 days; CANCELLED & REJECTED on target dates must not overlap or count against balance.
    db.add(
        LeaveRequest(
            emp_id=emp.emp_id,
            leave_type_id=lt.leave_type_id,
            start_date=date(2026, 2, 2),
            end_date=date(2026, 2, 4),
            total_days=3,
            reason="Consumed approved leave",
            status=LeaveStatus.APPROVED,
        )
    )
    for st in (LeaveStatus.CANCELLED, LeaveStatus.REJECTED):
        db.add(
            LeaveRequest(
                emp_id=emp.emp_id,
                leave_type_id=lt.leave_type_id,
                start_date=date(2026, 6, 15),
                end_date=date(2026, 6, 16),
                total_days=2,
                reason=f"Non-blocking {st.value} leave",
                status=st,
            )
        )
    db.commit()

    payload = LeaveRequestCreate(
        leave_type_id=lt.leave_type_id,
        start_date=date(2026, 6, 15),
        end_date=date(2026, 6, 16),
        reason="Using exact remaining 2 days",
    )
    returned_type, total_days = LeaveService.validate_leave_application(
        db, emp.emp_id, payload, today=date(2026, 6, 15)
    )
    assert returned_type.leave_type_id == lt.leave_type_id
    assert total_days == 2


# ---------------------------------------------------------------------------
# 3. Target Function 3: TaskReviewService.review_task (paths + WB-DEF-01..03)
# ---------------------------------------------------------------------------


def test_review_task_not_found_404(wb_env):
    db = wb_env["db"]
    admin = _make_user(db, UserType.ADMIN)
    db.commit()
    with pytest.raises(HTTPException) as exc:
        TaskReviewService.review_task(
            db, 987654, TaskReviewDecisionSchema(decision=ReviewDecision.APPROVE), admin
        )
    assert exc.value.status_code == 404


def test_review_task_admin_and_sysadmin_approve(wb_env):
    db = wb_env["db"]
    w = _make_task_world(db)
    sysadmin = _make_user(db, UserType.SYSTEM_ADMIN)
    db.commit()

    res = TaskReviewService.review_task(
        db, w["task"].task_id, TaskReviewDecisionSchema(decision=ReviewDecision.APPROVE), sysadmin
    )
    assert res.status == "DONE"
    assert res.progress_pct == 100


def test_review_task_wb_def_01_unlinked_and_other_pm_denied_assigned_pm_allowed(wb_env):
    """WB-DEF-01 regression: PM without a ProjectManager profile or assigned to another project gets 403."""
    db = wb_env["db"]
    w = _make_task_world(db)

    unlinked_pm = _make_user(db, UserType.PM)
    other_pm_user = _make_user(db, UserType.PM)
    _make_pm(db, other_pm_user, "Other PM")
    db.commit()

    # Unlinked PM must be denied (previously bypassed project ownership!).
    with pytest.raises(HTTPException) as exc_unlinked:
        TaskReviewService.review_task(
            db, w["task"].task_id, TaskReviewDecisionSchema(decision=ReviewDecision.APPROVE), unlinked_pm
        )
    assert exc_unlinked.value.status_code == 403

    # Unassigned PM must also be denied.
    with pytest.raises(HTTPException) as exc_other:
        TaskReviewService.review_task(
            db, w["task"].task_id, TaskReviewDecisionSchema(decision=ReviewDecision.APPROVE), other_pm_user
        )
    assert exc_other.value.status_code == 403

    # Assigned PM succeeds.
    res = TaskReviewService.review_task(
        db, w["task"].task_id, TaskReviewDecisionSchema(decision=ReviewDecision.APPROVE), w["pm_user"]
    )
    assert res.status == "DONE"


def test_review_task_wb_def_02_disbanded_and_cross_project_team_denied(wb_env):
    """WB-DEF-02 regression: Disbanded or unrelated project/team lead cannot review another team's task."""
    db = wb_env["db"]
    w = _make_task_world(db)

    # Create a second project + active team whose lead also manages w["emp"] on Project B.
    other_pm_user = _make_user(db, UserType.PM)
    other_pm = _make_pm(db, other_pm_user, "Other Project PM")
    other_proj = _make_project(db, w["client_row"], other_pm)

    lead_b_user = _make_user(db, UserType.TEAM_LEAD)
    lead_b_emp = _make_emp(db, lead_b_user, "Lead Project B")
    team_b = _make_team(db, project_id=other_proj.project_id, lead_emp_id=lead_b_emp.emp_id)
    db.add(TeamMember(team_id=team_b.team_id, emp_id=w["emp"].emp_id))

    # Create another active team on the SAME project (Team 2) where w["emp"] is NOT assigned via task.team_id.
    lead_same_proj_other_team_user = _make_user(db, UserType.TEAM_LEAD)
    lead_same_proj_other_team_emp = _make_emp(db, lead_same_proj_other_team_user, "Lead Team 2")
    team_same_proj = _make_team(
        db, project_id=w["proj"].project_id, lead_emp_id=lead_same_proj_other_team_emp.emp_id
    )
    db.add(TeamMember(team_id=team_same_proj.team_id, emp_id=w["emp"].emp_id))

    # Also test disbanded team status check on w["team"]:
    disbanded_lead_user = _make_user(db, UserType.TEAM_LEAD)
    disbanded_lead_emp = _make_emp(db, disbanded_lead_user, "Disbanded Lead")
    disbanded_team = _make_team(
        db,
        project_id=w["proj"].project_id,
        lead_emp_id=disbanded_lead_emp.emp_id,
        status=TeamStatus.DISBANDED,
    )
    db.add(TeamMember(team_id=disbanded_team.team_id, emp_id=w["emp"].emp_id))
    db.commit()

    # Cross-project lead denied because task.team_id == w["team"].team_id.
    with pytest.raises(HTTPException) as exc_b:
        TaskReviewService.review_task(
            db, w["task"].task_id, TaskReviewDecisionSchema(decision=ReviewDecision.APPROVE), lead_b_user
        )
    assert exc_b.value.status_code == 403

    # Same-project different team lead denied when task.team_id belongs to Team 1.
    with pytest.raises(HTTPException) as exc_t2:
        TaskReviewService.review_task(
            db,
            w["task"].task_id,
            TaskReviewDecisionSchema(decision=ReviewDecision.APPROVE),
            lead_same_proj_other_team_user,
        )
    assert exc_t2.value.status_code == 403

    # Disbanded team lead denied even if assigned_to is a member; also test task.team_id=disbanded_team.team_id.
    w["team"].status = TeamStatus.DISBANDED
    db.commit()
    with pytest.raises(HTTPException) as exc_disbanded:
        TaskReviewService.review_task(
            db, w["task"].task_id, TaskReviewDecisionSchema(decision=ReviewDecision.APPROVE), w["lead_user"]
        )
    assert exc_disbanded.value.status_code == 403


def test_review_task_wb_def_03_elevated_grant_resolution(wb_env):
    """WB-DEF-03 regression: active ElevatedAccessGrant unlocks review; expired/revoked grants stay 403."""
    db = wb_env["db"]
    w = _make_task_world(db)
    admin = _make_user(db, UserType.ADMIN)
    hr_user = _make_user(db, UserType.HR)
    db.commit()

    # Without grant, HR user is 403.
    with pytest.raises(HTTPException) as exc0:
        TaskReviewService.review_task(
            db, w["task"].task_id, TaskReviewDecisionSchema(decision=ReviewDecision.APPROVE), hr_user
        )
    assert exc0.value.status_code == 403

    # Expired grant remains 403.
    expired = ElevatedAccessGrant(
        user_id=hr_user.account_id,
        granted_role="ADMIN",
        granted_by=admin.account_id,
        expires_at=datetime.now(timezone.utc) - timedelta(minutes=5),
        reason="Expired coverage",
    )
    db.add(expired)
    db.commit()
    with pytest.raises(HTTPException) as exc_exp:
        TaskReviewService.review_task(
            db, w["task"].task_id, TaskReviewDecisionSchema(decision=ReviewDecision.APPROVE), hr_user
        )
    assert exc_exp.value.status_code == 403

    # Revoked grant remains 403.
    revoked = ElevatedAccessGrant(
        user_id=hr_user.account_id,
        granted_role="ADMIN",
        granted_by=admin.account_id,
        expires_at=datetime.now(timezone.utc) + timedelta(hours=2),
        revoked_at=datetime.now(timezone.utc) - timedelta(minutes=1),
        reason="Revoked early",
    )
    db.add(revoked)
    db.commit()
    with pytest.raises(HTTPException) as exc_rev:
        TaskReviewService.review_task(
            db, w["task"].task_id, TaskReviewDecisionSchema(decision=ReviewDecision.APPROVE), hr_user
        )
    assert exc_rev.value.status_code == 403

    # Active elevated ADMIN grant succeeds.
    active = ElevatedAccessGrant(
        user_id=hr_user.account_id,
        granted_role="ADMIN",
        granted_by=admin.account_id,
        expires_at=datetime.now(timezone.utc) + timedelta(hours=2),
        reason="Temporary approval delegation",
    )
    db.add(active)
    db.commit()
    res = TaskReviewService.review_task(
        db, w["task"].task_id, TaskReviewDecisionSchema(decision=ReviewDecision.APPROVE), hr_user
    )
    assert res.status == "DONE"


def test_review_task_team_lead_missing_profile_and_status_guard(wb_env):
    """Team Lead without Employee row raises 403; non-IN_REVIEW task raises 400."""
    db = wb_env["db"]
    w = _make_task_world(db)
    orphan_tl = _make_user(db, UserType.TEAM_LEAD)
    db.commit()

    with pytest.raises(HTTPException) as exc_emp:
        TaskReviewService.review_task(
            db, w["task"].task_id, TaskReviewDecisionSchema(decision=ReviewDecision.APPROVE), orphan_tl
        )
    assert exc_emp.value.status_code == 403
    assert "Employee profile not found" in exc_emp.value.detail

    # Non-IN_REVIEW task -> 400
    w["task"].status = TaskStatus.IN_PROGRESS
    db.commit()
    with pytest.raises(HTTPException) as exc_status:
        TaskReviewService.review_task(
            db, w["task"].task_id, TaskReviewDecisionSchema(decision=ReviewDecision.APPROVE), w["lead_user"]
        )
    assert exc_status.value.status_code == 400


def test_review_task_approve_milestone_partial_and_complete_plus_reject_revert(wb_env):
    """Covers approve with incomplete/completed milestone, defensive <10-char feedback 422, and milestone revert on reject."""
    db = wb_env["db"]
    w = _make_task_world(db)

    # Add a second task in same milestone that is still IN_PROGRESS -> partial milestone stays PENDING.
    task2 = Task(
        project_id=w["proj"].project_id,
        team_id=w["team"].team_id,
        milestone_id=w["milestone"].id,
        assigned_to=w["emp"].emp_id,
        created_by=w["lead_emp"].emp_id,
        title="Second milestone task",
        priority=PriorityLevel.MEDIUM,
        status=TaskStatus.IN_REVIEW,
        progress_pct=85,
    )
    db.add(task2)
    db.commit()

    res_partial = TaskReviewService.review_task(
        db, w["task"].task_id, TaskReviewDecisionSchema(decision=ReviewDecision.APPROVE), w["lead_user"]
    )
    assert res_partial.milestone_status == MilestoneStatus.PENDING.value

    # Defensive 422 guard when bypassing Pydantic with short feedback.
    bad_payload = TaskReviewDecisionSchema.model_construct(decision=ReviewDecision.REJECT, feedback="too short")
    with pytest.raises(HTTPException) as exc_422:
        TaskReviewService.review_task(db, task2.task_id, bad_payload, w["lead_user"])
    assert exc_422.value.status_code == 422

    # Approving second task completes milestone.
    res_done = TaskReviewService.review_task(
        db, task2.task_id, TaskReviewDecisionSchema(decision=ReviewDecision.APPROVE), w["lead_user"]
    )
    assert res_done.milestone_status == MilestoneStatus.COMPLETED.value
    assert db.query(Notification).filter(Notification.type == "TASK_APPROVED").count() == 2

    # Bring a third milestone task IN_REVIEW, reject it, verify milestone reverts to PENDING.
    task3 = Task(
        project_id=w["proj"].project_id,
        team_id=w["team"].team_id,
        milestone_id=w["milestone"].id,
        assigned_to=w["emp"].emp_id,
        created_by=w["lead_emp"].emp_id,
        title="Third milestone task",
        priority=PriorityLevel.LOW,
        status=TaskStatus.IN_REVIEW,
        progress_pct=90,
    )
    db.add(task3)
    db.commit()

    res_rej = TaskReviewService.review_task(
        db,
        task3.task_id,
        TaskReviewDecisionSchema(
            decision=ReviewDecision.REJECT,
            feedback="Integration test assertions are missing edge cases.",
        ),
        w["lead_user"],
    )
    assert res_rej.status == "REJECTED"
    assert res_rej.rejection_count == 1
    assert res_rej.milestone_status == MilestoneStatus.PENDING.value
    db.refresh(w["milestone"])
    assert w["milestone"].status == MilestoneStatus.PENDING
    assert w["milestone"].completed_at is None
    assert db.query(Notification).filter(Notification.type == "TASK_REJECTED").count() == 1


def test_review_task_unassigned_no_milestone_and_project_fallback(wb_env):
    """Covers unassigned task (assigned_to=None), milestone_id=None on approve/reject, and outsider project-team fallback."""
    db = wb_env["db"]
    w = _make_task_world(db)

    # 1. Unassigned task without milestone -> approved via is_lead_of_task_team; no assignee notification
    unassigned = Task(
        project_id=w["proj"].project_id,
        team_id=w["team"].team_id,
        milestone_id=None,
        assigned_to=None,
        created_by=w["lead_emp"].emp_id,
        title="Unassigned chore without milestone",
        priority=PriorityLevel.LOW,
        status=TaskStatus.IN_REVIEW,
        progress_pct=90,
    )
    db.add(unassigned)
    db.commit()
    res_un = TaskReviewService.review_task(
        db, unassigned.task_id, TaskReviewDecisionSchema(decision=ReviewDecision.APPROVE), w["lead_user"]
    )
    assert res_un.status == "DONE"
    assert res_un.milestone_status is None

    # 2. Employee not in any TeamMember row, assigned on team2 -> team1 lead on same project covers via fallback
    outsider_u = _make_user(db, UserType.EMPLOYEE)
    outsider_emp = _make_emp(db, outsider_u, "Outsider Emp")
    other_team_no_lead = _make_team(db, project_id=w["proj"].project_id, lead_emp_id=None)
    fallback_task = Task(
        project_id=w["proj"].project_id,
        team_id=other_team_no_lead.team_id,
        milestone_id=None,
        assigned_to=outsider_emp.emp_id,
        created_by=w["lead_emp"].emp_id,
        title="Outsider task without milestone",
        priority=PriorityLevel.MEDIUM,
        status=TaskStatus.IN_REVIEW,
        progress_pct=80,
    )
    db.add(fallback_task)
    db.commit()
    res_fb = TaskReviewService.review_task(
        db,
        fallback_task.task_id,
        TaskReviewDecisionSchema(
            decision=ReviewDecision.REJECT,
            feedback="Please fill out the acceptance verification notes.",
        ),
        w["lead_user"],
    )
    assert res_fb.status == "REJECTED"
    assert res_fb.milestone_status is None


# ---------------------------------------------------------------------------
# 4. Regression tests for WB-DEF-04, WB-DEF-05, WB-DEF-06, WB-DEF-07
# ---------------------------------------------------------------------------


def test_wb_def_04_csv_mime_overrides_registry_generic_upload(wb_env):
    """WB-DEF-04 regression: .csv with application/octet-stream resolves to text/csv even on Windows."""
    db = wb_env["db"]
    admin = _make_user(db, UserType.ADMIN)
    db.commit()

    stored = save_file(
        db,
        "EXECUTIVE_REPORT",
        ("metrics.csv", b"project,completion\nAlpha,95\n", "application/octet-stream"),
        uploaded_by=admin,
    )
    assert stored.content_type == "text/csv; charset=utf-8"
    assert stored.filename == "metrics.csv"


def test_wb_def_05_client_denied_on_internal_task_routes_and_service(wb_env):
    """WB-DEF-05 regression: CLIENT gets 403 on task detail, task submissions, and project tasks."""
    db = wb_env["db"]
    client = wb_env["client"]
    w = _make_task_world(db)

    app.dependency_overrides[get_current_user] = lambda: w["client_user"]

    res_detail = client.get(f"/api/v1/tasks/{w['task'].task_id}")
    assert res_detail.status_code == 403

    res_subs = client.get(f"/api/v1/tasks/{w['task'].task_id}/submissions")
    assert res_subs.status_code == 403

    res_proj = client.get(f"/api/v1/projects/{w['proj'].project_id}/tasks")
    assert res_proj.status_code == 403

    # Direct service-layer guard check for get_task_submissions.
    with pytest.raises(HTTPException) as exc_svc:
        TaskSubmissionService.get_task_submissions(db, w["task"].task_id, w["client_user"])
    assert exc_svc.value.status_code == 403


def test_wb_def_06_submission_and_resubmission_notification_links(wb_env):
    """WB-DEF-06 regression: TASK_SUBMITTED and TASK_RESUBMITTED notify with frontend /team-lead/tasks?tab=review."""
    db = wb_env["db"]
    w = _make_task_world(db)

    # First submit from IN_PROGRESS
    w["task"].status = TaskStatus.IN_PROGRESS
    db.commit()
    TaskSubmissionService.submit_task(
        db=db,
        task_id=w["task"].task_id,
        remarks="Initial deliverable submitted for review.",
        current_user=w["emp_user"],
    )
    submitted_notif = (
        db.query(Notification)
        .filter(Notification.type == "TASK_SUBMITTED", Notification.account_id == w["lead_user"].account_id)
        .first()
    )
    assert submitted_notif is not None
    assert submitted_notif.link == "/team-lead/tasks?tab=review"

    # Reject then resubmit
    TaskReviewService.review_task(
        db,
        w["task"].task_id,
        TaskReviewDecisionSchema(
            decision=ReviewDecision.REJECT,
            feedback="Please attach updated benchmark results cleanly.",
        ),
        w["lead_user"],
    )
    TaskService.resubmit_task(
        db,
        w["task"].task_id,
        TaskResubmitSchema(revised_remarks="Attached updated benchmark results."),
        w["emp_user"],
    )
    resub_notif = (
        db.query(Notification)
        .filter(Notification.type == "TASK_RESUBMITTED", Notification.account_id == w["lead_user"].account_id)
        .first()
    )
    assert resub_notif is not None
    assert resub_notif.link == "/team-lead/tasks?tab=review"


def test_wb_def_07_system_admin_leave_review_parity(wb_env):
    """WB-DEF-07 regression: SYSTEM_ADMIN can list, approve (notifying team lead), and reject leave requests."""
    db = wb_env["db"]
    sysadmin = _make_user(db, UserType.SYSTEM_ADMIN)
    lead_user = _make_user(db, UserType.TEAM_LEAD)
    lead_emp = _make_emp(db, lead_user, "Leave Lead")
    emp_user = _make_user(db, UserType.EMPLOYEE)
    emp = _make_emp(db, emp_user, "Leave Worker")
    pm_user = _make_user(db, UserType.PM)
    pm = _make_pm(db, pm_user, "Leave PM")
    client_user = _make_user(db, UserType.CLIENT)
    client_row = _make_client_profile(db, client_user)
    proj = _make_project(db, client_row, pm)
    team = _make_team(db, project_id=proj.project_id, lead_emp_id=lead_emp.emp_id)
    db.add(TeamMember(team_id=team.team_id, emp_id=emp.emp_id))

    lt = LeaveType(name="Annual Leave", yearly_quota=20, is_paid=True, is_active=True)
    db.add(lt)
    db.flush()

    req1 = LeaveRequest(
        emp_id=emp.emp_id,
        leave_type_id=lt.leave_type_id,
        start_date=date(2026, 7, 6),
        end_date=date(2026, 7, 7),
        total_days=2,
        reason="Planned family vacation trip",
        status=LeaveStatus.PENDING,
    )
    req2 = LeaveRequest(
        emp_id=emp.emp_id,
        leave_type_id=lt.leave_type_id,
        start_date=date(2026, 8, 10),
        end_date=date(2026, 8, 11),
        total_days=2,
        reason="Secondary personal trip request",
        status=LeaveStatus.PENDING,
    )
    db.add_all([req1, req2])
    db.commit()

    queue = LeaveReviewService.list_pending_requests(db, sysadmin, LeaveStatus.PENDING, page=1, limit=10)
    assert queue.total == 2

    approved = LeaveReviewService.approve(db, req1.leave_id, sysadmin, "Approved during HR cover.")
    assert approved.status == LeaveStatus.APPROVED

    # Team lead must receive LEAVE_APPROVED when SYSTEM_ADMIN acts at org scope.
    tl_notif = (
        db.query(Notification)
        .filter(Notification.account_id == lead_user.account_id, Notification.type == LEAVE_APPROVED)
        .first()
    )
    assert tl_notif is not None

    rejected = LeaveReviewService.reject(db, req2.leave_id, sysadmin, "Project release freeze window.")
    assert rejected.status == LeaveStatus.REJECTED
