# GUI tests (Playwright)

These scripts open WorkSphere in a real browser, click and type like a user, and check what appears on screen. The report is in [docs/testing/gui/gui-testing.md](../../docs/testing/gui/gui-testing.md).

## One-time setup

From `frontend/`:

```powershell
npm install
npx playwright install chromium
```

If the browser download is blocked, skip the second command and use Microsoft Edge, which Windows already has: add `$env:E2E_CHANNEL="msedge"` before running.

## Run against your local app

1. Start a backend with the demo data (see "Rich Demo Data" in the root `README.md`) on port 8000.
2. From `frontend/`:

```powershell
$env:E2E_PASSWORD="<the demo password>"
$env:E2E_ALLOW_WRITES="1"
npm run test:e2e
```

Playwright starts the Vite dev server on port 5178 itself. If your API is not on port 8000, set `$env:E2E_API_URL`, and add `http://localhost:5178` to the backend's `CORS_ORIGINS`.

## Run against the live app

```powershell
$env:E2E_BASE_URL="https://<our-vercel-url>"
$env:E2E_PASSWORD="<the demo password>"
npm run test:e2e
```

Leave `E2E_ALLOW_WRITES` unset on the live app: the tests that create a leave request or a ticket are then skipped, so no test data lands in production.

## Read the results

```powershell
npx playwright show-report e2e-report
```

The HTML report lists every test, with a screenshot and a step-by-step trace for each failure.

## Good to know

- The API allows 20 sign-ins a minute from one address, and the suite signs in about 12 times. Wait a minute between two full runs.
- The wrong-password test uses `employee@company.com` only, so a lockout never blocks the main demo accounts.
- Tests find elements by their visible label or role (`getByLabel("Work email")`), not by CSS classes, so restyling the UI does not break them. Changing a label's words does.
- `test.fail(...)` marks a test for a known defect (GUI-D1). It is reported as passing while the defect exists and turns red once it is fixed, as a reminder to remove the mark.
