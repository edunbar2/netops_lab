import { expect, test, type Page } from '@playwright/test';

const QUERY = 'ospf';
const searchBox = (page: Page) => page.getByRole('searchbox', { name: 'Search labs' });
const found = (page: Page) => page.getByRole('status');

test('search from the header, narrow it with a filter, and open a lab', async ({ page }) => {
  const errors: string[] = [];
  page.on('pageerror', (error) => errors.push(error.message));

  // The header box is on the home page and is the only search on it.
  await page.goto('/');
  await expect(searchBox(page)).toHaveCount(1);
  await searchBox(page).fill(QUERY);
  await searchBox(page).press('Enter');

  await expect(page).toHaveURL(`/search?q=${QUERY}`);
  await expect(page.getByRole('heading', { name: 'Find a lab' })).toBeVisible();
  await expect(found(page)).toHaveText('34 labs found');
  await expect(page.locator('a.result')).toHaveCount(34);

  // A result shows only what the site already shows: no topic, tags, ticket or hint.
  const rows = await (await page.request.get(`/api/search?q=${QUERY}`)).json();
  expect(Object.keys(rows[0]).sort()).toEqual([
    'difficulty',
    'done',
    'guided',
    'id',
    'kind',
    'minutes',
    'module',
    'title',
    'track',
    'type'
  ]);
  const row = page.locator('a.result', { hasText: 'OSPF Area Mismatch' });
  await expect(row).toHaveAttribute('href', '/labs/l3_ospf_area_mismatch');
  await expect(row).toContainText('Troubleshooting');
  await expect(row).toContainText('Easy');
  for (const hidden of ['DIST1', 'CORE1', 'enarsi', 'encor', 'ccna']) {
    await expect(row).not.toContainText(hidden);
  }

  // The filters go in the address, so a reload and Back bring the same list back.
  await page.getByLabel('Difficulty').selectOption('hard');
  await expect(page).toHaveURL(`/search?q=${QUERY}&difficulty=hard`);
  await expect(found(page)).toHaveText('8 labs found');

  await page.getByLabel('Guided steps only').check();
  await expect(page).toHaveURL(`/search?q=${QUERY}&difficulty=hard&guided=yes`);
  await expect(page.locator('a.result')).toHaveCount(1);
  await expect(page.locator('a.result')).toContainText('CCNP Guided Build: OSPF Multi-Area ABR Filtering');

  await page.reload();
  await expect(searchBox(page)).toHaveValue(QUERY);
  await expect(page.locator('a.result')).toHaveCount(1);

  await page.goBack();
  await expect(page).toHaveURL(`/search?q=${QUERY}&difficulty=hard`);
  await expect(found(page)).toHaveText('8 labs found');

  // Open a lab from the list.
  await page.locator('a.result', { hasText: 'BGP Missing OSPF Redistribution' }).click();
  await expect(page).toHaveURL('/labs/adv_route_bgp_redistribute_ospf_missing');
  await expect(page.getByRole('heading', { name: 'BGP Missing OSPF Redistribution' })).toBeVisible();
  // The header search is back on the lab page.
  await expect(searchBox(page)).toHaveCount(1);
  expect(errors).toEqual([]);
});

test('a search with no matches says so, and the filters can be cleared', async ({ page }) => {
  const everyLab = (await (await page.request.get('/api/search')).json()).length;

  await page.goto('/search?q=zzzz&difficulty=hard');
  await expect(found(page)).toHaveText('No labs found');
  await expect(page.getByRole('heading', { name: 'No lab matches that search' })).toBeVisible();
  await expect(page.locator('a.result')).toHaveCount(0);

  await page.getByRole('link', { name: 'Clear the search and filters' }).click();
  await expect(page).toHaveURL('/search');
  await expect(found(page)).toHaveText(`${everyLab} labs in all`);
  await expect(page.locator('a.result')).toHaveCount(everyLab);

  // Clearing the filters keeps the words.
  await page.goto('/search?q=ospf&difficulty=hard');
  await page.getByRole('link', { name: 'Clear the filters' }).click();
  await expect(page).toHaveURL(`/search?q=${QUERY}`);
  await expect(found(page)).toHaveText('34 labs found');
});

test('the header box and the filters work at phone width', async ({ page }) => {
  const width = 390;
  await page.setViewportSize({ width, height: 780 });
  await page.goto('/');

  const headerBox = searchBox(page);
  await expect(headerBox).toBeVisible();
  const inHeader = await headerBox.boundingBox();
  expect(inHeader?.width ?? width + 1).toBeLessThan(width);
  expect((inHeader?.x ?? width) + (inHeader?.width ?? 0)).toBeLessThanOrEqual(width);

  await headerBox.fill(QUERY);
  await headerBox.press('Enter');
  await expect(page).toHaveURL(`/search?q=${QUERY}`);
  await expect(found(page)).toHaveText('34 labs found');
  await expect(page.getByLabel('Difficulty')).toBeVisible();
  const onPage = await searchBox(page).boundingBox();
  expect(onPage?.width ?? width + 1).toBeLessThan(width);
  await page.locator('a.result').first().scrollIntoViewIfNeeded();
  await expect(page.locator('a.result').first()).toBeVisible();
});
