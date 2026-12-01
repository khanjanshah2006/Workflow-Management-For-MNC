import { test, describe } from "node:test";
import assert from "node:assert/strict";

import { rosterScope, visibleRosterTeams, pickRosterTeam } from "../src/features/team/rosterTeams.js";

const TEAMS = [
  { team_id: 5, name: "Helios Cloud Team", status: "ACTIVE" },
  { team_id: 1, name: "Alpha Core Team", status: "ACTIVE" },
  { team_id: 8, name: "Lyra HR Team", status: "DISBANDED" },
  { team_id: 2, name: "Phoenix Squad", status: "ACTIVE" },
];

describe("rosterScope", () => {
  test("HR, Admin and PM can open any roster", () => {
    for (const role of ["HR", "ADMIN", "PM"]) assert.equal(rosterScope(role), "all");
  });
  test("team leads and employees are limited to the teams they lead", () => {
    assert.equal(rosterScope("TEAM_LEAD"), "led");
    assert.equal(rosterScope("EMPLOYEE"), "led");
  });
  test("other roles cannot open rosters", () => {
    for (const role of ["IT_SUPPORT", "MNC_EXECUTIVE", "SYSTEM_ADMIN", "CLIENT", undefined]) {
      assert.equal(rosterScope(role), "none");
    }
  });
});

describe("visibleRosterTeams", () => {
  test("shows every active team, by name, for full access", () => {
    const names = visibleRosterTeams(TEAMS, "all").map((t) => t.name);
    assert.deepEqual(names, ["Alpha Core Team", "Helios Cloud Team", "Phoenix Squad"]);
  });
  test("shows only led teams for a team lead, matching string or number ids", () => {
    const ids = visibleRosterTeams(TEAMS, "led", ["2", 5]).map((t) => t.team_id);
    assert.deepEqual(ids, [5, 2]);
  });
  test("hides disbanded teams even when the lead still has them", () => {
    assert.deepEqual(visibleRosterTeams(TEAMS, "led", [8]), []);
  });
  test("returns nothing without access", () => {
    assert.deepEqual(visibleRosterTeams(TEAMS, "none", [1]), []);
  });
});

describe("pickRosterTeam", () => {
  const teams = visibleRosterTeams(TEAMS, "all");
  test("keeps a requested team the user can open", () => {
    assert.deepEqual(pickRosterTeam("5", teams), { teamId: "5", requestedMissing: false });
  });
  test("falls back to the first team when nothing is requested", () => {
    assert.deepEqual(pickRosterTeam(null, teams), { teamId: "1", requestedMissing: false });
  });
  test("falls back and flags it when the requested team is missing (e.g. team 1 deleted)", () => {
    assert.deepEqual(pickRosterTeam("99", teams), { teamId: "1", requestedMissing: true });
  });
  test("returns no team when the user has none", () => {
    assert.deepEqual(pickRosterTeam("1", []), { teamId: null, requestedMissing: true });
  });
});
