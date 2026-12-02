/**
 * The 9 account roles, with the names people see. One list for User Admin's
 * create form, role change, filter and table, so they always match the server.
 * ADMIN and SYSTEM_ADMIN are different roles and are named differently.
 */
export const ROLE_OPTIONS = Object.freeze([
  { value: "EMPLOYEE", label: "Employee" },
  { value: "TEAM_LEAD", label: "Team Lead" },
  { value: "PM", label: "Project Manager" },
  { value: "HR", label: "HR Manager" },
  { value: "IT_SUPPORT", label: "IT Support" },
  { value: "MNC_EXECUTIVE", label: "Executive" },
  { value: "CLIENT", label: "Client" },
  { value: "ADMIN", label: "Admin" },
  { value: "SYSTEM_ADMIN", label: "System Admin" },
]);

export const ROLE_LABELS = Object.freeze(
  Object.fromEntries(ROLE_OPTIONS.map(({ value, label }) => [value, label]))
);

/** Readable name for a role value (falls back to the raw value). */
export function roleLabel(role) {
  const key = String(role || "").trim().toUpperCase().replace(/[\s-]+/g, "_");
  return ROLE_LABELS[key] || role || "";
}
