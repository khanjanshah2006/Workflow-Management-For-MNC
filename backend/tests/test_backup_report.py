"""Nightly GitHub Actions backups are recorded in the app (walkthrough bugs 8, 9, 20)."""
from app.core.config import settings
from app.models.audit_log import AuditLog
from app.models.enums import UserType
from app.models.system_backup_log import SystemBackupLog
from tests.test_account_password_and_pm_profile import _account, _headers, client, factory  # noqa: F401

URL = "/api/v1/internal/jobs/backup-report"


def test_backup_report_requires_token(client, monkeypatch):  # noqa: F811
    monkeypatch.setattr(settings, "job_token", "")
    assert client.post(URL, json={"status": "COMPLETED"}).status_code == 404
    monkeypatch.setattr(settings, "job_token", "s3cret")
    assert client.post(URL, json={"status": "COMPLETED"}).status_code == 401
    assert client.post(URL, json={"status": "COMPLETED"}, headers={"X-Job-Token": "nope"}).status_code == 401


def test_backup_report_records_backup_audit_and_status(client, factory, monkeypatch):  # noqa: F811
    monkeypatch.setattr(settings, "job_token", "s3cret")
    res = client.post(
        URL,
        json={"status": "COMPLETED", "file_name": "db_backup_20261202.dump.gpg", "file_size_bytes": 19000},
        headers={"X-Job-Token": "s3cret"},
    )
    assert res.status_code == 201
    db = factory()
    log = db.query(SystemBackupLog).one()
    assert (log.status, log.backup_type, log.file_size_bytes) == ("COMPLETED", "SCHEDULED", 19000)
    assert db.query(AuditLog).filter(AuditLog.entity_name == "SYSTEM_BACKUP").count() == 1
    db.close()

    admin = _account(factory, "admin@test.com", UserType.ADMIN)
    status_res = client.get("/api/v1/admin/system/backup-status", headers=_headers(admin))
    assert status_res.status_code == 200
    body = status_res.json()
    assert body["last_successful_backup"] is not None
    assert "PITR" not in body["details"] and "Enterprise" not in body["database"]
    assert "in use (pool size" in body["details"]
