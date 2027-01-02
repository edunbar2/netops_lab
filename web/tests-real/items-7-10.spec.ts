import { existsSync, readdirSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import { expect, test, type Page } from '@playwright/test';
import { lab, labs, names, madeLabs } from './helpers';

/**
 * Issue #259, items 7-10, against the real GNS3 server. Each test starts its own lab and
 * removes it again, so it also passes on its own against a fresh data folder.
 *
 * Which lab a test opens, its commands and its right answers all come from the catalog at run
 * time (the files this repo ships, and the site's API) instead of copies in this spec.
 */

const CATALOG = join(import.meta.dirname, '..', '..', 'catalogs');
const LABS = join(CATALOG, 'labs');
const TOPOLOGIES = join(CATALOG, 'topologies');

/** Finish (remove) every session the site still has, so each test starts with no lab open. */
test.beforeEach(async ({ request, baseURL, page }) => {
  for (const { id } of await (await request.get('/api/sessions')).json()) {
    const answer = await request.post(`/api/sessions/${id}/discard`, {
      headers: { origin: baseURL ?? '' }
    });
    expect(answer.ok()).toBe(true);
  }
  await expect.poll(() => madeLabs(page), { timeout: 180_000 }).toEqual([]);
});

type Node = { template?: string };
type Topology = { nodes?: Record<string, Node> };
type CatalogLab = {
  title: string;
  /** The title the lab's own page shows, when the catalog gives the learner one. */
  learner?: { title?: string };
  topology?: string;
  verification?: string[];
  answer_key?: { verification?: string[] };
  faults?: { device: string; fault: string; fix: string }[];
};
type SessionView = {
  id: string;
  status: string;
  mode: 'guided' | 'challenge';
  step: number;
  step_count: number;
};
type QuestionsView = { title: string; introduction: string; questions: { question: string; answers: string[] }[] };
type GradedQuestion = { question: string; answers: string[]; chosen: number | null; right: boolean };
type GradeView = { questions: GradedQuestion[]; all_right: boolean };

// ---------------------------------------------------------------------------------------
// The catalog, read at run time

/** Every lab the catalog ships, sorted by id. */
function catalogIds(): string[] {
  return readdirSync(LABS)
    .filter((id) => existsSync(join(LABS, id, 'lab.json')))
    .sort();
}

/** The catalog's own description of one lab. */
function catalogLab(id: string): CatalogLab {
  return JSON.parse(readFileSync(join(LABS, id, 'lab.json'), 'utf8')) as CatalogLab;
}

/**
 * The title the lab's page shows: the learner's title when the catalog ships one
 * (student_view.py: learner.title or title), and the catalog's title otherwise.
 */
function shownTitle(id: string): string {
  const entry = catalogLab(id);
  return entry.learner?.title || entry.title;
}

/** The devices a lab's topology has, by name. */
function nodesOf(id: string): Record<string, Node> {
  const name = catalogLab(id).topology;
  if (!name) return {};
  const file = join(TOPOLOGIES, `${name}.json`);
  if (!existsSync(file)) return {};
  return (JSON.parse(readFileSync(file, 'utf8')) as Topology).nodes ?? {};
}

/** How many devices a lab needs. A lab the catalog cannot size comes last. */
function sizeOf(id: string): number {
  const count = Object.keys(nodesOf(id)).length;
  return count === 0 ? Number.MAX_SAFE_INTEGER : count;
}

/** The smallest of these labs, ties broken by id, so a run always picks the same one. */
function smallest(ids: string[]): string | undefined {
  return [...ids].sort((a, b) => sizeOf(a) - sizeOf(b) || a.localeCompare(b))[0];
}

/** A lab with neither checks nor questions cannot check the learner's work. */
function hasCheck(id: string): boolean {
  return existsSync(join(LABS, id, 'checks.json')) || existsSync(join(LABS, id, 'questions.md'));
}

/** The commands the catalog gives to verify a lab. */
function verificationOf(id: string): string[] {
  const entry = catalogLab(id);
  return [...(entry.verification ?? []), ...(entry.answer_key?.verification ?? [])];
}

/** The labs whose own commands run python3 on the lab's PC: a python3 command, and a fault on a host. */
function pythonLabs(): string[] {
  return catalogIds().filter((id) => {
    if (!verificationOf(id).some((command) => /^python3?\s/.test(command))) return false;
    const nodes = nodesOf(id);
    const hosts = Object.keys(nodes).filter((name) => nodes[name].template === 'host');
    return (catalogLab(id).faults ?? []).some((fault) => hosts.includes(fault.device));
  });
}

/** One question the catalog asks, with the indexes the catalog marks right. */
type CatalogQuestion = { question: string; answers: string[]; right: number[] };

/** A lab's questions, read from its questions.md: `### question`, then `- [ ]`/`- [x]` answers. */
function questionsOf(id: string): CatalogQuestion[] {
  const file = join(LABS, id, 'questions.md');
  expect(existsSync(file), `${id} ships the questions it asks`).toBe(true);
  const parsed: CatalogQuestion[] = [];
  for (const line of readFileSync(file, 'utf8').split('\n')) {
    const heading = /^###\s+(.*\S)\s*$/.exec(line);
    if (heading) {
      parsed.push({ question: heading[1], answers: [], right: [] });
      continue;
    }
    const answer = /^-\s+\[( |x|X)\]\s+(.*\S)\s*$/.exec(line);
    if (answer && parsed.length > 0) {
      const current = parsed[parsed.length - 1];
      if (answer[1] !== ' ') current.right.push(current.answers.length);
      current.answers.push(answer[2]);
    }
  }
  return parsed;
}

// ---------------------------------------------------------------------------------------
// The pages

/** The session the open lab page shows. */
async function sessionOf(page: Page): Promise<SessionView> {
  const id = new URL(page.url()).pathname.split('/').pop() ?? '';
  const answer = await page.request.get(`/api/sessions/${id}`);
  expect(answer.ok()).toBe(true);
  return (await answer.json()) as SessionView;
}

/** The questions the open session asks, as the site gives them (no answer key). */
async function questionsOfSession(page: Page): Promise<QuestionsView> {
  const id = new URL(page.url()).pathname.split('/').pop() ?? '';
  const answer = await page.request.get(`/api/sessions/${id}/questions`);
  expect(answer.ok()).toBe(true);
  return (await answer.json()) as QuestionsView;
}

/** Start a lab from its page in Challenge mode, and open it on the server. */
async function openChallenge(page: Page, id: string): Promise<SessionView> {
  await page.goto(`/labs/${id}`);
  await expect(page.getByRole('heading', { name: shownTitle(id) })).toBeVisible();
  await page.getByRole('radio', { name: 'Challenge' }).check();
  await page.getByRole('button', { name: 'Start lab' }).click();
  await page.getByRole('button', { name: 'Open the lab' }).click({ timeout: 600_000 });
  await expect(page).toHaveURL(/\/sessions\//);
  const started = await sessionOf(page);
  expect(started.mode).toBe('challenge');
  return started;
}

/** The console's text, as the learner sees it. */
const screenOf = (page: Page) => page.locator('.xterm-rows:visible');

/** Type into the console that is open, the way a learner does. */
async function type(page: Page, text: string) {
  await page.locator('.xterm-helper-textarea:visible').focus();
  await page.keyboard.type(text, { delay: 20 });
}

/** Finish the lab from the header dialog and confirm it is off the server again. */
async function finishLab(page: Page, before: string[]) {
  await page.getByRole('button', { name: 'Finish lab' }).first().click();
  const solved = page.getByRole('checkbox', { name: /I solved it/ });
  await solved.check();
  await expect(solved).toBeChecked();
  await page.getByRole('button', { name: 'Save and remove lab' }).click();
  await expect(page.getByRole('heading', { name: 'Lab finished' })).toBeVisible({ timeout: 180_000 });
  await expect.poll(() => names(page), { timeout: 180_000 }).toEqual(before);
}

/** Throw the lab away from the header dialog, so a test that stops early leaves nothing behind. */
async function discardLab(page: Page, before: string[]) {
  await page.getByRole('button', { name: 'Discard', exact: true }).click();
  await page.getByRole('button', { name: 'Discard lab' }).click();
  await expect(page).not.toHaveURL(/\/sessions\//, { timeout: 180_000 });
  await expect.poll(() => names(page), { timeout: 180_000 }).toEqual(before);
}

// ---------------------------------------------------------------------------------------

test('7: a lab whose own commands run python3 on the lab PC — the command runs in its console', async ({ page }) => {
  test.setTimeout(1_500_000);
  const errors: string[] = [];
  page.on('pageerror', (error) => errors.push(error.message));

  // The lab comes from the catalog at run time; auto_json_inventory_invalid is the fallback.
  const chosen = smallest(pythonLabs()) ?? 'auto_json_inventory_invalid';
  const entry = catalogLab(chosen);
  const nodes = nodesOf(chosen);
  const pc = (entry.faults ?? []).find((fault) => nodes[fault.device]?.template === 'host')?.device ?? '';
  const command = verificationOf(chosen).find((each) => /^python3?\s/.test(each)) ?? '';
  expect(pc, `${chosen} names the PC its python3 command runs on`).toBeTruthy();
  expect(command, `${chosen} lists a python3 command to run`).toBeTruthy();
  const before = await names(page);

  // It is a look-at-the-files lab, with no written steps, so it opens in Challenge mode.
  await openChallenge(page, chosen);

  // Open the lab PC's console and wait for its shell prompt.
  await page.getByRole('button', { name: `Open the ${pc} console` }).click();
  const screen = screenOf(page);
  await expect(screen).toContainText(/[#$](\s|$)/, { timeout: 300_000 });

  // Run the catalog's command, and echo its exit code to prove the shell ran python3 to the end.
  await type(page, `${command}; echo EXIT=$?\r`);
  await expect(screen).toContainText(/EXIT=\d+/, { timeout: 300_000 });
  const shown = await screen.innerText();
  expect(shown, 'python3 is on the lab PC').not.toContain('command not found');
  expect(shown, 'python3 ran the command to the end').not.toMatch(/EXIT=12[67]/);

  await finishLab(page, before);
  expect(errors).toEqual([]);
});

// ---------------------------------------------------------------------------------------

test('8: ccna_auto_crud_mapping, a look-only lab — Check my work asks questions, one wrong then all right', async ({
  page
}) => {
  test.setTimeout(1_500_000);
  const errors: string[] = [];
  page.on('pageerror', (error) => errors.push(error.message));
  const id = 'ccna_auto_crud_mapping';
  const entry = await lab(page, id);
  const asked = questionsOf(id);
  expect(asked.length, `${id} asks at least one question`).toBeGreaterThan(0);
  for (const each of asked) {
    expect(each.right.length, `the catalog marks one right answer for "${each.question}"`).toBe(1);
  }

  // If the site says it cannot check the work, note that and stop before starting anything.
  if (!entry.checked) {
    await page.goto(`/labs/${id}`);
    await expect(page.getByText(/can.t check your work yet, so you test it yourself/i)).toBeVisible();
    test.skip(true, `${id} says it can’t check your work on this site, so item 8 has no question flow to run`);
  }

  const before = await names(page);
  await openChallenge(page, id);

  // If it checks devices instead of asking questions, note that and leave the lab as it was.
  if (!entry.questions) {
    await page.getByRole('button', { name: 'Check my work' }).click();
    await expect(page.getByRole('region', { name: 'Your work' })).toBeVisible({ timeout: 300_000 });
    await discardLab(page, before);
    test.skip(true, `${id} checks devices instead of asking questions, so item 8 has nothing to answer`);
  }

  // Check my work opens the lab's questions.
  await page.getByRole('button', { name: 'Check my work' }).click();
  const view = await questionsOfSession(page);
  const panel = page.getByRole('region', { name: view.title });
  await expect(panel).toBeVisible({ timeout: 120_000 });
  expect(view.questions.length, 'the site asks the questions the catalog ships').toBe(asked.length);
  for (const [index, which] of view.questions.entries()) {
    expect(which.answers.length, `question ${index + 1} offers the catalog's answers`).toBe(asked[index].answers.length);
  }

  const fieldsets = panel.locator('fieldset');
  await expect(fieldsets).toHaveCount(asked.length);
  const choose = (index: number, answer: number) => fieldsets.nth(index).getByRole('radio').nth(answer).check();

  // One wrong: the first question gets the first answer the catalog does not mark right,
  // the rest get the catalog's right answers.
  const wrong = asked[0].answers.findIndex((_, index) => index !== asked[0].right[0]);
  expect(wrong, 'the first question has a wrong answer to give').toBeGreaterThanOrEqual(0);
  await choose(0, wrong);
  for (const [index, each] of asked.entries()) {
    if (index > 0) await choose(index, each.right[0]);
  }

  // Submitting marks it wrong, does not name the right answer, and asks for another try.
  const graded = page.waitForResponse(
    (answer) => answer.url().endsWith('/questions') && answer.request().method() === 'POST'
  );
  await panel.getByRole('button', { name: 'Submit answers' }).click();
  const mark = (await (await graded).json()) as GradeView & { questions: (GradedQuestion & { right_answer?: number })[] };
  expect(mark.all_right).toBe(false);
  expect(mark.questions[0].right).toBe(false);
  for (const [index, each] of mark.questions.entries()) {
    expect(each, `the answer to question ${index + 1} is not revealed`).not.toHaveProperty('right_answer');
  }
  await expect(panel).toContainText('Not right yet.');
  await expect(panel).toContainText('Change your answers and submit again.');

  // All right: the same questions, answered the catalog's way, solve the lab.
  await choose(0, asked[0].right[0]);
  await panel.getByRole('button', { name: 'Submit answers' }).click();
  await expect(panel).toContainText('Every answer is right. You solved the lab and can finish it now.', {
    timeout: 120_000
  });

  await finishLab(page, before);
  expect(errors).toEqual([]);
});

// ---------------------------------------------------------------------------------------

test('9: a lab with no check says so on its page and again after Start', async ({ page }) => {
  test.setTimeout(1_500_000);
  const errors: string[] = [];
  page.on('pageerror', (error) => errors.push(error.message));

  // A lab the catalog ships neither checks nor questions for, that the site still lists.
  const listed = new Set((await labs(page)).map((each) => each.id));
  const withoutCheck = catalogIds().filter((id) => !hasCheck(id) && listed.has(id));
  test.skip(withoutCheck.length === 0, 'no lab the catalog ships lacks a check any more, so item 9 is not run');
  const id = smallest(withoutCheck) ?? '';
  const entry = await lab(page, id);
  expect(entry.checked, `${id} is a lab the site cannot check`).toBe(false);
  expect(entry.questions, `${id} asks no questions`).toBe(false);
  const before = await names(page);

  // Before Start: the lab's own page says it cannot check the work.
  await page.goto(`/labs/${id}`);
  await expect(page.getByRole('heading', { name: entry.title })).toBeVisible();
  await expect(page.getByText(/can.t check your work yet, so you test it yourself/i)).toBeVisible();

  // After Start: the session says so too, and there is no Check my work button.
  await page.getByRole('radio', { name: 'Challenge' }).check();
  await page.getByRole('button', { name: 'Start lab' }).click();
  await page.getByRole('button', { name: 'Open the lab' }).click({ timeout: 600_000 });
  await expect(page).toHaveURL(/\/sessions\//);
  await expect(
    page.getByText(/This lab can.t check your work yet\. Test it yourself before you finish\./i)
  ).toBeVisible({ timeout: 120_000 });
  await expect(page.getByRole('button', { name: 'Check my work' })).toHaveCount(0);

  await finishLab(page, before);
  expect(errors).toEqual([]);
});

// ---------------------------------------------------------------------------------------

test('10: close the browser and resume, light and dark, 1024 and 768 wide, keyboard only from home', async ({
  page,
  context
}) => {
  test.setTimeout(1_500_000);
  const errors: string[] = [];
  page.on('pageerror', (error) => errors.push(error.message));

  // Any lab the site lists will do: take the smallest one the catalog ships.
  const listed = new Set((await labs(page)).map((each) => each.id));
  const id = smallest(catalogIds().filter((each) => listed.has(each))) ?? '';
  const title = shownTitle(id);
  const before = await names(page);
  await openChallenge(page, id);
  const session = await sessionOf(page);

  // Light and dark: the theme button repaints the page, and the choice is kept.
  const html = page.locator('html');
  const shade = () => page.evaluate(() => getComputedStyle(document.body).backgroundColor);
  const wasTheme = (await html.getAttribute('data-theme')) ?? 'light';
  const wasShade = await shade();
  await page.getByRole('button', { name: 'Switch between light and dark' }).click();
  const flipped = await html.getAttribute('data-theme');
  expect(flipped, 'the theme button changes the theme').not.toBe(wasTheme);
  expect(['light', 'dark'], 'the other theme has a name').toContain(flipped);
  expect(await shade(), 'the page repaints in the other theme').not.toBe(wasShade);
  await page.reload();
  await expect(html).toHaveAttribute('data-theme', flipped as string);
  await page.getByRole('button', { name: 'Switch between light and dark' }).click();
  await expect(html).toHaveAttribute('data-theme', wasTheme);

  // 1024 and 768 wide: nothing spills sideways, and at 768 the Steps/Console switch appears.
  // The layout reflows after a resize: at 1024 it still spilled 144 px a moment after the
  // resize and none 1.5 seconds later, so poll for the settled width rather than reading it once.
  for (const width of [1024, 768]) {
    await page.setViewportSize({ width, height: 800 });
    await expect
      .poll(() => page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth), {
        message: `at ${width} px nothing spills sideways`,
        timeout: 5_000,
        intervals: [100, 250, 500, 1_000]
      })
      .toBeLessThanOrEqual(1);
  }
  await page.getByRole('button', { name: 'Console', exact: true }).click();
  await expect(page.getByRole('region', { name: 'Console' })).toBeVisible();
  await page.getByRole('button', { name: 'Ticket', exact: true }).click();
  await expect(page.getByRole('region', { name: 'Console' })).toBeHidden();
  await page.setViewportSize({ width: 1280, height: 800 });

  // Close the browser mid-lab: a new page finds the lab still running and resumes it.
  await page.close();
  const again = await context.newPage();
  again.on('pageerror', (error) => errors.push(error.message));
  await again.goto('/');
  await expect(again.getByRole('link', { name: /Resume lab|Go to the lab/ }).first()).toBeVisible({
    timeout: 120_000
  });

  // Keyboard only: Tab from the top of the home page to the lab, then Enter.
  const focused = () =>
    again.evaluate(() => (document.activeElement?.textContent ?? '').replace(/\s+/g, ' ').trim());
  let reached = false;
  for (let press = 0; press < 80 && !reached; press += 1) {
    await again.keyboard.press('Tab');
    reached = /^(Resume lab|Go to the lab)$/.test(await focused());
  }
  expect(reached, 'the running lab can be reached from the home page with Tab alone').toBe(true);
  await again.keyboard.press('Enter');
  await expect(again).toHaveURL(new RegExp(`/sessions/${session.id}$`));
  await expect(again.getByRole('heading', { name: title })).toBeVisible({ timeout: 120_000 });
  expect((await sessionOf(again)).status, 'the lab is still running after the browser closed').toBe('ready');

  await finishLab(again, before);
  expect(errors).toEqual([]);
});
