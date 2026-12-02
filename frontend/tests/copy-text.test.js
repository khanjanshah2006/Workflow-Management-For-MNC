import { test, afterEach } from "node:test";
import assert from "node:assert/strict";
import { copyText } from "../src/utils/copyText.js";

const realNavigator = Object.getOwnPropertyDescriptor(globalThis, "navigator");
afterEach(() => {
  if (realNavigator) Object.defineProperty(globalThis, "navigator", realNavigator);
});

function setNavigator(value) {
  Object.defineProperty(globalThis, "navigator", { value, configurable: true, writable: true });
}

test("copyText resolves true when the clipboard accepts the text", async () => {
  let written = null;
  setNavigator({ clipboard: { writeText: async (t) => { written = t; } } });
  assert.equal(await copyText("Temp@123"), true);
  assert.equal(written, "Temp@123");
});

test("copyText resolves false (instead of failing silently) when copying is blocked", async () => {
  setNavigator({ clipboard: { writeText: async () => { throw new Error("NotAllowedError"); } } });
  assert.equal(await copyText("Temp@123"), false);
});
