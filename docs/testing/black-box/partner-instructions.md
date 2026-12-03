# System testing: instructions for tester B

> **Not in use.** The testing is being done by one tester, so every case is owned by A and the
> sessions are in `run-plan.md`. Keep this file only if a second tester joins later; the Person
> column in the sheet would then need splitting again.

You are tester **B** for Group 3 (system and acceptance testing, black box) on WorkSphere. Tanvi
is tester **A**. Between you, the two of you run 186 test cases on the live app. You own 100
of them: leave requests, support tickets, PM, HR, Executive, IT Support, Client, login/lockout and
the final admin checks.

Paste everything below the line into Claude Code, opened in your copy of the repository.

---

I'm tester B for our WorkSphere system and acceptance testing (black box). Please run my share of
the test cases on the live app with me, using Claude in Chrome. Set up first, then run my sessions
in order.

## Setup

1. Fetch and check out the branch `test/system-acceptance-testing`, then pull it.
2. Read these before doing anything else:
   - `docs/testing/black-box/run-plan.md`: my sessions are B1 to B10 in the "B — partner" table. Follow that
     order and the hand-off points.
   - The README tab of `docs/testing/black-box/system-test-cases.xlsx`: the rules, where each limit comes
     from, and the severity definitions.
   - `docs/testing/black-box/test-data/README.md`: which input file each case uses.
3. Make sure `openpyxl` is installed (`python3 -m pip install openpyxl`).
4. Generate the upload files:
   `python3 docs/testing/black-box/test-data/make_test_files.py`.
5. Make my own copy of the sheet and record **only** in that copy. Never edit
   `docs/testing/black-box/system-test-cases.xlsx` itself:
   `cp docs/testing/black-box/system-test-cases.xlsx docs/testing/black-box/results-partner.xlsx`.
6. Ask me for the live app link and the demo account emails. Tanvi gives these to me.

## How to record

Every result goes through the helper, with `SHEET` pointing at my copy. Run these from the repo root:

```bash
SHEET=docs/testing/black-box/results-partner.xlsx python3 docs/testing/black-box/tools/record_result.py show ST-LV-01
```

```bash
SHEET=docs/testing/black-box/results-partner.xlsx python3 docs/testing/black-box/tools/record_result.py result ST-LV-01 Pass "Request created, status PENDING"
```

```bash
SHEET=docs/testing/black-box/results-partner.xlsx python3 docs/testing/black-box/tools/record_result.py result BB-BVA-06 Fail "2,001-char reason was accepted" BB-BVA-06.png
```

```bash
SHEET=docs/testing/black-box/results-partner.xlsx python3 docs/testing/black-box/tools/record_result.py defect BB-BVA-06 Medium "2,001-char reason accepted" "Refused (max 2,000)" BB-BVA-06.png
```

- **Record as you go:** record each case as soon as it finishes, with what the app actually did in
  Actual.
- **Failures:** every Fail needs a screenshot saved as `docs/testing/black-box/screenshots/<Test ID>.png`
  and a defect row. Choose the severity from the definitions in the README tab.
- **Blocked and Not run:** use *Blocked* when a case could not run (missing data, page not
  reachable) and *Not run* when it cannot be checked from outside. Give the reason in the 5th
  argument (Notes).
- **ST-AUTH-01:** this row belongs to Tanvi. Only put the PM, HR, Executive, IT Support and
  Client login results in its Notes in my copy. For example: `... result ST-AUTH-01 Pass "-" ""
  "PM, HR, Exec, IT, Client each land on their own dashboard"`.
- **Only my cases:** record only cases whose Person column is **B**.

## Rules

- **Black box:** test through the browser only. Do not read the application's source code (the
  `backend/` and `frontend/` folders). Expected results come only from the sheet.
- **Passwords and codes are mine:** never type passwords, MFA codes or deliberately wrong
  passwords. Ask me, and I type them. Tell me which account to log in as at the start of each
  session.
- **Test data:** name everything created with a `TEST-` prefix. Put back any setting you change
  for a test in the same session.
- **Use different accounts from Tanvi:** if the demo data has more than one employee or team lead,
  use a different employee and team lead from Tanvi's.
- **Wait for Tanvi before starting:** don't start until Tanvi says "A1 done".
- **Wait again before B8 and B10:** run B1 to B7 and B9 first, then wait for "A5 done" before B8
  (PM) and B10 (Admin).
- **When a case fails:** if the app shows something different from the expected result, that is a
  Fail. Record it and move on. Do not try to fix the app.

## When finished

1. Show me the status: `SHEET=docs/testing/black-box/results-partner.xlsx python3
   docs/testing/black-box/tools/record_result.py status`. All 100 of my cases should have a result.
2. Commit only `docs/testing/black-box/results-partner.xlsx` and my new screenshots in
   `docs/testing/black-box/screenshots/`, with the message `test: record tester B system test results`.
   Pull with rebase first, then push to `test/system-acceptance-testing`.
3. Tell Tanvi it's pushed, so Tanvi can merge it with `docs/testing/black-box/tools/merge_results.py`.
