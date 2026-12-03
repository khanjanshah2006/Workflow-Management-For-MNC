import re
from datetime import date, datetime
from typing import Optional, List, Dict
from uuid import UUID
from pydantic import field_validator, BaseModel, ConfigDict, EmailStr, Field

from app.models.enums import (
    CommonStatus,
    SkillProficiency,
    SkillChangeAction,
    SkillChangeStatus,
)


class DepartmentInfo(BaseModel):
    """Department summary for employee profile."""
    model_config = ConfigDict(from_attributes=True)

    dept_id: int
    name: str
    description: Optional[str] = None


class ManagerInfo(BaseModel):
    """Manager/lead summary for employee profile."""
    model_config = ConfigDict(from_attributes=True)

    emp_id: int
    emp_code: str
    full_name: str
    email: EmailStr
    designation: str


class TeamInfo(BaseModel):
    """A team the employee belongs to, with its lead."""
    team_id: int
    name: str
    lead_name: Optional[str] = None


class ProfileResponse(BaseModel):
    """Detailed employee profile response."""
    model_config = ConfigDict(from_attributes=True)

    emp_id: int
    account_id: Optional[UUID] = None
    emp_code: str
    full_name: str
    email: EmailStr
    phone: Optional[str] = None
    designation: str
    date_of_joining: date
    status: CommonStatus
    department: Optional[DepartmentInfo] = None
    manager: Optional[ManagerInfo] = None
    emergency_contact: Optional[str] = None
    bio: Optional[str] = None
    role: Optional[str] = None
    teams: list[TeamInfo] = Field(default_factory=list)
    workload_visibility: Dict[str, bool] = Field(
        default_factory=lambda: {
            "team_lead": True,
            "pm": True,
            "hr": True,
            "mnc_executive": True,
        }
    )


class ProfileUpdateRequest(BaseModel):
    """Editable profile fields for employee self-service (US-03)."""
    phone: Optional[str] = Field(None, max_length=50, description="Contact phone number")

    @field_validator("phone")
    @classmethod
    def _phone_has_digits(cls, value: Optional[str]) -> Optional[str]:
        """Optional, but when given it must look like a phone number (7-15 digits)."""
        if value is None or not value.strip():
            return None
        cleaned = value.strip()
        digits = sum(ch.isdigit() for ch in cleaned)
        if not re.fullmatch(r"\+?[0-9\s\-().]+", cleaned) or not 7 <= digits <= 15:
            raise ValueError("Enter a phone number with 7 to 15 digits, e.g. +91 98765 43210")
        return cleaned
    address: Optional[str] = Field(None, max_length=255, description="Residential contact address")
    emergency_contact: Optional[str] = Field(None, max_length=100, description="Emergency contact person and number")
    bio: Optional[str] = Field(None, max_length=500, description="Short personal biography")
    workload_visibility: Optional[Dict[str, bool]] = Field(
        None,
        description="Per-role workload visibility settings (US-35)",
    )


class WorkloadVisibilityUpdate(BaseModel):
    """Per-role workload visibility toggles controlled by the employee (US-35)."""
    team_lead: bool = True
    pm: bool = True
    hr: bool = True
    mnc_executive: bool = True


class SkillResponse(BaseModel):
    """Skill response item with proficiency and years of experience."""
    model_config = ConfigDict(from_attributes=True)

    skill_id: int
    name: str
    category: str
    proficiency: SkillProficiency
    years_of_experience: int


# ── Skill Change Requests (US-34) ─────────────────────────────────────────────

class SkillChangeRequestCreate(BaseModel):
    """Payload for proposing a skill addition, update, or removal (US-34)."""
    action: SkillChangeAction = Field(..., description="Action: ADD, UPDATE, or REMOVE")
    skill_id: Optional[int] = Field(None, description="Existing skill ID (required for UPDATE/REMOVE)")
    proposed_skill_name: Optional[str] = Field(None, max_length=100, description="New skill name (for ADD when skill_id is not yet registered)")
    proficiency: Optional[SkillProficiency] = Field(None, description="Proficiency level (required for ADD and UPDATE)")
    years_of_experience: Optional[int] = Field(default=0, ge=0, description="Years of experience with the skill")
    justification: str = Field(..., min_length=1, max_length=1000, description="Reason for proposing the change (mandatory)")


class SkillChangeDecisionIn(BaseModel):
    """Decision payload for approving or rejecting a skill request (US-34)."""
    review_remarks: Optional[str] = Field(None, max_length=1000, description="Review remarks")
    remarks: Optional[str] = Field(None, max_length=1000, description="Alias for review_remarks")

    def get_remarks(self) -> Optional[str]:
        if self.review_remarks is not None:
            return self.review_remarks
        return self.remarks


class SkillChangeRequestOut(BaseModel):
    """Response representation of a skill change request (US-34)."""
    model_config = ConfigDict(from_attributes=True)

    request_id: int
    emp_id: int
    employee_name: Optional[str] = None
    action: SkillChangeAction
    skill_id: Optional[int] = None
    skill_name: Optional[str] = None
    proposed_skill_name: Optional[str] = None
    proficiency: Optional[SkillProficiency] = None
    years_of_experience: Optional[int] = 0
    justification: str
    status: SkillChangeStatus
    review_remarks: Optional[str] = None
    remarks: Optional[str] = None
    reviewer_account_id: Optional[UUID] = None
    reviewed_by_account_id: Optional[UUID] = None
    reviewed_at: Optional[datetime] = None
    created_at: datetime


class PaginatedSkillChangeRequestsOut(BaseModel):
    """Paginated list of skill change requests (US-34)."""
    model_config = ConfigDict(from_attributes=True)

    items: List[SkillChangeRequestOut]
    total: int
    page: int
    limit: int
