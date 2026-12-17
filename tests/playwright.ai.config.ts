import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: ".",
  testMatch: ["browser_ai_advisor.spec.ts"],
  timeout: 90_000,
  expect: {
    timeout: 20_000,
  },
  fullyParallel: false,
  workers: 1,
  retries: 0,
  reporter: [["list"]],
  use: {
    baseURL: process.env.E2E_WEB_URL || "http://127.0.0.1:3010",
    headless: true,
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
  },
});
