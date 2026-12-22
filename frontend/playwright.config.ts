import { defineConfig, devices } from "@playwright/test";

// End-to-end tests run against backend/tests/e2e_app.py: the real app with fake Microsoft sign-in
// and a clock the tests can move. It serves the built frontend from the same origin.
const PORT = 8001;
const BASE = `http://localhost:${PORT}`;
const python = process.platform === "win32" ? ".venv\\Scripts\\python.exe" : ".venv/bin/python";

export default defineConfig({
  testDir: "./e2e",
  fullyParallel: false,
  forbidOnly: true, // a stray test.only would silently skip the rest
  retries: 0,      // a flaky test fails the run instead of passing on retry
  workers: 1,
  timeout: 60_000,
  expect: { timeout: 15_000 },
  reporter: [["list"]],
  use: { baseURL: BASE, trace: "retain-on-failure" },
  webServer: {
    command: `npm run build && cd ../backend && ${python} -m uvicorn tests.e2e_app:app --host 127.0.0.1 --port ${PORT}`,
    url: `${BASE}/`,
    reuseExistingServer: false,
    timeout: 120_000,
    env: {
      E2E_BASE_URL: BASE,
      E2E_DATABASE_PATH: "../frontend/.e2e/e2e.db",
      E2E_ADMIN_EMAILS: "admin@contoso.com",
    },
  },
  projects: [
    { name: "phone", use: { ...devices["Pixel 7"] }, testMatch: /(checkin|location|auth|history|keyboard|guest)\.spec\.ts/ },
    { name: "desktop", use: { ...devices["Desktop Chrome"] }, testMatch: /(sessions|qr|attendance|admin|access|expected)\.spec\.ts/ },
  ],
});
