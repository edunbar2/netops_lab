import { expect, test } from '@playwright/test';

test.beforeEach(async ({ request, baseURL }) => {
  for (const { id } of await (await request.get('/api/sessions')).json()) {
    const answer = await request.post(`/api/sessions/${id}/discard`, { headers: { origin: baseURL ?? '' } });
    expect(answer.ok()).toBe(true);
  }
});

test('the firewall shows its screen in the lab page', async ({ page }) => {
  const errors: string[] = [];
  page.on('pageerror', (error) => errors.push(error.message));
  await page.goto('/labs/sec_asav_nat_missing');
  await page.getByRole('button', { name: 'Start lab' }).click();
  await page.getByRole('button', { name: 'Open the lab' }).click({ timeout: 90_000 });
  await page.getByRole('button', { name: 'Open the ASAV1 console' }).click();

  await expect(page.getByText('Click in the screen to type.')).toBeVisible({ timeout: 30_000 });
  await expect(page.locator('canvas:visible')).toHaveAttribute('width', '640');
  await page.locator('canvas:visible').click();
  await page.keyboard.press('Shift+Tab');
  await expect(page.locator('canvas:focus')).toHaveCount(0);
  expect(errors).toEqual([]);
});
