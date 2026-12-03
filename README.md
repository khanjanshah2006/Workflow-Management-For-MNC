# WorkSphere: Workflow Management System for MNC

> **Development branch.** `develop` holds the work in progress for the next release. The stable, deployed code is on `main`. This README covers local setup, seeded demo data, tests and the team workflow.

WorkSphere is a centralized platform for managing employees, projects, tasks, workload, leave and organizational workflows across an MNC. It supports role-based access control, with separate dashboards for each role.

## Contents

- [Architecture](#architecture)
- [Tech stack](#tech-stack)
- [Repository layout](#repository-layout)
- [Prerequisites](#prerequisites)
- [Local setup](#local-setup)
- [Running the app](#running-the-app)
- [Seeding demo data](#seeding-demo-data)
- [Demo logins](#demo-logins)
- [Running the tests](#running-the-tests)
- [Database migrations](#database-migrations)
- [Environment variables](#environment-variables)
- [Branch and contribution workflow](#branch-and-contribution-workflow)
- [Documentation](#documentation)

## Architecture

| Part | Location | Role |
|---|---|---|
| Frontend | `frontend/` | React 19 single-page app built with Vite. Talks to the API over HTTPS with a JWT access token and a refresh cookie. |
| Backend | `backend/` | FastAPI service with SQLAlchemy 2 and Alembic migrations. Handles auth (including admin MFA), RBAC, business logic, file storage and scheduled jobs. |
| Database | PostgreSQL (production) or SQLite (local development) | Schema is managed by Alembic. Uploaded files are stored in the database. |

In production the frontend is served by Vercel and rewrites `/api/*` to the backend, so the browser sees one origin. Locally, the frontend calls `VITE_API_BASE_URL`, which points at the backend on port 8000.

## Tech stack

- **Backend:** Python 3.12, FastAPI, SQLAlchemy 2.1, Alembic, Pydantic v2, python-jose (JWT), bcrypt, pyotp (MFA), ReportLab (PDF reports), pytest
- **Frontend:** React 19, React Router 7, TanStack Query, Vite 8, Node's built-in test runner, oxlint, Playwright (end-to-end and accessibility tests)
- **API testing:** Postman collection, run with Newman
- **CI:** GitHub Actions (`backend`, `frontend` and `migrations` jobs)

## Repository layout

```
backend/        FastAPI app, Alembic migrations, scripts (seeding, backups), pytest suite
frontend/       React app, tests (node --test), Playwright e2e tests under e2e/
docs/           Requirements, design, testing reports and reference material
render.yaml     Render Blueprint for the production API
```

## Prerequisites

- Python **3.12** (see `backend/.python-version`)
- Node.js **24** with npm (the version CI uses)
- Git
- Optional: PostgreSQL, if you want to run against a database other than SQLite

## Local setup

Clone the repository and switch to `develop`:

```bash
git clone https://github.com/khanjanshah2006/Workflow-Management-For-MNC.git
cd Workflow-Management-For-MNC
git checkout develop
```

### Backend

```bash
cd backend
python -m venv .venv
source .venv/bin/activate          # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
cp .env.example .env               # then edit .env (see Environment variables)
alembic upgrade head               # create the schema
```

For a quick local database, set `DATABASE_URL=sqlite:///wms_dev.db` in `backend/.env`.

### Frontend

```bash
cd frontend
npm ci
cp .env.example .env               # VITE_API_BASE_URL=http://localhost:8000
```

`npm ci` installs the exact versions in `package-lock.json`. Use it instead of `npm install`.

## Running the app

Start the backend and the frontend in two terminals.

```bash
# terminal 1: backend, http://localhost:8000
cd backend
uvicorn app.main:app --reload --port 8000
```

```bash
# terminal 2: frontend, http://localhost:5173
cd frontend
npm run dev
```

Open http://localhost:5173. The interactive API docs are at http://localhost:8000/docs when `ENABLE_DOCS=true`.

## Seeding demo data

The seed scripts create realistic data for every dashboard. Run them from `backend/`.

```bash
cd backend
export DATABASE_URL=sqlite:///wms_dev.db   # set it deliberately: an exported URL is used as-is
python scripts/seed_rich_demo.py
```

`seed_rich_demo.py` runs the Wave 3 seed first, so run only this one. If `DATABASE_URL` is unset, the script uses `sqlite:///wms_dev.db` and creates the tables itself. It ignores the URL in `backend/.env`, which may point at a shared database.

Seed rules:

- **SQLite** (the default): `SEED_PASSWORD` is optional. If it is unset, all accounts use the built-in demo password.
- **Any other database**, such as PostgreSQL: run `alembic upgrade head` first, because the script does not create tables there. Set `SEED_ALLOW_NON_SQLITE=1` and a `SEED_PASSWORD` that is not a public demo password. The script refuses to run otherwise.

Other notes:

- Executive report files go to `REPORTS_DIR` (default `backend/uploads/reports`). Use an absolute path if you set it.
- Re-running a seed refreshes the data instead of duplicating it. Dates move with the day you seed.
- Re-running resets seeded rows (task, leave and ticket status, assignees, dates) but keeps what the app wrote in the meantime, such as audit rows and notifications.
- Seeded audit rows use the `198.51.100.x` and `203.0.113.45` addresses, so you can filter them out.
- `seed_test_users.py` only works on SQLite. It refuses other databases because it uses public demo passwords.
- Production seeding is covered in the [deployment runbook](docs/reference/deployment.md).

What the rich seed creates: 42 accounts across all 9 roles, 6 departments, 31 employees, 4 project managers, 5 clients, 9 projects in every status, 28 milestones, 8 teams, 43 project assignments, 118 tasks in every status with 62 submissions and 30 comments, 7 leave types, 18 leave requests in every status, 18 support tickets with 57 activities, 10 deliverables with 6 client feedback entries, 52 notifications, 6 backup logs, 3 elevated access grants, 3 executive reports and about 325 audit log rows.

## Demo logins

These accounts exist only in seeded development databases. Each row lists what the account is useful for when you test.

| Login | Role | What to look at |
|---|---|---|
| `admin@company.com` | Admin | User accounts, audit log, system parameters |
| `sysadmin@company.com` | System Admin | Anomaly alerts (failed-login burst, backup failure), backup status, escalated tickets |
| `it.support@company.com` | IT Support | Ticket queue. Has an active 48-hour System Admin grant, which also opens System Admin routes and global scope for leave conflict checks |
| `it.helpdesk@company.com` | IT Support | Assigned tickets. Expired Admin grant |
| `executive@company.com` | MNC Executive | Department breakdown, 3 generated reports |
| `hr@company.com` | HR | Leave review queue, leave policies (Sabbatical is inactive) |
| `pm@company.com` | PM, Delivery | Alpha, Phoenix (at-risk milestone), Nova (planned), Lyra (cancelled) |
| `daniel.okafor@company.com` | PM, Engineering | Helios (on hold, overdue milestone), Zephyr (at-risk milestone) |
| `mei.lin@company.com` | PM, Data & Analytics | Atlas (overdue milestone), Vega (completed) |
| `sofia.alvarez@company.com` | PM, Quality Engineering | Orion, client change request |
| `john.teamlead@company.com` | Team Lead, Alpha | Review queue, Sarah's pending leave |
| `ana.lopez@company.com` | Team Lead, Phoenix | Tom's pending leave. Reallocate Ravi's tasks for his approved leave |
| `marcus.chen@company.com` | Team Lead, Atlas | Elena's pending leave and its conflicts |
| `grace.kim@`, `omar.haddad@`, `leo.novak@company.com` | Team Leads (Orion, Helios, Zephyr) | One pending leave each, blocked and rejected tasks |
| `ravi.kumar@company.com` | Employee | On 5 projects. Approved leave the week after next with 3 tasks inside it |
| `elena.petrova@company.com` | Employee | Pending leave next week overlapping 2 tasks and a milestone |
| `sarah.connor@company.com` | Employee | Wave 3 tasks, unread notifications |
| `rachel.green@company.com` | Employee, Human Resources | No team. Pending casual leave |
| `tom.becker@`, `aisha.khan@`, `lucas.silva@`, `hannah.wright@`, `yuki.tanaka@`, `carlos.mendes@`, `fatima.zahra@`, `noah.fischer@`, `priya.nair@`, `ben.carter@`, `zoe.martin@`, `samir.patel@`, `olivia.brown@`, `ethan.ross@`, `john.matrix@`, `kyle.reese@`, `employee@company.com` | Employees | Tasks, leave history, support tickets |
| `client@acme.com` | Client (Acme Corp) | Alpha ERP |
| `client.globex@company.com` | Client (Globex) | Phoenix and Vega deliverables with feedback |
| `client.initech@company.com` | Client (Initech) | Atlas, Nova |
| `client.umbrella@company.com` | Client (Umbrella Health) | Helios, Zephyr |
| `client.stark@company.com` | Client (Stark Logistics) | Orion, Lyra |

Notes:

- All accounts use the password in `SEED_PASSWORD`, or the built-in demo password on SQLite when it is unset.
- `admin@company.com` is reset to the seed password with MFA off, even if `seed_test_users.py` created it earlier with its old public password.
- The failed-login anomaly only shows for 15 minutes after a seed run, which is the detector's window. Re-run the seed to bring it back.
- Leave, task and milestone dates are relative to the day you seed.
- Task submission and deliverable file URLs are placeholders. The files do not exist.

## Running the tests

### Backend

```bash
cd backend
TESTING=1 python -m pytest -q
```

Use `TESTING=1` so the app uses test settings. The suite covers the API, services, RBAC rules, seed guards and migrations.

### Frontend

```bash
cd frontend
npm test                  # unit tests (node --test)
npm run lint              # oxlint
npm run build             # production build; needs VITE_API_BASE_URL
npm run test:e2e          # Playwright end-to-end and accessibility tests
```

`npm run build` fails unless `VITE_API_BASE_URL` is set. For a build check, use a placeholder:

```bash
VITE_API_BASE_URL=https://example.invalid npm run build
```

Playwright needs the browsers installed once: `npx playwright install`. Its tests are in `frontend/e2e/`, and the notes are in `frontend/e2e/README.md`.

### API smoke tests (Postman / Newman)

With the backend running and seeded, run the read-only smoke folder:

```bash
npx -y newman@6.2.1 run docs/reference/postman/wms.postman_collection.json \
  -e docs/reference/postman/wms_local.postman_environment.json \
  --folder "00 Smoke (read-only)"
```

The smoke folder works with `ENFORCE_ADMIN_MFA=true`. Its two admin GET requests are skipped when login returns an MFA step.

### CI

Every pull request runs the `backend`, `frontend` and `migrations` jobs in `.github/workflows/ci.yml`. The `migrations` job runs `alembic upgrade head` on an empty PostgreSQL 17 database and checks that the head revision is reached.

## Database migrations

Schema changes are Alembic migrations in `backend/alembic/versions/`.

```bash
cd backend
alembic upgrade head               # apply all migrations
alembic current                    # show the revision the database is on
alembic revision -m "describe the change"   # create a new migration
```

Write each migration so it runs on an empty database. Test it locally with `alembic upgrade head` before opening a pull request.

## Environment variables

Copy `backend/.env.example` to `backend/.env` and fill it in. Real environment variables override the file. Never commit `.env`.

| Variable | Purpose |
|---|---|
| `ENV` | `development` or `production`. Production refuses to start unless `JWT_SECRET_KEY`, `DATABASE_URL` and `CORS_ORIGINS` are set and the secret is strong. |
| `DATABASE_URL` | SQLAlchemy URL. Use `sqlite:///wms_dev.db` for local development. |
| `JWT_SECRET_KEY` | Signing key for access tokens. Generate one with `python -c "import secrets; print(secrets.token_urlsafe(48))"`. |
| `CORS_ORIGINS` | Comma-separated frontend origins, without trailing slashes. |
| `COOKIE_SECURE`, `COOKIE_SAMESITE` | Refresh-cookie settings. `COOKIE_SAMESITE` is `lax`, `strict` or `none`. |
| `ENFORCE_ADMIN_MFA` | Requires MFA for admin accounts. |
| `ENABLE_DOCS` | Serves `/docs` (Swagger UI). |
| `JOB_TOKEN` | Shared token for the scheduled-job endpoints. |
| `BACKUP_DIR`, `PG_DUMP_PATH`, `BACKUP_TIMEOUT_SECONDS` | Backup settings. |

For the frontend, `frontend/.env` needs `VITE_API_BASE_URL` (the backend URL). Set `VITE_ENFORCE_ADMIN_MFA=true` when the backend enforces admin MFA, so the Account Security page shows the requirement correctly.

## Branch and contribution workflow

- `develop` is the integration branch. Do not push to it directly. Open a pull request.
- `main` is the production branch. It changes only through a release pull request from `develop`, and the Team Lead merges it.
- Create feature branches from `develop` with a clear name, such as `feature/us-41-client-report-export` or `fix/team-roster`.
- Keep pull requests small and focused. The `backend`, `frontend` and `migrations` checks must pass.
- Both branches are protected: force pushes are blocked, and reviews are required.

The full workflow, including commit style, review rules and the release process, is in [docs/reference/github-workflow.md](docs/reference/github-workflow.md).

## Documentation

The `docs/` folder holds the project documentation. Start with [docs/README.md](docs/README.md), which indexes:

- Requirements: functional and non-functional requirements, user stories, use cases and the sprint plan
- Design: system design, object design, sprint details and the design document
- Testing: unit, white-box, black-box, GUI, mutation and non-functional test reports
- Reference: database ER diagram, Postman collection, [deployment runbook](docs/reference/deployment.md) and [GitHub workflow](docs/reference/github-workflow.md)
