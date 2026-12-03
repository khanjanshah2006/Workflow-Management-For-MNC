// Accessibility scan (axe-core, WCAG 2.1 A and AA rules) of the main pages per role.
// Each page's full axe result is attached to the HTML report; the test fails on
// "serious" or "critical" violations.
import { test, expect } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";
import { authFile } from "./helpers.js";

// Known defects found by this scan (see docs/testing/gui-testing.md): the test is
// marked as an expected failure until the defect is fixed.
const KNOWN = {
  "employee tasks": "G-62: Kanban cards are role=button and contain other buttons (nested-interactive)",
  "employee profile": "G-63: read-only profile fields carry ARIA attributes their role does not allow (aria-allowed-attr)",
  "team lead tasks": "G-64: the three filter dropdowns have no accessible name (select-name)",
};

const PAGES = [
  { role: null, path: "/login", name: "sign-in" },
  { role: "employee", path: "/dashboard", name: "employee dashboard" },
  { role: "employee", path: "/tasks", name: "employee tasks" },
  { role: "employee", path: "/leave", name: "employee leave" },
  { role: "employee", path: "/support", name: "employee support" },
  { role: "employee", path: "/profile", name: "employee profile" },
  { role: "teamLead", path: "/team-lead/tasks", name: "team lead tasks" },
  { role: "teamLead", path: "/team-lead/leave", name: "team lead leave triage" },
  { role: "client", path: "/client/projects", name: "client projects" },
];

for (const p of PAGES) {
  test.describe(p.name, () => {
    if (p.role) test.use({ storageState: authFile(p.role) });

    test(`${p.name} has no serious or critical axe violations`, async ({ page }, testInfo) => {
      test.fail(Boolean(KNOWN[p.name]), KNOWN[p.name]);
      await page.goto(p.path);
      await expect(page.getByRole("heading", { level: 1 }).first()).toBeVisible();
      // Let data-driven content finish loading before scanning.
      await page.waitForLoadState("networkidle");

      const results = await new AxeBuilder({ page })
        .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"])
        .analyze();

      await testInfo.attach(`axe-${p.name}.json`, {
        body: JSON.stringify(results.violations, null, 2),
        contentType: "application/json",
      });

      const blocking = results.violations
        .filter((v) => v.impact === "serious" || v.impact === "critical")
        .map((v) => `${v.impact}: ${v.id} (${v.nodes.length}) ${v.help} -> ${v.nodes.slice(0, 3).map((n) => n.target.join(" ")).join(" | ")}`);
      expect(blocking, blocking.join("\n")).toEqual([]);
    });
  });
}
