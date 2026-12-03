import { useMemo } from "react";
import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { useFirstName } from "../../hooks/useFirstName";
import { getReviewQueue } from "../../api/tasksApi";
import { getPendingLeaveRequests } from "../../api/leaveApi";
import { useAuth } from "../../context/AuthContext";
import Icon from "../../components/ui/Icon";

const PRIORITY_TONE = { CRITICAL: "danger", HIGH: "warn", MEDIUM: "info", LOW: "neutral" };

function greeting() {
  const h = new Date().getHours();
  return h < 12 ? "Good morning" : h < 18 ? "Good afternoon" : "Good evening";
}

function waitingFor(ts) {
  if (!ts) return "Submitted";
  const d = new Date(ts);
  if (Number.isNaN(d.getTime())) return "Submitted";
  const hours = Math.floor((Date.now() - d.getTime()) / 3600000);
  if (hours < 1) return "Submitted just now";
  if (hours < 24) return `Waiting ${hours} h`;
  const days = Math.floor(hours / 24);
  return `Waiting ${days} day${days === 1 ? "" : "s"}`;
}

function toList(data) {
  if (Array.isArray(data)) return data;
  if (Array.isArray(data?.items)) return data.items;
  return [];
}

export default function TeamLeadHomePage() {
  const { user } = useAuth();
  const reviewQ = useQuery({ queryKey: ["tasks", "review-queue"], queryFn: () => getReviewQueue(), retry: 1 });
  const leaveQ = useQuery({
    queryKey: ["leave", "pending-queue", { status: "PENDING", page: 1, limit: 20 }],
    queryFn: () => getPendingLeaveRequests({ status: "PENDING", page: 1, limit: 20 }),
    retry: 1,
  });

  const reviews = useMemo(() => {
    const items = toList(reviewQ.data);
    // Oldest submission first: these have waited longest for a decision.
    return [...items].sort((a, b) => new Date(a.submission_timestamp || 0) - new Date(b.submission_timestamp || 0));
  }, [reviewQ.data]);
  const leaves = useMemo(() => toList(leaveQ.data), [leaveQ.data]);
  const leaveTotal = leaveQ.data?.total ?? leaves.length;
  const withConflicts = leaves.filter((r) => (r.conflicting_task_count ?? 0) > 0).length;
  const oldest = reviews[0]?.submission_timestamp;
  const first = useFirstName(user);

  return (
    <section className="page ws-home">
      <header className="ws-home-head">
        <h1>{first ? `${greeting()}, ${first}` : greeting()}</h1>
        <p className="page-description">Work waiting on your decision, oldest first.</p>
      </header>

      <div className="ws-kpis">
        <Link to="/team-lead/tasks" className="ws-kpi">
          <span className="ws-kpi-label">Waiting for your review</span>
          <span className="ws-kpi-value">{reviewQ.isLoading ? "–" : reviews.length}</span>
          <span className="ws-kpi-note">{oldest ? waitingFor(oldest).replace("Waiting", "Oldest waiting") : "Queue is clear"}</span>
        </Link>
        <Link to="/team-lead/leave" className="ws-kpi">
          <span className="ws-kpi-label">Leave requests to decide</span>
          <span className="ws-kpi-value">{leaveQ.isLoading ? "–" : leaveTotal}</span>
          <span className="ws-kpi-note">Pending your approval</span>
        </Link>
        <Link to="/team-lead/leave" className="ws-kpi">
          <span className="ws-kpi-label">Leave clashing with tasks</span>
          <span className="ws-kpi-value">{leaveQ.isLoading ? "–" : withConflicts}</span>
          <span className="ws-kpi-note">Tasks due during the absence</span>
        </Link>
        <Link to="/team" className="ws-kpi">
          <span className="ws-kpi-label">Your team</span>
          <span className="ws-kpi-value">
            <Icon name="people" size={22} />
          </span>
          <span className="ws-kpi-note">Roster, skills and contact</span>
        </Link>
      </div>

      <div className="ws-home-grid">
        <section className="ws-panel" aria-labelledby="tl-review-h">
          <div className="ws-panel-head">
            <h2 id="tl-review-h">Review queue</h2>
            <Link to="/team-lead/tasks" className="ws-panel-link">
              Open board <Icon name="chevronRight" size={14} />
            </Link>
          </div>
          {reviewQ.isLoading ? (
            <div className="ws-state ws-state-sm">Loading submissions…</div>
          ) : reviewQ.isError ? (
            <div className="ws-state ws-state-sm">
              <Icon name="risk" size={18} />
              <span>The review queue didn&apos;t load.</span>
              <button type="button" className="btn-secondary" onClick={() => reviewQ.refetch()}>
                Try again
              </button>
            </div>
          ) : reviews.length === 0 ? (
            <div className="ws-state ws-state-sm">
              <Icon name="check" size={18} />
              <span>Nothing to review. Submitted work appears here.</span>
            </div>
          ) : (
            reviews.slice(0, 5).map((t) => {
              const p = (t.priority || "MEDIUM").toUpperCase();
              return (
                <Link key={t.task_id} to="/team-lead/tasks" className="ws-row">
                  <span className="ws-row-main">
                    <span className="ws-row-title">{t.title}</span>
                    <span className="ws-row-sub">
                      <span className="ws-mono">#{t.task_id}</span> · {t.assignee_name || "Team member"} · {waitingFor(t.submission_timestamp)}
                    </span>
                  </span>
                  <span className={`ws-badge ws-tone-${PRIORITY_TONE[p] || "neutral"}`}>{p.charAt(0) + p.slice(1).toLowerCase()}</span>
                </Link>
              );
            })
          )}
        </section>

        <section className="ws-panel" aria-labelledby="tl-leave-h">
          <div className="ws-panel-head">
            <h2 id="tl-leave-h">Leave to decide</h2>
            <Link to="/team-lead/leave" className="ws-panel-link">
              All requests <Icon name="chevronRight" size={14} />
            </Link>
          </div>
          {leaveQ.isLoading ? (
            <div className="ws-state ws-state-sm">Loading requests…</div>
          ) : leaveQ.isError ? (
            <div className="ws-state ws-state-sm">
              <Icon name="risk" size={18} />
              <span>Leave requests didn&apos;t load.</span>
              <button type="button" className="btn-secondary" onClick={() => leaveQ.refetch()}>
                Try again
              </button>
            </div>
          ) : leaves.length === 0 ? (
            <div className="ws-state ws-state-sm">
              <Icon name="leave" size={18} />
              <span>No leave waiting on you.</span>
            </div>
          ) : (
            leaves.slice(0, 5).map((r) => {
              const conflicts = r.conflicting_task_count ?? 0;
              return (
                <Link key={r.leave_id} to={`/team-lead/leave?request=${r.leave_id}`} className="ws-row">
                  <span className="ws-row-main">
                    <span className="ws-row-title">{r.employee_name || `Employee #${r.employee_id}`}</span>
                    <span className="ws-row-sub">
                      {r.leave_type_name || "Leave"} · <span className="ws-mono">{r.start_date} – {r.end_date}</span> · {r.total_days}{" "}
                      {r.total_days === 1 ? "day" : "days"}
                    </span>
                  </span>
                  <span className={`ws-badge ws-tone-${conflicts ? "warn" : "success"}`}>
                    {conflicts ? `${conflicts} task clash${conflicts === 1 ? "" : "es"}` : "No clashes"}
                  </span>
                </Link>
              );
            })
          )}
        </section>
      </div>
    </section>
  );
}
