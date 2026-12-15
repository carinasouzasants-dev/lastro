import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: ".",
  timeout: 60_000,
  use: {
    baseURL: process.env.BASE_URL ?? "http://localhost:8000",
    channel: process.env.PW_CHANNEL || undefined,
    launchOptions: { args: process.env.CI ? [] : ["--no-sandbox"] },
    trace: "retain-on-failure",
  },
  reporter: [["list"]],
});
