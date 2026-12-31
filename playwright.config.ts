import { defineConfig } from "@playwright/test";
export default defineConfig({
  testDir: "tests/e2e",
  workers: 1,
  webServer: [
    {
      command: process.env.CI
        ? "python -m uvicorn apps.api.main:app --no-access-log --port 8200"
        : ".venv\\Scripts\\python.exe -m uvicorn apps.api.main:app --no-access-log --port 8200",
      env: {
        DB_PATH: "playwright.db",
        GROQ_API_KEY: "",
        SUPABASE_URL: "",
        DATABASE_URL: "",
        APP_ORIGIN: "http://127.0.0.1:3200",
      },
      url: "http://127.0.0.1:8200/health",
      reuseExistingServer: true,
    },
    {
      command:
        "node node_modules/next/dist/bin/next start apps/web -p 3200 -H 127.0.0.1",
      env: {
        BR_DIST: process.env.BR_DIST || ".e2e-next",
        API_ORIGIN: "http://127.0.0.1:8200",
      },
      url: "http://127.0.0.1:3200",
      reuseExistingServer: true,
    },
  ],
  timeout: 120000,
  use: {
    baseURL: "http://127.0.0.1:3200",
    channel: process.env.CI ? undefined : "chrome",
    reducedMotion: "reduce",
  },
});
