import React, { useEffect, useRef, useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { createEmployee } from "../../../api/employeesApi.js";
import { copyText, selectElementText } from "../../../utils/copyText.js";
import { WsIcon } from "../../projects/ws/WsUi.jsx";

const EMPTY = { full_name: "", email: "", designation: "", dept_id: "", date_of_joining: "", phone: "", user_type: "EMPLOYEE" };

/**
 * Roles HR can give a new person. Admin and System Admin are never offered
 * (the server refuses them too); clients are added as client companies.
 */
export const HR_ASSIGNABLE_ROLES = Object.freeze([
  { value: "EMPLOYEE", label: "Employee" },
  { value: "TEAM_LEAD", label: "Team Lead" },
  { value: "PM", label: "Project Manager" },
  { value: "HR", label: "HR Manager" },
  { value: "IT_SUPPORT", label: "IT Support" },
  { value: "MNC_EXECUTIVE", label: "Executive" },
]);

function validate(form) {
  const errors = {};
  if (form.full_name.trim().length < 2) errors.full_name = "Enter the person's full name.";
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(form.email.trim())) errors.email = "Enter a work email like name@company.com.";
  if (form.designation.trim().length < 2) errors.designation = "Enter a job title.";
  if (!form.date_of_joining) errors.date_of_joining = "Pick a start date.";
  return errors;
}

/** Add employee (POST /api/v1/employees, HR / Admin). */
export default function AddEmployeeModal({ departments = [], onClose }) {
  const queryClient = useQueryClient();
  const firstRef = useRef(null);
  const [form, setForm] = useState(EMPTY);
  const [touched, setTouched] = useState(false);
  const [created, setCreated] = useState(null);
  const [copied, setCopied] = useState(false);
  const [copyFailed, setCopyFailed] = useState(false);
  const passwordRef = useRef(null);
  const errors = validate(form);

  const mutation = useMutation({
    mutationFn: (payload) => createEmployee(payload),
    onSuccess: (data) => {
      queryClient.invalidateQueries({ queryKey: ["employees"] });
      // Keep the modal open so HR can copy the one-time password; it isn't shown again.
      if (data?.initial_password) setCreated(data);
      else onClose();
    },
  });

  useEffect(() => {
    firstRef.current?.focus();
    const onKey = (e) => {
      if (e.key === "Escape" && !mutation.isPending && !created) onClose();
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [onClose, mutation.isPending, created]);

  const set = (key) => (e) => setForm((f) => ({ ...f, [key]: e.target.value }));

  const submit = (e) => {
    e.preventDefault();
    setTouched(true);
    if (Object.keys(errors).length) return;
    const payload = {
      full_name: form.full_name.trim(),
      email: form.email.trim(),
      designation: form.designation.trim(),
      date_of_joining: form.date_of_joining,
      user_type: form.user_type || "EMPLOYEE",
    };
    if (form.dept_id) payload.dept_id = Number(form.dept_id);
    if (form.phone.trim()) payload.phone = form.phone.trim();
    mutation.mutate(payload);
  };

  const copyPassword = async () => {
    const ok = await copyText(created.initial_password);
    setCopied(ok);
    setCopyFailed(!ok);
    // If the browser blocks copying, select the password so Ctrl+C works.
    if (!ok) selectElementText(passwordRef.current);
  };

  if (created) {
    return (
      <div className="hr-modal-layer">
        <div className="hr-drawer-scrim" aria-hidden="true" />
        <div className="hr-modal" role="dialog" aria-modal="true" aria-labelledby="hr-added-title">
          <div className="hr-modal-header">
            <h2 id="hr-added-title" className="hr-drawer-title">Employee added</h2>
          </div>
          <div className="hr-modal-body">
            <p className="hr-hint">
              {created.full_name || "The employee"} can sign in with {created.email || "their work email"} and this
              temporary password. Share it securely. It won't be shown again.
            </p>
            <div className="hr-password-row">
              <code className="hr-password" ref={passwordRef}>{created.initial_password}</code>
              <button type="button" className="wsk-btn wsk-btn--secondary" onClick={copyPassword}>
                <WsIcon name={copied ? "check" : "report"} size={14} />
                {copied ? "Copied" : "Copy"}
              </button>
            </div>
            {copyFailed && (
              <p className="hr-hint" role="alert">
                This browser blocked copying. The password is selected: press Ctrl+C (Cmd+C on a Mac).
              </p>
            )}
          </div>
          <div className="hr-drawer-footer">
            <span className="hr-footer-note">Changes are logged with your name</span>
            <span className="hr-footer-actions">
              <button type="button" className="wsk-btn wsk-btn--primary" onClick={onClose} autoFocus>Done</button>
            </span>
          </div>
        </div>
      </div>
    );
  }

  const fieldError = (key) => (touched && errors[key] ? <span className="hr-error">{errors[key]}</span> : null);

  return (
    <div className="hr-modal-layer">
      <div className="hr-drawer-scrim" aria-hidden="true" onClick={() => !mutation.isPending && onClose()} />
      <form className="hr-modal" role="dialog" aria-modal="true" aria-labelledby="hr-add-title" onSubmit={submit} noValidate>
        <div className="hr-modal-header">
          <h2 id="hr-add-title" className="hr-drawer-title">Add employee</h2>
          <button type="button" className="hr-icon-btn" aria-label="Close" onClick={onClose} disabled={mutation.isPending}>
            <WsIcon name="close" size={14} strokeWidth={2} />
          </button>
        </div>
        <div className="hr-modal-body">
          <div className="hr-form-row">
            <label className="hr-label" htmlFor="hr-add-name">Full name</label>
            <input id="hr-add-name" ref={firstRef} className={`hr-input ${touched && errors.full_name ? "hr-input--error" : ""}`} value={form.full_name} onChange={set("full_name")} />
            {fieldError("full_name")}
          </div>
          <div className="hr-form-row">
            <label className="hr-label" htmlFor="hr-add-email">Work email</label>
            <input id="hr-add-email" type="email" className={`hr-input ${touched && errors.email ? "hr-input--error" : ""}`} value={form.email} onChange={set("email")} />
            {fieldError("email")}
          </div>
          <div className="hr-form-grid">
            <div className="hr-form-row">
              <label className="hr-label" htmlFor="hr-add-title-input">Job title</label>
              <input id="hr-add-title-input" className={`hr-input ${touched && errors.designation ? "hr-input--error" : ""}`} value={form.designation} onChange={set("designation")} />
              {fieldError("designation")}
            </div>
            <div className="hr-form-row">
              <label className="hr-label" htmlFor="hr-add-role">Role</label>
              <select id="hr-add-role" className="hr-input" value={form.user_type} onChange={set("user_type")}>
                {HR_ASSIGNABLE_ROLES.map((r) => (
                  <option key={r.value} value={r.value}>{r.label}</option>
                ))}
              </select>
            </div>
          </div>
          <div className="hr-form-grid">
            <div className="hr-form-row">
              <label className="hr-label" htmlFor="hr-add-dept">Department</label>
              <select id="hr-add-dept" className="hr-input" value={form.dept_id} onChange={set("dept_id")}>
                <option value="">No department yet</option>
                {departments.map((d) => (
                  <option key={d.dept_id ?? d.id} value={d.dept_id ?? d.id}>{d.name || d.dept_name}</option>
                ))}
              </select>
            </div>
          </div>
          <div className="hr-form-grid">
            <div className="hr-form-row">
              <label className="hr-label" htmlFor="hr-add-start">Start date</label>
              <input id="hr-add-start" type="date" className={`hr-input ${touched && errors.date_of_joining ? "hr-input--error" : ""}`} value={form.date_of_joining} onChange={set("date_of_joining")} />
              {fieldError("date_of_joining")}
            </div>
            <div className="hr-form-row">
              <label className="hr-label" htmlFor="hr-add-phone">Phone <span className="hr-optional">(optional)</span></label>
              <input id="hr-add-phone" className="hr-input" value={form.phone} onChange={set("phone")} />
            </div>
          </div>
          <p className="hr-hint">An employee code and sign-in account are created automatically.</p>
          {mutation.isError && (
            <p className="hr-error" role="alert">{mutation.error?.message || "The employee wasn't added. Try again."}</p>
          )}
        </div>
        <div className="hr-drawer-footer">
          <span className="hr-footer-note">Changes are logged with your name</span>
          <span className="hr-footer-actions">
            <button type="button" className="wsk-btn wsk-btn--ghost" onClick={onClose} disabled={mutation.isPending}>Cancel</button>
            <button type="submit" className="wsk-btn wsk-btn--primary" disabled={mutation.isPending}>
              {mutation.isPending ? "Adding…" : "Add employee"}
            </button>
          </span>
        </div>
      </form>
    </div>
  );
}
