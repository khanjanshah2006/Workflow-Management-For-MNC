from datetime import date
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.core import roles
from app.core.deps import get_current_user
from app.core.rbac import require_role
from app.models.user_account import UserAccount
from app.features.projects.schemas import (
    ProjectCreate,
    ProjectResponse,
    ProjectStatusUpdate,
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
    ProjectDashboardResponse,
    ProjectRisksResponse,
    TeamWorkloadItem,
)
from app.features.projects.risk_service import ProjectRiskService
from app.features.tasks.router import get_today
from app.features.projects.service import (
    ProjectService,
    ProjectNotFoundError,
    ProjectCodeAlreadyExistsError,
    ClientNotFoundError,
    ProjectManagerNotFoundError,
    EmployeeNotFoundError,
    EmployeeNotAssignedToProjectError,
    EmployeeAlreadyAssignedError,
    AssignmentNotFoundError,
    AssignmentAlreadyReleasedError,
    TeamNotFoundError,
    TeamMemberAlreadyExistsError,
    InvalidDateRangeError,
    UnauthorizedProjectAccessError,
    InvalidProjectStatusTransitionError,
    MilestoneNotFoundError,
    ProjectHasOpenTasksError,
    DuplicateMilestoneError,
    TeamLeadConflictError,
)

router = APIRouter(prefix="/api/v1/projects", tags=["Projects"])

# Role guard for project leadership
pm_or_admin_guard = require_role([roles.PM, roles.ADMIN])
# PM risk dashboard (S5-BE-2) also admits SYSTEM_ADMIN.
risk_guard = require_role([roles.PM, roles.ADMIN, roles.SYSTEM_ADMIN])


# ==========================================
# Project Endpoints (US-06)
# ==========================================

@router.post(
    "",
    response_model=ProjectResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new project (US-06)",
    description="Allows Project Managers and Admins to create a project record with dates, priority, client, and PM assignment.",
)
def create_project(
    payload: ProjectCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: UserAccount = Depends(pm_or_admin_guard),
) -> ProjectResponse:
    client_ip = request.client.host if request.client else None
    try:
        return ProjectService.create_project(
            db=db,
            payload=payload,
            current_user=current_user,
            ip_address=client_ip,
        )
    except InvalidDateRangeError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except ClientNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ProjectManagerNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ProjectCodeAlreadyExistsError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except UnauthorizedProjectAccessError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc


@router.get(
    "",
    response_model=List[ProjectResponse],
    summary="List projects (US-06)",
    description="List projects scoped to user role (PM sees managed projects; Employee sees assigned projects; Admin sees all).",
)
def list_projects(
    response: Response,
    skip: int = Query(0, ge=0, description="Offset for pagination"),
    limit: int = Query(20, ge=1, le=100, description="Max projects per page"),
    db: Session = Depends(get_db),
    current_user: UserAccount = Depends(require_role(roles.INTERNAL)),
) -> List[ProjectResponse]:
    try:
        projects, total_count = ProjectService.list_projects(
            db=db, current_user=current_user, skip=skip, limit=limit
        )
    except UnauthorizedProjectAccessError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
    response.headers["X-Total-Count"] = str(total_count)
    return projects


@router.get(
    "/{project_id}",
    response_model=ProjectResponse,
    summary="Get project details (US-06)",
    description="Retrieve a single project by primary key ID.",
)
def get_project(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: UserAccount = Depends(require_role(roles.INTERNAL)),
) -> ProjectResponse:
    try:
        return ProjectService.get_project(db=db, project_id=project_id, current_user=current_user)
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except UnauthorizedProjectAccessError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc


@router.put(
    "/{id}/status",
    response_model=ProjectStatusResponse,
    summary="Update project lifecycle status (US-36)",
    description="Transition a project through its allowed lifecycle states. Restricted to its assigned PM and System Admins.",
    responses={
        status.HTTP_400_BAD_REQUEST: {"description": "Requested lifecycle transition is not allowed."},
        status.HTTP_403_FORBIDDEN: {"description": "Caller is not the assigned Project Manager or a System Admin."},
        status.HTTP_404_NOT_FOUND: {"description": "Project does not exist."},
        422: {"description": "Request body or project ID is invalid."},
    },
)
def update_project_status(
    id: int,
    payload: ProjectStatusUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: UserAccount = Depends(pm_or_admin_guard),
) -> ProjectStatusResponse:
    client_ip = request.client.host if request.client else None
    try:
        return ProjectService.update_project_status(
            db=db,
            project_id=id,
            new_status=payload.status,
            current_user=current_user,
            ip_address=client_ip,
            confirm=payload.confirm,
        )
    except ProjectHasOpenTasksError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except InvalidProjectStatusTransitionError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except UnauthorizedProjectAccessError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc


# ==========================================
# Project Staffing Endpoints (US-07)
# ==========================================

@router.post(
    "/{project_id}/assign",
    response_model=ProjectAssignmentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Assign an employee to a project (US-07)",
    description="Allocates an employee to the project roster. Restricted to the project's PM and Admins.",
)
def assign_employee_to_project(
    project_id: int,
    payload: ProjectAssignmentCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: UserAccount = Depends(pm_or_admin_guard),
) -> ProjectAssignmentResponse:
    client_ip = request.client.host if request.client else None
    try:
        return ProjectService.assign_employee(
            db=db,
            project_id=project_id,
            payload=payload,
            current_user=current_user,
            ip_address=client_ip,
        )
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except EmployeeNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except UnauthorizedProjectAccessError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
    except EmployeeAlreadyAssignedError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc


@router.put(
    "/{project_id}/assignments/{assignment_id}/release",
    response_model=ProjectAssignmentResponse,
    summary="Release an employee from a project roster (US-07)",
    description="Ends the assignment (released_on = today). Restricted to the project's PM and Admins.",
)
def release_project_assignment(
    project_id: int,
    assignment_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: UserAccount = Depends(pm_or_admin_guard),
) -> ProjectAssignmentResponse:
    client_ip = request.client.host if request.client else None
    try:
        return ProjectService.release_assignment(
            db=db,
            project_id=project_id,
            assignment_id=assignment_id,
            current_user=current_user,
            ip_address=client_ip,
        )
    except (ProjectNotFoundError, AssignmentNotFoundError) as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except UnauthorizedProjectAccessError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
    except AssignmentAlreadyReleasedError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc


@router.get(
    "/{project_id}/assignments",
    response_model=List[ProjectAssignmentResponse],
    summary="List project roster assignments (US-07)",
    description="Retrieve all employees allocated to a project.",
)
def list_project_assignments(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: UserAccount = Depends(get_current_user),
) -> List[ProjectAssignmentResponse]:
    try:
        return ProjectService.list_assignments(db=db, project_id=project_id, current_user=current_user)
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except UnauthorizedProjectAccessError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc


@router.get(
    "/{id}/eligible-employees",
    response_model=List[EligibleEmployeeResponse],
    summary="List eligible employees for project staffing (US-39)",
    description="Retrieve active employees not already staffed on this project, joined with their cross-project workload metrics. Restricted to managing PM and Admins.",
)
def get_eligible_employees(
    id: int,
    db: Session = Depends(get_db),
    current_user: UserAccount = Depends(pm_or_admin_guard),
) -> List[EligibleEmployeeResponse]:
    try:
        return ProjectService.get_eligible_employees(db=db, project_id=id, current_user=current_user)
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except UnauthorizedProjectAccessError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc


# ==========================================
# Team Endpoints (US-07)
# ==========================================

@router.post(
    "/{project_id}/teams",
    response_model=TeamResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a team inside a project (US-07)",
    description="Creates a designated team under a project. Restricted to managing PM and Admins.",
)
def create_project_team(
    project_id: int,
    payload: TeamCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: UserAccount = Depends(pm_or_admin_guard),
) -> TeamResponse:
    client_ip = request.client.host if request.client else None
    try:
        return ProjectService.create_team(
            db=db,
            project_id=project_id,
            payload=payload,
            current_user=current_user,
            ip_address=client_ip,
        )
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except EmployeeNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except TeamLeadConflictError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except EmployeeNotAssignedToProjectError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except UnauthorizedProjectAccessError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc


@router.get(
    "/{project_id}/teams",
    response_model=List[TeamResponse],
    summary="List teams in a project (US-07)",
    description="Retrieve all teams formed within a project.",
)
def list_project_teams(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: UserAccount = Depends(get_current_user),
) -> List[TeamResponse]:
    try:
        return ProjectService.list_teams(db=db, project_id=project_id, current_user=current_user)
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except UnauthorizedProjectAccessError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc


# ==========================================
# Team Membership Endpoints (US-07)
# ==========================================

@router.post(
    "/{project_id}/teams/{team_id}/members",
    response_model=TeamMemberResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Add an allocated employee to a team (US-07)",
    description="Enforces strict domain rule: Employee MUST hold active project assignment first, returning 400 if unassigned.",
)
def add_team_member(
    project_id: int,
    team_id: int,
    payload: TeamMemberAdd,
    request: Request,
    db: Session = Depends(get_db),
    current_user: UserAccount = Depends(pm_or_admin_guard),
) -> TeamMemberResponse:
    client_ip = request.client.host if request.client else None
    try:
        return ProjectService.add_team_member(
            db=db,
            project_id=project_id,
            team_id=team_id,
            payload=payload,
            current_user=current_user,
            ip_address=client_ip,
        )
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except TeamNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except UnauthorizedProjectAccessError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
    except EmployeeNotAssignedToProjectError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except TeamMemberAlreadyExistsError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc


@router.get(
    "/{project_id}/teams/{team_id}/members",
    response_model=List[TeamMemberResponse],
    summary="List members in a team (US-07)",
    description="Retrieve all employees currently belonging to this team.",
)
def list_team_members(
    project_id: int,
    team_id: int,
    db: Session = Depends(get_db),
    current_user: UserAccount = Depends(get_current_user),
) -> List[TeamMemberResponse]:
    try:
        return ProjectService.list_team_members(
            db=db, project_id=project_id, team_id=team_id, current_user=current_user
        )
    except TeamNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except UnauthorizedProjectAccessError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc


@router.delete(
    "/{project_id}/teams/{team_id}/members/{emp_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Remove a member from a project team (US-07 / D-20)",
)
def remove_team_member(
    project_id: int,
    team_id: int,
    emp_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: UserAccount = Depends(pm_or_admin_guard),
) -> None:
    client_ip = request.client.host if request.client else None
    try:
        ProjectService.remove_team_member(
            db=db,
            project_id=project_id,
            team_id=team_id,
            emp_id=emp_id,
            current_user=current_user,
            ip_address=client_ip,
        )
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except TeamNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except UnauthorizedProjectAccessError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc


# ==========================================
# Milestone Endpoints (US-08)
# ==========================================

@router.post(
    "/{id}/milestones",
    response_model=MilestoneResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Add a project milestone (US-08)",
    description="PM adds milestone. Validates target_date is between project start_date and end_date.",
)
def create_milestone(
    id: int,
    payload: MilestoneCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: UserAccount = Depends(pm_or_admin_guard),
) -> MilestoneResponse:
    client_ip = request.client.host if request.client else None
    try:
        return ProjectService.create_milestone(
            db=db,
            project_id=id,
            payload=payload,
            current_user=current_user,
            ip_address=client_ip,
        )
    except DuplicateMilestoneError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except InvalidDateRangeError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except UnauthorizedProjectAccessError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc


@router.get(
    "/{id}/milestones",
    response_model=List[MilestoneResponse],
    summary="List project milestones (US-08)",
    description="Lists project milestones ordered by target_date ASC.",
)
def list_milestones(
    id: int,
    db: Session = Depends(get_db),
    current_user: UserAccount = Depends(get_current_user),
) -> List[MilestoneResponse]:
    try:
        return ProjectService.list_milestones(db=db, project_id=id, current_user=current_user)
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except UnauthorizedProjectAccessError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc


@router.put(
    "/{id}/milestones/{mid}",
    response_model=MilestoneResponse,
    summary="Update project milestone (US-08)",
    description="Update details or mark completed (sets completed_at = now()).",
)
def update_milestone(
    id: int,
    mid: int,
    payload: MilestoneUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: UserAccount = Depends(pm_or_admin_guard),
) -> MilestoneResponse:
    client_ip = request.client.host if request.client else None
    try:
        return ProjectService.update_milestone(
            db=db,
            project_id=id,
            milestone_id=mid,
            payload=payload,
            current_user=current_user,
            ip_address=client_ip,
        )
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except MilestoneNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except InvalidDateRangeError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except UnauthorizedProjectAccessError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc


@router.delete(
    "/{id}/milestones/{mid}",
    status_code=status.HTTP_200_OK,
    summary="Delete project milestone (US-08)",
    description="Soft delete or remove milestone.",
)
def delete_milestone(
    id: int,
    mid: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: UserAccount = Depends(pm_or_admin_guard),
) -> dict:
    client_ip = request.client.host if request.client else None
    try:
        return ProjectService.delete_milestone(
            db=db,
            project_id=id,
            milestone_id=mid,
            current_user=current_user,
            ip_address=client_ip,
        )
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except MilestoneNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except UnauthorizedProjectAccessError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc



# ==========================================
# PM Risk & Quality Dashboard (S5-BE-2: US-23, US-38, US-39)
# ==========================================

@router.get(
    "/{project_id}/dashboard",
    response_model=ProjectDashboardResponse,
    summary="PM project dashboard (US-23)",
    description="Task status counts, completion, overdue/blocked counts, milestone risk and repeated rejections for one project. Managing PM, ADMIN or SYSTEM_ADMIN.",
)
def get_project_dashboard(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: UserAccount = Depends(risk_guard),
    today: date = Depends(get_today),
) -> ProjectDashboardResponse:
    try:
        return ProjectRiskService.get_dashboard(db, project_id, current_user, today)
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except UnauthorizedProjectAccessError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc


@router.get(
    "/{project_id}/risks",
    response_model=ProjectRisksResponse,
    summary="PM project risk view (US-38)",
    description="Repeatedly rejected tasks (rejection_count >= REPEATED_REJECTION_THRESHOLD) with full rejection history, blocked tasks, at-risk milestones and a project-wide risk score. assignee_id narrows the task lists only.",
)
def get_project_risks(
    project_id: int,
    assignee_id: Optional[int] = Query(None, description="Only list tasks assigned to this employee"),
    include_done: bool = Query(False, description="Include DONE tasks in repeated rejections"),
    db: Session = Depends(get_db),
    current_user: UserAccount = Depends(risk_guard),
    today: date = Depends(get_today),
) -> ProjectRisksResponse:
    try:
        return ProjectRiskService.get_risks(
            db, project_id, current_user, today, assignee_id=assignee_id, include_done=include_done
        )
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except UnauthorizedProjectAccessError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc


@router.get(
    "/{project_id}/team-workload",
    response_model=List[TeamWorkloadItem],
    summary="Cross-project workload of project staff (US-39)",
    description="One row per employee actively assigned to the project, with open tasks here and across all projects, active project count and utilization. Aggregates only; no other projects' task details.",
)
def get_project_team_workload(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: UserAccount = Depends(risk_guard),
) -> List[TeamWorkloadItem]:
    try:
        return ProjectRiskService.get_team_workload(db, project_id, current_user)
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except UnauthorizedProjectAccessError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
