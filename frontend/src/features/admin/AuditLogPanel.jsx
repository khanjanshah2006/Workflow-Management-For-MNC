import React, { useEffect, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { getAuditLogs, exportAuditLogs } from "../../api/adminOpsApi.js";
import { WsIcon, EmptyState, ErrorState, SkeletonRows } from "../projects/ws/WsUi.jsx";
import { actorLabel, changeRows, localDayBounds } from "./auditFormat.js";

const ACTIONS = ["", "CREATE", "UPDATE", "DELETE", "LOGIN", "APPROVE", "EXPORT"];
const PAGE_SIZE = 20;

function formatTime(value) {
  if (!value) return "—";
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return String(value);
  return d.toLocaleString(undefined, { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit", second: "2-digit" });
}

function ChangeList({ value }) {
  const rows = changeRows(value);
  if (!rows.length) return <span>—</span>;
  return (
    <dl className="adm-diff-list">
      {rows.map((row, i) => (
        <React.Fragment key={`${row.label}-${i}`}>
          <dt>{row.label}</dt>
          <dd>{row.value}</dd>
        </React.Fragment>
      ))}
    </dl>
  );
}

/** Turns the draft form into API filters; dates mean the admin's local days. */
function toFilters(draft) {
  const { start_date: from, end_date: to, ...rest } = draft;
  return { ...rest, ...localDayBounds(from, to) };
}

/**
 * Audit log (artboards A-Audit / A-Audit-Dark). Search, filters (action, entity,
 * reference, dates) and CSV export, from GET /api/v1/audit-logs.
 * The backend restricts this to the ADMIN role; other roles see a clear message.
 */
export default function AuditLogPanel() {
  const [draft, setDraft] = useState({ q: "", action: "", entity_name: "", entity_ref_id: "", start_date: "", end_date: "" });
  const [filters, setFilters] = useState(() => toFilters(draft));

  // Filters apply as they change (typing waits a moment), so there is no
  // separate step to remember. "Apply" stays for keyboard users.
  useEffect(() => {
    const id = setTimeout(() => {
      setFilters(toFilters(draft));
      setPage(1);
    }, 350);
    return () => clearTimeout(id);
  }, [draft]);
  const [page, setPage] = useState(1);
  const [openId, setOpenId] = useState(null);
  const [exportState, setExportState] = useState({ busy: false, error: "" });

  const query = useQuery({
    queryKey: ["admin", "audit-logs", filters, page],
    queryFn: () => getAuditLogs({ ...filters, page, limit: PAGE_SIZE }),
    placeholderData: (prev) => prev,
    retry: (count, err) => err?.status !== 403 && count < 2,
  });

  const items = query.data?.items || [];
  const total = query.data?.total ?? 0;
  const totalPages = query.data?.total_pages || Math.max(1, Math.ceil(total / PAGE_SIZE));
  const forbidden = query.error?.status === 403;

  const apply = (e) => {
    e.preventDefault();
    setFilters(toFilters(draft));
    setPage(1);
  };

  const set = (key) => (e) => setDraft((d) => ({ ...d, [key]: e.target.value }));

  const onExport = async () => {
    setExportState({ busy: true, error: "" });
    try {
      await exportAuditLogs(filters);
      setExportState({ busy: false, error: "" });
    } catch (err) {
      setExportState({ busy: false, error: err?.message || "The export didn't finish. Try again." });
    }
  };

  return (
    <section className="adm-panel adm-audit" aria-labelledby="adm-audit-title">
      <div className="adm-panel-head">
        <div className="adm-panel-head-text">
          <h2 id="adm-audit-title" className="adm-panel-title">Audit log</h2>
          <p className="adm-panel-sub">Sign-ins, permission changes and record changes. Read-only for everyone.</p>
        </div>
        {/* No export or filters for an account that can't read the log (G-31). */}
        {!forbidden && (
          <button type="button" className="wsk-btn wsk-btn--secondary" onClick={onExport} disabled={exportState.busy}>
            <WsIcon name="download" size={14} />
            {exportState.busy ? "Exporting…" : total ? `Export ${total} events as CSV` : "Export as CSV"}
          </button>
        )}
      </div>
      {exportState.error && <p className="adm-inline-error" role="alert">{exportState.error}</p>}

      {!forbidden && (
      <form className="adm-audit-filters" onSubmit={apply} role="search">
        <label className="adm-search">
          <WsIcon name="search" size={14} />
          <span className="adm-visually-hidden">Search audit events</span>
          <input type="search" value={draft.q} onChange={set("q")} placeholder="Search action, person, IP, module or change" />
        </label>
        <label className="adm-field">
          <span className="adm-field-label">Action</span>
          <select value={draft.action} onChange={set("action")}>
            {ACTIONS.map((a) => <option key={a || "any"} value={a}>{a ? a.charAt(0) + a.slice(1).toLowerCase() : "Any action"}</option>)}
          </select>
        </label>
        <label className="adm-field">
          <span className="adm-field-label">Module</span>
          <input value={draft.entity_name} onChange={set("entity_name")} placeholder="e.g. PROJECT, TASK" />
        </label>
        <label className="adm-field">
          <span className="adm-field-label">Task or project ref</span>
          <input value={draft.entity_ref_id} onChange={set("entity_ref_id")} placeholder="Reference ID" />
        </label>
        <label className="adm-field">
          <span className="adm-field-label">From</span>
          <input type="date" value={draft.start_date} onChange={set("start_date")} />
        </label>
        <label className="adm-field">
          <span className="adm-field-label">To</span>
          <input type="date" value={draft.end_date} onChange={set("end_date")} />
        </label>
        <button type="submit" className="wsk-btn wsk-btn--primary">Apply filters</button>
      </form>
      )}

      {forbidden ? (
        <p className="adm-note" role="status">
          The audit log is limited to the Administrator role. Your account can manage the platform, but an Administrator
          needs to open the audit trail.
        </p>
      ) : query.isError ? (
        <ErrorState title="The audit log didn't load" message={query.error?.message} onRetry={() => query.refetch()} />
      ) : (
        <div className="adm-table-wrap">
          <table className="adm-table">
            <thead>
              <tr>
                <th scope="col">Time</th>
                <th scope="col">Actor</th>
                <th scope="col">Action</th>
                <th scope="col">Module</th>
                <th scope="col">Reference</th>
                <th scope="col">Source</th>
              </tr>
            </thead>
            <tbody>
              {items.map((log) => {
                const isOpen = openId === log.log_id;
                const hasDiff = log.old_value || log.new_value;
                return (
                  <React.Fragment key={log.log_id}>
                    <tr className={isOpen ? "adm-row--open" : ""}>
                      <td className="adm-mono">{formatTime(log.created_at)}</td>
                      <td title={log.actor_email || log.account_id || "System"}>{actorLabel(log)}</td>
                      <td><span className="adm-action">{log.action}</span></td>
                      <td>{log.entity_name}</td>
                      <td>
                        {hasDiff ? (
                          <button type="button" className="adm-link" aria-expanded={isOpen} onClick={() => setOpenId(isOpen ? null : log.log_id)}>
                            {log.entity_ref_id} · {isOpen ? "hide change" : "show change"}
                          </button>
                        ) : (
                          <span className="adm-mono">{log.entity_ref_id}</span>
                        )}
                      </td>
                      <td className="adm-mono">{log.ip_address || "—"}</td>
                    </tr>
                    {isOpen && (
                      <tr className="adm-row--open">
                        <td colSpan={6}>
                          <div className="adm-diff">
                            <div className="adm-diff-before"><span className="adm-diff-label">Before</span><ChangeList value={log.old_value} /></div>
                            <div className="adm-diff-after"><span className="adm-diff-label">After</span><ChangeList value={log.new_value} /></div>
                          </div>
                        </td>
                      </tr>
                    )}
                  </React.Fragment>
                );
              })}
            </tbody>
          </table>
          {query.isLoading && <SkeletonRows rows={6} label="Loading audit events" />}
          {query.isSuccess && items.length === 0 && (
            <EmptyState icon="search" title="No events match">Widen the dates or clear a filter to see more of the trail.</EmptyState>
          )}
          {totalPages > 1 && (
            <div className="adm-pagination">
              <span className="adm-mono">Page {page} of {totalPages} · {total} events</span>
              <span className="adm-pagination-actions">
                <button type="button" className="wsk-btn wsk-btn--secondary" disabled={page <= 1} onClick={() => setPage((p) => p - 1)}>Previous</button>
                <button type="button" className="wsk-btn wsk-btn--secondary" disabled={page >= totalPages} onClick={() => setPage((p) => p + 1)}>Next</button>
              </span>
            </div>
          )}
        </div>
      )}
    </section>
  );
}
