import React, { useMemo } from "react";
import { useQueries, useQuery } from "@tanstack/react-query";
import { useNavigate } from "react-router-dom";
import { useAuth } from "../../context/AuthContext.jsx";
import { normalizeRole } from "../../auth/session.js";
import { listProjects, getProjectDashboard } from "../../api/projectsApi.js";
import { getMyProfile } from "../../api/profileApi.js";
import { KpiTile, NoPermission, ErrorState, EmptyState, SkeletonRows, StatusBadge, WsIcon } from "../projects/ws/WsUi.jsx";
import "./pmHome.css";

const MAX_DASHBOARDS = 6;

function greeting(date = new Date()) {
  const h = date.getHours();
  if (h < 12) return "Good morning";
  if (h < 18) return "Good afternoon";
  return "Good evening";
}

function formatDate(value) {
  if (!value) return "";
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return String(value);
  return d.toLocaleDateString(undefined, { day: "numeric", month: "short" });
}

/**
 * PM home (artboard App-PM). Route: /dashboard when role is PM (wired by Person A).
 * Shows the PM's own projects and risk counts from the project dashboard API.
 */
export default function PmHomePage() {
  const navigate = useNavigate();
  const { user, role } = useAuth();
  const currentRole = normalizeRole(role || user?.user_type || user?.role || "");
  const isAuthorized = currentRole === "PM" || currentRole === "ADMIN";

  const profile = useQuery({ queryKey: ["profile", "me"], queryFn: getMyProfile, enabled: isAuthorized, retry: false });
  const projectsQuery = useQuery({
    queryKey: ["projects", "list", { skip: 0, limit: 50 }],
    queryFn: () => listProjects({ skip: 0, limit: 50 }),
    enabled: isAuthorized,
  });

  const projects = useMemo(() => projectsQuery.data?.projects || [], [projectsQuery.data]);
  const active = useMemo(() => projects.filter((p) => String(p.status).toUpperCase() === "ACTIVE"), [projects]);
  const tracked = active.slice(0, MAX_DASHBOARDS);

  const dashboards = useQueries({
    queries: tracked.map((p) => ({
      queryKey: ["projects", p.project_id, "dashboard"],
      queryFn: () => getProjectDashboard(p.project_id),
      enabled: isAuthorized,
    })),
  });

  const loaded = dashboards.filter((q) => q.isSuccess).map((q) => q.data);
  const sum = (key) => loaded.reduce((acc, d) => acc + (Number(d?.[key]) || 0), 0);
  const dashLoading = dashboards.some((q) => q.isLoading);
  const kpi = (key) => (dashLoading ? "…" : sum(key));

  const needs = [];
  tracked.forEach((p, i) => {
    const d = dashboards[i]?.data;
    if (!d) return;
    if (d.blocked_tasks_count > 0) needs.push({ key: `b-${p.project_id}`, title: `${d.blocked_tasks_count} blocked task${d.blocked_tasks_count === 1 ? "" : "s"} in ${p.name}`, why: "Blocked work needs someone to clear the reason.", cta: "See risk" });
    if (d.overdue_tasks_count > 0) needs.push({ key: `o-${p.project_id}`, title: `${d.overdue_tasks_count} overdue task${d.overdue_tasks_count === 1 ? "" : "s"} in ${p.name}`, why: "Past their due date and not done.", cta: "See risk" });
    if (d.at_risk_milestones_count > 0) needs.push({ key: `m-${p.project_id}`, title: `${d.at_risk_milestones_count} milestone${d.at_risk_milestones_count === 1 ? "" : "s"} at risk in ${p.name}`, why: "Open tasks remain close to the target date.", cta: "See risk" });
    if (d.repeatedly_rejected_count > 0) needs.push({ key: `r-${p.project_id}`, title: `${d.repeatedly_rejected_count} task${d.repeatedly_rejected_count === 1 ? "" : "s"} rejected ${d.rejection_threshold}+ times in ${p.name}`, why: "A pattern worth a conversation with the Team Lead.", cta: "See risk" });
  });

  if (!isAuthorized) {
    return (
      <div className="pm-home-page">
        <NoPermission title="This home is for Project Managers">
          Your role ({role || user?.user_type || "User"}) has its own home page. Project plans, staffing and risk are
          managed by each project's PM.
        </NoPermission>
      </div>
    );
  }

  const name = profile.data?.full_name ? profile.data.full_name.split(" ")[0] : "";

  return (
    <div className="pm-home-page">
      <header className="pm-home-header">
        <div className="pm-home-header-text">
          <h1 className="pm-home-title">{greeting()}{name ? `, ${name}` : ""}</h1>
          <p className="pm-home-sub">
            {projectsQuery.isSuccess
              ? `${active.length} active project${active.length === 1 ? "" : "s"} of ${projects.length} you manage.`
              : "Your projects, their milestones and risk."}
          </p>
        </div>
        <button type="button" className="wsk-btn wsk-btn--secondary" onClick={() => navigate("/projects")}>
          All projects
        </button>
      </header>

      <div className="pm-home-kpis">
        <KpiTile label="Active projects" value={projectsQuery.isLoading ? "…" : active.length} context={`${projects.length} in total`} onClick={() => navigate("/projects")} />
        <KpiTile label="Overdue tasks" value={kpi("overdue_tasks_count")} context="Across active projects" onClick={() => navigate("/pm/risk-dashboard")} />
        <KpiTile label="Blocked tasks" value={kpi("blocked_tasks_count")} context="Each has a reason on record" onClick={() => navigate("/pm/risk-dashboard")} />
        <KpiTile label="Milestones at risk" value={kpi("at_risk_milestones_count")} context="Open work near the target date" onClick={() => navigate("/pm/risk-dashboard")} />
      </div>

      {projectsQuery.isError && (
        <ErrorState title="Your projects didn't load" message={projectsQuery.error?.message} onRetry={() => projectsQuery.refetch()} />
      )}
      {projectsQuery.isLoading && <SkeletonRows rows={4} label="Loading projects" />}
      {projectsQuery.isSuccess && projects.length === 0 && (
        <EmptyState icon="planned" title="No projects yet" actions={
          <button type="button" className="wsk-btn wsk-btn--primary" onClick={() => navigate("/projects?create=1")}>Create a project</button>
        }>
          Projects you manage appear here with their progress and risk.
        </EmptyState>
      )}

      {active.length > 0 && (
        <div className="pm-home-cards">
          {tracked.map((p, i) => {
            const q = dashboards[i];
            const d = q?.data;
            const pct = Math.max(0, Math.min(100, Number(d?.completion_pct) || 0));
            const next = d?.upcoming_milestones?.[0];
            const flagged = d && (d.at_risk_milestones_count > 0 || d.blocked_tasks_count > 0);
            return (
              <button key={p.project_id} type="button" className="pm-home-card" onClick={() => navigate(`/projects/${p.project_id}`)}>
                <span className="pm-home-card-top">
                  <span className="pm-home-card-name">{p.name}</span>
                  <StatusBadge status={p.status} />
                </span>
                <span className="pm-home-code">{p.project_code}</span>
                <span className="pm-home-progress">
                  <span className="pm-home-track" aria-hidden="true"><span className="pm-home-fill" style={{ width: `${pct}%` }} /></span>
                  <span className="pm-home-pct">{q?.isLoading ? "…" : `${pct}%`}</span>
                </span>
                <span className="pm-home-card-foot">
                  <span>{next ? `Next: ${next.title}, ${formatDate(next.target_date)}` : q?.isError ? "Risk data didn't load" : "No upcoming milestones"}</span>
                  {flagged && (
                    <span className="pm-home-flag"><WsIcon name="alert" size={13} /> Needs attention</span>
                  )}
                </span>
              </button>
            );
          })}
        </div>
      )}

      {active.length > 0 && (
        <section className="pm-home-needs" aria-labelledby="pm-needs-title">
          <h2 id="pm-needs-title" className="pm-home-needs-title">Needs you</h2>
          {dashLoading && <SkeletonRows rows={2} label="Loading risk" />}
          {!dashLoading && needs.length === 0 && (
            <p className="pm-home-empty">Nothing is overdue, blocked or at risk in your active projects.</p>
          )}
          {needs.map((n) => (
            <button key={n.key} type="button" className="pm-home-need" onClick={() => navigate("/pm/risk-dashboard")}>
              <span className="pm-home-need-text">
                <span className="pm-home-need-main">{n.title}</span>
                <span className="pm-home-need-meta">{n.why}</span>
              </span>
              <span className="pm-home-need-cta">{n.cta}</span>
            </button>
          ))}
        </section>
      )}
      {active.length > MAX_DASHBOARDS && (
        <p className="pm-home-caption">Showing risk for your first {MAX_DASHBOARDS} active projects. The risk dashboard covers each one.</p>
      )}
    </div>
  );
}
