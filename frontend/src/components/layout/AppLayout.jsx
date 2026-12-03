import { useEffect, useRef, useState } from "react";
import { Link, NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import NotificationBell from "../common/NotificationBell";
import Icon, { LogoMark } from "../ui/Icon";
import { useTheme } from "../ui/useTheme";
import { useAuth } from "../../context/AuthContext";
import { navConfig, filterNavForRole, hideUnusableNavItems, ROLE_LABELS } from "./navConfig";
import { ROUTES } from "../../routes";
import PageSearch from "./PageSearch";

const SIDEBAR_WIDTH_KEY = "ws-sidebar-width";
const SIDEBAR_MIN = 200;
const SIDEBAR_MAX = 360;

function readSidebarWidth() {
  try {
    const n = Number(localStorage.getItem(SIDEBAR_WIDTH_KEY));
    return n >= SIDEBAR_MIN && n <= SIDEBAR_MAX ? n : null;
  } catch {
    return null;
  }
}

function initialsOf(user) {
  // With no name, use only the part of the email before "@" (adminkhanjanshah@worksphere
  // gave "AW", mixing in the company domain, G-8).
  const name = user?.full_name || (user?.email || "").split("@")[0];
  const parts = name.split(/[\s._-]+/).filter(Boolean);
  return ((parts[0]?.[0] || "U") + (parts[1]?.[0] || "")).toUpperCase();
}

export default function AppLayout() {
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  // Drag the sidebar's right edge to resize it; the width is remembered per browser.
  const [sidebarWidth, setSidebarWidth] = useState(readSidebarWidth);
  const dragging = useRef(false);

  const startResize = (e) => {
    e.preventDefault();
    dragging.current = true;
    const onMove = (ev) => {
      if (!dragging.current) return;
      setSidebarWidth(Math.min(SIDEBAR_MAX, Math.max(SIDEBAR_MIN, ev.clientX)));
    };
    const onUp = () => {
      dragging.current = false;
      window.removeEventListener("pointermove", onMove);
      window.removeEventListener("pointerup", onUp);
    };
    window.addEventListener("pointermove", onMove);
    window.addEventListener("pointerup", onUp);
  };

  const nudgeWidth = (delta) =>
    setSidebarWidth((w) => Math.min(SIDEBAR_MAX, Math.max(SIDEBAR_MIN, (w || 232) + delta)));

  useEffect(() => {
    if (sidebarWidth == null) return;
    try {
      localStorage.setItem(SIDEBAR_WIDTH_KEY, String(sidebarWidth));
    } catch {
      // Storage may be blocked; the width just won't be remembered.
    }
  }, [sidebarWidth]);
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

  const activeNavigation = hideUnusableNavItems(filterNavForRole(navConfig, role), user);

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
      : location.pathname.startsWith("/notifications")
      ? "Notifications"
      : location.pathname.startsWith("/executive")
      ? "Executive Console"
      : "Home");

  const displayName = user?.full_name || user?.email || "Signed in";
  const roleLabel = ROLE_LABELS[role] || role || "User";

  // Browser tab shows the page name, e.g. "User Admin · WorkSphere".
  useEffect(() => {
    document.title = currentPage && currentPage !== "Home" ? `${currentPage} · WorkSphere` : "WorkSphere";
  }, [currentPage]);

  const searchablePages = [
    ...activeNavigation.map(({ path, label }) => ({ path, label })),
    { path: ROUTES.ACCOUNT_SECURITY, label: "Account Security" },
    { path: "/notifications", label: "Notifications" },
  ];

  return (
    <div
      className={`app-shell ${collapsed ? "sidebar-collapsed" : ""} ${
        mobileOpen ? "mobile-nav-open" : ""
      }`}
    >
      <a href="#main-content" className="skip-link">
        Skip to content
      </a>
      {mobileOpen && (
        <button
          className="mobile-backdrop"
          aria-label="Close navigation"
          onClick={() => setMobileOpen(false)}
        />
      )}

      <aside
        className="sidebar"
        style={sidebarWidth && !collapsed ? { "--sidebar-w": `${sidebarWidth}px` } : undefined}
      >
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
          <Link
            to="/profile"
            className="sidebar-user"
            title={`${user?.email || displayName} · ${roleLabel} · Open my profile`}
            aria-label={`My profile: ${displayName}, ${roleLabel}`}
            onClick={() => setMobileOpen(false)}
          >
            <span className="user-avatar" aria-hidden="true">{initialsOf(user)}</span>
            <span className="sidebar-user-text">
              <span className="sidebar-user-name">{displayName}</span>
              <span className="sidebar-user-role">{roleLabel}</span>
            </span>
          </Link>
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
        {!collapsed && (
          <div
            className="sidebar-resizer"
            role="separator"
            aria-orientation="vertical"
            aria-label="Resize sidebar (drag, or use the arrow keys)"
            aria-valuemin={SIDEBAR_MIN}
            aria-valuemax={SIDEBAR_MAX}
            aria-valuenow={sidebarWidth || 232}
            tabIndex={0}
            onPointerDown={startResize}
            onDoubleClick={() => setSidebarWidth(null)}
            onKeyDown={(e) => {
              if (e.key === "ArrowLeft") nudgeWidth(-16);
              if (e.key === "ArrowRight") nudgeWidth(16);
            }}
          />
        )}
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
            <PageSearch pages={searchablePages} />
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

        <main className="main-content" id="main-content" tabIndex={-1}>
          <Outlet />
        </main>
      </div>
    </div>
  );
}
