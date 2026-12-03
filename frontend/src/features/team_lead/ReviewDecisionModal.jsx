import { useState, useEffect } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  reviewTask,
  validateRejectionFeedback,
  openDeliverable,
  getTaskSubmissions,
} from "../../api/tasksApi";
import Icon from "../../components/ui/Icon";

/**
 * ReviewDecisionModal Component (US-12)
 *
 * Allows a Team Lead to evaluate submitted deliverables:
 * - Displays deliverable link, submission remarks, and timestamp
 * - Approve button (green) -> transitions to DONE (100% progress)
 * - Reject button (red with mandatory feedback textarea >= 10 chars)
 * - Reject button disabled until mandatory feedback is provided
 * - Updates review queue immediately upon decision
 */
export default function ReviewDecisionModal({
  isOpen = false,
  task = null,
  onClose,
  onSuccess,
}) {
  const queryClient = useQueryClient();

  const { data: submissions = [], isLoading: isLoadingSubmissions } = useQuery({
    queryKey: ["task-submissions", task?.task_id],
    queryFn: () => getTaskSubmissions(task.task_id),
    enabled: isOpen && Boolean(task?.task_id),
  });

  const latestSubmission =
    Array.isArray(submissions) && submissions.length > 0
      ? submissions[submissions.length - 1]
      : null;

  const deliverableUrl =
    latestSubmission?.file_url || task?.deliverable_file_url || task?.file_url || null;
  const deliverableName = latestSubmission?.file_name || task?.file_name || null;
  const submissionRemarks =
    latestSubmission?.remarks || task?.submission_remarks || task?.remarks || null;
  const submitterName =
    latestSubmission?.submitter_name ||
    task?.assignee_name ||
    task?.assignee?.full_name ||
    (latestSubmission?.submitted_by
      ? `Employee #${latestSubmission.submitted_by}`
      : task?.assigned_to
      ? `Employee #${task.assigned_to}`
      : "Team Member");

  // Mode: "VIEW" | "REJECT_FORM"
  const [mode, setMode] = useState("VIEW");
  const [feedback, setFeedback] = useState("");
  const [validationError, setValidationError] = useState(null);
  const [downloadingUrl, setDownloadingUrl] = useState(null);
  const [downloadToast, setDownloadToast] = useState(null);

  useEffect(() => {
    if (!downloadToast) return;
    const timer = setTimeout(() => setDownloadToast(null), 4000);
    return () => clearTimeout(timer);
  }, [downloadToast]);

  const handleClose = () => {
    setMode("VIEW");
    setFeedback("");
    setValidationError(null);
    setDownloadingUrl(null);
    setDownloadToast(null);
    if (onClose) onClose();
  };

  const handleOpenDeliverable = async (e) => {
    e.preventDefault();
    if (!deliverableUrl || downloadingUrl || !task) return;
    setDownloadingUrl(deliverableUrl);
    try {
      await openDeliverable(
        deliverableUrl,
        `deliverable-task-${task.task_id}`
      );
    } catch (err) {
      if (err?.status === 403 || err?.message?.includes("403")) {
        setDownloadToast({
          type: "error",
          message: "You don't have access to this file",
        });
      } else if (err?.status === 404 || err?.message?.includes("404")) {
        setDownloadToast({
          type: "error",
          message: "File not found",
        });
      } else {
        setDownloadToast({
          type: "error",
          message: err?.message || "Failed to download file",
        });
      }
    } finally {
      setDownloadingUrl(null);
    }
  };

  const reviewMutation = useMutation({
    mutationFn: ({ taskId, payload }) => reviewTask(taskId, payload),
    onSuccess: (data) => {
      // Invalidate relevant task queries immediately
      queryClient.invalidateQueries({ queryKey: ["tasks"] });
      queryClient.invalidateQueries({ queryKey: ["tasks", "review-queue"] });

      handleClose();
      if (onSuccess) onSuccess(data);
    },
    onError: (err) => {
      setValidationError(err?.message || "Failed to submit review decision.");
    },
  });

  if (!isOpen || !task) return null;

  const handleFeedbackChange = (e) => {
    const val = e.target.value;
    setFeedback(val);
    if (validationError) {
      const check = validateRejectionFeedback(val);
      if (check.valid) setValidationError(null);
    }
  };

  const handleApprove = () => {
    setValidationError(null);
    reviewMutation.mutate({
      taskId: task.task_id,
      payload: { decision: "APPROVE" },
    });
  };

  const handleConfirmReject = (e) => {
    e.preventDefault();
    setValidationError(null);

    const check = validateRejectionFeedback(feedback);
    if (!check.valid) {
      setValidationError(check.error);
      return;
    }

    reviewMutation.mutate({
      taskId: task.task_id,
      payload: {
        decision: "REJECT",
        feedback: feedback.trim(),
      },
    });
  };

  const charCount = feedback.trim().length;
  const isFeedbackValid = charCount >= 10;

  // Format submission timestamp
  const timestamp =
    latestSubmission?.submitted_at ||
    task.submission_timestamp ||
    task.updated_at ||
    task.created_at;
  const formattedTime = timestamp
    ? new Date(timestamp).toLocaleString(undefined, {
        dateStyle: "medium",
        timeStyle: "short",
      })
    : "Recently submitted";

  return (
    <div className="modal-backdrop" onClick={handleClose} role="dialog" aria-modal="true" aria-labelledby="review-modal-title">
      <div className="modal-dialog modal-dialog-md" onClick={(e) => e.stopPropagation()}>
        <div className="modal-header">
          <div className="modal-title-group">
            <h2 id="review-modal-title">Review Deliverable — Task #{task.task_id}</h2>
            <p className="modal-task-subtitle">{task.title}</p>
          </div>
          <button className="btn-modal-close" onClick={handleClose} aria-label="Close dialog" disabled={reviewMutation.isPending}>
            <Icon name="close" size={14} />
          </button>
        </div>

        <div className="modal-body">
          {downloadToast && (
            <div
              className={`alert-banner ${
                downloadToast.type === "error"
                  ? "alert-banner-danger"
                  : "alert-banner-success"
              }`}
              role="alert"
            >
              <span className="alert-icon">
                <Icon name={downloadToast.type === "error" ? "risk" : "check"} size={14} />
              </span>
              <span>{downloadToast.message}</span>
            </div>
          )}

          {validationError && (
            <div className="alert-banner alert-banner-danger" role="alert">
              <span className="alert-icon"><Icon name="risk" size={14} /></span>
              <span>{validationError}</span>
            </div>
          )}

          {/* Submission Highlights Card */}
          <div className="deliverable-inspection-card">
            <div className="inspection-header">
              <div className="inspection-submitter">
                <span className="submitter-label">Submitted by</span>
                <strong>{submitterName}</strong>
              </div>
              <div className="inspection-time">
                <span className="timestamp-badge"><Icon name="audit" size={14} /> {formattedTime}</span>
              </div>
            </div>

            {/* Deliverable File / URL */}
            <div className="inspection-link-section">
              <span className="inspection-subhead">Deliverable Link / File:</span>
              {isLoadingSubmissions && !deliverableUrl ? (
                <span className="text-muted-italic">Loading latest submission...</span>
              ) : deliverableUrl ? (
                <button
                  type="button"
                  onClick={handleOpenDeliverable}
                  disabled={downloadingUrl === deliverableUrl}
                  className="deliverable-external-link"
                  title={
                    downloadingUrl === deliverableUrl
                      ? "Downloading..."
                      : "Download or open deliverable"
                  }
                  style={{
                    background: "none",
                    border: "none",
                    padding: 0,
                    cursor: downloadingUrl === deliverableUrl ? "wait" : "pointer",
                    font: "inherit",
                    textAlign: "left",
                  }}
                >
                  <span className="link-icon">
                    {downloadingUrl === deliverableUrl ? "…" : <Icon name="export" size={14} />}
                  </span>
                  <span className="link-text">
                    {downloadingUrl === deliverableUrl
                      ? "Downloading deliverable..."
                      : deliverableName || deliverableUrl}
                  </span>
                  <span className="link-arrow">↗</span>
                </button>
              ) : (
                <span className="text-muted-italic">No deliverable URL attached with submission.</span>
              )}
            </div>

            {/* Submission Remarks */}
            <div className="inspection-remarks-section">
              <span className="inspection-subhead">Submitter Remarks:</span>
              <div className="remarks-quote-box">
                {submissionRemarks || "No additional remarks supplied by submitter."}
              </div>
            </div>
          </div>

          {/* Rejection Feedback Form Mode */}
          {mode === "REJECT_FORM" && (
            <form onSubmit={handleConfirmReject} className="rejection-form-container">
              <div className="form-group">
                <div className="form-label-with-counter">
                  <label htmlFor="rejection-feedback" className="form-label form-label-danger">
                    Mandatory Rejection Feedback <span className="field-required">*</span>
                  </label>
                  <span className={`char-counter ${charCount < 10 ? "char-counter-insufficient" : "char-counter-valid"}`}>
                    {charCount}/10 min characters
                  </span>
                </div>
                <textarea
                  id="rejection-feedback"
                  rows={4}
                  className="form-control form-control-danger"
                  placeholder="Detail why this deliverable was rejected and outline specific corrections required..."
                  value={feedback}
                  onChange={handleFeedbackChange}
                  required
                  autoFocus
                  disabled={reviewMutation.isPending}
                />
                <span className="form-hint">
                  The submitter will receive a rejection notification with this feedback and must resubmit revised work.
                </span>
              </div>

              <div className="rejection-actions-row">
                <button
                  type="button"
                  className="btn btn-secondary btn-sm"
                  onClick={() => {
                    setMode("VIEW");
                    setFeedback("");
                    setValidationError(null);
                  }}
                  disabled={reviewMutation.isPending}
                >
                  ← Back to Options
                </button>
                <button
                  type="submit"
                  className="btn btn-danger btn-sm"
                  disabled={reviewMutation.isPending || !isFeedbackValid}
                >
                  {reviewMutation.isPending ? "Submitting Rejection..." : "Confirm & Send Rejection"}
                </button>
              </div>
            </form>
          )}
        </div>

        {/* Modal Footer with Primary Decision Actions */}
        {mode === "VIEW" && (
          <div className="modal-footer review-decision-footer">
            <button
              type="button"
              className="btn btn-secondary"
              onClick={handleClose}
              disabled={reviewMutation.isPending}
            >
              Cancel
            </button>
            <div className="decision-buttons-group">
              <button
                type="button"
                className="btn btn-reject"
                onClick={() => setMode("REJECT_FORM")}
                disabled={reviewMutation.isPending}
              >
                <Icon name="close" size={14} /> Reject Deliverable...
              </button>
              <button
                type="button"
                className="btn btn-approve"
                onClick={handleApprove}
                disabled={reviewMutation.isPending}
              >
                {reviewMutation.isPending ? "Approving..." : "Approve Deliverable"}
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
