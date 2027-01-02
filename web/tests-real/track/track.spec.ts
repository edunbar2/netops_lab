import { existsSync, mkdirSync, readdirSync, readFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { expect, test, type Page } from '@playwright/test';
import {
  checksOf,
  consoleMark,
  consoleTab,
  consoleText,
  finishLab,
  labCatalogOf,
  linuxGuests,
  openBuiltLab,
  ownNames,
  paste,
  pingsLeftRunning,
  screenIdle,
  selectConsole,
  sessionOf,
  shownTitle,
  startGuided,
  terminalDone,
  terminalPrompt,
  terminalText,
  walkSteps,
  watchConsoles,
  type SessionDevice,
  type SessionView,
  type StepSaw
} from '../helpers';
import {
  isAsavLab,
  labMode,
  labOutcome,
  NOT_RUN,
  otherAsavProjects,
  trackItems,
  type LabFiles,
  type LabMode,
  type LabOutcome,
  type TrackItem
} from '../track-plan.mjs';

/**
 * Issue #438, card 3: the track runner's browser spec.
 *
 * One test per item of the track, in the order a learner meets them, titled
 * `<number>: <kind> <id>` — so the runner's `--grep` picks exactly one, and the record it
 * writes is the one the runner reads. The test whose number is in NETOPS_TRACK_ITEM plays the
 * item and writes `<NETOPS_TRACK_DATA>/items/<number>.json`; the others skip themselves.
 *
 * Nothing here asks the site to be lenient: the learner's route is the only route. The item is
 * opened from its own link on the track page, its own page is played the way a person would, and
 * afterwards the track has to show it done and suggest the right item next. Only the "What you
 * should see" lines of a walkthrough are checked softly: when the console does not show one, the
 * item records a warning instead of failing, because the walkthrough's example line is a sample
 * of real output and a lab that is otherwise finished should not be thrown away for it.
 */

const CATALOG = join(import.meta.dirname, '..', '..', '..', 'catalogs');

const TRACK = (process.env.NETOPS_TRACK_TRACK ?? '').trim();
if (!TRACK) {
  throw new Error(
    'NETOPS_TRACK_TRACK is not set: name the track to play, with `npm run test:track -- <track>`.'
  );
}

type TrackFile = {
  name: string;
  modules: { title: string; goal?: string; items?: ({ lesson?: string; lab?: string })[] }[];
};

const trackFile = join(CATALOG, 'tracks', `${TRACK}.json`);
if (!existsSync(trackFile)) {
  throw new Error(`There is no track called ${TRACK}: the catalog has no ${trackFile}.`);
}
const track = JSON.parse(readFileSync(trackFile, 'utf8')) as TrackFile;

/** Which files a lab has: together they decide how its item is played (see labMode). */
function labFiles(id: string): LabFiles {
  const folder = join(CATALOG, 'labs', id);
  return {
    walkthrough: existsSync(join(folder, 'walkthrough.md')),
    checks: existsSync(join(folder, 'checks.json')),
    questions: existsSync(join(folder, 'questions.md'))
  };
}

type Planned = TrackItem & { mode: 'lesson' | LabMode; outcome: 'lesson' | LabOutcome };

const plan: Planned[] = trackItems(track).map((item) => {
  if (item.kind === 'lesson') return { ...item, mode: 'lesson', outcome: 'lesson' };
  const files = labFiles(item.id);
  const mode = labMode(files);
  // A walkthrough lab stays mode 'walkthrough'; what ends it is what follows its steps — its
  // checks.json, its questions.md, or a person looking at its screen (track-plan.labOutcome).
  return { ...item, mode, outcome: labOutcome(mode, files) };
});

// ---------------------------------------------------------------------------------------
// The ASAv rule: one ASAv lab at a time on the lab's GNS3 server

/** The catalog's device templates, which name what an ASAv template is called. */
const TEMPLATES = JSON.parse(readFileSync(join(CATALOG, 'device_templates.json'), 'utf8')) as Record<
  string,
  { name?: string }
>;

/** The topology a lab is built from, from the catalog. */
function topologyOf(id: string): unknown {
  const topology = labCatalogOf(id).topology;
  return JSON.parse(readFileSync(join(CATALOG, 'topologies', `${topology}.json`), 'utf8')) as unknown;
}

/** Whether a lab's devices include the ASAv firewall. */
function holdsAsav(id: string): boolean {
  return isAsavLab(topologyOf(id), TEMPLATES);
}

/** Every lab in the catalog whose topology holds an ASAv: those are the projects that hold it. */
const ASAV_LABS = readdirSync(join(CATALOG, 'labs')).filter((id) => {
  try {
    return holdsAsav(id);
  } catch {
    // A folder that is not a lab (or a lab the catalog cannot read) is not one of them.
    return false;
  }
});

const ASAV_POLL_MS = 20_000;
const ASAV_WAIT_MS = 15 * 60_000;

/** The ASAv lab projects open on the GNS3 server that are not this run's own. */
async function asavLabsOpen(server: string, ownPrefix: string): Promise<string[]> {
  const answer = await fetch(`${server}/v2/projects`, {
    headers: { Accept: 'application/json' },
    signal: AbortSignal.timeout(30_000)
  });
  if (!answer.ok) throw new Error(`the GNS3 server answered HTTP ${answer.status} for its project list`);
  const list = (await answer.json()) as { name?: string }[];
  const projects = (Array.isArray(list) ? list : []).map((each) => String(each?.name ?? ''));
  return otherAsavProjects(projects, ownPrefix, ASAV_LABS);
}

/**
 * Wait for the ASAv to be free: ask every 20 s, for 15 minutes at most. Returns the projects
 * still holding it, or [] when it is free.
 */
async function waitForAsav(server: string, ownPrefix: string): Promise<string[]> {
  const until = Date.now() + ASAV_WAIT_MS;
  for (;;) {
    const busy = await asavLabsOpen(server, ownPrefix);
    if (busy.length === 0) return [];
    if (Date.now() + ASAV_POLL_MS > until) return busy;
    await new Promise((done) => setTimeout(done, ASAV_POLL_MS));
  }
}

const ENV = (name: string) => (process.env[name] ?? '').trim();

/**
 * The start of every project name this run makes: `NetOpsLabs_<instance>_`, from the instance
 * the runner gave this spec. Only names that start it count as this run's labs, so another run's
 * or a person's project on the server meanwhile neither ends nor fails this item.
 */
function ownPrefix(): string {
  const instance = ENV('NETOPS_TRACK_INSTANCE');
  if (!instance) {
    throw new Error('NETOPS_TRACK_INSTANCE is not set: the track runner names the instance this run owns.');
  }
  return `NetOpsLabs_${instance}_`;
}

/** The item number this run plays (NETOPS_TRACK_ITEM); 0 or NaN when no item is named. */
const ITEM = Number(ENV('NETOPS_TRACK_ITEM'));

// ---------------------------------------------------------------------------------------
// Where the item's record, screenshot and transcript go
// ---------------------------------------------------------------------------------------

/** The folder the track runner gave this item. */
function dataDir(): string {
  const folder = ENV('NETOPS_TRACK_DATA');
  if (!folder) {
    throw new Error('NETOPS_TRACK_DATA is not set: the track runner names the folder for this item’s records.');
  }
  return folder;
}

/**
 * The server's address, in every form the runner hides, so it never reaches a record or a
 * transcript. Mirrors hideServer() in tests-real/run-track.mjs.
 */
function serverForms(): string[] {
  const forms: string[] = [];
  for (const value of [ENV('NETOPS_GNS3_SERVER'), ENV('NETOPS_TRACK_SITE')]) {
    if (!value) continue;
    forms.push(value, value.replace(/\/+$/, ''));
    try {
      const url = new URL(value);
      forms.push(url.host, `${url.protocol}//${url.host}`);
    } catch {
      // Not a URL: the text as given is all there is to hide.
    }
  }
  return forms.filter(Boolean).sort((a, b) => b.length - a.length);
}

/** Playwright's own expect messages carry colour escapes; a record a person reads should not. */
const ANSI = /\u001b\[[0-9;]*m/g;

function scrubbed(text: string): string {
  return serverForms().reduce((out, form) => out.split(form).join('<server>'), text.replace(ANSI, ''));
}

type ItemRecord = {
  number: number;
  kind: string;
  id: string;
  result: 'passed' | 'failed' | 'needs a look' | 'not run';
  seconds: number;
  warnings: string[];
  message: string;
  screenshot: string;
  transcript: string;
};

/** The record the runner reads: `items/<number>.json` in its data folder. */
function writeRecord(item: Planned, record: ItemRecord) {
  const folder = join(dataDir(), 'items');
  mkdirSync(folder, { recursive: true });
  writeFileSync(join(folder, `${item.number}.json`), `${JSON.stringify(record, null, 2)}\n`, 'utf8');
}

/** A picture of where the item stopped, so a person can see what happened. */
async function screenshot(page: Page, item: Planned): Promise<string> {
  const name = `${item.number}-${item.id}.png`;
  try {
    mkdirSync(join(dataDir(), 'screenshots'), { recursive: true });
    await page.screenshot({ path: join(dataDir(), 'screenshots', name) });
    return `screenshots/${name}`;
  } catch {
    return '';
  }
}

/**
 * Everything each device's console received, under a heading per device, written to
 * `<NETOPS_TRACK_DATA>/transcripts/<lab id>.txt`. Empty for a lesson, which has no console.
 */
function writeTranscript(page: Page, item: Planned, session: SessionView | undefined): string {
  if (!session) return '';
  const lines = [`Item ${item.number}: ${item.kind} ${item.id}`, `Track: ${TRACK}`, ''];
  for (const device of session.lab.diagram.devices) {
    const text = consoleText(page, device.name).trimEnd();
    lines.push(`--- ${device.name} ---`);
    lines.push(text || (device.console === 'vnc' ? '(a picture screen: nothing is sent as text)' : '(nothing received)'));
    lines.push('');
  }
  const relative = `transcripts/${item.id}.txt`;
  mkdirSync(join(dataDir(), 'transcripts'), { recursive: true });
  writeFileSync(join(dataDir(), relative), scrubbed(`${lines.join('\n')}\n`), 'utf8');
  return relative;
}

const elapsed = (started: number) => Math.round((Date.now() - started) / 100) / 10;

function reason(error: unknown): string {
  return error instanceof Error ? error.message : String(error);
}

// ---------------------------------------------------------------------------------------
// The track, from the site's own API and from the page
// ---------------------------------------------------------------------------------------

type PathItem = { kind: 'lesson' | 'lab'; id: string; title: string; minutes: number; done: boolean; guided?: boolean };
type Suggestion = PathItem & { module: string; reason: string };
type TrackView = {
  id: string;
  name: string;
  modules: { title: string; goal?: string; items: PathItem[] }[];
  next: Suggestion | null;
  skill_check: { question_count: number; minutes: number; taken: boolean } | null;
};

type Row = PathItem & { module: string };

async function trackView(page: Page): Promise<TrackView> {
  const answer = await page.request.get(`/api/tracks/${TRACK}`);
  expect(answer.ok(), `the site has the track ${TRACK}`).toBe(true);
  return (await answer.json()) as TrackView;
}

function allRows(view: TrackView): Row[] {
  return view.modules.flatMap((module) => module.items.map((item) => ({ ...item, module: module.title })));
}

/** The item's own row in the track, with the title the learner sees on it. */
async function itemRow(page: Page, item: TrackItem): Promise<Row> {
  const found = allRows(await trackView(page)).find((each) => each.kind === item.kind && each.id === item.id);
  expect(found, `the track ${TRACK} lists item ${item.number} as ${item.kind} ${item.id}`).toBeTruthy();
  return found!;
}

/** Open a module's list of items on the track page, the way a learner does. */
async function showModule(page: Page, title: string) {
  const module = page.locator('ol.plain-list > li').filter({ has: page.locator('h2 button', { hasText: title }) });
  await expect(module.first()).toBeVisible();
  const toggle = module.first().locator('h2 button');
  if ((await toggle.getAttribute('aria-expanded')) !== 'true') await toggle.click();
  await expect(toggle).toHaveAttribute('aria-expanded', 'true');
}

/** Open the item the way a learner does: from its own row on the track page. */
async function openItem(page: Page, row: Row) {
  await page.goto(`/tracks/${TRACK}`);
  await showModule(page, row.module);
  const link = page.locator(`a.item[href="/${row.kind}s/${row.id}"]`);
  await expect(link, `${row.kind} ${row.id} has its own row in ${row.module}`).toBeVisible();
  await expect(link).toContainText(row.title);
  await link.click();
  await expect(page).toHaveURL(new RegExp(`/${row.kind}s/${row.id}$`));
}

/** Whatever lab an earlier item, or an abandoned run, left open: put it away first. */
async function closeOpenLabs(page: Page, baseURL: string | undefined, warnings: string[]) {
  const answer = await page.request.get('/api/sessions');
  expect(answer.ok(), 'the site lists its sessions').toBe(true);
  const open = (await answer.json()) as { id: string }[];
  for (const session of open) {
    const discarded = await page.request.post(`/api/sessions/${session.id}/discard`, {
      headers: { origin: baseURL ?? '' }
    });
    expect(discarded.ok(), `discarding the session left open (${session.id})`).toBe(true);
  }
  if (open.length) {
    warnings.push(`${open.length} lab(s) were still open before this item started, so they were discarded`);
  }
}

// ---------------------------------------------------------------------------------------
// The two ways to play an item this card builds
// ---------------------------------------------------------------------------------------

type LessonView = {
  id: string;
  title: string;
  minutes: number;
  questions: { question: string; answers: string[]; right_answer: number; explanation: string }[];
  place?: { track: string; track_name: string; module: string; next: Suggestion | null };
};

/** A lesson: read it, answer its quick questions, and finish it so the track counts it done. */
async function playLesson(page: Page, row: Row, warnings: string[]) {
  await openItem(page, row);
  await expect(page.getByRole('heading', { name: row.title })).toBeVisible();

  // The right answers come from the site's own API at run time; nothing is copied into this spec.
  const answer = await page.request.get(`/api/lessons/${row.id}`);
  expect(answer.ok(), `the site has the lesson ${row.id}`).toBe(true);
  const lesson = (await answer.json()) as LessonView;
  expect(lesson.questions.length, `the lesson ${row.id} asks quick questions`).toBeGreaterThan(0);

  for (const [index, question] of lesson.questions.entries()) {
    await expect(page.getByText(`Check yourself, ${index + 1} of ${lesson.questions.length}`)).toBeVisible();
    await page.locator('aside .answers button').nth(question.right_answer).click();
    await expect(page.getByText('That’s right.')).toBeVisible();
    const last = index === lesson.questions.length - 1;
    await page.getByRole('button', { name: last ? 'Finish lesson' : 'Next question' }).click();
  }

  // The lesson's own page says it is done.
  await expect(page.getByRole('heading', { name: 'You’ve got it' })).toBeVisible();
}

/**
 * A lab that has a walkthrough: Guided steps from the walkthrough, each step's commands sent to
 * its device (its console, or the ASAv's screen), and then whatever ends it (track-plan
 * .walkthroughOutcome, read here from item.outcome): its checks.json judges the work and it
 * passes, or its questions.md is answered and it passes, or — with neither — its screen is
 * saved and the item is recorded `needs a look` instead of passed.
 */
async function playWalkthroughLab(
  page: Page,
  row: Row,
  item: Planned,
  warnings: string[],
  keep: (session: SessionView) => void,
  record: ItemRecord
): Promise<SessionView> {
  const before = await ownNames(page, ownPrefix());

  await openItem(page, row);
  await expect(page.getByRole('heading', { name: shownTitle(row.id) })).toBeVisible();
  const started = await startGuided(page);
  keep(started);

  // Every step's commands go to the device they belong to. What the walkthrough says the learner
  // should see is checked against what the console received; a line the console never showed is
  // a warning on the item, not a failure.
  await walkSteps(page, started, row.id, {
    see: 'record',
    seeTimeout: 15_000,
    onStep: (saw: StepSaw) => {
      // Only a line that was actually looked for on a text console can be reported missing: a
      // step the firewall's picture screen played was never read as text.
      if (saw.checked && !saw.seen) warnings.push(missedSight(saw));
    }
  });

  // What follows the steps is decided in one place for both this lab and the switch below
  // (track-plan.labOutcome): the lab's checks.json, its questions.md, or a person's eyes.
  switch (item.outcome) {
    case 'checks': {
      // The site's own checks judge the work, and it passes.
      await checkUntilSolved(page, patience(checksOf(row.id).settle_seconds));
      // Finish: the notes are saved and the lab comes off the server.
      await finishLab(page, before, { prefix: ownPrefix() });
      break;
    }
    case 'questions': {
      // The lab has questions instead of checks: answer them in the site's own QuestionsPanel,
      // and every answer right counts as solving it.
      await answerQuestions(page, started, row.id);
      await finishLab(page, before, { where: 'header', prefix: ownPrefix() });
      break;
    }
    case 'needs-a-look': {
      // Nothing in the catalog judges this lab: save the screen for a person to look at, and
      // leave the lab finished and removed but not marked solved.
      await recordNeedsALook(page, item, record, before);
      break;
    }
    default:
      throw new Error(`${String(item.outcome)} is not something a walkthrough lab can end with`);
  }
  return started;
}

/** A step whose "What you should see" line the console did not show. */
function missedSight(saw: StepSaw): string {
  return `step ${saw.step} “${saw.title}”: the console did not show the line the walkthrough says to look for (${String(saw.sample)})`;
}

// ---------------------------------------------------------------------------------------
// The other three lab modes: checks, questions and needs-a-look
// ---------------------------------------------------------------------------------------

type LabQuestions = {
  title: string;
  introduction?: string;
  questions: { question: string; answers: string[] }[];
};

/** Start the item's lab through the site, in the mode the site offers: Guided when it has steps. */
async function startLab(page: Page, row: Row): Promise<SessionView> {
  await openItem(page, row);
  await expect(page.getByRole('heading', { name: shownTitle(row.id) })).toBeVisible();
  const guided = page.getByRole('radio', { name: 'Guided' });
  if (await guided.isEnabled()) return startGuided(page);
  // With no walkthrough to guide it, the site starts the lab as a Challenge: the ticket and hints.
  await page.getByRole('button', { name: 'Start lab' }).click();
  await openBuiltLab(page);
  await expect(page).toHaveURL(/\/sessions\//);
  const started = await sessionOf(page);
  expect(started.mode, `the lab ${row.id} has no walkthrough, so the site starts it as a Challenge`).toBe('challenge');
  return started;
}

/**
 * Type commands into a device's console the way a learner does: into its text console, or by one
 * paste into the firewall's picture screen, which the site types key by key.
 */
async function typeCommands(page: Page, device: SessionDevice, commands: string[], guests: Set<string>) {
  await selectConsole(consoleTab(page, device.name));
  if (device.console === 'vnc') {
    await screenIdle(page);
    await paste(page, `${commands.join('\n')}\n`);
    // `configure terminal` asks whether to turn on anonymous error reporting; N answers it.
    if (commands.includes('configure terminal')) {
      await paste(page, 'N\n');
      await screenIdle(page);
    }
    await screenIdle(page);
    return;
  }
  const mark = consoleMark(page);
  await page.locator('.xterm-helper-textarea:visible').focus();
  for (const command of commands) await page.keyboard.type(`${command}\r`, { delay: 20 });
  const last = commands.at(-1)!;
  const running = await terminalDone(page, device.name, mark, commands, false, pingsLeftRunning(last, device, guests));
  if (running) {
    // A Linux ping with no count runs on: stop it so the device's prompt comes back.
    await page.locator('.xterm-helper-textarea:visible').press('Control+c');
    await expect.poll(async () => (await terminalText(page)).split('\n').at(-1) ?? '', { timeout: 120_000 })
      .toMatch(terminalPrompt);
  }
}

/** How long to wait for a solved check: ten minutes, or longer for a lab that says it settles slowly. */
const patience = (settleSeconds = 0) => Math.max(600_000, (settleSeconds * 3 + 120) * 1000);

/**
 * Check my work until the site says it all works. One press is one check: a lab that is still
 * settling answers "check again later", so press again, as a learner would.
 */
async function checkUntilSolved(page: Page, timeout: number) {
  const panel = page.getByRole('region', { name: 'Your work' });
  const again = page.getByRole('button', { name: 'Check my work' });
  await again.click();
  await expect(async () => {
    const later = await panel.getByText('check again later').isVisible();
    if (later && (await again.isVisible()) && (await again.isEnabled())) await again.click();
    await expect(panel).toContainText('It all works. You solved it!', { timeout: 30_000 });
  }).toPass({ timeout, intervals: [30_000] });
}

/**
 * A lab judged by its checks.json: start it, type the catalog's solution commands into each
 * device's console, Check my work until the site says it all works, then Finish.
 */
async function playChecksLab(
  page: Page,
  row: Row,
  keep: (session: SessionView) => void
): Promise<SessionView> {
  const checks = checksOf(row.id);
  const groups = checks.solution ?? [];
  expect(groups.length, `the checks.json of ${row.id} lists the commands that solve it`).toBeGreaterThan(0);
  const before = await ownNames(page, ownPrefix());

  const started = await startLab(page, row);
  keep(started);

  const guests = linuxGuests(row.id);
  for (const group of groups) {
    const device = started.lab.diagram.devices.find((each) => each.name === group.device);
    expect(device, `${row.id} has the device ${group.device} that its solution is for`).toBeTruthy();
    await typeCommands(page, device!, group.commands, guests);
  }

  // The site's own checks judge the work, and it passes.
  await checkUntilSolved(page, patience(checks.settle_seconds));
  await finishLab(page, before, { prefix: ownPrefix() });
  return started;
}

/**
 * Answer every question of the lab's questions.md in the site's own QuestionsPanel until every
 * answer is right. A wrong answer is told so and not told the right one, so the next option is
 * tried, and no question is offered the same option twice. Shared by the two modes that ask
 * questions: a lab judged by its questions, and a walkthrough lab that has questions.md and no
 * checks.json.
 */
async function answerQuestions(page: Page, session: SessionView, id: string) {
  const answer = await page.request.get(`/api/sessions/${session.id}/questions`);
  expect(answer.ok(), `the site has the questions of ${id}`).toBe(true);
  const questions = (await answer.json()) as LabQuestions;

  const panel = page.getByRole('region', { name: questions.title });
  await page.getByRole('button', { name: 'Check my work' }).click();
  await expect(panel).toBeVisible({ timeout: 120_000 });

  const options = questions.questions.map((each) => each.answers.length);
  const chosen = questions.questions.map(() => 0);
  const fieldsets = panel.locator('fieldset');
  const status = panel.getByRole('status');
  let solved = false;
  for (let round = 1; round <= 1 + Math.max(...options) && !solved; round += 1) {
    for (let index = 0; index < questions.questions.length; index += 1) {
      await fieldsets.nth(index).locator(`input[name="answer-${index}"][value="${chosen[index]}"]`).check();
    }
    await panel.getByRole('button', { name: 'Submit answers' }).click();
    // The status still holds the last round's words until this round's answer is back.
    await expect(panel.getByRole('button', { name: 'Checking…' })).toBeHidden({ timeout: 120_000 });
    await expect(status).toContainText(/Every answer is right|Change your answers and submit again/, {
      timeout: 120_000
    });
    if ((await status.innerText()).includes('Every answer is right')) {
      solved = true;
      break;
    }
    for (let index = 0; index < questions.questions.length; index += 1) {
      if ((await fieldsets.nth(index).locator('p.right').count()) > 0) continue;
      if (chosen[index] + 1 >= options[index]) {
        throw new Error(
          `the site says question ${index + 1} of ${id} is not right with any of its ${options[index]} answers`
        );
      }
      chosen[index] += 1;
    }
  }
  expect(solved, `the site says every answer of ${id} is right`).toBe(true);
}

/**
 * A lab nothing judges: save a picture of the screen for a person to look at, say so on the
 * record, and leave the lab finished and removed but not marked solved. Shared by a needs-a-look
 * lab and a walkthrough lab that has neither checks.json nor questions.md.
 */
async function recordNeedsALook(page: Page, item: Planned, record: ItemRecord, before: string[]) {
  record.screenshot = await screenshot(page, item);
  record.message =
    `nothing in the catalog judges ${item.id}: a person has to look at the screenshot and say ` +
    `whether the lab worked. The lab was finished and removed from the server, and the site does ` +
    `not count it solved`;
  await finishLab(page, before, { where: 'header', solved: false, prefix: ownPrefix() });
}

/**
 * A lab judged by its questions: start it, answer every question in the site's own QuestionsPanel
 * until every answer is right, then Finish.
 */
async function playQuestionsLab(
  page: Page,
  row: Row,
  keep: (session: SessionView) => void
): Promise<SessionView> {
  const before = await ownNames(page, ownPrefix());
  const started = await startLab(page, row);
  keep(started);

  await answerQuestions(page, started, row.id);

  await finishLab(page, before, { where: 'header', prefix: ownPrefix() });
  return started;
}

/**
 * A lab nothing judges: start it, follow its steps if it has any, take a picture of the screen for
 * a person to look at, and leave the lab finished and removed but not marked solved.
 */
async function playNeedsALookLab(
  page: Page,
  row: Row,
  item: Planned,
  keep: (session: SessionView) => void,
  record: ItemRecord
): Promise<SessionView> {
  const before = await ownNames(page, ownPrefix());
  const started = await startLab(page, row);
  keep(started);

  if (started.steps.length > 0) {
    await walkSteps(page, started, row.id, { see: 'record', seeTimeout: 15_000 });
  }
  await recordNeedsALook(page, item, record, before);
  return started;
}

// ---------------------------------------------------------------------------------------
// After the item: the track shows it done and suggests the right item next
// ---------------------------------------------------------------------------------------

async function checkDone(page: Page, row: Row, warnings: string[]) {
  const view = await trackView(page);
  const rows = allRows(view);
  const at = rows.findIndex((each) => each.kind === row.kind && each.id === row.id);
  expect(at, `the track lists ${row.kind} ${row.id}`).toBeGreaterThanOrEqual(0);
  expect(rows[at].done, `the site's API says ${row.kind} ${row.id} is done`).toBe(true);

  const next = view.next;
  // What the suggestion should be: the first item still not done, going on down the path from
  // this one and then round again (student_view.py's _suggest, with no skill check in the way).
  const following = rows.slice(at + 1).find((each) => !each.done) ?? rows.slice(0, at).find((each) => !each.done) ?? null;
  if (view.skill_check?.taken) {
    warnings.push('a skill check has been taken on this track, so what is suggested next follows that result too');
    expect(next?.id ?? '', `the track suggests the item just done, ${row.id}`).not.toBe(row.id);
  } else if (following) {
    expect(next?.id, `the track suggests ${following.id} next after ${row.id}`).toBe(following.id);
    expect(next?.kind, `the suggestion after ${row.id} is a ${following.kind}`).toBe(following.kind);
  } else {
    expect(next?.id ?? '', `the track suggests ${row.id} again, though nothing is left on the path`).not.toBe(row.id);
  }

  // The track page says the same: the item's own row is marked done, and the aside names what is next.
  await page.goto(`/tracks/${TRACK}`);
  await expect(page.getByRole('heading', { name: view.name })).toBeVisible();
  await showModule(page, row.module);
  await expect(
    page.locator(`a.item.done[href="/${row.kind}s/${row.id}"]`),
    `the track page marks ${row.kind} ${row.id} done`
  ).toBeVisible();
  if (next) {
    await expect(page.getByRole('heading', { name: 'Suggested next' })).toBeVisible();
    await expect(page.locator('aside .up-next')).toContainText(next.title);
    if (next.module) {
      await showModule(page, next.module);
      await expect(page.locator('a.item.next')).toContainText(next.title);
    }
  } else {
    await expect(page.getByRole('heading', { name: 'Suggested next' })).toHaveCount(0);
  }
}

// ---------------------------------------------------------------------------------------
// One test per item of the track
// ---------------------------------------------------------------------------------------

for (const item of plan) {
  test(`${item.number}: ${item.kind} ${item.id}`, async ({ page, baseURL }) => {
    if (ITEM !== item.number) {
      test.skip(true, ITEM > 0
        ? `this run plays item ${ITEM} only`
        : 'NETOPS_TRACK_ITEM is not set: the track runner names the item to play');
    }

    const started = Date.now();
    const warnings: string[] = [];
    const record: ItemRecord = {
      number: item.number,
      kind: item.kind,
      id: item.id,
      result: 'passed',
      seconds: 0,
      warnings,
      message: '',
      screenshot: '',
      transcript: ''
    };
    let session: SessionView | undefined;

    try {
      watchConsoles(page);
      await closeOpenLabs(page, baseURL, warnings);
      const row = await itemRow(page, item);
      const keep = (opened: SessionView) => {
        session = opened;
      };

      // The ASAv rule: one ASAv lab at a time on the lab's GNS3 server. Another run's ASAv lab
      // open means waiting, 20 s at a time for 15 minutes at most; then this one is not started.
      if (item.kind === 'lab' && holdsAsav(item.id)) {
        test.setTimeout(90 * 60_000);
        const busy = await waitForAsav(ENV('NETOPS_GNS3_SERVER'), ownPrefix());
        if (busy.length > 0) {
          record.result = NOT_RUN;
          record.message = scrubbed(
            `an ASAv lab was already running on the server (${busy.join(', ')}), and still was after ` +
              `15 minutes, so ${item.id} was not started`
          );
          record.seconds = elapsed(started);
          writeRecord(item, record);
          return;
        }
      }

      // The way the lab is played comes from the files it has (track-plan.labMode): a lesson is
      // read; a lab by its walkthrough, its checks, its questions, or by a person looking at it.
      // A walkthrough lab is played from its steps, and what ends it after them is its outcome
      // (track-plan.labOutcome): its checks.json, its questions.md, or needs a look.
      switch (item.mode) {
        case 'lesson':
          await playLesson(page, row, warnings);
          break;
        case 'walkthrough':
          session = await playWalkthroughLab(page, row, item, warnings, keep, record);
          break;
        case 'checks':
          session = await playChecksLab(page, row, keep);
          break;
        case 'questions':
          session = await playQuestionsLab(page, row, keep);
          break;
        case 'needs-a-look':
          session = await playNeedsALookLab(page, row, item, keep, record);
          break;
        default:
          throw new Error(`${String(item.mode)} mode is not built yet`);
      }

      // A lab nothing judged is not passed: a needs-a-look lab, and equally a walkthrough lab
      // with neither checks.json nor questions.md (track-plan.labOutcome). A person reads the
      // record and looks at the screenshot; the track does not count it done.
      if (item.outcome === 'needs-a-look') {
        record.result = 'needs a look';
        record.seconds = elapsed(started);
        record.transcript = writeTranscript(page, item, session);
        writeRecord(item, record);
        return;
      }

      await checkDone(page, row, warnings);
      record.seconds = elapsed(started);
      record.transcript = writeTranscript(page, item, session);
      writeRecord(item, record);
    } catch (error) {
      record.result = 'failed';
      record.message = scrubbed(reason(error));
      record.screenshot = await screenshot(page, item);
      record.seconds = elapsed(started);
      record.transcript = writeTranscript(page, item, session);
      writeRecord(item, record);
      throw error;
    }
  });
}
