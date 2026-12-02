import React from "react";
import { ROLE_LABELS } from "./roleOptions.js";
import { normalizeRole } from "../../hooks/useAuth";
import { formatLockedUntil } from "./lockState";

import { WsIcon } from "../projects/ws/WsUi.jsx";
const ROLE_DISPLAY_NAMES = ROLE_LABELS;

export const UserTable = ({
  users = [],
  isLoading = false,
  isError = false,
  currentUser = null,
  page = 1,
  totalPages = 1,
  totalUsers = 0,
  onPageChange,
  onToggleStatus,
  onChangeRole,
  onResetPassword,
  onUnlock,
  unlockingAccountId = null,
}) => {
  const currentAdminEmail = currentUser?.email?.toLowerCase();
  const currentAdminId = currentUser?.account_id;

  if (isLoading) {
    return (
      <div className="admin-table-container" style={{ padding: "40px", textAlign: "center" }}>
        <div className="placeholder-symbol" style={{ fontSize: "24px", animation: "spin 1s linear infinite" }}>
          <WsIcon name="alert" size={14} />
        </div>
        <p style={{ marginTop: "12px", color: "var(--ws-text-2)", fontSize: "14px" }}>
          Loading user accounts...
        </p>
      </div>
    );
  }

  // On a failed request the page shows its error banner (with Retry); don't claim there are no users.
  if (isError) return null;

  if (!users || users.length === 0) {
    return (
      <div className="admin-table-container" style={{ padding: "48px 24px", textAlign: "center" }}>
        <div style={{ fontSize: "32px", marginBottom: "8px" }}><WsIcon name="people" size={24} /></div>
        <h3 style={{ fontSize: "16px", fontWeight: "600", color: "var(--ws-text)", margin: "0 0 4px" }}>
          No users found
        </h3>
        <p style={{ fontSize: "13px", color: "var(--ws-text-2)", margin: 0 }}>
          No accounts matched your search criteria or filter settings.
        </p>
      </div>
    );
  }

  return (
    <div className="admin-table-container">
      <table className="admin-table">
        <thead>
          <tr>
            <th>User Account</th>
            <th>Role</th>
            <th>Account Status</th>
            <th>Security / MFA</th>
            <th>Account ID</th>
            <th style={{ textAlign: "right" }}>Actions</th>
          </tr>
        </thead>
        <tbody>
          {users.map((user) => {
            const rawRole = user.user_type || user.role || "EMPLOYEE";
            const normRole = normalizeRole(rawRole);
            const displayRole = ROLE_DISPLAY_NAMES[normRole] || normRole;
            const isSelf =
              (currentAdminId && user.account_id === currentAdminId) ||
              (currentAdminEmail && user.email?.toLowerCase() === currentAdminEmail);

            return (
              <tr key={user.account_id || user.id || user.email}>
                <td>
                  <div style={{ display: "flex", alignItems: "center", gap: "10px" }}>
                    <div
                      style={{
                        width: "34px",
                        height: "34px",
                        borderRadius: "50%",
                        background: isSelf ? "var(--ws-accent)" : "var(--ws-border)",
                        color: isSelf ? "var(--ws-on-accent)" : "var(--ws-text)",
                        display: "grid",
                        placeItems: "center",
                        fontWeight: "700",
                        fontSize: "13px",
                        flexShrink: 0,
                      }}
                    >
                      {(user.full_name || user.email || "U").charAt(0).toUpperCase()}
                    </div>
                    <div>
                      <div style={{ fontWeight: "600", color: "var(--ws-text)", fontSize: "13.5px" }}>
                        {user.full_name || user.email}
                      </div>
                      {user.full_name && (
                        <div style={{ color: "var(--ws-text-2)", fontSize: "12px" }}>{user.email}</div>
                      )}
                      {isSelf && (
                        <span
                          style={{
                            fontSize: "10px",
                            fontWeight: "700",
                            background: "var(--ws-accent-soft)",
                            color: "var(--ws-accent-ink)",
                            padding: "1px 6px",
                            borderRadius: "4px",
                            textTransform: "uppercase",
                          }}
                        >
                          You (Logged In)
                        </span>
                      )}
                    </div>
                  </div>
                </td>

                <td>
                  <span
                    style={{
                      display: "inline-block",
                      padding: "2px 8px",
                      borderRadius: "6px",
                      fontSize: "12px",
                      fontWeight: "600",
                      background:
                        normRole.includes("ADMIN")
                          ? "var(--ws-danger-bg)"
                          : normRole.includes("PM")
                          ? "var(--ws-accent-soft)"
                          : "var(--ws-neutral-bg)",
                      color:
                        normRole.includes("ADMIN")
                          ? "var(--ws-danger-fg)"
                          : normRole.includes("PM")
                          ? "var(--ws-accent-ink)"
                          : "var(--ws-neutral-fg)",
                      border: "1px solid",
                      borderColor:
                        normRole.includes("ADMIN")
                          ? "var(--ws-danger-bg)"
                          : normRole.includes("PM")
                          ? "var(--ws-accent-soft)"
                          : "var(--ws-border)",
                    }}
                  >
                    {displayRole}
                  </span>
                </td>

                <td>
                  <span
                    style={{
                      display: "inline-flex",
                      alignItems: "center",
                      gap: "6px",
                      fontSize: "12px",
                      fontWeight: "600",
                      color: user.is_active ? "var(--ws-success-fg)" : "var(--ws-danger-fg)",
                    }}
                  >
                    <span
                      style={{
                        width: "8px",
                        height: "8px",
                        borderRadius: "50%",
                        background: user.is_active ? "var(--ws-success-fg)" : "var(--ws-danger)",
                      }}
                    />
                    {user.is_active ? "Active" : "Deactivated"}
                  </span>
                  {user.is_locked && (
                    <div style={{ marginTop: "4px" }}>
                      <span
                        data-testid={`locked-badge-${user.account_id}`}
                        title={`Locked after repeated failed sign-ins until ${new Date(user.locked_until).toLocaleString()}`}
                        style={{
                          display: "inline-flex",
                          alignItems: "center",
                          gap: "4px",
                          fontSize: "11px",
                          fontWeight: "700",
                          padding: "2px 8px",
                          borderRadius: "999px",
                          background: "var(--ws-warn-bg)",
                          color: "var(--ws-late-fg)",
                          border: "1px solid var(--ws-warn-fg)",
                          whiteSpace: "nowrap",
                        }}
                      >
                        <WsIcon name="lock" size={14} /> Locked until {formatLockedUntil(user.locked_until)}
                      </span>
                    </div>
                  )}
                </td>

                <td>
                  <span
                    style={{
                      fontSize: "12px",
                      color: user.is_mfa_enabled ? "var(--ws-success-fg)" : "var(--ws-text-2)",
                      display: "inline-flex",
                      alignItems: "center",
                      gap: "4px",
                    }}
                  >
                    {user.is_mfa_enabled ? "MFA Enabled" : "○ Password Only"}
                  </span>
                </td>

                <td>
                  <code
                    style={{
                      fontSize: "11px",
                      background: "var(--ws-canvas)",
                      padding: "2px 6px",
                      borderRadius: "4px",
                      color: "var(--ws-text-2)",
                      border: "1px solid var(--ws-border)",
                      maxWidth: "140px",
                      display: "inline-block",
                      overflow: "hidden",
                      textOverflow: "ellipsis",
                      whiteSpace: "nowrap",
                    }}
                    title={user.account_id}
                  >
                    {user.account_id || "—"}
                  </code>
                </td>

                <td style={{ textAlign: "right" }}>
                  <div style={{ display: "inline-flex", alignItems: "center", gap: "6px" }}>
                    {/* Unlock Button (US-48): only for accounts locked by failed sign-ins */}
                    {user.is_locked && onUnlock && (
                      <button
                        type="button"
                        className="btn"
                        style={{
                          fontSize: "12px",
                          padding: "5px 10px",
                          background: "var(--ws-warn-bg)",
                          border: "1px solid var(--ws-warn-fg)",
                          color: "var(--ws-late-fg)",
                          borderRadius: "6px",
                          fontWeight: "600",
                        }}
                        onClick={() => onUnlock(user)}
                        disabled={unlockingAccountId === user.account_id}
                        title="Clear the failed sign-in lock on this account"
                      >
                        {unlockingAccountId === user.account_id ? "Unlocking..." : "Unlock"}
                      </button>
                    )}

                    {/* Role Change Button */}
                    <button
                      type="button"
                      className="btn"
                      style={{
                        fontSize: "12px",
                        padding: "5px 10px",
                        background: "var(--ws-surface)",
                        border: "1px solid var(--ws-border-control)",
                        color: "var(--ws-text)",
                        borderRadius: "6px",
                      }}
                      onClick={() => onChangeRole(user)}
                      title="Reassign role"
                    >
                      Role
                    </button>

                    {/* Reset Password Button */}
                    <button
                      type="button"
                      className="btn"
                      style={{
                        fontSize: "12px",
                        padding: "5px 10px",
                        background: "var(--ws-surface)",
                        border: "1px solid var(--ws-border-control)",
                        color: "var(--ws-text)",
                        borderRadius: "6px",
                      }}
                      onClick={() => onResetPassword(user)}
                      title="Trigger password reset"
                    >
                      Reset Pwd
                    </button>

                    {/* Status Toggle Button / Tooltip */}
                    {isSelf ? (
                      <span
                        title="You cannot disable your own administrator account."
                        style={{ display: "inline-block" }}
                      >
                        <button
                          type="button"
                          className="btn"
                          disabled
                          style={{
                            fontSize: "12px",
                            padding: "5px 10px",
                            background: "var(--ws-canvas)",
                            border: "1px solid var(--ws-border)",
                            color: "var(--ws-text-3)",
                            borderRadius: "6px",
                            cursor: "not-allowed",
                            opacity: 0.6,
                          }}
                        >
                          Deactivate
                        </button>
                      </span>
                    ) : (
                      <button
                        type="button"
                        className="btn"
                        style={{
                          fontSize: "12px",
                          padding: "5px 10px",
                          background: user.is_active ? "var(--ws-danger-bg)" : "var(--ws-success-bg)",
                          border: "1px solid",
                          borderColor: user.is_active ? "var(--ws-border)" : "var(--ws-border)",
                          color: user.is_active ? "var(--ws-danger-fg)" : "var(--ws-success-fg)",
                          borderRadius: "6px",
                        }}
                        onClick={() => onToggleStatus(user)}
                        title={user.is_active ? "Deactivate user account" : "Activate user account"}
                      >
                        {user.is_active ? "Deactivate" : "Activate"}
                      </button>
                    )}
                  </div>
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>

      {/* Pagination Controls */}
      <div
        style={{
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          padding: "14px 20px",
          borderTop: "1px solid var(--ws-border)",
          background: "var(--ws-canvas)",
          fontSize: "13px",
          color: "var(--ws-text-2)",
        }}
      >
        <div>
          Showing page <strong>{page}</strong> of <strong>{totalPages || 1}</strong> ({totalUsers} total users)
        </div>

        <div style={{ display: "flex", gap: "6px" }}>
          <button
            type="button"
            className="btn"
            disabled={page <= 1}
            onClick={() => onPageChange(page - 1)}
            style={{
              padding: "4px 10px",
              fontSize: "12px",
              borderRadius: "6px",
              background: "var(--ws-surface)",
              border: "1px solid var(--ws-border-control)",
              color: page <= 1 ? "var(--ws-text-3)" : "var(--ws-text)",
              cursor: page <= 1 ? "not-allowed" : "pointer",
            }}
          >
            ← Previous
          </button>

          <button
            type="button"
            className="btn"
            disabled={page >= totalPages}
            onClick={() => onPageChange(page + 1)}
            style={{
              padding: "4px 10px",
              fontSize: "12px",
              borderRadius: "6px",
              background: "var(--ws-surface)",
              border: "1px solid var(--ws-border-control)",
              color: page >= totalPages ? "var(--ws-text-3)" : "var(--ws-text)",
              cursor: page >= totalPages ? "not-allowed" : "pointer",
            }}
          >
            Next →
          </button>
        </div>
      </div>
    </div>
  );
};

export default UserTable;
