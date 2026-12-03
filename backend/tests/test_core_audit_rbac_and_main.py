"""Targeted unit tests for core utilities, audit logging, RBAC fallbacks, config, task properties, and app lifespan."""

import asyncio
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock
from uuid import uuid4

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core import audit as audit_mod
import app.models  # noqa: F401
from app.core.config import ConfigError, Settings, normalize_database_url, settings
from app.core.deps import get_current_user
from app.core.rbac import require_role
from app.core.security import create_access_token, create_refresh_token, verify_password
from app.db.base import Base
from app.db.session import get_db
from app.features.auth.rate_limit import SlidingWindowLimiter
from app.main import app, lifespan
from app.models.enums import AuditAction, UserType
from app.models.task import TaskSubmission
from app.models.user_account import UserAccount


@pytest.fixture
def db():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()
        engine.dispose()


def test_main_root_and_lifespan_branches(monkeypatch):
    client = TestClient(app)
    res = client.get("/")
    assert res.status_code == 200
    assert res.json()["health_url"] == "/health"

    # Exercise startup pre-warm try/except paths with testing=False
    class GoodSession:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def execute(self, *_args):
            return 1

    class BrokenSession:
        def __enter__(self):
            raise RuntimeError("DB unreachable")

        def __exit__(self, *args):
            return False

    monkeypatch.setattr(settings, "testing", False)
    monkeypatch.setattr("app.main.SessionLocal", lambda: GoodSession())

    async def _run_lifespan():
        async with lifespan(app):
            pass

    asyncio.run(_run_lifespan())

    monkeypatch.setattr("app.main.SessionLocal", lambda: BrokenSession())
    asyncio.run(_run_lifespan())


def test_config_normalization_properties_and_validation_errors():
    assert normalize_database_url("postgres://user:pass@host/db") == "postgresql+psycopg2://user:pass@host/db"
    assert normalize_database_url("sqlite:///wms.db") == "sqlite:///wms.db"

    s = Settings(max_upload_mb=12, job_token="tok-123")
    assert s.MAX_UPLOAD_MB == 12
    assert s.JOB_TOKEN == "tok-123"

    with pytest.raises(ConfigError, match="ENV must be"):
        Settings(env="staging").validate()
    with pytest.raises(ConfigError, match="COOKIE_SAMESITE must be"):
        Settings(cookie_samesite="invalid").validate()


def test_security_deps_and_rbac_fallback_branches(monkeypatch):
    # Bad hash format hits ValueError branch cleanly
    assert verify_password("secret", "not-a-valid-bcrypt-hash") is False

    # Explicit expires_delta on refresh token
    tok = create_refresh_token({"sub": str(uuid4())}, expires_delta=timedelta(minutes=15))
    assert isinstance(tok, str) and len(tok) > 10

    # Missing user and inactive user in get_current_user (monkeypatch AuthRepository.get_by_id)
    missing_tok = create_access_token({"sub": str(uuid4()), "user_type": "EMPLOYEE"})
    monkeypatch.setattr("app.features.auth.repository.AuthRepository.get_by_id", lambda _db, account_id: None)
    with pytest.raises(HTTPException) as exc_missing:
        get_current_user(token=missing_tok, db=MagicMock())
    assert exc_missing.value.status_code == 401

    inactive = SimpleNamespace(account_id=uuid4(), user_type=UserType.EMPLOYEE, is_active=False)
    inactive_tok = create_access_token({"sub": str(inactive.account_id), "user_type": "EMPLOYEE"})
    monkeypatch.setattr("app.features.auth.repository.AuthRepository.get_by_id", lambda _db, account_id: inactive)
    with pytest.raises(HTTPException) as exc_inactive:
        get_current_user(token=inactive_tok, db=MagicMock())
    assert exc_inactive.value.status_code == 403

    # Inline require_role without db (falls back to SessionLocal + catches session errors)
    fake_user = SimpleNamespace(account_id=uuid4(), user_type=UserType.EMPLOYEE)
    with pytest.raises(HTTPException) as exc_rbac_db_err:
        monkeypatch.setattr("app.db.session.SessionLocal", lambda: (_ for _ in ()).throw(RuntimeError("no session")))
        require_role(fake_user, allowed=["ADMIN"], db=None)
    assert exc_rbac_db_err.value.status_code == 403

    # Inline require_role with broken db passed directly hits lines 62-63
    bad_db = MagicMock()
    bad_db.query.side_effect = RuntimeError("db error")
    with pytest.raises(HTTPException) as exc_rbac_inline:
        require_role(fake_user, allowed=["ADMIN"], db=bad_db)
    assert exc_rbac_inline.value.status_code == 403


def test_audit_serialization_parsing_and_error_recovery(db, monkeypatch):
    # Invalid JSON string falls back cleanly
    assert audit_mod._serialize_value("{not valid json}") == "{not valid json}"

    # Serialization raising exception triggers fallback warning + str(val) (lines 74-76)
    monkeypatch.setattr(audit_mod, "_redact_data", lambda _v: (_ for _ in ()).throw(RuntimeError("boom")))
    assert audit_mod._serialize_value({"x": 1}) == "{'x': 1}"
    monkeypatch.undo()

    # _parse_audit_action string + invalid action
    assert audit_mod._parse_audit_action("create") == AuditAction.CREATE
    with pytest.raises(ValueError):
        audit_mod._parse_audit_action("TOTALLY_INVALID")

    # Failure in write_audit_log triggers rollback recovery cleanly
    failing_db = MagicMock()
    failing_db.begin_nested.side_effect = RuntimeError("write failure")
    failing_db.rollback.side_effect = RuntimeError("rollback failed")
    assert audit_mod.write_audit_log(failing_db, AuditAction.CREATE, "EMP", "1", commit=True) is False

    # Async wrapper log_audit_event persists normally
    acc_id = uuid4()
    asyncio.run(
        audit_mod.log_audit_event(
            db=db,
            action="CREATE",
            entity_name="TEST",
            entity_ref_id="99",
            account_id=acc_id,
            old_value={"a": 1},
            new_value={"a": 2},
        )
    )


def test_task_submission_properties_and_rate_limiter_sweep():
    ts = datetime.now(timezone.utc)
    sub = TaskSubmission(task_id=1, remarks="Done", file_url="/api/v1/files/1", submitted_at=ts)
    assert sub.created_at == ts
    assert sub.submission_remarks == "Done"
    assert sub.deliverable_file_url == "/api/v1/files/1"
    assert sub.submission_timestamp == ts
    assert sub.revised_remarks == "Done"
    assert sub.new_file_url == "/api/v1/files/1"

    # Rate limiter sliding-window popleft when stale timestamp precedes window
    limiter = SlidingWindowLimiter(limit=2, window_seconds=1)
    assert limiter.check(("login", "1.2.3.4")) is None
    # Force hit timestamp into the past so while-loop pops it (line 43)
    limiter._hits[("login", "1.2.3.4")][0] -= 5.0
    assert limiter.check(("login", "1.2.3.4")) is None
