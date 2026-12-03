# Test run plan (one tester)

The order in which the 186 cases in [`system-test-cases.xlsx`](system-test-cases.xlsx) are run on
the live app, by a single tester. Cases are grouped by login so each account is signed into as
few times as possible, and the order respects what each case needs (a task must be created before
it is submitted, submitted before it is reviewed, and so on). Test inputs are in
[`test-data/`](test-data/); the 22 demo logins are in
[`test-data/demo-accounts.md`](test-data/demo-accounts.md).

**Who does what:** the tester types every password, one-time MFA code and deliberately wrong
password. Everything else (navigation, forms, uploads, recording results, screenshots) is done in
the browser and recorded in the sheet as each case finishes.

**Accounts used:** Team Lead Sameer Kapoor (`tlsameer`), Employees Pallavi Sharma (`emppallavi`,
tasks and profile) and Kunal Deshmukh (`empkunal`, leave), Deepak Yadav (`empdeepak`, spare for the
lockout tests), PM Meera Kulkarni, HR Kavita Joshi, Executive, IT Support Manoj Pillai, Client Rakesh
Mehta, and the two admins. The two TEST users created in S1 are `test.user1` (deactivated) and
`test.user2` (Team Lead).

## Rules

- Every Fail gets a screenshot named `<Test ID>.png` in [`screenshots/`](screenshots/) and a row
  in the Defects tab with a severity (definitions in the sheet's README).
- *Blocked* (the case could not run) and *Not run* (it cannot be checked from outside) always get a
  reason in Notes.
- Anything created is named with a `TEST-` prefix. Settings changed for a test are put back in the
  same session.
- Cases that need a second person logged in at the same time use a private window *(second window)*.

## Done

**S0, logged out:** ST-RBAC-05, ST-CLIENT-08.

**S1, Admin** (`admintanvi`, password and MFA code): ST-AUTH-05, ST-AUTH-04, ST-ADM-01, ST-ADM-02,
ST-ADM-03, ST-ADM-04, ST-ADM-05, ST-ADM-06, ST-ADM-14, ST-ADM-09, ST-ADM-16.

## Still to run

| # | Login as | Cases |
| --- | --- | --- |
| S2 | Team Lead Sameer | ST-AUTH-01 (TL), ST-TASK-01 (create eight or more `TEST-Task` tasks for Pallavi, one per accepted upload, plus one extra for ST-ADM-15), ST-TASK-03, ST-TASK-17, ST-RBAC-02, ST-TASK-16, ST-TASK-13, ST-TASK-19, BB-BVA-29..31, ST-TASK-12, ST-PROJ-10 (TL part) |
| S3 | HR Kavita | ST-AUTH-01 (HR), ST-HR-01, ST-HR-02, ST-HR-04..07, ST-RBAC-03, ST-LV-04 (create `TEST-Leave type` with 3 days **and** `TEST-One day` with quota 1, which BB-BVA-07/08 need), BB-BVA-34..37 |
| S4 | Employee Pallavi | ST-AUTH-01 (employee), ST-AUTH-03, BB-DT-R6, ST-TASK-02, ST-TASK-14, ST-TASK-04, ST-TASK-18, ST-NOTIF-02 (**run on the day of seeding**: the due-tomorrow task), BB-BVA-09..17, BB-EP-14, BB-STT-01..04, BB-STT-08, BB-STT-17, ST-TASK-06, ST-TASK-07, BB-BVA-21..23, BB-EP-05, BB-EP-13, ST-TASK-15, BB-EP-10, BB-BVA-32, BB-BVA-33, ST-PROF-01, ST-PROF-02, ST-PROF-05, ST-PROF-03, ST-PROF-06 (propose two skills), ST-PROF-04, ST-RBAC-01, ST-HR-03, ST-AUD-02, ST-PROJ-10 (employee part), ST-TKT-01 |
| S5 | Team Lead Sameer | ST-TASK-08, BB-STT-05, ST-TASK-09, ST-TASK-10, BB-BVA-18..20, BB-STT-06, BB-STT-09, BB-STT-18 (before Pallavi resubmits), ST-PROF-03 and ST-PROF-06 (approve one, reject one), ST-PROF-07, ST-TASK-20 *(second window: Pallavi)* |
| S6 | Employee Pallavi | ST-TASK-11, BB-STT-07, BB-STT-11, BB-STT-10, ST-NOTIF-01, ST-PROF-03 and ST-PROF-06 results |
| S7 | Employee Kunal | ST-LV-01, ST-LV-02, BB-EP-01..04, BB-EP-06..09, BB-BVA-01..08, BB-BVA-27, BB-BVA-28, BB-STT-14, BB-STT-16, ST-LV-05. Cancel each accepted request straight after it is created (BB-STT-14), so the balance stays right for BB-BVA-07/08. Keep one PENDING request for S8. |
| S8 | Team Lead Sameer | ST-LV-03, ST-LV-07, BB-STT-12, BB-STT-13, BB-STT-19, BB-STT-20, ST-LV-06 (TL side) |
| S9 | Employee Kunal | BB-STT-15 |
| S10 | PM Meera | ST-AUTH-01 (PM), ST-PROJ-01..09, ST-RBAC-06, ST-TASK-05, ST-DASH-01, ST-DASH-05..07, ST-DASH-08 (PM part), ST-LV-06 (PM side), ST-CLIENT-09 (PM part), ST-CLIENT-06 *(second window: client)* |
| S11 | Executive | ST-AUTH-01 (exec), ST-DASH-02..04, ST-DASH-09 |
| S12 | IT Support Manoj | ST-AUTH-01 (IT), ST-RBAC-04, ST-TKT-02, ST-TKT-03, ST-TKT-04 (IT side), ST-DASH-08 (IT part) |
| S13 | Client Rakesh | ST-AUTH-01 (client), ST-CLIENT-01..05, ST-CLIENT-07, ST-CLIENT-10, ST-CLIENT-09 (client part) |
| S14 | Login page, tester types | ST-AUTH-02, BB-DT-R1, BB-DT-R3, BB-BVA-24..26, BB-DT-R2 (spare Deepak), BB-DT-R4 (`test.user1`), ST-AUTH-06, BB-EP-11, BB-EP-12, BB-DT-R5 (admintanvi), BB-DT-R7 (`adminvikram`, MFA not set up). This locks the spare account on purpose; S15 unlocks it. |
| S15 | Admin `admintanvi` | ST-ADM-08, ST-ADM-07, ST-ADM-13 *(second window: Deepak with the temporary password)*, ST-ADM-11 then ST-ADM-10 *(second window: `test.user2`)*, ST-ADM-12 (**Blocked**, the Grant button never enables, see D-02), ST-ADM-15 *(second window: Pallavi; restore the limit after)*, ST-TKT-04 (admin side), ST-AUD-01, ST-AUD-03, ST-AUD-04 |

After S15: record ST-AUTH-01 (every role landed on its own dashboard), write the story verdict
notes, and fill in [`system-testing.md`](system-testing.md).
