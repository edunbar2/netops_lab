import { expect, test, type Page } from '@playwright/test';

test.beforeEach(async ({ request, baseURL }) => {
  for (const { id } of await (await request.get('/api/sessions')).json()) {
    const answer = await request.post(`/api/sessions/${id}/discard`, { headers: { origin: baseURL ?? '' } });
    expect(answer.ok()).toBe(true);
  }
});

/** Build the ASAv lab and open the firewall's screen. */
async function openScreen(page: Page) {
  await page.goto('/labs/sec_asav_nat_missing');
  await page.getByRole('button', { name: 'Start lab' }).click();
  await page.getByRole('button', { name: 'Open the lab' }).click({ timeout: 90_000 });
  await page.getByRole('button', { name: 'Open the ASAV1 console' }).click();
  await expect(page.getByText('Click in the screen to type')).toBeVisible({ timeout: 30_000 });
}

/** Record what the page sends to a device: text to a terminal, or the keys pressed on a screen. */
function record(page: Page) {
  const sent = { text: [] as string[], keys: [] as number[] };
  page.on('websocket', (socket) =>
    socket.on('framesent', ({ payload }) => {
      if (typeof payload === 'string') sent.text.push(JSON.parse(payload).type);
      // A VNC key event: its type, whether the key went down, two empty bytes and the key.
      else if (payload.length === 8 && payload[0] === 4 && payload[1] === 1) sent.keys.push(payload.readUInt32BE(4));
    })
  );
  return sent;
}

test('the firewall shows its screen in the lab page', async ({ page }) => {
  const errors: string[] = [];
  page.on('pageerror', (error) => errors.push(error.message));
  await openScreen(page);
  await expect(page.locator('canvas:visible')).toHaveAttribute('width', '640');
  await page.locator('canvas:visible').click();
  await page.keyboard.press('Shift+Tab');
  await expect(page.locator('canvas:focus')).toHaveCount(0);
  expect(errors).toEqual([]);
});

test('pasted text is typed on the screen and in a terminal', async ({ page, context }) => {
  await context.grantPermissions(['clipboard-read', 'clipboard-write']);
  const sent = record(page);
  await openScreen(page);
  await page.evaluate(() => navigator.clipboard.writeText('show ver\r\nA'));
  await page.locator('canvas:visible').click();
  await page.keyboard.press('Control+V');
  // The line break is Enter, and nothing else is, so the last line waits to be entered.
  const typed = [...'show ver'].map((letter) => letter.charCodeAt(0));
  const [shift, enter] = [0xffe1, 0xff0d];
  // Control was down before the browser knew that this was a paste.
  await expect.poll(() => sent.keys).toEqual([0xffe3, ...typed, enter, shift, 'A'.charCodeAt(0)]);

  await page.getByRole('button', { name: 'INSIDE_R', exact: true }).click();
  await expect(page.locator('.xterm:visible')).toBeVisible();
  sent.text.length = 0;
  await page.keyboard.press('Control+V');
  await expect.poll(() => sent.text).toEqual(['show ver\rA']);
});
