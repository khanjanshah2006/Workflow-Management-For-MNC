import { useParams, useNavigate } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { getTaskDetail, getProgressFillClass } from "../../api/tasksApi";
import RejectionFeedbackBanner from "./components/RejectionFeedbackBanner";
import SubmissionHistory from "./components/SubmissionHistory";
import TaskCommentThread from "./components/TaskCommentThread";
import Icon from "../../components/ui/Icon";
import "./tasks.css";

function formatDateTime(dateStr, includeTime = false) {
  if (!dateStr) return "—";
  try {
    const d = new Date(dateStr);
    if (Number.isNaN(d.getTime())) return String(dateStr);
    const options = { month: "short", day: "numeric", year: "numeric" };
    if (includeTime) {
      options.hour = "2-digit";
      options.minute = "2-digit";
    }
    return d.toLocaleDateString("en-US", options);
  } catch {
    return String(dateStr);
  }
}

/**
 * Standalone Task Detail & Comments Page (`/tasks/:taskId`).
 * Resolves notification deep links (/tasks/{id}) for Team Leads, PMs, and Employees (D-13 / US-33).
 */
export default function TaskDetailPage() {
  const { taskId } = useParams();
  const navigate = useNavigate();

  const {
    data: task,
    isLoading,
    isError,
    error,
    refetch,
  } = useQuery({
    queryKey: ["task-detail", taskId],
    queryFn: () => getTaskDetail(taskId),
    enabled: Boolean(taskId),
    retry: 1,
  });

  return (
    <section className="page" style={{ maxWidth: "960px", margin: "0 auto", padding: "24px 20px" }}>
      <div style={{ marginBottom: "16px", display: "flex", alignItems: "center", justifyContent: "space-between" }}>
        <button
          type="button"
          className="btn btn-secondary"
          onClick={() => navigate(-1)}
          data-testid="task-detail-back-btn"
        >
          ← Back
        </button>
      </div>

      {isLoading && (
        <div className="queue-loading-state" role="status">
          <div className="spinner-border" />
          <p>Loading task #{taskId}...</p>
        </div>
      )}

      {!isLoading && isError && (
        <div className="alert-banner alert-banner-danger" role="alert">
          <span className="alert-icon"><Icon name="risk" size={14} /></span>
          <div style={{ flex: 1 }}>
            <strong>Unable to load task details</strong>
            <div>{error?.message || "Task could not be found or you do not have access."}</div>
          </div>
          <button type="button" className="btn btn-secondary btn-sm" onClick={() => refetch()}>
            Retry
          </button>
        </div>
      )}

      {!isLoading && !isError && task && (
        <div
          style={{
            background: "var(--ws-surface)",
            border: "1px solid var(--ws-border)",
            borderRadius: "var(--ws-radius-l)",
            padding: "24px",
            display: "flex",
            flexDirection: "column",
            gap: "20px",
          }}
        >
          <header style={{ display: "flex", flexDirection: "column", gap: "8px" }}>
            <div style={{ display: "flex", gap: "8px", alignItems: "center", flexWrap: "wrap" }}>
              <span className="drawer-task-id-badge">Task #{task.task_id}</span>
              <span className={`badge-status badge-status-${(task.status || "TODO").toLowerCase()}`}>
                {(task.status || "TODO").replace("_", " ")}
              </span>
              <span className={`badge-priority badge-priority-${(task.priority || "MEDIUM").toLowerCase()}`}>
                {task.priority || "MEDIUM"}
              </span>
              {task.project?.name && (
                <span style={{ fontSize: "12px", color: "var(--ws-text-2)" }}>
                  Project: <strong>{task.project.name}</strong>
                </span>
              )}
            </div>
            <h1 style={{ margin: 0, fontSize: "22px", color: "var(--ws-text)" }}>{task.title}</h1>
            {task.description && (
              <p style={{ margin: 0, fontSize: "14px", color: "var(--ws-text-2)", whiteSpace: "pre-wrap" }}>
                {task.description}
              </p>
            )}
          </header>

          {task.status === "REJECTED" && task.rejection_feedback && (
            <RejectionFeedbackBanner
              feedback={task.rejection_feedback}
              rejectionCount={task.rejection_count}
            />
          )}

          <div
            style={{
              display: "grid",
              gridTemplateColumns: "repeat(auto-fit, minmax(180px, 1fr))",
              gap: "12px",
              padding: "14px",
              background: "var(--ws-canvas)",
              border: "1px solid var(--ws-border)",
              borderRadius: "var(--ws-radius-m)",
            }}
          >
            <div>
              <div style={{ fontSize: "11px", color: "var(--ws-text-3)", textTransform: "uppercase" }}>Assignee</div>
              <div style={{ fontWeight: 600, fontSize: "13.5px" }}>
                {task.assignee?.full_name || (task.assigned_to ? `Employee #${task.assigned_to}` : "Unassigned")}
              </div>
            </div>
            <div>
              <div style={{ fontSize: "11px", color: "var(--ws-text-3)", textTransform: "uppercase" }}>Due Date</div>
              <div style={{ fontWeight: 600, fontSize: "13.5px" }}>{formatDateTime(task.due_date)}</div>
            </div>
            <div>
              <div style={{ fontSize: "11px", color: "var(--ws-text-3)", textTransform: "uppercase" }}>Progress</div>
              <div style={{ fontWeight: 600, fontSize: "13.5px" }}>{task.progress_pct ?? 0}%</div>
              <div className="card-progress-bar" style={{ marginTop: "4px" }}>
                <div
                  className={`card-progress-fill ${getProgressFillClass(task.status)}`}
                  style={{ width: `${task.progress_pct || 0}%` }}
                />
              </div>
            </div>
            <div>
              <div style={{ fontSize: "11px", color: "var(--ws-text-3)", textTransform: "uppercase" }}>Created</div>
              <div style={{ fontWeight: 600, fontSize: "13.5px" }}>{formatDateTime(task.created_at, true)}</div>
            </div>
          </div>

          <SubmissionHistory taskId={Number(taskId)} task={task} />

          <div className="drawer-comments-section" aria-label="Task Discussion">
            <TaskCommentThread taskId={Number(taskId)} />
          </div>
        </div>
      )}
    </section>
  );
}
