import React from "react";
import "./WsUi.css";

/**
 * Small presentational kit shared by the Person B redesign screens
 * (PM, Executive, HR, Skills, IT Support, Admin, Client portal).
 * Pure UI: no data fetching, no business logic. Candidate to move to
 * components/ui once both redesign halves are merged.
 */

const PATHS = {
  todo: "M12 3a9 9 0 1 0 0 18a9 9 0 1 0 0-18",
  progress: "M12 3a9 9 0 1 0 0 18a9 9 0 1 0 0-18M12 7a5 5 0 0 1 0 10z",
  review: "M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12zM12 9.5a2.5 2.5 0 1 0 0 5a2.5 2.5 0 1 0 0-5",
  done: "M12 3a9 9 0 1 0 0 18a9 9 0 1 0 0-18M8 12.5l2.8 2.8L16 9.5",
  blocked: "M12 3a9 9 0 1 0 0 18a9 9 0 1 0 0-18M5.7 5.7l12.6 12.6",
  rejected: "M9 14L4 9l5-5M4 9h10.5a5.5 5.5 0 0 1 0 11H11",
  overdue: "M12 3a9 9 0 1 0 0 18a9 9 0 1 0 0-18M12 7v5l3.5 2",
  planned: "M4 6h16v14H4zM4 10h16M9 3v4M15 3v4",
  active: "M8 5v14l11-7z",
  hold: "M9 5v14M15 5v14",
  cancelled: "M6 6l12 12M18 6L6 18",
  pending: "M7 3h10M7 21h10M8 3c0 5 8 5 8 9s-8 4-8 9M16 3c0 5-8 5-8 9s8 4 8 9",
  xcircle: "M12 3a9 9 0 1 0 0 18a9 9 0 1 0 0-18M9 9l6 6M15 9l-6 6",
  info: "M12 3a9 9 0 1 0 0 18a9 9 0 1 0 0-18M12 8v.01M12 11v5",
  alert: "M12 3l9 16H3zM12 10v4M12 17v.01",
  escalate: "M7 17L17 7M9 7h8v8",
  submitted: "M12 19V6M6.5 11.5L12 6l5.5 5.5M5 20h14",
  lock: "M6 11h12v10H6zM8.5 11V7.5a3.5 3.5 0 0 1 7 0V11",
  shield: "M12 3l8 3v6c0 4.5-3.4 8-8 9-4.6-1-8-4.5-8-9V6z",
  search: "M11 4a7 7 0 1 0 0 14a7 7 0 1 0 0-14M20 20l-4-4",
  close: "M6 6l12 12M18 6L6 18",
  plus: "M12 5v14M5 12h14",
  chevron: "M9 6l6 6-6 6",
  people: "M9 11a3.5 3.5 0 1 0 0-7a3.5 3.5 0 1 0 0 7M3 20c0-3.3 2.7-5.5 6-5.5s6 2.2 6 5.5M16 4.5a3.5 3.5 0 0 1 0 6.5M18 14.8c1.8.7 3 2.6 3 5.2",
  download: "M12 3v12M7 10l5 5 5-5M4 21h16",
  low: "M5 19v-3M10 19v-1M15 19v-1M20 19v-1",
  medium: "M5 19v-4M10 19v-8M15 19v-1M20 19v-1",
  high: "M5 19v-4M10 19v-8M15 19v-12M20 19v-1",
  critical: "M12 3a9 9 0 1 0 0 18a9 9 0 1 0 0-18M12 7.5v5.5M12 16.5v.01",
  check: "M5 12l5 5 9-10",
  flag: "M5 21V4M5 4h11l-2 4 2 4H5",
  refresh: "M4 12a8 8 0 1 0 2.3-5.7M4 4v4h4",
  chart: "M4 20V10M10 20V4M16 20v-7M22 20H2",
  report: "M6 3h9l4 4v14H6zM14 3v5h5M9 13h6M9 17h6",
  bolt: "M13 3L4 14h7l-1 7 9-11h-7z",
  pin: "M12 21s-6-5.5-6-11a6 6 0 0 1 12 0c0 5.5-6 11-6 11zM12 8a2 2 0 1 0 0 4a2 2 0 1 0 0-4",
  target: "M12 3a9 9 0 1 0 0 18a9 9 0 1 0 0-18M12 8a4 4 0 1 0 0 8a4 4 0 1 0 0-8",
  settings: "M4 7h10M18 7h2M4 17h4M12 17h8M16 5v4M10 15v4",
  user: "M12 11a4 4 0 1 0 0-8a4 4 0 1 0 0 8M4 21c0-4 3.6-6.5 8-6.5s8 2.5 8 6.5",
  building: "M3 21V7l9-4 9 4v14M9 21v-6h6v6",
  folder: "M3 6h6l2 2h10v11H3z",
  backup: "M4 6c0-1.7 3.6-3 8-3s8 1.3 8 3-3.6 3-8 3-8-1.3-8-3zM4 6v12c0 1.7 3.6 3 8 3s8-1.3 8-3V6M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3",
  comment: "M4 5h16v11H9l-5 4z",
  ticket: "M3 8a2 2 0 0 0 0 4v4h18v-4a2 2 0 0 1 0-4V4H3zM14 4v12",
  unlock: "M6 11h12v10H6zM8.5 11V7.5a3.5 3.5 0 0 1 6.8-1.2",
  calendar: "M4 6h16v14H4zM4 10h16M9 3v4M15 3v4",
};

export function WsIcon({ name, size = 16, strokeWidth = 1.75, className = "" }) {
  const d = PATHS[name] || PATHS.info;
  return (
    <svg
      className={className}
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={strokeWidth}
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
      focusable="false"
    >
      <path d={d} />
    </svg>
  );
}

/** Status tone + icon for every status word used across Person B screens. */
const STATUS_MAP = {
  ACTIVE: ["info", "active"],
  INACTIVE: ["neutral", "cancelled"],
  PLANNED: ["neutral", "planned"],
  PLANNING: ["neutral", "planned"],
  DRAFT: ["neutral", "planned"],
  ON_HOLD: ["warn", "hold"],
  COMPLETED: ["success", "done"],
  CANCELLED: ["neutral", "cancelled"],
  TODO: ["neutral", "todo"],
  TO_DO: ["neutral", "todo"],
  IN_PROGRESS: ["info", "progress"],
  IN_REVIEW: ["warn", "review"],
  DONE: ["success", "done"],
  BLOCKED: ["danger", "blocked"],
  REJECTED: ["reject", "rejected"],
  OVERDUE: ["late", "overdue"],
  PENDING: ["warn", "pending"],
  APPROVED: ["success", "done"],
  OPEN: ["info", "info"],
  WAITING: ["warn", "pending"],
  RESOLVED: ["success", "done"],
  CLOSED: ["neutral", "done"],
  ESCALATED: ["reject", "escalate"],
  SUBMITTED: ["info", "submitted"],
  ACCEPTED: ["success", "done"],
  CHANGES_REQUESTED: ["reject", "rejected"],
  LOCKED: ["danger", "lock"],
  LOW: ["neutral", "low"],
  MEDIUM: ["info", "medium"],
  HIGH: ["warn", "high"],
  CRITICAL: ["danger", "critical"],
  URGENT: ["danger", "critical"],
};

function statusKey(value) {
  return String(value || "").trim().toUpperCase().replace(/[\s-]+/g, "_");
}

export function StatusBadge({ status, label, tone, icon, className = "" }) {
  const key = statusKey(status);
  const [mappedTone, mappedIcon] = STATUS_MAP[key] || ["neutral", "info"];
  const text = label || String(status || "").replace(/_/g, " ").toLowerCase().replace(/^\w/, (c) => c.toUpperCase());
  return (
    <span className={`wsk-badge wsk-badge--${tone || mappedTone} ${className}`}>
      <WsIcon name={icon || mappedIcon} size={12} strokeWidth={2.2} />
      {text}
    </span>
  );
}

export function PageHeader({ eyebrow, title, description, actions }) {
  return (
    <header className="wsk-page-header">
      <div className="wsk-page-header-text">
        {eyebrow && <p className="wsk-eyebrow">{eyebrow}</p>}
        <h1 className="wsk-page-title">{title}</h1>
        {description && <p className="wsk-page-description">{description}</p>}
      </div>
      {actions && <div className="wsk-page-actions">{actions}</div>}
    </header>
  );
}

export function NoPermission({ title, children, actions }) {
  return (
    <section className="wsk-state wsk-state--noperm" role="region" aria-label="No permission">
      <span className="wsk-state-icon"><WsIcon name="lock" size={18} /></span>
      <h2 className="wsk-state-title">{title}</h2>
      <div className="wsk-state-body">{children}</div>
      {actions && <div className="wsk-state-actions">{actions}</div>}
    </section>
  );
}

export function EmptyState({ icon = "done", title, children, actions }) {
  return (
    <section className="wsk-state">
      <span className="wsk-state-icon wsk-state-icon--plain"><WsIcon name={icon} size={20} /></span>
      <h2 className="wsk-state-title">{title}</h2>
      {children && <div className="wsk-state-body">{children}</div>}
      {actions && <div className="wsk-state-actions">{actions}</div>}
    </section>
  );
}

export function ErrorState({ title = "This didn't load", message, onRetry }) {
  return (
    <section className="wsk-state wsk-state--error" role="alert">
      <span className="wsk-state-icon wsk-state-icon--danger"><WsIcon name="critical" size={18} /></span>
      <h2 className="wsk-state-title">{title}</h2>
      <div className="wsk-state-body">
        {message || "We couldn't reach WorkSphere. Anything you saved before is safe."} Check your connection, then try again.
      </div>
      {onRetry && (
        <div className="wsk-state-actions">
          <button type="button" className="wsk-btn wsk-btn--secondary" onClick={onRetry}>
            Try again
          </button>
        </div>
      )}
    </section>
  );
}

export function SkeletonRows({ rows = 5, label = "Loading" }) {
  return (
    <div className="wsk-skeleton" aria-busy="true" aria-label={label}>
      {Array.from({ length: rows }).map((_, i) => (
        <div className="wsk-skeleton-row" key={i}>
          <span className="wsk-skeleton-dot" />
          <span className="wsk-skeleton-line" style={{ width: `${55 + ((i * 17) % 35)}%` }} />
          <span className="wsk-skeleton-line wsk-skeleton-line--short" />
        </div>
      ))}
    </div>
  );
}

export function KpiTile({ label, value, context, onClick }) {
  const Tag = onClick ? "button" : "div";
  return (
    <Tag type={onClick ? "button" : undefined} className="wsk-kpi" onClick={onClick}>
      <span className="wsk-kpi-label">{label}</span>
      <span className="wsk-kpi-value">{value}</span>
      {context && <span className="wsk-kpi-context">{context}</span>}
    </Tag>
  );
}

export function Avatar({ name, size = 28 }) {
  const initials = String(name || "?")
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((p) => p[0].toUpperCase())
    .join("");
  return (
    <span className="wsk-avatar" style={{ width: size, height: size, fontSize: Math.round(size * 0.38) }} aria-hidden="true">
      {initials}
    </span>
  );
}
