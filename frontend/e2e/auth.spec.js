// GUI tests for the sign-in screen and sign-out (US-01, US-48).
import { test, expect } from "@playwright/test";
import { USERS, signIn } from "./helpers.js";

test.describe("Sign-in screen", () => {
  test("shows the email and password fields and the Sign in button", async ({ page }) => {
    await page.goto("/login");
    await expect(page.getByRole("heading", { name: "Sign in" })).toBeVisible();
    await expect(page.getByLabel("Work email")).toBeVisible();
    await expect(page.getByLabel("Password", { exact: true })).toBeVisible();
    await expect(page.getByLabel("Password", { exact: true })).toHaveAttribute("type", "password");
    await expect(page.getByRole("button", { name: "Sign in" })).toBeEnabled();
  });

  test("submitting an empty form shows an error under each field", async ({ page }) => {
    await page.goto("/login");
    await page.getByRole("button", { name: "Sign in" }).click();
    await expect(page.locator(".field-error")).toHaveCount(2);
    await expect(page).toHaveURL(/\/login/);
  });

  test("a wrong password shows an error and stays on the sign-in screen", async ({ page }) => {
    await signIn(page, USERS.spare, "not-the-right-password-1");
    await expect(page.getByRole("alert")).toBeVisible();
    await expect(page).toHaveURL(/\/login/);
  });
});

test.describe("Each role lands on its own home page after sign-in", () => {
  const homes = [
    ["employee", "/dashboard"],
    ["teamLead", "/dashboard"],
    ["pm", "/dashboard"],
    ["hr", "/dashboard"],
    ["itSupport", "/it-support"],
    ["executive", "/executive/console"],
    ["client", "/client/projects"],
  ];
  for (const [role, home] of homes) {
    test(`${role} goes to ${home}`, async ({ page }) => {
      await signIn(page, USERS[role]);
      await expect(page).toHaveURL(new RegExp(`${home}$`));
    });
  }
});

test("a signed-out visitor opening a private page is sent to sign-in", async ({ page }) => {
  await page.goto("/tasks");
  await expect(page).toHaveURL(/\/login/);
});

test.describe("Sign out", () => {
  test.use({ storageState: "e2e/.auth/employee.json" });

  test("Sign out returns to the sign-in screen and private pages close", async ({ page }) => {
    await page.goto("/dashboard");
    await page.getByRole("button", { name: "Sign out" }).click();
    await expect(page).toHaveURL(/\/login/);
    await page.goto("/tasks");
    await expect(page).toHaveURL(/\/login/);
  });
});
