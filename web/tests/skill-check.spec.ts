import { expect, test, type Page } from '@playwright/test';

const TRACK = '/tracks/ccna-foundations';
const FUNDAMENTALS = [
  '192.168.10.120',
  'The PC’s default gateway',
  'The interface is turned off in the router’s configuration'
];

/** Answer every question of a module with the right words. */
async function answer(page: Page, words: string[]) {
  for (const word of words) {
    await page.getByRole('button', { name: word, exact: true }).click();
    await page.getByRole('button', { name: 'Next question' }).click();
  }
}

test('the skill check suggests where to start, and the track follows it', async ({ page }) => {
  await page.goto(TRACK);
  await page.getByRole('link', { name: 'Take the skill check' }).click();
  await page.getByRole('button', { name: 'Start the skill check' }).click();
  await expect(page.getByRole('button', { name: 'Next question' })).toBeDisabled();
  await answer(page, FUNDAMENTALS);
  await page.getByRole('button', { name: 'I’m not sure' }).click();
  await page.getByRole('button', { name: 'Next question' }).click();
  // Going back keeps the answer.
  await page.getByRole('button', { name: 'Back', exact: true }).click();
  await expect(page.getByRole('button', { name: 'I’m not sure' })).toHaveAttribute('aria-pressed', 'true');
  await page.getByRole('button', { name: 'Stop here and see where to start' }).click();

  await expect(page.getByRole('heading', { name: 'Start with Network Access' })).toBeVisible();
  await expect(page.getByRole('listitem').filter({ hasText: 'Network Fundamentals' })).toContainText('3 of 3 right');
  await page.getByText('See the answers to the').click();
  await expect(page.getByText('A device that routes between the two VLANs')).toBeVisible();

  await page.getByRole('link', { name: 'See the track' }).click();
  await expect(page.getByText('Your skill check suggests starting with Network Access.')).toBeVisible();
  await expect(page.getByRole('button', { name: /Network Fundamentals/ })).toContainText('You know this');

  // Nothing is locked, and the result can be dropped.
  await page.getByRole('link', { name: 'Take it again' }).click();
  await page.getByRole('button', { name: 'Start the skill check' }).click();
  await answer(page, FUNDAMENTALS);
  await page.getByRole('button', { name: 'Stop here and see where to start' }).click();
  await page.getByRole('button', { name: 'Ignore this and start from the beginning' }).click();
  await expect(page.getByRole('link', { name: 'Take the skill check' })).toBeVisible();
});
