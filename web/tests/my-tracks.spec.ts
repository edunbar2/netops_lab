import { expect, test } from '@playwright/test';

test('a track can be joined and left, and the home page shows the joined ones', async ({ page, baseURL }) => {
  // Other tests may have joined it already.
  await page.request.delete('/api/my-tracks/ccna-foundations', { headers: { origin: baseURL ?? '' } });
  await page.goto('/tracks/ccna-foundations');
  await page.getByRole('button', { name: 'Add to my tracks' }).click();
  await expect(page.getByRole('button', { name: 'Leave this track' })).toBeVisible();

  await page.getByRole('navigation').getByRole('link', { name: 'My tracks' }).click();
  await expect(page).toHaveURL(/\/my-tracks$/);
  const mine = page.getByRole('region', { name: 'My tracks' });
  await expect(mine.getByRole('heading', { name: 'CCNA Foundations' })).toBeVisible();
  await expect(mine).toContainText('of 55 labs and');
  await expect(mine).toContainText('Suggested next');
  await mine.getByText('Progress in each module').click();
  await expect(mine.getByRole('listitem').filter({ hasText: /^Network Access/ })).toBeVisible();

  // The home page lists them briefly and leads to the same page.
  await page.getByRole('navigation').getByRole('link', { name: 'Tracks', exact: true }).click();
  await expect(page.getByRole('region', { name: 'My tracks' })).toContainText('CCNA Foundations');
  await page.getByRole('link', { name: /^(See details|See all)/ }).click();

  await mine.getByRole('link', { name: 'CCNA Foundations' }).click();
  await page.getByRole('button', { name: 'Leave this track' }).click();
  await expect(page.getByRole('button', { name: 'Add to my tracks' })).toBeVisible();
  await expect(page.getByRole('navigation').getByRole('link', { name: 'My tracks' })).toHaveCount(0);
});
