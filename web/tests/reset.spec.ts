import { expect, test } from '@playwright/test';

const PROJECTS = 'http://127.0.0.1:38000/v2/projects';

test.beforeEach(async ({ request, baseURL }) => {
  for (const { id } of await (await request.get('/api/sessions')).json()) {
    const answer = await request.post(`/api/sessions/${id}/discard`, { headers: { origin: baseURL ?? '' } });
    expect(answer.ok()).toBe(true);
  }
});

test('one device starts over, then the whole lab', async ({ page }) => {
  const errors: string[] = [];
  page.on('pageerror', (error) => errors.push(error.message));
  await page.goto('/labs/ccna_na_access_vlan_wrong');
  await page.getByRole('button', { name: 'Start lab' }).click();
  await page.getByRole('button', { name: 'Open the lab' }).click({ timeout: 90_000 });
  await expect(page.locator('.xterm-rows:visible')).toContainText('#', { timeout: 30_000 });

  await page.getByRole('button', { name: 'Start over' }).click();
  const dialog = page.getByRole('dialog', { name: 'Start over' });
  await dialog.getByRole('combobox').selectOption('SW1');
  await dialog.getByRole('button', { name: 'Start SW1 over' }).click();
  await expect(dialog).toBeHidden();
  await expect(page.getByRole('status').filter({ hasText: 'Setting up SW1 again' })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Start over' })).toBeEnabled({ timeout: 90_000 });
  await page.getByRole('button', { name: 'Open the SW1 console' }).click();
  await expect(page.locator('.xterm-rows:visible')).toContainText('#', { timeout: 30_000 });

  const before = await (await page.request.get(PROJECTS)).json();
  await page.getByRole('button', { name: 'Start over' }).click();
  await dialog.getByRole('radio', { name: /The whole lab/ }).check();
  await dialog.getByRole('button', { name: 'Start the lab over' }).click();
  await expect(page).toHaveURL(/\/labs\//);
  await page.getByRole('button', { name: 'Open the lab' }).click({ timeout: 90_000 });
  const after = await (await page.request.get(PROJECTS)).json();
  expect(after.length).toBe(1);
  expect(after[0].project_id).not.toBe(before[0].project_id);
  expect(errors).toEqual([]);
});
