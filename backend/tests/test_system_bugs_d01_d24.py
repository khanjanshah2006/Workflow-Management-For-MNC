"""Regression tests covering system testing defects D-01..D-24."""

from datetime import date, timedelta
from io import BytesIO
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import settings
from app.core.security import create_access_token, hash_password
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
    CommonStatus,
    PriorityLevel,
    ProjectStatus,
    TaskStatus,
    TeamStatus,
    UserType,
)
from app.models.milestone import ProjectMilestone
from app.models.notification import Notification
from app.models.project import Project
from app.models.project_manager import ProjectManager
from app.models.system_parameter import SystemParameter
from app.models.task import Task
from app.models.team import Team, TeamMember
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
    client = TestClient(app)

    admin_acc = UserAccount(
        account_id=uuid4(),
        email="admin@sys.example.com",
        password_hash=hash_password("Pass@123!"),
        user_type=UserType.ADMIN,
        is_active=True,
    )
    hr_acc = UserAccount(
        account_id=uuid4(),
        email="hr@sys.example.com",
        password_hash=hash_password("Pass@123!"),
        user_type=UserType.HR,
        is_active=True,
    )
    pm_acc = UserAccount(
        account_id=uuid4(),
        email="pm@sys.example.com",
        password_hash=hash_password("Pass@123!"),
        user_type=UserType.PM,
        is_active=True,
    )
    tl_acc = UserAccount(
        account_id=uuid4(),
        email="tl@sys.example.com",
        password_hash=hash_password("Pass@123!"),
        user_type=UserType.TEAM_LEAD,
        is_active=True,
    )
    emp_acc = UserAccount(
        account_id=uuid4(),
        email="emp@sys.example.com",
        password_hash=hash_password("Pass@123!"),
        user_type=UserType.EMPLOYEE,
        is_active=True,
    )
    exec_acc = UserAccount(
        account_id=uuid4(),
        email="exec@sys.example.com",
        password_hash=hash_password("Pass@123!"),
        user_type=UserType.MNC_EXECUTIVE,
        is_active=True,
    )
    client_acc = UserAccount(
        account_id=uuid4(),
        email="client@sys.example.com",
        password_hash=hash_password("Pass@123!"),
        user_type=UserType.CLIENT,
        is_active=True,
    )
    db.add_all([admin_acc, hr_acc, pm_acc, tl_acc, emp_acc, exec_acc, client_acc])
    db.flush()

    dept = Department(name="Engineering", description="Core eng")
    db.add(dept)
    db.flush()

    tl_emp = Employee(
        account_id=tl_acc.account_id,
        dept_id=dept.dept_id,
        emp_code="EMP-TL01",
        full_name="Lead One",
        email="tl@sys.example.com",
        designation="Team Lead",
        date_of_joining=date(2024, 1, 10),
        status=CommonStatus.ACTIVE,
    )
    emp = Employee(
        account_id=emp_acc.account_id,
        dept_id=dept.dept_id,
        emp_code="EMP-0001",
        full_name="Dev One",
        email="emp@sys.example.com",
        designation="Software Engineer",
        date_of_joining=date(2024, 2, 1),
        status=CommonStatus.ACTIVE,
    )
    db.add_all([tl_emp, emp])
    db.flush()

    pm_profile = ProjectManager(
        account_id=pm_acc.account_id,
        dept_id=dept.dept_id,
        emp_code="PM-0001",
        full_name="PM One",
        email="pm@sys.example.com",
        date_of_joining=date(2023, 5, 1),
        status=CommonStatus.ACTIVE,
    )
    client_org = Client(
        account_id=client_acc.account_id,
        company_name="Acme Global",
        contact_person="Client Contact",
        email="client@sys.example.com",
        status=CommonStatus.ACTIVE,
    )
    db.add_all([pm_profile, client_org])
    db.flush()

    project = Project(
        client_id=client_org.client_id,
        pm_id=pm_profile.pm_id,
        project_code="PRJ-SYS-01",
        name="System Regression Project",
        start_date=date(2025, 1, 1),
        end_date=date(2027, 12, 31),
        priority=PriorityLevel.HIGH,
        status=ProjectStatus.ACTIVE,
    )
    db.add(project)
    db.flush()

    team = Team(
        project_id=project.project_id,
        lead_emp_id=tl_emp.emp_id,
        name="Core Squad",
        status=TeamStatus.ACTIVE,
    )
    db.add(team)
    db.flush()

    db.add(TeamMember(team_id=team.team_id, emp_id=emp.emp_id, joined_on=date(2025, 1, 2)))
    db.commit()

    def headers(acc: UserAccount):
        role = acc.user_type.value if hasattr(acc.user_type, "value") else str(acc.user_type)
        token = create_access_token({"sub": str(acc.account_id), "role": role})
        return {"Authorization": f"Bearer {token}"}

    yield {
        "db": db,
        "client": client,
        "headers": headers,
        "admin": admin_acc,
        "hr": hr_acc,
        "pm": pm_acc,
        "tl": tl_acc,
        "emp_acc": emp_acc,
        "exec": exec_acc,
        "client_acc": client_acc,
        "dept": dept,
        "tl_emp": tl_emp,
        "emp": emp,
        "pm_profile": pm_profile,
        "project": project,
        "team": team,
    }

    db.close()
    if prev is None:
        app.dependency_overrides.pop(get_db, None)
    else:
        app.dependency_overrides[get_db] = prev


def test_d03_d04_d05_d12_d24_admin_security_and_cache(env, monkeypatch, tmp_path):
    c, h, db = env["client"], env["headers"], env["db"]

    db.add_all(
        [
            SystemParameter(
                key="session_timeout_minutes",
                value="30",
                value_type="integer",
                description="Session timeout",
            ),
            SystemParameter(
                key="failed_login_alert_threshold",
                value="5",
                value_type="integer",
                description="Failed login alert threshold",
            ),
        ]
    )
    db.commit()

    # D-03: negative/zero session_timeout_minutes rejected
    res_neg = c.put(
        "/api/v1/admin/system-params/session_timeout_minutes",
        headers=h(env["admin"]),
        json={"value": "-5"},
    )
    assert res_neg.status_code == 400
    assert (
        c.put(
            "/api/v1/admin/system-params/session_timeout_minutes",
            headers=h(env["admin"]),
            json={"value": "45"},
        ).status_code
        == 200
    )

    # D-04: failed_login_alert_threshold configurable and applied in anomaly detection
    assert (
        c.put(
            "/api/v1/admin/system-params/failed_login_alert_threshold",
            headers=h(env["admin"]),
            json={"value": "2"},
        ).status_code
        == 200
    )
    for _ in range(3):
        db.add(
            AuditLog(
                action=AuditAction.LOGIN,
                entity_name="USER_ACCOUNT",
                entity_ref_id="someone@example.com",
                new_value='{"status": "FAILED", "attempted_email": "someone@example.com"}',
                ip_address="192.0.2.55",
            )
        )
    db.commit()
    anomalies = c.get("/api/v1/admin/anomaly-alerts", headers=h(env["admin"])).json()
    ip_alerts = [a for a in anomalies["alerts"] if a.get("ip_address") == "192.0.2.55"]
    assert len(ip_alerts) == 1
    assert "More than 2 failed login attempts" in ip_alerts[0]["description"]

    # D-05: on-demand backup succeeds via logical snapshot fallback when pg_dump absent in prod
    monkeypatch.setattr(settings, "env", "production")
    monkeypatch.setattr(settings, "backup_dir", str(tmp_path))
    monkeypatch.setattr(settings, "pg_dump_path", None)
    res_bk = c.post("/api/v1/admin/backup/trigger", headers=h(env["admin"]))
    assert res_bk.status_code == 201
    assert res_bk.json()["status"] == "COMPLETED"
    assert res_bk.json()["file_size_bytes"] > 0

    # D-12: no-store cache headers on API responses
    assert "no-store" in res_neg.headers.get("cache-control", "").lower()

    # D-24: 5th bad password immediately returns 423 Locked on attempt #5
    for attempt in range(1, 5):
        r = c.post("/api/v1/auth/login", json={"email": "emp@sys.example.com", "password": "Wrong!Password1"})
        assert r.status_code == 401, f"Attempt {attempt} expected 401, got {r.status_code}"
    r5 = c.post("/api/v1/auth/login", json={"email": "emp@sys.example.com", "password": "Wrong!Password1"})
    assert r5.status_code == 423
    assert "locked" in r5.json()["detail"].lower()


def test_d07_d08_d11_hr_leave_and_workload_visibility(env):
    c, h, emp, dept = env["client"], env["headers"], env["emp"], env["dept"]

    # D-07: HR updates full employee record after creation
    upd = c.put(
        f"/api/v1/employees/{emp.emp_id}",
        headers=h(env["hr"]),
        json={
            "full_name": "Dev Updated",
            "phone": "+91 98765 00001",
            "designation": "Senior Software Engineer",
            "dept_id": dept.dept_id,
        },
    )
    assert upd.status_code == 200, upd.text
    assert upd.json()["full_name"] == "Dev Updated"
    assert upd.json()["designation"] == "Senior Software Engineer"
    assert upd.json()["phone"] == "+91 98765 00001"

    # D-08: Leave policy supports region / office setting
    pol = c.post(
        "/api/v1/leave/policies",
        headers=h(env["hr"]),
        json={"name": "Regional Wellness", "yearly_quota": 5, "is_paid": True, "region": "India - Bangalore"},
    )
    assert pol.status_code == 201, pol.text
    assert pol.json()["region"] == "India - Bangalore"

    # D-11: Employee controls per-role workload percentage visibility
    vis_set = c.put(
        "/api/v1/profile/me/workload-visibility",
        headers=h(env["emp_acc"]),
        json={"team_lead": False, "pm": True, "hr": False, "mnc_executive": True},
    )
    assert vis_set.status_code == 200, vis_set.text
    assert vis_set.json()["workload_visibility"]["hr"] is False
    assert vis_set.json()["workload_visibility"]["team_lead"] is False
    assert vis_set.json()["workload_visibility"]["mnc_executive"] is True

    # Self and permitted Executive allowed; restricted HR & Team Lead get 403
    assert c.get(f"/api/v1/employees/{emp.emp_id}/workload", headers=h(env["emp_acc"])).status_code == 200
    assert c.get(f"/api/v1/employees/{emp.emp_id}/workload", headers=h(env["exec"])).status_code == 200
    assert c.get(f"/api/v1/employees/{emp.emp_id}/workload", headers=h(env["hr"])).status_code == 403
    assert c.get(f"/api/v1/employees/{emp.emp_id}/workload", headers=h(env["tl"])).status_code == 403


def test_d06_d09_d10_d15_d18_d19_d20_tasks_milestones_and_roster(env):
    c, h, db = env["client"], env["headers"], env["db"]
    proj, team, emp = env["project"], env["team"], env["emp"]

    # D-20: Assign and then remove employee from project roster
    assign = c.post(
        f"/api/v1/projects/{proj.project_id}/assign",
        headers=h(env["pm"]),
        json={"emp_id": emp.emp_id, "role_in_project": "Backend Lead"},
    )
    assert assign.status_code == 201
    assert len(c.get(f"/api/v1/projects/{proj.project_id}/assignments", headers=h(env["pm"])).json()) == 1

    rem = c.delete(
        f"/api/v1/projects/{proj.project_id}/assignments/{emp.emp_id}",
        headers=h(env["pm"]),
    )
    assert rem.status_code == 200
    assert len(c.get(f"/api/v1/projects/{proj.project_id}/assignments", headers=h(env["pm"])).json()) == 0
    eligible_ids = {e["emp_id"] for e in c.get(f"/api/v1/projects/{proj.project_id}/eligible-employees", headers=h(env["pm"])).json()}
    assert emp.emp_id in eligible_ids

    # Re-add for downstream checks
    assert c.post(
        f"/api/v1/projects/{proj.project_id}/assign",
        headers=h(env["pm"]),
        json={"emp_id": emp.emp_id, "role_in_project": "Backend Lead"},
    ).status_code == 201
    if not db.query(TeamMember).filter_by(team_id=team.team_id, emp_id=emp.emp_id).first():
        db.add(TeamMember(team_id=team.team_id, emp_id=emp.emp_id, joined_on=date(2025, 1, 2)))
        db.commit()

    # D-18 & D-19: Edit milestone and mark completed
    ms = c.post(
        f"/api/v1/projects/{proj.project_id}/milestones",
        headers=h(env["pm"]),
        json={"title": "Initial Milestone", "target_date": "2026-08-01"},
    ).json()
    ms_upd = c.put(
        f"/api/v1/projects/{proj.project_id}/milestones/{ms['id']}",
        headers=h(env["pm"]),
        json={"title": "Edited Milestone", "status": "COMPLETED"},
    )
    assert ms_upd.status_code == 200
    assert ms_upd.json()["title"] == "Edited Milestone"
    assert str(ms_upd.json()["status"]).upper() == "COMPLETED"
    assert ms_upd.json()["completed_at"] is not None

    # D-09 & D-10 & D-06: Task creation dispatches TASK_ASSIGNED; 24h due triggers reminder; overdue filter works
    tomorrow = (date.today() + timedelta(days=1)).isoformat()
    created_task = c.post(
        "/api/v1/tasks",
        headers=h(env["tl"]),
        json={
            "project_id": proj.project_id,
            "team_id": team.team_id,
            "assigned_to": emp.emp_id,
            "title": "Due Soon Task",
            "priority": "HIGH",
            "due_date": tomorrow,
        },
    )
    assert created_task.status_code == 201, created_task.text
    task_id = created_task.json()["task_id"]

    assigned_notif = (
        db.query(Notification)
        .filter_by(account_id=env["emp_acc"].account_id, type="TASK_ASSIGNED")
        .first()
    )
    assert assigned_notif is not None
    assert assigned_notif.link == f"/tasks/{task_id}"

    # D-10: Fetching notifications auto-generates 24h upcoming deadline reminder once
    notifs_res = c.get("/api/v1/notifications/my", headers=h(env["emp_acc"]))
    assert notifs_res.status_code == 200
    types = [n["type"] for n in notifs_res.json()["items"]]
    assert "TASK_DEADLINE_UPCOMING" in types

    # D-06: Overdue filter on project tasks
    yesterday = date.today() - timedelta(days=1)
    overdue_task = Task(
        project_id=proj.project_id,
        team_id=team.team_id,
        assigned_to=emp.emp_id,
        title="Past Due Task",
        priority=PriorityLevel.CRITICAL,
        status=TaskStatus.IN_PROGRESS,
        due_date=yesterday,
    )
    db.add(overdue_task)
    db.commit()

    ov_list = c.get(f"/api/v1/projects/{proj.project_id}/tasks?overdue_only=true", headers=h(env["tl"])).json()
    assert [t["task_id"] for t in ov_list["items"]] == [overdue_task.task_id]

    # D-15: Multipart file upload on task resubmit
    overdue_task.status = TaskStatus.REJECTED
    db.commit()
    resub = c.put(
        f"/api/v1/tasks/{overdue_task.task_id}/resubmit",
        headers=h(env["emp_acc"]),
        data={"revised_remarks": "Attached fixed deliverable PDF"},
        files={"file": ("revised_fix.pdf", b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\n", "application/pdf")},
    )
    assert resub.status_code == 200, resub.text
    sub_body = resub.json()
    assert sub_body["status"] == "IN_REVIEW"
    assert sub_body["file_name"] == "revised_fix.pdf"
    dl = c.get(sub_body["new_file_url"], headers=h(env["tl"]))
    assert dl.status_code == 200
    assert dl.content.startswith(b"%PDF")


def test_d21_d22_d23_client_portal_csv_download_and_visibility(env):
    c, h, db = env["client"], env["headers"], env["db"]
    proj = env["project"]

    # D-23: Default is False; PM can toggle
    proj_detail = c.get(f"/api/v1/projects/{proj.project_id}", headers=h(env["pm"]))
    assert proj_detail.status_code == 200
    assert proj_detail.json()["is_team_visible_to_client"] is False

    vis_on = c.put(
        f"/api/v1/projects/{proj.project_id}/client-visibility",
        headers=h(env["pm"]),
        json={"is_team_visible_to_client": True},
    )
    assert vis_on.status_code == 200
    assert vis_on.json()["is_team_visible_to_client"] is True

    # D-21: Client spreadsheet CSV export works
    csv_res = c.get(f"/api/v1/client/projects/{proj.project_id}/report/export?format=csv", headers=h(env["client_acc"]))
    assert csv_res.status_code == 200
    assert "text/csv" in csv_res.headers.get("content-type", "")
    assert "PRJ-SYS-01" in csv_res.text

    # D-22: Deliverable download returns binary PDF, never HTML
    deliv = Deliverable(
        project_id=proj.project_id,
        title="Architecture Package",
        description="Signed architecture spec",
        file_url="/uploads/arch.pdf",
        version=2,
    )
    db.add(deliv)
    db.commit()

    dl_res = c.get(f"/api/v1/client/deliverables/{deliv.deliverable_id}/download", headers=h(env["client_acc"]))
    assert dl_res.status_code == 200
    assert dl_res.headers.get("content-type", "").startswith("application/pdf")
    assert dl_res.content.startswith(b"%PDF")
