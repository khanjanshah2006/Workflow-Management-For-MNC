import { useEffect } from "react";
import { calculateSLA } from "../../api/supportApi.js";
import InternalNoteComposer from "./InternalNoteComposer.jsx";
import { allowedActions, ACTIONS } from "./ticketStatusUtils.js";

import { WsIcon } from "../projects/ws/WsUi.jsx";
/**
 * TicketDetailDrawer Component (US-27: Inspect Support Ticket & Notes Console)
 *
 * Slide-out drawer displaying comprehensive ticket details:
 * - Requester info (name, email, department)
 * - Detailed problem description
 * - Chronological activity timeline with notes
 * - Embedded internal troubleshooting note composer (when in_progress)
 * - Direct actions governed by ticketStatusUtils: Assign to Me, Reassign, Take Over, Resolve, Close, Reopen, Escalate
 */

function formatTimestamp(isoStr) {
  if (!isoStr) return "—";
  try {
    const d = new Date(isoStr);
    return d.toLocaleDateString("en-US", {
      month: "short",
      day: "numeric",
      year: "numeric",
      hour: "2-digit",
      minute: "2-digit",
    });
  } catch {
    return isoStr;
  }
}

function PriorityBadge({ priority }) {
  const p = (priority || "MEDIUM").toUpperCase();
  const classes = {
    CRITICAL: "badge-priority-critical",
    HIGH: "badge-priority-high",
    MEDIUM: "badge-priority-medium",
    LOW: "badge-priority-low",
  };
  return <span className={`badge-priority ${classes[p] || classes.MEDIUM}`}>{p}</span>;
}

function StatusBadge({ status }) {
  const s = (status || "open").toLowerCase();
  const classes = {
    open: "badge-status-open",
    in_progress: "badge-status-in-progress",
    resolved: "badge-status-resolved",
    escalated: "badge-status-escalated",
    closed: "badge-status-closed",
  };
  return <span className={`badge-status ${classes[s] || classes.open}`}>{s.replace("_", " ").toUpperCase()}</span>;
}

function ActivityTimelineItem({ activity, isReporter }) {
  const action = (activity.action || activity.activity_type || "").toUpperCase();

  const nodeIcons = {
    CREATED: { icon: "report", class: "node-created", label: "Ticket Created" },
    ASSIGNED: { icon: "user", class: "node-assigned", label: "Ticket Assigned" },
    NOTE_ADDED: { icon: "comment", class: "node-note", label: "Internal Troubleshooting Note" },
    STATUS_CHANGED: { icon: "refresh", class: "node-status", label: "Status Updated" },
    ESCALATED: { icon: "alert", class: "node-escalated", label: "Escalated to SysAdmin" },
    RESOLVED: { icon: "check", class: "node-status", label: "Ticket Resolved" },
    CLOSED: { icon: "lock", class: "node-status", label: "Ticket Closed" },
    REOPENED: { icon: "refresh", class: "node-status", label: "Ticket Reopened" },
  };

  // A status change names the new state, e.g. "Ticket Resolved (in progress → resolved)".
  const fmtStatus = (v) => String(v || "").replace(/_/g, " ").toLowerCase();
  const newStatus = String(activity.new_status || "").toUpperCase();
  const statusNode = action === "STATUS_CHANGED" && nodeIcons[newStatus] ? nodeIcons[newStatus] : null;
  const base = statusNode || nodeIcons[action] || {
    icon: "pin",
    class: "node-status",
    label: action.replace("_", " "),
  };
  const transition =
    action === "STATUS_CHANGED" && activity.old_status && activity.new_status && activity.old_status !== activity.new_status
      ? ` (${fmtStatus(activity.old_status)} → ${fmtStatus(activity.new_status)})`
      : "";
  const config = { ...base, label: `${base.label}${transition}` };

  return (
    <div className="timeline-item">
      <div className={`timeline-icon-node ${config.class}`} aria-hidden="true">
        <WsIcon name={config.icon} size={14} />
      </div>
      <div className="timeline-content">
        <div className="timeline-meta">
          <span className="timeline-action-label">{config.label}</span>
          <span className="timeline-time">{formatTimestamp(activity.created_at)}</span>
        </div>
        {activity.note ? (
          <p className="timeline-note-text">{activity.note}</p>
        ) : action === "NOTE_ADDED" && isReporter ? (
          <p className="timeline-note-text timeline-note-masked" style={{ fontStyle: "italic", color: "var(--ws-text-2)" }}>
            Troubleshooting note logged by IT specialist.
          </p>
        ) : null}
        {activity.actor_name && (
          <div className="timeline-actor-caption">
            by <strong>{activity.actor_name}</strong>
          </div>
        )}
      </div>
    </div>
  );
}

export default function TicketDetailDrawer({
  ticket,
  onClose,
  currentUserId,
  userRole = "IT_SUPPORT",
  isReporter = false,
  onAssignToMe,
  onOpenAssignModal,
  onOpenEscalateModal,
  onOpenResolveModal,
  onTakeOver,
  onCloseTicket,
  onReopenTicket,
  onAddNote,
  isAssigning = false,
}) {
  // Close drawer on Escape key press
  useEffect(() => {
    const handleKeyDown = (e) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [onClose]);

  if (!ticket) return null;

  const userIsReporter =
    Boolean(isReporter) ||
    Boolean(currentUserId && (ticket.reporter_id === currentUserId || ticket.reporter_account_id === currentUserId));

  const isAssignedToMe =
    Boolean(currentUserId) &&
    (ticket.assigned_to === currentUserId ||
      ticket.assigned_to_emp_id === currentUserId ||
      ticket.assignee_account_id === currentUserId);

  const actions = allowedActions(ticket, userRole, userIsReporter);
  const isEscalatedWaiting =
    ticket.status === "escalated" &&
    !actions.includes(ACTIONS.TAKE_OVER) &&
    !actions.includes(ACTIONS.RESOLVE);

  const sla = calculateSLA(ticket);
  const activities = ticket.activities || [];

  return (
    <div
      className="drawer-backdrop"
      onClick={onClose}
      role="dialog"
      aria-modal="true"
      aria-label={`Details for Ticket ${ticket.ticket_number}`}
    >
      <div className="ticket-drawer" onClick={(e) => e.stopPropagation()}>
        {/* Drawer Header */}
        <header className="drawer-header">
          <div className="drawer-title-block">
            <span className="drawer-ticket-number">{ticket.ticket_number}</span>
            <div className="drawer-badges-row">
              <StatusBadge status={ticket.status} />
              {isEscalatedWaiting && (
                <span className="badge-awaiting-sysadmin"><WsIcon name="pending" size={14} /> Awaiting SysAdmin</span>
              )}
              <PriorityBadge priority={ticket.priority} />
              <span className="category-tag">{(ticket.category || "other").toUpperCase()}</span>
            </div>
          </div>
          <button
            type="button"
            className="btn-drawer-close"
            onClick={onClose}
            aria-label="Close details drawer"
          >
            <WsIcon name="close" size={14} strokeWidth={2} />
          </button>
        </header>

        {/* Escalated Notification Banner for IT_SUPPORT */}
        {isEscalatedWaiting && (
          <div
            className="escalated-warning-banner"
            style={{
              padding: "10px 16px",
              background: "var(--ws-warn-bg)",
              borderBottom: "1px solid var(--ws-warn-fg)",
              color: "var(--ws-warn-fg)",
              fontSize: "13px",
              fontWeight: 500,
              display: "flex",
              alignItems: "center",
              gap: "8px",
            }}
          >
            <span aria-hidden="true"><WsIcon name="alert" size={14} /></span>
            <span>This ticket is escalated to System Administrator and is currently in read-only mode for IT Support.</span>
          </div>
        )}

        {/* Drawer Action Bar */}
        {actions.length > 0 && (
          <div className="drawer-action-bar">
            {/* Assign to Me */}
            {actions.includes(ACTIONS.ASSIGN_ME) && !isAssignedToMe && (
              <button
                type="button"
                className="btn-drawer-action btn-drawer-action-primary"
                onClick={() => onAssignToMe?.(ticket)}
                disabled={isAssigning}
                title="Assign this ticket to myself and set status to In Progress"
              >
                {isAssigning ? "Assigning..." : "Assign to Me"}
              </button>
            )}

            {/* Assign / Reassign */}
            {actions.includes(ACTIONS.ASSIGN_OTHER) && (
              <button
                type="button"
                className="btn-drawer-action btn-drawer-action-secondary"
                onClick={() => onOpenAssignModal?.(ticket)}
                title="Assign or reassign ticket to IT specialist"
              >
                {ticket.assigned_to ? "Reassign" : "Assign..."}
              </button>
            )}

            {/* SysAdmin Take Over */}
            {actions.includes(ACTIONS.TAKE_OVER) && (
              <button
                type="button"
                className="btn-drawer-action btn-drawer-action-primary"
                onClick={() => onTakeOver?.(ticket)}
                title="Take over escalated ticket (moves to In Progress)"
              >
                Take Over
              </button>
            )}

            {/* Resolve */}
            {actions.includes(ACTIONS.RESOLVE) && (
              <button
                type="button"
                className="btn-drawer-action btn-drawer-action-success"
                onClick={() => onOpenResolveModal?.(ticket)}
                title="Mark ticket as resolved"
              >
                <WsIcon name="check" size={14} /> Resolve
              </button>
            )}

            {/* Close */}
            {actions.includes(ACTIONS.CLOSE) && (
              <button
                type="button"
                className="btn-drawer-action btn-drawer-action-secondary"
                onClick={() => onCloseTicket?.(ticket)}
                title="Close resolved ticket"
              >
                Close Ticket
              </button>
            )}

            {/* Reopen */}
            {actions.includes(ACTIONS.REOPEN) && (
              <button
                type="button"
                className="btn-drawer-action btn-drawer-action-warning"
                onClick={() => onReopenTicket?.(ticket)}
                title="Reopen resolved ticket"
              >
                <WsIcon name="refresh" size={14} /> Reopen Ticket
              </button>
            )}

            {/* Escalate */}
            {actions.includes(ACTIONS.ESCALATE) && (
              <button
                type="button"
                className="btn-drawer-action btn-drawer-action-warning"
                onClick={() => onOpenEscalateModal?.(ticket)}
                title="Escalate ticket to System Administrator"
              >
                <WsIcon name="alert" size={14} /> Escalate to SysAdmin
              </button>
            )}
          </div>
        )}

        {/* Drawer Body */}
        <div className="drawer-body-scrollable">
          {/* Section: Subject & Summary */}
          <section className="drawer-section">
            <h4 className="drawer-section-title">Ticket Subject</h4>
            <div style={{ fontSize: "15px", fontWeight: "700", color: "var(--ws-accent-ink)", lineHeight: "1.4" }}>
              {ticket.subject}
            </div>
          </section>

          {/* Section: Requester & Assignment Metadata */}
          <section className="drawer-section">
            <h4 className="drawer-section-title">Requester & SLA Overview</h4>
            <div className="drawer-info-grid">
              <div className="info-item">
                <span className="info-label">Requester</span>
                <span className="info-value">{ticket.reporter_name || "Employee"}</span>
                <span style={{ fontSize: "11px", color: "var(--ws-text-2)" }}>
                  {ticket.reporter_department} {ticket.reporter_email && `· ${ticket.reporter_email}`}
                </span>
              </div>

              <div className="info-item">
                <span className="info-label">Current Assignee</span>
                <span className="info-value">
                  {ticket.assignee_name || (ticket.assigned_to ? "IT Specialist" : "Unassigned")}
                  {isAssignedToMe && " (You)"}
                </span>
              </div>

              <div className="info-item">
                <span className="info-label">Submitted On</span>
                <span className="info-value">{formatTimestamp(ticket.created_at)}</span>
              </div>

              <div className="info-item">
                <span className="info-label">SLA Target</span>
                <span className="info-value">
                  <span className={`sla-pill sla-${sla.status.toLowerCase().replace("_", "-")}`}>
                    <span className="sla-dot" aria-hidden="true" />
                    {sla.label} ({sla.timeRemainingText})
                  </span>
                </span>
              </div>
            </div>
          </section>

          {/* Section: Problem Description */}
          <section className="drawer-section">
            <h4 className="drawer-section-title">Problem Description</h4>
            <div className="drawer-description-box">
              {ticket.description || "No description provided."}
            </div>
          </section>

          {/* Section: Internal Notes Composer (IT Staff in_progress only) */}
          {actions.includes(ACTIONS.ADD_NOTE) && (
            <section className="drawer-section">
              <h4 className="drawer-section-title">Add Internal Troubleshooting Note</h4>
              <InternalNoteComposer
                onAddNote={(noteText) => onAddNote?.(ticket.id, noteText)}
              />
            </section>
          )}

          {/* Section: Activity & Notes Timeline */}
          <section className="drawer-section">
            <h4 className="drawer-section-title">
              Activity History & Investigation Notes ({activities.length})
            </h4>

            {activities.length === 0 ? (
              <p style={{ color: "var(--ws-text-3)", fontSize: "13px", fontStyle: "italic", margin: "4px 0" }}>
                No recorded activity yet for this ticket.
              </p>
            ) : (
              <div className="timeline-container">
                {activities.map((act) => (
                  <ActivityTimelineItem
                    key={act.id || act.activity_id || `${act.created_at}-${act.action}`}
                    activity={act}
                    isReporter={userIsReporter}
                  />
                ))}
              </div>
            )}
          </section>
        </div>
      </div>
    </div>
  );
}
