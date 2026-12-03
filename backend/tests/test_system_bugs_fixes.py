"""Regression tests for System Testing Bug Fixes (D-03, D-04, D-07..D-11, D-15, D-20, D-21, D-24)."""
from datetime import date, timedelta
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.security import create_access_token, hash_password
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.models.client import Client
from app.models.department import Department
from app.models.employee import Employee
from app.models.enums import CommonStatus, PriorityLevel, ProjectStatus, TaskStatus, UserType
from app.models.leave import LeaveType
from app.models.notification import Notification
from app.models.project import Project, ProjectAssignment
from app.models.project_manager import ProjectManager
from app.models.system_parameter import SystemParameter
from app.models.task import Task
from app.models.team import Team, TeamMember
from app.models.user_account import UserAccount


@pytest.fixture(scope="module")
def sys_client():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    factory = sessionmaker(autocommit=False, autoflush=False, bind=engine)

    def override_get_db():
        db = factory()
        try:
            yield db
        finally:
            db.close()

    prev = app.dependency_overrides.get(get_db)
    app.dependency_overrides[get_db] = override_get_db

    db = factory()
    dept1 = Department(name="Engineering", description="Eng")
    dept2 = Department(name="Product", description="Prod")
    db.add_all([dept1, dept2])
    db.flush()

    admin_acc = UserAccount(account_id=uuid4(), email="admin.sys@test.com", password_hash=hash_password("Pass@123"), user_type=UserType.ADMIN, is_active=True)
    hr_acc = UserAccount(account_id=uuid4(), email="hr.sys@test.com", password_hash=hash_password("Pass@123"), user_type=UserType.HR, is_active=True)
    pm_acc = UserAccount(account_id=uuid4(), email="pm.sys@test.com", password_hash=hash_password("Pass@123"), user_type=UserType.PM, is_active=True)
    emp_acc = UserAccount(account_id=uuid4(), email="emp.sys@test.com", password_hash=hash_password("Pass@123"), user_type=UserType.EMPLOYEE, is_active=True)
    cli_acc = UserAccount(account_id=uuid4(), email="cli.sys@test.com", password_hash=hash_password("Pass@123"), user_type=UserType.CLIENT, is_active=True)
    db.add_all([admin_acc, hr_acc, pm_acc, emp_acc, cli_acc])
    db.flush()

    pm = ProjectManager(account_id=pm_acc.account_id, emp_code="PM-100", full_name="PM Sys", email=pm_acc.email, dept_id=dept1.dept_id, date_of_joining=date(2025, 1, 1))
    emp = Employee(account_id=emp_acc.account_id, emp_code="EMP-100", full_name="Emp Sys", email=emp_acc.email, dept_id=dept1.dept_id, designation="Dev", date_of_joining=date(2025, 1, 1))
    cli = Client(account_id=cli_acc.account_id, company_name="Acme", contact_person="Cli", email=cli_acc.email)
    db.add_all([pm, emp, cli])
    db.flush()

    proj = Project(project_code="SYS-1", name="Sys Project", pm_id=pm.pm_id, client_id=cli.client_id, start_date=date(2026, 1, 1), end_date=date(2026, 12, 31), status=ProjectStatus.ACTIVE)
    db.add(proj)
    db.flush()

    db.add(ProjectAssignment(project_id=proj.project_id, emp_id=emp.emp_id, role_in_project="Dev"))
    team = Team(dept_id=dept1.dept_id, project_id=proj.project_id, name="Core Team", lead_emp_id=emp.emp_id)
    db.add(team)
    db.flush()
    db.add(TeamMember(team_id=team.team_id, emp_id=emp.emp_id))

    db.add(SystemParameter(key="session_timeout_minutes", value="15", value_type="integer", description="Session timeout"))
    db.add(SystemParameter(key="failed_login_threshold", value="5", value_type="integer", description="Failed login threshold"))
    db.commit()

    def tok(acc):
        return {"Authorization": f"Bearer {create_access_token(data={'sub': str(acc.account_id), 'email': acc.email, 'user_type': acc.user_type.value})}"}

    ctx = {
        "client": TestClient(app),
        "db": factory,
        "admin": tok(admin_acc),
        "hr": tok(hr_acc),
        "pm": tok(pm_acc),
        "emp": tok(emp_acc),
        "cli": tok(cli_acc),
        "emp_id": emp.emp_id,
        "emp_acc_id": emp_acc.account_id,
        "dept2_id": dept2.dept_id,
        "proj_id": proj.project_id,
        "team_id": team.team_id,
    }
    db.close()
    yield ctx

    if prev is None:
        app.dependency_overrides.pop(get_db, None)
    else:
        app.dependency_overrides[get_db] = prev
    engine.dispose()


def test_d03_d04_system_parameter_validation(sys_client):
    c = sys_client["client"]
    assert c.put("/api/v1/admin/system-params/session_timeout_minutes", json={"value": "-5"}, headers=sys_client["admin"]).status_code == 400
    assert c.put("/api/v1/admin/system-params/session_timeout_minutes", json={"value": "30"}, headers=sys_client["admin"]).status_code == 200
    assert c.put("/api/v1/admin/system-params/failed_login_threshold", json={"value": "0"}, headers=sys_client["admin"]).status_code == 400
    assert c.put("/api/v1/admin/system-params/failed_login_threshold", json={"value": "3"}, headers=sys_client["admin"]).status_code == 200


def test_d07_hr_can_update_employee_record(sys_client):
    c = sys_client["client"]
    r = c.put(
        f"/api/v1/employees/{sys_client['emp_id']}",
        json={"full_name": "Emp Updated", "designation": "Senior Dev", "dept_id": sys_client["dept2_id"]},
        headers=sys_client["hr"],
    )
    assert r.status_code == 200
    assert r.json()["full_name"] == "Emp Updated"
    assert r.json()["designation"] == "Senior Dev"


def test_d08_leave_policy_supports_region(sys_client):
    c = sys_client["client"]
    r = c.post(
        "/api/v1/leave/policies",
        json={"name": "India Regional Leave", "yearly_quota": 12, "is_paid": True, "region": "India"},
        headers=sys_client["hr"],
    )
    assert r.status_code == 201
    assert r.json()["region"] == "India"


def test_d09_d10_task_creation_and_24h_reminder_notifications(sys_client):
    c = sys_client["client"]
    tomorrow = (date.today() + timedelta(days=1)).isoformat()
    r = c.post(
        "/api/v1/tasks",
        json={
            "project_id": sys_client["proj_id"],
            "team_id": sys_client["team_id"],
            "assigned_to": sys_client["emp_id"],
            "title": "Due Tomorrow Task",
            "priority": "HIGH",
            "due_date": tomorrow,
        },
        headers=sys_client["pm"],
    )
    assert r.status_code == 201
    sweep = c.post("/api/v1/tasks/check-overdue", headers=sys_client["admin"])
    assert sweep.status_code == 200

    notifs = c.get("/api/v1/notifications/my", headers=sys_client["emp"]).json()["items"]
    types = {n["type"] for n in notifs}
    assert "TASK_ASSIGNED" in types
    assert "TASK_DEADLINE_APPROACHING" in types


def test_d11_employee_can_hide_workload_from_pm(sys_client):
    c = sys_client["client"]
    assert c.get(f"/api/v1/employees/{sys_client['emp_id']}/workload", headers=sys_client["pm"]).status_code == 200
    r = c.put("/api/v1/profile/me", json={"workload_visible": False}, headers=sys_client["emp"])
    assert r.status_code == 200
    assert r.json()["workload_visible"] is False
    assert c.get(f"/api/v1/employees/{sys_client['emp_id']}/workload", headers=sys_client["pm"]).status_code == 403
    assert c.get(f"/api/v1/employees/{sys_client['emp_id']}/workload", headers=sys_client["emp"]).status_code == 200


def test_d20_pm_can_remove_team_member(sys_client):
    c = sys_client["client"]
    r = c.delete(
        f"/api/v1/projects/{sys_client['proj_id']}/teams/{sys_client['team_id']}/members/{sys_client['emp_id']}",
        headers=sys_client["pm"],
    )
    assert r.status_code == 204


def test_d21_client_report_supports_csv_spreadsheet(sys_client):
    c = sys_client["client"]
    r = c.get(f"/api/v1/client/projects/{sys_client['proj_id']}/report/export?format=csv", headers=sys_client["cli"])
    assert r.status_code == 200
    assert "text/csv" in r.headers["content-type"]
    assert "Sys Project" in r.text


def test_d24_fifth_wrong_password_includes_lock_message(sys_client):
    c = sys_client["client"]
    for i in range(5):
        r = c.post("/api/v1/auth/login", json={"email": "emp.sys@test.com", "password": "WrongPassword!"})
        assert r.status_code == 401
        if i == 4:
            assert "locked" in r.json()["detail"].lower()
