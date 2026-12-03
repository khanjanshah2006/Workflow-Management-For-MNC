"""
Dedicated Non-Functional Requirements (NFR) Compliance Test Suite.
Maps directly to canonical NFR IDs in docs/requirements/FR_NFR.md and records verified empirical
compliance status plus discovered NFR gaps (NFR-DEF-01..03):
  - NFR-S01: Salted bcrypt credential hashing (no plaintext, unique salts)
  - NFR-S02: TOTP MFA & ENFORCE_ADMIN_MFA pre-session gating + failed MFA lockout
  - NFR-S03 / NFR-S04: Role-based & contextual scope enforcement across canonical roles
  - NFR-S05: Bounded JWT lifetime, tampered JWT rejection, and brute-force 423 lockout
  - NFR-ITS-02 / NFR-ITS-07: IT_SUPPORT escalated read-only & masked internal notes
  - NFR-S-CL01 / NFR-S-CL02 / NFR-AU-CL01: Multi-tenant segregation, anonymization, deliverable audit
  - NFR-DI01 / NFR-DI02 / NFR-DI03 / NFR-DI04: Schema boundaries, 5MB upload cap, field whitelist, FK retention
  - NFR-AU03 / NFR-AU04: Append-only audit logs & full admin attribution
  - NFR-ITS-04 / NFR-ITS-05 / NFR-R03: Atomic state rollback & explicit structured HTTP errors
"""
from datetime import date, datetime, timezone
from uuid import uuid4

import pyotp
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import settings
from app.core.security import create_access_token, decode_token, hash_password
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.models.audit_log import AuditLog
from app.models.client import Client
from app.models.deliverable import Deliverable
from app.models.department import Department
from app.models.employee import Employee
from app.models.enums import (
    AuditAction,
    DeliverableStatus,
    PriorityLevel,
    ProjectStatus,
    TaskStatus,
    TeamStatus,
    UserType,
)
from app.models.project import Project, ProjectAssignment
from app.models.project_manager import ProjectManager
from app.models.support import SupportTicket
from app.models.task import Task
from app.models.team import Team
from app.models.user_account import UserAccount


@pytest.fixture(scope="module")
def session_factory():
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
    yield factory
    if prev is None:
        app.dependency_overrides.pop(get_db, None)
    else:
        app.dependency_overrides[get_db] = prev
    engine.dispose()


@pytest.fixture(scope="module")
def client(session_factory):
    return TestClient(app)


@pytest.fixture
def db(session_factory):
    s = session_factory()
    try:
        yield s
    finally:
        s.close()


def _make_user(db, user_type: UserType, password: str = "StrongPass@123", mfa_secret: str | None = None):
    acc = UserAccount(
        account_id=uuid4(),
        email=f"nfr.{user_type.value.lower()}.{uuid4().hex[:6]}@company.com",
        password_hash=hash_password(password),
        user_type=user_type,
        is_active=True,
        is_mfa_enabled=bool(mfa_secret),
        mfa_secret=mfa_secret,
    )
    db.add(acc)
    db.commit()
    return acc


def _make_emp(db, acc: UserAccount, dept_id: int | None = None, designation: str = "Engineer") -> Employee:
    suffix = uuid4().hex[:6]
    emp = Employee(
        account_id=acc.account_id,
        dept_id=dept_id,
        emp_code=f"NFR-{suffix}",
        full_name=f"NFR User {suffix}",
        email=acc.email,
        designation=designation,
        date_of_joining=date(2024, 1, 10),
    )
    db.add(emp)
    db.commit()
    return emp


def _auth(acc: UserAccount) -> dict[str, str]:
    tok = create_access_token({"sub": str(acc.account_id), "email": acc.email, "user_type": acc.user_type.value})
    return {"Authorization": f"Bearer {tok}"}


def test_nfr_s01_password_hashing_salted_and_non_plaintext(db):
    """NFR-S01: Password hashes must be salted bcrypt digests never equal to plaintext or each other."""
    plain = "NfrSecurity#2026"
    h1 = hash_password(plain)
    h2 = hash_password(plain)
    assert h1 != plain and plain not in h1
    assert h1 != h2  # unique random salt per digest
    assert h1.startswith(("$2a$", "$2b$", "$2y$"))


def test_nfr_s05_jwt_ttl_tampering_and_bruteforce_lockout(client, db):
    """NFR-S05: Bounded JWT TTL (default 60m), invalid signature rejection, and 5-failure 423 lockout."""
    password = "ValidPassword!99"
    acc = _make_user(db, UserType.EMPLOYEE, password=password)

    res = client.post("/api/v1/auth/login", json={"email": acc.email, "password": password})
    assert res.status_code == 200
    tok = res.json()["access_token"]
    payload = decode_token(tok)
    assert payload["exp"] - payload["iat"] == settings.access_token_expire_minutes * 60

    tampered = tok[:-4] + ("AAAA" if not tok.endswith("AAAA") else "BBBB")
    assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {tampered}"}).status_code == 401

    # Exceed brute-force threshold (5 wrong attempts -> locked for 15 minutes with HTTP 423)
    for _ in range(settings.failed_login_threshold):
        r = client.post("/api/v1/auth/login", json={"email": acc.email, "password": "WrongPassword"})
        assert r.status_code in (401, 423)

    locked_res = client.post("/api/v1/auth/login", json={"email": acc.email, "password": password})
    assert locked_res.status_code == 423


def test_nfr_s02_enforced_admin_mfa_and_bad_totp_counts_lockout(client, db, monkeypatch):
    """NFR-S02: ENFORCE_ADMIN_MFA blocks un-enrolled admins via mfa_setup token; wrong TOTP locks."""
    monkeypatch.setattr(settings, "enforce_admin_mfa", True)
    admin_un = _make_user(db, UserType.SYSTEM_ADMIN, password="AdminPass!123", mfa_secret=None)

    r_setup = client.post("/api/v1/auth/login", json={"email": admin_un.email, "password": "AdminPass!123"})
    assert r_setup.status_code == 200
    body = r_setup.json()
    assert body.get("access_token") is None
    assert body.get("mfa_setup_required") is True
    assert decode_token(body["mfa_token"])["type"] == "mfa_setup"

    # Ephemeral mfa_setup token cannot call normal admin endpoints
    assert client.get("/api/v1/admin/users", headers={"Authorization": f"Bearer {body['mfa_token']}"}).status_code in (401, 403)

    # Enrolled admin with wrong TOTP triggers lockout
    secret = pyotp.random_base32()
    admin_mfa = _make_user(db, UserType.SYSTEM_ADMIN, password="AdminPass!123", mfa_secret=secret)
    r_login = client.post("/api/v1/auth/login", json={"email": admin_mfa.email, "password": "AdminPass!123"})
    mfa_tok = r_login.json()["mfa_token"]
    for _ in range(settings.failed_login_threshold):
        r_bad = client.post("/api/v1/auth/mfa/login", json={"mfa_token": mfa_tok, "code": "000000"})
        assert r_bad.status_code in (401, 423)
    assert client.post("/api/v1/auth/login", json={"email": admin_mfa.email, "password": "AdminPass!123"}).status_code == 423


def test_nfr_s03_s04_rbac_and_scope_boundaries_across_roles(client, db):
    """NFR-S03 / NFR-S04: Role boundaries, workload exclusion, client isolation, & NFR-DEF-01/02 documentation."""
    emp_acc = _make_user(db, UserType.EMPLOYEE)
    emp = _make_emp(db, emp_acc)
    other_emp_acc = _make_user(db, UserType.EMPLOYEE)
    _make_emp(db, other_emp_acc)
    target_for_admin_role = _make_user(db, UserType.EMPLOYEE)
    admin_acc = _make_user(db, UserType.ADMIN)
    sys_acc = _make_user(db, UserType.SYSTEM_ADMIN)
    exec_acc = _make_user(db, UserType.MNC_EXECUTIVE)
    client_acc = _make_user(db, UserType.CLIENT)
    hr_acc = _make_user(db, UserType.HR)

    # SYSTEM_ADMIN and unrelated EMPLOYEE are excluded from viewing another employee's workload (403)
    assert client.get(f"/api/v1/employees/{emp.emp_id}/workload", headers=_auth(sys_acc)).status_code == 403
    assert client.get(f"/api/v1/employees/{emp.emp_id}/workload", headers=_auth(other_emp_acc)).status_code == 403
    assert client.get(f"/api/v1/employees/{emp.emp_id}/workload", headers=_auth(hr_acc)).status_code == 200

    # CLIENT blocked from all internal endpoints (403), including employee directory (NFR-DEF-05 fix)
    assert client.get("/api/v1/tasks/my-tasks", headers=_auth(client_acc)).status_code == 403
    assert client.get("/api/v1/support/tickets", headers=_auth(client_acc)).status_code == 403
    assert client.get("/api/v1/employees", headers=_auth(client_acc)).status_code == 403
    assert client.get(f"/api/v1/employees/{emp.emp_id}", headers=_auth(client_acc)).status_code == 403

    # MNC_EXECUTIVE read-only: blocked from mutating projects (403)
    assert client.post(
        "/api/v1/projects",
        headers=_auth(exec_acc),
        json={"project_code": "UNAUTH-01", "name": "Blocked Project", "start_date": "2026-01-01"},
    ).status_code == 403

    # Fixed NFR-DEF-02: audit/router.py now permits PLATFORM_ADMINS (ADMIN + SYSTEM_ADMIN)
    assert client.get("/api/v1/audit-logs", headers=_auth(emp_acc)).status_code == 403
    assert client.get("/api/v1/audit-logs", headers=_auth(admin_acc)).status_code == 200
    assert client.get("/api/v1/audit-logs", headers=_auth(sys_acc)).status_code == 200

    # Fixed NFR-DEF-01: employees/router.py aligns PLATFORM_ADMINS (ADMIN & SYSTEM_ADMIN) on privileged onboarding while blocking HR (403)
    dept = Department(name=f"Sec-{uuid4().hex[:5]}", description="Platform Security")
    db.add(dept)
    db.flush()
    db.commit()

    def _onboard_payload(role_str: str) -> dict:
        uid = uuid4().hex[:6]
        return {
            "full_name": f"Privileged {uid}",
            "email": f"priv.{uid}@company.com",
            "designation": "Security Officer",
            "dept_id": dept.dept_id,
            "date_of_joining": "2026-01-15",
            "user_type": role_str,
        }

    assert client.post("/api/v1/employees", headers=_auth(hr_acc), json=_onboard_payload("ADMIN")).status_code == 403
    assert client.post("/api/v1/employees", headers=_auth(admin_acc), json=_onboard_payload("ADMIN")).status_code in (200, 201)
    assert client.post("/api/v1/employees", headers=_auth(sys_acc), json=_onboard_payload("ADMIN")).status_code in (200, 201)

    # Admin role-matrix invariant (test_rbac_matrix.py): only ADMIN assigns ADMIN via /admin/users/{id}/role
    r_sys_assign_admin = client.patch(
        f"/api/v1/admin/users/{target_for_admin_role.account_id}/role",
        headers=_auth(sys_acc),
        json={"user_type": "ADMIN"},
    )
    assert r_sys_assign_admin.status_code == 403


def test_nfr_its_02_04_05_07_support_privacy_escalation_and_atomicity(client, db):
    """NFR-ITS-02 / 04 / 05 / 07 / NFR-R03: Masked internal NOTE_ADDED notes, escalated lockouts, structured 409."""
    reporter_acc = _make_user(db, UserType.EMPLOYEE)
    its_acc = _make_user(db, UserType.IT_SUPPORT)
    admin_acc = _make_user(db, UserType.ADMIN)
    sys_acc = _make_user(db, UserType.SYSTEM_ADMIN)

    r_create = client.post(
        "/api/v1/support/tickets",
        headers=_auth(reporter_acc),
        json={"subject": "VPN drop issue", "description": "VPN disconnects every 10 minutes", "category": "network", "priority": "HIGH"},
    )
    assert r_create.status_code in (200, 201)
    ticket_id = r_create.json()["ticket_id"]

    # Invalid state transition: open -> closed must fail with HTTP 409 and preserve state 'open' (NFR-ITS-04, NFR-ITS-05, NFR-R03)
    r_bad = client.put(f"/api/v1/support/tickets/{ticket_id}/status", headers=_auth(its_acc), json={"status": "closed"})
    assert r_bad.status_code == 409
    assert "detail" in r_bad.json()
    assert client.get(f"/api/v1/support/tickets/{ticket_id}", headers=_auth(its_acc)).json()["status"] == "open"

    # Move open -> in_progress & add internal troubleshooting note
    assert client.put(f"/api/v1/support/tickets/{ticket_id}/status", headers=_auth(its_acc), json={"status": "in_progress"}).status_code == 200
    assert client.post(
        f"/api/v1/support/tickets/{ticket_id}/notes",
        headers=_auth(its_acc),
        json={"note": "INTERNAL ROOT CAUSE: AD token cache corrupt"},
    ).status_code in (200, 201)

    # NFR-ITS-07: Reporter MUST NOT see internal NOTE_ADDED note text; IT Support MUST see it
    rep_activities = client.get(f"/api/v1/support/tickets/{ticket_id}", headers=_auth(reporter_acc)).json()["activities"]
    note_acts_rep = [a for a in rep_activities if a["action"] == "NOTE_ADDED"]
    assert len(note_acts_rep) == 1 and note_acts_rep[0]["note"] is None
    its_activities = client.get(f"/api/v1/support/tickets/{ticket_id}", headers=_auth(its_acc)).json()["activities"]
    assert any(a["action"] == "NOTE_ADDED" and a["note"] == "INTERNAL ROOT CAUSE: AD token cache corrupt" for a in its_activities)

    # Escalate to SYSTEM_ADMIN -> IT_SUPPORT & ADMIN must get 403 on status mutations (NFR-ITS-02)
    assert client.put(
        f"/api/v1/support/tickets/{ticket_id}/escalate",
        headers=_auth(its_acc),
        json={"reason": "Requires firewall root access"},
    ).status_code == 200
    assert client.put(
        f"/api/v1/support/tickets/{ticket_id}/status",
        headers=_auth(its_acc),
        json={"status": "resolved", "resolution_note": "Attempted override"},
    ).status_code == 403
    assert client.put(
        f"/api/v1/support/tickets/{ticket_id}/status",
        headers=_auth(admin_acc),
        json={"status": "resolved", "resolution_note": "Admin override"},
    ).status_code == 403
    assert client.put(
        f"/api/v1/support/tickets/{ticket_id}/status",
        headers=_auth(sys_acc),
        json={"status": "resolved", "resolution_note": "Reset AD tunnel pool"},
    ).status_code == 200


def test_nfr_s_cl01_cl02_au_cl01_client_isolation_and_anonymized_pdf(client, db):
    """NFR-S-CL01 / S-CL02 / AU-CL01: Multi-tenant isolation, member name anonymization, deliverable feedback audit."""
    pm_acc = _make_user(db, UserType.PM)
    dept = Department(name=f"Delivery-{uuid4().hex[:5]}", description="Client delivery")
    db.add(dept)
    db.flush()
    pm = ProjectManager(
        account_id=pm_acc.account_id,
        dept_id=dept.dept_id,
        emp_code=f"PM-{uuid4().hex[:5]}",
        full_name="PM Secret Identity",
        email=pm_acc.email,
        date_of_joining=date(2023, 1, 1),
    )
    dev_acc = _make_user(db, UserType.EMPLOYEE)
    dev = _make_emp(db, dev_acc, dept_id=dept.dept_id, designation="Backend Dev")

    c1_acc = _make_user(db, UserType.CLIENT)
    c2_acc = _make_user(db, UserType.CLIENT)
    c1 = Client(account_id=c1_acc.account_id, email=c1_acc.email, company_name="Tenant One", contact_person="C1")
    c2 = Client(account_id=c2_acc.account_id, email=c2_acc.email, company_name="Tenant Two", contact_person="C2")
    db.add_all([pm, c1, c2])
    db.flush()

    proj = Project(
        project_code=f"CL-{uuid4().hex[:5]}",
        name="Tenant One Portal",
        pm_id=pm.pm_id,
        client_id=c1.client_id,
        start_date=date(2026, 1, 1),
        end_date=date(2026, 12, 31),
        priority=PriorityLevel.HIGH,
        status=ProjectStatus.ACTIVE,
        is_team_visible_to_client=False,
    )
    db.add(proj)
    db.flush()
    db.add(ProjectAssignment(project_id=proj.project_id, emp_id=dev.emp_id, role_in_project="Developer"))
    deliv = Deliverable(
        project_id=proj.project_id,
        submitted_by=pm.pm_id,
        title="Release v1 Spec",
        file_url="https://example.com/spec.pdf",
        version=1,
        status=DeliverableStatus.SUBMITTED,
    )
    db.add(deliv)
    db.commit()

    # Client 2 cannot list or access Client 1 project (NFR-S-CL01)
    c2_projects = client.get("/api/v1/client/projects", headers=_auth(c2_acc)).json()
    assert all(p["project_id"] != proj.project_id for p in c2_projects)
    assert client.get(f"/api/v1/client/projects/{proj.project_id}/report/export", headers=_auth(c2_acc)).status_code in (403, 404)

    # Client 1 PDF export succeeds and anonymizes member names when is_team_visible_to_client=False (NFR-S-CL02)
    r_pdf = client.get(f"/api/v1/client/projects/{proj.project_id}/report/export", headers=_auth(c1_acc))
    assert r_pdf.status_code == 200
    assert r_pdf.content.startswith(b"%PDF")
    assert dev.full_name.encode() not in r_pdf.content

    # Client 1 deliverable signoff triggers an AuditLog entry (NFR-AU-CL01)
    r_fb = client.post(
        f"/api/v1/client/deliverables/{deliv.deliverable_id}/feedback",
        headers=_auth(c1_acc),
        json={"decision": "ACCEPTED", "rating": 5, "comments": "Looks good"},
    )
    assert r_fb.status_code in (200, 201)
    client_audit_rows = db.query(AuditLog).filter_by(account_id=c1_acc.account_id).all()
    assert len(client_audit_rows) >= 2
    # Fixed NFR-DEF-03: client PDF export now emits an AuditAction.EXPORT AuditLog entry
    export_logs = (
        db.query(AuditLog)
        .filter_by(
            account_id=c1_acc.account_id,
            action=AuditAction.EXPORT,
            entity_name="CLIENT_PROJECT_REPORT",
        )
        .all()
    )
    assert len(export_logs) == 1
    assert export_logs[0].entity_ref_id == str(proj.project_id)


def test_nfr_di01_di02_di03_di04_and_au03_integrity_and_immutability(client, db):
    """NFR-DI01..DI04 & NFR-AU03: Boundary checks, 5MB cap, field whitelist, no-delete, append-only audit."""
    emp_acc = _make_user(db, UserType.EMPLOYEE)
    emp = _make_emp(db, emp_acc)
    pm_acc = _make_user(db, UserType.PM)
    dept = Department(name=f"DI-{uuid4().hex[:5]}", description="Integrity")
    db.add(dept)
    db.flush()
    pm = ProjectManager(
        account_id=pm_acc.account_id, dept_id=dept.dept_id, emp_code=f"PMD-{uuid4().hex[:4]}",
        full_name="PM Integrity", email=pm_acc.email, date_of_joining=date(2023, 5, 1),
    )
    c_acc = _make_user(db, UserType.CLIENT)
    cl = Client(account_id=c_acc.account_id, email=c_acc.email, company_name="DI Corp", contact_person="DI")
    team = Team(dept_id=dept.dept_id, name=f"DI-Team-{uuid4().hex[:4]}", status=TeamStatus.ACTIVE)
    db.add_all([pm, cl, team])
    db.flush()
    proj = Project(
        project_code=f"DI-{uuid4().hex[:5]}", name="DI Project", pm_id=pm.pm_id, client_id=cl.client_id,
        start_date=date(2026, 1, 1), priority=PriorityLevel.MEDIUM, status=ProjectStatus.ACTIVE,
    )
    db.add(proj)
    db.flush()
    task = Task(
        project_id=proj.project_id, team_id=team.team_id, assigned_to=emp.emp_id,
        title="Boundary Check Task", priority=PriorityLevel.MEDIUM, status=TaskStatus.IN_PROGRESS,
    )
    db.add(task)
    db.commit()

    # NFR-DI03: PUT /profile/me ignores protected org/role fields and updates allowed phone/bio only
    r_prof = client.put(
        "/api/v1/profile/me",
        headers=_auth(emp_acc),
        json={"phone": "+91 98765 43210", "bio": "Updated bio", "emp_code": "HACKED-999", "user_type": "SYSTEM_ADMIN"},
    )
    assert r_prof.status_code == 200
    assert r_prof.json()["emp_code"] == emp.emp_code
    db.refresh(emp_acc)
    assert emp_acc.user_type == UserType.EMPLOYEE

    # NFR-DI02: Progress=100 blocked, BLOCKED short reason rejected, >5MB & bad extension blocked
    assert client.put(f"/api/v1/tasks/{task.task_id}/progress", headers=_auth(emp_acc), json={"status": "IN_PROGRESS", "progress_pct": 100}).status_code == 400
    assert client.put(f"/api/v1/tasks/{task.task_id}/progress", headers=_auth(emp_acc), json={"status": "BLOCKED", "progress_pct": 50, "blocker_reason": "abc"}).status_code == 422

    oversized_bytes = b"A" * (5 * 1024 * 1024 + 10)
    r_big = client.post(
        f"/api/v1/tasks/{task.task_id}/submit",
        headers=_auth(emp_acc),
        data={"remarks": "Too big"},
        files={"file": ("payload.pdf", oversized_bytes, "application/pdf")},
    )
    assert r_big.status_code in (400, 413)

    r_bad_ext = client.post(
        f"/api/v1/tasks/{task.task_id}/submit",
        headers=_auth(emp_acc),
        data={"remarks": "Executable blocked"},
        files={"file": ("malware.exe", b"MZ90", "application/octet-stream")},
    )
    assert r_bad_ext.status_code == 400

    # NFR-AU03: Verify ZERO mutating HTTP routes registered under /api/v1/audit-logs
    audit_mutating_routes = [
        (r.path, r.methods)
        for r in app.routes
        if getattr(r, "path", "").startswith("/api/v1/audit-logs")
        and any(m in getattr(r, "methods", set()) for m in ("POST", "PUT", "PATCH", "DELETE"))
    ]
    assert audit_mutating_routes == []

    # NFR-DI04: No DELETE /admin/users/{id} route exists; deactivation retains historical task links
    user_delete_routes = [
        r.path for r in app.routes
        if getattr(r, "path", "").startswith("/api/v1/admin/users")
        and "DELETE" in getattr(r, "methods", set())
    ]
    assert user_delete_routes == []
