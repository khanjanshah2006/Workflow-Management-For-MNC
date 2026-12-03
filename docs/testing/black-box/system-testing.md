# System and Acceptance Testing Report

## 1. Objective

Check, without looking at the code, that the deployed WorkSphere app meets its 50 user stories and
their 217 acceptance criteria, and handles invalid input and forbidden actions safely.

## 2. Scope

- **In scope:** all 50 user stories in [`docs/requirements/UserStories.md`](../../requirements/UserStories.md) and every one of
  their 217 acceptance criteria (acceptance cases), plus the main forms and workflows: leave
  application, task progress and review, task reassignment, comments, file upload, leave policies,
  login, MFA and lockout (black-box cases).
- **Out of scope:** load, usability and browser compatibility (covered in `../nfr/non-functional.md`);
  visual layout (covered in `../gui/gui-testing.md`); internal code paths (covered in `../white-box/`).
  Three response-time targets that appear in acceptance criteria (NFR-P01, NFR-P02, NFR-P-CL02) are
  measured once with DevTools as part of their acceptance case.
- **Not testable black-box:** the "as log volume grows" part of ST-AUD-04; the case itself passed on
  the current data volume. ST-ADM-16 could be run, because a scheduled backup had already failed on
  the live system, and it passed.
- **Blocked / not run:** ST-ADM-12 (*Blocked*: the Grant Elevated Access button never enables, D-02, so
  no grant could be created to test expiry), ST-PROF-07 (*Blocked*: needs the visibility toggle that does
  not exist, D-11) and BB-STT-16 (*Not run*: no screen lets one employee cancel another's leave request,
  and an API call needs a token).

## 3. Tools and environment

| Item | Value |
| --- | --- |
| Application URL | https://worksphere-mnc.vercel.app |
| Backend | https://worksphere-api-ku9x.onrender.com (Render free tier, ~1 min cold start); database on Supabase |
| Browser | Brave (Chromium) on macOS; second login in a Private Window |
| Test accounts | One demo account per role: Employee, Team Lead, PM, HR, Executive, IT Support, Admin, Client, plus a spare employee for lockout tests |
| Test case sheet | `docs/testing/black-box/system-test-cases.xlsx` |
| Test dates | 2 and 3 December 2026 |
| Tester | Tanvi Kakadiya (single tester) |

## 4. Method

### 4.1 Acceptance testing

Each acceptance criterion was turned into one or more test cases (`ST-*` IDs, *Acceptance* tab).
The *Traceability* tab lists all 217 criteria, one per row, with the tests that cover each one and
a result worked out from those tests, so every criterion is covered and its result is visible.

Each story then gets a verdict in the *Story summary* tab:

- *Accepted*: all its cases pass.
- *Partly accepted*: some pass, and at least one fails or could not be run.
- *Not accepted*: none pass.

### 4.2 Black-box techniques

| Technique | Where used | Cases |
| --- | --- | --- |
| Equivalence partitioning | Leave reason (valid / too short / too long / only spaces); leave dates (end before start / past / weekend only / overlapping); upload type (allowed / not allowed); empty comment; MFA code (5 digits / letters); progress (not a whole number) | 14 |
| Boundary value analysis | Leave reason 9/10/11 and 1,999/2,000/2,001 chars; leave balance 1/2 days; leave start today/yesterday; task progress −1/0/1/98/99/100; blocker reason 4/5/6; rejection feedback 9/10/11; reassign reason 9/10/11; comment 2,000/2,001; leave quota −1/0/366/367; upload 4.9/5/5.1 MB; lockout 4th/5th/6th attempt | 37 |
| Decision table | Login: 6 conditions, 7 rules (R1–R7) | 7 |
| State transition | Task: 7 allowed and 6 refused moves; leave request: 3 allowed and 4 refused moves | 20 |
| **Total** | | **78** |

### 4.3 Where the expected results come from

Expected results come only from sources a black-box tester can see:

- the user stories and the FR/NFR documents
- the team's testing brief
- the published API documentation (`/docs`)
- the app's own screens

No source code was used. All test data was created with a `TEST-` prefix.

| Limit | Source |
| --- | --- |
| Leave reason 10–2,000 characters | Testing brief |
| Blocker reason at least 5 characters | Testing brief |
| Upload at most 5 MB | Testing brief. Also checked in Admin > System parameters before running. [value found on live app] |
| Task progress 0–99 (100 only by submitting for review) | Testing brief and API docs |
| Reassign reason 10–1,000 characters | API docs |
| Comment 1–2,000 characters | API docs |
| MFA code exactly 6 digits | API docs |
| Leave quota 0–366 days | API docs |
| Rejection feedback at least 10 characters | Team design value (not in the requirements) |
| Lockout after 5 failed logins | Team design value (not in the requirements) |

### 4.4 Login decision table

Y = true, N = false, - = does not matter.

| | R1 | R2 | R3 | R4 | R5 | R6 | R7 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| C1 Email belongs to an account | N | Y | Y | Y | Y | Y | Y |
| C2 Account active | - | Y | Y | N | Y | Y | Y |
| C3 Account locked | - | Y | N | N | N | N | N |
| C4 Password correct | - | - | N | Y | Y | Y | Y |
| C5 Admin role | - | - | - | - | Y | N | Y |
| C6 MFA already set up | - | - | - | - | Y | - | N |
| **Action** | Generic error | Locked message | Error, count +1 | Inactive refusal | Ask for MFA code | Log in | Force MFA setup |
| **Test** | BB-DT-R1 | BB-DT-R2 | BB-DT-R3 | BB-DT-R4 | BB-DT-R5 | BB-DT-R6 | BB-DT-R7 |
| **Result** | Pass | Pass | Pass | Pass | Pass | Pass | Pass |

### 4.5 State transitions

Task workflow. Solid arrows are allowed moves; dotted arrows are invalid moves the app must refuse.

```mermaid
stateDiagram-v2
    [*] --> TODO
    TODO --> IN_PROGRESS: report progress (STT-01)
    IN_PROGRESS --> BLOCKED: flag blocker (STT-02)
    BLOCKED --> IN_PROGRESS: report progress (STT-03)
    IN_PROGRESS --> IN_REVIEW: submit (STT-04)
    IN_REVIEW --> DONE: approve (STT-05)
    IN_REVIEW --> REJECTED: reject (STT-06)
    REJECTED --> IN_REVIEW: resubmit (STT-07)
    DONE --> [*]
```

| Refused task move | Test |
| --- | --- |
| TODO → IN_REVIEW (submit) | BB-STT-08 |
| IN_PROGRESS → DONE (approve) | BB-STT-09 |
| Employee approves own task (wrong actor) | BB-STT-10 |
| DONE → IN_REVIEW (resubmit) | BB-STT-11 |
| BLOCKED → IN_REVIEW (submit) | BB-STT-17 |
| REJECTED → DONE (approve) | BB-STT-18 |

Leave request:

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> APPROVED: approve (STT-12)
    PENDING --> REJECTED: reject (STT-13)
    PENDING --> CANCELLED: owner cancels (STT-14)
    APPROVED --> [*]
    REJECTED --> [*]
    CANCELLED --> [*]
```

| Refused leave move | Test |
| --- | --- |
| APPROVED → CANCELLED | BB-STT-15 |
| Cancel someone else's request (wrong actor) | BB-STT-16 |
| REJECTED → APPROVED | BB-STT-19 |
| CANCELLED → APPROVED | BB-STT-20 |

The full state × event tables are in the *State transitions* tab of the sheet.

## 5. Results

| | Acceptance | Black-box | Total |
| --- | --- | --- | --- |
| Test cases | 108 | 78 | 186 |
| Passed | 85 | 76 | 161 |
| Failed | 21 | 1 | 22 |
| Blocked / Not run | 2 | 1 | 3 |
| Pass rate (of executed) | 80.2% | 98.7% | 88.0% |

**Acceptance criteria:** 217 of 217 covered by at least one test; 172 passed, 43 failed, 2 only partly verified (a criterion counts as failed if any test linked to it fails).

**User stories:** 30 Accepted · 15 Partly accepted · 5 Not accepted (of 50).

**Results by technique:**

| Technique | Run | Passed | Failed |
| --- | --- | --- | --- |
| Equivalence partitioning | 14 | 14 | 0 |
| Boundary value analysis | 37 | 36 | 1 |
| Decision table | 7 | 7 | 0 |
| State transition | 19 of 20 | 19 | 0 |

**Stories not fully accepted:**

| Story | Verdict | What fails |
| --- | --- | --- |
| US-01 User Login | Partly accepted | ST-AUTH-03: after signing out, the Back button shows the previous protected page (D-12). BB-BVA-25: the lock message only appears on the attempt after the 5th (D-24). |
| US-04 Employee Records | Partly accepted | HR cannot update an employee record after it is created (D-07). Deactivation works. |
| US-07 Manage Project Team | Partly accepted | A member added to a project cannot be removed (D-20); the roster shows 'Employee #id' instead of the name. |
| US-08 Project Milestones | Not accepted | Milestones can be added but not edited (D-18) and cannot be marked completed (D-19), so project progress never moves. |
| US-09 Create and Assign Task | Partly accepted | No notification is sent when a task is assigned at creation (D-09). |
| US-15 Monitor Overdue Work | Partly accepted | The Team Lead cannot see or filter overdue tasks (D-06). |
| US-16 Submit Leave Request | Partly accepted | Everything passed except BB-STT-16, which could not be run from the UI (no path, would need an API call). Minor D-16: the approve/reject confirmation is hidden under the side panel. |
| US-18 Manage Leave Policies | Partly accepted | The leave policy form has no region or office setting (D-08). |
| US-19 Task and Workflow Notifications | Partly accepted | No deadline reminder notification for a task due soon (D-10). |
| US-22 Review Deliverables | Not accepted | The deliverable's Download / View link returns an HTML page, not the file (D-22). Sign-off and feedback work. |
| US-33 Comment on Task | Partly accepted | The Team Lead cannot read task comments (D-13). |
| US-35 Restrict Workload Visibility | Not accepted | No visibility toggles exist (D-11); the role-based workload access check (ST-PROF-07) could not be run. |
| US-39 Cross-Project Workload View | Partly accepted | Workload is not shown when assigning or reassigning a task, only in a separate pop-up (D-17). |
| US-41 Export Client Reports | Partly accepted | The client report exports as PDF only; no spreadsheet (D-21). |
| US-42 Toggle Client-Visible Team Info | Not accepted | The PM has no client-visibility toggle and no default is stated (D-23). |
| US-43 Manage User Accounts | Partly accepted | The user list shows only the first 10 users (D-01). |
| US-45 Time-Bound Elevated Access | Not accepted | The Grant Elevated Access button never enables (D-02); expiry could not be tested (ST-ADM-12 Blocked). |
| US-46 Configure System Parameters | Partly accepted | session_timeout_minutes accepts an invalid value (D-03). |
| US-49 Real-Time Anomaly Alerts | Partly accepted | The failed-login alert threshold cannot be configured (D-04). |
| US-50 Backup & Recovery Management | Partly accepted | No on-demand backup from the admin UI (D-05). |

Screenshots of every failure are in [`screenshots/`](screenshots/), named by test ID.

## 6. Defects and conclusions

**Severity levels used:**

| Severity | Meaning |
| --- | --- |
| High | Blocks a core workflow or story, shows data to the wrong role, loses data, or breaks a security rule |
| Medium | The feature works but a rule, validation or notification is wrong; a workaround exists |
| Low | Wording, layout or minor usability problem; no effect on data or access |

| Defect ID | Test ID | What happens | Expected | Severity | Status |
| --- | --- | --- | --- | --- | --- |
| D-01 | ST-ADM-03 | User Admin list shows only the first 10 users: 'page 1 of 1 (32 total users)' and Next is disabled, although the API reports 4 pages | Pagination lets the admin reach all 32 users (page 2..4) | Medium | Open |
| D-02 | ST-ADM-05 | Grant Elevated Access button never becomes enabled, even with user, role, future expiry and reason all filled; no message explains why | Grant is saved with the chosen expiry and appears under Active Elevated Grants | High | Open |
| D-03 | ST-ADM-06 | System parameter session_timeout_minutes accepts a negative value (-5) and saves it | Invalid value refused with a range error; only positive minutes accepted | High | Open |
| D-04 | ST-ADM-14 | Failed-login alert threshold is not configurable anywhere in the admin UI | Admin can change the alert threshold (US-49 AC3), change saved and logged | Medium | Open |
| D-05 | ST-ADM-09 | No on-demand backup trigger in the admin UI; backups only run on the nightly schedule | Admin can start a backup now and see it complete (US-50 AC1) | Medium | Open |
| D-06 | ST-TASK-13 | Team Lead has no way to see or filter overdue tasks: past-due tasks are not marked and there is no Overdue filter or page | Overdue tasks clearly marked and filterable by the Team Lead (US-15 AC2, AC3) | Medium | Open |
| D-07 | ST-HR-02 | HR cannot update an employee record after creation: only the employment status can be changed; job title, department, phone and other fields are read-only | HR can update employee records (US-04 AC2), e.g. change the designation, and the update is saved | Medium | Open |
| D-08 | ST-LV-04 | Leave policy form has no region or office setting: policies cannot be associated with a region/office | HR defines leave policies per region/office (FR-HR06, US-18 AC3) | Medium | Open |
| D-09 | ST-TASK-02 | Assigning a task when it is created (Create Task with an assignee) sends no 'New Task Assigned' notification to the employee; reassigning does | Assigned employee receives a notification (US-09 AC6) | Medium | Open |
| D-10 | ST-NOTIF-02 | No deadline reminder notification for a task due within 24 hours | Employee receives a deadline notification for tasks about to be due (US-19 AC2) | Medium | Open |
| D-11 | ST-PROF-04 | Employees have no way to control who sees their workload/utilization percentage: no visibility toggles anywhere | Per-role visibility toggles (self, Team Lead, PM, HR, Senior Management) that take effect at once (US-35 AC1) | Medium | Open |
| D-12 | ST-AUTH-03 | After signing out, the Back button shows the previous authenticated page with its data (cached copy) until it is reloaded | After sign out, Back must not show protected pages or data (pages sent with no-store caching) | Medium | Open |
| D-13 | ST-TASK-15 | Team Lead cannot read task comments: comment notifications link to /tasks/{id}, a page that does not exist, and Team Tasks cards do not open a detail view | Comments are visible to the Team Lead and PM (US-33 AC2) | Medium | Open |
| D-14 | ST-TASK-08 | Evaluate button on a Kanban card shows 'Submitted by Employee #10', 'No deliverable URL attached' and 'No additional remarks' for a submission that has a file and remarks; the same review opened from the Review Queue tab is correct | Review dialog always shows submitter, file and remarks | Medium | Open |
| D-15 | ST-TASK-11 | Revise & Resubmit has no file upload: only remarks and an optional URL, the dialog says direct file resubmission is a pending backend capability | Employee can modify the work and resubmit it, including a corrected file (US-13 AC2) | Low | Open |
| D-16 | BB-STT-12 | In Leave Triage, Approve and Reject open their confirmation dialog underneath the side review panel; at a 1470 px wide window the Confirm & Approve button is covered and cannot be clicked. It becomes usable only after clicking outside the panel to close it | Confirmation dialog is shown on top and its Confirm button can be clicked at once | Medium | Open |
| D-17 | ST-DASH-06 | When a PM reassigns work, the assignee list shows no workload (open tasks across projects); the load is only in a separate Team Workload pop-up | Employee's total open load across all projects is shown before the assignment is confirmed (US-39 AC3) | Medium | Open |
| D-18 | ST-PROJ-07 | Milestones cannot be edited after creation; the card has no edit control | PM can edit a milestone's title (US-08) | Medium | Open |
| D-19 | ST-PROJ-08 | Milestone cannot be marked completed, so the milestone progress can never advance | PM marks a milestone completed; completed and pending look different (US-08) | High | Open |
| D-20 | ST-PROJ-05 | A member added to a project team cannot be removed; roster has no remove control | PM removes a member from the project (US-07) | High | Open |
| D-21 | ST-CLIENT-05 | Client can export the progress report only as PDF; no spreadsheet export | Client can export the progress report as PDF and as spreadsheet (US-41) | Medium | Open |
| D-22 | ST-CLIENT-04 | Deliverable Download / View link returns an HTML page (538 bytes) instead of the deliverable file | Client downloads the deliverable file (US-22) | Medium | Open |
| D-23 | ST-CLIENT-09 | PM has no per-project setting for whether clients see team roles, and no default is stated; clients see team names and roles in the PDF | PM screen states the default and has a per-project toggle; client sees exactly that (US-42) | Medium | Open |
| D-24 | BB-BVA-25 | On the 5th wrong password that locks the account, the login page shows the normal invalid-credentials error instead of an account-locked message | 5th wrong attempt shows the account-locked message with unlock time | Low | Open |

Open defects that are missing features are also listed as deferred or partly met in section 10 of [`FR_NFR.md`](../../requirements/FR_NFR.md).

**Totals:** 186 cases, 183 run, 161 passed, 22 failed, 2 blocked, 1 not run. 24 defects, all open: 4 High, 18 Medium, 2 Low.

**Conclusions:**

- **Solid areas:** login, lockout and MFA (all seven decision-table rules passed), role-based access (every refused page gave a 403 and no data), task creation, review and resubmission, leave requests and approvals (US-16: 27 of 28 cases passed, the other could not be run), the client portal's access rules, the audit log and the executive reports.
- **Where defects cluster:** project management (milestones cannot be edited or completed, team members cannot be removed: 2 of the 4 High defects), the admin console (D-02 grant button, D-03 invalid session timeout accepted) and several smaller features that are missing outright: client-visibility toggle, spreadsheet export, overdue filter, on-demand backup, region-based leave policies. Most failures are "feature missing or incomplete", not wrong calculations.
- **What the boundary and state-transition cases caught:** the happy-path cases passed for login, so only the boundary run found that the lock message appears one attempt late (D-24). The state-transition and leave-review cases found that the approve/reject confirmation is hidden under the side panel (D-16). Boundary values of the file-size and text limits all behaved correctly, including the 1 MB / 5 MB limit that the admin can change without a restart (ST-ADM-15).
- **Limits of this test:** one tester, on the live app. Many refusals were checked through the UI only, because a typed API address returns 401 for every role, so server-side messages were not seen for those cases. Response times (ST-CLIENT-10 932 ms, ST-AUD-04 645 ms) were measured with an in-page timer, not the DevTools Network tab. File contents of downloads were not checked except the client report PDF and the audit CSV. The seeded demo deliverable files do not exist on the server (D-22), so real deliverable uploads and downloads were tested only through the task-submission path.
