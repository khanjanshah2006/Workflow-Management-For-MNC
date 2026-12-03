# Unit Testing & Code Coverage Report — WorkSphere

**Date:** 2026-12-02  
**Branch:** `test/unit-testing-coverage-97`  
**Owner:** Unit testing and coverage team  
**Contributors:** Divy Modi (`@DivyModi17`), Harshit (`@Harshit28-04`)

---

## 1. Objective

Verify that WorkSphere's individual backend services, repositories, routers, schemas, and frontend helper modules behave accurately on valid, boundary, and error paths, while raising backend branch and statement coverage in the weakest feature modules and ensuring deterministic, flake-free test execution.

---

## 2. Scope

* **Included:**
  * Full FastAPI backend unit and API test suite (`backend/tests/`, covering `app/core`, `app/db`, `app/models`, and all `app/features/*` packages: `admin`, `audit`, `auth`, `client_portal`, `departments`, `employees`, `executive`, `jobs`, `leave`, `notifications`, `profile`, `projects`, `support`, `tasks`).
  * Targeted coverage expansion on weakest modules identified in baseline reporting:
    * `app/core/files.py` — Central database file persistence and streaming (`S9`)
    * `app/features/departments/` (`router.py`, `service.py`, `repository.py`, `schemas.py`) — US-05, US-37
    * `app/features/projects/` (`router.py`, `service.py`, `repository.py`, `schemas.py`) — US-06, US-07
    * `app/features/profile/` (`service.py`, `repository.py`, `router.py`, `schemas.py`) — US-03, US-34
    * `app/features/tasks/repository.py` — US-09, US-10, US-12, US-14
    * `app/features/employees/` (`service.py`, `repository.py`, `router.py`, `schemas.py`) — US-04
  * Security lockout test isolation audit (`test_unlock_and_reset_password_clear_lock` in `backend/tests/test_security_hardening.py`).
  * Full frontend pure-logic unit test suite (`frontend/tests/` executed via `npm test`).
* **Excluded / Out of Scope:**
  * End-to-end live browser GUI tests (Playwright, see [`../gui/gui-testing.md`](../gui/gui-testing.md)) and tests against the live deployment (see [`../black-box/system-testing.md`](../black-box/system-testing.md) and [`../nfr/non-functional.md`](../nfr/non-functional.md)).

---

## 3. Tools and Environment

| Component | Tool & Version | Environment / Configuration |
| :--- | :--- | :--- |
| **Backend Test Runner** | `pytest` `9.2.0` | Python `3.14.6` (`backend/venv`), `TESTING=1`, in-memory SQLite (`sqlite:///:memory:`) via SQLAlchemy `2.1.4` |
| **Backend Coverage** | `pytest-cov` `7.1.0` (`coverage` `7.18.0`) | `--cov=app --cov-branch --cov-report=term-missing --cov-report=html:../docs/testing/coverage/backend` |
| **Frontend Test Runner** | Node.js built-in runner (`node --test`) | Node.js `v26.13.1`, running `frontend/tests/*.test.js` (`npm test`) |
| **CI Proof** | GitHub Actions (`CI` workflow) | `.github/workflows/ci.yml` (`CI/backend`, `CI/frontend`, `CI/migrations`) |
| **Platform** | macOS (`darwin`) | Local development & GitHub `ubuntu-latest` CI runners |

---

## 4. Method

1. **Baseline Measurement:** Added `pytest-cov==7.1.0` to `backend/requirements-dev.txt` and executed the full suite with branch coverage enabled (`--cov=app --cov-branch`) to identify modules with the highest number of red (uncovered statements) and yellow (partially covered branches) lines.
2. **Isolation Hardening:** Audited `test_unlock_and_reset_password_clear_lock` against `app/features/auth/rate_limit.py` and `backend/tests/conftest.py` so module-level sliding-window rate-limiter state is always reset in both fixture setup and `finally` teardown.
3. **Branch-Driven Unit Test Design:** Read uncovered lines from `term-missing` and HTML reports in `docs/testing/coverage/backend/` and wrote isolated tests using in-memory SQLite + FastAPI `TestClient` covering:
   * Happy paths, role guards (`403`), missing entities (`404`), conflict states (`409`), and validation errors (`400`/`422`).
   * Repository query fallbacks (`TaskRepository.is_employee_on_project_roster`, `get_team_for_task`, `get_review_queue` priority fallback, `EmployeeRepository.generate_next_emp_code`).
   * Profile contact updates, self-decision blocking, custom skill creation, case-insensitive skill matching, and status sync between `EMPLOYEE` and `USER_ACCOUNT`.
4. **Verification:** Re-ran the complete backend coverage pass and frontend `npm test` suite to collect exact before/after metrics.

---

## 5. Results

### 5.1 Summary Metrics (Before vs. After)

> *Note:* During this sprint, `origin/develop` also landed PR #187 & PR #188 (growing total codebase statements from `8,066` → `8,384`, base backend tests from `690` → `711`, and frontend tests from `462` → `474`). Final verification on `test/unit-testing-coverage-97` runs all **750 backend tests** against the full `8,384`-statement codebase.

| Metric | Initial Baseline | Final (on `test/unit-testing-coverage-97`) | Net Impact |
| :--- | :---: | :---: | :---: |
| **Backend Tests Passed** | `690` (`0` failed) | **`750`** (`0` failed) | **`+39` new test functions** (`+60` total incl. develop sync) |
| **Backend Statement Coverage (`8,384` final)** | `980 / 8,066` missed (`87.85%`) | **`0 / 8,384` missed (`100.00%`)** | **`+12.15%` (`100%` statements across all `118` files)** |
| **Backend Branch Coverage (`1,900` final)** | `313 / 1,830` partial | **`121 / 1,900` partial (`94%`, `1,779 / 1,900`)** | **`-192` partial branches** |
| **Backend Combined `--cov-branch` Score** | **`84%`** | **`99%`** (`10,163 / 10,284`) | **`+15%` combined score** |
| **Backend Files at `100%` (`--cov-branch` / Stmts)** | `41 / 114` | **`87 / 118` (`--cov-branch`), `118 / 118` (`100%` stmts)** | **`+46` modules at `100%` branch+stmt** |
| **Frontend `npm test`** | `462` (`100` suites, `0` failed) | **`474` (`101` suites, `0` failed)** | **`+12` tests, `0` failed (`~490 ms`)** |

### 5.2 Coverage Before vs. After (Targeted & Key Modules)

| Module | Stmts | Before (`--cov-branch`) | After (`--cov-branch`) | Missed Stmts (`Before -> After`) |
| :--- | :---: | :---: | :---: | :---: |
| `app/core/audit.py` | 77 | 82% | **98%** | 16 → **0** |
| `app/core/config.py` | 102 | 92% | **100%** | 6 → **0** |
| `app/core/deps.py` | 43 | 91% | **100%** | 2 → **0** |
| `app/core/files.py` | 112 | 50% | **98%** | 45 → **0** |
| `app/core/rbac.py` | 47 | 92% | **100%** | 3 → **0** |
| `app/core/security.py` | 41 | 91% | **100%** | 3 → **0** |
| `app/db/session.py` | 14 | 88% | **100%** | 1 → **0** |
| `app/main.py` | 67 | 89% | **100%** | 6 → **0** |
| `app/models/task.py` | 76 | 92% | **100%** | 6 → **0** |
| `app/features/admin/repository.py` | 114 | 91% | **100%** | 7 → **0** |
| `app/features/admin/router.py` | 109 | 88% | **100%** | 13 → **0** |
| `app/features/admin/service.py` | 396 | 76% | **99%** | 72 → **0** |
| `app/features/audit/service.py` | 45 | 96% | **100%** | 1 → **0** |
| `app/features/auth/rate_limit.py` | 43 | 96% | **100%** | 1 → **0** |
| `app/features/auth/router.py` | 58 | 92% | **98%** | 3 → **0** |
| `app/features/auth/service.py` | 185 | 89% | **100%** | 13 → **0** |
| `app/features/client_portal/repository.py` | 96 | 96% | **100%** | 2 → **0** |
| `app/features/client_portal/schemas.py` | 70 | 90% | **100%** | 4 → **0** |
| `app/features/client_portal/service.py` | 201 | 91% | **99%** | 11 → **0** |
| `app/features/departments/router.py` | 110 | 77% | **100%** | 25 → **0** |
| `app/features/departments/schemas.py` | 110 | 68% | **99%** | 23 → **0** |
| `app/features/departments/service.py` | 315 | 77% | **98%** | 66 → **0** |
| `app/features/departments/repository.py` | 112 | 74% | **98%** | 23 → **0** |
| `app/features/employees/service.py` | 119 | 47% | **98%** | 58 → **0** |
| `app/features/employees/repository.py` | 93 | 47% | **97%** | 42 → **0** |
| `app/features/employees/router.py` | 55 | 56% | **100%** | 25 → **0** |
| `app/features/executive/reports.py` | 266 | 93% | **99%** | 12 → **0** |
| `app/features/executive/repository.py` | 120 | 98% | **100%** | 2 → **0** |
| `app/features/leave/policies_router.py` | 36 | 95% | **100%** | 1 → **0** |
| `app/features/leave/reallocation_router.py` | 19 | 95% | **100%** | 1 → **0** |
| `app/features/leave/service.py` | 178 | 95% | **99%** | 5 → **0** |
| `app/features/profile/repository.py` | 111 | 85% | **98%** | 14 → **0** |
| `app/features/profile/router.py` | 38 | 89% | **100%** | 4 → **0** |
| `app/features/profile/schemas.py` | 69 | 96% | **100%** | 1 → **0** |
| `app/features/profile/service.py` | 254 | 58% | **96%** | 78 → **0** |
| `app/features/projects/repository.py` | 102 | 71% | **99%** | 26 → **0** |
| `app/features/projects/risk_service.py` | 124 | 99% | **100%** | 2 → **0** |
| `app/features/projects/router.py` | 185 | 63% | **100%** | 68 → **0** |
| `app/features/projects/schemas.py` | 137 | 90% | **99%** | 7 → **0** |
| `app/features/projects/service.py` | 351 | 58% | **99%** | 125 → **0** |
| `app/features/support/repository.py` | 31 | 97% | **100%** | 1 → **0** |
| `app/features/support/service.py` | 241 | 96% | **98%** | 4 → **0** |
| `app/features/tasks/repository.py` | 175 | 75% | **98%** | 35 → **0** |
| `app/features/tasks/router.py` | 170 | 88% | **98%** | 16 → **0** |
| `app/features/tasks/service.py` | 490 | 81% | **96%** | 62 → **0** |
| **Total Backend (`app/`)** | **8384** | **84%** | **99%** (`100.00%` stmts) | **980 → 0** |

### 5.3 Newly Added Tests

| File | Scope Summary | Target Coverage Area |
| :--- | :--- | :--- |
| `backend/tests/test_projects_crud_and_teams.py` | 3 test functions (CRUD, assignments, teams, access) | `projects/router.py`, `projects/service.py`, `projects/repository.py` (US-06, US-07) |
| `backend/tests/test_profile_and_skill_branches.py` | 2 test functions (profile updates, skill proposals) | `profile/service.py`, `profile/repository.py`, `profile/router.py`, `profile/schemas.py` (US-03, US-34) |
| `backend/tests/test_tasks_repository_unit.py` | 2 test functions (roster eligibility, review queue fallback) | `tasks/repository.py` (US-09, US-10, US-12, US-14) |
| `backend/tests/test_employees_directory.py` | 2 test functions (onboarding, directory filters, status sync) | `employees/service.py`, `employees/repository.py`, `employees/router.py` (US-04) |
| `backend/tests/test_core_files.py` | 3 test functions (upload extraction, file persistence, streaming) | `app/core/files.py` (S9 Postgres file storage & streaming) |
| `backend/tests/test_departments_crud.py` | 3 test functions (schemas, department CRUD, team errors) | `departments/router.py`, `departments/service.py`, `departments/schemas.py` (US-05, US-37) |
| `backend/tests/test_core_audit_rbac_and_main.py` | 5 test functions (audit redaction, config, deps, rate limiter, lifespan, task properties) | `app/core/*`, `app/main.py`, `app/models/task.py`, `auth/rate_limit.py` |
| `backend/tests/test_admin_coverage_boost.py` | 2 test functions (backup paths, system param validation, elevated grants) | `admin/router.py`, `admin/service.py`, `admin/repository.py` |
| `backend/tests/test_tasks_service_branches.py` | 2 test functions (resubmit, review, submission filters, download auth) | `tasks/service.py`, `tasks/router.py`, `tasks/comments.py` |
| `backend/tests/test_tasks_and_departments_coverage.py` | 3 test functions (multipart submit, task service fallbacks, department rollback paths) | `tasks/router.py`, `tasks/service.py`, `tasks/comments.py`, `departments/service.py` |
| `backend/tests/test_platform_edge_cases_coverage.py` | 4 test functions (`pg_dump` mock flow, auth MFA/refresh errors, reports, client portal, project/employee router 404s) | `core/*`, `admin/service.py`, `auth/*`, `executive/*`, `client_portal/*`, `projects/router.py`, `employees/router.py` |
| `backend/tests/test_leave_and_remaining_branches.py` | 2 test functions (leave repositories/reallocation/schemas, client portal & milestone schemas) | `leave/*`, `departments/repository.py`, `client_portal/*`, `projects/schemas.py`, `core/rbac.py` |
| `backend/tests/test_exhaustive_100pct_coverage.py` | 6 test functions (`db/session.py` Postgres reload, `core/pm_profile.py`, `core/rbac.py`, `executive/reports.py`, `projects/service.py`, `employees/repository.py`, `profile/`, `support/`, `leave/`, `tasks/` final edge cases) | Closed remaining statements to **`100.00%`** (`0 / 8,384` missed) |

### 5.4 Saved Command Outputs

**Backend Final Coverage Summary (`TESTING=1 venv/bin/python -m pytest --cov=app --cov-branch --cov-report=term-missing --cov-report=html:../docs/testing/coverage/backend`):**

```text
TOTAL                                         8384      0   1900    121    99%
Coverage HTML written to dir ../docs/testing/coverage/backend
================= 750 passed, 59 warnings in 80.17s (0:01:20) ==================
```

**Frontend Unit Test Output (`cd frontend && npm test`):**

```text
ℹ tests 474
ℹ suites 101
ℹ pass 474
ℹ fail 0
ℹ cancelled 0
ℹ skipped 0
ℹ todo 0
ℹ duration_ms 489.896292
```

The HTML branch coverage report is generated locally at `docs/testing/coverage/backend/index.html` by the command above. It is not committed to the repository; run the command to recreate it.

---

## 6. Defects and Conclusions

### 6.1 Defects Identified

| ID | Description | Severity | Status |
| :--- | :--- | :---: | :--- |
| **DEF-UT-01** | **Flaky test `test_unlock_and_reset_password_clear_lock` (`backend/tests/test_security_hardening.py:236`)** — `login_limiter` in `app/features/auth/rate_limit.py` is a module-level `SlidingWindowLimiter(limit=20, window_seconds=60)` keyed on IP (`testclient`). Because `test_unlock_and_reset_password_clear_lock` triggers 12 `/api/v1/auth/login` calls in a single test, running in the full suite after prior lockout tests exceeded the 20-request bucket and returned `429 Too Many Requests`. **Fix:** Verified `conftest.py` `reset_login_rate_limiter` (`autouse=True`) resets `login_limiter`, and hardened it with a `try / finally` teardown cleanup so buckets are cleared both before and after every test. | Medium | **Fixed** |
| **DEF-UT-02** | **Bug in `ProjectService.list_projects` (`backend/app/features/projects/service.py:278`)** — When `current_user` has role `EMPLOYEE`, line 278 previously ran `db.query(ProjectRepository.get_employee_by_id(db, 0).__class__)`, which resolved to `NoneType` if no employee existed with `emp_id == 0`. **Fix:** Updated line 278 to query `Employee` directly (`db.query(Employee).filter(Employee.account_id == current_user.account_id).first()`) and covered it in `test_close_last_seven_statements_and_extra_branches`. | Medium | **Fixed** |

### 6.2 Unit Testing: How Have You Done It?

Unit testing in WorkSphere was carried out using **`pytest` (`9.2.0`)** with **`pytest-cov` (`7.1.0`)** for the Python/FastAPI backend and the built-in **Node.js test runner (`node --test`)** for React frontend business logic (`frontend/tests/*.test.js`). Each backend test runs in isolation under `TESTING=1` against an ephemeral in-memory SQLite database (`sqlite:///:memory:`) with FastAPI dependency overrides for `get_db` and an `autouse` fixture resetting module-level rate-limiter state between tests. Using `--cov=app --cov-branch`, we identified uncovered red statements and partial yellow decision branches across `core/*`, `db/*`, `admin`, `audit`, `auth`, `client_portal`, `departments`, `employees`, `executive`, `leave`, `profile`, `projects`, `support`, and `tasks`, then authored 13 targeted unit and API test suites covering happy paths, RBAC denials (`403`), missing records (`404`), conflict states (`409`), validation failures (`400`/`422`), mocked `pg_dump` and Postgres engine reload flows, and DB rollback guards — increasing backend statement coverage from **87.85% (`980 / 8,066` missed)** to **100.00% (`0 / 8,384` missed across all `118` files)** and combined `--cov-branch` coverage from **84%** to **99%** (`94%` branch coverage, `1,779 / 1,900` branches; `87 / 118` files at `100%` branch+statement coverage) across **`750` passing backend tests** alongside **`474` passing frontend tests**.

### 6.3 Coverage Scope & Verification Notes (`100.00%` Statement / `99%` Combined `--cov-branch`)

* **Statement Coverage (`100.00%`):** Every single executable statement in the backend (`8,384 / 8,384` lines across all `118` modules; `0` missed, `0` excluded) is exercised without `.coveragerc` exclusions or `# pragma: no cover` suppressions.
* **Branch Coverage (`94%` / `--cov-branch` Combined `99%`):** Out of `1,900` tracked branch arcs, `1,779` (`94%`) are covered and `121` partial branch arcs remain across `31` files (mainly short-circuit `or`/filter fallbacks in `tasks/service.py`, `profile/service.py`, `departments/service.py`, and `support/service.py`). In the `coverage.py` HTML index (`docs/testing/coverage/backend/index.html`), Statement Coverage displays **`100%`** (`8384/8384`), Branch Coverage displays **`94%`** (`1779/1900`), and Combined `--cov-branch` displays **`99%`** (`10163/10284`).

### 6.4 Key Takeaways

* Tracking **branch coverage** (`--cov-branch`) uncovered subtle error branches and validation gaps in `projects/service.py`, `profile/service.py`, and `employees/` that line-only checks overlook — and even exposed a latent `None.__class__` bug in `ProjectService.list_projects`.
* Isolating shared in-memory state (`login_limiter.reset()` in both setup and teardown) is essential when running hundreds of security and auth tests inside a single pytest process.
