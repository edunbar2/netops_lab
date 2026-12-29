// Named to run after lab-from-start-to-finish, whose first test needs a site that nobody has used yet.
import { expect, test, type Page } from '@playwright/test';

test.beforeEach(async ({ request, baseURL }) => {
  for (const { id } of await (await request.get('/api/sessions')).json()) {
    const answer = await request.post(`/api/sessions/${id}/discard`, { headers: { origin: baseURL ?? '' } });
    expect(answer.ok()).toBe(true);
  }
});

const screen = (page: Page) => page.locator('.xterm-rows:visible');

async function type(page: Page, text: string) {
  await page.locator('.xterm-helper-textarea:visible').focus();
  await page.keyboard.type(text, { delay: 20 });
}

test('a learner saves a switch, breaks it and puts only that switch back', async ({ page }) => {
  const errors: string[] = [];
  page.on('pageerror', (error) => errors.push(error.message));
  await page.goto('/labs/ccna_na_access_vlan_wrong');
  await page.getByRole('radio', { name: 'Challenge' }).check();
  await page.getByRole('button', { name: 'Start lab' }).click();
  await page.getByRole('button', { name: 'Open the lab' }).click({ timeout: 90_000 });
  await page.getByRole('button', { name: 'Open the USER_PC console' }).click();
  await expect(screen(page)).toContainText('/ #', { timeout: 30_000 });
  await type(page, 'echo still-here\r');
  await page.getByRole('button', { name: 'Open the SW1 console' }).click();
  await expect(screen(page)).toContainText('SW1#', { timeout: 30_000 });
  await type(page, 'configure terminal\rinterface Ethernet0/1\rswitchport access vlan 10\rend\r');
  await expect(screen(page)).toContainText('(config-if)#end');

  await page.getByRole('button', { name: 'Checkpoints' }).click();
  const dialog = page.getByRole('dialog', { name: 'Checkpoints' });
  await expect(dialog.getByRole('combobox')).toHaveValue('SW1');
  await expect(dialog.getByRole('option')).toHaveText(['R1', 'SW1']);
  await dialog.getByRole('textbox').fill('VLAN works');
  await dialog.getByRole('button', { name: 'Save SW1' }).click();
  await expect(dialog.getByRole('status')).toHaveText('Saved SW1.', { timeout: 30_000 });
  await expect(dialog.getByRole('listitem')).toContainText('VLAN works');
  await page.screenshot({ path: test.info().outputPath('checkpoints.png') });
  await dialog.getByRole('button', { name: 'Close' }).click();
  await expect(screen(page)).not.toContainText('running-config');

  await type(page, 'configure terminal\rinterface Ethernet0/1\rswitchport access vlan 20\rend\r');
  await expect(screen(page)).toContainText('vlan 20');
  await page.reload();
  await page.getByRole('button', { name: 'Open the SW1 console' }).click();
  await page.getByRole('button', { name: 'Checkpoints' }).click();
  await dialog.getByRole('button', { name: 'Put back' }).click();
  await expect(dialog).toBeHidden();
  await expect(page.getByRole('status').filter({ hasText: 'Setting up SW1 again' })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Checkpoints' })).toBeDisabled();

  // The other devices stay as they are.
  await page.getByRole('button', { name: 'Open the USER_PC console' }).click();
  await expect(screen(page)).toContainText('still-here');
  await expect(page.getByRole('button', { name: 'Checkpoints' })).toBeEnabled({ timeout: 90_000 });
  await page.getByRole('button', { name: 'Check my work' }).click();
  await expect(page.getByRole('region', { name: 'Your work' })).toContainText('You solved it!', { timeout: 60_000 });
  expect(errors).toEqual([]);
});
