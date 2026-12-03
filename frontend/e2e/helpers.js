import { expect } from "@playwright/test";

// Demo accounts from backend/scripts/seed_rich_demo.py. The password is never stored
// in the repo: set E2E_PASSWORD (it is the seed's SEED_PASSWORD).
export const PASSWORD = process.env.E2E_PASSWORD || "";

export const USERS = {
  employee: "sarah.connor@company.com",
  teamLead: "john.teamlead@company.com",
  pm: "pm@company.com",
  hr: "hr@company.com",
  itSupport: "it.support@company.com",
  executive: "executive@company.com",
  client: "client@acme.com",
  // Used only for the wrong-password test, so a lockout never blocks the main accounts.
  spare: "employee@company.com",
};

// Saved sign-ins written by auth.setup.js, so most tests skip the login screen.
export const authFile = (role) => `e2e/.auth/${role}.json`;

// Tests that create data (leave requests, tickets) run only when this is set,
// so nobody fills the live app with test rows by accident.
export const ALLOW_WRITES = process.env.E2E_ALLOW_WRITES === "1";

export async function signIn(page, email, password = PASSWORD) {
  await page.goto("/login");
  await page.getByLabel("Work email").fill(email);
  await page.getByLabel("Password", { exact: true }).fill(password);
  await page.getByRole("button", { name: "Sign in" }).click();
}

// A working day 2 to 3 weeks ahead, as YYYY-MM-DD, so leave tests stay valid any week.
export function futureWeekday(daysAhead = 15) {
  const d = new Date();
  d.setDate(d.getDate() + daysAhead);
  while (d.getDay() === 0 || d.getDay() === 6) d.setDate(d.getDate() + 1);
  return d.toISOString().slice(0, 10);
}

export async function expectNoAccessPage(page) {
  await expect(page.getByRole("heading", { name: /403/ })).toBeVisible();
}
