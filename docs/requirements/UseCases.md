# WorkSphere — Use Cases

Version 1.0 · 2 Dec 2026 · Related documents: [Requirements](FR_NFR.md) · [User Stories](UserStories.md)

This document describes how each actor uses WorkSphere to reach a goal. It has 16 use cases. Each one names the requirements it implements and the user stories it covers. Every functional requirement that is in scope is covered by at least one use case: see the traceability matrix at the end of [UserStories.md](UserStories.md).

## 1. Actors

| Actor | Description | Role in the system |
| --- | --- | --- |
| Employee | Works on tasks, applies for leave, raises IT tickets. | EMPLOYEE |
| Team Lead | Leads one or more teams; creates, assigns and reviews tasks; reviews leave. | TEAM_LEAD |
| Project Manager (PM) | Owns projects, milestones and staffing; watches project risk. | PM |
| HR Manager | Manages employees, departments, teams, leave types; reviews leave. | HR |
| IT Support | Triages and resolves support tickets. | IT_SUPPORT |
| System Administrator | Manages accounts, roles, parameters, security and backups. | SYSTEM_ADMIN (ADMIN has the same administrative rights) |
| Client | External customer; sees only their own projects. | CLIENT |
| MNC Executive | Senior management; read-only view of the whole organization. | MNC_EXECUTIVE |
| Scheduler (system actor) | Runs scheduled jobs: the overdue-task sweep and the nightly backup. | — |

Every signed-in actor is also a **User**, and can sign in (UC-01) and use notifications (UC-16).

## 2. Use case diagrams

### 2.1 Internal workforce

```mermaid
graph LR
    E["Employee"]
    TL["Team Lead"]
    PM["Project Manager"]
    HR["HR Manager"]
    SCH["Scheduler"]

    UC01(["UC-01 Sign in"])
    UC02(["UC-02 Manage own profile and skills"])
    UC03(["UC-03 Set up and run a project"])
    UC04(["UC-04 Create and assign a task"])
    UC05(["UC-05 Work on a task"])
    UC06(["UC-06 Submit and review a task"])
    UC07(["UC-07 Monitor overdue work and project risk"])
    UC08(["UC-08 Apply for leave"])
    UC09(["UC-09 Review leave and reallocate work"])
    UC10(["UC-10 Manage the organization"])
    UC16(["UC-16 Receive and act on notifications"])

    E --- UC01
    E --- UC02
    E --- UC05
    E --- UC06
    E --- UC08
    E --- UC16
    TL --- UC04
    TL --- UC06
    TL --- UC07
    TL --- UC09
    PM --- UC03
    PM --- UC07
    HR --- UC09
    HR --- UC10
    HR --- UC02
    SCH --- UC07
```

### 2.2 Support, administration, client and executive

```mermaid
graph LR
    E["Employee"]
    IT["IT Support"]
    SA["System Administrator"]
    C["Client"]
    EX["MNC Executive"]
    PM["Project Manager"]
    SCH["Scheduler"]

    UC11(["UC-11 Raise and resolve an IT ticket"])
    UC12(["UC-12 Administer accounts and access"])
    UC13(["UC-13 Monitor security, audit and backups"])
    UC14(["UC-14 Executive oversight and reports"])
    UC15(["UC-15 Client portal: follow progress and review deliverables"])

    E --- UC11
    IT --- UC11
    SA --- UC11
    SA --- UC12
    SA --- UC13
    SCH --- UC13
    EX --- UC14
    C --- UC15
    PM --- UC15
```

**Relationships between use cases:**
- UC-06 **includes** UC-16: every review decision sends a notification.
- UC-09 **extends** UC-04: reallocating work after leave reuses task reassignment.
- UC-11 **extends** UC-13: an escalated ticket reaches the System Administrator.
- Every use case except UC-01 has signing in (UC-01) as a precondition.

---

## 3. Use case specifications

Two rules apply to every use case below:

- **Authorization.** If the actor's role or scope does not allow an action, the server rejects it with HTTP 403 and nothing changes (NFR-S04).
- **Errors.** If an operation fails, the user sees a message that says what failed, and no partial data is saved (NFR-R01, NFR-R03).

### UC-01 — Sign in

| Field | Value |
| --- | --- |
| Primary actor | Any user |
| Secondary actors | System Administrator (receives lockout alerts) |
| Goal | Get an authenticated session for the user's role. |
| Preconditions | The user has an active account. |
| Trigger | The user opens WorkSphere and is not signed in. |

**Main success scenario**
1. The user enters their email and password.
2. The system checks the password against the stored bcrypt hash.
3. The system resets the failed sign-in count, issues an access token, and sets an HttpOnly refresh cookie.
4. The system records a LOGIN audit entry.
5. The system sends the user to their role's home page.

**Alternative flows**
- **2a. Admin account with MFA enabled.**
  1. The system returns `mfa_required` and a short-lived MFA token.
  2. The user enters a 6-digit TOTP code.
  3. If the code is valid, continue at step 3. If not, sign-in is refused and the failure is logged.
- **2b. Wrong password.** The system adds one to the failed count, logs the failure and shows "Invalid email or password".
- **2c. Fifth failure within 15 minutes.**
  1. The system locks the account for 15 minutes and alerts platform administrators.
  2. Every sign-in attempt during the lock returns HTTP 423, with the time the lock ends.
- **2d. Account is deactivated.** Sign-in is refused.
- **5a. Access token expires.** The app silently gets a new one using the refresh cookie. If the refresh cookie has also expired, the user is sent to the sign-in page.

**Postconditions:** The user has a session whose permissions match their current role.

**Requirements:** FR-E01, FR-SA03, NFR-S01, NFR-S02, NFR-S04, NFR-AU01 · **User stories:** US-01, US-02, US-31

---

### UC-02 — Manage own profile and skills

| Field | Value |
| --- | --- |
| Primary actor | Employee |
| Secondary actors | HR Manager or Team Lead (approves skill changes) |
| Goal | Keep personal and skill information accurate. |
| Preconditions | The user is signed in and has an employee record. |

**Main success scenario**
1. The employee opens My Profile. The system shows their details and skills, and marks which fields can be edited.
2. The employee edits a permitted field and saves.
3. The system validates the input (NFR-DI03), saves it and shows the updated profile.
4. To change a skill, the employee proposes ADD, UPDATE or REMOVE, with a proficiency (BEGINNER, INTERMEDIATE or EXPERT) and a justification.
5. The system stores the proposal as PENDING and notifies the reviewers (SKILL_REQUEST_CREATED).
6. HR, or the employee's Team Lead, opens the review queue and approves the proposal.
7. The system updates the skill profile and notifies the employee (SKILL_REQUEST_DECIDED).

**Alternative flows**
- **2a. The employee tries to change a restricted field** (for example their department or designation). The field cannot be edited, and the API ignores or rejects it.
- **6a. The reviewer rejects the proposal.** A remark is required. The skill stays unchanged, and the employee sees the reason.
- **1a. A signed-in account has no employee record.** The profile page shows the account details only. It does not show an error.

**Business rule:** An employee's workload is visible only to the employee, HR, Admin, their Team Lead, and the PMs of projects they are staffed on (FR-E17).

**Requirements:** FR-E02, FR-E15, FR-E17, NFR-DI03, NFR-S04 · **User stories:** US-03, US-34, US-35

---

### UC-03 — Set up and run a project

| Field | Value |
| --- | --- |
| Primary actor | Project Manager |
| Secondary actors | Employees and Team Leads (staffed on the project) |
| Goal | Create a project, plan its milestones, staff it, and keep its status current. |
| Preconditions | The PM is signed in. |

**Main success scenario**
1. The PM creates a project with a name, description, start date, target end date and priority.
2. The system validates the dates, gives the project a unique project code, sets its status to PLANNED, and records an audit entry.
3. The PM adds milestones, each with a title and a target date.
4. The PM opens the staffing panel. The system lists eligible employees, with each one's current workload across all projects.
5. The PM assigns an employee with a role in the project. The system notifies the employee (PROJECT_ASSIGNED).
6. The PM moves the project to ACTIVE, and later to COMPLETED, as work progresses.
7. The PM marks milestones completed as they are reached.

**Alternative flows**
- **2a. End date is before start date, or a required field is missing.** The project is not created, and the form shows the error.
- **5a. The employee is inactive, or already assigned to this project.** The assignment is rejected (NFR-DI02).
- **6a. Invalid status move** (for example COMPLETED → ACTIVE). The move is rejected with a message.
- **6b. The PM puts the project ON_HOLD or CANCELLED.** The status changes and is audited.
- **8. Client visibility.** The PM turns team visibility for the client on or off for this project. It is off by default (FR-CL07).

**Postconditions:** The project, milestones and assignments are saved and audited.

**Requirements:** FR-PM01, FR-PM02, FR-PM03, FR-PM04, FR-PM10, FR-CL07, FR-E13, NFR-DI02, NFR-AU01 · **User stories:** US-06, US-07, US-08, US-36, US-39, US-42

---

### UC-04 — Create and assign a task

| Field | Value |
| --- | --- |
| Primary actor | Team Lead |
| Secondary actors | Employee (assignee) |
| Goal | Give a team member a piece of project work, with a deadline and priority. |
| Preconditions | The Team Lead leads a team that is staffed on the project. |

**Main success scenario**
1. The Team Lead opens their task workspace and chooses New task.
2. The Team Lead enters a title, description, project, priority and due date, and picks a team member.
3. The system checks that the assignee is an active member of the task's team, and that the due date is valid.
4. The system creates the task as TODO and records an audit entry.
5. The system notifies the assignee (TASK_ASSIGNED). The task appears in the assignee's My Tasks.
6. The Team Lead sees the task on their team board, which can be filtered by member and by project.

**Alternative flows**
- **3a. The assignee is not an active member of the task's team.** The task is rejected (NFR-DI02).
- **7. Reassign.**
  1. The Team Lead picks another eligible member and gives a reason of at least 10 characters.
  2. The system changes the assignee, records the old and new assignee in the history, and notifies the new assignee (TASK_REASSIGNED).
- **7b. The same assignee is picked, or the reason is too short.** The reassignment is refused with a message.
- **7a. The PM reassigns at-risk work.** Same as step 7, started from the PM's risk dashboard (FR-PM08).

**Requirements:** FR-TL01, FR-TL02, FR-TL03, FR-TL04, FR-TL05, FR-PM08, FR-E03, FR-E10, NFR-DI02, NFR-AU01 · **User stories:** US-09, US-14, US-37

---

### UC-05 — Work on a task

| Field | Value |
| --- | --- |
| Primary actor | Employee |
| Secondary actors | Team Lead, PM (see the updates) |
| Goal | Understand the task, report progress, and talk about it. |
| Preconditions | The task is assigned to the employee. |

**Main success scenario**
1. The employee opens My Tasks and selects a task.
2. The system shows the description, deadline, priority, project, attachments and comment thread.
3. The employee sets the task to IN_PROGRESS.
4. The system saves the change, records the history, and shows the new status within 2 seconds (NFR-P02).
5. The employee adds a comment (1 to 2,000 characters). The comment is timestamped, shows the author, and is visible to the Team Lead and PM.

**Alternative flows**
- **3a. The employee is blocked.**
  1. The employee sets the task to BLOCKED, with a reason of at least 5 characters.
  2. The Team Lead is notified (TASK_BLOCKED).
- **5a. The comment is empty or too long.** It is rejected with a message.

**Requirements:** FR-E03, FR-E04, FR-E05, FR-E09, FR-TL10, NFR-P02, NFR-U02 · **User stories:** US-10, US-32, US-33

---

### UC-06 — Submit and review a task

| Field | Value |
| --- | --- |
| Primary actor | Employee (submits), Team Lead (reviews) |
| Goal | Get finished work approved, or corrected until it can be approved. |
| Preconditions | The task is IN_PROGRESS and assigned to the employee. |

**Main success scenario**
1. The employee submits the task with remarks and an optional file (up to 5 MB).
2. The system stores the submission and the file, sets the task to IN_REVIEW, and notifies the Team Lead (TASK_SUBMITTED).
3. The Team Lead opens the review queue, opens the submission, and downloads the file.
4. The Team Lead approves it.
5. The system sets the task to DONE, records the reviewer and time, and notifies the employee (TASK_APPROVED).

**Alternative flows**
- **1a. The file is larger than 5 MB.** The submission is rejected, and the message states the limit.
- **4a. The Team Lead rejects the work.**
  1. A reason is mandatory.
  2. The system sets the task to REJECTED, adds 1 to its rejection count, and notifies the employee with the reason (TASK_REJECTED).
- **4b. The employee resubmits.**
  1. The employee reads the reason, revises the work and resubmits.
  2. The task returns to IN_REVIEW, and the Team Lead is notified (TASK_RESUBMITTED). Continue at step 3.
- **4c. The rejection count reaches the threshold** (default 2). The task appears in the PM's repeated-rejection list (UC-07).

**Postconditions:** Every submission and decision is kept in the task's submission history.

**Requirements:** FR-E06, FR-E07, FR-E08, FR-TL06, FR-TL07, FR-TL08, FR-TL11, NFR-AU01, NFR-AU02, NFR-U04 · **User stories:** US-11, US-12, US-13

---

### UC-07 — Monitor overdue work and project risk

| Field | Value |
| --- | --- |
| Primary actor | Project Manager, Team Lead |
| Secondary actors | Scheduler |
| Goal | Find late and at-risk work early, and act on it. |
| Preconditions | The project has tasks. |

**Main success scenario**
1. The Scheduler runs the overdue sweep.
2. For every open task past its due date, the system marks it overdue once, and notifies the assignee and the Team Lead (TASK_OVERDUE).
3. The Team Lead opens the Overdue view. It lists their team's overdue tasks, which can be filtered.
4. The PM opens the project's risk dashboard. It shows:
   - task counts by status;
   - overdue tasks;
   - at-risk milestones;
   - tasks rejected at least N times;
   - team workload.
5. The PM or Team Lead reassigns the work, or changes its deadline (UC-04, step 7).

**Alternative flows**
- **2a. The task was already notified as overdue.** No duplicate notification is sent.
- **4a. The PM does not manage this project.** Access is refused (NFR-S04).

**Requirements:** FR-TL09, FR-TL11, FR-PM05, FR-PM06, FR-PM07, FR-PM09, NFR-P01 · **User stories:** US-15, US-23, US-38

---

### UC-08 — Apply for leave

| Field | Value |
| --- | --- |
| Primary actor | Employee |
| Secondary actors | Team Lead, Project Managers (are notified) |
| Goal | Request leave and follow its status. |
| Preconditions | Active leave types exist. |

**Main success scenario**
1. The employee opens the Leave Center. The system shows the employee's remaining balance for each leave type.
2. The employee picks a leave type, a start and end date, and enters a reason of at least 10 characters.
3. The system counts the working days, then checks:
   - the dates are not in the past;
   - the request does not overlap another of the employee's requests;
   - there is enough balance.
4. The system saves the request as PENDING.
5. The system notifies the employee's Team Lead, and the PMs of projects the employee is staffed on (LEAVE_REQUESTED). This happens immediately on submission.
6. The request appears under My Requests as PENDING.

**Alternative flows**
- **3a. A check fails** (past date, overlap, or not enough balance). The request is not saved, and the message gives the reason.
- **6a. The employee cancels a pending request.** Its status becomes CANCELLED.

**Requirements:** FR-E11, FR-E12, FR-PM11, FR-HR05 · **User stories:** US-16, US-40

---

### UC-09 — Review leave and reallocate work

| Field | Value |
| --- | --- |
| Primary actor | Team Lead (or HR Manager) |
| Secondary actors | Employee, teammates who receive tasks |
| Goal | Decide on a leave request, knowing its effect on the work. |
| Preconditions | A PENDING leave request exists in the reviewer's scope. |

**Main success scenario**
1. The reviewer opens the pending leave queue and selects a request.
2. The system shows the conflicts: the employee's balance, teammates on leave at the same time, and the employee's tasks due during the leave.
3. The reviewer approves the request.
4. The system checks the yearly quota (used + pending + requested days), sets the request to APPROVED, and records the reviewer and time.
5. The system notifies the employee (LEAVE_APPROVED) and the staffing PMs (STAFF_LEAVE_APPROVED).
6. For each affected task, the reviewer either moves it to a teammate or extends its due date.
7. The system applies the changes, notifies each new assignee (TASK_REASSIGNED or TASK_DEADLINE_EXTENDED), and audits every change.

**Alternative flows**
- **3a. The reviewer rejects the request.** Remarks are required. The status becomes REJECTED, and the employee is notified (LEAVE_REJECTED).
- **4a. The request would exceed the quota.** Approval is refused with a message.
- **6a. A teammate already has too many active tasks.** That reassignment is refused, and the reviewer picks someone else.

**Requirements:** FR-TL12, FR-TL05, FR-HR05, NFR-AU01 · **User stories:** US-17, US-14

---

### UC-10 — Manage the organization

| Field | Value |
| --- | --- |
| Primary actor | HR Manager |
| Goal | Keep employees, departments, teams and leave types correct. |
| Preconditions | HR is signed in. |

**Main success scenario**
1. HR creates an employee record and links it to a department. The system validates the record and enforces a unique email and employee code.
2. HR creates a department, or edits one.
3. HR creates a team in a department, designates a Team Lead, and adds members.
4. The system notifies the new Team Lead (TEAM_LEAD_ASSIGNED) and each added member (TEAM_MEMBER_ADDED).
5. HR views the hierarchy: departments, then teams, then the lead and members.
6. HR creates or edits a leave type, with a name, yearly quota and paid flag, and activates or deactivates it.

**Alternative flows**
- **1a. Duplicate email or employee code, or a missing required field.** The record is rejected (NFR-DI01, NFR-HR03).
- **3a. The chosen lead or member is inactive, or the team name already exists in the department.** The change is rejected.
- **3b. HR tries to remove the team's current lead as a member.** Refused: HR must designate a new lead first.
- **7. Deactivate an employee.** The employee is marked inactive, not deleted (NFR-DI04).

**Requirements:** FR-HR01, FR-HR02, FR-HR03, FR-HR04, FR-HR06, NFR-HR01, NFR-HR02, NFR-HR03, NFR-DI01, NFR-DI04 · **User stories:** US-04, US-05, US-18

---

### UC-11 — Raise and resolve an IT ticket

| Field | Value |
| --- | --- |
| Primary actor | Employee (reporter), IT Support |
| Secondary actors | System Administrator (receives escalations) |
| Goal | Get a technical problem fixed, and know its status. |
| Preconditions | The reporter is signed in. |

**Main success scenario**
1. The employee raises a ticket with a subject, description, category and priority.
2. The system gives the ticket a unique number, sets it to open, and records a CREATED activity.
3. The system notifies IT Support (TICKET_CREATED) and shows the ticket number to the employee.
4. IT Support opens the triage queue, with metrics by status and priority, and assigns the ticket.
5. The ticket moves to in_progress (ASSIGNED activity), and the assignee is notified.
6. IT Support adds troubleshooting notes.
7. IT Support marks the ticket resolved. The reporter is notified (TICKET_RESOLVED).
8. Later, IT Support closes the ticket.

**Alternative flows**
- **6a. IT Support cannot fix the issue.**
  1. IT Support escalates the ticket with a reason. This is allowed only from open or in_progress.
  2. The status becomes escalated, and the System Administrators are notified (TICKET_ESCALATED). The notes go with the ticket.
  3. A System Administrator resolves it at step 7.
- **6b. Escalation from another status.** Refused with "Cannot escalate".
- **7a. The problem comes back.** The ticket is reopened (TICKET_REOPENED).
- **1a. Required field missing.** The ticket is not created.

**Postconditions:** The ticket's full activity history is kept and audited.

**Requirements:** FR-ITS-01, FR-ITS-02, FR-ITS-03, FR-ITS-04, FR-ITS-05, FR-ITS-06, DR-ITS-01, DR-ITS-02, DR-ITS-03, DR-ITS-04, NFR-ITS-01, NFR-ITS-06 · **User stories:** US-26, US-27, US-28

---

### UC-12 — Administer accounts and access

| Field | Value |
| --- | --- |
| Primary actor | System Administrator |
| Goal | Control who can use the system, and what they can do. |
| Preconditions | The administrator is signed in (with MFA where enforced). |

**Main success scenario**
1. The administrator creates a user account with an email, role and initial password.
2. The administrator changes a user's role. The new permissions apply on the user's next request.
3. The administrator deactivates an account. The user can no longer sign in, and their history is kept.
4. The administrator grants a temporary elevated role. A future expiry time and a reason are required. The user is notified (ELEVATED_ACCESS_GRANTED).
5. At expiry the elevated role stops applying, without any manual step.
6. The administrator edits a system parameter (key, value, type).
7. The system records an audit entry for every step above, with the admin, IP address, action and UTC time (NFR-AU04).

**Alternative flows**
- **4a. The expiry time is not in the future.** The grant is rejected.
- **4b. The administrator revokes a grant early.** The user is notified (ELEVATED_ACCESS_REVOKED).
- **8. Unlock an account.**
  1. The administrator unlocks a locked account: its failed count and lock time are cleared, and the user is notified (ACCOUNT_UNLOCKED).
  2. If the account is not locked, the request is refused.
- **9. Reset a password.** The administrator sets a new password for the user. This also clears any lock.
- **1a. The email is already used.** The account is not created.

**Requirements:** FR-SA01, FR-SA02, FR-SA03, FR-SA04, FR-SA05, FR-SA08, NFR-AU04, NFR-DI04, NFR-S02 · **User stories:** US-29, US-43, US-44, US-45, US-46, US-48

---

### UC-13 — Monitor security, audit and backups

| Field | Value |
| --- | --- |
| Primary actor | System Administrator |
| Secondary actors | Scheduler |
| Goal | Investigate activity, react to threats, and confirm that data is backed up. |
| Preconditions | The administrator is signed in. |

**Main success scenario**
1. The administrator opens the audit log and filters it by user, date range, action, entity, entity ID, IP address or free text. Results come 100 per page or fewer.
2. The administrator exports the filtered records as CSV.
3. The administrator opens the anomaly alerts. Each alert shows its type, severity, the account or email involved, the source IP and the time window.
4. The administrator starts an on-demand backup. The system records it and shows its result.
5. The administrator views the backup status: the last successful backup and any failures.

**Alternative flows**
- **4a. A backup fails.** The failure is recorded, and the administrators are alerted (NFR-R02).
- **5a. The Scheduler runs the nightly backup.** Same result as step 4.
- **1a. No records match the filter.** An empty list is shown, not an error.

**Requirements:** FR-SA06, FR-SA07, FR-SA09, FR-SA10, NFR-AU01, NFR-AU02, NFR-AU03, NFR-BR01, NFR-R02 · **User stories:** US-30, US-47, US-49, US-50

---

### UC-14 — Executive oversight and reports

| Field | Value |
| --- | --- |
| Primary actor | MNC Executive |
| Goal | See how the organization is performing, and produce management reports. |
| Preconditions | The Executive is signed in. |

**Main success scenario**
1. The Executive opens the command center. It shows:
   - active projects;
   - organization-wide KPIs for projects and tasks;
   - delayed and at-risk projects;
   - a summary by department.
2. The Executive selects a department and sees its projects and KPIs.
3. The Executive generates a management report for a period, in PDF or CSV, optionally broken down by department.
4. The system stores the report and lists it in the report history.
5. The Executive downloads the report.

**Alternative flows**
- **3a. The period end is before its start.** The report is not generated.
- **1a. The Executive tries to change any operational data.** No such action is offered, and the API refuses it.

**Requirements:** FR-EX01, FR-EX02, FR-EX03, FR-EX04, FR-EX05, FR-EX08, NFR-S04, NFR-SC02 · **User stories:** US-24, US-25

---

### UC-15 — Client portal: follow progress and review deliverables

| Field | Value |
| --- | --- |
| Primary actor | Client |
| Secondary actors | Project Manager (shares deliverables) |
| Goal | Follow the project, and accept deliverables or ask for changes. |
| Preconditions | The client's account is linked to a client organization that has projects. |

**Main success scenario**
1. The client signs in (UC-01) and lands on the client portal. The portal lists only their own projects.
2. The client opens a project and sees its milestones, their status, and the percentage complete. If the PM has enabled it, the client also sees team roles and lead contacts.
3. The PM shares a deliverable with the client. The client is notified (DELIVERABLE_SHARED).
4. The client opens and downloads the deliverable.
5. The client accepts it, with feedback.
6. The system records the decision and an audit entry, and notifies the PM (DELIVERABLE_FEEDBACK).
7. The client exports a PDF progress report.

**Alternative flows**
- **5a. The client requests changes.** Feedback is required. The deliverable status becomes CHANGES_REQUESTED.
- **2a. The client opens another client's project by URL or through the API.** Access is refused (NFR-S-CL01).
- **Throughout.** Internal comments, task assignments and employee data never appear in client pages or API responses (FR-CL08).

**Requirements:** FR-CL01, FR-CL02, FR-CL03, FR-CL04, FR-CL05, FR-CL06, FR-CL07, FR-CL08, NFR-S-CL01, NFR-S-CL02, NFR-AU-CL01, NFR-P-CL02 · **User stories:** US-20, US-21, US-22, US-41

---

### UC-16 — Receive and act on notifications

| Field | Value |
| --- | --- |
| Primary actor | Any user |
| Goal | Learn about events that need attention, and go straight to them. |
| Preconditions | The user is signed in. |

**Main success scenario**
1. Another use case creates a notification for the user. Each notification has a type, title, message and link.
2. The bell in the header shows the number of unread notifications.
3. The user opens the bell, or the full notification center, and sees their notifications, newest first.
4. The user selects a notification. The system marks it read and opens the linked page (the task, leave request, ticket, project or deliverable).
5. The user can mark all notifications as read.

**Alternative flows**
- **3a. The user has no notifications.** An empty state is shown.

**Requirements:** FR-E10, FR-E13, FR-E18, FR-TL11, FR-ITS-06, FR-PM11 · **User stories:** US-19

---

## 4. Use case to requirement summary

| Use case | Main requirements | User stories |
| --- | --- | --- |
| UC-01 Sign in | FR-E01, FR-SA03, NFR-S01, NFR-S02 | US-01, US-02, US-31 |
| UC-02 Manage own profile and skills | FR-E02, FR-E15, FR-E17 | US-03, US-34, US-35 |
| UC-03 Set up and run a project | FR-PM01 – FR-PM04, FR-PM10, FR-CL07 | US-06, US-07, US-08, US-36, US-39, US-42 |
| UC-04 Create and assign a task | FR-TL01 – FR-TL05, FR-PM08 | US-09, US-14, US-37 |
| UC-05 Work on a task | FR-E03 – FR-E05, FR-E09, FR-TL10 | US-10, US-32, US-33 |
| UC-06 Submit and review a task | FR-E06 – FR-E08, FR-TL06 – FR-TL08 | US-11, US-12, US-13 |
| UC-07 Monitor overdue work and risk | FR-TL09, FR-TL11, FR-PM05 – FR-PM07, FR-PM09 | US-15, US-23, US-38 |
| UC-08 Apply for leave | FR-E11, FR-E12, FR-PM11 | US-16, US-40 |
| UC-09 Review leave and reallocate | FR-TL12, FR-HR05 | US-17, US-14 |
| UC-10 Manage the organization | FR-HR01 – FR-HR04, FR-HR06 | US-04, US-05, US-18 |
| UC-11 Raise and resolve an IT ticket | FR-ITS-01 – FR-ITS-06, DR-ITS-01 – DR-ITS-04 | US-26, US-27, US-28 |
| UC-12 Administer accounts and access | FR-SA01 – FR-SA05, FR-SA08 | US-29, US-43 – US-46, US-48 |
| UC-13 Monitor security, audit, backups | FR-SA06, FR-SA07, FR-SA09, FR-SA10 | US-30, US-47, US-49, US-50 |
| UC-14 Executive oversight and reports | FR-EX01 – FR-EX05, FR-EX08 | US-24, US-25 |
| UC-15 Client portal | FR-CL01 – FR-CL08 | US-20, US-21, US-22, US-41 |
| UC-16 Notifications | FR-E10, FR-E13, FR-E18 | US-19 |

**Not covered by any use case** (deferred, see [FR_NFR.md](FR_NFR.md) §10.1): FR-TL13, FR-PM12, FR-E14, FR-E16, FR-EX06, FR-EX07, FR-EX09.
