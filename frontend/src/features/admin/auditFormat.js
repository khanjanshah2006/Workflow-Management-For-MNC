/**
 * Formatting helpers for the Security Ops audit log (walkthrough bugs 17, 18, 23).
 */

function parseJson(value) {
  if (value == null || value === "") return null;
  if (typeof value === "object") return value;
  try {
    return JSON.parse(value);
  } catch {
    return null;
  }
}

/**
 * Who did it: the actor's name or email; for failed sign-ins the email that was
 * tried; "System" for scheduled jobs.
 */
export function actorLabel(log) {
  if (log?.actor_name) return log.actor_name;
  if (log?.actor_email) return log.actor_email;
  const after = parseJson(log?.new_value);
  if (after && typeof after === "object" && after.attempted_email) {
    return `${after.attempted_email} (sign-in attempt)`;
  }
  return log?.account_id ? String(log.account_id).slice(0, 8) : "System";
}

function humanKey(key) {
  const text = String(key).replace(/_/g, " ").trim();
  return text.charAt(0).toUpperCase() + text.slice(1);
}

function humanValue(value) {
  if (value === null || value === undefined || value === "") return "—";
  if (typeof value === "boolean") return value ? "Yes" : "No";
  if (Array.isArray(value)) return value.length ? value.map(humanValue).join(", ") : "—";
  if (typeof value === "object") return JSON.stringify(value);
  return String(value);
}

/**
 * Turns a stored before/after value into readable rows:
 * '{"status":"FAILED","attempted_email":"x"}' -> [{label:"Status",value:"FAILED"}, ...].
 * Plain text comes back as a single row.
 */
export function changeRows(value) {
  if (value == null || value === "") return [];
  const parsed = parseJson(value);
  if (parsed && typeof parsed === "object" && !Array.isArray(parsed)) {
    return Object.entries(parsed).map(([k, v]) => ({ label: humanKey(k), value: humanValue(v) }));
  }
  return [{ label: "Value", value: humanValue(parsed ?? value) }];
}

/**
 * The From/To date pickers mean the admin's local days. Returns ISO timestamps
 * (UTC) for the start of `from` and the end of `to` in the browser's time zone.
 */
export function localDayBounds(from, to) {
  const out = {};
  if (from) out.start_date = new Date(`${from}T00:00:00`).toISOString();
  if (to) out.end_date = new Date(`${to}T23:59:59.999`).toISOString();
  return out;
}
