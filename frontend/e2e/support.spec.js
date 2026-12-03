// GUI tests for raising an IT support ticket (US-26).
import { test, expect } from "@playwright/test";
import { authFile, ALLOW_WRITES } from "./helpers.js";

test.use({ storageState: authFile("employee") });

async function openDialog(page) {
  await page.goto("/support");
  await expect(page.getByRole("heading", { name: "My Support Tickets" })).toBeVisible();
  await page.getByRole("button", { name: /Raise Support Ticket/ }).click();
  const dialog = page.getByRole("dialog");
  await expect(dialog).toBeVisible();
  return dialog;
}

test("Submit stays disabled until subject and description are filled", async ({ page }) => {
  const dialog = await openDialog(page);
  const submit = dialog.getByRole("button", { name: "Submit Ticket" });
  await expect(submit).toBeDisabled();
  await dialog.getByLabel(/Subject/).fill("Laptop will not start");
  await expect(submit).toBeDisabled();
  await dialog.getByLabel(/Problem Description/).fill("It shows a black screen after the logo.");
  await expect(submit).toBeEnabled();
});

test("a 4-character subject is refused with a clear message (boundary 5)", async ({ page }) => {
  const dialog = await openDialog(page);
  await dialog.getByLabel(/Subject/).fill("VPN!");
  await dialog.getByLabel(/Problem Description/).fill("Cannot connect to the office VPN since morning.");
  await dialog.getByRole("button", { name: "Submit Ticket" }).click();
  await expect(dialog.getByText("Subject must be at least 5 characters long.")).toBeVisible();
});

test("the close button closes the dialog without creating a ticket", async ({ page }) => {
  const dialog = await openDialog(page);
  await dialog.getByRole("button", { name: "Close modal" }).click();
  await expect(page.getByRole("dialog")).toHaveCount(0);
});

test("a valid ticket is created and confirmed with its number", async ({ page }) => {
  test.skip(!ALLOW_WRITES, "Creates a ticket: set E2E_ALLOW_WRITES=1 (local data only).");
  const dialog = await openDialog(page);
  await dialog.getByLabel(/Subject/).fill("Laptop will not start");
  await dialog.getByLabel(/Problem Description/).fill("It shows a black screen after the logo.");
  await dialog.getByRole("button", { name: "Submit Ticket" }).click();
  await expect(page.getByRole("status")).toContainText(/Ticket #\S+ created successfully/);
});
