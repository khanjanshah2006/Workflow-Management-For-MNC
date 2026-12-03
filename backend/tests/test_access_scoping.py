"""Regression tests for the round-2 security fixes.

E-10 task reads, E-17 directory and project reads, E-18 other PMs, E-19 project
list, E-20 departments, E-1 / E-2 account changes, E-11 submitted links,
E-12 parallel reviews, R2-53 deliverable downloads.
"""
from datetime import date
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.security import create_access_token
from app.core.urls import UnsafeUrlError, validate_public_url
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.models.client import Client
from app.models.deliverable import Deliverable
from app.models.employee import Employee
from app.models.enums import TaskStatus, UserType
from app.models.project import Project, ProjectAssignment
from app.models.project_manager import ProjectManager
from app.models.task import Task, TaskSubmission
from app.models.team import Team, TeamMember
from app.models.user_account import UserAccount


@pytest.fixture()
def factory():
    engine = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(bind=engine)
    session_factory = sessionmaker(autocommit=False, autoflush=False, bind=engine, expire_on_commit=False)

    def override_get_db():
        db = session_factory()
        try:
            yield db
        finally:
            db.close()

    previous = app.dependency_overrides.get(get_db)
    app.dependency_overrides[get_db] = override_get_db
    yield session_factory
    if previous is None:
        app.dependency_overrides.pop(get_db, None)
    else:
        app.dependency_overrides[get_db] = previous
    engine.dispose()


@pytest.fixture()
def client(factory):
    return TestClient(app)


def _h(account):
    token = create_access_token({
        "sub": str(account.account_id),
        "email": account.email,
        "user_type": account.user_type.value,
    })
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture()
def world(factory):
    """Two PMs, two clients, one project each; a lead, a dev and an outsider on project A."""
    db = factory()
    acc = {}
    for key, role in [
        ("pm_a", UserType.PM), ("pm_b", UserType.PM), ("client_a", UserType.CLIENT),
        ("client_b", UserType.CLIENT), ("lead", UserType.TEAM_LEAD), ("dev", UserType.EMPLOYEE),
        ("outsider", UserType.EMPLOYEE), ("hr", UserType.HR), ("it", UserType.IT_SUPPORT),
        ("exec", UserType.MNC_EXECUTIVE), ("admin", UserType.ADMIN), ("sysadmin", UserType.SYSTEM_ADMIN),
    ]:
        acc[key] = UserAccount(
            account_id=uuid4(), email=f"{key}@scope-example.com", password_hash="x", user_type=role, is_active=True
        )
    db.add_all(acc.values())
    db.flush()

    emp = {}
    for key in ("lead", "dev", "outsider", "admin", "sysadmin"):
        emp[key] = Employee(
            account_id=acc[key].account_id, emp_code=f"E-{key}", full_name=key.title(),
            email=acc[key].email, phone="+91 98765 43210", designation="Engineer",
            date_of_joining=date(2024, 1, 1),
        )
    db.add_all(emp.values())
    pms = {
        key: ProjectManager(
            account_id=acc[key].account_id, emp_code=f"P-{key}", full_name=key.upper(),
            email=f"{key}-pm@scope-example.com", date_of_joining=date(2024, 1, 1),
        )
        for key in ("pm_a", "pm_b")
    }
    clients = {
        key: Client(
            account_id=acc[key].account_id, company_name=key.upper(), contact_person="C",
            email=f"{key}-co@scope-example.com",
        )
        for key in ("client_a", "client_b")
    }
    db.add_all(list(pms.values()) + list(clients.values()))
    db.flush()

    proj_a = Project(client_id=clients["client_a"].client_id, pm_id=pms["pm_a"].pm_id,
                     project_code="PA", name="Project A", start_date=date(2026, 1, 1), end_date=date(2027, 12, 31))
    proj_b = Project(client_id=clients["client_b"].client_id, pm_id=pms["pm_b"].pm_id,
                     project_code="PB", name="Project B", start_date=date(2026, 1, 1))
    db.add_all([proj_a, proj_b])
    db.flush()
    team = Team(name="Team A", lead_emp_id=emp["lead"].emp_id, project_id=proj_a.project_id)
    db.add(team)
    db.flush()
    db.add_all([
        TeamMember(team_id=team.team_id, emp_id=emp["lead"].emp_id),
        TeamMember(team_id=team.team_id, emp_id=emp["dev"].emp_id),
        ProjectAssignment(project_id=proj_a.project_id, emp_id=emp["dev"].emp_id, role_in_project="Dev"),
    ])
    task = Task(project_id=proj_a.project_id, team_id=team.team_id, assigned_to=emp["dev"].emp_id,
                title="Secret internal task", status=TaskStatus.IN_REVIEW)
    db.add(task)
    db.flush()
    db.add(TaskSubmission(task_id=task.task_id, submitted_by=emp["dev"].emp_id, remarks="done"))
    deliverable = Deliverable(project_id=proj_a.project_id, title="Spec", file_url="/uploads/deliverables/missing.pdf", version=1)
    db.add(deliverable)
    db.commit()
    ids = {
        "task": task.task_id, "team": team.team_id, "proj_a": proj_a.project_id, "proj_b": proj_b.project_id,
        "deliverable": deliverable.deliverable_id, "emp_dev": emp["dev"].emp_id, "emp_outsider": emp["outsider"].emp_id,
    }
    db.close()
    return acc, ids


def test_task_and_submissions_only_for_people_on_the_task(client, world):
    """E-10: assignee, lead, owning PM and admins read a task; nobody else does."""
    acc, ids = world
    for who in ("dev", "lead", "pm_a", "admin", "sysadmin"):
        assert client.get(f"/api/v1/tasks/{ids['task']}", headers=_h(acc[who])).status_code == 200, who
        assert client.get(f"/api/v1/tasks/{ids['task']}/submissions", headers=_h(acc[who])).status_code == 200, who
    for who in ("outsider", "pm_b", "client_a", "client_b", "hr", "it", "exec"):
        assert client.get(f"/api/v1/tasks/{ids['task']}", headers=_h(acc[who])).status_code == 403, who
        assert client.get(f"/api/v1/tasks/{ids['task']}/submissions", headers=_h(acc[who])).status_code == 403, who


def test_directory_and_employee_records_are_scoped(client, world):
    """E-17: no directory for plain employees, clients or IT; teammates see each other."""
    acc, ids = world
    for who in ("hr", "admin", "pm_a", "exec", "lead"):
        assert client.get("/api/v1/employees", headers=_h(acc[who])).status_code == 200, who
    for who in ("dev", "outsider", "it", "client_a"):
        assert client.get("/api/v1/employees", headers=_h(acc[who])).status_code == 403, who
    assert client.get(f"/api/v1/employees/{ids['emp_dev']}", headers=_h(acc["dev"])).status_code == 200
    assert client.get(f"/api/v1/employees/{ids['emp_outsider']}", headers=_h(acc["dev"])).status_code == 403


def test_project_reads_follow_ownership(client, world):
    """E-17 / E-18: other PMs, clients and unrelated staff can't read a project or its roster."""
    acc, ids = world
    a = ids["proj_a"]
    for who in ("pm_a", "dev", "lead", "admin", "exec"):
        assert client.get(f"/api/v1/projects/{a}", headers=_h(acc[who])).status_code == 200, who
    # Clients use the client portal (/client/projects); internal project endpoints are 403 for them.
    for who in ("pm_b", "client_a", "client_b", "outsider", "hr", "it"):
        assert client.get(f"/api/v1/projects/{a}", headers=_h(acc[who])).status_code == 403, who
    for path in (f"/api/v1/projects/{a}/assignments", f"/api/v1/projects/{a}/teams", f"/api/v1/projects/{a}/tasks"):
        assert client.get(path, headers=_h(acc["pm_a"])).status_code == 200, path
        for who in ("pm_b", "client_a", "client_b"):
            assert client.get(path, headers=_h(acc[who])).status_code == 403, (path, who)
    assert client.get(f"/api/v1/teams/{ids['team']}/members", headers=_h(acc["pm_a"])).status_code == 200
    assert client.get(f"/api/v1/teams/{ids['team']}/members", headers=_h(acc["pm_b"])).status_code == 403
    assert client.get(f"/api/v1/client/projects/{a}/report/export", headers=_h(acc["pm_b"])).status_code == 403


def test_project_list_is_scoped_and_never_500(client, world):
    """E-19: each role gets its own projects; HR and IT get 403."""
    acc, ids = world

    def listed(who):
        res = client.get("/api/v1/projects", headers=_h(acc[who]))
        assert res.status_code == 200, (who, res.text)
        return {p["project_id"] for p in res.json()}

    assert listed("pm_a") == {ids["proj_a"]}
    assert listed("dev") == {ids["proj_a"]}
    assert listed("lead") == {ids["proj_a"]}
    assert listed("outsider") == set()
    assert listed("admin") == {ids["proj_a"], ids["proj_b"]}
    for who in ("hr", "it", "client_b"):
        assert client.get("/api/v1/projects", headers=_h(acc[who])).status_code == 403


def test_departments_not_readable_by_clients(client, world):
    """E-20."""
    acc, _ = world
    assert client.get("/api/v1/departments", headers=_h(acc["client_a"])).status_code == 403
    assert client.get("/api/v1/departments", headers=_h(acc["dev"])).status_code == 200


def test_admins_cannot_deactivate_themselves_or_touch_a_system_admin(client, world):
    """E-1 / E-2."""
    acc, _ = world
    admin, sysadmin = acc["admin"], acc["sysadmin"]
    me = client.patch(f"/api/v1/admin/users/{admin.account_id}/status", json={"is_active": False}, headers=_h(admin))
    assert me.status_code == 403
    for path, body in (
        (f"/api/v1/admin/users/{sysadmin.account_id}/status", {"is_active": False}),
        (f"/api/v1/admin/users/{sysadmin.account_id}/role", {"user_type": "EMPLOYEE"}),
        (f"/api/v1/admin/users/{sysadmin.account_id}/reset-password", {"new_password": "Fresh-Pass-2026"}),
    ):
        method = client.post if path.endswith("reset-password") else client.patch
        assert method(path, json=body, headers=_h(admin)).status_code == 403, path
    # A System Admin can still manage an Admin.
    ok = client.patch(f"/api/v1/admin/users/{admin.account_id}/status", json={"is_active": False}, headers=_h(sysadmin))
    assert ok.status_code == 200


@pytest.mark.parametrize("url", [
    "javascript:alert(document.cookie)",
    "http://169.254.169.254/latest/meta-data/",
    "http://localhost:8000/admin",
    "http://10.1.2.3/x",
    "http://2130706433/",
    "file:///etc/passwd",
])
def test_unsafe_links_are_refused(url):
    """E-11."""
    with pytest.raises(UnsafeUrlError):
        validate_public_url(url)


def test_public_links_are_kept():
    assert validate_public_url(" https://drive.google.com/file/d/1 ") == "https://drive.google.com/file/d/1"


def test_second_review_of_the_same_submission_gets_409(client, world):
    """E-12: once a decision is made the task left IN_REVIEW, so a repeat is refused."""
    acc, ids = world
    first = client.put(f"/api/v1/tasks/{ids['task']}/review", json={"decision": "APPROVE"}, headers=_h(acc["lead"]))
    assert first.status_code == 200, first.text
    second = client.put(f"/api/v1/tasks/{ids['task']}/review", json={"decision": "APPROVE"}, headers=_h(acc["lead"]))
    assert second.status_code in (400, 409)


def test_client_downloads_own_deliverable_only(client, world):
    """R2-53: the owning client gets a file; another client gets 404."""
    acc, ids = world
    listed = client.get(f"/api/v1/client/projects/{ids['proj_a']}/deliverables", headers=_h(acc["client_a"]))
    assert listed.status_code == 200
    assert listed.json()[0]["download_url"] == f"/api/v1/client/deliverables/{ids['deliverable']}/file"
    ok = client.get(f"/api/v1/client/deliverables/{ids['deliverable']}/file", headers=_h(acc["client_a"]))
    assert ok.status_code == 200
    assert ok.headers["content-type"] == "application/pdf"
    assert ok.content.startswith(b"%PDF")
    other = client.get(f"/api/v1/client/deliverables/{ids['deliverable']}/file", headers=_h(acc["client_b"]))
    assert other.status_code == 404
