import { defineConfig, devices } from "@playwright/test";

export default defineConfig({
  testDir: "./tests",
  fullyParallel: false,
  workers: 1,
  timeout: 90000,
  expect: { timeout: 12000 },
  use: {
    ...devices["Desktop Chrome"],
    actionTimeout: 10000,
    baseURL: process.env.E2E_BASE_URL ?? "http://localhost:8080",
    launchOptions: process.env.E2E_BROWSER_PATH ? { executablePath: process.env.E2E_BROWSER_PATH } : undefined,
    trace: "retain-on-failure",
  },
});
