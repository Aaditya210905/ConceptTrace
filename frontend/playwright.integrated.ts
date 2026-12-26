import { defineConfig } from "@playwright/test";
import base from "./playwright.config";

export default defineConfig(base, {
  testMatch: "integrated.spec.ts",
  // The development server compiles each App Router page on its first visit.
  timeout: 240000,
  expect: { timeout: 15000 },
  use: { baseURL: "http://127.0.0.1:3056" },
  webServer: [
    {
      command: "python ../backend/tests/diagnosis/browser_api.py",
      url: "http://127.0.0.1:8056/health",
      timeout: 150000,
    },
    {
      command: "npm run dev -- --hostname 127.0.0.1 --port 3056",
      env: {
        NEXT_PUBLIC_API_URL: "http://127.0.0.1:8056/api/v1",
        NEXT_PUBLIC_LEARNING_DEMO: "false",
        NEXT_TELEMETRY_DISABLED: "1",
      },
      url: "http://127.0.0.1:3056",
      timeout: 150000,
    },
  ],
});
