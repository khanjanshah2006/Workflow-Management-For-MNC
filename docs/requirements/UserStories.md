# WorkSphere — User Stories

Version 2.0 · 2 Dec 2026 · Each story traces to the requirement IDs in [FR_NFR.md](FR_NFR.md) and to the use cases in [UseCases.md](UseCases.md). The traceability matrix at the end lists every functional requirement and the stories that cover it.



### US-01 — User Login

**As an** Employee, **I want to** log in using my unique credentials, **so that** I can securely access WorkSphere according to my role.

**Acceptance Criteria**

- Users can enter valid login credentials.
- The system verifies the credentials.
- Successful login creates an authenticated session.
- Invalid credentials are rejected with an appropriate error.
- Users are redirected to the dashboard according to their role.
- Passwords must not be stored in plain text.

**Traceability:**  FR-E01, NFR-S01, NFR-S04 · **Use case:** UC-01
**Priority:** High

---

### US-02 — Role-Based Access

**As a** System Administrator, **I want to** control access according to user roles, **so that** users can access only the functions and data permitted to them.

**Acceptance Criteria**

- Each user has an assigned role.
- The system identifies the user's role after authentication.
- Employees cannot access HR/Admin functions.
- Team Leads access only permitted team information.
- PMs access permitted project information.
- HR accesses HR functions.
- IT Support accesses support functions.
- System Administrator manages system-level permissions.
- Unauthorized API requests are rejected.

**Traceability:**  FR-SA03, NFR-S04, FR-E01 · **Use case:** UC-01
**Priority:** High

---

### US-03 — Employee Profile

**As an** Employee, **I want to** view and update my permitted profile information, **so that** my organizational information remains accurate.

**Acceptance Criteria**

- Employees can view their profile.
- Editable fields are clearly identified.
- Employees cannot modify restricted organizational information.
- Changes are validated before being saved.
- Updated information is reflected in the system.

**Traceability:**  FR-E02, NFR-DI03 · **Use case:** UC-02
**Priority:** Medium

---

### US-04 — Employee Records

**As an** HR Manager, **I want to** manage employee records, **so that** the organization has accurate employee information.

**Acceptance Criteria**

- HR can create employee records.
- HR can update employee records.
- HR can deactivate an employee when required.
- Employee records contain required organizational information.
- Unauthorized users cannot modify HR records.

**Traceability:**  FR-HR01, NFR-HR01, NFR-HR03 · **Use case:** UC-10
**Priority:** High

---

### US-05 — Department & Team Management

**As an** HR Manager, **I want to** manage departments, teams and team leads, **so that** the organization's structure is correctly represented.

**Acceptance Criteria**

- HR can create/update departments.
- HR can create/update teams.
- HR can assign a team lead.
- Employees can be associated with appropriate teams.
- Invalid organizational relationships are rejected.

**Traceability:**  FR-HR02, FR-HR03, FR-HR04, NFR-HR03 · **Use case:** UC-10
**Priority:** High

---

### US-06 — Create Project

**As a** Project Manager, **I want to** create a project with its basic information, **so that** the project can be managed within WorkSphere.

**Acceptance Criteria**

- PM can enter project name and description.
- PM can specify start and end dates.
- System validates the project information.
- A unique project record is created.
- Project initially receives an appropriate status.

**Traceability:**  FR-PM01, NFR-DI02 · **Use case:** UC-03
**Priority:** High

---

### US-07 — Manage Project Team

**As a** Project Manager, **I want to** add or remove authorized employees and Team Leads from a project, **so that** the correct people are assigned to the project.

**Acceptance Criteria**

- PM can view eligible employees.
- PM can add authorized employees.
- PM can remove project members.
- Inactive employees cannot be assigned.
- Unauthorized users cannot modify project membership.

**Traceability:**  FR-PM03, NFR-DI02, NFR-S04 · **Use case:** UC-03
**Priority:** High

---

### US-08 — Project Milestones

**As a** Project Manager, **I want to** create project milestones and target dates, **so that** project progress can be tracked against planned goals.

**Acceptance Criteria**

- PM can create milestones.
- Each milestone has a target date.
- PM can update milestone information.
- Completed and pending milestones can be distinguished.
- Milestone progress is visible in the project view.

**Traceability:**  FR-PM04, FR-PM05 · **Use case:** UC-03
**Priority:** High

---

### US-09 — Create and Assign Task

**As a** Team Lead, **I want to** create and assign tasks to team members, **so that** project work is distributed among employees.

**Acceptance Criteria**

- Team Lead can create a task.
- Task contains description/details.
- Team Lead can assign it to an eligible employee.
- Team Lead can specify priority.
- Team Lead can specify a deadline.
- Assigned employee receives a notification.

**Traceability:**  FR-TL03, FR-TL04, FR-E03, FR-E10 · **Use case:** UC-04
**Priority:** Critical

---

### US-10 — Update Task Progress

**As an** Employee, **I want to** update my task progress, **so that** my Team Lead and Project Manager can monitor the work.

**Acceptance Criteria**

- Employee can open assigned tasks.
- Employee can update task progress/status.
- System records the update.
- Team Lead can see the updated progress.
- Project-level progress reflects relevant task updates.

**Traceability:**  FR-E03, FR-E05, FR-TL10, NFR-P02 · **Use case:** UC-05
**Priority:** Critical

---

### US-11 — Submit Completed Task

**As an** Employee, **I want to** submit completed work with comments or files, **so that** my Team Lead can review my work.

**Acceptance Criteria**

- Employee can mark work as ready for review.
- Employee can add comments.
- Employee can attach permitted files.
- Submission is recorded with user and timestamp.
- Team Lead receives a review notification.

**Traceability:**  FR-E06, FR-E10, NFR-AU01 · **Use case:** UC-06
**Priority:** High

---

### US-12 — Review Task

**As a** Team Lead, **I want to** review submitted tasks, **so that** I can approve completed work or request corrections.

**Acceptance Criteria**

- Team Lead can view submitted tasks.
- Team Lead can approve a task.
- Team Lead can reject/return a task.
- Rejection requires a reason.
- Employee receives the review result.
- Review action is recorded with user and timestamp.

**Traceability:**  FR-TL06, FR-TL07, FR-TL08, FR-E07, NFR-AU01 · **Use case:** UC-06
**Priority:** Critical

---

### US-13 — Revise and Resubmit Task

**As an** Employee, **I want to** view the reason for a rejected task and resubmit the corrected work, **so that** I can complete the task successfully.

**Acceptance Criteria**

- Employee can see rejection feedback.
- Employee can modify the work.
- Employee can resubmit it.
- Task returns to the review state.
- Team Lead receives a notification.

**Traceability:**  FR-E07, FR-E08 · **Use case:** UC-06
**Priority:** High

---

### US-14 — Reassign Task

**As a** Team Lead, **I want to** reassign a task to another eligible team member, **so that** work can continue when the original assignee cannot complete it.

**Acceptance Criteria**

- Team Lead can select another eligible employee.
- System records the reassignment.
- Previous and new assignees are identifiable.
- New assignee receives a notification.
- Reassignment is recorded in the task history.

**Traceability:**  FR-TL05, FR-PM08, NFR-AU01 · **Use case:** UC-04, UC-09
**Priority:** High

---

### US-15 — Monitor Overdue Work

**As a** Team Lead, **I want to** identify overdue and at-risk tasks, **so that** I can take corrective action before project deadlines are affected.

**Acceptance Criteria**

- System identifies tasks whose deadlines have passed.
- Overdue tasks are clearly indicated.
- Team Lead can filter overdue tasks.
- Relevant notifications are generated.
- Team Lead can reassign or escalate work where appropriate.

**Traceability:**  FR-TL09, FR-TL11, FR-PM06 · **Use case:** UC-07
**Priority:** High

---

### US-16 — Submit Leave Request

**As an** Employee, **I want to** submit a leave request, **so that** my leave can be formally recorded and reviewed.

**Acceptance Criteria**

- Employee can select leave dates.
- Employee can select an applicable leave type.
- System checks available leave balance.
- Request is submitted to the appropriate authority.
- Employee can view request status.

**Traceability:**  FR-E12, FR-E11, FR-HR05 · **Use case:** UC-08
**Priority:** High

---

### US-17 — Check Leave Conflicts

**As a** Team Lead, **I want to** see relevant task deadlines and leave information before handling a leave request, **so that** project work can be considered during leave decisions.

**Acceptance Criteria**

- Team Lead can view the employee's relevant leave information.
- Relevant upcoming deadlines are displayed.
- Potential task/deadline conflicts are highlighted.
- Team Lead can review the request with this context.

**Traceability:**  FR-TL12 · **Use case:** UC-09
**Priority:** High

---

### US-18 — Manage Leave Policies

**As an** HR Manager, **I want to** manage leave types and their yearly quotas, **so that** leave requests follow the organization's rules.

**Acceptance Criteria**

- HR can create a leave type with a name, yearly quota and paid / unpaid flag.
- HR can edit a leave type and activate or deactivate it.
- A leave request is rejected if it would exceed the remaining yearly quota for its type.
- Only HR and Admin can change leave types; other roles get HTTP 403.
- *Deferred:* region- or office-specific policies (FR-HR06, see FR_NFR.md §10).

**Traceability:**  FR-HR06, FR-HR05, NFR-HR01 · **Use case:** UC-10
**Priority:** High

---

### US-19 — Task and Workflow Notifications

**As an** Employee, **I want to** receive notifications about important task and workflow events, **so that** I do not miss assignments, deadlines or reviews.

**Acceptance Criteria**

- Employee receives notification when a task is assigned.
- Employee is notified when a task becomes overdue or misses its deadline. *(A reminder before the deadline is not yet built — FR_NFR.md §10.2.)*
- Employee receives approval/rejection notifications.
- Employee receives reassignment notifications.
- Notifications are associated with the relevant task/workflow.

**Traceability:**  FR-E10, FR-E13, FR-E18 · **Use case:** UC-16
**Priority:** High

---

### US-20 — Secure Client Portal

**As a** Client, **I want to** securely log into a client portal, **so that** I can access information related only to my projects.

**Acceptance Criteria**

- Client authentication is required.
- Client can access only associated projects.
- Client cannot access other clients' projects.
- Internal employee/HR information is not exposed.
- Unauthorized access attempts are blocked.

**Traceability:**  FR-CL01, FR-CL02, FR-CL08, NFR-S-CL01, NFR-S-CL02 · **Use case:** UC-15
**Priority:** High

---

### US-21 — View Project Progress

**As a** Client, **I want to** view project milestones and high-level progress, **so that** I can monitor the progress of my project.

**Acceptance Criteria**

- Client can view associated projects.
- Client can view project milestones.
- Client can view high-level progress.
- Client cannot view internal task discussions or restricted detail.

**Traceability:**  FR-CL03, FR-CL08 · **Use case:** UC-15
**Priority:** High

---

### US-22 — Review Deliverables

**As a** Client, **I want to** access and review project deliverables, **so that** I can provide feedback or sign off on submitted work.

**Acceptance Criteria**

- Client can view permitted deliverables.
- Client can download permitted files.
- Client can provide feedback.
- Client can provide sign-off where applicable.
- Client actions are recorded.

**Traceability:**  FR-CL04, FR-CL05, NFR-AU-CL01 · **Use case:** UC-15
**Priority:** High

---

### US-23 — Project Management Dashboard

**As a** Project Manager, **I want to** view project progress, deadlines and at-risk work, **so that** I can take appropriate project-management action.

**Acceptance Criteria**

- PM can view active projects.
- Project status is displayed.
- Upcoming deadlines are visible.
- Delayed/at-risk work is identifiable.
- PM can access relevant progress detail.

**Traceability:**  FR-PM05, FR-PM06, FR-PM09, NFR-P01 · **Use case:** UC-07
**Priority:** High

---

### US-24 — Executive Dashboard

**As an** MNC Executive, **I want to** view organization-level project and task information, **so that** I can monitor overall organizational performance.

**Acceptance Criteria**

- Executive can view active projects.
- Executive can view high-level project/task KPIs.
- Delayed or at-risk projects are identifiable.
- Information can be summarized by department/team.
- Executive can drill down from the organization view to one department.
- Executive has read-only access: no create, update or delete actions are available.

**Traceability:**  FR-EX01, FR-EX02, FR-EX03, FR-EX04, FR-EX08, NFR-S04 · **Use case:** UC-14
**Priority:** Medium

---

### US-25 — Management Reports

**As an** MNC Executive, **I want to** generate management reports, **so that** performance can be tracked and reported.

**Acceptance Criteria**

- Executive can select a reporting period.
- System generates the requested report.
- Report contains relevant project/team information.
- Only authorized management data is included.
- Historical information is preserved where required.

**Traceability:**  FR-EX05, NFR-SC02, NFR-AU02 · **Use case:** UC-14
**Priority:** Medium

---

### US-26 — Report Technical Issue

**As an** Employee, **I want to** report a technical issue, **so that** the problem can be tracked and resolved.

**Acceptance Criteria**

- Employee can create a support ticket.
- Employee can provide an issue description.
- Employee can select an issue category.
- System generates a unique ticket number.
- Ticket records reporter and creation time.
- IT Support can access the submitted ticket.

**Traceability:**  FR-ITS-01, DR-ITS-01, DR-ITS-03 · **Use case:** UC-11
**Priority:** Medium

---

### US-27 — Manage Support Ticket

**As** IT Support, **I want to** update and manage support tickets, **so that** technical issues can be tracked from reporting to resolution.

**Acceptance Criteria**

- IT Support can view tickets.
- IT Support can assign/reassign tickets.
- IT Support can update ticket status.
- IT Support can add troubleshooting notes.
- IT Support can mark resolved tickets.
- Ticket history is maintained.

**Traceability:**  FR-ITS-02, FR-ITS-03, FR-ITS-04, FR-ITS-06, DR-ITS-02, NFR-ITS-06 · **Use case:** UC-11
**Priority:** Medium

---

### US-28 — Escalate Technical Issue

**As** IT Support, **I want to** escalate unresolved technical issues to the System Administrator, **so that** issues requiring higher-level access or intervention can be resolved.

**Acceptance Criteria**

- IT Support can identify an unresolved issue.
- IT Support can escalate the ticket.
- Relevant ticket information is transferred with the escalation.
- System Administrator receives the escalation.
- Escalation is recorded in ticket history.

**Traceability:**  FR-ITS-05, DR-ITS-04 · **Use case:** UC-11
**Priority:** Medium

---

### US-29 — User and Role Administration

**As a** System Administrator, **I want to** manage users, roles and permissions, **so that** system access remains controlled.

**Acceptance Criteria**

- Admin can create/manage user accounts.
- Admin can assign appropriate roles.
- Permissions follow the assigned role; changing the role changes the permissions.
- Deactivated users cannot access the system.
- Changes to access control are audited.

**Traceability:**  FR-SA01, FR-SA02, FR-SA03, NFR-S04, NFR-AU04 · **Use case:** UC-12
**Priority:** High

---

### US-30 — Audit System Activities

**As a** System Administrator, **I want to** important system actions to be recorded, **so that** changes and workflow activities can be traced.

**Acceptance Criteria**

- Important actions record the responsible user.
- Timestamp is recorded.
- Important task/workflow changes are traceable.
- No page or API lets any user edit or delete an audit record.
- Authorized administrators can review audit logs.

**Traceability:**  NFR-AU01, NFR-AU02, NFR-AU03, NFR-HR02 · **Use case:** UC-13
**Priority:** High

---

### US-31 — Multi-Factor Authentication for Admin Access

**As a** System Administrator, **I want** MFA to be required for admin-level sign-ins, **so that** a stolen password alone can't compromise administrative control.

**Acceptance Criteria**

- MFA is required, not optional, for every admin-role sign-in. *(Enforced when `ENFORCE_ADMIN_MFA` is on — FR_NFR.md §10.2.)*
- No documented flow bypasses it.
- MFA failure is itself logged as a security event.

**Traceability:**  NFR-S02 · **Use case:** UC-01
**Priority:** High

---


### US-32 — View Task Details

**As an** Employee, **I want to** view full task details (description, deadline, priority, project, attachments), **so that** I understand exactly what's expected of me.

**Acceptance Criteria**

- Opening a task shows all listed fields.
- Attachments are downloadable directly from the detail view.
- Missing fields display as empty, not as errors.

**Traceability:**  FR-E04 · **Use case:** UC-05
**Priority:** High

---

### US-33 — Comment on Task

**As an** Employee, **I want to** comment on an assigned task, **so that** I can communicate context or questions to my Team Lead.

**Acceptance Criteria**

- Comments are timestamped and attributed to the author.
- Visible to the Team Lead and Project Manager.
- A comment of 1 to 2,000 characters is accepted; an empty or longer comment is rejected with a message.

**Traceability:**  FR-E09 · **Use case:** UC-05
**Priority:** Medium

---

### US-34 — Propose Skill Profile Change

**As an** Employee, **I want to** propose changes to my skill profile, **so that** my record reflects my actual capabilities.

**Acceptance Criteria**

- Proposal is routed to the correct approver per configured policy.
- I can see the status of a pending proposal.
- Approved changes update my profile; rejected ones show a reason.

**Traceability:**  FR-E15 · **Use case:** UC-02
**Priority:** Medium

---

### US-35 — Restrict Workload/Utilization Visibility

**As an** Employee, **I want** my workload to be visible only to authorized roles, **so that** my data isn't exposed to people who don't need it.

**Acceptance Criteria**

- My workload is visible to me, HR, Admin, my Team Lead and the PMs of projects I am staffed on.
- Everyone else is refused, including through a direct link or the API (HTTP 403).
- System Administrators without the HR or Admin role cannot see it.

**Traceability:**  FR-E17 · **Use case:** UC-02
**Priority:** Medium

---

### US-36 — Update Project Status

**As a** Project Manager, **I want to** update a project's information and status after creation, **so that** the record stays current as things change.

**Acceptance Criteria**

- Status moves only along PLANNED → ACTIVE → ON_HOLD / COMPLETED / CANCELLED; any other transition is rejected with a message.
- Each change records the user and timestamp in the audit log.
- *Deferred:* notifying project members of a status change (FR-E18).

**Traceability:**  FR-PM02, NFR-AU01 · **Use case:** UC-03
**Priority:** High

---

### US-37 — View Team Members & Team Tasks

**As a** Team Lead, **I want to** view my team's members and their assigned tasks, **so that** I know who I'm managing and what everyone's working on.

**Acceptance Criteria**

- List shows every active member on my team.
- Task view is filterable by member and by project.
- Each task shows its current status when the page loads (NFR-P02).

**Traceability:**  FR-TL01, FR-TL02 · **Use case:** UC-04
**Priority:** High

---


### US-38 — Repeated Rejection Risk View

**As a** Project Manager, **I want to** see tasks that have been rejected or returned multiple times, **so that** I can treat repeated rejection as an early risk indicator.

**Acceptance Criteria**

- "Multiple times" means rejected at least N times; N is the system parameter `REPEATED_REJECTION_THRESHOLD` (default 2).
- Filterable by project and by employee.
- Each entry links to the task's rejection history.

**Traceability:**  FR-PM07 · **Use case:** UC-07
**Priority:** Medium

---

### US-39 — Cross-Project Workload View

**As a** Project Manager, **I want to** see an employee's aggregate task load across all projects before assigning new work, **so that** I don't accidentally overload someone who's already busy.

**Acceptance Criteria**

- Shows total open tasks/load across every project, not just mine.
- I see aggregate figures only, not other PMs' project-internal detail.
- Surfaces before I confirm the assignment.

**Traceability:**  FR-PM10 · **Use case:** UC-03
**Priority:** High

---

### US-40 — Auto-Notify PM/TL on Leave Request

**As a** Project Manager, **I want to** be automatically notified when a team member on my project submits a leave request, **so that** I can plan around it instead of finding out too late.

**Acceptance Criteria**

- Fires immediately on submission, not on approval.
- Identifies the employee, dates, and affected project.
- Both the relevant PM and Team Lead receive the notification.

**Traceability:**  FR-PM11 · **Use case:** UC-08
**Priority:** High

---

### US-41 — Export Client Reports

**As a** Client, **I want to** export authorized progress summaries as PDF or spreadsheet, **so that** I can share updates internally on my end.

**Acceptance Criteria**

- Produces a PDF progress report for one of my projects.
- Includes only data I'm authorized to see.
- The PDF is ready within 4 seconds (NFR-P-CL02).
- *Not yet built:* spreadsheet (CSV) export (FR_NFR.md §10.2).

**Traceability:**  FR-CL06, NFR-P-CL02 · **Use case:** UC-15
**Priority:** Medium

---

### US-42 — Toggle Client-Visible Team Role Info

**As a** Project Manager, **I want to** toggle visibility of high-level team roles and lead contacts on the client view, **so that** I control exactly how much team detail the client sees.

**Acceptance Criteria**

- Toggle is per-project, not global.
- The default is off: the client sees no team details until the PM turns it on.
- Client sees the change immediately once toggled.

**Traceability:**  FR-CL07 · **Use case:** UC-03
**Priority:** Low

---


### US-43 — Manage User Accounts

**As a** System Administrator, **I want to** create, edit, activate, and deactivate user accounts, **so that** I control who has system access at any time.

**Acceptance Criteria**

- All four actions available from one interface.
- Deactivating an account immediately revokes access.
- Deactivated accounts retain historical data, not active access.

**Traceability:**  FR-SA01 · **Use case:** UC-12
**Priority:** High

---

### US-44 — Assign & Revoke Roles

**As a** System Administrator, **I want to** assign, modify, and revoke user roles, **so that** permissions match each person's actual responsibilities.

**Acceptance Criteria**

- Role changes take effect immediately.
- Revoking a role immediately removes associated permissions.
- Role changes are audited.

**Traceability:**  FR-SA02, FR-SA03 · **Use case:** UC-12
**Priority:** High

---

### US-45 — Time-Bound Elevated Access

**As a** System Administrator, **I want to** grant time-bound temporary elevated privileges with automatic revocation, **so that** emergency access never lingers past when it's needed.

**Acceptance Criteria**

- Grant requires an explicit expiry; no indefinite option.
- Privilege reverts automatically at expiry with no manual step.
- Every grant and its expiry is logged.

**Traceability:**  FR-SA04 · **Use case:** UC-12
**Priority:** Medium

---

### US-46 — Configure System-Wide Parameters

**As a** System Administrator, **I want to** configure system-wide parameters (session timeout, password policy, upload limits, maintenance mode), **so that** I can tune platform behavior without a code change.

**Acceptance Criteria**

- Each parameter has a key, a value and a value type.
- Features read parameters when they run, so a change takes effect without a restart.
- Parameter changes are logged.

**Traceability:**  FR-SA05 · **Use case:** UC-12
**Priority:** Medium

---

### US-47 — Search & Export Audit Logs

**As a** System Administrator, **I want to** search, filter, and export audit logs by user, date range, module, task, or project, **so that** I can investigate incidents efficiently.

**Acceptance Criteria**

- Filters (user, date range, action, entity, entity ID, IP address, free text) work alone and combined.
- Export downloads the filtered records as a CSV file.
- Results are paginated, at most 100 per page, so search stays fast as the log grows.

**Traceability:**  FR-SA06, FR-SA07 · **Use case:** UC-13
**Priority:** Medium

---

### US-48 — Account Unlock & Password Recovery

**As a** System Administrator, **I want** a secure way to unlock accounts and reset passwords, **so that** locked-out users can regain access safely.

**Acceptance Criteria**

- Admin can unlock a locked account; unlocking an account that is not locked is rejected with a message.
- Admin can set a new password for a user, which also clears any lockout.
- Both actions are audited with the admin, the IP address and the time; the user is notified when unlocked.
- *Not yet built:* self-service recovery and temporary passwords that must be changed on first use (FR_NFR.md §10.2).

**Traceability:**  FR-SA08, NFR-AU04 · **Use case:** UC-12
**Priority:** High

---

### US-49 — Real-Time Anomaly Alerts

**As a** System Administrator, **I want** real-time alerts on anomalous security events (repeated failed logins, brute-force patterns, off-hours admin access), **so that** I can respond to threats as they happen.

**Acceptance Criteria**

- An alert is raised as soon as the threshold is crossed, not by a delayed batch job.
- Each alert shows its type, severity, the account or email involved, the source IP and the time window.
- Thresholds are set by deployment settings (`FAILED_LOGIN_THRESHOLD`, default 5; `FAILED_LOGIN_WINDOW_MINUTES`, default 15).

**Traceability:**  FR-SA09 · **Use case:** UC-13
**Priority:** Medium

---

### US-50 — Backup & Recovery Management

**As a** System Administrator, **I want to** trigger on-demand backups and view scheduled backup status, **so that** I can confirm data protection is actually working.

**Acceptance Criteria**

- On-demand backup can be triggered without waiting for the schedule.
- Status view shows last successful backup time and any failures.
- Failed scheduled backups trigger their own alert.

**Traceability:**  FR-SA10, NFR-BR01, NFR-BR02 · **Use case:** UC-13
**Priority:** High

---

## Traceability matrix

Every functional requirement in [FR_NFR.md](FR_NFR.md), with the stories and use cases that cover it. Requirements without a story are deferred and are not part of this release.

| Requirement | User stories | Use cases |
| --- | --- | --- |
| FR-HR01 | US-04 | UC-10 |
| FR-HR02 | US-05 | UC-10 |
| FR-HR03 | US-05 | UC-10 |
| FR-HR04 | US-05 | UC-10 |
| FR-HR05 | US-16, US-18 | UC-08, UC-10 |
| FR-HR06 | US-18 | UC-10 |
| FR-TL01 | US-37 | UC-04 |
| FR-TL02 | US-37 | UC-04 |
| FR-TL03 | US-09 | UC-04 |
| FR-TL04 | US-09 | UC-04 |
| FR-TL05 | US-14 | UC-04, UC-09 |
| FR-TL06 | US-12 | UC-06 |
| FR-TL07 | US-12 | UC-06 |
| FR-TL08 | US-12 | UC-06 |
| FR-TL09 | US-15 | UC-07 |
| FR-TL10 | US-10 | UC-05 |
| FR-TL11 | US-15 | UC-07 |
| FR-TL12 | US-17 | UC-09 |
| FR-TL13 | — | — (deferred, FR_NFR.md §10.1) |
| FR-PM01 | US-06 | UC-03 |
| FR-PM02 | US-36 | UC-03 |
| FR-PM03 | US-07 | UC-03 |
| FR-PM04 | US-08 | UC-03 |
| FR-PM05 | US-08, US-23 | UC-03, UC-07 |
| FR-PM06 | US-15, US-23 | UC-07 |
| FR-PM07 | US-38 | UC-07 |
| FR-PM08 | US-14 | UC-04, UC-09 |
| FR-PM09 | US-23 | UC-07 |
| FR-PM10 | US-39 | UC-03 |
| FR-PM11 | US-40 | UC-08 |
| FR-PM12 | — | — (deferred, FR_NFR.md §10.1) |
| FR-ITS-01 | US-26 | UC-11 |
| FR-ITS-02 | US-27 | UC-11 |
| FR-ITS-03 | US-27 | UC-11 |
| FR-ITS-04 | US-27 | UC-11 |
| FR-ITS-05 | US-28 | UC-11 |
| FR-ITS-06 | US-27 | UC-11 |
| FR-SA01 | US-29, US-43 | UC-12 |
| FR-SA02 | US-29, US-44 | UC-12 |
| FR-SA03 | US-02, US-29, US-44 | UC-01, UC-12 |
| FR-SA04 | US-45 | UC-12 |
| FR-SA05 | US-46 | UC-12 |
| FR-SA06 | US-47 | UC-13 |
| FR-SA07 | US-47 | UC-13 |
| FR-SA08 | US-48 | UC-12 |
| FR-SA09 | US-49 | UC-13 |
| FR-SA10 | US-50 | UC-13 |
| FR-CL01 | US-20 | UC-15 |
| FR-CL02 | US-20 | UC-15 |
| FR-CL03 | US-21 | UC-15 |
| FR-CL04 | US-22 | UC-15 |
| FR-CL05 | US-22 | UC-15 |
| FR-CL06 | US-41 | UC-15 |
| FR-CL07 | US-42 | UC-03 |
| FR-CL08 | US-20, US-21 | UC-15 |
| FR-EX01 | US-24 | UC-14 |
| FR-EX02 | US-24 | UC-14 |
| FR-EX03 | US-24 | UC-14 |
| FR-EX04 | US-24 | UC-14 |
| FR-EX05 | US-25 | UC-14 |
| FR-EX06 | — | — (deferred, FR_NFR.md §10.1) |
| FR-EX07 | — | — (deferred, FR_NFR.md §10.1) |
| FR-EX08 | US-24 | UC-14 |
| FR-EX09 | — | — (deferred, FR_NFR.md §10.1) |
| FR-E01 | US-01, US-02 | UC-01 |
| FR-E02 | US-03 | UC-02 |
| FR-E03 | US-09, US-10 | UC-04, UC-05 |
| FR-E04 | US-32 | UC-05 |
| FR-E05 | US-10 | UC-05 |
| FR-E06 | US-11 | UC-06 |
| FR-E07 | US-12, US-13 | UC-06 |
| FR-E08 | US-13 | UC-06 |
| FR-E09 | US-33 | UC-05 |
| FR-E10 | US-09, US-11, US-19 | UC-04, UC-06, UC-16 |
| FR-E11 | US-16 | UC-08 |
| FR-E12 | US-16 | UC-08 |
| FR-E13 | US-19 | UC-16 |
| FR-E14 | — | — (deferred, FR_NFR.md §10.1) |
| FR-E15 | US-34 | UC-02 |
| FR-E16 | — | — (deferred, FR_NFR.md §10.1) |
| FR-E17 | US-35 | UC-02 |
| FR-E18 | US-19 | UC-16 |
