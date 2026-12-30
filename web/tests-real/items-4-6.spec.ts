import { spawnSync } from 'node:child_process';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { expect, test, type Locator, type Page } from '@playwright/test';
import { names } from './helpers';

/**
 * Issue #259, items 4-6, against the real GNS3 server. Each test starts its own lab and
 * removes it again, so it also passes on its own against a fresh data folder.
 *
 * Solution commands, quiz answers and lab metadata all come from the catalog at run time
 * (the site's API, or the catalog files this repo ships) instead of copies in this spec.
 */

const CATALOG = join(import.meta.dirname, '..', '..', 'catalogs');

/** Finish (remove) every session the site still has, so each test starts with no lab open. */
test.beforeEach(async ({ request, baseURL }) => {
  for (const { id } of await (await request.get('/api/sessions')).json()) {
    const answer = await request.post(`/api/sessions/${id}/discard`, {
      headers: { origin: baseURL ?? '' }
    });
    expect(answer.ok()).toBe(true);
  }
});

type SessionStep = {
  title: string;
  instructions: string;
  command_groups: { devices: string[]; commands: string[] }[];
  solution?: { why: string; command_groups: { devices: string[]; commands: string[] }[] };
  see: string;
};
type SessionDevice = { name: string; kind: string; console?: string };
type SessionView = {
  id: string;
  status: string;
  mode: 'guided' | 'challenge';
  step: number;
  step_count: number;
  hints: string[];
  hint_count: number;
  lab: { diagram: { devices: SessionDevice[] } };
  steps: SessionStep[];
};
type ChecksCatalog = {
  settle_seconds?: number;
  checks: { title: string; device: string; command: string; shows: string; passes_at_start?: boolean }[];
  solution?: { device: string; commands: string[] }[];
};
type LabCatalog = {
  title: string;
  topology: string;
  /** The title the lab's own page shows, when the catalog gives the learner one. */
  learner?: { title?: string };
  verification?: string[];
  answer_key?: { verification?: string[] };
};

/** The session the open lab page shows. */
async function sessionOf(page: Page): Promise<SessionView> {
  const id = new URL(page.url()).pathname.split('/').pop() ?? '';
  const answer = await page.request.get(`/api/sessions/${id}`);
  expect(answer.ok()).toBe(true);
  return (await answer.json()) as SessionView;
}

/** The catalog's checks for a lab, read at run time. */
function checksOf(id: string): ChecksCatalog {
  return JSON.parse(readFileSync(join(CATALOG, 'labs', id, 'checks.json'), 'utf8')) as ChecksCatalog;
}

/** The catalog's own description of a lab. */
function labCatalogOf(id: string): LabCatalog {
  return JSON.parse(readFileSync(join(CATALOG, 'labs', id, 'lab.json'), 'utf8')) as LabCatalog;
}

/**
 * The title the lab's page shows: the learner's title when the catalog ships one
 * (student_view.py: learner.title or title), and the catalog's title otherwise.
 */
function shownTitle(id: string): string {
  const entry = labCatalogOf(id);
  return entry.learner?.title || entry.title;
}

/** The console's text, as the learner sees it. */
const screenOf = (page: Page) => page.locator('.xterm-rows:visible');

/** Explicit Linux guests (a portable `host` is resolved by the server instead). */
function linuxGuests(id: string): Set<string> {
  const { nodes } = JSON.parse(readFileSync(join(CATALOG, 'topologies', `${labCatalogOf(id).topology}.json`), 'utf8')) as {
    nodes: Record<string, { template: string }>;
  };
  const templates = JSON.parse(readFileSync(join(CATALOG, 'device_templates.json'), 'utf8')) as Record<string, { role: string }>;
  return new Set(Object.entries(nodes).filter(([, { template }]) =>
    ['linux_host', 'lightweight_host'].includes(templates[template]?.role)).map(([device]) => device));
}

/** Could this box leave a Linux ping running? Portable computers still need Linux output. */
function pingsLeftRunning(command: string, device: SessionDevice, guests: Set<string>): boolean {
  return device.console !== 'vnc' && (device.kind === 'computer' || guests.has(device.name)) &&
    /^ping\s/.test(command) && !/\s-c(?:\s|\d|$)/.test(command);
}

/** The footer under the screen of a device that has no text console (the ASAv). */
const screenFoot = (page: Page) => page.locator('.screen:visible .foot');

/** Wait until the VNC screen is connected and done typing the commands it was given. */
async function screenIdle(page: Page) {
  await expect(screenFoot(page)).toContainText('Click in the screen to type', { timeout: 180_000 });
}

/** Latch the typing transition before clicking; an idle footer can belong to the previous box. */
async function screenSend(page: Page, send: Locator, tab: Locator) {
  const transition = await tab.locator('xpath=ancestor::section').evaluateHandle((console) => {
    let seen = false;
    const observer = new MutationObserver(() => {
      seen ||= console.querySelector('.screen:not([hidden]) .foot')?.textContent?.includes('Typing for you') ?? false;
    });
    observer.observe(console, { subtree: true, childList: true, characterData: true });
    return { seen: () => seen, stop: () => observer.disconnect() };
  });
  try {
    await send.click();
    await expect(tab).toHaveAttribute('aria-pressed', 'true');
    await expect.poll(() => transition.evaluate((watch) => watch.seen()), { timeout: 180_000 }).toBe(true);
    await screenIdle(page);
  } finally {
    await transition.evaluate((watch) => watch.stop());
    await transition.dispose();
  }
}

/**
 * Paste commands into a device's screen the way the browser does: one paste event carrying the
 * text, which the screen types key by key because the firewall's VNC server offers no clipboard.
 */
async function paste(page: Page, text: string) {
  const picture = page.locator('.picture:visible').first();
  await expect(picture).toBeVisible({ timeout: 60_000 });
  await picture.evaluate((element, value) => {
    const data = new DataTransfer();
    data.setData('text/plain', value);
    element.dispatchEvent(new ClipboardEvent('paste', { clipboardData: data, bubbles: true, cancelable: true }));
  }, text);
}

/**
 * A line from a step's "What you should see" block, to wait on after its commands run.
 * The first non-empty line of its first code block is what the walkthrough promises.
 */
function seeLine(step: SessionStep): RegExp | undefined {
  for (const block of step.see.matchAll(/```[^\n]*\n([\s\S]*?)```/g)) {
    const line = block[1]
      .split('\n')
      .map((each) => each.trim())
      .find((each) => each.length > 3);
    if (line) {
      // The example line is a sample of real output: a measured value in it, such as the
      // `time=3.829 ms` of a ping, is a different number on every run, and the columns of a
      // table such as `show interfaces status` are spaced differently by every device. Match
      // any number, and any run of spaces.
      const escaped = line.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
      return new RegExp(escaped.replace(/\s+/g, '\\s+').replace(/\d+\\\.\d+/g, '\\d+(?:\\.\\d+)?'));
    }
  }
  return undefined;
}

/** Open one lab in Guided mode on a fresh lab of its own, through the page the learner uses. */
async function openGuided(page: Page, id: string): Promise<SessionView> {
  await page.goto(`/labs/${id}`);
  // The page shows the learner's title, which is not always the catalog's own one.
  await expect(page.getByRole('heading', { name: shownTitle(id) })).toBeVisible();
  await expect(page.getByRole('radio', { name: 'Guided' })).toBeEnabled();
  await page.getByRole('radio', { name: 'Guided' }).check();
  await page.getByRole('button', { name: 'Start lab' }).click();
  await page.getByRole('button', { name: 'Open the lab' }).click({ timeout: 600_000 });
  await expect(page).toHaveURL(/\/sessions\//);
  const started = await sessionOf(page);
  expect(started.mode).toBe('guided');
  expect(started.step_count).toBeGreaterThan(0);
  return started;
}

/** xterm renders one div per row; ignore the empty rows below the cursor. */
async function terminalText(page: Page) {
  return (await screenOf(page).locator(':scope > div').allTextContents()).join('\n').trimEnd();
}

const terminalPrompt = /^(?:[\w.-]+(?:\([^()]*\))?[>#]|(?:\[[^\]]+\]|[\w.@:~/+-]+ ?)[#$])$/;
// iputils and BusyBox use these forms; a portable `host` can also resolve to VPCS.
const linuxPing = /(?:^PING .*\b(?:bytes of data|data bytes)\b|\bbytes from .*\bicmp_seq[= ])/m;

async function terminalDone(page: Page, before: string, commands: string[], confirm: boolean, mayPing: boolean) {
  // Require the final command's echo, not the prompt from before the click or between commands.
  // Match its tail without spaces so a long echo that wraps in xterm still counts.
  const lastCommand = commands.at(-1)!;
  const echo = lastCommand.replace(/\s/g, '').slice(-28);
  const history = before.split('\n').slice(0, -1);
  let sawEcho = false;
  const waitFor = async (end: RegExp, allowPing = false) => {
    let pingRunning = false;
    await expect.poll(async () => {
      const text = await terminalText(page);
      if (text === before) return '';
      const rows = text.split('\n');
      const last = rows.pop() ?? '';
      let overlap = Math.min(history.length, rows.length);
      while (overlap && !history.slice(-overlap).every((line, index) => line === rows[index])) overlap--;
      // A single command may fill the screen and push its entire echo out of view.
      const scrolledPastEcho = commands.length === 1 && history.length > 0 && !overlap && rows.length >= history.length;
      const fresh = rows.slice(overlap);
      sawEcho ||= fresh.join('').replace(/\s/g, '').includes(echo);
      if (!scrolledPastEcho && !sawEcho) return '';
      pingRunning = allowPing && !end.test(last) && linuxPing.test([...fresh, last].join('\n'));
      return pingRunning ? 'Linux ping running' : last;
    }, { timeout: 180_000, message: `Console after ${lastCommand}` })
      .toMatch(allowPing ? new RegExp(`${end.source}|^Linux ping running$`) : end);
    return pingRunning;
  };
  if (confirm) {
    await waitFor(/\[confirm\]$/i);
    await page.locator('.xterm-helper-textarea:visible').press('Enter');
  }
  return waitFor(terminalPrompt, mayPing);
}

/** noVNC has pixels, not text. Read native canvas pixels for the ASAv's interactive prompts. */
async function asaScreenText(page: Page) {
  const image = await page.locator('.screen:visible .picture canvas').evaluate((canvas: HTMLCanvasElement) => {
    const enlarged = document.createElement('canvas');
    enlarged.width = canvas.width * 2;
    enlarged.height = canvas.height * 2;
    const context = enlarged.getContext('2d')!;
    context.imageSmoothingEnabled = false;
    context.fillStyle = 'black';
    context.fillRect(0, 0, enlarged.width, enlarged.height);
    context.filter = 'grayscale(1) invert(1)';
    context.drawImage(canvas, 0, 0, enlarged.width, enlarged.height);
    return enlarged.toDataURL('image/png').split(',')[1];
  });
  // The real ASAv spec requires the host's Tesseract with English OCR data.
  const result = spawnSync('tesseract', ['stdin', 'stdout', '--psm', '6'], {
    input: Buffer.from(image, 'base64'), encoding: 'utf8', timeout: 10_000
  });
  if (result.status !== 0) throw new Error('Reading the ASAv screen requires working Tesseract OCR', { cause: result.error });
  return result.stdout.trim().replace(/_$/, '').trimEnd();
}

const asaPrivileged = /^[\w.-]+\s*#$/;
const asaConfig = /^[\w.-]+\s*\(config\)\s*#$/;
const asaCommandPrompt = /^[\w.-]+\s*(?:\([^()]+\)\s*)?[>#]$/;

async function asaPrompt(page: Page, wanted: RegExp, canAsk = false, before?: string): Promise<'prompt' | 'question' | ''> {
  let state: 'prompt' | 'question' | '' = '';
  await expect.poll(async () => {
    const text = await asaScreenText(page);
    if (text === before) return '';
    const lines = text.split('\n');
    const lastLine = lines.at(-1)?.trim() ?? '';
    // Some console fonts make the bracketed answer choices unreadable to OCR. The question
    // itself must be at the bottom (above at most one line of choices), not in the history.
    state = wanted.test(lastLine) ? 'prompt' : canAsk &&
      /anonymous error reporting/i.test(lines.slice(-2).join(' ')) ? 'question' : '';
    return state || lastLine;
  }, { timeout: 60_000, message: `ASAv screen showing ${canAsk ? 'the reporting question or ' : ''}${wanted}` })
    .toMatch(canAsk ? /^(prompt|question)$/ : /^prompt$/);
  return state;
}

const consoleTab = (page: Page, device: string) =>
  page.getByRole('region', { name: 'Console', exact: true }).getByRole('button', { name: device, exact: true });

async function selectConsole(tab: Locator) {
  if (await tab.getAttribute('aria-pressed') !== 'true') await tab.click();
}

/** Send the visible buttons in DOM order: solution first, then the ordinary command boxes. */
async function sendStep(page: Page, step: SessionStep, session: SessionView, guests: Set<string>, sample?: RegExp) {
  const runningPings = new Set<string>();
  let lastConsole: 'screen' | 'terminal' | undefined;
  const open = page.locator('ol.plain-list > li.open > .body');
  await expect(open).toBeVisible();
  if (step.solution) {
    const summary = open.locator('details:not([open]) > summary').filter({ hasText: /^Show the commands$/ });
    if (await summary.count()) await summary.click();
  }
  for (const send of await open.getByRole('button', { name: /^Send to .+$/ }).all()) {
    const device = (await send.innerText()).trim().slice('Send to '.length);
    const commands = (await send.locator('xpath=../following-sibling::pre').innerText()).trim().split('\n').map((line) => line.trim());
    const lastCommand = commands.at(-1)!;
    const target = session.lab.diagram.devices.find((each) => each.name === device)!;
    const screen = target.console === 'vnc';
    lastConsole = screen ? 'screen' : 'terminal';
    const tab = consoleTab(page, device);
    // Take a baseline on the actual receiving device, not the previously selected console.
    await selectConsole(tab);
    if (screen) {
      await screenIdle(page);
      const before = sample ? undefined : await asaScreenText(page);
      await screenSend(page, send, tab);
      if (commands[0] === 'enable' && /prompt ends in >/i.test(step.instructions)) {
        await asaPrompt(page, asaPrivileged, false, before);
      } else if (commands.length === 1 && lastCommand === 'configure terminal' &&
          /anonymous error reporting/i.test(step.solution?.why ?? '')) {
        if ((await asaPrompt(page, asaConfig, true, before)) === 'question') {
          await paste(page, 'N\n');
          await screenIdle(page);
          await asaPrompt(page, asaConfig);
        }
      } else if (before !== undefined) {
        await asaPrompt(page, asaCommandPrompt, false, before);
      }
    } else {
      const before = await terminalText(page);
      await send.click();
      await expect(tab).toHaveAttribute('aria-pressed', 'true');
      if (await terminalDone(page, before, commands,
        /^clear counters\b/i.test(lastCommand) && /press Enter/i.test(step.instructions),
        pingsLeftRunning(lastCommand, target, guests))) runningPings.add(device);
    }
  }
  return { runningPings, lastConsole };
}

/** Walk the guided steps, waiting for the sample or the prompt after commands actually ran. */
async function walkSteps(page: Page, session: SessionView, id: string) {
  const guests = linuxGuests(id);
  for (const [index, step] of session.steps.entries()) {
    await expect(page.getByText(`Step ${index + 1} of ${session.step_count}`)).toBeVisible();
    const sample = seeLine(step);
    const { runningPings, lastConsole } = await sendStep(page, step, session, guests, sample);
    if (sample && lastConsole === 'screen') {
      await expect.poll(() => asaScreenText(page), { timeout: 300_000 }).toMatch(sample);
    } else if (sample && lastConsole === 'terminal') {
      await expect(screenOf(page)).toContainText(sample, { timeout: 300_000 });
    }
    // NAT reads the firewall tables while the host's ping runs, in the same step.
    for (const device of runningPings) {
      await selectConsole(consoleTab(page, device));
      const before = await terminalText(page);
      if (terminalPrompt.test(before.split('\n').at(-1) ?? '')) continue;
      await page.locator('.xterm-helper-textarea:visible').press('Control+c');
      await expect.poll(async () => {
        const after = await terminalText(page);
        return after === before ? '' : after.split('\n').at(-1);
      }, { timeout: 120_000, message: `${device} prompt after stopping ping` }).toMatch(terminalPrompt);
    }
    if (index < session.step_count - 1) {
      await page.getByRole('button', { name: 'I see it, next step' }).click();
    }
  }
}

/** Check my work and wait for the panel to say what the check found. */
async function checkWork(page: Page, wanted: string | RegExp, timeout: number) {
  const panel = page.getByRole('region', { name: 'Your work' });
  await page.getByRole('button', { name: 'Check my work' }).click();
  await expect(panel).toContainText(wanted, { timeout });
  return panel;
}

/** Finish the solved lab and confirm it is off the server again. */
async function finishLab(page: Page, before: string[]) {
  const panel = page.getByRole('region', { name: 'Your work' });
  await panel.getByRole('button', { name: 'Finish lab' }).click();
  await expect(page.getByRole('checkbox', { name: /I solved it/ })).toBeChecked();
  await page.getByRole('button', { name: 'Save and remove lab' }).click();
  await expect(page.getByRole('heading', { name: 'Lab finished' })).toBeVisible({ timeout: 180_000 });
  expect(await names(page)).toEqual(before);
}

/** A check the catalog says fails at the start of the lab, to read out of the before check. */
function startsBroken(checks: ChecksCatalog): string {
  const failing = checks.checks.find((each) => !each.passes_at_start);
  expect(failing, 'the catalog names a check that fails at the start').toBeTruthy();
  return failing!.title;
}

test('4: senk_asav_inside_outside_nat Guided — paste into the ASAv screen, finish every step, Check my work', async ({
  page
}) => {
  test.setTimeout(1_800_000);
  const errors: string[] = [];
  page.on('pageerror', (error) => errors.push(error.message));
  const id = 'senk_asav_inside_outside_nat';
  const before = await names(page);
  const checks = checksOf(id);
  const catalog = labCatalogOf(id);
  const firewall = checks.solution?.[0]?.device;
  expect(firewall, 'the catalog names the device with the fix').toBeTruthy();

  // Guided mode on the ASAv lab: every step leads to the firewall's screen.
  const started = await openGuided(page, id);

  // Do each step from its own commands, with the ASAv's screen typing for the learner.
  await walkSteps(page, started, id);

  // Paste a verification command into the screen; the footer says when the typing is done.
  if (!(await page.locator('.picture:visible').count())) {
    await page.getByRole('button', { name: `Open the ${firewall} console` }).click();
  }
  await expect(page.locator('.screen:visible')).toBeVisible();
  await screenIdle(page);
  const verify = catalog.verification?.find((command) => /^show /.test(command));
  expect(verify, 'the catalog suggests a show command to verify with').toBeTruthy();
  await paste(page, `${verify}\n`);
  await screenIdle(page);

  // Check my work: every check passes and the lab can be finished.
  await checkWork(page, 'It all works. You solved it!', 600_000);
  await finishLab(page, before);
  expect(errors).toEqual([]);
});

test('5: rhel9_nmcli_static_ip_dns Guided — Check my work before and after', async ({ page }) => {
  test.setTimeout(1_800_000);
  const errors: string[] = [];
  page.on('pageerror', (error) => errors.push(error.message));
  const id = 'rhel9_nmcli_static_ip_dns';
  const before = await names(page);
  const checks = checksOf(id);

  const started = await openGuided(page, id);

  // Before: something in the catalog's own checks fails, and no fix is shown.
  const panel = await checkWork(page, 'Not solved yet', 300_000);
  await expect(panel).toContainText(startsBroken(checks));
  for (const group of checks.solution ?? []) {
    for (const command of group.commands) {
      await expect(panel).not.toContainText(command);
    }
  }

  // Do the steps: each step's commands go to its device, and it shows what the step promises.
  await walkSteps(page, started, id);

  // After: everything works, so the lab can be finished and comes off the server.
  const solved = 'It all works. You solved it!';
  try {
    await checkWork(page, solved, 300_000);
  } catch (error) {
    const result = await panel.innerText({ timeout: 5_000 }).catch(() => '');
    const tails: string[] = [];
    for (const name of new Set(checks.checks.map((check) => check.device))) {
      if (!result.includes(`${name} is busy.`)) continue;
      try {
        const tab = consoleTab(page, name);
        if (await tab.getAttribute('aria-pressed', { timeout: 5_000 }) !== 'true') await tab.click({ timeout: 5_000 });
        const tail = (await terminalText(page)).split('\n').slice(-20).join('\n');
        tails.push(`${name} console (last 20 lines):\n${tail}`);
      } catch {
        tails.push(`${name} console tail unavailable`);
      }
    }
    if (!tails.length) throw error;
    if (error instanceof Error) error.message += `\n\n${tails.join('\n\n')}`;
    throw error;
  }
  await finishLab(page, before);
  expect(errors).toEqual([]);
});

for (const id of ['ccnp_ospf_multi_area_abrs_filtering', 'ccnp_qos_classification_marking_policy']) {
  test(`6: ${id} Guided — Check my work before and after`, async ({ page }) => {
    // A CCNP lab can take six minutes to open, and the check after the last change settles.
    test.setTimeout(2_700_000);
    const errors: string[] = [];
    page.on('pageerror', (error) => errors.push(error.message));
    const before = await names(page);
    const checks = checksOf(id);

    const started = await openGuided(page, id);

    // Before: something in the catalog's own checks fails, and the panel does not give the fix.
    const panel = await checkWork(page, 'Not solved yet', 600_000);
    await expect(panel).toContainText(startsBroken(checks));
    for (const group of checks.solution ?? []) {
      for (const command of group.commands) {
        await expect(panel).not.toContainText(command);
      }
    }

    // Do the steps: each step's commands go to its device, and it shows what the step promises.
    await walkSteps(page, started, id);

    // After: everything works, so the lab can be finished and comes off the server.
    await checkWork(page, 'It all works. You solved it!', 600_000);
    await finishLab(page, before);
    expect(errors).toEqual([]);
  });
}
