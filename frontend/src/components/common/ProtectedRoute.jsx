import React from "react";
import { Link, Navigate, useLocation, useNavigate, Outlet } from "react-router-dom";
import { useAuth } from "../../context/AuthContext";
import { normalizeRole, getHomeRouteForRole } from "../../auth/session";
import { ROLE_LABELS } from "../layout/navConfig";
import Icon from "../ui/Icon";

/**
 * "No access" page. It can be shown outside the app shell (e.g. a client page
 * opened by staff), so it carries its own way out: home and sign out (G-58), and
 * names the role in words (G-59).
 */
export function NoAccessPage({ role }) {
  const { logout } = useAuth();
  const navigate = useNavigate();
  const norm = normalizeRole(role || "");
  const roleName = ROLE_LABELS[norm] || "your role";
  const signOut = async () => {
    navigate("/login", { replace: true });
    await logout();
  };
  return (
    <section className="page no-access-page">
      <div className="page-eyebrow">ACCESS</div>
      <h1>403 — You can't open this page</h1>
      <p className="page-description">
        This page isn't available to the {roleName} role.
      </p>
      <div className="placeholder-panel">
        <div className="placeholder-symbol"><Icon name="lock" size={14} /></div>
        <h2>Not part of your workspace</h2>
        <p>If you think you need it, ask your manager or administrator.</p>
        <div className="no-access-actions">
          <Link className="btn btn-primary" to={getHomeRouteForRole(norm) || "/"}>
            Go to my home page
          </Link>
          <button type="button" className="btn btn-secondary" onClick={signOut}>
            Sign out
          </button>
        </div>
      </div>
    </section>
  );
}

/**
 * Route protection wrapper.
 * - Redirects unauthenticated requests to /login, saving current path in location state.
 * - Validates permitted roles if allowedRoles is provided.
 */
export const ProtectedRoute = ({ children, allowedRoles = [] }) => {
  const { isAuthenticated, role, user, isLoading } = useAuth();
  const location = useLocation();

  if (isLoading) {
    return (
      <div style={{ display: "grid", placeItems: "center", minHeight: "60vh" }}>
        <div style={{ textAlign: "center" }}>
          <div className="placeholder-symbol" style={{ fontSize: "2rem" }}><Icon name="star" size={14} /></div>
          <p style={{ marginTop: "12px", color: "#64748b", fontSize: "14px", fontWeight: "500" }}>
            Verifying authentication...
          </p>
        </div>
      </div>
    );
  }

  // Acceptance Criteria: Redirect to /login if unauthenticated
  if (!isAuthenticated) {
    // The page asked for travels in the URL too (?next=), so it survives a reload
    // of the sign-in page and the user lands back on it (G-53).
    const next = `${location.pathname}${location.search}`;
    return (
      <Navigate to={`/login?next=${encodeURIComponent(next)}`} state={{ from: location }} replace />
    );
  }

  // A password chosen by an admin or HR must be replaced before anything else.
  if (user?.must_change_password && location.pathname !== "/account/security") {
    return <Navigate to="/account/security" replace />;
  }

  // Acceptance Criteria: Check permitted roles
  if (allowedRoles && allowedRoles.length > 0) {
    const currentNorm = normalizeRole(role || user?.user_type || user?.role || "");
    const isAuthorized = allowedRoles.some((allowed) => {
      const allowedNorm = normalizeRole(allowed);
      return allowedNorm === currentNorm;
    });

    if (!isAuthorized) {
      return <NoAccessPage role={role || user?.user_type} />;
    }
  }

  return children ? children : <Outlet />;
};

export default ProtectedRoute;
