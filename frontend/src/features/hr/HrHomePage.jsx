import React, { useMemo } from "react";
import { useQueries, useQuery } from "@tanstack/react-query";
import { useNavigate } from "react-router-dom";
import { useAuth } from "../../context/AuthContext.jsx";
import { normalizeRole } from "../../auth/session.js";
import { countEmployees } from "../../api/employeesApi.js";
import { getDepartments } from "../../api/teamApi.js";
import { getMyProfile, getSkillRequestQueue } from "../../api/profileApi.js";
import { describeChange, formatSkillDate } from "../skills/skillRequestUtils.js";
import { KpiTile, NoPermission, ErrorState, SkeletonRows, WsIcon } from "../projects/ws/WsUi.jsx";
import "./hrHome.css";

function greeting(date = new Date()) {
  const h = date.getHours();
  if (h < 12) return "Good morning";
  if (h < 18) return "Good afternoon";
  return "Good evening";
}

/**
 * HR home (artboard App-HR). Route: /dashboard when role is HR (wired by Person A).
 * Every number comes from the API; tiles the API can't back are left out.
 */
export default function HrHomePage() {
  const navigate = useNavigate();
  const { user, role } = useAuth();
  const currentRole = normalizeRole(role || user?.user_type || user?.role || "");
  const isAuthorized = currentRole === "HR" || currentRole === "ADMIN" || currentRole === "SYSTEM_ADMIN";

  const profile = useQuery({ queryKey: ["profile", "me"], queryFn: getMyProfile, enabled: isAuthorized, retry: false });
  const active = useQuery({ queryKey: ["employees", "count", "ACTIVE"], queryFn: () => countEmployees({ status: "ACTIVE" }), enabled: isAuthorized });
  const inactive = useQuery({ queryKey: ["employees", "count", "INACTIVE"], queryFn: () => countEmployees({ status: "INACTIVE" }), enabled: isAuthorized });
  const depts = useQuery({ queryKey: ["departments", "all"], queryFn: getDepartments, enabled: isAuthorized });
  const skills = useQuery({
    queryKey: ["skill-requests", "queue", { status: "PENDING", page: 1, limit: 3 }],
    queryFn: () => getSkillRequestQueue({ status: "PENDING", page: 1, limit: 3 }),
    enabled: isAuthorized,
  });

  const departments = useMemo(() => {
    const raw = depts.data;
    const list = Array.isArray(raw) ? raw : Array.isArray(raw?.items) ? raw.items : [];
    // dept_id 0 asks the API for people with no department, so the rows add up
    // to the active total (R2-16/R2-17). The row only shows when it isn't empty.
    return list.length ? [...list, { dept_id: 0, name: "No department", unassigned: true }] : list;
  }, [depts.data]);

  const realDepartmentCount = departments.filter((d) => !d.unassigned).length;

  const headcounts = useQueries({
    queries: departments.map((d) => {
      const id = d.dept_id ?? d.id;
      return {
        queryKey: ["employees", "count", "ACTIVE", "dept", id],
        queryFn: () => countEmployees({ status: "ACTIVE", deptId: id }),
        enabled: isAuthorized,
      };
    }),
  });

  const skillItems = Array.isArray(skills.data?.items) ? skills.data.items : Array.isArray(skills.data) ? skills.data : [];
  const pendingSkills = skills.data?.total ?? skillItems.length;
  const maxHead = Math.max(1, ...headcounts.map((q) => q.data || 0));
  const name = profile.data?.full_name ? profile.data.full_name.split(" ")[0] : "";

  if (!isAuthorized) {
    return (
      <div className="hr-home-page">
        <NoPermission title="This home is for HR">
          Your role ({role || user?.user_type || "User"}) has its own home page. People records, teams and leave
          policies are managed by HR.
        </NoPermission>
      </div>
    );
  }

  const fmt = (q) => (q.isLoading ? "…" : q.isError ? "—" : q.data);

  return (
    <div className="hr-home-page">
      <header className="hr-home-header">
        <h1 className="hr-home-title">{greeting()}{name ? `, ${name}` : ""}</h1>
        <p className="hr-home-sub">
          {active.isSuccess && depts.isSuccess
            ? `${active.data} active ${active.data === 1 ? "person" : "people"} across ${realDepartmentCount} department${realDepartmentCount === 1 ? "" : "s"}.`
            : "People, teams and leave policy for the organisation."}
        </p>
      </header>

      <div className="hr-home-kpis">
        <KpiTile label="Active people" value={fmt(active)} context="Can sign in and be assigned work" onClick={() => navigate("/hr/employees")} />
        <KpiTile label="Inactive records" value={fmt(inactive)} context="Kept for history, can't sign in" onClick={() => navigate("/hr/employees")} />
        <KpiTile label="Departments" value={depts.isLoading ? "…" : depts.isError ? "—" : realDepartmentCount} context="With their teams and leads" onClick={() => navigate("/hr/teams")} />
        <KpiTile label="Skill proposals" value={fmt({ ...skills, data: pendingSkills })} context="Waiting for a decision" onClick={() => navigate("/skill-requests")} />
      </div>

      <div className="hr-home-grid">
        <section className="hr-home-card" aria-labelledby="hr-needs-title">
          <div className="hr-home-card-head">
            <h2 id="hr-needs-title" className="hr-home-card-title">Needs you</h2>
            <button type="button" className="hr-link" onClick={() => navigate("/skill-requests")}>All proposals</button>
          </div>
          {skills.isLoading && <SkeletonRows rows={3} label="Loading proposals" />}
          {skills.isError && <ErrorState title="Proposals didn't load" message={skills.error?.message} onRetry={() => skills.refetch()} />}
          {skills.isSuccess && skillItems.length === 0 && (
            <p className="hr-home-empty">
              Nothing waiting. Skill proposals from employees appear here for review.
            </p>
          )}
          {skillItems.map((req) => (
            <button key={req.request_id} type="button" className="hr-needs-row" onClick={() => navigate("/skill-requests")}>
              <span className="hr-needs-text">
                <span className="hr-needs-main">{req.employee_name || `Employee #${req.emp_id}`} proposed a skills change</span>
                <span className="hr-needs-meta">{describeChange(req)} · sent {formatSkillDate(req.created_at)}</span>
              </span>
              <span className="hr-needs-cta">Review</span>
            </button>
          ))}
          <button type="button" className="hr-needs-row" onClick={() => navigate("/hr/leave-policies")}>
            <span className="hr-needs-text">
              <span className="hr-needs-main">Leave policies</span>
              <span className="hr-needs-meta">Quotas and rules applied to everyone's leave balance</span>
            </span>
            <span className="hr-needs-cta">Open</span>
          </button>
        </section>

        <section className="hr-home-card" aria-labelledby="hr-head-title">
          <div className="hr-home-card-head">
            <h2 id="hr-head-title" className="hr-home-card-title">Headcount by department</h2>
            <WsIcon name="people" size={16} />
          </div>
          {depts.isLoading && <SkeletonRows rows={3} label="Loading departments" />}
          {depts.isError && <ErrorState title="Departments didn't load" message={depts.error?.message} onRetry={() => depts.refetch()} />}
          {depts.isSuccess && departments.length === 0 && (
            <p className="hr-home-empty">No departments yet. Create one in Departments and teams.</p>
          )}
          <ul className="hr-head-list">
            {departments.map((d, i) => {
              const q = headcounts[i];
              const n = q?.data ?? 0;
              if (d.unassigned && !n) return null;
              return (
                <li key={d.dept_id ?? d.id} className="hr-head-row">
                  <span className="hr-head-label">
                    <span>{d.name || d.dept_name}</span>
                    <span className="hr-head-value">{q?.isLoading ? "…" : q?.isError ? "—" : n}</span>
                  </span>
                  <span className="hr-head-track" aria-hidden="true">
                    <span className="hr-head-fill" style={{ width: `${Math.round((n / maxHead) * 100)}%` }} />
                  </span>
                </li>
              );
            })}
          </ul>
          <span className="hr-home-caption">Active people only.</span>
        </section>
      </div>
    </div>
  );
}
