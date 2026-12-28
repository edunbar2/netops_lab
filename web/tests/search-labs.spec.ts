import { expect, test, type Page } from '@playwright/test';

const QUERY = 'ospf';
const searchBox = (page: Page) => page.getByRole('searchbox', { name: 'Search labs' });
const found = (page: Page) => page.getByRole('status');
// How many labs there are is the answer's business, not the test's: labs get added and removed.
const listed = async (page: Page, query = '') => {
  const answer = await page.request.get(`/api/search${query}`);
  expect(answer.ok()).toBeTruthy();
  const rows: Array<Record<string, unknown>> = await answer.json();
  return rows;
};
const foundText = (many: number) =>
  many === 0 ? 'No labs found' : many === 1 ? '1 lab found' : `${many} labs found`;

test('search from the header, narrow it with a filter, and open a lab', async ({ page }) => {
  const errors: string[] = [];
  page.on('pageerror', (error) => errors.push(error.message));

  const ospf = await listed(page, `?q=${QUERY}`);
  const hard = await listed(page, `?q=${QUERY}&difficulty=hard`);
  const guidedAndHard = await listed(page, `?q=${QUERY}&difficulty=hard&guided=yes`);

  // The header box is on the home page and is the only search on it.
  await page.goto('/');
  await expect(searchBox(page)).toHaveCount(1);
  await searchBox(page).fill(QUERY);
  await searchBox(page).press('Enter');

  await expect(page).toHaveURL(`/search?q=${QUERY}`);
  await expect(page.getByRole('heading', { name: 'Find a lab' })).toBeVisible();
  await expect(found(page)).toHaveText(foundText(ospf.length));
  await expect(page.locator('a.result')).toHaveCount(ospf.length);

  // A result shows only what the site already shows: no topic, tags, ticket or hint.
  const rows = ospf;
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
  const row = page.locator('a.result[href="/labs/l3_ospf_area_mismatch"]');
  await expect(row).toHaveAttribute('href', '/labs/l3_ospf_area_mismatch');
  await expect(row).toContainText('Troubleshooting');
  await expect(row).toContainText('Easy');
  for (const hidden of ['DIST1', 'CORE1', 'enarsi', 'encor', 'ccna']) {
    await expect(row).not.toContainText(hidden);
  }

  // The filters go in the address, so a reload and Back bring the same list back.
  await page.getByLabel('Difficulty').selectOption('hard');
  await expect(page).toHaveURL(`/search?q=${QUERY}&difficulty=hard`);
  await expect(found(page)).toHaveText(foundText(hard.length));

  await page.getByLabel('Guided steps only').check();
  await expect(page).toHaveURL(`/search?q=${QUERY}&difficulty=hard&guided=yes`);
  await expect(page.locator('a.result')).toHaveCount(guidedAndHard.length);
  await expect(page.locator('a.result', { hasText: 'CCNP Guided Build: OSPF Multi-Area ABR Filtering' })).toBeVisible();

  await page.reload();
  await expect(searchBox(page)).toHaveValue(QUERY);
  await expect(page.locator('a.result')).toHaveCount(guidedAndHard.length);

  await page.goBack();
  await expect(page).toHaveURL(`/search?q=${QUERY}&difficulty=hard`);
  await expect(found(page)).toHaveText(foundText(hard.length));

  // Open a lab from the list.
  await page.locator('a.result[href="/labs/adv_route_bgp_redistribute_ospf_missing"]').click();
  await expect(page).toHaveURL('/labs/adv_route_bgp_redistribute_ospf_missing');
  const opened = ospf.find((lab) => lab.id === 'adv_route_bgp_redistribute_ospf_missing');
  expect(opened, 'the API result must list the lab this test opens').toBeDefined();
  await expect(page.getByRole('heading', { name: String(opened?.title) })).toBeVisible();
  // The header search is back on the lab page.
  await expect(searchBox(page)).toHaveCount(1);
  expect(errors).toEqual([]);
});

test('words typed in the box are kept when a filter changes', async ({ page }) => {
  await page.goto(`/search?q=${QUERY}`);
  await expect(searchBox(page)).toHaveValue(QUERY);

  // Type new words, do not press Enter, then pick a difficulty: the words in the box go in the address.
  await searchBox(page).fill('vlan');
  await page.getByLabel('Difficulty').selectOption('hard');
  await expect(page).toHaveURL('/search?q=vlan&difficulty=hard');
  await expect(searchBox(page)).toHaveValue('vlan');
  const vlanAndHard = await listed(page, '?q=vlan&difficulty=hard');
  await expect(found(page)).toHaveText(foundText(vlanAndHard.length));
  await expect(page.locator('a.result')).toHaveCount(vlanAndHard.length);

  // The kind and the guided checkbox do the same with whatever the box holds now.
  await searchBox(page).fill(QUERY);
  await page.getByLabel('Kind').selectOption('troubleshooting');
  await expect(page).toHaveURL(`/search?q=${QUERY}&difficulty=hard&type=troubleshooting`);
  await expect(searchBox(page)).toHaveValue(QUERY);

  await searchBox(page).fill('vlan');
  await page.getByLabel('Guided steps only').check();
  await expect(page).toHaveURL(`/search?q=vlan&difficulty=hard&type=troubleshooting&guided=yes`);
  await expect(searchBox(page)).toHaveValue('vlan');
  const narrowed = await listed(page, '?q=vlan&difficulty=hard&type=troubleshooting&guided=yes');
  await expect(found(page)).toHaveText(foundText(narrowed.length));
  await expect(page.locator('a.result')).toHaveCount(narrowed.length);
});

test('a search with no matches says so, and the filters can be cleared', async ({ page }) => {
  const everyLab = (await listed(page)).length;
  const ospf = (await listed(page, `?q=${QUERY}`)).length;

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
  await expect(found(page)).toHaveText(foundText(ospf));
});

test('the header box and the filters work at phone width', async ({ page }) => {
  const width = 390;
  const ospf = (await listed(page, `?q=${QUERY}`)).length;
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
  await expect(found(page)).toHaveText(foundText(ospf));
  await expect(page.getByLabel('Difficulty')).toBeVisible();
  const onPage = await searchBox(page).boundingBox();
  expect(onPage?.width ?? width + 1).toBeLessThan(width);
  await page.locator('a.result').first().scrollIntoViewIfNeeded();
  await expect(page.locator('a.result').first()).toBeVisible();
});
