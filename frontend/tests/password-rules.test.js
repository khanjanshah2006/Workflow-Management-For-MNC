import { test } from "node:test";
import assert from "node:assert/strict";
import { validatePasswordChange } from "../src/features/account/passwordRules.js";

test("a valid change has no errors", () => {
  assert.deepEqual(
    validatePasswordChange({ currentPassword: "old-pass-1", newPassword: "new-pass-22", confirmPassword: "new-pass-22" }),
    {}
  );
});

test("missing current, short new and mismatched confirmation are reported", () => {
  const errors = validatePasswordChange({ currentPassword: "", newPassword: "short", confirmPassword: "other" });
  assert.ok(errors.currentPassword);
  assert.match(errors.newPassword, /at least 8/);
  assert.ok(errors.confirmPassword);
});

test("the new password must differ from the current one", () => {
  const errors = validatePasswordChange({ currentPassword: "same-pass-1", newPassword: "same-pass-1", confirmPassword: "same-pass-1" });
  assert.match(errors.newPassword, /different/);
});
