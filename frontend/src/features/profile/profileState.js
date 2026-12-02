import { ROLES, PLATFORM_ADMINS, normalizeRole, getUserRole } from "../../auth/session.js";

const ROLE_LABELS = Object.freeze({
  [ROLES.ADMIN]: "System Administrator",
  [ROLES.SYSTEM_ADMIN]: "System Administrator",
  [ROLES.HR]: "HR Manager",
  [ROLES.PM]: "Project Manager",
  [ROLES.TEAM_LEAD]: "Team Lead",
  [ROLES.EMPLOYEE]: "Employee",
  [ROLES.IT_SUPPORT]: "IT Support",
  [ROLES.MNC_EXECUTIVE]: "MNC Executive",
  [ROLES.CLIENT]: "Client",
});

/**
 * Returns true when the profile API error indicates the user account
 * exists but has no linked HR employee record (HTTP 404).
 * @param {any} error
 * @returns {boolean}
 */
export function isMissingEmployeeProfileError(error) {
  if (!error) return false;
  if (error.status === 404) return true;
  const detail = String(error?.data?.detail || error?.message || "").toLowerCase();
  return detail.includes("no employee profile");
}

/**
 * Query retry predicate for GET /api/v1/profile/me.
 * Avoids pointless retries on expected auth/missing-profile responses.
 * @param {number} failureCount
 * @param {any} error
 * @returns {boolean}
 */
export function shouldRetryProfileQuery(failureCount, error) {
  if (error?.status === 401 || error?.status === 403 || isMissingEmployeeProfileError(error)) {
    return false;
  }
  return failureCount < 1;
}

/**
 * Derives a human-friendly display name from a corporate email address.
 * @param {string|null|undefined} email
 * @returns {string}
 */
export function formatDisplayNameFromEmail(email) {
  if (!email || typeof email !== "string") return "Account User";
  const localPart = email.split("@")[0]?.trim();
  if (!localPart) return "Account User";

  const words = localPart
    .split(/[._-]+/)
    .map((part) => part.trim())
    .filter(Boolean);

  if (words.length === 0) return "Account User";
  return words
    .map((word) => word.charAt(0).toUpperCase() + word.slice(1))
    .join(" ");
}

/**
 * Builds fallback display metadata from the authenticated session user
 * for internal accounts without a linked HR employee row.
 * @param {Object|null|undefined} user
 * @returns {{
 *   email: string,
 *   roleCode: string,
 *   roleLabel: string,
 *   displayName: string,
 *   initials: string,
 *   isActive: boolean,
 *   isAdmin: boolean,
 *   isHr: boolean,
 *   accountId: string,
 * }}
 */
export function buildAccountFallbackSummary(user) {
  const email = user?.email || "—";
  const roleCode = getUserRole(user) || normalizeRole(user?.role || user?.user_type || "");
  const roleLabel = ROLE_LABELS[roleCode] || (roleCode ? roleCode.replace(/_/g, " ") : "Internal User");
  const displayName = formatDisplayNameFromEmail(user?.email);

  const nameParts = displayName.split(/\s+/).filter(Boolean);
  const initials =
    nameParts.length >= 2
      ? (nameParts[0][0] + nameParts[nameParts.length - 1][0]).toUpperCase()
      : displayName.slice(0, 2).toUpperCase() || "AC";

  return {
    email,
    roleCode: roleCode || "INTERNAL",
    roleLabel,
    displayName,
    initials,
    isActive: user?.is_active !== false,
    isAdmin: PLATFORM_ADMINS.includes(roleCode),
    isHr: roleCode === ROLES.HR,
    accountId: user?.account_id ? String(user.account_id) : "—",
  };
}
