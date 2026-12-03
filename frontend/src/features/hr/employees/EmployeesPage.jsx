import React, { useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { useAuth } from "../../../context/AuthContext.jsx";
import { normalizeRole } from "../../../auth/session.js";
import { listEmployees } from "../../../api/employeesApi.js";
import { getDepartments } from "../../../api/teamApi.js";
import {
  PageHeader,
  StatusBadge,
  NoPermission,
  EmptyState,
  ErrorState,
  SkeletonRows,
  Avatar,
  WsIcon,
} from "../../projects/ws/WsUi.jsx";
import EmployeeRecordDrawer from "./EmployeeRecordDrawer.jsx";
import AddEmployeeModal from "./AddEmployeeModal.jsx";
import "./employees.css";

const PAGE_SIZE = 20;
const STATUS_FILTERS = [
  { value: "", label: "Any status" },
  { value: "ACTIVE", label: "Active" },
  { value: "INACTIVE", label: "Inactive" },
];

function formatDate(value) {
  if (!value) return "—";
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return String(value);
  return d.toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" });
}

/**
 * Employee records (US-04), artboard H-Employees.
 * Route: /hr/employees (wired by Person A). Roles: HR, Admin, System Admin.
 */
export default function EmployeesPage() {
  const { user, role } = useAuth();
  const currentRole = normalizeRole(role || user?.user_type || user?.role || "");
  const isAuthorized = currentRole === "HR" || currentRole === "ADMIN" || currentRole === "SYSTEM_ADMIN";

  const [search, setSearch] = useState("");
  const [deptId, setDeptId] = useState("");
  const [status, setStatus] = useState("");
  const [page, setPage] = useState(1);
  const [selectedId, setSelectedId] = useState(null);
  const [isAddOpen, setIsAddOpen] = useState(false);

  const deptQuery = useQuery({
    queryKey: ["departments", "all"],
    queryFn: getDepartments,
    enabled: isAuthorized,
  });
  const departments = useMemo(() => {
    const raw = deptQuery.data;
    if (Array.isArray(raw)) return raw;
    if (Array.isArray(raw?.items)) return raw.items;
    return [];
  }, [deptQuery.data]);

  const listQuery = useQuery({
    queryKey: ["employees", "list", { search, deptId, status, page }],
    queryFn: () => listEmployees({ skip: (page - 1) * PAGE_SIZE, limit: PAGE_SIZE, search, deptId, status }),
    enabled: isAuthorized,
    placeholderData: (prev) => prev,
  });

  const items = listQuery.data?.items || [];
  const total = listQuery.data?.total ?? 0;
  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));
  const hasFilters = Boolean(search.trim() || deptId || status);

  const resetPage = (setter) => (value) => {
    setter(value);
    setPage(1);
  };

  if (!isAuthorized) {
    return (
      <div className="hr-employees-page">
        <NoPermission title="Employee records are for HR">
          Your role ({role || user?.user_type || "User"}) can't open employee records. HR keeps people data
          private; ask your HR team if a record needs correcting.
        </NoPermission>
      </div>
    );
  }

  return (
    <div className="hr-employees-page">
      <PageHeader
        eyebrow="People"
        title="Employees"
        description={
          listQuery.isSuccess
            ? `Showing ${items.length} of ${total}. Records are HR-only; managers see names and roles.`
            : "Records are HR-only; managers see names and roles."
        }
        actions={
          <button type="button" className="wsk-btn wsk-btn--primary" onClick={() => setIsAddOpen(true)}>
            <WsIcon name="plus" size={14} strokeWidth={2} />
            Add employee
          </button>
        }
      />

      <div className="hr-filter-bar" role="search">
        <label className="hr-search">
          <WsIcon name="search" size={14} />
          <span className="hr-visually-hidden">Search employees</span>
          <input
            type="search"
            value={search}
            placeholder="Name, email or employee code"
            onChange={(e) => resetPage(setSearch)(e.target.value)}
          />
        </label>
        <label className="hr-select">
          <span className="hr-visually-hidden">Department</span>
          <select value={deptId} onChange={(e) => resetPage(setDeptId)(e.target.value)} disabled={deptQuery.isLoading}>
            <option value="">All departments</option>
            {departments.map((d) => (
              <option key={d.dept_id ?? d.id} value={d.dept_id ?? d.id}>
                {d.name || d.dept_name}
              </option>
            ))}
          </select>
        </label>
        <div className="hr-chip-group" role="group" aria-label="Status">
          {STATUS_FILTERS.map((f) => (
            <button
              key={f.value || "any"}
              type="button"
              className={`hr-chip ${status === f.value ? "hr-chip--on" : ""}`}
              aria-pressed={status === f.value}
              onClick={() => resetPage(setStatus)(f.value)}
            >
              {f.label}
            </button>
          ))}
        </div>
        {hasFilters && (
          <button
            type="button"
            className="wsk-btn wsk-btn--ghost"
            onClick={() => {
              setSearch("");
              setDeptId("");
              setStatus("");
              setPage(1);
            }}
          >
            Clear filters
          </button>
        )}
      </div>

      {listQuery.isError ? (
        <ErrorState title="Employee records didn't load" message={listQuery.error?.message} onRetry={() => listQuery.refetch()} />
      ) : (
        <div className="hr-table-card">
          <table className="hr-table">
            <thead>
              <tr>
                <th scope="col">Name</th>
                <th scope="col">Role</th>
                <th scope="col">Department</th>
                <th scope="col">Started</th>
                <th scope="col">Status</th>
              </tr>
            </thead>
            <tbody>
              {items.map((emp) => (
                <tr
                  key={emp.emp_id}
                  className={selectedId === emp.emp_id ? "hr-row--selected" : ""}
                  tabIndex={0}
                  onClick={() => setSelectedId(emp.emp_id)}
                  onKeyDown={(e) => {
                    if (e.key === "Enter" || e.key === " ") {
                      e.preventDefault();
                      setSelectedId(emp.emp_id);
                    }
                  }}
                  aria-label={`Open record for ${emp.full_name}`}
                >
                  <td>
                    <span className="hr-person">
                      <Avatar name={emp.full_name} size={26} />
                      <span className="hr-person-text">
                        <span className="hr-person-name">{emp.full_name}</span>
                        <span className="hr-person-email">{emp.email}</span>
                      </span>
                    </span>
                  </td>
                  <td>
                    <span className="hr-person-text">
                      <span>{emp.designation || "—"}</span>
                      <span className="hr-code">{emp.emp_code}</span>
                    </span>
                  </td>
                  <td>{emp.department_name || "—"}</td>
                  <td className="hr-date">{formatDate(emp.date_of_joining)}</td>
                  <td>
                    <StatusBadge status={emp.status} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>

          {listQuery.isLoading && <SkeletonRows rows={6} label="Loading employees" />}

          {listQuery.isSuccess && items.length === 0 && (
            <EmptyState icon="people" title={hasFilters ? "No one matches these filters" : "No employee records yet"}>
              {hasFilters
                ? "Try a different name or department, or clear the filters to see everyone."
                : "Add the first employee to start the directory. Their sign-in account is created at the same time."}
            </EmptyState>
          )}

          {total > PAGE_SIZE && (
            <div className="hr-pagination">
              <span className="hr-pagination-text">
                Page {page} of {totalPages}
                {listQuery.isFetching && !listQuery.isLoading ? " · refreshing" : ""}
              </span>
              <span className="hr-pagination-actions">
                <button type="button" className="wsk-btn wsk-btn--secondary" disabled={page <= 1} onClick={() => setPage((p) => p - 1)}>
                  Previous
                </button>
                <button type="button" className="wsk-btn wsk-btn--secondary" disabled={page >= totalPages} onClick={() => setPage((p) => p + 1)}>
                  Next
                </button>
              </span>
            </div>
          )}
        </div>
      )}

      {selectedId !== null && (
        <EmployeeRecordDrawer
          employeeId={selectedId}
          departments={departments}
          onClose={() => setSelectedId(null)}
        />
      )}
      {isAddOpen && <AddEmployeeModal departments={departments} onClose={() => setIsAddOpen(false)} />}
    </div>
  );
}
