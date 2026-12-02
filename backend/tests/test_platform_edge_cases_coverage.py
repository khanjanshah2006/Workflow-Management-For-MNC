"""Targeted unit and API tests for core helpers, admin backups/anomalies, auth edge cases, reports, and client portal."""

import asyncio
import json
import mimetypes
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock
from uuid import uuid4

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core import audit as audit_core
from app.core import rbac as rbac_core
from app.core.config import settings
from app.core.deps import get_current_user
from app.core.files import extract_upload_data, save_file
from app.core.security import create_access_token, create_mfa_pending_token, create_refresh_token, hash_password
from app.db.base import Base
from app.db.session import get_db
from app.features.admin.service import AdminService, _json_object
from app.features.auth.service import AuthService, _record_failed_attempt
from app.features.client_portal.schemas import DeliverableCreateIn
from app.features.client_portal.service import ClientPortalService
from app.features.employees import router as employees_router
from app.features.executive import reports as exec_reports
from app.features.executive.repository import ExecutiveRepository
from app.features.projects.schemas import MilestoneUpdate
from app.main import app
from app.models.audit_log import AuditLog
from app.models.client import Client
from app.models.department import Department
from app.models.employee import Employee
from app.models.enums import AuditAction, CommonStatus, MilestoneStatus, ReportFormat, TeamStatus, UserType
from app.models.executive_report import ExecutiveReport
from app.models.project import Project
from app.models.project_manager import ProjectManager
from app.models.team import Team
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


def test_core_files_audit_and_rbac_branches(db, monkeypatch):
    # extract_upload_data variants
    assert extract_upload_data({"filename": "a.txt", "data": "hello"}) == ("a.txt", b"hello", "application/octet-stream")
    assert extract_upload_data({"filename": "b.bin", "content": b"\x01\x02"}) == ("b.bin", b"\x01\x02", "application/octet-stream")

    data_obj = SimpleNamespace(filename="c.txt", data="text", content_type="text/plain")
    assert extract_upload_data(data_obj) == ("c.txt", b"text", "text/plain")

    read_obj_str = SimpleNamespace(filename="d.txt", read=lambda: "str-data", content_type="text/plain")
    assert extract_upload_data(read_obj_str) == ("d.txt", b"str-data", "text/plain")

    read_obj_bytes = SimpleNamespace(filename="e.txt", read=lambda: b"bytes-data", content_type="text/plain")
    assert extract_upload_data(read_obj_bytes) == ("e.txt", b"bytes-data", "text/plain")

    # save_file UUID string / invalid string / fallback pdf & csv mime guesses
    uid = uuid4()
    monkeypatch.setattr(mimetypes, "guess_type", lambda _: (None, None))
    stored_pdf = save_file(db, "TASK_SUBMISSION", {"filename": "r.pdf", "data": b"%PDF-1"}, uploaded_by=str(uid))
    assert stored_pdf.uploaded_by == uid
    assert stored_pdf.content_type == "application/pdf"

    stored_csv = save_file(db, "EXECUTIVE_REPORT", {"filename": "r.csv", "data": "a,b\n1,2"}, uploaded_by="not-a-uuid")
    assert stored_csv.uploaded_by is None
    assert stored_csv.content_type == "text/csv; charset=utf-8"
    monkeypatch.undo()

    # core/audit.py fallback serialization & log_audit_event DB error
    assert audit_core._serialize_value(object()) is not None
    broken_db = MagicMock()
    broken_db.add.side_effect = RuntimeError("audit write fail")
    assert asyncio.run(audit_core.log_audit_event(broken_db, AuditAction.UPDATE, "TASK", "1", uid)) is None

    # core/rbac.py require_role Depends failure branch
    guard = rbac_core.require_role(["ADMIN"])
    with pytest.raises(HTTPException) as exc_rbac:
        guard(current_user=SimpleNamespace(user_type=UserType.EMPLOYEE, role=None, account_id=None), db=db)
    assert exc_rbac.value.status_code == 403


def test_admin_service_backup_pg_dump_and_anomaly_branches(db, monkeypatch, tmp_path):
    assert _json_object("{bad-json") == {}

    admin_acc = UserAccount(email=f"sa-{uuid4().hex[:6]}@t.com", password_hash="x", user_type=UserType.SYSTEM_ADMIN, is_active=True)
    db.add(admin_acc)
    db.commit()

    # Empty DATABASE_URL branch
    monkeypatch.setattr(type(settings), "database_url", property(lambda self: ""))
    monkeypatch.setattr(settings, "backup_dir", str(tmp_path))
    with pytest.raises(HTTPException) as e_empty:
        AdminService.trigger_backup(db, admin_acc, "127.0.0.1")
    assert e_empty.value.status_code == 503

    # Invalid configured PG_DUMP_PATH
    monkeypatch.setattr(
        type(settings),
        "database_url",
        property(lambda self: "postgresql://user:p%40ss@db.example.com:5432/worksphere"),
    )
    monkeypatch.setattr(settings, "pg_dump_path", str(tmp_path / "missing_pg_dump"))
    with pytest.raises(HTTPException):
        AdminService.trigger_backup(db, admin_acc, "127.0.0.1")

    # No pg_dump on PATH
    monkeypatch.setattr(settings, "pg_dump_path", None)
    monkeypatch.setattr("shutil.which", lambda _: None)
    with pytest.raises(HTTPException):
        AdminService.trigger_backup(db, admin_acc, "127.0.0.1")

    # Fake executable pg_dump binary -> test non-zero exit + unlink OSError + sslmode=require + success path
    fake_bin_dir = tmp_path / "pgbin"
    fake_bin_dir.mkdir()
    fake_dump = fake_bin_dir / "pg_dump"
    fake_dump.write_text("#!/bin/sh\necho ok\n")
    monkeypatch.setattr(settings, "pg_dump_path", str(fake_dump))

    def _fail_run(cmd, env=None, **kwargs):
        assert "PGPASSWORD" in env
        assert env.get("PGSSLMODE") == "require"
        return SimpleNamespace(returncode=1, stderr="dump error")

    monkeypatch.setattr("subprocess.run", _fail_run)
    with pytest.raises(HTTPException):
        AdminService.trigger_backup(db, admin_acc, "127.0.0.1")

    # Empty output artifact triggers empty-file RuntimeError
    def _empty_file_run(cmd, **kwargs):
        out_path = Path(cmd[cmd.index("--file") + 1])
        out_path.write_bytes(b"")
        return SimpleNamespace(returncode=0, stderr="")

    monkeypatch.setattr("subprocess.run", _empty_file_run)
    orig_unlink = Path.unlink
    monkeypatch.setattr(Path, "unlink", lambda self, *a, **kw: (_ for _ in ()).throw(OSError("perm")))
    with pytest.raises(HTTPException):
        AdminService.trigger_backup(db, admin_acc, "127.0.0.1")
    monkeypatch.setattr(Path, "unlink", orig_unlink)

    # Full pg_dump success path with explicit sslmode in URL
    monkeypatch.setattr(
        type(settings),
        "database_url",
        property(lambda self: "postgresql://user:secret@localhost:5432/worksphere?sslmode=disable"),
    )

    def _ok_run(cmd, env=None, **kwargs):
        assert env.get("PGSSLMODE") == "disable"
        out_path = Path(cmd[cmd.index("--file") + 1])
        out_path.write_bytes(b"-- pg_dump content --")
        return SimpleNamespace(returncode=0, stderr="")

    monkeypatch.setattr("subprocess.run", _ok_run)
    result = AdminService.trigger_backup(db, admin_acc, "127.0.0.1")
    assert result["status"] == "COMPLETED"
    assert result["file_size_bytes"] > 0
    monkeypatch.undo()

    # Anomaly alerts edge cases: failed attempt with no ip, empty new_role, rank <= old_rank, bad UUID ref
    db.add_all([
        AuditLog(action=AuditAction.LOGIN, entity_name="USER_ACCOUNT", entity_ref_id="x", account_id=None, new_value=json.dumps({"status": "FAILED"}), ip_address=None),
        AuditLog(action=AuditAction.UPDATE, entity_name="USER_ACCOUNT", entity_ref_id="bad-uuid", account_id=admin_acc.account_id, old_value="{}", new_value="{}"),
        AuditLog(action=AuditAction.UPDATE, entity_name="USER_ACCOUNT", entity_ref_id="bad-uuid", account_id=admin_acc.account_id, old_value=json.dumps({"user_type": "ADMIN"}), new_value=json.dumps({"user_type": "PM"})),
        AuditLog(action=AuditAction.UPDATE, entity_name="USER_ACCOUNT", entity_ref_id="not-a-uuid", account_id=admin_acc.account_id, old_value=json.dumps({"user_type": "EMPLOYEE"}), new_value=json.dumps({"user_type": "ADMIN"})),
    ])
    db.commit()
    alerts_resp = AdminService.get_anomaly_alerts(db)
    assert any(a.alert_type == "PRIVILEGE_ESCALATION" for a in alerts_resp.alerts)


def test_auth_router_and_service_edge_cases(db, monkeypatch):
    acc = UserAccount(
        email=f"auth-{uuid4().hex[:6]}@t.com",
        password_hash=hash_password("Secret123!"),
        user_type=UserType.EMPLOYEE,
        is_active=True,
    )
    inact = UserAccount(
        email=f"inact-{uuid4().hex[:6]}@t.com",
        password_hash=hash_password("Secret123!"),
        user_type=UserType.EMPLOYEE,
        is_active=False,
    )
    sa_no_mfa = UserAccount(
        email=f"samfa-{uuid4().hex[:6]}@t.com",
        password_hash=hash_password("Secret123!"),
        user_type=UserType.SYSTEM_ADMIN,
        is_active=True,
        is_mfa_enabled=False,
    )
    db.add_all([acc, inact, sa_no_mfa])
    db.commit()

    # Concurrent lock branch in _record_failed_attempt
    acc.failed_login_count = settings.failed_login_threshold + 1
    acc.locked_until = datetime.now(timezone.utc) + timedelta(minutes=10)
    db.commit()
    assert _record_failed_attempt(db, acc, datetime.now(timezone.utc)) == {}
    acc.locked_until = None
    acc.failed_login_count = 0
    db.commit()

    # Inactive authenticate_user -> 403
    with pytest.raises(HTTPException) as e_inact:
        AuthService.authenticate_user(db, inact.email, "Secret123!")
    assert e_inact.value.status_code == 403

    # complete_mfa_login edge cases
    wrong_type_tok = create_access_token({"sub": str(acc.account_id)})
    with pytest.raises(HTTPException):
        AuthService.complete_mfa_login(db, wrong_type_tok, "123456")

    no_sub_mfa = create_mfa_pending_token({})
    with pytest.raises(HTTPException):
        AuthService.complete_mfa_login(db, no_sub_mfa, "123456")

    inact_mfa = create_mfa_pending_token({"sub": str(inact.account_id)})
    with pytest.raises(HTTPException):
        AuthService.complete_mfa_login(db, inact_mfa, "123456")

    no_secret_mfa = create_mfa_pending_token({"sub": str(acc.account_id)})
    with pytest.raises(HTTPException) as e_nosec:
        AuthService.complete_mfa_login(db, no_secret_mfa, "123456")
    assert e_nosec.value.status_code == 400

    # refresh_access_token edge cases
    with pytest.raises(HTTPException):
        AuthService.refresh_access_token(db, wrong_type_tok)
    with pytest.raises(HTTPException):
        AuthService.refresh_access_token(db, create_refresh_token({}))
    with pytest.raises(HTTPException):
        AuthService.refresh_access_token(db, "not.a.jwt")
    with pytest.raises(HTTPException):
        AuthService.refresh_access_token(db, create_refresh_token({"sub": str(uuid4())}))
    with pytest.raises(HTTPException) as e_ref_inact:
        AuthService.refresh_access_token(db, create_refresh_token({"sub": str(inact.account_id)}))
    assert e_ref_inact.value.status_code == 403

    monkeypatch.setattr(settings, "enforce_admin_mfa", True)
    with pytest.raises(HTTPException) as e_mfa_req:
        AuthService.refresh_access_token(db, create_refresh_token({"sub": str(sa_no_mfa.account_id)}))
    assert e_mfa_req.value.status_code == 403
    monkeypatch.undo()

    # Router /refresh missing token & /logout
    def _override_db():
        yield db

    app.dependency_overrides[get_db] = _override_db
    try:
        client = TestClient(app)
        assert client.post("/api/v1/auth/refresh").status_code == 401
        res_out = client.post("/api/v1/auth/logout")
        assert res_out.status_code == 200
    finally:
        app.dependency_overrides.clear()


def test_executive_reports_client_portal_projects_and_employees_edge_cases(db, monkeypatch, tmp_path):
    # executive/reports.py helpers & download fallback
    monkeypatch.setattr(settings, "reports_dir", "")
    default_dir = exec_reports.get_reports_dir()
    assert "uploads" in str(default_dir)
    monkeypatch.undo()

    assert exec_reports.sanitize_filename("!!!", "PDF") == "executive_report.pdf"

    with pytest.raises(HTTPException) as e_rep_404:
        exec_reports.ExecutiveReportService.get_report_by_id(db, 999999)
    assert e_rep_404.value.status_code == 404

    exec_acc = UserAccount(email=f"ex-{uuid4().hex[:6]}@t.com", password_hash="x", user_type=UserType.ADMIN, is_active=True)
    db.add(exec_acc)
    db.flush()

    csv_path = tmp_path / "fallback.csv"
    csv_path.write_text("col1,col2\n1,2\n")
    rep = ExecutiveReport(
        report_title="Q1 Summary",
        period_start=date.today() - timedelta(days=30),
        period_end=date.today(),
        report_format=ReportFormat.CSV,
        include_department_breakdown=False,
        file_path=str(csv_path),
        file_size_bytes=csv_path.stat().st_size,
        generated_by_account_id=exec_acc.account_id,
    )
    db.add(rep)
    db.flush()

    # Create project + team for ExecutiveRepository(team_count_map=None)
    dept = Department(name=f"ExecDept-{uuid4().hex[:6]}")
    db.add(dept)
    db.flush()
    client_acc = UserAccount(email=f"ec-{uuid4().hex[:6]}@t.com", password_hash="x", user_type=UserType.CLIENT, is_active=True)
    pm_acc = UserAccount(email=f"epm-{uuid4().hex[:6]}@t.com", password_hash="x", user_type=UserType.PM, is_active=True)
    db.add_all([client_acc, pm_acc])
    db.flush()
    cl = Client(account_id=client_acc.account_id, company_name="EClient Corp", contact_person="EClient", email=client_acc.email, status=CommonStatus.ACTIVE)
    pm = ProjectManager(account_id=pm_acc.account_id, emp_code=f"EPM-{uuid4().hex[:6]}", full_name="EPM", email=pm_acc.email, dept_id=dept.dept_id, date_of_joining=date.today(), status=CommonStatus.ACTIVE)
    lead_acc = UserAccount(email=f"eld-{uuid4().hex[:6]}@t.com", password_hash="x", user_type=UserType.TEAM_LEAD, is_active=True)
    db.add_all([cl, pm, lead_acc])
    db.flush()
    lead_emp = Employee(account_id=lead_acc.account_id, full_name="ELead", email=lead_acc.email, emp_code=f"EL-{uuid4().hex[:6]}", dept_id=dept.dept_id, designation="Lead", date_of_joining=date.today(), status=CommonStatus.ACTIVE)
    db.add(lead_emp)
    db.flush()
    proj = Project(project_code=f"EPRJ-{uuid4().hex[:6]}", name="EProj", client_id=cl.client_id, pm_id=pm.pm_id, start_date=date.today())
    db.add(proj)
    db.flush()
    tm = Team(name=f"ETeam-{uuid4().hex[:6]}", dept_id=dept.dept_id, project_id=proj.project_id, lead_emp_id=lead_emp.emp_id, status=TeamStatus.ACTIVE)
    db.add(tm)
    db.commit()

    assert exec_reports.ExecutiveReportService.get_report_by_id(db, rep.report_id).report_id == rep.report_id
    resp = exec_reports.ExecutiveReportService.download_report(db, rep.report_id)
    assert resp.media_type == "text/csv; charset=utf-8"

    summaries = ExecutiveRepository.get_department_projects_data(db, dept.dept_id, date.today(), team_count_map=None)
    assert len(summaries) == 1

    # ClientPortalService edge cases
    assert ClientPortalService._mask_role("Senior QA Analyst") == "QA"
    assert ClientPortalService._mask_role("Tech Lead") == "Tech Lead"
    assert ClientPortalService._mask_role("Project Manager") == "Project Manager"
    assert ClientPortalService._mask_role("UI/UX Designer") == "Designer"
    assert ClientPortalService._mask_role("Backend Engineer") == "Developer"

    with pytest.raises(HTTPException):
        ClientPortalService.toggle_client_visibility(db, 999999, True, exec_acc)
    with pytest.raises(HTTPException):
        ClientPortalService.generate_project_report_pdf(db, 999999, exec_acc)
    # Empty milestones/deliverables/team branches for both visibility False and True
    pdf_hidden = ClientPortalService.generate_project_report_pdf(db, proj.project_id, exec_acc)
    assert pdf_hidden.startswith(b"%PDF")
    proj.is_team_visible_to_client = True
    db.commit()
    pdf_visible = ClientPortalService.generate_project_report_pdf(db, proj.project_id, exec_acc)
    assert pdf_visible.startswith(b"%PDF")

    with pytest.raises(HTTPException):
        ClientPortalService.publish_deliverable(db, 999999, DeliverableCreateIn(title="D1", file_url="https://x.com/d.pdf"), exec_acc)
    with pytest.raises(HTTPException):
        ClientPortalService.list_project_deliverables(db, 999999, exec_acc)

    # Projects router & Employees router error branches
    def _override_db():
        yield db

    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[get_current_user] = lambda: exec_acc
    try:
        client = TestClient(app)
        assert client.get("/api/v1/projects/999999/milestones").status_code == 404
        assert client.put("/api/v1/projects/999999/milestones/1", json={"title": "X"}).status_code == 404
        assert client.delete("/api/v1/projects/999999/milestones/1").status_code == 404
        assert client.get("/api/v1/projects/999999/dashboard").status_code == 404
        assert client.get("/api/v1/projects/999999/risks").status_code == 404

        # EmployeeNotFoundError catch in employees/router.py
        monkeypatch.setattr(employees_router.EmployeeService, "get_employee_workload", lambda *a, **kw: (_ for _ in ()).throw(employees_router.EmployeeNotFoundError("not found")))
        assert client.get(f"/api/v1/employees/{lead_emp.emp_id}/workload").status_code == 404
        monkeypatch.undo()
    finally:
        app.dependency_overrides.clear()
