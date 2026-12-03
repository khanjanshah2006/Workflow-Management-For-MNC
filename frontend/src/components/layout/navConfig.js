import {
  ROLES,
  INTERNAL_ROLES,
  PLATFORM_ADMINS,
  IT_STAFF,
  normalizeRole,
  getUserRole,
  getHomeRouteForRole,
} from "../../auth/session.js";

export { ROLES, INTERNAL_ROLES, PLATFORM_ADMINS, IT_STAFF, getHomeRouteForRole };

/** Readable role names for the UI (never show raw codes like MNC_EXECUTIVE). */
export const ROLE_LABELS = Object.freeze({
  EMPLOYEE: "Employee",
  TEAM_LEAD: "Team Lead",
  PM: "Project Manager",
  HR: "HR Manager",
  IT_SUPPORT: "IT Support",
  ADMIN: "Admin",
  SYSTEM_ADMIN: "System Admin",
  MNC_EXECUTIVE: "Executive",
  CLIENT: "Client",
});

/** Roles that apply for their own leave (matches the API). */
export const LEAVE_SELF_SERVICE_ROLES = Object.freeze([
  ROLES.EMPLOYEE,
  ROLES.TEAM_LEAD,
  ROLES.PM,
  ROLES.HR,
  ROLES.IT_SUPPORT,
  ROLES.MNC_EXECUTIVE,
]);

/** Everyone internal raises IT tickets from "Support"; IT staff work the queue instead. */
export const SUPPORT_REQUESTER_ROLES = Object.freeze(
  INTERNAL_ROLES.filter((r) => !IT_STAFF.includes(r))
);

/**
 * Shared navigation configuration for WorkSphere application.
 *
 * Each entry conforms to:
 * {
 *   path: string,
 *   label: string,
 *   icon: string, // key of ICON_PATHS in components/ui/Icon.jsx
 *   roles: string[] | null // null = shared across all authenticated roles
 * }
 */
export const navConfig = [
  {
    path: "/dashboard",
    label: "Dashboard",
    icon: "home",
    // IT Support and Executive have one home page each, already in the menu as
    // "IT Support" / "Executive Console" (R2-65, R2-67).
    roles: INTERNAL_ROLES.filter((r) => r !== ROLES.IT_SUPPORT && r !== ROLES.MNC_EXECUTIVE),
  },
  {
    path: "/projects",
    label: "Projects",
    icon: "project",
    roles: [ROLES.PM, ROLES.ADMIN],
  },
  {
    path: "/pm/risk-dashboard",
    label: "Risk Dashboard",
    icon: "risk",
    roles: [ROLES.PM, ROLES.ADMIN],
  },
  {
    path: "/team",
    label: "Team Roster",
    icon: "people",
    // Only roles that can read a roster (rosterTeams.js). An Employee sees it only
    // while leading a team: see hideUnusableNavItems (R2-25, R2-56, R2-64, G-9).
    roles: [ROLES.EMPLOYEE, ROLES.TEAM_LEAD, ROLES.PM, ROLES.HR, ROLES.ADMIN],
  },
  {
    path: "/tasks",
    label: "Tasks",
    icon: "board",
    // Roles that are assigned tasks; HR, IT, Executive and System Admin never are (R2-63, R2-66, G-10).
    roles: [ROLES.EMPLOYEE, ROLES.TEAM_LEAD, ROLES.PM, ROLES.ADMIN],
  },
  {
    path: "/team-lead/tasks",
    label: "Team Tasks",
    icon: "list",
    // The Team Lead workspace; a PM works on tasks from Projects (R2-61).
    roles: [ROLES.TEAM_LEAD, ROLES.ADMIN],
  },
  {
    path: "/leave",
    label: "Leave",
    icon: "leave",
    roles: LEAVE_SELF_SERVICE_ROLES,
  },
  {
    path: "/team-lead/leave",
    label: "Leave Triage",
    icon: "review",
    roles: [ROLES.TEAM_LEAD, ROLES.HR, ROLES.ADMIN],
  },
  {
    path: "/hr/leave-policies",
    label: "Leave Policies",
    icon: "policy",
    roles: [ROLES.HR, ROLES.ADMIN],
  },
  {
    path: "/hr/teams",
    label: "Department Teams",
    icon: "building",
    roles: [ROLES.HR, ROLES.ADMIN],
  },
  {
    path: "/hr/employees",
    label: "Employees",
    icon: "people",
    roles: [ROLES.HR, ROLES.ADMIN],
  },
  {
    path: "/skill-requests",
    label: "Skill Requests",
    icon: "star",
    roles: [ROLES.HR, ROLES.TEAM_LEAD, ROLES.ADMIN, ROLES.SYSTEM_ADMIN],
  },
  {
    path: "/support",
    label: "Support",
    icon: "ticket",
    roles: SUPPORT_REQUESTER_ROLES,
  },
  {
    path: "/it-support",
    label: "IT Support",
    icon: "ticket",
    roles: IT_STAFF,
  },
  {
    path: "/profile",
    label: "My Profile",
    icon: "person",
    roles: INTERNAL_ROLES,
  },
  {
    path: "/admin/users",
    label: "User Admin",
    icon: "key",
    roles: PLATFORM_ADMINS,
  },
  {
    path: "/admin/security",
    label: "Security Ops",
    icon: "shield",
    roles: PLATFORM_ADMINS,
  },
  {
    path: "/executive/console",
    label: "Executive Console",
    icon: "chart",
    roles: [ROLES.MNC_EXECUTIVE, ROLES.ADMIN, ROLES.SYSTEM_ADMIN],
  },
];

/**
 * Filters navigation items based on the provided user role.
 *
 * Requirements:
 * - A user sees only navigation entries permitted for their role.
 * - Shared navigation entries (roles: null) remain visible where appropriate.
 * - A missing or unknown role must not accidentally expose privileged navigation.
 * - Pure and deterministic: does not mutate the input array or its objects.
 *
 * @param {Array<Object>} config Array of navigation items
 * @param {string|Object|null|undefined} roleOrUser User role string, user object, or null
 * @returns {Array<Object>} Filtered list of visible navigation items
 */
export function filterNavForRole(config, roleOrUser) {
  if (!Array.isArray(config)) {
    return [];
  }

  const normRole = getUserRole(roleOrUser);
  const isValidRole = normRole === ROLES.CLIENT || INTERNAL_ROLES.includes(normRole);

  // Missing, null, empty or unknown roles return an empty array (strictly fail-closed)
  if (!isValidRole) {
    return [];
  }

  return config.filter((item) => {
    if (!item || typeof item !== "object") return false;

    // Only roles: null explicitly designates shared navigation for authenticated roles
    if (item.roles === null) {
      return true;
    }

    // roles: undefined, missing roles property, or malformed non-array roles must NOT expose the entry
    if (!Array.isArray(item.roles)) {
      return false;
    }

    return item.roles.some((allowed) => {
      const normAllowed = normalizeRole(allowed);
      return normAllowed === normRole;
    });
  });
}

/**
 * Drops menu items the signed-in person can't use even though their role allows
 * them: an Employee only gets "Team Roster" while leading a team (R2-56).
 * @param {Array<Object>} items output of filterNavForRole
 * @param {Object|null} user the signed-in user (led_team_ids from /auth/me)
 */
export function hideUnusableNavItems(items, user) {
  const role = getUserRole(user);
  const leadsTeam = Array.isArray(user?.led_team_ids) && user.led_team_ids.length > 0;
  return items.filter((item) => !(item.path === "/team" && role === ROLES.EMPLOYEE && !leadsTeam));
}

/**
 * Whether a role may open a path, judged by the menu: a path under a menu item
 * the role doesn't have is off limits. Paths not in the menu are allowed (the
 * route guard still decides). Used to drop a sign-in "return to" page that the
 * person now signing in can't open (walkthrough bug 40).
 * @param {string} pathname
 * @param {string|object} roleOrUser
 */
export function canRoleOpenPath(pathname, roleOrUser) {
  if (!pathname) return false;
  // The client portal is for clients only, and clients only use the portal plus
  // their own account pages (G-57: a client's page must not open for the next user).
  const isClientRole = getUserRole(roleOrUser) === ROLES.CLIENT;
  const isClientPath = pathname === "/client" || pathname.startsWith("/client/");
  if (isClientPath !== isClientRole) {
    const sharedForClients = ["/account/security", "/notifications"];
    if (!(isClientRole && sharedForClients.some((p) => pathname === p || pathname.startsWith(`${p}/`)))) {
      return false;
    }
  }
  const matches = navConfig.filter(
    (item) => item?.path && (pathname === item.path || pathname.startsWith(`${item.path}/`))
  );
  if (matches.length === 0) return true;
  const allowed = filterNavForRole(matches, roleOrUser);
  return allowed.length > 0;
}

/**
 * A "return to" path from the URL (?next=) or router state, kept only if it is a
 * path inside this app (never another site, never the sign-in pages).
 * @param {string|null|undefined} raw
 * @returns {string|null}
 */
export function safeReturnPath(raw) {
  if (typeof raw !== "string" || !raw.startsWith("/") || raw.startsWith("//")) return null;
  if (raw === "/" || raw === "/login" || raw.startsWith("/login/") || raw.startsWith("/login?")) return null;
  return raw;
}
