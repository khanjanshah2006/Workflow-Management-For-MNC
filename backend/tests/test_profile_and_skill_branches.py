"""Unit and API tests covering employee profile CRUD, skills retrieval, and skill request branches (US-03, US-34)."""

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
from app.models.audit_log import AuditLog
from app.models.department import Department
from app.models.employee import Employee
from app.models.enums import CommonStatus, SkillChangeAction, SkillProficiency, SkillChangeStatus, TeamStatus, UserType
from app.models.notification import Notification
from app.models.skill import EmployeeSkill, Skill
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
    dept = Department(name="Engineering", description="Core Engineering")
    db.add(dept)
    db.flush()

    emp_acc = UserAccount(account_id=uuid4(), email="emp@company.com", password_hash="x", user_type=UserType.EMPLOYEE, is_active=True)
    tl_acc = UserAccount(account_id=uuid4(), email="tl@company.com", password_hash="x", user_type=UserType.TEAM_LEAD, is_active=True)
    tl_nolink_acc = UserAccount(account_id=uuid4(), email="tlnolink@company.com", password_hash="x", user_type=UserType.TEAM_LEAD, is_active=True)
    tl_noteam_acc = UserAccount(account_id=uuid4(), email="tlnoteam@company.com", password_hash="x", user_type=UserType.TEAM_LEAD, is_active=True)
    tl_emptyteam_acc = UserAccount(account_id=uuid4(), email="tlempty@company.com", password_hash="x", user_type=UserType.TEAM_LEAD, is_active=True)
    hr_acc = UserAccount(account_id=uuid4(), email="hr@company.com", password_hash="x", user_type=UserType.HR, is_active=True)
    hr_emp_acc = UserAccount(account_id=uuid4(), email="hremp@company.com", password_hash="x", user_type=UserType.HR, is_active=True)
    unlinked_acc = UserAccount(account_id=uuid4(), email="unlinked@company.com", password_hash="x", user_type=UserType.EMPLOYEE, is_active=True)
    client_acc = UserAccount(account_id=uuid4(), email="client@company.com", password_hash="x", user_type=UserType.CLIENT, is_active=True)

    db.add_all([emp_acc, tl_acc, tl_nolink_acc, tl_noteam_acc, tl_emptyteam_acc, hr_acc, hr_emp_acc, unlinked_acc, client_acc])
    db.flush()

    tl_emp = Employee(
        account_id=tl_acc.account_id,
        dept_id=dept.dept_id,
        emp_code="EMP-TL1",
        full_name="Lead Dev",
        email=tl_acc.email,
        designation="Team Lead",
        date_of_joining=date(2023, 1, 1),
        status=CommonStatus.ACTIVE,
    )
    emp = Employee(
        account_id=emp_acc.account_id,
        dept_id=dept.dept_id,
        emp_code="EMP-DEV1",
        full_name="Dev One",
        email=emp_acc.email,
        phone="+1-555-0100",
        designation="Software Engineer",
        date_of_joining=date(2024, 1, 1),
        status=CommonStatus.ACTIVE,
    )
    tl_noteam_emp = Employee(
        account_id=tl_noteam_acc.account_id,
        dept_id=dept.dept_id,
        emp_code="EMP-TL2",
        full_name="No Team TL",
        email=tl_noteam_acc.email,
        designation="Team Lead",
        date_of_joining=date(2024, 1, 1),
        status=CommonStatus.ACTIVE,
    )
    tl_emptyteam_emp = Employee(
        account_id=tl_emptyteam_acc.account_id,
        dept_id=dept.dept_id,
        emp_code="EMP-TL3",
        full_name="Empty Team TL",
        email=tl_emptyteam_acc.email,
        designation="Team Lead",
        date_of_joining=date(2024, 1, 1),
        status=CommonStatus.ACTIVE,
    )
    hr_emp = Employee(
        account_id=hr_emp_acc.account_id,
        dept_id=dept.dept_id,
        emp_code="EMP-HR1",
        full_name="HR Reviewer",
        email=hr_emp_acc.email,
        designation="HR Manager",
        date_of_joining=date(2023, 5, 1),
        status=CommonStatus.ACTIVE,
    )
    db.add_all([tl_emp, emp, tl_noteam_emp, tl_emptyteam_emp, hr_emp])
    db.flush()

    team = Team(dept_id=dept.dept_id, lead_emp_id=tl_emp.emp_id, name="Platform Team", status=TeamStatus.ACTIVE)
    empty_team = Team(dept_id=dept.dept_id, lead_emp_id=tl_emptyteam_emp.emp_id, name="Empty Team", status=TeamStatus.ACTIVE)
    db.add_all([team, empty_team])
    db.flush()

    db.add(TeamMember(team_id=team.team_id, emp_id=emp.emp_id))

    skill_py = Skill(name="Python", category="Backend")
    skill_sql = Skill(name="PostgreSQL", category="Database")
    db.add_all([skill_py, skill_sql])
    db.flush()

    db.add(
        EmployeeSkill(
            emp_id=emp.emp_id,
            skill_id=skill_py.skill_id,
            proficiency=SkillProficiency.INTERMEDIATE,
            years_of_experience=3,
        )
    )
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
        "dept": dept,
        "emp": emp,
        "tl_emp": tl_emp,
        "hr_emp": hr_emp,
        "emp_acc": emp_acc,
        "tl_acc": tl_acc,
        "tl_nolink_acc": tl_nolink_acc,
        "tl_noteam_acc": tl_noteam_acc,
        "tl_emptyteam_acc": tl_emptyteam_acc,
        "hr_acc": hr_acc,
        "hr_emp_acc": hr_emp_acc,
        "unlinked_acc": unlinked_acc,
        "client_acc": client_acc,
        "skill_py": skill_py,
        "skill_sql": skill_sql,
    }

    db.close()
    if prev is None:
        app.dependency_overrides.pop(get_db, None)
    else:
        app.dependency_overrides[get_db] = prev
    engine.dispose()


def test_profile_me_update_and_skills_endpoints(env):
    c = env["client"]
    h = env["headers"]
    db = env["db"]

    # Client forbidden from internal profile routes
    assert c.get("/api/v1/profile/me", headers=h(env["client_acc"])).status_code == 403

    # Unlinked account gets 404 across /me, PUT /me, /me/skills, /me/skill-requests
    assert c.get("/api/v1/profile/me", headers=h(env["unlinked_acc"])).status_code == 404
    assert (
        c.put("/api/v1/profile/me", json={"phone": "+1 555 222 3333"}, headers=h(env["unlinked_acc"])).status_code
        == 404
    )
    assert c.get("/api/v1/profile/me/skills", headers=h(env["unlinked_acc"])).status_code == 404
    assert c.get("/api/v1/profile/me/skill-requests", headers=h(env["unlinked_acc"])).status_code == 404

    # Happy path GET /me returns dept and team lead
    res = c.get("/api/v1/profile/me", headers=h(env["emp_acc"]))
    assert res.status_code == 200
    body = res.json()
    assert body["department"]["name"] == "Engineering"
    assert body["manager"]["emp_id"] == env["tl_emp"].emp_id
    # Walkthrough bug 50: role and teams (with each team's lead) are included
    assert body["role"] == env["emp_acc"].user_type.value
    assert all({"team_id", "name", "lead_name"} <= set(t) for t in body["teams"])

    # Walkthrough bug 52: a phone needs real digits
    bad_phone = c.put("/api/v1/profile/me", json={"phone": "-------"}, headers=h(env["emp_acc"]))
    assert bad_phone.status_code == 422

    # PUT /me updates contact info + writes audit log
    upd = c.put(
        "/api/v1/profile/me",
        json={
            "phone": "+1 555 987 6543",
            "address": "100 Main St",
            "emergency_contact": "+1 555 000 1111",
            "bio": "Backend specialist",
        },
        headers=h(env["emp_acc"]),
    )
    assert upd.status_code == 200
    assert upd.json()["phone"] == "+1 555 987 6543"
    assert db.query(AuditLog).filter(AuditLog.entity_name == "EMPLOYEE").count() == 1

    # GET /me/skills returns assigned skills
    skills_res = c.get("/api/v1/profile/me/skills", headers=h(env["emp_acc"]))
    assert skills_res.status_code == 200
    assert len(skills_res.json()) == 1
    assert skills_res.json()[0]["name"] == "Python"


def test_skill_proposal_validations_queue_and_decisions(env):
    c = env["client"]
    h = env["headers"]
    db = env["db"]

    # Unlinked employee cannot propose skill changes
    assert (
        c.post(
            "/api/v1/profile/me/skill-requests",
            json={"action": "ADD", "proposed_skill_name": "Go", "proficiency": "BEGINNER", "justification": "Need Go"},
            headers=h(env["unlinked_acc"]),
        ).status_code
        == 404
    )

    # ADD validations: missing skill_id/name, missing proficiency, non-existent skill_id, already assigned skill_id
    assert (
        c.post(
            "/api/v1/profile/me/skill-requests",
            json={"action": "ADD", "proficiency": "BEGINNER", "justification": "Missing name"},
            headers=h(env["emp_acc"]),
        ).status_code
        == 400
    )
    assert (
        c.post(
            "/api/v1/profile/me/skill-requests",
            json={"action": "ADD", "proposed_skill_name": "Docker", "justification": "Missing level"},
            headers=h(env["emp_acc"]),
        ).status_code
        == 400
    )
    assert (
        c.post(
            "/api/v1/profile/me/skill-requests",
            json={"action": "ADD", "skill_id": 99999, "proficiency": "EXPERT", "justification": "Unknown"},
            headers=h(env["emp_acc"]),
        ).status_code
        == 404
    )
    assert (
        c.post(
            "/api/v1/profile/me/skill-requests",
            json={
                "action": "ADD",
                "skill_id": env["skill_py"].skill_id,
                "proficiency": "EXPERT",
                "justification": "Already have Python",
            },
            headers=h(env["emp_acc"]),
        ).status_code
        == 400
    )

    # UPDATE validations: missing skill_id, missing proficiency, unassigned skill_id
    assert (
        c.post(
            "/api/v1/profile/me/skill-requests",
            json={"action": "UPDATE", "proficiency": "EXPERT", "justification": "Missing id"},
            headers=h(env["emp_acc"]),
        ).status_code
        == 400
    )
    assert (
        c.post(
            "/api/v1/profile/me/skill-requests",
            json={"action": "UPDATE", "skill_id": env["skill_py"].skill_id, "justification": "Missing level"},
            headers=h(env["emp_acc"]),
        ).status_code
        == 400
    )
    assert (
        c.post(
            "/api/v1/profile/me/skill-requests",
            json={
                "action": "UPDATE",
                "skill_id": env["skill_sql"].skill_id,
                "proficiency": "EXPERT",
                "justification": "Not assigned yet",
            },
            headers=h(env["emp_acc"]),
        ).status_code
        == 404
    )

    # REMOVE validations: missing skill_id, unassigned skill_id
    assert (
        c.post(
            "/api/v1/profile/me/skill-requests",
            json={"action": "REMOVE", "justification": "Missing id"},
            headers=h(env["emp_acc"]),
        ).status_code
        == 400
    )
    assert (
        c.post(
            "/api/v1/profile/me/skill-requests",
            json={"action": "REMOVE", "skill_id": env["skill_sql"].skill_id, "justification": "Not assigned"},
            headers=h(env["emp_acc"]),
        ).status_code
        == 404
    )

    # Queue visibility edge cases for Team Leads
    assert c.get("/api/v1/skill-requests", headers=h(env["tl_nolink_acc"])).status_code == 403
    assert c.get("/api/v1/skill-requests", headers=h(env["tl_noteam_acc"])).json()["total"] == 0
    assert c.get("/api/v1/skill-requests", headers=h(env["tl_emptyteam_acc"])).json()["total"] == 0

    # Propose custom skill ("Rust") + existing SQL skill + UPDATE Python
    add_rust = c.post(
        "/api/v1/profile/me/skill-requests",
        json={
            "action": "ADD",
            "proposed_skill_name": "Rust",
            "proficiency": "INTERMEDIATE",
            "years_of_experience": 2,
            "justification": "Built systems services",
        },
        headers=h(env["emp_acc"]),
    )
    assert add_rust.status_code == 201
    rust_req_id = add_rust.json()["request_id"]

    upd_py = c.post(
        "/api/v1/profile/me/skill-requests",
        json={
            "action": "UPDATE",
            "skill_id": env["skill_py"].skill_id,
            "proficiency": "EXPERT",
            "years_of_experience": 5,
            "justification": "5 years production Python",
        },
        headers=h(env["emp_acc"]),
    )
    assert upd_py.status_code == 201
    py_upd_id = upd_py.json()["request_id"]

    # HR submits own proposal and tries to self-approve/self-reject -> 403
    hr_req = c.post(
        "/api/v1/profile/me/skill-requests",
        json={"action": "ADD", "proposed_skill_name": "postgresQL", "proficiency": "BEGINNER", "justification": "Analytics"},
        headers=h(env["hr_emp_acc"]),
    )
    assert hr_req.status_code == 201
    hr_req_id = hr_req.json()["request_id"]

    assert (
        c.put(f"/api/v1/skill-requests/{hr_req_id}/approve", json={}, headers=h(env["hr_emp_acc"])).status_code == 403
    )
    assert (
        c.put(
            f"/api/v1/skill-requests/{hr_req_id}/reject",
            json={"remarks": "Cannot self reject"},
            headers=h(env["hr_emp_acc"]),
        ).status_code
        == 403
    )

    # Non-existent request -> 404, unauthorized TL -> 403
    assert c.put("/api/v1/skill-requests/99999/approve", json={}, headers=h(env["hr_acc"])).status_code == 404
    assert c.put("/api/v1/skill-requests/99999/reject", json={"remarks": "Missing"}, headers=h(env["hr_acc"])).status_code == 404
    assert c.put(f"/api/v1/skill-requests/{hr_req_id}/approve", json={}, headers=h(env["tl_acc"])).status_code == 403
    assert (
        c.put(
            f"/api/v1/skill-requests/{hr_req_id}/reject",
            json={"remarks": "Not my team"},
            headers=h(env["tl_acc"]),
        ).status_code
        == 403
    )

    # Empty reject remarks -> 400
    assert (
        c.put(f"/api/v1/skill-requests/{rust_req_id}/reject", json={"remarks": "   "}, headers=h(env["tl_acc"])).status_code
        == 400
    )

    # TL approves new custom skill ("Rust") using review_remarks and HR approves Python UPDATE + case-insensitive existing PostgreSQL ADD
    app_rust = c.put(
        f"/api/v1/skill-requests/{rust_req_id}/approve",
        json={"review_remarks": "Verified portfolio"},
        headers=h(env["tl_acc"]),
    )
    assert app_rust.status_code == 200
    assert app_rust.json()["status"] == SkillChangeStatus.APPROVED.value
    assert app_rust.json()["skill_name"] == "Rust"

    # Re-approving/rejecting already decided request -> 409
    assert c.put(f"/api/v1/skill-requests/{rust_req_id}/approve", json={}, headers=h(env["hr_acc"])).status_code == 409
    assert (
        c.put(
            f"/api/v1/skill-requests/{rust_req_id}/reject",
            json={"remarks": "Too late"},
            headers=h(env["hr_acc"]),
        ).status_code
        == 409
    )

    # Approve UPDATE on Python & ADD on existing case-insensitive PostgreSQL
    assert (
        c.put(f"/api/v1/skill-requests/{py_upd_id}/approve", json={}, headers=h(env["hr_acc"])).status_code == 200
    )
    assert c.put(f"/api/v1/skill-requests/{hr_req_id}/approve", json={}, headers=h(env["hr_acc"])).status_code == 200

    # Now propose REMOVE for Python and approve REMOVE
    rem_py = c.post(
        "/api/v1/profile/me/skill-requests",
        json={"action": "REMOVE", "skill_id": env["skill_py"].skill_id, "justification": "No longer primary"},
        headers=h(env["emp_acc"]),
    )
    assert rem_py.status_code == 201
    rem_id = rem_py.json()["request_id"]
    assert c.put(f"/api/v1/skill-requests/{rem_id}/approve", json={}, headers=h(env["tl_acc"])).status_code == 200

    # Reject another ADD request to cover reject happy path + notification
    add_go = c.post(
        "/api/v1/profile/me/skill-requests",
        json={"action": "ADD", "proposed_skill_name": "Go", "proficiency": "BEGINNER", "justification": "Learning Go"},
        headers=h(env["emp_acc"]),
    )
    assert add_go.status_code == 201
    rej_go = c.put(
        f"/api/v1/skill-requests/{add_go.json()['request_id']}/reject",
        json={"remarks": "Need project verification first"},
        headers=h(env["tl_acc"]),
    )
    assert rej_go.status_code == 200
    assert rej_go.json()["status"] == SkillChangeStatus.REJECTED.value
    assert len(c.get("/api/v1/profile/me/skill-requests", headers=h(env["emp_acc"])).json()) == 4
    assert db.query(Notification).filter(Notification.account_id == env["emp_acc"].account_id).count() >= 4
