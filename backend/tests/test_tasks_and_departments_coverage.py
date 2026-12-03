"""Targeted unit and API tests closing remaining branches in tasks and departments modules."""

from datetime import date, timedelta
from types import SimpleNamespace
from unittest.mock import MagicMock
from uuid import uuid4

import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.deps import get_current_user
from app.db.base import Base
from app.db.session import get_db
from app.features.departments import repository as dept_repo
from app.features.departments import service as dept_service
from app.features.departments.schemas import (
    DepartmentCreate,
    DepartmentTeamCreate,
    DepartmentTeamMemberAdd,
    DepartmentTeamUpdate,
    DepartmentUpdate,
)
from app.features.notifications.service import NotificationService
from app.features.tasks.comments import TaskCommentService
from app.features.tasks.repository import TaskRepository
from app.features.tasks.schemas import (
    ReviewDecision,
    TaskCreate,
    TaskProgressUpdateSchema,
    TaskReviewDecisionSchema,
)
from app.features.tasks.service import TaskProgressService, TaskReviewService, TaskService, TaskSubmissionService
from app.main import app
from app.models.client import Client
from app.models.department import Department
from app.models.employee import Employee
from app.models.enums import CommonStatus, MilestoneStatus, PriorityLevel, TaskStatus, TeamStatus, UserType
from app.models.milestone import ProjectMilestone
from app.models.project import Project
from app.models.project_manager import ProjectManager
from app.models.stored_file import StoredFile
from app.models.task import Task, TaskSubmission
from app.models.team import Team, TeamMember
from app.models.user_account import UserAccount
from fastapi.testclient import TestClient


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


def _seed_task_world(db):
    dept = Department(name=f"Dept-{uuid4().hex[:6]}")
    db.add(dept)
    db.flush()

    client_acc = UserAccount(email=f"c-{uuid4().hex[:6]}@t.com", password_hash="x", user_type=UserType.CLIENT, is_active=True)
    pm_acc = UserAccount(email=f"pm-{uuid4().hex[:6]}@t.com", password_hash="x", user_type=UserType.PM, is_active=True)
    lead_acc = UserAccount(email=f"lead-{uuid4().hex[:6]}@t.com", password_hash="x", user_type=UserType.TEAM_LEAD, is_active=True)
    emp_acc = UserAccount(email=f"emp-{uuid4().hex[:6]}@t.com", password_hash="x", user_type=UserType.EMPLOYEE, is_active=True)
    other_emp_acc = UserAccount(email=f"other-{uuid4().hex[:6]}@t.com", password_hash="x", user_type=UserType.EMPLOYEE, is_active=True)
    admin_acc = UserAccount(email=f"adm-{uuid4().hex[:6]}@t.com", password_hash="x", user_type=UserType.ADMIN, is_active=True)
    db.add_all([client_acc, pm_acc, lead_acc, emp_acc, other_emp_acc, admin_acc])
    db.flush()

    client = Client(account_id=client_acc.account_id, company_name="Acme", contact_person="Client", email=client_acc.email, status=CommonStatus.ACTIVE)
    pm = ProjectManager(account_id=pm_acc.account_id, emp_code=f"PM-{uuid4().hex[:6]}", full_name="PM", email=pm_acc.email, dept_id=dept.dept_id, date_of_joining=date.today(), status=CommonStatus.ACTIVE)
    lead_emp = Employee(account_id=lead_acc.account_id, full_name="Lead", email=lead_acc.email, emp_code=f"L-{uuid4().hex[:6]}", dept_id=dept.dept_id, designation="Tech Lead", date_of_joining=date.today(), status=CommonStatus.ACTIVE)
    assignee_emp = Employee(account_id=emp_acc.account_id, full_name="Emp", email=emp_acc.email, emp_code=f"E-{uuid4().hex[:6]}", dept_id=dept.dept_id, designation="Developer", date_of_joining=date.today(), status=CommonStatus.ACTIVE)
    outsider_emp = Employee(account_id=other_emp_acc.account_id, full_name="Outsider", email=other_emp_acc.email, emp_code=f"O-{uuid4().hex[:6]}", dept_id=dept.dept_id, designation="Developer", date_of_joining=date.today(), status=CommonStatus.ACTIVE)
    db.add_all([client, pm, lead_emp, assignee_emp, outsider_emp])
    db.flush()

    project = Project(
        project_code=f"PRJ-{uuid4().hex[:6]}",
        name="Proj",
        client_id=client.client_id,
        pm_id=pm.pm_id,
        start_date=date.today(),
    )
    db.add(project)
    db.flush()

    milestone = ProjectMilestone(project_id=project.project_id, title="MS1", target_date=date.today() + timedelta(days=10), status=MilestoneStatus.PENDING)
    db.add(milestone)
    db.flush()

    team = Team(name=f"Team-{uuid4().hex[:6]}", dept_id=dept.dept_id, project_id=project.project_id, lead_emp_id=lead_emp.emp_id, status=TeamStatus.ACTIVE)
    db.add(team)
    db.flush()

    db.add_all([
        TeamMember(team_id=team.team_id, emp_id=lead_emp.emp_id),
        TeamMember(team_id=team.team_id, emp_id=assignee_emp.emp_id),
    ])
    db.flush()

    task = Task(
        project_id=project.project_id,
        team_id=team.team_id,
        milestone_id=milestone.id,
        assigned_to=assignee_emp.emp_id,
        created_by=lead_emp.emp_id,
        title="Task 1",
        priority=PriorityLevel.MEDIUM,
        status=TaskStatus.IN_PROGRESS,
        progress_pct=20,
    )
    db.add(task)
    db.commit()
    return {
        "dept": dept,
        "pm_acc": pm_acc,
        "pm": pm,
        "lead_acc": lead_acc,
        "lead_emp": lead_emp,
        "emp_acc": emp_acc,
        "assignee_emp": assignee_emp,
        "other_emp_acc": other_emp_acc,
        "outsider_emp": outsider_emp,
        "admin_acc": admin_acc,
        "project": project,
        "milestone": milestone,
        "team": team,
        "task": task,
    }


def test_tasks_router_submit_content_types_and_guards(db):
    data = _seed_task_world(db)

    def _override_db():
        yield db

    app.dependency_overrides[get_db] = _override_db
    try:
        # 1. Multipart upload with UploadFile + fallback role check via EMPLOYEE who leads a team
        app.dependency_overrides[get_current_user] = lambda: data["emp_acc"]
        client = TestClient(app)

        res_multi = client.post(
            f"/api/v1/tasks/{data['task'].task_id}/submit",
            data={"remarks": "Completed work submission"},
            files={"file": ("deliverable.pdf", b"%PDF-1.4 hello artifact", "application/pdf")},
        )
        assert res_multi.status_code in (200, 201)

        # 2. Invalid JSON with explicit application/json header -> 400
        res_bad_json = client.post(
            f"/api/v1/tasks/{data['task'].task_id}/submit",
            content=b"{not-valid-json",
            headers={"Content-Type": "application/json"},
        )
        assert res_bad_json.status_code == 400

        # 3. Unknown Content-Type falling into else -> json or form parse
        data["task"].status = TaskStatus.IN_PROGRESS
        db.commit()
        res_text_json = client.post(
            f"/api/v1/tasks/{data['task'].task_id}/submit",
            content=b'{"remarks": "Submitted with text/plain header"}',
            headers={"Content-Type": "text/plain"},
        )
        assert res_text_json.status_code in (200, 201)

        # 4. _require_task_manager branch: regular EMPLOYEE (non-lead) -> 403
        app.dependency_overrides[get_current_user] = lambda: data["other_emp_acc"]
        res_forbidden = client.post(
            "/api/v1/tasks",
            json={
                "project_id": data["project"].project_id,
                "team_id": data["team"].team_id,
                "title": "Should fail",
                "priority": "MEDIUM",
            },
        )
        assert res_forbidden.status_code == 403
    finally:
        app.dependency_overrides.clear()


def test_task_service_remaining_branches_and_fallbacks(db, monkeypatch):
    data = _seed_task_world(db)
    task = data["task"]

    # _resolve_employee_and_team with valid UUID string and invalid string
    emp_id, team_id = TaskService._resolve_employee_and_team(
        db, SimpleNamespace(account_id=str(data["emp_acc"].account_id), emp_id=None, team_id=None)
    )
    assert emp_id == data["assignee_emp"].emp_id
    assert team_id == data["team"].team_id

    monkeypatch.setattr(TaskRepository, "get_employee_by_account_id", lambda _db, _aid: None)
    bad_emp, bad_team = TaskService._resolve_employee_and_team(
        db, SimpleNamespace(account_id="not-a-uuid", emp_id=None, team_id=None)
    )
    assert bad_emp is None and bad_team is None
    monkeypatch.undo()

    # TaskService._notify_team_lead fallback (task.team_id=None) & exception handling
    task_no_team_ns = SimpleNamespace(
        task_id=task.task_id,
        project_id=data["project"].project_id,
        team_id=None,
        assigned_to=data["assignee_emp"].emp_id,
        created_by=data["lead_emp"].emp_id,
        title="Fallback task",
    )
    TaskService._notify_team_lead(db, task_no_team_ns)

    monkeypatch.setattr(NotificationService, "create_notification", lambda *a, **kw: (_ for _ in ()).throw(RuntimeError("notif fail")))
    TaskService._notify_team_lead(db, task_no_team_ns)
    TaskSubmissionService._notify_team_lead(db, task, data["assignee_emp"])
    monkeypatch.undo()

    # TaskSubmissionService._notify_team_lead: submitter not in TeamMember -> falls back to project team lead, then creator
    no_team_task = Task(
        project_id=data["project"].project_id,
        team_id=data["team"].team_id,
        assigned_to=data["outsider_emp"].emp_id,
        created_by=data["lead_emp"].emp_id,
        title="No member task",
        priority=PriorityLevel.LOW,
        status=TaskStatus.IN_PROGRESS,
    )
    db.add(no_team_task)
    db.commit()
    TaskSubmissionService._notify_team_lead(db, no_team_task, data["outsider_emp"])

    # create_task validation errors: due_date < start_date, missing assignee, non-member assignee
    with pytest.raises(HTTPException) as e_dates:
        TaskService.create_task(
            db,
            TaskCreate(
                project_id=data["project"].project_id,
                team_id=data["team"].team_id,
                title="Bad dates",
                priority=PriorityLevel.LOW,
                start_date=date(2026, 5, 10),
                due_date=date(2026, 5, 1),
            ),
            data["pm_acc"],
        )
    assert e_dates.value.status_code == 400

    with pytest.raises(HTTPException) as e_no_emp:
        TaskService.create_task(
            db,
            TaskCreate(
                project_id=data["project"].project_id,
                team_id=data["team"].team_id,
                assigned_to=999999,
                title="Missing emp",
                priority=PriorityLevel.LOW,
            ),
            data["pm_acc"],
        )
    assert e_no_emp.value.status_code == 404

    with pytest.raises(HTTPException) as e_not_member:
        TaskService.create_task(
            db,
            TaskCreate(
                project_id=data["project"].project_id,
                team_id=data["team"].team_id,
                assigned_to=data["outsider_emp"].emp_id,
                title="Outsider",
                priority=PriorityLevel.LOW,
            ),
            data["pm_acc"],
        )
    assert e_not_member.value.status_code == 400

    with pytest.raises(HTTPException) as e_list_proj:
        TaskService.list_project_tasks(db, 999999)
    assert e_list_proj.value.status_code == 404

    # get_task_submissions errors
    with pytest.raises(HTTPException):
        TaskSubmissionService.get_task_submissions(db, 999999, data["emp_acc"])

    no_emp_user = UserAccount(email=f"noemp-{uuid4().hex[:6]}@t.com", password_hash="x", user_type=UserType.EMPLOYEE, is_active=True)
    db.add(no_emp_user)
    db.commit()
    with pytest.raises(HTTPException) as e_no_prof:
        TaskSubmissionService.get_task_submissions(db, task.task_id, no_emp_user)
    # No employee profile means no link to the task, so it's a 403 (E-10).
    assert e_no_prof.value.status_code == 403

    with pytest.raises(HTTPException) as e_forbidden_subs:
        TaskSubmissionService.get_task_submissions(db, task.task_id, data["other_emp_acc"])
    assert e_forbidden_subs.value.status_code == 403

    # download_submission_file 404 + email-matched PM fallback
    with pytest.raises(HTTPException):
        TaskSubmissionService.download_submission_file(db, 999999, 1, data["admin_acc"])

    stored = StoredFile(purpose="TASK_SUBMISSION", filename="doc.txt", content_type="text/plain", size_bytes=3, sha256="abc", data=b"abc")
    db.add(stored)
    db.flush()
    sub = TaskSubmission(task_id=task.task_id, submitted_by=data["assignee_emp"].emp_id, remarks="ok", file_id=stored.file_id, file_name="doc.txt")
    db.add(sub)
    db.commit()

    # PM matched by employee email when pm_record.account_id differs
    alt_pm_acc = UserAccount(email=f"altpm-{uuid4().hex[:6]}@t.com", password_hash="x", user_type=UserType.PM, is_active=True)
    db.add(alt_pm_acc)
    db.flush()
    pm_emp = Employee(account_id=alt_pm_acc.account_id, full_name="AltPM", email=data["pm"].email, emp_code=f"P-{uuid4().hex[:6]}", designation="PM", date_of_joining=date.today(), status=CommonStatus.ACTIVE)
    data["pm"].account_id = None
    db.add(pm_emp)
    db.commit()
    resp = TaskSubmissionService.download_submission_file(db, task.task_id, sub.submission_id, alt_pm_acc)
    assert resp.status_code == 200

    # update_progress error paths & NotificationService failure catch
    with pytest.raises(HTTPException):
        TaskProgressService.update_progress(db, 999999, TaskProgressUpdateSchema(progress_pct=50, status="IN_PROGRESS"), data["emp_acc"])
    with pytest.raises(HTTPException):
        TaskProgressService.update_progress(db, task.task_id, TaskProgressUpdateSchema(progress_pct=50, status="IN_PROGRESS"), no_emp_user)
    with pytest.raises(HTTPException):
        TaskProgressService.update_progress(db, task.task_id, TaskProgressUpdateSchema(progress_pct=100, status="IN_PROGRESS"), data["emp_acc"])

    bad_pct_payload = SimpleNamespace(progress_pct=150, status="IN_PROGRESS", blocker_reason=None)
    with pytest.raises(HTTPException):
        TaskProgressService.update_progress(db, task.task_id, bad_pct_payload, data["emp_acc"])

    bad_status_payload = SimpleNamespace(progress_pct=50, status="UNKNOWN", blocker_reason=None)
    with pytest.raises(HTTPException):
        TaskProgressService.update_progress(db, task.task_id, bad_status_payload, data["emp_acc"])

    missing_blocker = SimpleNamespace(progress_pct=50, status="BLOCKED", blocker_reason="x")
    with pytest.raises(HTTPException) as e_blk:
        TaskProgressService.update_progress(db, task.task_id, missing_blocker, data["emp_acc"])
    assert e_blk.value.status_code == 422

    # Notification exception in update_progress(BLOCKED)
    monkeypatch.setattr(NotificationService, "create_notification", lambda *a, **kw: (_ for _ in ()).throw(RuntimeError("notif fail")))
    TaskProgressService.update_progress(db, task.task_id, TaskProgressUpdateSchema(progress_pct=40, status="BLOCKED", blocker_reason="Waiting on API keys"), data["emp_acc"])
    monkeypatch.undo()

    # TaskReviewService branches: missing task, EMPLOYEE without profile, project-team fallback, NotificationService errors
    with pytest.raises(HTTPException):
        TaskReviewService.review_task(db, 999999, TaskReviewDecisionSchema(decision=ReviewDecision.APPROVE), data["admin_acc"])
    with pytest.raises(HTTPException):
        TaskReviewService.review_task(db, task.task_id, TaskReviewDecisionSchema(decision=ReviewDecision.APPROVE), no_emp_user)

    # Approve via lead_for_project_team fallback & notification exception catch
    no_team_task.status = TaskStatus.IN_REVIEW
    no_team_task.milestone_id = data["milestone"].id
    task.status = TaskStatus.DONE
    db.commit()
    monkeypatch.setattr(NotificationService, "create_notification", lambda *a, **kw: (_ for _ in ()).throw(RuntimeError("notif fail")))
    res_app = TaskReviewService.review_task(
        db, no_team_task.task_id, TaskReviewDecisionSchema(decision=ReviewDecision.APPROVE), data["lead_acc"]
    )
    assert res_app.status == TaskStatus.DONE
    assert res_app.milestone_status == MilestoneStatus.COMPLETED.value

    no_team_task.status = TaskStatus.IN_REVIEW
    db.commit()
    res_rej = TaskReviewService.review_task(
        db,
        no_team_task.task_id,
        TaskReviewDecisionSchema(decision=ReviewDecision.REJECT, feedback="Please fix unit test assertions and edge cases."),
        data["lead_acc"],
    )
    assert res_rej.status == TaskStatus.REJECTED
    monkeypatch.undo()

    # TaskCommentService admin on unassigned task + notification exception
    unassigned_task = Task(
        project_id=data["project"].project_id,
        team_id=data["team"].team_id,
        title="Unassigned",
        priority=PriorityLevel.LOW,
        status=TaskStatus.TODO,
    )
    db.add(unassigned_task)
    db.commit()
    c_out = TaskCommentService.create_comment(db, unassigned_task.task_id, "Admin note on unassigned task", data["admin_acc"])
    assert c_out.author_role in ("ADMIN", "UserType.ADMIN")


def test_departments_service_error_and_demotion_branches(db, monkeypatch):
    dept = dept_service.create_department(db, DepartmentCreate(name=f"Eng-{uuid4().hex[:6]}", description="Engineering"))
    emp_acc = UserAccount(email=f"demp-{uuid4().hex[:6]}@t.com", password_hash="x", user_type=UserType.EMPLOYEE, is_active=True)
    pm_acc = UserAccount(email=f"dpm-{uuid4().hex[:6]}@t.com", password_hash="x", user_type=UserType.PM, is_active=True)
    inactive_acc = UserAccount(email=f"dinact-{uuid4().hex[:6]}@t.com", password_hash="x", user_type=UserType.EMPLOYEE, is_active=False)
    db.add_all([emp_acc, pm_acc, inactive_acc])
    db.flush()

    lead_emp = Employee(account_id=emp_acc.account_id, full_name="LeadE", email=emp_acc.email, emp_code=f"DE-{uuid4().hex[:6]}", dept_id=dept.dept_id, designation="Developer", date_of_joining=date.today(), status=CommonStatus.ACTIVE)
    member_emp = Employee(account_id=pm_acc.account_id, full_name="MemP", email=pm_acc.email, emp_code=f"DP-{uuid4().hex[:6]}", dept_id=dept.dept_id, designation="Developer", date_of_joining=date.today(), status=CommonStatus.ACTIVE)
    inactive_emp = Employee(account_id=inactive_acc.account_id, full_name="InactE", email=inactive_acc.email, emp_code=f"DI-{uuid4().hex[:6]}", dept_id=dept.dept_id, designation="Developer", date_of_joining=date.today(), status=CommonStatus.INACTIVE)
    db.add_all([lead_emp, member_emp, inactive_emp])
    db.commit()

    # Helper edge cases
    dept_service._promote_lead_to_team_lead(db, 999999)
    dept_service._demote_lead_to_employee_if_no_active_teams(db, None)
    dept_service._demote_lead_to_employee_if_no_active_teams(db, 999999)
    dept_service._demote_lead_to_employee_if_no_active_teams(db, member_emp.emp_id)

    # Create team + list + error cases
    team, _, _ = dept_service.create_department_team(
        db,
        dept.dept_id,
        DepartmentTeamCreate(name="Core Team", lead_emp_id=lead_emp.emp_id, member_emp_ids=[member_emp.emp_id]),
    )
    assert len(dept_service.list_department_teams(db, dept.dept_id)) >= 1

    with pytest.raises(dept_service.DepartmentNotFoundError):
        dept_service.list_department_teams(db, 999999)
    with pytest.raises(dept_service.TeamNotFoundError):
        dept_service.update_team(db, 999999, DepartmentTeamUpdate(name="XX"))
    with pytest.raises(dept_service.EmployeeNotFoundError):
        dept_service.update_team(db, team.team_id, DepartmentTeamUpdate(lead_emp_id=999999))
    with pytest.raises(dept_service.EmployeeInactiveError):
        dept_service.update_team(db, team.team_id, DepartmentTeamUpdate(lead_emp_id=inactive_emp.emp_id))
    with pytest.raises(dept_service.TeamNotFoundError):
        dept_service.add_team_members(db, 999999, DepartmentTeamMemberAdd(emp_ids=[member_emp.emp_id]))
    with pytest.raises(dept_service.EmployeeNotFoundError):
        dept_service.add_team_members(db, team.team_id, DepartmentTeamMemberAdd(emp_ids=[999999]))
    with pytest.raises(dept_service.EmployeeInactiveError):
        dept_service.add_team_members(db, team.team_id, DepartmentTeamMemberAdd(emp_ids=[inactive_emp.emp_id]))
    with pytest.raises(dept_service.TeamNotFoundError):
        dept_service.remove_team_member(db, 999999, member_emp.emp_id)
    with pytest.raises(dept_service.EmployeeNotFoundError):
        dept_service.remove_team_member(db, team.team_id, 999999)
    with pytest.raises(dept_service.CannotRemoveLeadError):
        dept_service.remove_team_member(db, team.team_id, lead_emp.emp_id)

    dept_service.remove_team_member(db, team.team_id, member_emp.emp_id)
    with pytest.raises(dept_service.TeamMemberNotFoundError):
        dept_service.remove_team_member(db, team.team_id, member_emp.emp_id)

    # DB commit rollback exception catches across create/update department & team operations
    orig_commit = db.commit
    monkeypatch.setattr(db, "commit", lambda: (_ for _ in ()).throw(RuntimeError("db boom")))
    with pytest.raises(RuntimeError):
        dept_service.create_department(db, DepartmentCreate(name=f"Boom-{uuid4().hex[:6]}"))
    with pytest.raises(RuntimeError):
        dept_service.update_department(db, dept.dept_id, DepartmentUpdate(description="New"))
    with pytest.raises(RuntimeError):
        dept_service.create_department_team(db, dept.dept_id, DepartmentTeamCreate(name="BoomTeam", lead_emp_id=member_emp.emp_id))
    with pytest.raises(RuntimeError):
        dept_service.update_team(db, team.team_id, DepartmentTeamUpdate(name="BoomTeam2"))
    with pytest.raises(RuntimeError):
        dept_service.add_team_members(db, team.team_id, DepartmentTeamMemberAdd(emp_ids=[member_emp.emp_id]))
    with pytest.raises(RuntimeError):
        dept_service.add_team_members(db, team.team_id, DepartmentTeamMemberAdd(emp_ids=[lead_emp.emp_id]))
    monkeypatch.setattr(db, "commit", orig_commit)
