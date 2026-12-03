# WorkSphere: GUI test checklist

How to use: work top to bottom. For each row set **Status** to `PASS`, `FAIL` (add the bug id) or `N/A`, and note the tool, tester and date. Only list a tool in the report once it has actually been run.

Roles: Employee, Team Lead (TL), PM, HR, IT Support, Executive, Admin, System Admin, Client.
Status legend: ☐ not run, ✔ pass, ✘ fail (bug id), – not applicable.

## Tools

| Purpose | Tool | Used? |
|---|---|---|
| End-to-end GUI automation | Playwright (`frontend/e2e`, Chromium, Firefox, WebKit) | ☐ |
| Manual role walkthrough | Browser, scripted steps below | ✔ |
| Accessibility | axe DevTools (axe-core), WAVE | ☐ |
| Performance / best practice | Lighthouse (Chrome DevTools) | ☐ |
| Responsive | Chrome DevTools device mode | ☐ |
| Cross-browser / real devices | Playwright browsers; BrowserStack (optional) | ☐ |
| Security scan (not GUI) | OWASP ZAP (optional) | ☐ |

## Fixed script for every role (repeat after each fix)

1. Sign in; wrong password shows a clear error. 2. Open every sidebar tab; no console errors, no blank page.
3. Do the role's main action. 4. Try one invalid input. 5. Open one page you must NOT reach by URL (expect 403).
6. Sign out; Back button must not show the old page.

## Phase 1: Role coverage

| # | Item | Tool | Status |
|---|---|---|---|
| 1.1 | Client: nav, projects, deliverables, sign-off, PDF | Manual | ✔ |
| 1.2 | Employee: nav, tasks, leave, support, profile | Manual | ✔ |
| 1.3 | Team Lead: nav, tasks, review, leave triage | Manual | ✔ |
| 1.4 | PM: nav, projects, milestones, roster, risk dashboard | Manual | ✔ |
| 1.5 | HR: nav, employees, teams, leave policies | Manual | ✔ |
| 1.6 | IT Support: queue, claim, note, resolve, close, escalate | Manual | ✔ |
| 1.7 | Executive: console, drilldown, PDF report | Manual | ✔ |
| 1.8 | Admin: user admin, security ops | Manual | ✔ (partly) |
| 1.9 | System Admin: every tab, escalated-ticket queue | Manual | ☐ |
| 1.10 | Re-walk every role after the fixes | Manual + Playwright | ☐ |

## Phase 2: User stories

| Story | What to check | Status |
|---|---|---|
| US-01 Login | Valid, invalid, locked account, session restore on refresh | ☐ |
| US-02 Role-based access | Every role versus every route (403 where expected) | ✔ (UI audit) |
| US-03 Employee profile | Edit phone and bio, emergency contact saves and shows | ✘ R2-1, R2-2 |
| US-04 Employee records | HR add, edit, deactivate, search, filter, page 2 | ☐ |
| US-05 Departments and teams | Create, edit, disband, change lead, add and remove members | ☐ |
| US-06 Create project | Fields, dates, client, PM, validation | ✔ |
| US-07 Project team | Add, remove, inactive blocked | ✘ R2-29 |
| US-08 Milestones | Create, edit, complete, progress shown | ✘ R2-28 |
| US-09 Create and assign task | All fields, notification | ✔ |
| US-10 Update progress | 0–99, blocked reason | ✔ |
| US-11 Submit task | Remarks, file, 5 MB limit | ✔ |
| US-12 Review task | Approve, reject with reason | ✔ |
| US-13 Resubmit | Feedback, attempt history | ✔ |
| US-14 Reassign | Both notifications, history | ✔ |
| US-15 Overdue work | Overdue tags, filter, notifications | ☐ |
| US-16 Submit leave | Balance, dates, status | ✔ |
| US-17 Leave conflicts | Conflicting tasks, coverage | ✔ |
| US-18 Leave policies | Create, edit, deactivate | ☐ |
| US-19 Notifications | Bell, list, filters, mark read | ☐ (partly) |
| US-20 Client portal | Own projects only | ✔ |
| US-21 Project progress | Milestones, no internal detail | ✔ |
| US-22 Deliverables | List, download, feedback, sign-off | ✘ R2-53 |
| US-23 PM dashboard | Tiles, filters | ☐ |
| US-24 Executive dashboard | KPIs, drilldown, read only | ✔ |
| US-25 Management reports | Generate, archive, PDF, CSV | ✔ (PDF) |
| US-26 to US-28 Support tickets | Raise, manage, escalate | ✔ (partly) |
| US-29 User administration | Create, role change, activate | ✘ G-1 (list/search/filters ✔; create, role change not run) |
| US-30 Audit log | Search, filter | ✔ |
| US-31 Admin MFA | Setup, login with code | ☐ |
| US-32, US-33 Task details, comments | Open, post | ✔ |
| US-34 Skill proposals | Propose, approve, reject | ☐ |
| US-35 Workload visibility | Who can see what | ☐ |
| US-36 Project status | Valid transitions | ✔ |
| US-37 Team view | Members, tasks, filters | ✔ |
| US-38 Repeated rejection | List, filter, link to history | ☐ |
| US-39 Cross-project workload | Open tasks before assigning | ✘ R2-31, R2-33 |
| US-40 Leave notification to PM/TL | Fires on submit | ✔ |
| US-41 Client export | PDF and spreadsheet | ✘ R2-49 |
| US-42 Client team-visibility toggle | Per project, default, immediate | ☐ |
| US-43 to US-45 | Accounts, roles, time-bound elevated access | ✘ G-1, G-3 (grant needs System Admin sign-in to finish) |
| US-46 System parameters | Edit, invalid values | ☐ (list ✔, G-2; edit not run) |
| US-47 Audit search and export | Filters, CSV | ☐ |
| US-48 Unlock and password recovery | Unlock, reset, forced change | ✔ (reset) |
| US-49 Anomaly alerts | Failed-login burst shows alert | ☐ |
| US-50 Backups | Trigger, status | ☐ |

## Phase 3: Forms and input (every form)

| # | Item | Status |
|---|---|---|
| 3.1 | Empty required fields show messages | ☐ |
| 3.2 | Too short and too long values | ☐ |
| 3.3 | Wrong formats (email, phone, date) | ☐ |
| 3.4 | Special characters, emoji, a pasted script tag shows as plain text | ☐ |
| 3.5 | Double-click Submit creates only one record | ☐ |
| 3.6 | Refresh or close during saving | ☐ |
| 3.7 | File upload: over 5 MB, wrong type, empty file | ✔ (partly) |

## Phase 4: Sessions and navigation

| # | Item | Status |
|---|---|---|
| 4.1 | Back button after sign out shows no private page | ☐ |
| 4.2 | Session expiry sends to sign in, then returns to the page | ☐ |
| 4.3 | Deep link while signed out | ☐ |
| 4.4 | Same account in two tabs | ☐ |
| 4.5 | Temporary password forces a change; Back cannot bypass | ✔ (partly) |
| 4.6 | Unknown URL shows "Page not found" | ✘ R2-55 |

## Phase 5: Look and feel

| # | Item | Status |
|---|---|---|
| 5.1 | Light and dark theme on every page | ☐ |
| 5.2 | Empty, loading and error states | ☐ |
| 5.3 | Long names and text do not break tables or cards | ☐ |
| 5.4 | Responsive 375 / 768 / desktop: menu, tables, dialogs | ☐ |
| 5.5 | Dialog footers aligned (R2-20, R2-22, R2-23) | ✘ |
| 5.6 | Sidebar footer stays put on long pages (R2-4) | ✘ |
| 5.7 | Favicon visible (R2-7) | ✘ |

## Phase 6: Accessibility and performance

| # | Item | Tool | Status |
|---|---|---|---|
| 6.1 | Keyboard only: tab order, focus ring, Escape closes dialogs | Manual | ☐ |
| 6.2 | Labels and screen-reader names (radio buttons, icon buttons) | axe, WAVE | ☐ |
| 6.3 | Colour contrast, both themes | axe, Lighthouse | ☐ |
| 6.4 | Lighthouse scores for login, dashboard, tasks | Lighthouse | ☐ |
| 6.5 | Cold-start and slow-load behaviour (R2-3, R2-41) | Manual | ☐ |

## Phase 7: Browsers

| Browser | Login | Main flows | Status |
|---|---|---|---|
| Chrome | ✔ | ✔ | ✔ |
| Edge | ☐ | ☐ | ☐ |
| Firefox | ☐ | ☐ | ☐ |
| Safari (WebKit) | ☐ | ☐ | ☐ |

## Phase 8: Automate and report

| # | Item | Status |
|---|---|---|
| 8.1 | Commit the Playwright suite and run it in CI | ☐ |
| 8.2 | Playwright covers: login per role, role routes (403), task and leave flows | ☐ |
| 8.3 | Write the results table, screenshots and bug list here | ☐ |

## Bug references

Open bugs are in the QA log (`.claude/qa/bug-log.md`, local): R2-1 to R2-70, E-1 to E-23, design issue D-1.
