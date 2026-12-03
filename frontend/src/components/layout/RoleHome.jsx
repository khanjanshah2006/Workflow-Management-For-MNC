import { lazy, Suspense, useMemo } from "react";
import { Link, Navigate } from "react-router-dom";
import { useAuth } from "../../context/AuthContext";
import { navConfig, filterNavForRole } from "./navConfig";
import Icon from "../ui/Icon";
import { useFirstName } from "../../hooks/useFirstName";

/*
 * Each role's Home page lives in its own feature folder and is owned by whoever builds that area.
 * import.meta.glob only picks up files that exist, so a missing page falls back to the generic
 * home below instead of breaking the build.
 */
const HOME_PAGES = import.meta.glob([
  "../../features/tasks/EmployeeHomePage.jsx",
  "../../features/team_lead/TeamLeadHomePage.jsx",
  "../../features/project_manager/PmHomePage.jsx",
  "../../features/hr/HrHomePage.jsx",
  "../../features/admin/AdminHomePage.jsx",
]);

const HOME_FOR_ROLE = {
  EMPLOYEE: "../../features/tasks/EmployeeHomePage.jsx",
  TEAM_LEAD: "../../features/team_lead/TeamLeadHomePage.jsx",
  PM: "../../features/project_manager/PmHomePage.jsx",
  HR: "../../features/hr/HrHomePage.jsx",
  ADMIN: "../../features/admin/AdminHomePage.jsx",
  SYSTEM_ADMIN: "../../features/admin/AdminHomePage.jsx",
};

const REDIRECT_FOR_ROLE = {
  IT_SUPPORT: "/it-support",
  MNC_EXECUTIVE: "/executive/console",
  CLIENT: "/client/projects",
};

const lazyCache = new Map();
function lazyFrom(loaders, key) {
  if (!loaders[key]) return null;
  if (!lazyCache.has(key)) lazyCache.set(key, lazy(loaders[key]));
  return lazyCache.get(key);
}

export function PageLoading() {
  return (
    <div className="ws-state" role="status" aria-live="polite">
      <span className="spinner-medium" aria-hidden="true" />
      <span>Loading…</span>
    </div>
  );
}

function greeting() {
  const h = new Date().getHours();
  return h < 12 ? "Good morning" : h < 18 ? "Good afternoon" : "Good evening";
}

function GenericHome() {
  const { user, role } = useAuth();
  const links = filterNavForRole(navConfig, role).filter((i) => i.path !== "/dashboard");
  const first = useFirstName(user);
  return (
    <section className="page ws-home">
      <header className="ws-home-head">
        <h1>{first ? `${greeting()}, ${first}` : greeting()}</h1>
        <p className="page-description">Pick up where you left off.</p>
      </header>
      <div className="ws-home-links">
        {links.map((item) => (
          <Link key={item.path} to={item.path} className="ws-home-link">
            <Icon name={item.icon} size={18} />
            <span>{item.label}</span>
            <Icon name="chevronRight" size={14} className="ws-home-link-arrow" />
          </Link>
        ))}
      </div>
    </section>
  );
}

export default function RoleHome() {
  const { role } = useAuth();
  const redirect = REDIRECT_FOR_ROLE[role];
  const Page = useMemo(() => lazyFrom(HOME_PAGES, HOME_FOR_ROLE[role]), [role]);

  if (redirect) return <Navigate to={redirect} replace />;
  if (!Page) return <GenericHome />;
  return (
    <Suspense fallback={<PageLoading />}>
      <Page />
    </Suspense>
  );
}

/* HR Employees page; shows a holding panel until the file exists. */
const EMPLOYEE_PAGES = import.meta.glob("../../features/hr/employees/EmployeesPage.jsx");

export function HrEmployeesRoute() {
  const Page = lazyFrom(EMPLOYEE_PAGES, "../../features/hr/employees/EmployeesPage.jsx");
  if (!Page) {
    return (
      <section className="page">
        <h1>Employees</h1>
        <p className="page-description">Employee records are being built. Check back soon.</p>
      </section>
    );
  }
  return (
    <Suspense fallback={<PageLoading />}>
      <Page />
    </Suspense>
  );
}
