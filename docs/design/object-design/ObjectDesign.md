# Object Design Document

**WorkSphere — Workflow Management for MNC**

**Class, object and component design for the implemented system (Sprints 1–5)**

# 1 Introduction

## 1.1 Purpose

This document describes the objects that make up WorkSphere: the classes of the backend, the entities they store, the components of the web client, their attributes, operations and relationships, and the contracts that each operation keeps. It sits between the System Design, which fixes the architecture and the database, and the source code, which implements it. A developer should be able to find in it which class owns a rule, what that class needs before it runs, and what it guarantees afterwards.

## 1.2 Scope

The document covers everything built in Sprints 1 to 5: the 14 backend feature packages, the shared `core` package, the 30 database tables and the React single-page application. It covers all 50 user stories (US-01 to US-50). Requirements that were deferred or only partly met (FR_NFR section 10) have no class of their own; where a module is affected, its notes say so.

## 1.3 Intended readers

- Developers who extend or fix a module and need its classes, operations and rules.
- Testers who derive white-box and black-box cases from the contracts in section 3.
- Reviewers who check that every use case is realised by classes (section 9).

## 1.4 References

| Document | Content used here |
|---|---|
| Functional and Non-Functional Requirements v2.0 | Requirement ids (FR, NFR, DR) quoted in every module. |
| User Stories v2.0 | Story ids US-01 to US-50 and their acceptance criteria. |
| Use Cases v1.0 | UC-01 to UC-16, used for the collaboration scenarios and the traceability in section 9. |
| System Design (Sprints 1–5) | Architecture, layers, security pipeline, 30-table schema and deployment. This document refines it to class level. |
| Source code | `backend/app/features/*`, `backend/app/core`, `backend/app/models`, `frontend/src`. Signatures and routes in this document were read from the code. |

## 1.5 Definitions

| Term | Meaning |
|---|---|
| Entity | A class mapped to a database table (SQLAlchemy model in `app/models`). |
| Service | A class or module of functions that holds business rules, checks scope, audits, notifies and owns the transaction. |
| Repository | A class or module of functions that holds database queries only. |
| Router | A FastAPI `APIRouter` that parses the request, injects the dependencies and calls one service operation. Routers are listed as endpoint tables, not drawn. |
| Schema | A Pydantic class that validates a request or shapes a response (a data transfer object). |
| Module (stereotype) | A Python file of functions with no class. It is drawn as a class box with the stereotype «module» so that its operations can be shown. |
| Domain error | An exception class named after a rule that was broken, for example `InvalidProjectStatusTransitionError`. |
| Scope | The part of the data a role may touch: own records, led teams, managed projects, own client account, or everything (FR_NFR section 0.3). |

## 1.6 Notation

Class diagrams use UML. A box has three parts: stereotype and name, attributes, operations. The colour shows the kind of class. In operation signatures, the database Session (`db`), the signed-in user (`current_user`) and the client IP (`ip_address`) are left out when they are passed the same way to every operation, to keep the boxes readable.

![diagram-01](object-design-images/diagram-01.png)

| Colour | Stereotype | Meaning |
|---|---|---|
| Blue | «entity» | Database-mapped class |
| Green | «service» | Business rules and transaction control |
| Yellow | «repository» | Queries |
| Grey | «module», «config», «constants» | Function modules and configuration |
| Lilac / beige | «router», «schema» | HTTP adapter and data transfer objects |
| Orange / red | «exception», «enum» | Error classes and value sets |
| Teal | «component» | React component or provider |

# 2 Object design overview

## 2.1 Layered object model

Every backend feature follows the same four-layer object model. A request travels **Router, Service, Repository, Model**; a layer never skips the layer below it. Shared code sits in `core`, which any layer may use but which uses none of the features.

![diagram-02](object-design-images/diagram-02.png)

*Figure 1: Layers of a backend feature and the direction of calls.*

- A **router** never touches the ORM. It binds a schema, resolves the dependencies and calls one service operation.
- A **service** applies the rules, checks scope, writes the audit entry, creates notifications and commits once. A failure raises an exception and nothing is saved.
- A **repository** only reads and writes rows. It contains no rule that depends on who the user is.
- An **entity** carries columns, constraints and relationships. Rules that the database can enforce (unique keys, `CHECK` constraints, foreign keys) are placed there as well, so they hold even if a service is bypassed.

## 2.2 Object design trade-offs

| Decision | Chosen | Alternative | Reason and cost |
|---|---|---|---|
| Deployment shape | One modular monolith, one package per feature | Separate services | A single transaction can cover a task change, its audit row and its notifications (NFR-R01). Cost: some packages call each other, for example leave reallocation uses task rules. |
| Leave balance | Derived: quota minus APPROVED days | A stored counter on the employee | No counter can drift from the requests. Cost: one aggregate query per read. |
| File storage | `StoredFile` rows (bytea) in PostgreSQL | Disk or object storage | Files survive container restarts and move with database backups. Cost: larger database; the 5 MB limit keeps it bounded. |
| Deleting data | Status flags and `is_deleted` (INACTIVE, CANCELLED, DISBANDED) | Hard delete | History, audit trail and KPI reports stay intact (NFR-DI04, NFR-SC02). Cost: queries must filter on status. |
| Service style | Stateless classes and functions that receive the Session | Instances with injected collaborators | Simple to test with a throw-away database. Cost: no polymorphism between services. |
| Error reporting | Domain errors translated by the router (projects, employees, departments, admin, tasks); `HTTPException` raised directly in leave, support and the newer task services | One style everywhere | The older packages grew domain errors first; the newer ones raise HTTP errors where they are detected. Both give the same HTTP result. Cost: two styles to learn. |
| Audit writing | Same transaction, best effort: a failing audit write is logged and does not abort the action | Abort the action if the audit write fails | Users keep working if the audit table has a problem. Cost: a failed audit write can leave one action without a row; the failure is logged. |
| Notifications | In-app rows, fetched by the client | Push or email | No extra infrastructure; the notification commits with the change. Cost: the client polls; email is deferred (FR-E14). |
| Rate limiting | In-memory sliding window | Shared store such as Redis | No extra service for a single API instance. Cost: counters are per process. |
| Scheduled work | GitHub Actions calls token-protected endpoints | A scheduler inside the container | Works on a free stateless host. Cost: depends on an external trigger. |

## 2.3 Design patterns used

| Pattern | Where | Purpose |
|---|---|---|
| Layered architecture | Every feature package | Keeps HTTP, rules and data access apart. |
| Repository | `*Repository` classes and modules | Hides SQLAlchemy queries behind named operations. |
| Service layer | `*Service` classes | One place for business rules and transaction control. |
| Data transfer object | Pydantic schemas in `schemas.py` | Validates input and shapes output; entities are never returned directly. |
| Dependency injection | `Depends(get_db)`, `Depends(get_current_user)`, `Depends(require_role(...))` | The Session and the caller are supplied per request. |
| Guard pipeline (chain of responsibility) | Rate limit, JWT check, role check, scope check, service validation, audit | Each stage can stop the request with its own HTTP code (section 8). |
| Table-driven state machine | `PROJECT_STATUS_TRANSITIONS`; status rules of tasks, tickets, leave, deliverables | Illegal moves are rejected in one place (section 5). |
| Strategy | `reports` builders chosen by `ReportFormat` | A new report format needs a new builder, not a new service. |
| Factory method | `Settings.from_env`, token creation in `security` | Builds configured objects in one place. |
| Singleton (module level) | `settings`, `engine`, `SessionLocal`, `login_limiter` | One shared instance per process. |
| Facade | `NotificationService` | Callers raise an event with one call and need not know the table. |
| Unit of work | One Session per request; services commit once | A request either completes or leaves no trace (NFR-R01). |
| Soft delete | `is_deleted` on milestones; INACTIVE and CANCELLED statuses | Keeps history for audit and reports. |
| Observer | Frontend `subscribeSession` and `useSession` | The interface re-renders when the user signs in or out. |
| Interceptor | Frontend `apiClient.request` | Adds the token and refreshes it after a 401. |

## 2.4 Package decomposition

The backend is a vertical-slice monolith under `backend/app`: `core` (shared), `db` (engine and session), `models` (entities) and `features/*` (one package per business area).

| Package | API prefix | Main classes | Stories |
|---|---|---|---|
| `auth` | `/api/v1/auth` | AuthService, AuthRepository, SlidingWindowLimiter | US-01, US-31, US-48 |
| `admin` | `/api/v1/admin` | AdminService, AdminRepository | US-29, US-43 to US-46, US-48 to US-50 |
| `audit` | `/api/v1/audit-logs` | AuditService, AuditRepository | US-30, US-47 |
| `employees` | `/api/v1/employees` | EmployeeService, EmployeeRepository | US-04, US-35, US-39 |
| `profile` | `/api/v1/profile`, `/api/v1/skill-requests` | ProfileService, ProfileRepository | US-03, US-34 |
| `departments` | `/api/v1/departments`, `/api/v1/teams` | department service and repository modules | US-05, US-37 |
| `projects` | `/api/v1/projects` | ProjectService, ProjectRiskService, ProjectRepository | US-06 to US-08, US-23, US-36, US-38 |
| `tasks` | `/api/v1/tasks`, `/api/v1/projects/{id}/tasks` | TaskService, TaskSubmissionService, TaskProgressService, TaskReviewService, TaskCommentService, OverdueService, TaskRepository | US-09 to US-15, US-32, US-33 |
| `jobs` | `/api/v1/internal/jobs` | Job router that calls OverdueService | US-15 |
| `leave` | `/api/v1/leave` | LeaveService, LeavePolicyService, LeaveReviewService, LeaveReallocationService, LeaveRepository | US-14, US-16 to US-18, US-40 |
| `support` | `/api/v1/support` | SupportTicketService, SupportTicketRepository | US-26 to US-28 |
| `notifications` | `/api/v1/notifications` | NotificationService | US-19 |
| `client_portal` | `/api/v1/client`, `/api/v1/projects/{id}/...` | ClientPortalService, ClientPortalRepository | US-20 to US-22, US-41, US-42 |
| `executive` | `/api/v1/executive` | ExecutiveService, ExecutiveReportService, ExecutiveRepository | US-24, US-25 |

## 2.5 Rules that apply to every module

- **Transactions.** A service commits once at the end of an operation. Helpers (`write_audit_log(commit=False)`, `create_notification`, `save_file`) only flush, so the business change, its audit row, its notifications and its file are saved together or not at all (NFR-R01).
- **Authorisation in two steps.** The router checks the role with `require_role`. The service then checks scope (own record, led team, managed project, own client account) and answers 403, or 404 when the existence of the record must not be revealed (NFR-S04).
- **Audit.** Every create, update, delete, approval, export and sign-in writes an `AuditLog` row with user, action, entity, old and new value, IP and time (NFR-AU01). Secrets are redacted before storing.
- **Validation in three places.** Schemas check shape and length (422), services check business rules (400, 403, 404, 409), and the database enforces keys and `CHECK` constraints (NFR-DI01 to NFR-DI03).
- **Naming.** Entities are singular nouns, tables are the snake_case form, services end in `Service`, repositories in `Repository`, and domain errors in `Error`.

# 3 Backend module design

Each module below has the same parts: a **class diagram**, a **class specification**, the **endpoints** of its routers, the **operation contracts** (what must hold before and what is guaranteed after), and **design notes**. Operation contracts list the errors an operation raises; section 8 explains the HTTP codes.

| No. | Module | Use cases | Page content |
|---|---|---|---|
| 3.1 | Core and cross-cutting objects | all | Diagram, classes, endpoints, contracts, notes |
| 3.2 | Authentication | UC-01 | Diagram, classes, endpoints, contracts, notes |
| 3.3 | Administration and security operations | UC-12, UC-13 | Diagram, classes, endpoints, contracts, notes |
| 3.4 | Audit trail | UC-13 | Diagram, classes, endpoints, contracts, notes |
| 3.5 | Employees | UC-10, UC-02 | Diagram, classes, endpoints, contracts, notes |
| 3.6 | Departments and teams | UC-10, UC-04 | Diagram, classes, endpoints, contracts, notes |
| 3.7 | Profile and skills | UC-02 | Diagram, classes, endpoints, contracts, notes |
| 3.8 | Projects and milestones | UC-03, UC-07 | Diagram, classes, endpoints, contracts, notes |
| 3.9 | Tasks, review and overdue sweep | UC-04 to UC-07 | Diagram, classes, endpoints, contracts, notes |
| 3.10 | Leave management | UC-08 to UC-10 | Diagram, classes, endpoints, contracts, notes |
| 3.11 | Support tickets | UC-11 | Diagram, classes, endpoints, contracts, notes |
| 3.12 | Notifications | UC-16 | Diagram, classes, endpoints, contracts, notes |
| 3.13 | Client portal and deliverables | UC-15 | Diagram, classes, endpoints, contracts, notes |
| 3.14 | Executive reporting | UC-14 | Diagram, classes, endpoints, contracts, notes |

## 3.1 Core and cross-cutting objects

Shared infrastructure that every feature package uses: configuration, database session, token security, role and scope guards, audit writing and file storage. It holds no business rules of its own.

**Traces to:** NFR-S01, NFR-S02, NFR-S04, NFR-AU01, NFR-AU03, NFR-DI03, NFR-R01 · FR-SA03 · US-01, US-02, US-30, US-45 · UC-01, UC-12, UC-13

![diagram-03](object-design-images/diagram-03.png)

*Figure 2: Class diagram of the core and cross-cutting objects module.*

### 3.1.1 Class specification

| Class | Kind | Responsibility |
|---|---|---|
| Settings | config | Typed settings read once from environment variables (`Settings.from_env`). `validate()` stops the application in production when the JWT secret is missing, still the default or too short, or when the database URL or CORS origins are missing. |
| db.session | module | Builds the SQLAlchemy engine (connection pool with pre-ping for PostgreSQL) and `SessionLocal`. `get_db()` yields one Session per request and always closes it. |
| security | module | bcrypt hashing and verification. Creates and decodes HS256 JWTs: access token (60 min), refresh token (7 days) and the short-lived MFA-pending token. |
| deps | module | `get_current_user` validates the Bearer token and returns the active account. `get_mfa_enrollment_user` also accepts the single-purpose `mfa_setup` token used while an administrator enrols in MFA. |
| rbac | module | `require_role(roles)` builds a guard. Access is allowed when the user's role is in the list, or when the user holds an unexpired, unrevoked `ElevatedAccessGrant` for an allowed role. |
| scope | module | Resource-scope helpers: the employee behind an account, the active teams a Team Lead leads, whether a PM manages a project, which projects and PMs staff an employee, and `get_int_param` for numeric system parameters. |
| audit | module | `write_audit_log` writes one `AuditLog` row inside a savepoint. Keys such as passwords, tokens and MFA secrets are redacted before the old and new values are stored. |
| files | module | `save_file` validates an upload (size, extension, purpose) and stores it as a `StoredFile` row with a SHA-256 digest. `stream_file` returns a stored file as an HTTP response. |
| UserAccount | entity | Credentials, role (`user_type`), MFA state and lock state of every user. Person profiles (Employee, ProjectManager, HRManager, Client) point to it one-to-one. |
| ElevatedAccessGrant | entity | A temporary role for one user, with a mandatory expiry time and an optional early revocation. |
| AuditLog | entity | Write-once record of an important action: actor, action, entity name and id, redacted old and new values, IP address and time. |
| StoredFile | entity | Binary content kept in the database (`bytea`) with file name, MIME type, size and SHA-256, so uploads survive container restarts. |

### 3.1.2 Operation contracts

| Operation | Preconditions | Postconditions and errors |
|---|---|---|
| security.hash_password(plain) | `plain` is a non-empty string. | Returns a salted bcrypt hash. The plain text is never stored (NFR-S01). |
| security.create_access_token(data, expires_delta) | `data` holds `sub` (account id) and `type`. | Returns a signed HS256 JWT with an expiry. The default lifetime is `access_token_expire_minutes` (60). |
| deps.get_current_user(token, db) | A Bearer token of type `access`. | Returns the active `UserAccount`. Raises 401 "Could not validate credentials" for a bad, expired or wrong-type token or an unknown account, and 403 "Account is inactive" for a deactivated account. |
| rbac.require_role(allowed_roles) | The user is authenticated. | Returns the user when the role or an active grant matches. Otherwise raises 403 "Access forbidden: requires one of [...]" (NFR-S04). |
| scope.is_team_lead_of(db, lead_emp_id, target_emp_id) | Both ids are employee ids. | Returns true only when the target is a member of an active team that the lead leads. Services use it to limit a Team Lead to their own team. |
| audit.write_audit_log(db, action, entity_name, entity_ref_id, ...) | `action` is an `AuditAction` or its name. | Adds one `AuditLog`. With `commit=True` it commits, otherwise the caller commits. On failure it logs the error and returns false instead of raising, so an audit problem never aborts the business operation. |
| files.save_file(db, purpose, upload, uploaded_by) | `purpose` such as TASK_SUBMISSION or EXECUTIVE_REPORT. | Returns a flushed `StoredFile` with its SHA-256. Raises 400 when the extension is not allowed for that purpose or the size is above `MAX_UPLOAD_MB` (5). The caller commits. |

### 3.1.3 Design notes

- Dependency direction is one-way: feature packages use `core`; `core` only imports `models` and `db`.
- Role names in `core/roles.py` are the plain string values of `UserType`. Groups: `INTERNAL` (everyone except Client), `PLATFORM_ADMINS` (ADMIN, SYSTEM_ADMIN) and `IT_STAFF` (IT_SUPPORT, SYSTEM_ADMIN).
- Elevated grants need no scheduler: `rbac` compares `expires_at` with the current time on every request, so a grant stops working at its expiry (US-45).
- Because `write_audit_log` and `NotificationService.create_notification` only flush when asked to, the caller can commit the business change, its audit row and its notifications together (NFR-R01).

## 3.2 Authentication

Verifies credentials, issues and refreshes tokens, enforces rate limit and account lockout, and runs the TOTP multi-factor challenge for administrators.

**Traces to:** FR-E01, FR-SA08, FR-SA09 · NFR-S01, NFR-S02 · US-01, US-31, US-48 · UC-01

![diagram-04](object-design-images/diagram-04.png)

*Figure 3: Class diagram of the authentication module.*

### 3.2.1 Class specification

| Class | Kind | Responsibility |
|---|---|---|
| AuthService | service | Sign-in orchestration: lock check, password check, failed-attempt counter, MFA challenge for administrators, token issue, LOGIN audit entries and security alerts to administrators. Also MFA setup and verification, token refresh and `/me`. |
| AuthRepository | repository | Account lookups by email or id, the failed-login counter, the last-login time and the list of active platform administrators. |
| SlidingWindowLimiter | module | In-memory sliding-window counter per key. `login_rate_limit` is a FastAPI dependency of the login route: 20 attempts per 60 seconds per client IP and path. |
| UserAccount, AuditLog, Notification | entity | Shared entities. See sections 3.1 and 3.12. |

### 3.2.2 Endpoints

| Method | Path | Router function |
|---|---|---|
| POST | `/api/v1/auth/login` | `login` |
| POST | `/api/v1/auth/mfa/setup` | `setup_mfa` |
| POST | `/api/v1/auth/mfa/verify` | `verify_mfa` |
| POST | `/api/v1/auth/mfa/login` | `mfa_login` |
| GET | `/api/v1/auth/me` | `get_me` |
| GET | `/api/v1/auth/mfa/status` | `mfa_status` |
| POST | `/api/v1/auth/refresh` | `refresh_token` |
| POST | `/api/v1/auth/logout` | `logout` |

### 3.2.3 Operation contracts

| Operation | Preconditions | Postconditions and errors |
|---|---|---|
| authenticate_user(email, password, ip_address) | Email and password are supplied. | A locked account is refused with 423 before the password is checked. A wrong password adds 1 to `failed_login_count` and returns 401 "Invalid email or password"; the 5th failure within the window sets `locked_until` (15 min) and alerts administrators. An inactive account gets 403. On success the counter is reset, a LOGIN audit entry is written and tokens are returned. An administrator with MFA enabled gets `mfa_required` and a short-lived MFA token instead. |
| complete_mfa_login(mfa_token, code, ip_address) | A valid `mfa_pending` token and a 6-digit TOTP code. | Returns access and refresh tokens. An invalid token or code returns 401 and is logged as a security event. |
| setup_mfa(user) | The user is an administrator. | Generates a TOTP secret and a provisioning URI. MFA stays off until `verify_and_enable_mfa` accepts a valid code (400 otherwise). |
| refresh_access_token(refresh_token) | A refresh token of type `refresh`. | Returns a new access token. Raises 401 for an invalid or expired token and 403 for an inactive account. |
| SlidingWindowLimiter.check(key) | None. | Records the hit. Returns `None` when allowed, or the number of seconds until a slot frees. The dependency turns that into 429 with a `Retry-After` header. |

### 3.2.4 Design notes

- The refresh token travels in an HttpOnly cookie set by the router; the access token is returned in the response body.
- An expired lock is cleared on the next attempt, which starts a fresh round of five tries.
- The limiter keeps its counters in process memory. This is enough for one API instance; running several instances would need a shared store.

## 3.3 Administration and security operations

Lets platform administrators manage accounts, roles, system parameters, temporary elevated access, backups and security alerts. Every change is audited with the administrator and IP address.

**Traces to:** FR-SA01, FR-SA02, FR-SA04, FR-SA05, FR-SA08, FR-SA09, FR-SA10 · NFR-AU04, NFR-BR01, NFR-R02 · US-29, US-43 to US-46, US-48 to US-50 · UC-12, UC-13

![diagram-05](object-design-images/diagram-05.png)

*Figure 4: Class diagram of the administration and security operations module.*

### 3.3.1 Class specification

| Class | Kind | Responsibility |
|---|---|---|
| AdminService | service | Account provisioning, status and role changes, password reset, unlock, system parameters, elevated grants, backup trigger and status, and anomaly alerts. |
| AdminRepository | repository | Reads and writes `UserAccount`, `SystemParameter`, `ElevatedAccessGrant` and `SystemBackupLog`, and reads recent audit rows and locked accounts for alerting. |
| Admin domain errors | exception | Nine specific errors raised by the service and translated to HTTP responses by the router. |
| SystemParameter | entity | Key, value and value type (`string`, `integer`, `boolean`, `json`) of one system-wide setting. |
| SystemBackupLog | entity | One backup run: type (scheduled or on demand), file path and size, and status IN_PROGRESS, COMPLETED or FAILED. |
| UserAccount, ElevatedAccessGrant | entity | Shared entities. See section 3.1. |

### 3.3.2 Endpoints

| Method | Path | Router function |
|---|---|---|
| GET | `/api/v1/admin/users` | `list_users` |
| POST | `/api/v1/admin/users` | `create_user` |
| GET | `/api/v1/admin/users/{account_id}` | `get_user` |
| PATCH | `/api/v1/admin/users/{account_id}/status` | `update_user_status` |
| PATCH | `/api/v1/admin/users/{account_id}/role` | `update_user_role` |
| POST | `/api/v1/admin/users/{account_id}/reset-password` | `reset_user_password` |
| POST | `/api/v1/admin/users/{account_id}/unlock` | `unlock_user_account` |
| GET | `/api/v1/admin/system/backup-status` | `get_backup_status` |
| GET | `/api/v1/admin/system-params` | `list_system_parameters` |
| PUT | `/api/v1/admin/system-params/{key}` | `update_system_parameter` |
| POST | `/api/v1/admin/elevated-access` | `grant_elevated_access` |
| GET | `/api/v1/admin/elevated-access/active` | `list_active_elevated_grants` |
| DELETE | `/api/v1/admin/elevated-access/{grant_id}` | `revoke_elevated_grant` |
| POST | `/api/v1/admin/backup/trigger` | `trigger_backup` |
| GET | `/api/v1/admin/anomaly-alerts` | `get_anomaly_alerts` |

### 3.3.3 Operation contracts

| Operation | Preconditions | Postconditions and errors |
|---|---|---|
| create_account(payload, admin_user) | The email is not used by another account. | Creates an active account with a bcrypt-hashed password and writes an audit entry. Raises `EmailAlreadyExistsError` and saves nothing for a duplicate. |
| update_role(account_id, new_role, admin_user) | The account exists. | Changes `user_type`; the new permissions apply from the user's next request. Audit entry holds the old and new role. |
| reset_password(account_id, new_password, admin_user) | The account exists. | Stores the new hash and clears any lock. Audit entry holds the administrator and IP, never the password. |
| unlock_account(account_id, admin_user) | The account is locked. | Clears `failed_login_count` and `locked_until`, notifies the user (ACCOUNT_UNLOCKED) and audits. Raises `AccountNotLockedError` when it is not locked. |
| grant_elevated_access(payload, admin_user) | `expires_at` is in the future and a reason is given. | Creates the grant and notifies the user (ELEVATED_ACCESS_GRANTED). Raises `InvalidExpirationError` for a past expiry. |
| revoke_elevated_grant(grant_id, admin_user) | The grant exists and is still active. | Sets `revoked_at`, notifies the user (ELEVATED_ACCESS_REVOKED). Raises `GrantNotFoundError` or `GrantNotActiveError` otherwise. |
| update_system_parameter(key, payload, admin_user) | The key exists and the value fits its `value_type`. | Stores the value and `updated_by`, and audits the change. Raises `InvalidParameterValueError` for a value of the wrong type. |
| trigger_backup(actor) | The caller is a platform administrator. | Creates a `SystemBackupLog` row IN_PROGRESS, then marks it COMPLETED or FAILED. A failure is recorded and administrators are alerted. |
| get_anomaly_alerts() | None. | Derives alerts from recent failed sign-ins and locked accounts, using `FAILED_LOGIN_THRESHOLD` (5) and `FAILED_LOGIN_WINDOW_MINUTES` (15). |

### 3.3.4 Design notes

- Features read numeric parameters through `scope.get_int_param`, for example `REPEATED_REJECTION_THRESHOLD`. Session timeout, password policy and upload limit come from deployment settings, not from these parameters (FR_NFR section 10.2).
- Administrator MFA is enforced only when the deployment setting `ENFORCE_ADMIN_MFA` is true.

## 3.4 Audit trail

Read-only access to the audit trail: filtered, paginated search and streamed CSV export for administrators.

**Traces to:** FR-SA06, FR-SA07 · NFR-AU01 to NFR-AU03 · US-30, US-47 · UC-13

![diagram-06](object-design-images/diagram-06.png)

*Figure 5: Class diagram of the audit trail module.*

### 3.4.1 Class specification

| Class | Kind | Responsibility |
|---|---|---|
| AuditService | service | Returns one page of audit rows with a total, or a generator of CSV lines for the same filter. |
| AuditRepository | repository | Builds the filter query (user, action, entity, entity id, date range, IP address, free text) and streams results in chunks of 500 rows. |
| AuditLogFilter | schema | Validated query parameters. `page_size` is at most 100. |
| AuditLog | entity | The stored audit row. It is only ever inserted, by `core.audit.write_audit_log`. |

### 3.4.2 Endpoints

| Method | Path | Router function |
|---|---|---|
| GET | `/api/v1/audit-logs` | `get_audit_logs` |
| GET | `/api/v1/audit-logs/export` | `export_audit_logs` |

### 3.4.3 Operation contracts

| Operation | Preconditions | Postconditions and errors |
|---|---|---|
| get_audit_logs(filters) | The caller is a platform administrator. | Returns the matching rows, newest first, with the total count. No match returns an empty list, not an error. |
| export_audit_logs_csv(filters) | The caller is a platform administrator. | Yields the CSV header and then one line per matching row. Memory use is bounded because rows are read in chunks of 500. |

### 3.4.4 Design notes

- No class in this module can update or delete an audit row, and no route exists for it (NFR-AU03). Tamper-evidence by hashing is not built (FR_NFR section 10.2).

## 3.5 Employees

Employee onboarding, directory search, status changes and workload figures. The employee record and the user account are created and deactivated together.

**Traces to:** FR-HR01, FR-PM10, FR-E17 · NFR-DI01, NFR-DI04, NFR-HR01, NFR-HR03 · US-04, US-35, US-39 · UC-10, UC-02, UC-03

![diagram-07](object-design-images/diagram-07.png)

*Figure 6: Class diagram of the employees module.*

### 3.5.1 Class specification

| Class | Kind | Responsibility |
|---|---|---|
| EmployeeService | service | Creates an employee with a login account and a generated default password, lists and filters the directory, changes status and keeps the account in step, checks who may see a workload, and builds workload figures. |
| EmployeeRepository | repository | Queries for employees, accounts and departments, the next `EMP-xxxx` code, filtered listings and workload metrics for one or many employees. |
| Employee domain errors | exception | `EmployeeNotFoundError`, `EmployeeEmailAlreadyExistsError`, `DepartmentNotFoundError`. |
| Employee | entity | A person: code, name, email, designation, joining date, department and ACTIVE or INACTIVE status. |
| Department | entity | An organisational unit with a unique name. |
| UserAccount | entity | The login account, one-to-one with the employee. See section 3.1. |

### 3.5.2 Endpoints

| Method | Path | Router function |
|---|---|---|
| GET | `/api/v1/employees` | `list_employees` |
| GET | `/api/v1/employees/{emp_id}` | `get_employee` |
| GET | `/api/v1/employees/{id}/workload` | `get_employee_workload` |
| POST | `/api/v1/employees` | `create_employee` |
| PATCH | `/api/v1/employees/{emp_id}/status` | `update_employee_status` |

### 3.5.3 Operation contracts

| Operation | Preconditions | Postconditions and errors |
|---|---|---|
| create_employee(payload, actor_account_id) | Email is unique; the department exists. | Creates the `UserAccount` and the `Employee` with the next `EMP-xxxx` code in one transaction and audits it. Raises `EmployeeEmailAlreadyExistsError` or `DepartmentNotFoundError` and saves nothing. |
| update_employee_status(emp_id, payload, actor_account_id) | The employee exists. | Sets ACTIVE or INACTIVE and copies the state to the account's `is_active`. The record is kept, never deleted (NFR-DI04). |
| check_workload_access(target_emp_id) | The caller is signed in. | True only for the employee, HR, Admin, the employee's Team Lead, or a PM of a project the employee is staffed on (FR-E17). |
| get_employee_workload(emp_id) | `check_workload_access` allowed the caller. | Returns task counts aggregated over all projects. A PM sees totals, not other projects' details (US-39). |
| list_employees(skip, limit, search, dept_id, status) | None. | Returns one page of employees and the total count. |

### 3.5.4 Design notes

- Unique email and employee code are enforced twice: by a check in the service and by a unique index in the database (NFR-DI01).

## 3.6 Departments and teams

HR-managed departments and department teams: creating teams, naming a Team Lead, adding and removing members, and reading team rosters and team tasks.

**Traces to:** FR-HR02, FR-HR03, FR-HR04, FR-TL01, FR-TL02 · NFR-HR02, NFR-HR03 · US-05, US-37 · UC-10, UC-04

![diagram-08](object-design-images/diagram-08.png)

*Figure 7: Class diagram of the departments and teams module.*

### 3.6.1 Class specification

| Class | Kind | Responsibility |
|---|---|---|
| department service | module | Functions for department CRUD and team management. Designating a lead promotes that employee's account to TEAM_LEAD; the account is demoted again when the employee leads no active team. |
| department repository | module | Queries for departments, teams, active members and membership checks. |
| DepartmentServiceError family | exception | Nine specific errors; the router turns each into an HTTP response. |
| Department, Team, TeamMember | entity | A department owns teams; a team has one optional lead and many members (`TeamMember` is unique per team and employee). |
| Employee | entity | See section 3.5. |

### 3.6.2 Endpoints

| Method | Path | Router function |
|---|---|---|
| GET | `/api/v1/departments` | `list_departments` |
| GET | `/api/v1/departments/{dept_id}` | `get_department` |
| POST | `/api/v1/departments` | `create_department` |
| PUT | `/api/v1/departments/{dept_id}` | `update_department` |
| POST | `/api/v1/departments/{dept_id}/teams` | `create_department_team` |
| GET | `/api/v1/departments/{dept_id}/teams` | `list_department_teams` |
| GET | `/api/v1/teams/{id}/members` | `get_team_members` |
| GET | `/api/v1/teams/{id}/tasks` | `get_team_tasks` |
| PUT | `/api/v1/teams/{team_id}` | `update_team` |
| POST | `/api/v1/teams/{team_id}/members` | `add_team_members` |
| DELETE | `/api/v1/teams/{team_id}/members/{emp_id}` | `remove_team_member` |

### 3.6.3 Operation contracts

| Operation | Preconditions | Postconditions and errors |
|---|---|---|
| create_department_team(dept_id, team_in, actor) | The department exists; the lead and members are active employees; the team name is new in the department. | Creates the team and its members, promotes the lead to TEAM_LEAD, notifies the lead and members, and audits. Raises `DepartmentNotFoundError`, `EmployeeInactiveError` or `TeamNameAlreadyExistsInDepartmentError`. |
| update_team(team_id, team_in, actor) | The team exists. | Changes name, status or lead. A former lead who now leads no active team is demoted to EMPLOYEE. |
| add_team_members(team_id, members_in, actor) | Employees exist and are active. | Adds the members that are not already on the team and notifies them. |
| remove_team_member(team_id, emp_id, actor) | The employee is a member. | Removes the membership. Raises `CannotRemoveLeadError` when the employee is the team's lead: HR must name a new lead first. |
| get_team_members(team_id) / get_team_tasks(team_id) | The caller may see the team (`_assert_team_access`). | Returns the roster or the team's tasks. Raises `TeamAccessForbiddenError` otherwise. |

### 3.6.4 Design notes

- A team can also belong to a project (`Team.project_id`). Project teams are created by the Projects module; department teams by this module.

## 3.7 Profile and skills

Self-service profile for every internal user, plus the skill-change proposal workflow: an employee proposes, HR or the Team Lead decides.

**Traces to:** FR-E02, FR-E15 · NFR-DI03 · US-03, US-34 · UC-02

![diagram-09](object-design-images/diagram-09.png)

*Figure 8: Class diagram of the profile and skills module.*

### 3.7.1 Class specification

| Class | Kind | Responsibility |
|---|---|---|
| ProfileService | service | Builds the profile (with department, lead and skills), updates the permitted fields, and runs the skill proposal, queue, approval and rejection steps. |
| ProfileRepository | repository | Employee lookup by account, skills, skill requests, review queue and counts. |
| EmployeeSkill | entity | An employee's skill with proficiency and years of experience; unique per employee and skill. |
| Skill | entity | A named skill with a category; unique by name. |
| SkillChangeRequest | entity | A proposal to ADD, UPDATE or REMOVE a skill, with justification, status and reviewer remarks. |
| Employee | entity | See section 3.5. |

### 3.7.2 Endpoints

| Method | Path | Router function |
|---|---|---|
| GET | `/api/v1/profile/me` | `get_my_profile` |
| PUT | `/api/v1/profile/me` | `update_my_profile` |
| GET | `/api/v1/profile/me/skills` | `get_my_skills` |
| POST | `/api/v1/profile/me/skill-requests` | `propose_skill_change` |
| GET | `/api/v1/profile/me/skill-requests` | `list_my_skill_requests` |
| GET | `/api/v1/skill-requests` | `list_skill_requests_queue` |
| PUT | `/api/v1/skill-requests/{id}/approve` | `approve_skill_request` |
| PUT | `/api/v1/skill-requests/{id}/reject` | `reject_skill_request` |

### 3.7.3 Operation contracts

| Operation | Preconditions | Postconditions and errors |
|---|---|---|
| get_my_profile() | The caller is an internal user. | Returns the profile. When the account has no employee record, it returns the account details only (UC-02, 1a). |
| update_my_profile(payload) | Only contact fields the organisation permits. | Validates and saves them. Department and designation cannot be changed here (UC-02, 2a). |
| propose_skill_change(data) | A justification is given and no identical request is pending. | Stores a PENDING request and notifies the reviewers (SKILL_REQUEST_CREATED). |
| approve_skill_request(request_id, payload) | The reviewer is HR or the employee's Team Lead; the request is PENDING. | Applies the change to `EmployeeSkill` (creating the `Skill` when it is new), marks it APPROVED and notifies the employee (SKILL_REQUEST_DECIDED). |
| reject_skill_request(request_id, payload) | A remark is given. | Marks it REJECTED with the reason. The skill list is unchanged and the employee is notified. |

### 3.7.4 Design notes

- Review routes are open to `SKILL_REVIEWER_ROLES`; the service also checks that a Team Lead reviews only their own team's members.

## 3.8 Projects and milestones

Project lifecycle, staffing, project teams and milestones, plus the PM risk dashboard that combines overdue work, blocked work, repeated rejections and at-risk milestones.

**Traces to:** FR-PM01 to FR-PM10 · NFR-P01, NFR-DI02, NFR-S04 · US-06, US-07, US-08, US-23, US-36, US-38, US-39 · UC-03, UC-07

![diagram-10](object-design-images/diagram-10.png)

*Figure 9: Class diagram of the projects and milestones module.*

### 3.8.1 Class specification

| Class | Kind | Responsibility |
|---|---|---|
| ProjectService | service | Creates projects, changes status through a transition table, staffs employees, creates project teams and manages milestones. Checks that a PM only acts on their own projects. |
| ProjectRiskService | service | Computes status counts, overdue tasks, repeated rejections, blocked tasks, at-risk and overdue milestones, team workload and a risk level for one project. |
| ProjectRepository | repository | Queries and inserts for projects, assignments, teams, team members and milestones, and the list of eligible employees. |
| Project | entity | A project: unique code, client, PM, dates (end not before start), priority, status and the client-visibility flag. |
| ProjectAssignment | entity | Staffing of one employee on a project, with role and assigned and released dates. |
| ProjectMilestone | entity | A planned goal with target date, status `pending` or `completed`, completion time and a soft-delete flag. |
| Team, Client, ProjectManager | entity | Referenced entities. See sections 3.6 and 3.13. |

### 3.8.2 Endpoints

| Method | Path | Router function |
|---|---|---|
| POST | `/api/v1/projects` | `create_project` |
| GET | `/api/v1/projects` | `list_projects` |
| GET | `/api/v1/projects/{project_id}` | `get_project` |
| PUT | `/api/v1/projects/{id}/status` | `update_project_status` |
| POST | `/api/v1/projects/{project_id}/assign` | `assign_employee_to_project` |
| GET | `/api/v1/projects/{project_id}/assignments` | `list_project_assignments` |
| GET | `/api/v1/projects/{id}/eligible-employees` | `get_eligible_employees` |
| POST | `/api/v1/projects/{project_id}/teams` | `create_project_team` |
| GET | `/api/v1/projects/{project_id}/teams` | `list_project_teams` |
| POST | `/api/v1/projects/{project_id}/teams/{team_id}/members` | `add_team_member` |
| GET | `/api/v1/projects/{project_id}/teams/{team_id}/members` | `list_team_members` |
| POST | `/api/v1/projects/{id}/milestones` | `create_milestone` |
| GET | `/api/v1/projects/{id}/milestones` | `list_milestones` |
| PUT | `/api/v1/projects/{id}/milestones/{mid}` | `update_milestone` |
| DELETE | `/api/v1/projects/{id}/milestones/{mid}` | `delete_milestone` |
| GET | `/api/v1/projects/{project_id}/dashboard` | `get_project_dashboard` |
| GET | `/api/v1/projects/{project_id}/risks` | `get_project_risks` |
| GET | `/api/v1/projects/{project_id}/team-workload` | `get_project_team_workload` |

### 3.8.3 Operation contracts

| Operation | Preconditions | Postconditions and errors |
|---|---|---|
| create_project(payload) | Start date is not after end date; client and PM exist. | Creates the project with a unique `project_code` and status PLANNED, and audits it. Raises `InvalidDateRangeError`, `ClientNotFoundError` or `ProjectManagerNotFoundError`. |
| update_project_status(project_id, new_status) | The caller manages the project (or is an administrator). | Allowed moves: PLANNED to ACTIVE or CANCELLED; ACTIVE to ON_HOLD, COMPLETED or CANCELLED; ON_HOLD to ACTIVE or CANCELLED; COMPLETED to CANCELLED. Any other move raises `InvalidProjectStatusTransitionError`. |
| assign_employee(project_id, payload) | The employee is active and not already assigned. | Creates a `ProjectAssignment` and notifies the employee (PROJECT_ASSIGNED). Raises `EmployeeAlreadyAssignedError` otherwise. |
| add_team_member(project_id, team_id, payload) | The employee is already assigned to the project (two-stage staffing rule). | Adds the `TeamMember`. Raises `EmployeeNotAssignedToProjectError` or `TeamMemberAlreadyExistsError`. |
| create_milestone / update_milestone / delete_milestone | The caller manages the project. | Creates, changes or soft-deletes a milestone. Marking it completed records `completed_at`. |
| get_eligible_employees(project_id) | The caller manages the project. | Returns active employees with their current workload across projects (FR-PM10). |
| ProjectRiskService.get_dashboard(project_id, today) | The caller manages the project (`get_authorized_project`). | Returns counts by status, overdue tasks, tasks rejected at least `REPEATED_REJECTION_THRESHOLD` times (default 2), blocked tasks, at-risk milestones and team workload. A caller who does not manage the project is refused. |

### 3.8.4 Design notes

- Task assignees must belong to the task's team, and an optional milestone must belong to the same project (checked by the Tasks module).
- When the last task of a milestone reaches DONE, the Tasks module sets the milestone to `completed`.

## 3.9 Tasks, review and overdue sweep

The task lifecycle: creation and assignment, progress, submission with a file, review, resubmission, comments and the scheduled overdue sweep. Five service classes split the work by use case.

**Traces to:** FR-TL03 to FR-TL11, FR-E03 to FR-E10, FR-PM06, FR-PM07 · NFR-P02, NFR-U02, NFR-AU02 · US-09 to US-15, US-32, US-33 · UC-04 to UC-07

![diagram-11](object-design-images/diagram-11.png)

*Figure 10: Class diagram of the tasks, review and overdue sweep module.*

### 3.9.1 Class specification

| Class | Kind | Responsibility |
|---|---|---|
| TaskService | service | Create, assign and reassign tasks; authorisation check; read tasks; review queue; resubmission. |
| TaskSubmissionService | service | Submit a task with remarks and an optional file; list submissions; download a submitted file. |
| TaskProgressService | service | Set IN_PROGRESS or BLOCKED and the progress percentage; alert the Team Lead on BLOCKED. |
| TaskReviewService | service | Approve or reject a submitted task; recalculate the milestone; notify the employee. |
| TaskCommentService | service | Create and list the comment thread; notify the counterpart. |
| OverdueService | service | List overdue tasks within the caller's scope and run the sweep that notifies once per overdue episode. |
| TaskRepository | repository | Task, team, project and eligibility queries; submission and status writes. |
| Task | entity | The unit of work with assignee, status, progress, due date, rejection count and the overdue-notified time. |
| TaskSubmission, TaskComment | entity | Submission history (one row per submit or resubmit) and the comment thread. |
| StoredFile | entity | Holds the submitted file. See section 3.1. |

### 3.9.2 Endpoints

| Method | Path | Router function |
|---|---|---|
| POST | `/api/v1/tasks` | `create_task` |
| GET | `/api/v1/tasks/my-tasks` | `get_my_tasks` |
| GET | `/api/v1/tasks/review-queue` | `get_review_queue` |
| GET | `/api/v1/tasks/overdue` | `get_overdue_tasks` |
| POST | `/api/v1/tasks/check-overdue` | `check_overdue_tasks` |
| GET | `/api/v1/tasks/{id}` | `get_task_detail` |
| PUT | `/api/v1/tasks/{id}/assign` | `assign_task` |
| PUT | `/api/v1/tasks/{id}/reassign` | `reassign_task` |
| POST | `/api/v1/tasks/{id}/comments` | `create_task_comment` |
| GET | `/api/v1/tasks/{id}/comments` | `get_task_comments` |
| POST | `/api/v1/tasks/{id}/submit` | `submit_task` |
| PUT | `/api/v1/tasks/{id}/resubmit` | `resubmit_task` |
| GET | `/api/v1/tasks/{id}/submissions` | `get_task_submissions` |
| GET | `/api/v1/tasks/{id}/submissions/{submission_id}/file` | `download_task_submission_file` |
| PUT | `/api/v1/tasks/{id}/progress` | `update_task_progress` |
| PUT | `/api/v1/tasks/{id}/review` | `review_task` |
| GET | `/api/v1/projects/{project_id}/tasks` | `get_project_tasks` |
| POST | `/api/v1/internal/jobs/overdue-sweep` | `run_overdue_sweep_job` |

### 3.9.3 Operation contracts

| Operation | Preconditions | Postconditions and errors |
|---|---|---|
| create_task(payload, actor, ip_address) | The actor may manage the task's team; the assignee is an active member of that team; a milestone belongs to the same project. | Creates the task as TODO, audits it and notifies the assignee (TASK_ASSIGNED). An ineligible assignee is rejected and nothing is saved. |
| reassign_task(task_id, payload) | The new assignee differs from the old; a reason of at least 10 characters; the new assignee is eligible. | Changes the assignee, records old and new in the audit entry, and notifies the assignees (TASK_REASSIGNED). |
| update_progress(task_id, payload) | The caller is the assignee or the Team Lead; the status is IN_PROGRESS or BLOCKED; progress is 0 to 99. | Saves status and progress. BLOCKED needs a `blocker_reason` of at least 5 characters (422) and alerts the Team Lead. 100 % is only reachable by submitting (400). |
| submit_task(task_id, remarks, file, ...) | The task is IN_PROGRESS and assigned to the caller; the file is at most 5 MB with an allowed extension (pdf, zip, tar.gz, png, jpg, jpeg, docx). | Creates a `TaskSubmission` and a `StoredFile`, sets IN_REVIEW, notifies the Team Lead (TASK_SUBMITTED) and audits. |
| review_task(task_id, payload) | The reviewer is the team's Team Lead, the project's PM or an administrator; the task is IN_REVIEW. | Approve: status DONE, `completed_at` set, milestone set to `completed` when all its tasks are DONE. Reject: a reason is mandatory, status REJECTED, `rejection_count` + 1. The employee is notified either way. |
| resubmit_task(task_id, ...) | The task is REJECTED and assigned to the caller. | Adds a new submission, sets IN_REVIEW and notifies the Team Lead (TASK_RESUBMITTED). |
| create_comment(task_id, content) | 1 to 2,000 characters; the caller is the assignee, the Team Lead or the PM. | Stores a timestamped comment with author name and role and notifies the other side. |
| OverdueService.run_sweep(actor, today, now, ip_address) | Called by the scheduled job with a valid `X-Job-Token`, or by an administrator. | For each open task past its due date whose `overdue_notified_at` is empty: sets it, notifies the assignee and Team Lead (TASK_OVERDUE), then commits once. Running it again sends no duplicates. `apply_due_date_change` clears the flag so a later overdue starts a new episode. |

### 3.9.4 Design notes

- Task states: TODO, IN_PROGRESS, BLOCKED, IN_REVIEW, REJECTED, DONE (section 5.1). Submit, review and resubmit each check the previous status; `update_progress` does not.
- Only `TaskService` and `TaskProgressService` go through `TaskRepository`. `TaskSubmissionService`, `TaskReviewService`, `TaskCommentService` and `OverdueService` query through the Session directly; `LeaveReallocationService` reuses `TaskRepository` for its task lookups.
- Scheduling lives outside the application: a GitHub Actions cron runs every 3 hours and calls `POST /api/v1/internal/jobs/overdue-sweep` with the secret header `X-Job-Token`. The route compares the token in constant time and answers 404 when `JOB_TOKEN` is not set, so it stays hidden.

## 3.10 Leave management

Leave policies, applications, derived balances, review with a conflict report, and atomic reallocation of the absent employee's tasks. Four services split policy, application, review and reallocation.

**Traces to:** FR-E11, FR-E12, FR-HR05, FR-HR06, FR-TL12, FR-PM11 · NFR-R01, NFR-AU01 · US-14, US-16, US-17, US-18, US-40 · UC-08, UC-09, UC-10

![diagram-12](object-design-images/diagram-12.png)

*Figure 11: Class diagram of the leave management module.*

### 3.10.1 Class specification

| Class | Kind | Responsibility |
|---|---|---|
| LeaveService | service | Counts working days (Monday to Friday), validates and submits applications, lists history, cancels a pending request, computes balances and builds the conflict report. |
| LeavePolicyService | service | Lists, creates and edits leave types. Only HR and Admin may change them. |
| LeaveReviewService | service | Lists the pending queue within the reviewer's scope and approves or rejects, with audit and notifications. |
| LeaveReallocationService | service | Authorises the actor, validates a batch of task moves and deadline extensions, and applies them together. |
| LeaveRepository | repository | Leave type and request queries, overlap check, leave days by status, row lock for review, reviewer scope, conflicting tasks and milestones, team coverage. |
| LeaveType | entity | A leave policy: unique name, yearly quota, paid flag and active flag. |
| LeaveRequest | entity | One application: dates, working days, reason, status, reviewer, review time and remarks. |
| Task, Employee | entity | Referenced entities. See sections 3.9 and 3.5. |

### 3.10.2 Endpoints

| Method | Path | Router function |
|---|---|---|
| POST | `/api/v1/leave/requests` | `submit_leave_request` |
| GET | `/api/v1/leave/requests/my` | `get_my_leave_requests` |
| PUT | `/api/v1/leave/requests/{id}/cancel` | `cancel_leave_request` |
| GET | `/api/v1/leave/balance/me` | `get_my_leave_balance` |
| GET | `/api/v1/leave/balance/{employee_id}` | `get_employee_leave_balance` |
| GET | `/api/v1/leave/requests/pending` | `get_pending_leave_requests` |
| PUT | `/api/v1/leave/requests/{id}/approve` | `approve_leave_request` |
| PUT | `/api/v1/leave/requests/{id}/reject` | `reject_leave_request` |
| GET | `/api/v1/leave/requests/{id}/conflicts` | `get_leave_conflicts` |
| POST | `/api/v1/leave/requests/{id}/reallocate-tasks` | `reallocate_tasks` |
| GET | `/api/v1/leave/policies` | `list_policies` |
| POST | `/api/v1/leave/policies` | `create_policy` |
| PUT | `/api/v1/leave/policies/{leave_type_id}` | `update_policy` |

### 3.10.3 Operation contracts

| Operation | Preconditions | Postconditions and errors |
|---|---|---|
| validate_leave_application(emp_id, data, today) | Schema is valid (reason 10 to 2,000 characters). | Checks in order: leave type exists (404); type is active; end not before start; start not in the past; both dates in one calendar year; at least one working day (all 400). Then overlap with the employee's pending or approved requests (409) and the remaining yearly quota (400). Returns the leave type and the day count. |
| submit_leave_request(data, today) | The caller has an employee record (403 otherwise); validation passed. | Inserts a PENDING request in one transaction and notifies the Team Lead and the staffing PMs at once (LEAVE_REQUESTED). |
| cancel_leave_request(leave_id) | The request is the caller's and is PENDING. | Sets CANCELLED. |
| get_employee_leave_balances(emp_id, year) | None. | Per leave type: yearly quota minus APPROVED days. Nothing is stored; the balance is always derived. |
| get_leave_conflicts(leave_id) | The reviewer is in scope. | Returns the employee's balance, teammates on leave at the same time and the employee's tasks and milestones that fall inside the leave. |
| LeaveReviewService.approve(leave_id, review_remarks) | The reviewer is in scope; the request is PENDING (row-locked). | Re-checks overlap (409) and the yearly quota (used + pending + requested). Sets APPROVED with reviewer and time, notifies the employee (LEAVE_APPROVED) and staffing PMs (STAFF_LEAVE_APPROVED), and audits. |
| LeaveReviewService.reject(leave_id, review_remarks) | Remarks are given. | Sets REJECTED and notifies the employee (LEAVE_REJECTED). |
| reallocate_tasks(leave_id, batch, ip_address, today) | The leave is APPROVED and the actor is authorised. | Phase 1 validates every action in the batch. Phase 2 applies all of them in one transaction: reassign to a teammate, or extend the due date. One invalid action rejects the whole batch with the task id (`ReallocationValidationError`). |

### 3.10.4 Design notes

- Balance is derived, never stored, so it cannot drift from the approved requests.
- A request cannot span two calendar years; the employee submits two requests instead.
- `LeaveReallocationService` calls `TaskRepository` and the task due-date rules of the Tasks module, so the leave package depends on the tasks package.
- Region- or office-specific policies are deferred (FR-HR06 part, FR_NFR section 10.1).

## 3.11 Support tickets

IT support tickets from creation to resolution, with triage queue, metrics, activity timeline and escalation to the System Administrator.

**Traces to:** FR-ITS-01 to FR-ITS-06 · DR-ITS-01 to DR-ITS-04 · NFR-ITS-01, NFR-ITS-06 · US-26, US-27, US-28 · UC-11

![diagram-13](object-design-images/diagram-13.png)

*Figure 12: Class diagram of the support tickets module.*

### 3.11.1 Class specification

| Class | Kind | Responsibility |
|---|---|---|
| SupportTicketService | service | Ticket numbering and creation, scoped reads, triage queue and metrics, assignment, notes, the status state machine and escalation. Mostly module-level functions plus the `SupportTicketService` class for escalation. |
| SupportTicketRepository | repository | Ticket lookup, activity rows, the lists of IT Support and System Administrator accounts to notify, and notification creation. |
| SupportTicket | entity | The ticket: unique number, subject, description, category, priority, status, reporter, assignee, escalation reason and resolved time. |
| TicketActivity | entity | One timeline entry: action, actor, note and the old and new status. Deleted with its ticket. |
| UserAccount | entity | Reporter, assignee and actors. See section 3.1. |

### 3.11.2 Endpoints

| Method | Path | Router function |
|---|---|---|
| POST | `/api/v1/support/tickets` | `submit_ticket` |
| GET | `/api/v1/support/tickets` | `get_triage_queue` |
| GET | `/api/v1/support/tickets/my` | `get_my_tickets` |
| GET | `/api/v1/support/tickets/queue/metrics` | `get_queue_metrics` |
| PUT | `/api/v1/support/tickets/{id}/assign` | `assign_support_ticket` |
| POST | `/api/v1/support/tickets/{id}/notes` | `add_ticket_note` |
| PUT | `/api/v1/support/tickets/{id}/status` | `update_ticket_status` |
| PUT | `/api/v1/support/tickets/{id}/escalate` | `escalate_support_ticket` |
| GET | `/api/v1/support/tickets/{id}` | `get_ticket_detail` |

### 3.11.3 Operation contracts

| Operation | Preconditions | Postconditions and errors |
|---|---|---|
| create_ticket(payload) | Subject, description, category and priority are given. | Creates the ticket with a unique sequential number and status `open`, adds a CREATED activity and notifies IT Support (TICKET_CREATED). |
| assign_ticket(ticket_id, payload) | The caller is IT staff. | Sets the assignee, moves the ticket to `in_progress`, adds an ASSIGNED activity and notifies the assignee. |
| add_ticket_note(ticket_id, payload) | The caller is IT staff. | Adds a NOTE_ADDED activity. |
| update_ticket_status(ticket_id, payload) | The move is allowed (section 5.3); resolving needs a resolution note. | Saves the status and a STATUS_CHANGED activity; the reporter is notified when it is resolved. A disallowed move returns 409; a missing resolution note returns 400. |
| escalate_ticket(ticket_id, payload, actor) | The caller is IT Support; the status is `open` or `in_progress`; a reason is given. | Sets `escalated` with the reason, adds an ESCALATED activity and notifies the System Administrators (TICKET_ESCALATED). Any other status raises `InvalidTicketStatusError`. |
| get_ticket_detail_scoped(ticket_id) | The caller is the reporter, IT staff or a platform administrator. | Returns the ticket with its timeline; others are refused (NFR-ITS-01). |

### 3.11.4 Design notes

- Ticket status and priority are stored as strings, validated by the service, not as database enums.
- IT Support cannot read HR, leave, project or task data (NFR-ITS-02): no support class touches those tables.

## 3.12 Notifications

In-app notifications for every user: other services create them inside their own transaction; this module lists, counts and marks them read.

**Traces to:** FR-E10, FR-E13, FR-TL11, FR-PM11, FR-ITS-06 · NFR-R01 · US-19 · UC-16

![diagram-14](object-design-images/diagram-14.png)

*Figure 13: Class diagram of the notifications module.*

### 3.12.1 Class specification

| Class | Kind | Responsibility |
|---|---|---|
| NotificationService | service | Creates notifications (flush only), lists a user's notifications newest first, counts unread, and marks one or all as read. |
| notification_types | constants | The type strings shared by all features, for example TASK_ASSIGNED, LEAVE_APPROVED, SECURITY_ALERT. |
| Notification | entity | Owner, type, title, message, deep-link, read flag and time. Compound index on (account, is_read) for the unread-first query. |
| Domain services (callers) | external | Every service that raises an event calls `create_notification`. |

### 3.12.2 Endpoints

| Method | Path | Router function |
|---|---|---|
| GET | `/api/v1/notifications/my` | `list_my_notifications` |
| GET | `/api/v1/notifications/unread-count` | `get_unread_count` |
| PUT | `/api/v1/notifications/{id}/read` | `mark_notification_as_read` |
| PUT | `/api/v1/notifications/read-all` | `mark_all_notifications_as_read` |

### 3.12.3 Operation contracts

| Operation | Preconditions | Postconditions and errors |
|---|---|---|
| create_notification(user_id, type, title, message, link) | Called inside the caller's transaction. | Adds and flushes the row; the caller commits. The notification and the business change commit or roll back together. |
| list_my_notifications(user_id, page, page_size, unread_only) | None. | Returns the user's notifications newest first with the total count. |
| mark_as_read(user_id, notification_id) | None. | Sets `is_read` when the notification belongs to the user. Returns `None` when it is missing or belongs to someone else, so other users' notifications are never disclosed. |
| mark_all_as_read(user_id) | None. | Updates all of the user's unread notifications and returns how many changed. |

### 3.12.4 Design notes

- Delivery is in-app only. Choosing channels and email delivery (FR-E14) are deferred.
- The `link` column holds the page to open, so one click on a notification leads to the task, leave request, ticket, project or deliverable (UC-16).

## 3.13 Client portal and deliverables

What an external client may see and do: their own projects and milestones, shared deliverables with sign-off, PDF progress reports, and the PM's control of team visibility.

**Traces to:** FR-CL01 to FR-CL08 · NFR-S-CL01, NFR-S-CL02, NFR-AU-CL01, NFR-P-CL02 · US-20, US-21, US-22, US-41, US-42 · UC-15, UC-03

![diagram-15](object-design-images/diagram-15.png)

*Figure 14: Class diagram of the client portal and deliverables module.*

### 3.13.1 Class specification

| Class | Kind | Responsibility |
|---|---|---|
| ClientPortalService | service | Resolves the client behind the signed-in account, lists their projects and milestones, toggles team visibility, publishes deliverables, records feedback and renders the PDF report. |
| ClientPortalRepository | repository | Every query is keyed by client id, so a client can only reach their own rows. |
| Client | entity | The customer organisation and contact, linked one-to-one to a `UserAccount`. |
| Deliverable | entity | A file link shared with the client: project, optional milestone, title, version, status SUBMITTED, ACCEPTED or CHANGES_REQUESTED. |
| DeliverableFeedback | entity | The client's decision, comments, rating 1 to 5 and time. |
| Project | entity | See section 3.8. |

### 3.13.2 Endpoints

| Method | Path | Router function |
|---|---|---|
| GET | `/api/v1/client/projects` | `list_client_projects` |
| GET | `/api/v1/client/projects/{project_id}/milestones` | `list_project_milestones` |
| GET | `/api/v1/client/projects/{id}/report/export` | `export_project_report_pdf` |
| PUT | `/api/v1/projects/{id}/client-visibility` | `update_project_client_visibility` |
| POST | `/api/v1/projects/{project_id}/deliverables` | `publish_project_deliverable` |
| GET | `/api/v1/client/projects/{project_id}/deliverables` | `list_project_deliverables` |
| POST | `/api/v1/client/deliverables/{deliverable_id}/feedback` | `submit_deliverable_feedback` |

### 3.13.3 Operation contracts

| Operation | Preconditions | Postconditions and errors |
|---|---|---|
| get_client_projects() | The caller is a CLIENT with a `Client` record. | Returns only the projects of that client, with milestone counts. Raises `ClientProfileNotFoundError` when there is no client record. |
| get_project_milestones(project_id) | The project belongs to the client. | Returns milestones and status. Team roles appear only when `is_team_visible_to_client` is true, and roles are masked. For another client's project the service raises `ProjectNotFoundForClientError`, which looks the same as a missing project. |
| toggle_client_visibility(project_id, is_visible, actor) | The caller manages the project (PM) or is an administrator. | Sets the flag (default false) and audits it. |
| publish_deliverable(project_id, payload) | The caller manages the project. | Creates a deliverable with the next version number for its title, status SUBMITTED, and notifies the client (DELIVERABLE_SHARED). |
| submit_deliverable_feedback(deliverable_id, payload) | The deliverable is in one of the client's projects; the decision is ACCEPTED or CHANGES_REQUESTED; a rating of 1 to 5; comments are required when changes are requested. | Stores the feedback, sets the deliverable status, audits it and notifies the PM (DELIVERABLE_FEEDBACK). |
| generate_project_report_pdf(project_id) | The caller owns the project or manages it. | Returns PDF bytes (ReportLab) built only from client-safe data: no internal comments and no employee metrics. Target: within 4 seconds (NFR-P-CL02). |

### 3.13.4 Design notes

- A deliverable stores the file as a link (`file_url`); uploaded task and report files use `StoredFile` instead.
- Spreadsheet (CSV) export and risk indicators for clients are not built (FR_NFR section 10.2).

## 3.14 Executive reporting

Read-only organisation-wide dashboards for the MNC Executive, department drill-down, and generation of stored PDF or CSV management reports.

**Traces to:** FR-EX01 to FR-EX05, FR-EX08 · NFR-S04, NFR-SC02 · US-24, US-25 · UC-14

![diagram-16](object-design-images/diagram-16.png)

*Figure 15: Class diagram of the executive reporting module.*

### 3.14.1 Class specification

| Class | Kind | Responsibility |
|---|---|---|
| ExecutiveService | service | Builds the overview (projects by status, delayed projects, task KPIs, department summaries) and the department drill-down. |
| ExecutiveRepository | repository | Aggregate queries over projects, tasks, departments, teams and resource allocation. Read-only. |
| ExecutiveReportService | service | Generates a report, stores it, lists the history and returns a download. |
| reports (builders) | module | Date validation, period metrics, CSV and PDF rendering and file-name sanitising. The format is chosen by `ReportFormat`. |
| ExecutiveReport | entity | Report metadata: title, period, format, department-breakdown flag, size, stored file and time. |
| StoredFile | entity | Holds the generated file. See section 3.1. |

### 3.14.2 Endpoints

| Method | Path | Router function |
|---|---|---|
| GET | `/api/v1/executive/dashboard` | `get_executive_dashboard` |
| GET | `/api/v1/executive/dashboard/departments/{id}` | `get_department_drilldown` |
| POST | `/api/v1/executive/reports/generate` | `generate_executive_report` |
| GET | `/api/v1/executive/reports` | `list_executive_reports` |
| GET | `/api/v1/executive/reports/{id}` | `get_executive_report` |
| GET | `/api/v1/executive/reports/{id}/download` | `download_executive_report` |

### 3.14.3 Operation contracts

| Operation | Preconditions | Postconditions and errors |
|---|---|---|
| get_dashboard_overview(now) | The caller is an MNC Executive or administrator. | Returns active projects, KPIs, delayed and at-risk projects and department summaries. Nothing is changed. |
| get_department_drilldown(dept_id, now) | The department exists. | Returns that department's projects, teams, KPIs and resource allocation. |
| generate_report(payload, ip_address) | The period end is not before its start. | Builds the PDF or CSV, stores it as a `StoredFile`, inserts an `ExecutiveReport` row and writes an EXPORT audit entry. Returns the report metadata. |
| download_report(report_id) | The report exists. | Streams the stored file with a sanitised download name. |

### 3.14.4 Design notes

- The Executive role has no create, update or delete operation on operational data (FR_NFR section 8). Report generation only adds report records.
- Utilisation, period comparison and dependency views (FR-EX06, FR-EX07, FR-EX09) are deferred.

# 4 Frontend module design

The web client is a React single-page application. It mirrors the backend roles: the same role names, one home page per role, and a separate layout for clients. Server data is cached with TanStack Query; the only shared client state is the signed-in user, which lives in the session module and is exposed by `AuthContext`.

## 4.1 Frontend objects and their relationships

![diagram-17](object-design-images/diagram-17.png)

*Figure 16: Frontend components, shared modules and the API layer.*

### 4.1.1 Class specification

| Object | Kind | Responsibility |
|---|---|---|
| main.jsx / App.jsx | component | Creates the query client, the router and `AuthProvider`, and declares the route table from `routes.js`. |
| ProtectedRoute | component | Wraps a page. Shows a loading state while authentication resolves, sends an unauthenticated user to `/login` and remembers the path, and checks `allowedRoles`. |
| AppLayout / RoleHome | component | Sidebar, header and outlet for internal users; `navConfig` maps a role to its menu; `RoleHome` shows the home page of the role; `NotificationBell` shows the unread count. |
| AuthContext / AuthProvider | component | Holds `user`, `role`, `token`, `isAuthenticated` and `isLoading`, and offers `login`, `completeSignIn`, `logout` and `hasRole`. |
| auth/session | module | In-memory session snapshot, the role constants and role helpers, and the observer interface (`subscribeSession`, `useSession`). Mirrors `backend/app/core/roles.py`. |
| apiClient | module | The only code that calls `fetch`. Adds the Bearer token, refreshes it after a 401 and raises `ApiError`. |
| Feature API modules | module | One file per backend area (`tasksApi`, `leaveApi`, ...), each a set of functions over `apiClient`. |
| Feature pages | component | Screens grouped by feature folder: tasks, team lead, projects, leave, HR, admin, support, executive, client portal. |
| Domain helper modules | module | Pure functions (for example leave triage, policy validation, KPI formatting) that are tested without rendering. |

### 4.1.2 Operation contracts

| Operation | Preconditions | Postconditions and errors |
|---|---|---|
| apiClient.request(endpoint, options) | `endpoint` is relative to `BASE_URL`. | Sends the request with the Bearer token. After a 401 it starts one shared token refresh (single flight), then retries the request with the new token. If the refresh fails it clears the session. Any non-success response is thrown as `ApiError` with status and detail. |
| AuthProvider.login(email, password) | None. | Calls the sign-in API. Returns an authenticated result with the user, or a result that asks for an MFA code. |
| AuthProvider.logout() | None. | Calls `POST /api/v1/auth/logout`, then clears the user, token, stored session and pending MFA state, even when the call fails. |
| AuthProvider.hasRole(allowedRoles) | None. | Compares normalised role names. False when nobody is signed in. |
| session.setSession(tokenResponse) | A token response from the API. | Stores one immutable snapshot (user and token) and notifies all subscribers, so components using `useSession` re-render. |
| ProtectedRoute({ allowedRoles }) | Inside `AuthProvider`. | Renders the page only for an authenticated user whose role is allowed; otherwise redirects. |

### 4.1.3 Design notes

- The client repeats role checks only to hide screens. The server decides: every request is checked again by `require_role` and the scope helpers.
- Clients use a separate layout under `/client/*` that has no internal navigation.
- The administrator console refreshes security alerts by polling every 30 seconds.

# 5 Domain state models

Several entities carry a status that only changes through a fixed set of moves. Each move is enforced by one service operation; any other move is refused.

## 5.1 Task status

| From | To | Triggered by | Guard and effect |
|---|---|---|---|
| (new task) | TODO | Team Lead creates | `TaskService.create_task`. |
| any (see note) | IN_PROGRESS | Assignee or Team Lead | `TaskProgressService.update_progress`; progress 0 to 99; blocker reason cleared. |
| any (see note) | BLOCKED | Assignee or Team Lead | `blocker_reason` of at least 5 characters; Team Lead is notified. |
| IN_PROGRESS | IN_REVIEW | Assignee submits | `TaskSubmissionService.submit_task` (refused unless the task is IN_PROGRESS); file at most 5 MB; Team Lead is notified. |
| IN_REVIEW | DONE | Reviewer approves | `TaskReviewService.review_task` (refused unless IN_REVIEW); `completed_at` is set; the milestone completes when all its tasks are DONE. |
| IN_REVIEW | REJECTED | Reviewer rejects | Reason is mandatory; `rejection_count` + 1; employee is notified. |
| REJECTED | IN_REVIEW | Assignee resubmits | `TaskService.resubmit_task` (refused unless REJECTED); new submission row; Team Lead is notified. |

Note: `update_progress` checks the caller, the percentage and the blocker reason, but not the task's previous status, so it can also be applied to a task that is in review or done. The moves into IN_REVIEW, DONE and REJECTED are the guarded ones. Reassignment and deadline changes do not change the status; `overdue_notified_at` records that the overdue notice was sent.

## 5.2 Project status

| From | Allowed next states |
|---|---|
| PLANNED | ACTIVE, CANCELLED |
| ACTIVE | ON_HOLD, COMPLETED, CANCELLED |
| ON_HOLD | ACTIVE, CANCELLED |
| COMPLETED | CANCELLED |
| CANCELLED | none |

The table is `PROJECT_STATUS_TRANSITIONS` in `ProjectService`. A move that is not listed raises `InvalidProjectStatusTransitionError`.

## 5.3 Support ticket status

| From | To | Who | Guard |
|---|---|---|---|
| open | in_progress | IT staff | Assigning the ticket moves it to in_progress. |
| in_progress | resolved | IT staff | A resolution note is required (400 without it). |
| resolved | closed | IT staff | — |
| resolved | open | Reporter | Reopen their own ticket. |
| open, in_progress | escalated | IT Support | Reason required; System Administrators are notified. |
| escalated | in_progress, resolved | System Administrator only | Other moves return 409. |

## 5.4 Other lifecycles

| Entity | Status values and moves |
|---|---|
| LeaveRequest | PENDING to APPROVED or REJECTED (reviewer); PENDING to CANCELLED (employee). A decided request does not change again. |
| Deliverable | SUBMITTED to ACCEPTED or CHANGES_REQUESTED, by the client's feedback. |
| SkillChangeRequest | PENDING to APPROVED or REJECTED by HR or the Team Lead. |
| ProjectMilestone | `pending` to `completed`, by the PM or automatically when its last task is DONE. |
| SystemBackupLog | IN_PROGRESS to COMPLETED or FAILED. |
| Employee, Client, Team | ACTIVE to INACTIVE (employee, client) or DISBANDED (team). Nothing is deleted. |

# 6 Object collaboration

These call chains show how the classes of section 3 work together for the main use cases. Each row is one call; every chain ends in one commit.

## 6.1 Sign in (UC-01)

| # | Object and operation | What happens |
|---|---|---|
| 1 | AuthRouter.login | Dependency `login_rate_limit` calls `SlidingWindowLimiter.check`; more than 20 attempts a minute from one IP gets 429. |
| 2 | AuthService.authenticate_user | Loads the account with `AuthRepository.get_by_email`. |
| 3 | AuthService._raise_if_locked | Refuses with 423 while `locked_until` is in the future; writes a LOGIN audit entry. |
| 4 | security.verify_password | Compares the password with the bcrypt hash. |
| 5 | AuthService._record_failed_attempt | On a wrong password: adds 1 to the counter, and on the 5th failure sets the lock, notifies administrators (SECURITY_ALERT) and returns 401. |
| 6 | security.create_mfa_pending_token | An administrator with MFA gets `mfa_required`; the code is checked later by `AuthService.complete_mfa_login`. |
| 7 | security.create_access_token / create_refresh_token | Issue the tokens; `AuthRepository.update_last_login` and `write_audit_log(LOGIN)` record the sign-in. |
| 8 | AuthProvider.completeSignIn (frontend) | Stores the session through `session.setSession` and opens the home page of the role. |

## 6.2 Create and assign a task (UC-04)

| # | Object and operation | What happens |
|---|---|---|
| 1 | TaskRouter.create_task | Binds `TaskCreate` and resolves the caller with `get_current_user`. |
| 2 | TaskService.create_task | Resolves the actor's employee record with `TaskRepository.get_employee_by_account_id`. |
| 3 | TaskRepository (project, team, milestone, eligibility) | Loads the project, team and optional milestone; checks the assignee is an active member of the task's team and the milestone belongs to the same project. |
| 4 | TaskRepository.create_task | Inserts the `Task` with status TODO. |
| 5 | audit.write_audit_log (commit = false) | Adds the CREATE audit row. |
| 6 | NotificationService.create_notification | Adds TASK_ASSIGNED for the assignee. |
| 7 | Session.commit | Saves the task, audit row and notification together. |

## 6.3 Submit and review a task (UC-06)

| # | Object and operation | What happens |
|---|---|---|
| 1 | TaskSubmissionService.submit_task | Checks the task is IN_PROGRESS and assigned to the caller. |
| 2 | files.save_file (purpose TASK_SUBMISSION) | Validates size and extension and stores a `StoredFile` with its SHA-256. |
| 3 | Session (TaskSubmission insert) | Adds the `TaskSubmission` row; the task becomes IN_REVIEW; the Team Lead is notified (TASK_SUBMITTED); one commit. |
| 4 | TaskService.get_review_queue | The Team Lead lists submitted tasks; `download_submission_file` returns the file through `files.stream_file`. |
| 5 | TaskReviewService.review_task (approve) | Sets DONE and `completed_at`; if all tasks of the milestone are DONE the milestone becomes `completed`; notifies the employee (TASK_APPROVED). |
| 6 | TaskReviewService.review_task (reject) | Requires a reason; sets REJECTED, adds 1 to `rejection_count`, notifies the employee (TASK_REJECTED). |
| 7 | TaskService.resubmit_task | The employee revises; the task returns to IN_REVIEW and the Team Lead is notified (TASK_RESUBMITTED). |

## 6.4 Apply for leave, approve it, and reallocate work (UC-08, UC-09)

| # | Object and operation | What happens |
|---|---|---|
| 1 | LeaveService.submit_leave_request | Resolves the employee, then calls `validate_leave_application` (type, dates, working days, overlap, quota). |
| 2 | LeaveRepository.create_leave_request | Inserts the PENDING request; `scope.team_lead_account_ids_for` and `scope.staffing_pm_account_ids_for` find who to notify (LEAVE_REQUESTED); one commit. |
| 3 | LeaveService.get_leave_conflicts | The reviewer sees balance, teammates on leave and the tasks and milestones inside the leave (`LeaveRepository.get_conflicting_tasks`, `get_milestone_conflicts`, `get_team_coverage`). |
| 4 | LeaveReviewService.approve | Locks the row (`get_leave_request_for_update`), checks reviewer scope, overlap and quota, sets APPROVED, notifies the employee and staffing PMs, audits. |
| 5 | LeaveReallocationService.reallocate_tasks | `authorize_actor`, then `validate_batch` for every action. Only if all are valid are the reassignments and deadline extensions applied, notified and audited in one transaction. |

## 6.5 Generate an executive report (UC-14)

| # | Object and operation | What happens |
|---|---|---|
| 1 | ExecutiveReportService.generate_report | Calls `validate_report_dates` (end not before start). |
| 2 | reports.collect_period_metrics | Reads project and sign-off figures for the period. |
| 3 | reports.generate_pdf_report / generate_csv_report | Strategy chosen by `ReportFormat`; returns the file bytes. |
| 4 | files.save_file (purpose EXECUTIVE_REPORT) | Stores the bytes as a `StoredFile`. |
| 5 | ExecutiveReport insert and write_audit_log(EXPORT) | Records the metadata and the export; one commit. `download_report` later streams the file. |

## 6.6 Overdue sweep (scheduled job)

| # | Object and operation | What happens |
|---|---|---|
| 1 | GitHub Actions cron (every 3 hours) | Calls `POST /api/v1/internal/jobs/overdue-sweep` with header `X-Job-Token`. |
| 2 | jobs router | Compares the token in constant time with `JOB_TOKEN`; answers 404 when none is configured. |
| 3 | OverdueService.run_sweep | Finds open tasks past their due date with no `overdue_notified_at`; sets it; notifies assignee and Team Lead (TASK_OVERDUE); commits once. A second run sends nothing new. |

# 7 Persistence mapping

## 7.1 Class to table

| Class | Table | Key | Constraints and indexes |
|---|---|---|---|
| UserAccount | `user_account` | `account_id` (UUID) | Unique email; lock fields `failed_login_count`, `locked_until` |
| ElevatedAccessGrant | `elevated_access_grant` | `id` | Index on `expires_at` |
| AuditLog | `audit_log` | `log_id` | Index on `entity_name`; actor set to null if the account is removed |
| SystemParameter | `system_parameter` | `key` | Value type stored with the value |
| SystemBackupLog | `system_backup_log` | `backup_id` | `CHECK` status in (IN_PROGRESS, COMPLETED, FAILED) |
| Department | `department` | `dept_id` | Unique name |
| Employee | `employee` | `emp_id` | Unique `emp_code`, email and `account_id` |
| ProjectManager | `project_manager` | `pm_id` | Unique `emp_code`, email and `account_id` |
| HRManager | `hr_manager` | `hr_id` | Unique `emp_code`, email and `account_id` |
| Skill | `skill` | `skill_id` | Unique name |
| EmployeeSkill | `employee_skill` | `employee_skill_id` | Unique (`emp_id`, `skill_id`); `CHECK` years >= 0 |
| SkillChangeRequest | `skill_change_request` | `request_id` | `CHECK` years null or >= 0 |
| LeaveType | `leave_type` | `leave_type_id` | Unique name; `CHECK` quota >= 0 |
| LeaveRequest | `leave_request` | `leave_id` | `CHECK` end >= start, days > 0; index (`emp_id`, dates) |
| Client | `client` | `client_id` | Unique email and `account_id` |
| Project | `project` | `project_id` | Unique `project_code`; `CHECK` end null or >= start |
| ProjectAssignment | `project_assignment` | `assignment_id` | `CHECK` released >= assigned |
| Team | `team` | `team_id` | Index on project, lead and department |
| TeamMember | `team_member` | `team_member_id` | Unique (`team_id`, `emp_id`) |
| ProjectMilestone | `project_milestone` | `id` | Soft delete `is_deleted`; index on `target_date` |
| Task | `task` | `task_id` | `CHECK` due >= start, progress 0 to 100; index on status |
| TaskSubmission | `task_submission` | `submission_id` | File in `stored_file` |
| TaskComment | `task_comment` | `comment_id` | — |
| Deliverable | `deliverable` | `deliverable_id` | Version number per project and title |
| DeliverableFeedback | `deliverable_feedback` | `feedback_id` | `CHECK` rating 1 to 5 |
| Notification | `notification` | `id` (UUID) | Index (`account_id`, `is_read`) |
| SupportTicket | `support_ticket` | `id` | Unique `ticket_number`; indexes on status, category |
| TicketActivity | `ticket_activity` | `id` | Deleted with its ticket |
| ExecutiveReport | `executive_report` | `report_id` | File in `stored_file` |
| StoredFile | `stored_file` | `file_id` | SHA-256 column; bytea data |

## 7.2 Foreign keys and delete rules

Delete rules protect history. Rows that other records depend on are restricted or set to null; owned child rows cascade.

| Relation | Rule | Why |
|---|---|---|
| `project.client_id`, `project.pm_id`, `leave_request.leave_type_id` | RESTRICT | A client, PM or leave type in use cannot be removed. |
| `employee.account_id`, `employee.dept_id`, `team.lead_emp_id`, `team.dept_id`, `team.project_id` | SET NULL | The row stays when the account, department, lead or project goes. |
| `task.assigned_to`, `task.created_by`, `task.milestone_id`, `task_submission.file_id` | SET NULL | Tasks and their history stay readable. |
| `audit_log.account_id`, `system_backup_log.triggered_by_account_id` | SET NULL | The audit trail outlives the account. |
| `task.project_id`, `task.team_id`, `task_submission.task_id`, `task_comment.task_id` | CASCADE | Children are removed with the owning task or project. |
| `team_member.team_id`, `team_member.emp_id`, `project_assignment.*`, `project_milestone.project_id` | CASCADE | Membership and staffing follow the owner. |
| `leave_request.emp_id`, `notification.account_id`, `elevated_access_grant.user_id` | CASCADE | Personal records follow the person. |
| `deliverable.project_id`, `deliverable_feedback.deliverable_id`, `ticket_activity.ticket_id`, `support_ticket.reporter_id` | CASCADE | Children follow their parent. |

In normal operation nothing is deleted: employees, clients and teams are set INACTIVE or DISBANDED, projects are CANCELLED and milestones carry `is_deleted`. The delete rules are the safety net (NFR-DI04).

# 8 Error handling and validation

## 8.1 HTTP result of a broken rule

| Code | Meaning | Raised by | Examples |
|---|---|---|---|
| 400 | Business rule broken | Services | Leave in the past, file too large or wrong type, invalid MFA code, insufficient leave balance, resolving a ticket without a note. |
| 401 | Not authenticated | `deps`, `AuthService` | Bad or expired token, wrong password ("Invalid email or password"). |
| 403 | Role or scope not allowed | `rbac`, services | Role missing, inactive account, reviewing another team's task, another PM's project. |
| 404 | Not found or not visible | Services | Unknown id; a client asking for another client's project; a hidden job route. |
| 409 | Conflict with current state | Leave, support | Overlapping leave request; a ticket status move that is not allowed. |
| 422 | Request shape invalid | Pydantic schemas | Missing field, reason too short or too long, BLOCKED without a reason. |
| 423 | Account locked | `AuthService` | Sign-in during the 15-minute lock. |
| 429 | Too many requests | `login_rate_limit` | More than 20 login attempts per minute from one IP; `Retry-After` is sent. |

A failed operation changes nothing: the service raises before it commits, so there is no partial change (NFR-R01). The client shows the message from the response next to the field or in a notice (NFR-R03, NFR-U03).

## 8.2 Validation rules

| Rule | Checked in |
|---|---|
| Leave reason 10 to 2,000 characters; start not in the past; one calendar year; at least one working day | Schema and `LeaveService` |
| Overlapping pending or approved leave; yearly quota (used + pending + requested) | `LeaveService`, `LeaveReviewService` |
| Blocker reason at least 5 characters; progress 0 to 99; 100 % only by submitting | `TaskProgressService` |
| Reassignment reason at least 10 characters; new assignee differs from the old one | `TaskService.reassign_task` |
| Rejection reason mandatory | `TaskReviewService` |
| Comment 1 to 2,000 characters | Schema and `TaskCommentService` |
| Upload at most 5 MB; extension allowed for the purpose | `files.save_file` |
| Project end date not before start date; task due date not before start date | Service and database `CHECK` |
| Task assignee is an active member of the task's team; milestone belongs to the same project | `TaskService` |
| Task and employee status changes follow the allowed moves | Services (section 5) |
| Deliverable rating 1 to 5; comments required when changes are requested | Schema, service and database `CHECK` |
| Unique email, employee code, project code, ticket number | Service and unique index |
| System parameter value fits its type (`string`, `integer`, `boolean`, `json`) | `AdminService.validate_parameter_value` |
| Elevated access expiry is in the future | `AdminService.grant_elevated_access` |
| Report period end not before its start | `reports.validate_report_dates` |
| Audit page size at most 100 | `AuditLogFilter` |

# 9 Traceability: use case to objects

Each use case in the Use Cases document is realised by the classes below. The user-story and requirement ids of each use case are listed in that document.

| Use case | Backend objects | Frontend objects |
|---|---|---|
| UC-01 Sign in | AuthService, AuthRepository, SlidingWindowLimiter, security, deps, rbac, UserAccount, AuditLog | AuthProvider, session, ProtectedRoute, login pages |
| UC-02 Manage own profile and skills | ProfileService, ProfileRepository, EmployeeService.check_workload_access, Employee, EmployeeSkill, Skill, SkillChangeRequest | Profile and skill pages |
| UC-03 Set up and run a project | ProjectService, ProjectRepository, EmployeeService (workload), ClientPortalService.toggle_client_visibility, Project, ProjectAssignment, ProjectMilestone, Team | Project list, detail and milestone pages |
| UC-04 Create and assign a task | TaskService, TaskRepository, department service (team roster), Task, NotificationService | Team lead task workspace, create and reassign dialogs |
| UC-05 Work on a task | TaskProgressService, TaskCommentService, TaskService.get_task, Task, TaskComment | My tasks, task drawer, progress dialog |
| UC-06 Submit and review a task | TaskSubmissionService, TaskReviewService, TaskService, files, Task, TaskSubmission, StoredFile | Submit dialog, review queue, review decision dialog |
| UC-07 Monitor overdue work and risk | OverdueService, ProjectRiskService, jobs router, Task, ProjectMilestone | Overdue view, PM risk dashboard |
| UC-08 Apply for leave | LeaveService, LeaveRepository, LeaveType, LeaveRequest, scope | Leave dashboard, apply dialog |
| UC-09 Review leave and reallocate work | LeaveReviewService, LeaveReallocationService, LeaveService.get_leave_conflicts, LeaveRepository, Task | Leave triage page, conflict drawer |
| UC-10 Manage the organization | EmployeeService, department service, LeavePolicyService, Employee, Department, Team, TeamMember, LeaveType | HR employee, team and leave-policy pages |
| UC-11 Raise and resolve an IT ticket | SupportTicketService, SupportTicketRepository, SupportTicket, TicketActivity | Support pages, triage queue |
| UC-12 Administer accounts and access | AdminService, AdminRepository, rbac, UserAccount, ElevatedAccessGrant, SystemParameter | User management and security pages |
| UC-13 Monitor security, audit and backups | AuditService, AuditRepository, AdminService (backup, alerts), AuditLog, SystemBackupLog | Audit log panel, backups panel, anomaly alerts |
| UC-14 Executive oversight and reports | ExecutiveService, ExecutiveRepository, ExecutiveReportService, reports, ExecutiveReport, StoredFile | Executive console, report generator |
| UC-15 Client portal | ClientPortalService, ClientPortalRepository, Client, Deliverable, DeliverableFeedback, Project | Client portal layout, project and deliverable pages |
| UC-16 Receive and act on notifications | NotificationService, Notification, notification_types | NotificationBell, notification center |

# Appendix A Glossary

| Term | Meaning |
|---|---|
| ORM | Object-relational mapping: Python classes mapped to tables (SQLAlchemy). |
| JWT | JSON Web Token: a signed token carrying the account id and token type. |
| TOTP | Time-based one-time password used for administrator multi-factor sign-in. |
| RBAC | Role-based access control: what a role may call. |
| Scope | The records a role may reach inside the allowed calls. |
| Soft delete | Marking a row inactive or deleted instead of removing it. |
| Single flight | Only one token refresh runs at a time; other requests wait for its result. |
| Savepoint | A nested transaction. An audit write uses one so that a failure does not damage the main transaction. |
