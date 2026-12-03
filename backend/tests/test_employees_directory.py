"""Unit and API tests for Employee onboarding, directory search/pagination, and status sync (US-04)."""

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
from app.main import app
from app.models.audit_log import AuditLog
from app.models.department import Department
from app.models.employee import Employee
from app.models.enums import CommonStatus, UserType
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
    dept_eng = Department(name="Engineering", description="Software Engineering")
    dept_qa = Department(name="Quality", description="QA Engineering")
    db.add_all([dept_eng, dept_qa])
    db.flush()

    hr_acc = UserAccount(account_id=uuid4(), email="hr@emp.com", password_hash="x", user_type=UserType.HR, is_active=True)
    sys_acc = UserAccount(account_id=uuid4(), email="sysadmin@emp.com", password_hash="x", user_type=UserType.SYSTEM_ADMIN, is_active=True)
    emp_acc = UserAccount(account_id=uuid4(), email="user@emp.com", password_hash="x", user_type=UserType.EMPLOYEE, is_active=True)
    standalone_acc = UserAccount(account_id=uuid4(), email="standalone@emp.com", password_hash="x", user_type=UserType.EMPLOYEE, is_active=True)
    db.add_all([hr_acc, sys_acc, emp_acc, standalone_acc])
    db.flush()

    seed_emp = Employee(
        account_id=emp_acc.account_id,
        dept_id=dept_eng.dept_id,
        emp_code="EMP-1005",
        full_name="Existing Dev",
        email=emp_acc.email,
        designation="Senior Dev",
        date_of_joining=date(2023, 1, 10),
        status=CommonStatus.ACTIVE,
    )
    orphan_email_emp = Employee(
        account_id=None,
        dept_id=dept_qa.dept_id,
        emp_code="EMP-LEGACY",
        full_name="Legacy Staff",
        email="legacy@emp.com",
        designation="Analyst",
        date_of_joining=date(2022, 6, 1),
        status=CommonStatus.ACTIVE,
    )
    db.add_all([seed_emp, orphan_email_emp])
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
        "dept_eng": dept_eng,
        "dept_qa": dept_qa,
        "hr_acc": hr_acc,
        "sys_acc": sys_acc,
        "emp_acc": emp_acc,
        "standalone_acc": standalone_acc,
        "seed_emp": seed_emp,
    }

    db.close()
    if prev is None:
        app.dependency_overrides.pop(get_db, None)
    else:
        app.dependency_overrides[get_db] = prev
    engine.dispose()


def test_employee_onboarding_auto_code_and_validations(env):
    c = env["client"]
    h = env["headers"]
    db = env["db"]

    # Regular employee forbidden from creating employee
    assert (
        c.post(
            "/api/v1/employees",
            json={
                "full_name": "Blocked",
                "email": "blocked@emp.com",
                "designation": "Dev",
                "date_of_joining": "2026-01-05",
            },
            headers=h(env["emp_acc"]),
        ).status_code
        == 403
    )

    # HR cannot assign ADMIN / SYSTEM_ADMIN role (requires SYSTEM_ADMIN)
    assert (
        c.post(
            "/api/v1/employees",
            json={
                "full_name": "Elevated User",
                "email": "elevated@emp.com",
                "designation": "Admin",
                "date_of_joining": "2026-01-05",
                "user_type": "ADMIN",
            },
            headers=h(env["hr_acc"]),
        ).status_code
        == 403
    )

    # Duplicate email in Employee table -> 409, and standalone UserAccount -> 409
    assert (
        c.post(
            "/api/v1/employees",
            json={
                "full_name": "Dup Legacy",
                "email": "legacy@emp.com",
                "designation": "Analyst",
                "date_of_joining": "2026-01-05",
            },
            headers=h(env["hr_acc"]),
        ).status_code
        == 409
    )
    assert (
        c.post(
            "/api/v1/employees",
            json={
                "full_name": "Dup Account",
                "email": "standalone@emp.com",
                "designation": "Analyst",
                "date_of_joining": "2026-01-05",
            },
            headers=h(env["hr_acc"]),
        ).status_code
        == 409
    )

    # Non-existent dept_id -> 404
    assert (
        c.post(
            "/api/v1/employees",
            json={
                "full_name": "No Dept",
                "email": "nodept@emp.com",
                "designation": "Dev",
                "dept_id": 99999,
                "date_of_joining": "2026-01-05",
            },
            headers=h(env["hr_acc"]),
        ).status_code
        == 404
    )

    # Happy onboarding as HR (auto-generates EMP-1006 & temporary password + UserAccount + AuditLogs)
    res = c.post(
        "/api/v1/employees",
        json={
            "full_name": "Priya Nair",
            "email": "PRIYA.NAIR@emp.com",
            "phone": "+91 9876543210",
            "designation": "Backend Engineer",
            "dept_id": env["dept_eng"].dept_id,
            "date_of_joining": "2026-01-15",
        },
        headers=h(env["hr_acc"]),
    )
    assert res.status_code == 201
    created = res.json()
    assert created["emp_code"] == "EMP-1006"
    assert created["email"] == "priya.nair@emp.com"
    assert created["department"]["name"] == "Engineering"
    assert created["initial_password"]
    assert db.query(AuditLog).filter(AuditLog.entity_name == "EMPLOYEE").count() == 1
    assert db.query(AuditLog).filter(AuditLog.entity_name == "USER_ACCOUNT").count() == 1

    # SYSTEM_ADMIN onboarding an ADMIN succeeds
    admin_emp = c.post(
        "/api/v1/employees",
        json={
            "full_name": "Platform Lead",
            "email": "platform@emp.com",
            "designation": "Admin",
            "date_of_joining": "2026-01-20",
            "user_type": "ADMIN",
            "initial_password": "CustomTemp123!",
        },
        headers=h(env["sys_acc"]),
    )
    assert admin_emp.status_code == 201
    assert admin_emp.json()["emp_code"] == "EMP-1007"
    assert admin_emp.json()["initial_password"] == "CustomTemp123!"


def test_employee_directory_filters_detail_and_status_sync(env):
    c = env["client"]
    h = env["headers"]
    db = env["db"]

    # A plain employee can't browse the directory (E-17); HR can.
    assert c.get("/api/v1/employees", headers=h(env["emp_acc"])).status_code == 403

    # Directory search & department/status filters
    all_res = c.get("/api/v1/employees", headers=h(env["hr_acc"]))
    assert all_res.status_code == 200
    assert int(all_res.headers["X-Total-Count"]) == 2

    search_res = c.get("/api/v1/employees?search=Existing", headers=h(env["hr_acc"]))
    assert search_res.status_code == 200
    assert len(search_res.json()) == 1
    assert search_res.json()[0]["emp_code"] == "EMP-1005"

    dept_res = c.get(f"/api/v1/employees?dept_id={env['dept_qa'].dept_id}&status=ACTIVE", headers=h(env["hr_acc"]))
    assert dept_res.status_code == 200
    assert len(dept_res.json()) == 1
    assert dept_res.json()[0]["department_name"] == "Quality"

    # Get single employee 200 (own record) + 404
    detail = c.get(f"/api/v1/employees/{env['seed_emp'].emp_id}", headers=h(env["emp_acc"]))
    assert detail.status_code == 200
    assert detail.json()["department"]["name"] == "Engineering"
    assert c.get("/api/v1/employees/99999", headers=h(env["emp_acc"])).status_code == 404

    # Deactivate employee -> syncs UserAccount.is_active = False + AuditLog
    deact = c.patch(
        f"/api/v1/employees/{env['seed_emp'].emp_id}/status",
        json={"status": "INACTIVE"},
        headers=h(env["hr_acc"]),
    )
    assert deact.status_code == 200
    assert deact.json()["status"] == CommonStatus.INACTIVE.value
    db.expire_all()
    linked_acc = db.query(UserAccount).filter(UserAccount.account_id == env["emp_acc"].account_id).first()
    assert linked_acc.is_active is False

    # 404 when updating status of missing employee
    assert (
        c.patch(
            "/api/v1/employees/99999/status",
            json={"status": "ACTIVE"},
            headers=h(env["hr_acc"]),
        ).status_code
        == 404
    )
