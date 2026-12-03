// GUI tests for the Team Lead's review of a submitted task (US-13, US-14).
// These only open the dialog and check its controls; nothing is approved or rejected.
import { test, expect } from "@playwright/test";
import { authFile } from "./helpers.js";

test.use({ storageState: authFile("teamLead") });

async function openFirstReview(page) {
  await page.goto("/team-lead/tasks");
  await page.getByRole("tab", { name: /Review Queue/ }).click();
  await page.getByRole("button", { name: /Evaluate Deliverable/ }).first().click();
  const dialog = page.getByRole("dialog");
  await expect(dialog.getByRole("heading", { name: /Review Deliverable/ })).toBeVisible();
  return dialog;
}

test("the review dialog offers Approve and Reject", async ({ page }) => {
  const dialog = await openFirstReview(page);
  await expect(dialog.getByRole("button", { name: "Approve Deliverable" })).toBeEnabled();
  await expect(dialog.getByRole("button", { name: /Reject Deliverable/ })).toBeEnabled();
});

test("rejecting needs at least 10 characters of feedback (boundary 9 / 10)", async ({ page }) => {
  const dialog = await openFirstReview(page);
  await dialog.getByRole("button", { name: /Reject Deliverable/ }).click();
  const confirm = dialog.getByRole("button", { name: "Confirm & Send Rejection" });
  const feedback = dialog.getByLabel(/Mandatory Rejection Feedback/);
  await expect(confirm).toBeDisabled();
  await feedback.fill("Add tests"); // 9 characters
  await expect(confirm).toBeDisabled();
  await expect(dialog.getByText("9/10 min characters")).toBeVisible();
  await feedback.fill("Add tests."); // 10 characters
  await expect(confirm).toBeEnabled();
});
