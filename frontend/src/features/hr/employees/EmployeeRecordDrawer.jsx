import React, { useEffect, useRef, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { getEmployee, updateEmployee } from "../../../api/employeesApi.js";
import { Avatar, ErrorState, SkeletonRows, StatusBadge, WsIcon } from "../../projects/ws/WsUi.jsx";

function formatDate(value) {
  if (!value) return "—";
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return String(value);
  return d.toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" });
}

function toInputDate(value) {
  if (!value) return "";
  return String(value).split("T")[0];
}

/**
 * Employee record drawer (artboard H-Edit).
 * Allows HR and Admin to update full name, email, phone, job title,
 * department, start date, and employment status after creation (US-04 / D-07).
 */
export default function EmployeeRecordDrawer({ employeeId, departments = [], onClose }) {
  const closeRef = useRef(null);

  const detail = useQuery({
    queryKey: ["employees", "detail", employeeId],
    queryFn: () => getEmployee(employeeId),
  });

  const emp = detail.data;

  useEffect(() => {
    closeRef.current?.focus();
    const onKey = (e) => {
      if (e.key === "Escape") onClose();
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [onClose]);

  return (
    <div className="hr-drawer-layer">
      <div className="hr-drawer-scrim" onClick={onClose} aria-hidden="true" />
      <aside className="hr-drawer" role="dialog" aria-modal="true" aria-labelledby="hr-drawer-title">
        <div className="hr-drawer-header">
          {emp ? <Avatar name={emp.full_name} size={40} /> : <span className="hr-drawer-avatar-placeholder" />}
          <div className="hr-drawer-heading">
            <h2 id="hr-drawer-title" className="hr-drawer-title">{emp?.full_name || "Employee record"}</h2>
            {emp && (
              <span className="hr-drawer-sub">
                {emp.emp_code} · since {formatDate(emp.date_of_joining)}
              </span>
            )}
          </div>
          <button ref={closeRef} type="button" className="hr-icon-btn" aria-label="Close" onClick={onClose}>
            <WsIcon name="close" size={14} strokeWidth={2} />
          </button>
        </div>

        {detail.isLoading && (
          <div className="hr-drawer-body">
            <SkeletonRows rows={5} label="Loading record" />
          </div>
        )}
        {detail.isError && (
          <div className="hr-drawer-body">
            <ErrorState title="This record didn't load" message={detail.error?.message} onRetry={() => detail.refetch()} />
          </div>
        )}
        {emp && (
          <EmployeeRecordForm
            key={`${emp.emp_id}-${emp.full_name}-${emp.email}-${emp.phone || ""}-${emp.designation || ""}-${emp.dept_id || ""}-${emp.status}`}
            emp={emp}
            employeeId={employeeId}
            departments={departments}
            onClose={onClose}
          />
        )}
      </aside>
    </div>
  );
}

function EmployeeRecordForm({ emp, employeeId, departments, onClose }) {
  const queryClient = useQueryClient();
  const [form, setForm] = useState(() => ({
    full_name: emp.full_name || "",
    email: emp.email || "",
    phone: emp.phone || "",
    designation: emp.designation || "",
    dept_id: emp.dept_id ? String(emp.dept_id) : "",
    date_of_joining: toInputDate(emp.date_of_joining),
    status: emp.status || "ACTIVE",
  }));
  const [validationError, setValidationError] = useState("");
  const [savedNotice, setSavedNotice] = useState(false);

  const mutation = useMutation({
    mutationFn: (payload) => updateEmployee(employeeId, payload),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["employees"] });
      setSavedNotice(true);
    },
  });

  const currentStatus = emp?.status || "";
  const isDirty = (
    form.full_name.trim() !== (emp.full_name || "") ||
    form.email.trim().toLowerCase() !== (emp.email || "").toLowerCase() ||
    form.phone.trim() !== (emp.phone || "") ||
    form.designation.trim() !== (emp.designation || "") ||
    form.dept_id !== (emp.dept_id ? String(emp.dept_id) : "") ||
    form.date_of_joining !== toInputDate(emp.date_of_joining) ||
    form.status !== (emp.status || "ACTIVE")
  );

  const setField = (key) => (e) => {
    setSavedNotice(false);
    setValidationError("");
    setForm((prev) => ({ ...prev, [key]: e.target.value }));
  };

  const handleSave = (e) => {
    e?.preventDefault?.();
    if (!isDirty || mutation.isPending) return;
    if (form.full_name.trim().length < 2) {
      setValidationError("Full name must be at least 2 characters.");
      return;
    }
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(form.email.trim())) {
      setValidationError("Enter a valid corporate email address.");
      return;
    }
    if (form.designation.trim().length < 2) {
      setValidationError("Job title / designation must be at least 2 characters.");
      return;
    }

    const payload = {
      full_name: form.full_name.trim(),
      email: form.email.trim().toLowerCase(),
      phone: form.phone.trim() || null,
      designation: form.designation.trim(),
      dept_id: form.dept_id ? Number(form.dept_id) : null,
      status: form.status,
    };
    if (form.date_of_joining) {
      payload.date_of_joining = form.date_of_joining;
    }
    mutation.mutate(payload);
  };

  return (
    <form onSubmit={handleSave} style={{ display: "contents" }}>
      <div className="hr-drawer-body">
        <div className="hr-field-edit" style={{ marginBottom: 8 }}>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
            <span className="hr-label">Employee Code: {emp.emp_code}</span>
            <StatusBadge status={currentStatus} />
          </div>
        </div>

        <div className="hr-field-edit">
          <label htmlFor="hr-edit-full-name" className="hr-label">Full name</label>
          <input
            id="hr-edit-full-name"
            type="text"
            className="hr-input"
            value={form.full_name}
            onChange={setField("full_name")}
            disabled={mutation.isPending}
            required
          />
        </div>

        <div className="hr-field-edit">
          <label htmlFor="hr-edit-email" className="hr-label">Work email</label>
          <input
            id="hr-edit-email"
            type="email"
            className="hr-input"
            value={form.email}
            onChange={setField("email")}
            disabled={mutation.isPending}
            required
          />
        </div>

        <div className="hr-field-edit">
          <label htmlFor="hr-edit-phone" className="hr-label">Phone</label>
          <input
            id="hr-edit-phone"
            type="text"
            className="hr-input"
            placeholder="+91 98765 43210"
            value={form.phone}
            onChange={setField("phone")}
            disabled={mutation.isPending}
          />
        </div>

        <div className="hr-field-edit">
          <label htmlFor="hr-edit-designation" className="hr-label">Job title / Designation</label>
          <input
            id="hr-edit-designation"
            type="text"
            className="hr-input"
            value={form.designation}
            onChange={setField("designation")}
            disabled={mutation.isPending}
            required
          />
        </div>

        <div className="hr-field-edit">
          <label htmlFor="hr-edit-dept" className="hr-label">Department</label>
          <select
            id="hr-edit-dept"
            className="hr-input"
            value={form.dept_id}
            onChange={setField("dept_id")}
            disabled={mutation.isPending}
          >
            <option value="">No department</option>
            {departments.map((d) => (
              <option key={d.dept_id} value={String(d.dept_id)}>
                {d.name}
              </option>
            ))}
          </select>
        </div>

        <div className="hr-field-edit">
          <label htmlFor="hr-edit-doj" className="hr-label">Date of joining</label>
          <input
            id="hr-edit-doj"
            type="date"
            className="hr-input"
            value={form.date_of_joining}
            onChange={setField("date_of_joining")}
            disabled={mutation.isPending}
          />
        </div>

        <div className="hr-field-edit">
          <label htmlFor="hr-status-select" className="hr-label">Employment status</label>
          <select
            id="hr-status-select"
            className="hr-input"
            value={form.status}
            onChange={setField("status")}
            disabled={mutation.isPending}
          >
            <option value="ACTIVE">Active</option>
            <option value="INACTIVE">Inactive</option>
          </select>
          <span className="hr-hint">
            {form.status === "INACTIVE"
              ? "Inactive people can't sign in. Their work and history stay."
              : "Active people can sign in with their own account."}
          </span>
        </div>

        {(validationError || mutation.isError) && (
          <span className="hr-error" role="alert">
            {validationError || mutation.error?.message || "Failed to update employee record."}
          </span>
        )}
        {savedNotice && !isDirty && (
          <span className="hr-success" role="status">Employee record updated.</span>
        )}
      </div>

      <div className="hr-drawer-footer">
        <span className="hr-footer-note">Changes are logged with your name</span>
        <span className="hr-footer-actions">
          <button type="button" className="wsk-btn wsk-btn--ghost" onClick={onClose}>
            Close
          </button>
          <button
            type="submit"
            className="wsk-btn wsk-btn--primary"
            disabled={!isDirty || mutation.isPending}
          >
            {mutation.isPending ? "Saving…" : "Save changes"}
          </button>
        </span>
      </div>
    </form>
  );
}
