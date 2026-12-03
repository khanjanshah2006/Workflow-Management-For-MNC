import { apiClient } from "./client.js";
import { downloadAuthenticatedFile } from "./download.js";

/**
 * Admin operations API used by the redesigned admin screens.
 *
 * GET  /api/v1/audit-logs                (ADMIN; US-30, US-47) -> { items, total, page, limit, total_pages }
 * GET  /api/v1/audit-logs/export         (ADMIN; CSV download)
 * GET  /api/v1/admin/system/backup-status (platform admins; US-50)
 * POST /api/v1/admin/backup/trigger       (platform admins; US-50)
 */

const AUDIT_FILTER_KEYS = ["account_id", "entity_name", "action", "entity_ref_id", "ip_address", "q", "start_date", "end_date"];

function auditQuery(filters = {}, { withPaging = true } = {}) {
  const query = new URLSearchParams();
  AUDIT_FILTER_KEYS.forEach((key) => {
    const value = filters[key];
    if (value !== undefined && value !== null && String(value).trim() !== "") {
      query.set(key, String(value).trim());
    }
  });
  if (withPaging) {
    query.set("page", String(filters.page || 1));
    query.set("limit", String(filters.limit || 20));
  }
  return query.toString();
}

/**
 * @param {{ q?: string, action?: string, entity_name?: string, entity_ref_id?: string, start_date?: string, end_date?: string, page?: number, limit?: number }} filters
 */
export async function getAuditLogs(filters = {}) {
  return apiClient.get(`/api/v1/audit-logs?${auditQuery(filters)}`);
}

/** Download the filtered audit log as CSV. */
export async function exportAuditLogs(filters = {}) {
  const qs = auditQuery(filters, { withPaging: false });
  return downloadAuthenticatedFile(`/api/v1/audit-logs/export${qs ? `?${qs}` : ""}`, "audit-log.csv");
}

export async function getBackupStatus() {
  return apiClient.get("/api/v1/admin/system/backup-status");
}

export async function triggerBackup() {
  return apiClient.post("/api/v1/admin/backup/trigger", {});
}

export async function getBackupHistory(limit = 20) {
  return apiClient.get(`/api/v1/admin/backup/history?limit=${limit}`);
}

export const adminOpsApi = { getAuditLogs, exportAuditLogs, getBackupStatus, triggerBackup, getBackupHistory };
export default adminOpsApi;
