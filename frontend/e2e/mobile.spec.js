// GUI tests on a phone-size screen (Pixel 7 viewport, plus a 375 px phone).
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

async function sidewaysOverflow(page) {
  return page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
}

// G-35: the hidden menu must not take width, and no page may scroll sideways.
for (const width of [412, 375]) {
  test.describe(`${width} px wide`, () => {
    test.use({ viewport: { width, height: 800 } });
    for (const path of ["/dashboard", "/tasks", "/leave", "/support", "/profile", "/team"]) {
      test(`${path} fits the screen without sideways scrolling`, async ({ page }) => {
        await page.goto(path);
        await expect(page.getByRole("heading", { level: 1 }).first()).toBeVisible();
        await page.waitForLoadState("networkidle");
        const main = await page.locator(".main-column").boundingBox();
        expect(main.x).toBeLessThanOrEqual(1);
        expect(await sidewaysOverflow(page)).toBeLessThanOrEqual(1);
      });
    }
  });
}
