import { defineConfig } from "@playwright/test";

/** Runs against a website that is already running, with its services: npm run dev, or the cluster. */
export default defineConfig({
  testDir: "tests/browser",
  workers: 1,
  timeout: 120_000,
  expect: { timeout: 20_000 },
  reporter: "list",
  use: { baseURL: process.env.WEBSITE ?? "http://localhost:3000", channel: process.env.BROWSER ?? "chrome", trace: "off" },
});
