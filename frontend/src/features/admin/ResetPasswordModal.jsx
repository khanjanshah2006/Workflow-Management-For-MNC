import React, { useState } from "react";
import { copyText } from "../../utils/copyText.js";

import { WsIcon } from "../projects/ws/WsUi.jsx";
export const ResetPasswordModal = ({
  isOpen,
  onClose,
  onConfirm,
  user = null,
  isSubmitting = false,
}) => {
  const [newPassword, setNewPassword] = useState(() => {
    return "TempPass#" + Math.floor(100000 + Math.random() * 900000);
  });
  const [isCopied, setIsCopied] = useState(false);
  const [copyFailed, setCopyFailed] = useState(false);
  const [isResetDone, setIsResetDone] = useState(false);

  if (!isOpen || !user) return null;

  const handleCopy = async () => {
    const ok = await copyText(newPassword);
    setCopyFailed(!ok);
    if (!ok) return;
    setIsCopied(true);
    setTimeout(() => setIsCopied(false), 2000);
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!newPassword || newPassword.length < 8) return;

    await onConfirm(user, newPassword);
    setIsResetDone(true);
  };

  const handleClose = () => {
    setIsResetDone(false);
    setIsCopied(false);
    setNewPassword("TempPass#" + Math.floor(100000 + Math.random() * 900000));
    onClose();
  };

  return (
    <div className="modal-overlay" role="dialog" aria-modal="true" aria-labelledby="reset-password-modal-title">
      <div className="modal-card" style={{ maxWidth: "460px" }}>
        <header className="modal-header">
          <div>
            <span className="modal-eyebrow">CREDENTIAL MANAGEMENT</span>
            <h2 id="reset-password-modal-title" className="modal-title">
              {isResetDone ? "Temporary Password Generated" : "Reset User Password"}
            </h2>
          </div>
          <button
            type="button"
            className="modal-close-button"
            onClick={handleClose}
            aria-label="Close modal"
          >
            <WsIcon name="close" size={14} strokeWidth={2} />
          </button>
        </header>

        {isResetDone ? (
          <div className="modal-form-body" style={{ marginTop: "12px", display: "flex", flexDirection: "column", gap: "16px" }}>
            <div
              style={{
                padding: "12px 14px",
                background: "var(--ws-success-bg)",
                border: "1px solid var(--ws-border)",
                borderRadius: "8px",
                color: "var(--ws-success-fg)",
                fontSize: "13px",
              }}
            >
              <WsIcon name="check" size={14} /> Password successfully reset for <strong>{user.email}</strong>.
            </div>

            <div>
              <label style={{ fontSize: "12px", fontWeight: "600", color: "var(--ws-text)", display: "block", marginBottom: "6px" }}>
                Temporary Password to share with user:
              </label>
              <div style={{ display: "flex", gap: "8px" }}>
                <input
                  type="text"
                  readOnly
                  value={newPassword}
                  style={{
                    flex: 1,
                    fontFamily: "monospace",
                    fontSize: "15px",
                    fontWeight: "700",
                    padding: "8px 12px",
                    background: "var(--ws-canvas)",
                    border: "1px solid var(--ws-border-control)",
                    borderRadius: "6px",
                    color: "var(--ws-text)",
                  }}
                />
                <button
                  type="button"
                  className="btn"
                  onClick={handleCopy}
                  style={{
                    padding: "8px 14px",
                    borderRadius: "6px",
                    background: isCopied ? "var(--ws-success-fg)" : "var(--ws-accent)",
                    color: "var(--ws-on-accent)",
                    border: "none",
                    fontWeight: "600",
                    fontSize: "13px",
                  }}
                >
                  {isCopied ? "Copied!" : "Copy"}
                </button>
                {copyFailed && (
                  <span role="alert" style={{ fontSize: "12px", color: "var(--ws-danger-fg)" }}>
                    Copying is blocked here. Select the password and press Ctrl+C.
                  </span>
                )}
              </div>
            </div>

            <p style={{ fontSize: "12px", color: "var(--ws-text-2)", margin: 0 }}>
              The user should change this temporary password immediately after their next login.
            </p>

            <footer className="modal-footer" style={{ marginTop: "12px", display: "flex", justifyContent: "flex-end" }}>
              <button
                type="button"
                className="btn btn-primary"
                onClick={handleClose}
                style={{
                  padding: "8px 20px",
                  borderRadius: "6px",
                  background: "var(--ws-accent)",
                  color: "var(--ws-on-accent)",
                  border: "none",
                  fontWeight: "600",
                }}
              >
                Done
              </button>
            </footer>
          </div>
        ) : (
          <form onSubmit={handleSubmit}>
            <div className="modal-form-body" style={{ marginTop: "12px", display: "flex", flexDirection: "column", gap: "14px" }}>
              <p style={{ fontSize: "13.5px", color: "var(--ws-text)", margin: 0, lineHeight: "1.5" }}>
                Generate or define a temporary password for <strong>{user.email}</strong>.
              </p>

              <div className="form-group" style={{ display: "flex", flexDirection: "column", gap: "6px" }}>
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                  <label htmlFor="temp-password-input" style={{ fontSize: "12px", fontWeight: "600", color: "var(--ws-text)" }}>
                    Temporary Password
                  </label>
                  <button
                    type="button"
                    style={{
                      fontSize: "11px",
                      color: "var(--ws-accent)",
                      background: "none",
                      border: "none",
                      cursor: "pointer",
                      fontWeight: "600",
                    }}
                    onClick={() => {
                      setNewPassword("TempPass#" + Math.floor(100000 + Math.random() * 900000));
                    }}
                  >
                    Regenerate
                  </button>
                </div>
                <input
                  id="temp-password-input"
                  type="text"
                  value={newPassword}
                  onChange={(e) => setNewPassword(e.target.value)}
                  style={{
                    padding: "9px 12px",
                    fontFamily: "monospace",
                    fontSize: "14px",
                    borderRadius: "6px",
                    border: "1px solid var(--ws-border-control)",
                    color: "var(--ws-text)",
                  }}
                  required
                />
              </div>

              <div
                style={{
                  padding: "10px 12px",
                  background: "var(--ws-warn-bg)",
                  border: "1px solid var(--ws-border)",
                  borderRadius: "6px",
                  fontSize: "12.5px",
                  color: "var(--ws-warn-fg)",
                }}
              >
                <WsIcon name="alert" size={14} /> Confirming will overwrite the existing credentials and terminate all active sessions for this user.
              </div>

              <div
                data-testid="reset-clears-lock-note"
                style={{
                  padding: "10px 12px",
                  background: user.is_locked ? "var(--ws-warn-bg)" : "var(--ws-canvas)",
                  border: `1px solid ${user.is_locked ? "var(--ws-warn-fg)" : "var(--ws-border)"}`,
                  borderRadius: "6px",
                  fontSize: "12.5px",
                  color: user.is_locked ? "var(--ws-late-fg)" : "var(--ws-text)",
                }}
              >
                <WsIcon name="unlock" size={14} /> Resetting the password also clears any failed sign-in lock on this account
                {user.is_locked ? " (currently locked)." : "."}
              </div>
            </div>

            <footer className="modal-footer" style={{ marginTop: "24px", display: "flex", justifyContent: "flex-end", gap: "10px" }}>
              <button
                type="button"
                className="btn btn-secondary"
                onClick={handleClose}
                disabled={isSubmitting}
                style={{ padding: "8px 16px", borderRadius: "6px" }}
              >
                Cancel
              </button>
              <button
                type="submit"
                className="btn btn-primary"
                disabled={isSubmitting || !newPassword || newPassword.length < 8}
                style={{
                  padding: "8px 18px",
                  borderRadius: "6px",
                  background: "var(--ws-accent)",
                  color: "var(--ws-on-accent)",
                  border: "none",
                  fontWeight: "600",
                }}
              >
                {isSubmitting ? "Resetting..." : "Reset Password"}
              </button>
            </footer>
          </form>
        )}
      </div>
    </div>
  );
};

export default ResetPasswordModal;
