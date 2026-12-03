import logging
import os
import re
import uuid
from datetime import date, datetime, timezone
from typing import Any, List, Optional, Tuple
from uuid import UUID
from fastapi import HTTPException, Response, UploadFile, status
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.core import access, roles
from app.core.audit import write_audit_log
from app.core.files import save_file, stream_file
from app.core.urls import UnsafeUrlError, validate_public_url
from app.core.notification_types import TASK_ASSIGNED, TASK_REASSIGNED
from app.core.scope import resolve_pm
from app.features.notifications.service import NotificationService
from app.features.tasks.repository import TaskRepository
from app.features.tasks.schemas import (
    ReviewDecision,
    TaskAssignRequest,
    TaskCreate,
    TaskProgressStatus,
    TaskProgressUpdateSchema,
    TaskReassignRequest,
    TaskResponse,
    TaskResubmitResponse,
    TaskResubmitSchema,
    TaskReviewDecisionSchema,
    TaskReviewQueueItem,
    TaskReviewResponse,
)
from app.models.audit_log import AuditAction
from app.models.elevated_access_grant import ElevatedAccessGrant
from app.models.employee import Employee
from app.models.enums import MilestoneStatus, PriorityLevel, ProjectStatus, TaskStatus, TeamStatus, UserType
from app.models.milestone import ProjectMilestone
from app.models.project import Project
from app.models.project_manager import ProjectManager
from app.models.stored_file import StoredFile
from app.models.task import Task, TaskSubmission
from app.models.team import Team, TeamMember
from app.models.user_account import UserAccount

logger = logging.getLogger(__name__)

ALLOWED_EXTENSIONS = {".pdf", ".zip", ".tar.gz", ".png", ".jpg", ".jpeg", ".docx"}


# ==========================================
# Task Exceptions (US-09, US-14)
# ==========================================

def _activate_planned_project(db: Session, task: Task, actor_account_id=None) -> None:
    """R2-15: the first real work on a PLANNED project moves it to ACTIVE."""
    project = db.get(Project, task.project_id)
    if project is None or project.status != ProjectStatus.PLANNED:
        return
    project.status = ProjectStatus.ACTIVE
    write_audit_log(
        db=db,
        action=AuditAction.UPDATE,
        entity_name="PROJECT",
        entity_ref_id=str(project.project_id),
        account_id=actor_account_id,
        old_value={"status": ProjectStatus.PLANNED.value},
        new_value={"status": ProjectStatus.ACTIVE.value, "reason": "work started"},
        commit=False,
    )


class TaskNotFoundError(Exception):
    pass


class AssigneeNotFoundError(Exception):
    pass


class AssigneeNotEligibleError(Exception):
    pass


class TaskAssignmentForbiddenError(Exception):
    pass


class SameAssigneeError(Exception):
    pass


class InvalidReassignmentReasonError(Exception):
    pass


# ==========================================
# Task Management Service (US-09, US-14)
# ==========================================

class TaskService:
    """Business logic for task assignment and reassignment management (US-09, US-14)."""

    @staticmethod
    def _resolve_employee_for_account(db: Session, account_id) -> Optional[Employee]:
        """Look up the employee record matching a user account."""
        if not account_id:
            return None
        return db.query(Employee).filter(Employee.account_id == account_id).first()

    @staticmethod
    def check_can_manage_task(db: Session, current_user: UserAccount, task: Task) -> None:
        """
        Verify that the user is authorized to assign or reassign this task.
        Authorized roles: ADMIN, PM, TEAM_LEAD, or EMPLOYEE who is lead of the task's team/project.
        """
        user_type_val = (
            current_user.user_type.value
            if hasattr(current_user.user_type, "value")
            else str(current_user.user_type)
        ).upper()

        # Platform admins manage any task; a PM only tasks on projects they own (E-13).
        if user_type_val in roles.PLATFORM_ADMINS:
            return
        if user_type_val == roles.PM:
            project = db.get(Project, task.project_id)
            if project is not None and access.owns_project(db, current_user, project):
                return
            raise TaskAssignmentForbiddenError("Only the project's own PM can manage this task.")

        # Check elevated active grants if baseline is employee
        from datetime import datetime, timezone
        from app.models.elevated_access_grant import ElevatedAccessGrant

        now = datetime.now(timezone.utc)
        active_grant = (
            db.query(ElevatedAccessGrant)
            .filter(
                ElevatedAccessGrant.user_id == current_user.account_id,
                ElevatedAccessGrant.revoked_at.is_(None),
                ElevatedAccessGrant.expires_at > now,
            )
            .first()
        )
        if active_grant:
            elevated_role = active_grant.granted_role.strip().upper()
            if elevated_role in roles.PLATFORM_ADMINS:
                return

        # Check if user is a designated TEAM_LEAD or an EMPLOYEE who leads the task's team/project
        if user_type_val in ("TEAM_LEAD", "EMPLOYEE"):
            emp = TaskService._resolve_employee_for_account(db, current_user.account_id)
            if emp:
                # 1. If task has a team_id, check if employee is the team lead
                if task.team_id is not None:
                    team = db.query(Team).filter(Team.team_id == task.team_id).first()
                    if team and team.lead_emp_id == emp.emp_id:
                        return

                # 2. Check if employee leads any team on the task's project
                project_team_lead = (
                    db.query(Team)
                    .filter(Team.project_id == task.project_id, Team.lead_emp_id == emp.emp_id)
                    .first()
                )
                if project_team_lead:
                    return

        raise TaskAssignmentForbiddenError("You are not authorized to assign or manage this task.")

    @staticmethod
    def assign_task(
        db: Session,
        task_id: int,
        payload: TaskAssignRequest,
        current_user: UserAccount,
        ip_address: Optional[str] = None,
    ) -> TaskResponse:
        """
        Assign an unassigned task to an employee (US-09).
        Verifies task existence, manager authorization, and assignee eligibility within the team.
        Dispatches TASK_ASSIGNED notification and writes an audit log.
        """
        # 1. Fetch task
        task = TaskRepository.get_task_by_id(db, task_id=task_id)
        if not task:
            raise TaskNotFoundError(f"Task with ID {task_id} not found.")

        # 2. Authorize caller
        TaskService.check_can_manage_task(db, current_user=current_user, task=task)
        TaskService._ensure_not_done(task, "reassigned")

        # 3. Fetch target assignee
        assignee = TaskRepository.get_employee_by_id(db, emp_id=payload.assignee_id)
        if not assignee:
            raise AssigneeNotFoundError(f"Employee with ID {payload.assignee_id} not found.")

        # 4. Verify assignee belongs to task's team/project
        if not TaskRepository.is_employee_eligible_assignee(db, emp_id=assignee.emp_id, task=task):
            raise AssigneeNotEligibleError(
                f"Employee with ID {payload.assignee_id} is not an active member of the task team."
            )

        old_assignee_id = task.assigned_to

        # 5. Persist assignment
        updated_task = TaskRepository.assign_task(db, task=task, assignee_id=assignee.emp_id)

        # 6. Audit log entry
        write_audit_log(
            db=db,
            action=AuditAction.UPDATE,
            entity_name="TASK",
            entity_ref_id=str(task.task_id),
            account_id=current_user.account_id,
            old_value={"assigned_to": old_assignee_id},
            new_value={"assigned_to": assignee.emp_id},
            ip_address=ip_address,
        )

        # 7. Notification trigger
        if assignee.account_id:
            NotificationService.create_notification(
                db=db,
                user_id=assignee.account_id,
                type=TASK_ASSIGNED,
                title="New Task Assigned",
                message=f"You have been assigned to task #{task.task_id}: '{task.title}'",
                link=f"/tasks/{task.task_id}",
            )
            db.commit()

        return TaskResponse.model_validate(updated_task)

    @staticmethod
    def reassign_task(
        db: Session,
        task_id: int,
        payload: TaskReassignRequest,
        current_user: UserAccount,
        ip_address: Optional[str] = None,
    ) -> TaskResponse:
        """
        Reassign an active task to another team member (US-14).
        Enforces distinct assignee (new != old), reason min length (10 chars),
        team eligibility, audit logging, and dual notifications to previous & new assignees.
        """
        # 1. Fetch task
        task = TaskRepository.get_task_by_id(db, task_id=task_id)
        if not task:
            raise TaskNotFoundError(f"Task with ID {task_id} not found.")

        # 2. Authorize caller
        TaskService.check_can_manage_task(db, current_user=current_user, task=task)
        TaskService._ensure_not_done(task, "reassigned")

        # 3. Validate reason length (min 10 characters)
        clean_reason = payload.reason.strip() if payload.reason else ""
        if len(clean_reason) < 10:
            raise InvalidReassignmentReasonError("Reassignment reason must be at least 10 characters.")

        # 4. Enforce new assignee differs from current assignee
        if task.assigned_to == payload.new_assignee_id:
            raise SameAssigneeError("Cannot reassign task to the current assignee.")

        # 5. Fetch target new assignee
        new_assignee = TaskRepository.get_employee_by_id(db, emp_id=payload.new_assignee_id)
        if not new_assignee:
            raise AssigneeNotFoundError(f"Employee with ID {payload.new_assignee_id} not found.")

        # 6. Verify eligibility in team/project roster
        if not TaskRepository.is_employee_eligible_assignee(db, emp_id=new_assignee.emp_id, task=task):
            raise AssigneeNotEligibleError(
                f"Employee with ID {payload.new_assignee_id} is not an active member of the task team."
            )

        # 7-9. Persist reassignment, audit, and notify
        updated_task = TaskService._apply_reassignment(
            db=db,
            task=task,
            new_assignee=new_assignee,
            reason=clean_reason,
            actor=current_user,
            ip=ip_address,
            commit=True,
        )

        return TaskResponse.model_validate(updated_task)

    @staticmethod
    def _apply_reassignment(
        db: Session,
        task: Task,
        new_assignee: Employee,
        reason: str,
        actor: Any,
        ip: Optional[str] = None,
        *,
        commit: bool = False,
        extra_audit_data: Optional[dict] = None,
    ) -> Task:
        """
        Reusable helper to apply a task reassignment, write audit log, and send notifications (US-14).
        When commit=False, caller owns the single enclosing transaction.
        """
        previous_assignee_id = task.assigned_to
        previous_assignee = (
            TaskRepository.get_employee_by_id(db, emp_id=previous_assignee_id)
            if previous_assignee_id
            else None
        )

        # Update assignee on task
        task.assigned_to = new_assignee.emp_id
        db.flush()

        # Record structured audit log entry
        new_value: dict[str, Any] = {
            "assigned_to": new_assignee.emp_id,
            "reason": reason,
        }
        if extra_audit_data:
            new_value.update(extra_audit_data)

        account_id = getattr(actor, "account_id", None)
        write_audit_log(
            db=db,
            action=AuditAction.UPDATE,
            entity_name="TASK",
            entity_ref_id=str(task.task_id),
            account_id=account_id,
            old_value={"assigned_to": previous_assignee_id},
            new_value=new_value,
            ip_address=ip,
            commit=commit,
        )

        # Dual notification hooks
        # A. Notification for the new assignee
        if new_assignee.account_id:
            NotificationService.create_notification(
                db=db,
                user_id=new_assignee.account_id,
                type=TASK_ASSIGNED,
                title="New Task Assigned",
                message=f"You have been assigned to task #{task.task_id}: '{task.title}'",
                link=f"/tasks/{task.task_id}",
            )

        # B. Notification for the previous assignee (if exists)
        if previous_assignee and previous_assignee.account_id:
            NotificationService.create_notification(
                db=db,
                user_id=previous_assignee.account_id,
                type=TASK_REASSIGNED,
                title="Task Reassigned",
                message=(
                    f"Task #{task.task_id} ('{task.title}') has been reassigned to "
                    f"{new_assignee.full_name or 'another team member'}. Reason: {reason}"
                ),
                link=f"/tasks/{task.task_id}",
            )

        if commit:
            db.commit()
            db.refresh(task)

        return task

    # ── US-13 Review Queue & Resubmission Helpers ────────────────────────

    @classmethod
    def _resolve_employee_and_team(
        cls, db: Session, user: Any
    ) -> tuple[Optional[int], Optional[int]]:
        emp_id = getattr(user, "emp_id", None)
        team_id = getattr(user, "team_id", None)

        account_id = getattr(user, "account_id", None)
        if emp_id is None and account_id is not None:
            if isinstance(account_id, str):
                try:
                    account_id = UUID(account_id)
                except ValueError:
                    pass
            emp = TaskRepository.get_employee_by_account_id(db, account_id)
            if emp is not None:
                emp_id = emp.emp_id

        if team_id is None and emp_id is not None:
            team = TaskRepository.get_team_for_employee(db, emp_id)
            if team is not None:
                team_id = team.team_id

        return emp_id, team_id

    @classmethod
    def get_review_queue(
        cls,
        db: Session,
        current_user: Any,
        priority: Optional[str] = None,
        page: int = 1,
        limit: int = 20,
    ) -> List[TaskReviewQueueItem]:
        emp_id, team_id = cls._resolve_employee_and_team(db, current_user)
        raw_results = TaskRepository.get_review_queue(
            db=db,
            team_id=team_id,
            priority=priority,
            page=page,
            limit=limit,
        )

        queue_items: List[TaskReviewQueueItem] = []
        for task, employee, submission in raw_results:
            queue_items.append(
                TaskReviewQueueItem(
                    task_id=task.task_id,
                    title=task.title,
                    description=task.description,
                    priority=task.priority.value if hasattr(task.priority, "value") else str(task.priority),
                    status=task.status.value if hasattr(task.status, "value") else str(task.status),
                    team_id=task.team_id,
                    project_id=task.project_id,
                    milestone_id=task.milestone_id,
                    assigned_to=task.assigned_to,
                    assignee_name=employee.full_name if employee else None,
                    submission_remarks=submission.remarks if submission else None,
                    deliverable_file_url=submission.file_url if submission else None,
                    deliverable_file_name=submission.file_name if submission else None,
                    project_name=task.project_name,
                    rejection_count=task.rejection_count or 0,
                    rejection_feedback=task.rejection_feedback,
                    submission_timestamp=submission.submitted_at if submission else None,
                    created_at=task.created_at,
                    due_date=task.due_date,
                )
            )

        return queue_items

    @classmethod
    def resubmit_task(
        cls,
        db: Session,
        task_id: int,
        payload: TaskResubmitSchema,
        current_user: Any,
    ) -> TaskResubmitResponse:
        task = TaskRepository.get_task_by_id(db, task_id)
        if task is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Task with ID {task_id} not found",
            )

        emp_id, _ = cls._resolve_employee_and_team(db, current_user)

        if task.assigned_to is None or emp_id is None or task.assigned_to != emp_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access forbidden: You can only resubmit tasks assigned to you.",
            )

        current_task_status = (
            task.status.value if hasattr(task.status, "value") else str(task.status)
        )
        if current_task_status != TaskStatus.REJECTED.value and current_task_status != "REJECTED":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Task must currently have status == 'REJECTED' to resubmit. Current status: '{current_task_status}'.",
            )

        task.progress_pct = 100  # R2-12
        TaskRepository.update_task_status(db, task, TaskStatus.IN_REVIEW)

        submission = TaskRepository.create_submission(
            db=db,
            task_id=task.task_id,
            submitted_by=emp_id,
            remarks=payload.revised_remarks,
            file_url=payload.new_file_url,
        )

        cls._notify_team_lead(db, task)

        user_account_id = getattr(current_user, "account_id", None)
        write_audit_log(
            db=db,
            action=AuditAction.UPDATE,
            entity_name="TASK",
            entity_ref_id=str(task.task_id),
            account_id=user_account_id,
            old_value={"status": current_task_status},
            new_value={
                "status": TaskStatus.IN_REVIEW.value,
                "submission_id": submission.submission_id,
                "revised_remarks": payload.revised_remarks,
                "new_file_url": payload.new_file_url,
            },
        )

        db.commit()
        db.refresh(task)
        db.refresh(submission)

        return TaskResubmitResponse(
            task_id=task.task_id,
            title=task.title,
            status=task.status.value if hasattr(task.status, "value") else str(task.status),
            team_id=task.team_id,
            assigned_to=task.assigned_to,
            submission_id=submission.submission_id,
            revised_remarks=submission.remarks,
            new_file_url=submission.file_url,
            message="Task resubmitted successfully",
        )

    @classmethod
    def _notify_team_lead(cls, db: Session, task: Any) -> None:
        try:
            lead_emp: Optional[Employee] = None

            if task.team_id:
                lead_emp = TaskRepository.get_team_lead_employee(db, task.team_id)

            if lead_emp is None and task.assigned_to:
                team = TaskRepository.get_team_for_employee(db, task.assigned_to)
                if team and team.lead_emp_id:
                    lead_emp = TaskRepository.get_employee_by_id(db, team.lead_emp_id)

            if lead_emp and lead_emp.account_id:
                NotificationService.create_notification(
                    db=db,
                    user_id=lead_emp.account_id,
                    type="TASK_RESUBMITTED",
                    title="Task Resubmitted",
                    message=f"Task #{task.task_id} '{task.title}' has been resubmitted for review.",
                    link="/team-lead/tasks?tab=review",
                )
        except Exception as exc:
            logger.warning(f"Could not dispatch TASK_RESUBMITTED notification: {exc}")

    # ── US-09 / US-32 Operations ──────────────────────────────────────────

    @staticmethod
    def create_task(
        db: Session,
        payload: TaskCreate,
        actor: UserAccount,
        ip_address: Optional[str] = None,
    ) -> Task:
        actor_emp = TaskRepository.get_employee_by_account_id(db, actor.account_id)

        project = TaskRepository.get_project_by_id(db, payload.project_id)
        if not project:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Project with ID {payload.project_id} not found.",
            )

        team = TaskRepository.get_team_by_id(db, payload.team_id)
        if not team:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Team with ID {payload.team_id} not found.",
            )
        # A project team must be this project's; department teams (no project) work
        # on any project, and are what team leads use day to day.
        if team.project_id is not None and team.project_id != project.project_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="That team belongs to another project. Pick this project's team or your department team.",
            )

        is_privileged = actor.user_type in (UserType.ADMIN, UserType.SYSTEM_ADMIN) or (
            actor.user_type == UserType.PM and access.owns_project(db, actor, project)
        )
        # Leading the task's team is what counts, whatever the account type: a
        # department-team lead is promoted to TEAM_LEAD and must still qualify.
        is_team_lead = actor_emp is not None and team.lead_emp_id == actor_emp.emp_id
        if not is_privileged and not is_team_lead:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Forbidden: Only the team's lead, the project's own PM, or an Admin can create tasks here.",
            )

        if payload.milestone_id is not None:
            milestone = TaskRepository.get_milestone_by_id(db, payload.milestone_id)
            if not milestone:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Milestone with ID {payload.milestone_id} not found.",
                )
            # E-14: a milestone from another project would skew both projects' progress.
            if milestone.project_id != project.project_id:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="That milestone belongs to another project.",
                )

        if (
            payload.start_date is not None
            and payload.due_date is not None
            and payload.due_date < payload.start_date
        ):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="due_date cannot be earlier than start_date.",
            )
        TaskService._check_task_window(project, payload.start_date, payload.due_date)

        if payload.assigned_to is not None:
            assignee = TaskRepository.get_employee_by_id(db, payload.assigned_to)
            if not assignee:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Assignee employee with ID {payload.assigned_to} not found.",
                )
            if not TaskRepository.is_active_team_member(
                db, payload.team_id, payload.assigned_to
            ):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Assignee is not an active member of the specified team.",
                )

        task = Task(
            project_id=payload.project_id,
            team_id=payload.team_id,
            milestone_id=payload.milestone_id,
            assigned_to=payload.assigned_to,
            created_by=actor_emp.emp_id if actor_emp else None,
            title=payload.title,
            description=payload.description,
            priority=payload.priority,
            status=TaskStatus.TODO,
            progress_pct=0,
            rejection_count=0,
            start_date=payload.start_date,
            due_date=payload.due_date,
        )
        TaskRepository.create_task(db, task)

        # R2-8: assigning at creation notifies the assignee, like /assign does.
        if payload.assigned_to is not None and assignee.account_id:
            NotificationService.create_notification(
                db=db,
                user_id=assignee.account_id,
                type=TASK_ASSIGNED,
                title="New Task Assigned",
                message=f"You have been assigned to task #{task.task_id}: '{task.title}'",
                link=f"/tasks/{task.task_id}",
            )

        write_audit_log(
            db=db,
            action=AuditAction.CREATE,
            entity_name="TASK",
            entity_ref_id=str(task.task_id),
            account_id=actor.account_id,
            new_value={
                "title": task.title,
                "project_id": task.project_id,
                "team_id": task.team_id,
                "assigned_to": task.assigned_to,
                "status": task.status.value,
            },
            ip_address=ip_address,
        )

        db.commit()
        return TaskRepository.get_task_by_id(db, task.task_id) or task

    @staticmethod
    def _check_task_window(project, start_date, due_date) -> None:
        """E-14: task dates must sit inside the project's window and not be wholly past."""
        today = date.today()
        if due_date is not None and due_date < today:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="due_date is in the past. Pick today or a later date.",
            )
        for label, value in (("start_date", start_date), ("due_date", due_date)):
            if value is None:
                continue
            if project.start_date is not None and value < project.start_date:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"{label} is before the project starts ({project.start_date.isoformat()}).",
                )
            if project.end_date is not None and value > project.end_date:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"{label} is after the project ends ({project.end_date.isoformat()}).",
                )

    @staticmethod
    def _ensure_not_done(task: Task, action: str) -> None:
        """E-15: a finished task is locked."""
        if task.status == TaskStatus.DONE:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"This task is done and can't be {action}.",
            )

    @staticmethod
    def get_task(db: Session, task_id: int, actor: Optional[UserAccount] = None) -> Task:
        task = TaskRepository.get_task_by_id(db, task_id)
        if not task:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Task with ID {task_id} not found.",
            )
        if actor is not None and not access.can_view_task(db, actor, task):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You don't have access to this task.",
            )
        return task

    @staticmethod
    def list_my_tasks(
        db: Session,
        actor: UserAccount,
        status_filter: Optional[TaskStatus] = None,
        priority_filter: Optional[PriorityLevel] = None,
        page: int = 1,
        limit: int = 20,
    ) -> Tuple[List[Task], int]:
        actor_emp = TaskRepository.get_employee_by_account_id(db, actor.account_id)
        if not actor_emp:
            return [], 0
        return TaskRepository.list_my_tasks(
            db=db,
            emp_id=actor_emp.emp_id,
            status=status_filter,
            priority=priority_filter,
            page=page,
            limit=limit,
        )

    @staticmethod
    def list_project_tasks(
        db: Session,
        project_id: int,
        actor: Optional[UserAccount] = None,
        team_id: Optional[int] = None,
        milestone_id: Optional[int] = None,
        status_filter: Optional[TaskStatus] = None,
        page: int = 1,
        limit: int = 20,
    ) -> Tuple[List[Task], int]:
        project = TaskRepository.get_project_by_id(db, project_id)
        if not project:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Project with ID {project_id} not found.",
            )
        if actor is not None and not access.can_view_project_internals(db, actor, project):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You don't have access to this project's tasks.",
            )
        return TaskRepository.list_project_tasks(
            db=db,
            project_id=project_id,
            team_id=team_id,
            milestone_id=milestone_id,
            status=status_filter,
            page=page,
            limit=limit,
        )


# ==========================================
# Task Submission Service (US-11)
# ==========================================

class TaskSubmissionService:
    """Service layer handling task deliverables submission, validation, and lifecycle transitions (US-11)."""

    @staticmethod
    def is_allowed_filename(filename: str) -> bool:
        """Check if filename ends with one of the permitted deliverable file extensions."""
        fn_lower = filename.lower()
        if fn_lower.endswith(".tar.gz"):
            return True
        _, ext = os.path.splitext(fn_lower)
        return ext in ALLOWED_EXTENSIONS

    @classmethod
    def _notify_team_lead(
        cls,
        db: Session,
        task: Task,
        submitter: Employee,
    ) -> None:
        lead_account_id = None

        lead_emp = (
            db.query(Employee)
            .join(Team, Team.lead_emp_id == Employee.emp_id)
            .join(TeamMember, TeamMember.team_id == Team.team_id)
            .filter(TeamMember.emp_id == submitter.emp_id)
            .first()
        )
        if lead_emp and lead_emp.account_id:
            lead_account_id = lead_emp.account_id

        if not lead_account_id and task.project_id:
            project_team_lead = (
                db.query(Employee)
                .join(Team, Team.lead_emp_id == Employee.emp_id)
                .filter(Team.project_id == task.project_id)
                .first()
            )
            if project_team_lead and project_team_lead.account_id:
                lead_account_id = project_team_lead.account_id

        if not lead_account_id and task.created_by and task.created_by != submitter.emp_id:
            creator_emp = db.query(Employee).filter(Employee.emp_id == task.created_by).first()
            if creator_emp and creator_emp.account_id:
                lead_account_id = creator_emp.account_id

        if lead_account_id:
            try:
                NotificationService.create_notification(
                    db=db,
                    user_id=lead_account_id,
                    type="TASK_SUBMITTED",
                    title="Task Submitted for Review",
                    message=f"Task #{task.task_id} '{task.title}' has been submitted for review by {submitter.full_name}.",
                    link="/team-lead/tasks?tab=review",
                )
            except Exception:
                pass

    @classmethod
    def submit_task(
        cls,
        db: Session,
        task_id: int,
        remarks: str,
        current_user: UserAccount,
        file: Optional[UploadFile] = None,
        file_bytes: Optional[bytes] = None,
        original_filename: Optional[str] = None,
        pre_existing_file_url: Optional[str] = None,
        file_name: Optional[str] = None,
        file_size_bytes: Optional[int] = None,
        ip_address: Optional[str] = None,
    ) -> TaskSubmission:
        """
        Submit a task for review (US-11).
        Transitions task status from IN_PROGRESS to IN_REVIEW, validates deliverables,
        stores attachment, notifies the Team Lead, and logs audit record.
        """
        if not remarks or not remarks.strip():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Remarks are required when submitting a task for review.",
            )

        # 1. Fetch task
        task = db.query(Task).filter(Task.task_id == task_id).first()
        if not task:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Task with ID {task_id} not found.",
            )

        employee = db.query(Employee).filter(Employee.account_id == current_user.account_id).first()
        if not employee:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Employee record not found for authenticated user.",
            )

        if task.assigned_to != employee.emp_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Forbidden: Only the employee assigned to this task can submit it.",
            )

        current_status = task.status.value if hasattr(task.status, "value") else str(task.status)
        if task.status != TaskStatus.IN_PROGRESS and current_status != "IN_PROGRESS":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Cannot submit task with status '{current_status}'. Task status must be 'IN_PROGRESS'.",
            )

        if pre_existing_file_url is not None and str(pre_existing_file_url).strip():
            try:
                pre_existing_file_url = validate_public_url(str(pre_existing_file_url))
            except UnsafeUrlError as exc:
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
        else:
            pre_existing_file_url = None

        final_file_url = pre_existing_file_url
        final_file_name = file_name
        final_file_size = file_size_bytes
        stored_file_id = None

        if file or file_bytes:
            upload_payload = file if file is not None else (
                original_filename or file_name or "deliverable",
                file_bytes,
                "application/octet-stream",
            )
            stored = save_file(
                db=db,
                purpose="TASK_SUBMISSION",
                upload=upload_payload,
                uploaded_by=current_user,
            )
            final_file_name = stored.filename
            final_file_size = stored.size_bytes
            stored_file_id = stored.file_id

        old_status = current_status
        task.status = TaskStatus.IN_REVIEW
        task.progress_pct = 100  # R2-12: submitted work counts as complete pending review
        db.flush()
        _activate_planned_project(db, task, current_user.account_id)

        submission = TaskSubmission(
            task_id=task_id,
            submitted_by=employee.emp_id,
            remarks=remarks.strip(),
            file_url=None,
            file_name=final_file_name,
            file_size_bytes=final_file_size,
            file_id=stored_file_id,
        )
        db.add(submission)
        db.flush()

        submission.file_url = (
            f"/api/v1/tasks/{task_id}/submissions/{submission.submission_id}/file"
            if stored_file_id
            else pre_existing_file_url
        )
        db.flush()

        cls._notify_team_lead(db, task, employee)

        write_audit_log(
            db=db,
            action=AuditAction.UPDATE,
            entity_name="TASK",
            entity_ref_id=str(task.task_id),
            account_id=current_user.account_id,
            old_value={"status": old_status},
            new_value={
                "status": TaskStatus.IN_REVIEW.value,
                "submission_id": submission.submission_id,
                "file_name": final_file_name,
            },
            ip_address=ip_address,
        )

        db.commit()
        db.refresh(submission)
        return submission

    @classmethod
    def get_task_submissions(
        cls,
        db: Session,
        task_id: int,
        current_user: UserAccount,
    ) -> List[TaskSubmission]:
        task = db.query(Task).filter(Task.task_id == task_id).first()
        if not task:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Task with ID {task_id} not found.",
            )

        if not access.can_view_task(db, current_user, task):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Forbidden: You do not have permission to view submissions for this task.",
            )

        submissions = (
            db.query(TaskSubmission)
            .filter(TaskSubmission.task_id == task_id)
            .order_by(TaskSubmission.submitted_at.asc(), TaskSubmission.submission_id.asc())
            .all()
        )
        return submissions

    @classmethod
    def download_submission_file(
        cls,
        db: Session,
        task_id: int,
        submission_id: int,
        current_user: UserAccount,
    ) -> Response:
        task = db.query(Task).filter(Task.task_id == task_id).first()
        if not task:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Task with ID {task_id} not found.",
            )

        submission = (
            db.query(TaskSubmission)
            .filter(
                TaskSubmission.submission_id == submission_id,
                TaskSubmission.task_id == task_id,
            )
            .first()
        )
        if not submission:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Submission with ID {submission_id} not found for task {task_id}.",
            )

        if not submission.file_id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Task submission has no attached file.",
            )

        stored_file = (
            db.query(StoredFile)
            .filter(StoredFile.file_id == submission.file_id)
            .first()
        )
        if not stored_file:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="File attachment not found.",
            )

        # Scoped permissions: the assignee, the lead of the task's team, the PM of the task's project, and ADMIN.
        user_type_raw = getattr(current_user, "user_type", None)
        user_type_str = (
            user_type_raw.value if hasattr(user_type_raw, "value") else str(user_type_raw or "")
        ).upper()

        is_admin = user_type_str in [roles.ADMIN, roles.SYSTEM_ADMIN]

        current_emp = (
            db.query(Employee)
            .filter(Employee.account_id == current_user.account_id)
            .first()
        )

        is_assignee = current_emp is not None and task.assigned_to == current_emp.emp_id

        is_team_lead = False
        if current_emp and task.team_id:
            team = db.query(Team).filter(Team.team_id == task.team_id).first()
            if team and team.lead_emp_id == current_emp.emp_id:
                is_team_lead = True

        is_pm = False
        if task.project_id:
            project = db.query(Project).filter(Project.project_id == task.project_id).first()
            if project and project.pm_id:
                pm_record = db.query(ProjectManager).filter(ProjectManager.pm_id == project.pm_id).first()
                if pm_record:
                    if pm_record.account_id and pm_record.account_id == current_user.account_id:
                        is_pm = True
                    elif current_emp and pm_record.email and pm_record.email == current_emp.email:
                        is_pm = True
            if not is_pm and project:
                if hasattr(project, "project_manager_id") and current_emp:
                    if project.project_manager_id == current_emp.emp_id:
                        is_pm = True
                pm_user = resolve_pm(db, current_user)
                if pm_user and project.pm_id == pm_user.pm_id:
                    is_pm = True

        if not (is_admin or is_assignee or is_team_lead or is_pm):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Forbidden: You do not have permission to download this submission file.",
            )

        return stream_file(stored_file)





class TaskProgressService:
    """Service layer handling task progress state machine transitions, blocker tracking, and Team Lead alerts (US-10)."""

    @classmethod
    def update_progress(
        cls,
        db: Session,
        task_id: int,
        payload: TaskProgressUpdateSchema,
        current_user: UserAccount,
        ip_address: Optional[str] = None,
    ) -> Task:
        task = TaskRepository.get_task_by_id(db, task_id)
        if not task:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Task with ID {task_id} not found.",
            )

        employee = TaskRepository.get_employee_by_account_id(db, current_user.account_id)
        is_admin = current_user.user_type in [UserType.ADMIN, UserType.SYSTEM_ADMIN]

        if not employee and not is_admin:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Employee profile not found for the authenticated user.",
            )

        is_assigned = (task.assigned_to == employee.emp_id) if employee else False
        is_lead = TaskRepository.is_team_lead_for_task(db, employee.emp_id, task) if employee else False

        if not is_assigned and not is_lead and not is_admin:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Forbidden: Only the assigned employee or the Team Lead can update task progress.",
            )

        current = task.status.value if hasattr(task.status, "value") else str(task.status)
        if current in (TaskStatus.DONE.value, TaskStatus.IN_REVIEW.value):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    "This task is done and its progress is locked."
                    if current == TaskStatus.DONE.value
                    else "This task is waiting for review. Wait for the decision before changing progress."
                ),
            )

        if payload.progress_pct == 100:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Setting progress to 100% requires submitting the task for review via the /submit flow.",
            )

        if payload.progress_pct < 0 or payload.progress_pct > 99:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Progress percentage must be an integer between 0 and 99.",
            )

        if payload.status == TaskProgressStatus.BLOCKED:
            if not payload.blocker_reason or len(payload.blocker_reason.strip()) < 5:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="blocker_reason is required (minimum 5 characters) when task is flagged as BLOCKED.",
                )
            target_status = TaskStatus.BLOCKED
            target_blocker_reason = payload.blocker_reason.strip()
        elif payload.status == TaskProgressStatus.IN_PROGRESS:
            target_status = TaskStatus.IN_PROGRESS
            target_blocker_reason = None
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid status '{payload.status}'. Permitted values are 'IN_PROGRESS' and 'BLOCKED'.",
            )

        old_status = task.status.value if task.status else None
        old_progress = getattr(task, "progress_pct", 0)
        old_blocker = getattr(task, "blocker_reason", None)

        task.status = target_status
        task.progress_pct = payload.progress_pct
        task.blocker_reason = target_blocker_reason
        db.flush()
        _activate_planned_project(db, task, current_user.account_id)

        if target_status == TaskStatus.BLOCKED:
            team = TaskRepository.get_team_for_task(db, task)
            lead_emp = TaskRepository.get_team_lead_employee(db, team) if team else None
            if lead_emp and lead_emp.account_id:
                try:
                    NotificationService.create_notification(
                        db=db,
                        user_id=lead_emp.account_id,
                        type="TASK_BLOCKED",
                        title="Task Flagged as Blocked",
                        message=f"Task #{task.task_id} '{task.title}' has been flagged as BLOCKED. Reason: {target_blocker_reason}",
                        link=f"/tasks/{task.task_id}",
                    )
                except Exception:
                    pass

        write_audit_log(
            db=db,
            action=AuditAction.UPDATE,
            entity_name="TASK",
            entity_ref_id=str(task.task_id),
            account_id=current_user.account_id,
            old_value={
                "status": old_status,
                "progress_pct": old_progress,
                "blocker_reason": old_blocker,
            },
            new_value={
                "status": target_status.value,
                "progress_pct": task.progress_pct,
                "blocker_reason": target_blocker_reason,
            },
            ip_address=ip_address,
        )

        db.commit()
        db.refresh(task)
        return task


class TaskReviewService:
    """Service layer handling task review decisions, evaluation state machine, milestone recalculation, and notifications (US-12)."""

    @classmethod
    def review_task(
        cls,
        db: Session,
        task_id: int,
        payload: TaskReviewDecisionSchema,
        current_user: UserAccount,
        ip_address: Optional[str] = None,
    ) -> TaskReviewResponse:
        """
        Evaluate a submitted task (US-12): approve (completing task and updating milestones)
        or reject (requesting revisions with mandatory feedback).
        """
        task = db.query(Task).filter(Task.task_id == task_id).first()
        if not task:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Task with ID {task_id} not found.",
            )

        user_type_str = str(
            current_user.user_type.value if hasattr(current_user.user_type, "value") else current_user.user_type
        ).upper()

        now_utc = datetime.now(timezone.utc)
        active_grants = (
            db.query(ElevatedAccessGrant)
            .filter(
                ElevatedAccessGrant.user_id == current_user.account_id,
                ElevatedAccessGrant.revoked_at.is_(None),
                ElevatedAccessGrant.expires_at > now_utc,
            )
            .all()
        )
        effective_roles = {user_type_str} | {
            grant.granted_role.strip().upper()
            for grant in active_grants
            if grant.granted_role
        }

        is_authorized = False
        if "ADMIN" in effective_roles or "SYSTEM_ADMIN" in effective_roles:
            is_authorized = True
        elif roles.PM in effective_roles:
            pm = db.query(ProjectManager).filter(ProjectManager.account_id == current_user.account_id).first()
            project = db.query(Project).filter(Project.project_id == task.project_id).first()
            if pm and project and project.pm_id == pm.pm_id:
                is_authorized = True
            elif not (effective_roles & {"TEAM_LEAD", "EMPLOYEE"}):
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Forbidden: Only the Project Manager assigned to this project can review this task.",
                )

        if not is_authorized and (effective_roles & {"TEAM_LEAD", "EMPLOYEE"}):
            emp = db.query(Employee).filter(Employee.account_id == current_user.account_id).first()
            if not emp:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Forbidden: Employee profile not found.",
                )

            # Check if user is the active Team Lead of the assigned employee's team (scoped to team/project or department team)
            is_lead_of_assigned_team = False
            if task.assigned_to:
                scope_filter = (
                    Team.team_id == task.team_id
                    if getattr(task, "team_id", None) is not None
                    else or_(Team.project_id.is_(None), Team.project_id == task.project_id)
                )
                is_lead_of_assigned_team = (
                    db.query(Team)
                    .join(TeamMember, TeamMember.team_id == Team.team_id)
                    .filter(
                        TeamMember.emp_id == task.assigned_to,
                        Team.lead_emp_id == emp.emp_id,
                        Team.status == TeamStatus.ACTIVE,
                        scope_filter,
                    )
                    .first()
                    is not None
                )

            # If task.team_id is explicitly set, check active lead of that team
            is_lead_of_task_team = False
            if getattr(task, "team_id", None):
                is_lead_of_task_team = (
                    db.query(Team)
                    .filter(
                        Team.team_id == task.team_id,
                        Team.lead_emp_id == emp.emp_id,
                        Team.status == TeamStatus.ACTIVE,
                    )
                    .first()
                    is not None
                )

            # If employee not mapped in TeamMember, fallback to active team on the project
            lead_for_project_team = False
            if (
                not is_lead_of_assigned_team
                and not is_lead_of_task_team
                and not db.query(TeamMember).filter(TeamMember.emp_id == task.assigned_to).first()
            ):
                lead_for_project_team = (
                    db.query(Team)
                    .filter(
                        Team.project_id == task.project_id,
                        Team.lead_emp_id == emp.emp_id,
                        Team.status == TeamStatus.ACTIVE,
                    )
                    .first()
                    is not None
                )

            if is_lead_of_assigned_team or is_lead_of_task_team or lead_for_project_team:
                is_authorized = True

        if not is_authorized:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Forbidden: Only the Team Lead of that task's team or the Project Manager can review.",
            )

        # Status Check: Must be IN_REVIEW
        if task.status != TaskStatus.IN_REVIEW:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Task is not awaiting review.",
            )

        if payload.decision != ReviewDecision.APPROVE and (
            not payload.feedback or len(payload.feedback.strip()) < 10
        ):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Feedback is mandatory (minimum 10 characters) when rejecting a task.",
            )

        # Claim the review atomically (E-12): only one request can move the task
        # out of IN_REVIEW, so parallel decisions can't each write notifications
        # and audit rows. The others get 409.
        target_status = (
            TaskStatus.DONE if payload.decision == ReviewDecision.APPROVE else TaskStatus.REJECTED
        )
        claimed = (
            db.query(Task)
            .filter(Task.task_id == task.task_id, Task.status == TaskStatus.IN_REVIEW)
            .update({Task.status: target_status}, synchronize_session=False)
        )
        if claimed != 1:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This submission was already reviewed.",
            )
        db.refresh(task)

        assigned_emp = db.query(Employee).filter(Employee.emp_id == task.assigned_to).first()
        milestone_status_result = None

        if payload.decision == ReviewDecision.APPROVE:
            task.status = TaskStatus.DONE
            task.progress_pct = 100
            task.completed_at = func.now()

            # Recalculate milestone progress: If all tasks in task.milestone_id are DONE, update milestone status
            if task.milestone_id:
                milestone_tasks = db.query(Task).filter(Task.milestone_id == task.milestone_id).all()
                if milestone_tasks and all(t.status == TaskStatus.DONE or t.task_id == task.task_id for t in milestone_tasks):
                    milestone = db.query(ProjectMilestone).filter(ProjectMilestone.id == task.milestone_id).first()
                    if milestone:
                        milestone.status = MilestoneStatus.COMPLETED
                        milestone.completed_at = func.now()
                        milestone_status_result = MilestoneStatus.COMPLETED.value
                else:
                    milestone = db.query(ProjectMilestone).filter(ProjectMilestone.id == task.milestone_id).first()
                    if milestone:
                        milestone_status_result = milestone.status.value if hasattr(milestone.status, "value") else str(milestone.status)

            if assigned_emp and assigned_emp.account_id:
                try:
                    NotificationService.create_notification(
                        db=db,
                        user_id=assigned_emp.account_id,
                        type="TASK_APPROVED",
                        title="Task Approved",
                        message=f"Task #{task.task_id} '{task.title}' has been approved.",
                        link=f"/tasks/{task.task_id}",
                    )
                except Exception:
                    pass

            write_audit_log(
                db=db,
                action=AuditAction.APPROVE,
                entity_name="TASK",
                entity_ref_id=str(task.task_id),
                account_id=current_user.account_id,
                old_value={"status": "IN_REVIEW"},
                new_value={"status": "DONE", "progress_pct": 100},
                ip_address=ip_address,
            )

            message = f"Task #{task.task_id} successfully approved and marked as DONE."

        else:  # REJECT
            if not payload.feedback or len(payload.feedback.strip()) < 10:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="Feedback is mandatory (minimum 10 characters) when rejecting a task.",
                )

            task.status = TaskStatus.REJECTED
            task.rejection_feedback = payload.feedback.strip()
            task.rejection_count = (task.rejection_count or 0) + 1

            if task.milestone_id:
                milestone = db.query(ProjectMilestone).filter(ProjectMilestone.id == task.milestone_id).first()
                if milestone:
                    if milestone.status == MilestoneStatus.COMPLETED:
                        milestone.status = MilestoneStatus.PENDING
                        milestone.completed_at = None
                    milestone_status_result = milestone.status.value if hasattr(milestone.status, "value") else str(milestone.status)

            if assigned_emp and assigned_emp.account_id:
                try:
                    NotificationService.create_notification(
                        db=db,
                        user_id=assigned_emp.account_id,
                        type="TASK_REJECTED",
                        title="Task Rejected - Revision Requested",
                        message=f"Task #{task.task_id} '{task.title}' was rejected. Feedback: {payload.feedback.strip()}",
                        link=f"/tasks/{task.task_id}",
                    )
                except Exception:
                    pass

            write_audit_log(
                db=db,
                action=AuditAction.UPDATE,
                entity_name="TASK",
                entity_ref_id=str(task.task_id),
                account_id=current_user.account_id,
                old_value={"status": "IN_REVIEW"},
                new_value={
                    "status": "REJECTED",
                    "rejection_feedback": payload.feedback.strip(),
                    "rejection_count": task.rejection_count,
                },
                ip_address=ip_address,
            )

            message = f"Task #{task.task_id} rejected with revision feedback."

        db.commit()
        db.refresh(task)

        return TaskReviewResponse(
            task_id=task.task_id,
            status=task.status.value if hasattr(task.status, "value") else str(task.status),
            progress_pct=task.progress_pct or 0,
            completed_at=task.completed_at,
            rejection_feedback=task.rejection_feedback,
            rejection_count=task.rejection_count or 0,
            milestone_id=task.milestone_id,
            milestone_status=milestone_status_result,
            message=message,
        )


# Add method to TaskSubmissionService as well for backward compatibility
TaskSubmissionService.review_task = TaskReviewService.review_task

