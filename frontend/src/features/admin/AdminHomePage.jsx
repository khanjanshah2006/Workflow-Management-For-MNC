import React from "react";
import { useQuery } from "@tanstack/react-query";
import { useNavigate } from "react-router-dom";
import { useAuth, normalizeRole } from "../../hooks/useAuth";
import { PLATFORM_ADMINS } from "../../auth/session";
import adminApi from "../../api/adminApi.js";
import { supportApi } from "../../api/supportApi.js";
import { getBackupStatus } from "../../api/adminOpsApi.js";
import AnomalyAlertsBanner from "./AnomalyAlertsBanner";
import { KpiTile, NoPermission, SkeletonRows, StatusBadge, WsIcon } from "../projects/ws/WsUi.jsx";
import "./adminHome.css";

function formatTime(value) {
  if (!value) return "Never";
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return String(value);
  return d.toLocaleString(undefined, { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
}

/**
 * Admin home (artboard App-Admin): alerts, escalations and platform health.
 * Route: /dashboard when role is ADMIN or SYSTEM_ADMIN (wired by Person A).
 * No business data is shown here.
 */
export default function AdminHomePage() {
  const navigate = useNavigate();
  const { user } = useAuth();
  const currentRole = normalizeRole(user?.role || user?.user_type);
  const isPlatformAdmin = PLATFORM_ADMINS.includes(currentRole);

  const activeUsers = useQuery({
    queryKey: ["admin", "users", "count", "active"],
    queryFn: () => adminApi.getUsers({ is_active: true, page: 1, limit: 1 }),
    enabled: isPlatformAdmin,
  });
  const inactiveUsers = useQuery({
    queryKey: ["admin", "users", "count", "inactive"],
    queryFn: () => adminApi.getUsers({ is_active: false, page: 1, limit: 1 }),
    enabled: isPlatformAdmin,
  });
  const grants = useQuery({
    queryKey: ["admin", "elevated-access", "active"],
    queryFn: adminApi.getActiveElevatedGrants,
    enabled: isPlatformAdmin,
  });
  const backup = useQuery({ queryKey: ["admin", "backup-status"], queryFn: getBackupStatus, enabled: isPlatformAdmin });
  // Escalated tickets are visible to IT staff (IT Support and System Admin) only.
  const escalations = useQuery({
    queryKey: ["support", "tickets", { status: "escalated", page: 1, limit: 5 }],
    queryFn: () => supportApi.getTickets({ status: "escalated", page: 1, limit: 5 }),
    enabled: isPlatformAdmin && currentRole === "SYSTEM_ADMIN",
    retry: false,
  });

  if (!isPlatformAdmin) {
    return (
      <div className="adm-home-page">
        <NoPermission title="This home is for platform administrators">
          Accounts, roles, audit and backups are managed by Administrators and System Administrators. Your role has its
          own home page.
        </NoPermission>
      </div>
    );
  }

  const count = (q) => (q.isLoading ? "…" : q.isError ? "—" : q.data?.total ?? 0);
  const escalationItems = escalations.data?.items || [];
  const grantCount = Array.isArray(grants.data) ? grants.data.length : 0;

  return (
    <div className="adm-home-page">
      <header className="adm-home-header">
        <div className="adm-home-header-text">
          <h1 className="adm-home-title">Platform</h1>
          <p className="adm-home-sub">Accounts, access and system health. No project or task data is shown here.</p>
        </div>
        <span className="adm-home-actions">
          <button type="button" className="wsk-btn wsk-btn--secondary" onClick={() => navigate("/admin/users")}>User accounts</button>
          <button type="button" className="wsk-btn wsk-btn--primary" onClick={() => navigate("/admin/security")}>Security console</button>
        </span>
      </header>

      <div className="adm-home-kpis">
        <KpiTile label="Active accounts" value={count(activeUsers)} context={inactiveUsers.isError || activeUsers.isError ? "Couldn't load" : `${inactiveUsers.isSuccess ? inactiveUsers.data?.total ?? 0 : "…"} deactivated`} onClick={() => navigate("/admin/users")} />
        <KpiTile label="Elevated grants" value={grants.isLoading ? "…" : grants.isError ? "—" : grantCount} context={grants.isError ? "Couldn't load" : "End automatically at expiry"} onClick={() => navigate("/admin/security")} />
        <KpiTile label="Last backup" value={backup.isLoading ? "…" : backup.isError ? "—" : formatTime(backup.data?.last_successful_backup)} context={backup.isError ? "Couldn't load" : backup.isLoading ? "" : backup.data?.recent_failures_count ? `${backup.data.recent_failures_count} recent failures` : "No recent failures"} onClick={() => navigate("/admin/security")} />
        <KpiTile label="Backup health" value={backup.isLoading ? "…" : backup.data?.status || "—"} context={backup.isError ? "Couldn't load" : backup.data?.details || "From the backup status check"} onClick={() => navigate("/admin/security")} />
      </div>

      <AnomalyAlertsBanner />

      {currentRole === "SYSTEM_ADMIN" && (
        <section className="adm-home-card" aria-labelledby="adm-esc-title">
          <div className="adm-home-card-head">
            <h2 id="adm-esc-title" className="adm-home-card-title">Escalations from IT Support</h2>
            <WsIcon name="escalate" size={16} />
          </div>
          {escalations.isLoading && <SkeletonRows rows={2} label="Loading escalations" />}
          {escalations.isError && <p className="adm-home-empty">Escalations didn't load. {escalations.error?.message}</p>}
          {escalations.isSuccess && escalationItems.length === 0 && (
            <p className="adm-home-empty">No tickets are waiting on an administrator.</p>
          )}
          {escalationItems.map((t) => (
            <div key={t.id} className="adm-home-row">
              <span className="adm-home-row-text">
                <span className="adm-home-row-main">{t.ticket_number} · {t.subject}</span>
                <span className="adm-home-row-meta">{t.escalation_reason || "Escalated for admin action"}</span>
              </span>
              <StatusBadge status="ESCALATED" label="Escalated to admin" />
            </div>
          ))}
        </section>
      )}
    </div>
  );
}
