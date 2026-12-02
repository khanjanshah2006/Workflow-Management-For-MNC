"""Targeted unit and validation tests for leave, repositories, schemas, and remaining branches."""

from datetime import date, timedelta
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.rbac import require_role
from app.db.base import Base
from app.features.auth.service import AuthService
from app.features.client_portal.repository import ClientPortalRepository
from app.features.client_portal.schemas import DeliverableCreateIn, DeliverableFeedbackIn
from app.features.departments import repository as dept_repo
from app.features.employees.repository import EmployeeRepository
from app.features.leave import policies_router, reallocation_router, requests_router
from app.features.leave.reallocation_service import LeaveReallocationService
from app.features.leave.repository import LeaveRepository
from app.features.leave.review_service import LeaveReviewService
from app.features.leave.schemas import (
    LeaveApprovalPayload,
    LeaveRejectionPayload,
    TaskReallocationActionIn,
    TaskReallocationActionType,
    TaskReallocationBatchIn,
)
from app.features.leave.service import LeaveService
from app.features.projects.schemas import EligibleEmployeeResponse, MilestoneCreate, MilestoneUpdate
from app.models.client import Client
from app.models.department import Department
from app.models.employee import Employee
from app.models.enums import (
    CommonStatus,
    FeedbackDecision,
    LeaveStatus,
    MilestoneStatus,
    UserType,
)
from app.models.leave import LeaveRequest, LeaveType
from app.models.project import Project, ProjectAssignment
from app.models.project_manager import ProjectManager
from app.models.task import Task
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


def test_leave_repositories_routers_services_and_schemas(db):
    # Router helpers (get_today + _get_client_ip XFF)
    req_xff = SimpleNamespace(headers={"X-Forwarded-For": "10.1.2.3, 10.1.2.4"}, client=None)
    assert policies_router._get_client_ip(req_xff) == "10.1.2.3"
    assert isinstance(reallocation_router.get_today(), date)
    assert isinstance(requests_router.get_today(), date)

    # Empty/missing repository edge cases
    assert LeaveRepository.count_conflicting_tasks_for_requests(db, []) == {}
    assert LeaveRepository.get_leave_request_with_type(db, 999999) is None
    assert LeaveRepository.get_milestone_conflicts(db, 999999, date.today(), date.today() + timedelta(days=5), set()) == []
    assert LeaveRepository.get_team_coverage(db, 999999, date.today(), date.today() + timedelta(days=5), 5) == []

    # LeaveService helpers & missing employee profile errors
    assert LeaveService.calculate_business_days(date(2026, 6, 10), date(2026, 6, 5)) == 0
    no_emp = UserAccount(email=f"nol-{uuid4().hex[:6]}@t.com", password_hash="x", user_type=UserType.EMPLOYEE, is_active=True)
    admin_acc = UserAccount(email=f"ladm-{uuid4().hex[:6]}@t.com", password_hash="x", user_type=UserType.ADMIN, is_active=True)
    db.add_all([no_emp, admin_acc])
    db.commit()

    with pytest.raises(HTTPException) as e_list:
        LeaveService.list_my_leave_history(db, no_emp)
    assert e_list.value.status_code == 403

    with pytest.raises(HTTPException) as e_cancel:
        LeaveService.cancel_leave_request(db, no_emp, 1)
    assert e_cancel.value.status_code == 403

    # TaskReallocationService edge cases: 404 leave, inactive leave status, today=None
    batch = TaskReallocationBatchIn(
        actions=[
            TaskReallocationActionIn(
                task_id=1,
                action_type=TaskReallocationActionType.EXTEND_DEADLINE,
                new_due_date=date.today() + timedelta(days=10),
                reason="Covering during planned employee leave window.",
            )
        ]
    )
    with pytest.raises(HTTPException) as e_404:
        LeaveReallocationService.reallocate_tasks(db, 999999, batch, admin_acc)
    assert e_404.value.status_code == 404

    emp_acc = UserAccount(email=f"le-{uuid4().hex[:6]}@t.com", password_hash="x", user_type=UserType.EMPLOYEE, is_active=True)
    db.add(emp_acc)
    db.flush()
    emp = Employee(account_id=emp_acc.account_id, full_name="LeaveE", email=emp_acc.email, emp_code=f"LE-{uuid4().hex[:6]}", designation="Dev", date_of_joining=date.today(), status=CommonStatus.ACTIVE)
    lt = LeaveType(name=f"Casual-{uuid4().hex[:6]}", yearly_quota=12, is_active=True)
    db.add_all([emp, lt])
    db.flush()
    rejected_lr = LeaveRequest(
        emp_id=emp.emp_id,
        leave_type_id=lt.leave_type_id,
        start_date=date.today() + timedelta(days=2),
        end_date=date.today() + timedelta(days=4),
        total_days=3,
        reason="Planned family travel outside the city.",
        status=LeaveStatus.REJECTED,
    )
    db.add(rejected_lr)
    db.commit()

    with pytest.raises(HTTPException) as e_inactive:
        LeaveReallocationService.reallocate_tasks(db, rejected_lr.leave_id, batch, admin_acc)
    assert e_inactive.value.status_code == 400

    # Leave schemas validators
    assert LeaveApprovalPayload(review_remarks="  ").review_remarks is None
    assert LeaveApprovalPayload(review_remarks=None).review_remarks is None
    assert LeaveApprovalPayload(review_remarks=" Approved ").review_remarks == "Approved"
    with pytest.raises(ValidationError):
        LeaveRejectionPayload(review_remarks="short")
    with pytest.raises(ValidationError):
        TaskReallocationActionIn(task_id=1, action_type=TaskReallocationActionType.REASSIGN, reason="Valid ten char reason")
    with pytest.raises(ValidationError):
        TaskReallocationActionIn(task_id=1, action_type=TaskReallocationActionType.EXTEND_DEADLINE, reason="Valid ten char reason")
    with pytest.raises(ValidationError):
        TaskReallocationActionIn(task_id=1, action_type=TaskReallocationActionType.REASSIGN, new_assignee_id=2, reason="short")


def test_remaining_repositories_schemas_and_auth_rbac_edges(db):
    # departments repository empty/missing helpers
    assert dept_repo.get_employees_by_ids(db, []) == []
    assert dept_repo.add_team_members(db, 999999, []) == []
    assert dept_repo.remove_team_member(db, 999999, 999999) is False
    assert EmployeeRepository.get_batch_workload_metrics(db, []) == {}

    # ClientPortalRepository get_project_team_members with ProjectAssignment
    dept = Department(name=f"CP-{uuid4().hex[:6]}")
    db.add(dept)
    db.flush()
    cl_acc = UserAccount(email=f"cpc-{uuid4().hex[:6]}@t.com", password_hash="x", user_type=UserType.CLIENT, is_active=True)
    pm_acc = UserAccount(email=f"cppm-{uuid4().hex[:6]}@t.com", password_hash="x", user_type=UserType.PM, is_active=True)
    e_acc = UserAccount(email=f"cpe-{uuid4().hex[:6]}@t.com", password_hash="x", user_type=UserType.EMPLOYEE, is_active=True)
    db.add_all([cl_acc, pm_acc, e_acc])
    db.flush()
    cl = Client(account_id=cl_acc.account_id, company_name="CP Co", contact_person="CP", email=cl_acc.email, status=CommonStatus.ACTIVE)
    pm = ProjectManager(account_id=pm_acc.account_id, emp_code=f"CPM-{uuid4().hex[:6]}", full_name="CPM", email=pm_acc.email, dept_id=dept.dept_id, date_of_joining=date.today(), status=CommonStatus.ACTIVE)
    emp = Employee(account_id=e_acc.account_id, full_name="CPEmp", email=e_acc.email, emp_code=f"CE-{uuid4().hex[:6]}", dept_id=dept.dept_id, designation="Dev", date_of_joining=date.today(), status=CommonStatus.ACTIVE)
    db.add_all([cl, pm, emp])
    db.flush()
    proj = Project(project_code=f"CPJ-{uuid4().hex[:6]}", name="CPProj", client_id=cl.client_id, pm_id=pm.pm_id, start_date=date.today())
    db.add(proj)
    db.flush()
    db.add(ProjectAssignment(project_id=proj.project_id, emp_id=emp.emp_id, role_in_project="Lead Dev"))
    db.commit()
    assert ("CPEmp", "Lead Dev") in ClientPortalRepository.get_project_team_members(db, proj.project_id)

    # client_portal schemas validators
    d_in = DeliverableCreateIn(title="  Report  ", file_url=" https://x.com/r.pdf ", description="   ")
    assert d_in.description is None
    with pytest.raises(ValidationError):
        DeliverableCreateIn(title="   ", file_url="https://x.com/r.pdf")
    fb_in = DeliverableFeedbackIn(decision="accepted", rating=5, comments="   ")
    assert fb_in.decision == FeedbackDecision.ACCEPTED
    assert fb_in.comments is None

    # projects schemas validators
    m_cr = MilestoneCreate(title="MS 1", target_date=date.today(), status=None)
    assert m_cr.status == MilestoneStatus.PENDING
    assert MilestoneCreate(title="MS 2", target_date=date.today(), status="COMPLETED").status == MilestoneStatus.COMPLETED
    m_up = MilestoneUpdate(title=" MS Up ", status="completed")
    assert m_up.status == MilestoneStatus.COMPLETED
    assert MilestoneUpdate(title=None, status=None).status is None
    with pytest.raises(ValidationError):
        MilestoneUpdate(title="   ")
    el = EligibleEmployeeResponse(
        emp_id=emp.emp_id,
        full_name="CPEmp",
        email=emp.email,
        designation="Dev",
        emp_code=emp.emp_code,
    )
    assert el.employee_id == emp.emp_id
    assert el.workload is not None

    # AuthService.verify_and_enable_mfa without mfa_secret -> 400
    with pytest.raises(HTTPException) as e_mfa:
        AuthService.verify_and_enable_mfa(db, cl_acc, "123456")
    assert e_mfa.value.status_code == 400

    # core/rbac inline call denied branch
    with pytest.raises(HTTPException):
        require_role(SimpleNamespace(user_type=UserType.EMPLOYEE, role=None, account_id=None), allowed=["ADMIN"], db=db)
