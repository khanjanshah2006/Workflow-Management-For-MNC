from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.core import access, roles
from app.core.deps import get_current_user
from app.core.rbac import require_role
from app.models.user_account import UserAccount
from app.models.enums import CommonStatus, UserType
from app.features.employees.schemas import (
    EmployeeCreate,
    EmployeeUpdate,
    EmployeeStatusUpdate,
    EmployeeUpdate,
    EmployeeSummaryResponse,
    EmployeeDetailResponse,
    EmployeeWorkloadResponse,
)
from app.features.employees.repository import EmployeeRepository
from app.features.employees.service import (
    EmployeeService,
    EmployeeNotFoundError,
    EmployeeEmailAlreadyExistsError,
    DepartmentNotFoundError,
)

router = APIRouter(prefix="/api/v1/employees", tags=["Employees"])


@router.get(
    "",
    response_model=list[EmployeeSummaryResponse],
    summary="Browse employee directory (paginated)",
    description="Retrieve list of employees with optional search, department filter, and status filter. HR, admins, executives, PMs and team leads only.",
)
def list_employees(
    response: Response,
    skip: int = Query(0, ge=0, description="Offset for pagination"),
    limit: int = Query(20, ge=1, le=100, description="Max employees per page"),
    search: Optional[str] = Query(None, description="Search by name, employee code, or email"),
    dept_id: Optional[int] = Query(None, description="Filter by department ID"),
    status_filter: Optional[CommonStatus] = Query(None, alias="status", description="Filter by status (ACTIVE / INACTIVE)"),
    db: Session = Depends(get_db),
    current_user: UserAccount = Depends(require_role(roles.INTERNAL)),
) -> list[EmployeeSummaryResponse]:
    if not access.can_browse_directory(db, current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only HR, admins, executives, PMs and team leads can browse the employee directory.",
        )
    summaries, total_count = EmployeeService.list_employees(
        db=db,
        skip=skip,
        limit=limit,
        search=search,
        dept_id=dept_id,
        status=status_filter,
    )
    response.headers["X-Total-Count"] = str(total_count)
    return summaries


@router.get(
    "/{emp_id}",
    response_model=EmployeeDetailResponse,
    summary="Get employee details by ID",
    description="Retrieve an employee record. Directory roles see anyone; other staff see themselves and their teammates.",
)
def get_employee(
    emp_id: int,
    db: Session = Depends(get_db),
    current_user: UserAccount = Depends(require_role(roles.INTERNAL)),
) -> EmployeeDetailResponse:
    target = EmployeeRepository.get_by_id(db, emp_id)
    if target is not None and not access.can_view_employee(db, current_user, target):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You don't have access to this employee's record.",
        )
    try:
        return EmployeeService.get_employee(db=db, emp_id=emp_id)
    except EmployeeNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc


@router.put(
    "/{emp_id}",
    response_model=EmployeeDetailResponse,
    summary="Update employee record (US-04 / D-07)",
    description="Update employee name, phone, designation, or department. Restricted to HR, ADMIN, and SYSTEM_ADMIN.",
)
def update_employee(
    emp_id: int,
    payload: EmployeeUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: UserAccount = Depends(require_role([roles.HR, roles.ADMIN, roles.SYSTEM_ADMIN])),
) -> EmployeeDetailResponse:
    client_ip = request.client.host if request.client else None
    try:
        return EmployeeService.update_employee(
            db=db,
            emp_id=emp_id,
            payload=payload,
            actor_account_id=current_user.account_id,
            ip_address=client_ip,
        )
    except EmployeeNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except DepartmentNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.get(
    "/{id}/workload",
    response_model=EmployeeWorkloadResponse,
    summary="Get cross-project workload metrics for an employee (US-35, US-39)",
    description="Retrieve aggregate active projects count, open tasks count, and utilization percentage. Visibility restricted to self, HR, Admin, managing PM, and Team Lead.",
)
def get_employee_workload(
    id: int,
    db: Session = Depends(get_db),
    current_user: UserAccount = Depends(get_current_user),
) -> EmployeeWorkloadResponse:
    # 1. US-35 Workload Visibility Rule (check access before 404 to avoid leaking employee IDs)
    if not EmployeeService.check_workload_access(db=db, current_user=current_user, target_emp_id=id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to view this employee's workload",
        )

    # 2. Target employee must exist
    target_emp = EmployeeRepository.get_by_id(db, id)
    if not target_emp:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Employee with ID {id} not found",
        )

    try:
        return EmployeeService.get_employee_workload(db=db, emp_id=id)
    except EmployeeNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc


@router.post(
    "",
    response_model=EmployeeDetailResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new employee and user account (US-04)",
    description="Onboard an employee, auto-generate EMP-XXXX code, and link user account. Restricted to HR and ADMIN roles.",
)
def create_employee(
    payload: EmployeeCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: UserAccount = Depends(require_role([roles.HR, roles.ADMIN, roles.SYSTEM_ADMIN])),
) -> EmployeeDetailResponse:
    client_ip = request.client.host if request.client else None
    requested_role = payload.user_type or UserType.EMPLOYEE
    actor_role = current_user.user_type.value if hasattr(current_user.user_type, "value") else str(current_user.user_type)
    if requested_role in (UserType.ADMIN, UserType.SYSTEM_ADMIN) and actor_role not in roles.PLATFORM_ADMINS:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only ADMIN or SYSTEM_ADMIN may assign ADMIN or SYSTEM_ADMIN roles")
    try:
        return EmployeeService.create_employee(
            db=db,
            payload=payload,
            actor_account_id=current_user.account_id,
            ip_address=client_ip,
        )
    except EmployeeEmailAlreadyExistsError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    except DepartmentNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc


@router.patch(
    "/{emp_id}",
    response_model=EmployeeDetailResponse,
    summary="Edit an employee record (US-04)",
    description="Update name, phone, title or department. Restricted to HR, ADMIN and SYSTEM_ADMIN.",
)
def update_employee(
    emp_id: int,
    payload: EmployeeUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: UserAccount = Depends(require_role([roles.HR, roles.ADMIN, roles.SYSTEM_ADMIN])),
) -> EmployeeDetailResponse:
    client_ip = request.client.host if request.client else None
    try:
        return EmployeeService.update_employee(
            db=db, emp_id=emp_id, payload=payload,
            actor_account_id=current_user.account_id, ip_address=client_ip,
        )
    except (EmployeeNotFoundError, DepartmentNotFoundError) as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.patch(
    "/{emp_id}/status",
    response_model=EmployeeDetailResponse,
    summary="Update employee employment status (US-04)",
    description="Change status between ACTIVE and INACTIVE, and sync account login status. Restricted to HR and ADMIN.",
)
def update_employee_status(
    emp_id: int,
    payload: EmployeeStatusUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: UserAccount = Depends(require_role([roles.HR, roles.ADMIN])),
) -> EmployeeDetailResponse:
    client_ip = request.client.host if request.client else None
    target = EmployeeRepository.get_by_id(db, emp_id)
    if target is not None and target.account_id is not None and payload.status == CommonStatus.INACTIVE:
        # Same rules as User Admin (E-1, E-2): this also turns the account off.
        if target.account_id == current_user.account_id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You cannot deactivate your own record")
        open_tasks = access.open_task_count_for_account(db, target.account_id)
        if open_tasks:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"This employee still has {open_tasks} open task(s). Reassign them before deactivating.",
            )
        target_account = db.get(UserAccount, target.account_id)
        if (
            target_account is not None
            and access.role_of(target_account) == roles.SYSTEM_ADMIN
            and access.role_of(current_user) != roles.SYSTEM_ADMIN
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only a System Admin can deactivate a System Admin",
            )
    try:
        return EmployeeService.update_employee_status(
            db=db,
            emp_id=emp_id,
            payload=payload,
            actor_account_id=current_user.account_id,
            ip_address=client_ip,
        )
    except EmployeeNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
