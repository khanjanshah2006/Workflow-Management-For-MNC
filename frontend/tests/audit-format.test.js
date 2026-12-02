import { test } from "node:test";
import assert from "node:assert/strict";
import { actorLabel, changeRows, localDayBounds } from "../src/features/admin/auditFormat.js";

test("actor shows name, then email, then the attempted email for failed sign-ins", () => {
  assert.equal(actorLabel({ actor_name: "Khanjan Shah", actor_email: "a@x.com" }), "Khanjan Shah");
  assert.equal(actorLabel({ actor_email: "a@x.com" }), "a@x.com");
  assert.equal(
    actorLabel({ new_value: '{"status":"FAILED","attempted_email":"john@company.com"}' }),
    "john@company.com (sign-in attempt)"
  );
  assert.equal(actorLabel({}), "System");
});

test("change details become readable rows", () => {
  assert.deepEqual(changeRows('{"status":"FAILED","attempted_email":"x@y.com","unlocked":false}'), [
    { label: "Status", value: "FAILED" },
    { label: "Attempted email", value: "x@y.com" },
    { label: "Unlocked", value: "No" },
  ]);
  assert.deepEqual(changeRows("plain text"), [{ label: "Value", value: "plain text" }]);
  assert.deepEqual(changeRows(null), []);
});

test("date filters cover whole local days", () => {
  const { start_date, end_date } = localDayBounds("2026-12-01", "2026-12-01");
  assert.equal(new Date(start_date).getTime(), new Date(2026, 11, 1, 0, 0, 0).getTime());
  assert.equal(new Date(end_date).getTime(), new Date(2026, 11, 1, 23, 59, 59, 999).getTime());
  assert.deepEqual(localDayBounds("", ""), {});
});
