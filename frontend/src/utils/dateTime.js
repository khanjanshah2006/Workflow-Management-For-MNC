// One clock for the whole app: server times are UTC, people see their local time
// (G-33, G-61, R2 date issues). Server values without a zone are treated as UTC.
import { parseServerTimestamp } from "../features/admin/lockState.js";

export { parseServerTimestamp };

/** "3 Dec, 06:42 PM" in the viewer's time zone; "" for a missing/invalid value. */
export function formatLocalDateTime(value) {
  const t = typeof value === "number" ? value : parseServerTimestamp(value);
  if (t === null || Number.isNaN(t)) return "";
  return new Date(t).toLocaleString(undefined, {
    day: "numeric",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
  });
}

/**
 * Rewrites UTC times written inside server text into local time, e.g.
 * "locked until 2026-12-03 08:54 UTC" -> "locked until 3 Dec, 02:24 PM",
 * "Try again after 13:27 UTC" -> "Try again after 06:57 PM".
 * Text without a UTC time is returned unchanged.
 */
export function localizeUtcInText(text, now = new Date()) {
  if (!text || typeof text !== "string") return text;
  let out = text.replace(
    /(\d{4})-(\d{2})-(\d{2})[ T](\d{2}):(\d{2})(?::\d{2}(?:\.\d+)?)?\s*(?:UTC|Z)\b/g,
    (_m, y, mo, d, h, mi) => formatLocalDateTime(Date.UTC(+y, +mo - 1, +d, +h, +mi))
  );
  out = out.replace(/\b(\d{1,2}):(\d{2})\s*UTC\b/g, (_m, h, mi) => {
    const local = new Date(
      Date.UTC(now.getUTCFullYear(), now.getUTCMonth(), now.getUTCDate(), +h, +mi)
    );
    return local.toLocaleTimeString(undefined, { hour: "2-digit", minute: "2-digit" });
  });
  return out;
}
