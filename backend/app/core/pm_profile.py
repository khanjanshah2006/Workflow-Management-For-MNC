"""Keep a project_manager profile for every account with the PM role.

Projects point at project_manager.pm_id, so a PM without a profile can't own a
project. Nothing in the app used to create the profile (only the seed scripts
did), so a PM made through User Admin or "Add employee" could never create a
project. ensure_pm_profile() closes that gap and is safe to call repeatedly.
"""
from datetime import date

from sqlalchemy.orm import Session

from app.models.employee import Employee
from app.models.enums import CommonStatus, UserType
from app.models.project_manager import ProjectManager
from app.models.user_account import UserAccount


def _is_pm(account: UserAccount) -> bool:
    user_type = account.user_type.value if hasattr(account.user_type, "value") else str(account.user_type)
    return user_type == UserType.PM.value


def ensure_pm_profile(db: Session, account: UserAccount) -> ProjectManager | None:
    """Return the account's PM profile, creating it if the account is a PM without one.

    Copies name, department, code, phone and start date from the linked employee
    record when there is one. Flushes but does not commit; the caller owns the
    transaction. Returns None for non-PM accounts.
    """
    existing = db.query(ProjectManager).filter(ProjectManager.account_id == account.account_id).first()
    if existing or not _is_pm(account):
        return existing

    # A profile created earlier for the same email but not linked: link it.
    by_email = db.query(ProjectManager).filter(ProjectManager.email == account.email).first()
    if by_email:
        by_email.account_id = account.account_id
        db.flush()
        return by_email

    employee = db.query(Employee).filter(Employee.account_id == account.account_id).first()
    emp_code = employee.emp_code if employee else f"PM-{str(account.account_id)[:8]}"
    if db.query(ProjectManager).filter(ProjectManager.emp_code == emp_code).first():
        emp_code = f"PM-{str(account.account_id)[:8]}"

    profile = ProjectManager(
        account_id=account.account_id,
        dept_id=employee.dept_id if employee else None,
        emp_code=emp_code,
        full_name=employee.full_name if employee else account.email,
        email=account.email,
        phone=employee.phone if employee else None,
        date_of_joining=employee.date_of_joining if employee and employee.date_of_joining else date.today(),
        status=CommonStatus.ACTIVE,
    )
    db.add(profile)
    db.flush()
    return profile
