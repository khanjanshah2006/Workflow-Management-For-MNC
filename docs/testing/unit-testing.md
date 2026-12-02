# Unit Testing & Code Coverage Report — WorkSphere (Group 1)

**Date:** 2026-12-02  
**Branch:** `test/unit-testing-coverage`  
**Owner:** Group 1 (Unit Testing + Coverage)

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
  * End-to-end live browser GUI tests (Group 4: Playwright) and live deployment smoke tests (Group 3 & Group 6).
  * Production-only PostgreSQL subprocess paths (`pg_dump` in `app/features/admin/service.py`) and ASGI/uvicorn lifecycle hooks (`app/main.py`) that cannot execute under `TESTING=1` SQLite unit runs.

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

| Metric | Before (Baseline) | After (Final) | Change |
| :--- | :---: | :---: | :---: |
| **Backend Tests Passed** | `690` (`0` failed) | **`705`** (`0` failed) | **`+15` test functions** (across 6 new suites) |
| **Backend Statements (`8066` total)** | `980` missed (`87.85%`) | **`395` missed (`95.10%`)** | **`+585` statements covered** |
| **Backend Partial Branches (`1830` total)** | `313` partial | **`305` partial** | `-8` partial branches |
| **Backend Overall `--cov-branch` Score** | **`84%`** | **`92%`** | **`+8%` total coverage** |
| **Frontend `npm test`** | `462` (`100` suites, `0` failed) | **`462` (`100` suites, `0` failed)** | Stable (`~402 ms`) |

### 5.2 Coverage Before vs. After (Targeted & Key Modules)

| Module | Stmts | Before (`--cov-branch`) | After (`--cov-branch`) | Missed Stmts (`Before -> After`) |
| :--- | :---: | :---: | :---: | :---: |
| `app/core/files.py` | 107 | 50% | **92%** | 45 → **4** |
| `app/features/departments/router.py` | 110 | 77% | **100%** | 25 → **0** |
| `app/features/departments/schemas.py` | 110 | 68% | **93%** | 23 → **3** |
| `app/features/departments/service.py` | 311 | 77% | **89%** | 66 → **28** |
| `app/features/departments/repository.py` | 112 | 74% | **88%** | 23 → **8** |
| `app/features/projects/repository.py` | 102 | 71% | **99%** | 26 → **0** |
| `app/features/projects/router.py` | 185 | 63% | **97%** | 68 → **6** |
| `app/features/projects/service.py` | 343 | 58% | **94%** | 125 → **10** |
| `app/features/profile/service.py` | 237 | 58% | **93%** | 78 → **6** |
| `app/features/profile/repository.py` | 111 | 85% | **95%** | 14 → **2** |
| `app/features/profile/router.py` | 38 | 89% | **100%** | 4 → **0** |
| `app/features/profile/schemas.py` | 54 | 96% | **100%** | 1 → **0** |
| `app/features/tasks/repository.py` | 175 | 75% | **98%** | 35 → **0** |
| `app/features/employees/service.py` | 116 | 47% | **97%** | 58 → **1** |
| `app/features/employees/repository.py` | 93 | 47% | **93%** | 42 → **3** |
| `app/features/employees/router.py` | 55 | 56% | **97%** | 25 → **2** |
| **Total Backend (`app/`)** | **8066** | **84%** | **92%** | **980 → 395** |

### 5.3 Newly Added Tests

| File | Test Functions | Target Coverage Area |
| :--- | :--- | :--- |
| `backend/tests/test_projects_crud_and_teams.py` | `test_create_list_get_projects_and_validation_errors`, `test_project_assignments_teams_and_memberships`, `test_project_access_and_repository_helpers` | `projects/router.py`, `projects/service.py`, `projects/repository.py` (US-06, US-07) |
| `backend/tests/test_profile_and_skill_branches.py` | `test_profile_me_update_and_skills_endpoints`, `test_skill_proposal_validations_queue_and_decisions` | `profile/service.py`, `profile/repository.py`, `profile/router.py`, `profile/schemas.py` (US-03, US-34) |
| `backend/tests/test_tasks_repository_unit.py` | `test_roster_eligibility_and_reassignment_methods`, `test_team_lookups_and_review_queue_priority_fallback` | `tasks/repository.py` (US-09, US-10, US-12, US-14) |
| `backend/tests/test_employees_directory.py` | `test_employee_onboarding_auto_code_and_validations`, `test_employee_directory_filters_detail_and_status_sync` | `employees/service.py`, `employees/repository.py`, `employees/router.py` (US-04) |
| `backend/tests/test_core_files.py` | `test_get_file_extension_recognizes_compound_and_simple`, `test_extract_upload_data_variants_and_errors`, `test_save_file_validation_metadata_and_streaming` | `app/core/files.py` (S9 Postgres file storage & streaming) |
| `backend/tests/test_departments_crud.py` | `test_department_schemas_validation`, `test_department_crud_endpoints_and_delete`, `test_department_team_error_paths_and_tasks_endpoint` | `departments/router.py`, `departments/service.py`, `departments/schemas.py`, `departments/repository.py` (US-05, US-37) |

### 5.4 Saved Command Outputs

**Backend Final Coverage Summary (`TESTING=1 venv/bin/python -m pytest --cov=app --cov-branch ...`):**

```text
TOTAL                                         8066    395   1830    305    92%
Coverage HTML written to dir ../docs/testing/coverage/backend
================= 705 passed, 46 warnings in 71.83s (0:01:11) ==================
```

**Frontend Unit Test Output (`cd frontend && npm test`):**

```text
ℹ tests 462
ℹ suites 100
ℹ pass 462
ℹ fail 0
ℹ cancelled 0
ℹ skipped 0
ℹ todo 0
ℹ duration_ms 401.865709
```

HTML branch coverage report generated locally at `docs/testing/coverage/backend/index.html`.

---

## 6. Defects and Conclusions

### 6.1 Defects Identified

| ID | Description | Severity | Status |
| :--- | :--- | :---: | :--- |
| **DEF-UT-01** | **Flaky test `test_unlock_and_reset_password_clear_lock` (`backend/tests/test_security_hardening.py:236`)** — `login_limiter` in `app/features/auth/rate_limit.py` is a module-level `SlidingWindowLimiter(limit=20, window_seconds=60)` keyed on IP (`testclient`). Because `test_unlock_and_reset_password_clear_lock` triggers 12 `/api/v1/auth/login` calls in a single test, running in the full suite after prior lockout tests exceeded the 20-request bucket and returned `429 Too Many Requests`. **Fix:** Verified `conftest.py` `reset_login_rate_limiter` (`autouse=True`) resets `login_limiter`, and hardened it with a `try / finally` teardown cleanup so buckets are cleared both before and after every test. | Medium | **Fixed** |
| **DEF-UT-02** | **Bug in `ProjectService.list_projects` (`backend/app/features/projects/service.py:274`)** — When `current_user` has role `EMPLOYEE`, line 274 runs `db.query(ProjectRepository.get_employee_by_id(db, 0).__class__)`, which resolves to `NoneType` if no employee exists with `emp_id == 0`. | Medium | **Open** (Logged) |

### 6.2 Unit Testing: How Have You Done It?

Unit testing in WorkSphere was carried out using **`pytest` (`9.2.0`)** with **`pytest-cov` (`7.1.0`)** for the Python/FastAPI backend and the built-in **Node.js test runner (`node --test`)** for React frontend business logic (`frontend/tests/*.test.js`). Each backend test runs in isolation under `TESTING=1` against an ephemeral in-memory SQLite database (`sqlite:///:memory:`) with FastAPI dependency overrides for `get_db` and an `autouse` fixture resetting module-level rate-limiter state between tests. Using `--cov=app --cov-branch`, we first identified uncovered red statements and partial yellow decision branches in `core/files.py`, `departments`, `projects`, `profile`, `tasks/repository.py`, and `employees`, then authored targeted white-box unit and endpoint tests covering happy paths, RBAC denials (`403`), missing records (`404`), conflict states (`409`), and validation failures (`400`/`422`), increasing total backend coverage from **84% (`980` missed statements)** to **92% (`395` missed statements; `95.10%` statement coverage)** across **`705` passing backend tests** alongside **`462` passing frontend tests**.

### 6.3 Coverage Gap Justification (Remaining ~8% Uncovered)

* **PostgreSQL-Specific Production Paths:** Test runs use SQLite (`sqlite:///:memory:`), leaving external PostgreSQL `pg_dump` backup subprocess execution (`app/features/admin/service.py`) and Postgres-only engine configuration (`app/db/session.py`) outside local unit coverage.
* **Infrastructure & Defensive Error Handlers:** Uvicorn server startup/CORS hooks (`app/main.py` lines 37–41) and defensive rollback/fallback `except` blocks (`app/core/audit.py`, `app/core/rbac.py`) are guarded defensively rather than forced via artificial monkeypatching.
* **Open Code Defects:** Unreachable/buggy paths such as `DEF-UT-02` (`ProjectService.list_projects` line 274) remain uncovered until patched in the feature code.

### 6.4 Key Takeaways

* Tracking **branch coverage** (`--cov-branch`) uncovered subtle error branches and validation gaps in `projects/service.py`, `profile/service.py`, and `employees/` that line-only checks overlook — and even exposed a latent `None.__class__` bug in `ProjectService.list_projects`.
* Isolating shared in-memory state (`login_limiter.reset()` in both setup and teardown) is essential when running hundreds of security and auth tests inside a single pytest process.
