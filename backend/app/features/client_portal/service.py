"""
Service layer for Client Portal (US-20, US-21, US-22, US-41, US-42).

Business logic lives here; the router stays thin.
"""

import mimetypes
from html import escape
from io import BytesIO
from pathlib import Path
from typing import List, Optional

from fastapi import HTTPException, status
import csv
from datetime import datetime, timezone
from io import StringIO

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy.orm import Session

from app.core.audit import write_audit_log
from app.core.timefmt import company_time
from app.core.notification_types import DELIVERABLE_SHARED
from app.features.client_portal.repository import ClientPortalRepository
from app.features.client_portal.schemas import (
    ClientMilestoneResponse,
    ClientProjectSummaryResponse,
    ClientVisibilityResponse,
    DeliverableCreateIn,
    DeliverableFeedbackIn,
    DeliverableFeedbackOut,
    DeliverableOut,
    MilestoneSummaryCount,
)
from app.features.notifications.service import NotificationService
from app.models.client import Client
from app.models.deliverable import Deliverable, DeliverableFeedback
from app.models.enums import AuditAction, DeliverableStatus, FeedbackDecision, UserType
from app.models.user_account import UserAccount


# ------------------------------------------------------------------
# Custom exceptions
# ------------------------------------------------------------------

class ClientProfileNotFoundError(Exception):
    """Raised when the authenticated user has no linked Client record."""


class ProjectNotFoundForClientError(Exception):
    """Raised when the requested project does not belong to this client."""


# ------------------------------------------------------------------
# Service
# ------------------------------------------------------------------


def _csv_safe(value):
    """Stop spreadsheet formula injection from user-entered text."""
    text = "" if value is None else str(value)
    return "'" + text if text[:1] in ("=", "+", "-", "@") else text


class ClientPortalService:
    """Orchestrates client-portal queries with strict data isolation."""

    @staticmethod
    def _resolve_client(db: Session, current_user: UserAccount):
        """
        Map the authenticated UserAccount to a Client profile.

        Raises HTTPException 403 if no matching client record exists.
        """
        client = ClientPortalRepository.get_client_by_account_id(
            db, current_user.account_id
        )
        if client is None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="User is not registered as an active client.",
            )
        return client

    @staticmethod
    def get_client_projects(
        db: Session, current_user: UserAccount
    ) -> List[ClientProjectSummaryResponse]:
        """
        List every project contracted by the authenticated client, enriched
        with milestone completion metrics.
        """
        client = ClientPortalService._resolve_client(db, current_user)

        projects = ClientPortalRepository.get_projects_by_client_id(
            db, client.client_id
        )

        results: List[ClientProjectSummaryResponse] = []
        for proj in projects:
            total, completed = ClientPortalRepository.get_milestone_counts_for_project(
                db, proj.project_id
            )
            pending = total - completed
            completion_pct = round((completed / total) * 100, 1) if total > 0 else 0.0

            # Map model → response; intentionally omit pm_id, internal fields
            results.append(
                ClientProjectSummaryResponse(
                    project_id=proj.project_id,
                    project_code=proj.project_code,
                    name=proj.name,
                    description=proj.description,
                    status=proj.status.value if hasattr(proj.status, "value") else str(proj.status),
                    start_date=proj.start_date,
                    target_end_date=proj.end_date,
                    completion_pct=completion_pct,
                    milestones_summary=MilestoneSummaryCount(
                        total=total, completed=completed, pending=pending
                    ),
                )
            )

        return results

    @staticmethod
    def get_project_milestones(
        db: Session, project_id: int, current_user: UserAccount
    ) -> List[ClientMilestoneResponse]:
        """
        Return milestones for a project that belongs to the authenticated client.

        Returns 404 if the project does not exist **or** belongs to another
        client (prevents ID enumeration).
        """
        client = ClientPortalService._resolve_client(db, current_user)

        project = ClientPortalRepository.get_project_by_id_and_client_id(
            db, project_id, client.client_id
        )
        if project is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Project not found.",
            )

        milestones = ClientPortalRepository.get_milestones_by_project_id(
            db, project_id
        )

        return [
            ClientMilestoneResponse(
                id=m.id,
                project_id=m.project_id,
                title=m.title,
                description=m.description,
                target_date=m.target_date,
                status=m.status.value if hasattr(m.status, "value") else str(m.status),
                completed_at=m.completed_at,
            )
            for m in milestones
        ]

    # ------------------------------------------------------------------
    # Visibility and PDF Export methods (US-41, US-42)
    # ------------------------------------------------------------------

    @staticmethod
    def _mask_role(role_or_designation: Optional[str]) -> str:
        """Map an internal designation/role to a generic client-safe role label."""
        text = (role_or_designation or "").lower()
        if "qa" in text or "test" in text or "quality" in text:
            return "QA"
        if "lead" in text:
            return "Tech Lead"
        if "manager" in text or "pm" in text:
            return "Project Manager"
        if "design" in text or "ui" in text or "ux" in text:
            return "Designer"
        return "Developer"

    @staticmethod
    def toggle_client_visibility(
        db: Session,
        project_id: int,
        is_visible: bool,
        actor: UserAccount,
        ip_address: Optional[str] = None,
    ) -> ClientVisibilityResponse:
        """Toggle whether team member identities are visible to clients (US-42)."""
        project = ClientPortalRepository.get_project_by_id(db, project_id)
        if project is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Project with ID {project_id} not found.",
            )

        # G-29: a PM may only change visibility on their own projects.
        ClientPortalService._verify_pm_project_access(db, project, actor)

        old_val = {"is_team_visible_to_client": project.is_team_visible_to_client}
        updated = ClientPortalRepository.update_team_visibility(db, project, is_visible)

        write_audit_log(
            db=db,
            action=AuditAction.UPDATE,
            entity_name="PROJECT",
            entity_ref_id=str(project.project_id),
            account_id=actor.account_id,
            old_value=old_val,
            new_value={"is_team_visible_to_client": is_visible},
            ip_address=ip_address,
        )
        db.commit()
        return ClientVisibilityResponse.model_validate(updated)

    @staticmethod
    def _report_data(db: Session, project_id: int, current_user: UserAccount) -> dict:
        """Everything a report shows, shared by the PDF and CSV exports."""
        if current_user.user_type == UserType.CLIENT:
            client = ClientPortalService._resolve_client(db, current_user)
            project = ClientPortalRepository.get_project_by_id_and_client_id(
                db, project_id, client.client_id
            )
        else:
            project = ClientPortalRepository.get_project_by_id(db, project_id)

        if project is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Project not found.",
            )
        if current_user.user_type != UserType.CLIENT:
            # Only the project's own PM (or an admin) can export it (E-18).
            ClientPortalService._verify_pm_project_access(db, project, current_user)

        total_ms, completed_ms = ClientPortalRepository.get_milestone_counts_for_project(
            db, project.project_id
        )
        overall_progress = round((completed_ms / total_ms) * 100, 1) if total_ms > 0 else 0.0

        milestones = ClientPortalRepository.get_milestones_by_project_id(
            db, project.project_id
        )
        deliverables = ClientPortalRepository.get_deliverables_by_project_id(
            db, project.project_id
        )
        team_members = ClientPortalRepository.get_project_team_members(
            db, project.project_id
        )
        feedback_by_deliverable = {}
        for d in deliverables:
            feedback_by_deliverable[d.deliverable_id] = (
                db.query(DeliverableFeedback)
                .filter(DeliverableFeedback.deliverable_id == d.deliverable_id)
                .order_by(DeliverableFeedback.given_at.desc())
                .all()
            )
        # US-42: hidden teams stay in the report as anonymised roles (see _mask_role).
        show_team = True

        return {
            "project": project,
            "overall_progress": overall_progress,
            "total_ms": total_ms,
            "completed_ms": completed_ms,
            "milestones": milestones,
            "deliverables": deliverables,
            "feedback": feedback_by_deliverable,
            "team_members": team_members,
            "show_team": show_team,
            "generated_on": datetime.now(timezone.utc),
        }

    @staticmethod
    def report_filename(project, ext: str) -> str:
        """e.g. PRJ-01_Progress_Report_2026-12-03.pdf (R2-50)."""
        code = "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in (project.project_code or "Project"))
        return f"{code}_Progress_Report_{datetime.now(timezone.utc):%Y-%m-%d}.{ext}"

    @staticmethod
    def generate_project_report_pdf(
        db: Session,
        project_id: int,
        current_user: UserAccount,
        ip_address: Optional[str] = None,
    ) -> bytes:
        """
        Generate a downloadable PDF progress report for a project (US-41).

        Includes Project Title, Overall Progress %, Milestone Roadmap Table,
        Deliverable Signoff Status, and Project Team (masked when
        ``is_team_visible_to_client`` is False).
        """
        data = ClientPortalService._report_data(db, project_id, current_user)
        project = data["project"]
        overall_progress = data["overall_progress"]
        total_ms, completed_ms = data["total_ms"], data["completed_ms"]
        milestones = data["milestones"]
        deliverables = data["deliverables"]
        team_members = data["team_members"]

        buffer = BytesIO()
        doc = SimpleDocTemplate(buffer, pagesize=letter, title=f"Project Report - {project.name}")
        styles = getSampleStyleSheet()
        elements = []

        # 1. Project Title & Overall Progress %
        elements.append(Paragraph(f"Project Progress Report: {project.name}", styles["Title"]))
        elements.append(
            Paragraph(f"Generated on {company_time(data['generated_on'])}", styles["Normal"])
        )
        elements.append(Spacer(1, 8))
        proj_status = project.status.value if hasattr(project.status, "value") else str(project.status)
        elements.append(
            Paragraph(
                f"<b>Project Code:</b> {project.project_code} &nbsp;|&nbsp; "
                f"<b>Status:</b> {proj_status} &nbsp;|&nbsp; "
                f"<b>Overall Progress:</b> {overall_progress}% ({completed_ms}/{total_ms} milestones)",
                styles["Normal"],
            )
        )
        elements.append(Spacer(1, 16))

        # 2. Milestone Roadmap Table
        elements.append(Paragraph("Milestone Roadmap", styles["Heading2"]))
        ms_rows = [["Milestone", "Target Date", "Status"]]
        if milestones:
            for m in milestones:
                m_status = m.status.value if hasattr(m.status, "value") else str(m.status)
                ms_rows.append([m.title, str(m.target_date), m_status.upper()])
        else:
            ms_rows.append(["No milestones defined", "-", "-"])

        ms_table = Table(ms_rows, colWidths=[260, 120, 120])
        ms_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1F2937")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                    ("PADDING", (0, 0), (-1, -1), 6),
                ]
            )
        )
        elements.append(ms_table)
        elements.append(Spacer(1, 16))

        # 3. Deliverable Signoff Status
        elements.append(Paragraph("Deliverable Signoff Status", styles["Heading2"]))
        deliv_rows = [["Deliverable", "Version", "Signoff", "Rating", "Client feedback"]]
        if deliverables:
            for d in deliverables:
                d_status = d.status.value if hasattr(d.status, "value") else str(d.status)
                latest = (data["feedback"].get(d.deliverable_id) or [None])[0]
                rating = f"{latest.rating}/5" if latest else "-"
                comment = Paragraph(escape(latest.comments or "-"), styles["Normal"]) if latest else "-"
                deliv_rows.append([d.title, f"v{d.version}", d_status, rating, comment])
        else:
            deliv_rows.append(["No deliverables submitted yet", "-", "-", "-", "-"])

        deliv_table = Table(deliv_rows, colWidths=[130, 40, 90, 40, 200])
        deliv_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1F2937")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                    ("PADDING", (0, 0), (-1, -1), 6),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ]
            )
        )
        elements.append(deliv_table)
        elements.append(Spacer(1, 16))

        if data["show_team"]:
            # 4. Project Team (anonymized when is_team_visible_to_client == False)
            elements.append(Paragraph("Project Team", styles["Heading2"]))
            if project.is_team_visible_to_client:
                team_rows = [["Member Name", "Role / Designation"]]
                if team_members:
                    for full_name, role_label in team_members:
                        team_rows.append([full_name, role_label])
                else:
                    team_rows.append(["No active team members", "-"])
            else:
                team_rows = [["Role", "Visibility"]]
                if team_members:
                    for _, role_label in team_members:
                        team_rows.append(
                            [ClientPortalService._mask_role(role_label), "Anonymized"]
                        )
                else:
                    team_rows.append(["No active team members", "Anonymized"])

            team_table = Table(team_rows, colWidths=[260, 240])
            team_table.setStyle(
                TableStyle(
                    [
                        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1F2937")),
                        ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                        ("PADDING", (0, 0), (-1, -1), 6),
                    ]
                )
            )
            elements.append(team_table)

        doc.build(elements)
        pdf_bytes = buffer.getvalue()
        write_audit_log(
            db=db,
            action=AuditAction.EXPORT,
            entity_name="CLIENT_PROJECT_REPORT",
            entity_ref_id=str(project_id),
            account_id=current_user.account_id,
            old_value=None,
            new_value={
                "project_id": project_id,
                "format": "pdf",
                "byte_size": len(pdf_bytes),
            },
            ip_address=ip_address,
        )
        return pdf_bytes

    @staticmethod
    def generate_project_report_csv(
        db: Session,
        project_id: int,
        current_user: UserAccount,
        ip_address: Optional[str] = None,
    ) -> bytes:
        """Spreadsheet version of the progress report (R2-49, US-41)."""
        data = ClientPortalService._report_data(db, project_id, current_user)
        project = data["project"]
        out = StringIO()
        writer = csv.writer(out)
        proj_status = project.status.value if hasattr(project.status, "value") else str(project.status)
        writer.writerow(["Project", project.name])
        writer.writerow(["Code", project.project_code])
        writer.writerow(["Status", proj_status])
        writer.writerow(["Overall progress", f"{data['overall_progress']}% ({data['completed_ms']}/{data['total_ms']} milestones)"])
        writer.writerow(["Generated", company_time(data["generated_on"])])
        writer.writerow([])
        writer.writerow(["Milestones"])
        writer.writerow(["Milestone", "Target date", "Status"])
        for m in data["milestones"]:
            m_status = m.status.value if hasattr(m.status, "value") else str(m.status)
            writer.writerow([_csv_safe(m.title), str(m.target_date), m_status.upper()])
        writer.writerow([])
        writer.writerow(["Deliverables"])
        writer.writerow(["Deliverable", "Version", "Signoff", "Rating", "Client feedback"])
        for d in data["deliverables"]:
            d_status = d.status.value if hasattr(d.status, "value") else str(d.status)
            latest = (data["feedback"].get(d.deliverable_id) or [None])[0]
            writer.writerow([
                _csv_safe(d.title), f"v{d.version}", d_status,
                f"{latest.rating}/5" if latest else "", _csv_safe(latest.comments or "") if latest else "",
            ])
        if data["show_team"]:
            writer.writerow([])
            writer.writerow(["Project team"])
            if project.is_team_visible_to_client:
                writer.writerow(["Member", "Role"])
                for full_name, role_label in data["team_members"]:
                    writer.writerow([_csv_safe(full_name), role_label])
            else:
                writer.writerow(["Role", "Visibility"])
                for _, role_label in data["team_members"]:
                    writer.writerow([ClientPortalService._mask_role(role_label), "Anonymized"])
        payload = ("\ufeff" + out.getvalue()).encode("utf-8")
        write_audit_log(
            db=db,
            action=AuditAction.EXPORT,
            entity_name="CLIENT_PROJECT_REPORT",
            entity_ref_id=str(project_id),
            account_id=current_user.account_id,
            old_value=None,
            new_value={"project_id": project_id, "format": "csv", "byte_size": len(payload)},
            ip_address=ip_address,
        )
        return payload

    # ------------------------------------------------------------------
    # Deliverable & Signoff methods (US-22)
    # ------------------------------------------------------------------

    @staticmethod
    def _role_name(user: UserAccount) -> str:
        raw = user.user_type.value if hasattr(user.user_type, "value") else str(user.user_type)
        return raw.strip().upper()

    @staticmethod
    def _verify_pm_project_access(db: Session, project, current_user: UserAccount) -> None:
        """Allow ADMIN or the project's assigned Project Manager."""
        if ClientPortalService._role_name(current_user) in ("ADMIN", "SYSTEM_ADMIN"):
            return
        pm = ClientPortalRepository.get_pm_by_account_id(db, current_user.account_id)
        if not pm or pm.pm_id != project.pm_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only the assigned Project Manager or Admin can manage project deliverables.",
            )

    @staticmethod
    def deliverable_download_url(deliverable: Deliverable) -> Optional[str]:
        url = (deliverable.file_url or "").strip()
        if not url:
            return None
        if url.lower().startswith(("http://", "https://")):
            return url
        return f"/api/v1/client/deliverables/{deliverable.deliverable_id}/file"

    @staticmethod
    def download_deliverable_file(
        db: Session, deliverable_id: int, current_user: UserAccount
    ) -> tuple[bytes, str, str]:
        """Return (content, filename, media type) of a deliverable (R2-53).

        Allowed for the client who owns the project, the project's PM and admins.
        Files under the server's uploads folder are served as they are; when the
        stored path has no file behind it (older demo data), a PDF with the
        deliverable's details is returned instead, saying the original isn't stored.
        """
        deliverable = ClientPortalRepository.get_deliverable_by_id(db, deliverable_id)
        if deliverable is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Deliverable not found.")
        project = ClientPortalRepository.get_project_by_id(db, deliverable.project_id)
        if project is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Deliverable not found.")
        if ClientPortalService._role_name(current_user) == "CLIENT":
            client = ClientPortalService._resolve_client(db, current_user)
            if client.client_id != project.client_id:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Deliverable not found.")
        else:
            ClientPortalService._verify_pm_project_access(db, project, current_user)

        stored_path = (deliverable.file_url or "").strip()
        filename = Path(stored_path).name or f"deliverable-{deliverable.deliverable_id}.pdf"
        uploads_root = (Path(__file__).resolve().parents[3] / "uploads").resolve()
        if stored_path.startswith("/uploads/"):
            candidate = (uploads_root / stored_path[len("/uploads/"):]).resolve()
            if candidate.is_file() and uploads_root in candidate.parents:
                media = mimetypes.guess_type(candidate.name)[0] or "application/octet-stream"
                return candidate.read_bytes(), candidate.name, media

        # No stored file: give a details sheet rather than a dead link.
        buffer = BytesIO()
        doc = SimpleDocTemplate(buffer, pagesize=letter, title=deliverable.title)
        styles = getSampleStyleSheet()
        status_text = (
            deliverable.status.value if hasattr(deliverable.status, "value") else str(deliverable.status)
        )
        submitted = deliverable.submitted_at.strftime("%d %b %Y") if deliverable.submitted_at else "-"
        elements = [
            Paragraph(escape(deliverable.title), styles["Title"]),
            Paragraph(f"<b>Project:</b> {escape(project.name)} ({escape(project.project_code)})", styles["Normal"]),
            Paragraph(f"<b>Version:</b> v{deliverable.version} &nbsp;|&nbsp; <b>Status:</b> {status_text} &nbsp;|&nbsp; <b>Submitted:</b> {submitted}", styles["Normal"]),
            Spacer(1, 10),
            Paragraph(escape(deliverable.description or "No description."), styles["Normal"]),
            Spacer(1, 14),
            Paragraph(
                "The original file for this deliverable isn't stored on the server. "
                "Ask your project manager for a copy.",
                styles["Italic"],
            ),
        ]
        doc.build(elements)
        sheet_name = Path(filename).stem + ".pdf"
        return buffer.getvalue(), sheet_name, "application/pdf"

    @staticmethod
    def _signer_name(deliverable: Deliverable, feedback: DeliverableFeedback) -> Optional[str]:
        """Who signed off, e.g. 'Asha Rao (Acme Ltd)' (R2-52)."""
        from sqlalchemy.orm import object_session

        session = object_session(deliverable)
        if session is None:
            return None
        client = session.get(Client, feedback.given_by_client_id)
        if client is None:
            return None
        return f"{client.contact_person} ({client.company_name})" if client.contact_person else client.company_name

    @staticmethod
    def _to_deliverable_out(
        deliverable: Deliverable,
        feedbacks: List[DeliverableFeedback],
    ) -> DeliverableOut:
        return DeliverableOut(
            deliverable_id=deliverable.deliverable_id,
            project_id=deliverable.project_id,
            milestone_id=deliverable.milestone_id,
            title=deliverable.title,
            description=deliverable.description,
            file_url=deliverable.file_url,
            download_url=ClientPortalService.deliverable_download_url(deliverable),
            version=deliverable.version,
            submitted_at=deliverable.submitted_at,
            status=(
                deliverable.status.value
                if hasattr(deliverable.status, "value")
                else str(deliverable.status)
            ),
            feedbacks=[
                DeliverableFeedbackOut(
                    feedback_id=fb.feedback_id,
                    deliverable_id=fb.deliverable_id,
                    decision=(
                        fb.decision.value
                        if hasattr(fb.decision, "value")
                        else str(fb.decision)
                    ),
                    comments=fb.comments,
                    rating=fb.rating,
                    given_at=fb.given_at,
                    signed_by=ClientPortalService._signer_name(deliverable, fb),
                )
                for fb in feedbacks
            ],
        )

    @staticmethod
    def publish_deliverable(
        db: Session,
        project_id: int,
        payload: DeliverableCreateIn,
        current_user: UserAccount,
        ip_address: Optional[str] = None,
    ) -> DeliverableOut:
        """Publish a client-facing deliverable for review (PM / ADMIN)."""
        project = ClientPortalRepository.get_project_by_id(db, project_id)
        if project is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Project not found.",
            )

        ClientPortalService._verify_pm_project_access(db, project, current_user)

        if payload.milestone_id is not None:
            milestone = ClientPortalRepository.get_milestone_by_id_and_project(
                db, payload.milestone_id, project_id
            )
            if milestone is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Milestone not found for this project.",
                )

        emp = ClientPortalRepository.get_employee_by_account_id(
            db, current_user.account_id
        )
        submitted_by = emp.emp_id if emp else None

        version = (
            payload.version
            if payload.version is not None
            else ClientPortalRepository.get_max_deliverable_version(
                db, project_id, payload.title
            )
            + 1
        )

        deliverable = ClientPortalRepository.create_deliverable(
            db=db,
            project_id=project_id,
            milestone_id=payload.milestone_id,
            submitted_by=submitted_by,
            title=payload.title,
            description=payload.description,
            file_url=payload.file_url,
            version=version,
        )

        write_audit_log(
            db=db,
            action=AuditAction.CREATE,
            entity_name="DELIVERABLE",
            entity_ref_id=str(deliverable.deliverable_id),
            account_id=current_user.account_id,
            old_value=None,
            new_value={
                "project_id": project_id,
                "title": deliverable.title,
                "version": deliverable.version,
                "status": deliverable.status.value,
            },
            ip_address=ip_address,
        )

        # S6: Notify client account(s) of this project
        if project.client_id:
            client = ClientPortalRepository.get_client_by_id(db, project.client_id)
            if client and client.account_id:
                NotificationService.create_notification(
                    db=db,
                    user_id=client.account_id,
                    type=DELIVERABLE_SHARED,
                    title="New Deliverable Shared",
                    message=(
                        f"A new deliverable '{deliverable.title}' (v{deliverable.version}) "
                        f"has been shared for project {project.project_code}."
                    ),
                    link=f"/client/projects/{project.project_id}/deliverables",
                )

        db.commit()
        db.refresh(deliverable)

        return ClientPortalService._to_deliverable_out(deliverable, [])

    @staticmethod
    def list_project_deliverables(
        db: Session,
        project_id: int,
        current_user: UserAccount,
    ) -> List[DeliverableOut]:
        """List published deliverables for a project (CLIENT or assigned PM)."""
        role = ClientPortalService._role_name(current_user)
        if role == "CLIENT":
            client = ClientPortalService._resolve_client(db, current_user)
            project = ClientPortalRepository.get_project_by_id_and_client_id(
                db, project_id, client.client_id
            )
            if project is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Project not found.",
                )
        else:
            project = ClientPortalRepository.get_project_by_id(db, project_id)
            if project is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Project not found.",
                )
            ClientPortalService._verify_pm_project_access(db, project, current_user)

        deliverables = ClientPortalRepository.get_deliverables_by_project_id(
            db, project_id
        )
        feedback_map = ClientPortalRepository.get_feedbacks_for_deliverables(
            db, [d.deliverable_id for d in deliverables]
        )

        return [
            ClientPortalService._to_deliverable_out(
                d, feedback_map.get(d.deliverable_id, [])
            )
            for d in deliverables
        ]

    @staticmethod
    def submit_deliverable_feedback(
        db: Session,
        deliverable_id: int,
        payload: DeliverableFeedbackIn,
        current_user: UserAccount,
        ip_address: Optional[str] = None,
    ) -> DeliverableOut:
        """
        Submit client feedback/signoff on a deliverable (CLIENT only).

        Transitions deliverable status to ACCEPTED or CHANGES_REQUESTED,
        records deliverable_feedback, notifies the Project Manager, and
        writes an audit log entry.
        """
        client = ClientPortalService._resolve_client(db, current_user)

        deliverable = ClientPortalRepository.get_deliverable_by_id(db, deliverable_id)
        if deliverable is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Deliverable not found.",
            )

        project = ClientPortalRepository.get_project_by_id_and_client_id(
            db, deliverable.project_id, client.client_id
        )
        if project is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Deliverable not found.",
            )

        old_status = (
            deliverable.status.value
            if hasattr(deliverable.status, "value")
            else str(deliverable.status)
        )
        new_status = (
            DeliverableStatus.ACCEPTED
            if payload.decision == FeedbackDecision.ACCEPTED
            else DeliverableStatus.CHANGES_REQUESTED
        )
        deliverable.status = new_status

        ClientPortalRepository.create_deliverable_feedback(
            db=db,
            deliverable_id=deliverable.deliverable_id,
            given_by_client_id=client.client_id,
            decision=payload.decision,
            comments=payload.comments,
            rating=payload.rating,
        )

        # Notify the project's assigned Project Manager
        pm = ClientPortalRepository.get_pm_by_id(db, project.pm_id)
        if pm and pm.account_id:
            action_label = "accepted" if new_status == DeliverableStatus.ACCEPTED else "requested changes on"
            NotificationService.create_notification(
                db=db,
                user_id=pm.account_id,
                type="DELIVERABLE_FEEDBACK",
                title=f"Deliverable {new_status.value}: {deliverable.title}",
                message=(
                    f"{client.company_name} {action_label} deliverable "
                    f"'{deliverable.title}' (v{deliverable.version}) for project {project.project_code}."
                ),
                link=f"/projects/{project.project_id}/deliverables",
            )

        db.commit()
        db.refresh(deliverable)

        audit_action = (
            AuditAction.APPROVE
            if payload.decision == FeedbackDecision.ACCEPTED
            else AuditAction.UPDATE
        )
        write_audit_log(
            db=db,
            action=audit_action,
            entity_name="DELIVERABLE",
            entity_ref_id=str(deliverable.deliverable_id),
            account_id=current_user.account_id,
            old_value={"status": old_status},
            new_value={
                "status": new_status.value,
                "decision": payload.decision.value,
                "rating": payload.rating,
                "comments": payload.comments,
            },
            ip_address=ip_address,
        )

        feedbacks = ClientPortalRepository.get_feedbacks_for_deliverables(
            db, [deliverable.deliverable_id]
        ).get(deliverable.deliverable_id, [])

        return ClientPortalService._to_deliverable_out(deliverable, feedbacks)
