import { ROLES } from "../../auth/session.js";

/**
 * Which rosters a role may read. Mirrors the backend rule in
 * departments/service.py `_assert_team_access`:
 * - HR, Admin and PM can read any team's roster.
 * - Team Leads (and Employee accounts that lead a team) can read the teams they lead.
 * - Every other role is refused.
 *
 * @param {string} role normalized role
 * @returns {"all" | "led" | "none"}
 */
export function rosterScope(role) {
  if (role === ROLES.HR || role === ROLES.ADMIN || role === ROLES.PM) return "all";
  if (role === ROLES.TEAM_LEAD || role === ROLES.EMPLOYEE) return "led";
  return "none";
}

/**
 * Teams the user can open, active only, sorted by name.
 *
 * @param {Array<{ team_id: number, name: string, status?: string }>} allTeams
 * @param {"all" | "led" | "none"} scope
 * @param {Array<number|string>} ledTeamIds
 */
export function visibleRosterTeams(allTeams, scope, ledTeamIds = []) {
  if (scope === "none" || !Array.isArray(allTeams)) return [];
  const led = new Set((ledTeamIds || []).map(String));
  return allTeams
    .filter((t) => t && t.team_id != null)
    .filter((t) => !t.status || String(t.status).toUpperCase() === "ACTIVE")
    .filter((t) => scope === "all" || led.has(String(t.team_id)))
    .sort((a, b) => String(a.name || "").localeCompare(String(b.name || "")));
}

/**
 * The team to show: the requested one when the user can open it, otherwise the first available team.
 *
 * @param {string|number|null|undefined} requestedId
 * @param {Array<{ team_id: number }>} teams
 * @returns {{ teamId: string | null, requestedMissing: boolean }}
 */
export function pickRosterTeam(requestedId, teams) {
  const requested = requestedId == null || requestedId === "" ? null : String(requestedId);
  const match = requested && teams.find((t) => String(t.team_id) === requested);
  if (match) return { teamId: requested, requestedMissing: false };
  return {
    teamId: teams.length ? String(teams[0].team_id) : null,
    requestedMissing: Boolean(requested),
  };
}
