# WorkSphere: Workflow Management System for MNC

WorkSphere is a centralized platform for managing employees, projects, tasks, workload, leave and organizational workflows across an MNC. It gives each role its own view of the work, from project creation and task assignment to leave approval, executive reporting and IT support.

**Live:** [worksphere-mnc.vercel.app](https://worksphere-mnc.vercel.app)

## Contents

- [Features](#features)
- [Roles](#roles)
- [Architecture](#architecture)
- [Tech stack](#tech-stack)
- [Security](#security)
- [Deployment](#deployment)
- [Development](#development)
- [Documentation](#documentation)

## Features

- **Projects and milestones:** create projects, define milestones and track status from planning through completion, with at-risk and overdue flags.
- **Tasks and submissions:** assign tasks, track progress, collect submissions and route them through a review queue with resubmission.
- **Teams and workload:** build teams, monitor each member's workload and reassign work when someone is on leave.
- **Leave management:** request leave, check conflicts with scheduled tasks and milestones, and approve or reject through an HR and team-lead review queue. HR maintains leave types and policies.
- **Client portal:** clients see their own projects and deliverables, and give feedback on them.
- **Skill and workload proposals:** employees propose skill changes, which managers review.
- **Support desk:** employees raise IT support tickets. IT triages, assigns and escalates them.
- **Dashboards and reports:** role-based dashboards for each function, plus executive reports that can be exported.
- **Notifications:** an in-app notification center for assignments, reviews, leave decisions and escalations.
- **Audit log:** security-relevant and administrative actions are recorded and can be searched by administrators.
- **Account security:** password rules, multi-factor authentication (TOTP) for administrators, and session handling with refresh tokens.
- **Operations:** scheduled jobs for overdue and escalation checks, encrypted database backups, and a health endpoint for monitoring.

## Roles

WorkSphere is built around nine roles. Access is enforced on the server, not only in the interface.

| Role | Primary responsibilities |
|---|---|
| Employee | View assigned tasks, update progress, submit work, request leave, raise support tickets |
| Team Lead | Monitor team workload, assign and reassign tasks, review submissions, approve team leave |
| Project Manager | Create projects, define milestones and tasks, staff projects, track risk |
| HR Manager | Review leave requests, maintain leave types and policies, manage teams |
| Client | View own projects and deliverables, give feedback |
| MNC Executive | Organization-wide dashboards and executive reports |
| IT Support | Triage and resolve support tickets |
| System Administrator | System health, backups, anomaly alerts and escalated tickets |
| Administrator | User accounts, roles, system parameters and the audit log |

## Architecture

```
Browser ──HTTPS──► Vercel (React app, /api/* rewrite) ──► Render (FastAPI service) ──► PostgreSQL (Supabase)
```

- **Frontend:** a single-page React application served by Vercel. A rewrite forwards `/api/*` to the backend, so the browser talks to one origin.
- **Backend:** a FastAPI service with a layered design: routers for HTTP, services for business rules, and repositories for data access. Schema changes are managed with Alembic migrations.
- **Database:** PostgreSQL. Uploaded files are stored in the database, so they survive restarts and redeploys.
- **Scheduled jobs:** a GitHub Actions workflow calls the backend's job endpoints every three hours, protected by a shared token.
- **Backups:** a nightly workflow dumps the `public` schema, encrypts it with GPG (AES-256), and uploads the encrypted file as an artifact.

## Tech stack

| Layer | Technology |
|---|---|
| Frontend | React 19, React Router, TanStack Query, Vite |
| Backend | Python 3.12, FastAPI, SQLAlchemy 2, Alembic, Pydantic v2 |
| Database | PostgreSQL 17 (production); SQLite for local development |
| Auth | JWT access tokens, refresh-token cookie, TOTP multi-factor authentication |
| Reports | ReportLab (PDF) |
| Testing | pytest, Node test runner, Playwright (end-to-end and accessibility), Postman / Newman |
| CI and hosting | GitHub Actions, Vercel, Render, Supabase |

## Security

- Passwords are hashed with bcrypt. Password rules are enforced on creation and change.
- Authorization is role-based and checked on every API route. Temporary elevated access grants are time-limited and recorded in the audit log.
- Multi-factor authentication (TOTP) is required for administrator accounts in production.
- Login attempts are rate-limited, and failed-login bursts raise an anomaly alert for system administrators.
- The production service refuses to start with an insecure configuration: missing or weak JWT secret, or missing database and CORS settings.
- Secrets are never committed. Configuration comes from environment variables, and CI passes secrets only to the steps that need them.
- Database backups are encrypted before they leave the runner.

Report security issues to the project maintainers privately, not as a public issue.

## Deployment

Production runs in Singapore:

| Component | Service | Address |
|---|---|---|
| Frontend | Vercel | [worksphere-mnc.vercel.app](https://worksphere-mnc.vercel.app) |
| API | Render (Free plan) | `https://worksphere-api-ku9x.onrender.com` (health check: `/health`) |
| Database | Supabase PostgreSQL | Managed; not publicly reachable without credentials |

The Render Free plan sleeps after 15 minutes without traffic. The first request after a sleep can take up to a minute. Open `/health` before a demo.

The step-by-step runbook covers the release flow, environment variables, the go-live checklist, rollback, backup restore and troubleshooting: [docs/reference/deployment.md](docs/reference/deployment.md).

## Development

Local setup, seeded demo data, test commands and the contribution workflow are documented on the [`develop` branch](https://github.com/khanjanshah2006/Workflow-Management-For-MNC/tree/develop). Development happens on `develop`. Only tested, reviewed changes reach `main`, and each release is merged into `main` through a pull request.

## Documentation

All project documentation lives in [docs/](docs/). Start with [docs/README.md](docs/README.md):

- **Requirements:** functional and non-functional requirements, user stories, use cases and the sprint plan
- **Design:** system design, object design and the design document
- **Testing:** unit, white-box, black-box, GUI, mutation and non-functional test reports
- **Reference:** database ER diagram, API collection, [deployment runbook](docs/reference/deployment.md) and [GitHub workflow](docs/reference/github-workflow.md)
