// Signs in once per role and saves the browser state, so other tests start signed in.
import { test as setup, expect } from "@playwright/test";
import { USERS, PASSWORD, authFile, signIn } from "./helpers.js";

const ROLES = ["employee", "teamLead", "client"];

setup.beforeAll(() => {
  if (!PASSWORD) throw new Error("Set E2E_PASSWORD to the demo accounts' password before running.");
});

for (const role of ROLES) {
  setup(`sign in as ${role}`, async ({ page }) => {
    await signIn(page, USERS[role]);
    await expect(page).not.toHaveURL(/\/login/);
    await page.context().storageState({ path: authFile(role) });
  });
}
