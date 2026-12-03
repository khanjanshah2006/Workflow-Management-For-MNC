// GUI tests for the employee's Apply for Leave form (US-16).
import { test, expect } from "@playwright/test";
import { authFile, futureWeekday, ALLOW_WRITES } from "./helpers.js";

test.use({ storageState: authFile("employee") });

async function pickLeaveType(form, name) {
  const select = form.getByLabel(/Leave Type/);
  const value = await select.locator("option", { hasText: name }).first().getAttribute("value");
  await select.selectOption(value);
}

async function openForm(page) {
  await page.goto("/leave");
  await expect(page.getByRole("heading", { name: "Leave Management" })).toBeVisible();
  return page.getByTestId("apply-leave-form");
}

test("picking dates shows the number of working days requested", async ({ page }) => {
  const form = await openForm(page);
  const day = futureWeekday(15);
  await form.getByLabel(/Start Date/).fill(day);
  await form.getByLabel(/End Date/).fill(day);
  await expect(form.getByTestId("working-days-count")).toHaveText("1");
});

test("the reason counter counts characters as you type", async ({ page }) => {
  const form = await openForm(page);
  await form.getByLabel(/Reason/).fill("Doctor vi");
  await expect(form.getByTestId("leave-char-counter")).toContainText("9 / 2000");
});

test("Submit stays disabled until the reason has 10 characters (boundary 9 / 10)", async ({ page }) => {
  const form = await openForm(page);
  const day = futureWeekday(15);
  const submit = form.getByRole("button", { name: "Submit Leave Request" });
  await pickLeaveType(form, "Casual");
  await form.getByLabel(/Start Date/).fill(day);
  await form.getByLabel(/End Date/).fill(day);
  await form.getByLabel(/Reason/).fill("Doctor vi"); // 9 characters
  await expect(submit).toBeDisabled();
  await form.getByLabel(/Reason/).fill("Doctor vis"); // 10 characters
  await expect(submit).toBeEnabled();
});

test("spaces alone do not count as a reason", async ({ page }) => {
  const form = await openForm(page);
  const day = futureWeekday(15);
  await pickLeaveType(form, "Casual");
  await form.getByLabel(/Start Date/).fill(day);
  await form.getByLabel(/End Date/).fill(day);
  await form.getByLabel(/Reason/).fill("               ");
  await expect(form.getByRole("button", { name: "Submit Leave Request" })).toBeDisabled();
});

test("a valid request is submitted, listed as pending, then cancelled", async ({ page }) => {
  test.skip(!ALLOW_WRITES, "Creates a leave request: set E2E_ALLOW_WRITES=1 (local data only).");
  const reason = `GUI test run ${Date.now()}`;
  const form = await openForm(page);
  const day = futureWeekday(18);
  await pickLeaveType(form, "Casual");
  await form.getByLabel(/Start Date/).fill(day);
  await form.getByLabel(/End Date/).fill(day);
  await form.getByLabel(/Reason/).fill(reason);
  await form.getByRole("button", { name: "Submit Leave Request" }).click();
  await expect(page.getByText("Leave request submitted")).toBeVisible();

  // The new request shows in My Requests as pending; cancelling it keeps the test repeatable.
  await page.getByRole("tab", { name: "My Requests" }).click();
  const row = page.getByRole("row").filter({ hasText: reason });
  await expect(row.getByTestId("badge-pending")).toBeVisible();
  await row.getByRole("button", { name: "Cancel" }).click();
  await page.getByRole("button", { name: "Confirm Cancellation" }).click();
  await expect(row.getByTestId("badge-cancelled")).toBeVisible();
});
