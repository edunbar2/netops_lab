import { mkdtempSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { defineConfig, devices } from '@playwright/test';

// The real pages and the real Python service, with a pretend GNS3 server behind them.
const repository = join(import.meta.dirname, '../..');
const site = 'http://127.0.0.1:8601';
const gns3 = 'http://127.0.0.1:38000';
// Playwright reads this file more than once, and every copy must agree on the folder.
const data = (process.env.NETOPS_TEST_DATA ??= mkdtempSync(join(tmpdir(), 'netops-site-')));

export default defineConfig({
  testDir: '.',
  timeout: 120_000,
  // The tests share one server, which runs one lab at a time.
  workers: 1,
  reporter: 'list',
  use: {
    ...devices['Desktop Chrome'],
    baseURL: site,
    // Set this where Playwright's own browser is not installed.
    launchOptions: { executablePath: process.env.CHROMIUM_PATH }
  },
  webServer: [
    { command: 'python3 -m tests.support.stand_in_server', cwd: repository, url: `${gns3}/v2/version` },
    {
      command: `python3 -m netops_labs.web --port 8601 --server ${gns3} --data-dir "${data}"`,
      cwd: repository,
      url: `${site}/api/tracks`
    }
  ]
});
