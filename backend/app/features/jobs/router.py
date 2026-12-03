"""Internal scheduled jobs router (S9, US-15).

Provides secure endpoints for recurring system jobs (e.g. overdue task sweeps)
triggered by GitHub Actions cron workflows rather than an in-container cron daemon.
"""
import hmac
from datetime import date
from typing import Literal, Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.audit import write_audit_log
from app.models.enums import AuditAction
from app.models.system_backup_log import SystemBackupLog

from app.core.config import settings
from app.db.session import get_db
from app.features.tasks.overdue import OverdueService

router = APIRouter(prefix="/api/v1/internal/jobs", tags=["Internal Jobs"])


def _require_job_token(x_job_token: Optional[str]) -> None:
    """404 when JOB_TOKEN is unset (route hidden); 401 unless X-Job-Token matches it."""
    configured_token = settings.job_token
    if not configured_token:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Not Found",
        )
    # Compared with hmac.compare_digest on encoded bytes.
    if not x_job_token or not hmac.compare_digest(
        x_job_token.encode("utf-8"), configured_token.encode("utf-8")
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing X-Job-Token",
        )


@router.post(
    "/overdue-sweep",
    status_code=status.HTTP_200_OK,
    summary="Trigger scheduled overdue task sweep (US-15, S9)",
    description=(
        "Internal endpoint called by external schedulers (GitHub Actions). "
        "Requires secret header X-Job-Token matching JOB_TOKEN. "
        "Returns 404 when JOB_TOKEN is unset so the route remains hidden."
    ),
)
def run_overdue_sweep_job(
    request: Request,
    x_job_token: Optional[str] = Header(None, alias="X-Job-Token"),
    db: Session = Depends(get_db),
):
    """Execute overdue task sweep and notification dispatch without a logged-in user."""
    _require_job_token(x_job_token)

    today = date.today()
    client_ip = request.client.host if request.client else None

    # Calls the same service as /tasks/check-overdue and returns {flagged, notified}.
    sweep_result = OverdueService.run_sweep(
        db=db,
        actor=None,
        today=today,
        ip_address=client_ip,
    )

    return {
        "flagged": sweep_result.get("newly_flagged_overdue", 0),
        "notified": sweep_result.get("notifications_sent", 0),
    }


@router.post(
    "/deadline-reminders",
    status_code=status.HTTP_200_OK,
    summary="Trigger scheduled 24-hour task deadline reminder sweep (US-19)",
    description="Notifies assignees for non-DONE tasks due within 24 hours. Protected by X-Job-Token.",
)
def run_deadline_reminders_job(
    x_job_token: Optional[str] = Header(None, alias="X-Job-Token"),
    db: Session = Depends(get_db),
):
    _require_job_token(x_job_token)
    return OverdueService.emit_upcoming_deadline_reminders(db=db, today=date.today(), commit=True)


class BackupReport(BaseModel):
    status: Literal["COMPLETED", "FAILED"]
    file_name: Optional[str] = Field(None, max_length=500)
    file_size_bytes: Optional[int] = Field(None, ge=0)
    run_url: Optional[str] = Field(None, max_length=500)


@router.post(
    "/backup-report",
    status_code=status.HTTP_201_CREATED,
    summary="Record the result of the nightly GitHub Actions backup",
    description=(
        "Called by the Database Backup workflow after each run, so Admin's backup "
        "status and the audit log show real backups. Requires X-Job-Token."
    ),
)
def report_backup(
    payload: BackupReport,
    request: Request,
    x_job_token: Optional[str] = Header(None, alias="X-Job-Token"),
    db: Session = Depends(get_db),
):
    _require_job_token(x_job_token)
    log = SystemBackupLog(
        backup_type="SCHEDULED",
        file_path=payload.file_name,
        file_size_bytes=payload.file_size_bytes,
        status=payload.status,
    )
    db.add(log)
    db.flush()
    write_audit_log(
        db=db,
        action=AuditAction.CREATE,
        entity_name="SYSTEM_BACKUP",
        entity_ref_id=str(log.backup_id),
        account_id=None,
        new_value={
            "status": payload.status,
            "source": "github-actions",
            "file": payload.file_name,
            "size_bytes": payload.file_size_bytes,
            "run_url": payload.run_url,
        },
        ip_address=request.client.host if request.client else None,
        commit=False,
    )
    db.commit()
    return {"backup_id": log.backup_id, "status": log.status}
