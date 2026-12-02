"""Unit tests for TaskRepository roster, team lookup, filtering, and progress persistence methods."""

from datetime import date
from uuid import uuid4

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.features.tasks.repository import TaskRepository
from app.models.client import Client
from app.models.department import Department
from app.models.employee import Employee
from app.models.enums import CommonStatus, PriorityLevel, ProjectStatus, TaskStatus, TeamStatus, UserType
from app.models.project import Project, ProjectAssignment
from app.models.project_manager import ProjectManager
from app.models.task import Task
from app.models.team import Team, TeamMember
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


def _seed_entities(db):
    dept = Department(name="Delivery")
    db.add(dept)
    db.flush()

    pm_acc = UserAccount(account_id=uuid4(), email="pm@repo.com", password_hash="x", user_type=UserType.PM, is_active=True)
    cl_acc = UserAccount(account_id=uuid4(), email="cl@repo.com", password_hash="x", user_type=UserType.CLIENT, is_active=True)
    db.add_all([pm_acc, cl_acc])
    db.flush()

    pm = ProjectManager(
        account_id=pm_acc.account_id,
        emp_code="PM-R1",
        full_name="Repo PM",
        email=pm_acc.email,
        date_of_joining=date(2023, 1, 1),
    )
    client = Client(
        account_id=cl_acc.account_id,
        company_name="Repo Client",
        contact_person="Ana",
        email=cl_acc.email,
        status=CommonStatus.ACTIVE,
    )
    db.add_all([pm, client])
    db.flush()

    project = Project(
        client_id=client.client_id,
        pm_id=pm.pm_id,
        project_code="PRJ-REPO",
        name="Repo Project",
        start_date=date(2026, 1, 1),
        priority=PriorityLevel.HIGH,
        status=ProjectStatus.ACTIVE,
    )
    project_noteam = Project(
        client_id=client.client_id,
        pm_id=pm.pm_id,
        project_code="PRJ-NOTEAM",
        name="No Team Project",
        start_date=date(2026, 1, 1),
        priority=PriorityLevel.MEDIUM,
        status=ProjectStatus.ACTIVE,
    )
    db.add_all([project, project_noteam])
    db.flush()

    lead = Employee(
        emp_code="E-LEAD",
        full_name="Lead E",
        email="lead@repo.com",
        designation="Team Lead",
        date_of_joining=date(2023, 1, 1),
        status=CommonStatus.ACTIVE,
    )
    member = Employee(
        emp_code="E-MEM",
        full_name="Member E",
        email="member@repo.com",
        designation="Dev",
        date_of_joining=date(2024, 1, 1),
        status=CommonStatus.ACTIVE,
    )
    rostered = Employee(
        emp_code="E-ROS",
        full_name="Roster E",
        email="roster@repo.com",
        designation="QA",
        date_of_joining=date(2024, 1, 1),
        status=CommonStatus.ACTIVE,
    )
    outsider = Employee(
        emp_code="E-OUT",
        full_name="Outsider E",
        email="outsider@repo.com",
        designation="Analyst",
        date_of_joining=date(2024, 1, 1),
        status=CommonStatus.ACTIVE,
    )
    db.add_all([lead, member, rostered, outsider])
    db.flush()

    team = Team(
        project_id=project.project_id,
        dept_id=dept.dept_id,
        lead_emp_id=lead.emp_id,
        name="Alpha Team",
        status=TeamStatus.ACTIVE,
    )
    nolead_team = Team(
        project_id=project_noteam.project_id,
        dept_id=dept.dept_id,
        lead_emp_id=None,
        name="No Lead Team",
        status=TeamStatus.ACTIVE,
    )
    db.add_all([team, nolead_team])
    db.flush()

    db.add(TeamMember(team_id=team.team_id, emp_id=member.emp_id))
    db.add(ProjectAssignment(project_id=project.project_id, emp_id=rostered.emp_id, role_in_project="QA", assigned_on=date(2026, 1, 1)))
    db.commit()

    return {
        "project": project,
        "project_noteam": project_noteam,
        "team": team,
        "nolead_team": nolead_team,
        "lead": lead,
        "member": member,
        "rostered": rostered,
        "outsider": outsider,
    }


def test_roster_eligibility_and_reassignment_methods(db):
    s = _seed_entities(db)
    pid = s["project"].project_id

    # Team lead counts as member of led team
    assert TaskRepository.is_employee_member_of_team(db, emp_id=s["lead"].emp_id, team_id=s["team"].team_id) is True

    # Project roster checks across TeamMember, Team Lead, direct ProjectAssignment, and Outsider
    assert TaskRepository.is_employee_on_project_roster(db, emp_id=s["member"].emp_id, project_id=pid) is True
    assert TaskRepository.is_employee_on_project_roster(db, emp_id=s["lead"].emp_id, project_id=pid) is True
    assert TaskRepository.is_employee_on_project_roster(db, emp_id=s["rostered"].emp_id, project_id=pid) is True
    assert TaskRepository.is_employee_on_project_roster(db, emp_id=s["outsider"].emp_id, project_id=pid) is False

    # Task without team_id (detached / lightweight object) uses project roster fallback
    detached_task = Task(
        project_id=pid,
        team_id=None,
        title="Direct Project Task",
        priority=PriorityLevel.HIGH,
        status=TaskStatus.TODO,
        progress_pct=0,
    )
    assert TaskRepository.is_employee_eligible_assignee(db, emp_id=s["rostered"].emp_id, task=detached_task) is True
    assert TaskRepository.is_employee_eligible_assignee(db, emp_id=s["outsider"].emp_id, task=detached_task) is False

    # Persisted task with team_id for reassign and progress update persistence
    task = Task(
        project_id=pid,
        team_id=s["team"].team_id,
        title="Persisted Team Task",
        priority=PriorityLevel.HIGH,
        status=TaskStatus.TODO,
        progress_pct=0,
    )
    TaskRepository.create_task(db, task)
    reassigned = TaskRepository.reassign_task(db, task, new_assignee_id=s["member"].emp_id)
    assert reassigned.assigned_to == s["member"].emp_id

    updated = TaskRepository.update_task_progress(
        db, reassigned, status=TaskStatus.BLOCKED, progress_pct=45, blocker_reason="Waiting on DB credentials"
    )
    assert updated.status == TaskStatus.BLOCKED
    assert updated.progress_pct == 45
    assert updated.blocker_reason == "Waiting on DB credentials"


def test_team_lookups_and_review_queue_priority_fallback(db):
    s = _seed_entities(db)

    # Employee with no team -> None
    assert TaskRepository.get_team_for_employee(db, s["outsider"].emp_id) is None
    assert TaskRepository.get_team_for_employee(db, s["member"].emp_id).team_id == s["team"].team_id

    # Task with no team_id resolves via assignee membership first, then project_id fallback, else None
    task_via_assignee = Task(
        project_id=s["project_noteam"].project_id,
        team_id=None,
        assigned_to=s["member"].emp_id,
        title="Assignee Team Fallback",
        priority=PriorityLevel.LOW,
        status=TaskStatus.TODO,
    )
    assert TaskRepository.get_team_for_task(db, task_via_assignee).team_id == s["team"].team_id

    task_via_project = Task(
        project_id=s["project"].project_id,
        team_id=None,
        assigned_to=None,
        title="Project Team Fallback",
        priority=PriorityLevel.LOW,
        status=TaskStatus.IN_REVIEW,
    )
    assert TaskRepository.get_team_for_task(db, task_via_project).team_id == s["team"].team_id
    assert TaskRepository.is_team_lead_for_task(db, s["lead"].emp_id, task_via_project) is True

    # Project with no teams -> None -> is_team_lead_for_task False
    orphan_project = Project(
        client_id=s["project"].client_id,
        pm_id=s["project"].pm_id,
        project_code="PRJ-ORPHAN",
        name="Orphan Project",
        start_date=date(2026, 1, 1),
        priority=PriorityLevel.LOW,
        status=ProjectStatus.PLANNED,
    )
    db.add(orphan_project)
    db.flush()
    orphan_task = Task(
        project_id=orphan_project.project_id,
        team_id=None,
        assigned_to=None,
        title="No Team Anywhere",
        priority=PriorityLevel.LOW,
        status=TaskStatus.TODO,
    )
    assert TaskRepository.get_team_for_task(db, orphan_task) is None
    assert TaskRepository.is_team_lead_for_task(db, s["lead"].emp_id, orphan_task) is False

    # Team with no lead_emp_id -> get_team_lead_employee returns None
    assert TaskRepository.get_team_lead_employee(db, s["nolead_team"].team_id) is None
    assert TaskRepository.get_team_lead_employee(db, None) is None

    # Review queue with unrecognized priority hits ValueError fallback branch cleanly
    assert TaskRepository.get_review_queue(db, priority="NONEXISTENT_PRIORITY") == []
