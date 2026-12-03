from datetime import datetime
from typing import Optional, List
from uuid import UUID
from pydantic import BaseModel, EmailStr, ConfigDict, Field, field_validator, model_validator

from app.core.security import PASSWORD_RULES_TEXT, validate_password_strength
from app.models.enums import UserType


class UserAccountResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    account_id: UUID
    email: EmailStr
    user_type: UserType
    is_active: bool
    is_mfa_enabled: bool = False
    must_change_password: bool = False
    full_name: Optional[str] = None
    last_login_at: Optional[datetime] = None
    created_at: datetime


class UserAccountCreate(BaseModel):
    email: EmailStr
    password: str = Field(description=PASSWORD_RULES_TEXT)
    user_type: UserType

    @model_validator(mode="after")
    def strong_password(self) -> "UserAccountCreate":
        validate_password_strength(self.password, str(self.email))
        return self


class UserAccountStatusUpdate(BaseModel):
    is_active: bool


class UserRoleUpdate(BaseModel):
    user_type: UserType


class AdminPasswordReset(BaseModel):
    new_password: str = Field(description=PASSWORD_RULES_TEXT)

    @field_validator("new_password")
    @classmethod
    def strong_password(cls, v: str) -> str:
        return validate_password_strength(v)


class UserAccountFilter(BaseModel):
    search: Optional[str] = None
    user_type: Optional[UserType] = None
    is_active: Optional[bool] = None
    page: int = Field(default=1, ge=1, description="Page number (1-indexed)")
    limit: int = Field(default=20, ge=1, le=100, description="Items per page (max 100)")


class UserAccountPaginationResponse(BaseModel):
    items: List[UserAccountResponse]
    total: int
    page: int
    limit: int
    total_pages: int


class BackupStatusResponse(BaseModel):
    status: str
    database: str
    last_verified_at: datetime
    active_connections: int
    details: str
    last_successful_backup: Optional[datetime] = None
    last_failed_backup: Optional[datetime] = None
    recent_failures_count: int = 0
    mode: Optional[str] = None
    last_backup_type: Optional[str] = None


class BackupHistoryItem(BaseModel):
    """One row of the backup history (G-30): scheduled or manual, and by whom (G-32)."""
    model_config = ConfigDict(from_attributes=True)

    backup_id: int
    backup_type: str
    trigger: str
    status: str
    file_size_bytes: Optional[int] = None
    created_at: datetime
    triggered_by: Optional[str] = None


# ==========================================
# System Parameters Schemas (US-46)
# ==========================================

class SystemParameterResponse(BaseModel):
    """View model for a system-wide configuration parameter."""
    model_config = ConfigDict(from_attributes=True)

    key: str
    value: str
    value_type: str
    description: Optional[str] = None
    updated_at: datetime
    updated_by: Optional[UUID] = None


class SystemParameterUpdate(BaseModel):
    """Payload to update an operational parameter value."""
    value: str = Field(..., min_length=1, max_length=500, description="String representation of parameter value matching its type")


# ==========================================
# Time-Bound Elevated Access Schemas (US-45)
# ==========================================

class ElevatedAccessGrantCreate(BaseModel):
    """Payload to grant temporary elevated role privilege."""
    user_id: UUID = Field(..., description="Target user account UUID to elevate")
    granted_role: str = Field(..., min_length=2, max_length=50, description="Elevated role (e.g. PM, HR, ADMIN)")
    expires_at: datetime = Field(..., description="UTC timestamp when elevated access auto-expires (must be in future)")
    reason: str = Field(..., min_length=5, max_length=1000, description="Mandatory business justification for elevated privilege")


class ElevatedAccessGrantResponse(BaseModel):
    """View model for an elevated access grant record."""
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: UUID
    granted_role: str
    granted_by: UUID
    granted_at: datetime
    expires_at: datetime
    revoked_at: Optional[datetime] = None
    reason: str


# ==========================================
# Database Backup & Anomaly Schemas (US-49, US-50)
# ==========================================

class BackupTriggerResponse(BaseModel):
    backup_id: int
    backup_type: str
    file_path: Optional[str] = None
    file_size_bytes: Optional[int] = None
    status: str
    created_at: datetime
    triggered_by_account_id: Optional[UUID] = None
    details: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


class AnomalyAlert(BaseModel):
    id: Optional[str] = None
    title: Optional[str] = None
    description: Optional[str] = None
    alert_type: str
    severity: str
    ip_address: Optional[str] = None
    source_ip: Optional[str] = None
    account_id: Optional[UUID] = None
    target_account_id: Optional[UUID] = None
    attempted_email: Optional[str] = None
    target_account: Optional[str] = None
    old_role: Optional[str] = None
    new_role: Optional[str] = None
    count: int = 1
    attempts_count: Optional[int] = None
    first_timestamp: datetime
    last_timestamp: datetime
    timestamp: Optional[datetime] = None
    status: str = "ACTIVE"
    details: str


class AnomalyAlertsResponse(BaseModel):
    window_minutes: int = 15
    total_alerts: int
    alerts: List[AnomalyAlert]
    notes: Optional[str] = None
