import { useState } from "react";
import { Link, NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import NotificationBell from "../common/NotificationBell";
import Icon, { LogoMark } from "../ui/Icon";
import { useTheme } from "../ui/useTheme";
import { useAuth } from "../../context/AuthContext";
import { navConfig, filterNavForRole } from "./navConfig";
import { ROUTES } from "../../routes";

const ROLE_LABELS = {
  EMPLOYEE: "Employee",
  TEAM_LEAD: "Team Lead",
  PM: "Project Manager",
  HR: "HR Manager",
  IT_SUPPORT: "IT Support",
  ADMIN: "Admin",
  SYSTEM_ADMIN: "System Admin",
  MNC_EXECUTIVE: "Executive",
  CLIENT: "Client",
};

function initialsOf(user) {
  const name = user?.full_name || user?.email || "";
  const parts = name.split(/[\s@.]+/).filter(Boolean);
  return ((parts[0]?.[0] || "U") + (parts[1]?.[0] || "")).toUpperCase();
}

export default function AppLayout() {
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const location = useLocation();
  const navigate = useNavigate();
  const { user, role, logout } = useAuth();
  const { theme, toggleTheme } = useTheme();

  const handleLogout = async () => {
    // Leave the page before clearing the session: otherwise the route guard sees
    // a signed-out user here and sends them to /login with a "return to this page"
    // note, and the next person to sign in on this tab lands on our page.
    navigate("/login", { replace: true });
    await logout();
  };

  const activeNavigation = filterNavForRole(navConfig, role);

  const currentPage =
    activeNavigation.find((item) => item.path === location.pathname)?.label ??
    (location.pathname.startsWith("/hr/leave-policies")
      ? "Leave Policies"
      : location.pathname.startsWith("/hr/employees")
      ? "Employees"
      : location.pathname.startsWith("/team-lead/leave")
      ? "Leave Triage"
      : location.pathname.startsWith("/pm")
      ? "Risk Dashboard"
      : location.pathname.startsWith("/team-lead") || location.pathname.startsWith("/tasks/team")
      ? "Team Tasks"
      : location.pathname.startsWith("/team")
      ? "Team Roster"
      : location.pathname.startsWith("/projects")
      ? "Projects"
      : location.pathname.startsWith("/leave")
      ? "Leave Management"
      : location.pathname.startsWith("/support") || location.pathname.startsWith("/it-support")
      ? "IT Support"
      : location.pathname.startsWith("/admin")
      ? "User Admin"
      : location.pathname.startsWith("/account/security")
      ? "Account Security"
      : "Home");

  const displayName = user?.full_name || user?.email || "Signed in";
  const roleLabel = ROLE_LABELS[role] || role || "User";

  return (
    <div
      className={`app-shell ${collapsed ? "sidebar-collapsed" : ""} ${
        mobileOpen ? "mobile-nav-open" : ""
      }`}
    >
      {mobileOpen && (
        <button
          className="mobile-backdrop"
          aria-label="Close navigation"
          onClick={() => setMobileOpen(false)}
        />
      )}

      <aside className="sidebar">
        <div className="brand">
          <LogoMark size={22} />
          <span className="brand-name">WorkSphere</span>
          <button
            className="collapse-button"
            onClick={() => setCollapsed(!collapsed)}
            aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
            title={collapsed ? "Expand sidebar" : "Collapse sidebar"}
          >
            <Icon name={collapsed ? "chevronRight" : "chevronLeft"} size={14} />
          </button>
        </div>

        <nav className="navigation" aria-label="Main navigation">
          {activeNavigation.map((item) => (
            <NavLink
              key={item.path}
              to={item.path}
              title={collapsed ? item.label : undefined}
              className={({ isActive }) =>
                `nav-link ${isActive ? "nav-link-active" : ""}`
              }
              onClick={() => setMobileOpen(false)}
            >
              <span className="nav-icon">
                <Icon name={item.icon} size={16} />
              </span>
              <span className="nav-label">{item.label}</span>
            </NavLink>
          ))}
        </nav>

        <div className="sidebar-bottom">
          <div className="sidebar-user">
            <span className="user-avatar" aria-hidden="true">{initialsOf(user)}</span>
            <span className="sidebar-user-text">
              <span className="sidebar-user-name">{displayName}</span>
              <span className="sidebar-user-role">{roleLabel}</span>
            </span>
          </div>
          <div className="sidebar-actions">
            <Link
              to={ROUTES.ACCOUNT_SECURITY}
              className="sidebar-action account-security-link"
              title="Account security and MFA"
              onClick={() => setMobileOpen(false)}
            >
              <Icon name="lock" size={14} />
              <span className="nav-label">Security</span>
            </Link>
            <button type="button" className="sidebar-action" onClick={handleLogout} title="Sign out">
              <Icon name="logout" size={14} />
              <span className="nav-label">Sign out</span>
            </button>
          </div>
        </div>
      </aside>

      <div className="main-column">
        <header className="topbar">
          <button
            className="mobile-menu-button"
            onClick={() => setMobileOpen(true)}
            aria-label="Open navigation"
          >
            <Icon name="menu" size={18} />
          </button>

          <div className="breadcrumb">
            <strong>{currentPage}</strong>
          </div>

          <div className="topbar-right">
            <div className="topbar-search" role="search" aria-label="Search (coming soon)">
              <Icon name="search" size={14} />
              <span>Search tasks, people, projects</span>
              <kbd>Ctrl K</kbd>
            </div>
            <button
              type="button"
              className="icon-button theme-toggle"
              onClick={toggleTheme}
              aria-label={theme === "dark" ? "Switch to light theme" : "Switch to dark theme"}
              title={theme === "dark" ? "Light theme" : "Dark theme"}
            >
              <Icon name={theme === "dark" ? "sun" : "moon"} size={16} />
            </button>
            <NotificationBell />
          </div>
        </header>

        <main className="main-content">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
