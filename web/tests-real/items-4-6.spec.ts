import { expect, test } from '@playwright/test';
import {
  checkWork,
  checksOf,
  consoleTab,
  finishLab,
  labCatalogOf,
  names,
  openGuided,
  paste,
  screenIdle,
  startsBroken,
  terminalText,
  walkSteps,
  watchConsoles
} from './helpers';

/**
 * Issue #259, items 4-6, against the real GNS3 server. Each test starts its own lab and
 * removes it again, so it also passes on its own against a fresh data folder.
 *
 * Solution commands, quiz answers and lab metadata all come from the catalog at run time
 * (the site's API, or the catalog files this repo ships) instead of copies in this spec.
 *
 * How a guided lab is opened, walked, checked and finished lives in `helpers.ts` now: the track
 * spec (`track/track.spec.ts`) plays a lab the same way.
 */

/** Finish (remove) every session the site still has, so each test starts with no lab open. */
test.beforeEach(async ({ request, baseURL, page }) => {
  watchConsoles(page);
  for (const { id } of await (await request.get('/api/sessions')).json()) {
    const answer = await request.post(`/api/sessions/${id}/discard`, {
      headers: { origin: baseURL ?? '' }
    });
    expect(answer.ok()).toBe(true);
  }
});

test('4: senk_asav_inside_outside_nat Guided — paste into the ASAv screen, finish every step, Check my work', async ({
  page
}) => {
  test.setTimeout(1_800_000);
  const errors: string[] = [];
  page.on('pageerror', (error) => errors.push(error.message));
  const id = 'senk_asav_inside_outside_nat';
  const before = await names(page);
  const checks = checksOf(id);
  const catalog = labCatalogOf(id);
  const firewall = checks.solution?.[0]?.device;
  expect(firewall, 'the catalog names the device with the fix').toBeTruthy();

  // Guided mode on the ASAv lab: every step leads to the firewall's screen.
  const started = await openGuided(page, id);

  // Do each step from its own commands, with the ASAv's screen typing for the learner.
  await walkSteps(page, started, id);

  // Paste a verification command into the screen; the footer says when the typing is done.
  if (!(await page.locator('.picture:visible').count())) {
    await page.getByRole('button', { name: `Open the ${firewall} console` }).click();
  }
  await expect(page.locator('.screen:visible')).toBeVisible();
  await screenIdle(page);
  const verify = catalog.verification?.find((command) => /^show /.test(command));
  expect(verify, 'the catalog suggests a show command to verify with').toBeTruthy();
  await paste(page, `${verify}\n`);
  await screenIdle(page);

  // Check my work: every check passes and the lab can be finished.
  await checkWork(page, 'It all works. You solved it!', 600_000);
  await finishLab(page, before);
  expect(errors).toEqual([]);
});

test('5: rhel9_nmcli_static_ip_dns Guided — Check my work before and after', async ({ page }) => {
  test.setTimeout(1_800_000);
  const errors: string[] = [];
  page.on('pageerror', (error) => errors.push(error.message));
  const id = 'rhel9_nmcli_static_ip_dns';
  const before = await names(page);
  const checks = checksOf(id);

  const started = await openGuided(page, id);

  // Before: something in the catalog's own checks fails, and no fix is shown.
  const panel = await checkWork(page, 'Not solved yet', 300_000);
  await expect(panel).toContainText(startsBroken(checks));
  for (const group of checks.solution ?? []) {
    for (const command of group.commands) {
      await expect(panel).not.toContainText(command);
    }
  }

  // Do the steps: each step's commands go to its device, and it shows what the step promises.
  await walkSteps(page, started, id);

  // After: everything works, so the lab can be finished and comes off the server.
  const solved = 'It all works. You solved it!';
  try {
    await checkWork(page, solved, 300_000);
  } catch (error) {
    const result = await panel.innerText({ timeout: 5_000 }).catch(() => '');
    const tails: string[] = [];
    for (const name of new Set(checks.checks.map((check) => check.device))) {
      if (!result.includes(`${name} is busy.`)) continue;
      try {
        const tab = consoleTab(page, name);
        if (await tab.getAttribute('aria-pressed', { timeout: 5_000 }) !== 'true') await tab.click({ timeout: 5_000 });
        const tail = (await terminalText(page)).split('\n').slice(-20).join('\n');
        tails.push(`${name} console (last 20 lines):\n${tail}`);
      } catch {
        tails.push(`${name} console tail unavailable`);
      }
    }
    if (!tails.length) throw error;
    if (error instanceof Error) error.message += `\n\n${tails.join('\n\n')}`;
    throw error;
  }
  await finishLab(page, before);
  expect(errors).toEqual([]);
});

for (const id of ['ccnp_ospf_multi_area_abrs_filtering', 'ccnp_qos_classification_marking_policy']) {
  test(`6: ${id} Guided — Check my work before and after`, async ({ page }) => {
    // A CCNP lab can take six minutes to open, and the check after the last change settles.
    test.setTimeout(2_700_000);
    const errors: string[] = [];
    page.on('pageerror', (error) => errors.push(error.message));
    const before = await names(page);
    const checks = checksOf(id);

    const started = await openGuided(page, id);

    // Before: something in the catalog's own checks fails, and the panel does not give the fix.
    const panel = await checkWork(page, 'Not solved yet', 600_000);
    await expect(panel).toContainText(startsBroken(checks));
    for (const group of checks.solution ?? []) {
      for (const command of group.commands) {
        await expect(panel).not.toContainText(command);
      }
    }

    // Do the steps: each step's commands go to its device, and it shows what the step promises.
    await walkSteps(page, started, id);

    // After: everything works, so the lab can be finished and comes off the server.
    await checkWork(page, 'It all works. You solved it!', 600_000);
    await finishLab(page, before);
    expect(errors).toEqual([]);
  });
}
