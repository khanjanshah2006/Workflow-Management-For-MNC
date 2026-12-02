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
    roles: INTERNAL_ROLES,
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
    roles: INTERNAL_ROLES,
  },
  {
    path: "/tasks",
    label: "Tasks",
    icon: "board",
    roles: INTERNAL_ROLES,
  },
  {
    path: "/team-lead/tasks",
    label: "Team Tasks",
    icon: "list",
    roles: [ROLES.TEAM_LEAD, ROLES.PM, ROLES.ADMIN],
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
 * Whether a role may open a path, judged by the menu: a path under a menu item
 * the role doesn't have is off limits. Paths not in the menu are allowed (the
 * route guard still decides). Used to drop a sign-in "return to" page that the
 * person now signing in can't open (walkthrough bug 40).
 * @param {string} pathname
 * @param {string|object} roleOrUser
 */
export function canRoleOpenPath(pathname, roleOrUser) {
  if (!pathname) return false;
  const matches = navConfig.filter(
    (item) => item?.path && (pathname === item.path || pathname.startsWith(`${item.path}/`))
  );
  if (matches.length === 0) return true;
  const allowed = filterNavForRole(matches, roleOrUser);
  return allowed.length > 0;
}
