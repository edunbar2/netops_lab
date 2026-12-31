import { expect, test, type Page } from '@playwright/test';

test.beforeEach(async ({ request, baseURL }) => {
  for (const { id } of await (await request.get('/api/sessions')).json()) {
    const answer = await request.post(`/api/sessions/${id}/discard`, { headers: { origin: baseURL ?? '' } });
    expect(answer.ok()).toBe(true);
  }
});

const panel = (page: Page) => page.getByRole('region', { name: 'Your work' });

async function type(page: Page, text: string) {
  await page.locator('.xterm-helper-textarea:visible').focus();
  await page.keyboard.type(text, { delay: 20 });
}

test('a learner checks, gets a hint, repairs the lab and checks again', async ({ page }) => {
  const errors: string[] = [];
  page.on('pageerror', (error) => errors.push(error.message));
  await page.goto('/labs/ccna_na_access_vlan_wrong');
  await expect(page.getByText('Can check your work')).toBeVisible();
  await page.getByRole('radio', { name: 'Challenge' }).check();
  await page.getByRole('button', { name: 'Start lab' }).click();
  await page.getByRole('button', { name: 'Open the lab' }).click({ timeout: 90_000 });

  // A half-typed command stays, and the check doesn't show in the console.
  await page.getByRole('button', { name: 'Open the SW1 console' }).click();
  const screen = page.locator('.xterm-rows:visible');
  await expect(screen).toContainText('SW1#', { timeout: 30_000 });
  await type(page, 'conf');
  await page.getByRole('button', { name: 'Check my work' }).click();
  await expect(panel(page)).toContainText('Not solved yet. 1 of 2 checks pass.', { timeout: 60_000 });
  await expect(panel(page)).toContainText('Look closer at how SW1 puts its ports into VLANs.');
  await expect(screen).toContainText('SW1#conf');
  await expect(screen).not.toContainText('running-config');
  await page.reload();
  await expect(panel(page)).toContainText('Where to look');

  await page.getByRole('button', { name: 'Open the SW1 console' }).click();
  await expect(screen).toContainText('SW1#conf');
  await type(page, 'igure terminal\rinterface Ethernet0/1\rswitchport access vlan 10\rend\r');
  await expect(screen).toContainText('(config-if)#end');
  await page.getByRole('button', { name: 'Check my work' }).click();
  await expect(panel(page)).toContainText('It all works. You solved it!', { timeout: 60_000 });
  await panel(page).getByRole('button', { name: 'Finish lab' }).click();
  await expect(page.getByRole('checkbox', { name: 'I solved it' })).toBeChecked();
  expect(errors).toEqual([]);
});

test('Guided mode leads back to the step, and a lab without checks says so', async ({ page }) => {
  await page.goto('/labs/arch_underlay_overlay_mapping_error');
  await expect(page.getByText('Can’t check your work yet')).toBeVisible();
  await page.goto('/labs/ccna_na_access_vlan_wrong');
  await page.getByRole('button', { name: 'Start lab' }).click();
  await page.getByRole('button', { name: 'Open the lab' }).click({ timeout: 90_000 });
  await page.getByRole('button', { name: 'Check my work' }).click();
  await panel(page).getByRole('button', { name: 'Go back to step 5' }).click({ timeout: 60_000 });
  await expect(page.getByText('switchport access vlan 10').first()).toBeVisible();
});
