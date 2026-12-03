// GUI tests for WorkSphere (Playwright). How to run: frontend/e2e/README.md
import { defineConfig, devices } from "@playwright/test";

const baseURL = process.env.E2E_BASE_URL || "http://localhost:5178";
// Use an installed browser instead of Playwright's own download, e.g. E2E_CHANNEL=msedge.
const channel = process.env.E2E_CHANNEL || undefined;

export default defineConfig({
  testDir: "./e2e",
  // One worker: the API allows 20 logins a minute per IP, and some tests share demo data.
  workers: 1,
  fullyParallel: false,
  retries: 0,
  timeout: 60_000,
  expect: { timeout: 10_000 },
  reporter: [["list"], ["html", { outputFolder: "e2e-report", open: "never" }]],
  outputDir: "e2e-results",
  use: {
    baseURL,
    screenshot: "only-on-failure",
    trace: "retain-on-failure",
  },
  projects: [
    // The channel is set per Chromium project only: Firefox and WebKit have no channels.
    { name: "setup", testMatch: /auth\.setup\.js/, use: { channel } },
    {
      name: "desktop",
      testIgnore: /mobile\.spec\.js/,
      dependencies: ["setup"],
      use: { ...devices["Desktop Chrome"], channel },
    },
    {
      name: "mobile",
      testMatch: /mobile\.spec\.js/,
      dependencies: ["setup"],
      use: { ...devices["Pixel 7"], channel },
    },
    // Extra browsers, only with E2E_ALL_BROWSERS=1 (needs `npx playwright install firefox webkit`).
    ...(process.env.E2E_ALL_BROWSERS === "1"
      ? [
          {
            name: "firefox",
            testIgnore: [/mobile\.spec\.js/, /a11y\.spec\.js/],
            dependencies: ["setup"],
            use: { ...devices["Desktop Firefox"] },
          },
          {
            name: "webkit",
            testIgnore: [/mobile\.spec\.js/, /a11y\.spec\.js/],
            dependencies: ["setup"],
            use: { ...devices["Desktop Safari"] },
          },
        ]
      : []),
  ],
  // With no E2E_BASE_URL, start the Vite dev server against a local API.
  webServer: process.env.E2E_BASE_URL
    ? undefined
    : {
        command: "npm run dev -- --port 5178 --strictPort",
        url: baseURL,
        reuseExistingServer: true,
        env: { VITE_API_BASE_URL: process.env.E2E_API_URL || "http://localhost:8000" },
      },
});
