import React, { useState } from "react";
import { exportClientReportPdf, exportClientReportCsv } from "../../api/clientPortalApi";
import { useToast } from "../../components/common/Toast";

import { WsIcon } from "../projects/ws/WsUi.jsx";
/**
 * ClientReportDownloadCard Component (US-41 / D-21)
 *
 * Dedicated executive download card for authenticated project progress reports in PDF or CSV spreadsheet format.
 */
export default function ClientReportDownloadCard({ projectId, projectCode, projectName }) {
  const toast = useToast();
  const [exportingFormat, setExportingFormat] = useState(null); // "pdf" | "csv" | null

  const handleExportPdf = async () => {
    if (!projectId) return;
    setExportingFormat("pdf");
    try {
      const result = await exportClientReportPdf(projectId);
      toast.success(
        `Report downloaded successfully: ${result?.filename || `Project_Report_${projectId}.pdf`}`
      );
    } catch (err) {
      const msg =
        err?.response?.data?.detail ||
        err?.message ||
        "Failed to generate and download progress report PDF.";
      toast.error(msg);
    } finally {
      setExportingFormat(null);
    }
  };

  const handleExportCsv = async () => {
    if (!projectId) return;
    setExportingFormat("csv");
    try {
      const result = await exportClientReportCsv(projectId);
      toast.success(
        `Spreadsheet downloaded successfully: ${result?.filename || `Project_Report_${projectId}.csv`}`
      );
    } catch (err) {
      const msg =
        err?.response?.data?.detail ||
        err?.message ||
        "Failed to generate and download progress spreadsheet CSV.";
      toast.error(msg);
    } finally {
      setExportingFormat(null);
    }
  };

  return (
    <div className="client-card" data-testid="client-report-download-card">
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", flexWrap: "wrap", gap: "20px" }}>
        <div style={{ maxWidth: "600px" }}>
          <div style={{ display: "flex", alignItems: "center", gap: "8px", marginBottom: "6px" }}>
            <span style={{ fontSize: "20px" }}><WsIcon name="report" size={24} /></span>
            <h3 className="client-card-title" style={{ margin: 0 }}>
              Executive Progress Report (PDF &amp; Spreadsheet)
            </h3>
          </div>
          <p className="client-page-subtitle" style={{ lineHeight: "1.6" }}>
            Generate and download a comprehensive, audit-ready summary for{" "}
            <strong>{projectName || projectCode || `Project #${projectId}`}</strong> in PDF or CSV spreadsheet format.
            Includes milestone delivery timelines, completion velocity metrics, and full deliverable signoff audit logs.
          </p>

          <div style={{ marginTop: "14px", display: "flex", gap: "16px", fontSize: "12px", color: "var(--ws-text-2)" }}>
            <span><WsIcon name="lock" size={14} /> Authenticated Client Access</span>
            <span>•</span>
            <span><WsIcon name="check" size={14} /> Audit-compliant</span>
            <span>•</span>
            <span><WsIcon name="bolt" size={14} /> Real-time snapshot</span>
          </div>
        </div>

        <div style={{ display: "flex", gap: "10px", flexWrap: "wrap" }}>
          <button
            type="button"
            className="btn-primary"
            onClick={handleExportPdf}
            disabled={Boolean(exportingFormat)}
            data-testid="export-pdf-report-btn"
            style={{ padding: "10px 18px", fontSize: "14px" }}
          >
            {exportingFormat === "pdf" ? "Generating PDF..." : "Export Report (PDF)"}
          </button>
          <button
            type="button"
            className="btn-secondary"
            onClick={handleExportCsv}
            disabled={Boolean(exportingFormat)}
            data-testid="export-csv-report-btn"
            style={{ padding: "10px 18px", fontSize: "14px" }}
          >
            {exportingFormat === "csv" ? "Generating CSV..." : "Export Spreadsheet (CSV)"}
          </button>
        </div>
      </div>
    </div>
  );
}
