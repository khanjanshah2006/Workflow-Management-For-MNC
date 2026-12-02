import React, { useState } from "react";
import { authApi } from "../../api/authApi";
import { useAuth } from "../../context/AuthContext";
import { useToast } from "../../components/common/Toast";
import PasswordInput from "../../components/common/PasswordInput";
import { MIN_PASSWORD_LENGTH, validatePasswordChange } from "./passwordRules.js";

/**
 * "Change password" card on Account Security. Also used for the forced change
 * after an admin or HR set the password (user.must_change_password).
 */
export default function ChangePasswordCard({ forced = false }) {
  const { refreshUser } = useAuth();
  const toast = useToast();
  const [form, setForm] = useState({ currentPassword: "", newPassword: "", confirmPassword: "" });
  const [errors, setErrors] = useState({});
  const [serverError, setServerError] = useState("");
  const [saving, setSaving] = useState(false);

  const set = (key) => (e) => setForm((f) => ({ ...f, [key]: e.target.value }));

  const submit = async (e) => {
    e.preventDefault();
    setServerError("");
    const found = validatePasswordChange(form);
    setErrors(found);
    if (Object.keys(found).length) return;
    setSaving(true);
    try {
      await authApi.changePassword(form);
      setForm({ currentPassword: "", newPassword: "", confirmPassword: "" });
      toast.success("Your password has been changed.");
      await refreshUser();
    } catch (err) {
      setServerError(err?.message || "The password wasn't changed. Try again.");
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="account-security-card" id="change-password">
      <div className="account-security-card-header">
        <div>
          <h2>Change password</h2>
          <p>
            {forced
              ? "Your password was set by an administrator or HR. Choose your own password to continue."
              : `Use at least ${MIN_PASSWORD_LENGTH} characters. You stay signed in on this device.`}
          </p>
        </div>
      </div>
      <form className="account-password-form" onSubmit={submit} noValidate>
        <label className="account-password-field">
          <span>Current password</span>
          <PasswordInput
            value={form.currentPassword}
            onChange={set("currentPassword")}
            autoComplete="current-password"
            aria-invalid={Boolean(errors.currentPassword)}
          />
          {errors.currentPassword && <small role="alert">{errors.currentPassword}</small>}
        </label>
        <label className="account-password-field">
          <span>New password</span>
          <PasswordInput
            value={form.newPassword}
            onChange={set("newPassword")}
            autoComplete="new-password"
            aria-invalid={Boolean(errors.newPassword)}
          />
          {errors.newPassword && <small role="alert">{errors.newPassword}</small>}
        </label>
        <label className="account-password-field">
          <span>Confirm new password</span>
          <PasswordInput
            value={form.confirmPassword}
            onChange={set("confirmPassword")}
            autoComplete="new-password"
            aria-invalid={Boolean(errors.confirmPassword)}
          />
          {errors.confirmPassword && <small role="alert">{errors.confirmPassword}</small>}
        </label>
        {serverError && <p className="account-password-error" role="alert">{serverError}</p>}
        <div>
          <button type="submit" className="wsk-btn wsk-btn--primary" disabled={saving}>
            {saving ? "Saving…" : "Change password"}
          </button>
        </div>
      </form>
    </div>
  );
}
