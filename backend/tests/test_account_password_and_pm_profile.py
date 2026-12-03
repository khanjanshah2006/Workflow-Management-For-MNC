"""Own password change, forced change after an admin/HR-set password, and
automatic PM profiles (walkthrough bugs 30, 35, 36)."""
from datetime import date
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.security import create_access_token, hash_password, verify_password
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.models.enums import UserType
from app.models.project_manager import ProjectManager
from app.models.user_account import UserAccount

PASSWORD = "CorrectPass123!"


@pytest.fixture()
def factory():
    engine = create_engine(
        "sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(bind=engine)
    session_factory = sessionmaker(autocommit=False, autoflush=False, bind=engine)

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


def _account(factory, email, user_type, must_change=False):
    db = factory()
    acc = UserAccount(
        account_id=uuid4(),
        email=email,
        password_hash=hash_password(PASSWORD),
        user_type=user_type,
        is_active=True,
        must_change_password=must_change,
    )
    db.add(acc)
    db.commit()
    db.refresh(acc)
    db.close()
    return acc


def _headers(acc):
    token = create_access_token(
        data={"sub": str(acc.account_id), "email": acc.email, "user_type": acc.user_type.value}
    )
    return {"Authorization": f"Bearer {token}"}


def test_user_changes_own_password_and_clears_forced_flag(client, factory):
    acc = _account(factory, "emp@test.com", UserType.EMPLOYEE, must_change=True)
    me = client.get("/api/v1/auth/me", headers=_headers(acc))
    assert me.json()["must_change_password"] is True

    res = client.post(
        "/api/v1/auth/change-password",
        json={"current_password": PASSWORD, "new_password": "BrandNewPass456!"},
        headers=_headers(acc),
    )
    assert res.status_code == 200

    db = factory()
    stored = db.get(UserAccount, acc.account_id)
    assert verify_password("BrandNewPass456!", stored.password_hash)
    assert stored.must_change_password is False
    db.close()
    # The old token is revoked by the change (E-4); the response carries a new one.
    assert client.get("/api/v1/auth/me", headers=_headers(acc)).status_code == 401
    fresh = {"Authorization": f"Bearer {res.json()['access_token']}"}
    assert client.get("/api/v1/auth/me", headers=fresh).json()["must_change_password"] is False


def test_forced_change_blocks_other_apis_until_password_changed(client, factory):
    """E-5: a user with must_change_password can only use the auth endpoints."""
    acc = _account(factory, "forced@test.com", UserType.EMPLOYEE, must_change=True)
    blocked = client.get("/api/v1/notifications/my", headers=_headers(acc))
    assert blocked.status_code == 403
    assert blocked.headers.get("X-Error-Code") == "PASSWORD_CHANGE_REQUIRED"
    assert client.get("/api/v1/auth/me", headers=_headers(acc)).status_code == 200


def test_password_policy_rejects_common_and_overlong_passwords(client, factory):
    """E-3 / E-7: common, letter-only and over-72-byte passwords are refused."""
    acc = _account(factory, "policy@test.com", UserType.EMPLOYEE)
    for bad in ("password", "password1", "abcdefgh", "a1" * 40):
        res = client.post(
            "/api/v1/auth/change-password",
            json={"current_password": PASSWORD, "new_password": bad},
            headers=_headers(acc),
        )
        assert res.status_code == 422, bad


def test_logout_revokes_the_access_token(client, factory):
    """E-4: after logout the same access token no longer works."""
    acc = _account(factory, "logout@test.com", UserType.EMPLOYEE)
    h = _headers(acc)
    assert client.get("/api/v1/auth/me", headers=h).status_code == 200
    assert client.post("/api/v1/auth/logout", headers=h).status_code == 200
    assert client.get("/api/v1/auth/me", headers=h).status_code == 401


def test_change_password_rejects_wrong_current_same_and_short(client, factory):
    acc = _account(factory, "emp2@test.com", UserType.EMPLOYEE)
    h = _headers(acc)
    wrong = client.post(
        "/api/v1/auth/change-password",
        json={"current_password": "nope-nope", "new_password": "BrandNewPass456!"},
        headers=h,
    )
    assert wrong.status_code == 400
    same = client.post(
        "/api/v1/auth/change-password",
        json={"current_password": PASSWORD, "new_password": PASSWORD},
        headers=h,
    )
    assert same.status_code == 400
    short = client.post(
        "/api/v1/auth/change-password",
        json={"current_password": PASSWORD, "new_password": "short"},
        headers=h,
    )
    assert short.status_code == 422
    assert client.post("/api/v1/auth/change-password", json={}).status_code in (401, 403)


def test_admin_reset_and_create_force_a_password_change(client, factory):
    admin = _account(factory, "admin@test.com", UserType.ADMIN)
    target = _account(factory, "target@test.com", UserType.EMPLOYEE)
    res = client.post(
        f"/api/v1/admin/users/{target.account_id}/reset-password",
        json={"new_password": "TempPass789!"},
        headers=_headers(admin),
    )
    assert res.status_code == 200
    db = factory()
    assert db.get(UserAccount, target.account_id).must_change_password is True
    db.close()

    created = client.post(
        "/api/v1/admin/users",
        json={"email": "new@test.com", "password": "TempPass789!", "user_type": "EMPLOYEE"},
        headers=_headers(admin),
    )
    assert created.status_code in (200, 201)
    assert created.json()["must_change_password"] is True


def test_role_change_to_pm_creates_pm_profile(client, factory):
    admin = _account(factory, "admin2@test.com", UserType.ADMIN)
    target = _account(factory, "future.pm@test.com", UserType.EMPLOYEE)
    res = client.patch(
        f"/api/v1/admin/users/{target.account_id}/role",
        json={"user_type": "PM"},
        headers=_headers(admin),
    )
    assert res.status_code == 200
    db = factory()
    profile = db.query(ProjectManager).filter(ProjectManager.account_id == target.account_id).first()
    assert profile is not None
    assert profile.email == "future.pm@test.com"
    assert profile.date_of_joining == date.today()
    db.close()

    # Repeating the change doesn't create a second profile
    client.patch(
        f"/api/v1/admin/users/{target.account_id}/role",
        json={"user_type": "PM"},
        headers=_headers(admin),
    )
    db = factory()
    assert db.query(ProjectManager).filter(ProjectManager.account_id == target.account_id).count() == 1
    db.close()


def test_admin_create_pm_creates_profile(client, factory):
    admin = _account(factory, "admin3@test.com", UserType.ADMIN)
    created = client.post(
        "/api/v1/admin/users",
        json={"email": "pm.created@test.com", "password": "TempPass789!", "user_type": "PM"},
        headers=_headers(admin),
    )
    assert created.status_code in (200, 201)
    db = factory()
    assert db.query(ProjectManager).filter(ProjectManager.email == "pm.created@test.com").count() == 1
    db.close()
