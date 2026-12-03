import { test, describe, afterEach } from "node:test";
import assert from "node:assert/strict";

import { adminApi } from "../src/api/adminApi.js";
import { updateEmployee } from "../src/api/employeesApi.js";
import { updateWorkloadVisibility } from "../src/api/profileApi.js";
import {
  updateMilestone,
  removeProjectAssignment,
  updateClientTeamVisibility,
} from "../src/api/projectsApi.js";
import { resubmitTask } from "../src/api/tasksApi.js";
import {
  exportClientReportCsv,
  downloadClientDeliverable,
} from "../src/api/clientPortalApi.js";
import { validatePolicyForm } from "../src/features/hr/leavePolicyUtils.js";
import { setSession, clearSession } from "../src/auth/session.js";
import { setStoredToken } from "../src/api/client.js";

describe("System Defects D-01..D-24 Frontend Contract & Utility Tests", () => {
  const originalFetch = globalThis.fetch;

  afterEach(() => {
    globalThis.fetch = originalFetch;
    clearSession();
    setStoredToken(null);
  });

  test("D-01: adminApi.getUsers maps total_pages to pages so pagination Next button enables", async () => {
    setSession({ role: "ADMIN", user_type: "ADMIN" });
    setStoredToken("tok");
    globalThis.fetch = async () =>
      new Response(
        JSON.stringify({
          items: Array.from({ length: 10 }, (_, i) => ({ account_id: `u${i}` })),
          total: 32,
          page: 1,
          page_size: 10,
          total_pages: 4,
        }),
        { status: 200, headers: { "Content-Type": "application/json" } }
      );

    const res = await adminApi.getUsers({ page: 1, page_size: 10 });
    assert.equal(res.total, 32);
    assert.equal(res.pages, 4);
  });

  test("D-07 / D-08 / D-11 / D-18 / D-20 / D-23: API helpers target fixed endpoints cleanly", async () => {
    setSession({ role: "PM", user_type: "PM" });
    setStoredToken("tok");
    const calls = [];
    globalThis.fetch = async (url, init) => {
      calls.push({ url: String(url), method: init?.method || "GET", body: init?.body });
      return new Response(JSON.stringify({ ok: true }), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      });
    };

    await updateEmployee(7, { full_name: "Ada", designation: "Staff Eng" });
    await updateWorkloadVisibility({ team_lead: false, pm: true, hr: true, mnc_executive: false });
    await updateMilestone(3, 9, { title: "Updated", status: "COMPLETED" });
    await removeProjectAssignment(3, 7);
    await updateClientTeamVisibility(3, true);

    assert.equal(calls[0].method, "PUT");
    assert.ok(calls[0].url.endsWith("/api/v1/employees/7"));
    assert.equal(calls[1].method, "PUT");
    assert.ok(calls[1].url.endsWith("/api/v1/profile/me/workload-visibility"));
    assert.equal(calls[2].method, "PUT");
    assert.ok(calls[2].url.endsWith("/api/v1/projects/3/milestones/9"));
    assert.equal(calls[3].method, "DELETE");
    assert.ok(calls[3].url.endsWith("/api/v1/projects/3/assignments/7"));
    assert.equal(calls[4].method, "PUT");
    assert.ok(calls[4].url.endsWith("/api/v1/projects/3/client-visibility"));

    const polOk = validatePolicyForm({
      name: "PTO EMEA",
      yearly_quota: 22,
      region: "EMEA - London",
    });
    assert.equal(polOk.isValid, true);
    const polBad = validatePolicyForm({
      name: "PTO EMEA",
      yearly_quota: 22,
      region: "X".repeat(101),
    });
    assert.equal(polBad.isValid, false);
    assert.ok(polBad.errors.region);
  });

  test("D-15: resubmitTask sends FormData when file is attached", async () => {
    setSession({ role: "EMPLOYEE", user_type: "EMPLOYEE" });
    setStoredToken("tok");
    let capturedBody = null;
    globalThis.fetch = async (_url, init) => {
      capturedBody = init?.body;
      return new Response(JSON.stringify({ task_id: 12, status: "IN_REVIEW" }), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      });
    };

    const mockFile = new File([new Uint8Array([1, 2, 3])], "fix.pdf", { type: "application/pdf" });
    await resubmitTask(12, { revised_remarks: "Fixed issues", file: mockFile });
    assert.ok(capturedBody instanceof FormData);
    assert.equal(capturedBody.get("revised_remarks"), "Fixed issues");
    assert.equal(capturedBody.get("file").name, "fix.pdf");
  });

  test("D-21 & D-22: exportClientReportCsv and downloadClientDeliverable stream authenticated blobs", async () => {
    setSession({ role: "CLIENT", user_type: "CLIENT" });
    setStoredToken("tok");
    const requestedUrls = [];
    globalThis.fetch = async (url) => {
      requestedUrls.push(String(url));
      return new Response("Section,Item\nProject,PRJ-1\n", {
        status: 200,
        headers: {
          "Content-Type": "text/csv; charset=utf-8",
          "Content-Disposition": 'attachment; filename="Project_Report_5.csv"',
        },
      });
    };

    const csvOut = await exportClientReportCsv(5);
    assert.equal(csvOut.filename, "Project_Report_5.csv");
    assert.ok(requestedUrls[0].endsWith("/api/v1/client/projects/5/report/export?format=csv"));

    await downloadClientDeliverable(44, "Arch.pdf");
    assert.ok(requestedUrls[1].endsWith("/api/v1/client/deliverables/44/download"));
  });
});
