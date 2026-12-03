// GUI tests for the menu, role-based access to pages (US-02) and the theme switch.
import { test, expect } from "@playwright/test";
import { authFile, expectNoAccessPage } from "./helpers.js";

test.describe("Employee menu and page access", () => {
  test.use({ storageState: authFile("employee") });

  test("the menu shows the employee's pages and hides other roles' pages", async ({ page }) => {
    await page.goto("/dashboard");
    const menu = page.getByRole("navigation", { name: "Main navigation" });
    for (const name of ["Dashboard", "Team Roster", "Tasks", "Leave", "My Profile"]) {
      await expect(menu.getByRole("link", { name, exact: true })).toBeVisible();
    }
    for (const name of ["Projects", "User Admin", "Leave Policies", "Employees", "Security Ops"]) {
      await expect(menu.getByRole("link", { name, exact: true })).toHaveCount(0);
    }
  });

  test("each menu link opens its page", async ({ page }) => {
    await page.goto("/dashboard");
    const menu = page.getByRole("navigation", { name: "Main navigation" });
    await menu.getByRole("link", { name: "Tasks", exact: true }).click();
    await expect(page).toHaveURL(/\/tasks$/);
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
    await menu.getByRole("link", { name: "Leave", exact: true }).click();
    await expect(page).toHaveURL(/\/leave$/);
    await expect(page.getByRole("heading", { name: "Leave Management" })).toBeVisible();
  });

  test("typing an admin page address shows the 403 page", async ({ page }) => {
    await page.goto("/admin/users");
    await expectNoAccessPage(page);
  });

  test("typing an HR page address shows the 403 page", async ({ page }) => {
    await page.goto("/hr/leave-policies");
    await expectNoAccessPage(page);
  });

  // GUI-D1 (no Support link in the employee menu) is fixed on main; kept as a regression check.
  test("the menu has a way to reach IT support", async ({ page }) => {
    await page.goto("/dashboard");
    const menu = page.getByRole("navigation", { name: "Main navigation" });
    await expect(menu.getByRole("link", { name: /support/i })).toBeVisible({ timeout: 3_000 });
  });

  test("the theme button switches between light and dark", async ({ page }) => {
    await page.goto("/dashboard");
    await page.getByRole("button", { name: "Switch to dark theme" }).click();
    await expect(page.getByRole("button", { name: "Switch to light theme" })).toBeVisible();
    await page.getByRole("button", { name: "Switch to light theme" }).click();
    await expect(page.getByRole("button", { name: "Switch to dark theme" })).toBeVisible();
  });
});

test.describe("Client access", () => {
  test.use({ storageState: authFile("client") });

  test("a client typing the internal dashboard address sees the 403 page", async ({ page }) => {
    await page.goto("/dashboard");
    await expectNoAccessPage(page);
  });
});
