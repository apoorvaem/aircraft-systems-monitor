// Settings for the end to end tests. They start the real back end and the real front end, and then use a browser like a person would.
// Run them with: npm run e2e
// PW_CHROMIUM_PATH can point to a Chromium that is already installed on the computer.
import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "./e2e",
  workers: 1,
  timeout: 30000,
  use: {
    baseURL: "http://localhost:5173",
    launchOptions: process.env.PW_CHROMIUM_PATH ? { executablePath: process.env.PW_CHROMIUM_PATH } : {},
  },
  webServer: [
    {
      // The back end uses its own database file so the tests never touch real data.
      command: "rm -f e2e.db && FSM_LIVE=0 FSM_SEED=0 DATABASE_URL=sqlite:///./e2e.db python -m uvicorn app.main:app --port 8000",
      cwd: "../backend",
      url: "http://localhost:8000/health",
      reuseExistingServer: false,
    },
    {
      command: "npx vite --port 5173 --strictPort",
      url: "http://localhost:5173",
      reuseExistingServer: false,
    },
  ],
});
