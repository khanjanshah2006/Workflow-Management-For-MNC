import { useMemo, useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { reassignTask, validateReassignReason } from "../../api/tasksApi";
import { teamApi } from "../../api/teamApi";
import { getProjectTeamWorkload } from "../../api/projectsApi";
import Icon from "../../components/ui/Icon";

/**
 * ReassignTaskModal Component (US-14 / US-09)
 *
 * Allows a Team Lead to reassign an active task to another team member:
 * - Displays current task information and current assignee
 * - Lists eligible team members from live roster (excluding current assignee)
 * - Enforces mandatory business justification reason (minimum 10 characters)
 * - Dispatches PUT /api/v1/tasks/{id}/reassign
 */
export default function ReassignTaskModal({
  isOpen = false,
  task = null,
  onClose,
  onSuccess,
}) {
  const [newAssigneeId, setNewAssigneeId] = useState("");
  const [reason, setReason] = useState("");
  const [validationError, setValidationError] = useState(null);

  const teamId = task?.team_id;
  const projectId = task?.project_id;

  // Fetch live team members for the task's team
  const { data: rawTeamMembers = [], isLoading: isLoadingMembers } = useQuery({
    queryKey: ["teams", teamId, "members"],
    queryFn: () => teamApi.getTeamMembers(teamId, projectId || null),
    enabled: isOpen && Boolean(teamId),
  });

  // Fetch cross-project team workload so PM / Team Lead sees each candidate's current load (US-39 / D-17)
  const { data: rawWorkload = [] } = useQuery({
    queryKey: ["projects", projectId, "team-workload"],
    queryFn: () => getProjectTeamWorkload(projectId),
    enabled: isOpen && Boolean(projectId),
  });

  const workloadByEmpId = useMemo(() => {
    const map = new Map();
    const rows = Array.isArray(rawWorkload) ? rawWorkload : rawWorkload?.items || [];
    for (const row of rows) {
      const id = row.employee_id ?? row.emp_id;
      if (id !== undefined && id !== null) {
        map.set(String(id), row);
      }
    }
    return map;
  }, [rawWorkload]);

  const teamMembers = useMemo(() => {
    if (rawTeamMembers && rawTeamMembers.length > 0) {
      return rawTeamMembers.map((m) => teamApi.normalizeMember(m));
    }
    // Fallback to project team-workload staff when a PM dashboard task row omits team_id
    const rows = Array.isArray(rawWorkload) ? rawWorkload : rawWorkload?.items || [];
    return rows.map((row) => ({
      emp_id: row.employee_id ?? row.emp_id,
      id: row.employee_id ?? row.emp_id,
      name: row.full_name || row.name || `Employee #${row.employee_id ?? row.emp_id}`,
      role: row.designation || row.role || "Team Member",
    }));
  }, [rawTeamMembers, rawWorkload]);

  // Filter out the current assignee to avoid no-op reassignment
  const currentAssigneeId = task?.assigned_to || task?.assignee?.emp_id;
  const eligibleAssignees = teamMembers.filter(
    (member) => String(member.emp_id || member.id) !== String(currentAssigneeId)
  );
  const selectedWorkload = newAssigneeId ? workloadByEmpId.get(String(newAssigneeId)) : null;

  const handleClose = () => {
    setNewAssigneeId("");
    setReason("");
    setValidationError(null);
    if (onClose) onClose();
  };

  const reassignMutation = useMutation({
    mutationFn: ({ taskId, payload }) => reassignTask(taskId, payload),
    onSuccess: (data) => {
      handleClose();
      if (onSuccess) onSuccess(data);
    },
    onError: (err) => {
      setValidationError(err?.message || "Failed to reassign task. Please check your justification.");
    },
  });

  if (!isOpen || !task) return null;

  const handleReasonChange = (e) => {
    const val = e.target.value;
    setReason(val);
    if (validationError) {
      const check = validateReassignReason(val);
      if (check.valid) {
        setValidationError(null);
      }
    }
  };

  const handleSubmit = (e) => {
    e.preventDefault();
    setValidationError(null);

    if (!newAssigneeId) {
      setValidationError("Please select a new team member to assign this task to.");
      return;
    }

    const checkReason = validateReassignReason(reason);
    if (!checkReason.valid) {
      setValidationError(checkReason.error);
      return;
    }

    reassignMutation.mutate({
      taskId: task.task_id,
      payload: {
        new_assignee_id: Number(newAssigneeId),
        reason: reason.trim(),
      },
    });
  };

  const charCount = reason.trim().length;
  const isReasonValid = charCount >= 10;

  return (
    <div className="modal-backdrop" onClick={handleClose} role="dialog" aria-modal="true" aria-labelledby="reassign-modal-title">
      <div className="modal-dialog" onClick={(e) => e.stopPropagation()}>
        <div className="modal-header">
          <div className="modal-title-group">
            <h2 id="reassign-modal-title">Reassign Task #{task.task_id}</h2>
            <p className="modal-task-subtitle">{task.title}</p>
          </div>
          <button className="btn-modal-close" onClick={handleClose} aria-label="Close dialog" disabled={reassignMutation.isPending}>
            <Icon name="close" size={14} />
          </button>
        </div>

        <form onSubmit={handleSubmit}>
          <div className="modal-body">
            {validationError && (
              <div className="alert-banner alert-banner-danger" role="alert">
                <span className="alert-icon"><Icon name="risk" size={14} /></span>
                <span>{validationError}</span>
              </div>
            )}

            {/* Current Assignment Overview */}
            <div className="assignment-overview-card">
              <div className="overview-row">
                <span className="overview-label">Current Assignee:</span>
                <span className="overview-val font-semibold">
                  {task.assignee?.full_name || (task.assigned_to ? `Employee #${task.assigned_to}` : "Unassigned")}
                </span>
              </div>
              <div className="overview-row">
                <span className="overview-label">Task Priority:</span>
                <span className={`badge-pill badge-priority-${(task.priority || "MEDIUM").toLowerCase()}`}>
                  {task.priority || "MEDIUM"}
                </span>
              </div>
              <div className="overview-row">
                <span className="overview-label">Current Status:</span>
                <span className="badge-pill badge-status-default">
                  {task.status || "TODO"}
                </span>
              </div>
            </div>

            {/* New Assignee Selection */}
            <div className="form-group">
              <label htmlFor="reassign-new-assignee" className="form-label">
                New Assignee <span className="field-required">*</span>
              </label>
              <select
                id="reassign-new-assignee"
                className="form-control"
                value={newAssigneeId}
                onChange={(e) => setNewAssigneeId(e.target.value)}
                required
                disabled={reassignMutation.isPending || isLoadingMembers}
              >
                <option value="">
                  {isLoadingMembers
                    ? "Loading available team members..."
                    : eligibleAssignees.length === 0
                    ? "No other team members available in this team"
                    : "-- Select New Assignee --"}
                </option>
                {eligibleAssignees.map((member) => {
                  const id = member.emp_id || member.id;
                  const wl = workloadByEmpId.get(String(id));
                  const workloadText = wl
                    ? ` — ${wl.open_tasks_count ?? 0} open tasks · ${Math.round(wl.utilization_pct ?? 0)}% util`
                    : "";
                  return (
                    <option key={id} value={id}>
                      {member.name} ({member.role || "Team Member"}){workloadText}
                    </option>
                  );
                })}
              </select>
              {selectedWorkload && (
                <div
                  className="overview-row"
                  style={{
                    marginTop: "8px",
                    padding: "8px 10px",
                    borderRadius: "var(--ws-radius-m)",
                    background: "var(--ws-canvas)",
                    border: "1px solid var(--ws-border)",
                    fontSize: "12.5px",
                  }}
                  data-testid="selected-assignee-workload"
                >
                  <span>
                    Candidate workload:{" "}
                    <strong>{selectedWorkload.active_projects_count ?? 0}</strong> active project(s) ·{" "}
                    <strong>{selectedWorkload.open_tasks_count ?? 0}</strong> open task(s) ·{" "}
                    <strong>{Math.round(selectedWorkload.utilization_pct ?? 0)}%</strong> utilization
                  </span>
                </div>
              )}
            </div>

            {/* Business Justification Textarea */}
            <div className="form-group">
              <div className="form-label-with-counter">
                <label htmlFor="reassign-reason" className="form-label">
                  Business Justification Reason <span className="field-required">*</span>
                </label>
                <span className={`char-counter ${charCount < 10 ? "char-counter-insufficient" : "char-counter-valid"}`}>
                  {charCount}/10 min characters
                </span>
              </div>
              <textarea
                id="reassign-reason"
                rows={4}
                className="form-control"
                placeholder="Explain the reason for workload reassignment (e.g., skill alignment, unexpected leave, emergency sprint blocker)..."
                value={reason}
                onChange={handleReasonChange}
                required
                disabled={reassignMutation.isPending}
              />
              <span className="form-hint">
                Mandatory minimum 10 characters. Both the previous and new assignees will receive notifications.
              </span>
            </div>
          </div>

          <div className="modal-footer">
            <button
              type="button"
              className="btn btn-secondary"
              onClick={handleClose}
              disabled={reassignMutation.isPending}
            >
              Cancel
            </button>
            <button
              type="submit"
              className="btn btn-primary"
              disabled={reassignMutation.isPending || !newAssigneeId || !isReasonValid}
            >
              {reassignMutation.isPending ? "Reassigning..." : "Confirm Reassignment"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
