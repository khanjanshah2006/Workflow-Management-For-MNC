import { test, describe, afterEach } from "node:test";
import assert from "node:assert/strict";
import {
  getStoredToken,
  restoreSessionFromCookie,
  setStoredToken,
} from "../src/api/client.js";

function recordingStorage() {
  const data = new Map();
  return {
    writes: [],
    getItem: (k) => (data.has(k) ? data.get(k) : null),
    setItem(k, v) {
      this.writes.push([k, String(v)]);
      data.set(k, String(v));
    },
    removeItem: (k) => data.delete(k),
  };
}

describe("access token storage", () => {
  const realFetch = globalThis.fetch;
  const realLocal = globalThis.localStorage;
  afterEach(() => {
    globalThis.fetch = realFetch;
    globalThis.localStorage = realLocal;
    setStoredToken("");
  });

  test("the access token is kept in memory and never written to localStorage", () => {
    const local = recordingStorage();
    globalThis.localStorage = local;
    setStoredToken("secret-access-token");
    assert.equal(getStoredToken(), "secret-access-token");
    assert.deepEqual(local.writes, []);
    assert.equal(local.getItem("wms_access_token"), null);
  });

  test("restoreSessionFromCookie returns the refreshed token and stores it in memory", async () => {
    let seen = null;
    globalThis.fetch = async (url, options) => {
      seen = { url: String(url), credentials: options.credentials, method: options.method };
      return new Response(JSON.stringify({ access_token: "fresh-token" }), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      });
    };
    const token = await restoreSessionFromCookie();
    assert.equal(token, "fresh-token");
    assert.equal(getStoredToken(), "fresh-token");
    assert.ok(seen.url.endsWith("/api/v1/auth/refresh"));
    assert.equal(seen.credentials, "include");
    assert.equal(seen.method, "POST");
  });

  test("restoreSessionFromCookie resolves to null without a session and does not redirect", async () => {
    globalThis.fetch = async () =>
      new Response(JSON.stringify({ detail: "Refresh token missing" }), { status: 401 });
    assert.equal(await restoreSessionFromCookie(), null);
    assert.equal(getStoredToken(), "");
  });
});
