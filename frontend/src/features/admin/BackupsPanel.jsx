import React from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { getBackupStatus, triggerBackup } from "../../api/adminOpsApi.js";
import { StatusBadge, ErrorState, SkeletonRows, WsIcon } from "../projects/ws/WsUi.jsx";

function formatTime(value) {
  if (!value) return "Never";
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return String(value);
  return d.toLocaleString(undefined, { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
}

function formatSize(bytes) {
  if (!bytes && bytes !== 0) return "";
  const units = ["B", "KB", "MB", "GB"];
  let n = bytes;
  let i = 0;
  while (n >= 1024 && i < units.length - 1) {
    n /= 1024;
    i += 1;
  }
  return `${n.toFixed(i ? 1 : 0)} ${units[i]}`;
}

/**
 * Backups (artboard A-Backups), from GET /admin/system/backup-status and
 * POST /admin/backup/trigger. Shows only what the API reports; there is no
 * backup history endpoint, so the history table from the design is left out.
 */
export default function BackupsPanel() {
  const queryClient = useQueryClient();
  const status = useQuery({ queryKey: ["admin", "backup-status"], queryFn: getBackupStatus });
  const run = useMutation({
    mutationFn: triggerBackup,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["admin", "backup-status"] }),
  });

  const s = status.data;
  const healthy = String(s?.status || "").toUpperCase();
  const scheduled = s?.mode === "github-actions";
  const tone = healthy === "HEALTHY" || healthy === "OK" ? "RESOLVED" : healthy === "DEGRADED" || healthy === "WARNING" ? "WAITING" : healthy ? "BLOCKED" : "";

  return (
    <section className="adm-panel adm-backups" aria-labelledby="adm-backups-title">
      <div className="adm-panel-head">
        <div className="adm-panel-head-text">
          <h2 id="adm-backups-title" className="adm-panel-title">Backups</h2>
          <p className="adm-panel-sub">
            {scheduled
              ? "Backups run automatically every night at 02:00 UTC (7:30 AM IST) through GitHub Actions. "
              : s?.mode
                ? `Mode: ${s.mode}. `
                : ""}
            Every backup is recorded here and in the audit log.
          </p>
        </div>
        {/* In production backups are scheduled, so there is nothing to run by hand. */}
        {!scheduled && (
          <button type="button" className="wsk-btn wsk-btn--primary" onClick={() => run.mutate()} disabled={run.isPending}>
            <WsIcon name="backup" size={14} />
            {run.isPending ? "Backing up…" : "Run backup now"}
          </button>
        )}
      </div>

      {run.isSuccess && (
        <p className="adm-inline-success" role="status">
          Backup #{run.data?.backup_id} {String(run.data?.status || "").toLowerCase() || "started"}
          {run.data?.file_size_bytes ? ` · ${formatSize(run.data.file_size_bytes)}` : ""} at {formatTime(run.data?.created_at)}.
        </p>
      )}
      {run.isError && <p className="adm-inline-error" role="alert">{run.error?.message || "The backup didn't start. Try again."}</p>}

      {status.isLoading && <SkeletonRows rows={3} label="Loading backup status" />}
      {status.isError && <ErrorState title="Backup status didn't load" message={status.error?.message} onRetry={() => status.refetch()} />}
      {s && (
        <div className="adm-backup-grid">
          <div className="adm-backup-tile">
            <span className="adm-backup-label">Health</span>
            <span><StatusBadge status={tone || s.status} label={s.status} /></span>
            <span className="adm-backup-meta">{s.details}</span>
          </div>
          <div className="adm-backup-tile">
            <span className="adm-backup-label">Last successful backup</span>
            <span className="adm-backup-value">{formatTime(s.last_successful_backup)}</span>
            <span className="adm-backup-meta">Checked {formatTime(s.last_verified_at)}</span>
          </div>
          <div className="adm-backup-tile">
            <span className="adm-backup-label">Recent failures</span>
            <span className="adm-backup-value">{s.recent_failures_count ?? 0}</span>
            <span className="adm-backup-meta">{s.last_failed_backup ? `Last failure ${formatTime(s.last_failed_backup)}` : "No failures recorded"}</span>
          </div>
          <div className="adm-backup-tile">
            <span className="adm-backup-label">Database</span>
            <span className="adm-backup-value adm-mono">{s.database}</span>
            <span className="adm-backup-meta">{s.active_connections} active connection{s.active_connections === 1 ? "" : "s"}</span>
          </div>
        </div>
      )}
    </section>
  );
}
