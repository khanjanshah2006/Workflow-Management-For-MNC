# WorkSphere — Sprint Details

WorkSphere was built in five sprints using Scrum. Sprint 1 followed the original plan in [EPICs_Grouped_into_Sprints.md](../../requirements/EPICs_Grouped_into_Sprints.md). After Sprint 1 the remaining backlog was grouped into nine business scenarios (S1–S9) and built over four more sprints, two or three scenarios at a time, so that the eleven team members could work in parallel. Every sprint had planning, daily stand-ups, a review and a retrospective, and its work was merged into the `develop` branch.

| Sprint | Name | Dates (2026) | User stories |
| --- | --- | --- | --- |
| 1 | Foundation and Security | 23 September – 15 October | 9 |
| 2 | Onboarding and Project Setup | 2 – 9 November | 17 |
| 3 | Task Lifecycle and Client Portal | 8 – 18 November | 18 |
| 4 | Leave, Risk and Executive Oversight | 18 – 23 November | 14 |
| 5 | Integration, Deployment and Testing | 22 November – 2 December | 10 |

The business scenarios and how they depend on each other:

```mermaid
graph LR
    S1["S1 Onboarding"] --> S2["S2 Project setup"]
    S1 --> S8["S8 IT support"]
    S1 --> S9["S9 Security operations"]
    S2 --> S3["S3 Task lifecycle"]
    S2 --> S6["S6 Client portal"]
    S3 --> S4["S4 Leave and reallocation"]
    S3 --> S5["S5 Overdue work and PM risk"]
    S3 --> S7["S7 Executive oversight"]
```

## Sprint 1 — Foundation and Security

| | |
| --- | --- |
| Dates | 23 September – 15 October 2026 |
| Sprint goal | Write the requirements, design the database, and build the secure base every later feature needs: login, role-based access, audit logging, employee and department records, projects and teams, and the frontend shell. |

### 1.1 What the sprint was about

The first sprint set up everything the later features stand on. We wrote the requirements and user stories, designed the database, and built the secure base of the system: sign-in with JWT tokens, role-based access on every endpoint, the audit trail, employee and department records, projects and teams, and the empty frontend shell with its layout, routing and theme.

### 1.2 User stories

| Story | Title | Part delivered in this sprint |
| --- | --- | --- |
| US-01 | User Login | Backend API |
| US-02 | Role-Based Access | Backend and frontend |
| US-03 | Employee Profile | Backend API |
| US-04 | Employee Records | Backend and frontend |
| US-05 | Department & Team Management | Departments |
| US-29 | User and Role Administration | Backend and frontend |
| US-30 | Audit System Activities | Backend and frontend |
| US-43 | Manage User Accounts | Backend API |
| US-44 | Assign & Revoke Roles | Backend and frontend |

### 1.3 What was built

Users can sign in and receive an access token; every API endpoint checks the caller's role; every change is written to the audit log; HR can create and search employee records and departments; administrators can manage user accounts and roles; projects and teams can be created through the API. The login screen and a few security stories (MFA, team roster, account unlock, backups) were carried into later sprints.

### 1.4 Sequence diagram — sign in and call a protected endpoint (US-01, US-02, US-30)

```mermaid
sequenceDiagram
    actor U as User
    participant FE as React app
    participant AR as Auth router<br/>/api/v1/auth
    participant AS as AuthService
    participant SEC as security.py
    participant DB as Database
    participant RB as require_roles (RBAC)
    participant AU as Audit log

    U->>FE: Enter email and password
    FE->>AR: POST /login {email, password}
    AR->>AS: authenticate_user(email, password)
    AS->>DB: find UserAccount by email
    DB-->>AS: account (password_hash, user_type, is_active)
    AS->>SEC: verify_password(password, password_hash)
    alt wrong password or inactive account
        SEC-->>AS: false
        AS-->>AR: 401 Invalid credentials
        AR-->>FE: 401
        FE-->>U: Show error, stay on sign-in
    else valid
        SEC-->>AS: true
        AS->>SEC: create_access_token(), create_refresh_token()
        AS->>DB: update last_login_at
        AS->>AU: write_audit_log(LOGIN)
        AS-->>AR: tokens + user_type
        AR-->>FE: 200 access token, refresh cookie (HttpOnly)
        FE-->>U: Open home page for the role
    end

    U->>FE: Open an admin page
    FE->>RB: GET /api/v1/admin/users (Bearer token)
    RB->>SEC: decode_token()
    alt role not allowed
        RB-->>FE: 403 Forbidden
    else role allowed
        RB->>DB: query user accounts
        DB-->>FE: 200 list of accounts
    end
```

### 1.5 Class diagram — Sprint 1 domain and services

```mermaid
classDiagram
    direction LR
    class UserAccount {
        +UUID account_id
        +String email
        +String password_hash
        +UserType user_type
        +bool is_active
        +DateTime last_login_at
    }
    class Employee {
        +int emp_id
        +String emp_code
        +String full_name
        +String email
        +String designation
        +Date date_of_joining
        +CommonStatus status
    }
    class Department {
        +int dept_id
        +String name
        +String description
    }
    class Project {
        +int project_id
        +String project_code
        +String name
        +Date start_date
        +Date end_date
        +PriorityLevel priority
        +ProjectStatus status
    }
    class Team {
        +int team_id
        +String name
        +TeamStatus status
    }
    class TeamMember {
        +int team_member_id
        +Date joined_on
    }
    class ProjectAssignment {
        +int assignment_id
        +String role_in_project
        +Date assigned_on
    }
    class Skill {
        +int skill_id
        +String name
        +String category
    }
    class EmployeeSkill {
        +SkillProficiency proficiency
        +int years_of_experience
    }
    class AuditLog {
        +int log_id
        +AuditAction action
        +String entity_name
        +String old_value
        +String new_value
        +String ip_address
    }
    class AuthService {
        +authenticate_user(email, password)
        +refresh_access_token(token)
        +get_me_info(account)
    }
    class AdminService {
        +list_accounts()
        +create_account(data)
        +update_status(id, active)
        +update_role(id, role)
    }
    class EmployeeService {
        +create_employee(data)
        +list_employees(filters)
        +get_employee(id)
    }
    class ProjectService {
        +create_project(data)
        +assign_employee(project, emp)
        +create_team(project, data)
        +add_team_member(team, emp)
    }
    class ProfileService {
        +get_my_profile(account)
        +update_my_profile(account, data)
        +get_my_skills(account)
    }

    UserAccount "1" -- "0..1" Employee : profile
    Department "1" -- "*" Employee : works in
    Project "1" -- "*" Team
    Team "1" -- "*" TeamMember
    Employee "1" -- "*" TeamMember
    Team "*" --> "0..1" Employee : lead
    Project "1" -- "*" ProjectAssignment
    Employee "1" -- "*" ProjectAssignment
    Employee "1" -- "*" EmployeeSkill
    Skill "1" -- "*" EmployeeSkill
    UserAccount "1" -- "*" AuditLog : actor
    AuthService ..> UserAccount
    AdminService ..> UserAccount
    AdminService ..> AuditLog
    EmployeeService ..> Employee
    ProjectService ..> Project
    ProjectService ..> Team
    ProfileService ..> EmployeeSkill
```

## Sprint 2 — Onboarding and Project Setup

| | |
| --- | --- |
| Dates | 2 – 9 November 2026 |
| Sprint goal | Finish onboarding (S1), build project setup (S2: milestones, workload, status, notifications), and start the two independent scenarios, IT Support (S8) and Security Operations (S9). |

### 2.1 What the sprint was about

After Sprint 1 the remaining backlog was grouped into nine business scenarios so that several could be built at once. Sprint 2 finished onboarding, built project set-up, and started the two scenarios that do not depend on tasks: IT support and security operations.

### 2.2 User stories

| Story | Title | Part delivered in this sprint |
| --- | --- | --- |
| US-01 | User Login | Frontend screens |
| US-03 | Employee Profile | Frontend screens |
| US-06 | Create Project | Backend and frontend |
| US-07 | Manage Project Team | Backend and frontend |
| US-08 | Project Milestones | Backend and frontend |
| US-19 | Task and Workflow Notifications | Notification service |
| US-26 | Report Technical Issue | Backend and frontend |
| US-27 | Manage Support Ticket | Backend API |
| US-28 | Escalate Technical Issue | Backend and frontend |
| US-31 | Multi-Factor Authentication for Admin Access | Backend and frontend |
| US-36 | Update Project Status | Backend and frontend |
| US-37 | View Team Members & Team Tasks | Backend and frontend |
| US-39 | Cross-Project Workload View | Backend and frontend |
| US-43 | Manage User Accounts | Frontend screens |
| US-45 | Time-Bound Elevated Access | Backend and frontend |
| US-46 | Configure System-Wide Parameters | Backend and frontend |
| US-47 | Search & Export Audit Logs | Backend and frontend |

### 2.3 What was built

A PM can create a project, add milestones, move it through its status lifecycle (Planned, Active, On hold, Completed, Cancelled), see each employee's workload across projects and staff the team. Every user has a notification bell. Employees can raise IT tickets and IT Support can work and escalate them. Administrators have searchable, exportable audit logs, TOTP multi-factor authentication, system parameters and time-bound elevated access. The login page and admin user management screens were completed.

### 2.4 Sequence diagram — raise an IT ticket and escalate it (US-26, US-27, US-28)

```mermaid
sequenceDiagram
    actor E as Employee
    actor IT as IT Support
    actor SA as System Admin
    participant FE as React app
    participant R as Support router<br/>/api/v1/support
    participant S as SupportTicketService
    participant DB as Database
    participant N as NotificationService
    participant AU as Audit log

    E->>FE: Fill subject, description, category, priority
    FE->>R: POST /tickets
    R->>S: create_ticket(payload, user)
    S->>S: generate_ticket_number()
    S->>DB: insert SupportTicket (status open)
    S->>DB: insert TicketActivity (CREATED)
    S->>N: create_notification(TICKET_CREATED) for each IT Support user
    S->>AU: write_audit_log(CREATE, SUPPORT_TICKET)
    R-->>FE: 201 ticket number
    FE-->>E: Show the new ticket number

    IT->>FE: Open triage queue, pick ticket
    FE->>R: PUT /tickets/{id}/assign
    R->>S: assign_ticket(id, assignee)
    S->>DB: set assigned_to, status in_progress, TicketActivity (ASSIGNED)

    IT->>FE: Cannot fix, escalate with reason
    FE->>R: PUT /tickets/{id}/escalate {reason}
    R->>S: escalate_ticket(id, reason, actor)
    alt status not open or in_progress
        S-->>R: 400 Cannot escalate
    else allowed
        S->>DB: status escalated, save escalation_reason
        S->>DB: insert TicketActivity (ESCALATED)
        S->>N: create_notification(TICKET_ESCALATED) for each System Admin
        S->>AU: write_audit_log(UPDATE, SUPPORT_TICKET)
        R-->>FE: 200 updated ticket
        N-->>SA: Notification bell shows the escalated ticket
    end
```

### 2.5 Class diagram — project setup, notifications, IT support and security

```mermaid
classDiagram
    direction LR
    class Project {
        +int project_id
        +String project_code
        +String name
        +ProjectStatus status
        +PriorityLevel priority
    }
    class ProjectMilestone {
        +int id
        +String title
        +Date target_date
        +MilestoneStatus status
        +DateTime completed_at
        +bool is_deleted
    }
    class ProjectAssignment {
        +String role_in_project
        +Date assigned_on
        +Date released_on
    }
    class Employee {
        +int emp_id
        +String full_name
        +String designation
    }
    class Notification {
        +UUID id
        +String type
        +String title
        +String message
        +String link
        +bool is_read
    }
    class UserAccount {
        +UUID account_id
        +String email
        +UserType user_type
        +String mfa_secret
        +bool is_mfa_enabled
    }
    class SupportTicket {
        +int id
        +String ticket_number
        +String subject
        +String category
        +String priority
        +String status
        +String escalation_reason
    }
    class TicketActivity {
        +int id
        +String action
        +String note
        +String old_status
        +String new_status
    }
    class SystemParameter {
        +String key
        +String value
        +String value_type
    }
    class ElevatedAccessGrant {
        +int id
        +String granted_role
        +DateTime expires_at
        +DateTime revoked_at
        +String reason
    }
    class AuditLog {
        +AuditAction action
        +String entity_name
    }
    class ProjectService {
        +update_project_status(id, status)
        +create_milestone(project, data)
        +update_milestone(id, data)
        +get_eligible_employees(project)
        +assign_employee(project, emp)
    }
    class EmployeeService {
        +get_employee_workload(emp)
    }
    class NotificationService {
        +create_notification(user, type, title, message)
        +list_my_notifications(user)
        +get_unread_count(user)
        +mark_as_read(id)
        +mark_all_as_read(user)
    }
    class SupportTicketService {
        +create_ticket(payload, user)
        +assign_ticket(id, assignee)
        +add_ticket_note(id, note)
        +escalate_ticket(id, reason, actor)
    }
    class AuthService {
        +setup_mfa(account)
        +verify_and_enable_mfa(account, code)
        +complete_mfa_login(token, code)
    }
    class AuditService {
        +get_audit_logs(filters)
        +export_audit_logs_csv(filters)
    }
    class AdminService {
        +update_system_parameter(key, value)
        +grant_elevated_access(user, role, expires)
        +revoke_elevated_grant(id)
    }

    Project "1" -- "*" ProjectMilestone
    Project "1" -- "*" ProjectAssignment
    Employee "1" -- "*" ProjectAssignment
    UserAccount "1" -- "*" Notification : receives
    UserAccount "1" -- "*" SupportTicket : reports
    UserAccount "0..1" -- "*" SupportTicket : assigned
    SupportTicket "1" *-- "*" TicketActivity
    UserAccount "1" -- "*" ElevatedAccessGrant
    UserAccount "0..1" -- "*" SystemParameter : updated_by
    ProjectService ..> ProjectMilestone
    ProjectService ..> NotificationService
    EmployeeService ..> ProjectAssignment
    SupportTicketService ..> SupportTicket
    SupportTicketService ..> NotificationService
    AuthService ..> UserAccount
    AuditService ..> AuditLog
    AdminService ..> SystemParameter
    AdminService ..> ElevatedAccessGrant
```

## Sprint 3 — Task Lifecycle and Client Portal

| | |
| --- | --- |
| Dates | 8 – 18 November 2026 |
| Sprint goal | Build the full task lifecycle (S3: assign → work → submit → review → approve or reject → resubmit), the client portal backend (S6), and finish IT Support (S8) and Security Operations (S9). |

### 3.1 What the sprint was about

This sprint built the heart of the system, the full task lifecycle: assign, work, submit, review, approve or reject, and resubmit. In parallel it built the client portal and finished IT support and security operations.

### 3.2 User stories

| Story | Title | Part delivered in this sprint |
| --- | --- | --- |
| US-09 | Create and Assign Task | Backend and frontend |
| US-10 | Update Task Progress | Backend and frontend |
| US-11 | Submit Completed Task | Backend and frontend |
| US-12 | Review Task | Backend and frontend |
| US-13 | Revise and Resubmit Task | Backend and frontend |
| US-14 | Reassign Task | Reassign |
| US-20 | Secure Client Portal | Backend and frontend |
| US-21 | View Project Progress | Backend and frontend |
| US-22 | Review Deliverables | Backend and frontend |
| US-27 | Manage Support Ticket | Frontend screens |
| US-32 | View Task Details | Backend and frontend |
| US-33 | Comment on Task | Backend and frontend |
| US-41 | Export Client Reports | Backend and frontend |
| US-42 | Toggle Client-Visible Team Role Info | Backend and frontend |
| US-45 | Time-Bound Elevated Access | Frontend screens |
| US-46 | Configure System-Wide Parameters | Frontend screens |
| US-49 | Real-Time Anomaly Alerts | Frontend screens |
| US-49 | Real-Time Anomaly Alerts | Backend and frontend |
| US-50 | Backup & Recovery Management | Backups and restore |

### 3.3 What was built

A Team Lead creates and assigns a task; the employee updates progress or marks it blocked, comments on it and submits work with an attachment; the Team Lead approves it (a milestone completes when all its tasks are done) or rejects it with mandatory feedback, and the employee resubmits. Tasks can be reassigned. Clients can sign in, see only their own projects, review and sign off deliverables and download a PDF progress report. IT Support has a triage console; administrators can run backups and see anomaly alerts.

### 3.4 Sequence diagram — submit, reject, resubmit and approve a task (US-11, US-12, US-13)

```mermaid
sequenceDiagram
    actor E as Employee
    actor TL as Team Lead
    participant FE as React app
    participant R as Tasks router<br/>/api/v1/tasks
    participant SS as TaskSubmissionService
    participant RS as TaskReviewService
    participant TS as TaskService
    participant F as files.py
    participant DB as Database
    participant N as NotificationService
    participant AU as Audit log

    E->>FE: Attach file, write remarks, Submit
    FE->>R: POST /{id}/submit (multipart)
    R->>SS: submit_task(id, remarks, file, user)
    SS->>SS: check owner and status == IN_PROGRESS
    SS->>F: save_file() (file type and size checked)
    SS->>DB: insert TaskSubmission, status IN_REVIEW
    SS->>N: notify Team Lead
    SS->>AU: write_audit_log(UPDATE, TASK)
    R-->>FE: 200 task in review

    TL->>FE: Open Review Queue
    FE->>R: GET /review-queue
    R->>TS: get_review_queue(lead)
    TS-->>FE: tasks IN_REVIEW for the lead's teams

    TL->>FE: Reject with feedback (min 10 characters)
    FE->>R: PUT /{id}/review {decision REJECT, feedback}
    R->>RS: review_task(id, REJECT, feedback, lead)
    RS->>DB: status REJECTED, rejection_count + 1, save feedback
    RS->>N: notify employee with the feedback
    RS->>AU: write_audit_log

    E->>FE: Read feedback banner, fix work, Resubmit
    FE->>R: POST /{id}/resubmit
    R->>TS: resubmit_task(id, user)
    TS->>DB: status REJECTED to IN_REVIEW
    TS->>N: notify Team Lead

    TL->>FE: Approve
    FE->>R: PUT /{id}/review {decision APPROVE}
    R->>RS: review_task(id, APPROVE, lead)
    RS->>DB: status DONE, completed_at, progress 100
    opt all tasks of the milestone are DONE
        RS->>DB: milestone status COMPLETED
    end
    RS->>N: notify employee of approval
    RS->>AU: write_audit_log(UPDATE, TASK)
    R-->>FE: 200 approved
```

### 3.5 Class diagram — tasks and client portal

```mermaid
classDiagram
    direction LR
    class Task {
        +int task_id
        +String title
        +PriorityLevel priority
        +TaskStatus status
        +int progress_pct
        +String blocker_reason
        +Date due_date
        +int rejection_count
        +String rejection_feedback
        +DateTime completed_at
    }
    class TaskSubmission {
        +int submission_id
        +String remarks
        +String file_name
        +int file_size_bytes
        +DateTime submitted_at
    }
    class TaskComment {
        +int comment_id
        +String author_name
        +String author_role
        +String content
        +DateTime edited_at
    }
    class TaskStatus {
        <<enumeration>>
        TODO
        IN_PROGRESS
        IN_REVIEW
        DONE
        BLOCKED
        REJECTED
    }
    class Team {
        +int team_id
        +String name
    }
    class Employee {
        +int emp_id
        +String full_name
    }
    class Project {
        +int project_id
        +bool is_team_visible_to_client
    }
    class ProjectMilestone {
        +int id
        +MilestoneStatus status
    }
    class Client {
        +int client_id
        +String company_name
        +String contact_person
    }
    class Deliverable {
        +int deliverable_id
        +String title
        +String file_url
        +int version
        +DeliverableStatus status
    }
    class DeliverableFeedback {
        +int feedback_id
        +FeedbackDecision decision
        +String comments
        +int rating
    }
    class SystemBackupLog {
        +int backup_id
        +String backup_type
        +String status
        +long file_size_bytes
    }
    class TaskService {
        +create_task(data, lead)
        +assign_task(id, emp)
        +reassign_task(id, emp, reason)
        +get_review_queue(lead)
        +resubmit_task(id, user)
        +list_my_tasks(user)
    }
    class TaskProgressService {
        +update_progress(id, pct, status, blocker)
    }
    class TaskSubmissionService {
        +submit_task(id, remarks, file)
        +get_task_submissions(id)
        +download_submission_file(id, sub)
    }
    class TaskReviewService {
        +review_task(id, decision, feedback)
    }
    class TaskCommentService {
        +create_comment(task, content)
        +list_comments(task)
    }
    class ClientPortalService {
        +get_client_projects(client)
        +get_project_milestones(project)
        +publish_deliverable(project, data)
        +submit_deliverable_feedback(id, decision)
        +generate_project_report_pdf(project)
        +toggle_client_visibility(project)
    }

    Project "1" -- "*" Task
    Team "1" -- "*" Task
    ProjectMilestone "0..1" -- "*" Task
    Employee "0..1" -- "*" Task : assignee
    Task "1" *-- "*" TaskSubmission
    Task "1" *-- "*" TaskComment
    Task --> TaskStatus
    Client "1" -- "*" Project
    Project "1" -- "*" Deliverable
    Deliverable "1" *-- "*" DeliverableFeedback
    Client "1" -- "*" DeliverableFeedback : gives
    TaskService ..> Task
    TaskProgressService ..> Task
    TaskSubmissionService ..> TaskSubmission
    TaskReviewService ..> Task
    TaskReviewService ..> ProjectMilestone
    TaskCommentService ..> TaskComment
    ClientPortalService ..> Deliverable
    ClientPortalService ..> DeliverableFeedback
```

## Sprint 4 — Leave, Risk and Executive Oversight

| | |
| --- | --- |
| Dates | 18 – 23 November 2026 |
| Sprint goal | With tasks done, build the three scenarios that depend on them, in parallel: leave and work reallocation (S4), overdue escalation and the PM risk dashboard (S5), executive oversight (S7); and finish the client portal frontend (S6). |

### 4.1 What the sprint was about

With tasks in place, this sprint built the three scenarios that depend on them, side by side: leave and work reallocation, overdue escalation with the PM risk dashboard, and executive oversight. It also finished the client portal screens.

### 4.2 User stories

| Story | Title | Part delivered in this sprint |
| --- | --- | --- |
| US-14 | Reassign Task | Leave reallocation |
| US-15 | Monitor Overdue Work | Backend and frontend |
| US-16 | Submit Leave Request | Backend and frontend |
| US-17 | Check Leave Conflicts | Backend and frontend |
| US-18 | Manage Leave Policies | Backend and frontend |
| US-20 | Secure Client Portal | Frontend screens |
| US-21 | View Project Progress | Frontend screens |
| US-22 | Review Deliverables | Frontend screens |
| US-23 | Project Management Dashboard | Backend and frontend |
| US-24 | Executive Dashboard | Backend and frontend |
| US-25 | Management Reports | Backend and frontend |
| US-38 | Repeated Rejection Risk View | Backend and frontend |
| US-39 | Cross-Project Workload View | PM view |
| US-40 | Auto-Notify PM/TL on Leave Request | Backend and frontend |

### 4.3 What was built

Employees apply for leave with a live working-day count and balance check. Team Leads and PMs are notified automatically, see conflicts (team members away at the same time, tasks due in the period), approve or reject, and move the affected tasks or extend deadlines in one step. HR manages leave types and yearly quotas. Overdue tasks are found by a scheduled sweep and escalated; PMs see a risk dashboard with overdue work, repeatedly rejected tasks, at-risk milestones and team workload. Executives see company KPIs, drill down by department and generate PDF or CSV management reports.

### 4.4 Sequence diagram — apply for leave, approve it and reallocate work (US-16, US-17, US-40, US-14)

```mermaid
sequenceDiagram
    actor E as Employee
    actor TL as Team Lead
    participant FE as React app
    participant LR as Leave routers<br/>/api/v1/leave
    participant LS as LeaveService
    participant RV as LeaveReviewService
    participant RA as LeaveReallocationService
    participant DB as Database
    participant N as NotificationService
    participant AU as Audit log

    E->>FE: Pick type, dates, reason (10+ characters)
    FE->>LR: POST /requests
    LR->>LS: submit_leave_request(data, user)
    LS->>LS: validate_leave_application()<br/>dates, working days, overlap, balance
    alt invalid (overlap, past date, no balance)
        LS-->>FE: 400 / 409 with the reason
    else valid
        LS->>DB: insert LeaveRequest (PENDING)
        LS->>N: notify Team Leads and staffing PMs (LEAVE_REQUESTED)
        LS->>AU: write_audit_log(CREATE, LEAVE_REQUEST)
        LR-->>FE: 201 "Leave request submitted"
    end

    TL->>FE: Open leave triage
    FE->>LR: GET /requests/pending
    LR->>RV: list_pending_requests(lead)
    TL->>FE: Open request, view conflicts
    FE->>LR: GET /requests/{id}/conflicts
    LR->>LS: get_leave_conflicts(id)
    LS->>DB: overlapping team leave + tasks due in the period
    LS-->>FE: conflicts and affected tasks

    TL->>FE: Approve
    FE->>LR: PUT /requests/{id}/approve
    LR->>RV: approve(id, lead, remarks)
    RV->>DB: check quota: used + pending + requested days within yearly quota
    RV->>DB: status APPROVED, reviewed_by, reviewed_at
    RV->>N: notify employee (LEAVE_APPROVED) and staffing PMs (STAFF_LEAVE_APPROVED)
    RV->>AU: write_audit_log(APPROVE)

    TL->>FE: Move affected tasks to teammates, adjust due dates
    FE->>LR: POST /requests/{id}/reallocate-tasks
    LR->>RA: reallocate_tasks(id, batch, lead)
    RA->>RA: authorize_actor(), validate_batch()
    loop each task in the batch
        RA->>DB: change assigned_to and/or due_date
        RA->>N: notify new assignee (TASK_REASSIGNED / TASK_DEADLINE_EXTENDED)
        RA->>AU: write_audit_log(UPDATE, TASK)
    end
    LR-->>FE: 200 reallocation summary
```

### 4.5 Class diagram — leave, risk and executive reporting

```mermaid
classDiagram
    direction LR
    class LeaveType {
        +int leave_type_id
        +String name
        +int yearly_quota
        +bool is_paid
        +bool is_active
    }
    class LeaveRequest {
        +int leave_id
        +Date start_date
        +Date end_date
        +int total_days
        +String reason
        +LeaveStatus status
        +DateTime reviewed_at
        +String review_remarks
    }
    class LeaveStatus {
        <<enumeration>>
        PENDING
        APPROVED
        REJECTED
        CANCELLED
    }
    class Employee {
        +int emp_id
        +String full_name
    }
    class Task {
        +int task_id
        +Date due_date
        +TaskStatus status
        +int rejection_count
        +DateTime overdue_notified_at
    }
    class ExecutiveReport {
        +int report_id
        +String report_title
        +Date period_start
        +Date period_end
        +ReportFormat report_format
        +bool include_department_breakdown
    }
    class Department {
        +int dept_id
        +String name
    }
    class LeaveService {
        +calculate_business_days(start, end)
        +validate_leave_application(data)
        +submit_leave_request(data, user)
        +cancel_leave_request(id, user)
        +get_employee_leave_balances(emp)
        +get_leave_conflicts(id)
    }
    class LeavePolicyService {
        +list_policies()
        +create_policy(data)
        +update_policy(id, data)
    }
    class LeaveReviewService {
        +list_pending_requests(lead)
        +approve(id, lead, remarks)
        +reject(id, lead, remarks)
    }
    class LeaveReallocationService {
        +authorize_actor(request, user)
        +validate_batch(items)
        +reallocate_tasks(id, items, user)
    }
    class OverdueService {
        +list_overdue(user)
        +run_sweep()
        +apply_due_date_change(task, date)
    }
    class ProjectRiskService {
        +get_dashboard(project)
        +get_risks(project)
        +repeatedly_rejected_tasks(project)
        +at_risk_milestones(project)
        +get_team_workload(project)
    }
    class ExecutiveService {
        +get_dashboard_overview()
        +get_department_drilldown(dept)
    }
    class ExecutiveReportService {
        +generate_report(period, format)
        +list_reports()
        +download_report(id)
    }

    Employee "1" -- "*" LeaveRequest
    LeaveType "1" -- "*" LeaveRequest
    LeaveRequest --> LeaveStatus
    Employee "0..1" -- "*" Task : assignee
    Department "1" -- "*" Employee
    LeaveService ..> LeaveRequest
    LeavePolicyService ..> LeaveType
    LeaveReviewService ..> LeaveRequest
    LeaveReallocationService ..> LeaveRequest
    LeaveReallocationService ..> Task
    OverdueService ..> Task
    ProjectRiskService ..> Task
    ExecutiveService ..> Department
    ExecutiveReportService ..> ExecutiveReport
```

## Sprint 5 — Integration, Deployment and Testing

| | |
| --- | --- |
| Dates | 22 November – 2 December 2026 |
| Sprint goal | Close every remaining story, align role-based access across all features, harden security, deploy to production (Render + Supabase + Vercel), click through every scenario on the live URLs, then fix what the walkthrough found and test the system. |

### 5.1 What the sprint was about

The last sprint closed every remaining story, aligned role-based access across all features, hardened security, deployed the system to production and tested it. Every scenario was clicked through on the live site and the problems found were fixed.

### 5.2 User stories

| Story | Title | Part delivered in this sprint |
| --- | --- | --- |
| US-02 | Role-Based Access | RBAC alignment |
| US-05 | Department & Team Management | HR teams |
| US-19 | Task and Workflow Notifications | Notification center |
| US-27 | Manage Support Ticket | Live triage |
| US-28 | Escalate Technical Issue | Live triage |
| US-31 | Multi-Factor Authentication for Admin Access | MFA policy |
| US-34 | Propose Skill Profile Change | Backend and frontend |
| US-35 | Restrict Workload/Utilization Visibility | Backend and frontend |
| US-48 | Account Unlock & Password Recovery | Backend and frontend |
| US-50 | Backup & Recovery Management | Durable storage |

### 5.3 What was built

All 50 user stories are implemented and live. HR creates department teams and names their leads; employees propose skill changes that HR or their Team Lead approves; workload is visible only to the people allowed to see it. Every notification links to its page. Accounts lock for 15 minutes after 5 failed sign-ins and administrators can unlock them; admin accounts use TOTP MFA. Files and reports are stored in the database so they survive restarts. The backend runs on Render, the database on Supabase and the frontend on Vercel.

### 5.4 Sequence diagram — account lockout and admin unlock (US-48, US-31)

```mermaid
sequenceDiagram
    actor U as User
    actor A as System Admin
    participant FE as React app
    participant AR as Auth router<br/>/api/v1/auth
    participant AS as AuthService
    participant AD as Admin router<br/>/api/v1/admin
    participant ADS as AdminService
    participant DB as Database
    participant N as NotificationService
    participant AU as Audit log

    loop wrong password
        U->>FE: Sign in
        FE->>AR: POST /login
        AR->>AS: authenticate_user()
        AS->>DB: failed_login_count + 1
        AS->>AU: write_audit_log(LOGIN failed)
        alt failed_login_count reaches 5
            AS->>DB: locked_until = now + 15 minutes
            AS->>N: alert administrators (account locked)
        end
        AR-->>FE: 401 (or 423 Account locked)
    end
    FE-->>U: "Account locked. Try again after HH:MM or contact an administrator."

    A->>FE: User Admin, open the account, Unlock
    FE->>AD: POST /users/{account_id}/unlock
    AD->>ADS: unlock_account(id, admin)
    alt account not locked
        ADS-->>FE: 400 Account is not locked
    else locked
        ADS->>DB: failed_login_count = 0, locked_until = null
        ADS->>N: notify the user (account unlocked)
        ADS->>AU: write_audit_log(UPDATE, ACCOUNT_UNLOCKED)
        AD-->>FE: 200
    end

    U->>FE: Sign in with the right password
    FE->>AR: POST /login
    AR->>AS: authenticate_user()
    alt admin account with MFA enabled
        AS-->>FE: mfa_required + short-lived mfa_token
        U->>FE: Enter 6-digit TOTP code
        FE->>AR: POST /mfa/login
        AR->>AS: complete_mfa_login(mfa_token, code)
    end
    AS-->>FE: access token + refresh cookie
```

### 5.5 Class diagram — Sprint 5 additions

```mermaid
classDiagram
    direction LR
    class UserAccount {
        +UUID account_id
        +UserType user_type
        +bool is_active
        +int failed_login_count
        +DateTime locked_until
        +bool is_mfa_enabled
        +String mfa_secret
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
    class Department {
        +int dept_id
        +String name
    }
    class Team {
        +int team_id
        +String name
        +TeamStatus status
    }
    class Employee {
        +int emp_id
        +String full_name
    }
    class SkillChangeRequest {
        +int request_id
        +SkillChangeAction action
        +String proposed_skill_name
        +SkillProficiency proficiency
        +String justification
        +SkillChangeStatus status
        +String review_remarks
    }
    class StoredFile {
        +int file_id
        +String purpose
        +String filename
        +String content_type
        +int size_bytes
        +String sha256
        +bytes data
    }
    class TaskSubmission {
        +int submission_id
        +String file_name
    }
    class ExecutiveReport {
        +int report_id
    }
    class SupportTicket {
        +String status
        +DateTime resolved_at
    }
    class AuthService {
        +authenticate_user(email, password)
        +complete_mfa_login(token, code)
    }
    class AdminService {
        +unlock_account(id, admin)
        +update_status(id, active)
        +trigger_backup(admin)
        +get_backup_status()
    }
    class DepartmentTeams {
        +create_department_team(dept, data)
        +list_department_teams(dept)
        +update_team(id, data)
        +add_team_members(team, emps)
        +remove_team_member(team, emp)
    }
    class ProfileService {
        +propose_skill_change(user, data)
        +list_skill_requests_queue(reviewer)
        +approve_skill_request(id)
        +reject_skill_request(id, remarks)
    }
    class EmployeeService {
        +check_workload_access(viewer, emp)
        +get_employee_workload(emp)
    }
    class SupportTicketService {
        +get_queue_tickets(filters)
        +get_queue_metrics()
        +update_ticket_status(id, status)
    }
    class Scope {
        <<module>>
        +led_team_ids(user)
        +is_team_lead_of(user, team)
        +pm_manages_project(user, project)
    }

    UserAccount --> UserType
    Department "1" -- "*" Team
    Team "*" --> "0..1" Employee : lead
    Employee "1" -- "*" SkillChangeRequest
    UserAccount "0..1" -- "*" SkillChangeRequest : reviewer
    TaskSubmission "*" --> "0..1" StoredFile
    ExecutiveReport "*" --> "0..1" StoredFile
    AuthService ..> UserAccount
    AdminService ..> UserAccount
    DepartmentTeams ..> Team
    ProfileService ..> SkillChangeRequest
    EmployeeService ..> Scope
    SupportTicketService ..> SupportTicket
    DepartmentTeams ..> Scope
```
