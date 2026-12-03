# Live Security & Functional Audit Report — `https://worksphere-mnc.vercel.app`

**Date:** 2026-12-03  
**Target Tested:** `https://worksphere-mnc.vercel.app` (proxied to `https://worksphere-api-ku9x.onrender.com`)  
**Fix Branch:** `fix/live-security-and-rbac-audit` (branched off `origin/develop` at `937525a`)

---

## 1. Objective

Audit the deployed WorkSphere application (`https://worksphere-mnc.vercel.app`) across all provided user roles (`PM`, `TEAM_LEAD`, `EMPLOYEE`, `CLIENT`) for functional defects, broken access control, and missing security hardening, document exact root causes, and ship verified fixes with regression tests.

---

## 2. Live Credentials Tested

| Account | Role | Live Login (`worksphere-mnc.vercel.app`) |
| :--- | :--- | :---: |
| `pmarjun@worksphere.ac.in` | `PM` | **200 OK** |
| `tlneha@worksphere.ac.in` | `TEAM_LEAD` | **200 OK** |
| `meera.nair@worksphere.ac.in` | `EMPLOYEE` | **200 OK** |
| `clientrakesh@worksphere.ac.in` | `CLIENT` | **200 OK** |
| `emprohan@`, `empsneha@`, `itkaran@`, `execrahul@worksphere.ac.in` | `EMPLOYEE` / `IT_SUPPORT` / `MNC_EXECUTIVE` | **401 Invalid email or password** |

---

## 3. Issues Identified on Live & Root Causes

| ID | Severity | Observed on Live (`worksphere-mnc.vercel.app`) | Root Cause in Codebase | Status |
| :--- | :---: | :--- | :--- | :---: |
| **VULN-01** | **Critical** | `clientrakesh@worksphere.ac.in` (`CLIENT`, assigned only to project `2`) got `200 OK` on `/api/v1/projects`, `/api/v1/projects/1`, and `/api/v1/projects/1/tasks`, exposing all internal projects and task assignments (`FR-CL08` / `NFR-S-CL01`). | `projects/router.py` (`list_projects`, `get_project`) and `tasks/router.py` (`get_project_tasks`) used `Depends(get_current_user)` instead of `require_role(roles.INTERNAL)`. | **Fixed** |
| **VULN-02** | **High** | `CLIENT` and `EMPLOYEE` got `200 OK` on `/api/v1/employees` and `/api/v1/employees/1`, exposing internal staff emails and `account_id`s. | `employees/router.py` on deployed `main` used `get_current_user` (already restricted to `roles.INTERNAL` on `develop`). | **Fixed on `develop` + Verified** |
| **VULN-03** | **Medium** | `CLIENT` got `200 OK` on `/api/v1/departments` and `/api/v1/leave/policies`. | `departments/router.py` (`list_departments`, `get_department`) and `leave/policies_router.py` (`list_policies`) used `Depends(get_current_user)` instead of `require_role(roles.INTERNAL)`. | **Fixed** |
| **VULN-04** | **Medium** | Live API responses omitted `X-Content-Type-Options`, `X-Frame-Options`, and `Referrer-Policy` headers. | `backend/app/main.py` had no HTTP security-headers middleware. | **Fixed** |
| **BUG-01** | **High** | `meera.nair@worksphere.ac.in` (`EMPLOYEE`) got `500 Internal Server Error` on `GET /api/v1/projects`. | Deployed `main` ran `db.query(ProjectRepository.get_employee_by_id(db, 0).__class__)` -> `db.query(NoneType)` (already fixed on `develop` to `db.query(Employee)`). | **Fixed on `develop` + Verified** |
| **VULN-05** | **Medium** | `GET /docs` and `GET /openapi.json` returned `200 OK` publicly on live. | `config.py` defaulted `enable_docs` to `True` even when `ENV=production`. | **Fixed** (`False` in prod) |
| **BUG-02** | **Medium** | `GET /api/v1/teams/1/tasks` returned `[]` despite project `1` having tasks with `team_id: 1`. | `departments/service.py:get_team_tasks` was an unimplemented stub (`return []`). | **Fixed** |
| **BUG-03** | **Low** | `GET /api/v1/projects/1/deliverables` returned `405 Method Not Allowed`. | `project_deliverables_router` only registered `POST`, not `GET`. | **Fixed** |

---

## 4. Verification Summary

* **Regression Suite (`backend/tests/test_live_audit_fixes.py`):** **12 / 12 passed** (`76 / 76` across `test_live_audit_fixes.py`, `test_config.py`, `test_team_members.py`, `test_departments_crud.py`, `test_deliverables_signoff.py`).
* **Full Backend Test Suite (`TESTING=1 python3 -m pytest backend/tests/ -q`):** **767 / 767 passed** (`0` failed) in `272.96s`.
