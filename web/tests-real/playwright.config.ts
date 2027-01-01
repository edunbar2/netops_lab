import { join } from 'node:path';
import { defineConfig, devices } from '@playwright/test';

// The specs in this folder run against a real GNS3 server. `npm run test:real`
// (tests-real/run.mjs) builds the pages, starts the site on port 8602 with a fresh data folder
// and the `browser` instance, and only then runs these specs. There is no webServer here on
// purpose: the runner owns the site, so it can clean up after a failure or a stopped run.
const results = join(import.meta.dirname, '..', 'browser-results');

export default defineConfig({
  testDir: '.',
  // The three items specs are this run's whole suite. The track runner's spec lives under
  // track/ and is run by tests-real/track-config.ts, not by `npm run test:real`.
  testMatch: 'items-*.spec.ts',
  // A lab on a real server can take minutes to build; a CCNP lab can take six.
  // A spec that waits for a lab to open passes the same 600_000 ms to the click.
  timeout: 600_000,
  // The specs share one server and one site, which runs one lab at a time.
  workers: 1,
  retries: 0,
  forbidOnly: true,
  reporter: [['list'], ['json', { outputFile: join(results, 'report.json') }]],
  // Screenshots of failures, and nothing else; traces stay off.
  outputDir: join(results, 'artifacts'),
  use: {
    ...devices['Desktop Chrome'],
    baseURL: 'http://127.0.0.1:8602',
    screenshot: 'only-on-failure',
    trace: 'off',
    // Set this where Playwright's own browser is not installed.
    launchOptions: { executablePath: process.env.CHROMIUM_PATH }
  }
});
