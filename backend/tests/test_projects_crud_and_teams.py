"""Unit and API tests covering projects CRUD, staffing, teams, memberships, and repository helpers (US-06, US-07)."""

from datetime import date
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.security import create_access_token
from app.db.base import Base
from app.db.session import get_db
from app.features.projects.repository import ProjectRepository
from app.features.projects.service import (
    ProjectService,
    UnauthorizedProjectAccessError,
)
from app.main import app
from app.models.client import Client
from app.models.employee import Employee
from app.models.enums import CommonStatus, PriorityLevel, ProjectStatus, UserType
from app.models.milestone import ProjectMilestone
from app.models.notification import Notification
from app.models.project import Project
from app.models.project_manager import ProjectManager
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
    pm_acc = UserAccount(
        account_id=uuid4(), email="pm1@test.com", password_hash="x", user_type=UserType.PM, is_active=True
    )
    other_pm_acc = UserAccount(
        account_id=uuid4(), email="pm2@test.com", password_hash="x", user_type=UserType.PM, is_active=True
    )
    unlinked_pm_acc = UserAccount(
        account_id=uuid4(), email="pm_unlinked@test.com", password_hash="x", user_type=UserType.PM, is_active=True
    )
    admin_acc = UserAccount(
        account_id=uuid4(), email="admin@test.com", password_hash="x", user_type=UserType.ADMIN, is_active=True
    )
    emp1_acc = UserAccount(
        account_id=uuid4(), email="emp1@test.com", password_hash="x", user_type=UserType.EMPLOYEE, is_active=True
    )
    emp2_acc = UserAccount(
        account_id=uuid4(), email="emp2@test.com", password_hash="x", user_type=UserType.EMPLOYEE, is_active=True
    )
    client1_acc = UserAccount(
        account_id=uuid4(), email="client1@test.com", password_hash="x", user_type=UserType.CLIENT, is_active=True
    )
    client2_acc = UserAccount(
        account_id=uuid4(), email="client2@test.com", password_hash="x", user_type=UserType.CLIENT, is_active=True
    )
    db.add_all([pm_acc, other_pm_acc, unlinked_pm_acc, admin_acc, emp1_acc, emp2_acc, client1_acc, client2_acc])
    db.flush()

    pm1 = ProjectManager(
        account_id=pm_acc.account_id,
        emp_code="PM-001",
        full_name="PM One",
        email=pm_acc.email,
        date_of_joining=date(2023, 1, 1),
    )
    pm2 = ProjectManager(
        account_id=other_pm_acc.account_id,
        emp_code="PM-002",
        full_name="PM Two",
        email=other_pm_acc.email,
        date_of_joining=date(2023, 2, 1),
    )
    db.add_all([pm1, pm2])

    client1 = Client(
        account_id=client1_acc.account_id,
        company_name="Acme Corp",
        contact_person="Jane",
        email=client1_acc.email,
        status=CommonStatus.ACTIVE,
    )
    client2 = Client(
        account_id=client2_acc.account_id,
        company_name="Beta Corp",
        contact_person="Bob",
        email=client2_acc.email,
        status=CommonStatus.ACTIVE,
    )
    db.add_all([client1, client2])

    emp1 = Employee(
        account_id=emp1_acc.account_id,
        emp_code="EMP-901",
        full_name="Emp One",
        email=emp1_acc.email,
        designation="Engineer",
        date_of_joining=date(2024, 1, 1),
        status=CommonStatus.ACTIVE,
    )
    emp2 = Employee(
        account_id=emp2_acc.account_id,
        emp_code="EMP-902",
        full_name="Emp Two",
        email=emp2_acc.email,
        designation="QA",
        date_of_joining=date(2024, 2, 1),
        status=CommonStatus.ACTIVE,
    )
    db.add_all([emp1, emp2])
    db.commit()

    def headers(acc: UserAccount) -> dict[str, str]:
        tok = create_access_token(
            {"sub": str(acc.account_id), "email": acc.email, "user_type": acc.user_type.value}
        )
        return {"Authorization": f"Bearer {tok}"}

    client = TestClient(app)
    yield {
        "db": db,
        "client": client,
        "headers": headers,
        "pm_acc": pm_acc,
        "other_pm_acc": other_pm_acc,
        "unlinked_pm_acc": unlinked_pm_acc,
        "admin_acc": admin_acc,
        "emp1_acc": emp1_acc,
        "emp2_acc": emp2_acc,
        "client1_acc": client1_acc,
        "client2_acc": client2_acc,
        "pm1": pm1,
        "pm2": pm2,
        "client1": client1,
        "client2": client2,
        "emp1": emp1,
        "emp2": emp2,
    }

    db.close()
    if prev is None:
        app.dependency_overrides.pop(get_db, None)
    else:
        app.dependency_overrides[get_db] = prev
    engine.dispose()


def _create_project(env, code="PRJ-101", pm_acc=None, client_id=None):
    acc = pm_acc or env["pm_acc"]
    cid = client_id or env["client1"].client_id
    return env["client"].post(
        "/api/v1/projects",
        json={
            "project_code": code,
            "name": f"Project {code}",
            "description": "Core delivery project",
            "start_date": "2026-01-01",
            "end_date": "2026-12-31",
            "priority": "HIGH",
            "client_id": cid,
        },
        headers=env["headers"](acc),
    )


def test_create_list_get_projects_and_validation_errors(env):
    c = env["client"]
    h = env["headers"]

    # Employee cannot create project
    res_emp = _create_project(env, code="PRJ-EMP", pm_acc=env["emp1_acc"])
    assert res_emp.status_code == 403

    # Invalid date range
    bad_dates = c.post(
        "/api/v1/projects",
        json={
            "project_code": "PRJ-BAD",
            "name": "Bad Dates",
            "start_date": "2026-05-10",
            "end_date": "2026-05-01",
            "priority": "MEDIUM",
            "client_id": env["client1"].client_id,
        },
        headers=h(env["pm_acc"]),
    )
    assert bad_dates.status_code == 400

    # Non-existent client -> 404
    bad_client = _create_project(env, code="PRJ-NOCLIENT", client_id=99999)
    assert bad_client.status_code == 404

    # Non-existent explicit PM ID -> 404
    bad_pm_id = c.post(
        "/api/v1/projects",
        json={
            "project_code": "PRJ-NOPM",
            "name": "No PM",
            "start_date": "2026-01-01",
            "priority": "LOW",
            "client_id": env["client1"].client_id,
            "pm_id": 99999,
        },
        headers=h(env["admin_acc"]),
    )
    assert bad_pm_id.status_code == 404

    # PM user without ProjectManager profile -> profile created, project made
    # A PM account without a project_manager profile gets one on its first project
    unlinked = _create_project(env, code="PRJ-UNLINKED", pm_acc=env["unlinked_pm_acc"])
    assert unlinked.status_code == 201
    from app.models.project_manager import ProjectManager
    profile = env["db"].query(ProjectManager).filter(
        ProjectManager.account_id == env["unlinked_pm_acc"].account_id
    ).first()
    assert profile is not None and unlinked.json()["pm_id"] == profile.pm_id

    # Happy path PM create
    res1 = _create_project(env, code="prj-101")
    assert res1.status_code == 201
    p1 = res1.json()
    assert p1["project_code"] == "PRJ-101"
    assert p1["status"] == ProjectStatus.PLANNED.value

    # Duplicate project_code case-insensitive -> 409
    dup = _create_project(env, code="PRJ-101")
    assert dup.status_code == 409

    # Admin explicit pm_id create for PM2
    res2 = c.post(
        "/api/v1/projects",
        json={
            "project_code": "PRJ-202",
            "name": "Admin Created Project",
            "start_date": "2026-02-01",
            "end_date": "2026-08-01",
            "priority": "CRITICAL",
            "client_id": env["client2"].client_id,
            "pm_id": env["pm2"].pm_id,
        },
        headers=h(env["admin_acc"]),
    )
    assert res2.status_code == 201

    # List projects scoped to PM1 vs Admin
    list_pm1 = c.get("/api/v1/projects", headers=h(env["pm_acc"]))
    assert list_pm1.status_code == 200
    assert list_pm1.headers["X-Total-Count"] == "1"
    assert len(list_pm1.json()) == 1

    list_admin = c.get("/api/v1/projects", headers=h(env["admin_acc"]))
    assert list_admin.status_code == 200
    assert list_admin.headers["X-Total-Count"] == "3"  # includes PRJ-UNLINKED

    # Get single project 200 + 404
    assert c.get(f"/api/v1/projects/{p1['project_id']}", headers=h(env["pm_acc"])).status_code == 200
    assert c.get("/api/v1/projects/999999", headers=h(env["pm_acc"])).status_code == 404


def test_project_assignments_teams_and_memberships(env):
    c = env["client"]
    h = env["headers"]
    db = env["db"]

    p1_id = _create_project(env, code="PRJ-TEAM-1").json()["project_id"]
    p2_id = _create_project(env, code="PRJ-TEAM-2", pm_acc=env["other_pm_acc"]).json()["project_id"]

    # Assign employee: missing project (404), wrong PM (403), missing emp (404)
    assert (
        c.post(
            "/api/v1/projects/99999/assign",
            json={"emp_id": env["emp1"].emp_id, "role_in_project": "Developer"},
            headers=h(env["pm_acc"]),
        ).status_code
        == 404
    )
    assert (
        c.post(
            f"/api/v1/projects/{p1_id}/assign",
            json={"emp_id": env["emp1"].emp_id, "role_in_project": "Developer"},
            headers=h(env["other_pm_acc"]),
        ).status_code
        == 403
    )
    assert (
        c.post(
            f"/api/v1/projects/{p1_id}/assign",
            json={"emp_id": 99999, "role_in_project": "Developer"},
            headers=h(env["pm_acc"]),
        ).status_code
        == 404
    )

    # Happy assign emp1 -> 201 + notification + duplicate -> 409
    assign_res = c.post(
        f"/api/v1/projects/{p1_id}/assign",
        json={"emp_id": env["emp1"].emp_id, "role_in_project": "Backend Dev"},
        headers=h(env["pm_acc"]),
    )
    assert assign_res.status_code == 201
    assert (
        db.query(Notification)
        .filter(Notification.account_id == env["emp1_acc"].account_id)
        .count()
        == 1
    )
    dup_assign = c.post(
        f"/api/v1/projects/{p1_id}/assign",
        json={"emp_id": env["emp1"].emp_id, "role_in_project": "Backend Dev"},
        headers=h(env["pm_acc"]),
    )
    assert dup_assign.status_code == 409

    # List assignments 200 + 404
    assert len(c.get(f"/api/v1/projects/{p1_id}/assignments", headers=h(env["pm_acc"])).json()) == 1
    assert c.get("/api/v1/projects/99999/assignments", headers=h(env["pm_acc"])).status_code == 404

    # Create team errors: missing project (404), wrong PM (403), missing lead (404), unassigned lead (400)
    assert (
        c.post("/api/v1/projects/99999/teams", json={"name": "Alpha"}, headers=h(env["pm_acc"])).status_code
        == 404
    )
    assert (
        c.post(f"/api/v1/projects/{p1_id}/teams", json={"name": "Alpha"}, headers=h(env["other_pm_acc"])).status_code
        == 403
    )
    assert (
        c.post(
            f"/api/v1/projects/{p1_id}/teams",
            json={"name": "Alpha", "lead_emp_id": 99999},
            headers=h(env["pm_acc"]),
        ).status_code
        == 404
    )
    assert (
        c.post(
            f"/api/v1/projects/{p1_id}/teams",
            json={"name": "Alpha", "lead_emp_id": env["emp2"].emp_id},
            headers=h(env["pm_acc"]),
        ).status_code
        == 400
    )

    # Create team with assigned emp1 as lead -> 201 (auto-added to team_member)
    team_res = c.post(
        f"/api/v1/projects/{p1_id}/teams",
        json={"name": "Core Team", "description": "API builders", "lead_emp_id": env["emp1"].emp_id},
        headers=h(env["pm_acc"]),
    )
    assert team_res.status_code == 201
    team1_id = team_res.json()["team_id"]

    # Create team on p2 without lead
    team2_id = c.post(
        f"/api/v1/projects/{p2_id}/teams",
        json={"name": "P2 Squad"},
        headers=h(env["other_pm_acc"]),
    ).json()["team_id"]

    # List teams 200 + 404
    assert len(c.get(f"/api/v1/projects/{p1_id}/teams", headers=h(env["pm_acc"])).json()) == 1
    assert c.get("/api/v1/projects/99999/teams", headers=h(env["pm_acc"])).status_code == 404

    # Add team member validations: missing project (404), wrong PM (403), team from another project (404)
    assert (
        c.post(
            f"/api/v1/projects/99999/teams/{team1_id}/members",
            json={"emp_id": env["emp2"].emp_id},
            headers=h(env["pm_acc"]),
        ).status_code
        == 404
    )
    assert (
        c.post(
            f"/api/v1/projects/{p1_id}/teams/{team1_id}/members",
            json={"emp_id": env["emp2"].emp_id},
            headers=h(env["other_pm_acc"]),
        ).status_code
        == 403
    )
    assert (
        c.post(
            f"/api/v1/projects/{p1_id}/teams/{team2_id}/members",
            json={"emp_id": env["emp2"].emp_id},
            headers=h(env["pm_acc"]),
        ).status_code
        == 404
    )

    # Unassigned emp2 -> 400
    assert (
        c.post(
            f"/api/v1/projects/{p1_id}/teams/{team1_id}/members",
            json={"emp_id": env["emp2"].emp_id},
            headers=h(env["pm_acc"]),
        ).status_code
        == 400
    )

    # Duplicate emp1 (already auto-added as lead) -> 409
    assert (
        c.post(
            f"/api/v1/projects/{p1_id}/teams/{team1_id}/members",
            json={"emp_id": env["emp1"].emp_id},
            headers=h(env["pm_acc"]),
        ).status_code
        == 409
    )

    # Assign emp2 to p1 then add to team -> 201
    assert (
        c.post(
            f"/api/v1/projects/{p1_id}/assign",
            json={"emp_id": env["emp2"].emp_id, "role_in_project": "QA"},
            headers=h(env["pm_acc"]),
        ).status_code
        == 201
    )
    add_res = c.post(
        f"/api/v1/projects/{p1_id}/teams/{team1_id}/members",
        json={"emp_id": env["emp2"].emp_id},
        headers=h(env["pm_acc"]),
    )
    assert add_res.status_code == 201

    # List team members 200 + 404 (wrong project)
    members = c.get(f"/api/v1/projects/{p1_id}/teams/{team1_id}/members", headers=h(env["pm_acc"]))
    assert members.status_code == 200
    assert len(members.json()) == 2
    assert c.get(f"/api/v1/projects/{p1_id}/teams/{team2_id}/members", headers=h(env["pm_acc"])).status_code == 404


def test_project_access_and_repository_helpers(env):
    db = env["db"]
    p1_id = _create_project(env, code="PRJ-ACC-1").json()["project_id"]
    p1 = ProjectRepository.get_project_by_id(db, p1_id)

    # Admin + owner PM + assigned employee + owner client succeed
    ProjectService._verify_project_access(db, p1, env["admin_acc"])
    ProjectService._verify_project_access(db, p1, env["pm_acc"])
    ProjectService._verify_project_access(db, p1, env["client1_acc"])

    # Unrelated PM, unassigned employee, unrelated client rejected
    with pytest.raises(UnauthorizedProjectAccessError):
        ProjectService._verify_project_access(db, p1, env["other_pm_acc"])
    with pytest.raises(UnauthorizedProjectAccessError):
        ProjectService._verify_project_access(db, p1, env["emp1_acc"])
    with pytest.raises(UnauthorizedProjectAccessError):
        ProjectService._verify_project_access(db, p1, env["client2_acc"])

    # Assigned employee passes and list_projects(emp_id=...) returns p1
    env["client"].post(
        f"/api/v1/projects/{p1_id}/assign",
        json={"emp_id": env["emp1"].emp_id, "role_in_project": "Dev"},
        headers=env["headers"](env["pm_acc"]),
    )
    ProjectService._verify_project_access(db, p1, env["emp1_acc"])
    items, count = ProjectRepository.list_projects(db, emp_id=env["emp1"].emp_id)
    assert count == 1
    assert items[0].project_id == p1_id

    # Hard delete milestone helper
    m = ProjectMilestone(project_id=p1_id, title="Temp M", target_date=date(2026, 6, 1))
    ProjectRepository.create_milestone(db, m)
    db.commit()
    ProjectRepository.delete_milestone(db, m, soft=False)
    db.commit()
    assert ProjectRepository.get_milestone_by_id(db, m.id) is None


def test_release_assignment_from_roster(env):
    """US-07 / R2-29: the PM can take someone off the roster; names come back in the list."""
    c = env["client"]
    h = env["headers"]
    p1_id = _create_project(env, code="PRJ-REL-1").json()["project_id"]
    assigned = c.post(
        f"/api/v1/projects/{p1_id}/assign",
        json={"emp_id": env["emp1"].emp_id, "role_in_project": "Backend Dev"},
        headers=h(env["pm_acc"]),
    ).json()
    roster = c.get(f"/api/v1/projects/{p1_id}/assignments", headers=h(env["pm_acc"])).json()
    assert roster[0]["employee_name"] == env["emp1"].full_name

    url = f"/api/v1/projects/{p1_id}/assignments/{assigned['assignment_id']}/release"
    assert c.put(url, headers=h(env["other_pm_acc"])).status_code == 403
    assert c.put(f"/api/v1/projects/{p1_id}/assignments/99999/release", headers=h(env["pm_acc"])).status_code == 404
    released = c.put(url, headers=h(env["pm_acc"]))
    assert released.status_code == 200
    assert released.json()["released_on"] is not None
    assert c.put(url, headers=h(env["pm_acc"])).status_code == 409

    # The person can be assigned again after release.
    again = c.post(
        f"/api/v1/projects/{p1_id}/assign",
        json={"emp_id": env["emp1"].emp_id, "role_in_project": "Backend Dev"},
        headers=h(env["pm_acc"]),
    )
    assert again.status_code == 201
