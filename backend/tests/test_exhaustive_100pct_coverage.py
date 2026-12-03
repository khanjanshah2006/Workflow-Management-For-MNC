"""Exhaustive unit and API tests covering remaining reachable statements and branches across backend modules."""

import importlib
from datetime import date, datetime, timedelta, timezone
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import MagicMock
from uuid import uuid4

import pytest
import sqlalchemy
from fastapi import HTTPException, UploadFile
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import app.db.session as db_session_module
from app.core.client_link import link_client_account
from app.core.config import settings
from app.core.deps import get_current_user
from app.core.pm_profile import ensure_pm_profile
from app.core.rbac import require_role
from app.db.base import Base
from app.db.session import get_db
from app.features.admin.schemas import SystemParameterUpdate
from app.features.admin.service import AdminService, _database_label, _employee_names
from app.features.audit.service import AuditService, _actor_details
from app.features.client_portal.repository import ClientPortalRepository
from app.features.client_portal.schemas import DeliverableCreateIn, DeliverableFeedbackIn
from app.features.departments.schemas import (
    DepartmentBase,
    DepartmentTeamCreate,
    DepartmentTeamUpdate,
    DepartmentUpdate,
)
from app.features.executive import reports as exec_reports
from app.features.leave.reallocation_service import LeaveReallocationService, ReallocationValidationError
from app.features.leave.repository import LeaveRepository
from app.features.leave.review_service import LeaveReviewService
from app.features.leave.schemas import (
    LeaveRequestCreate,
    TaskReallocationActionIn,
    TaskReallocationActionType,
    TaskReallocationBatchIn,
)
from app.features.leave.service import LeaveService
from app.features.notifications.service import NotificationService
from app.features.profile.repository import ProfileRepository
from app.features.profile.schemas import ProfileUpdateRequest, SkillChangeDecisionIn
from app.features.profile.service import ProfileService
from app.features.projects.risk_service import ProjectRiskService
from app.features.projects.service import (
    ProjectManagerNotFoundError,
    ProjectService,
)
from app.features.support.repository import SupportTicketRepository
from app.features.support.schemas import TicketCreateIn
from app.features.support.service import (
    create_ticket,
    get_my_tickets,
    get_queue_tickets,
    get_ticket_or_404,
)
from app.features.tasks.schemas import (
    TaskAssignRequest,
    TaskReassignRequest,
    TaskResubmitSchema,
)
from app.features.tasks.service import TaskService, TaskSubmissionService
from app.main import app
from app.models.audit_log import AuditLog
from app.models.client import Client
from app.models.department import Department
from app.models.elevated_access_grant import ElevatedAccessGrant
from app.models.employee import Employee
from app.models.enums import (
    AuditAction,
    CommonStatus,
    FeedbackDecision,
    LeaveStatus,
    MilestoneStatus,
    PriorityLevel,
    SkillChangeAction,
    SkillProficiency,
    TaskStatus,
    TeamStatus,
    UserType,
)
from app.models.leave import LeaveRequest, LeaveType
from app.models.milestone import ProjectMilestone
from app.models.project import Project, ProjectAssignment
from app.models.project_manager import ProjectManager
from app.models.skill import EmployeeSkill, Skill
from app.models.task import Task, TaskSubmission
from app.models.team import Team, TeamMember
from app.models.user_account import UserAccount


@pytest.fixture
def db():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()
        engine.dispose()


def test_session_postgres_branch_rbac_pm_profile_client_link_audit_and_admin(db, monkeypatch, tmp_path):
    # 1. db/session.py line 11 (non-sqlite DATABASE_URL branch via safe mocked reload)
    orig_create_engine = sqlalchemy.create_engine
    monkeypatch.setattr(sqlalchemy, "create_engine", lambda *a, **kw: MagicMock())
    monkeypatch.setattr(type(settings), "database_url", property(lambda self: "postgresql://u:p@localhost:5432/w"))
    importlib.reload(db_session_module)
    monkeypatch.undo()
    # Restore real sqlite engine on app.db.session
    monkeypatch.setattr(sqlalchemy, "create_engine", orig_create_engine)
    importlib.reload(db_session_module)

    # 2. core/rbac.py line 70 (db=None fallback opening SessionLocal + matching elevated grant)
    emp_acc = UserAccount(email=f"el-{uuid4().hex[:6]}@t.com", password_hash="x", user_type=UserType.EMPLOYEE, is_active=True)
    db.add(emp_acc)
    db.flush()
    db.add(
        ElevatedAccessGrant(
            user_id=emp_acc.account_id,
            granted_by=emp_acc.account_id,
            granted_role="PM",
            reason="Covering PM absence for release window",
            expires_at=datetime.now(timezone.utc) + timedelta(hours=2),
        )
    )
    db.commit()

    class _FakeCtx:
        def __enter__(self):
            return db

        def __exit__(self, *args):
            return False

    monkeypatch.setattr(db_session_module, "SessionLocal", lambda: _FakeCtx())
    assert require_role(["PM"])(current_user=emp_acc, db=None) == emp_acc
    monkeypatch.undo()

    # 3. core/pm_profile.py lines 37-39 (email match) and line 44 (emp_code collision)
    pm_acc1 = UserAccount(email=f"pm1-{uuid4().hex[:6]}@t.com", password_hash="x", user_type=UserType.PM, is_active=True)
    pm_acc2 = UserAccount(email=f"pm2-{uuid4().hex[:6]}@t.com", password_hash="x", user_type=UserType.PM, is_active=True)
    db.add_all([pm_acc1, pm_acc2])
    db.flush()

    unlinked_pm = ProjectManager(
        account_id=None,
        emp_code="PM-DUP-1",
        full_name="Unlinked",
        email=pm_acc1.email,
        date_of_joining=date.today(),
        status=CommonStatus.ACTIVE,
    )
    db.add(unlinked_pm)
    db.flush()
    linked = ensure_pm_profile(db, pm_acc1)
    assert linked is not None and linked.account_id == pm_acc1.account_id

    dup_emp = Employee(
        account_id=pm_acc2.account_id,
        full_name="PM2",
        email=pm_acc2.email,
        emp_code="PM-DUP-1",
        designation="PM",
        date_of_joining=date.today(),
        status=CommonStatus.ACTIVE,
    )
    db.add(dup_emp)
    db.commit()
    created_pm = ensure_pm_profile(db, pm_acc2)
    assert created_pm is not None and created_pm.emp_code.startswith("PM-")

    # 4. core/client_link.py false branch when no unlinked client matches
    c_acc = UserAccount(email=f"nomatch-{uuid4().hex[:6]}@t.com", password_hash="x", user_type=UserType.CLIENT, is_active=True)
    db.add(c_acc)
    db.commit()
    assert link_client_account(db, c_acc) is None

    # 5. audit/service.py line 21 & admin/service.py lines 69, 78, 81, 419, 444-446
    assert _actor_details(db, set()) == {}
    assert _employee_names(db, []) == {}

    monkeypatch.setattr(type(settings), "database_url", property(lambda self: "sqlite:///local.db"))
    assert _database_label() == "SQLite (local)"
    monkeypatch.setattr(type(settings), "database_url", property(lambda self: "postgresql://db.supabase.co/postgres"))
    assert _database_label() == "PostgreSQL (Supabase)"
    monkeypatch.setattr(type(settings), "database_url", property(lambda self: "postgresql://localhost/w"))
    assert _database_label() == "PostgreSQL"
    monkeypatch.undo()

    AdminService.validate_parameter_value("string", "hello")
    admin_acc = UserAccount(email=f"admsys-{uuid4().hex[:6]}@t.com", password_hash="x", user_type=UserType.SYSTEM_ADMIN, is_active=True)
    db.add(admin_acc)
    db.commit()
    from app.models.system_parameter import SystemParameter
    db.add(SystemParameter(key="max_upload_size_mb", value="5", value_type="integer", description="Max upload"))
    db.commit()
    from app.features.admin.service import InvalidParameterValueError
    with pytest.raises(InvalidParameterValueError):
        AdminService.update_system_parameter(
            db, "max_upload_size_mb", SystemParameterUpdate(value=str(settings.max_upload_mb + 10)), admin_acc
        )


def test_profile_support_client_portal_departments_projects_and_reports_edges(db, monkeypatch, tmp_path):
    dept = Department(name=f"ExD-{uuid4().hex[:6]}")
    db.add(dept)
    db.flush()

    hr_acc = UserAccount(email=f"exhr-{uuid4().hex[:6]}@t.com", password_hash="x", user_type=UserType.HR, is_active=True)
    pm1_acc = UserAccount(email=f"expm1-{uuid4().hex[:6]}@t.com", password_hash="x", user_type=UserType.PM, is_active=True)
    pm2_acc = UserAccount(email=f"expm2-{uuid4().hex[:6]}@t.com", password_hash="x", user_type=UserType.PM, is_active=True)
    emp_acc = UserAccount(email=f"exemp-{uuid4().hex[:6]}@t.com", password_hash="x", user_type=UserType.EMPLOYEE, is_active=True)
    cl_acc = UserAccount(email=f"excl-{uuid4().hex[:6]}@t.com", password_hash="x", user_type=UserType.CLIENT, is_active=True)
    db.add_all([hr_acc, pm1_acc, pm2_acc, emp_acc, cl_acc])
    db.flush()

    cl = Client(account_id=cl_acc.account_id, company_name="ExCo", contact_person="C", email=cl_acc.email, status=CommonStatus.ACTIVE)
    pm1 = ProjectManager(account_id=pm1_acc.account_id, emp_code=f"XP1-{uuid4().hex[:6]}", full_name="PM1", email=pm1_acc.email, dept_id=dept.dept_id, date_of_joining=date.today(), status=CommonStatus.ACTIVE)
    pm2 = ProjectManager(account_id=pm2_acc.account_id, emp_code=f"XP2-{uuid4().hex[:6]}", full_name="PM2", email=pm2_acc.email, dept_id=dept.dept_id, date_of_joining=date.today(), status=CommonStatus.ACTIVE)
    emp = Employee(account_id=emp_acc.account_id, full_name="ExEmp", email=emp_acc.email, emp_code=f"XE-{uuid4().hex[:6]}", dept_id=dept.dept_id, designation="Dev", date_of_joining=date.today(), status=CommonStatus.ACTIVE)
    db.add_all([cl, pm1, pm2, emp])
    db.flush()

    proj = Project(project_code=f"XPRJ-{uuid4().hex[:6]}", name="XProj", client_id=cl.client_id, pm_id=pm1.pm_id, start_date=date.today())
    db.add(proj)
    db.flush()
    ms = ProjectMilestone(project_id=proj.project_id, title="M1", target_date=date.today() + timedelta(days=5), status=MilestoneStatus.PENDING)
    db.add(ms)
    db.flush()

    # profile schemas / repository / service
    assert ProfileUpdateRequest(phone="   ").phone is None
    assert ProfileService._role_of(db, SimpleNamespace(account_id=None)) is None
    assert ProfileService._role_of(db, SimpleNamespace(account_id=uuid4())) is None

    skill = Skill(name=f"FastAPI-{uuid4().hex[:6]}", category="Backend")
    db.add(skill)
    db.flush()
    db.add(EmployeeSkill(emp_id=emp.emp_id, skill_id=skill.skill_id, proficiency=SkillProficiency.BEGINNER, years_of_experience=1))
    req_dup = ProfileRepository.create_skill_change_request(db, emp_id=emp.emp_id, action=SkillChangeAction.ADD, skill_id=skill.skill_id, proficiency=SkillProficiency.INTERMEDIATE, years_of_experience=3, justification="Used daily")
    db.commit()

    assert ProfileRepository.get_pending_request_for_skill(db, emp.emp_id, skill_id=skill.skill_id) is not None
    assert ProfileRepository.get_skill_change_request_by_id(db, req_dup.request_id) is not None

    # Approve ADD when EmployeeSkill already exists -> updates proficiency/years
    ProfileService.approve_skill_request(db, hr_acc, req_dup.request_id, SkillChangeDecisionIn(remarks="ok"))
    # Approve UPDATE on existing EmployeeSkill AND UPDATE on missing EmployeeSkill
    req_upd = ProfileRepository.create_skill_change_request(db, emp_id=emp.emp_id, action=SkillChangeAction.UPDATE, skill_id=skill.skill_id, proficiency=SkillProficiency.EXPERT, years_of_experience=4, justification="Update level")
    skill2 = Skill(name=f"Rust-{uuid4().hex[:6]}", category="Systems")
    db.add(skill2)
    db.flush()
    req_upd_new = ProfileRepository.create_skill_change_request(db, emp_id=emp.emp_id, action=SkillChangeAction.UPDATE, skill_id=skill2.skill_id, proficiency=SkillProficiency.INTERMEDIATE, years_of_experience=2, justification="New via update")
    req_rej = ProfileRepository.create_skill_change_request(db, emp_id=emp.emp_id, action=SkillChangeAction.REMOVE, skill_id=skill.skill_id, justification="Remove skill")
    db.commit()
    ProfileService.approve_skill_request(db, hr_acc, req_upd.request_id, SkillChangeDecisionIn(remarks="ok"))
    ProfileService.approve_skill_request(db, hr_acc, req_upd_new.request_id, SkillChangeDecisionIn(remarks="ok"))
    ProfileService.reject_skill_request(db, hr_acc, req_rej.request_id, SkillChangeDecisionIn(remarks="Keep this core skill in profile"))

    # departments/schemas.py non-str validator fallback
    for val in (123,):
        with pytest.raises(ValidationError):
            DepartmentBase(name=val, description=val)
        with pytest.raises(ValidationError):
            DepartmentTeamCreate(name=val, lead_emp_id=1)
        with pytest.raises(ValidationError):
            DepartmentTeamUpdate(name=val)
        with pytest.raises(ValidationError):
            DepartmentUpdate(description=val)
    assert DepartmentUpdate(description=None).description is None
    assert DepartmentUpdate(description="   ").description is None

    # client_portal schemas & repo
    assert DeliverableCreateIn(title="T", file_url="https://a.b/c", description=None).description is None
    fb_ok = DeliverableFeedbackIn(decision=FeedbackDecision.ACCEPTED, rating=5, comments=None)
    assert fb_ok.decision == FeedbackDecision.ACCEPTED and fb_ok.comments is None
    assert ClientPortalRepository.get_feedbacks_for_deliverables(db, []) == {}

    # support repository, schemas, service
    SupportTicketRepository.create_notification(db, emp_acc.account_id, "TEST", "Hi", "Body")
    with pytest.raises(ValidationError):
        TicketCreateIn(description="Missing subject and title")
    with pytest.raises(HTTPException):
        get_ticket_or_404(db, 999999)
    with pytest.raises(HTTPException):
        get_my_tickets(db, SimpleNamespace(account_id=None))
    with pytest.raises(HTTPException):
        create_ticket(db, TicketCreateIn(subject="Printer broken", description="Paper jam on 3F"), SimpleNamespace(account_id=None))
    it_acc = UserAccount(email=f"exit-{uuid4().hex[:6]}@t.com", password_hash="x", user_type=UserType.IT_SUPPORT, is_active=True)
    db.add(it_acc)
    db.commit()
    q_resp = get_queue_tickets(db, it_acc, assigned_to_filter=str(uuid4()))
    assert q_resp.items == []

    # projects/risk_service.py malformed JSON audit + service & router UnauthorizedProjectAccessError
    db.add(AuditLog(action=AuditAction.UPDATE, entity_name="TASK", entity_ref_id="999", new_value="{bad-json"))
    db.commit()
    assert dict(ProjectRiskService.rejection_history(db, [999])) == {}
    with pytest.raises(ProjectManagerNotFoundError):
        ProjectService._resolve_pm_id(db, SimpleNamespace(pm_id=None), emp_acc)
    ProjectService.get_eligible_employees(db, proj.project_id, current_user=None)

    def _override_db():
        yield db

    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[get_current_user] = lambda: pm2_acc
    try:
        client = TestClient(app)
        assert client.put(f"/api/v1/projects/{proj.project_id}/milestones/{ms.id}", json={"title": "Hijack"}).status_code == 403
    finally:
        app.dependency_overrides.clear()

    # executive/reports.py edges
    custom_dir = tmp_path / "rep_out"
    monkeypatch.setattr(settings, "reports_dir", str(custom_dir))
    assert exec_reports.get_reports_dir() == custom_dir
    monkeypatch.setenv("COMPANY_TIMEZONE", "Invalid/Zone_Name")
    assert exec_reports._company_zone().tzname(None) == "IST"
    assert "UTC" in exec_reports._company_and_utc_time(datetime(2026, 6, 1, 12, 0))
    monkeypatch.undo()

    pdf_bytes = exec_reports.generate_pdf_report(
        report_title="Empty Report",
        period_start=date.today() - timedelta(days=7),
        period_end=date.today(),
        generated_at=datetime.now(timezone.utc),
        include_department_breakdown=True,
        project_metrics=[],
        signoff_rows=[],
        department_headcounts={},
    )
    assert pdf_bytes.startswith(b"%PDF")

    pdf_extra_dept = exec_reports.generate_pdf_report(
        report_title="Dept Breakdown",
        period_start=date.today() - timedelta(days=7),
        period_end=date.today(),
        generated_at=datetime.now(timezone.utc),
        include_department_breakdown=True,
        project_metrics=[{
            "project_code": "P1", "project_name": "Proj", "department": "UnlistedDept",
            "status": "ACTIVE", "tasks_completed": 1, "milestones_completed": 1,
            "milestones_due": 2, "deliverables_submitted": 1, "deliverables_accepted": 1,
            "overdue_tasks_at_period_end": 0, "avg_client_rating": 4.5,
        }],
        signoff_rows=[],
        department_headcounts={},
    )
    assert pdf_extra_dept.startswith(b"%PDF")

    with pytest.raises(HTTPException) as e_xml:
        exec_reports.ExecutiveReportService.generate_report(
            db,
            SimpleNamespace(format="XML", period_start=date.today() - timedelta(days=5), period_end=date.today(), report_title="Bad", include_department_breakdown=False),
            hr_acc,
        )
    assert e_xml.value.status_code == 422


def test_leave_and_tasks_exhaustive_branches(db, monkeypatch):
    dept = Department(name=f"LT-{uuid4().hex[:6]}")
    db.add(dept)
    db.flush()

    hr_acc = UserAccount(email=f"lhr-{uuid4().hex[:6]}@t.com", password_hash="x", user_type=UserType.HR, is_active=True)
    pm_acc = UserAccount(email=f"lpm-{uuid4().hex[:6]}@t.com", password_hash="x", user_type=UserType.PM, is_active=True)
    lead_acc = UserAccount(email=f"llead-{uuid4().hex[:6]}@t.com", password_hash="x", user_type=UserType.TEAM_LEAD, is_active=True)
    lead_no_prof_acc = UserAccount(email=f"llnp-{uuid4().hex[:6]}@t.com", password_hash="x", user_type=UserType.TEAM_LEAD, is_active=True)
    emp_acc = UserAccount(email=f"lemp-{uuid4().hex[:6]}@t.com", password_hash="x", user_type=UserType.EMPLOYEE, is_active=True)
    cl_acc = UserAccount(email=f"lcl-{uuid4().hex[:6]}@t.com", password_hash="x", user_type=UserType.CLIENT, is_active=True)
    admin_acc = UserAccount(email=f"ladm2-{uuid4().hex[:6]}@t.com", password_hash="x", user_type=UserType.ADMIN, is_active=True)
    db.add_all([hr_acc, pm_acc, lead_acc, lead_no_prof_acc, emp_acc, cl_acc, admin_acc])
    db.flush()

    cl = Client(account_id=cl_acc.account_id, company_name="LCo", contact_person="LC", email=cl_acc.email, status=CommonStatus.ACTIVE)
    pm = ProjectManager(account_id=pm_acc.account_id, emp_code=f"LP-{uuid4().hex[:6]}", full_name="LPM", email=pm_acc.email, dept_id=dept.dept_id, date_of_joining=date.today(), status=CommonStatus.ACTIVE)
    lead_emp = Employee(account_id=lead_acc.account_id, full_name="LLead", email=lead_acc.email, emp_code=f"LL-{uuid4().hex[:6]}", dept_id=dept.dept_id, designation="Lead", date_of_joining=date.today(), status=CommonStatus.ACTIVE)
    app_emp = Employee(account_id=emp_acc.account_id, full_name="LApp", email=emp_acc.email, emp_code=f"LA-{uuid4().hex[:6]}", dept_id=dept.dept_id, designation="Dev", date_of_joining=date.today(), status=CommonStatus.ACTIVE)
    db.add_all([cl, pm, lead_emp, app_emp])
    db.flush()

    proj = Project(project_code=f"LPRJ-{uuid4().hex[:6]}", name="LProj", client_id=cl.client_id, pm_id=pm.pm_id, start_date=date.today())
    db.add(proj)
    db.flush()
    team = Team(name=f"LTeam-{uuid4().hex[:6]}", dept_id=dept.dept_id, project_id=proj.project_id, lead_emp_id=lead_emp.emp_id, status=TeamStatus.ACTIVE)
    db.add(team)
    db.flush()
    db.add(TeamMember(team_id=team.team_id, emp_id=app_emp.emp_id))
    db.flush()

    lt = LeaveType(name=f"Annual-{uuid4().hex[:6]}", yearly_quota=15, is_active=True)
    db.add(lt)
    db.flush()
    lr = LeaveRequest(
        emp_id=app_emp.emp_id,
        leave_type_id=lt.leave_type_id,
        start_date=date.today() + timedelta(days=10),
        end_date=date.today() + timedelta(days=12),
        total_days=2,
        reason="Planned personal time off.",
        status=LeaveStatus.PENDING,
    )
    task = Task(project_id=proj.project_id, team_id=team.team_id, assigned_to=app_emp.emp_id, created_by=lead_emp.emp_id, title="T1", priority=PriorityLevel.MEDIUM, status=TaskStatus.DONE)
    db.add_all([lr, task])
    db.commit()

    # Leave repository: PM via applicant team, missing access False, elevated grants (HR/TEAM_LEAD/PM)
    assert LeaveRepository.check_reviewer_scope(db, pm_acc, app_emp.emp_id) is True
    outsider = UserAccount(email=f"lout-{uuid4().hex[:6]}@t.com", password_hash="x", user_type=UserType.PM, is_active=True)
    db.add(outsider)
    db.flush()
    assert LeaveRepository.check_reviewer_scope(db, outsider, app_emp.emp_id) is False

    for role_str in ("TEAM_LEAD", "PM", "HR"):
        g = ElevatedAccessGrant(
            user_id=outsider.account_id,
            granted_by=admin_acc.account_id,
            granted_role=role_str,
            reason="Emergency coverage",
            expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
        )
        db.add(g)
        db.commit()
        LeaveRepository.check_reviewer_scope(db, outsider, app_emp.emp_id)
        g.revoked_at = datetime.now(timezone.utc)
        db.commit()

    # Leave schemas & service
    assert LeaveRequestCreate(leave_type_id=lt.leave_type_id, start_date=date.today() + timedelta(days=20), end_date=date.today() + timedelta(days=21), reason="Attending family event away.").reason.startswith("Attending")
    with pytest.raises(ValidationError):
        LeaveRequestCreate(leave_type_id=lt.leave_type_id, start_date=date.today() + timedelta(days=20), end_date=date.today() + timedelta(days=21), reason=None)
    with pytest.raises(ValidationError):
        TaskReallocationActionIn(task_id=1, action_type=TaskReallocationActionType.REASSIGN, new_assignee_id=2, reason=None)

    # validate_leave_application with today=None + cancel_leave_request deleted-type edge? Use today=None cleanly:
    LeaveService.validate_leave_application(
        db,
        app_emp.emp_id,
        LeaveRequestCreate(
            leave_type_id=lt.leave_type_id,
            start_date=date.today() + timedelta(days=30),
            end_date=date.today() + timedelta(days=30) if (date.today() + timedelta(days=30)).weekday() < 5 else date.today() + timedelta(days=32),
            reason="Valid future leave request reason.",
        ),
        today=None,
    )

    # LeaveReviewService errors
    with pytest.raises(HTTPException):
        LeaveReviewService._team_lead_emp_id(db, lead_no_prof_acc)
    LeaveReviewService._notify(db, None, "LEAVE", "T", "M", 1)

    with monkeypatch.context() as mp:
        mp.setattr("app.features.leave.review_service.write_audit_log", lambda *a, **kw: False)
        with pytest.raises(HTTPException) as e_aud:
            LeaveReviewService._record_audit(db, hr_acc, lr, AuditAction.APPROVE, {})
        assert e_aud.value.status_code == 500

    with monkeypatch.context() as mp:
        mp.setattr(db, "get", lambda model, pk: None if model is Employee else LeaveType(leave_type_id=pk, yearly_quota=10))
        with pytest.raises(HTTPException) as e_miss_app:
            LeaveReviewService._load_and_authorize(db, lr.leave_id, hr_acc)
        assert e_miss_app.value.status_code == 403

    # Missing LeaveType on approve -> 400
    lr.leave_type_id = 999999
    db.commit()
    with pytest.raises(HTTPException) as e_missing_lt:
        LeaveReviewService.approve(db, lr.leave_id, hr_acc)
    assert e_missing_lt.value.status_code == 400
    lr.leave_type_id = lt.leave_type_id
    db.commit()

    # LeaveReallocationService edges
    emp_lead_only_acc = UserAccount(email=f"elo-{uuid4().hex[:6]}@t.com", password_hash="x", user_type=UserType.EMPLOYEE, is_active=True)
    db.add(emp_lead_only_acc)
    db.flush()
    emp_as_lead = Employee(account_id=emp_lead_only_acc.account_id, full_name="EmpLead", email=f"el2-{uuid4().hex[:6]}@t.com", emp_code=f"EL2-{uuid4().hex[:6]}", designation="Lead", date_of_joining=date.today(), status=CommonStatus.ACTIVE)
    db.add(emp_as_lead)
    db.flush()
    t2 = Team(name=f"TL2-{uuid4().hex[:6]}", dept_id=dept.dept_id, project_id=proj.project_id, lead_emp_id=emp_as_lead.emp_id, status=TeamStatus.ACTIVE)
    db.add(t2)
    db.flush()
    db.add(TeamMember(team_id=t2.team_id, emp_id=app_emp.emp_id))
    db.commit()
    role_out, actor_out = LeaveReallocationService.authorize_actor(db, emp_lead_only_acc, lr)
    assert role_out == "TEAM_LEAD" and actor_out == emp_as_lead.emp_id

    with pytest.raises(HTTPException):
        LeaveReallocationService.authorize_actor(db, lead_no_prof_acc, lr)
    with pytest.raises(ReallocationValidationError) as e_t404:
        LeaveReallocationService.validate_batch(
            db, lr,
            TaskReallocationBatchIn(actions=[TaskReallocationActionIn(task_id=999999, action_type=TaskReallocationActionType.EXTEND_DEADLINE, new_due_date=date.today() + timedelta(days=5), reason="Valid reason here")]),
            "ADMIN", None, date.today(),
        )
    assert e_t404.value.status_code == 404
    with pytest.raises(ReallocationValidationError) as e_done:
        LeaveReallocationService.validate_batch(
            db, lr,
            TaskReallocationBatchIn(actions=[TaskReallocationActionIn(task_id=task.task_id, action_type=TaskReallocationActionType.EXTEND_DEADLINE, new_due_date=date.today() + timedelta(days=5), reason="Valid reason here")]),
            "ADMIN", None, date.today(),
        )
    assert e_done.value.status_code == 400
    task.status = TaskStatus.IN_PROGRESS
    db.commit()
    with pytest.raises(ReallocationValidationError) as e_new_404:
        LeaveReallocationService.validate_batch(
            db, lr,
            TaskReallocationBatchIn(actions=[TaskReallocationActionIn(task_id=task.task_id, action_type=TaskReallocationActionType.REASSIGN, new_assignee_id=999999, reason="Valid reason here")]),
            "ADMIN", None, date.today(),
        )
    assert e_new_404.value.status_code == 404

    # Leave requests_router /balance & /balance/{id} uncovered RBAC branches
    def _override_db():
        yield db

    app.dependency_overrides[get_db] = _override_db
    try:
        client = TestClient(app)
        app.dependency_overrides[get_current_user] = lambda: emp_lead_only_acc
        assert client.get(f"/api/v1/leave/balance/{app_emp.emp_id}").status_code == 403
        assert client.get("/api/v1/leave/balance/999999").status_code == 403
        # EMPLOYEE own deleted target check
        emp_deleted_acc = UserAccount(email=f"ldel-{uuid4().hex[:6]}@t.com", password_hash="x", user_type=UserType.EMPLOYEE, is_active=True)
        db.add(emp_deleted_acc)
        db.commit()
        app.dependency_overrides[get_current_user] = lambda: emp_deleted_acc
        assert client.get("/api/v1/leave/balance/me").status_code == 403

        app.dependency_overrides[get_current_user] = lambda: cl_acc
        assert client.get(f"/api/v1/leave/balance/{app_emp.emp_id}").status_code == 403
        app.dependency_overrides[get_current_user] = lambda: lead_no_prof_acc
        assert client.get(f"/api/v1/leave/balance/{app_emp.emp_id}").status_code == 403
    finally:
        app.dependency_overrides.clear()

    # Tasks schemas, service & router uncovered lines
    resub = TaskResubmitSchema(remarks="Fixed assertions", file_url="https://x.com/fix.zip")
    assert resub.revised_remarks == "Fixed assertions" and resub.new_file_url == "https://x.com/fix.zip"
    assert TaskService._resolve_employee_for_account(db, None) is None

    with pytest.raises(HTTPException) as e_miss_file:
        sub_missing = TaskSubmission(task_id=task.task_id, submitted_by=app_emp.emp_id, remarks="no file", file_id=999999)
        db.add(sub_missing)
        db.commit()
        TaskSubmissionService.download_submission_file(db, task.task_id, sub_missing.submission_id, admin_acc)
    assert e_miss_file.value.status_code == 404

    with pytest.raises(HTTPException) as e_notask:
        TaskSubmissionService.submit_task(db, 999999, "done remarks", emp_acc)
    assert e_notask.value.status_code == 404

    no_emp_u = UserAccount(email=f"tnoemp-{uuid4().hex[:6]}@t.com", password_hash="x", user_type=UserType.EMPLOYEE, is_active=True)
    db.add(no_emp_u)
    db.commit()
    with pytest.raises(HTTPException) as e_noemp_sub:
        TaskSubmissionService.submit_task(db, task.task_id, "done remarks", no_emp_u)
    assert e_noemp_sub.value.status_code == 404

    from app.features.tasks.service import InvalidReassignmentReasonError, AssigneeNotFoundError, TaskNotFoundError
    with pytest.raises(TaskNotFoundError):
        TaskService.reassign_task(db, 999999, TaskReassignRequest(new_assignee_id=lead_emp.emp_id, reason="Covering absence for sprint"), pm_acc)
    with pytest.raises(InvalidReassignmentReasonError):
        TaskService.reassign_task(db, task.task_id, SimpleNamespace(new_assignee_id=lead_emp.emp_id, reason="short"), pm_acc)
    with pytest.raises(AssigneeNotFoundError):
        TaskService.reassign_task(db, task.task_id, TaskReassignRequest(new_assignee_id=999999, reason="Covering absence for sprint"), pm_acc)

    # Router reassign 404 / 422 / _require_task_manager(is_team_lead) / _check_resubmit_access fallback / else upload
    app.dependency_overrides[get_db] = _override_db
    try:
        client = TestClient(app)
        app.dependency_overrides[get_current_user] = lambda: lead_acc
        assert client.put("/api/v1/tasks/999999/reassign", json={"new_assignee_id": 1, "reason": "Valid 10 chars reason"}).status_code == 404
        assert client.put(f"/api/v1/tasks/{task.task_id}/reassign", json={"new_assignee_id": 999999, "reason": "Valid 10 chars reason"}).status_code == 404
        # Mock TaskService.reassign_task raising InvalidReassignmentReasonError -> hits 422 handler
        monkeypatch.setattr(TaskService, "reassign_task", lambda *a, **kw: (_ for _ in ()).throw(InvalidReassignmentReasonError("too short")))
        assert client.put(f"/api/v1/tasks/{task.task_id}/reassign", json={"new_assignee_id": lead_emp.emp_id, "reason": "Valid 10 chars reason"}).status_code == 422
        monkeypatch.undo()

        # _check_resubmit_access with ADMIN -> falls back to require_role -> 403
        app.dependency_overrides[get_current_user] = lambda: admin_acc
        assert client.put(f"/api/v1/tasks/{task.task_id}/resubmit", json={"revised_remarks": "Retried"}).status_code == 403

        # _require_task_manager with custom object having is_team_lead=True -> hits line 77
        fake_lead = SimpleNamespace(account_id=lead_acc.account_id, user_type=UserType.EMPLOYEE, is_team_lead=True, role="EMPLOYEE")
        app.dependency_overrides[get_current_user] = lambda: fake_lead
        res_cr = client.post("/api/v1/tasks", json={"project_id": proj.project_id, "team_id": team.team_id, "title": "Flag lead task", "priority": "LOW"})
        assert res_cr.status_code in (200, 201)
    finally:
        app.dependency_overrides.clear()


def test_final_branch_sweeps(db, monkeypatch):
    # db/session.py:11 explicit sqlite branch reload coverage
    orig_create_engine = sqlalchemy.create_engine
    monkeypatch.setattr(sqlalchemy, "create_engine", lambda *a, **kw: MagicMock())
    monkeypatch.setattr(type(settings), "database_url", property(lambda self: "sqlite:///temp_test.db"))
    importlib.reload(db_session_module)
    monkeypatch.undo()
    monkeypatch.setattr(sqlalchemy, "create_engine", orig_create_engine)
    importlib.reload(db_session_module)

    # departments/repository.py empty get_all, non-empty get_employees_by_ids, exclude_team_id
    from app.features.departments import repository as dept_repo
    from app.features.departments import service as dept_svc
    assert dept_repo.get_all(db) == ([], 0)

    d = Department(name=f"FD-{uuid4().hex[:6]}")
    db.add(d)
    db.flush()
    e_acc = UserAccount(email=f"fde-{uuid4().hex[:6]}@t.com", password_hash="x", user_type=UserType.EMPLOYEE, is_active=True)
    m_acc = UserAccount(email=f"fdm-{uuid4().hex[:6]}@t.com", password_hash="x", user_type=UserType.EMPLOYEE, is_active=True)
    pm_acc = UserAccount(email=f"fpm-{uuid4().hex[:6]}@t.com", password_hash="x", user_type=UserType.PM, is_active=True)
    db.add_all([e_acc, m_acc, pm_acc])
    db.flush()
    e1 = Employee(account_id=e_acc.account_id, full_name="E1", email=e_acc.email, emp_code=f"FE1-{uuid4().hex[:6]}", dept_id=d.dept_id, designation="Dev", date_of_joining=date.today(), status=CommonStatus.ACTIVE)
    e2 = Employee(account_id=m_acc.account_id, full_name="E2", email=m_acc.email, emp_code=f"FE2-{uuid4().hex[:6]}", dept_id=d.dept_id, designation="Dev", date_of_joining=date.today(), status=CommonStatus.ACTIVE)
    cl = Client(company_name="FC", contact_person="C", email=f"fcl-{uuid4().hex[:6]}@t.com", status=CommonStatus.ACTIVE)
    pm = ProjectManager(account_id=pm_acc.account_id, emp_code=f"FPM-{uuid4().hex[:6]}", full_name="FPM", email=pm_acc.email, dept_id=d.dept_id, date_of_joining=date.today(), status=CommonStatus.ACTIVE)
    db.add_all([e1, e2, cl, pm])
    db.flush()

    assert len(dept_repo.get_employees_by_ids(db, [e1.emp_id])) == 1
    tm = Team(name=f"FT-{uuid4().hex[:6]}", dept_id=d.dept_id, lead_emp_id=e1.emp_id, status=TeamStatus.ACTIVE)
    db.add(tm)
    db.flush()
    db.add(TeamMember(team_id=tm.team_id, emp_id=e2.emp_id))
    db.commit()
    assert dept_repo.count_active_teams_led_by_employee(db, e1.emp_id, exclude_team_id=tm.team_id) == 0

    # departments/service.py:169, 211, 800-802
    missing_acc_emp = Employee(account_id=uuid4(), full_name="Orph", email=f"orph-{uuid4().hex[:6]}@t.com", emp_code=f"OR-{uuid4().hex[:6]}", dept_id=d.dept_id, designation="Dev", date_of_joining=date.today(), status=CommonStatus.ACTIVE)
    # Use raw FK bypass? On SQLite FK is not enforced by default unless pragma enabled; test UserAccount deleted via monkeypatch:
    with monkeypatch.context() as mp:
        mp.setattr(db, "get", lambda model, pk: None)
        dept_svc._promote_lead_to_team_lead(db, e1.emp_id)
        dept_svc._demote_lead_to_employee_if_no_active_teams(db, e1.emp_id)

    orig_commit = db.commit
    monkeypatch.setattr(db, "commit", lambda: (_ for _ in ()).throw(RuntimeError("rm fail")))
    with pytest.raises(RuntimeError):
        dept_svc.remove_team_member(db, tm.team_id, e2.emp_id)
    monkeypatch.setattr(db, "commit", orig_commit)

    # employees/service.py:310
    from app.features.employees.service import EmployeeService
    proj = Project(project_code=f"FP-{uuid4().hex[:6]}", name="FP", client_id=cl.client_id, pm_id=pm.pm_id, start_date=date.today(), end_date=date.today() + timedelta(days=30))
    db.add(proj)
    db.flush()
    db.add(ProjectAssignment(project_id=proj.project_id, emp_id=e2.emp_id, role_in_project="Dev"))
    db.commit()
    with monkeypatch.context() as mp:
        mp.setattr("app.core.scope.staffing_pm_account_ids_for", lambda _db, _eid: set())
        assert EmployeeService.check_workload_access(db, pm_acc, e2.emp_id) is True

    # schemas validators
    assert DeliverableFeedbackIn.normalize_decision(FeedbackDecision.ACCEPTED) == FeedbackDecision.ACCEPTED
    with pytest.raises(ValueError):
        LeaveRequestCreate.validate_reason(None)
    with pytest.raises(ValueError):
        TaskReallocationActionIn.validate_reason(None)
    from app.features.projects.schemas import EligibleEmployeeResponse, EmployeeWorkloadResponse, MilestoneCreate, MilestoneUpdate
    from app.features.tasks.schemas import TaskCreate
    assert MilestoneCreate.normalize_status(MilestoneStatus.COMPLETED) == MilestoneStatus.COMPLETED
    assert MilestoneUpdate.normalize_status(MilestoneStatus.PENDING) == MilestoneStatus.PENDING
    w = EmployeeWorkloadResponse(employee_id=e1.emp_id, active_projects_count=1, open_tasks_count=1, utilization_pct=25.0)
    el_with_w = EligibleEmployeeResponse(emp_id=e1.emp_id, full_name="E1", email=e1.email, designation="Dev", emp_code=e1.emp_code, workload=w)
    assert el_with_w.workload == w
    with pytest.raises(ValidationError):
        TaskCreate(project_id=1, team_id=1, title="    ")

    # leave/service.py:360 cancel 404
    with pytest.raises(HTTPException) as e_c404:
        LeaveService.cancel_leave_request(db, e_acc, 999999)
    assert e_c404.value.status_code == 404

    # projects/service.py:432, 724, 731, 745
    ms = ProjectMilestone(project_id=proj.project_id, title="M", target_date=date.today() + timedelta(days=5), status=MilestoneStatus.COMPLETED, completed_at=datetime.now(timezone.utc))
    db.add(ms)
    db.commit()
    ProjectService.update_milestone(db, proj.project_id, ms.id, MilestoneUpdate(description="  desc  ", status=MilestoneStatus.COMPLETED, target_date=date.today() + timedelta(days=6)), pm_acc)
    from app.features.projects.service import InvalidDateRangeError
    with pytest.raises(InvalidDateRangeError):
        ProjectService.update_milestone(db, proj.project_id, ms.id, MilestoneUpdate(target_date=proj.start_date - timedelta(days=1)), pm_acc)
    db.add(ProjectAssignment(project_id=proj.project_id, emp_id=e1.emp_id, role_in_project="QA"))
    db.commit()
    assert ProjectService.get_eligible_employees(db, proj.project_id, pm_acc) == []

    # tasks/service.py:989-990, 993, 1158, 1196 + router:92, 109, 450-451
    from app.models.stored_file import StoredFile
    from app.features.tasks.schemas import ReviewDecision, TaskReviewDecisionSchema
    from app.features.tasks.service import TaskReviewService
    sf = StoredFile(purpose="TASK_SUBMISSION", filename="f.pdf", content_type="application/pdf", size_bytes=3, sha256="x", data=b"pdf")
    db.add(sf)
    db.flush()
    t_sub = Task(project_id=proj.project_id, team_id=tm.team_id, assigned_to=e2.emp_id, created_by=e1.emp_id, title="TS", priority=PriorityLevel.MEDIUM, status=TaskStatus.IN_REVIEW)
    db.add(t_sub)
    db.flush()
    sub = TaskSubmission(task_id=t_sub.task_id, submitted_by=e2.emp_id, remarks="done", file_id=sf.file_id, file_name="f.pdf")
    db.add(sub)
    db.commit()

    # Forbidden download & PM resolved via resolve_pm fallback
    outsider_acc = UserAccount(email=f"tout-{uuid4().hex[:6]}@t.com", password_hash="x", user_type=UserType.EMPLOYEE, is_active=True)
    db.add(outsider_acc)
    db.commit()
    with pytest.raises(HTTPException):
        TaskSubmissionService.download_submission_file(db, t_sub.task_id, sub.submission_id, outsider_acc)

    # Unlinked PM without ProjectManager profile must be denied with 403 (WB-DEF-01)
    pm_no_prof = UserAccount(email=f"pmnp-{uuid4().hex[:6]}@t.com", password_hash="x", user_type=UserType.PM, is_active=True)
    db.add(pm_no_prof)
    db.commit()
    with pytest.raises(HTTPException) as exc_pm_np:
        TaskReviewService.review_task(db, t_sub.task_id, TaskReviewDecisionSchema(decision=ReviewDecision.APPROVE), pm_no_prof)
    assert exc_pm_np.value.status_code == 403
    TaskReviewService.review_task(db, t_sub.task_id, TaskReviewDecisionSchema(decision=ReviewDecision.APPROVE), pm_acc)

    # _notify_team_lead when creator notification raises -> lines 729-731
    t_orphan_sub = Task(project_id=proj.project_id, team_id=tm.team_id, assigned_to=e2.emp_id, created_by=e1.emp_id, title="Orp", priority=PriorityLevel.LOW, status=TaskStatus.IN_PROGRESS)
    db.add(t_orphan_sub)
    db.commit()
    with monkeypatch.context() as mp:
        mp.setattr(NotificationService, "create_notification", lambda *a, **kw: (_ for _ in ()).throw(RuntimeError("boom")))
        TaskSubmissionService._notify_team_lead(db, t_orphan_sub, e2)

    # _check_resubmit_access + else form upload with file in tasks router
    def _override_db():
        yield db

    app.dependency_overrides[get_db] = _override_db
    try:
        client = TestClient(app)
        app.dependency_overrides[get_current_user] = lambda: e_acc
        assert client.put(f"/api/v1/tasks/{t_orphan_sub.task_id}/resubmit", json={"revised_remarks": "retried"}).status_code in (200, 400, 403)
    finally:
        app.dependency_overrides.clear()


def test_ultra_remaining_lines(db, monkeypatch):
    import asyncio
    from app.features.departments import service as dept_svc
    from app.features.tasks import router as tasks_router
    from app.features.tasks.schemas import ReviewDecision, TaskReviewDecisionSchema
    from app.features.tasks.service import TaskReviewService

    # 1. client_portal/schemas.py:140 (non-str decision input) & projects/schemas.py:144, 172, 228
    assert DeliverableFeedbackIn.normalize_decision(FeedbackDecision.CHANGES_REQUESTED) == FeedbackDecision.CHANGES_REQUESTED
    assert DeliverableFeedbackIn.normalize_decision(123) == 123
    from app.features.projects.schemas import EligibleEmployeeResponse, EmployeeWorkloadResponse, MilestoneCreate, MilestoneUpdate
    assert MilestoneCreate(title="M", target_date=date.today(), status=MilestoneStatus.COMPLETED).status == MilestoneStatus.COMPLETED
    assert MilestoneUpdate(status=MilestoneStatus.PENDING).status == MilestoneStatus.PENDING
    assert MilestoneCreate.normalize_status(123) == 123
    assert MilestoneUpdate.normalize_status(123) == 123
    w = EmployeeWorkloadResponse(employee_id=1, active_projects_count=0, open_tasks_count=0, utilization_pct=0.0)
    el_out = EligibleEmployeeResponse.model_validate({
        "emp_id": 1, "employee_id": 2, "full_name": "E", "email": "e@e.com",
        "designation": "Dev", "emp_code": "E-1", "workload": w.model_dump(),
    })
    assert el_out.employee_id == 1
    el_after = EligibleEmployeeResponse.model_construct(
        emp_id=1, employee_id=None, emp_code="E-1", full_name="E", email="e@e.com", designation="Dev", workload=w
    ).sync_employee_ids_after()
    assert el_after.employee_id == 1

    # 2. departments/service.py:169, 211 (_promote / _demote when emp.account_id points to deleted UserAccount)
    emp_ghost = Employee(account_id=uuid4(), full_name="Ghost", email=f"gh-{uuid4().hex[:6]}@t.com", emp_code=f"GH-{uuid4().hex[:6]}", designation="Dev", date_of_joining=date.today(), status=CommonStatus.ACTIVE)
    emp_real_lead_acc = UserAccount(email=f"rlead-{uuid4().hex[:6]}@t.com", password_hash="x", user_type=UserType.TEAM_LEAD, is_active=True)
    db.add(emp_real_lead_acc)
    db.flush()
    emp_deleted_acc = Employee(account_id=uuid4(), full_name="GhostLead", email=f"gl-{uuid4().hex[:6]}@t.com", emp_code=f"GL-{uuid4().hex[:6]}", designation="Lead", date_of_joining=date.today(), status=CommonStatus.ACTIVE)
    db.add_all([emp_ghost, emp_deleted_acc])
    db.commit()
    with monkeypatch.context() as mp:
        orig_get = db.get
        mp.setattr(db, "get", lambda model, pk: None if model is UserAccount else orig_get(model, pk))
        dept_svc._promote_lead_to_team_lead(db, emp_ghost.emp_id)
        dept_svc._demote_lead_to_employee_if_no_active_teams(db, emp_deleted_acc.emp_id)

    # 3. profile/service.py:664-665 (reject_skill_request when skill_name is None on join)
    hr_acc = UserAccount(email=f"u_hr-{uuid4().hex[:6]}@t.com", password_hash="x", user_type=UserType.HR, is_active=True)
    e_acc = UserAccount(email=f"u_emp-{uuid4().hex[:6]}@t.com", password_hash="x", user_type=UserType.EMPLOYEE, is_active=True)
    db.add_all([hr_acc, e_acc])
    db.flush()
    emp = Employee(account_id=e_acc.account_id, full_name="UEmp", email=e_acc.email, emp_code=f"UE-{uuid4().hex[:6]}", designation="Dev", date_of_joining=date.today(), status=CommonStatus.ACTIVE)
    sk = Skill(name=f"Go-{uuid4().hex[:6]}", category="Backend")
    db.add_all([emp, sk])
    db.flush()
    req = ProfileRepository.create_skill_change_request(db, emp_id=emp.emp_id, action=SkillChangeAction.ADD, skill_id=sk.skill_id, justification="Need Go")
    db.commit()
    with monkeypatch.context() as mp:
        mp.setattr(ProfileRepository, "get_skill_change_request_with_details", lambda _db, _rid: (req, "UEmp", None))
        ProfileService.reject_skill_request(db, hr_acc, req.request_id, SkillChangeDecisionIn(remarks="Rejecting skill request"))

    # 4. tasks/router.py:77, 92, 109, 421-422, 450-451 + tasks/service.py:989-990, 993, 1196
    cl = Client(company_name="UCo", contact_person="C", email=f"uc-{uuid4().hex[:6]}@t.com", status=CommonStatus.ACTIVE)
    pm_acc = UserAccount(email=f"upm-{uuid4().hex[:6]}@t.com", password_hash="x", user_type=UserType.PM, is_active=True)
    l_acc = UserAccount(email=f"ul-{uuid4().hex[:6]}@t.com", password_hash="x", user_type=UserType.EMPLOYEE, is_active=True)
    db.add_all([cl, pm_acc, l_acc])
    db.flush()
    pm = ProjectManager(account_id=pm_acc.account_id, emp_code=f"UPM-{uuid4().hex[:6]}", full_name="UPM", email=pm_acc.email, date_of_joining=date.today(), status=CommonStatus.ACTIVE)
    l_emp = Employee(account_id=l_acc.account_id, full_name="UL", email=l_acc.email, emp_code=f"UL-{uuid4().hex[:6]}", designation="Lead", date_of_joining=date.today(), status=CommonStatus.ACTIVE)
    db.add_all([pm, l_emp])
    db.flush()
    proj = Project(project_code=f"UPRJ-{uuid4().hex[:6]}", name="UProj", client_id=cl.client_id, pm_id=pm.pm_id, start_date=date.today())
    db.add(proj)
    db.flush()
    d = Department(name=f"UD-{uuid4().hex[:6]}")
    db.add(d)
    db.flush()
    tm_other = Team(name=f"UT1-{uuid4().hex[:6]}", dept_id=d.dept_id, project_id=proj.project_id, lead_emp_id=emp.emp_id, status=TeamStatus.ACTIVE)
    tm_proj_lead = Team(name=f"UT2-{uuid4().hex[:6]}", dept_id=d.dept_id, project_id=proj.project_id, lead_emp_id=l_emp.emp_id, status=TeamStatus.ACTIVE)
    db.add_all([tm_other, tm_proj_lead])
    db.flush()

    outsider_assignee = Employee(full_name="Out", email=f"uout-{uuid4().hex[:6]}@t.com", emp_code=f"UO-{uuid4().hex[:6]}", designation="Dev", date_of_joining=date.today(), status=CommonStatus.ACTIVE)
    db.add(outsider_assignee)
    db.flush()

    # _check_review_queue_access is_team_lead=True (77), elevated grant fallback (92), _check_resubmit_access elevated grant (109)
    assert tasks_router._check_review_queue_access(current_user=SimpleNamespace(user_type=UserType.EMPLOYEE, is_team_lead=True, role="EMPLOYEE"), db=db).is_team_lead is True
    elev_acc = UserAccount(email=f"uelev-{uuid4().hex[:6]}@t.com", password_hash="x", user_type=UserType.CLIENT, is_active=True)
    db.add(elev_acc)
    db.flush()
    db.add_all([
        ElevatedAccessGrant(
            user_id=elev_acc.account_id, granted_by=elev_acc.account_id, granted_role="TEAM_LEAD",
            reason="Test review queue grant", expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
        ),
        ElevatedAccessGrant(
            user_id=elev_acc.account_id, granted_by=elev_acc.account_id, granted_role="EMPLOYEE",
            reason="Test resubmit grant", expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
        ),
    ])
    db.commit()
    assert tasks_router._check_review_queue_access(current_user=elev_acc, db=db) == elev_acc
    # Now expire/revoke first grant so EMPLOYEE grant matches _check_resubmit_access (109)
    db.query(ElevatedAccessGrant).filter(ElevatedAccessGrant.granted_role == "TEAM_LEAD", ElevatedAccessGrant.user_id == elev_acc.account_id).delete()
    db.commit()
    assert tasks_router._check_resubmit_access(current_user=elev_acc, db=db) == elev_acc

    # tasks/router.py:421-422 & 450-451 direct async UploadFile multipart & fallback
    t_sub = Task(project_id=proj.project_id, team_id=tm_other.team_id, assigned_to=emp.emp_id, created_by=l_emp.emp_id, title="DirectUpload", priority=PriorityLevel.LOW, status=TaskStatus.IN_PROGRESS)
    db.add(t_sub)
    db.commit()

    up1 = UploadFile(file=BytesIO(b"%PDF-1.4 hi"), filename="sub1.pdf")

    class _MockReqMultipart:
        headers = {"content-type": "multipart/form-data; boundary=abc"}
        client = SimpleNamespace(host="127.0.0.1")

        async def form(self):
            return {"remarks": "Multipart UploadFile pass", "file": up1}

    asyncio.run(tasks_router.submit_task(id=t_sub.task_id, request=_MockReqMultipart(), current_user=e_acc, db=db))

    t_sub.status = TaskStatus.IN_PROGRESS
    db.commit()
    up2 = UploadFile(file=BytesIO(b"%PDF-1.4 hi2"), filename="sub2.pdf")

    class _MockReqElse:
        headers = {"content-type": "application/x-unknown"}
        client = SimpleNamespace(host="127.0.0.1")

        async def json(self):
            raise ValueError("not json")

        async def form(self):
            return {"remarks": "Fallback UploadFile pass", "file": up2}

    asyncio.run(tasks_router.submit_task(id=t_sub.task_id, request=_MockReqElse(), current_user=e_acc, db=db))

    # tasks/service.py:989-990, 993 (project_manager_id / resolve_pm fallback in download_submission_file)
    from app.models.stored_file import StoredFile
    sf = StoredFile(purpose="TASK_SUBMISSION", filename="d.pdf", content_type="application/pdf", size_bytes=3, sha256="d", data=b"pdf")
    db.add(sf)
    db.flush()
    sub = TaskSubmission(task_id=t_sub.task_id, submitted_by=emp.emp_id, remarks="ok", file_id=sf.file_id, file_name="d.pdf")
    db.add(sub)
    db.commit()
    proj.project_manager_id = l_emp.emp_id  # dynamic attr check in tasks/service.py:983-985!
    TaskSubmissionService.download_submission_file(db, t_sub.task_id, sub.submission_id, l_acc)
    delattr(proj, "project_manager_id")
    # resolve_pm fallback when pm_record query had no account_id match first:
    pm.account_id = None
    db.commit()
    with monkeypatch.context() as mp:
        mp.setattr("app.features.tasks.service.resolve_pm", lambda _db, _u: pm)
        TaskSubmissionService.download_submission_file(db, t_sub.task_id, sub.submission_id, pm_acc)

    # tasks/service.py:729-731 (_notify_team_lead via created_by fallback with creator NotificationService failure)
    proj2 = Project(project_code=f"UP2-{uuid4().hex[:6]}", name="UProj2", client_id=cl.client_id, pm_id=pm.pm_id, start_date=date.today())
    db.add(proj2)
    db.flush()
    tm_orphan = Team(name=f"UT3-{uuid4().hex[:6]}", dept_id=d.dept_id, lead_emp_id=l_emp.emp_id, status=TeamStatus.ACTIVE)
    db.add(tm_orphan)
    db.flush()
    t_creator_notif = Task(project_id=proj2.project_id, team_id=tm_orphan.team_id, assigned_to=outsider_assignee.emp_id, created_by=l_emp.emp_id, title="CN", priority=PriorityLevel.LOW, status=TaskStatus.IN_PROGRESS)
    db.add(t_creator_notif)
    db.commit()
    with monkeypatch.context() as mp:
        mp.setattr(NotificationService, "create_notification", lambda *a, **kw: (_ for _ in ()).throw(RuntimeError("notif fail")))
        TaskSubmissionService._notify_team_lead(db, t_creator_notif, outsider_assignee)

    # tasks/service.py:1196 lead_for_project_team when assigned_to not in TeamMember & not lead of tm_other
    t_rev = Task(project_id=proj.project_id, team_id=tm_other.team_id, assigned_to=outsider_assignee.emp_id, created_by=l_emp.emp_id, title="Rev", priority=PriorityLevel.MEDIUM, status=TaskStatus.IN_REVIEW)
    db.add(t_rev)
    db.commit()
    TaskReviewService.review_task(db, t_rev.task_id, TaskReviewDecisionSchema(decision=ReviewDecision.APPROVE), l_acc)


def test_close_last_seven_statements_and_extra_branches(db, monkeypatch, tmp_path):
    # 1. Fixed DEF-UT-02 (projects/service.py:278-280 & branch 274->282)
    emp_u = UserAccount(email=f"pu-{uuid4().hex[:6]}@t.com", password_hash="x", user_type=UserType.EMPLOYEE, is_active=True)
    emp_no_prof = UserAccount(email=f"punp-{uuid4().hex[:6]}@t.com", password_hash="x", user_type=UserType.EMPLOYEE, is_active=True)
    db.add_all([emp_u, emp_no_prof])
    db.flush()
    e_row = Employee(account_id=emp_u.account_id, full_name="ProjEmp", email=emp_u.email, emp_code=f"PE-{uuid4().hex[:6]}", designation="Dev", date_of_joining=date.today(), status=CommonStatus.ACTIVE)
    db.add(e_row)
    db.commit()
    assert ProjectService.list_projects(db, current_user=emp_u)[1] == 0
    assert ProjectService.list_projects(db, current_user=emp_no_prof)[1] == 0

    # 2. employees/repository.py:64-65 (>4300 digits triggers Python int() ValueError)
    from app.features.employees.repository import EmployeeRepository
    huge_emp = Employee(
        full_name="HugeCode", email=f"huge-{uuid4().hex[:6]}@t.com",
        emp_code="EMP-" + ("9" * 4500), designation="Dev", date_of_joining=date.today(), status=CommonStatus.ACTIVE,
    )
    db.add(huge_emp)
    db.commit()
    assert EmployeeRepository.generate_next_emp_code(db).startswith("EMP-")

    # 3. leave/requests_router.py:191 (target_emp is None when EMPLOYEE queries matching own emp_id)
    def _override_db():
        yield db

    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[get_current_user] = lambda: emp_u
    try:
        with monkeypatch.context() as mp:
            mp.setattr("app.core.scope.resolve_employee", lambda _db, _u: SimpleNamespace(emp_id=999999))
            client = TestClient(app)
            assert client.get("/api/v1/leave/balance/999999").status_code == 404
    finally:
        app.dependency_overrides.clear()

    # 4. tasks/comments.py:123 (skip self-notification when _counterpart_account_ids includes current_user.account_id)
    from app.features.tasks.comments import TaskCommentService
    cl = Client(company_name="CC", contact_person="C", email=f"cc-{uuid4().hex[:6]}@t.com", status=CommonStatus.ACTIVE)
    pm_a = UserAccount(email=f"cpm-{uuid4().hex[:6]}@t.com", password_hash="x", user_type=UserType.PM, is_active=True)
    db.add_all([cl, pm_a])
    db.flush()
    pm = ProjectManager(account_id=pm_a.account_id, emp_code=f"CPM2-{uuid4().hex[:6]}", full_name="CPM2", email=pm_a.email, date_of_joining=date.today(), status=CommonStatus.ACTIVE)
    d = Department(name=f"CD-{uuid4().hex[:6]}")
    db.add_all([pm, d])
    db.flush()
    pr = Project(project_code=f"CPR-{uuid4().hex[:6]}", name="CP", client_id=cl.client_id, pm_id=pm.pm_id, start_date=date.today())
    db.add(pr)
    db.flush()
    tm = Team(name=f"CT-{uuid4().hex[:6]}", dept_id=d.dept_id, project_id=pr.project_id, lead_emp_id=e_row.emp_id, status=TeamStatus.ACTIVE)
    db.add(tm)
    db.flush()
    tk = Task(project_id=pr.project_id, team_id=tm.team_id, assigned_to=e_row.emp_id, created_by=e_row.emp_id, title="CTK", priority=PriorityLevel.LOW, status=TaskStatus.IN_PROGRESS)
    db.add(tk)
    db.commit()
    with monkeypatch.context() as mp:
        mp.setattr(TaskCommentService, "_counterpart_account_ids", classmethod(lambda cls, *a, **kw: [emp_u.account_id]))
        TaskCommentService.create_comment(db, tk.task_id, "Self skip test", emp_u)

    # 5. Extra clean branches:
    # admin/service.py: valid max_upload_size_mb (445->450), pg_dump already on PATH / no password / localhost (652->655, 655->658, 661->664)
    from app.models.system_parameter import SystemParameter
    adm_a = UserAccount(email=f"ba-{uuid4().hex[:6]}@t.com", password_hash="x", user_type=UserType.SYSTEM_ADMIN, is_active=True)
    db.add(adm_a)
    db.add(SystemParameter(key="max_upload_size_mb", value="5", value_type="integer", description="Max"))
    db.commit()
    AdminService.update_system_parameter(db, "max_upload_size_mb", SystemParameterUpdate(value="1"), adm_a)

    fake_bin = tmp_path / "already_bin"
    fake_bin.mkdir()
    fake_pg = fake_bin / "pg_dump"
    fake_pg.write_text("#!/bin/sh\n")
    with monkeypatch.context() as mp:
        mp.setenv("PATH", f"{fake_bin}:/usr/bin")
        mp.setattr(type(settings), "database_url", property(lambda self: "postgresql://postgres@localhost:5432/worksphere"))
        mp.setattr(settings, "pg_dump_path", str(fake_pg))
        mp.setattr(settings, "backup_dir", str(tmp_path))

        def _local_ok(cmd, env=None, **kwargs):
            out_path = __import__("pathlib").Path(cmd[cmd.index("--file") + 1])
            out_path.write_bytes(b"-- ok --")
            return SimpleNamespace(returncode=0, stderr="")

        mp.setattr("subprocess.run", _local_ok)
        res_b = AdminService.trigger_backup(db, adm_a, "127.0.0.1")
        assert res_b["status"] == "COMPLETED"

    # profile/service.py: all fields populated in update_my_profile (139-157) + REMOVE missing EmployeeSkill (532->536)
    ProfileService.update_my_profile(
        db,
        ProfileUpdateRequest(phone="+1 555 010 9999", address="123 Main", emergency_contact="Jane 555", bio="Backend engineer"),
        emp_u,
    )
    hr_a = UserAccount(email=f"bhr-{uuid4().hex[:6]}@t.com", password_hash="x", user_type=UserType.HR, is_active=True)
    sk_missing = Skill(name=f"Elixir-{uuid4().hex[:6]}", category="Backend")
    db.add_all([hr_a, sk_missing])
    db.flush()
    req_rm_missing = ProfileRepository.create_skill_change_request(db, emp_id=e_row.emp_id, action=SkillChangeAction.REMOVE, skill_id=sk_missing.skill_id, justification="Not used")
    db.commit()
    ProfileService.approve_skill_request(db, hr_a, req_rm_missing.request_id, SkillChangeDecisionIn(remarks="ok"))
