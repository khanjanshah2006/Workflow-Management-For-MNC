// Keyboard use: skip link (G-47), focus moves into dialogs and stays there (G-49),
// Escape closes dialogs (G-50).
import { test, expect } from "@playwright/test";
import { authFile } from "./helpers.js";

test.use({ storageState: authFile("employee") });

test("the first Tab stop is a skip link to the page content", async ({ page }) => {
  await page.goto("/dashboard");
  await expect(page.getByRole("heading", { level: 1 }).first()).toBeVisible();
  await page.keyboard.press("Tab");
  const skip = page.getByRole("link", { name: "Skip to content" });
  await expect(skip).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(page.locator("#main-content")).toBeFocused();
});

test("a dialog opened by keyboard takes focus, keeps it, and closes on Escape", async ({ page }) => {
  await page.goto("/support");
  const opener = page.getByRole("button", { name: /Raise Support Ticket/i }).first();
  await opener.focus();
  await page.keyboard.press("Enter");
  const dialog = page.getByRole("dialog");
  await expect(dialog).toBeVisible();
  await expect.poll(() => dialog.evaluate((d) => d.contains(document.activeElement))).toBe(true);

  // Tab many times: focus never leaves the dialog.
  for (let i = 0; i < 15; i += 1) await page.keyboard.press("Tab");
  expect(await dialog.evaluate((d) => d.contains(document.activeElement))).toBe(true);

  await page.keyboard.press("Escape");
  await expect(dialog).toBeHidden();
  await expect(opener).toBeFocused();
});
