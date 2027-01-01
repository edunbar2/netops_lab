import { existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { expect, test, type Page } from '@playwright/test';
import {
  checkWork,
  consoleText,
  finishLab,
  names,
  shownTitle,
  startGuided,
  walkSteps,
  watchConsoles,
  type SessionView,
  type StepSaw
} from '../helpers';
import { labMode, trackItems, type LabFiles, type LabMode, type TrackItem } from '../track-plan.mjs';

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

type Planned = TrackItem & { mode: 'lesson' | LabMode; checks: boolean };

const plan: Planned[] = trackItems(track).map((item) => ({
  ...item,
  mode: item.kind === 'lesson' ? 'lesson' : labMode(labFiles(item.id)),
  checks: item.kind === 'lab' && labFiles(item.id).checks === true
}));

const ENV = (name: string) => (process.env[name] ?? '').trim();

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
  result: 'passed' | 'failed';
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
 * its device (its console, or the ASAv's screen), Check my work, then Finish.
 */
async function playWalkthroughLab(
  page: Page,
  row: Row,
  item: Planned,
  warnings: string[],
  keep: (session: SessionView) => void
): Promise<SessionView> {
  expect(
    item.checks,
    `the walkthrough lab ${row.id} has checks to judge the work; a walkthrough lab without them is a later card’s job`
  ).toBe(true);
  const before = await names(page);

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

  // The site's own checks judge the work, and it passes.
  await checkWork(page, 'It all works. You solved it!', 600_000);

  // Finish: the notes are saved and the lab comes off the server.
  await finishLab(page, before);
  return started;
}

/** A step whose "What you should see" line the console did not show. */
function missedSight(saw: StepSaw): string {
  return `step ${saw.step} “${saw.title}”: the console did not show the line the walkthrough says to look for (${String(saw.sample)})`;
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

      // Which ways to play an item exist so far. A lesson has its own way; a lab is played from
      // its walkthrough. The other lab modes are a later card, and say so.
      switch (item.mode) {
        case 'lesson':
          await playLesson(page, row, warnings);
          break;
        case 'walkthrough':
          session = await playWalkthroughLab(page, row, item, warnings, (opened) => {
            session = opened;
          });
          break;
        default:
          throw new Error(`${item.mode} mode is not built yet`);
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
