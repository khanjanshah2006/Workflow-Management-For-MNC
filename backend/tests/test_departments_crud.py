"""Unit and API tests for Department CRUD, schemas, and team error branches (US-05, US-37)."""

from datetime import date
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.security import create_access_token
from app.db.base import Base
from app.db.session import get_db
from app.features.departments import service as dept_service
from app.features.departments.schemas import (
    DepartmentCreate,
    DepartmentTeamCreate,
    DepartmentTeamUpdate,
    DepartmentUpdate,
)
from app.main import app
from app.models.audit_log import AuditLog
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
    hr_acc = UserAccount(account_id=uuid4(), email="hr@dept.com", password_hash="x", user_type=UserType.HR, is_active=True)
    emp_acc = UserAccount(account_id=uuid4(), email="emp@dept.com", password_hash="x", user_type=UserType.EMPLOYEE, is_active=True)
    lead_acc = UserAccount(account_id=uuid4(), email="lead@dept.com", password_hash="x", user_type=UserType.EMPLOYEE, is_active=True)
    db.add_all([hr_acc, emp_acc, lead_acc])
    db.flush()

    lead_emp = Employee(
        account_id=lead_acc.account_id,
        emp_code="D-LEAD",
        full_name="Lead Dev",
        email=lead_acc.email,
        designation="Tech Lead",
        date_of_joining=date(2023, 1, 1),
        status=CommonStatus.ACTIVE,
    )
    active_emp = Employee(
        account_id=emp_acc.account_id,
        emp_code="D-EMP",
        full_name="Active Dev",
        email=emp_acc.email,
        designation="Developer",
        date_of_joining=date(2024, 1, 1),
        status=CommonStatus.ACTIVE,
    )
    inactive_emp = Employee(
        account_id=None,
        emp_code="D-INACT",
        full_name="Inactive Staff",
        email="inactive@dept.com",
        designation="Developer",
        date_of_joining=date(2024, 1, 1),
        status=CommonStatus.INACTIVE,
    )
    db.add_all([lead_emp, active_emp, inactive_emp])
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
        "hr_acc": hr_acc,
        "emp_acc": emp_acc,
        "lead_acc": lead_acc,
        "lead_emp": lead_emp,
        "active_emp": active_emp,
        "inactive_emp": inactive_emp,
    }

    db.close()
    if prev is None:
        app.dependency_overrides.pop(get_db, None)
    else:
        app.dependency_overrides[get_db] = prev
    engine.dispose()


def test_department_schemas_validation():
    created = DepartmentCreate(name="  Engineering  ", description="   ")
    assert created.name == "Engineering"
    assert created.description is None

    with pytest.raises(ValidationError):
        DepartmentCreate(name="   ")

    with pytest.raises(ValidationError):
        DepartmentUpdate()

    with pytest.raises(ValidationError):
        DepartmentUpdate(name=None)

    with pytest.raises(ValidationError):
        DepartmentUpdate(name="   ")

    upd = DepartmentUpdate(description="   ")
    assert upd.description is None

    with pytest.raises(ValidationError):
        DepartmentTeamCreate(name="   ", lead_emp_id=1)

    with pytest.raises(ValidationError):
        DepartmentTeamUpdate(name="   ")


def test_department_crud_endpoints_and_delete(env):
    c = env["client"]
    h = env["headers"]
    db = env["db"]

    # Non-HR/Admin cannot create department
    assert c.post("/api/v1/departments", json={"name": "Blocked"}, headers=h(env["emp_acc"])).status_code == 403

    # Create Engineering & Quality
    r1 = c.post(
        "/api/v1/departments",
        json={"name": "  Engineering ", "description": " Core Systems "},
        headers=h(env["hr_acc"]),
    )
    assert r1.status_code == 201
    d1 = r1.json()
    assert d1["name"] == "Engineering"

    # Duplicate name case-insensitive -> 409
    assert c.post("/api/v1/departments", json={"name": "engineering"}, headers=h(env["hr_acc"])).status_code == 409

    r2 = c.post("/api/v1/departments", json={"name": "Quality", "description": "QA"}, headers=h(env["hr_acc"]))
    assert r2.status_code == 201
    d2_id = r2.json()["dept_id"]

    # List & Get
    listed = c.get("/api/v1/departments?skip=0&limit=10", headers=h(env["emp_acc"]))
    assert listed.status_code == 200
    assert listed.headers["X-Total-Count"] == "2"

    assert c.get(f"/api/v1/departments/{d1['dept_id']}", headers=h(env["emp_acc"])).status_code == 200
    assert c.get("/api/v1/departments/99999", headers=h(env["emp_acc"])).status_code == 404

    # Update missing (404), duplicate name collision (409), valid update (200)
    assert (
        c.put("/api/v1/departments/99999", json={"name": "New"}, headers=h(env["hr_acc"])).status_code == 404
    )
    assert (
        c.put(f"/api/v1/departments/{d1['dept_id']}", json={"name": "Quality"}, headers=h(env["hr_acc"])).status_code
        == 409
    )
    upd = c.put(
        f"/api/v1/departments/{d1['dept_id']}",
        json={"name": "Platform Engineering", "description": "Cloud & API"},
        headers=h(env["hr_acc"]),
    )
    assert upd.status_code == 200
    assert upd.json()["name"] == "Platform Engineering"

    # Delete department service + 404
    dept_service.delete_department(db, d2_id, actor_account_id=env["hr_acc"].account_id)
    assert c.get(f"/api/v1/departments/{d2_id}", headers=h(env["emp_acc"])).status_code == 404
    with pytest.raises(dept_service.DepartmentNotFoundError):
        dept_service.delete_department(db, 99999)
    assert db.query(AuditLog).filter(AuditLog.entity_name == "DEPARTMENT").count() >= 4


def test_department_team_error_paths_and_tasks_endpoint(env):
    c = env["client"]
    h = env["headers"]

    dept_id = c.post("/api/v1/departments", json={"name": "Ops"}, headers=h(env["hr_acc"])).json()["dept_id"]

    # Create two teams
    t1 = c.post(
        f"/api/v1/departments/{dept_id}/teams",
        json={"name": "Alpha Ops", "lead_emp_id": env["lead_emp"].emp_id, "member_emp_ids": [env["active_emp"].emp_id]},
        headers=h(env["hr_acc"]),
    ).json()
    t2 = c.post(
        f"/api/v1/departments/{dept_id}/teams",
        json={"name": "Beta Ops", "lead_emp_id": env["lead_emp"].emp_id},
        headers=h(env["hr_acc"]),
    ).json()

    # Team tasks stub endpoint (200 for lead/HR, 403 for non-lead member, 404 for missing team)
    assert c.get(f"/api/v1/teams/{t1['team_id']}/tasks", headers=h(env["hr_acc"])).status_code == 200
    assert c.get(f"/api/v1/teams/{t1['team_id']}/tasks", headers=h(env["emp_acc"])).status_code == 403
    assert c.get("/api/v1/teams/99999/tasks", headers=h(env["hr_acc"])).status_code == 404

    # PUT /teams/{id} error paths: missing team (404), inactive lead (400), duplicate name in dept (409)
    assert c.put("/api/v1/teams/99999", json={"name": "Ghost"}, headers=h(env["hr_acc"])).status_code == 404
    assert (
        c.put(
            f"/api/v1/teams/{t1['team_id']}",
            json={"lead_emp_id": env["inactive_emp"].emp_id},
            headers=h(env["hr_acc"]),
        ).status_code
        == 400
    )
    assert (
        c.put(f"/api/v1/teams/{t1['team_id']}", json={"name": "Beta Ops"}, headers=h(env["hr_acc"])).status_code == 409
    )

    # POST /teams/{id}/members error paths: missing team (404), inactive member (400)
    assert (
        c.post("/api/v1/teams/99999/members", json={"emp_ids": [env["active_emp"].emp_id]}, headers=h(env["hr_acc"])).status_code
        == 404
    )
    assert (
        c.post(
            f"/api/v1/teams/{t2['team_id']}/members",
            json={"emp_ids": [env["inactive_emp"].emp_id]},
            headers=h(env["hr_acc"]),
        ).status_code
        == 400
    )

    # DELETE /teams/{id}/members/{emp_id}: missing member (404), cannot remove lead (409)
    assert (
        c.delete(f"/api/v1/teams/{t2['team_id']}/members/{env['active_emp'].emp_id}", headers=h(env["hr_acc"])).status_code
        == 404
    )
    assert (
        c.delete(f"/api/v1/teams/{t1['team_id']}/members/{env['lead_emp'].emp_id}", headers=h(env["hr_acc"])).status_code
        == 409
    )
