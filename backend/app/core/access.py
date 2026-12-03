"""Who may read what: shared ownership checks for tasks, projects, teams and employees.

The routers used to check only that the caller was signed in, so any user could
read any task, project or employee record (E-10, E-17, E-18). These helpers
answer one question each ("may this user read X?") so every endpoint applies
the same rules:

- Platform admins (ADMIN, SYSTEM_ADMIN) read everything.
- A PM reads the projects they own, and the tasks and teams on them.
- A team lead reads their team, its tasks, and the projects those tasks are on.
- An employee reads the tasks assigned to them and the projects they work on.
- A client reads only their own projects (through the client portal).
"""
from __future__ import annotations

from typing import Optional

from sqlalchemy import exists, or_, select, union
from sqlalchemy.orm import Session

from app.core import roles
from app.models.client import Client
from app.models.employee import Employee
from app.models.enums import TeamStatus
from app.models.project import Project, ProjectAssignment
from app.models.project_manager import ProjectManager
from app.models.task import Task
from app.models.team import Team, TeamMember
from app.models.user_account import UserAccount


def role_of(user: UserAccount) -> str:
    raw = getattr(user, "user_type", None)
    value = raw.value if hasattr(raw, "value") else str(raw or "")
    return value.strip().upper()


def is_platform_admin(user: UserAccount) -> bool:
    return role_of(user) in roles.PLATFORM_ADMINS


def employee_for(db: Session, user: UserAccount) -> Optional[Employee]:
    account_id = getattr(user, "account_id", None)
    if account_id is None:
        return None
    return db.query(Employee).filter(Employee.account_id == account_id).first()


def pm_for(db: Session, user: UserAccount) -> Optional[ProjectManager]:
    account_id = getattr(user, "account_id", None)
    if account_id is None:
        return None
    return db.query(ProjectManager).filter(ProjectManager.account_id == account_id).first()


def client_for(db: Session, user: UserAccount) -> Optional[Client]:
    account_id = getattr(user, "account_id", None)
    if account_id is None:
        return None
    return db.query(Client).filter(Client.account_id == account_id).first()


def leads_any_active_team(db: Session, emp_id: int) -> bool:
    return db.query(
        exists().where(Team.lead_emp_id == emp_id, Team.status == TeamStatus.ACTIVE)
    ).scalar()


# ── Projects ────────────────────────────────────────────────────────────────

def owns_project(db: Session, user: UserAccount, project: Project) -> bool:
    """True for the project's own PM."""
    pm = pm_for(db, user)
    return pm is not None and pm.pm_id == project.pm_id


def employee_works_on_project(db: Session, emp_id: int, project_id: int) -> bool:
    """Assigned to the project, leads or belongs to one of its teams, or holds one of its tasks."""
    on_roster = db.query(
        exists().where(
            ProjectAssignment.project_id == project_id,
            ProjectAssignment.emp_id == emp_id,
            ProjectAssignment.released_on.is_(None),
        )
    ).scalar()
    if on_roster:
        return True
    in_team = db.query(
        exists().where(
            Team.project_id == project_id,
            or_(
                Team.lead_emp_id == emp_id,
                Team.team_id.in_(select(TeamMember.team_id).where(TeamMember.emp_id == emp_id)),
            ),
        )
    ).scalar()
    if in_team:
        return True
    led_team_ids = select(Team.team_id).where(Team.lead_emp_id == emp_id)
    return db.query(
        exists().where(
            Task.project_id == project_id,
            or_(Task.assigned_to == emp_id, Task.team_id.in_(led_team_ids)),
        )
    ).scalar()


def can_view_project(db: Session, user: UserAccount, project: Project) -> bool:
    role = role_of(user)
    if role in roles.PLATFORM_ADMINS or role == roles.MNC_EXECUTIVE:
        return True
    if role == roles.PM:
        return owns_project(db, user, project)
    if role == roles.CLIENT:
        client = client_for(db, user)
        return client is not None and client.client_id == project.client_id
    if role in (roles.EMPLOYEE, roles.TEAM_LEAD):
        emp = employee_for(db, user)
        return emp is not None and employee_works_on_project(db, emp.emp_id, project.project_id)
    return False


def can_view_project_internals(db: Session, user: UserAccount, project: Project) -> bool:
    """Roster, teams and task lists: like can_view_project, but never for clients."""
    if role_of(user) == roles.CLIENT:
        return False
    return can_view_project(db, user, project)


def visible_project_ids_for_employee(db: Session, emp_id: int):
    """Select of project ids an employee or team lead works on (for list filters)."""
    led_team_ids = select(Team.team_id).where(Team.lead_emp_id == emp_id)
    member_team_ids = select(TeamMember.team_id).where(TeamMember.emp_id == emp_id)
    return union(
        select(ProjectAssignment.project_id).where(
            ProjectAssignment.emp_id == emp_id, ProjectAssignment.released_on.is_(None)
        ),
        select(Team.project_id).where(
            Team.project_id.is_not(None),
            or_(Team.team_id.in_(led_team_ids), Team.team_id.in_(member_team_ids)),
        ),
        select(Task.project_id).where(
            or_(Task.assigned_to == emp_id, Task.team_id.in_(led_team_ids))
        ),
    )


# ── Tasks ───────────────────────────────────────────────────────────────────

def leads_task_team(db: Session, emp_id: int, task: Task) -> bool:
    """Leads the task's own team, or (for tasks without a team) a team on the task's project."""
    if task.team_id is not None:
        team = db.get(Team, task.team_id)
        if team is not None and team.lead_emp_id == emp_id:
            return True
    if task.assigned_to is not None:
        led_assignee_team = db.query(
            exists().where(
                Team.lead_emp_id == emp_id,
                Team.team_id.in_(select(TeamMember.team_id).where(TeamMember.emp_id == task.assigned_to)),
                or_(Team.project_id.is_(None), Team.project_id == task.project_id),
            )
        ).scalar()
        if led_assignee_team:
            return True
    return db.query(
        exists().where(Team.project_id == task.project_id, Team.lead_emp_id == emp_id)
    ).scalar()


def can_view_task(db: Session, user: UserAccount, task: Task) -> bool:
    """Assignee, the team's lead, the project's PM, and platform admins (E-10)."""
    role = role_of(user)
    if role in roles.PLATFORM_ADMINS:
        return True
    if role == roles.PM:
        project = db.get(Project, task.project_id)
        return project is not None and owns_project(db, user, project)
    if role in (roles.EMPLOYEE, roles.TEAM_LEAD):
        emp = employee_for(db, user)
        if emp is None:
            return False
        return task.assigned_to == emp.emp_id or leads_task_team(db, emp.emp_id, task)
    return False


# ── Teams ───────────────────────────────────────────────────────────────────

def pm_can_view_team(db: Session, user: UserAccount, team: Team) -> bool:
    """A PM sees teams on their projects, and department teams staffed on them."""
    pm = pm_for(db, user)
    if pm is None:
        return False
    own_projects = select(Project.project_id).where(Project.pm_id == pm.pm_id)
    if team.project_id is not None:
        return db.query(exists().where(Project.project_id == team.project_id, Project.pm_id == pm.pm_id)).scalar()
    member_ids = select(TeamMember.emp_id).where(TeamMember.team_id == team.team_id)
    staffed = db.query(
        exists().where(
            ProjectAssignment.project_id.in_(own_projects),
            ProjectAssignment.emp_id.in_(member_ids),
            ProjectAssignment.released_on.is_(None),
        )
    ).scalar()
    if staffed:
        return True
    return db.query(
        exists().where(Task.team_id == team.team_id, Task.project_id.in_(own_projects))
    ).scalar()


# ── Employees ───────────────────────────────────────────────────────────────

# Roles that may browse the whole employee directory (contact details included).
DIRECTORY_ROLES = (roles.HR, roles.ADMIN, roles.SYSTEM_ADMIN, roles.MNC_EXECUTIVE, roles.PM)


def can_browse_directory(db: Session, user: UserAccount) -> bool:
    role = role_of(user)
    if role in DIRECTORY_ROLES:
        return True
    if role in (roles.TEAM_LEAD, roles.EMPLOYEE):
        emp = employee_for(db, user)
        return emp is not None and leads_any_active_team(db, emp.emp_id)
    return False


def can_view_employee(db: Session, user: UserAccount, target: Employee) -> bool:
    if can_browse_directory(db, user):
        return True
    if role_of(user) not in roles.INTERNAL:
        return False
    emp = employee_for(db, user)
    if emp is None:
        return False
    if emp.emp_id == target.emp_id:
        return True
    # Teammates on the same active team can see each other.
    my_teams = select(TeamMember.team_id).where(TeamMember.emp_id == emp.emp_id)
    return db.query(
        exists().where(
            TeamMember.emp_id == target.emp_id,
            TeamMember.team_id.in_(my_teams),
        )
    ).scalar()


# ── Offboarding ─────────────────────────────────────────────────────────────

def open_task_count_for_account(db: Session, account_id) -> int:
    """Tasks still assigned to this account's employee that aren't finished (E-16)."""
    from app.models.enums import TaskStatus

    emp = db.query(Employee).filter(Employee.account_id == account_id).first()
    if emp is None:
        return 0
    return (
        db.query(Task)
        .filter(Task.assigned_to == emp.emp_id, Task.status != TaskStatus.DONE)
        .count()
    )
