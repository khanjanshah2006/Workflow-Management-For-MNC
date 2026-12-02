import { test } from "node:test";
import assert from "node:assert/strict";
import { canRoleOpenPath } from "../src/components/layout/navConfig.js";

test("a PM can't be sent back to an HR page left over from another session", () => {
  assert.equal(canRoleOpenPath("/hr/teams", { user_type: "PM" }), false);
  assert.equal(canRoleOpenPath("/hr/teams", { user_type: "HR" }), true);
  assert.equal(canRoleOpenPath("/projects/12", { user_type: "PM" }), true);
  assert.equal(canRoleOpenPath("/notifications", { user_type: "EMPLOYEE" }), true);
});
