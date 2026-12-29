import { expect, test, type Page } from '@playwright/test';

const LAB = '“My PC is plugged in, but nothing loads”';
const LAB_PAGE = '/labs/ccna_na_access_vlan_wrong';

async function projectsOnServer(page: Page) {
  return (await page.request.get('http://127.0.0.1:38000/v2/projects')).json();
}
const screenOf = (page: Page) => page.locator('.xterm-rows:visible');

async function openLab(page: Page, mode: 'Guided' | 'Challenge') {
  await page.goto(LAB_PAGE);
  await page.getByRole('radio', { name: mode }).check();
  await page.getByRole('button', { name: 'Start lab' }).click();
  await page.getByRole('button', { name: 'Open the lab' }).click({ timeout: 90_000 });
  await expect(page).toHaveURL(/\/sessions\//);
}
async function finishLab(page: Page) {
  await page.getByRole('button', { name: 'Finish lab' }).first().click();
  await page.getByRole('button', { name: 'Save and remove lab' }).click();
  await expect(page.getByRole('heading', { name: 'Lab finished' })).toBeVisible();
  expect(await projectsOnServer(page)).toEqual([]);
}

// A test that fails half way must not leave its lab in the way of the next one.
test.beforeEach(async ({ request, baseURL }) => {
  for (const { id } of await (await request.get('/api/sessions')).json()) {
    const answer = await request.post(`/api/sessions/${id}/finish`, {
      headers: { origin: baseURL ?? '' },
      data: { notes: '', completed: false }
    });
    expect(answer.ok()).toBe(true);
  }
});

test('from the track to the lesson, the lab and Finish', async ({ page }) => {
  const errors: string[] = [];
  page.on('pageerror', (error) => errors.push(error.message));

  await page.goto('/');
  await page.getByRole('link', { name: 'Start with CCNA Foundations' }).click();
  await expect(page.getByRole('heading', { name: 'CCNA Foundations' })).toBeVisible();
  await page.getByRole('button', { name: /Network Access/ }).click();
  await page.getByRole('link', { name: /What a VLAN does/ }).click();

  await page.getByRole('button', { name: 'Yes, they share a switch' }).click();
  await expect(page.getByText('Not quite.')).toBeVisible();
  await page.getByRole('button', { name: 'No, they’re in separate networks' }).click();
  await page.getByRole('button', { name: 'Next question' }).click();
  await page.getByRole('button', { name: 'The switch port it’s plugged into' }).click();
  await page.getByRole('button', { name: 'Next question' }).click();
  await page.getByRole('button', { name: 'The VLAN their PC is in' }).click();
  await page.getByRole('button', { name: 'Finish lesson' }).click();
  await page.getByRole('link', { name: 'Continue' }).click();

  await expect(page.getByRole('heading', { name: LAB })).toBeVisible();
  await page.getByRole('button', { name: 'Start lab' }).click();
  await expect(page.getByText(/Starting your lab/)).toBeVisible();
  await page.getByRole('button', { name: 'Open the lab' }).click({ timeout: 90_000 });

  // Follow every step: send its commands, see what it promises, then go on.
  const promised = ['100% packet loss', 'default via', 'connected', 'MGMT', /interface Ethernet0\/1.*#end/, ' 0% packet loss'];
  for (const [index, output] of promised.entries()) {
    await expect(page.getByText(`Step ${index + 1} of 6`)).toBeVisible();
    await page.getByRole('button', { name: /^Send to/ }).click();
    await expect(screenOf(page)).toContainText(output);
    if (index < 5) await page.getByRole('button', { name: 'I see it, next step' }).click();
  }
  expect(await projectsOnServer(page)).toHaveLength(1);

  // The last step's own button opens the same question.
  await page.getByRole('main').getByRole('button', { name: 'Finish lab' }).click();
  await expect(page.getByRole('checkbox', { name: /I solved it/ })).toBeChecked();
  await page.getByLabel('Notes for next time').fill('Wrong VLAN on the port.');
  await page.getByRole('button', { name: 'Save and remove lab' }).click();
  await expect(page.getByText('This lab was about')).toBeVisible();
  expect(await projectsOnServer(page)).toEqual([]);

  await page.getByRole('link', { name: 'Back to my track' }).click();
  await expect(page.getByText(/^1 of 55 labs and 1 of 8 lessons done/)).toBeVisible();
  await expect(page.getByRole('link', { name: '1 lab running' })).toHaveCount(0);
  expect(errors).toEqual([]);
});

test('Challenge keeps the topic hidden until the end', async ({ page }) => {
  await openLab(page, 'Challenge');
  await expect(page.getByRole('heading', { name: 'The ticket' })).toBeVisible();
  await expect(page.getByRole('main')).not.toContainText('VLAN');
  await expect(page.getByRole('button', { name: /Hint 2/ })).toBeDisabled();
  await page.getByRole('button', { name: /Hint 1/ }).click();
  await expect(page.getByRole('button', { name: /Hint 2/ })).toBeEnabled();
  await finishLab(page);
  await expect(page.getByText('This lab was about')).toBeVisible();
});

test('leaving a lab and coming back keeps its place and its console', async ({ page }) => {
  await openLab(page, 'Guided');
  await page.getByRole('button', { name: 'I see it, next step' }).click();
  await page.getByRole('button', { name: 'Open the SW1 console' }).click();
  await page.keyboard.type('show vlan brief\n');
  await expect(screenOf(page)).toContainText('VLAN');

  // Tab belongs to the device. Shift+Tab is how the keyboard gets out again.
  await page.keyboard.press('Shift+Tab');
  await expect(page.locator('.xterm-helper-textarea:focus')).toHaveCount(0);

  await page.getByRole('link', { name: 'NetOps Labs home' }).click();
  await expect(page.getByText(/You’re on step 2 of 6/)).toBeVisible();
  // The joined track offers the same lab again further down.
  await page.locator('#running').getByRole('link', { name: 'Resume lab' }).click();
  await expect(page.getByText('Step 2 of 6')).toBeVisible();
  await page.getByRole('button', { name: 'Open the SW1 console' }).click();
  await expect(screenOf(page)).toContainText('show vlan brief');
  await finishLab(page);
});

test('a lab without written steps says so, and the track shows the labs that have them', async ({ page }) => {
  const track = await (await page.request.get('/api/tracks/ccna-foundations')).json();
  const labs = track.modules.flatMap((module: { items: { kind: string; guided: boolean }[] }) => module.items);
  // The last one on the path, so that trying it does not change what later tests are told to do next.
  const unwritten = labs.filter((item: { kind: string; guided: boolean }) => item.kind === 'lab' && !item.guided).pop();
  const guidedCount = labs.filter((item: { guided: boolean }) => item.guided).length;

  await page.goto(`/labs/${unwritten.id}`);
  await expect(page.getByRole('radio', { name: 'Guided' })).toBeDisabled();
  await page.getByRole('button', { name: 'Start lab' }).click();
  await page.getByRole('button', { name: 'Open the lab' }).click({ timeout: 90_000 });
  await page.getByRole('button', { name: 'Guided, not ready yet' }).press('Enter');
  await expect(page.getByRole('alert')).toContainText('no Guided steps yet');
  await page.getByRole('button', { name: 'OK' }).click();
  await expect(page.getByRole('heading', { name: 'The ticket' })).toBeVisible();
  await finishLab(page);

  await page.goto(`/labs/${unwritten.id}`);
  await page.getByRole('link', { name: 'See the labs that have Guided steps' }).click();
  const rows = page.locator('a.item:visible');
  await expect(rows).toHaveCount(guidedCount);
  await page.getByRole('link', { name: 'Show all labs' }).click();
  await expect(page.getByRole('link', { name: 'Show only Guided labs' })).toBeVisible();
});

test('Discard removes the lab and saves nothing', async ({ page }) => {
  await openLab(page, 'Guided');
  await page.getByRole('button', { name: 'Discard', exact: true }).click();
  await page.getByRole('button', { name: 'Keep working' }).click();
  expect(await projectsOnServer(page)).toHaveLength(1);

  await page.getByRole('button', { name: 'Discard', exact: true }).click();
  await page.getByRole('button', { name: 'Discard lab' }).click();
  await expect(page).toHaveURL(/\/tracks\//);
  await expect(page.getByRole('link', { name: '1 lab running' })).toHaveCount(0);
  expect(await projectsOnServer(page)).toEqual([]);
  expect(await (await page.request.get('/api/sessions')).json()).toEqual([]);
});
