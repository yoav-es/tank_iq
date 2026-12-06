// Browser tests (Playwright): drive the real app in a browser, end to end.
//
// They run against the running Docker stack (http://localhost by default),
// with the sign-in rate limit off, because they sign in many times a minute:
//
//   TANKIQ_RATE_LIMIT=off docker compose up -d --build    (from the repo root)
//   npm run test:e2e                                      (from ui/)
//
// First time only: `npx playwright install chromium` downloads the browser.
// On Windows, PW_CHANNEL=msedge uses the installed Edge instead.
// Each test file creates its own e2e-* accounts and deletes them afterwards.
import { defineConfig, devices } from '@playwright/test';

export default defineConfig({
  testDir: './e2e',
  globalSetup: './e2e/global-setup.ts',
  // One at a time: tests share one server, and some sign whole accounts out
  workers: 1,
  fullyParallel: false,
  forbidOnly: !!process.env.CI,
  retries: 0,
  timeout: 30_000,
  reporter: process.env.CI ? [['list'], ['html', { open: 'never' }]] : 'list',
  use: {
    baseURL: process.env.E2E_BASE_URL ?? 'http://localhost',
    viewport: { width: 1280, height: 800 },
    // On failure, keep a screenshot and a trace (open with `npx playwright show-trace`)
    screenshot: 'only-on-failure',
    trace: 'retain-on-failure',
  },
  projects: [
    {
      name: 'browser',
      use: {
        ...devices['Desktop Chrome'],
        viewport: { width: 1280, height: 800 },
        channel: process.env.PW_CHANNEL || undefined,
      },
    },
  ],
});
