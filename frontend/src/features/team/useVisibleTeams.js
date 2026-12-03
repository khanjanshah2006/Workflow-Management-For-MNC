import { useQueries, useQuery } from "@tanstack/react-query";
import { getDepartments, getDepartmentTeams } from "../../api/teamApi";
import { normalizeRole } from "../../auth/session";
import { rosterScope, visibleRosterTeams } from "./rosterTeams";

/**
 * Active teams the signed-in user may work with, with their names: every team for
 * HR / Admin / PM, the led teams for a Team Lead. Shares the roster page's cached
 * queries. Used wherever a team was picked or shown by number (R2-5).
 * @param {Object|null} user
 * @param {boolean} [enabled]
 * @returns {{ teams: Array<{team_id:number,name:string}>, isLoading: boolean }}
 */
export function useVisibleTeams(user, enabled = true) {
  const scope = rosterScope(normalizeRole(user?.role || user?.user_type));
  const ledTeamIds = Array.isArray(user?.led_team_ids) ? user.led_team_ids : [];
  const canLoad = enabled && (scope === "all" || (scope === "led" && ledTeamIds.length > 0));

  const deptsQuery = useQuery({ queryKey: ["departments"], queryFn: getDepartments, enabled: canLoad });
  const departments = Array.isArray(deptsQuery.data) ? deptsQuery.data : [];
  const teamQueries = useQueries({
    queries: departments.map((d) => ({
      queryKey: ["departmentTeams", d.dept_id, false],
      queryFn: () => getDepartmentTeams(d.dept_id, { includeDisbanded: false }),
      enabled: canLoad && Boolean(d.dept_id),
      staleTime: 30000,
    })),
  });

  const teams = visibleRosterTeams(
    teamQueries.flatMap((q) => (Array.isArray(q.data) ? q.data : [])),
    scope,
    ledTeamIds
  );
  return { teams, isLoading: canLoad && (deptsQuery.isLoading || teamQueries.some((q) => q.isLoading)) };
}
