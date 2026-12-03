import React, { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { getClientDeliverables } from "../../api/clientPortalApi";
import { downloadAuthenticatedFile } from "../../api/download.js";
import { deliverableStatusTone, formatDate } from "./clientPortalUtils";
import SignoffModal from "./SignoffModal";

import { WsIcon } from "../projects/ws/WsUi.jsx";
/**
 * DeliverableTable Component (US-22)
 *
 * Client deliverable review table displaying submitted assets, versions,
 * previous feedback ratings, and providing the "Review & Sign off" action modal.
 */
export default function DeliverableTable({ projectId }) {
  const queryClient = useQueryClient();
  const [selectedDeliverable, setSelectedDeliverable] = useState(null);
  const [downloadingId, setDownloadingId] = useState(null);
  const [downloadError, setDownloadError] = useState("");

  // Files kept on the server need the sign-in token, so they're fetched rather
  // than opened as a plain link (R2-53).
  const handleDownload = async (del) => {
    setDownloadError("");
    setDownloadingId(del.deliverable_id);
    try {
      await downloadAuthenticatedFile(del.download_url, `${del.title || "deliverable"}.pdf`);
    } catch (err) {
      setDownloadError(err?.message || "The file couldn't be downloaded.");
    } finally {
      setDownloadingId(null);
    }
  };

  const {
    data: deliverables = [],
    isLoading,
    isError,
    error,
    refetch,
  } = useQuery({
    queryKey: ["clientDeliverables", projectId],
    queryFn: () => getClientDeliverables(projectId),
    enabled: Boolean(projectId),
  });

  const handleSignoffSuccess = () => {
    queryClient.invalidateQueries({ queryKey: ["clientDeliverables", projectId] });
    queryClient.invalidateQueries({ queryKey: ["clientProjects"] });
  };

  if (isLoading) {
    return (
      <div className="client-loading-spinner" role="status">
        <div className="placeholder-symbol"><WsIcon name="pending" size={24} /></div>
        <p>Loading project deliverables...</p>
      </div>
    );
  }

  if (isError) {
    return (
      <div className="client-empty-state" style={{ borderColor: "var(--ws-danger-fg)" }}>
        <div style={{ fontSize: "2rem", marginBottom: "8px" }}><WsIcon name="alert" size={24} /></div>
        <h3>Failed to load deliverables</h3>
        <p>{error?.message || "Could not retrieve deliverables list."}</p>
        <button
          type="button"
          className="btn-secondary"
          onClick={() => refetch()}
          style={{ marginTop: "12px" }}
        >
          Retry
        </button>
      </div>
    );
  }

  if (!deliverables || deliverables.length === 0) {
    return (
      <div className="client-empty-state">
        <div style={{ fontSize: "2rem", marginBottom: "8px" }}><WsIcon name="folder" size={24} /></div>
        <h3>No deliverables published</h3>
        <p>Your delivery team has not published any client deliverables for review yet.</p>
      </div>
    );
  }

  return (
    <div className="client-table-responsive" data-testid="client-deliverables-table">
      {downloadError && (
        <p role="alert" style={{ color: "var(--ws-danger-fg)", fontSize: "12px", margin: "0 0 8px" }}>
          {downloadError}
        </p>
      )}
      <table className="client-table">
        <thead>
          <tr>
            <th>Deliverable</th>
            <th>Version</th>
            <th>Asset File</th>
            <th>Submitted</th>
            <th>Status</th>
            <th>Feedback History</th>
            <th style={{ textAlign: "right" }}>Actions</th>
          </tr>
        </thead>
        <tbody>
          {deliverables.map((del) => {
            const isAccepted = (del.status || "").toUpperCase() === "ACCEPTED";
            const tone = deliverableStatusTone(del.status);

            // Latest feedback entry if present
            const latestFeedback =
              Array.isArray(del.feedbacks) && del.feedbacks.length > 0
                ? del.feedbacks[del.feedbacks.length - 1]
                : null;

            return (
              <tr key={del.deliverable_id} data-testid={`deliverable-row-${del.deliverable_id}`}>
                {/* Deliverable Info */}
                <td>
                  <div style={{ fontWeight: "600", color: "var(--ws-accent-ink)" }}>{del.title}</div>
                  {del.description && (
                    <div
                      style={{
                        fontSize: "12px",
                        color: "var(--ws-text-2)",
                        maxWidth: "280px",
                        overflow: "hidden",
                        textOverflow: "ellipsis",
                        whiteSpace: "nowrap",
                      }}
                    >
                      {del.description}
                    </div>
                  )}
                </td>

                {/* Version */}
                <td>
                  <span className="deliverable-version-badge">v{del.version}</span>
                </td>

                {/* Asset Link */}
                <td>
                  {del.download_url && !/^https?:\/\//i.test(del.download_url) ? (
                    <button
                      type="button"
                      className="ws-link-button"
                      onClick={() => handleDownload(del)}
                      disabled={downloadingId === del.deliverable_id}
                      style={{
                        background: "none",
                        border: 0,
                        padding: 0,
                        cursor: "pointer",
                        color: "var(--ws-info-fg)",
                        fontWeight: "600",
                        fontSize: "12px",
                        display: "inline-flex",
                        alignItems: "center",
                        gap: "4px",
                      }}
                    >
                      <span>{downloadingId === del.deliverable_id ? "Downloading…" : "Download"}</span>
                      <span aria-hidden="true">↓</span>
                    </button>
                  ) : del.download_url || del.file_url ? (
                    <a
                      href={del.download_url || del.file_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      style={{
                        color: "var(--ws-info-fg)",
                        fontWeight: "600",
                        textDecoration: "none",
                        fontSize: "12px",
                        display: "inline-flex",
                        alignItems: "center",
                        gap: "4px",
                      }}
                    >
                      <span>Download / View</span>
                      <span aria-hidden="true">↗</span>
                    </a>
                  ) : (
                    <span style={{ color: "var(--ws-text-3)", fontSize: "12px" }}>None</span>
                  )}
                </td>

                {/* Submitted Date */}
                <td>
                  <span style={{ fontSize: "12px", color: "var(--ws-text-2)" }}>
                    {formatDate(del.submitted_at)}
                  </span>
                </td>

                {/* Status */}
                <td>
                  <span className={`chip chip-${tone}`}>{del.status}</span>
                </td>

                {/* Latest Feedback */}
                <td>
                  {latestFeedback ? (
                    <div style={{ fontSize: "12px" }}>
                      <div style={{ color: "var(--ws-warn-fg)", fontWeight: "700" }}>
                        {"★".repeat(latestFeedback.rating)}
                        {"☆".repeat(5 - latestFeedback.rating)}
                        <span style={{ color: "var(--ws-text)", marginLeft: "4px" }}>
                          ({latestFeedback.rating}/5)
                        </span>
                      </div>
                      <div style={{ color: "var(--ws-text-2)" }}>
                        {latestFeedback.signed_by ? `Signed off by ${latestFeedback.signed_by}` : "Signed off"}
                        {latestFeedback.given_at ? ` · ${new Date(latestFeedback.given_at).toLocaleString()}` : ""}
                      </div>
                      {latestFeedback.comments && (
                        <div
                          style={{
                            color: "var(--ws-text-2)",
                            fontStyle: "italic",
                            maxWidth: "220px",
                            overflow: "hidden",
                            textOverflow: "ellipsis",
                            whiteSpace: "nowrap",
                          }}
                          title={latestFeedback.comments}
                        >
                          "{latestFeedback.comments}"
                        </div>
                      )}
                    </div>
                  ) : (
                    <span style={{ color: "var(--ws-text-3)", fontSize: "12px" }}>No feedback yet</span>
                  )}
                </td>

                {/* Actions: Button is hidden when status is already ACCEPTED */}
                <td style={{ textAlign: "right" }}>
                  {isAccepted ? (
                    <span
                      style={{
                        display: "inline-flex",
                        alignItems: "center",
                        gap: "4px",
                        color: "var(--ws-success-fg)",
                        fontWeight: "600",
                        fontSize: "12px",
                      }}
                      title="Deliverable is approved and signed off"
                    >
                      <WsIcon name="check" size={14} /> Signed Off
                    </span>
                  ) : (
                    <button
                      type="button"
                      className="btn-primary"
                      onClick={() => setSelectedDeliverable(del)}
                      data-testid={`signoff-btn-${del.deliverable_id}`}
                      style={{ padding: "6px 12px", fontSize: "12px" }}
                    >
                      Review & Sign off
                    </button>
                  )}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>

      {/* Signoff Modal */}
      {selectedDeliverable && (
        <SignoffModal
          deliverable={selectedDeliverable}
          onClose={() => setSelectedDeliverable(null)}
          onSuccess={handleSignoffSuccess}
        />
      )}
    </div>
  );
}
