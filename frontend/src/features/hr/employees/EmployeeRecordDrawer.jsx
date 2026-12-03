import React, { useEffect, useRef, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { getEmployee, updateEmployee, updateEmployeeStatus } from "../../../api/employeesApi.js";
import { getDepartments } from "../../../api/teamApi.js";
import { Avatar, ErrorState, SkeletonRows, StatusBadge, WsIcon } from "../../projects/ws/WsUi.jsx";

function formatDate(value) {
  if (!value) return "—";
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return String(value);
  return d.toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" });
}

/**
 * Employee record drawer (artboard H-Edit). HR can edit name, phone, job title,
 * department and employment status (G-13).
 */
export default function EmployeeRecordDrawer({ employeeId, onClose }) {
  const queryClient = useQueryClient();
  const closeRef = useRef(null);
  const [nextStatus, setNextStatus] = useState("");
  const [edits, setEdits] = useState({});

  const detail = useQuery({
    queryKey: ["employees", "detail", employeeId],
    queryFn: () => getEmployee(employeeId),
  });

  const emp = detail.data;
  const currentStatus = emp?.status || "";
  const pendingStatus = nextStatus || currentStatus;

  const departments = useQuery({ queryKey: ["departments", "options"], queryFn: getDepartments });
  const deptList = Array.isArray(departments.data) ? departments.data : departments.data?.items || [];

  const fieldValue = (key, fallback) => (edits[key] !== undefined ? edits[key] : fallback ?? "");
  const detailsDirty = Object.keys(edits).length > 0;
  const detailsMutation = useMutation({
    mutationFn: (patch) => updateEmployee(employeeId, patch),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["employees"] });
      setEdits({});
    },
  });
  const saveDetails = () => {
    const patch = {};
    if (edits.full_name !== undefined) patch.full_name = edits.full_name;
    if (edits.phone !== undefined) patch.phone = edits.phone;
    if (edits.designation !== undefined) patch.designation = edits.designation;
    if (edits.dept_id !== undefined) patch.dept_id = Number(edits.dept_id) || 0;
    detailsMutation.mutate(patch);
  };

  const mutation = useMutation({
    mutationFn: (status) => updateEmployeeStatus(employeeId, status),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["employees"] });
      setNextStatus("");
    },
  });

  useEffect(() => {
    closeRef.current?.focus();
    const onKey = (e) => {
      if (e.key === "Escape") onClose();
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [onClose]);

  const isDirty = Boolean(nextStatus) && nextStatus !== currentStatus;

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

        <div className="hr-drawer-body">
          {detail.isLoading && <SkeletonRows rows={5} label="Loading record" />}
          {detail.isError && (
            <ErrorState title="This record didn't load" message={detail.error?.message} onRetry={() => detail.refetch()} />
          )}
          {emp && (
            <>
              <dl className="hr-fields">
                <dt>Work email</dt>
                <dd>{emp.email}</dd>
                <dt>Started</dt>
                <dd>{formatDate(emp.date_of_joining)}</dd>
                <dt>Current status</dt>
                <dd><StatusBadge status={currentStatus} /></dd>
              </dl>

              <div className="hr-field-edit">
                <label htmlFor="hr-name" className="hr-label">Full name</label>
                <input id="hr-name" className="hr-input" value={fieldValue("full_name", emp.full_name)}
                  onChange={(e) => setEdits((p) => ({ ...p, full_name: e.target.value }))} />
                <label htmlFor="hr-phone" className="hr-label">Phone</label>
                <input id="hr-phone" className="hr-input" value={fieldValue("phone", emp.phone)}
                  onChange={(e) => setEdits((p) => ({ ...p, phone: e.target.value }))} />
                <label htmlFor="hr-title" className="hr-label">Job title</label>
                <input id="hr-title" className="hr-input" value={fieldValue("designation", emp.designation)}
                  onChange={(e) => setEdits((p) => ({ ...p, designation: e.target.value }))} />
                <label htmlFor="hr-dept" className="hr-label">Department</label>
                <select id="hr-dept" className="hr-input" value={fieldValue("dept_id", emp.dept_id ?? 0)}
                  onChange={(e) => setEdits((p) => ({ ...p, dept_id: e.target.value }))}>
                  <option value={0}>No department</option>
                  {deptList.map((d) => (
                    <option key={d.dept_id} value={d.dept_id}>{d.name}</option>
                  ))}
                </select>
                {detailsMutation.isError && (
                  <span className="hr-error" role="alert">
                    {detailsMutation.error?.message || "The details didn't save. Try again."}
                  </span>
                )}
                {detailsMutation.isSuccess && !detailsDirty && <span className="hr-success" role="status">Details saved.</span>}
                <button type="button" className="wsk-btn wsk-btn--primary" disabled={!detailsDirty || detailsMutation.isPending} onClick={saveDetails}>
                  {detailsMutation.isPending ? "Saving…" : "Save details"}
                </button>
              </div>

              <div className="hr-field-edit">
                <label htmlFor="hr-status-select" className="hr-label">Employment status</label>
                <select
                  id="hr-status-select"
                  className="hr-input"
                  value={pendingStatus}
                  onChange={(e) => setNextStatus(e.target.value)}
                  disabled={mutation.isPending}
                >
                  <option value="ACTIVE">Active</option>
                  <option value="INACTIVE">Inactive</option>
                </select>
                <span className="hr-hint">
                  {pendingStatus === "INACTIVE"
                    ? "Inactive people can't sign in. Their work and history stay."
                    : "Active people can sign in with their own account."}
                </span>
                {mutation.isError && (
                  <span className="hr-error" role="alert">
                    {mutation.error?.message || "The status didn't change. Try again."}
                  </span>
                )}
                {mutation.isSuccess && !isDirty && (
                  <span className="hr-success" role="status">Status saved.</span>
                )}
              </div>

              <p className="hr-note">Work email and start date are set at onboarding and can't be edited here.</p>
            </>
          )}
        </div>

        <div className="hr-drawer-footer">
          <span className="hr-footer-note">Changes are logged with your name</span>
          <span className="hr-footer-actions">
            <button type="button" className="wsk-btn wsk-btn--ghost" onClick={onClose}>
              Close
            </button>
            <button
              type="button"
              className="wsk-btn wsk-btn--primary"
              disabled={!isDirty || mutation.isPending}
              onClick={() => mutation.mutate(nextStatus)}
            >
              {mutation.isPending ? "Saving…" : "Save status"}
            </button>
          </span>
        </div>
      </aside>
    </div>
  );
}
