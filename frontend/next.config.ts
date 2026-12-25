import type { NextConfig } from "next";

// NEXT_PUBLIC_* values are baked into the browser bundle during next build.
// Keep local production builds usable for development and the fixture tests.
const hosted = process.env.VERCEL === "1" || process.env.RENDER === "true" ||
  ["prod", "production"].includes(process.env.APP_ENV?.trim().toLowerCase() ?? "");

if (hosted) {
  const raw = process.env.NEXT_PUBLIC_API_URL ?? "";
  const api = URL.canParse(raw) ? new URL(raw) : null;
  const host = api?.hostname.replace(/\.$/, "");
  if (!api || api.protocol !== "https:" || api.username || api.password ||
      api.search || api.hash || !api.pathname.endsWith("/api/v1") ||
      /[\s\\?#]/.test(raw) || !host ||
      /^(localhost|.*\.localhost|127\..*|0\.0\.0\.0|\[::1?\])$/.test(host)) {
    throw new Error("Set NEXT_PUBLIC_API_URL to the deployed HTTPS API ending in /api/v1.");
  }
  if (process.env.NEXT_PUBLIC_LEARNING_DEMO === "true") {
    throw new Error("Set NEXT_PUBLIC_LEARNING_DEMO=false for the integrated deployment.");
  }
}

const config: NextConfig = { devIndicators: false, poweredByHeader: false };
export default config;
