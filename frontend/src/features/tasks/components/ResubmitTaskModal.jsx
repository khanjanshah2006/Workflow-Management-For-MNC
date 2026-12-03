import { useState, useRef, useEffect } from "react";
import {
  resubmitTask,
  isValidUrl,
  validateDeliverableFile,
  ALLOWED_FILE_EXTENSIONS,
} from "../../../api/tasksApi";
import Icon from "../../../components/ui/Icon";

function formatFileSize(bytes) {
  if (!bytes || bytes <= 0) return "0 B";
  const units = ["B", "KB", "MB", "GB"];
  const i = Math.floor(Math.log(bytes) / Math.log(1024));
  return `${(bytes / Math.pow(1024, i)).toFixed(1)} ${units[i]}`;
}

/**
 * ResubmitTaskModal Component (US-13)
 *
 * Allows an assigned employee to resubmit revised work following a rejection:
 * - Revised remarks detailing modifications made in response to reviewer notes
 * - Optional updated deliverable URL (evidence link, cloud file, PR)
 * - Clear explanation of backend URL-based deliverable dependency
 * - Preserves form inputs on request failure
 * - Accessible dialog semantics and keyboard navigation
 *
 * @param {Object} props
 * @param {Object} props.task TaskDetailResponse object
 * @param {() => void} props.onClose Callback to close the modal
 * @param {(response: Object) => void} props.onSuccess Callback invoked upon successful resubmission
 */
export default function ResubmitTaskModal({ task, onClose, onSuccess }) {
  const [revisedRemarks, setRevisedRemarks] = useState("");
  const [newFileUrl, setNewFileUrl] = useState("");
  const [file, setFile] = useState(null);
  const [isDragging, setIsDragging] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [errorMessage, setErrorMessage] = useState(null);

  const remarksRef = useRef(null);
  const urlInputRef = useRef(null);
  const fileInputRef = useRef(null);

  const acceptAttribute = ALLOWED_FILE_EXTENSIONS.join(",");

  useEffect(() => {
    remarksRef.current?.focus();

    const handleKeyDown = (e) => {
      if (e.key === "Escape" && !isSubmitting) {
        onClose();
      }
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [isSubmitting, onClose]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setErrorMessage(null);

    const trimmedRemarks = revisedRemarks.trim();
    if (!trimmedRemarks) {
      setErrorMessage(
        "Please provide revised remarks explaining what was changed or fixed."
      );
      remarksRef.current?.focus();
      return;
    }

    const trimmedUrl = newFileUrl.trim();
    if (trimmedUrl && !isValidUrl(trimmedUrl)) {
      setErrorMessage(
        "Please provide a valid deliverable URL (starting with http:// or https://) or leave the field blank."
      );
      urlInputRef.current?.focus();
      return;
    }

    if (file) {
      const check = validateDeliverableFile(file);
      if (!check.valid) {
        setErrorMessage(check.error);
        return;
      }
    }

    setIsSubmitting(true);
    try {
      const result = await resubmitTask(task.task_id, {
        revised_remarks: trimmedRemarks,
        new_file_url: trimmedUrl || null,
        file: file || undefined,
      });

      if (onSuccess) {
        onSuccess(result);
      }
      onClose();
    } catch (err) {
      // Preserve form values on error
      setErrorMessage(
        err.message || "Failed to resubmit revised task. Please try again."
      );
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div
      className="modal-overlay"
      role="presentation"
      onClick={(e) => {
        if (e.target === e.currentTarget && !isSubmitting) {
          onClose();
        }
      }}
    >
      <div
        className="resubmit-modal"
        role="dialog"
        aria-modal="true"
        aria-labelledby="resubmit-modal-title"
      >
        {/* Header */}
        <header className="modal-header">
          <div className="modal-title-group">
            <h2 id="resubmit-modal-title">Revise &amp; Resubmit Task</h2>
            <p className="modal-task-subtitle">
              Task #{task?.task_id}: {task?.title} (Attempt #{Number(task?.rejection_count || 0) + 1})
            </p>
          </div>
          <button
            type="button"
            className="btn-modal-close"
            onClick={onClose}
            disabled={isSubmitting}
            aria-label="Close resubmission modal"
          >
            <Icon name="close" size={14} />
          </button>
        </header>

        {/* Form Body */}
        <form onSubmit={handleSubmit} noValidate>
          <div className="modal-body">
            {/* Prior Reviewer Feedback Context */}
            {task?.rejection_feedback && (
              <div
                className="rejection-feedback-banner"
                style={{ marginBottom: 0, padding: 12 }}
                role="note"
                aria-label="Prior Reviewer Feedback"
              >
                <div style={{ fontSize: 11.5, fontWeight: 700, color: "var(--ws-late-fg)" }}>
                  Prior Reviewer Notes:
                </div>
                <div style={{ fontSize: 12, color: "var(--ws-late-fg)", margin: "4px 0 0" }}>
                  {task.rejection_feedback}
                </div>
              </div>
            )}

            {/* API / Validation Error Banner */}
            {errorMessage && (
              <div
                className="drawer-alert drawer-alert-blocked"
                role="alert"
                style={{ margin: 0 }}
              >
                <span className="drawer-alert-icon" aria-hidden="true">
                  <Icon name="risk" size={14} />
                </span>
                <div className="drawer-alert-content">
                  <div className="drawer-alert-title">Resubmission Error</div>
                  <div>{errorMessage}</div>
                </div>
              </div>
            )}

            {/* Revised Remarks Textarea */}
            <div className="form-group">
              <label htmlFor="resubmit-remarks" className="form-label">
                <span>Revision Remarks <span style={{ color: "var(--ws-danger-fg)" }}>*</span></span>
                <span style={{ fontSize: 11, fontWeight: 500, color: "var(--ws-text-2)" }}>
                  {revisedRemarks.length} characters
                </span>
              </label>
              <textarea
                id="resubmit-remarks"
                ref={remarksRef}
                className="form-textarea"
                rows={4}
                placeholder="Explain the specific fixes made in response to the reviewer feedback..."
                value={revisedRemarks}
                onChange={(e) => setRevisedRemarks(e.target.value)}
                disabled={isSubmitting}
                required
                aria-required="true"
              />
            </div>

            {/* Revised Deliverable File Upload (US-13 / D-15) */}
            <div className="form-group">
              <label className="form-label">
                <span>Updated Deliverable File (Optional)</span>
                <span style={{ fontSize: 11, fontWeight: 500, color: "var(--ws-text-2)" }}>
                  Max 5 MB
                </span>
              </label>
              <input
                ref={fileInputRef}
                type="file"
                accept={acceptAttribute}
                onChange={(e) => {
                  const chosen = e.target.files?.[0];
                  if (!chosen) return;
                  const check = validateDeliverableFile(chosen);
                  if (!check.valid) {
                    setFile(null);
                    setErrorMessage(check.error);
                    if (fileInputRef.current) fileInputRef.current.value = "";
                    return;
                  }
                  setErrorMessage(null);
                  setFile(chosen);
                }}
                disabled={isSubmitting}
                style={{ display: "none" }}
                id="resubmit-file-input"
              />
              {!file ? (
                <div
                  className={`file-dropzone ${isDragging ? "dragging" : ""}`}
                  onDragOver={(e) => {
                    e.preventDefault();
                    e.stopPropagation();
                    if (!isSubmitting) setIsDragging(true);
                  }}
                  onDragLeave={(e) => {
                    e.preventDefault();
                    e.stopPropagation();
                    setIsDragging(false);
                  }}
                  onDrop={(e) => {
                    e.preventDefault();
                    e.stopPropagation();
                    setIsDragging(false);
                    if (isSubmitting) return;
                    const dropped = e.dataTransfer?.files?.[0];
                    if (!dropped) return;
                    const check = validateDeliverableFile(dropped);
                    if (!check.valid) {
                      setFile(null);
                      setErrorMessage(check.error);
                      return;
                    }
                    setErrorMessage(null);
                    setFile(dropped);
                  }}
                  onClick={() => fileInputRef.current?.click()}
                  role="button"
                  tabIndex={0}
                  onKeyDown={(e) => {
                    if (e.key === "Enter" || e.key === " ") {
                      e.preventDefault();
                      fileInputRef.current?.click();
                    }
                  }}
                  aria-label="Upload revised deliverable file"
                >
                  <div className="file-dropzone-icon" aria-hidden="true">
                    <Icon name="report" size={14} />
                  </div>
                  <p className="file-dropzone-text">
                    <strong>Click to browse</strong> or drag and drop revised deliverable
                  </p>
                  <p className="file-dropzone-hint">
                    Supported: PDF, ZIP, TAR.GZ, PNG, JPG, JPEG, DOCX (up to 5MB)
                  </p>
                </div>
              ) : (
                <div className="file-preview-card" style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                  <div>
                    <strong>{file.name}</strong>{" "}
                    <span style={{ fontSize: 12, color: "var(--ws-text-2)" }}>
                      ({formatFileSize(file.size)})
                    </span>
                  </div>
                  <button
                    type="button"
                    className="btn btn-secondary btn-xs"
                    disabled={isSubmitting}
                    onClick={() => {
                      setFile(null);
                      if (fileInputRef.current) fileInputRef.current.value = "";
                    }}
                  >
                    Remove
                  </button>
                </div>
              )}
            </div>

            {/* Revised Deliverable URL Input */}
            <div className="form-group">
              <label htmlFor="resubmit-url" className="form-label">
                <span>Updated Deliverable URL (Optional)</span>
              </label>
              <input
                ref={urlInputRef}
                id="resubmit-url"
                type="url"
                className="form-input"
                placeholder="https://github.com/.../pull/123 or https://drive.google.com/..."
                value={newFileUrl}
                onChange={(e) => setNewFileUrl(e.target.value)}
                disabled={isSubmitting}
              />
              <span className="field-hint">
                Attach a revised file above, provide an updated URL link, or both.
              </span>
            </div>
          </div>

          {/* Footer */}
          <footer className="modal-footer">
            <button
              type="button"
              className="btn-modal-cancel"
              onClick={onClose}
              disabled={isSubmitting}
            >
              Cancel
            </button>
            <button
              type="submit"
              className="btn-modal-submit"
              disabled={isSubmitting || !revisedRemarks.trim()}
              style={{ background: "var(--ws-late-fg)" }}
            >
              {isSubmitting ? "Resubmitting Task..." : "Resubmit for Review"}
            </button>
          </footer>
        </form>
      </div>
    </div>
  );
}
