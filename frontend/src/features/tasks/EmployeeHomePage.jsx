import { useMemo } from "react";
import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { useFirstName } from "../../hooks/useFirstName";
import { fetchAllMyTasks, computeTaskMetrics } from "../../api/tasksApi";
import { getMyLeaveBalances } from "../../api/leaveApi";
import { useAuth } from "../../context/AuthContext";
import Icon from "../../components/ui/Icon";

const OPEN = new Set(["TODO", "IN_PROGRESS", "BLOCKED", "REJECTED"]);
const STATUS_LABEL = { TODO: "To do", IN_PROGRESS: "In progress", BLOCKED: "Blocked", IN_REVIEW: "In review", DONE: "Done", REJECTED: "Needs revision" };
const STATUS_TONE = { TODO: "neutral", IN_PROGRESS: "info", BLOCKED: "danger", IN_REVIEW: "warn", DONE: "success", REJECTED: "reject" };

function greeting() {
  const h = new Date().getHours();
  return h < 12 ? "Good morning" : h < 18 ? "Good afternoon" : "Good evening";
}

function startOfToday() {
  const d = new Date();
  d.setHours(0, 0, 0, 0);
  return d;
}

function dueLabel(due) {
  if (!due) return "No due date";
  const d = new Date(due);
  if (Number.isNaN(d.getTime())) return "No due date";
  const days = Math.round((d - startOfToday()) / 86400000);
  if (days < 0) return `Overdue by ${-days} day${days === -1 ? "" : "s"}`;
  if (days === 0) return "Due today";
  if (days === 1) return "Due tomorrow";
  return `Due ${d.toLocaleDateString(undefined, { weekday: "short", day: "numeric", month: "short" })}`;
}

export default function EmployeeHomePage() {
  const { user } = useAuth();
  const tasksQ = useQuery({ queryKey: ["my-tasks", "all"], queryFn: () => fetchAllMyTasks(), retry: 1 });
  const leaveQ = useQuery({ queryKey: ["leave", "balance", "me"], queryFn: () => getMyLeaveBalances(), retry: 1 });

  const tasks = useMemo(() => tasksQ.data?.items || [], [tasksQ.data?.items]);
  const metrics = useMemo(() => computeTaskMetrics(tasks, tasksQ.data?.total), [tasks, tasksQ.data?.total]);

  const { open, dueThisWeek, dueNext } = useMemo(() => {
    const today = startOfToday();
    const weekEnd = new Date(today.getTime() + 7 * 86400000);
    const openTasks = tasks.filter((t) => OPEN.has((t.status || "").toUpperCase()));
    const week = openTasks.filter((t) => t.due_date && new Date(t.due_date) < weekEnd);
    const sorted = [...openTasks].sort((a, b) => (a.due_date ? new Date(a.due_date) : Infinity) - (b.due_date ? new Date(b.due_date) : Infinity));
    return { open: openTasks.length, dueThisWeek: week.length, dueNext: sorted.slice(0, 5) };
  }, [tasks]);

  const balances = leaveQ.data?.balances || (Array.isArray(leaveQ.data) ? leaveQ.data : []);
  const first = useFirstName(user);

  return (
    <section className="page ws-home">
      <header className="ws-home-head">
        <h1>{first ? `${greeting()}, ${first}` : greeting()}</h1>
        <p className="page-description">Your tasks are ordered by what is due first, with your leave beside them.</p>
      </header>

      <div className="ws-kpis">
        <Link to="/tasks" className="ws-kpi">
          <span className="ws-kpi-label">Open tasks</span>
          <span className="ws-kpi-value">{tasksQ.isLoading ? "–" : open}</span>
          <span className="ws-kpi-note">{metrics.BLOCKED ? `${metrics.BLOCKED} blocked` : "None blocked"}</span>
        </Link>
        <Link to="/tasks" className="ws-kpi">
          <span className="ws-kpi-label">Due in the next 7 days</span>
          <span className="ws-kpi-value">{tasksQ.isLoading ? "–" : dueThisWeek}</span>
          <span className="ws-kpi-note">Includes anything overdue</span>
        </Link>
        <Link to="/tasks" className="ws-kpi">
          <span className="ws-kpi-label">Waiting for review</span>
          <span className="ws-kpi-value">{tasksQ.isLoading ? "–" : metrics.IN_REVIEW}</span>
          <span className="ws-kpi-note">Submitted to your Team Lead</span>
        </Link>
        <Link to="/tasks" className="ws-kpi">
          <span className="ws-kpi-label">Needs revision</span>
          <span className="ws-kpi-value">{tasksQ.isLoading ? "–" : metrics.REJECTED}</span>
          <span className="ws-kpi-note">Returned with feedback</span>
        </Link>
      </div>

      <div className="ws-home-grid">
        <section className="ws-panel" aria-labelledby="emp-due-h">
          <div className="ws-panel-head">
            <h2 id="emp-due-h">Due next</h2>
            <Link to="/tasks" className="ws-panel-link">
              All tasks <Icon name="chevronRight" size={14} />
            </Link>
          </div>
          {tasksQ.isLoading ? (
            <div className="ws-state ws-state-sm">Loading your tasks…</div>
          ) : tasksQ.isError ? (
            <div className="ws-state ws-state-sm">
              <Icon name="risk" size={18} />
              <span>Your tasks didn&apos;t load.</span>
              <button type="button" className="btn-secondary" onClick={() => tasksQ.refetch()}>
                Try again
              </button>
            </div>
          ) : dueNext.length === 0 ? (
            <div className="ws-state ws-state-sm">
              <Icon name="check" size={18} />
              <span>Nothing open. New tasks appear here when your Team Lead assigns them.</span>
            </div>
          ) : (
            dueNext.map((t) => {
              const s = (t.status || "").toUpperCase();
              const overdue = t.due_date && new Date(t.due_date) < startOfToday();
              return (
                <Link key={t.task_id} to="/tasks" className="ws-row">
                  <span className="ws-row-main">
                    <span className="ws-row-title">{t.title}</span>
                    <span className={`ws-row-sub ${overdue ? "ws-text-late" : ""}`}>
                      <span className="ws-mono">#{t.task_id}</span> · {dueLabel(t.due_date)}
                    </span>
                  </span>
                  <span className={`ws-badge ws-tone-${STATUS_TONE[s] || "neutral"}`}>{STATUS_LABEL[s] || s}</span>
                </Link>
              );
            })
          )}
        </section>

        <section className="ws-panel" aria-labelledby="emp-leave-h">
          <div className="ws-panel-head">
            <h2 id="emp-leave-h">Leave balance</h2>
            <Link to="/leave" className="ws-panel-link">
              Apply for leave <Icon name="chevronRight" size={14} />
            </Link>
          </div>
          {leaveQ.isLoading ? (
            <div className="ws-state ws-state-sm">Loading balances…</div>
          ) : leaveQ.isError || balances.length === 0 ? (
            <div className="ws-state ws-state-sm">
              <Icon name="leave" size={18} />
              <span>No leave balances to show yet.</span>
            </div>
          ) : (
            balances.slice(0, 4).map((b) => {
              const quota = Number(b.yearly_quota) || 0;
              const avail = Number(b.available_days) || 0;
              return (
                <div key={b.leave_type_id} className="ws-meter">
                  <span className="ws-meter-row">
                    <span>{b.leave_type_name}</span>
                    <span className="ws-mono">
                      {avail} of {quota} days left
                    </span>
                  </span>
                  <span className="ws-meter-track">
                    <i style={{ width: quota ? `${Math.max(0, Math.min(100, (avail / quota) * 100))}%` : "0%" }} />
                  </span>
                </div>
              );
            })
          )}
        </section>
      </div>
    </section>
  );
}
