"""Client companies API (walkthrough bug 36)."""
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
from app.models.enums import UserType
from app.models.user_account import UserAccount


@pytest.fixture()
def factory():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(bind=engine)
    f = sessionmaker(autocommit=False, autoflush=False, bind=engine)

    def override():
        db = f()
        try:
            yield db
        finally:
            db.close()

    prev = app.dependency_overrides.get(get_db)
    app.dependency_overrides[get_db] = override
    yield f
    if prev is None:
        app.dependency_overrides.pop(get_db, None)
    else:
        app.dependency_overrides[get_db] = prev
    engine.dispose()


def _acc(f, email, user_type):
    db = f()
    a = UserAccount(account_id=uuid4(), email=email, password_hash=hash_password("Pass12345!"), user_type=user_type, is_active=True)
    db.add(a)
    db.commit()
    db.refresh(a)
    db.close()
    return a


def _h(a):
    return {"Authorization": "Bearer " + create_access_token(data={"sub": str(a.account_id), "email": a.email, "user_type": a.user_type.value})}


BODY = {"company_name": "Acme Corp", "contact_person": "Jane Doe", "email": "Jane@Acme.com", "phone": "+91 98765 43210"}


def test_pm_adds_and_lists_clients(factory):
    c = TestClient(app)
    pm = _acc(factory, "pm@test.com", UserType.PM)
    res = c.post("/api/v1/clients", json=BODY, headers=_h(pm))
    assert res.status_code == 201
    body = res.json()
    assert body["company_name"] == "Acme Corp" and body["email"] == "jane@acme.com"
    assert body["has_portal_account"] is False
    listed = c.get("/api/v1/clients", headers=_h(pm))
    assert [x["company_name"] for x in listed.json()] == ["Acme Corp"]


def test_duplicates_rejected_and_employees_forbidden(factory):
    c = TestClient(app)
    hr = _acc(factory, "hr@test.com", UserType.HR)
    emp = _acc(factory, "emp@test.com", UserType.EMPLOYEE)
    assert c.post("/api/v1/clients", json=BODY, headers=_h(hr)).status_code == 201
    assert c.post("/api/v1/clients", json=BODY, headers=_h(hr)).status_code == 409
    other_email = {**BODY, "email": "other@acme.com"}
    assert c.post("/api/v1/clients", json=other_email, headers=_h(hr)).status_code == 409  # same company name
    assert c.post("/api/v1/clients", json={**BODY, "company_name": "Globex", "email": "x@globex.com"}, headers=_h(emp)).status_code == 403
    assert c.get("/api/v1/clients", headers=_h(emp)).status_code == 403


def test_client_links_to_existing_portal_account_and_admin_created_login(factory):
    c = TestClient(app)
    admin = _acc(factory, "admin@test.com", UserType.ADMIN)
    portal = _acc(factory, "jane@acme.com", UserType.CLIENT)
    res = c.post("/api/v1/clients", json=BODY, headers=_h(admin))
    assert res.json()["has_portal_account"] is True

    # A client company added first is linked when the admin later creates its login
    c.post("/api/v1/clients", json={**BODY, "company_name": "Globex", "email": "ops@globex.com"}, headers=_h(admin))
    created = c.post("/api/v1/admin/users", json={"email": "ops@globex.com", "password": "TempPass789!", "user_type": "CLIENT"}, headers=_h(admin))
    assert created.status_code in (200, 201)
    db = factory()
    globex = db.query(Client).filter(Client.company_name == "Globex").first()
    assert str(globex.account_id) == created.json()["account_id"]
    assert str(db.query(Client).filter(Client.company_name == "Acme Corp").first().account_id) == str(portal.account_id)
    db.close()


def test_project_manager_list_for_admin_picker(factory):
    from app.models.project_manager import ProjectManager
    from datetime import date
    c = TestClient(app)
    admin = _acc(factory, "admin9@test.com", UserType.ADMIN)
    emp = _acc(factory, "emp9@test.com", UserType.EMPLOYEE)
    db = factory()
    db.add(ProjectManager(emp_code="EMP-9", full_name="Arjun Rao", email="pmarjun@test.com", date_of_joining=date(2026, 12, 2)))
    db.commit()
    db.close()
    res = c.get("/api/v1/project-managers", headers=_h(admin))
    assert res.status_code == 200
    assert [(r["full_name"], r["email"]) for r in res.json()] == [("Arjun Rao", "pmarjun@test.com")]
    assert c.get("/api/v1/project-managers", headers=_h(emp)).status_code == 403
