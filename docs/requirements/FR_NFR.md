# WorkSphere — Functional and Non-Functional Requirements

Version 2.0 · 2 Dec 2026 · Related documents: [User Stories](UserStories.md), [Use Cases](UseCases.md)

## 0. Introduction

### 0.1 Purpose and scope

This document lists every functional requirement (FR), non-functional requirement (NFR) and domain requirement (DR) for WorkSphere, the workflow management system for a multinational company. It covers nine roles: Employee, Team Lead, Project Manager, HR Manager, IT Support, System Administrator, Client, MNC Executive and Admin.

Section 10 lists the requirements that the current release only meets in part, or has deferred.

### 0.2 Conventions

- **"shall"** means the requirement is mandatory. **"should"** is not used.
- Every ID is defined **once**. Other sections refer to an ID without redefining it.
- **ID scheme:**

  | Prefix | Meaning |
  | --- | --- |
  | `FR-<role><nn>` | Functional requirement. Roles: E = Employee, TL = Team Lead, PM = Project Manager, HR = HR Manager, ITS = IT Support, SA = System Administrator, CL = Client, EX = MNC Executive. |
  | `NFR-<category><nn>` | System-wide NFR. Categories: P = performance, S = security, U = usability, R = reliability, AU = auditability, DI = data integrity, SC = scalability, A = availability, BR = backup and recovery. |
  | `NFR-HRnn`, `NFR-ITS-nn`, `NFR-<category>-CLnn` | NFRs specific to HR, IT Support or the Client portal. |
  | `DR-ITS-nn` | Domain requirement for IT support. |

- An ID that was withdrawn is never reused.

### 0.3 Definitions used in measurable requirements

| Term | Meaning |
| --- | --- |
| Normal load | Up to 100 users signed in at the same time, each making up to one request every 5 seconds. |
| Response time | Time from the browser sending a request to the page or data being fully shown, measured at the 95th percentile. |
| Authorized user | A signed-in user whose role, and whose organizational scope, allows the action (see NFR-S04). |
| Organizational scope | Employee: their own records. Team Lead: the teams they lead. Project Manager: the projects they manage. Client: the projects of their own client account. HR, Admin, Executive: the whole organization, read or write as stated per requirement. |
| Platform administrator | A user with the ADMIN or SYSTEM_ADMIN role. |
| Important action | Creating, updating or deleting a record; approving, rejecting or reassigning work or leave; changing a role, account state or system parameter; signing in. |

---

## 1. System-wide Non-Functional Requirements

These apply to every role. The role sections below list which ones matter most for each role.

| ID | Category | Requirement |
| --- | --- | --- |
| **NFR-P01** | Performance | The Project Manager's project status view, and every role's home page, shall load within 3 seconds under normal load. |
| **NFR-P02** | Performance | A task status update shall appear in the UI within 2 seconds of the server accepting it, under normal load. |
| **NFR-P03** | Performance | Under normal load, 95% of API requests shall complete within 1 second. Report generation (NFR-P-CL02) is excluded. |
| **NFR-S01** | Security | User passwords shall be stored only as salted hashes from a strong algorithm (bcrypt or stronger), never in plain text. |
| **NFR-S02** | Security | Every platform administrator account shall complete multi-factor authentication (a TOTP code) to sign in. |
| **NFR-S03** | Security | An administrative session shall end after 15 minutes without user activity. |
| **NFR-S04** | Security | A user shall see and change only the data that their role and organizational scope allow. This applies to both the UI and the API, and the server shall reject other requests with HTTP 403. |
| **NFR-U01** | Usability | Every page for a given role shall use the same sidebar, header and page layout. |
| **NFR-U02** | Usability | Task status, priority, deadline and the next action required shall be shown on every task card and task detail view. |
| **NFR-U03** | Usability | When input is invalid, the form shall show a message next to the field, saying what is wrong and how to fix it. |
| **NFR-U04** | Usability | A Team Lead shall be able to review and approve a submitted task in no more than 3 clicks from their home page. |
| **NFR-U05** | Usability | The task list, the leave request form and notifications shall work on a 375-pixel-wide phone screen, with the same functions as on desktop. |
| **NFR-R01** | Reliability | An operation that fails part-way shall leave no partial changes in the database: all writes for one request run in one transaction. |
| **NFR-R02** | Reliability | A scheduled job (overdue sweep or backup) that fails shall record the failure and alert platform administrators. |
| **NFR-R03** | Reliability | When an operation cannot be completed, the system shall show an error message saying what failed. It shall never fail silently. |
| **NFR-R04** | Reliability | When an employee has chosen more than one notification channel and delivery on the primary channel fails, the system shall try the next channel. |
| **NFR-AU01** | Auditability | Every important action shall record the user who performed it and a UTC timestamp. |
| **NFR-AU02** | Auditability | The system shall keep the full chronological history of status changes for tasks, leave requests, support tickets and projects. |
| **NFR-AU03** | Auditability | Audit records shall be write-once: no user, including administrators, shall be able to edit or delete them, and any tampering shall be detectable. |
| **NFR-AU04** | Auditability | Every administrative action (role assignment, privilege elevation, account state change, configuration edit) shall record the user ID, IP address, action type and UTC timestamp. |
| **NFR-DI01** | Data Integrity | Identifiers that must be unique shall be enforced as unique by the database: email, employee code, project code and ticket number. |
| **NFR-DI02** | Data Integrity | The system shall reject invalid relationships, for example assigning a task or project to an inactive or out-of-scope employee. |
| **NFR-DI03** | Data Integrity | All user input shall be validated on the server (required fields, lengths, formats and date order) before it is stored. |
| **NFR-DI04** | Data Integrity | User accounts and employees linked to tasks, projects or audit records shall be deactivated, not hard-deleted. |
| **NFR-SC01** | Scalability | Adding more employees, projects, tasks or workflow records shall not require changing the data model. |
| **NFR-SC02** | Scalability | Historical project, task, workflow and audit records shall be kept (soft-deleted, not removed) for at least the life of the system. |
| **NFR-SC03** | Scalability | The user directory and the role-permission check shall support 10,000 active accounts, with session validation completing within 100 ms. |
| **NFR-A01** | Availability | The administrative subsystem shall have 99.9% uptime, measured monthly, excluding maintenance windows announced in advance. |
| **NFR-BR01** | Backup & Recovery | The database shall be backed up automatically every day, so that no more than 24 hours of data can be lost (RPO < 24 h). |
| **NFR-BR02** | Backup & Recovery | There shall be a documented procedure to restore full service from a backup within 2 hours (RTO ≤ 2 h). |

---

## 2. HR Manager

### 2.1 Functional Requirements

| ID | Requirement |
| --- | --- |
| **FR-HR01** | The system shall allow the HR Manager to create employee records, update them and deactivate them. |
| **FR-HR02** | The system shall allow the HR Manager to assign employees to departments. |
| **FR-HR03** | The system shall allow the HR Manager to create teams within a department, add and remove team members, and assign or change the Team Lead. |
| **FR-HR04** | The system shall allow the HR Manager to view the organizational hierarchy of departments, teams, employees and their Team Leads. |
| **FR-HR05** | The system shall allow the HR Manager to view all leave requests, and approve or reject pending ones, according to the leave policies. |
| **FR-HR06** | The system shall allow the HR Manager to define leave types, with a yearly quota and paid / unpaid status for each, and to activate or deactivate them. Region- or office-specific policies are deferred (section 10). |

### 2.2 HR-specific Non-Functional Requirements

| ID | Category | Requirement |
| --- | --- | --- |
| **NFR-HR01** | Confidentiality | Employee and leave information shall be visible only to HR, to Admin, and to the employee's own Team Lead and Project Managers (NFR-S04). |
| **NFR-HR02** | Auditability | Every change to employee records, teams and leave policies shall be audited according to NFR-AU01. |
| **NFR-HR03** | Data Integrity | Employee, department, team and leave-policy records shall be validated (NFR-DI03), and incomplete records shall be rejected. |

**Also applies:** NFR-S04, NFR-DI01, NFR-DI04.

---

## 3. Team Lead

### 3.1 Functional Requirements

| ID | Requirement |
| --- | --- |
| **FR-TL01** | The system shall allow a Team Lead to view the members of their team. |
| **FR-TL02** | The system shall allow a Team Lead to view tasks assigned to members of their team. |
| **FR-TL03** | The system shall allow a Team Lead to create a task within a project and assign it to an eligible team member. |
| **FR-TL04** | The system shall allow a Team Lead to set or modify a task's deadline and priority. |
| **FR-TL05** | The system shall allow a Team Lead to reassign a task to another eligible team member. |
| **FR-TL06** | The system shall allow a Team Lead to review a submitted task. |
| **FR-TL07** | The system shall allow a Team Lead to approve a submitted task. |
| **FR-TL08** | The system shall allow a Team Lead to reject a submitted task. Giving a reason is mandatory. |
| **FR-TL09** | The system shall display overdue tasks belonging to the Team Lead's team. |
| **FR-TL10** | The system shall display aggregate team task progress for a selected project. |
| **FR-TL11** | The system shall notify the Team Lead when a team task is submitted for review or becomes overdue. |
| **FR-TL12** | Before a Team Lead approves a leave request, the system shall show together: the employee's leave balance, teammates on leave at the same time, and the employee's tasks due during the leave. |
| **FR-TL13** | The system shall allow a Team Lead to view logged hours by employee and by project for a selected period. *(Deferred — section 10.)* |

**Applicable NFRs:** NFR-P02, NFR-U02, NFR-U04, NFR-S04, NFR-AU01, NFR-AU02.

---

## 4. Project Manager

### 4.1 Functional Requirements

| ID | Requirement |
| --- | --- |
| **FR-PM01** | The system shall allow a Project Manager to create a project with a name, description, start date and target end date. |
| **FR-PM02** | The system shall allow a Project Manager to update project information, and to move the project through the status lifecycle: PLANNED → ACTIVE → ON_HOLD / COMPLETED / CANCELLED. |
| **FR-PM03** | The system shall allow a Project Manager to add authorized employees and Team Leads to a project, and to remove them from it. |
| **FR-PM04** | The system shall allow a Project Manager to define project milestones with target dates, and to mark them completed. |
| **FR-PM05** | The system shall allow a Project Manager to view the overall project status, including counts of completed, in-progress and overdue tasks. |
| **FR-PM06** | The system shall allow a Project Manager to monitor deadlines and see overdue tasks and at-risk milestones. |
| **FR-PM07** | The system shall allow a Project Manager to view tasks that have been rejected at least N times. N is a system parameter, with a default of 2. |
| **FR-PM08** | The system shall allow a Project Manager to reassign or escalate work when project progress is at risk. |
| **FR-PM09** | The system shall allow a Project Manager to view a project progress dashboard. |
| **FR-PM10** | Before assigning new work to an employee, the system shall allow a Project Manager to view that employee's total task load across all projects. |
| **FR-PM11** | When a team member on a project submits a leave request, the system shall automatically notify the project's Project Manager and the member's Team Lead. |
| **FR-PM12** | The system shall allow a Project Manager to view logged hours by employee and by project for a selected period. *(Deferred — section 10.)* |

**Applicable NFRs:** NFR-P01, NFR-SC01, NFR-S04, NFR-DI02, NFR-U01, NFR-AU02, NFR-R03.

---

## 5. IT Support

### 5.1 Functional Requirements

| ID | Requirement |
| --- | --- |
| **FR-ITS-01** | The system shall allow any employee to report a technical issue with a subject, description, category and priority. |
| **FR-ITS-02** | The system shall allow IT Support to view and track support tickets, and update their status through the lifecycle in DR-ITS-02. |
| **FR-ITS-03** | The system shall allow IT Support to assign, reassign and prioritize support tickets. |
| **FR-ITS-04** | The system shall allow IT Support to add troubleshooting notes, and to mark tickets resolved or closed. |
| **FR-ITS-05** | The system shall allow IT Support to escalate an unresolved ticket to the System Administrator, with a reason. The ticket's notes and history go with the escalation. |
| **FR-ITS-06** | When the status of a ticket changes, the system shall notify the employee who reported it. |

### 5.2 IT Support-specific Non-Functional Requirements

| ID | Category | Requirement |
| --- | --- | --- |
| **NFR-ITS-01** | Security | Ticket details shall be visible only to the reporter, to IT Support, and to platform administrators. |
| **NFR-ITS-02** | Security | IT Support shall not be able to access HR, leave, project or task data (NFR-S04). |
| **NFR-ITS-03** | Performance | The ticket queue and ticket detail views shall load within 3 seconds under normal load. |
| **NFR-ITS-04** | Reliability | A submitted or updated ticket shall be stored in full, or not at all (NFR-R01). |
| **NFR-ITS-05** | Usability | When a ticket operation fails, the system shall say why (NFR-R03). |
| **NFR-ITS-06** | Auditability | Every ticket assignment, status change, escalation and resolution shall be recorded in the ticket's activity history and in the audit log. |

### 5.3 Domain Requirements

| ID | Requirement |
| --- | --- |
| **DR-ITS-01** | Every technical issue shall be recorded as a support ticket with a unique ticket number, the reporter, and the creation time. |
| **DR-ITS-02** | A support ticket shall follow this lifecycle: open → in_progress → resolved → closed, with escalated as a branch from open or in_progress. A resolved ticket may be reopened. |
| **DR-ITS-03** | Tickets shall be prioritized as LOW, MEDIUM, HIGH or CRITICAL, according to urgency and the number of users affected. |
| **DR-ITS-04** | An issue that IT Support cannot resolve shall be escalated to the System Administrator, together with its troubleshooting notes. |
| **DR-ITS-05** | Access to employee and support information shall follow organizational roles (NFR-S04). |

---

## 6. System Administrator

### 6.1 Functional Requirements

| ID | Requirement |
| --- | --- |
| **FR-SA01** | The system shall allow a System Administrator to create, view, edit, activate and deactivate user accounts. |
| **FR-SA02** | The system shall allow a System Administrator to assign, change and revoke a user's role. |
| **FR-SA03** | The system shall enforce role-based access control on every API endpoint, using the user's current role on each request. |
| **FR-SA04** | The system shall allow a System Administrator to grant a temporary elevated role with a mandatory expiry time. The role is revoked automatically at expiry, and can also be revoked early. |
| **FR-SA05** | The system shall allow a System Administrator to view and edit system-wide parameters, each with a key, value and value type. |
| **FR-SA06** | The system shall keep a chronological audit trail of all administrative actions, role changes, account state changes and workflow overrides. |
| **FR-SA07** | The system shall allow a System Administrator to search and filter audit records by user, date-time range, action, entity, entity ID, IP address and free text, and to export them as CSV. |
| **FR-SA08** | The system shall allow a System Administrator to unlock a locked account and to reset a user's password. |
| **FR-SA09** | The system shall alert System Administrators to security events: repeated failed sign-ins (5 within 15 minutes), account lockouts, and off-hours administrative access. |
| **FR-SA10** | The system shall allow a System Administrator to start a database backup on demand, and to view the status of scheduled backups. |

**Applicable NFRs:** NFR-S01, NFR-S02, NFR-S03, NFR-AU03, NFR-AU04, NFR-BR01, NFR-BR02, NFR-A01, NFR-SC03, NFR-DI04.

---

## 7. Client

### 7.1 Functional Requirements

| ID | Requirement |
| --- | --- |
| **FR-CL01** | The system shall allow an authorized client to sign in to a separate client portal that shows only client pages. |
| **FR-CL02** | The system shall show a client only the projects, milestones and deliverables of their own client account. |
| **FR-CL03** | The system shall show the client each project's milestone status, percentage complete, and risk indicators. |
| **FR-CL04** | The system shall allow a client to view and download deliverables that the project team has shared with the client. |
| **FR-CL05** | The system shall allow a client to accept a shared deliverable, or request changes to it, with written feedback. |
| **FR-CL06** | The system shall allow a client to export a progress summary of their project as a PDF or as a spreadsheet (CSV). |
| **FR-CL07** | The system shall allow a Project Manager to switch, for each project, whether the client can see team roles and lead contacts. It is off by default. |
| **FR-CL08** | The system shall prevent clients from accessing internal task assignments, employee profiles, internal comments and unshared project notes. |

### 7.2 Client-specific Non-Functional Requirements

| ID | Category | Requirement |
| --- | --- | --- |
| **NFR-S-CL01** | Security | No client shall be able to view the data, deliverables or projects of another client account, through either the UI or the API. |
| **NFR-S-CL02** | Security | Internal comments, drafts and employee metrics shall be removed from every client-facing page and API response. |
| **NFR-P-CL01** | Performance | The client portal overview and milestone screens shall load within 3 seconds under normal load. |
| **NFR-P-CL02** | Performance | A client PDF progress report shall be generated within 4 seconds of the request. |
| **NFR-U-CL01** | Usability | A first-time client, without help, shall be able to find a deliverable and submit feedback on it within 5 minutes. |
| **NFR-AU-CL01** | Auditability | Each time a client submits feedback, accepts a deliverable or requests changes, an audit entry with a timestamp shall be recorded. |
| **NFR-A-CL01** | Availability | The client portal shall be available 24/7, with at least 99.5% uptime measured monthly, excluding maintenance windows announced in advance. |

---

## 8. MNC Executive

### 8.1 Functional Requirements

| ID | Requirement | Status |
| --- | --- | --- |
| **FR-EX01** | The system shall provide an MNC Executive with a dashboard summarizing active projects across the organization. | Validated |
| **FR-EX02** | The system shall show an MNC Executive organization-level KPIs for projects and tasks. | Validated |
| **FR-EX03** | The system shall show an MNC Executive the projects that are delayed, at risk or escalated. | Validated |
| **FR-EX04** | The system shall show an MNC Executive summarized performance by department. | Validated |
| **FR-EX05** | The system shall allow an MNC Executive to generate management reports, in PDF or CSV, for a selected period. | Validated |
| **FR-EX06** | The system shall show an MNC Executive resource utilization across projects, departments or teams. | Deferred (section 10) |
| **FR-EX07** | The system shall allow an MNC Executive to compare performance across time periods. | Deferred (section 10) |
| **FR-EX08** | The system shall allow an MNC Executive to drill down from the organization view to one department and its projects. | Validated |
| **FR-EX09** | The system shall show an MNC Executive project dependencies that may affect organizational progress. | Deferred (section 10) |

The Executive has read-only access to operational data.

**Applicable NFRs:** NFR-S04, NFR-SC01, NFR-SC02, NFR-AU01, NFR-AU02, NFR-P01.

---

## 9. Employee

### 9.1 Functional Requirements

| ID | Requirement |
| --- | --- |
| **FR-E01** | The system shall allow an employee to sign in with a unique email address and password. |
| **FR-E02** | The system shall allow an employee to view their profile, and to update the profile fields the organization permits. |
| **FR-E03** | The system shall display all tasks currently assigned to the signed-in employee. |
| **FR-E04** | The system shall allow an employee to view a task's details: description, deadline, priority, project and attached files. |
| **FR-E05** | The system shall allow an employee to set an assigned task to IN_PROGRESS or BLOCKED. BLOCKED requires a reason of at least 5 characters. |
| **FR-E06** | The system shall allow an employee to submit a completed task for review, with remarks and an optional file attachment of up to 5 MB. |
| **FR-E07** | The system shall allow an employee to view the reviewer's feedback and the reason for any rejection. |
| **FR-E08** | The system shall allow an employee to revise and resubmit a rejected task. |
| **FR-E09** | The system shall allow an employee to add comments to an assigned task. |
| **FR-E10** | The system shall notify an employee when a task is assigned or reassigned to them, approved, rejected, nearing its deadline, or overdue. |
| **FR-E11** | The system shall allow an employee to view their leave balance for each leave type, see the status and history of their leave requests, and cancel a pending request. |
| **FR-E12** | The system shall allow an employee to submit a leave request with dates, leave type and a reason. |
| **FR-E13** | The system shall notify an employee immediately when they are added to a project or project team, or removed from one. |
| **FR-E14** | The system shall allow an employee to choose their preferred notification channels (in-app or email) for assignment, leave and approval notifications. *(Deferred — section 10.)* |
| **FR-E15** | The system shall allow an employee to propose a change to their skill profile (add, update or remove a skill). The proposal goes to HR or their Team Lead for approval. |
| **FR-E16** | The system shall allow an employee to log time against an assigned task. *(Deferred — section 10.)* |
| **FR-E17** | The system shall show an employee's workload only to: the employee, HR, Admin, their Team Lead, and the Project Managers of projects they are staffed on. |
| **FR-E18** | The system shall notify affected employees when a project's status or milestones change, or when a task's requirements change. |

**Applicable NFRs:** NFR-U02, NFR-U05, NFR-P02, NFR-S04, NFR-R04.

---

## 10. Requirement status for the release (2 Dec 2026)

All requirements not listed below are implemented in the release deployed on 2 Dec 2026.

### 10.1 Deferred (not in this release)

| ID | Reason / what exists instead |
| --- | --- |
| FR-TL13, FR-PM12, FR-E16 | Time tracking was left out of the final project scope. |
| FR-E14, NFR-R04 | Notifications are in-app only. Choosing a channel, and email delivery, are not built. |
| FR-HR06 (region / office part) | Leave types and yearly quotas apply company-wide. |
| FR-EX06, FR-EX07, FR-EX09 | Executive utilization, period comparison and dependency views were never validated (see the elicitation notes), and so were not built. |
| FR-E18 | No notification is sent when a project's status or a milestone changes. |

### 10.2 Partly met

| ID | What is met | What is missing |
| --- | --- | --- |
| FR-PM03, FR-E13 | Adding employees to a project or project team, with a notification. | Removing someone from a project through the API, and the matching notification. |
| FR-E10 | Assigned, reassigned, approved, rejected, overdue and deadline-missed notifications. | A reminder before the deadline. |
| FR-CL03 | Milestone status and percentage complete. | Risk indicators on the client view. |
| FR-CL06 | PDF export. | Spreadsheet (CSV) export for clients. |
| FR-SA05 | Parameters are stored, edited and audited. Features read some of them, for example `REPEATED_REJECTION_THRESHOLD`. | Session timeout, password policy, upload limit and maintenance mode are read from deployment settings, not from these parameters. |
| FR-SA08 | An admin can unlock an account, and set a new password (which also clears the lockout). | Self-service password recovery, and temporary passwords that must be changed on first use. |
| FR-SA09 | Alerts for failed-sign-in bursts and lockouts. Thresholds can be changed in the deployment settings (`FAILED_LOGIN_THRESHOLD`, `FAILED_LOGIN_WINDOW_MINUTES`), not from the admin screens. | Detection of off-hours administrative access. |
| NFR-S02 | TOTP MFA is available to every admin account. | It is enforced only when the deployment setting `ENFORCE_ADMIN_MFA` is true; the default is false. |
| NFR-S03 | Access tokens expire after 60 minutes. | A 15-minute idle timeout for admin sessions. |
| NFR-AU03 | No API or page can edit or delete audit records. | Cryptographic tamper-evidence. |
| NFR-U03 | Sign-in and ticket forms show a message next to the field. | The leave form disables Submit for a too-short reason without saying why. |
| NFR-R01 | Each service operation commits once and rolls back on error. | Most audit-log writes commit on their own, so an audit row can be saved separately from the change it records. |
| NFR-R02 | A failed scheduled backup is recorded and raises an admin alert. | A failed overdue sweep is not recorded or alerted inside the app. |

### 10.3 Targets to be measured in system testing

NFR-P01, NFR-P02, NFR-P03, NFR-P-CL01, NFR-P-CL02, NFR-SC03, NFR-A01, NFR-A-CL01, NFR-BR02 and NFR-U-CL01 are stated as measurable targets. Their results will be recorded in the system test report.

---

## Change log

| Version | Change |
| --- | --- |
| 1.0 | Requirements per role, gathered during elicitation. |
| 2.0 | Made consistent, complete and unambiguous:<br>• Every system-wide NFR is now defined once, in section 1.<br>• NFR-S03 has a single meaning (the admin idle timeout). It was also used for RBAC, which is now FR-SA03 and NFR-S04.<br>• Added the missing IDs: FR-E11, NFR-P03, NFR-U03, NFR-R01, NFR-R02, NFR-DI01, NFR-DI03 and NFR-SC02.<br>• Replaced vague wording with measurable targets (section 0.3).<br>• Resolved the executive validation status.<br>• Added the release status of each requirement (section 10). |
