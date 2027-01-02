import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { expect, type Locator, type Page } from '@playwright/test';
import { consoleDone, linuxPing, ownProjects, terminalPrompt } from './track-plan.mjs';

/**
 * The helpers the real-server specs share. Nothing here talks to the site on its own: the
 * runner (`tests-real/run.mjs`) builds the pages, starts the site on port 8602 and stops it.
 *
 * The guided-lab part below (steps, consoles, Check my work, Finish) is used by the item
 * specs and by the track spec (`tests-real/track/track.spec.ts`): a lab is played the same way
 * whether a person is walking the track or the item specs are testing the lab on its own.
 */

/** The catalog this repo ships: labs, topologies, tracks and device templates. */
const CATALOG = join(import.meta.dirname, '..', '..', 'catalogs');

/**
 * The GNS3 server the run may use. There is no default: the address comes from
 * NETOPS_GNS3_SERVER, the same variable the runner reads before it starts the site.
 */
export function server(): string {
  const address = process.env.NETOPS_GNS3_SERVER?.trim();
  if (!address) {
    throw new Error(
      'NETOPS_GNS3_SERVER is not set. Point it at the GNS3 server the real-server run may use ' +
        'and run `npm run test:real` from web/.'
    );
  }
  return address.replace(/\/+$/, '');
}

/** The name every lab this run starts has on the server. The runner removes all of them again. */
export const LAB_PREFIX = 'NetOpsLabs_browser_';

/** The names of every project on the GNS3 server, sorted. */
export async function names(page: Page): Promise<string[]> {
  const answer = await page.request.get(`${server()}/v2/projects`);
  if (!answer.ok()) {
    throw new Error(`The GNS3 server answered HTTP ${answer.status()} for its project list.`);
  }
  const projects = (await answer.json()) as { name: string }[];
  return projects.map((each) => each.name).sort();
}

/** The projects on the GNS3 server that this browser run owns, sorted. */
export async function madeLabs(page: Page): Promise<string[]> {
  return (await names(page)).filter((name) => name.startsWith(LAB_PREFIX));
}

/**
 * The projects on the GNS3 server whose name starts `prefix`, sorted — the labs one run owns
 * (`NetOpsLabs_<instance>_`). Nothing else on the server counts for that run: another run's
 * labs, a person's project made meanwhile and a trial run's are all left out.
 */
export async function ownNames(page: Page, prefix: string): Promise<string[]> {
  return ownProjects(await names(page), prefix);
}

/** One lab the site lists, as `GET /api/search` gives it. */
export type LabSummary = {
  kind: 'lab';
  id: string;
  title: string;
  minutes: number;
  guided: boolean;
  difficulty: 'intro' | 'easy' | 'medium' | 'hard';
  type: string;
  done: boolean;
  track: string | null;
  module: string | null;
};

/** The labs the site's catalog lists, optionally narrowed the way the search page narrows them. */
export async function labs(page: Page, query = ''): Promise<LabSummary[]> {
  const answer = await page.request.get(`/api/search${query ? `?q=${encodeURIComponent(query)}` : ''}`);
  if (!answer.ok()) {
    throw new Error(`The site answered HTTP ${answer.status()} for /api/search.`);
  }
  return (await answer.json()) as LabSummary[];
}

/** One track the site lists, as `GET /api/tracks` gives it. */
export type TrackSummary = {
  id: string;
  name: string;
  summary: string;
  color: string;
  leads_to: string[];
  has_path: boolean;
  mine: boolean;
  lab_count: number;
  labs_done: number;
};

/** The tracks in the site's catalog. */
export async function tracks(page: Page): Promise<TrackSummary[]> {
  const answer = await page.request.get('/api/tracks');
  if (!answer.ok()) {
    throw new Error(`The site answered HTTP ${answer.status()} for /api/tracks.`);
  }
  return (await answer.json()) as TrackSummary[];
}

/** One lab as its page shows it, as `GET /api/labs/{id}` gives it. */
export type Lab = {
  kind: 'lab';
  id: string;
  title: string;
  checked: boolean;
  questions: boolean;
  situation: string;
  teaches: string;
  outcomes: string[];
  requirements: string[];
  notes: string[];
  [field: string]: unknown;
};

/** The catalog entry for one lab. */
export async function lab(page: Page, id: string): Promise<Lab> {
  const answer = await page.request.get(`/api/labs/${encodeURIComponent(id)}`);
  if (!answer.ok()) {
    throw new Error(`The site answered HTTP ${answer.status()} for /api/labs/${id}.`);
  }
  return (await answer.json()) as Lab;
}

type ConsoleChunk = { seq: number; device: string; bytes: Buffer };
type ConsoleWatch = { counter: number; chunks: ConsoleChunk[] };

const consoleWatches = new WeakMap<Page, ConsoleWatch>();

/**
 * Record what each device's console WebSocket receives, from the first navigation on.
 * The console keeps one socket per page load (and a fresh one after a reload), so every socket
 * for a device is merged into one stream. Call once per test before the page navigates.
 */
export function watchConsoles(page: Page): void {
  if (consoleWatches.has(page)) return;
  const watch: ConsoleWatch = { counter: 0, chunks: [] };
  consoleWatches.set(page, watch);
  page.on('websocket', (socket) => {
    const path = new URL(socket.url()).pathname;
    const marker = '/consoles/';
    const at = path.lastIndexOf(marker);
    if (at < 0) return;
    const device = decodeURIComponent(path.slice(at + marker.length).replace(/\/.*$/, ''));
    if (!device) return;
    socket.on('framereceived', ({ payload }) => {
      // Binary frames are the console's raw terminal output; text frames are JSON error notices.
      if (typeof payload === 'string') return;
      watch.counter += 1;
      watch.chunks.push({ seq: watch.counter, device, bytes: Buffer.from(payload) });
    });
  });
}

function consoleWatch(page: Page): ConsoleWatch {
  const watch = consoleWatches.get(page);
  if (!watch) throw new Error('watchConsoles(page) must be called before the page navigates.');
  return watch;
}

/** A monotonic mark; consoleText(device, mark) then reads only what arrived after it. */
export function consoleMark(page: Page): number {
  return consoleWatch(page).counter;
}

/** One device console's received bytes as plain text, optionally only after a mark. */
export function consoleText(page: Page, device: string, since = 0): string {
  const chunks = consoleWatch(page).chunks.filter((chunk) => chunk.device === device && chunk.seq > since);
  if (!chunks.length) return '';
  return plainText(Buffer.concat(chunks.map((chunk) => chunk.bytes)).toString('utf8'));
}

/** Strip escape sequences and control characters; call `\r\n` and lone `\r` newlines. */
function plainText(raw: string): string {
  return raw
    .replace(/\u001b\][^\u0007\u001b\u009c]*(?:\u0007|\u001b\\|\u009c|$)/g, '')
    .replace(/\u001b[PX^_][^\u001b]*(?:\u001b\\|$)/g, '')
    .replace(/(?:\u001b\[|\u009b)[0-?]*[ -/]*[@-~]/g, '')
    .replace(/\u001b[ -/]*[0-~]/g, '')
    .replace(/\r\n/g, '\n')
    .replace(/\r/g, '\n')
    .replace(/[\u0000-\u0008\u000b\u000c\u000e-\u001f\u007f-\u009f]/g, '');
}

// ---------------------------------------------------------------------------------------
// Guided labs: the session view, the consoles, the steps, Check my work and Finish
// ---------------------------------------------------------------------------------------

/** One guided step of a session, as `GET /api/sessions/{id}` gives it. */
export type SessionStep = {
  title: string;
  instructions: string;
  command_groups: { devices: string[]; commands: string[] }[];
  solution?: { why: string; command_groups: { devices: string[]; commands: string[] }[] };
  see: string;
};
export type SessionDevice = { name: string; kind: string; console?: string };
export type SessionView = {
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
export type ChecksCatalog = {
  settle_seconds?: number;
  checks: { title: string; device: string; command: string; shows: string; passes_at_start?: boolean }[];
  solution?: { device: string; commands: string[] }[];
};
export type LabCatalog = {
  title: string;
  topology: string;
  /** The title the lab's own page shows, when the catalog gives the learner one. */
  learner?: { title?: string };
  verification?: string[];
  answer_key?: { verification?: string[] };
};

/** The session the open lab page shows. */
export async function sessionOf(page: Page): Promise<SessionView> {
  const id = new URL(page.url()).pathname.split('/').pop() ?? '';
  const answer = await page.request.get(`/api/sessions/${id}`);
  expect(answer.ok()).toBe(true);
  return (await answer.json()) as SessionView;
}

/** The catalog's checks for a lab, read at run time. */
export function checksOf(id: string): ChecksCatalog {
  return JSON.parse(readFileSync(join(CATALOG, 'labs', id, 'checks.json'), 'utf8')) as ChecksCatalog;
}

/** The catalog's own description of a lab. */
export function labCatalogOf(id: string): LabCatalog {
  return JSON.parse(readFileSync(join(CATALOG, 'labs', id, 'lab.json'), 'utf8')) as LabCatalog;
}

/**
 * The title the lab's page shows: the learner's title when the catalog ships one
 * (student_view.py: learner.title or title), and the catalog's title otherwise.
 */
export function shownTitle(id: string): string {
  const entry = labCatalogOf(id);
  return entry.learner?.title || entry.title;
}

/** The console's text, as the learner sees it. */
export const screenOf = (page: Page) => page.locator('.xterm-rows:visible');

/** Explicit Linux guests (a portable `host` is resolved by the server instead). */
export function linuxGuests(id: string): Set<string> {
  const { nodes } = JSON.parse(readFileSync(join(CATALOG, 'topologies', `${labCatalogOf(id).topology}.json`), 'utf8')) as {
    nodes: Record<string, { template: string }>;
  };
  const templates = JSON.parse(readFileSync(join(CATALOG, 'device_templates.json'), 'utf8')) as Record<string, { role: string }>;
  return new Set(Object.entries(nodes).filter(([, { template }]) =>
    ['linux_host', 'lightweight_host'].includes(templates[template]?.role)).map(([device]) => device));
}

/** Could this box leave a Linux ping running? Portable computers still need Linux output. */
export function pingsLeftRunning(command: string, device: SessionDevice, guests: Set<string>): boolean {
  return device.console !== 'vnc' && (device.kind === 'computer' || guests.has(device.name)) &&
    /^ping\s/.test(command) && !/\s-c(?:\s|\d|$)/.test(command);
}

/** The footer under the screen of a device that has no text console (the ASAv). */
export const screenFoot = (page: Page) => page.locator('.screen:visible .foot');

/** Wait until the VNC screen is connected and done typing the commands it was given. */
export async function screenIdle(page: Page) {
  await expect(screenFoot(page)).toContainText('Click in the screen to type', { timeout: 180_000 });
}

/** Latch the typing transition before clicking; an idle footer can belong to the previous box. */
export async function screenSend(page: Page, send: Locator, tab: Locator) {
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
export async function paste(page: Page, text: string) {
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
export function seeLine(step: SessionStep): RegExp | undefined {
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

/**
 * Wait for the started lab to build, then open it. A build that fails says so on the page at once,
 * so stop there with what the page says instead of waiting out the whole time limit.
 */
export async function openBuiltLab(page: Page): Promise<void> {
  const open = page.getByRole('button', { name: 'Open the lab' });
  const failed = page.getByText('Your lab could not start', { exact: true });
  await expect(open.or(failed)).toBeVisible({ timeout: 600_000 });
  if (await failed.isVisible()) {
    const why = await page.locator('.problem p').allInnerTexts();
    throw new Error(`The lab could not start: ${why.join(' ') || 'the page gave no reason'}`);
  }
  await open.click();
}

/** Start the lab page already open in Guided mode, and wait for the lab to build. */
export async function startGuided(page: Page): Promise<SessionView> {
  await expect(page.getByRole('radio', { name: 'Guided' })).toBeEnabled();
  await page.getByRole('radio', { name: 'Guided' }).check();
  await page.getByRole('button', { name: 'Start lab' }).click();
  await openBuiltLab(page);
  await expect(page).toHaveURL(/\/sessions\//);
  const started = await sessionOf(page);
  expect(started.mode).toBe('guided');
  expect(started.step_count).toBeGreaterThan(0);
  return started;
}

/** Open one lab in Guided mode on a fresh lab of its own, through the page the learner uses. */
export async function openGuided(page: Page, id: string): Promise<SessionView> {
  await page.goto(`/labs/${id}`);
  // The page shows the learner's title, which is not always the catalog's own one.
  await expect(page.getByRole('heading', { name: shownTitle(id) })).toBeVisible();
  return startGuided(page);
}

/** xterm renders one div per row; ignore the empty rows below the cursor. */
export async function terminalText(page: Page) {
  return (await screenOf(page).locator(':scope > div').allTextContents()).join('\n').trimEnd();
}

// A shell prompt as the whole of a line, and the output of a Linux ping still running; both
// are track-plan.mjs's, which decides when a console is done (`consoleDone`). Re-exported here
// for the specs that already read them from this module.
export { terminalPrompt, linuxPing };

export async function terminalDone(
  page: Page,
  device: string,
  since: number,
  commands: string[],
  confirm: boolean,
  mayPing: boolean
) {
  // Require the final command's echo, not the prompt from before the click or between commands.
  // Match its tail without spaces so a long echo that wraps still counts.
  const lastCommand = commands.at(-1)!;
  const echo = lastCommand.replace(/\s/g, '').slice(-28);
  /** Say what the console did receive when a wait fails: the whole of it is gone from the page. */
  const withReceived = (error: unknown) => {
    const text = consoleText(page, device, since);
    if (error instanceof Error) {
      error.message += `\nLast 400 chars received on ${device} console:\n${text.slice(-400)}`;
      return error;
    }
    return new Error(String(error));
  };
  const noEcho = (text: string) =>
    `no echo of "${lastCommand}" yet; last 400 chars received: ${text.slice(-400)}`;
  const wait = async (answer: () => string, matches: RegExp) => {
    await expect.poll(async () => answer(), { timeout: 180_000, message: `Console after ${lastCommand}` })
      .toMatch(matches)
      .catch((error) => {
        throw withReceived(error);
      });
  };
  if (confirm) {
    // A step's command can stop at a question (`clear counters` -> [confirm]); answer it first.
    await wait(() => {
      const text = consoleText(page, device, since);
      if (!text.replace(/\s/g, '').includes(echo)) return noEcho(text);
      return text.trimEnd().split('\n').at(-1)?.trim() ?? '';
    }, /\[confirm\]$/i);
    await page.locator('.xterm-helper-textarea:visible').press('Enter');
  }
  let pingRunning = false;
  await wait(() => {
    const text = consoleText(page, device, since);
    // Whether the console is finished with the command (track-plan.mjs consoleDone): a prompt
    // that came after the echo — followed by a background job's late output like `/ # punt!` or
    // by nothing — is done; a command still running has no prompt after its echo.
    const state = consoleDone(text, echo, mayPing);
    pingRunning = state === 'ping';
    if (state === 'no echo') return noEcho(text);
    return state === 'ping' ? 'Linux ping running' : state;
  }, mayPing ? /^(?:done|Linux ping running)$/ : /^done$/);
  return pingRunning;
}

export const consoleTab = (page: Page, device: string) =>
  page.getByRole('region', { name: 'Console', exact: true }).getByRole('button', { name: device, exact: true });

export async function selectConsole(tab: Locator) {
  if (await tab.getAttribute('aria-pressed') !== 'true') await tab.click();
}

/** Wait for the password prompt, or for the command to end without one, and type the password. */
async function typePassword(page: Page, device: string, since: number, password: string) {
  const end = () => consoleText(page, device, since).trimEnd().split('\n').at(-1)?.trim() ?? '';
  await expect.poll(end, { timeout: 60_000, message: `${device} password prompt` }).toMatch(/Password:$|^[\w.-]+[#>]$/i);
  if (!/Password:$/i.test(end())) return;
  await page.locator('.xterm-helper-textarea:visible').focus();
  await page.keyboard.type(`${password}\r`, { delay: 20 });
}

/** Send the visible buttons in DOM order: solution first, then the ordinary command boxes. */
export async function sendStep(page: Page, step: SessionStep, session: SessionView, guests: Set<string>) {
  const runningPings = new Set<string>();
  const devices: string[] = [];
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
    if (!devices.includes(device)) devices.push(device);
    const tab = consoleTab(page, device);
    // Take a baseline on the actual receiving device, not the previously selected console.
    await selectConsole(tab);
    if (screen) {
      await screenIdle(page);
      await screenSend(page, send, tab);
      // `configure terminal` asks whether to enable anonymous error reporting. N answers it, and
      // at a normal prompt the letter is a harmless error. Check my work shows whether it all took.
      if (commands.includes('configure terminal')) {
        await paste(page, 'N\n');
        await screenIdle(page);
      }
    } else {
      const mark = consoleMark(page);
      await send.click();
      await expect(tab).toHaveAttribute('aria-pressed', 'true');
      // An SSH login stops at "Password:". The walkthrough says which password to type there.
      const password = /^ssh\b/.test(lastCommand) && /password `([^`]+)`/i.exec(`${step.instructions}\n${step.see}`)?.[1];
      if (password) await typePassword(page, device, mark, password);
      if (await terminalDone(page, device, mark, commands,
        /^clear counters\b/i.test(lastCommand) && /press Enter/i.test(step.instructions),
        pingsLeftRunning(lastCommand, target, guests))) runningPings.add(device);
    }
  }
  return { runningPings, lastConsole, devices };
}

/** What one guided step's commands made its consoles show. */
export type StepSaw = {
  /** The step's number as the learner sees it: 1 up. */
  step: number;
  title: string;
  /** The line the walkthrough says the learner should see, when it gives one. */
  sample: RegExp | null;
  /**
   * Whether the sample was looked for at all. False when the step had none, and false when the
   * step's commands went to a picture screen (the ASAv): nothing there is read as text, so a
   * sample that was never looked for must not be reported as one the learner did not see.
   */
  checked: boolean;
  /** Whether a console the step sent commands to showed that line. */
  seen: boolean;
  /** What each console the step sent commands to received, from the step's own commands on. */
  consoles: { device: string; text: string }[];
};

export type WalkOptions = {
  /**
   * `assert` (the default, as the item specs want it): a "What you should see" line that never
   * appears fails the test. `record`: it only sets `seen` on the StepSaw given to `onStep`, so a
   * caller can record what the walkthrough promised but the console did not show, and go on.
   */
  see?: 'assert' | 'record';
  /** How long to wait for that line, in ms. Default 300_000 when asserting, 20_000 when recording. */
  seeTimeout?: number;
  /** Called once per step, after its commands ran. */
  onStep?: (saw: StepSaw) => void;
};

/** Whether what the consoles received shows the sample, waiting up to `timeout` for it. */
async function consoleSees(
  page: Page,
  devices: string[],
  mark: number,
  sample: RegExp,
  timeout: number
): Promise<boolean> {
  const until = Date.now() + timeout;
  for (;;) {
    const text = devices.map((device) => consoleText(page, device, mark).replace(/\s+/g, ' '));
    if (text.some((each) => sample.test(each))) return true;
    if (Date.now() >= until) return false;
    await page.waitForTimeout(500);
  }
}

/** Walk the guided steps, waiting for the sample on a text console after its commands actually ran. */
export async function walkSteps(page: Page, session: SessionView, id: string, options: WalkOptions = {}) {
  const guests = linuxGuests(id);
  const asserting = options.see !== 'record';
  const wait = options.seeTimeout ?? (asserting ? 300_000 : 20_000);
  for (const [index, step] of session.steps.entries()) {
    await expect(page.getByText(`Step ${index + 1} of ${session.step_count}`)).toBeVisible();
    const sample = seeLine(step);
    const mark = consoleMark(page);
    const { runningPings, lastConsole, devices } = await sendStep(page, step, session, guests);
    // The screen's footer says when the typing is done; nothing is read off the ASAv screen.
    let seen = false;
    const checked = Boolean(sample) && lastConsole === 'terminal';
    if (checked) {
      if (asserting) {
        await expect(screenOf(page)).toContainText(sample!, { timeout: wait });
        seen = true;
      } else {
        seen = await consoleSees(page, devices, mark, sample!, wait);
      }
    }
    if (options.onStep) {
      options.onStep({
        step: index + 1,
        title: step.title,
        sample: sample ?? null,
        checked,
        seen,
        consoles: devices.map((device) => ({ device, text: consoleText(page, device, mark) }))
      });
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
export async function checkWork(page: Page, wanted: string | RegExp, timeout: number) {
  const panel = page.getByRole('region', { name: 'Your work' });
  await page.getByRole('button', { name: 'Check my work' }).click();
  await expect(panel).toContainText(wanted, { timeout });
  return panel;
}

export type FinishOptions = {
  /** Where the Finish lab button is: in the Check my work panel (default), or the page header. */
  where?: 'panel' | 'header';
  /**
   * Whether the site already counts the work solved, so the dialog opens with "I solved it"
   * ticked (the default). False requires it to be unticked and leaves it so.
   */
  solved?: boolean;
  /**
   * The start of every project name this run makes (`NetOpsLabs_<instance>_`). Given, only the
   * names that start with it are compared with `before`, so another run's labs or a project a
   * person made during the lab do not count. Not given, the whole project list is compared, as
   * `npm run test:real` expects.
   */
  prefix?: string;
};

/** Finish the solved lab and confirm it is off the server again. */
export async function finishLab(page: Page, before: string[], options: FinishOptions = {}) {
  const { where = 'panel', solved = true, prefix } = options;
  const button = where === 'panel'
    ? page.getByRole('region', { name: 'Your work' }).getByRole('button', { name: 'Finish lab' })
    : page.getByRole('button', { name: 'Finish lab' }).first();
  await button.click();
  const ticked = page.getByRole('checkbox', { name: /I solved it/ });
  if (solved) await expect(ticked).toBeChecked();
  else expect(await ticked.isChecked(), 'nothing judged this lab, so "I solved it" stays unticked').toBe(false);
  await page.getByRole('button', { name: 'Save and remove lab' }).click();
  await expect(page.getByRole('heading', { name: 'Lab finished' })).toBeVisible({ timeout: 180_000 });
  // A track run passes its own prefix, so both `before` and what is read here are only the names
  // that start it. Without a prefix the whole list is compared: `npm run test:real`'s behaviour.
  // The site may delete the project in the background, so it can outlive "Lab finished" a while.
  await expect
    .poll(() => (prefix === undefined ? names(page) : ownNames(page, prefix)), { timeout: 180_000 })
    .toEqual(before);
}

/** A check the catalog says fails at the start of the lab, to read out of the before check. */
export function startsBroken(checks: ChecksCatalog): string {
  const failing = checks.checks.find((each) => !each.passes_at_start);
  expect(failing, 'the catalog names a check that fails at the start').toBeTruthy();
  return failing!.title;
}
