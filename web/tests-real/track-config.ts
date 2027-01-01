import { join } from 'node:path';
import { defineConfig, devices } from '@playwright/test';

// The track runner's Playwright config (issue #438). `npm run test:track`
// (tests-real/run-track.mjs) owns the site, the data folder and the lab cleanup, so there is
// no webServer here on purpose: the runner starts the site on its own port against its own
// data folder, and stops it however the run ends.
//
// Everything the run writes goes under web/track-data (kept out of git) unless the environment
// names somewhere else, so several tracks can run side by side.
const data = join(import.meta.dirname, '..', 'track-data');

export default defineConfig({
  testDir: '.',
  testMatch: 'track/*.spec.ts',
  // A lab on a real server can take minutes to build and then be worked in, and a track plays
  // them one at a time: a lab item gets 45 minutes in all — the wait for "Open the lab" alone can
  // be 10 — and the ASAv labs raise that to 90 in track/track.spec.ts. A lesson item finishes in
  // seconds; the same limit does it no harm.
  timeout: 2_700_000,
  workers: 1,
  retries: 0,
  forbidOnly: true,
  reporter: [
    ['list'],
    ['json', { outputFile: process.env.NETOPS_TRACK_REPORT ?? join(data, 'report.json') }]
  ],
  outputDir: process.env.NETOPS_TRACK_ARTIFACTS ?? join(data, 'artifacts'),
  use: {
    ...devices['Desktop Chrome'],
    baseURL: process.env.NETOPS_TRACK_SITE ?? 'http://127.0.0.1:8603',
    // Traces stay off; a failure is kept as a screenshot for the results.
    trace: 'off',
    // Set this where Playwright's own browser is not installed.
    launchOptions: { executablePath: process.env.CHROMIUM_PATH }
  }
});
