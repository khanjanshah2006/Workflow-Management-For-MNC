import { useState } from "react";
import { Link } from "react-router-dom";
import { useQueryClient } from "@tanstack/react-query";
import { useAuth, normalizeRole } from "../../hooks/useAuth";
import { PLATFORM_ADMINS } from "../../auth/session";
import AnomalyAlertsBanner from "./AnomalyAlertsBanner";
import SystemParamsTable from "./SystemParamsTable";
import ActiveGrantsTable from "./ActiveGrantsTable";
import ElevatedAccessModal from "./ElevatedAccessModal";
import AuditLogPanel from "./AuditLogPanel";
import BackupsPanel from "./BackupsPanel";
import "./admin.css";

import { WsIcon } from "../projects/ws/WsUi.jsx";
/**
 * SecurityOpsPage Component (GitHub Issue #81 / S9-FE-1)
 *
 * Scenarios: S9 — Security Operations
 * User Stories:
 *  - US-45: Time-Bound Elevated Access
 *  - US-46: Operational System Parameters
 *  - US-49: Real-Time Security Anomaly Alerts
 *
 * RBAC: Restricted to platform administrators (ADMIN, SYSTEM_ADMIN), matching
 * the backend PLATFORM_ADMINS guard. PM, HR, EMPLOYEE, CLIENT and other roles are denied.
 */
export function SecurityOpsPage() {
  const queryClient = useQueryClient();
  const { user } = useAuth();
  const [isGrantModalOpen, setIsGrantModalOpen] = useState(false);

  // RBAC enforcement: platform administrators (ADMIN, SYSTEM_ADMIN) are authorized
  const currentRole = normalizeRole(user?.role || user?.user_type);
  const isPlatformAdmin = PLATFORM_ADMINS.includes(currentRole);

  // RBAC Gate: users outside PLATFORM_ADMINS are denied access
  if (!isPlatformAdmin) {
    return (
      <section className="page security-ops-page" aria-labelledby="rbac-denied-heading">
        <div className="security-ops-container">
          <div
            className="admin-card"
            style={{
              padding: "56px 32px",
              textAlign: "center",
              display: "flex",
              flexDirection: "column",
              alignItems: "center",
              gap: "16px",
            }}
          >
            <div
              style={{
                width: "64px",
                height: "64px",
                borderRadius: "50%",
                background: "var(--ws-danger-bg)",
                color: "var(--ws-danger-fg)",
                display: "grid",
                placeItems: "center",
                fontSize: "30px",
              }}
            >
              <WsIcon name="lock" size={14} />
            </div>

            <div style={{ maxWidth: "520px" }}>
              <span className="modal-eyebrow" style={{ color: "var(--ws-danger-fg)" }}>
                RBAC PROTECTED · PLATFORM ADMINISTRATORS ONLY
              </span>
              <h1
                id="rbac-denied-heading"
                style={{
                  fontSize: "22px",
                  fontWeight: 750,
                  color: "var(--ws-accent-ink)",
                  margin: "8px 0 10px",
                }}
              >
                Access Restricted
              </h1>
              <p style={{ fontSize: "14px", color: "var(--ws-text-2)", lineHeight: "1.55", margin: 0 }}>
                The Security Operations Admin Console is reserved for platform administrators:{" "}
                <strong>ADMIN</strong> and <strong>SYSTEM_ADMIN</strong>. <strong>PM</strong>, or other roles
                do not possess the required privilege level. Current account:{" "}
                <code>{user?.email || "Unauthenticated User"}</code> &bull; Role:{" "}
                <code>{currentRole || "None"}</code>.
              </p>
            </div>

            <div style={{ marginTop: "8px" }}>
              <Link to="/dashboard" className="btn btn-primary">
                ← Return to Dashboard
              </Link>
            </div>
          </div>
        </div>
      </section>
    );
  }

  return (
    <section className="page security-ops-page" aria-labelledby="security-ops-heading">
      <div className="security-ops-container">
        {/* Top Header Row */}
        <header className="security-header-row">
          <div className="security-header-info">
            <span className="page-eyebrow">SYSTEM ADMINISTRATION &bull; S9</span>
            <h1 id="security-ops-heading">Security Operations Console</h1>
            <p className="page-description">
              Configure global operational parameters, grant time-bound elevated roles with automated expiry,
              and monitor real-time intrusion anomaly telemetry.
            </p>
          </div>

          <div className="security-header-actions">
            <button
              type="button"
              className="btn btn-primary"
              onClick={() => setIsGrantModalOpen(true)}
              style={{ display: "inline-flex", alignItems: "center", gap: "6px" }}
            >
              <span aria-hidden="true"><WsIcon name="bolt" size={14} /></span> Grant Elevated Access
            </button>
          </div>
        </header>

        {/* 1. Real-Time Security Anomaly Alerts Banner (US-49) */}
        <AnomalyAlertsBanner />

        {/* 2. Active Elevated Access Grants with Countdown Timers (US-45) */}
        <ActiveGrantsTable onOpenGrantModal={() => setIsGrantModalOpen(true)} />

        {/* 3. Global System Parameters Configuration (US-46) */}
        <SystemParamsTable />

        {/* 4. Audit log search and export (US-30, US-47) */}
        <AuditLogPanel />

        {/* 5. Backups: health and run now (US-50) */}
        <BackupsPanel />

        {/* Elevated Access Granting Modal */}
        <ElevatedAccessModal
          isOpen={isGrantModalOpen}
          onClose={() => setIsGrantModalOpen(false)}
          onSuccess={() => {
            queryClient.invalidateQueries({
              queryKey: ["admin", "elevated-access", "active"],
            });
          }}
        />
      </div>
    </section>
  );
}

export default SecurityOpsPage;
