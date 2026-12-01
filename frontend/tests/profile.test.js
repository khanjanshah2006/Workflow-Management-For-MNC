import { test, describe } from "node:test";
import assert from "node:assert/strict";

import {
  isMissingEmployeeProfileError,
  shouldRetryProfileQuery,
  formatDisplayNameFromEmail,
  buildAccountFallbackSummary,
} from "../src/features/profile/profileState.js";

describe("isMissingEmployeeProfileError", () => {
  test("detects HTTP 404 responses", () => {
    assert.equal(isMissingEmployeeProfileError({ status: 404, message: "Not Found" }), true);
  });

  test("detects backend detail string even without status", () => {
    assert.equal(
      isMissingEmployeeProfileError({ data: { detail: "No employee profile for this account" } }),
      true
    );
  });

  test("returns false for transient 500 or 401 errors", () => {
    assert.equal(isMissingEmployeeProfileError({ status: 500, message: "Server Error" }), false);
    assert.equal(isMissingEmployeeProfileError({ status: 401, message: "Unauthorized" }), false);
    assert.equal(isMissingEmployeeProfileError(null), false);
  });
});

describe("shouldRetryProfileQuery", () => {
  test("skips retries for 404, 401, and 403", () => {
    assert.equal(shouldRetryProfileQuery(0, { status: 404 }), false);
    assert.equal(shouldRetryProfileQuery(0, { status: 401 }), false);
    assert.equal(shouldRetryProfileQuery(0, { status: 403 }), false);
  });

  test("retries once for transient errors", () => {
    assert.equal(shouldRetryProfileQuery(0, { status: 503 }), true);
    assert.equal(shouldRetryProfileQuery(1, { status: 503 }), false);
  });
});

describe("formatDisplayNameFromEmail", () => {
  test("formats single-word and dotted corporate emails", () => {
    assert.equal(formatDisplayNameFromEmail("admindivy@worksphere.com"), "Admindivy");
    assert.equal(formatDisplayNameFromEmail("sarah.connor@company.com"), "Sarah Connor");
    assert.equal(formatDisplayNameFromEmail("john_team-lead@company.com"), "John Team Lead");
  });

  test("falls back safely when email is missing", () => {
    assert.equal(formatDisplayNameFromEmail(""), "Account User");
    assert.equal(formatDisplayNameFromEmail(null), "Account User");
  });
});

describe("buildAccountFallbackSummary", () => {
  test("builds admin account summary cleanly", () => {
    const summary = buildAccountFallbackSummary({
      account_id: "abc-123",
      email: "admindivy@worksphere.com",
      role: "ADMIN",
      is_active: true,
    });
    assert.deepEqual(summary, {
      email: "admindivy@worksphere.com",
      roleCode: "ADMIN",
      roleLabel: "System Administrator",
      displayName: "Admindivy",
      initials: "AD",
      isActive: true,
      isAdmin: true,
      isHr: false,
      accountId: "abc-123",
    });
  });

  test("builds dotted HR summary cleanly", () => {
    const summary = buildAccountFallbackSummary({
      email: "rachel.green@company.com",
      user_type: "HR",
      is_active: false,
    });
    assert.equal(summary.displayName, "Rachel Green");
    assert.equal(summary.initials, "RG");
    assert.equal(summary.roleLabel, "HR Manager");
    assert.equal(summary.isActive, false);
    assert.equal(summary.isAdmin, false);
    assert.equal(summary.isHr, true);
  });
});
