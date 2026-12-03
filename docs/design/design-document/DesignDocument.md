# WorkSphere — Design Document

## 1. Introduction

This document gives the UML design of WorkSphere: class diagrams for the domain and the services, sequence diagrams for the main interactions, activity diagrams for the main workflows, and state diagrams for every object that has a lifecycle. The class names, attributes, operations and states are taken from the code (`backend/app/models` and `backend/app/features`).

| Diagram type | What it shows | Section |
| --- | --- | --- |
| Class diagrams | Domain entities, their attributes and relationships; the service layer | 2 |
| Sequence diagrams | How the browser, routers, services and database work together for one use case | 3 |
| Activity diagrams | The steps and decisions of a business workflow | 4 |
| State diagrams | The allowed status changes of an entity | 5 |

The requirements, use cases and user stories referred to are in [FR_NFR.md](../../requirements/FR_NFR.md), [UseCases.md](../../requirements/UseCases.md) and [UserStories.md](../../requirements/UserStories.md).

## 2. Class diagrams

### 2.1 Accounts, people and organisation

Every person who signs in has one `UserAccount` with one role (`UserType`). Internal staff also have an `Employee` record; external customers have a `Client` record.

```mermaid
classDiagram
    class UserAccount {
        +UUID account_id
        +String email
        +String password_hash
        +UserType user_type
        +Boolean is_active
        +Boolean is_mfa_enabled
        +Integer failed_login_count
        +DateTime locked_until
        +DateTime last_login_at
    }
    class UserType {
        <<enumeration>>
        EMPLOYEE
        TEAM_LEAD
        PM
        HR
        CLIENT
        ADMIN
        IT_SUPPORT
        SYSTEM_ADMIN
        MNC_EXECUTIVE
    }
    class Employee {
        +Integer emp_id
        +String emp_code
        +String full_name
        +String email
        +String designation
        +Date date_of_joining
        +CommonStatus status
    }
    class Client {
        +Integer client_id
        +String company_name
        +String contact_person
        +String email
        +CommonStatus status
    }
    class Department {
        +Integer dept_id
        +String name
        +String description
    }
    class Team {
        +Integer team_id
        +String name
        +TeamStatus status
    }
    class TeamMember {
        +Integer team_member_id
        +Date joined_on
    }
    class Skill {
        +Integer skill_id
        +String name
    }
    class EmployeeSkill {
        +SkillProficiency proficiency
    }
    class SkillChangeRequest {
        +SkillChangeAction action
        +SkillChangeStatus status
    }
    UserAccount --> UserType
    UserAccount "1" -- "0..1" Employee : is
    UserAccount "1" -- "0..1" Client : is
    Department "1" -- "*" Employee : employs
    Department "1" -- "*" Team : owns
    Team "1" -- "*" TeamMember
    Employee "1" -- "*" TeamMember
    Employee "1" -- "*" Team : leads
    Employee "1" -- "*" EmployeeSkill
    Skill "1" -- "*" EmployeeSkill
    Employee "1" -- "*" SkillChangeRequest : proposes
```

### 2.2 Projects, tasks and the client portal

```mermaid
classDiagram
    class Project {
        +Integer project_id
        +String project_code
        +String name
        +Date start_date
        +Date end_date
        +PriorityLevel priority
        +ProjectStatus status
    }
    class ProjectManager {
        +Integer pm_id
    }
    class ProjectAssignment {
        +String role_in_project
        +Date assigned_on
        +Date released_on
    }
    class ProjectMilestone {
        +Integer id
        +String title
        +Date target_date
        +DateTime completed_at
        +MilestoneStatus status
    }
    class Task {
        +Integer task_id
        +String title
        +PriorityLevel priority
        +TaskStatus status
        +Integer progress_pct
        +String blocker_reason
        +Date due_date
        +Integer rejection_count
        +String rejection_feedback
        +DateTime completed_at
        +DateTime overdue_notified_at
    }
    class TaskSubmission {
        +Integer submission_id
        +String remarks
        +String file_name
        +Integer file_size_bytes
        +DateTime submitted_at
    }
    class TaskComment {
        +Integer comment_id
        +String content
        +DateTime created_at
    }
    class Deliverable {
        +Integer deliverable_id
        +String title
        +Integer version
        +DeliverableStatus status
    }
    class DeliverableFeedback {
        +FeedbackDecision decision
        +String comments
        +Integer rating
    }
    class StoredFile {
        +Integer file_id
        +String filename
        +String content_type
        +Integer size_bytes
        +String sha256
        +Bytes data
    }
    Client "1" -- "*" Project : owns
    ProjectManager "1" -- "*" Project : manages
    Project "1" -- "*" ProjectAssignment : staffs
    Employee "1" -- "*" ProjectAssignment
    Project "1" -- "*" ProjectMilestone
    Project "1" -- "*" Team
    Project "1" -- "*" Task
    ProjectMilestone "1" -- "*" Task : groups
    Team "1" -- "*" Task
    Employee "1" -- "*" Task : assigned to
    Task "1" -- "*" TaskSubmission
    Task "1" -- "*" TaskComment
    TaskSubmission --> StoredFile : file
    Project "1" -- "*" Deliverable : shares
    Deliverable "1" -- "*" DeliverableFeedback
```

### 2.3 Leave, support, notifications and security

```mermaid
classDiagram
    direction LR
    class LeaveType {
        +Integer leave_type_id
        +String name
        +Integer yearly_quota
        +Boolean is_paid
        +Boolean is_active
    }
    class LeaveRequest {
        +Integer leave_id
        +Date start_date
        +Date end_date
        +Integer total_days
        +String reason
        +LeaveStatus status
        +DateTime reviewed_at
        +String review_remarks
    }
    class SupportTicket {
        +Integer id
        +String ticket_number
        +String subject
        +String category
        +String priority
        +String status
        +String escalation_reason
        +DateTime resolved_at
    }
    class TicketActivity {
        +String action
        +String note
        +String old_status
        +String new_status
    }
    class Notification {
        +String type
        +String title
        +String message
        +String link
        +Boolean is_read
    }
    class AuditLog {
        +Integer log_id
        +AuditAction action
        +String entity_name
        +String entity_ref_id
        +String old_value
        +String new_value
        +String ip_address
    }
    class ElevatedAccessGrant {
        +DateTime expires_at
    }
    class SystemParameter {
        +String key
        +String value
    }
    class SystemBackupLog {
        +String status
    }
    class ExecutiveReport {
        +ReportFormat report_format
    }
    Employee "1" -- "*" LeaveRequest : applies
    LeaveType "1" -- "*" LeaveRequest
    UserAccount "1" -- "*" LeaveRequest : reviews
    UserAccount "1" -- "*" SupportTicket : reports
    UserAccount "1" -- "*" SupportTicket : assigned
    SupportTicket "1" -- "*" TicketActivity
    UserAccount "1" -- "*" Notification : receives
    UserAccount "1" -- "*" AuditLog : actor
    UserAccount "1" -- "*" ElevatedAccessGrant
    ExecutiveReport --> StoredFile : file
```

### 2.4 Service layer

Each feature has a router (HTTP), a service (business rules) and, for most features, a repository (queries). Services call two shared helpers: `NotificationService` and `write_audit_log`. Both join the caller's transaction, so a change, its notification and its audit row are committed together.

```mermaid
classDiagram
    direction LR
    class AuthService {
        +authenticate_user()
        +complete_mfa_login()
        +setup_mfa()
        +verify_and_enable_mfa()
        +refresh_access_token()
        +change_password()
    }
    class TaskService {
        +create_task()
        +assign_task()
        +reassign_task()
        +resubmit_task()
        +list_my_tasks()
    }
    class TaskProgressService {
        +update_progress()
    }
    class TaskSubmissionService {
        +submit_task()
        +download_submission_file()
    }
    class TaskReviewService {
        +review_task()
    }
    class OverdueService {
        +list_overdue()
        +run_sweep()
    }
    class LeaveService {
        +submit_leave_request()
        +cancel_leave_request()
        +get_employee_leave_balances()
        +get_leave_conflicts()
    }
    class LeaveReviewService {
        +list_pending_requests()
        +approve()
        +reject()
    }
    class LeaveReallocationService {
        +validate_batch()
        +reallocate_tasks()
    }
    class ProjectService {
        +create_project()
        +update_project_status()
        +assign_employee()
        +create_team()
        +create_milestone()
    }
    class ProjectRiskService {
        +get_dashboard()
        +get_risks()
        +get_team_workload()
    }
    class ClientPortalService {
        +get_client_projects()
        +publish_deliverable()
        +submit_deliverable_feedback()
        +generate_project_report_pdf()
    }
    class AdminService {
        +create_account()
        +update_role()
        +unlock_account()
        +grant_elevated_access()
        +update_system_parameter()
    }
    class ExecutiveService {
        +get_dashboard_overview()
        +get_department_drilldown()
    }
    class ExecutiveReportService {
        +generate_report()
        +download_report()
    }
    class NotificationService {
        +create_notification()
        +list_my_notifications()
        +mark_as_read()
    }
    class AuditWriter {
        <<module core.audit>>
        +write_audit_log()
    }
    TaskService ..> NotificationService
    TaskSubmissionService ..> NotificationService
    TaskReviewService ..> NotificationService
    OverdueService ..> NotificationService
    LeaveService ..> NotificationService
    LeaveReviewService ..> NotificationService
    LeaveReallocationService ..> TaskService
    ClientPortalService ..> NotificationService
    AdminService ..> NotificationService
    TaskService ..> AuditWriter
    TaskReviewService ..> AuditWriter
    LeaveReviewService ..> AuditWriter
    ProjectService ..> AuditWriter
    AdminService ..> AuditWriter
    AuthService ..> AuditWriter
```

## 3. Sequence diagrams

### 3.1 Sign in with lockout and MFA (UC-01)

```mermaid
sequenceDiagram
    actor U as User
    participant UI as React app
    participant R as Auth router
    participant S as AuthService
    participant DB as Database
    U->>UI: email and password
    UI->>R: POST /api/v1/auth/login
    R->>S: authenticate_user()
    S->>DB: find account by email
    alt account locked
        S-->>UI: 423 Locked
    else wrong password
        S->>DB: failed_login_count + 1, lock for 15 min at 5 failures in 15 min
        S->>DB: audit row (failed login)
        S-->>UI: 401 Invalid credentials
    else inactive account
        S-->>UI: 403 Account inactive
    else MFA enabled
        S->>DB: reset failed_login_count
        S-->>UI: mfa_required + short-lived MFA token
        U->>UI: 6-digit TOTP code
        UI->>R: POST /api/v1/auth/mfa/login
        R->>S: complete_mfa_login()
        S-->>UI: access token + refresh cookie
    else success
        S->>DB: reset failed_login_count, set last_login_at, audit LOGIN
        S-->>UI: access token (body) + refresh token (HttpOnly cookie)
    end
    UI-->>U: role home page
```

### 3.2 Create and assign a task (UC-04)

```mermaid
sequenceDiagram
    actor TL as Team Lead
    participant UI as React app
    participant R as Tasks router
    participant S as TaskService
    participant N as NotificationService
    participant DB as Database
    TL->>UI: fill task form (title, priority, due date, assignee)
    UI->>R: POST /api/v1/tasks
    R->>R: require_role(TEAM_LEAD, PM, ADMIN)
    R->>S: create_task()
    S->>DB: check project, team, milestone and assignee belong together
    S->>DB: insert Task (status TODO, progress 0, rejection_count 0)
    S->>N: create_notification(assignee, TASK_ASSIGNED)
    S->>DB: audit row CREATE task
    S->>DB: commit
    S-->>R: task
    R-->>UI: 201 Created
    UI-->>TL: task shown on the team board
```

### 3.3 Submit, review and approve or reject a task (UC-06)

```mermaid
sequenceDiagram
    actor E as Employee
    actor TL as Team Lead
    participant Sub as TaskSubmissionService
    participant Rev as TaskReviewService
    participant N as NotificationService
    participant DB as Database
    E->>Sub: submit_task(file, remarks)
    Sub->>DB: task must be IN_PROGRESS, file type allowed, at most 5 MB
    Sub->>DB: store file, insert TaskSubmission, status IN_REVIEW
    Sub->>N: notify Team Lead (TASK_SUBMITTED)
    TL->>Rev: review_task(decision)
    Rev->>DB: task must be IN_REVIEW
    alt approve
        Rev->>DB: status DONE, completed_at = now
        Rev->>DB: complete milestone if all its tasks are DONE
        Rev->>N: notify employee (TASK_APPROVED)
    else reject with feedback
        Rev->>DB: status REJECTED, rejection_count + 1, save feedback
        Rev->>N: notify employee (TASK_REJECTED)
    end
    Rev->>DB: audit row, commit
```

### 3.4 Apply for leave, approve it and reallocate work (UC-08, UC-09)

```mermaid
sequenceDiagram
    actor E as Employee
    actor TL as Team Lead
    participant L as LeaveService
    participant LR as LeaveReviewService
    participant RA as LeaveReallocationService
    participant N as NotificationService
    participant DB as Database
    E->>L: submit_leave_request(type, dates, reason)
    L->>DB: validate dates, working days, overlap, yearly balance
    L->>DB: insert LeaveRequest (PENDING)
    L->>N: notify Team Lead and PM (LEAVE_REQUESTED)
    TL->>L: get_leave_conflicts()
    L-->>TL: team members away and tasks due in the period
    TL->>LR: approve(remarks)
    LR->>DB: re-check balance, status APPROVED, reviewed_at
    LR->>N: notify employee (LEAVE_APPROVED) and staffing PMs (STAFF_LEAVE_APPROVED)
    TL->>RA: reallocate_tasks(moves and deadline changes)
    RA->>DB: validate the batch, reassign tasks or extend due dates
    RA->>N: TASK_REASSIGNED / TASK_DEADLINE_EXTENDED
    RA->>DB: audit rows, commit
```

### 3.5 Raise, escalate and resolve an IT ticket (UC-11)

```mermaid
sequenceDiagram
    actor E as Employee
    actor IT as IT Support
    actor SA as System Admin
    participant S as Support service
    participant N as NotificationService
    participant DB as Database
    E->>S: create_ticket(subject, category, priority)
    S->>DB: insert ticket (open), ticket number, activity row
    IT->>S: assign_ticket()
    S->>DB: status in_progress, activity row
    S->>N: notify reporter
    alt IT can fix it
        IT->>S: update_ticket_status(resolved, resolution note)
        S->>DB: status resolved, resolved_at
        S->>N: notify reporter (resolved)
    else needs a system administrator
        IT->>S: escalate_ticket(reason)
        S->>DB: status escalated, escalation_reason
        S->>N: notify System Admins
        SA->>S: update_ticket_status(resolved)
        S->>N: notify reporter (resolved)
    end
```

### 3.6 Scheduled overdue sweep (UC-07)

```mermaid
sequenceDiagram
    participant GH as GitHub Actions (every 3 hours)
    participant J as Jobs router
    participant O as OverdueService
    participant N as NotificationService
    participant DB as Database
    GH->>J: POST /api/v1/internal/jobs/overdue-sweep + X-Job-Token
    J->>J: compare token (404 if not configured, 401 if wrong)
    J->>O: run_sweep(today)
    O->>DB: tasks past due, not DONE, project not CANCELLED, not yet notified
    loop each overdue task
        O->>N: Team Lead TASK_OVERDUE, assignee TASK_DEADLINE_MISSED
        O->>DB: set overdue_notified_at
    end
    O->>DB: one audit row for the sweep, commit
    J-->>GH: number of tasks notified
```

### 3.7 Client reviews a deliverable (UC-15)

```mermaid
sequenceDiagram
    actor PM as Project Manager
    actor C as Client
    participant CP as ClientPortalService
    participant N as NotificationService
    participant DB as Database
    PM->>CP: publish_deliverable(project, title, file)
    CP->>DB: insert Deliverable (SUBMITTED)
    CP->>N: notify client (DELIVERABLE_SHARED)
    C->>CP: get_client_projects()
    CP->>DB: only projects owned by this client
    C->>CP: submit_deliverable_feedback(decision, comments, rating)
    CP->>DB: insert DeliverableFeedback
    CP->>DB: status ACCEPTED or CHANGES_REQUESTED, audit row
    CP->>N: notify PM (feedback)
```

### 3.8 Executive report (UC-14)

```mermaid
sequenceDiagram
    actor X as Executive
    participant UI as React app
    participant ES as ExecutiveService
    participant RS as ExecutiveReportService
    participant DB as Database
    X->>UI: open executive console
    UI->>ES: get_dashboard_overview()
    ES->>DB: project counts, delayed projects, task KPIs, department totals
    ES-->>UI: KPIs
    X->>UI: drill into a department
    UI->>ES: get_department_drilldown(dept)
    X->>UI: generate report (PDF or CSV, period)
    UI->>RS: generate_report()
    RS->>DB: collect data, build file, save StoredFile and ExecutiveReport
    RS-->>UI: report record
    UI->>RS: download_report()
    RS-->>X: file
```

## 4. Activity diagrams

### 4.1 Sign in

```mermaid
flowchart TD
    A([Start]) --> B[Enter email and password]
    B --> C{Too many attempts from this address?}
    C -- yes --> C1[429 Try again later] --> Z([End])
    C -- no --> D{Account locked?}
    D -- yes --> D1[423 Locked until time shown] --> Z
    D -- no --> E{Password correct?}
    E -- no --> E1[Count the failure; lock for 15 min after 5 in 15 min] --> E2[401 Invalid credentials] --> Z
    E -- yes --> F{Account active?}
    F -- no --> F1[403 Account inactive] --> Z
    F -- yes --> G{MFA enabled?}
    G -- yes --> H[Enter 6-digit TOTP code] --> I{Code valid?}
    I -- no --> H
    I -- yes --> J[Issue access token and refresh cookie]
    G -- no --> K{Admin and MFA policy on?}
    K -- yes --> L[Set up MFA first] --> H
    K -- no --> J
    J --> M[Open role home page] --> Z
```

### 4.2 Task workflow

```mermaid
flowchart TD
    A([Start]) --> B[Team Lead creates task and assigns employee]
    B --> C[Task is TODO; employee notified]
    C --> D[Employee works and updates progress]
    D --> E{Blocked?}
    E -- yes --> E1[Mark BLOCKED with reason; Team Lead notified] --> E2[Blocker cleared] --> D
    E -- no --> F{Work finished?}
    F -- no --> D
    F -- yes --> G[Submit work with file]
    G --> H[Task is IN_REVIEW; Team Lead notified]
    H --> I{Team Lead decision}
    I -- approve --> J[Task DONE]
    J --> K{All milestone tasks done?}
    K -- yes --> K1[Milestone completed] --> Z([End])
    K -- no --> Z
    I -- reject --> L[Task REJECTED with feedback; rejection count + 1]
    L --> M{Rejections reach threshold?}
    M -- yes --> M1[Shown on PM risk dashboard] --> N
    M -- no --> N[Employee revises and resubmits]
    N --> H
```

### 4.3 Leave application and review

```mermaid
flowchart TD
    A([Start]) --> B[Employee picks leave type, dates and reason]
    B --> C{End before start, start in the past, or dates across two years?}
    C -- yes --> C1[400 Rejected] --> Z([End])
    C -- no --> D[Count working days Mon to Fri]
    D --> E{Overlaps another pending or approved leave?}
    E -- yes --> E1[409 Conflict] --> Z
    E -- no --> F{Enough yearly balance?}
    F -- no --> F1[400 Insufficient balance] --> Z
    F -- yes --> G[Request saved as PENDING; Team Lead and PM notified]
    G --> H{Employee cancels before review?}
    H -- yes --> H1[CANCELLED] --> Z
    H -- no --> I[Reviewer checks conflicts]
    I --> J{Decision}
    J -- reject --> J1[REJECTED; employee notified] --> Z
    J -- approve --> K[APPROVED; employee and PMs notified]
    K --> L{Tasks due during the leave?}
    L -- yes --> L1[Reassign tasks or extend deadlines] --> Z
    L -- no --> Z
```

### 4.4 IT support ticket

```mermaid
flowchart TD
    A([Start]) --> B[Employee raises ticket]
    B --> C[Ticket open in IT queue]
    C --> D[IT Support assigns it]
    D --> E[in_progress]
    E --> F{Can IT Support fix it?}
    F -- yes --> G[Resolve with note]
    F -- no --> H[Escalate with reason; System Admins notified]
    H --> I[System Admin works it] --> G
    G --> J[resolved; reporter notified]
    J --> K{Reporter satisfied?}
    K -- no --> K1[Reporter reopens] --> C
    K -- yes --> L[IT closes ticket] --> Z([End])
```

### 4.5 Deliverable review by the client

```mermaid
flowchart TD
    A([Start]) --> B[PM publishes deliverable for the project]
    B --> C[Client notified]
    C --> D[Client opens own project and reviews it]
    D --> E{Acceptable?}
    E -- yes --> F[ACCEPTED with optional rating]
    E -- no --> G[CHANGES_REQUESTED with comments]
    F --> H[PM notified] --> Z([End])
    G --> I[PM notified; team prepares a new version] --> B
```

## 5. State diagrams

### 5.1 Task

```mermaid
stateDiagram-v2
    [*] --> TODO : Team Lead creates
    TODO --> IN_PROGRESS : progress updated
    TODO --> BLOCKED : blocker reported
    IN_PROGRESS --> BLOCKED : blocker reported
    BLOCKED --> IN_PROGRESS : blocker cleared
    IN_PROGRESS --> IN_REVIEW : employee submits
    IN_REVIEW --> DONE : reviewer approves
    IN_REVIEW --> REJECTED : reviewer rejects with feedback
    REJECTED --> IN_REVIEW : employee resubmits
    DONE --> [*]
```

Reassignment and deadline changes do not change the status. Submitting is refused unless the task is `IN_PROGRESS`, reviewing unless it is `IN_REVIEW`, and resubmitting unless it is `REJECTED`.

### 5.2 Project

```mermaid
stateDiagram-v2
    [*] --> PLANNED : PM creates
    PLANNED --> ACTIVE
    PLANNED --> CANCELLED
    ACTIVE --> ON_HOLD
    ACTIVE --> COMPLETED
    ACTIVE --> CANCELLED
    ON_HOLD --> ACTIVE
    ON_HOLD --> CANCELLED
    COMPLETED --> CANCELLED
    CANCELLED --> [*]
```

These are exactly the moves in `PROJECT_STATUS_TRANSITIONS`; any other move is refused.

### 5.3 Support ticket

```mermaid
stateDiagram-v2
    [*] --> open : employee raises
    open --> in_progress : IT assigns
    in_progress --> resolved : resolved with note
    resolved --> closed : IT closes
    resolved --> open : reporter reopens
    open --> escalated : IT escalates with reason
    in_progress --> escalated : IT escalates with reason
    escalated --> in_progress : System Admin
    escalated --> resolved : System Admin
    closed --> [*]
```

### 5.4 Leave request

```mermaid
stateDiagram-v2
    [*] --> PENDING : employee applies
    PENDING --> APPROVED : reviewer approves
    PENDING --> REJECTED : reviewer rejects
    PENDING --> CANCELLED : employee cancels
    APPROVED --> [*]
    REJECTED --> [*]
    CANCELLED --> [*]
```

### 5.5 User account

```mermaid
stateDiagram-v2
    [*] --> Active : admin creates account
    Active --> Locked : 5 failed sign-ins in 15 minutes
    Locked --> Active : 15 minutes pass or admin unlocks
    Active --> Inactive : admin deactivates
    Inactive --> Active : admin reactivates
    state Active {
        [*] --> PasswordOnly
        PasswordOnly --> MfaEnabled : TOTP set up and verified
    }
```

### 5.6 Deliverable, skill change request and milestone

```mermaid
stateDiagram-v2
    state Deliverable {
        [*] --> SUBMITTED : PM publishes
        SUBMITTED --> ACCEPTED : client accepts
        SUBMITTED --> CHANGES_REQUESTED : client asks for changes
    }
    state SkillChangeRequest {
        [*] --> PENDING : employee proposes
        PENDING --> APPROVED : HR or Team Lead
        PENDING --> REJECTED : HR or Team Lead
    }
    state Milestone {
        [*] --> pending : PM adds
        pending --> completed : PM completes or last task DONE
    }
```
