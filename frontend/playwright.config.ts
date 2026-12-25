import { defineConfig } from "@playwright/test";
export default defineConfig({
  testDir: "./tests",
  timeout: 60000,
  use: {
    baseURL: process.env.E2E_URL || "http://127.0.0.1:3000",
    channel: process.env.E2E_BROWSER || "chrome",
    screenshot: "only-on-failure",
  },
});
