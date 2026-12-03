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

To be filled in on the live app for each main page (OK, or the issue with a screenshot).

| Check | Login | Dashboard | Tasks | Leave | Support | Team Lead board | PM projects | HR policies | Client portal |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Same buttons, fonts and colours as other pages | | | | | | | | | |
| Every field has a label; errors appear beside the field | | | | | | | | | |
| Buttons show progress and can't be double-clicked | | | | | | | | | |
| Empty states explain themselves | | | | | | | | | |
| Tab moves through controls in order; Enter submits | | | | | | | | | |
| Nothing overlaps or is cut off on a laptop and a phone | | | | | | | | | |
| Long names and text wrap instead of breaking the layout | | | | | | | | | |
| Dark theme readable | | | | | | | | | |

## 8. Conclusion

The main screens behave as the requirements describe: input rules are enforced on screen before anything is sent, each role sees only its own pages, and the layout works on a phone. Testing found one navigation defect (GUI-D1): a page that works but that employees cannot reach from the menu. Automated GUI tests are re-run after every UI change, so a menu item or label that goes missing is caught at once instead of during the demo.
