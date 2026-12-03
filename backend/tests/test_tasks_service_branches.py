"""Targeted tests for Tasks service & router branches (authority grants, milestones, multipart/JSON uploads)."""

from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.features.tasks.service import TaskAssignmentForbiddenError
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.security import create_access_token
from app.db.base import Base
from app.db.session import get_db
from app.features.tasks.schemas import ReviewDecision, TaskReviewDecisionSchema
from app.features.tasks.service import (
    TaskReviewService,
    TaskService,
    TaskSubmissionService,
)
from app.main import app
from app.models.client import Client
from app.models.department import Department
from app.models.elevated_access_grant import ElevatedAccessGrant
from app.models.employee import Employee
from app.models.enums import CommonStatus, MilestoneStatus, PriorityLevel, ProjectStatus, TaskStatus, TeamStatus, UserType
from app.models.milestone import ProjectMilestone
from app.models.project import Project
from app.models.project_manager import ProjectManager
from app.models.task import Task
from app.models.team import Team, TeamMember
from app.models.user_account import UserAccount


@pytest.fixture
def env():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

    def override_get_db():
        db = SessionLocal()
        try:
            yield db
        finally:
            db.close()

    prev = app.dependency_overrides.get(get_db)
    app.dependency_overrides[get_db] = override_get_db

    db = SessionLocal()
    dept = Department(name="Engineering")
    db.add(dept)
    db.flush()

    pm_acc = UserAccount(account_id=uuid4(), email="pm@tsvc.com", password_hash="x", user_type=UserType.PM, is_active=True)
    tl_acc = UserAccount(account_id=uuid4(), email="tl@tsvc.com", password_hash="x", user_type=UserType.TEAM_LEAD, is_active=True)
    emp_lead_acc = UserAccount(account_id=uuid4(), email="emplead@tsvc.com", password_hash="x", user_type=UserType.EMPLOYEE, is_active=True)
    dev_acc = UserAccount(account_id=uuid4(), email="dev@tsvc.com", password_hash="x", user_type=UserType.EMPLOYEE, is_active=True)
    granted_acc = UserAccount(account_id=uuid4(), email="granted@tsvc.com", password_hash="x", user_type=UserType.EMPLOYEE, is_active=True)
    cl_acc = UserAccount(account_id=uuid4(), email="cl@tsvc.com", password_hash="x", user_type=UserType.CLIENT, is_active=True)
    db.add_all([pm_acc, tl_acc, emp_lead_acc, dev_acc, granted_acc, cl_acc])
    db.flush()

    pm = ProjectManager(account_id=pm_acc.account_id, emp_code="PM-T1", full_name="Task PM", email=pm_acc.email, date_of_joining=date(2023, 1, 1))
    client_org = Client(account_id=cl_acc.account_id, company_name="TSVC Corp", contact_person="Pat", email=cl_acc.email, status=CommonStatus.ACTIVE)
    db.add_all([pm, client_org])
    db.flush()

    project = Project(
        client_id=client_org.client_id,
        pm_id=pm.pm_id,
        project_code="PRJ-TSVC",
        name="Task Service Project",
        start_date=date(2026, 1, 1),
        priority=PriorityLevel.HIGH,
        status=ProjectStatus.ACTIVE,
    )
    db.add(project)
    db.flush()

    milestone = ProjectMilestone(
        project_id=project.project_id,
        title="M1 Delivery",
        target_date=date(2026, 6, 1),
        status=MilestoneStatus.PENDING,
    )
    db.add(milestone)
    db.flush()

    tl_emp = Employee(account_id=tl_acc.account_id, emp_code="T-TL", full_name="Lead T", email=tl_acc.email, designation="TL", date_of_joining=date(2023, 1, 1), status=CommonStatus.ACTIVE)
    emp_lead = Employee(account_id=emp_lead_acc.account_id, emp_code="T-EL", full_name="Emp Lead", email=emp_lead_acc.email, designation="Senior", date_of_joining=date(2023, 2, 1), status=CommonStatus.ACTIVE)
    dev = Employee(account_id=dev_acc.account_id, emp_code="T-DEV", full_name="Dev T", email=dev_acc.email, designation="Dev", date_of_joining=date(2024, 1, 1), status=CommonStatus.ACTIVE)
    db.add_all([tl_emp, emp_lead, dev])
    db.flush()

    team1 = Team(project_id=project.project_id, dept_id=dept.dept_id, lead_emp_id=tl_emp.emp_id, name="Team 1", status=TeamStatus.ACTIVE)
    team2 = Team(project_id=project.project_id, dept_id=dept.dept_id, lead_emp_id=emp_lead.emp_id, name="Team 2", status=TeamStatus.ACTIVE)
    db.add_all([team1, team2])
    db.flush()

    db.add(TeamMember(team_id=team1.team_id, emp_id=dev.emp_id))
    db.add(
        ElevatedAccessGrant(
            user_id=granted_acc.account_id,
            granted_role="PM",
            granted_by=pm_acc.account_id,
            expires_at=datetime.now(timezone.utc) + timedelta(hours=2),
            reason="Cover PM",
        )
    )
    db.commit()

    def headers(acc: UserAccount) -> dict[str, str]:
        tok = create_access_token({"sub": str(acc.account_id), "email": acc.email, "user_type": acc.user_type.value})
        return {"Authorization": f"Bearer {tok}"}

    client = TestClient(app)
    yield {
        "db": db,
        "client": client,
        "headers": headers,
        "pm_acc": pm_acc,
        "tl_acc": tl_acc,
        "emp_lead_acc": emp_lead_acc,
        "dev_acc": dev_acc,
        "granted_acc": granted_acc,
        "project": project,
        "milestone": milestone,
        "team1": team1,
        "team2": team2,
        "tl_emp": tl_emp,
        "dev": dev,
    }

    db.close()
    if prev is None:
        app.dependency_overrides.pop(get_db, None)
    else:
        app.dependency_overrides[get_db] = prev
    engine.dispose()


def test_task_authority_grants_and_filename_checks(env):
    db = env["db"]
    task = Task(
        project_id=env["project"].project_id,
        team_id=env["team1"].team_id,
        assigned_to=env["dev"].emp_id,
        created_by=env["tl_emp"].emp_id,
        title="Auth Grant Task",
        priority=PriorityLevel.MEDIUM,
        status=TaskStatus.IN_PROGRESS,
    )
    db.add(task)
    db.commit()

    # An employee leading another team on the project passes. A temporary PM
    # grant no longer lets someone manage tasks on projects they don't own (E-13).
    TaskService.check_can_manage_task(db, env["emp_lead_acc"], task)
    with pytest.raises(TaskAssignmentForbiddenError):
        TaskService.check_can_manage_task(db, env["granted_acc"], task)

    assert TaskSubmissionService.is_allowed_filename("bundle.tar.gz") is True
    assert TaskSubmissionService.is_allowed_filename("script.exe") is False


def test_task_multipart_submission_invalid_json_and_milestone_transitions(env):
    c = env["client"]
    h = env["headers"]
    db = env["db"]

    t1 = Task(
        project_id=env["project"].project_id,
        milestone_id=env["milestone"].id,
        team_id=env["team1"].team_id,
        assigned_to=env["dev"].emp_id,
        created_by=env["tl_emp"].emp_id,
        title="Task 1",
        priority=PriorityLevel.HIGH,
        status=TaskStatus.IN_PROGRESS,
    )
    t2 = Task(
        project_id=env["project"].project_id,
        milestone_id=env["milestone"].id,
        team_id=env["team1"].team_id,
        assigned_to=env["dev"].emp_id,
        created_by=env["tl_emp"].emp_id,
        title="Task 2",
        priority=PriorityLevel.HIGH,
        status=TaskStatus.IN_REVIEW,
    )
    db.add_all([t1, t2])
    db.commit()

    # Invalid JSON payload on /submit -> 400 (router lines 433-437)
    bad_json = c.post(
        f"/api/v1/tasks/{t1.task_id}/submit",
        content="{broken json",
        headers={**h(env["dev_acc"]), "Content-Type": "application/json"},
    )
    assert bad_json.status_code == 400

    # Multipart upload submission with real .tar.gz file (router lines 416-423) + StoredFile download by PM
    sub_res = c.post(
        f"/api/v1/tasks/{t1.task_id}/submit",
        data={"remarks": "Uploaded package"},
        files={"file": ("artifact.tar.gz", b"gz-payload", "application/gzip")},
        headers=h(env["dev_acc"]),
    )
    assert sub_res.status_code == 201
    dl_url = sub_res.json()["file_url"]
    assert dl_url.startswith("/api/v1/tasks/")
    dl_res = c.get(dl_url, headers=h(env["pm_acc"]))
    assert dl_res.status_code == 200
    assert dl_res.content == b"gz-payload"

    # Approve t1 while t2 is still IN_REVIEW -> milestone remains PENDING
    app1 = c.put(
        f"/api/v1/tasks/{t1.task_id}/review",
        json={"decision": "APPROVE", "feedback": "Solid"},
        headers=h(env["tl_acc"]),
    )
    assert app1.status_code == 200
    assert app1.json()["milestone_status"] == MilestoneStatus.PENDING.value

    # Approve t2 (last task) -> milestone flips to COMPLETED
    app2 = c.put(
        f"/api/v1/tasks/{t2.task_id}/review",
        json={"decision": "APPROVE", "feedback": "All done"},
        headers=h(env["tl_acc"]),
    )
    assert app2.status_code == 200
    assert app2.json()["milestone_status"] == MilestoneStatus.COMPLETED.value

    # Service-level short rejection feedback validation -> 422
    db.refresh(t2)
    t2.status = TaskStatus.IN_REVIEW
    db.commit()
    with pytest.raises(HTTPException) as exc_short:
        TaskReviewService.review_task(
            db,
            t2.task_id,
            TaskReviewDecisionSchema.model_construct(decision=ReviewDecision.REJECT, feedback="short"),
            env["tl_acc"],
        )
    assert exc_short.value.status_code == 422

    # Valid rejection on COMPLETED milestone reverts milestone back to PENDING (lines 1273-1279)
    rej2 = c.put(
        f"/api/v1/tasks/{t2.task_id}/review",
        json={"decision": "REJECT", "feedback": "Missing regression verification checks"},
        headers=h(env["tl_acc"]),
    )
    assert rej2.status_code == 200
    assert rej2.json()["milestone_status"] == MilestoneStatus.PENDING.value
