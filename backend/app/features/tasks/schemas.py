from datetime import date, datetime
from enum import Enum
from typing import List, Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from app.core.urls import validate_public_url
from app.models.enums import PriorityLevel, TaskStatus

from app.models.enums import PriorityLevel, TaskStatus


# ============================================================================
# Task Assignment & Reassignment Schemas (US-09, US-14)
# ============================================================================

class TaskAssignRequest(BaseModel):
    """Payload to assign an unassigned task or set assignee (US-09)."""
    assignee_id: int = Field(..., gt=0, description="Target employee ID to assign the task to")


class TaskReassignRequest(BaseModel):
    """Payload to reassign an active task to another team member (US-14)."""
    new_assignee_id: int = Field(..., gt=0, description="Target employee ID of the new assignee")
    reason: str = Field(
        ...,
        min_length=10,
        max_length=1000,
        description="Business justification for reassigning the task (minimum 10 characters)",
    )


class TaskResponse(BaseModel):
    """View model for a task entity."""
    model_config = ConfigDict(from_attributes=True)

    task_id: int
    project_id: int
    milestone_id: Optional[int] = None
    team_id: Optional[int] = None
    assigned_to: Optional[int] = None
    created_by: Optional[int] = None
    title: str
    description: Optional[str] = None
    priority: PriorityLevel
    status: TaskStatus
    start_date: Optional[date] = None
    due_date: Optional[date] = None
    completed_at: Optional[datetime] = None
    created_at: datetime


# ============================================================================
# Task Submission Schemas (US-11)
# ============================================================================

# ============================================================================
# US-11: Task Submission Schemas
# ============================================================================

class TaskSubmissionCreate(BaseModel):
    remarks: str = Field(..., min_length=1, description="Remarks and summary of work done for submission")
    file_url: Optional[str] = Field(None, max_length=500, description="Optional pre-existing deliverable URL")
    file_name: Optional[str] = Field(None, max_length=255, description="Deliverable original filename")
    file_size_bytes: Optional[int] = Field(None, ge=0, description="Deliverable file size in bytes")

    model_config = ConfigDict(from_attributes=True)


class TaskSubmissionResponse(BaseModel):
    submission_id: int = Field(..., description="Unique submission identifier")
    task_id: int = Field(..., description="Associated task identifier")
    submitted_by: Optional[int] = Field(None, description="Employee ID of the submitter")
    remarks: str = Field(..., description="Employee submission remarks")
    file_url: Optional[str] = Field(None, description="Accessible URL or path to uploaded deliverable file")
    file_name: Optional[str] = Field(None, description="Original filename of attached deliverable")
    file_size_bytes: Optional[int] = Field(None, description="Size of uploaded deliverable in bytes")
    file_id: Optional[int] = Field(None, description="Stored file identifier")
    submitted_at: datetime = Field(..., description="Timestamp when the deliverable was submitted")

    model_config = ConfigDict(from_attributes=True)


class TaskSubmissionsListResponse(BaseModel):
    task_id: int
    task_title: str
    task_status: str
    submissions: List[TaskSubmissionResponse] = []
    total_submissions: int = 0

    model_config = ConfigDict(from_attributes=True)


# ============================================================================
# US-13: Task Review Queue & Resubmit Schemas
# ============================================================================

class TaskResubmitSchema(BaseModel):
    revised_remarks: str = Field(..., description="Remarks describing fixes and updates made following rejection")
    new_file_url: Optional[str] = Field(None, description="URL pointing to the revised deliverable or evidence archive")

    @model_validator(mode="before")
    @classmethod
    def allow_aliases(cls, data: object) -> object:
        if isinstance(data, dict):
            if "revised_remarks" not in data and "remarks" in data:
                data["revised_remarks"] = data["remarks"]
            if "new_file_url" not in data and "file_url" in data:
                data["new_file_url"] = data["file_url"]
        return data

    @field_validator("new_file_url")
    @classmethod
    def safe_file_url(cls, v: Optional[str]) -> Optional[str]:
        if v is None or not v.strip():
            return None
        return validate_public_url(v)

    model_config = ConfigDict(from_attributes=True)


class TaskReviewQueueItem(BaseModel):
    task_id: int
    title: str
    description: Optional[str] = None
    priority: str
    status: str
    team_id: Optional[int] = None
    project_id: Optional[int] = None
    milestone_id: Optional[int] = None
    assigned_to: Optional[int] = None
    assignee_name: Optional[str] = None
    submission_remarks: Optional[str] = None
    deliverable_file_url: Optional[str] = None
    deliverable_file_name: Optional[str] = None
    project_name: Optional[str] = None
    rejection_count: int = 0
    rejection_feedback: Optional[str] = None
    submission_timestamp: Optional[datetime] = None
    created_at: Optional[datetime] = None
    due_date: Optional[date] = None

    model_config = ConfigDict(from_attributes=True)


class TaskResubmitResponse(BaseModel):
    task_id: int
    title: str
    status: str
    team_id: Optional[int] = None
    assigned_to: Optional[int] = None
    submission_id: Optional[int] = None
    revised_remarks: Optional[str] = None
    new_file_url: Optional[str] = None
    message: str = "Task resubmitted successfully"

    model_config = ConfigDict(from_attributes=True)


# ============================================================================
# US-33: Task Comments Schemas
# ============================================================================

class TaskCommentCreate(BaseModel):
    content: str = Field(..., min_length=1, max_length=2000)

    model_config = ConfigDict(extra="forbid")

    @field_validator("content")
    @classmethod
    def content_must_not_be_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Comment content must not be blank.")
        return value


class TaskCommentResponse(BaseModel):
    comment_id: int
    task_id: int
    author_emp_id: Optional[int] = None
    author_name: str
    author_role: str
    content: str
    created_at: datetime
    edited_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


# ============================================================================
# US-10: Task Progress & Blocker Tracking Schemas
# ============================================================================

class TaskProgressStatus(str, Enum):
    IN_PROGRESS = "IN_PROGRESS"
    BLOCKED = "BLOCKED"


class TaskProgressUpdateSchema(BaseModel):
    status: TaskProgressStatus = Field(
        ...,
        description="Target task progress status (IN_PROGRESS or BLOCKED)",
    )
    progress_pct: int = Field(
        ...,
        ge=0,
        le=100,
        description="Task completion percentage between 0 and 99 (100% requires submitting via review flow)",
    )
    blocker_reason: Optional[str] = Field(
        None,
        description="Explanation of the blocker when status is BLOCKED (minimum 5 characters)",
    )

    @model_validator(mode="after")
    def validate_blocker_reason(self) -> "TaskProgressUpdateSchema":
        if self.status == TaskProgressStatus.BLOCKED:
            if not self.blocker_reason or len(self.blocker_reason.strip()) < 5:
                raise ValueError("blocker_reason is required and must be at least 5 characters when status is BLOCKED")
        return self

    model_config = ConfigDict(from_attributes=True)


class TaskProgressResponse(BaseModel):
    task_id: int = Field(..., description="Unique task identifier")
    project_id: int = Field(..., description="Associated project identifier")
    team_id: Optional[int] = Field(None, description="Associated team identifier")
    assigned_to: Optional[int] = Field(None, description="Assigned employee identifier")
    title: str = Field(..., description="Task title")
    status: str = Field(..., description="Current status of the task")
    progress_pct: int = Field(0, description="Current progress percentage (0-100)")
    blocker_reason: Optional[str] = Field(None, description="Current blocker explanation if blocked")
    completed_at: Optional[datetime] = Field(None, description="Timestamp when the task was completed")

    model_config = ConfigDict(from_attributes=True)


# ============================================================================
# S3: Task Lifecycle Schemas (US-09, US-32)
# ============================================================================

class TaskCreate(BaseModel):
    project_id: int = Field(..., ge=1)
    team_id: int = Field(..., ge=1)
    milestone_id: Optional[int] = Field(None, ge=1)
    assigned_to: Optional[int] = Field(None, ge=1)
    title: str = Field(..., min_length=1, max_length=200)
    description: Optional[str] = None
    priority: PriorityLevel = PriorityLevel.MEDIUM
    start_date: Optional[date] = None
    due_date: Optional[date] = None

    @field_validator("title")
    @classmethod
    def title_must_not_be_blank(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Task title must not be blank.")
        return cleaned


class ProjectSummary(BaseModel):
    project_id: int
    name: str

    model_config = ConfigDict(from_attributes=True)


class MilestoneSummary(BaseModel):
    id: int
    title: str

    model_config = ConfigDict(from_attributes=True)


class EmployeeSummary(BaseModel):
    emp_id: int
    full_name: str
    email: str
    designation: str

    model_config = ConfigDict(from_attributes=True)


class TaskDetailResponse(BaseModel):
    task_id: int
    project_id: int
    team_id: int
    milestone_id: Optional[int] = None
    assigned_to: Optional[int] = None
    created_by: Optional[int] = None
    title: str
    description: Optional[str] = None
    priority: PriorityLevel
    status: TaskStatus
    progress_pct: int
    start_date: Optional[date] = None
    due_date: Optional[date] = None
    completed_at: Optional[datetime] = None
    rejection_count: int
    rejection_feedback: Optional[str] = None
    blocker_reason: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    project: Optional[ProjectSummary] = None
    milestone: Optional[MilestoneSummary] = None
    assignee: Optional[EmployeeSummary] = None
    creator: Optional[EmployeeSummary] = None

    model_config = ConfigDict(from_attributes=True)


class TaskSummaryResponse(BaseModel):
    task_id: int
    project_id: int
    team_id: int
    milestone_id: Optional[int] = None
    assigned_to: Optional[int] = None
    created_by: Optional[int] = None
    title: str
    priority: PriorityLevel
    status: TaskStatus
    progress_pct: int
    start_date: Optional[date] = None
    due_date: Optional[date] = None
    created_at: datetime
    updated_at: datetime
    blocker_reason: Optional[str] = None
    rejection_count: int = 0
    project_name: Optional[str] = None
    assignee_name: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


class PaginatedTasksResponse(BaseModel):
    items: List[TaskSummaryResponse] = []
    total: int
    page: int
    limit: int

    model_config = ConfigDict(from_attributes=True)


# ============================================================================
# US-12: Task Review Engine Schemas
# ============================================================================

class ReviewDecision(str, Enum):
    APPROVE = "APPROVE"
    REJECT = "REJECT"


class TaskReviewDecisionSchema(BaseModel):
    decision: ReviewDecision = Field(..., description="Evaluation decision: APPROVE or REJECT")
    feedback: Optional[str] = Field(None, description="Mandatory review feedback when rejecting (minimum 10 characters)")

    @model_validator(mode="after")
    def validate_rejection_feedback(self) -> "TaskReviewDecisionSchema":
        if self.decision == ReviewDecision.REJECT:
            if not self.feedback or len(self.feedback.strip()) < 10:
                raise ValueError("Feedback is mandatory (minimum 10 characters) when rejecting a task.")
        return self

    model_config = ConfigDict(from_attributes=True)


class TaskReviewResponse(BaseModel):
    task_id: int = Field(..., description="Task identifier")
    status: str = Field(..., description="Current status of the task after evaluation")
    progress_pct: int = Field(..., description="Task progress percentage (100 if approved)")
    completed_at: Optional[datetime] = Field(None, description="Completion timestamp if approved")
    rejection_feedback: Optional[str] = Field(None, description="Feedback explaining rejection reasons")
    rejection_count: int = Field(..., description="Number of times task has been rejected")
    milestone_id: Optional[int] = Field(None, description="Associated milestone identifier")
    milestone_status: Optional[str] = Field(None, description="Status of the associated milestone after recalculation")
    message: str = Field(..., description="Summary confirmation message")

    model_config = ConfigDict(from_attributes=True)



# ============================================================================
# S5: Overdue Escalation Schemas (US-15, US-19)
# ============================================================================

class OverdueTaskItem(BaseModel):
    """A single overdue task row with denormalised context for triage."""
    task_id: int
    title: str
    project_id: int
    project_name: str
    team_id: int
    team_lead_name: Optional[str] = None
    assignee_id: Optional[int] = None
    assignee_name: Optional[str] = None
    milestone_title: Optional[str] = None
    due_date: date
    days_overdue: int = Field(..., gt=0, description="today - due_date, in days")
    priority: PriorityLevel
    status: TaskStatus
    progress_pct: int


class OverdueTasksResponse(BaseModel):
    """Paginated overdue task list (GET /api/v1/tasks/overdue)."""
    total_overdue: int
    page: int
    limit: int
    items: List[OverdueTaskItem] = []


class OverdueSweepResponse(BaseModel):
    """Result of a manual overdue sweep (POST /api/v1/tasks/check-overdue)."""
    evaluated_tasks: int = Field(..., description="Overdue tasks found in this run")
    newly_flagged_overdue: int = Field(..., description="Tasks notified for the first time in this episode")
    already_flagged: int = Field(..., description="Tasks skipped because they were already notified")
