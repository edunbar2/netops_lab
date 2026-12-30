#!/usr/bin/env node
//
// The real-server browser run (issue #274), started by `npm run test:real`.
//
//  1. Refuses to start unless NETOPS_GNS3_SERVER names the GNS3 server, the server has no
//     NetOpsLabsTrial_* or NetOpsLabs_browser_* project, and it is between 07:00 and 23:30
//     in New York.
//  2. Builds the pages, starts the site on port 8602 against that server, with a fresh
//     temporary data folder and --instance browser, and waits for /api/tracks.
//  3. Runs the specs in this folder with Playwright (one worker, list and json reporters).
//  4. Removes every lab the run made, then checks the server's project list is what it was
//     before the run started. This happens also when a spec fails, times out, or the run is
//     stopped with Ctrl+C, SIGTERM or the 23:30 deadline.
//  5. Writes web/browser-results/results.md and results.json: the commit, then items 1..10
//     as passed, failed (with the message) or not run. A spec whose title starts with `N:`
//     belongs to item N. A stop (4) reaches Playwright as one SIGINT, so it writes its own
//     report and the items that had already finished are kept; the one still running and the
//     ones not started are `not run`.
//
// Exit codes: 0 every item passed or was not run, 1 a check failed, 2 the run could not start
// or finish. A `not run` item (its spec skipped itself at run time, or it has no spec) is not
// a failure; a run in which no item ran at all exits 2.
//
// The server's address never appears in anything this prints or writes: it is read from the
// environment only and replaced with <server>.
//
// `npm run test:real -- --grep "<pattern>"` runs only the specs whose title matches that
// Playwright grep pattern; the others are reported as not run. It is how the Ctrl+C proof
// runs one long spec without doing the whole run.

import { spawn, spawnSync } from 'node:child_process';
import { mkdir, mkdtemp, readFile, rm, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';

const HERE = import.meta.dirname; // web/tests-real
const WEB = join(HERE, '..'); // web
const REPO = join(WEB, '..'); // the repository
const RESULTS = join(WEB, 'browser-results');
const REPORT = join(RESULTS, 'report.json');
const SITE = 'http://127.0.0.1:8602';
const SITE_PORT = '8602';
const CONFIG = 'tests-real/playwright.config.ts';
const PLAYWRIGHT = join(WEB, 'node_modules', '@playwright', 'test', 'cli.js');

// The site's --instance, and so the start of the name of every lab this run creates.
const INSTANCE = 'browser';
const OWN_LABS = `NetOpsLabs_${INSTANCE}_`;
// A lab left behind by an earlier run, or by a trial of another tool: the run shares the
// server with neither.
const BUSY_LABS = ['NetOpsLabsTrial_', OWN_LABS];
const ITEMS = 10;

const ZONE = 'America/New_York';
const OPENS_AT = 7 * 60; // 07:00
const CLOSES_AT = 23 * 60 + 30; // 23:30

const PASSED = 0;
const FAILED = 1;
const CANNOT_RUN = 2;

const sleep = (ms) => new Promise((done) => setTimeout(done, ms));

/** The Playwright grep pattern given after `--`, or '' when the whole suite should run. */
function grepOf(argv) {
  for (let index = 0; index < argv.length; index += 1) {
    const arg = argv[index];
    if (arg === '--grep') {
      const value = argv[index + 1];
      if (!value) throw new Error('--grep needs a pattern, for example: npm run test:real -- --grep "2:"');
      return value;
    }
    if (arg.startsWith('--grep=')) {
      const value = arg.slice('--grep='.length);
      if (!value) throw new Error('--grep needs a pattern, for example: npm run test:real -- --grep "2:"');
      return value;
    }
  }
  return '';
}

// ---------------------------------------------------------------------------------------
// Keeping the server's address out of the output

const secret = [];

function hideServer(address) {
  const forms = [address, address.replace(/\/+$/, '')];
  try {
    const url = new URL(address);
    forms.push(url.host, `${url.protocol}//${url.host}`);
  } catch {
    // Not a URL, so only the text as given can be replaced.
  }
  for (const form of forms) {
    if (form && !secret.includes(form)) secret.push(form);
  }
  // The whole address first, so its host is not replaced inside it first.
  secret.sort((a, b) => b.length - a.length);
}

const hide = (text) => secret.reduce((out, form) => out.split(form).join('<server>'), String(text ?? ''));

const reason = (error) => {
  const said = error?.cause?.message ? `${error?.message}: ${error.cause.message}` : (error?.message ?? String(error));
  return hide(said);
};

// ---------------------------------------------------------------------------------------
// The 07:00 - 23:30 America/New_York window

const newYorkClock = new Intl.DateTimeFormat('en-US', {
  timeZone: ZONE,
  hour: '2-digit',
  minute: '2-digit',
  second: '2-digit',
  hourCycle: 'h23'
});

function newYork(now = new Date()) {
  const at = Object.fromEntries(newYorkClock.formatToParts(now).map(({ type, value }) => [type, value]));
  const hour = Number(at.hour);
  const minute = Number(at.minute);
  const second = Number(at.second);
  return { hour, minute, second, minutes: hour * 60 + minute, text: `${at.hour}:${at.minute}` };
}

/** Why the run may not start or go on, or '' when it may. */
function windowProblem(now = new Date()) {
  const at = newYork(now);
  if (at.minutes >= OPENS_AT && at.minutes < CLOSES_AT) return '';
  return `It is ${at.text} in New York. The real-server run only runs between 07:00 and 23:30 ${ZONE}.`;
}

function millisecondsUntilClosing(now = new Date()) {
  const at = newYork(now);
  return (CLOSES_AT * 60 - (at.hour * 3600 + at.minute * 60 + at.second)) * 1000;
}

// ---------------------------------------------------------------------------------------
// Talking to the GNS3 server: only GET /v2/projects and DELETE of a lab this run made

async function gns3(method, server, path) {
  return fetch(`${server}${path}`, {
    method,
    headers: { Accept: 'application/json' },
    signal: AbortSignal.timeout(30_000)
  });
}

async function projectList(server) {
  const answer = await gns3('GET', server, '/v2/projects');
  if (!answer.ok) throw new Error(`The GNS3 server answered HTTP ${answer.status} for its project list.`);
  const list = await answer.json();
  return Array.isArray(list) ? list.map((each) => ({ id: String(each.project_id ?? ''), name: String(each.name ?? '') })) : [];
}

/** Remove every project this run made, and say which ones are still there after a few tries. */
async function removeOwnLabs(server, baseline) {
  const before = new Set(baseline.map((each) => each.name));
  let left = [];
  for (let attempt = 1; attempt <= 5; attempt += 1) {
    const now = await projectList(server);
    const own = now.filter((each) => each.name.startsWith(OWN_LABS) && !before.has(each.name));
    if (own.length === 0) return [];
    left = own.map((each) => each.name);
    if (attempt === 1) say(`Removing the ${own.length} lab(s) this run made: ${left.join(', ')}`);
    for (const each of own) {
      const answer = await gns3('DELETE', server, `/v2/projects/${encodeURIComponent(each.id)}`);
      if (!answer.ok && answer.status !== 404) {
        throw new Error(`The GNS3 server answered HTTP ${answer.status} when removing ${each.name}.`);
      }
    }
    await sleep(3_000);
  }
  return left;
}

// ---------------------------------------------------------------------------------------
// Running a command, keeping its output redacted and its lines flowing

function say(line = '') {
  console.log(hide(line));
}

function trouble(line) {
  console.error(hide(line));
}

function readLines(stream, sink) {
  let pending = '';
  stream.on('data', (chunk) => {
    pending += chunk.toString();
    const lines = pending.split(/\r?\n/);
    pending = lines.pop() ?? '';
    for (const one of lines) sink(one);
  });
  stream.on('end', () => {
    if (pending) sink(pending);
  });
}

function command(name, args, { cwd, sink = () => {} }) {
  const child = spawn(name, args, {
    cwd,
    stdio: ['ignore', 'pipe', 'pipe'],
    env: { ...process.env, PYTHONUNBUFFERED: '1' }
  });
  let output = '';
  const keep = (line) => {
    output += `${line}\n`;
    sink(hide(line));
  };
  readLines(child.stdout, keep);
  readLines(child.stderr, keep);
  const done = new Promise((resolve) => {
    child.on('error', (error) => {
      output += `${error.message}\n`;
      resolve(-1);
    });
    child.on('close', (code, signal) => resolve(code ?? (signal ? 1 : 0)));
  });
  return {
    done,
    output: () => output,
    // SIGINT, not SIGTERM: Playwright writes its report (and so keeps the items that already
    // finished) when it is stopped with SIGINT; on SIGTERM it writes no report.
    kill: (signal = 'SIGINT') => {
      try {
        child.kill(signal);
      } catch {
        // Already gone.
      }
    }
  };
}

// ---------------------------------------------------------------------------------------
// The site, and stopping everything that must stop when the run ends

const state = {
  site: null,
  running: null,
  data: '',
  stopping: '',
  stoppingAt: 0
};

function stop(why) {
  if (state.stopping) return;
  state.stopping = why;
  state.stoppingAt = Date.now();
  trouble(`\nStopping: ${why}. Cleaning up...`);
  // Once: the guard above means the 23:30 deadline, a SIGTERM and a Ctrl+C reach the child
  // as a single SIGINT, and Playwright ignores a Ctrl+C the terminal also sent it directly.
  state.running?.kill('SIGINT');
}

// One Ctrl+C in a terminal reaches this process once. `npm run test:real` forwards the same
// Ctrl+C to it as well, so that one press arrives twice within a few milliseconds: only a press
// that comes later than that is the learner asking it to give up on the cleanup.
const GIVE_UP_AFTER = 1_000;

for (const signal of ['SIGINT', 'SIGTERM']) {
  process.on(signal, () => {
    // A second Ctrl+C gives up at once rather than waiting for the cleanup.
    if (state.stopping && Date.now() - state.stoppingAt >= GIVE_UP_AFTER) process.exit(CANNOT_RUN);
    stop(signal);
  });
}

function startSite(server, data) {
  const child = spawn(
    'python3',
    ['-m', 'netops_labs.web', '--port', SITE_PORT, '--server', server, '--data-dir', data, '--instance', INSTANCE],
    { cwd: REPO, stdio: ['ignore', 'pipe', 'pipe'], env: { ...process.env, PYTHONUNBUFFERED: '1' } }
  );
  const site = { child, log: '', stopped: false };
  const keep = (line) => {
    site.log += `${line}\n`;
  };
  readLines(child.stdout, keep);
  readLines(child.stderr, keep);
  site.exited = new Promise((resolve) => child.on('close', resolve));
  return site;
}

const tail = (text, lines = 20) => hide(text.trimEnd().split('\n').slice(-lines).join('\n'));

async function waitForSite(limit = 180_000) {
  const until = Date.now() + limit;
  while (Date.now() < until) {
    if (state.stopping) return;
    if (state.site.child.exitCode !== null) {
      throw new Error(`the site stopped while starting:\n${tail(state.site.log)}`);
    }
    try {
      const answer = await fetch(`${SITE}/api/tracks`, { signal: AbortSignal.timeout(5_000) });
      if (answer.ok) return;
    } catch {
      // Not up yet.
    }
    await sleep(500);
  }
  throw new Error(`the site did not answer on ${SITE} within ${Math.round(limit / 1000)} seconds:\n${tail(state.site.log)}`);
}

async function stopSite() {
  const site = state.site;
  if (!site || site.stopped) return;
  site.stopped = true;
  if (site.child.exitCode !== null) return;
  site.child.kill('SIGTERM');
  const ended = await Promise.race([site.exited.then(() => true), sleep(8_000).then(() => false)]);
  if (!ended && site.child.exitCode === null) site.child.kill('SIGKILL');
}

// ---------------------------------------------------------------------------------------
// Reading Playwright's report: each spec titled `N: ...` belongs to item N

const ANSI = /\u001b\[[0-9;]*[A-Za-z]/g;

function tidy(text) {
  const clean = String(text ?? '').replace(ANSI, '').replace(/\r/g, '');
  let out = clean
    .split('\n')
    .map((line) => line.replace(/\s+$/, ''))
    .join('\n')
    .replace(/\n{3,}/g, '\n\n')
    .trim();
  if (out.length > 1_200) out = `${out.slice(0, 1_200)}\n...`;
  return hide(out);
}

function checkOf(spec) {
  const tests = spec.tests ?? [];
  let outcome = tests.length === 0 ? 'skipped' : 'passed';
  let message = '';
  let seconds = 0;
  let skipped = '';
  for (const test of tests) {
    for (const annotation of test.annotations ?? []) {
      if (annotation?.type === 'skip' && annotation.description) skipped = String(annotation.description);
    }
    for (const result of test.results ?? []) {
      seconds += (result.duration ?? 0) / 1000;
      if (result.error?.message) message = result.error.message;
    }
    if (test.status === 'unexpected') outcome = 'failed';
    else if (test.status === 'skipped' && outcome !== 'failed') outcome = 'skipped';
  }
  return {
    title: String(spec.title ?? ''),
    outcome,
    seconds: Math.round(seconds * 10) / 10,
    message: tidy(message),
    // Why a spec skipped itself at run time, when it said why (test.skip(why) or test.skip(true, why)).
    skipped: hide(skipped)
  };
}

function readItems(report) {
  const items = Array.from({ length: ITEMS }, (_, index) => ({ item: index + 1, result: 'not run', checks: [] }));
  const others = [];
  const specs = [];
  const walk = (suites) => {
    for (const suite of suites ?? []) {
      for (const spec of suite.specs ?? []) specs.push(spec);
      walk(suite.suites);
    }
  };
  walk(report?.suites);

  for (const spec of specs) {
    const check = checkOf(spec);
    const named = /^\s*(\d{1,2})\s*:/.exec(check.title);
    const number = named ? Number(named[1]) : 0;
    if (number >= 1 && number <= ITEMS) items[number - 1].checks.push(check);
    else others.push(check);
  }

  for (const item of items) {
    const checks = item.checks;
    const seconds = Math.round(checks.reduce((sum, one) => sum + one.seconds, 0) * 10) / 10;
    item.seconds = seconds;
    if (checks.length === 0) {
      item.result = 'not run';
      continue;
    }
    const failed = checks.filter((one) => one.outcome === 'failed');
    const skipped = checks.filter((one) => one.outcome === 'skipped');
    if (failed.length > 0) {
      item.result = 'failed';
      item.message = failed.map((one) => `${one.title}\n${one.message}`).join('\n\n');
    } else if (skipped.length === checks.length) {
      item.result = 'not run';
      item.message = skipped.map((one) => one.skipped).filter(Boolean).join('; ') || 'every check was skipped';
    } else if (skipped.length > 0) {
      item.result = 'failed';
      item.message = `${skipped.length} of ${checks.length} checks were skipped: ${skipped
        .map((one) => one.title)
        .join(', ')}`;
    } else {
      item.result = 'passed';
    }
  }
  return { items, others };
}

// ---------------------------------------------------------------------------------------
// Writing the results

function commitOf() {
  const head = spawnSync('git', ['rev-parse', 'HEAD'], { cwd: REPO, encoding: 'utf8' });
  const changes = spawnSync('git', ['status', '--porcelain'], { cwd: REPO, encoding: 'utf8' });
  return {
    sha: head.status === 0 ? head.stdout.trim() : 'unknown',
    dirty: changes.status === 0 ? changes.stdout.trim().length > 0 : false
  };
}

const indent = (text, spaces) =>
  text
    .split('\n')
    .map((line) => `${' '.repeat(spaces)}${line}`)
    .join('\n');

function resultsMarkdown({ commit, started, finished, items, others, code, changed, leftovers, grep }) {
  const count = (wanted) => items.filter((each) => each.result === wanted).length;
  const lines = [
    '# Real-server browser run (issue #274)',
    '',
    `- Commit: ${commit.sha}${commit.dirty ? ' (the working tree had changes)' : ''}`,
    `- Started: ${started.toISOString()}`,
    `- Finished: ${finished.toISOString()}`,
    '- Server: <server>',
    ...(grep ? [`- Only specs matching: ${grep}`] : []),
    `- Result: ${count('passed')} passed, ${count('failed')} failed, ${count('not run')} not run`,
    `- Exit code: ${code}`,
    ''
  ];
  if (changed.added.length > 0 || changed.gone.length > 0) {
    lines.push('## The server\'s project list changed', '');
    for (const name of changed.added) lines.push(`- still on the server afterwards: ${name}`);
    for (const name of changed.gone) lines.push(`- gone afterwards: ${name}`);
    lines.push('');
  }
  if (leftovers.length > 0) {
    lines.push('## Labs this run could not remove', '');
    for (const name of leftovers) lines.push(`- ${name}`);
    lines.push('');
  }
  lines.push('## Items', '');
  for (const item of items) {
    if (item.result === 'not run') {
      lines.push(`${item.item}. not run${item.checks.length === 0 ? '' : ` (${item.message})`}`);
      continue;
    }
    const checks = item.checks.length;
    lines.push(
      `${item.item}. ${item.result} — ${checks} ${checks === 1 ? 'check' : 'checks'}, ${item.seconds} s`
    );
    if (item.result === 'failed' && item.message) lines.push(indent(item.message, 4));
  }
  if (others.length > 0) {
    lines.push('', '## Checks with no item number', '');
    for (const one of others) lines.push(`- ${one.outcome}: ${one.title} (${one.seconds} s)`);
  }
  lines.push('');
  return lines.join('\n');
}

// ---------------------------------------------------------------------------------------
// The run

async function main() {
  let grep = '';
  try {
    grep = grepOf(process.argv.slice(2));
  } catch (error) {
    trouble(error.message);
    return CANNOT_RUN;
  }
  const given = (process.env.NETOPS_GNS3_SERVER ?? '').trim();
  if (!given) {
    trouble('NETOPS_GNS3_SERVER is not set. Set it to the GNS3 server this run may use:');
    trouble('  NETOPS_GNS3_SERVER=http://<server> npm run test:real');
    return CANNOT_RUN;
  }
  hideServer(given);
  const server = given.replace(/\/+$/, '');

  const early = windowProblem();
  if (early) {
    trouble(early);
    return CANNOT_RUN;
  }

  let baseline;
  try {
    baseline = await projectList(server);
  } catch (error) {
    trouble(`Could not read the project list from the GNS3 server: ${reason(error)}`);
    return CANNOT_RUN;
  }
  const busy = baseline.filter((each) => BUSY_LABS.some((prefix) => each.name.startsWith(prefix)));
  if (busy.length > 0) {
    for (const each of busy) trouble(`The GNS3 server already has a project called ${each.name}.`);
    trouble('Refusing to start: another run, or a trial, is using this server. Remove that project first.');
    return CANNOT_RUN;
  }

  await mkdir(RESULTS, { recursive: true });
  await rm(REPORT, { force: true });

  // The 23:30 deadline, in New York, wherever this computer is.
  const closing = setTimeout(() => stop(`23:30 ${ZONE}`), Math.max(1_000, millisecondsUntilClosing()));

  const started = new Date();
  let code = CANNOT_RUN;
  let pwCode = null;
  let report = null;
  try {
    say('Building the pages...');
    // Quiet while it works; its output is only interesting when the build fails.
    const build = command('npm', ['run', 'build'], { cwd: WEB });
    state.running = build;
    const built = await build.done;
    state.running = null;
    if (state.stopping) {
      // Stop, then clean up and report: nothing has been started on the site or the server yet.
      trouble(`The run stopped before it started: ${state.stopping}.`);
      return CANNOT_RUN;
    }
    if (built !== 0) {
      trouble(`The pages did not build, so the run cannot start (npm run build exited ${built}):`);
      trouble(indent(tail(build.output(), 40), 2));
      return CANNOT_RUN;
    }
    const late = windowProblem();
    if (late) {
      trouble(late);
      return CANNOT_RUN;
    }

    state.data = await mkdtemp(join(tmpdir(), 'netops-real-'));
    state.site = startSite(server, state.data);

    try {
      await waitForSite();
      if (!state.stopping) {
        say(`Running the specs against the site on ${SITE}...`);
        state.running = command(
          process.execPath,
          [PLAYWRIGHT, 'test', '--config', CONFIG, ...(grep ? ['--grep', grep] : [])],
          {
            cwd: WEB,
            sink: (line) => say(line)
          }
        );
        pwCode = await state.running.done;
        state.running = null;
      }
    } catch (error) {
      trouble(`The site did not start: ${reason(error)}`);
      if (!state.stopping) state.stopping = 'the site did not start';
    }
    await stopSite();

    // Read the report before touching the server again: a cleanup problem must not lose it.
    let raw = '';
    try {
      raw = await readFile(REPORT, 'utf8');
      report = JSON.parse(raw);
      // Playwright's own report may quote a failed request; keep the address out of it too.
      const redacted = hide(raw);
      if (redacted !== raw) await writeFile(REPORT, redacted, 'utf8');
    } catch {
      report = null;
    }

    const { items, others } = readItems(report);

    let leftovers = [];
    let changed = { added: [], gone: [] };
    let cleanupProblem = '';
    try {
      leftovers = await removeOwnLabs(server, baseline);
      const after = await projectList(server);
      const before = new Set(baseline.map((each) => each.name));
      const now = new Set(after.map((each) => each.name));
      changed = {
        added: [...now].filter((name) => !before.has(name)).sort(),
        gone: [...before].filter((name) => !now.has(name)).sort()
      };
      if (changed.added.length > 0 || changed.gone.length > 0) {
        trouble("The GNS3 server's project list is not what it was before the run:");
        for (const name of changed.added) trouble(`  still on the server: ${name}`);
        for (const name of changed.gone) trouble(`  gone from the server: ${name}`);
      }
    } catch (error) {
      cleanupProblem = `The GNS3 server could not be put back the way it was: ${reason(error)}`;
    }

    const none = items.every((each) => each.result === 'not run');
    if (state.stopping) {
      trouble(`The run stopped early: ${state.stopping}.`);
      code = CANNOT_RUN;
    } else if (cleanupProblem) {
      trouble(cleanupProblem);
      code = FAILED;
    } else if (changed.added.length > 0 || changed.gone.length > 0 || leftovers.length > 0) {
      if (leftovers.length > 0) trouble(`These labs could not be removed: ${leftovers.join(', ')}`);
      code = FAILED;
    } else if (!report) {
      trouble('Playwright wrote no report, so no check could be read (did the specs load?).');
      code = CANNOT_RUN;
    } else if (none) {
      trouble(`No item ran: no spec title started with 1: to ${ITEMS}: (see ${REPORT}).`);
      code = CANNOT_RUN;
    } else if (pwCode !== 0 && items.every((each) => each.result !== 'failed')) {
      trouble(`Playwright exited ${pwCode} although no item failed: a spec may have failed to load.`);
      code = FAILED;
    } else {
      // `not run` is not a failure: an item whose spec skips itself at run time (there is no lab
      // for it any more), or has no spec at all, leaves the run at 0 as long as no item failed.
      // A run in which no item ran at all was already sent to CANNOT_RUN above.
      code = items.every((each) => each.result === 'passed' || each.result === 'not run') ? PASSED : FAILED;
    }

    const commit = commitOf();
    const finished = new Date();
    for (const item of items.filter((each) => each.result === 'failed')) {
      const titles = item.checks.filter((one) => one.outcome !== 'passed').map((one) => one.title);
      trouble(`Item ${item.item} failed: ${titles.join('; ')}`);
    }
    await writeFile(
      join(RESULTS, 'results.md'),
      resultsMarkdown({ commit, started, finished, items, others, code, changed, leftovers, grep }) + '\n',
      'utf8'
    );
    await writeFile(
      join(RESULTS, 'results.json'),
      `${JSON.stringify(
        {
          issue: 274,
          commit: commit.sha,
          working_tree_dirty: commit.dirty,
          started: started.toISOString(),
          finished: finished.toISOString(),
          server: '<server>',
          exit_code: code,
          playwright_exit_code: pwCode,
          grep: grep || null,
          server_difference: changed,
          labs_left_behind: leftovers,
          items,
          other_checks: others
        },
        null,
        2
      )}\n`,
      'utf8'
    );
    if (state.site.log) await writeFile(join(RESULTS, 'site.log'), hide(state.site.log), 'utf8');

    const count = (wanted) => items.filter((each) => each.result === wanted).length;
    say(`\nReal-server browser run: ${count('passed')} passed, ${count('failed')} failed, ${count('not run')} not run.`);
    say(`Exit ${code}. Results: ${join(RESULTS, 'results.md')}`);
    return code;
  } finally {
    clearTimeout(closing);
    await stopSite();
    if (state.data) await rm(state.data, { recursive: true, force: true });
  }
}

process.exitCode = await main();
