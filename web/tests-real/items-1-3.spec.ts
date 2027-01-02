import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { expect, test, type Page } from '@playwright/test';
import { consoleMark, consoleText, lab, names, watchConsoles, madeLabs } from './helpers';

/**
 * Issue #259, items 1-3, against the real GNS3 server. Each test starts its own lab and
 * removes it again, so it also passes on its own against a fresh data folder.
 *
 * Solution commands, quiz answers and lab metadata all come from the catalog at run time
 * (the site's API, or the catalog files this repo ships) instead of copies in this spec.
 */

const CATALOG = join(import.meta.dirname, '..', '..', 'catalogs');
const TRACK = 'ccna-foundations';

/** A lab title made safe to use inside a regular expression. */
function plain(text: string): string {
  return text.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
}

/** Finish (remove) every session the site still has, so each test starts with no lab open. */
test.beforeEach(async ({ request, baseURL, page }) => {
  watchConsoles(page);
  for (const { id } of await (await request.get('/api/sessions')).json()) {
    const answer = await request.post(`/api/sessions/${id}/discard`, {
      headers: { origin: baseURL ?? '' }
    });
    expect(answer.ok()).toBe(true);
  }
  await expect.poll(() => madeLabs(page), { timeout: 180_000 }).toEqual([]);
});

type TrackItem = { kind: string; id: string; title: string; done: boolean; guided: boolean };
type TrackView = {
  id: string;
  name: string;
  modules: { title: string; items: TrackItem[] }[];
  next: (TrackItem & { reason: string; module: string }) | null;
};
type LessonQuestion = { question: string; answers: string[]; right_answer: number; explanation: string };
type LessonView = { id: string; title: string; minutes: number; text: string; questions: LessonQuestion[] };
type SessionView = {
  id: string;
  status: string;
  mode: 'guided' | 'challenge';
  step: number;
  step_count: number;
  hints: string[];
  hint_count: number;
  checkpoints: { id: string; device: string; name: string }[];
  steps: {
    title: string;
    instructions: string;
    command_groups: { devices: string[]; commands: string[] }[];
    solution?: { why: string; command_groups: { devices: string[]; commands: string[] }[] };
    see: string;
  }[];
};
type LabCatalog = {
  faults?: { device: string; fault: string; fix: string }[];
  answer_key?: { fix_summary?: string; verification?: string[] };
};
type ChecksCatalog = {
  fault?: { device: string; command: string; shows: string }[];
  solution?: { device: string; commands: string[] }[];
};
type SkillCheckQuestion = { module: string; right: number; answers: number };

/**
 * Read the skill check out of the shipped catalog file: one entry per question with the index
 * of the right answer and how many answers it has. The site's own API never sends the right
 * answer before the check is taken, and a spec must not carry its own copy of them.
 */
function skillCheckOf(track: string): { firstModule: string; questions: SkillCheckQuestion[] } {
  const text = readFileSync(join(CATALOG, 'skill_checks', `${track}.md`), 'utf8');
  const blocks = text.split(/\n## /).slice(1);
  const questions: SkillCheckQuestion[] = [];
  for (const block of blocks) {
    const module = block.split('\n')[0].trim();
    for (const part of block.split('\n### ').slice(1)) {
      let answers = 0;
      let right = -1;
      for (const line of part.split('\n')) {
        const mark = /^- \[( |x)\]/.exec(line);
        if (!mark) continue;
        if (mark[1] === 'x') right = answers;
        answers += 1;
      }
      expect(right, `the question in ${module} needs one right answer`).toBeGreaterThanOrEqual(0);
      questions.push({ module, right, answers });
    }
  }
  expect(questions.length, `${track} has skill check questions`).toBeGreaterThan(0);
  return { firstModule: blocks[0].split('\n')[0].trim(), questions };
}

/** The track as the site's API gives it. */
async function trackOf(page: Page, id: string): Promise<TrackView> {
  const answer = await page.request.get(`/api/tracks/${id}`);
  expect(answer.ok()).toBe(true);
  return (await answer.json()) as TrackView;
}

/** The session the open lab page shows. */
async function sessionOf(page: Page): Promise<SessionView> {
  const id = new URL(page.url()).pathname.split('/').pop() ?? '';
  const answer = await page.request.get(`/api/sessions/${id}`);
  expect(answer.ok()).toBe(true);
  return (await answer.json()) as SessionView;
}

/** The console's text, as the learner sees it. */
const screenOf = (page: Page) => page.locator('.xterm-rows:visible');

/** Type into the open console, letting the device echo each key. */
async function type(page: Page, text: string) {
  await page.locator('.xterm-helper-textarea:visible').focus();
  await page.keyboard.type(text, { delay: 20 });
}

/**
 * A line from a step's "What you should see" block, to wait on after its commands run.
 * The first non-empty line of its first code block is what the walkthrough promises.
 */
function seeLine(step: SessionView['steps'][number]): RegExp | string {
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
      return new RegExp(plain(line).replace(/\s+/g, '\\s+').replace(/\d+\\\.\d+/g, '\\d+(?:\\.\\d+)?'));
    }
  }
  const command = step.command_groups.flatMap((group) => group.commands).pop();
  expect(command, `step "${step.title}" shows something to wait for`).toBeTruthy();
  return command as string;
}

/** The catalog's checks for a lab, read at run time. */
function checksOf(id: string): ChecksCatalog {
  return JSON.parse(readFileSync(join(CATALOG, 'labs', id, 'checks.json'), 'utf8')) as ChecksCatalog;
}

/** The catalog's own description of a lab (its fault, fix and verification). */
function labCatalogOf(id: string): LabCatalog {
  return JSON.parse(readFileSync(join(CATALOG, 'labs', id, 'lab.json'), 'utf8')) as LabCatalog;
}

test('1: first visit — home to CCNA Foundations, skill check with wrong answers, first lesson', async ({
  page
}) => {
  const errors: string[] = [];
  page.on('pageerror', (error) => errors.push(error.message));

  // The home page's button leads to the track.
  await page.goto('/');
  await page.getByRole('link', { name: /^(Start with|Continue) CCNA Foundations$/ }).click();
  await expect(page.getByRole('heading', { name: 'CCNA Foundations' })).toBeVisible();
  await page.getByRole('link', { name: /^(Take the skill check|Take it again)$/ }).click();

  // Answer every question wrongly, from the catalog's own marks.
  const check = skillCheckOf(TRACK);
  await page.getByRole('button', { name: 'Start the skill check' }).click();
  for (const [index, question] of check.questions.entries()) {
    await expect(page.getByText(/question \d+ of \d+/)).toContainText(question.module);
    const wrong = (question.right + 1) % question.answers;
    const answers = page.locator('main .answers button');
    await expect(answers).toHaveCount(question.answers + 1); // the last one is "I’m not sure"
    await answers.nth(wrong).click();
    await expect(answers.nth(wrong)).toHaveAttribute('aria-pressed', 'true');
    const last = index === check.questions.length - 1;
    await page.getByRole('button', { name: last ? 'See where to start' : 'Next question' }).click();
  }

  // With every module missed, it suggests the first one to start with.
  await expect(page.getByRole('heading', { name: `Start with ${check.firstModule}` })).toBeVisible();
  const firstModuleQuestions = check.questions.filter((each) => each.module === check.firstModule).length;
  const moduleRow = page.getByRole('listitem').filter({ hasText: check.firstModule });
  await expect(moduleRow).toContainText('Start here');
  await expect(moduleRow).toContainText(`0 of ${firstModuleQuestions} right`);
  await page.getByRole('link', { name: 'See the track' }).click();
  await expect(page.getByText(`Your skill check suggests starting with ${check.firstModule}.`)).toBeVisible();

  // Read the track's first lesson and answer its questions from GET /api/lessons/{id}.
  const track = await trackOf(page, TRACK);
  const firstLesson = track.modules
    .flatMap((module) => module.items)
    .find((item) => item.kind === 'lesson');
  expect(firstLesson, `${TRACK} has a first lesson`).toBeTruthy();
  const lessonAnswer = await page.request.get(`/api/lessons/${firstLesson!.id}`);
  expect(lessonAnswer.ok()).toBe(true);
  const lesson = (await lessonAnswer.json()) as LessonView;

  await page.goto(`/lessons/${lesson.id}`);
  await expect(page.getByRole('heading', { name: lesson.title })).toBeVisible();
  for (const [index, question] of lesson.questions.entries()) {
    await page.locator('aside .answers button').nth(question.right_answer).click();
    await expect(page.getByText('That’s right.')).toBeVisible();
    const last = index === lesson.questions.length - 1;
    await page.getByRole('button', { name: last ? 'Finish lesson' : 'Next question' }).click();
  }
  await expect(page.getByRole('heading', { name: 'You’ve got it' })).toBeVisible();
  await expect(page.getByRole('link', { name: 'Continue' })).toBeVisible();

  // The track shows the lesson done.
  const after = await trackOf(page, TRACK);
  const done = after.modules.flatMap((module) => module.items).find((item) => item.id === lesson.id);
  expect(done?.done).toBe(true);
  await page.goto(`/tracks/${TRACK}`);
  await expect(page.locator('a.item.done').filter({ hasText: lesson.title })).toBeVisible();
  expect(errors).toEqual([]);
});

test('2: ccna_na_access_vlan_wrong Guided — check, hints, checkpoint, steps, finish', async ({ page }) => {
  const errors: string[] = [];
  page.on('pageerror', (error) => errors.push(error.message));
  const id = 'ccna_na_access_vlan_wrong';
  const before = await names(page);
  const catalog = labCatalogOf(id);
  const checks = checksOf(id);
  const panel = page.getByRole('region', { name: 'Your work' });

  // Guided mode leads the learner through every step, and the lab starts broken.
  await page.goto(`/labs/${id}`);
  await expect(page.getByRole('radio', { name: 'Guided' })).toBeEnabled();
  await page.getByRole('radio', { name: 'Guided' }).check();
  await page.getByRole('button', { name: 'Start lab' }).click();
  await page.getByRole('button', { name: 'Open the lab' }).click({ timeout: 600_000 });
  await expect(page).toHaveURL(/\/sessions\//);

  const started = await sessionOf(page);
  expect(started.mode).toBe('guided');
  expect(started.step_count).toBeGreaterThan(0);
  const stepCount = started.step_count;

  // Check my work at the start: something doesn't work, and no fix is shown.
  await page.getByRole('button', { name: 'Check my work' }).click();
  await expect(panel).toContainText('Not solved yet', { timeout: 120_000 });
  await expect(panel).not.toContainText('switchport access vlan');

  // Open the hint: the check says where to look, and still not what to type.
  await expect(panel.getByRole('heading', { name: 'Where to look' })).toBeVisible();
  const hint = panel.locator('.hint');
  await expect(hint).not.toContainText('switchport access vlan');
  await expect(hint).toContainText(/./); // some words of advice, from the check itself

  // Save a checkpoint of SW1, break the port, then put SW1 back from the checkpoint.
  const fault = checks.fault?.[0];
  expect(fault, 'the catalog names SW1 as the faulty device').toBeTruthy();
  const device = fault!.device;
  const portMatch = /interface\s+(\S+)/.exec(fault!.command);
  const port = portMatch?.[1] ?? 'Ethernet0/1';
  const currentVlan = Number(/switchport access vlan (\d+)/.exec(fault!.shows)?.[1] ?? '0');
  const targetVlan =
    Number(
      checks
        .solution?.flatMap((each) => each.commands)
        .map((command) => /^switchport access vlan (\d+)$/.exec(command)?.[1])
        .find(Boolean) ?? 0
    ) || (currentVlan === 10 ? 20 : 10);
  const breakVlan = [20, 30, 40, 50].find((vlan) => vlan !== currentVlan && vlan !== targetVlan) ?? 99;

  await page.getByRole('button', { name: 'Checkpoints' }).click();
  const dialog = page.getByRole('dialog', { name: 'Checkpoints' });
  // The dialog opens on whichever device the page has in hand, so pick the faulty one.
  await dialog.getByRole('combobox').selectOption(device);
  await expect(dialog.getByRole('combobox')).toHaveValue(device);
  await dialog.getByRole('textbox').fill('Broken as it started');
  await dialog.getByRole('button', { name: `Save ${device}` }).click();
  await expect(dialog.getByRole('status')).toHaveText(`Saved ${device}.`, { timeout: 60_000 });
  await dialog.getByRole('button', { name: 'Close' }).click();

  await page.getByRole('button', { name: `Open the ${device} console` }).click();
  await expect(screenOf(page)).toContainText(`${device}#`, { timeout: 60_000 });
  await type(
    page,
    `configure terminal\rinterface ${port}\rswitchport access vlan ${breakVlan}\rend\r`
  );
  await expect(screenOf(page)).toContainText('(config-if)#end');

  await page.reload();
  await page.getByRole('button', { name: `Open the ${device} console` }).click();
  await page.getByRole('button', { name: 'Checkpoints' }).click();
  await dialog.getByRole('combobox').selectOption(device);
  await dialog.getByRole('button', { name: 'Put back' }).click();
  await expect(dialog).toBeHidden();
  await expect(page.getByRole('status').filter({ hasText: `Setting up ${device} again` })).toBeVisible();
  await expect(page.getByRole('button', { name: 'Checkpoints' })).toBeDisabled();
  await expect(page.getByRole('button', { name: 'Checkpoints' })).toBeEnabled({ timeout: 180_000 });

  // Put back worked: SW1's console opens again once it is ready, and the port is back in the
  // VLAN it had before the break. The walkthrough proves it with `show interfaces ... switchport`.
  await expect(screenOf(page)).toBeVisible();
  await expect(screenOf(page)).toContainText(`${device}#`, { timeout: 120_000 });
  const verifyCommand =
    catalog.answer_key?.verification?.find((each) => each.includes(` ${port} `)) ??
    `show interfaces ${port} switchport`;
  const mark = consoleMark(page);
  await type(page, `${verifyCommand}\r`);
  await expect
    .poll(async () => consoleText(page, device, mark), { timeout: 60_000, message: `${device} console after ${verifyCommand}` })
    .toContain(`Access Mode VLAN: ${currentVlan}`);
  expect(consoleText(page, device, mark)).not.toContain(`Access Mode VLAN: ${breakVlan}`);

  // Do the steps, sending each step's own commands and waiting for what it promises.
  for (const [index, step] of started.steps.entries()) {
    await expect(page.getByText(`Step ${index + 1} of ${stepCount}`)).toBeVisible();
    const promise = seeLine(step);
    if (step.command_groups.length) {
      await page.getByRole('button', { name: /^Send to/ }).first().click();
      await expect(screenOf(page)).toContainText(promise, { timeout: 120_000 });
    }
    if (index < stepCount - 1) {
      await page.getByRole('button', { name: 'I see it, next step' }).click();
    }
  }

  // Check my work again: everything works now, so the lab can be finished.
  await page.getByRole('button', { name: 'Check my work' }).click();
  await expect(panel).toContainText('It all works. You solved it!', { timeout: 120_000 });
  await panel.getByRole('button', { name: 'Finish lab' }).click();
  await expect(page.getByRole('checkbox', { name: /I solved it/ })).toBeChecked();
  await page.getByRole('button', { name: 'Save and remove lab' }).click();
  await expect(page.getByRole('heading', { name: 'Lab finished' })).toBeVisible({ timeout: 120_000 });
  await expect.poll(() => names(page), { timeout: 180_000 }).toEqual(before);

  // The finish dialog says what this lab was about, and what is suggested next.
  const teaches = (await lab(page, id)).teaches;
  await expect(page.getByText('This lab was about')).toContainText(teaches);
  await expect(page.getByText('Suggested next in CCNA Foundations')).toBeVisible();
  await page.getByRole('link', { name: 'Back to my track' }).click();

  // The track shows the lab done, and suggests what is next.
  const track = await trackOf(page, TRACK);
  const item = track.modules.flatMap((module) => module.items).find((each) => each.id === id);
  expect(item?.done).toBe(true);
  await expect(page.getByRole('heading', { name: 'Suggested next' })).toBeVisible();
  expect(track.next?.title).toBeTruthy();
  expect(track.next?.id).not.toBe(id);
  expect(errors).toEqual([]);
});

test('3: l2_access_vlan_wrong Challenge — nothing gives the answer away before you open it', async ({
  page
}) => {
  const errors: string[] = [];
  page.on('pageerror', (error) => errors.push(error.message));
  const id = 'l2_access_vlan_wrong';
  const before = await names(page);
  const catalog = labCatalogOf(id);
  const fault = catalog.faults?.[0];
  expect(fault, 'the catalog names the fault').toBeTruthy();
  const device = fault!.device;
  const port = /port (Gi\S+) /.exec(fault!.fault)?.[1] ?? /(Gi\S+)/.exec(fault!.fault)?.[1];
  const rightVlan = /instead of (\d+)/.exec(fault!.fault)?.[1] ?? /vlan (\d+)/i.exec(fault!.fix)?.[1];
  expect(port, 'the catalog names the port').toBeTruthy();
  expect(rightVlan, 'the catalog names the right VLAN').toBeTruthy();
  const answer = new RegExp(`switchport|\\b${port}\\b|\\b${device}\\b|vlan\\s+\\d+\\s+instead`, 'i');

  // Before the lab is opened, the page does not name the device, the port or the fix.
  await page.goto(`/labs/${id}`);
  await expect(page.getByRole('heading', { name: /My PC can’t reach its gateway/ })).toBeVisible();
  await expect(page.getByRole('main')).not.toContainText(answer);
  await expect(page.getByRole('radio', { name: 'Challenge' })).toBeChecked();

  await page.getByRole('button', { name: 'Start lab' }).click();
  await page.getByRole('button', { name: 'Open the lab' }).click({ timeout: 600_000 });
  await expect(page).toHaveURL(/\/sessions\//);
  await expect(page.getByRole('heading', { name: 'The ticket' })).toBeVisible();
  await expect(page.getByRole('main')).not.toContainText(answer);

  // Hints open one at a time, and each is the catalog's own hint.
  const started = await sessionOf(page);
  expect(started.mode).toBe('challenge');
  expect(started.hint_count).toBeGreaterThan(0);
  await expect(page.getByRole('button', { name: /Hint 2/ })).toBeDisabled();
  for (let index = 0; index < started.hint_count; index += 1) {
    await page.getByRole('button', { name: new RegExp(`^Hint ${index + 1}`) }).click();
    const open = await sessionOf(page);
    expect(open.hints).toHaveLength(index + 1);
    await expect(page.getByRole('heading', { name: `Hint ${index + 1}` })).toBeVisible();
    await expect(page.getByText(open.hints[index]).first()).toBeVisible();
    if (index + 1 < started.hint_count) {
      await expect(page.getByRole('button', { name: new RegExp(`^Hint ${index + 2}`) })).toBeEnabled();
    }
  }

  // Solve it from the ticket and the hints: set the port into its VLAN on the switch.
  const verification = catalog.answer_key?.verification ?? [];
  await page.getByRole('button', { name: `Open the ${device} console` }).click();
  await expect(screenOf(page)).toContainText(`${device}#`, { timeout: 120_000 });
  await type(
    page,
    `configure terminal\rinterface ${port}\rswitchport access vlan ${rightVlan}\rend\r`
  );
  await expect(screenOf(page)).toContainText('(config-if)#end', { timeout: 120_000 });
  const show = verification.find((command) => /show interfaces .* switchport/i.test(command));
  expect(show, 'the catalog suggests a switchport check').toBeTruthy();
  await type(page, `${show}\r`);
  await expect(screenOf(page)).toContainText(new RegExp(`Access Mode VLAN:\\s*${rightVlan}\\b`, 'i'), {
    timeout: 120_000
  });

  // This lab has no checks, so the learner says they solved it; the lab comes off the server.
  await page.getByRole('button', { name: 'Finish lab' }).first().click();
  await page.getByRole('checkbox', { name: /I solved it/ }).check();
  await page.getByRole('button', { name: 'Save and remove lab' }).click();
  await expect(page.getByRole('heading', { name: 'Lab finished' })).toBeVisible({ timeout: 120_000 });
  await expect.poll(() => names(page), { timeout: 180_000 }).toEqual(before);
  expect(errors).toEqual([]);
});
