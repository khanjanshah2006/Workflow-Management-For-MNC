from datetime import date, datetime, timezone
from typing import Optional, List, Tuple
from uuid import UUID
from sqlalchemy import func
from fastapi import HTTPException
from sqlalchemy.orm import Session
from app.models.task import Task
from app.models.enums import TaskStatus

from app.models.project import Project, ProjectAssignment
from app.models.team import Team, TeamMember
from app.models.milestone import ProjectMilestone
from app.models.user_account import UserAccount
from app.models.client import Client
from app.models.employee import Employee
from app.models.department import Department
from app.models.enums import ProjectStatus, TeamStatus, UserType, AuditAction, MilestoneStatus, CommonStatus
from app.core.pm_profile import ensure_pm_profile
from app.core import access, roles
from app.core.audit import write_audit_log
from app.core.notification_types import PROJECT_ASSIGNED
from app.features.notifications.service import NotificationService
from app.features.projects.repository import ProjectRepository
from app.features.employees.repository import EmployeeRepository
from app.features.projects.schemas import (
    ProjectCreate,
    ProjectResponse,
    ProjectStatusResponse,
    ProjectAssignmentCreate,
    ProjectAssignmentResponse,
    TeamCreate,
    TeamResponse,
    TeamMemberAdd,
    TeamMemberResponse,
    MilestoneCreate,
    MilestoneUpdate,
    MilestoneResponse,
    EligibleEmployeeResponse,
    EmployeeWorkloadResponse,
)


PROJECT_STATUS_TRANSITIONS = {
    ProjectStatus.PLANNED: frozenset({ProjectStatus.ACTIVE, ProjectStatus.CANCELLED}),
    ProjectStatus.ACTIVE: frozenset(
        {ProjectStatus.ON_HOLD, ProjectStatus.COMPLETED, ProjectStatus.CANCELLED}
    ),
    ProjectStatus.ON_HOLD: frozenset({ProjectStatus.ACTIVE, ProjectStatus.CANCELLED}),
    ProjectStatus.COMPLETED: frozenset({ProjectStatus.CANCELLED}),
    ProjectStatus.CANCELLED: frozenset(),
}


# ==========================================
# Domain Exceptions
# ==========================================

class ProjectServiceError(Exception):
    """Base exception for Project service."""
    pass


class ProjectNotFoundError(ProjectServiceError):
    def __init__(self, project_id: int):
        self.project_id = project_id
        super().__init__(f"Project with ID {project_id} not found")


class ProjectCodeAlreadyExistsError(ProjectServiceError):
    def __init__(self, code: str):
        self.code = code
        super().__init__(f"Project code '{code}' already exists")


class ClientNotFoundError(ProjectServiceError):
    def __init__(self, client_id: int):
        self.client_id = client_id
        super().__init__(f"Client with ID {client_id} not found")


class ProjectManagerNotFoundError(ProjectServiceError):
    def __init__(self, pm_id_or_account: str):
        super().__init__(f"Project Manager '{pm_id_or_account}' not found")


class EmployeeNotFoundError(ProjectServiceError):
    def __init__(self, emp_id: int):
        self.emp_id = emp_id
        super().__init__(f"Employee with ID {emp_id} not found")


class EmployeeNotAssignedToProjectError(ProjectServiceError):
    def __init__(self, emp_id: int, project_id: int):
        self.emp_id = emp_id
        self.project_id = project_id
        super().__init__(f"Employee {emp_id} is not actively assigned to project {project_id}. Assign to project first.")


class EmployeeAlreadyAssignedError(ProjectServiceError):
    def __init__(self, emp_id: int, project_id: int):
        super().__init__(f"Employee {emp_id} already holds an active assignment for project {project_id}")


class AssignmentNotFoundError(ProjectServiceError):
    def __init__(self, assignment_id: int):
        super().__init__(f"Assignment {assignment_id} not found on this project")


class AssignmentAlreadyReleasedError(ProjectServiceError):
    def __init__(self, assignment_id: int):
        super().__init__(f"Assignment {assignment_id} has already been released")


class TeamNotFoundError(ProjectServiceError):
    def __init__(self, team_id: int):
        self.team_id = team_id
        super().__init__(f"Team with ID {team_id} not found")


class TeamMemberAlreadyExistsError(ProjectServiceError):
    def __init__(self, team_id: int, emp_id: int):
        super().__init__(f"Employee {emp_id} is already a member of team {team_id}")


class InvalidDateRangeError(ProjectServiceError):
    def __init__(self, message: str = "Project end_date must be on or after start_date"):
        super().__init__(message)


class UnauthorizedProjectAccessError(ProjectServiceError):
    def __init__(self, message: str = "You are not authorized to manage this project"):
        super().__init__(message)


class InvalidProjectStatusTransitionError(ProjectServiceError):
    def __init__(self, current_status: ProjectStatus, requested_status: ProjectStatus):
        super().__init__(
            f"Project status cannot transition from {current_status.value} to {requested_status.value}"
        )


class ProjectHasOpenTasksError(ProjectServiceError):
    """E-22: completing a project that still has unfinished tasks needs confirmation."""
    def __init__(self, open_count: int):
        self.open_count = open_count
        super().__init__(
            f"{open_count} task(s) are still open. Confirm to complete the project anyway."
        )


class TeamLeadConflictError(ProjectServiceError):
    pass


class DuplicateMilestoneError(ProjectServiceError):
    def __init__(self, title: str):
        super().__init__(f"A milestone named '{title}' already exists on this project.")


class MilestoneNotFoundError(ProjectServiceError):
    def __init__(self, milestone_id: int):
        self.milestone_id = milestone_id
        super().__init__(f"Milestone with ID {milestone_id} not found")


# ==========================================
# Service Implementation
# ==========================================

class ProjectService:
    """Business logic for Project Lifecycle, Staffing, and Team Structuring (US-06, US-07)."""

    @staticmethod
    def _is_admin(user: UserAccount) -> bool:
        role = user.user_type.value if hasattr(user.user_type, "value") else str(user.user_type)
        return role.upper() in ["ADMIN"]

    @staticmethod
    def _resolve_pm_id(db: Session, payload: ProjectCreate, current_user: UserAccount) -> int:
        """Resolve PM ID from payload or logged-in UserAccount."""
        if payload.pm_id:
            pm = ProjectRepository.get_pm_by_id(db, payload.pm_id)
            if not pm:
                raise ProjectManagerNotFoundError(str(payload.pm_id))
            # E-21: a PM may only create projects under their own profile.
            if not ProjectService._is_admin(current_user) and getattr(pm, "account_id", None) != current_user.account_id:
                raise UnauthorizedProjectAccessError("A PM can only create projects for themselves")
            return pm.pm_id

        # Otherwise resolve from current_user
        pm = ProjectRepository.get_pm_by_account_id(db, current_user.account_id)
        if not pm:
            # PMs created before profiles were made automatically get one now.
            pm = ensure_pm_profile(db, current_user)
        if not pm:
            raise ProjectManagerNotFoundError(f"Account {current_user.account_id}")
        return pm.pm_id

    @staticmethod
    def _verify_pm_ownership(db: Session, project: Project, current_user: UserAccount) -> None:
        """Ensure current user is the project's assigned PM or an Admin."""
        if ProjectService._is_admin(current_user):
            return

        pm = ProjectRepository.get_pm_by_account_id(db, current_user.account_id)
        if not pm or pm.pm_id != project.pm_id:
            raise UnauthorizedProjectAccessError("Only the assigned Project Manager can modify this project")

    @staticmethod
    def _verify_project_access(db: Session, project: Project, current_user: UserAccount) -> None:
        """Verify user is authorized to read this project (see app.core.access)."""
        if not access.can_view_project(db, current_user, project):
            raise UnauthorizedProjectAccessError("You don't have access to this project")

    @staticmethod
    def _verify_internal_access(db: Session, project: Project, current_user: UserAccount) -> None:
        """Roster, teams and task lists: project staff, its PM and admins only (not clients)."""
        if not access.can_view_project_internals(db, current_user, project):
            raise UnauthorizedProjectAccessError("You don't have access to this project's team data")

    # ------------------------------------------
    # Project Operations (US-06)
    # ------------------------------------------

    @staticmethod
    def create_project(
        db: Session,
        payload: ProjectCreate,
        current_user: UserAccount,
        ip_address: Optional[str] = None,
    ) -> ProjectResponse:
        """Create a new project with client and PM validation."""
        # 1. Date validation
        if payload.end_date and payload.end_date < payload.start_date:
            raise InvalidDateRangeError()

        # 2. Client validation
        client = ProjectRepository.get_client_by_id(db, payload.client_id)
        if not client:
            raise ClientNotFoundError(payload.client_id)

        # 3. PM resolution
        pm_id = ProjectService._resolve_pm_id(db, payload, current_user)

        # 4. Unique project_code check
        if ProjectRepository.get_project_by_code(db, payload.project_code):
            raise ProjectCodeAlreadyExistsError(payload.project_code)

        # 5. Create project entity
        project = Project(
            client_id=payload.client_id,
            pm_id=pm_id,
            project_code=payload.project_code.strip().upper(),
            name=payload.name.strip(),
            description=payload.description.strip() if payload.description else None,
            start_date=payload.start_date,
            end_date=payload.end_date,
            priority=payload.priority,
            status=ProjectStatus.PLANNED,
        )
        ProjectRepository.create_project(db, project)
        db.commit()
        db.refresh(project)

        # 6. Audit log
        write_audit_log(
            db=db,
            action=AuditAction.CREATE,
            entity_name="PROJECT",
            entity_ref_id=str(project.project_id),
            account_id=current_user.account_id,
            new_value={
                "project_code": project.project_code,
                "name": project.name,
                "pm_id": project.pm_id,
                "client_id": project.client_id,
            },
            ip_address=ip_address,
        )

        return ProjectResponse.model_validate(project)

    @staticmethod
    def list_projects(
        db: Session,
        current_user: UserAccount,
        skip: int = 0,
        limit: int = 20,
    ) -> Tuple[List[ProjectResponse], int]:
        """List projects in the caller's scope (E-19).

        Admins and executives see all projects, a PM the projects they own, an
        employee or team lead the projects they work on, and a client their own.
        Other roles (HR, IT) get 403.
        """
        role = access.role_of(current_user)
        pm_id = None
        emp_id = None
        client_id = None
        if role in roles.PLATFORM_ADMINS or role == roles.MNC_EXECUTIVE:
            pass
        elif role == roles.PM:
            pm = ProjectRepository.get_pm_by_account_id(db, current_user.account_id)
            if not pm:
                return [], 0
            pm_id = pm.pm_id
        elif role in (roles.EMPLOYEE, roles.TEAM_LEAD):
            emp = access.employee_for(db, current_user)
            if not emp:
                return [], 0
            emp_id = emp.emp_id
        elif role == roles.CLIENT:
            client = access.client_for(db, current_user)
            if not client:
                return [], 0
            client_id = client.client_id
        else:
            raise UnauthorizedProjectAccessError("Your role can't list projects")

        projects, total = ProjectRepository.list_projects(
            db=db, skip=skip, limit=limit, pm_id=pm_id, emp_id=emp_id, client_id=client_id
        )
        return ProjectService._with_names(db, projects), total

    @staticmethod
    def _with_names(db: Session, projects) -> List[ProjectResponse]:
        """Project rows with client and PM names, so lists don't show "Client #1 / PM #1" (R2-32)."""
        clients, pms = {}, {}
        rows = []
        for p in projects:
            response = ProjectResponse.model_validate(p)
            if p.client_id not in clients:
                client = ProjectRepository.get_client_by_id(db, p.client_id)
                clients[p.client_id] = client.company_name if client else None
            if p.pm_id not in pms:
                pm = ProjectRepository.get_pm_by_id(db, p.pm_id)
                pms[p.pm_id] = pm.full_name if pm else None
            response.client_name = clients[p.client_id]
            response.pm_name = pms[p.pm_id]
            rows.append(response)
        return rows

    @staticmethod
    def get_project(
        db: Session, project_id: int, current_user: Optional[UserAccount] = None
    ) -> ProjectResponse:
        """Fetch project by ID (only for users who may see it)."""
        project = ProjectRepository.get_project_by_id(db, project_id)
        if not project:
            raise ProjectNotFoundError(project_id)
        if current_user is not None:
            ProjectService._verify_project_access(db, project, current_user)
        response = ProjectResponse.model_validate(project)
        # Names for the project header (it used to show "PM #1" and "Client #1").
        client = ProjectRepository.get_client_by_id(db, project.client_id)
        pm = ProjectRepository.get_pm_by_id(db, project.pm_id)
        response.client_name = client.company_name if client else None
        response.pm_name = pm.full_name if pm else None
        return response

    @staticmethod
    def update_project_status(
        db: Session,
        project_id: int,
        new_status: ProjectStatus,
        current_user: UserAccount,
        ip_address: Optional[str] = None,
        confirm: bool = False,
    ) -> ProjectStatusResponse:
        """Apply an allowed lifecycle transition for the assigned PM or an admin."""
        project = ProjectRepository.get_project_by_id(db, project_id)
        if not project:
            raise ProjectNotFoundError(project_id)

        ProjectService._verify_pm_ownership(db, project, current_user)

        previous_status = project.status
        if new_status not in PROJECT_STATUS_TRANSITIONS[previous_status]:
            raise InvalidProjectStatusTransitionError(previous_status, new_status)

        if new_status == ProjectStatus.COMPLETED and not confirm:
            open_count = (
                db.query(Task)
                .filter(
                    Task.project_id == project.project_id,
                    Task.status.notin_([TaskStatus.DONE]),
                )
                .count()
            )
            if open_count:
                raise ProjectHasOpenTasksError(open_count)

        project.status = new_status
        db.commit()
        db.refresh(project)

        write_audit_log(
            db=db,
            action=AuditAction.UPDATE,
            entity_name="PROJECT",
            entity_ref_id=str(project.project_id),
            account_id=current_user.account_id,
            old_value={"status": previous_status.value},
            new_value={"status": new_status.value},
            ip_address=ip_address,
        )
        return ProjectStatusResponse(project_id=project.project_id, status=project.status)

    # ------------------------------------------
    # Staffing / Assignment Operations (US-07)
    # ------------------------------------------

    @staticmethod
    def assign_employee(
        db: Session,
        project_id: int,
        payload: ProjectAssignmentCreate,
        current_user: UserAccount,
        ip_address: Optional[str] = None,
    ) -> ProjectAssignmentResponse:
        """Allocate an employee to a project (PROJECT_ASSIGNMENT)."""
        project = ProjectRepository.get_project_by_id(db, project_id)
        if not project:
            raise ProjectNotFoundError(project_id)

        ProjectService._verify_pm_ownership(db, project, current_user)

        employee = ProjectRepository.get_employee_by_id(db, payload.emp_id)
        if not employee:
            raise EmployeeNotFoundError(payload.emp_id)

        # Check existing active assignment
        if ProjectRepository.get_active_assignment(db, project_id, payload.emp_id):
            raise EmployeeAlreadyAssignedError(payload.emp_id, project_id)

        assignment = ProjectAssignment(
            project_id=project_id,
            emp_id=payload.emp_id,
            role_in_project=payload.role_in_project.strip(),
            assigned_on=date.today(),
        )
        ProjectRepository.create_assignment(db, assignment)

        write_audit_log(
            db=db,
            action=AuditAction.CREATE,
            entity_name="PROJECT_ASSIGNMENT",
            entity_ref_id=str(assignment.assignment_id),
            account_id=current_user.account_id,
            new_value={
                "project_id": project_id,
                "emp_id": payload.emp_id,
                "role_in_project": assignment.role_in_project,
            },
            ip_address=ip_address,
        )

        if employee.account_id:
            NotificationService.create_notification(
                db=db,
                user_id=employee.account_id,
                type=PROJECT_ASSIGNED,
                title="Assigned to Project",
                message=f"You have been assigned to project '{project.name}' as {assignment.role_in_project}.",
                link=f"/projects/{project.project_id}",
            )

        db.commit()
        db.refresh(assignment)

        return ProjectAssignmentResponse.model_validate(assignment)

    @staticmethod
    def release_assignment(
        db: Session,
        project_id: int,
        assignment_id: int,
        current_user: UserAccount,
        ip_address: Optional[str] = None,
    ) -> ProjectAssignmentResponse:
        """Take an employee off a project roster: sets released_on = today (US-07)."""
        project = ProjectRepository.get_project_by_id(db, project_id)
        if not project:
            raise ProjectNotFoundError(project_id)

        ProjectService._verify_pm_ownership(db, project, current_user)

        assignment = db.get(ProjectAssignment, assignment_id)
        if assignment is None or assignment.project_id != project_id:
            raise AssignmentNotFoundError(assignment_id)
        if assignment.released_on is not None:
            raise AssignmentAlreadyReleasedError(assignment_id)

        released_on = max(date.today(), assignment.assigned_on)
        assignment.released_on = released_on
        write_audit_log(
            db=db,
            action=AuditAction.UPDATE,
            entity_name="PROJECT_ASSIGNMENT",
            entity_ref_id=str(assignment.assignment_id),
            account_id=current_user.account_id,
            old_value={"released_on": None},
            new_value={"project_id": project_id, "emp_id": assignment.emp_id, "released_on": released_on.isoformat()},
            ip_address=ip_address,
        )
        db.commit()
        db.refresh(assignment)
        return ProjectAssignmentResponse.model_validate(assignment)

    @staticmethod
    def list_assignments(
        db: Session, project_id: int, current_user: Optional[UserAccount] = None
    ) -> List[ProjectAssignmentResponse]:
        """List all assignments on a project."""
        project = ProjectRepository.get_project_by_id(db, project_id)
        if not project:
            raise ProjectNotFoundError(project_id)
        if current_user is not None:
            ProjectService._verify_internal_access(db, project, current_user)
        assignments = ProjectRepository.list_project_assignments(db, project_id)
        return [ProjectAssignmentResponse.model_validate(a) for a in assignments]

    @staticmethod
    def get_eligible_employees(
        db: Session,
        project_id: int,
        current_user: Optional[UserAccount] = None,
    ) -> List[EligibleEmployeeResponse]:
        """
        List active employees eligible to be staffed on project_id, joining their aggregate workload (US-39).
        - Verifies project exists (raises ProjectNotFoundError).
        - Excludes employees already actively staffed on this project (released_on IS NULL).
        - Excludes INACTIVE employees.
        - Computes cross-project workload metrics (active_projects_count, open_tasks_count, utilization_pct).
        """
        project = ProjectRepository.get_project_by_id(db, project_id)
        if not project:
            raise ProjectNotFoundError(project_id)

        if current_user:
            ProjectService._verify_pm_ownership(db, project, current_user)

        # Retrieve eligible active employees
        eligible_employees = ProjectRepository.get_eligible_employees(db, project_id)
        if not eligible_employees:
            return []

        # Batch workload metrics
        emp_ids = [e.emp_id for e in eligible_employees]
        workload_map = EmployeeRepository.get_batch_workload_metrics(db, emp_ids)

        # Department map
        dept_ids = {e.dept_id for e in eligible_employees if e.dept_id}
        dept_map = {}
        if dept_ids:
            departments = db.query(Department).filter(Department.dept_id.in_(dept_ids)).all()
            dept_map = {d.dept_id: d.name for d in departments}

        results = []
        for emp in eligible_employees:
            metrics = workload_map.get(emp.emp_id, {
                "employee_id": emp.emp_id,
                "active_projects_count": 0,
                "open_tasks_count": 0,
                "utilization_pct": 0.0,
            })
            workload_obj = EmployeeWorkloadResponse(**metrics)
            results.append(
                EligibleEmployeeResponse(
                    emp_id=emp.emp_id,
                    employee_id=emp.emp_id,
                    emp_code=emp.emp_code,
                    full_name=emp.full_name,
                    email=emp.email,
                    phone=emp.phone,
                    designation=emp.designation,
                    dept_id=emp.dept_id,
                    department_name=dept_map.get(emp.dept_id),
                    status=emp.status,
                    date_of_joining=emp.date_of_joining,
                    active_projects_count=metrics["active_projects_count"],
                    open_tasks_count=metrics["open_tasks_count"],
                    utilization_pct=metrics["utilization_pct"],
                    workload=workload_obj,
                )
            )

        return results


    # ------------------------------------------
    # Team & Membership Operations (US-07)
    # ------------------------------------------

    @staticmethod
    def create_team(
        db: Session,
        project_id: int,
        payload: TeamCreate,
        current_user: UserAccount,
        ip_address: Optional[str] = None,
    ) -> TeamResponse:
        """Create a team within a project."""
        project = ProjectRepository.get_project_by_id(db, project_id)
        if not project:
            raise ProjectNotFoundError(project_id)

        ProjectService._verify_pm_ownership(db, project, current_user)

        if payload.lead_emp_id:
            lead = ProjectRepository.get_employee_by_id(db, payload.lead_emp_id)
            if not lead:
                raise EmployeeNotFoundError(payload.lead_emp_id)
            # Lead must be assigned to project first
            if not ProjectRepository.get_active_assignment(db, project_id, payload.lead_emp_id):
                raise EmployeeNotAssignedToProjectError(payload.lead_emp_id, project_id)
            # G-16: one person leads one active team.
            already_leads = (
                db.query(Team)
                .filter(Team.lead_emp_id == payload.lead_emp_id, Team.status == TeamStatus.ACTIVE)
                .first()
            )
            if already_leads:
                raise TeamLeadConflictError(
                    f"That employee already leads the active team '{already_leads.name}'."
                )

        team = Team(
            project_id=project_id,
            lead_emp_id=payload.lead_emp_id,
            name=payload.name.strip(),
            description=payload.description.strip() if payload.description else None,
            status=TeamStatus.ACTIVE,
        )
        ProjectRepository.create_team(db, team)
        db.flush()

        # If lead specified, add as team member automatically
        if payload.lead_emp_id:
            lead_member = TeamMember(team_id=team.team_id, emp_id=payload.lead_emp_id)
            ProjectRepository.add_team_member(db, lead_member)

        db.commit()
        db.refresh(team)

        write_audit_log(
            db=db,
            action=AuditAction.CREATE,
            entity_name="TEAM",
            entity_ref_id=str(team.team_id),
            account_id=current_user.account_id,
            new_value={"name": team.name, "project_id": project_id, "lead_emp_id": payload.lead_emp_id},
            ip_address=ip_address,
        )

        return TeamResponse.model_validate(team)

    @staticmethod
    def list_teams(
        db: Session, project_id: int, current_user: Optional[UserAccount] = None
    ) -> List[TeamResponse]:
        """List all teams inside a project."""
        project = ProjectRepository.get_project_by_id(db, project_id)
        if not project:
            raise ProjectNotFoundError(project_id)
        if current_user is not None:
            ProjectService._verify_internal_access(db, project, current_user)
        teams = ProjectRepository.list_project_teams(db, project_id)
        return [TeamResponse.model_validate(t) for t in teams]

    @staticmethod
    def add_team_member(
        db: Session,
        project_id: int,
        team_id: int,
        payload: TeamMemberAdd,
        current_user: UserAccount,
        ip_address: Optional[str] = None,
    ) -> TeamMemberResponse:
        """
        Add employee to team.
        ENFORCES STRICT BUSINESS RULE: Employee must hold active PROJECT_ASSIGNMENT first!
        """
        project = ProjectRepository.get_project_by_id(db, project_id)
        if not project:
            raise ProjectNotFoundError(project_id)

        ProjectService._verify_pm_ownership(db, project, current_user)

        team = ProjectRepository.get_team_by_id(db, team_id)
        if not team or team.project_id != project_id:
            raise TeamNotFoundError(team_id)

        # 1. Enforce active project assignment
        if not ProjectRepository.get_active_assignment(db, project_id, payload.emp_id):
            raise EmployeeNotAssignedToProjectError(payload.emp_id, project_id)

        # 2. Check if already member
        if ProjectRepository.get_team_member(db, team_id, payload.emp_id):
            raise TeamMemberAlreadyExistsError(team_id, payload.emp_id)

        member = TeamMember(team_id=team_id, emp_id=payload.emp_id)
        ProjectRepository.add_team_member(db, member)

        write_audit_log(
            db=db,
            action=AuditAction.CREATE,
            entity_name="TEAM_MEMBER",
            entity_ref_id=str(member.team_member_id),
            account_id=current_user.account_id,
            new_value={"team_id": team_id, "emp_id": payload.emp_id},
            ip_address=ip_address,
        )

        emp = ProjectRepository.get_employee_by_id(db, payload.emp_id)
        if emp and emp.account_id:
            NotificationService.create_notification(
                db=db,
                user_id=emp.account_id,
                type=PROJECT_ASSIGNED,
                title="Added to Project Team",
                message=f"You have been added to team '{team.name}' on project '{project.name}'.",
                link=f"/projects/{project.project_id}",
            )

        db.commit()
        db.refresh(member)

        return TeamMemberResponse.model_validate(member)

    @staticmethod
    def list_team_members(
        db: Session, project_id: int, team_id: int, current_user: Optional[UserAccount] = None
    ) -> List[TeamMemberResponse]:
        """List all members of a team."""
        team = ProjectRepository.get_team_by_id(db, team_id)
        if not team or team.project_id != project_id:
            raise TeamNotFoundError(team_id)
        if current_user is not None:
            project = ProjectRepository.get_project_by_id(db, project_id)
            if project is not None:
                ProjectService._verify_internal_access(db, project, current_user)
        members = ProjectRepository.list_team_members(db, team_id)
        return [TeamMemberResponse.model_validate(m) for m in members]

    @staticmethod
    def remove_team_member(
        db: Session,
        project_id: int,
        team_id: int,
        emp_id: int,
        current_user: UserAccount,
        ip_address: Optional[str] = None,
    ) -> None:
        """Remove an employee from a project team (US-07 / D-20)."""
        project = ProjectRepository.get_project_by_id(db, project_id)
        if not project:
            raise ProjectNotFoundError(project_id)

        role = current_user.user_type.value if hasattr(current_user.user_type, "value") else str(current_user.user_type)
        if role == "PM":
            pm = ProjectRepository.get_pm_by_account_id(db, current_user.account_id)
            if not pm or project.pm_id != pm.pm_id:
                raise UnauthorizedProjectAccessError("Only the assigned PM or Admin can remove members from this project team.")

        team = ProjectRepository.get_team_by_id(db, team_id)
        if not team or team.project_id != project_id:
            raise TeamNotFoundError(team_id)

        member = ProjectRepository.get_team_member(db, team_id, emp_id)
        if not member:
            raise HTTPException(status_code=404, detail=f"Employee {emp_id} is not a member of team {team_id}.")

        db.delete(member)
        write_audit_log(
            db=db,
            action=AuditAction.DELETE,
            entity_name="TEAM_MEMBER",
            entity_ref_id=str(member.team_member_id),
            account_id=current_user.account_id,
            old_value={"team_id": team_id, "emp_id": emp_id},
            ip_address=ip_address,
            commit=False,
        )
        db.commit()

    # ------------------------------------------
    # Milestone Operations (US-08)
    # ------------------------------------------

    @staticmethod
    def create_milestone(
        db: Session,
        project_id: int,
        payload: MilestoneCreate,
        current_user: UserAccount,
        ip_address: Optional[str] = None,
    ) -> MilestoneResponse:
        """
        Create a new milestone under a project (US-08).
        Validates target_date falls within [project.start_date, project.end_date].
        Restricted to the assigned PM or System Admin.
        """
        project = ProjectRepository.get_project_by_id(db, project_id)
        if not project:
            raise ProjectNotFoundError(project_id)

        ProjectService._verify_pm_ownership(db, project, current_user)

        # Validate target_date against project timeline
        if payload.target_date < project.start_date:
            raise InvalidDateRangeError(
                f"Milestone target_date ({payload.target_date}) cannot be before project start_date ({project.start_date})"
            )
        if project.end_date and payload.target_date > project.end_date:
            raise InvalidDateRangeError(
                f"Milestone target_date ({payload.target_date}) cannot be after project end_date ({project.end_date})"
            )

        duplicate = (
            db.query(ProjectMilestone)
            .filter(
                ProjectMilestone.project_id == project_id,
                ProjectMilestone.is_deleted.is_(False),
                func.lower(ProjectMilestone.title) == payload.title.strip().lower(),
            )
            .first()
        )
        if duplicate:
            raise DuplicateMilestoneError(payload.title.strip())

        status_val = payload.status or MilestoneStatus.PENDING
        completed_at = datetime.now(timezone.utc) if status_val == MilestoneStatus.COMPLETED else None

        milestone = ProjectMilestone(
            project_id=project_id,
            title=payload.title,
            description=payload.description.strip() if payload.description else None,
            target_date=payload.target_date,
            status=status_val,
            completed_at=completed_at,
        )
        ProjectRepository.create_milestone(db, milestone)
        db.flush()

        write_audit_log(
            db=db,
            action=AuditAction.CREATE,
            entity_name="PROJECT_MILESTONE",
            entity_ref_id=str(milestone.id),
            account_id=current_user.account_id,
            new_value={
                "project_id": project_id,
                "title": milestone.title,
                "description": milestone.description,
                "target_date": str(milestone.target_date),
                "status": milestone.status.value,
                "completed_at": str(milestone.completed_at) if milestone.completed_at else None,
            },
            ip_address=ip_address,
        )
        db.refresh(milestone)

        return MilestoneResponse.model_validate(milestone)

    @staticmethod
    def list_milestones(
        db: Session, project_id: int, current_user: Optional[UserAccount] = None
    ) -> List[MilestoneResponse]:
        """
        List all active (non-deleted) milestones for a project,
        ordered by target_date ASC (US-08).
        """
        project = ProjectRepository.get_project_by_id(db, project_id)
        if not project:
            raise ProjectNotFoundError(project_id)

        if current_user is not None:
            ProjectService._verify_project_access(db, project, current_user)

        milestones = ProjectRepository.list_milestones(db, project_id)
        return [MilestoneResponse.model_validate(m) for m in milestones]

    @staticmethod
    def update_milestone(
        db: Session,
        project_id: int,
        milestone_id: int,
        payload: MilestoneUpdate,
        current_user: UserAccount,
        ip_address: Optional[str] = None,
    ) -> MilestoneResponse:
        """
        Update milestone details or mark completed (US-08).
        Sets completed_at = now() when marking completed.
        Restricted to the assigned PM or System Admin.
        """
        project = ProjectRepository.get_project_by_id(db, project_id)
        if not project:
            raise ProjectNotFoundError(project_id)

        ProjectService._verify_pm_ownership(db, project, current_user)

        milestone = ProjectRepository.get_milestone_by_id(db, milestone_id)
        if not milestone or milestone.project_id != project_id or milestone.is_deleted:
            raise MilestoneNotFoundError(milestone_id)

        # Validate target_date if provided
        if payload.target_date is not None:
            if payload.target_date < project.start_date:
                raise InvalidDateRangeError(
                    f"Milestone target_date ({payload.target_date}) cannot be before project start_date ({project.start_date})"
                )
            if project.end_date and payload.target_date > project.end_date:
                raise InvalidDateRangeError(
                    f"Milestone target_date ({payload.target_date}) cannot be after project end_date ({project.end_date})"
                )
            milestone.target_date = payload.target_date

        old_value = {
            "project_id": project_id,
            "title": milestone.title,
            "description": milestone.description,
            "target_date": str(milestone.target_date),
            "status": milestone.status.value,
            "completed_at": str(milestone.completed_at) if milestone.completed_at else None,
        }

        if payload.title is not None:
            milestone.title = payload.title
        if payload.description is not None:
            milestone.description = payload.description.strip() if payload.description else None

        if payload.status is not None:
            if payload.status == MilestoneStatus.COMPLETED:
                # Do not overwrite completed_at if already completed
                if milestone.status != MilestoneStatus.COMPLETED or milestone.completed_at is None:
                    milestone.status = MilestoneStatus.COMPLETED
                    milestone.completed_at = datetime.now(timezone.utc)
            elif payload.status == MilestoneStatus.PENDING:
                milestone.status = MilestoneStatus.PENDING
                milestone.completed_at = None

        db.flush()

        new_value = {
            "project_id": project_id,
            "title": milestone.title,
            "description": milestone.description,
            "target_date": str(milestone.target_date),
            "status": milestone.status.value,
            "completed_at": str(milestone.completed_at) if milestone.completed_at else None,
        }

        write_audit_log(
            db=db,
            action=AuditAction.UPDATE,
            entity_name="PROJECT_MILESTONE",
            entity_ref_id=str(milestone.id),
            account_id=current_user.account_id,
            old_value=old_value,
            new_value=new_value,
            ip_address=ip_address,
        )
        db.refresh(milestone)

        return MilestoneResponse.model_validate(milestone)

    @staticmethod
    def delete_milestone(
        db: Session,
        project_id: int,
        milestone_id: int,
        current_user: UserAccount,
        ip_address: Optional[str] = None,
    ) -> dict:
        """
        Soft delete milestone (US-08).
        Restricted to the assigned PM or System Admin.
        """
        project = ProjectRepository.get_project_by_id(db, project_id)
        if not project:
            raise ProjectNotFoundError(project_id)

        ProjectService._verify_pm_ownership(db, project, current_user)

        milestone = ProjectRepository.get_milestone_by_id(db, milestone_id)
        if not milestone or milestone.project_id != project_id or milestone.is_deleted:
            raise MilestoneNotFoundError(milestone_id)

        old_value = {
            "project_id": project_id,
            "title": milestone.title,
            "target_date": str(milestone.target_date),
            "status": milestone.status.value,
        }

        ProjectRepository.delete_milestone(db, milestone, soft=True)
        db.flush()

        write_audit_log(
            db=db,
            action=AuditAction.DELETE,
            entity_name="PROJECT_MILESTONE",
            entity_ref_id=str(milestone.id),
            account_id=current_user.account_id,
            old_value=old_value,
            new_value=None,
            ip_address=ip_address,
        )

        return {"message": "Milestone deleted successfully", "id": milestone.id}

