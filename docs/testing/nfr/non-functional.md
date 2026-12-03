# Non-Functional Testing Report — WorkSphere

**Date:** 2026-12-02  
**Requirements Baseline:** [`docs/requirements/FR_NFR.md`](../../requirements/FR_NFR.md) version 2.0 (`46` NFR IDs) + `2` supplemental checks cited in [`docs/requirements/UserStories.md`](../../requirements/UserStories.md)

---

## 1. Objective

Evaluate and harden WorkSphere's non-functional qualities—performance under multi-user load, authentication and RBAC security, audit immutability, multi-browser and mobile compatibility, Lighthouse accessibility/performance, and backup/availability reliability—against every NFR in `docs/requirements/FR_NFR.md` (version 2.0) with reproducible empirical outputs.

---

## 2. Scope

* **Included:**
  * All `46` NFR identifiers in [`docs/requirements/FR_NFR.md`](../../requirements/FR_NFR.md) version 2.0 (`NFR-HR01..03`, `NFR-P01..03`, `NFR-U01..05`, `NFR-S01..04`, `NFR-AU01..04`, `NFR-BR01..02`, `NFR-A01`, `NFR-SC01..03`, `NFR-DI01..04`, `NFR-R01..04`, `NFR-ITS-01..06`, `NFR-S-CL01..02`, `NFR-P-CL01..02`, `NFR-U-CL01`, `NFR-AU-CL01`, `NFR-A-CL01`) plus `2` supplemental checks (`US-27` internal note masking, and frontend/backend supply-chain hygiene).
  * A burst stress ramp (`50`–`500` simultaneous connections) beyond normal load, reported as an observation (`NFR-DEF-04`), not against a requirement.
  * Shared-token Locust load runs (`10`, `25`, and `50` virtual users for `2m` each on local Uvicorn + a light `10`-user `/health` round on live Render).
  * Live HTTP security verification (`TESTING=0`), `283`-file static SAST scan, `npm audit`, and inventory of existing automated security suites.
  * Cross-browser compatibility + mobile viewport testing (`Chrome`, `Microsoft Edge`, `Mozilla Firefox`, and `375x812` mobile) across `/login` → `/dashboard` → `/tasks`.
  * Chrome DevTools Lighthouse audits on `/login`, `/dashboard` (Employee Dashboard), and `/executive/console` (Executive Console).
  * Backup compression/restore drill (`nfr_backup_drill.py`), `10,000`-account scalability benchmark, and availability probes.
* **Excluded / Out of Scope:**
  * External email/SMS fallback channel delivery (`NFR-R04`), which is formally deferred to v2.0 in favor of persistent in-app notifications.
  * Authenticated login/load generation against the live Render deployment (`https://worksphere-api-ku9x.onrender.com`), because production seed passwords are intentionally private per [`docs/reference/deployment.md`](../../reference/deployment.md); live load testing was safely scoped to `GET /health` via `LOCUST_MODE=live_public`.
  * Timed 3-participant external human usability sessions (a ready-to-fill 3-person template is included in Section 5.5 without fabricated ratings).

---

## 3. Tools and Environment

| Component | Tool & Version | Target / Configuration |
| :--- | :--- | :--- |
| **Load Generator** | Locust `2.48.0` ([`locustfile.py`](results/locustfile.py)) | Local Uvicorn (`http://127.0.0.1:8014`, `TESTING=0`, SQLite seeded via `seed_rich_demo.py`) & Live Render (`https://worksphere-api-ku9x.onrender.com`) |
| **Concurrency / Scale Harness** | `httpx` `0.28.1` + SQLAlchemy `2.1.4` | Single-process Uvicorn (`127.0.0.1:8011`) + `10,000`-account SQLite scale benchmark |
| **Backend Automated Suite** | `pytest` `9.2.0` (`TESTING=1`) | Python `3.14.6` on Windows, FastAPI `0.143.0`, in-memory SQLite |
| **Frontend Suite & Build** | `node --test` (Node.js) + `oxlint` + Vite `8.3.4` | Code-split production bundle served at `http://localhost:5173` via `vite preview` |
| **Browser Automation** | Playwright (Python) | Google Chrome desktop, Microsoft Edge desktop, Mozilla Firefox `159.0` desktop, Mobile Chromium (`375x812`, `has_touch=True`) |
| **Lighthouse Auditing** | Chrome DevTools Lighthouse `13.6.0` | Headless Chrome with CDP session preservation (`--port=9222 --disable-storage-reset`) |
| **Static Security & Supply Chain** | Custom 8-rule CWE scanner + `npm audit` | `283` files (`118` `.py`, `165` `.js`/`.jsx`) + `102` npm packages |
| **Execution Date** | `2026-12-02` | Windows host (`local`) & Render Singapore Free tier (`live`) |

---

## 4. Method

1. **1:1 NFR Extraction:** Mapped every NFR in `docs/requirements/FR_NFR.md` version 2.0 (`46` IDs) and the supplemental checks into automated pytest assertions (`backend/tests/test_nfr_compliance.py`), live HTTP probes, and UI checks.
2. **Token-Shared Locust Load Design:** Configured `locustfile.py` to log in once per test start across `6` role accounts (`employee`, `pm`, `exec`, `its`, `client`, `admin`), keeping `/api/v1/auth/login` calls well below the `20 req/min` IP sliding-window threshold in `app/features/auth/rate_limit.py`. Virtual users executed weighted API tasks matching realistic dashboard, task, triage, client portal, and audit traffic.
3. **Live Security Verification (`TESTING=0`):** Verified unauthenticated rejection (`401`), cross-role access (`403` / `200`), multi-tenant client isolation (`404`), upload extension & `5 MB` limits (`400`), `5`-failure `423` account lockout, `20/min` `429` rate limit, `ENFORCE_ADMIN_MFA=true` gate (`mfa_setup_required`), secret scanning, and live Render HTTPS + `COOKIE_SECURE=true`.
4. **Compatibility & Authenticated Lighthouse Flow:** Served the production code-split `vite preview` build against local Uvicorn (`TESTING=0`, `CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173`). Playwright exercised accessible selectors (`get_by_label("Work email")`, `get_by_role("textbox", name="Password")`) from `/login` → `/dashboard` → `/tasks` while tracking `console` errors, `pageerror`, and horizontal overflow (`scrollWidth <= clientWidth`). For authenticated dashboards, Playwright signed in via Chrome DevTools port `9222` so Lighthouse audited real rendered `/dashboard` and `/executive/console` states without bouncing to `/login`.
5. **Remediation & Re-verification:** All high/medium defects discovered during the NFR runs (`NFR-DEF-01`..`03`, `NFR-DEF-05`, `NFR-DEF-06`, `NFR-OPT-01`, `NFR-OPT-02`) were patched cleanly and verified by re-running the full backend (`727` tests), frontend (`474` tests), security, browser, and UI audits.

---

## 5. Results

### 5.1 Quantitative Summary

* **NFR Coverage (`docs/requirements/FR_NFR.md` v2.0 — `46` IDs):** **`34 PASS (73.9%)`** | **`11 PARTIAL (23.9%)`** | **`0 FAIL (0.0%)`** | **`1 DEFERRED (2.2%)`**. The partial results match the "Partly met" list in section 10.2 of FR_NFR.md, plus `NFR-P02`, `NFR-U03`, `NFR-U04`, `NFR-R01`, `NFR-R02`, `NFR-BR01`, `NFR-A01` and `NFR-A-CL01`, whose evidence is incomplete *(on the 40 IDs of FR_NFR v1, before remediation: `29 PASS / 8 PARTIAL / 2 FAIL / 1 DEFERRED`)*.
* **Supplemental checks (`2`):** **`2 PASS`** (`US-27` note masking, supply chain).
* **Burst stress observation:** single-process SQLite/Uvicorn saturates above `250` simultaneous connections (`NFR-DEF-04`); this is far above normal load (FR_NFR §0.3: `100` users, at most `20` requests per second).
* **Full Backend Suite (`pytest -q`, post-final-edit):** **`727 passed`**, `0 failed`, `0 skipped` in **`137.21 s`** (`test_nfr_compliance.py`: `7/7 passed`).
* **Frontend Verification (post-final-edit):** **`474 passed`** across `101` suites in **`789.56 ms`** (`npm test` / `node --test tests/*.test.js`), `oxlint` **`0 errors`** (`28 warnings` across `189` files), `vite build` **`598 ms`** with main JS chunk **`341.85 kB`** (`106.53 kB` gzip, down `64.1%` from `953.70 kB`), and `npm audit` **`0 vulnerabilities`**.
* **Locust Load Summary (`8,562` local authenticated requests + `43` live public requests, `0.0%` failures):**
  * `10` users (`2m` local): Median **`61 ms`**, p95 **`930 ms`**, Throughput **`9.57 RPS`**, Error rate **`0.0%`**.
  * `25` users (`2m` local): Median **`72 ms`**, p95 **`430 ms`**, Throughput **`27.88 RPS`**, Error rate **`0.0%`**.
  * `50` users (`2m` local): Median **`540 ms`**, p95 **`1,400 ms`**, Throughput **`34.36 RPS`**, Error rate **`0.0%`**.
  * `10` users (`20s` live Render `/health`): Median **`440 ms`**, p95 **`700 ms`**, Throughput **`2.27 RPS`**, Error rate **`0.0%`**.
* **Lighthouse Scores (`Performance / Accessibility / Best Practices / SEO`):**
  * Login (`/login`): **`98 / 100 / 96 / 82`**
  * Employee Dashboard (`/dashboard`): **`100 / 100 / 100 / 82`**
  * Executive Console (`/executive/console`): **`94 / 98 / 100 / 82`**

---

### 5.2 Complete `docs/requirements/FR_NFR.md` v2.0 Compliance Matrix (`46` NFRs + `2` Supplemental)

| NFR ID | Category | Requirement Summary | Verification Method | Observed Result | Verdict |
| :--- | :--- | :--- | :--- | :--- | :---: |
| **NFR-HR01** | Security | Restrict employee & leave records by role & org scope | `pytest` + live `SEC-02` | Unauthorized roles get `403`; external `CLIENT` blocked on `/employees` (`403`) | **PASS** |
| **NFR-HR02** | Auditability | Record actor & timestamp on HR & policy edits | `pytest` | Employee, org & leave policy mutations create `AuditLog` rows | **PASS** |
| **NFR-HR03** | Data Integrity | Validate HR, org & leave policy inputs pre-commit | `pytest` | Negative quotas, invalid dates & malformed org payloads rejected | **PASS** |
| **NFR-P01** | Performance | PM & management views load within `3 s` | `httpx` + Locust `10–50u` | PM Dashboard avg `940.2 ms`, p95 `1,344.1 ms`; Locust `50u` p95 `1,600 ms` | **PASS** |
| **NFR-P02** | Performance | Task status update completes within `2 s` | `httpx` `c=20` (`PUT /progress`) | Median `552.1 ms`, avg `777.8 ms` (`<=2s`); p95 rises to `2,329.9 ms` under `20` parallel SQLite writes | **PARTIAL** |
| **NFR-P03** | Performance | 95% of API requests within `1 s` under normal load (reports excluded) | Locust `10/25/50u` (local) | `25u` run at `27.88 RPS` (more than normal load's `≤20 RPS`): p95 `430 ms`, `0%` errors; `10u` p95 `930 ms`; `50u` (`34.36 RPS`) p95 `1,400 ms`. Measured on a local server, not on Render | **PASS** |
| **NFR-U01** | Usability | Consistent navigation across views & fast UI assets | `oxlint`, Vite, Chrome/Edge/FF, Lighthouse | `0` lint errors; main JS `341.85 kB`; Lighthouse Perf `94–100`, A11y `98–100` | **PASS** |
| **NFR-U02** | Usability | Clear task status, priority, deadline & action controls | `node --test`, browser screenshots | Kanban/list cards, badges, progress bars & modals verified live | **PASS** |
| **NFR-U03** | Usability | Invalid input shows a message next to the field saying how to fix it | GUI tests + black-box run | Sign-in shows an error under each empty field; a 4-character ticket subject shows a clear message; but the leave form only disables Submit for a too-short reason, with no message (GUI-O1) | **PARTIAL** |
| **NFR-U04** | Usability | Minimal navigation steps for review/approval | Code audit + click path | Queue-to-drawer/modal actions `<=3` clicks; timed 3-user session pending human run | **PARTIAL** |
| **NFR-S04** | Security | Role & org-scope isolation across TL/PM/Exec | `pytest` (`test_nfr_s03_s04`) | `SYSTEM_ADMIN` excluded from employee workload (`403`), PM/Exec scoped | **PASS** |
| **NFR-AU01** | Auditability | Task/leave decisions log actor & UTC timestamp | `pytest` (`test_task_review`, `test_leave_decisions`) | Approvals, rejections & reassignments persist actor & timestamp | **PASS** |
| **NFR-AU02** | Auditability | Chronological workflow & submission state history | `pytest` | `TaskSubmission`, `TicketActivity`, and `AuditLog` retain event sequence | **PASS** |
| **NFR-SC01** | Scalability | Support growing entities without schema redesign | `10k`-user seed + CI Postgres `17` | `10,000` accounts & `2,500` audit rows seeded in `1.55 s` (`30` tables) | **PASS** |
| **NFR-DI01** | Data Integrity | Database enforces unique email, employee code, project code and ticket number | Model / migration review | `unique=True` constraints on `user_account.email`, `employee.email`, `employee.emp_code`, `project.project_code`, `support_ticket.ticket_number` (and client / HR / PM email and codes) | **PASS** |
| **NFR-DI02** | Data Integrity | Reject invalid progress, `<5`-char blockers, bad files | `pytest` + live `SEC-04` | `100% /progress` -> `400`; `3`-char blocker -> `422`; `.exe` & `6 MB` -> `400` | **PASS** |
| **NFR-DI03** | Data Integrity | All input validated on the server before it is stored | `pytest` + live `SEC-04` | Pydantic schemas reject missing fields, bad lengths and formats (`422`); services reject bad date order, overlaps and quotas (`400`/`409`); `PUT /profile/me` ignores forged `emp_code` / `user_type` | **PASS** |
| **NFR-R01** | Reliability | A request that fails part-way leaves no partial changes | Code review (`db.commit` / `rollback`) | Each service operation commits once and rolls back on error; notification helpers only flush. But `50` of `63` `write_audit_log` calls commit on their own, so an audit row and the change it records can be saved in separate transactions | **PARTIAL** |
| **NFR-R02** | Reliability | A failed scheduled job is recorded and admins are alerted | Black-box `ST-ADM-16` + workflow review | A failed scheduled backup is logged as `FAILED` and raises an admin alert; a failed overdue sweep only fails the GitHub Actions run, with no alert inside the app | **PARTIAL** |
| **NFR-R03** | Reliability | Clear explicit error messages instead of silent failure | `pytest`, JS tests, live browser | Structured `detail` errors and login/form banners displayed cleanly | **PASS** |
| **NFR-ITS-01** | Security | Restrict ticket & employee data by role | `pytest` | Employees receive `403` attempting to view other users' tickets | **PASS** |
| **NFR-ITS-02** | Security | Block IT Support from HR/Admin & escalated writes | `pytest` (`test_nfr_its_*`) | `IT_SUPPORT` gets `403` on admin APIs and read-only on escalated tickets | **PASS** |
| **NFR-ITS-03** | Performance | Support queue loads within `2 s` target | `httpx c=40` + Locust `50u` | Queue p95 `1,611 ms` (`httpx`), `1,400 ms` (`50u` Locust); metrics p95 `1,326 ms` | **PASS** |
| **NFR-ITS-04** | Reliability | Preserve ticket state across rejected updates | `pytest` | Invalid `open -> closed` returns `409` and leaves persisted state `open` | **PASS** |
| **NFR-ITS-05** | Reliability | Clear feedback when a ticket mutation fails | `pytest` | Explicit HTTP `400`/`403`/`409` JSON `detail` returned | **PASS** |
| **NFR-ITS-06** | Auditability | Audit trail for assignment, escalation & resolution | `pytest` | Every ticket mutation writes both `TicketActivity` and `AuditLog` | **PASS** |
| **NFR-S01** | Security | Salted cryptographic credential storage | `pytest` + `283`-file SAST | Bcrypt `$2b$` unique random salts per call; `0` plaintext secrets | **PASS** |
| **NFR-S02** | Security | Admin MFA / secondary verification | `pytest` + live `SEC-07` | `ENFORCE_ADMIN_MFA=true` returns `mfa_setup_required=True` & blocks `/admin/users`; dev defaults `false` | **PARTIAL** |
| **NFR-S03** | Security | Admin session ends after `15 min` without activity | `pytest` (JWT TTL) + config review | Access tokens expire after `60 min` (absolute); there is no `15 min` idle timeout. (Role-based access, which v1 also filed under this ID, is now `NFR-S04` / `FR-SA03` and passes.) | **PARTIAL** |
| **NFR-AU03** | Auditability | Tamper-evident, write-once audit storage | `pytest` route scan | Zero `POST`/`PUT`/`PATCH`/`DELETE` routes under `/api/v1/audit-logs`; no cryptographic tamper-evidence (hash chain or signatures) | **PARTIAL** |
| **NFR-AU04** | Auditability | Capture actor UUID, IP, action & UTC time on admin ops | `pytest` | IP, actor UUID, redacted old/new JSON & UTC timestamps persisted | **PASS** |
| **NFR-BR01** | Backup/Recov. | Daily automated backups (`RPO < 24 h`) | `db-backup.yml` + snapshot drill | CI daily GPG-encrypted `pg_dump`; local snapshot `7.19x` compression in `0.025 s`; Render ephemeral disk | **PARTIAL** |
| **NFR-BR02** | Backup/Recov. | Verifiable full state restore (`RTO <= 2 h`) | Timed restore drill | SHA-256 parity across `30/30` tables (`1,069/1,069` rows) restored in `0.020 s` | **PASS** |
| **NFR-A01** | Availability | `99.9%` Admin / `99.5%` Client uptime target | `25x` probes + Render + `render.yaml` | Local `25/25` (`100%`, `2.46 ms` avg); live Render `200 OK`; free tier `~1m` cold start | **PARTIAL** |
| **NFR-SC03** | Scalability | `10,000` accounts with `<=100 ms` session check | `10k` DB `TestClient` + Locust | `/auth/me` avg `45.0 ms`, p50 `38.9 ms`, p95 `67.7 ms` (`<=100 ms` PASS) at `10k` users | **PASS** |
| **NFR-DI04** | Data Integrity | Disallow hard deletion of user accounts | `pytest` route scan | Zero `DELETE /admin/users` routes; soft deactivation preserves FK integrity | **PASS** |
| **NFR-S-CL01** | Security | Strict client multi-tenant segregation | `pytest` + live `SEC-02/03` | Client 1 blocked (`404`) from Client 2 projects; `CLIENT` blocked (`403`) on `/employees` | **PASS** |
| **NFR-S-CL02** | Security | Sanitize internal comments & employee names for clients | `pytest` | Developer `full_name` stripped from client payloads & PDF bytes when hidden | **PASS** |
| **NFR-P-CL01** | Performance | Client overview & milestones load within `3 s` | `httpx c=30` + Locust `50u` | `httpx c=30` avg `632.6 ms`, p95 `936.9 ms`; Locust `50u` p95 `1,500 ms` (`0%` err) | **PASS** |
| **NFR-P-CL02** | Performance | Client PDF summary reports compile within `4 s` | `httpx c=10 n=30` | PDF generation avg `1,086.2 ms`, p95 `1,127.3 ms` (`0%` err) | **PASS** |
| **NFR-U-CL01** | Usability | Zero-training self-service Client Portal layout | `node --test`, mobile CSS, a11y | Isolated client shell, JS contract tests passing, `<=768px`/`480px` `@media` added | **PASS** |
| **NFR-AU-CL01** | Auditability | Immutable audit trail on client deliverable/export actions | `pytest` (`test_nfr_s_cl01_cl02_au_cl01`) | Fixed `NFR-DEF-03`: both `/feedback` AND PDF `/report/export` write `AuditLog` (`EXPORT`) | **PASS** |
| **NFR-A-CL01** | Availability | Client Portal `99.5%` uptime target | `25x` probe + Locust + Render | Local `25/25` (`100%`), `0%` error across `8,562` Locust reqs; Render cold start noted | **PARTIAL** |
| **NFR-SC02** | Scalability | Retain historical projects, tasks & audit logs | `10k` DB benchmark (`2,500` audits) | Filtered `AuditLog` query avg `116.6 ms`, p95 `194.6 ms`; no destructive purges | **PASS** |
| **NFR-U05** | Usability | Mobile responsiveness across task, leave & notifications | CSS `@media` audit + `375x812` browser | `27/28` stylesheets have `@media`; fixed `NFR-DEF-06` -> Dashboard & Tasks `375/375 px` | **PASS** |
| **NFR-R04** | Reliability | Multi-channel notification delivery fallback | Codebase & spec review | Persistent DB notifications active; email/SMS fallback deferred to v2.0 | **DEFERRED** |
| **US-27** *(Sup.)* | Privacy | Mask internal `NOTE_ADDED` IT notes from reporters | `pytest` | Reporter gets `note=None` while IT Support views full troubleshooting note | **PASS** |
| **Supply Chain** *(Sup.)* | AppSec / CVE | Zero vulnerable dependencies & secret patterns | `npm audit` + `283`-file SAST | Fixed `NFR-OPT-01`: `0` npm vulnerabilities (`0` critical/high/med/low); `0` SAST findings | **PASS** |

---

### 5.3 Load Testing Results (`locustfile.py`)

`locustfile.py` logs in `6` seeded role accounts once at `@events.test_start` so virtual users share Bearer tokens without hitting the `20 req/min` `/auth/login` rate limit.

#### Table 5.3.1 — Locust Aggregated Results Per Round

| Round & Target | Duration | Virtual Users | Requests | Failures | Error Rate | Median (ms) | Average (ms) | p95 (ms) | Max (ms) | Throughput (RPS) | Saved Output |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| **Local Round 1** (`http://127.0.0.1:8014`) | `2m` | `10` | `1,131` | `0` | `0.0%` | `61` | `249.3` | `930` | `7,397.5` | **`9.57`** | [`locust_local_10u_stats.csv`](results/locust_local_10u_stats.csv) |
| **Local Round 2** (`http://127.0.0.1:8014`) | `2m` | `25` | `3,324` | `0` | `0.0%` | `72` | `130.8` | `430` | `1,268.1` | **`27.88`** | [`locust_local_25u_stats.csv`](results/locust_local_25u_stats.csv) |
| **Local Round 3** (`http://127.0.0.1:8014`) | `2m` | `50` | `4,107` | `0` | `0.0%` | `540` | `640.1` | `1,400` | `2,554.0` | **`34.36`** | [`locust_local_50u_stats.csv`](results/locust_local_50u_stats.csv) |
| **Live Round** (`worksphere-api-ku9x.onrender.com`, public `/health`) | `20s` | `10` | `43` | `0` | `0.0%` | `440` | `458.9` | `700` | `736.7` | **`2.27`** | [`locust_live_10u_stats.csv`](results/locust_live_10u_stats.csv) |

#### Table 5.3.2 — Local 50-User (`2m`) Per-Endpoint Breakdown

| Method & Endpoint | Requests | Failures | Median (ms) | Average (ms) | p95 (ms) | Max (ms) | RPS |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `GET /health` | `326` | `0` | `190` | `265.8` | `650` | `1,494.0` | `2.73` |
| `GET /api/v1/auth/me` | `685` | `0` | `460` | `570.8` | `1,300` | `1,978.4` | `5.73` |
| `GET /api/v1/tasks/my-tasks` | `816` | `0` | `570` | `659.7` | `1,400` | `2,263.4` | `6.83` |
| `GET /api/v1/projects/{id}/dashboard` | `491` | `0` | `690` | `797.7` | `1,600` | `2,042.4` | `4.11` |
| `GET /api/v1/executive/dashboard` | `339` | `0` | `620` | `722.9` | `1,500` | `2,110.6` | `2.84` |
| `GET /api/v1/support/tickets` | `493` | `0` | `580` | `667.9` | `1,400` | `2,554.0` | `4.12` |
| `GET /api/v1/support/tickets/queue/metrics` | `491` | `0` | `600` | `677.3` | `1,400` | `2,107.5` | `4.11` |
| `GET /api/v1/client/projects` | `312` | `0` | `550` | `680.9` | `1,500` | `2,332.1` | `2.61` |
| `GET /api/v1/audit-logs` | `154` | `0` | `590` | `662.9` | `1,300` | `1,897.8` | `1.29` |
| **Aggregated** | **`4,107`** | **`0`** | **`540`** | **`640.1`** | **`1,400`** | **`2,554.0`** | **`34.36`** |

#### Extreme Burst Saturation (`httpx` Stress Ramp vs. `127.0.0.1:8011`, Single-Worker Uvicorn + SQLite)

* `c=50`: `50/50` HTTP `200` (`0.0%` err), p50 `571.7 ms`, p95 `1,082.4 ms`, `42.92 RPS`.
* `c=100`: `100/100` HTTP `200` (`0.0%` err), p50 `1,015.4 ms`, p95 `2,232.3 ms`, `42.73 RPS`.
* `c=250`: `195/250` HTTP `200` (`22.0%` socket timeouts/errors), p50 `2,535.9 ms`, p95 `4,904.6 ms`.
* `c=500`: `0/500` HTTP `200` (`100.0%` connection refusal on single-worker Windows socket backlog) → logged as **`NFR-DEF-04`**. Normal load (`≤20 RPS`) stays well below this point.

---

### 5.4 Security Verification

#### Table 5.4.1 — Live HTTP Security Checks (`TESTING=0` Local Uvicorn + Live Render HTTPS)

Saved log: [`security_live_output.txt`](results/security_live_output.txt)

| Check ID | Security Check | Expected | Actual Observed Output | Status |
| :--- | :--- | :--- | :--- | :---: |
| **SEC-01** | API without token | HTTP `401` Unauthorized | `GET /api/v1/auth/me` -> `401`; `GET /api/v1/tasks/my-tasks` -> `401` | **PASS** |
| **SEC-02** | Role access by URL | `EMPLOYEE` -> `403`, `CLIENT` -> `403`, `SYSTEM_ADMIN /audit-logs` -> `200` | `EMP /admin/users=403`, `EMP /audit-logs=403`, `CLI /employees=403` *(fixed from initial `200`, `NFR-DEF-05`)*, `SYS /audit-logs=200` *(fixed `NFR-DEF-02`)* | **PASS** |
| **SEC-03** | Client data isolation | Client 1 blocked from Client 2 projects (`403`/`404`) | Client 1 -> Client 2 project `2` (`/milestones`=`404`, `/report/export`=`404`) | **PASS** |
| **SEC-04** | `.exe` & `6 MB` upload refused | HTTP `400` on invalid ext & oversized PDF (`>5 MB`) | `.exe` -> `400` (`File type not allowed. Allowed types: .docx, .jpeg, ...`); `6 MB` PDF -> `400` (`File size exceeds the 5MB limit. Current size: 6291465`) | **PASS** |
| **SEC-05** | Lockout after 5 wrong passwords | HTTP `423` Locked after 5 bad logins | `5` wrong attempts `[401, 401, 401, 401, 401]`, subsequent valid password -> **`423`** (`Account locked. Try again after ... UTC`) | **PASS** |
| **SEC-06** | Login rate limit (`HTTP 429`) | HTTP `429` after `20` requests/`60s` (`TESTING=0`) | Burst triggered **`HTTP 429`** once `20`-hit window filled (`tail codes=[423, 423, 423, 423, 429]`) | **PASS** |
| **SEC-07** | Admin MFA (`ENFORCE_ADMIN_MFA=true`) | `mfa_setup_required=True` + admin APIs blocked | `POST /auth/login` -> `200`, `access_token=None`, `mfa_setup_required=True`; `GET /admin/users` with `mfa_token` -> `401` | **PASS** |
| **SEC-08** | No secrets in repo | `0` hardcoded secrets / `0` tracked `.env` | SAST `0` findings across `283` files (`118` `.py`, `165` `.js`/`.jsx`); `git ls-files .env **/.env` -> `none` | **PASS** |
| **SEC-09** | HTTPS + Secure cookie policy | Live HTTPS `200` & `COOKIE_SECURE=true` | `https://worksphere-api-ku9x.onrender.com/health` -> `200` (`701.59 ms`, `{"status":"healthy","db":"ok"}`); `render.yaml` `COOKIE_SECURE="true"` | **PASS** |

#### Existing Automated Security Test Inventory (`backend/tests/` — included in `727 passed`)

* [`test_security_hardening.py`](../../../backend/tests/test_security_hardening.py) (`19` tests): lockout `423`, lockout reset, anomaly alert creation, unlock/password-reset lock clearing, elevated grant revocation audit, `ENFORCE_ADMIN_MFA` setup token, locked MFA refusal, TOTP lockout counting, refresh/enrolment lock checks, atomic failed count increment, HTTP `429` login rate limiter & sweep, production OTP hiding, Swagger Bearer auth box.
* [`test_rbac_matrix.py`](../../../backend/tests/test_rbac_matrix.py) (`10` test groups including full parameterized `9`-role endpoint matrix): invalid role guard, team lead roster/comment scope, disbanded lead lockout, sysadmin user/security permissions, self-escalation blocking, `ADMIN`-only `ADMIN` role creation check, `9`-role authorization sweep across endpoints.
* [`test_audit_mfa.py`](../../../backend/tests/test_audit_mfa.py) (`4` tests): audit filtering/search, CSV audit export & RBAC, TOTP setup/verification, MFA challenge flow.
* [`test_audit_redaction.py`](../../../backend/tests/test_audit_redaction.py): `TestAuditSecurityRedaction` covering sensitive key detection (`password`, `token`, `secret`, `mfa_secret`, etc.) and recursive log redaction.
* [`test_audit_search_actor.py`](../../../backend/tests/test_audit_search_actor.py) (`1` test): `test_audit_actor_search_and_export_action`.
* [`test_admin_system_params_elevated_access.py`](../../../backend/tests/test_admin_system_params_elevated_access.py): `TestAdminSystemParamsAndElevatedAccess` covering system parameters & timed elevated access grants.
* [`test_client_portal.py`](../../../backend/tests/test_client_portal.py) (`1` test engine), [`test_client_report_export.py`](../../../backend/tests/test_client_report_export.py) (`4` tests), [`test_workload_visibility.py`](../../../backend/tests/test_workload_visibility.py) (`3` tests): client tenant isolation (`404`), PDF worker name masking, PM/TL workload boundaries.
* [`test_nfr_compliance.py`](../../../backend/tests/test_nfr_compliance.py) (`7` test suites): bcrypt salt verification, JWT TTL/tamper `401`, enforced MFA lockout, RBAC/directory isolation fixes (`NFR-DEF-01/02/05`), IT Support masked `NOTE_ADDED` notes & escalation lockouts, Client PDF `AuditAction.EXPORT` (`NFR-DEF-03`), `>5 MB`/`.exe` uploads, zero hard-delete user/audit mutation routes.

---

### 5.5 Usability Testing (`3` Outside Participants — Pending Human Execution)

> **Honesty Note:** To report real numbers only, external human usability sessions must be performed by 3 non-team participants and are **not** fabricated below. The structured protocol below is ready to fill live.

| Participant (External) | Task 1: Find tasks due this week | Task 2: Apply for 1 day of leave | Task 3: Raise an IT support ticket | Where Stuck / Notes | Ease Score (1–5) |
| :--- | :---: | :---: | :---: | :--- | :---: |
| **Participant 1** | Time: `_ s` \| Done: `Y/N` | Time: `_ s` \| Done: `Y/N` | Time: `_ s` \| Done: `Y/N` | `[Pending external tester]` | `_ / 5` |
| **Participant 2** | Time: `_ s` \| Done: `Y/N` | Time: `_ s` \| Done: `Y/N` | Time: `_ s` \| Done: `Y/N` | `[Pending external tester]` | `_ / 5` |
| **Participant 3** | Time: `_ s` \| Done: `Y/N` | Time: `_ s` \| Done: `Y/N` | Time: `_ s` \| Done: `Y/N` | `[Pending external tester]` | `_ / 5` |

---

### 5.6 Browser & Mobile Compatibility Matrix (`Login + /dashboard -> /tasks Flow`)

| Target Environment | Login -> Dashboard (ms) | Dashboard Width (`scroll / client`) | Tasks Width (`scroll / client`) | Uncaught `pageerror` | Console Errors | Flow Verdict | Screenshot |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| **Google Chrome (`1366x768`)** | `2,173 ms` | `1366 / 1366 px` | `1366 / 1366 px` | `0` | `1` *(expected initial HTTP `401` on `/auth/refresh` before sign-in)* | **PASS (Flow)** | [`compat_chrome.png`](screenshots/compat_chrome.png) |
| **Microsoft Edge (`1366x768`)** | `1,662 ms` | `1366 / 1366 px` | `1366 / 1366 px` | `0` | `1` *(expected initial HTTP `401` on `/auth/refresh`)* | **PASS (Flow)** | [`compat_edge.png`](screenshots/compat_edge.png) |
| **Mozilla Firefox `159.0` (`1366x768`)** | `2,263 ms` | `1366 / 1366 px` | `1366 / 1366 px` | `0` | `0` | **PASS** | [`compat_firefox.png`](screenshots/compat_firefox.png) |
| **Mobile Phone Touch (`375x812`)** *(emulated Chromium)* | `1,786 ms` | `375 / 375 px` | `375 / 375 px` *(before fix: `1006 / 375 px`, `NFR-DEF-06`)* | `0` | `1` *(expected initial HTTP `401` on `/auth/refresh`)* | **PASS (0 overflow after fix)** | [`compat_phone_375x812.png`](screenshots/compat_phone_375x812.png) |

*Note: Physical phone hardware verification can optionally complement the `375x812` touch emulation check once deployed.*

---

### 5.7 Chrome DevTools Lighthouse Audits (`Lighthouse 13.6.0`)

| Audited Route (`finalDisplayedUrl`) | Performance | Accessibility | Best Practices | SEO | Top 3 Diagnostics / Issues | Evidence Screenshot |
| :--- | :---: | :---: | :---: | :---: | :--- | :--- |
| **Login Page** (`http://localhost:5173/login`) | **`98`** | **`100`** | **`96`** | **`82`** | 1. `errors-in-console` (HTTP `401` on `/auth/refresh` check when signed out)<br>2. `meta-description` missing<br>3. `robots-txt` invalid (Vite SPA fallback HTML) | [`lighthouse_login.png`](screenshots/lighthouse_login.png) |
| **Employee Dashboard** (`http://localhost:5173/dashboard`) | **`100`** | **`100`** | **`100`** | **`82`** | 1. `label-content-name-mismatch`<br>2. `meta-description` missing<br>3. `robots-txt` invalid | [`lighthouse_emp_dashboard.png`](screenshots/lighthouse_emp_dashboard.png) |
| **Executive Console** (`http://localhost:5173/executive/console`) | **`94`** | **`98`** | **`100`** | **`82`** | 1. `heading-order` non-sequential heading levels<br>2. `meta-description` missing<br>3. `robots-txt` invalid | [`lighthouse_exec_dashboard.png`](screenshots/lighthouse_exec_dashboard.png) |

---

### 5.8 Reliability & Availability Notes

* **Daily DB Backups (`RPO < 24h`):** `.github/workflows/db-backup.yml` runs scheduled `pg_dump` encrypted symmetrically with GPG (`AES256`) at `02:00 UTC` daily (7-day artifact retention). A local SQLite online snapshot + restore drill compressed `30` tables (`1,069` rows) `7.19x` in `0.025 s` and verified full `100%` SHA-256 restore parity in `0.020 s` (`NFR-BR02`).
* **`/health` Probes:** Local API `25/25` probes returned HTTP `200` (`avg = 2.46 ms`, `max = 6.94 ms`) and local `vite preview` UI returned `25/25` HTTP `200` (`avg = 3.17 ms`). Live Render `GET https://worksphere-api-ku9x.onrender.com/health` returned `200 OK` (`{"status":"healthy","db":"ok"}`) in `701.59 ms` (single probe) and `43/43` HTTP `200` (`440 ms` median, `0%` errors) under a light 10-user Locust smoke test.
* **Immutable Audit Trail:** Zero mutating HTTP routes (`POST`/`PUT`/`PATCH`/`DELETE`) exist under `/api/v1/audit-logs`, sensitive secrets/passwords are redacted before write (`test_audit_redaction.py`), and Client PDF exports now record `AuditAction.EXPORT` (`CLIENT_PROJECT_REPORT`).
* **Free-Tier Cold Start Behavior:** `render.yaml` deploys `worksphere-api` on Render's Free plan, which spins down after `15` minutes of inactivity; the first request after idle incurs a documented `~30–60 s` cold start (`docs/reference/deployment.md §8`).

### 5.9 Visual Screenshots & Artifacts

* Locust `50`-User HTML Summary: [`screenshots/locust_local_50u.png`](screenshots/locust_local_50u.png)
* Browser Compatibility: [`compat_chrome.png`](screenshots/compat_chrome.png) | [`compat_edge.png`](screenshots/compat_edge.png) | [`compat_firefox.png`](screenshots/compat_firefox.png) | [`compat_phone_375x812.png`](screenshots/compat_phone_375x812.png)
* Lighthouse Reports (`PNG` screenshots; full `.report.html` / `.report.json` and Locust `.html` reports attached to [PR #191](https://github.com/khanjanshah2006/Workflow-Management-For-MNC/pull/191)): [`lighthouse_login.png`](screenshots/lighthouse_login.png) | [`lighthouse_emp_dashboard.png`](screenshots/lighthouse_emp_dashboard.png) | [`lighthouse_exec_dashboard.png`](screenshots/lighthouse_exec_dashboard.png)

---

## 6. Defects and Conclusions

### 6.1 Defects & Findings Logged

| ID | Description | Severity | Status |
| :--- | :--- | :---: | :--- |
| **NFR-DEF-01** | **RBAC onboarding asymmetry (`employees/router.py:128` vs `admin/service.py`)** — `POST /api/v1/employees` restricted `ADMIN`/`SYSTEM_ADMIN` onboarding strictly to `SYSTEM_ADMIN`, conflicting with `ADMIN`'s role authority on `/admin/users`. **Fix:** Updated `employees/router.py` check to `roles.PLATFORM_ADMINS` while keeping `HR` rejected (`403`) and preserving `test_rbac_matrix.py`. | **High** | **Fixed** |
| **NFR-DEF-02** | **`SYSTEM_ADMIN` blocked from Audit Logs (`audit/router.py:21`)** — `admin_guard` used `require_role(["ADMIN"])`, returning `403 Forbidden` to `SYSTEM_ADMIN` (`FR-SA07` / `NFR-S03`). **Fix:** Switched `admin_guard` to `require_role(roles.PLATFORM_ADMINS)`. | **Medium** | **Fixed** |
| **NFR-DEF-03** | **Client PDF export un-audited (`client_portal/service.py`)** — `GET /api/v1/client/projects/{id}/report/export` sanitized team names cleanly but wrote zero `AuditLog` records (`NFR-AU-CL01`). **Fix:** Emitted `AuditAction.EXPORT` (`CLIENT_PROJECT_REPORT`) with client IP propagation in `router.py`. | **Medium** | **Fixed** |
| **NFR-DEF-04** | **Single-process SQLite concurrency saturation (burst stress, above normal load)** — While Locust sustained `10/25/50` concurrent users with `0.0%` errors, extreme burst traffic on single-worker SQLite/Uvicorn degraded at `c=250` (`22%` timeout) and refused `c=500` (`100%`). Production requires multi-worker Uvicorn behind Supabase PgBouncer and a shared Redis login rate-limiter store. | **Medium** | **Open** *(Architectural)* |
| **NFR-DEF-05** | **Client role could read `/api/v1/employees` (`employees/router.py:43,66`)** — Discovered during live `SEC-02`: `list_employees` & `get_employee` used `get_current_user`, letting external `CLIENT` accounts read the internal corporate employee directory (`200 OK`), violating `NFR-S-CL01`/`02`. **Fix:** Restricted both endpoints to `require_role(roles.INTERNAL)` (`CLIENT` now receives `403`). | **High** | **Fixed** |
| **NFR-DEF-06** | **Mobile `375x812` horizontal overflow on `/tasks` (`App.css:2547`, `tasks.css`)** — Discovered in compatibility testing (`scrollWidth: 1006px` on `375px` viewport): `.sidebar { position: relative; }` outside `@media (min-width: 761px)` reserved a blank `232px` left column, and `min-width: 1100px` Kanban grids expanded the container. **Fix:** Moved `.sidebar { position: relative; }` into `@media (min-width: 761px)` and stacked task columns/filter tabs at `<=640px` (`scrollWidth` verified `375/375 px`). | **Medium** | **Fixed** |
| **NFR-OPT-01** | **Frontend dependency advisories** — Baseline `npm audit` flagged `2` high advisories (`react-router`, `react-router-dom`). **Fix:** Patched via `npm audit fix`; `npm audit` now reports `0` vulnerabilities. | **Medium** | **Fixed** |
| **NFR-OPT-02** | **Monolithic Vite main chunk (`953.70 kB`) & `6` missing CSS `@media` files** — Added route-level `React.lazy()` + `<Suspense fallback={<PageLoading />}>` in `App.jsx` (reducing `index-*.js` to **`341.85 kB`**, `-64.1%`) and responsive `@media` breakpoints across `clientPortal.css`, `AccountSecurityPage.css`, `skills.css`, `teamLead.css`, and `Toast.css` (`27/28` stylesheets covered). | **Low** | **Fixed** |

### 6.2 Key Lessons Learned

* Running live HTTP tests (`TESTING=0`) and real mobile Playwright viewports (`375x812`) uncovered critical defects that in-memory unit tests missed—specifically `NFR-DEF-05` (`CLIENT` accessing `/api/v1/employees` with `200 OK`) and `NFR-DEF-06` (`App.css` CSS cascade override causing `1006px` mobile overflow).
* Sharing pre-authenticated Bearer tokens at Locust `@events.test_start` enabled sustained multi-role load benchmarks (`8,562` requests, `0%` errors) without tripping the `20 req/min` login throttle, while route-level `React.lazy()` splitting delivered Lighthouse scores of `94–100` Performance and `98–100` Accessibility across `/login` and authenticated dashboards.
