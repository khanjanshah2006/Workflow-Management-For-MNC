import csv
import io
import math
from typing import Generator
from sqlalchemy.orm import Session

from app.features.audit.repository import AuditRepository
from app.models.employee import Employee
from app.models.user_account import UserAccount
from app.features.audit.schemas import (
    AuditLogFilter,
    AuditLogPaginationResponse,
    AuditLogResponse,
)



def _actor_details(db: Session, account_ids: set) -> dict:
    """Map account_id -> (email, employee full name) for the audit table's Actor column."""
    if not account_ids:
        return {}
    emails = dict(db.query(UserAccount.account_id, UserAccount.email).filter(UserAccount.account_id.in_(account_ids)).all())
    names = dict(db.query(Employee.account_id, Employee.full_name).filter(Employee.account_id.in_(account_ids)).all())
    return {aid: (emails.get(aid), names.get(aid)) for aid in account_ids}

class AuditService:
    """Service layer for business logic surrounding audit log inspection and export."""

    @staticmethod
    def get_audit_logs(db: Session, filters: AuditLogFilter) -> AuditLogPaginationResponse:
        items, total = AuditRepository.get_audit_logs(db=db, filters=filters)

        total_pages = math.ceil(total / filters.limit) if total > 0 else 0

        actors = _actor_details(db, {item.account_id for item in items if item.account_id})
        rows = []
        for item in items:
            row = AuditLogResponse.model_validate(item)
            email, name = actors.get(item.account_id, (None, None))
            row.actor_email, row.actor_name = email, name
            rows.append(row)
        return AuditLogPaginationResponse(
            items=rows,
            total=total,
            page=filters.page,
            limit=filters.limit,
            total_pages=total_pages,
        )

    @staticmethod
    def export_audit_logs_csv(db: Session, filters: AuditLogFilter) -> Generator[str, None, None]:
        """
        Stream filtered audit log records as a CSV formatted file.
        Uses chunked querying to maintain constant memory consumption.
        """
        output = io.StringIO()
        writer = csv.writer(output, quoting=csv.QUOTE_MINIMAL)

        # Write header
        headers = [
            "log_id",
            "created_at",
            "account_id",
            "actor_email",
            "actor_name",
            "action",
            "entity_name",
            "entity_ref_id",
            "ip_address",
            "old_value",
            "new_value",
        ]
        writer.writerow(headers)
        yield output.getvalue()
        output.seek(0)
        output.truncate(0)

        # Stream records
        for chunk in AuditRepository.stream_audit_logs(db, filters, chunk_size=500):
            actors = _actor_details(db, {log.account_id for log in chunk if log.account_id})
            for log in chunk:
                actor_email, actor_name = actors.get(log.account_id, (None, None))
                action_str = log.action.value if hasattr(log.action, "value") else str(log.action)
                created_at_str = log.created_at.isoformat() if log.created_at else ""
                writer.writerow([
                    log.log_id,
                    created_at_str,
                    str(log.account_id) if log.account_id else "",
                    actor_email or "",
                    actor_name or "",
                    action_str,
                    log.entity_name,
                    log.entity_ref_id,
                    log.ip_address or "",
                    log.old_value or "",
                    log.new_value or "",
                ])
            yield output.getvalue()
            output.seek(0)
            output.truncate(0)
