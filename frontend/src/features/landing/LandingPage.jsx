import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import Icon, { LogoMark } from "../../components/ui/Icon";
import { useLightTheme } from "../../components/ui/useTheme";
import { ROLES, FLOW, LOAD, AUDIT, SECURITY, MILESTONES, PORTAL_TOGGLES, EXEC } from "./landingContent";
import "./landing.css";

const OFFICES = [
  { city: "Bengaluru", tz: "Asia/Kolkata", abbr: "IST" },
  { city: "Berlin", tz: "Europe/Berlin", abbr: "CET" },
  { city: "Austin", tz: "America/Chicago", abbr: "CST" },
];

function timeIn(tz) {
  try {
    return new Intl.DateTimeFormat("en-GB", { timeZone: tz, hour: "2-digit", minute: "2-digit", hour12: false }).format(new Date());
  } catch {
    return "";
  }
}

const TONE = { neutral: "neutral", review: "warn", done: "success" };
const STATUS_ICON = { Planned: "leave", "To do": "audit", "In review": "review", Done: "check" };

function Badge({ tone, icon, children }) {
  return (
    <span className={`ld-badge ld-tone-${tone}`}>
      {icon ? <Icon name={icon} size={12} strokeWidth={2.2} /> : null}
      {children}
    </span>
  );
}

export default function LandingPage() {
  useLightTheme();
  const [, tick] = useState(0);
  const [roleKey, setRoleKey] = useState("tl");
  const role = ROLES.find((r) => r.key === roleKey) || ROLES[0];

  useEffect(() => {
    const id = setInterval(() => tick((n) => n + 1), 30000);
    return () => clearInterval(id);
  }, []);

  return (
    <div className="landing-page">
      <div className="ld-wrap">
        <nav className="ld-nav" aria-label="Main">
          <Link to="/" className="ld-logo">
            <LogoMark size={26} />
            <span>WorkSphere</span>
          </Link>
          <div className="ld-nav-links">
            <a href="#flow">How work flows</a>
            <a href="#roles">Roles</a>
            <a href="#security">Security</a>
            <a href="#portal">Client portal</a>
            <a href="#insight">Reporting</a>
          </div>
          <Link to="/login" className="ld-btn ld-btn-primary ld-btn-sm">
            Sign in
          </Link>
        </nav>

        <div className="ld-clocks" role="group" aria-label="Office times now">
          {OFFICES.map((o) => (
            <span key={o.city}>
              {o.city} <strong>{timeIn(o.tz)}</strong> {o.abbr}
            </span>
          ))}
          <span className="ld-clocks-story">Alpha ERP Modernization · 17 of 23 tasks done this milestone</span>
        </div>

        <header className="ld-hero">
          <div className="ld-hero-copy">
            <p className="ld-kicker">Workflow management for multinational delivery teams</p>
            <h1>
              Delivery that holds together across offices <em>and</em> time zones.
            </h1>
            <p className="ld-lead">
              Project managers set the plan, team leads keep work moving, and everyone sees exactly what their role allows. When a
              leave request collides with a deadline, WorkSphere shows it before anyone approves it.
            </p>
            <div className="ld-actions">
              <Link to="/login" className="ld-btn ld-btn-primary">
                Sign in <Icon name="arrowRight" size={16} strokeWidth={2} />
              </Link>
              <a href="#flow" className="ld-btn ld-btn-secondary">
                See how work flows
              </a>
            </div>
            <p className="ld-fine">MFA, a full audit trail and role-scoped access are on from the first sign-in.</p>
          </div>

          <div className="ld-hero-stack" aria-label="Example of WorkSphere in use">
            <div className="ld-card ld-stack-1">
              <div className="ld-card-row ld-meta">
                <span className="ld-mono">TASK-1042</span>
                <span className="ld-status-move">
                  <Badge tone="warn" icon="review">
                    <s>In review</s>
                  </Badge>
                  <Icon name="arrowRight" size={14} />
                  <Badge tone="success" icon="check">
                    Done
                  </Badge>
                </span>
              </div>
              <p className="ld-card-title">Migrate invoice ledger to the new GL schema</p>
              <div className="ld-who">
                <span className="ld-avatar">DO</span>
                <span>Approved by Daniel Okafor, 15:10 Berlin. Sarah Lin is notified in Bengaluru.</span>
              </div>
            </div>

            <div className="ld-card ld-stack-2">
              <div className="ld-card-row">
                <p className="ld-overline">Leave request · Sarah Lin</p>
                <Badge tone="success" icon="check">
                  Approved
                </Badge>
              </div>
              <p>
                Annual leave, <span className="ld-mono">9–13 Dec</span> · 5 of 20 days left after this
              </p>
              <div className="ld-well">
                <div className="ld-well-row ld-muted">
                  <Icon name="audit" size={15} />
                  <s>Clashes with TASK-1057, Reconcile FY24 opening balances, due Fri 11 Dec</s>
                </div>
                <div className="ld-well-row">
                  <Icon name="check" size={15} />
                  <span>Resolved: reassigned to Mateo Alvarez (Berlin), 4 open tasks this sprint</span>
                </div>
              </div>
            </div>

            <div className="ld-card ld-card-ink ld-stack-3">
              <div className="ld-card-row">
                <span>Milestone 3 of 5 · Ledger cutover</span>
                <span className="ld-mono">17 / 23</span>
              </div>
              <div className="ld-bar">
                <i style={{ width: "74%" }} />
              </div>
              <p className="ld-ink-muted">Priya Menon sees this rollup. Alice Carter at Acme sees the milestone, not the tasks.</p>
            </div>
          </div>
        </header>
      </div>

      <section id="flow" className="ld-band ld-band-surface" aria-labelledby="flow-h">
        <div className="ld-wrap ld-split">
          <div className="ld-split-head">
            <h2 id="flow-h">One task, four hands, three cities.</h2>
            <p>
              Follow TASK-1042 from Priya&apos;s plan to Daniel&apos;s approval. Each handoff carries its context with it, so nobody in
              Berlin has to wait for Bengaluru to wake up to understand what changed.
            </p>
          </div>
          <ol className="ld-flow">
            {FLOW.map((f) => (
              <li key={f.n}>
                <span className="ld-flow-n">{f.n}</span>
                <span className="ld-flow-text">
                  <span className="ld-overline">{f.who}</span>
                  <span className="ld-flow-title">{f.title}</span>
                  <span className="ld-muted">{f.body}</span>
                </span>
                <span className="ld-flow-card">
                  <span className="ld-card-row ld-meta ld-mono">
                    <span>{f.ref}</span>
                    <span>{f.time}</span>
                  </span>
                  <span className="ld-flow-card-title">{f.card}</span>
                  <Badge tone={TONE[f.tone]} icon={STATUS_ICON[f.status]}>
                    {f.status}
                  </Badge>
                </span>
              </li>
            ))}
          </ol>
        </div>
      </section>

      <section id="roles" className="ld-band" aria-labelledby="roles-h">
        <div className="ld-wrap ld-stack">
          <div className="ld-head-row">
            <h2 id="roles-h">Eight roles. Each one opens to its own work.</h2>
            <p>Pick a role to see what it opens to, and what stays out of view. Nobody gets a cut-down version of someone else&apos;s screen.</p>
          </div>
          <div className="ld-tabs" role="tablist" aria-label="Roles">
            {ROLES.map((r) => (
              <button
                key={r.key}
                type="button"
                role="tab"
                id={`ld-tab-${r.key}`}
                aria-selected={r.key === roleKey}
                aria-controls="ld-role-panel"
                className="ld-tab"
                onClick={() => setRoleKey(r.key)}
              >
                <Icon name={r.icon} size={15} />
                {r.label}
              </button>
            ))}
          </div>
          <div className="ld-role" role="tabpanel" id="ld-role-panel" aria-labelledby={`ld-tab-${role.key}`} key={role.key}>
            <div className="ld-role-main">
              <div>
                <p className="ld-role-person">{role.person}</p>
                <p className="ld-muted">
                  {role.label} · {role.where}
                </p>
              </div>
              <p className="ld-role-line">{role.line}</p>
              <div className="ld-role-lists">
                <div>
                  <p className="ld-overline ld-ok">Opens to</p>
                  <ul>
                    {role.sees.map((s) => (
                      <li key={s}>
                        <Icon name="check" size={14} strokeWidth={2.2} className="ld-ok" />
                        {s}
                      </li>
                    ))}
                  </ul>
                </div>
                <div>
                  <p className="ld-overline">Never sees</p>
                  <ul className="ld-muted">
                    {role.not.map((s) => (
                      <li key={s}>
                        <Icon name="lock" size={14} />
                        {s}
                      </li>
                    ))}
                  </ul>
                </div>
              </div>
            </div>
            <div className="ld-role-home">
              <p className="ld-overline">{role.homeTitle}</p>
              {role.home.map(([t, s, v]) => (
                <div key={t} className="ld-home-row">
                  <span>
                    <span className="ld-home-title">{t}</span>
                    <span className="ld-muted">{s}</span>
                  </span>
                  <span className="ld-mono">{v}</span>
                </div>
              ))}
            </div>
          </div>
        </div>
      </section>

      <section className="ld-band ld-band-sunken" aria-labelledby="vis-h">
        <div className="ld-wrap ld-split ld-center">
          <div className="ld-split-head">
            <h2 id="vis-h" className="ld-h2-lg">
              Priya can see her team is stretched. <em>She can&apos;t see who&apos;s slow.</em>
            </h2>
            <p>
              Access follows scope, not seniority. A PM sees workload across other projects only as totals. Team leads see their own
              team. Task-level detail stays with the people doing the work and the lead who reviews it.
            </p>
          </div>
          <div className="ld-stack">
            <div className="ld-card ld-pad">
              <div className="ld-card-row">
                <strong>Cross-project workload</strong>
                <span className="ld-caption">as Priya Menon sees it</span>
              </div>
              {LOAD.map((l) => (
                <div key={l.team} className="ld-load">
                  <span>{l.team}</span>
                  <span className="ld-load-track">
                    <i style={{ width: l.w }} className={l.mine ? "ld-load-mine" : ""} />
                  </span>
                  <span className="ld-mono">{l.v}</span>
                </div>
              ))}
              <span className="ld-caption">Open tasks per team this sprint. Totals only for teams outside her projects.</span>
            </div>
            <div className="ld-note">
              <Icon name="lock" size={18} />
              <span>Not shown to Priya: which Vendor Portal tasks are late, who they belong to, or anyone&apos;s personal completion rate.</span>
            </div>
          </div>
        </div>
      </section>

      <section id="security" className="ld-band ld-band-ink" aria-labelledby="sec-h">
        <div className="ld-wrap ld-stack">
          <div className="ld-head-row">
            <h2 id="sec-h">Everything that matters is recorded, and admin power runs out on its own.</h2>
          </div>
          <div className="ld-sec-grid">
            <div className="ld-ink-card ld-sec-audit">
              <span className="ld-card-row">
                <strong>Audit trail</strong>
                <span className="ld-ink-muted">Search by user, date, module, task or project. Export to CSV.</span>
              </span>
              <div className="ld-audit">
                {AUDIT.map((a) => (
                  <div key={a.t}>
                    <span className="ld-ink-muted">{a.t}</span>
                    <span>{a.who}</span>
                    <span>{a.what}</span>
                  </div>
                ))}
              </div>
            </div>
            <div className="ld-ink-card ld-sec-elev">
              <strong>Time-limited admin access</strong>
              <span className="ld-ink-muted">Lena grants Omar elevated access for one task. It ends by itself, and the expiry is logged.</span>
              <span className="ld-chip">
                <Icon name="audit" size={14} strokeWidth={2.2} />
                Omar Haddad · elevated <span className="ld-mono">42:17</span>
              </span>
            </div>
            {SECURITY.map((s) => (
              <div key={s.t} className="ld-sec-item">
                <Icon name={s.icon} size={22} />
                <strong>{s.t}</strong>
                <span className="ld-ink-muted">{s.b}</span>
              </div>
            ))}
          </div>
        </div>
      </section>

      <section id="portal" className="ld-band" aria-labelledby="portal-h">
        <div className="ld-wrap ld-split ld-center">
          <div className="ld-split-head">
            <h2 id="portal-h">Alice at Acme sees progress, not your backlog.</h2>
            <p>
              Clients get their own lighter portal: milestones, deliverables to accept or send back, and a progress summary they can
              export for their board. Priya decides what&apos;s visible, item by item.
            </p>
            <div className="ld-toggles">
              {PORTAL_TOGGLES.map(([label, on]) => (
                <div key={label} className="ld-toggle-row">
                  <span>{label}</span>
                  <span className={`ld-switch ${on ? "ld-switch-on" : ""}`} aria-label={`${label} ${on ? "visible" : "hidden"} to Acme`} role="img">
                    <span />
                  </span>
                </div>
              ))}
            </div>
          </div>
          <div className="ld-card ld-portal">
            <div className="ld-card-row">
              <span className="ld-portal-proj">
                <span className="ld-acme">Acme</span>
                <strong>Alpha ERP Modernization</strong>
              </span>
              <span className="ld-caption">Signed in as Alice Carter</span>
            </div>
            <p className="ld-portal-big">61% complete. Ledger cutover on 18 Dec.</p>
            <div className="ld-miles">
              {MILESTONES.map(([n, s, state]) => (
                <div key={n}>
                  <i className={`ld-mile-${state}`} />
                  <span className="ld-mile-name">{n}</span>
                  <span className="ld-caption">{s}</span>
                </div>
              ))}
            </div>
            <div className="ld-deliv">
              <span>
                <span className="ld-home-title">Deliverable · GL mapping workbook v3</span>
                <span className="ld-muted">Submitted by Priya Menon, 2 Dec</span>
              </span>
              <span className="ld-deliv-actions">
                <span className="ld-btn ld-btn-secondary ld-btn-xs">Request changes</span>
                <span className="ld-btn ld-btn-primary ld-btn-xs">Accept</span>
              </span>
            </div>
          </div>
        </div>
      </section>

      <section id="insight" className="ld-band ld-band-surface" aria-labelledby="ins-h">
        <div className="ld-wrap ld-insight">
          <div className="ld-split-head">
            <h2 id="ins-h">Rahul gets the whole portfolio on one page, and a PDF for the board.</h2>
            <p>Read-only, org-wide, with drill-down by department. Reports export as PDF or CSV with the filters you set, and every run is kept in history.</p>
          </div>
          <div className="ld-exec">
            {EXEC.map((e) => (
              <div key={e.l} className="ld-kpi">
                <span className="ld-muted">{e.l}</span>
                <span className="ld-kpi-v">{e.v}</span>
                <span className="ld-caption">{e.c}</span>
              </div>
            ))}
            <div className="ld-report">
              <span className="ld-report-l">
                <Icon name="report" size={22} />
                <span>
                  <span className="ld-home-title">Portfolio status, Q4 2026 · Engineering</span>
                  <span className="ld-mono ld-caption">PDF · 14 pages · generated 4 Dec 09:02 CET</span>
                </span>
              </span>
              <span className="ld-deliv-actions">
                <span className="ld-btn ld-btn-secondary ld-btn-xs">CSV</span>
                <span className="ld-btn ld-btn-secondary ld-btn-xs">Download PDF</span>
              </span>
            </div>
          </div>
        </div>
      </section>

      <section id="demo" className="ld-band ld-band-accent" aria-labelledby="demo-h">
        <div className="ld-wrap ld-close">
          <div>
            <h2 id="demo-h">See your own delivery in WorkSphere.</h2>
            <p>Your admin creates your account and your role. Sign in with your work email to open the work that&apos;s yours.</p>
          </div>
          <Link to="/login" className="ld-btn ld-btn-inverse">
            Sign in <Icon name="arrowRight" size={16} strokeWidth={2} />
          </Link>
        </div>
      </section>

      <footer className="ld-footer">
        <div className="ld-wrap ld-footer-inner">
          <span className="ld-logo ld-logo-ink">
            <LogoMark size={24} />
            <span>WorkSphere</span>
          </span>
          <span>Workflow management for multinational delivery teams. Offices in Bengaluru, Berlin and Austin.</span>
          <span>© 2026 WorkSphere</span>
        </div>
      </footer>
    </div>
  );
}
