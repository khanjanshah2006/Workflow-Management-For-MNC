"""Targeted tests for Admin endpoints, filters, backup execution paths, and system parameter validation."""

import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import settings
from app.core.security import create_access_token
from app.db.base import Base
from app.db.session import get_db
from app.features.admin.service import AdminService, InvalidParameterValueError
from app.main import app
from app.models.enums import UserType
from app.models.system_backup_log import SystemBackupLog
from app.models.system_parameter import SystemParameter
from app.models.user_account import UserAccount


@pytest.fixture
def env(tmp_path):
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
    admin = UserAccount(account_id=uuid4(), email="admin@adm.com", password_hash="x", user_type=UserType.ADMIN, is_active=True)
    sysadmin = UserAccount(account_id=uuid4(), email="sys@adm.com", password_hash="x", user_type=UserType.SYSTEM_ADMIN, is_active=True)
    emp = UserAccount(account_id=uuid4(), email="emp@adm.com", password_hash="x", user_type=UserType.EMPLOYEE, is_active=True)
    inactive = UserAccount(account_id=uuid4(), email="old@adm.com", password_hash="x", user_type=UserType.PM, is_active=False)
    db.add_all([admin, sysadmin, emp, inactive])
    db.add(SystemParameter(key="maintenance_mode", value="false", value_type="boolean", description="Maint"))
    db.add(SystemParameter(key="extra_cfg", value='{"a":1}', value_type="json", description="JSON cfg"))
    db.commit()

    def headers(acc: UserAccount) -> dict[str, str]:
        tok = create_access_token({"sub": str(acc.account_id), "email": acc.email, "user_type": acc.user_type.value})
        return {"Authorization": f"Bearer {tok}"}

    client = TestClient(app)
    yield {
        "db": db,
        "client": client,
        "headers": headers,
        "admin": admin,
        "sysadmin": sysadmin,
        "emp": emp,
        "inactive": inactive,
        "tmp_path": tmp_path,
    }

    db.close()
    if prev is None:
        app.dependency_overrides.pop(get_db, None)
    else:
        app.dependency_overrides[get_db] = prev
    engine.dispose()


def test_admin_user_filters_and_error_branches(env):
    c = env["client"]
    h = env["headers"]

    # Repository filter combinations (search, user_type, is_active)
    filtered = c.get("/api/v1/admin/users?search=old&user_type=PM&is_active=false", headers=h(env["admin"]))
    assert filtered.status_code == 200
    assert filtered.json()["total"] == 1

    # Create account conflicts/permissions
    assert (
        c.post(
            "/api/v1/admin/users",
            json={"email": "emp@adm.com", "password": "Password123!", "user_type": "EMPLOYEE"},
            headers=h(env["admin"]),
        ).status_code
        == 409
    )
    assert (
        c.post(
            "/api/v1/admin/users",
            json={"email": "newadm@adm.com", "password": "Password123!", "user_type": "ADMIN"},
            headers=h(env["sysadmin"]),
        ).status_code
        == 403
    )

    # Get user 200 + 404
    assert c.get(f"/api/v1/admin/users/{env['emp'].account_id}", headers=h(env["admin"])).status_code == 200
    assert c.get(f"/api/v1/admin/users/{uuid4()}", headers=h(env["admin"])).status_code == 404

    # Update status 200 + 404
    st = c.patch(
        f"/api/v1/admin/users/{env['emp'].account_id}/status",
        json={"is_active": False},
        headers=h(env["admin"]),
    )
    assert st.status_code == 200
    assert st.json()["is_active"] is False
    assert (
        c.patch(f"/api/v1/admin/users/{uuid4()}/status", json={"is_active": True}, headers=h(env["admin"])).status_code
        == 404
    )

    # Update role 404 + 403 (sysadmin assigning ADMIN)
    assert (
        c.patch(f"/api/v1/admin/users/{uuid4()}/role", json={"user_type": "HR"}, headers=h(env["admin"])).status_code
        == 404
    )
    assert (
        c.patch(
            f"/api/v1/admin/users/{env['emp'].account_id}/role",
            json={"user_type": "ADMIN"},
            headers=h(env["sysadmin"]),
        ).status_code
        == 403
    )

    # Reset password 404
    assert (
        c.post(
            f"/api/v1/admin/users/{uuid4()}/reset-password",
            json={"new_password": "Password999!"},
            headers=h(env["admin"]),
        ).status_code
        == 404
    )


def test_admin_system_params_validation_and_backup_paths(env, monkeypatch):
    # Direct validate_parameter_value edge branches
    AdminService.validate_parameter_value("string", "hello")
    AdminService.validate_parameter_value("boolean", "true")
    AdminService.validate_parameter_value("json", '{"ok": true}')
    with pytest.raises(InvalidParameterValueError):
        AdminService.validate_parameter_value("boolean", "maybe")
    with pytest.raises(InvalidParameterValueError):
        AdminService.validate_parameter_value("json", "{not json")
    with pytest.raises(InvalidParameterValueError):
        AdminService.validate_parameter_value("string", 123)

    db = env["db"]
    c = env["client"]
    h = env["headers"]

    # Elevated access naive datetime normalization + non-ADMIN guard
    naive_future = (datetime.now(timezone.utc) + timedelta(hours=2)).replace(tzinfo=None)
    assert (
        c.post(
            "/api/v1/admin/elevated-access",
            json={
                "user_id": str(env["emp"].account_id),
                "granted_role": "PM",
                "expires_at": naive_future.isoformat(),
                "reason": "Temporary PM cover",
            },
            headers=h(env["admin"]),
        ).status_code
        == 201
    )

    # Backup status WARNING when failed log is newer than success log
    old_ok = SystemBackupLog(backup_type="MANUAL", status="COMPLETED", created_at=datetime.now(timezone.utc) - timedelta(hours=2))
    new_fail = SystemBackupLog(backup_type="MANUAL", status="FAILED", created_at=datetime.now(timezone.utc) - timedelta(minutes=1))
    db.add_all([old_ok, new_fail])
    db.commit()
    assert c.get("/api/v1/admin/system/backup-status", headers=h(env["admin"])).json()["status"] == "WARNING"

    # Trigger backup under SQLite: missing file fails, real file succeeds
    tmp = env["tmp_path"]
    backup_dir = tmp / "backups"
    monkeypatch.setattr(settings, "env", "development")
    monkeypatch.setattr(settings, "backup_dir", str(backup_dir))

    monkeypatch.setattr(settings, "database_url_raw", f"sqlite:///{tmp / 'missing.db'}")
    fail_res = c.post("/api/v1/admin/backup/trigger", headers=h(env["admin"]))
    assert fail_res.status_code == 503

    real_sqlite = tmp / "real.db"
    conn = sqlite3.connect(str(real_sqlite))
    conn.execute("CREATE TABLE t (id INTEGER PRIMARY KEY)")
    conn.commit()
    conn.close()
    monkeypatch.setattr(settings, "database_url_raw", f"sqlite:///{real_sqlite}")
    ok_res = c.post("/api/v1/admin/backup/trigger", headers=h(env["admin"]))
    assert ok_res.status_code == 201
    assert ok_res.json()["status"] == "COMPLETED"

    # PostgreSQL pg_dump branches (mocked binary & subprocess)
    fake_dump = tmp / "pg_dump"
    fake_dump.write_text("#!/bin/sh\n")
    monkeypatch.setattr(settings, "database_url_raw", "postgresql://postgres:secret@db.example.com:5432/postgres")
    monkeypatch.setattr(settings, "pg_dump_path", str(fake_dump))

    def fake_run_ok(cmd, **_kwargs):
        out_idx = cmd.index("--file") + 1
        Path(cmd[out_idx]).write_bytes(b"PGDMP-DATA")
        return SimpleNamespace(returncode=0, stderr="")

    monkeypatch.setattr("app.features.admin.service.subprocess.run", fake_run_ok)
    pg_ok = c.post("/api/v1/admin/backup/trigger", headers=h(env["admin"]))
    assert pg_ok.status_code == 201
    assert pg_ok.json()["status"] == "COMPLETED"

    # pg_dump non-zero exit code -> 503 & FAILED log
    monkeypatch.setattr(
        "app.features.admin.service.subprocess.run",
        lambda *_a, **_kw: SimpleNamespace(returncode=2, stderr="connection refused"),
    )
    pg_fail = c.post("/api/v1/admin/backup/trigger", headers=h(env["admin"]))
    assert pg_fail.status_code == 503

    # Invalid configured pg_dump_path -> 503
    monkeypatch.setattr(settings, "pg_dump_path", str(tmp / "nonexistent_pg_dump"))
    assert c.post("/api/v1/admin/backup/trigger", headers=h(env["admin"])).status_code == 503

    # D-05: In production when pg_dump is not configured, falls back to logical snapshot (201 COMPLETED)
    monkeypatch.setattr(settings, "pg_dump_path", None)
    monkeypatch.setattr(settings, "env", "production")
    monkeypatch.setattr("app.features.admin.service.shutil.which", lambda _cmd: None)
    prod_res = c.post("/api/v1/admin/backup/trigger", headers=h(env["admin"]))
    assert prod_res.status_code == 201
    assert prod_res.json()["status"] == "COMPLETED"


def test_admin_service_status_role_unlock_and_backup_warning(env, monkeypatch):
    c = env["client"]
    h = env["headers"]
    db = env["db"]

    missing_id = uuid4()
    # update_status 404
    assert c.patch(f"/api/v1/admin/users/{missing_id}/status", json={"is_active": False}, headers=h(env["admin"])).status_code == 404
    # update_role 404, self-change 403, SYSTEM_ADMIN -> ADMIN 403, ADMIN -> ADMIN 200
    assert c.patch(f"/api/v1/admin/users/{missing_id}/role", json={"user_type": "PM"}, headers=h(env["admin"])).status_code == 404
    assert c.patch(f"/api/v1/admin/users/{env['admin'].account_id}/role", json={"user_type": "PM"}, headers=h(env["admin"])).status_code == 403
    assert c.patch(f"/api/v1/admin/users/{env['emp'].account_id}/role", json={"user_type": "ADMIN"}, headers=h(env["sysadmin"])).status_code == 403
    ok_role = c.patch(f"/api/v1/admin/users/{env['emp'].account_id}/role", json={"user_type": "ADMIN"}, headers=h(env["admin"]))
    assert ok_role.status_code == 200
    assert ok_role.json()["user_type"] == "ADMIN"

    # unlock_account: 404, not locked (expired), and active lock cleared
    assert c.post(f"/api/v1/admin/users/{missing_id}/unlock", headers=h(env["admin"])).status_code == 404
    env["emp"].locked_until = datetime.now(timezone.utc) - timedelta(minutes=1)
    env["emp"].failed_login_count = 3
    db.commit()
    assert c.post(f"/api/v1/admin/users/{env['emp'].account_id}/unlock", headers=h(env["admin"])).status_code == 409
    env["emp"].locked_until = datetime.now(timezone.utc) + timedelta(minutes=15)
    env["emp"].failed_login_count = 5
    db.commit()
    unlocked = c.post(f"/api/v1/admin/users/{env['emp'].account_id}/unlock", headers=h(env["admin"]))
    assert unlocked.status_code == 200
    db.refresh(env["emp"])
    assert env["emp"].failed_login_count == 0
    assert env["emp"].locked_until is None

    # backup_status WARNING when latest failure > latest success, and mode="github-actions" in production
    now = datetime.now(timezone.utc)
    db.add(SystemBackupLog(triggered_by_account_id=env["admin"].account_id, backup_type="ON_DEMAND", status="COMPLETED", created_at=now - timedelta(hours=2)))
    db.add(SystemBackupLog(triggered_by_account_id=env["admin"].account_id, backup_type="ON_DEMAND", status="FAILED", created_at=now - timedelta(minutes=5)))
    db.commit()
    monkeypatch.setattr(settings, "env", "production")
    status_res = c.get("/api/v1/admin/system/backup-status", headers=h(env["admin"]))
    assert status_res.status_code == 200
    body = status_res.json()
    assert body["status"] == "WARNING"
    assert body["recent_failures_count"] == 1
    assert body["mode"] == "github-actions"
    assert "Warning:" in body["details"]
