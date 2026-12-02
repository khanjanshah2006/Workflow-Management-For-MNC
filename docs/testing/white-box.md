# White-Box Testing Report — Group 2

**Tester / Author:** Ridhang Jain  
**Repository:** WorkSync (`Workflow-Management-For-MNC`)  
**Branch / Base Commit:** `test/white-box-testing` (branched from `develop` at `ebde37d`)  
**Date:** 2026-12-03

---

## 1. Objective

The objective of Group 2 white-box testing is to inspect the internal control flow, branch conditions, role-authorization paths, boundary conditions, and exception-handling behavior of critical WorkSync backend business logic, verify independent basis-path coverage via McCabe's Cyclomatic Complexity, add PyTest path and boundary tests for all uncovered paths, and resolve every structural defect discovered during code-level analysis.

---

## 2. Scope

In accordance with the WorkSphere Group 2 Testing Guide, structural control-flow analysis targeted three core backend functions, plus surrounding security and workflow modules audited during path tracing:

1. **Auth Account Lockout Counter** — `_record_failed_attempt` in [`backend/app/features/auth/service.py`](../../backend/app/features/auth/service.py#L78-L101)
2. **Leave Application Validation** — `LeaveService.validate_leave_application` in [`backend/app/features/leave/service.py`](../../backend/app/features/leave/service.py#L55-L152)
3. **Task Review Evaluation Engine** — `TaskReviewService.review_task` in [`backend/app/features/tasks/service.py`](../../backend/app/features/tasks/service.py#L1134-L1374)
4. **Adjacent Inspected Modules (Defect Resolution)** — [`backend/app/core/files.py`](../../backend/app/core/files.py), [`backend/app/features/tasks/router.py`](../../backend/app/features/tasks/router.py), `TaskSubmissionService` (`tasks/service.py`), and [`backend/app/features/leave/review_service.py`](../../backend/app/features/leave/review_service.py)

---

## 3. Tools and environment

| Component | Version / Configuration |
| :--- | :--- |
| **OS** | Windows (`win32`) |
| **Python** | `Python 3.14.5` (`backend/venv/Scripts/python.exe`) |
| **Test Framework** | `pytest 9.2.0` (`$env:TESTING="1"`, matching `.github/workflows/ci.yml`) |
| **Database Under Test** | In-memory SQLite (`sqlite:///:memory:` + `StaticPool`) via SQLAlchemy ORM + FastAPI `TestClient` |
| **Frontend Regression Checks** | Node.js built-in test runner (`node --test`), `oxlint`, Vite `8.3.4` (`npm run build` with `VITE_API_BASE_URL`) |
| **Coverage Tooling Constraint** | Invoking `pytest --cov` / `coverage run` under Windows Python 3.14.5 raises `ImportError: PyO3 modules compiled for CPython 3.8 or older may only be initialized once per interpreter process` in `bcrypt._bcrypt` during collection; therefore structural path completeness was verified through explicit basis-path enumeration and execution via `pytest -q` without `--cov`. |

---

## 4. Method

1. **Control-Flow Graph (CFG) Construction:** Each target function was decomposed into numbered basic blocks and procedural decision nodes (`if`, `elif`, `for`, ternary conditional expression, and `try/except` error edges).
2. **Cyclomatic Complexity Calculation ($V(G)$):** Verified independently using both standard formulas:
   - Graph formula: $V(G) = E - N + 2$ (where $E$ is edges and $N$ is nodes)
   - Predicate formula: $V(G) = D + 1$ (where $D$ is binary decision outcomes)
3. **Basis-Path Derivation & Mapping:** Derived $V(G)$ independent basis paths covering every edge at least once, mapped each path to existing unit/integration tests, and added PyTest tests in [`backend/tests/test_whitebox_paths.py`](../../backend/tests/test_whitebox_paths.py) for uncovered paths, boundary conditions, and newly uncovered defects.
4. **Defect Remediation & Regression:** Fixed all 7 white-box defects (`WB-DEF-01` through `WB-DEF-07`), added dedicated regression tests, and re-ran the full backend and frontend suites.

---

## 5. Results

### Summary Metrics

| Target Function | File & Lines | Nodes ($N$) | Edges ($E$) | Decisions ($D$) | $V(G) = E - N + 2$ | $V(G) = D + 1$ | Basis Paths | New/Regression Tests Added |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| `_record_failed_attempt` | `backend/app/features/auth/service.py:78-101` | 10 | 12 | 3 | **4** | **4** | 4 (+1 edge) | 5 tests in `test_whitebox_paths.py` |
| `LeaveService.validate_leave_application` | `backend/app/features/leave/service.py:55-152` | 20 | 28 | 9 | **10** | **10** | 10 | 10 tests in `test_whitebox_paths.py` |
| `TaskReviewService.review_task` | `backend/app/features/tasks/service.py:1134-1374` | 51 | 77 | 27 | **28** | **28** | 28 | 8 tests in `test_whitebox_paths.py` (+ existing suites) |

| Suite / Check | Baseline (`origin/develop` @ `ebde37d`) | After White-Box Fixes & Additions |
| :--- | :--- | :--- |
| **Backend targeted (`test_whitebox_paths.py`)** | N/A | **27 passed, 0 failed** (`9.66s`) |
| **Backend full (`pytest -q`)** | `749 passed, 1 failed` (`319.05s`) — `test_core_files.py:126` failed (`WB-DEF-04`) | **777 passed, 0 failed** (`353.83s`) |
| **Frontend unit (`npm test`)** | `474 passed, 0 failed` (`101` suites, `2359.15ms`) | **474 passed, 0 failed** (`101` suites, `2670.44ms`) |
| **Frontend lint (`npm run lint`)** | Not run at baseline | **0 errors, 28 warnings** (`189` files, `933ms`) |
| **Frontend build (`npm run build`)** | Not run at baseline | **Passed** (`283` modules transformed in `2.01s`) |

---

### 5.1 Function 1 — `_record_failed_attempt` (`backend/app/features/auth/service.py:78-101`)

#### CFG Nodes
- `N1`: Entry + `failed_count = AuthRepository.increment_failed_login(db, account)` (line 83)
- `N2`: Decision `failed_count < settings.failed_login_threshold` (line 84)
- `N3`: `return {}` (line 85)
- `N4`: Decision `account.locked_until is not None and _as_utc(account.locked_until) > now` (line 86)
- `N5`: `return {}` (line 88)
- `N6`: `account.locked_until = now + timedelta(minutes=settings.lockout_minutes)` (line 89)
- `N7`: Loop Decision `for admin in AuthRepository.list_active_platform_admins(db)` (line 90)
- `N8`: `NotificationService.create_notification(...)` (lines 91–99)
- `N9`: `return {"account_locked": True, "locked_until": ...}` (line 101)
- `N10`: Exit

#### Control-Flow Graph

```mermaid
flowchart TD
    N1["N1: Entry & increment_failed_login (L83)"] --> N2{"N2: failed_count < threshold? (L84)"}
    N2 -->|True| N3["N3: return empty dict (L85)"]
    N3 --> N10(["N10: Exit"])
    N2 -->|False| N4{"N4: locked_until not None and > now? (L86)"}
    N4 -->|True| N5["N5: return empty dict already locked (L88)"]
    N5 --> N10
    N4 -->|False| N6["N6: set account.locked_until (L89)"]
    N6 --> N7{"N7: next active admin? (L90)"}
    N7 -->|Has item| N8["N8: create SECURITY_ALERT notification (L91-99)"]
    N8 --> N7
    N7 -->|Done| N9["N9: return account_locked=True (L101)"]
    N9 --> N10
```

#### Cyclomatic Complexity
- Nodes $N = 10$, Edges $E = 12$, Decision points $D = 3$ (`N2`, `N4`, `N7`)
- $V(G) = E - N + 2 = 12 - 10 + 2 = 4$
- $V(G) = D + 1 = 3 + 1 = 4$

#### Independent Basis Paths & Test Mapping

| Path | Node Sequence | Situation | Expected Outcome | Test Mapping |
| :--- | :--- | :--- | :--- | :--- |
| **P1** | `N1 → N2 → N3 → N10` | `failed_count < 5` (attempts 1–4) | Returns `{}`; `locked_until` stays `None` | `tests/test_whitebox_paths.py::test_record_failed_attempt_p1_below_threshold`; `tests/test_security_hardening.py::test_lockout_after_threshold_returns_423` |
| **P2** | `N1 → N2 → N4 → N5 → N10` | `failed_count >= 5` while `locked_until > now` | Returns `{}`; preserves existing lock and sends 0 new alerts | `tests/test_whitebox_paths.py::test_record_failed_attempt_p2_already_locked` *(Added)* |
| **P3** | `N1 → N2 → N4 → N6 → N7 → N9 → N10` | `failed_count >= 5`, unlocked, 0 active platform admins | Locks account for 15 min, creates 0 notifications, returns `account_locked: True` | `tests/test_whitebox_paths.py::test_record_failed_attempt_p3_no_active_admins` *(Added)* |
| **P4** | `N1 → N2 → N4 → N6 → N7 → N8 → N7 → N9 → N10` | `failed_count >= 5`, unlocked, >=1 active admin/sysadmin | Locks account and creates `SECURITY_ALERT` notifications for active admins | `tests/test_whitebox_paths.py::test_record_failed_attempt_p4_locks_and_notifies_active_admins`; `tests/test_security_hardening.py::test_lockout_notifies_admins_and_appears_in_alerts` |
| **Edge** | `N1 → N2 → N4(F) → N6 → N7 → N8 → N7 → N9 → N10` | Expired `locked_until <= now` at threshold | `_as_utc(locked_until) > now` is `False`; re-locks account and alerts | `tests/test_whitebox_paths.py::test_record_failed_attempt_expired_lock_relocks` *(Added)* |

---

### 5.2 Function 2 — `LeaveService.validate_leave_application` (`backend/app/features/leave/service.py:55-152`)

#### CFG Nodes
- `L1`: Fetch `leave_type` (L77) + Decision `leave_type is None` (L78)
- `L2`: `raise HTTPException(404, "Leave type not found")` (L79)
- `L3`: Decision `not leave_type.is_active` (L85)
- `L4`: `raise HTTPException(400, "Leave type is not active")` (L86)
- `L5`: Decision `data.end_date < data.start_date` (L92)
- `L6`: `raise HTTPException(400, "End date must be >= start date")` (L93)
- `L7`: Decision `today is None` (L99)
- `L8`: `today = date.today()` (L100)
- `L9`: Decision `data.start_date < today` (L101)
- `L10`: `raise HTTPException(400, "Cannot apply for leave in the past")` (L102)
- `L11`: Decision `data.start_date.year != data.end_date.year` (L108)
- `L12`: `raise HTTPException(400, "Leave cannot span calendar years")` (L109)
- `L13`: Compute `total_days` (L115) + Decision `total_days <= 0` (L116)
- `L14`: `raise HTTPException(400, "Selected range contains no working days")` (L117)
- `L15`: Decision `LeaveRepository.has_overlapping_request(...)` (L123)
- `L16`: `raise HTTPException(409, "Overlapping leave request exists")` (L124)
- `L17`: Compute `used_days`, `pending_days`, `available_days` (L130–145) + Decision `used_days + pending_days + total_days > leave_type.yearly_quota` (L146)
- `L18`: `raise HTTPException(400, "Insufficient leave balance ...")` (L147)
- `L19`: `return leave_type, total_days` (L152)
- `L20`: Exit

#### Control-Flow Graph

```mermaid
flowchart TD
    L1{"L1: leave_type is None? (L78)"} -->|True| L2["L2: raise 404 (L79)"] --> L20(["L20: Exit"])
    L1 -->|False| L3{"L3: not leave_type.is_active? (L85)"} -->|True| L4["L4: raise 400 inactive (L86)"] --> L20
    L3 -->|False| L5{"L5: end_date < start_date? (L92)"} -->|True| L6["L6: raise 400 range (L93)"] --> L20
    L5 -->|False| L7{"L7: today is None? (L99)"}
    L7 -->|True| L8["L8: today = date.today() (L100)"] --> L9{"L9: start_date < today? (L101)"}
    L7 -->|False| L9
    L9 -->|True| L10["L10: raise 400 past date (L102)"] --> L20
    L9 -->|False| L11{"L11: start.year != end.year? (L108)"} -->|True| L12["L12: raise 400 cross-year (L109)"] --> L20
    L11 -->|False| L13{"L13: total_days <= 0? (L116)"} -->|True| L14["L14: raise 400 no working days (L117)"] --> L20
    L13 -->|False| L15{"L15: has_overlapping_request? (L123)"} -->|True| L16["L16: raise 409 overlap (L124)"] --> L20
    L15 -->|False| L17{"L17: used + pending + total > quota? (L146)"} -->|True| L18["L18: raise 400 insufficient balance (L147)"] --> L20
    L17 -->|False| L19["L19: return leave_type, total_days (L152)"] --> L20
```

#### Cyclomatic Complexity
- Nodes $N = 20$, Edges $E = 28$, Decision points $D = 9$ (`L1, L3, L5, L7, L9, L11, L13, L15, L17`)
- $V(G) = E - N + 2 = 28 - 20 + 2 = 10$
- $V(G) = D + 1 = 9 + 1 = 10$

#### Independent Basis Paths & Test Mapping

| Path | Node Sequence | Situation | Expected Outcome | Test Mapping |
| :--- | :--- | :--- | :--- | :--- |
| **P1** | `L1 → L2 → L20` | Unknown `leave_type_id` | Raises 404 `"Leave type not found"` | `tests/test_whitebox_paths.py::test_validate_leave_p1_not_found`; `tests/test_leave_requests.py::test_inactive_and_nonexistent_leave_type` |
| **P2** | `L1 → L3 → L4 → L20` | `leave_type.is_active == False` | Raises 400 `"Leave type is not active"` | `tests/test_whitebox_paths.py::test_validate_leave_p2_inactive_type`; `tests/test_leave_requests.py::test_inactive_and_nonexistent_leave_type` |
| **P3** | `L1 → L3 → L5 → L6 → L20` | `end_date < start_date` | Raises 400 `"End date must be greater than or equal to start date"` | `tests/test_whitebox_paths.py::test_validate_leave_p3_end_before_start` *(Added)* |
| **P4** | `L1 → L3 → L5 → L7(T) → L8 → L9 → L10 → L20` | `today=None` & yesterday's `start_date` | Uses `date.today()` and raises 400 past-date | `tests/test_whitebox_paths.py::test_validate_leave_p4_today_none_past_date` *(Added)* |
| **P5** | `L1 → L3 → L5 → L7(F) → L9 → L10 → L20` | Explicit `today` & `start_date < today` | Raises 400 `"Cannot apply for leave in the past"` | `tests/test_whitebox_paths.py::test_validate_leave_p5_explicit_today_past_date`; `tests/test_leave_requests.py::test_apply_leave_past_or_cross_year_fails_400` |
| **P6** | `... → L9(F) → L11 → L12 → L20` | Leave spans Dec 30 -> Jan 2 | Raises 400 cross-calendar-year error | `tests/test_whitebox_paths.py::test_validate_leave_p6_cross_year_span`; `tests/test_leave_requests.py::test_apply_leave_past_or_cross_year_fails_400` |
| **P7** | `... → L11(F) → L13 → L14 → L20` | Saturday–Sunday range (`total_days == 0`) | Raises 400 `"Selected range contains no working days"` | `tests/test_whitebox_paths.py::test_validate_leave_p7_weekend_no_working_days` *(Added)* |
| **P8** | `... → L13(F) → L15 → L16 → L20` | Overlaps existing `PENDING`/`APPROVED` leave | Raises 409 `"Overlapping leave request exists"` | `tests/test_whitebox_paths.py::test_validate_leave_p8_overlapping_request`; `tests/test_leave_requests.py::test_apply_leave_overlapping_dates_fails_409` |
| **P9** | `... → L15(F) → L17 → L18 → L20` | `approved(3) + pending(1) + req(2) > quota(5)` | Raises 400 `"Insufficient leave balance (Available: 1 days)"` | `tests/test_whitebox_paths.py::test_validate_leave_p9_insufficient_balance`; `tests/test_leave_requests.py::test_apply_leave_exceeding_quota_fails_400` |
| **P10** | `... → L17(F) → L19 → L20` | Valid working dates, exact quota equality (`== 5`), only `CANCELLED`/`REJECTED` overlap | Returns `(leave_type, 2)` | `tests/test_whitebox_paths.py::test_validate_leave_p10_valid_exact_boundary_ignores_cancelled`; `tests/test_leave_requests.py::test_apply_leave_success_counts_business_days_only` |

---

### 5.3 Function 3 — `TaskReviewService.review_task` (`backend/app/features/tasks/service.py:1134-1374`)

> **CFG Scope Note:** Analysis reflects the hardened post-fix implementation (`WB-DEF-01`, `WB-DEF-02`, `WB-DEF-03` resolved), counting every procedural control-flow decision (`if`, `elif`, conditional `scope_filter` expression, and `try/except` handler edge).

#### CFG Nodes (`N = 51`)
- `R1`: Fetch `task` (L1146) + `not task?` (L1147) | `R2`: `raise 404` (L1148)
- `R3`: Resolve `effective_roles` + `"ADMIN"/"SYSTEM_ADMIN" in effective_roles?` (L1153–1174) | `R4`: `is_authorized = True` (L1175)
- `R5`: `roles.PM in effective_roles?` (L1176) | `R6`: Fetch `pm, project` + `pm and project and project.pm_id == pm.pm_id?` (L1177–1179) | `R7`: `is_authorized = True` (L1180)
- `R8`: `not (effective_roles & {"TEAM_LEAD","EMPLOYEE"})?` (L1181) | `R8a`: `raise 403 PM scope` (L1182)
- `R9`: `not is_authorized and effective_roles & {"TEAM_LEAD","EMPLOYEE"}?` (L1187)
- `R10`: Fetch `emp` + `not emp?` (L1188–1189) | `R10a`: `raise 403 no Employee profile` (L1190)
- `R11`: `if task.assigned_to?` (L1197) | `R12`: `task.team_id is not None?` (L1200) | `R13`: `Team.team_id == task.team_id` (L1199) | `R13b`: `or_(project_id IS NULL, project_id)` (L1201) | `R14`: Query active `Team` + `TeamMember` (L1203–1214)
- `R15`: `if getattr(task, "team_id", None)?` (L1218) | `R16`: Query active `Team` by `task.team_id` (L1219–1228)
- `R17`: `not is_lead_of_assigned_team and not is_lead_of_task_team and not TeamMember?` (L1232–1236) | `R18`: Query active `Team` by `project_id` (L1237–1246)
- `R19`: Any team-lead check True? (L1248) | `R20`: `is_authorized = True` (L1249)
- `R22`: `not is_authorized?` (L1251) | `R22a`: `raise 403 Forbidden` (L1252)
- `R23`: `task.status != TaskStatus.IN_REVIEW?` (L1258) | `R23a`: `raise 400 Not IN_REVIEW` (L1259)
- `R24`: `payload.decision == ReviewDecision.APPROVE?` (L1267)
- **Approve Branch:** `R25` (`task.milestone_id?` L1273), `R26` (`milestone_tasks and all DONE?` L1275), `R27` (`milestone?` L1277), `R27a` (set `COMPLETED` L1278–1280), `R28` (`milestone?` L1283), `R28a` (read `milestone.status` L1284), `R30` (`assigned_emp and account_id?` L1286), `R31` (`try create_notification` L1287–1295), `R31e` (`except: pass` L1296–1297), `R32` (`write_audit_log` & `message` L1299–1310)
- **Reject Branch:** `R33` (`not feedback or len < 10?` L1313), `R33a` (`raise 422` L1314), `R34` (`task.milestone_id?` L1323), `R35` (`milestone?` L1325), `R36` (`milestone.status == COMPLETED?` L1326), `R36a` (revert to `PENDING` L1327–1328), `R36b` (read `milestone.status` L1329), `R37` (`assigned_emp and account_id?` L1331), `R38` (`try create_notification` L1332–1340), `R38e` (`except: pass` L1341–1342), `R39` (`write_audit_log` & `message` L1344–1359)
- **Exit:** `R40` (`db.commit(); db.refresh(task); return TaskReviewResponse` L1361–1374), `R_EXIT` (Exit)

#### Control-Flow Graph

```mermaid
flowchart TD
    R1{"R1: task is None? (L1147)"} -->|True| R2["R2: raise 404 (L1148)"] --> R_EXIT(["R_EXIT: Exit"])
    R1 -->|False| R3{"R3: ADMIN or SYSADMIN? (L1174)"}
    R3 -->|True| R4["R4: is_authorized = True (L1175)"] --> R9{"R9: not auth and TL/EMP? (L1187)"}
    R3 -->|False| R5{"R5: PM in roles? (L1176)"}
    R5 -->|False| R9
    R5 -->|True| R6{"R6: pm and project.pm_id == pm_id? (L1179)"}
    R6 -->|True| R7["R7: is_authorized = True (L1180)"] --> R9
    R6 -->|False| R8{"R8: not TL/EMP? (L1181)"}
    R8 -->|True| R8a["R8a: raise 403 PM scope (L1182)"] --> R_EXIT
    R8 -->|False| R9

    R9 -->|False| R22{"R22: not is_authorized? (L1251)"}
    R9 -->|True| R10{"R10: not emp? (L1189)"}
    R10 -->|True| R10a["R10a: raise 403 no emp (L1190)"] --> R_EXIT
    R10 -->|False| R11{"R11: task.assigned_to? (L1197)"}
    R11 -->|False| R15{"R15: task.team_id? (L1218)"}
    R11 -->|True| R12{"R12: task.team_id not None? (L1200)"}
    R12 -->|True| R13["R13: scope team_id (L1199)"] --> R14["R14: query assigned team (L1203)"]
    R12 -->|False| R13b["R13b: scope proj or None (L1201)"] --> R14
    R14 --> R15
    R15 -->|True| R16["R16: query task_team (L1219)"] --> R17{"R17: project fallback needed? (L1232)"}
    R15 -->|False| R17
    R17 -->|True| R18["R18: query project team (L1237)"] --> R19{"R19: any lead check True? (L1248)"}
    R17 -->|False| R19
    R19 -->|True| R20["R20: is_authorized = True (L1249)"] --> R22
    R19 -->|False| R22

    R22 -->|True| R22a["R22a: raise 403 unauth (L1252)"] --> R_EXIT
    R22 -->|False| R23{"R23: status != IN_REVIEW? (L1258)"}
    R23 -->|True| R23a["R23a: raise 400 (L1259)"] --> R_EXIT
    R23 -->|False| R24{"R24: decision == APPROVE? (L1267)"}

    R24 -->|True| R25{"R25: milestone_id? (L1273)"}
    R25 -->|False| R30{"R30: assigned_emp.account_id? (L1286)"}
    R25 -->|True| R26{"R26: all milestone DONE? (L1275)"}
    R26 -->|True| R27{"R27: milestone found? (L1277)"}
    R27 -->|True| R27a["R27a: milestone COMPLETED (L1278)"] --> R30
    R27 -->|False| R30
    R26 -->|False| R28{"R28: milestone found? (L1283)"}
    R28 -->|True| R28a["R28a: read milestone status (L1284)"] --> R30
    R28 -->|False| R30
    R30 -->|False| R32["R32: audit APPROVE (L1299)"] --> R40["R40: commit & return (L1361)"]
    R30 -->|True| R31{"R31: try notify APPROVE (L1287)"}
    R31 -->|Success| R32
    R31 -->|Exception| R31e["R31e: pass (L1297)"] --> R32

    R24 -->|False| R33{"R33: feedback < 10 chars? (L1313)"}
    R33 -->|True| R33a["R33a: raise 422 (L1314)"] --> R_EXIT
    R33 -->|False| R34{"R34: milestone_id? (L1323)"}
    R34 -->|False| R37{"R37: assigned_emp.account_id? (L1331)"}
    R34 -->|True| R35{"R35: milestone found? (L1325)"}
    R35 -->|False| R37
    R35 -->|True| R36{"R36: milestone COMPLETED? (L1326)"}
    R36 -->|True| R36a["R36a: revert to PENDING (L1327)"] --> R36b["R36b: read status (L1329)"]
    R36 -->|False| R36b
    R36b --> R37
    R37 -->|False| R39["R39: audit REJECT (L1344)"] --> R40
    R37 -->|True| R38{"R38: try notify REJECT (L1332)"}
    R38 -->|Success| R39
    R38 -->|Exception| R38e["R38e: pass (L1342)"] --> R39
    R40 --> R_EXIT
```

#### Cyclomatic Complexity
- Nodes $N = 51$, Edges $E = 77$, Decision points $D = 27$ (`R1, R3, R5, R6, R8, R9, R10, R11, R12, R15, R17, R19, R22, R23, R24, R25, R26, R27, R28, R30, R31, R33, R34, R35, R36, R37, R38`)
- $V(G) = E - N + 2 = 77 - 51 + 2 = 28$
- $V(G) = D + 1 = 27 + 1 = 28$

#### Independent Basis Paths ($P1..P28$) & Test Mapping

| Path | Key Branch / Edge Variation | Expected Outcome | Test Mapping / Status |
| :--- | :--- | :--- | :--- |
| **P1** | `R1 → R2 → R_EXIT` (missing task) | Raises 404 | `test_whitebox_paths.py::test_review_task_not_found_404` |
| **P2** | `R3(T) → R26(T) → R27(T) → R27a → R31(ok)` (Admin/SysAdmin approves sole milestone task) | Returns `DONE`, milestone `completed` | `test_whitebox_paths.py::test_review_task_admin_and_sysadmin_approve` |
| **P3** | `R5(T) → R6(T) → R7 → R26(T) → R27a → R31(ok)` (Assigned PM approves milestone task) | Returns `DONE`, milestone `completed` | `test_whitebox_paths.py::test_review_task_wb_def_01_unlinked_and_other_pm_denied_assigned_pm_allowed` |
| **P4** | `R5(T) → R6(F) → R8(T) → R8a → R_EXIT` (Unlinked or unassigned PM denied) | Raises 403 | `test_whitebox_paths.py::test_review_task_wb_def_01_unlinked_and_other_pm_denied_assigned_pm_allowed` |
| **P5** | `R5(T) → R6(F) → R8(F) → ... → R25(F) → R30(F)` (Elevated PM+TL fallback, no milestone/assignee) | Falls through cleanly | *Defensive dual-grant branch (`WB-DEF-01`/`03` combined)* |
| **P6** | `R3(F) → R5(F) → R9(F) → R22(T) → R22a → R_EXIT` (Non-team role e.g. `HR`/expired/revoked grant) | Raises 403 | `test_whitebox_paths.py::test_review_task_wb_def_03_elevated_grant_resolution` |
| **P7** | `R9(T) → R10(T) → R10a → R_EXIT` (`TEAM_LEAD`/`EMPLOYEE` lacking `Employee` row) | Raises 403 | `test_whitebox_paths.py::test_review_task_team_lead_missing_profile_and_status_guard` |
| **P8** | `R10(F) → R11(T) → R12(T) → R13 → R14 → R19(F) → R22(T) → R22a` (Disbanded/wrong-project/wrong-team lead) | Raises 403 | `test_whitebox_paths.py::test_review_task_wb_def_02_disbanded_and_cross_project_team_denied` |
| **P9** | `R11(F) → R15(T) → R16 → R19(T) → R25(F) → R30(F)` (Unassigned task, `team_id` match, no milestone) | Returns `DONE`, 0 alerts | `test_whitebox_paths.py::test_review_task_unassigned_no_milestone_and_project_fallback` |
| **P10** | `R11(T) → R12(F) → R13b → R14 → R15(F) → R19(T)` (`task.team_id` is `None` path) | Authorizes via scope | *Guarded in DB by `NOT NULL task.team_id` (`SimpleNamespace` unit path)* |
| **P11** | `R10(F) → R17(F) → R26(F) → R28(T) → R28a → R31(ok)` (TL approves incomplete milestone) | Milestone stays `pending` | `test_whitebox_paths.py::test_review_task_approve_milestone_partial_and_complete_plus_reject_revert` |
| **P12** | `R17(T) → R18 → R26(T) → R27a → R31(exc) → R31e → R32` (Project fallback approve; notify fails) | Swallows error, returns `DONE` | `test_tasks_and_departments_coverage.py::test_task_service_remaining_branches_and_fallbacks` |
| **P13** | `R23(T) → R23a → R_EXIT` (Task not in `IN_REVIEW` status) | Raises 400 | `test_whitebox_paths.py::test_review_task_team_lead_missing_profile_and_status_guard` |
| **P14** | `R24(F) → R33(T) → R33a → R_EXIT` (Reject feedback `< 10` chars via `model_construct`) | Raises 422 | `test_whitebox_paths.py::test_review_task_approve_milestone_partial_and_complete_plus_reject_revert` |
| **P15** | `R17(T) → R18 → R24(F) → R34(F) → R37(T) → R38(ok)` (Outsider project fallback reject, no milestone) | Returns `REJECTED`, notifies | `test_whitebox_paths.py::test_review_task_unassigned_no_milestone_and_project_fallback` |
| **P16** | `R24(F) → R34(T) → R35(T) → R36(T) → R36a → R38(ok)` (Reject task in `COMPLETED` milestone) | Reverts milestone to `pending` | `test_whitebox_paths.py::test_review_task_approve_milestone_partial_and_complete_plus_reject_revert` |
| **P17** | `R24(F) → R36(T) → R36a → R38(exc) → R38e` (Reject milestone task; notification raises) | Swallows error, returns `REJECTED` | `test_tasks_and_departments_coverage.py::test_task_service_remaining_branches_and_fallbacks` |
| **P18** | `R27(F) → R30` (`milestone_id` set, `milestone` deleted) | Skips milestone update | *Defensive FK guard (`task.milestone_id` FK `ON DELETE SET NULL`)* |
| **P19** | `R28(F) → R30` (Incomplete milestone, `milestone` deleted) | Skips milestone read | *Defensive FK guard (`task.milestone_id` FK `ON DELETE SET NULL`)* |
| **P20** | `R35(F) → R37` (Reject with missing milestone record) | Skips milestone revert | *Defensive FK guard (`task.milestone_id` FK `ON DELETE SET NULL`)* |
| **P21** | `R24(F) → R34(T) → R36(F) → R36b → R37(T)` (Reject task in `PENDING` milestone) | Keeps milestone `pending` | *Reachable decision branch (paired with `P16` revert check)* |
| **P22** | `R10(F) → R11(T) → R19(T) → R26(T) → R27a → R31(ok)` (TL approves completing milestone) | Milestone `completed`, notifies | `test_task_review.py::test_review_task_approve_success`; `test_tasks_service_branches.py::test_task_multipart_submission_invalid_json_and_milestone_transitions` |
| **P23** | `R3(T) → R4 → R26(T) → R27a → R31(ok)` (Elevated `ADMIN` approves milestone task) | Returns `DONE`, notifies | `test_whitebox_paths.py::test_review_task_wb_def_03_elevated_grant_resolution`; `test_task_review.py::test_review_task_admin_can_review` |
| **P24** | `R11(F) → R15(T) → R16 → R17(F) → R19(F) → R22a` (Wrong TL on unassigned task) | Raises 403 | *Covered via TL mismatch guard (`test_task_review.py::test_review_task_unrelated_team_lead_forbidden_403`)* |
| **P25** | `R12(F) → R13b → R17(T) → R18 → R19(F) → R22a` (`task.team_id=None`, outsider in no project team) | Raises 403 | *Guarded in DB by `NOT NULL task.team_id`* |
| **P26** | `R24(F) → R34(T) → R35(T) → R36(T) → R36a → R37(F)` (Reject without assignee account) | Reverts milestone, skips notify | *Defensive null-account guard (assignee account is normally linked)* |
| **P27** | `R5(T) → R6(T) → R7 → R23(T) → R23a` (Assigned PM reviews non-`IN_REVIEW` task) | Raises 400 | *Reachable status guard (`R23->R23a` exercised via `P13`; PM approve in `test_task_review.py::test_review_task_project_manager_can_review`)* |
| **P28** | `R10(F) → R17(T) → R18 → R24(F) → R37(F)` (Project fallback reject without assignee account) | Returns `REJECTED`, skips notify | *Defensive null-account guard (`P15` exercises project fallback reject with assignee)* |

---

### 5.4 Saved Command Outputs

#### Targeted White-Box Suite (`backend/tests/test_whitebox_paths.py`)
```text
$ $env:TESTING="1"; Set-Location backend; .\venv\Scripts\python.exe -m pytest -v tests/test_whitebox_paths.py
============================= test session starts =============================
platform win32 -- Python 3.14.5, pytest-9.2.0, pluggy-1.7.0 -- C:\Users\Vinti Jain\OneDrive\Documents\WorkSync\backend\venv\Scripts\python.exe
collecting ... collected 27 items
...
======================= 27 passed, 2 warnings in 9.66s ========================
```

#### Full Backend Suite (`pytest -q`)
```text
$ $env:TESTING="1"; Set-Location backend; .\venv\Scripts\python.exe -m pytest -q
777 passed, 6 warnings in 353.83s (0:05:53)
```

#### Frontend Regression Suite (`npm test`, `npm run lint`, `npm run build`)
```text
$ Set-Location frontend; npm test
ℹ tests 474
ℹ suites 101
ℹ pass 474
ℹ fail 0
ℹ cancelled 0
ℹ skipped 0
ℹ todo 0
ℹ duration_ms 2670.4448

$ npm run lint
Found 28 warnings and 0 errors.
Finished in 933ms on 189 files with 104 rules using 12 threads.

$ $env:VITE_API_BASE_URL="https://api.worksync.example.com"; npm run build
✓ 283 modules transformed.
✓ built in 2.01s
```

---

## 6. Defects and conclusions

### Defect Register (Found by Ridhang Jain)

| Defect ID | Severity | Location | Description | Resolution | Status |
| :--- | :---: | :--- | :--- | :--- | :---: |
| **WB-DEF-01** | **High** | `backend/app/features/tasks/service.py` (`TaskReviewService.review_task`) | `elif not pm: is_authorized = True` allowed any `PM` user account without a `ProjectManager` profile row to approve or reject tasks across arbitrary projects, bypassing project ownership verification. | Removed the unlinked-PM bypass (`elif not pm`) and required a matching `ProjectManager` profile (`project.pm_id == pm.pm_id`) else `403 Forbidden`. Updated `tests/test_exhaustive_100pct_coverage.py` and added regression test in `tests/test_whitebox_paths.py`. | **Fixed** |
| **WB-DEF-02** | **High** | `backend/app/features/tasks/service.py` (`TaskReviewService.review_task`) | Team Lead queries omitted `Team.status == TeamStatus.ACTIVE` and did not scope `is_lead_of_assigned_team` to `task.team_id` / `task.project_id`, allowing leads of disbanded teams or leads of an employee's other-project team to review tasks outside their team. | Enforced `Team.status == TeamStatus.ACTIVE` across all three team-lead authorization queries and added `scope_filter` restricting `is_lead_of_assigned_team` to `task.team_id` (or `project_id` / department team `project_id IS NULL`). | **Fixed** |
| **WB-DEF-03** | **Medium** | `backend/app/features/tasks/service.py` (`TaskReviewService.review_task`) | Service authorization only inspected `current_user.user_type` and ignored active `ElevatedAccessGrant` records (`US-45`), causing temporary elevated admins/leads/PMs allowed by `tasks/router.py` to fail with `403`. | Resolved non-revoked, non-expired `ElevatedAccessGrant` roles into `effective_roles` prior to role checks, with regression coverage verifying active, expired, and revoked grants. | **Fixed** |
| **WB-DEF-04** | **Medium** | `backend/app/core/files.py` (`save_file`, lines 150–160) | On Windows hosts with Microsoft Excel installed, `mimetypes.guess_type("report.csv")` resolves `.csv` from the Windows Registry to `application/vnd.ms-excel`, failing `test_core_files.py::test_save_file_validation_metadata_and_streaming` (`assert 'csv' in content_type`). | Added explicit canonical MIME resolution for `.csv` (`"text/csv; charset=utf-8"`) and `.pdf` (`"application/pdf"`) before falling back to `mimetypes.guess_type`. Restored `test_core_files.py` to green on Windows. | **Fixed** |
| **WB-DEF-05** | **High** | `backend/app/features/tasks/router.py` (L275, L505, L609) & `backend/app/features/tasks/service.py` (L881) | `GET /api/v1/tasks/{id}`, `GET /api/v1/tasks/{id}/submissions`, and `GET /api/v1/projects/{project_id}/tasks` used `Depends(get_current_user)` without `require_role(roles.INTERNAL)`, and `TaskSubmissionService.get_task_submissions` lacked a `UserType.CLIENT` block, exposing internal task/submission details to external `CLIENT` accounts. | Enforced `Depends(require_role(roles.INTERNAL))` on all three endpoints and added an explicit `403 Forbidden` check for `UserType.CLIENT` in `TaskSubmissionService.get_task_submissions`. | **Fixed** |
| **WB-DEF-06** | **Medium** | `backend/app/features/tasks/service.py` (`TaskService._notify_team_lead`, `TaskSubmissionService._notify_team_lead`) | `TASK_RESUBMITTED` and `TASK_SUBMITTED` notifications set `link` to backend API endpoints (`/api/v1/tasks/{id}` and `/api/v1/tasks/{id}/submissions`) instead of the frontend route `/team-lead/tasks?tab=review`, breaking UI navigation from notification items (`US-19`). | Updated both notification links to `"/team-lead/tasks?tab=review"` with regression assertions in `tests/test_whitebox_paths.py`. | **Fixed** |
| **WB-DEF-07** | **Low** | `backend/app/features/leave/review_service.py` (L52, L102, L249) | `LeaveReviewService` permitted `HR` and `ADMIN` (`list_pending_requests`, `_load_and_authorize`, `approve` TL notifications) but omitted `SYSTEM_ADMIN`, conflicting with `ALLOWED_REVIEWER_ROLES` in `backend/app/features/leave/review_router.py`. | Added `UserType.SYSTEM_ADMIN.value` to all three reviewer role checks in `LeaveReviewService` with parity tests covering list, approve (including TL notification), and reject. | **Fixed** |

### Conclusions

White-box CFG testing highlighted a sharp structural contrast across the three target functions: `_record_failed_attempt` ($V(G)=4$) and `LeaveService.validate_leave_application` ($V(G)=10$) remain cleanly testable, whereas `TaskReviewService.review_task` exhibits high cyclomatic complexity ($V(G)=28$), which obscured subtle authorization bypasses (`WB-DEF-01`–`03`). Refactoring `review_task` into smaller single-purpose authorization, milestone-transition, and notification helpers would lower its complexity and prevent future regression gaps. With all 7 defects resolved and 27 new basis-path and regression tests added, the full suite now passes at **777/777 backend tests** and **474/474 frontend tests**.
