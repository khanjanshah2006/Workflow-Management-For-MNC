# Backend Mutation Testing Report

**Branch:** `test/mutation-testing`  
**Baseline Commit:** `ebde37d`  
**Tooling:** `mutmut 3.10.0` | Python `3.14.7` | `pytest 9.2.0`  
**Configuration:** [`backend/pyproject.toml`](../../../backend/pyproject.toml)

---

## 1. Executive Summary

| Metric | Value |
|---|---:|
| Source Scope | `backend/app` (118 Python modules) |
| Test Suite (Baseline → Final) | `750 passed` → `762 passed` (0 failed, 0 skipped) |
| Total Mutants Generated | `19,198` |
| Evaluated | `19,198` (`100%`) |
| Killed (`🎉`) | `12,429` |
| Survived (`🙁`) | `5,665` |
| No Tests / Not Covered (`🫥`) | `1,104` |
| Timeouts / Suspicious | `0` / `0` |
| **Standard Mutation Score** | **68.69%** (`12,429 / (12,429 + 5,665) × 100`) |

> **Note on denominator:** Standard mutation score excludes `1,104` `no_tests` (uncovered) mutants (`977` in `app/features/auth/service.py` and `127` in `app/features/admin/repository.py`).

---

## 2. Commands & Configuration

```toml
# backend/pyproject.toml
[tool.mutmut]
source_paths = ["app"]
also_copy = ["tests", "scripts"]
pytest_add_cli_args_test_selection = ["tests"]
pytest_add_cli_args = ["-q"]
```

- **Baseline test run:** `backend/venv/bin/pytest backend/tests -q` (`750 passed, 5 warnings in 146.16s`)
- **Mutation run:** `cd backend && venv/bin/mutmut run --max-children 6` (`19,198` mutants evaluated at `2.30 mutations/s`)
- **Final regression run:** `backend/venv/bin/pytest backend/tests -q` (`762 passed, 5 warnings in 161.37s`)

---

## 3. Module-Wise Results (Key Modules & High-Score Highlights)

### Security, Auth & Core (80%–100%)

| Module | Total | Killed | Survived | No Tests | Score |
|---|---:|---:|---:|---:|---:|
| `app/core/security.py` | 100 | 100 | 0 | 0 | **100.0%** |
| `app/features/auth/rate_limit.py` | 63 | 63 | 0 | 0 | **100.0%** |
| `app/features/auth/repository.py` | 42 | 42 | 0 | 0 | **100.0%** |
| `app/features/auth/router.py` | 15 | 15 | 0 | 0 | **100.0%** |
| `app/features/audit/service.py` | 123 | 123 | 0 | 0 | **100.0%** |
| `app/features/audit/repository.py` | 94 | 94 | 0 | 0 | **100.0%** |
| `app/core/deps.py` | 104 | 103 | 1 | 0 | **99.0%** |
| `app/core/rbac.py` | 91 | 88 | 3 | 0 | **96.7%** |
| `app/core/audit.py` | 138 | 126 | 12 | 0 | **91.3%** |
| `app/core/scope.py` | 136 | 117 | 19 | 0 | **86.0%** |
| `app/core/client_link.py` | 22 | 18 | 4 | 0 | **81.8%** |
| `app/core/files.py` | 364 | 287 | 77 | 0 | 78.8% |
| `app/core/pm_profile.py` | 65 | 41 | 24 | 0 | 63.1% |
| `app/core/config.py` | 333 | 166 | 167 | 0 | 49.8% |

### Feature Services & Repositories

| Module | Total | Killed | Survived | No Tests | Score |
|---|---:|---:|---:|---:|---:|
| `app/features/projects/risk_service.py` | 532 | 478 | 54 | 0 | **89.8%** |
| `app/features/client_portal/repository.py` | 193 | 172 | 21 | 0 | **89.1%** |
| `app/features/leave/service.py` | 790 | 664 | 126 | 0 | **84.1%** |
| `app/features/executive/service.py` | 124 | 103 | 21 | 0 | **83.1%** |
| `app/features/departments/repository.py` | 220 | 180 | 40 | 0 | **81.8%** |
| `app/features/projects/repository.py` | 120 | 98 | 22 | 0 | **81.7%** |
| `app/features/tasks/overdue.py` | 325 | 264 | 61 | 0 | **81.2%** |
| `app/features/leave/review_service.py` | 507 | 401 | 106 | 0 | 79.1% |
| `app/features/leave/reallocation_service.py` | 476 | 372 | 104 | 0 | 78.2% |
| `app/features/tasks/repository.py` | 324 | 251 | 73 | 0 | 77.5% |
| `app/features/employees/repository.py` | 196 | 151 | 45 | 0 | 77.0% |
| `app/features/tasks/comments.py` | 243 | 186 | 57 | 0 | 76.5% |
| `app/features/profile/repository.py` | 255 | 186 | 69 | 0 | 72.9% |
| `app/features/client_portal/service.py` | 1,060 | 742 | 318 | 0 | 70.0% |
| `app/features/leave/repository.py` | 767 | 536 | 231 | 0 | 69.9% |
| `app/features/departments/service.py` | 824 | 545 | 279 | 0 | 66.1% |
| `app/features/tasks/service.py` | 1,717 | 1,134 | 583 | 0 | 66.0% |
| `app/features/projects/service.py` | 983 | 644 | 339 | 0 | 65.5% |
| `app/features/employees/service.py` | 373 | 244 | 129 | 0 | 65.4% |
| `app/features/profile/service.py` | 984 | 627 | 357 | 0 | 63.7% |
| `app/features/support/service.py` | 1,117 | 701 | 416 | 0 | 62.8% |
| `app/features/tasks/router.py` | 128 | 80 | 48 | 0 | 62.5% |
| `app/features/admin/service.py` | 1,465 | 845 | 620 | 0 | 57.7% |
| `app/features/executive/repository.py` | 701 | 386 | 315 | 0 | 55.1% |
| `app/features/executive/reports.py` | 1,748 | 876 | 872 | 0 | 50.1% |
| `app/features/auth/service.py` | 977 | 0 | 0 | 977 | 0.0% (no direct hits) |
| `app/features/admin/repository.py` | 127 | 0 | 0 | 127 | 0.0% (no direct hits) |

---

## 4. Targeted Tests Added (MuTAP-Style Rounds)

1. **`backend/tests/test_security_hardening.py`** — `test_limiter_sweep_preserves_active_and_drops_boundary_keys`
   - Verifies `SlidingWindowLimiter._sweep()` preserves active in-window buckets, drops exact-boundary buckets (`hits[-1] <= cutoff`), and cleans up empty deques (brought `rate_limit.py` to **100.0%**).
2. **`backend/tests/test_pm_dashboard.py`** — extended `test_overdue_and_repeated_rejection_counts`
   - Adds an empty second project to verify `Task.project_id == project_id` filtering and zero-count fallbacks in `ProjectRiskService` (brought `risk_service.py` to **89.8%**).
3. **`backend/tests/test_executive_dashboard.py`** — `test_executive_repository_task_kpis_boundaries`
   - Verifies `ExecutiveRepository.get_task_kpis` 30-day completion window, `completed_at`/`updated_at` coalesce fallback, and overdue vs future/no-due task counts.
4. **`backend/tests/test_backup_anomalies.py`** — `test_anomaly_alerts_filters_noise_and_respects_threshold_boundary`
   - Verifies `AdminService.get_anomaly_alerts` skips non-`LOGIN`, non-`USER_ACCOUNT`, and `SUCCESS` rows and triggers only strictly above `failed_login_threshold`.
5. **`backend/tests/test_task_review.py`** — `test_review_task_not_found_404` and `test_review_task_system_admin_can_review`
   - Verifies `404` + detail message on nonexistent task IDs and `SYSTEM_ADMIN` role alias authorization in `TaskReviewService.review_task`.

---

## 5. Remaining Gaps & Next Steps

1. **Uncovered modules:** `app/features/auth/service.py` (`977` `no_tests`) and `app/features/admin/repository.py` (`127` `no_tests`) need direct unit/service test coverage.
2. **PDF rendering:** `611` of the `872` survivors in `app/features/executive/reports.py` are in `_generate_pdf_report` (ReportLab layout/styling constants).
3. **Frontend mutation testing:** Stage 3 (Stryker / JS test suite) can follow after resolving the 2 pre-existing failures in `frontend/tests/downloadAndNav.test.js`.
