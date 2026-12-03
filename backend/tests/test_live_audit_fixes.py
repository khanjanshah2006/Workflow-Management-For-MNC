"""Regression tests for live security & functional audit findings (VULN-01..04, BUG-01)."""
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
from app.models.department import Department
from app.models.employee import Employee
from app.models.enums import UserType
from app.models.user_account import UserAccount


@pytest.fixture(scope="module")
def audit_client():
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

    previous = app.dependency_overrides.get(get_db)
    app.dependency_overrides[get_db] = override_get_db

    db = factory()
    dept = Department(name="Engineering", description="Core engineering")
    db.add(dept)
    db.flush()

    client_acc = UserAccount(
        account_id=uuid4(),
        email="client.audit@worksphere.test",
        password_hash="x",
        user_type=UserType.CLIENT,
        is_active=True,
    )
    emp_acc = UserAccount(
        account_id=uuid4(),
        email="emp.audit@worksphere.test",
        password_hash="x",
        user_type=UserType.EMPLOYEE,
        is_active=True,
    )
    db.add_all([client_acc, emp_acc])
    db.flush()

    emp = Employee(
        account_id=emp_acc.account_id,
        emp_code="EMP-9001",
        full_name="Audit Employee",
        email=emp_acc.email,
        dept_id=dept.dept_id,
        designation="Engineer",
        date_of_joining=date(2026, 1, 1),
    )
    db.add(emp)
    db.commit()

    client_token = create_access_token(data={
        "sub": str(client_acc.account_id),
        "email": client_acc.email,
        "user_type": UserType.CLIENT.value,
    })
    emp_token = create_access_token(data={
        "sub": str(emp_acc.account_id),
        "email": emp_acc.email,
        "user_type": UserType.EMPLOYEE.value,
    })
    db.close()

    yield TestClient(app), client_token, emp_token

    if previous is None:
        app.dependency_overrides.pop(get_db, None)
    else:
        app.dependency_overrides[get_db] = previous
    engine.dispose()


@pytest.mark.parametrize(
    "path",
    [
        "/api/v1/projects",
        "/api/v1/projects/1",
        "/api/v1/projects/1/tasks",
        "/api/v1/employees",
        "/api/v1/employees/1",
        "/api/v1/departments",
        "/api/v1/departments/1",
        "/api/v1/leave/policies",
    ],
)
def test_client_blocked_from_internal_endpoints(audit_client, path):
    """External CLIENT accounts must receive 403 on internal corporate endpoints."""
    client, client_token, _ = audit_client
    resp = client.get(path, headers={"Authorization": f"Bearer {client_token}"})
    assert resp.status_code == 403


def test_employee_can_list_projects_and_internal_catalogs(audit_client):
    """EMPLOYEE listing /api/v1/projects must return 200 (never 500)."""
    client, _, emp_token = audit_client
    headers = {"Authorization": f"Bearer {emp_token}"}
    assert client.get("/api/v1/projects", headers=headers).status_code == 200
    assert client.get("/api/v1/departments", headers=headers).status_code == 200
    assert client.get("/api/v1/leave/policies", headers=headers).status_code == 200


def test_security_headers_present(audit_client):
    """Responses include X-Content-Type-Options, X-Frame-Options, and Referrer-Policy."""
    client, _, _ = audit_client
    resp = client.get("/api/v1/auth/me")
    assert resp.headers.get("x-content-type-options") == "nosniff"
    assert resp.headers.get("x-frame-options") == "DENY"
    assert resp.headers.get("referrer-policy") == "strict-origin-when-cross-origin"


def test_docs_disabled_by_default_in_production():
    """ENABLE_DOCS defaults to False when ENV=production."""
    from app.core.config import Settings

    assert Settings.from_env({"ENV": "production"}).enable_docs is False
    assert Settings.from_env({"ENV": "production", "ENABLE_DOCS": "true"}).enable_docs is True
    assert Settings.from_env({"ENV": "development"}).enable_docs is True


def test_get_project_deliverables_route_registered(audit_client):
    """GET /api/v1/projects/{id}/deliverables no longer returns 405 Method Not Allowed."""
    client, client_token, _ = audit_client
    resp = client.get(
        "/api/v1/projects/1/deliverables",
        headers={"Authorization": f"Bearer {client_token}"},
    )
    assert resp.status_code == 403
