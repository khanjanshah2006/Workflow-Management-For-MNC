# System Design — WorkSphere (Combined Sprints 1–5)

This document specifies the combined System Design of WorkSphere across Sprints 1–5 (business scenarios S1–S9 and user stories `US-01` through `US-50`). Cross-referenced specifications live in [FR_NFR.md](../../requirements/FR_NFR.md), [UseCases.md](../../requirements/UseCases.md), [UserStories.md](../../requirements/UserStories.md), [DesignDocument.md](../design-document/DesignDocument.md), [ObjectDesign.md](../object-design/ObjectDesign.md), and [unit-testing.md](../../testing/unit/unit-testing.md).

---

## 1. Introduction & System Overview

WorkSphere serves **8 stakeholders** across **9 `UserType` roles** (`EMPLOYEE`, `TEAM_LEAD`, `PM`, `HR`, `CLIENT`, `ADMIN`, `IT_SUPPORT`, `SYSTEM_ADMIN`, `MNC_EXECUTIVE`).

| Sprint | Scenarios Delivered | Architecture & Subsystems Delivered |
| :--- | :--- | :--- |
| **Sprint 1** | Foundation & Core Onboarding (S1 start) | `app/db` SQLAlchemy foundation & Alembic migrations, `auth` (JWT + bcrypt), `rbac` & `audit` core, `employees`, `departments`, `projects`/`teams`, `profile`, `admin`, and React shell. |
| **Sprint 2** | S1 finish, S2, S8 start, S9 start | Team roster APIs & views, `ProjectMilestone` CRUD, employee cross-project workload API, `NotificationService`, `SupportTicket` submission/escalation, Admin TOTP MFA, audit CSV export, `SystemParameter`, `ElevatedAccessGrant`. |
| **Sprint 3** | S3, S6 backend, S8 & S9 finish | Full 6-state `Task` lifecycle (`TODO` to `DONE` / `BLOCKED` / `REJECTED`), `TaskSubmission` & attachments, `TaskComment` threads, `Deliverable` sign-off, Client PDF reports, IT triage queue, backup triggers, anomaly alerts. |
| **Sprint 4** | S4, S5, S7, S6 frontend | Leave workflow (`LeaveType`, `LeaveRequest`, conflict detection, batch task reallocation), automated `OverdueService` sweep, PM Risk Dashboard, `ExecutiveService` KPIs, `ExecutiveReport` PDF/CSV export, Client Portal UI. |
| **Sprint 5** | Integration, Hardening & Production | Unified `app/core/scope.py` & `roles.py` RBAC alignment, HR department teams, `SkillChangeRequest` proposals, 5-failure lockout + unlock, PostgreSQL `StoredFile` persistence, GitHub Actions crons, Vercel/Render/Supabase deployment. |

---

## 2. High-Level Architecture & Deployment Topology

```mermaid
flowchart LR
    Users["End Users (8 Roles)<br/>Desktop & Mobile Browser"] -->|HTTPS| Vercel["Vercel Edge CDN<br/>React 19 + Vite 8 SPA<br/>/api/* -> Render Rewrite"]
    Vercel -->|/api/* Same-Origin Proxy| Render["Render Web Service<br/>FastAPI + Uvicorn<br/>21 API Routers (/api/v1/*)"]
    Render -->|SQLAlchemy SSL| Supabase[("Supabase PostgreSQL<br/>30 Tables / 22 Migrations<br/>StoredFile Binary Rows")]
    Sweep["GitHub Actions<br/>Overdue Sweep (0 */3 * * *)"] -->|POST X-Job-Token| Render
    Backup["GitHub Actions<br/>Nightly Backup (0 2 * * *)"] -->|pg_dump + AES-256 GPG| Supabase
    Backup -->|POST /backup-report| Render
```

| Tier | Technology & Host | Architectural Role & Design Rationale |
| :--- | :--- | :--- |
| **Presentation Tier** | React 19.2 + Vite 8.3 (Vercel) | Serves static SPA bundles globally. `frontend/vercel.json` rewrites `/api/:path*` to Render so `HttpOnly` refresh cookies remain same-origin. |
| **Application Tier** | FastAPI 0.143 + Uvicorn (Render) | Exposes 21 `APIRouter` groups under `/api/v1/*`, enforces JWT/RBAC/scope guards, executes domain state machines, writes redacted audit logs, and builds ReportLab PDFs. |
| **Data Tier** | PostgreSQL (Supabase Pooler) | Stores 30 relational tables managed via 22 Alembic migrations plus binary `stored_file` rows so Render restarts lose zero files. |
| **Automation Tier** | GitHub Actions Cron | Runs CI checks (`ci.yml`), 3-hour overdue sweeps (`scheduled-jobs.yml`), and daily encrypted backups (`db-backup.yml`). |

---

## 3. Backend Modular & Layered Design

Every package in `backend/app/features/*` obeys a strict unidirectional call boundary: **Router -> Pydantic Schemas -> Service -> Repository -> ORM Model**, backed by `backend/app/core/`:

```mermaid
flowchart TB
    subgraph Features["15 Vertical Feature Slices (backend/app/features/*)"]
        R["Routers (21 APIRouters under /api/v1/*)"] --> S["Services (State Machines, Validation, PDF/CSV, Transactions)"]
        S --> Repo["Repositories (Typed SQLAlchemy ORM Queries & Joins)"]
        Repo --> M["Persistence (30 PostgreSQL Tables / 22 Alembic Migrations)"]
    end
    subgraph Core["Cross-Cutting Core (backend/app/core/)"]
        Sec["security.py & deps.py<br/>JWT HS256, bcrypt, get_current_user"]
        RBAC["rbac.py, roles.py & scope.py<br/>require_role, led_team_ids, pm_manages_project"]
        Audit["audit.py<br/>write_audit_log + secret redaction"]
        Files["files.py<br/>StoredFile (5 MB, MIME check, SHA-256)"]
        RL["config.py & rate_limit.py<br/>SlidingWindowLimiter (20/60s)"]
    end
    R -.-> Sec
    R -.-> RBAC
    S -.-> Audit
    S -.-> Files
    R -.-> RL
```

| Package | API Prefix(es) | Stories | Core Design Responsibility |
| :--- | :--- | :--- | :--- |
| `auth` | `/api/v1/auth` | US-01, US-31, US-48 | Login, sliding-window rate limit, JWT + `HttpOnly` refresh, 5-fail lockout, TOTP MFA |
| `admin` | `/api/v1/admin` | US-29, US-43–50 | User/role admin, unlocks, system parameters, elevated access grants, backups, anomaly alerts |
| `audit` | `/api/v1/audit-logs` | US-30, US-47 | Searchable audit logs & streaming CSV exports |
| `employees` | `/api/v1/employees` | US-04, US-35, US-39 | Onboarding (`EMP-xxxx`), directory filters, status sync, workload access checks |
| `profile` | `/api/v1/profile`, `/api/v1/skill-requests` | US-03, US-34 | Profile edits, skills, Team Lead/HR skill-change proposal queue |
| `departments` | `/api/v1/departments`, `/api/v1/teams` | US-05, US-37 | Department CRUD, HR department teams, TL designation, roster queries |
| `projects` | `/api/v1/projects` | US-06–08, US-23, US-36, US-38 | Project lifecycle, staffing roster, milestones, PM risk dashboard |
| `clients` | `/api/v1/clients`, `/api/v1/project-managers` | US-06, US-20 | Client accounts (`client_link.py`) and PM selector endpoints |
| `client_portal` | `/api/v1/client`, `/api/v1/projects/*` | US-20–22, US-41, US-42 | Client-scoped project view, deliverables, sign-off (`ACCEPTED`/`CHANGES_REQUESTED`), PDF reports |
| `tasks` | `/api/v1/tasks`, `/api/v1/projects/{id}/tasks` | US-09–15, US-32, US-33 | 6-state task engine, multipart submit, TL review (auto-completes milestones), comments, overdue sweep |
| `leave` | `/api/v1/leave` | US-14, US-16–18, US-40 | Business-day math, derived quotas, conflict matrix, approve/reject, atomic task reallocation |
| `support` | `/api/v1/support` | US-26–28 | Sequential ticket creation, IT Support triage queue, escalations to System Admin |
| `notifications` | `/api/v1/notifications` | US-19 | Typed deep-linked notifications and unread counters |
| `executive` | `/api/v1/executive` | US-24, US-25 | Enterprise KPIs, department drilldowns, ReportLab PDF/CSV report generation |
| `jobs` | `/api/v1/internal/jobs` | US-15, US-50 | Token-authenticated cron hooks (`overdue-sweep`, `backup-report`) |

---

## 4. Security, Authentication, RBAC & Audit Design

```mermaid
flowchart LR
    Req["Incoming HTTPS Request"] --> T["1. Transport & Rate Limit<br/>SlidingWindowLimiter (20/60s)"]
    T --> A["2. Authentication<br/>JWT Bearer / Cookie / Lockout / MFA"]
    A --> R["3. RBAC & Scope<br/>require_role + Team/PM/Client Scope"]
    R --> V["4. Service Guards<br/>State Transitions, Quotas & Conflicts"]
    V --> C["5. Audit & Commit<br/>Redacted AuditLog + Notification + DB Commit"]
```

* **Authentication & Hardening:** `bcrypt` password hashing, `HS256` JWT access tokens + `HttpOnly` refresh cookies, IP-based login rate limiting (`20 req/60s`), automatic 15-minute lockout after 5 failed attempts, Admin TOTP MFA (`pyotp`), and time-bound `ElevatedAccessGrant`.
* **RBAC & Resource Scoping:** Every endpoint checks `UserType` via `require_role` and narrows data access using `core/scope.py` (`led_team_ids`, `is_team_lead_of`, `pm_manages_project`) and `Client.account_id`.
* **Redacted Audit Trail:** All mutations write JSON snapshots to `audit_log` via `write_audit_log()`, stripping passwords, tokens, and MFA secrets before persistence.

---

## 5. Data Architecture & Schema Invariants

The relational schema spans **30 PostgreSQL tables** across **21 SQLAlchemy modules** and **22 Alembic revisions**:

1. **Identity, Access & Security (5):** `user_account`, `elevated_access_grant`, `audit_log`, `system_parameter`, `system_backup_log`
2. **Organization, HR & Skills (7):** `department`, `employee`, `project_manager`, `hr_manager`, `skill`, `employee_skill`, `skill_change_request`
3. **Leave & Reallocation (2):** `leave_type`, `leave_request`
4. **Projects, Teams & Clients (6):** `client`, `project`, `project_assignment`, `team`, `team_member`, `project_milestone`
5. **Task Lifecycle & Deliverables (5):** `task`, `task_submission`, `task_comment`, `deliverable`, `deliverable_feedback`
6. **Ops, Alerts & Durable Files (5):** `notification`, `support_ticket`, `ticket_activity`, `executive_report`, `stored_file`

Key invariants:
* Persona records (`employee`, `project_manager`, `hr_manager`, `client`) are separated 1:1 from `user_account`.
* Employees must hold an active `project_assignment` before joining a project's `team_member` roster.
* Leave balances are derived dynamically (`yearly_quota - approved_days`); completed tasks automatically close their parent `project_milestone` when all sibling tasks reach `DONE`.
* Uploaded files and generated reports persist in `stored_file` (`BYTEA` + SHA-256, 5 MB limit) instead of ephemeral local disks.

---

## 6. Frontend Application & State Architecture

```mermaid
flowchart LR
    Guard["AuthContext + Role Guards<br/>(Isolated /client/* vs Internal Shell)"] --> Pages["Feature Modules<br/>Dashboards, Tasks, Leave, Roster, Admin"]
    Pages --> Cache["TanStack Query v5 Cache<br/>30s Anomaly Polling & Key Invalidations"]
    Cache --> Client["apiClient Transport<br/>Bearer Header + Single-Flight 401 Refresh"]
```

* **Route & Role Isolation:** `frontend/src/App.jsx` enforces role guards across 26+ routes and isolates `CLIENT` accounts to `/client/*`.
* **Single-Flight Refresh:** Concurrent `401` responses share one in-flight `/api/v1/auth/refresh` call and replay pending requests automatically.
* **Verification:** Verified by **474** pure-JS unit tests (`node --test`), `oxlint`, Vite 8 production builds, and **32** Playwright E2E desktop/mobile tests.

---

## 7. Operational Workflows & Non-Functional Quality Summary

* **Verification Metrics:** **750** passing backend `pytest` cases (**`100.00%` statement coverage**: `8,384 / 8,384` lines across all 118 files; `94%` branch coverage, `99%` combined `--cov-branch`), **474** passing frontend unit tests, **32** Playwright E2E tests, and automated GitHub Actions CI (`backend`, `frontend`, `migrations`).
* **Architectural Trade-Offs:** PostgreSQL `stored_file` persistence trades external object-store complexity for zero-loss durability under Render Free Tier restarts (bounded at 5 MB per attachment); external GitHub Actions cron triggers handle Render idle sleep cleanly with retry backoff.
