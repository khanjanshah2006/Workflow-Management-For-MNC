import json
import secrets
import string
from typing import Optional, Tuple, List, Dict
from uuid import UUID
from sqlalchemy.orm import Session

from app.models.employee import Employee
from app.models.user_account import UserAccount
from app.models.department import Department
from app.models.enums import CommonStatus, UserType, AuditAction
from app.core.pm_profile import ensure_pm_profile
from app.core import scope
from app.core.security import hash_password
from app.core.audit import write_audit_log
from app.features.employees.repository import EmployeeRepository
from app.features.employees.schemas import (
    EmployeeCreate,
    EmployeeUpdate,
    EmployeeStatusUpdate,
    EmployeeSummaryResponse,
    EmployeeDetailResponse,
    DepartmentSummary,
    EmployeeWorkloadResponse,
)

DEFAULT_WORKLOAD_VISIBILITY: Dict[str, bool] = {
    "team_lead": True,
    "pm": True,
    "hr": True,
    "mnc_executive": True,
}


def parse_workload_visibility(raw: Optional[str]) -> Dict[str, bool]:
    """Parse stored JSON workload visibility toggles, defaulting safely."""
    merged = dict(DEFAULT_WORKLOAD_VISIBILITY)
    if not raw:
        return merged
    try:
        parsed = json.loads(raw) if isinstance(raw, str) else raw
    except (TypeError, ValueError):
        return merged
    if isinstance(parsed, dict):
        for key in DEFAULT_WORKLOAD_VISIBILITY:
            if key in parsed and isinstance(parsed[key], bool):
                merged[key] = parsed[key]
    return merged


class EmployeeServiceError(Exception):
    """Base exception for employee service."""
    pass


class EmployeeNotFoundError(EmployeeServiceError):
    """Raised when employee does not exist."""
    def __init__(self, emp_id: int):
        self.emp_id = emp_id
        super().__init__(f"Employee with ID {emp_id} not found")


class EmployeeEmailAlreadyExistsError(EmployeeServiceError):
    """Raised when employee or account email is already registered."""
    def __init__(self, email: str):
        self.email = email
        super().__init__(f"An employee or user account with email '{email}' already exists")


class DepartmentNotFoundError(EmployeeServiceError):
    """Raised when department ID does not exist."""
    def __init__(self, dept_id: int):
        self.dept_id = dept_id
        super().__init__(f"Department with ID {dept_id} not found")


def _generate_default_password(length: int = 10) -> str:
    """Generate a random temporary password (e.g. Temp@x9Kq2!)."""
    alphabet = string.ascii_letters + string.digits + "!@#$%"
    return "Temp@" + "".join(secrets.choice(alphabet) for _ in range(length))


class EmployeeService:
    """Business logic for Employee Directory and HR Onboarding (US-04)."""

    @staticmethod
    def create_employee(
        db: Session,
        payload: EmployeeCreate,
        actor_account_id: Optional[UUID] = None,
        ip_address: Optional[str] = None,
    ) -> EmployeeDetailResponse:
        """
        Onboard a new employee in an atomic transaction:
        1. Checks unique email in Employee and UserAccount tables.
        2. Validates department if dept_id is provided.
        3. Creates USER_ACCOUNT with hashed temporary password.
        4. Generates unique sequential EMP-XXXX code.
        5. Creates EMPLOYEE linked to the USER_ACCOUNT.
        6. Logs state-changing action to AUDIT_LOG.
        """
        email_clean = payload.email.strip().lower()

        # Check existing employee or account email
        if EmployeeRepository.get_by_email(db, email_clean):
            raise EmployeeEmailAlreadyExistsError(email_clean)
        if EmployeeRepository.get_user_account_by_email(db, email_clean):
            raise EmployeeEmailAlreadyExistsError(email_clean)

        # Validate department
        department_obj: Optional[Department] = None
        if payload.dept_id:
            department_obj = EmployeeRepository.get_department_by_id(db, payload.dept_id)
            if not department_obj:
                raise DepartmentNotFoundError(payload.dept_id)

        # Initial password
        temp_password = payload.initial_password or _generate_default_password()
        hashed_pwd = hash_password(temp_password)

        # 1. Create UserAccount
        user_account = UserAccount(
            email=email_clean,
            password_hash=hashed_pwd,
            user_type=payload.user_type or UserType.EMPLOYEE,
            is_active=True,
            # HR chose (or generated) this password: the employee replaces it at first sign-in.
            must_change_password=True,
        )
        EmployeeRepository.create_user_account(db, user_account)

        # 2. Generate emp_code
        emp_code = EmployeeRepository.generate_next_emp_code(db)

        # 3. Create Employee
        new_employee = Employee(
            account_id=user_account.account_id,
            dept_id=payload.dept_id,
            emp_code=emp_code,
            full_name=payload.full_name.strip(),
            email=email_clean,
            phone=payload.phone.strip() if payload.phone else None,
            designation=payload.designation.strip(),
            date_of_joining=payload.date_of_joining,
            status=CommonStatus.ACTIVE,
        )
        EmployeeRepository.create_employee(db, new_employee)
        db.flush()
        ensure_pm_profile(db, user_account)

        # Commit atomic transaction
        db.commit()
        db.refresh(new_employee)

        # Record the account role so security anomaly detection can identify
        # privileged account creation. Password material is never included.
        write_audit_log(
            db=db,
            action=AuditAction.CREATE,
            entity_name="USER_ACCOUNT",
            entity_ref_id=str(user_account.account_id),
            account_id=actor_account_id,
            new_value={"user_type": user_account.user_type.value if hasattr(user_account.user_type, "value") else str(user_account.user_type)},
            ip_address=ip_address,
        )

        # 4. Audit Log
        write_audit_log(
            db=db,
            action=AuditAction.CREATE,
            entity_name="EMPLOYEE",
            entity_ref_id=str(new_employee.emp_id),
            account_id=actor_account_id,
            new_value={
                "emp_code": emp_code,
                "email": email_clean,
                "full_name": new_employee.full_name,
                "designation": new_employee.designation,
                "dept_id": new_employee.dept_id,
            },
            ip_address=ip_address,
        )

        dept_summary = None
        if department_obj:
            dept_summary = DepartmentSummary(dept_id=department_obj.dept_id, name=department_obj.name)

        return EmployeeDetailResponse(
            emp_id=new_employee.emp_id,
            account_id=new_employee.account_id,
            emp_code=new_employee.emp_code,
            full_name=new_employee.full_name,
            email=new_employee.email,
            phone=new_employee.phone,
            designation=new_employee.designation,
            dept_id=new_employee.dept_id,
            department=dept_summary,
            status=new_employee.status,
            date_of_joining=new_employee.date_of_joining,
            initial_password=temp_password,
        )

    @staticmethod
    def list_employees(
        db: Session,
        skip: int = 0,
        limit: int = 20,
        search: Optional[str] = None,
        dept_id: Optional[int] = None,
        status: Optional[CommonStatus] = None,
    ) -> Tuple[List[EmployeeSummaryResponse], int]:
        """List employees with filters and pagination."""
        employees, total = EmployeeRepository.list_employees(
            db=db, skip=skip, limit=limit, search=search, dept_id=dept_id, status=status
        )

        # Pre-fetch department names
        dept_ids = {e.dept_id for e in employees if e.dept_id}
        dept_map = {}
        if dept_ids:
            departments = db.query(Department).filter(Department.dept_id.in_(dept_ids)).all()
            dept_map = {d.dept_id: d.name for d in departments}

        summaries = [
            EmployeeSummaryResponse(
                emp_id=e.emp_id,
                emp_code=e.emp_code,
                full_name=e.full_name,
                email=e.email,
                phone=e.phone,
                designation=e.designation,
                dept_id=e.dept_id,
                department_name=dept_map.get(e.dept_id),
                status=e.status,
                date_of_joining=e.date_of_joining,
            )
            for e in employees
        ]

        return summaries, total

    @staticmethod
    def get_employee(db: Session, emp_id: int) -> EmployeeDetailResponse:
        """Fetch employee details by ID."""
        employee = EmployeeRepository.get_by_id(db, emp_id)
        if not employee:
            raise EmployeeNotFoundError(emp_id)

        dept_summary = None
        if employee.dept_id:
            dept = EmployeeRepository.get_department_by_id(db, employee.dept_id)
            if dept:
                dept_summary = DepartmentSummary(dept_id=dept.dept_id, name=dept.name)

        return EmployeeDetailResponse(
            emp_id=employee.emp_id,
            account_id=employee.account_id,
            emp_code=employee.emp_code,
            full_name=employee.full_name,
            email=employee.email,
            phone=employee.phone,
            designation=employee.designation,
            dept_id=employee.dept_id,
            department=dept_summary,
            status=employee.status,
            date_of_joining=employee.date_of_joining,
            initial_password=None,
        )

    @staticmethod
    def update_employee(
        db: Session,
        emp_id: int,
        payload: EmployeeUpdate,
        actor_account_id: Optional[UUID] = None,
        ip_address: Optional[str] = None,
    ) -> EmployeeDetailResponse:
        """Update editable employee profile fields and sync UserAccount if needed."""
        employee = EmployeeRepository.get_by_id(db, emp_id)
        if not employee:
            raise EmployeeNotFoundError(emp_id)

        old_values = {}
        new_values = {}
        data = payload.model_dump(exclude_unset=True)

        if "email" in data and data["email"] is not None:
            new_email = str(data["email"]).strip().lower()
            if new_email != employee.email.lower():
                existing_emp = EmployeeRepository.get_by_email(db, new_email)
                if existing_emp and existing_emp.emp_id != employee.emp_id:
                    raise EmployeeEmailAlreadyExistsError(new_email)
                existing_acc = EmployeeRepository.get_user_account_by_email(db, new_email)
                if existing_acc and existing_acc.account_id != employee.account_id:
                    raise EmployeeEmailAlreadyExistsError(new_email)
                old_values["email"] = employee.email
                employee.email = new_email
                new_values["email"] = new_email
                if employee.account_id:
                    account = db.get(UserAccount, employee.account_id)
                    if account:
                        account.email = new_email

        if "dept_id" in data:
            new_dept = data["dept_id"]
            if new_dept is not None and not EmployeeRepository.get_department_by_id(db, new_dept):
                raise DepartmentNotFoundError(new_dept)
            if new_dept != employee.dept_id:
                old_values["dept_id"] = employee.dept_id
                employee.dept_id = new_dept
                new_values["dept_id"] = new_dept

        for field in ("full_name", "phone", "designation", "date_of_joining"):
            if field in data:
                val = data[field]
                if field == "full_name" and val is not None:
                    val = val.strip()
                elif field == "designation" and val is not None:
                    val = val.strip()
                elif field == "phone" and isinstance(val, str):
                    val = val.strip() or None
                if field != "date_of_joining" or val is not None:
                    current_val = getattr(employee, field)
                    if current_val != val:
                        old_values[field] = str(current_val) if current_val is not None else None
                        setattr(employee, field, val)
                        new_values[field] = str(val) if val is not None else None

        if "status" in data and data["status"] is not None and data["status"] != employee.status:
            old_status = employee.status
            EmployeeRepository.update_employee_status(db, employee, data["status"])
            old_values["status"] = old_status.value if hasattr(old_status, "value") else str(old_status)
            new_values["status"] = data["status"].value if hasattr(data["status"], "value") else str(data["status"])

        if new_values:
            db.commit()
            db.refresh(employee)
            write_audit_log(
                db=db,
                action=AuditAction.UPDATE,
                entity_name="EMPLOYEE",
                entity_ref_id=str(employee.emp_id),
                account_id=actor_account_id,
                old_value=old_values,
                new_value=new_values,
                ip_address=ip_address,
            )

        return EmployeeService.get_employee(db, emp_id)

    @staticmethod
    def update_employee_status(
        db: Session,
        emp_id: int,
        payload: EmployeeStatusUpdate,
        actor_account_id: Optional[UUID] = None,
        ip_address: Optional[str] = None,
    ) -> EmployeeDetailResponse:
        """
        Soft activate or deactivate an employee and sync user account is_active state.
        Audits the status transition.
        """
        employee = EmployeeRepository.get_by_id(db, emp_id)
        if not employee:
            raise EmployeeNotFoundError(emp_id)

        old_status = employee.status
        EmployeeRepository.update_employee_status(db, employee, payload.status)
        db.commit()
        db.refresh(employee)

        # Audit log status change
        write_audit_log(
            db=db,
            action=AuditAction.UPDATE,
            entity_name="EMPLOYEE",
            entity_ref_id=str(employee.emp_id),
            account_id=actor_account_id,
            old_value={"status": old_status.value if hasattr(old_status, "value") else str(old_status)},
            new_value={"status": payload.status.value if hasattr(payload.status, "value") else str(payload.status)},
            ip_address=ip_address,
        )

        return EmployeeService.get_employee(db, emp_id)

    @staticmethod
    def check_workload_access(db: Session, current_user: UserAccount, target_emp_id: int) -> bool:
        """
        US-35: Determine if current_user is authorized to view target employee's workload.
        Respects employee-configured per-role visibility toggles (`workload_visibility`)
        while preserving self-view, ADMIN emergency access, and SYSTEM_ADMIN/peer isolation.
        """
        from app.core import roles

        caller_emp = scope.resolve_employee(db, current_user)
        if caller_emp and caller_emp.emp_id == target_emp_id:
            return True

        if current_user.user_type == roles.ADMIN:
            return True

        target_emp = EmployeeRepository.get_by_id(db, target_emp_id)
        vis = parse_workload_visibility(getattr(target_emp, "workload_visibility", None) if target_emp else None)

        if current_user.user_type == roles.HR:
            return bool(vis.get("hr", True))

        if current_user.user_type == roles.MNC_EXECUTIVE:
            return bool(vis.get("mnc_executive", True))

        if caller_emp and scope.is_team_lead_of(db, caller_emp.emp_id, target_emp_id):
            return bool(vis.get("team_lead", True))

        if current_user.account_id in scope.staffing_pm_account_ids_for(db, target_emp_id):
            return bool(vis.get("pm", True))

        caller_pm = scope.resolve_pm(db, current_user)
        if caller_pm:
            staffed_projects = scope.staffing_projects_for(db, target_emp_id)
            if any(p.pm_id == caller_pm.pm_id for p in staffed_projects):
                return bool(vis.get("pm", True))

        return False

    @staticmethod
    def get_employee_workload(db: Session, emp_id: int) -> EmployeeWorkloadResponse:
        """
        Retrieve aggregate workload metrics for an employee across all projects (US-39).
        Raises EmployeeNotFoundError if employee does not exist.
        """
        employee = EmployeeRepository.get_by_id(db, emp_id)
        if not employee:
            raise EmployeeNotFoundError(emp_id)

        metrics = EmployeeRepository.get_workload_metrics(db, emp_id)
        return EmployeeWorkloadResponse(**metrics)

