import {
  BrowserRouter,
  Routes,
  Route,
  Navigate,
  useLocation,
} from "react-router-dom";
import {
  QueryClient,
  QueryClientProvider,
} from "@tanstack/react-query";
import { AuthProvider, useAuth } from "./context/AuthContext";
import ProtectedRoute from "./components/common/ProtectedRoute";
import ToastProvider from "./components/common/Toast";
import LoginPage from "./features/auth/LoginPage";
import MfaChallengePage from "./features/auth/MfaChallengePage";
import MfaSetupPage from "./features/auth/MfaSetupPage";
import LandingPage from "./features/landing/LandingPage";
import AppLayout from "./components/layout/AppLayout";
import RoleHome, { HrEmployeesRoute } from "./components/layout/RoleHome";
import ProjectListPage from "./features/projects/ProjectListPage";
import ProjectDetailPage from "./features/projects/ProjectDetailPage";
import TeamRosterPage from "./features/team/TeamRosterPage";
import SecurityOpsPage from "./features/admin/SecurityOpsPage";
import UserManagementPage from "./features/admin/UserManagementPage";
import ProfilePage from "./features/profile/ProfilePage";
import ITSupportDashboard from "./features/support/ITSupportDashboard";
import ReporterSupportPage from "./features/support/ReporterSupportPage";
import MyTasksPage from "./features/tasks/MyTasksPage";
import TeamLeadTaskWorkspace from "./features/team_lead/TeamLeadTaskWorkspace";
import TeamLeaveTriagePage from "./features/team_lead/TeamLeaveTriagePage";
import LeaveDashboardPage from "./features/leave/LeaveDashboardPage";
import LeavePolicyAdminPage from "./features/hr/LeavePolicyAdminPage";
import DepartmentTeamsPage from "./features/hr/teams/DepartmentTeamsPage";
import PMRiskDashboardPage from "./features/project_manager/PMRiskDashboardPage";
import ExecutiveConsolePage from "./features/executive/ExecutiveConsolePage";
import SkillRequestQueuePage from "./features/skills/SkillRequestQueuePage";
import { ROUTES } from "./routes.js";
import { LEAVE_SELF_SERVICE_ROLES } from "./components/layout/navConfig.js";
import ClientPortalLayout from "./features/client_portal/ClientPortalLayout";
import ClientProjectListPage from "./features/client_portal/ClientProjectListPage";
import ClientProjectDetailPage from "./features/client_portal/ClientProjectDetailPage";
import AccountSecurityPage from "./features/account/AccountSecurityPage";
import NotificationsPage from "./features/notifications/NotificationsPage";
import {
  ROLES,
  INTERNAL_ROLES,
  PLATFORM_ADMINS,
  IT_STAFF,
  getHomeRouteForRole,
  isClient,
} from "./auth/session";
import "./App.css";

// Data stays fresh for 15 s, so a page that re-mounts while the session settles
// doesn't fire the same request several times. Saves still invalidate explicitly.
const queryClient = new QueryClient({
  defaultOptions: { queries: { staleTime: 15 * 1000 } },
});

function RootRedirect() {
  const { isAuthenticated, role, isLoading } = useAuth();
  const location = useLocation();

  if (isLoading) {
    return (
      <div className="ws-state" role="status" aria-live="polite" style={{ minHeight: "60vh" }}>
        <span className="spinner-medium" aria-hidden="true" />
        <span>Checking your sign-in…</span>
      </div>
    );
  }

  if (!isAuthenticated) {
    return <LandingPage />;
  }

  const requestedFrom = location.state?.from?.pathname || location.state?.from;
  const targetPath =
    requestedFrom && requestedFrom !== "/" && requestedFrom !== "/login"
      ? requestedFrom
      : getHomeRouteForRole(role);

  return <Navigate to={targetPath} replace />;
}

/**
 * Shell for pages every signed-in role can open: clients keep the client portal
 * shell, everyone else gets the internal AppLayout.
 */
function RoleShell() {
  const { role } = useAuth();
  return isClient(role) ? <ClientPortalLayout /> : <AppLayout />;
}

function PagePlaceholder({ title, description }) {
  return (
    <section className="page">
      <div className="page-eyebrow">WORKSPACE</div>
      <h1>{title}</h1>
      <p className="page-description">{description}</p>

      <div className="placeholder-panel">
        <div className="placeholder-symbol">✳</div>
        <h2>{title} page</h2>
        <p>
          The shared layout and routing are ready. Feature-specific content
          will be added in the relevant development task.
        </p>
        <span className="status-label">Foundation in progress</span>
      </div>
    </section>
  );
}

function NotFound() {
  return (
    <PagePlaceholder
      title="Page not found"
      description="The requested route does not exist."
    />
  );
}

function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <AuthProvider>
          <ToastProvider>
            <Routes>
              {/* Public Login Route */}
              <Route path="/login" element={<LoginPage />} />
              {/* S9-FE-2: MFA steps (public; need a pending MFA token held in memory) */}
              <Route path="/login/mfa" element={<MfaChallengePage />} />
              <Route path="/login/mfa-setup" element={<MfaSetupPage />} />

              {/* Root route: role-based home redirection */}
              <Route path="/" element={<RootRedirect />} />

              {/* Client Portal Route Tree (strictly outside internal AppLayout shell) */}
              {/* S6-FE-1: Client Deliverables & Feedback (US-20, US-21, US-22, US-41) */}
              <Route
                path="/client"
                element={
                  <ProtectedRoute allowedRoles={[ROLES.CLIENT]}>
                    <ClientPortalLayout />
                  </ProtectedRoute>
                }
              >
                <Route index element={<Navigate to="/client/projects" replace />} />
                <Route path="projects" element={<ClientProjectListPage />} />
                <Route path="projects/:projectId" element={<ClientProjectDetailPage />} />
                <Route path="notifications" element={<NotificationsPage />} />
                <Route path="*" element={<Navigate to="/client/projects" replace />} />
              </Route>

              {/* Cross-cutting: Account Security & Notifications, open to every signed-in role */}
              <Route
                element={
                  <ProtectedRoute>
                    <RoleShell />
                  </ProtectedRoute>
                }
              >
                <Route path="/account/security" element={<AccountSecurityPage />} />
                <Route path={ROUTES.NOTIFICATIONS} element={<NotificationsPage />} />
              </Route>

              {/* Guarded Internal Application Shell: requires internal role */}
              <Route
                element={
                  <ProtectedRoute allowedRoles={INTERNAL_ROLES}>
                    <AppLayout />
                  </ProtectedRoute>
                }
              >
                {/* Each role's home page (RoleHome picks the page by role) */}
                <Route
                  path="/dashboard"
                  element={
                    <ProtectedRoute allowedRoles={INTERNAL_ROLES}>
                      <RoleHome />
                    </ProtectedRoute>
                  }
                />

                {/* HR employee records */}
                <Route
                  path={ROUTES.HR_EMPLOYEES}
                  element={
                    <ProtectedRoute allowedRoles={[ROLES.HR, ROLES.ADMIN]}>
                      <HrEmployeesRoute />
                    </ProtectedRoute>
                  }
                />

                {/* Projects: Guarded & role permitted */}
                <Route
                  path="/projects"
                  element={
                    <ProtectedRoute allowedRoles={[ROLES.PM, ROLES.ADMIN]}>
                      <ProjectListPage />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="/projects/:projectId"
                  element={
                    <ProtectedRoute allowedRoles={[ROLES.PM, ROLES.ADMIN]}>
                      <ProjectDetailPage />
                    </ProtectedRoute>
                  }
                />

                {/* Team Roster: Guarded for internal roles */}
                <Route
                  path="/team"
                  element={
                    <ProtectedRoute allowedRoles={INTERNAL_ROLES}>
                      <TeamRosterPage />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="/team/roster"
                  element={
                    <ProtectedRoute allowedRoles={INTERNAL_ROLES}>
                      <TeamRosterPage />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="/teams/:teamId/roster"
                  element={
                    <ProtectedRoute allowedRoles={INTERNAL_ROLES}>
                      <TeamRosterPage />
                    </ProtectedRoute>
                  }
                />

                {/* S1-FE-2 routes */}
                {/* S1-FE-3 routes */}

                {/* Tasks: Guarded for internal roles */}
                <Route
                  path="/tasks"
                  element={
                    <ProtectedRoute allowedRoles={INTERNAL_ROLES}>
                      <MyTasksPage />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="/team-lead/tasks"
                  element={
                    <ProtectedRoute allowedRoles={[ROLES.TEAM_LEAD, ROLES.PM, ROLES.ADMIN]}>
                      <TeamLeadTaskWorkspace />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="/tasks/team"
                  element={
                    <ProtectedRoute allowedRoles={[ROLES.TEAM_LEAD, ROLES.PM, ROLES.ADMIN]}>
                      <TeamLeadTaskWorkspace />
                    </ProtectedRoute>
                  }
                />

                {/* Support: Reporter portal for all internal employees (US-26 / S8-FE-3) */}
                <Route
                  path="/support"
                  element={
                    <ProtectedRoute allowedRoles={INTERNAL_ROLES}>
                      <ReporterSupportPage />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="/support/tickets"
                  element={
                    <ProtectedRoute allowedRoles={INTERNAL_ROLES}>
                      <ReporterSupportPage />
                    </ProtectedRoute>
                  }
                />

                {/* IT Support Triage Queue: Guarded strictly for IT staff (US-27, US-28 / S8-FE-3) */}
                <Route
                  path="/it-support"
                  element={
                    <ProtectedRoute allowedRoles={IT_STAFF}>
                      <ITSupportDashboard />
                    </ProtectedRoute>
                  }
                />

                {/* S8-FE-3 routes */}

                {/* Profile: Guarded for internal roles */}
                <Route
                  path="/profile"
                  element={
                    <ProtectedRoute allowedRoles={INTERNAL_ROLES}>
                      <ProfilePage />
                    </ProtectedRoute>
                  }
                />

                {/* S2-FE-2 routes */}
                {/* S3-FE-5 routes */}

                {/* Admin: Guarded & role permitted */}
                <Route
                  path="/admin"
                  element={
                    <ProtectedRoute allowedRoles={PLATFORM_ADMINS}>
                      <Navigate to="/admin/users" replace />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="/admin/users"
                  element={
                    <ProtectedRoute allowedRoles={PLATFORM_ADMINS}>
                      <UserManagementPage />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="/admin/security"
                  element={
                    <ProtectedRoute allowedRoles={PLATFORM_ADMINS}>
                      <SecurityOpsPage />
                    </ProtectedRoute>
                  }
                />

                {/* S9-FE-2 routes: /login/mfa, /login/mfa-setup and /account/security are registered above */}

                {/* S4-FE-1 routes (Employee Leave Application & History: /leave) */}
                <Route
                  path="/leave"
                  element={
                    <ProtectedRoute allowedRoles={LEAVE_SELF_SERVICE_ROLES}>
                      <LeaveDashboardPage />
                    </ProtectedRoute>
                  }
                />
                {/* S4-FE-2 routes (Team Lead Leave Triage & Conflict Calendar: /team-lead/leave) */}
                <Route
                  path="/team-lead/leave"
                  element={
                    <ProtectedRoute allowedRoles={[ROLES.TEAM_LEAD, ROLES.HR, ROLES.ADMIN]}>
                      <TeamLeaveTriagePage />
                    </ProtectedRoute>
                  }
                />
                {/* S4-FE-3 routes (HR Leave Policy & Quota Admin: /hr/leave-policies) */}
                <Route
                  path="/hr/leave-policies"
                  element={
                    <ProtectedRoute allowedRoles={[ROLES.HR, ROLES.ADMIN]}>
                      <LeavePolicyAdminPage />
                    </ProtectedRoute>
                  }
                />
                {/* S1-FE-2 routes (HR Department Teams Console: /hr/teams) */}
                <Route
                  path={ROUTES.HR_TEAMS}
                  element={
                    <ProtectedRoute allowedRoles={[ROLES.HR, ROLES.ADMIN]}>
                      <DepartmentTeamsPage />
                    </ProtectedRoute>
                  }
                />
                {/* US-34 / Issue #161 routes (Skill Change Proposals Review Queue: /skill-requests) */}
                <Route
                  path={ROUTES.SKILL_REQUESTS}
                  element={
                    <ProtectedRoute allowedRoles={[ROLES.HR, ROLES.TEAM_LEAD, ROLES.ADMIN, ROLES.SYSTEM_ADMIN]}>
                      <SkillRequestQueuePage />
                    </ProtectedRoute>
                  }
                />
                {/* S5-FE-1 routes (PM Risk & Delivery Dashboard: /pm/risk-dashboard) */}
                <Route
                  path="/pm/risk-dashboard"
                  element={
                    <ProtectedRoute allowedRoles={[ROLES.PM, ROLES.ADMIN]}>
                      <PMRiskDashboardPage />
                    </ProtectedRoute>
                  }
                />

                {/* Executive: Guarded & MNC_EXECUTIVE, ADMIN, SYSTEM_ADMIN permitted */}
                {/* S7-FE-1 routes (MNC Executive Dashboard & Export: /executive/console) */}
                <Route
                  path="/executive"
                  element={
                    <ProtectedRoute allowedRoles={[ROLES.MNC_EXECUTIVE, ROLES.ADMIN, ROLES.SYSTEM_ADMIN]}>
                      <Navigate to="/executive/console" replace />
                    </ProtectedRoute>
                  }
                />
                <Route
                  path="/executive/console"
                  element={
                    <ProtectedRoute allowedRoles={[ROLES.MNC_EXECUTIVE, ROLES.ADMIN, ROLES.SYSTEM_ADMIN]}>
                      <ExecutiveConsolePage />
                    </ProtectedRoute>
                  }
                />

                <Route path="*" element={<NotFound />} />
              </Route>
            </Routes>
          </ToastProvider>
        </AuthProvider>
      </BrowserRouter>
    </QueryClientProvider>
  );
}

export default App;
