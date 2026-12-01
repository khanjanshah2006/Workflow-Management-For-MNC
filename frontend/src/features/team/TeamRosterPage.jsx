import { useMemo } from "react";
import { useNavigate, useParams, useSearchParams } from "react-router-dom";
import { useQuery, useQueries } from "@tanstack/react-query";
import { teamApi, getDepartments, getDepartmentTeams } from "../../api/teamApi.js";
import { useAuth } from "../../context/AuthContext";
import { normalizeRole } from "../../auth/session.js";
import Icon from "../../components/ui/Icon";
import { rosterScope, visibleRosterTeams, pickRosterTeam } from "./rosterTeams.js";

/**
 * TeamRosterPage (US-37: [S1-FE-4] Team Lead Team Roster View)
 *
 * Shows the members of a team. The team list comes from the API, never a fixed list:
 * - HR, Admin and PM can pick any active team.
 * - Team Leads see the teams they lead (`led_team_ids` from /auth/me).
 * - Other roles get a clear "no access" message instead of a 403 error.
 *
 * The team can be given as /teams/:teamId/roster or /team?teamId=; if it isn't one the
 * user can open (for example a deleted team), the first available team is shown instead.
 */
export default function TeamRosterPage() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const params = useParams();
  const [searchParams, setSearchParams] = useSearchParams();

  const role = normalizeRole(user?.role || user?.user_type);
  const scope = rosterScope(role);
  const ledTeamIds = useMemo(() => (Array.isArray(user?.led_team_ids) ? user.led_team_ids : []), [user]);
  const canLoadTeams = scope === "all" || (scope === "led" && ledTeamIds.length > 0);

  // 1) Real teams, from every department.
  const deptsQuery = useQuery({
    queryKey: ["departments"],
    queryFn: getDepartments,
    enabled: canLoadTeams,
  });
  const departments = Array.isArray(deptsQuery.data) ? deptsQuery.data : [];
  const deptTeamQueries = useQueries({
    queries: departments.map((d) => ({
      queryKey: ["departmentTeams", d.dept_id, false],
      queryFn: () => getDepartmentTeams(d.dept_id, { includeDisbanded: false }),
      enabled: canLoadTeams && Boolean(d.dept_id),
      staleTime: 30000,
    })),
  });

  const teamsLoading = canLoadTeams && (deptsQuery.isLoading || deptTeamQueries.some((q) => q.isLoading));
  const teamsError = deptsQuery.error || deptTeamQueries.find((q) => q.error)?.error || null;
  const teams = visibleRosterTeams(
    deptTeamQueries.flatMap((q) => (Array.isArray(q.data) ? q.data : [])),
    scope,
    ledTeamIds
  );

  // 2) Which team to show.
  const requestedId = params.teamId || searchParams.get("teamId");
  const { teamId, requestedMissing } = pickRosterTeam(requestedId, teams);
  const activeTeam = teams.find((t) => String(t.team_id) === teamId);

  // 3) That team's members.
  const membersQuery = useQuery({
    queryKey: ["teamRoster", teamId],
    queryFn: async () => {
      const raw = await teamApi.getTeamMembers(teamId);
      return (Array.isArray(raw) ? raw : []).map((m) => teamApi.normalizeMember(m));
    },
    enabled: Boolean(teamId),
    retry: (count, err) => err?.status !== 403 && err?.status !== 404 && count < 2,
  });
  const members = membersQuery.data || [];

  const handleTeamChange = (newTeamId) => {
    if (params.teamId) navigate(`/teams/${newTeamId}/roster`);
    else setSearchParams({ teamId: newTeamId });
  };

  const refresh = () => {
    if (teamsError) {
      deptsQuery.refetch();
      deptTeamQueries.forEach((q) => q.refetch());
    } else {
      membersQuery.refetch();
    }
  };

  const busy = teamsLoading || membersQuery.isFetching;
  const membersLoading = teamsLoading || (Boolean(teamId) && membersQuery.isLoading);

  let notice = null;
  if (scope === "none") {
    notice = {
      icon: "people",
      title: "Team rosters aren't available for your role",
      text: "Rosters can be opened by Team Leads for their own teams, and by HR, Project Managers and Administrators.",
    };
  } else if (!teamsLoading && !teamsError && teams.length === 0) {
    notice =
      scope === "led"
        ? {
            icon: "people",
            title: "You don't lead a team yet",
            text: "When HR makes you the lead of a team, its roster will appear here.",
          }
        : {
            icon: "people",
            title: "No active teams yet",
            text: "Teams created by HR under a department will appear here.",
          };
  }

  return (
    <section className="page roster-page-container">
      {/* A. PAGE HEADER */}
      <div className="page-header-row">
        <div>
          <div className="page-eyebrow">TEAM WORKSPACE</div>
          <h1 className="page-main-heading">Team Roster</h1>
          <p className="page-description">
            View and monitor your assigned team members, contact information, roles, and active status.
          </p>
        </div>

        {teams.length > 0 && (
          <div className="roster-header-actions">
            <div className="team-badge-container">
              <label htmlFor="team-select" className="team-context-label">
                Active Team:
              </label>
              <select
                id="team-select"
                className="team-select-dropdown"
                value={teamId || ""}
                onChange={(e) => handleTeamChange(e.target.value)}
                title="Select team to view roster"
              >
                {teams.map((t) => (
                  <option key={t.team_id} value={String(t.team_id)}>
                    {t.name}
                  </option>
                ))}
              </select>
            </div>

            <button
              type="button"
              className="roster-refresh-button"
              onClick={refresh}
              disabled={busy}
              title="Refresh team roster data from API"
            >
              {busy ? "Refreshing..." : "Refresh"}
            </button>
          </div>
        )}
      </div>

      {/* B. NO ACCESS / NO TEAMS */}
      {notice && (
        <div className="roster-empty-state">
          <div className="empty-symbol"><Icon name={notice.icon} size={14} /></div>
          <h3 className="empty-title">{notice.title}</h3>
          <p className="empty-description">{notice.text}</p>
        </div>
      )}

      {/* C. ERROR STATE */}
      {(teamsError || membersQuery.error) && (
        <div className="roster-error-banner" role="alert">
          <div className="error-banner-icon"><Icon name="risk" size={14} /></div>
          <div className="error-banner-content">
            <h4 className="error-banner-title">
              {teamsError ? "Unable to load your teams" : "Unable to fetch team members"}
            </h4>
            <p className="error-banner-desc">{(teamsError || membersQuery.error)?.message}</p>
          </div>
          <button type="button" className="retry-button" onClick={refresh} disabled={busy}>
            {busy ? "Retrying..." : "Retry"}
          </button>
        </div>
      )}

      {requestedMissing && teamId && activeTeam && (
        <p className="page-description" role="status">
          The team in the link isn&apos;t one you can open, so {activeTeam.name} is shown instead.
        </p>
      )}

      {/* D. LOADING STATE (SKELETON CARDS) */}
      {!notice && membersLoading && (
        <div className="roster-section">
          <div className="section-meta-row">
            <div className="skeleton-line skeleton-title" style={{ width: "160px", height: "18px" }} />
          </div>
          <div className="team-cards-grid" aria-busy="true" aria-label="Loading team members">
            {[1, 2, 3, 4].map((i) => (
              <div key={i} className="team-member-card skeleton-card">
                <div className="card-top-row">
                  <div className="skeleton-circle" />
                  <div className="skeleton-badge" />
                </div>
                <div className="card-body">
                  <div className="skeleton-line skeleton-name" />
                  <div className="skeleton-line skeleton-role" />
                  <div className="skeleton-line skeleton-email" />
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* E. EMPTY TEAM */}
      {activeTeam && membersQuery.isSuccess && members.length === 0 && (
        <div className="roster-empty-state">
          <div className="empty-symbol"><Icon name="people" size={14} /></div>
          <h3 className="empty-title">No team members found</h3>
          <p className="empty-description">
            {activeTeam.name} has no active members yet. When members are added to the team, they will appear here.
          </p>
        </div>
      )}

      {/* F. DATA STATE: TEAM MEMBER CARDS */}
      {activeTeam && membersQuery.isSuccess && members.length > 0 && (
        <div className="roster-section">
          <div className="section-meta-row">
            <h2 className="section-heading">
              {activeTeam.name} ({members.length})
            </h2>
          </div>

          <div className="team-cards-grid">
            {members.map((member) => {
              const isActive = member.status === "ACTIVE";
              const initials = member.name
                ? member.name
                    .split(" ")
                    .map((n) => n[0])
                    .slice(0, 2)
                    .join("")
                    .toUpperCase()
                : "EM";

              return (
                <div key={member.id} className="team-member-card">
                  <div className="card-top-row">
                    <div className="member-avatar" aria-hidden="true">
                      {initials}
                    </div>

                    <span className={`status-badge ${isActive ? "status-badge-active" : "status-badge-inactive"}`}>
                      <span className={`status-dot ${isActive ? "status-dot-active" : "status-dot-inactive"}`} />
                      {isActive ? "Active" : "Inactive"}
                    </span>
                  </div>

                  <div className="card-body">
                    <h3 className="member-name">{member.name}</h3>
                    <div className="member-role">{member.role}</div>

                    <div className="member-contact">
                      <span className="contact-icon" aria-hidden="true"><Icon name="comment" size={14} /></span>
                      <a href={`mailto:${member.email}`} className="member-email" title={`Send email to ${member.email}`}>
                        {member.email}
                      </a>
                    </div>

                    {member.joined_on && (
                      <div className="member-footer-info">
                        <span className="footer-label">Joined:</span>
                        <span className="footer-value">{member.joined_on}</span>
                      </div>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      )}
    </section>
  );
}
