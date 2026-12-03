# GUI Testing Report

## 1. Objective

Check that WorkSphere's screens behave correctly for the user: fields, buttons, messages, menus, page access by role, and layout on a phone. GUI testing is black-box testing: the tests use the app only through what is on screen, never through the code.

## 2. Scope

| Area | User stories | What is checked |
| --- | --- | --- |
| Sign-in and sign-out | US-01, US-48 | Fields, empty and wrong input, landing page per role, sign-out |
| Menu and page access | US-02 | Menu items per role, 403 page for other roles' pages, theme switch |
| Apply for leave | US-16 | Working-day count, character counter, reason boundary, submit and cancel |
| Raise an IT ticket | US-26 | Submit button state, subject boundary, dialog close, ticket created |
| Review a deliverable (Team Lead) | US-13, US-14 | Approve and Reject buttons, mandatory feedback boundary |
| Phone screen | NFR (usability) | Collapsed menu, no sideways scrolling |

Out of scope for automation: PM, HR, Executive, Client and Admin workflows beyond sign-in and access. These are covered by the system test cases and the manual checklist in section 7.

## 3. Tools and environment

| Item | Value |
| --- | --- |
| Tool | Playwright 1.65.1 (`@playwright/test`) |
| Scripts | `frontend/e2e/*.spec.js`, run with `npm run test:e2e` ([how to run](../../../frontend/e2e/README.md)) |
| Browsers | Desktop Chromium engine (Microsoft Edge), Pixel 7 phone viewport |
| App under test | Local build of `develop` with the new UI, backend seeded with the rich demo data |
| Date | 1 Dec 2026 |

## 4. Method

- **Find elements the way a user does:** by visible label and role (`getByLabel("Work email")`, `getByRole("button", { name: "Sign in" })`), not by CSS classes. The tests therefore survive a restyle of the UI, and they also check that labels are linked to their fields correctly (an accessibility requirement).
- **Boundary values** on every length rule: leave reason 9 / 10 characters, ticket subject 4 / 5, rejection feedback 9 / 10.
- **Equivalence classes:** valid input, too short, empty, only spaces.
- **Role-based access:** each role signs in and must land on its own home; pages of other roles must show the 403 page.
- **Independent and repeatable:** each role signs in once and the session is reused; a test that creates data (a leave request) cancels it at the end; tests that create data are switched off on the live app.
- **Evidence:** Playwright saves a screenshot and a step-by-step trace of every failure in the HTML report.

## 5. Results

**35 of 35 passed** (3 sign-in setup steps and 32 GUI tests), on two runs in a row, in about 50 seconds each. One of the 32 is marked as a known defect (GUI-D1), so it counts as passing while the defect is open.

| ID | Test | Story | Result |
| --- | --- | --- | --- |
| GUI-01 | Sign-in shows email and password fields (password hidden) and an enabled Sign in button | US-01 | Pass |
| GUI-02 | Submitting an empty sign-in form shows an error under each field | US-01 | Pass |
| GUI-03 | A wrong password shows an error and stays on sign-in | US-01 | Pass |
| GUI-04 | Employee lands on /dashboard | US-02 | Pass |
| GUI-05 | Team Lead lands on /dashboard | US-02 | Pass |
| GUI-06 | Project Manager lands on /dashboard | US-02 | Pass |
| GUI-07 | HR lands on /dashboard | US-02 | Pass |
| GUI-08 | IT Support lands on /it-support | US-02 | Pass |
| GUI-09 | Executive lands on /executive/console | US-02 | Pass |
| GUI-10 | Client lands on /client/projects | US-02 | Pass |
| GUI-11 | A signed-out visitor opening /tasks is sent to sign-in | US-01 | Pass |
| GUI-12 | Sign out returns to sign-in and private pages close | US-01 | Pass |
| GUI-13 | Picking leave dates shows the working-day count | US-16 | Pass |
| GUI-14 | The leave reason counter counts characters | US-16 | Pass |
| GUI-15 | Submit stays disabled at 9 reason characters and enables at 10 | US-16 | Pass |
| GUI-16 | A reason of only spaces keeps Submit disabled | US-16 | Pass |
| GUI-17 | A valid leave request is confirmed, listed as pending, and can be cancelled | US-16 | Pass |
| GUI-18 | Employee menu shows the employee's pages and hides other roles' pages | US-02 | Pass |
| GUI-19 | Menu links open their pages | US-02 | Pass |
| GUI-20 | Employee typing an admin page address sees the 403 page | US-02 | Pass |
| GUI-21 | Employee typing an HR page address sees the 403 page | US-02 | Pass |
| GUI-22 | The employee menu has a way to reach IT support | US-26 | **Defect GUI-D1** (expected failure) |
| GUI-23 | The theme button switches between light and dark | NFR | Pass |
| GUI-24 | Client typing the internal dashboard address sees the 403 page | US-02 | Pass |
| GUI-25 | The review dialog offers Approve and Reject | US-13 | Pass |
| GUI-26 | Reject needs 10 characters of feedback (disabled at 9, enabled at 10) | US-14 | Pass |
| GUI-27 | Submit Ticket stays disabled until subject and description are filled | US-26 | Pass |
| GUI-28 | A 4-character ticket subject is refused with a clear message | US-26 | Pass |
| GUI-29 | Closing the ticket dialog creates nothing | US-26 | Pass |
| GUI-30 | A valid ticket is created and confirmed with its number | US-26 | Pass |
| GUI-31 | Phone: the menu sits behind a button and opens on tap | NFR | Pass |
| GUI-32 | Phone: the dashboard fits the screen without sideways scrolling | NFR | Pass |

Screenshot of the HTML report: `docs/testing/img/gui-report.png` (to be added from `npx playwright show-report e2e-report`).

## 6. Defects and observations

| ID | What happens | Severity | Status |
| --- | --- | --- | --- |
| GUI-D1 | Employees can raise IT tickets on `/support`, but no menu item leads there. The link was dropped from the menu on 23 Nov; the only way in is typing the address. | Medium | Open |
| GUI-O1 | The leave form disables Submit while the reason is under 10 characters, but shows no message saying why. The label "(10–2000 characters)" and the counter are the only hints. | Low | Open (suggestion) |

Behaviour confirmed while testing, not defects: a second leave request on dates already requested is refused with "You already have a leave request overlapping these dates."; IT Support's home page is the triage queue (`/it-support`), not the dashboard.

## 7. Manual GUI checklist

Filled in from the 3 Dec walkthrough of the live site and the Playwright and axe runs (section 9). ✔ passed, ✘ failed (defect id), – does not apply to the page, "not run" means the check was not done on that page. G- ids are the defects from this testing.

| Check | Login | Dashboard | Tasks | Leave | Support | Team Lead board | PM projects | HR policies | Client portal |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Same buttons, fonts and colours as other pages | ✔ | ✔ | ✔ | ✔ | ✔ | ✘ G-25 (project and filter dropdowns unstyled) | ✔ | ✔ | ✔ |
| Every field has a label; errors appear beside the field | ✔ (GUI-02, axe) | – | ✔ (axe: names) | ✔ (GUI-15, axe) | ✔ (GUI-28, axe) | ✘ G-64 (filters have no name) | ✔ labels; errors not run | ✔ (empty, -1 and 367 refused under the field) | ✔ (axe) |
| Buttons show progress and can't be double-clicked | not run | – | not run | not run | ✔ (double-click made one ticket, TKT-017) | not run | not run | not run | not run |
| Empty states explain themselves | – | ✔ ("Nothing open…", "Nothing is overdue…") | ✔ ("No Tasks Assigned Yet") | not run | not run | ✔ ("No tasks" per column) | ✔ (risk lists: "Zero Overdue Tasks") | – | not run |
| Tab moves through controls in order; Enter submits | not run | ✘ G-47 (order and focus ring ✔, no skip link) | ✘ G-62 (buttons nested in cards) | not run | ✘ G-50 (focus enters the dialog; Escape does not close it) | ✘ G-49, G-50 (review dialog) | ✘ G-49, G-50 (reassign dialog) | not run | ✘ G-49, G-50 (sign-off dialog) |
| Nothing overlaps or is cut off on a laptop and a phone | laptop ✔; phone not measured | ✘ G-35 (phone) | ✘ G-35 (phone, 1022 px wide) | ✘ G-35 (phone) | ✘ G-35 (phone) | ✘ G-35 (phone) | ✘ G-35 (phone) | ✘ G-35 (same layout; this page not measured) | ✘ G-56 (top bar pushes Sign out off a phone) |
| Long names and text wrap instead of breaking the layout | not run | ✘ G-39 (title runs over the badge) | not run | not run | ✘ (unbroken text widens the ticket table, as G-37, G-38) | not run | not run | not run | not run |
| Dark theme readable | not run | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ | not run | ✔ |

## 8. Conclusion

The main screens behave as the requirements describe: input rules are enforced on screen before anything is sent, each role sees only its own pages, and the layout works on a phone. Testing found one navigation defect (GUI-D1): a page that works but that employees cannot reach from the menu. Automated GUI tests are re-run after every UI change, so a menu item or label that goes missing is caught at once instead of during the demo.

## 9. Live-site manual walkthrough (3 Dec 2026)

**What was tested:** the deployed site (https://worksphere-mnc.vercel.app, API on Render, database on Supabase), by a tester driving Chrome through the screen, one role at a time (System Admin, Admin, HR, Team Lead, Project Manager, plus earlier walks of Employee, IT Support, Executive and Client). The tester typed every password and code. Per-story results are in [gui-test-checklist.md](gui-test-checklist.md); defects are numbered G-1 to G-65.

**Tools actually used:** Chrome (manual and scripted steps) on the live site; Playwright 1.65 with Microsoft Edge, WebKit and Pixel 7 emulation, and axe-core 4.10 (`@axe-core/playwright`), on a local copy of the deployed code with demo data; Lighthouse 12.2 CLI on the live sign-in page; small in-page scripts for widths, focus order, names and text contrast. **Not used:** WAVE and BrowserStack. **Firefox could not run:** Windows blocks Playwright's Firefox from starting, and security settings were left unchanged.

**Test data left on the live site:** employee TEST-HR Employee (inactive), leave policy TEST-GUI Leave (inactive), team TEST-Team HR (disbanded), a pending skill proposal TEST-GUI Skill on the HR profile, support ticket TKT-017 (open), one elevated grant (created and revoked), plus the older TEST records.

### Results by area

| Area | Result |
| --- | --- |
| Admin and System Admin: user list, audit search, elevated grant and revoke, parameter edit with invalid values, backup status, every tab | Works, with defects G-1, G-3, G-5, G-9, G-30 |
| HR: employee list, search, filters, add and deactivate, departments and teams, leave policies, skill queue | Works, with defects G-12, G-13, G-14, G-20 |
| Team Lead and PM: team tasks, notifications, overdue triage, repeated rejections, workload, dashboards | Works, with defects G-23, G-26, G-29 |
| Notifications (US-19) | Pass |
| Sessions: sign-out, Back, deep link while signed out | Pass; G-53 (no return address after sign-in) |
| Employee pages (6 pages, signed in as an employee): theme, contrast, names, phone width, keyboard | Contrast, names and dark theme pass; phone width fails the same way (G-35: content 125 px wide, sideways scroll up to 1022 px); the ticket dialog gets focus correctly but Escape does not close it (G-50); ticket number column wraps over four lines (G-54) |
| Team Lead pages (6 pages, signed in as a Team Lead): theme, contrast, names, phone width, review dialog by keyboard | Contrast, names and dark theme pass; phone width fails (G-35, 125 px content, sideways scroll up to 622 px); the review dialog does not take focus and Escape does not close it (G-49, G-50) |
| Project Manager pages (6 pages, signed in as a PM): theme, contrast, names, phone width, Reassign dialog by keyboard | Contrast, names and dark theme pass; phone width fails (G-35, sideways scroll up to 590 px); the Reassign dialog does not take focus and Escape does not close it (G-49, G-50) |
| Client portal (signed in as a client): theme, contrast, names, phone width, sign-off dialog | Contrast, names and dark theme pass; at phone width the top bar pushes Sign out off-screen (G-56); sign-off dialog has the G-49 and G-50 focus and Escape issues |
| Executive console: theme, contrast, phone width, report form | Contrast passes both themes; empty report form is refused with a message; phone width fails (G-35). Switching from the client to the Executive in one tab reopened the client's page as a 403 page with no way back (G-57, G-58) |
| Audit CSV export (US-47) | Pass: 599 rows, export itself is logged; people shown only as account ids (G-60) |
| Admin MFA (US-31) | Pass: MFA enabled and required for the Admin account, sign-in asks for a code |
| Locked account and failed-login alert (US-01, US-49), on a local copy of the deployed code | Pass: lock message, button countdown, HIGH alert with Unlock; the alert shows three different clocks (G-61) |
| Dark theme on 7 System Admin pages | Pass |
| Text contrast, both themes, 4 pages | 0 failures (own check) |
| Keyboard: focus order and ring, accessible names | Pass; no skip link (G-47), dialogs do not take or hold focus (G-49), Escape does not close one dialog (G-50) |
| Empty and loading states | Pass |
| Error states (simulated network failure) | An error is shown on every page tested, but wording is developer-style (G-43), a silent failed refresh (G-42) and a false "No recent failures" (G-44) |
| Long names and text | Fails on User Admin, IT Support and the Dashboard (G-37, G-38, G-39) |
| Phone width 375 px | Fails: the menu keeps 232 px of space and the content is 128 px wide, with sideways scrolling (G-35); at 768 px the saved sidebar width takes half the screen (G-36) |

### Highest-severity defects

| ID | What happens | Severity |
| --- | --- | --- |
| G-35 | On a phone-width screen the page content is squeezed to 128 px and scrolls sideways on every page measured | High |
| G-3, G-29, G-30 | Admin sees a dialog whose button is always disabled; the PM has no client team-visibility toggle; no backup trigger | Medium |
| G-12, G-13 | Add employee accepts the phone "abc"; HR cannot edit an employee's details | Medium |
| G-14, G-20 | Changing a team lead leaves the dialog on "Saving..."; HR sees Approve and Reject on a proposal they cannot decide, with a Team Lead error message | Medium |
| G-23, G-26 | Team Lead board has no overdue tag or filter; workload "utilization" ignores open tasks | Medium |
| G-37, G-38, G-39 | One long unbroken name widens a whole table or overlaps a badge | Medium |
| G-42, G-43, G-44 | Failed refresh is silent; error wording names the wrong server; reassuring text on failed data | Medium |
| G-47, G-49, G-50, G-53 | No skip link, dialogs lose focus, Escape inconsistent, no return address after sign-in | Medium |
| G-56, G-57, G-58 | Client top bar pushes Sign out off a phone screen; switching users in one tab reopens the last user's page; that 403 page has no way back | Medium |
| G-61 | The failed-login alert shows three different clocks for one event | Medium |

### Difference from section 5

GUI-32 (phone dashboard fits the screen) passed on the local build on 1 Dec, but the live site on 3 Dec fails at 375 px (G-35). The live walkthrough used a 375 px frame inside Chrome because the window would not shrink, so a real phone or the Playwright mobile project should confirm it before the defect is reported as final.

### Automated run on the deployed code (3 Dec)

The Playwright suite was run again on a local copy of `main` (the code that is deployed), with the demo data, in Microsoft Edge and on Pixel 7 phone emulation: **35 of 35 passed**, counting one known defect. Two results changed from section 5: GUI-D1 is fixed on `main` (the employee menu now has Support), and the phone test now fails because of G-35 (the dashboard overflows by 31 px; the failure screenshot shows the left half blank), so it is marked as known defect G-35. The specs were also updated for the new "Show password" button on the sign-in form.

### Accessibility, performance and browsers (3 Dec)

| Check | Result |
| --- | --- |
| axe-core, WCAG 2.1 A and AA, 9 pages (sign-in, five employee pages, two Team Lead pages, client projects) | 6 pages clean; 3 fail: Tasks cards nest buttons inside a button (G-62, serious), profile read-only fields use ARIA attributes their role does not allow (G-63, critical), Team Tasks filter dropdowns have no name (G-64, critical). No colour-contrast failures. These three tests are marked as known defects in `e2e/a11y.spec.js`. |
| Lighthouse, sign-in page, median of 3 runs | Desktop: Performance 99, Accessibility 100, Best practices 96, SEO 82 (LCP 0.7 s, TBT 0 ms, CLS 0.004). Mobile: Performance 89, Accessibility 100, Best practices 96, SEO 82 (LCP 2.9 s, TBT 120 ms). SEO and Best practices lose points for a missing meta description, an invalid robots.txt and console errors (G-65). |
| WebKit (Safari engine) | 30 of 30 desktop tests pass. This is the WebKit engine, not Safari on a Mac or iPhone. |
| Microsoft Edge | 35 of 35 (G-35 marked as known defect) |
| Firefox | Not run: blocked by Windows on this machine |

How to run the extra browsers: `npx playwright install firefox webkit`, then set `E2E_ALL_BROWSERS=1` before `npm run test:e2e`.

### Not tested

Firefox (blocked by Windows), WAVE and BrowserStack, and Lighthouse on signed-in pages. File uploads beyond the earlier 5 MB check (3.7). Session expiry, the same account in two tabs and refresh during saving were tested by Khanjan. Generating and downloading Executive and Client PDF reports. The MFA setup flow itself (MFA was already on).
