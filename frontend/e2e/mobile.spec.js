// GUI tests on a phone-size screen (Pixel 7 viewport).
import { test, expect } from "@playwright/test";
import { authFile } from "./helpers.js";

test.use({ storageState: authFile("employee") });

test("the menu is hidden behind a button and opens on tap", async ({ page }) => {
  await page.goto("/dashboard");
  const openButton = page.getByRole("button", { name: "Open navigation" });
  await expect(openButton).toBeVisible();
  await openButton.click();
  const menu = page.getByRole("navigation", { name: "Main navigation" });
  await expect(menu.getByRole("link", { name: "Leave", exact: true })).toBeVisible();
  await menu.getByRole("link", { name: "Leave", exact: true }).click();
  await expect(page).toHaveURL(/\/leave$/);
});

test("the dashboard fits the screen without sideways scrolling", async ({ page }) => {
  // Defect G-35: on a phone the hidden menu still takes its width, so the page scrolls sideways.
  test.fail(true, "G-35: phone layout keeps the sidebar width and scrolls sideways");
  await page.goto("/dashboard");
  await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth - document.documentElement.clientWidth
  );
  expect(overflow).toBeLessThanOrEqual(1);
});
