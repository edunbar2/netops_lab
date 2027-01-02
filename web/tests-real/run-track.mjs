#!/usr/bin/env node
//
// The track runner (issue #438), started by `npm run test:track -- <track>`.
//
// It plays ONE track from catalogs/tracks/<track>.json, one learner, item by item, in a real
// browser: each lesson and each lab of the track, in the order the track lists them. The browser
// steps are the spec tests-real/track/track.spec.ts; this file is the runner around it.
//
//  1. Reads the arguments, then the track file (a missing track exits 2 naming the file), then
//     NETOPS_GNS3_SERVER (required, there is no default), then the 03:00-23:30 New York clock.
//  2. Refuses to start (exit 2, naming the project) only while the GNS3 server has a project
//     whose name starts NetOpsLabs_<instance>_: another track's projects, NetOpsLabsTrial_* and
//     NetOpsLabs_browser_* do not stop it.
//  3. Reads the per-item records already in <data>/items/<N>.json and asks track-plan's
//     itemsToRun which items are left: with the same --data-dir a run continues where the last
//     one stopped; --only plays the named items again. Nothing is written to the data folder
//     before the run is known to start.
//  4. Builds the pages once, starts the site once on --port with --instance and --data-dir,
//     waits for /api/tracks, then for each item starts one Playwright process with
//     --grep "^<N>:" and the NETOPS_TRACK_* environment the spec reads.
//  5. After each item removes the labs this run made (only its own prefix), records the item's
//     result in <data>/results.json and rewrites <data>/results.md, so a killed run keeps what
//     finished. A failed item or a crashing browser does not stop the run: it is recorded and
//     the next item plays. A stop signal or the 23:30 deadline does stop it; the cleanup and the
//     results still happen.
//  6. At the end stops the site, removes the labs it made again, and compares the server's
//     project list with the one it noted before the run, printing any difference.
//
// Exit codes: 0 when no item failed (`passed`, `needs a look` and `not run` are not failures),
// 1 when an item failed, 2 when the run could not start or finish. A run in which nothing ran
// at all exits 2.
//
// The server's address never appears in anything this prints or writes: it is read from the
// environment only and replaced with <server>.

import { spawn, spawnSync } from 'node:child_process';
import { appendFileSync } from 'node:fs';
import { mkdir, readFile, rm, writeFile } from 'node:fs/promises';
import { join, resolve } from 'node:path';
import { NOT_RUN, TERMINAL_RESULTS, itemsToRun, ownProjects, parseOnly, trackItems } from './track-plan.mjs';

const HERE = import.meta.dirname; // web/tests-real
const WEB = join(HERE, '..'); // web
const REPO = join(WEB, '..'); // the repository
const TRACKS = join(REPO, 'catalogs', 'tracks');
const DATA_ROOT = join(WEB, 'track-data'); // gitignored
const CONFIG = 'tests-real/track-config.ts';
const PLAYWRIGHT = join(WEB, 'node_modules', '@playwright', 'test', 'cli.js');

const DEFAULT_PORT = 8603;
// `npm run test:real`'s instance; this runner never uses it, so the two cannot meet.
const REAL_INSTANCE = 'browser';
// The site's --instance rule (netops_labs/web/__main__.py): up to 20 lowercase letters, digits
// and hyphens.
const INSTANCE_RULE = /^[a-z0-9-]{1,20}$/;
const TRACK_RULE = /^[a-z0-9][a-z0-9-]*$/;

const ZONE = 'America/New_York';
const OPENS_AT = 3 * 60; // 03:00, after the nightly run (00:00-02:00)
const CLOSES_AT = 23 * 60 + 30; // 23:30

const PASSED = 0;
const FAILED = 1;
const CANNOT_RUN = 2;

/** The results an item record may hold: the three that count as done, and not run. */
const RESULTS_ALLOWED = [...TERMINAL_RESULTS, NOT_RUN];

const sleep = (ms) => new Promise((done) => setTimeout(done, ms));
const round1 = (value) => Math.round(Number(value) * 10) / 10;

const USAGE = `Usage: npm run test:track -- <track> [options]
       node tests-real/run-track.mjs <track> [options]

Plays one track from catalogs/tracks/<track>.json, one learner, item by item, in a real browser
against the GNS3 server named by NETOPS_GNS3_SERVER (required; there is no default).

Options:
  --track <id>       the track to play; or give it first, without --track
  --instance <name>  the site's --instance for this run: up to 20 lowercase letters, digits and
                     hyphens. Default: track-<track id>, cut to 20 characters. Never "browser".
  --port <N>         the port of the site this run starts. Default: ${DEFAULT_PORT}. Two runs
                     side by side pass different ports.
  --data-dir <path>  where results, per-item records, screenshots and transcripts go.
                     Default: web/track-data/<instance> (gitignored).
  --only <N,N,...>   play only these item numbers again, in track order. May be repeated:
                     --only 4,5,6 or --only 4 --only 5
  --help             print this text and exit 0

It runs only between 03:00 and 23:30 in New York (America/New_York): outside it refuses to
start, and at 23:30 it stops, cleans up and exits 2. It refuses to start while the server has a
project named NetOpsLabs_<instance>_*, and removes the labs it made after each item and at the
end, also on a failure, Ctrl+C or the deadline.

Exit codes: 0 no item failed, 1 an item failed, 2 the run could not start or finish.`;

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

function say(line = '') {
  console.log(hide(line));
}

function trouble(line) {
  console.error(hide(line));
}

// ---------------------------------------------------------------------------------------
// The 03:00 - 23:30 America/New_York window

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
  return `It is ${at.text} in New York. The track runner only runs between 03:00 and 23:30 ${ZONE}.`;
}

function millisecondsUntilClosing(now = new Date()) {
  const at = newYork(now);
  return (CLOSES_AT * 60 - (at.hour * 3600 + at.minute * 60 + at.second)) * 1000;
}

// ---------------------------------------------------------------------------------------
// The command line

/** The instance this track plays under when --instance was not given. */
function defaultInstance(trackId) {
  const tidy = String(trackId).toLowerCase().replace(/[^a-z0-9-]+/g, '-').replace(/^-+|-+$/g, '');
  const name = `track-${tidy}`.slice(0, 20).replace(/-+$/, '');
  if (!INSTANCE_RULE.test(name) || name === REAL_INSTANCE) return 'track-run';
  return name;
}

function checkInstance(value) {
  if (value === REAL_INSTANCE) {
    throw new Error(`--instance ${REAL_INSTANCE} is npm run test:real's instance; give this run its own name.`);
  }
  if (!INSTANCE_RULE.test(value)) {
    throw new Error(`--instance ${JSON.stringify(value)}: use up to 20 lowercase letters, digits and hyphens.`);
  }
  return value;
}

/**
 * The options, or an Error whose message says what was wrong.
 *
 * @param {string[]} argv process.argv.slice(2)
 */
function parseArgs(argv) {
  if (argv.includes('--help') || argv.includes('-h')) return { help: true, only: [] };

  const options = { help: false, track: '', instance: '', port: DEFAULT_PORT, dataDir: '', only: [] };
  const positional = [];

  for (let index = 0; index < argv.length; index += 1) {
    const arg = argv[index];
    let name = arg;
    let value;
    const equals = arg.indexOf('=');
    if (arg.startsWith('--') && equals > 0) {
      name = arg.slice(0, equals);
      value = arg.slice(equals + 1);
    }
    if (name === '--track' || name === '--instance' || name === '--port' || name === '--data-dir' || name === '--only') {
      if (value === undefined) {
        value = argv[index + 1];
        if (value === undefined || value.startsWith('--')) throw new Error(`${name} needs a value (see --help).`);
        index += 1;
      }
      if (name === '--track') {
        if (!value) throw new Error('--track needs a track id, such as rhel9-operations.');
        if (options.track) throw new Error('Name the track once: either first, or with --track.');
        options.track = value;
      } else if (name === '--instance') {
        options.instance = checkInstance(value);
      } else if (name === '--port') {
        if (!/^[0-9]+$/.test(value)) throw new Error(`--port ${JSON.stringify(value)} is not a port number (1 to 65535).`);
        const port = Number(value);
        if (port < 1 || port > 65535) throw new Error(`--port ${port} is not a port number (1 to 65535).`);
        options.port = port;
      } else if (name === '--data-dir') {
        if (!value) throw new Error('--data-dir needs a folder.');
        options.dataDir = value;
      } else {
        // --only is parsed by track-plan.parseOnly once the track's item count is known.
        options.only.push(...value.split(','));
      }
      continue;
    }
    if (arg.startsWith('-')) throw new Error(`Unknown option ${arg}. Try: npm run test:track -- --help`);
    positional.push(arg);
  }

  if (positional.length > 1) throw new Error(`Name one track, not ${positional.length}: ${positional.join(' ')}`);
  if (positional.length === 1) {
    if (options.track) throw new Error('Name the track once: either first, or with --track.');
    options.track = positional[0];
  }
  return options;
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

/** Remove every project this run made (its own prefix, and not there before), a few tries over. */
async function removeOwnLabs(server, baseline) {
  const before = new Set(baseline.map((each) => each.name));
  let left = [];
  // Up to a minute: a lab the site is already deleting stays listed until GNS3 is done with it.
  for (let attempt = 1; attempt <= 20; attempt += 1) {
    const now = await projectList(server);
    const own = now.filter((each) => each.name.startsWith(OWN_LABS()) && !before.has(each.name));
    if (own.length === 0) return [];
    left = own.map((each) => each.name);
    if (attempt === 1) say(`Removing the ${own.length} lab(s) this run made: ${left.join(', ')}`);
    for (const each of own) {
      const answer = await gns3('DELETE', server, `/v2/projects/${encodeURIComponent(each.id)}`);
      // The last try has to work; before it, a refusal can be the site's own delete still running.
      if (!answer.ok && answer.status !== 404 && attempt === 20) {
        throw new Error(`The GNS3 server answered HTTP ${answer.status} when removing ${each.name}.`);
      }
    }
    await sleep(3_000);
  }
  return left;
}

// ---------------------------------------------------------------------------------------
// Running a command, keeping its output redacted and its lines flowing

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

function command(name, args, { cwd, sink = () => {}, extraEnv = {} }) {
  const child = spawn(name, args, {
    cwd,
    stdio: ['ignore', 'pipe', 'pipe'],
    env: { ...process.env, PYTHONUNBUFFERED: '1', ...extraEnv }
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
// The run's own state, and stopping everything that must stop when the run ends

const run = {
  track: '',
  title: '',
  instance: '',
  port: DEFAULT_PORT,
  dataDir: '',
  only: null,
  items: [],
  plan: [],
  played: new Map(), // item number -> this run's entry
  known: new Map(), // item number -> the entry an earlier run recorded
  started: new Date(),
  finished: null,
  commit: { sha: 'unknown', dirty: false }
};

/** The start of the name of every lab this run creates. */
const OWN_LABS = () => `NetOpsLabs_${run.instance}_`;
const siteUrl = () => `http://127.0.0.1:${run.port}`;

const state = {
  site: null,
  running: null,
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

// One Ctrl+C in a terminal reaches this process once. `npm run test:track` forwards the same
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

function startSite(server) {
  const child = spawn(
    'python3',
    [
      '-m',
      'netops_labs.web',
      '--port',
      String(run.port),
      '--server',
      server,
      '--data-dir',
      run.dataDir,
      '--instance',
      run.instance
    ],
    { cwd: REPO, stdio: ['ignore', 'pipe', 'pipe'], env: { ...process.env, PYTHONUNBUFFERED: '1' } }
  );
  const site = { child, log: '', stopped: false };
  const keep = (line) => {
    site.log += `${line}\n`;
    siteLog(line);
  };
  readLines(child.stdout, keep);
  readLines(child.stderr, keep);
  site.exited = new Promise((resolve) => child.on('close', resolve));
  return site;
}

/**
 * Keep what the site prints in <data>/site.log. The site explains a failed GNS3 request only there,
 * so a lab that does not build can't be diagnosed without it.
 */
function siteLog(line) {
  appendFileSync(join(run.dataDir, 'site.log'), `${hide(line)}\n`, 'utf8');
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
      const answer = await fetch(`${siteUrl()}/api/tracks`, { signal: AbortSignal.timeout(5_000) });
      if (answer.ok) return;
    } catch {
      // Not up yet.
    }
    await sleep(500);
  }
  throw new Error(
    `the site did not answer on ${siteUrl()} within ${Math.round(limit / 1000)} seconds:\n${tail(state.site.log)}`
  );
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
// Reading what an item left behind: its record, or failing that Playwright's report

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

async function readJson(path) {
  try {
    return JSON.parse(await readFile(path, 'utf8'));
  } catch {
    return null;
  }
}

/** One of the four results, or '' when the value is none of them. */
function tidyResult(value) {
  const text = String(value ?? '').trim().toLowerCase().replace(/\s+/g, ' ');
  return RESULTS_ALLOWED.includes(text) ? text : '';
}

function secondsOf(value) {
  const number = Number(value);
  return Number.isFinite(number) && number >= 0 ? round1(number) : 0;
}

function toList(value) {
  if (Array.isArray(value)) return value.map((one) => hide(String(one)).trim()).filter(Boolean);
  if (value === undefined || value === null || value === '') return [];
  return [hide(String(value)).trim()];
}

function blankEntry(item) {
  return {
    number: item.number,
    kind: item.kind,
    id: item.id,
    result: NOT_RUN,
    warnings: [],
    seconds: 0,
    message: '',
    screenshot: '',
    transcript: '',
    source: 'none'
  };
}

/** The result an item's own record (items/<N>.json) holds. */
function fromRecord(item, record, source = 'record') {
  const result = tidyResult(record.result);
  const warnings = toList(record.warnings);
  if (record.kind && record.kind !== item.kind) {
    warnings.push(`the item record says kind ${record.kind}, the track says ${item.kind}`);
  }
  if (record.id && record.id !== item.id) {
    warnings.push(`the item record says id ${record.id}, the track says ${item.id}`);
  }
  const entry = {
    number: item.number,
    kind: item.kind,
    id: item.id,
    result: result || NOT_RUN,
    warnings,
    seconds: secondsOf(record.seconds),
    message: tidy(record.message),
    screenshot: record.screenshot ? hide(String(record.screenshot)) : '',
    transcript: record.transcript ? hide(String(record.transcript)) : '',
    source
  };
  if (!result) {
    entry.message =
      entry.message ||
      `the item record in items/${item.number}.json gave result ${JSON.stringify(record.result ?? null)}; treated as not run`;
  }
  return entry;
}

/** What Playwright's report for one item says: the spec titled `N: ...` and its tests. */
function reportFinding(report, number) {
  if (!report || typeof report !== 'object') return null;
  const specs = [];
  const walk = (suites) => {
    for (const suite of suites ?? []) {
      for (const spec of suite.specs ?? []) specs.push(spec);
      walk(suite.suites);
    }
  };
  walk(report.suites);
  const pattern = new RegExp(`^\\s*${number}\\s*:`);
  const mine = specs.filter((spec) => pattern.test(String(spec.title ?? '')));
  if (mine.length === 0) return { found: false, seconds: 0, checks: 0, passed: 0, skipped: 0, failed: false, message: '', why: '' };

  let seconds = 0;
  let checks = 0;
  let passed = 0;
  let skipped = 0;
  let failed = false;
  let message = '';
  let why = '';
  for (const spec of mine) {
    const tests = spec.tests ?? [];
    if (tests.length === 0) skipped += 1;
    for (const test of tests) {
      checks += 1;
      for (const annotation of test.annotations ?? []) {
        if (annotation?.type === 'skip' && annotation.description) why = String(annotation.description);
      }
      for (const result of test.results ?? []) {
        seconds += (result.duration ?? 0) / 1000;
        if (result.error?.message) message = result.error.message;
      }
      if (test.status === 'unexpected') failed = true;
      else if (test.status === 'skipped') skipped += 1;
      else passed += 1;
    }
  }
  return {
    found: true,
    seconds: round1(seconds),
    checks,
    passed,
    skipped,
    failed,
    message: tidy(message),
    why: hide(why)
  };
}

/** The result of one item that just finished: its record, or failing that its report. */
async function itemOutcome(item, reportPath, exitCode) {
  const record = await readJson(join(run.dataDir, 'items', `${item.number}.json`));
  if (record && typeof record === 'object' && !Array.isArray(record)) return fromRecord(item, record);

  const finding = reportFinding(await readJson(reportPath), item.number);
  if (!finding) {
    return { ...blankEntry(item), message: '' };
  }
  if (finding.failed) {
    return {
      ...blankEntry(item),
      result: 'failed',
      warnings: finding.skipped > 0 ? [`${finding.skipped} of ${finding.checks} checks were skipped`] : [],
      seconds: finding.seconds,
      message:
        finding.message ||
        `the Playwright test for item ${item.number} failed (Playwright exited ${exitCode}) and wrote no item record`,
      source: 'report'
    };
  }
  if (!finding.found) {
    return {
      ...blankEntry(item),
      message: `no spec titled "${item.number}: ..." was in the Playwright report for item ${item.number}`,
      source: 'report'
    };
  }
  // The spec ran and did not fail, but wrote no record: the item has no verdict of its own.
  return {
    ...blankEntry(item),
    seconds: finding.seconds,
    message:
      finding.skipped === finding.checks && finding.why
        ? finding.why
        : `the spec ${finding.passed > 0 ? 'passed' : 'ran no test'} but wrote no item record in items/${item.number}.json`,
    source: 'report'
  };
}

function entriesInOrder() {
  return run.items.map((item) => run.played.get(item.number) ?? run.known.get(item.number) ?? blankEntry(item));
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
  String(text)
    .split('\n')
    .map((line) => `${' '.repeat(spaces)}${line}`)
    .join('\n');

function resultsMarkdown({ final, code, changed, leftovers, cleanupProblem, entries }) {
  const count = (wanted) => entries.filter((each) => each.result === wanted).length;
  const lessons = run.items.filter((each) => each.kind === 'lesson').length;
  const labs = run.items.length - lessons;
  const lines = [
    `# Track run: ${run.title || run.track} (${run.track})`,
    '',
    `- Track: catalogs/tracks/${run.track}.json, ${run.items.length} items (${lessons} lessons, ${labs} labs)`,
    `- Instance: ${run.instance}`,
    `- Commit: ${run.commit.sha}${run.commit.dirty ? ' (the working tree had changes)' : ''}`,
    `- Started: ${run.started.toISOString()}`,
    `- Finished: ${final && run.finished ? run.finished.toISOString() : 'still running'}`,
    '- Server: <server>',
    ...(run.only ? [`- Only items: ${run.only.join(', ')}`] : []),
    ...(run.plan.length > 0 ? [`- Played this run: ${run.plan.map((item) => item.number).join(', ')}`] : []),
    `- Result: ${count('passed')} passed, ${count('failed')} failed, ${count('needs a look')} needs a look, ${count('not run')} not run`,
    `- Exit code: ${final ? code : 'not finished yet'}`,
    ''
  ];
  if (changed.added.length > 0 || changed.gone.length > 0) {
    lines.push("## This run's own labs on the server changed", '');
    for (const name of changed.added) lines.push(`- still on the server afterwards: ${name}`);
    for (const name of changed.gone) lines.push(`- gone afterwards: ${name}`);
    lines.push('');
  }
  if (leftovers.length > 0) {
    lines.push('## Labs this run could not remove', '');
    for (const name of leftovers) lines.push(`- ${name}`);
    lines.push('');
  }
  if (cleanupProblem) {
    lines.push('## The server could not be put back the way it was', '', cleanupProblem, '');
  }
  lines.push('## Items', '');
  for (const entry of entries) {
    lines.push(`${entry.number}. ${entry.result} — ${entry.kind} ${entry.id}, ${entry.seconds} s`);
    if (entry.warnings.length > 0) lines.push(indent(`warnings: ${entry.warnings.join('; ')}`, 4));
    if (entry.message) lines.push(indent(entry.message, 4));
    if (entry.screenshot) lines.push(indent(`screenshot: ${entry.screenshot}`, 4));
    if (entry.transcript) lines.push(indent(`transcript: ${entry.transcript}`, 4));
  }
  lines.push('');
  return lines.join('\n');
}

async function writeResults({ final, code, changed, leftovers, cleanupProblem }) {
  const entries = entriesInOrder();
  const markdown = resultsMarkdown({ final, code, changed, leftovers, cleanupProblem, entries });
  const summary = `${JSON.stringify(
    {
      issue: 438,
      track: run.track,
      track_name: run.title,
      instance: run.instance,
      port: run.port,
      commit: run.commit.sha,
      working_tree_dirty: run.commit.dirty,
      started: run.started.toISOString(),
      finished: final && run.finished ? run.finished.toISOString() : null,
      server: '<server>',
      only: run.only,
      played_this_run: run.plan.map((item) => item.number),
      exit_code: final ? code : null,
      server_difference: changed,
      labs_left_behind: leftovers,
      cleanup_problem: cleanupProblem || null,
      items: entries
    },
    null,
    2
  )}\n`;
  // Neither file may name the server, whatever a record or a message held.
  await writeFile(join(run.dataDir, 'results.md'), `${hide(markdown)}\n`, 'utf8');
  await writeFile(join(run.dataDir, 'results.json'), hide(summary), 'utf8');
}

// The grep Playwright is given for item `number`.
//
// Playwright matches --grep against the whole title path, which starts with the spec's own file
// path ("track/track.spec.ts 6: lab <id>"), so an anchored `^6:` matches nothing: the item
// number is the start of the test's title, not of that string. `(^|\s)6:` matches the title and
// not "16: ..." either, because the "6:" of " 16:" is preceded by a "1".
const grepFor = (number) => `(^|\\s)${number}:`;

// ---------------------------------------------------------------------------------------
// One item: one Playwright process

function itemEnv(item, reportPath) {
  return {
    NETOPS_TRACK_TRACK: run.track,
    NETOPS_TRACK_ITEM: String(item.number),
    NETOPS_TRACK_KIND: item.kind,
    NETOPS_TRACK_ID: item.id,
    NETOPS_TRACK_DATA: run.dataDir,
    NETOPS_TRACK_INSTANCE: run.instance,
    NETOPS_TRACK_SITE: siteUrl(),
    NETOPS_TRACK_REPORT: reportPath,
    NETOPS_TRACK_ARTIFACTS: join(run.dataDir, 'artifacts')
    // NETOPS_GNS3_SERVER comes through process.env, as it was given.
  };
}

// ---------------------------------------------------------------------------------------
// The run

async function main() {
  let options;
  try {
    options = parseArgs(process.argv.slice(2));
  } catch (error) {
    trouble(error.message);
    return CANNOT_RUN;
  }
  if (options.help) {
    say(USAGE);
    return PASSED;
  }
  if (!options.track) {
    trouble('Name a track to play: npm run test:track -- <track>   (see --help)');
    return CANNOT_RUN;
  }

  // The track file, before anything else: a bad track is the same mistake by day or by night.
  run.track = options.track;
  const trackName = `catalogs/tracks/${run.track}.json`;
  if (!TRACK_RULE.test(run.track)) {
    trouble(`There is no track file ${trackName}: a track id has lowercase letters, digits and hyphens.`);
    return CANNOT_RUN;
  }
  let track;
  let items;
  try {
    track = JSON.parse(await readFile(join(TRACKS, `${run.track}.json`), 'utf8'));
  } catch (error) {
    if (error?.code === 'ENOENT') trouble(`There is no track file ${trackName}.`);
    else trouble(`Could not read the track file ${trackName}: ${error.message}`);
    return CANNOT_RUN;
  }
  try {
    items = trackItems(track);
  } catch (error) {
    trouble(`Could not read the track file ${trackName}: ${error.message}`);
    return CANNOT_RUN;
  }
  if (items.length === 0) {
    trouble(`The track file ${trackName} lists no items to play.`);
    return CANNOT_RUN;
  }
  run.title = typeof track.name === 'string' ? track.name : '';
  run.items = items;

  if (options.only.length > 0) {
    try {
      run.only = parseOnly(options.only, items.length);
    } catch (error) {
      trouble(error.message);
      return CANNOT_RUN;
    }
  }

  const given = (process.env.NETOPS_GNS3_SERVER ?? '').trim();
  if (!given) {
    trouble('NETOPS_GNS3_SERVER is not set. Set it to the GNS3 server this run may use:');
    trouble('  NETOPS_GNS3_SERVER=http://<server> npm run test:track -- <track>');
    return CANNOT_RUN;
  }
  hideServer(given);
  const server = given.replace(/\/+$/, '');

  const early = windowProblem();
  if (early) {
    trouble(early);
    return CANNOT_RUN;
  }

  run.instance = options.instance || defaultInstance(run.track);
  run.port = options.port;
  run.dataDir = options.dataDir ? resolve(process.cwd(), options.dataDir) : join(DATA_ROOT, run.instance);

  let baseline;
  try {
    baseline = await projectList(server);
  } catch (error) {
    trouble(`Could not read the project list from the GNS3 server: ${reason(error)}`);
    return CANNOT_RUN;
  }
  const busy = baseline.filter((each) => each.name.startsWith(OWN_LABS()));
  if (busy.length > 0) {
    for (const each of busy) trouble(`The GNS3 server already has a project called ${each.name}.`);
    trouble(`Refusing to start: a lab of instance ${run.instance} (${OWN_LABS()}*) is on the server. Remove it first, or give this run another --instance.`);
    return CANNOT_RUN;
  }

  // What earlier runs of this data folder recorded; nothing is written yet.
  for (const item of items) {
    const record = await readJson(join(run.dataDir, 'items', `${item.number}.json`));
    if (record && typeof record === 'object' && !Array.isArray(record)) {
      run.known.set(item.number, fromRecord(item, record, 'earlier run'));
    }
  }
  try {
    run.plan = itemsToRun(items, Object.fromEntries(run.known), run.only);
  } catch (error) {
    trouble(error.message);
    return CANNOT_RUN;
  }
  if (run.plan.length === 0) {
    trouble(
      `Nothing to run: every item of ${run.track} already has a result in ${run.dataDir}. Play one again with --only <N>, or use another --data-dir.`
    );
    return CANNOT_RUN;
  }

  // The run starts here, so this is the first thing it writes.
  await mkdir(join(run.dataDir, 'items'), { recursive: true });
  await mkdir(join(run.dataDir, 'transcripts'), { recursive: true });
  await mkdir(join(run.dataDir, 'screenshots'), { recursive: true });
  await mkdir(join(run.dataDir, 'artifacts'), { recursive: true });

  run.started = new Date();
  run.commit = commitOf();

  // The 23:30 deadline, in New York, wherever this computer is.
  const closing = setTimeout(() => stop(`23:30 ${ZONE}`), Math.max(1_000, millisecondsUntilClosing()));

  let leftovers = [];
  let changed = { added: [], gone: [] };
  let cleanupProblem = '';
  let cleanedUp = false;

  try {
    say('Building the pages...');
    // Quiet while it works; its output is only interesting when the build fails.
    const build = command('npm', ['run', 'build'], { cwd: WEB });
    state.running = build;
    const built = await build.done;
    state.running = null;
    if (state.stopping) {
      trouble(`The run stopped before it started: ${state.stopping}.`);
      return CANNOT_RUN;
    }
    if (built !== 0) {
      trouble(`The pages did not build, so the track cannot be played (npm run build exited ${built}):`);
      trouble(indent(tail(build.output(), 40), 2));
      return CANNOT_RUN;
    }
    const late = windowProblem();
    if (late) {
      trouble(late);
      return CANNOT_RUN;
    }

    state.site = startSite(server);
    try {
      await waitForSite();
    } catch (error) {
      trouble(`The site did not start: ${reason(error)}`);
      if (!state.stopping) state.stopping = 'the site did not start';
    }

    if (!state.stopping) {
      say(`Playing ${run.plan.length} of ${run.items.length} item(s) of ${run.track} against the site on ${siteUrl()}...`);
      for (const item of run.plan) {
        if (state.stopping) break;
        const closed = windowProblem();
        if (closed) {
          trouble(closed);
          if (!state.stopping) state.stopping = `the 23:30 ${ZONE} deadline`;
          break;
        }

        const reportPath = join(run.dataDir, `report-${item.number}.json`);
        await rm(reportPath, { force: true });
        say(`\nItem ${item.number} of ${run.items.length}: ${item.kind} ${item.id}`);
        siteLog(`--- ${new Date().toISOString()} item ${item.number}: ${item.id}`);
        state.running = command(
          process.execPath,
          [PLAYWRIGHT, 'test', '--config', CONFIG, '--grep', grepFor(item.number)],
          { cwd: WEB, sink: (line) => say(line), extraEnv: itemEnv(item, reportPath) }
        );
        const exitCode = await state.running.done;
        state.running = null;

        // Read what the item left behind, record it, and keep going whatever it did.
        const entry = await itemOutcome(item, reportPath, exitCode);
        run.played.set(item.number, entry);
        await writeResults({ final: false, code: null, changed, leftovers, cleanupProblem });
        say(`Item ${item.number}: ${entry.result}${entry.message ? ` — ${entry.message.split('\n')[0]}` : ''}`);

        // The labs this item made go before the next item starts.
        try {
          leftovers = await removeOwnLabs(server, baseline);
          if (leftovers.length > 0) {
            trouble(`These labs could not be removed after item ${item.number}: ${leftovers.join(', ')}`);
          }
        } catch (error) {
          cleanupProblem = `The GNS3 server could not be put back the way it was: ${reason(error)}`;
          trouble(cleanupProblem);
        }
      }
    }

    await stopSite();

    // The final cleanup, and this run's own labs compared with the ones noted before the run.
    // Only names that start this run's prefix are compared: another run's labs, a trial's or a
    // project a person made meanwhile belong to somebody else and never turn this run into exit 2.
    cleanupProblem = '';
    try {
      leftovers = await removeOwnLabs(server, baseline);
      const after = await projectList(server);
      const before = new Set(ownProjects(baseline.map((each) => each.name), OWN_LABS()));
      const now = new Set(ownProjects(after.map((each) => each.name), OWN_LABS()));
      changed = {
        added: [...now].filter((name) => !before.has(name)).sort(),
        gone: [...before].filter((name) => !now.has(name)).sort()
      };
      if (changed.added.length > 0 || changed.gone.length > 0) {
        trouble("This run's own labs on the GNS3 server are not what they were before the run:");
        for (const name of changed.added) trouble(`  still on the server: ${name}`);
        for (const name of changed.gone) trouble(`  gone from the server: ${name}`);
      }
      cleanedUp = true;
    } catch (error) {
      cleanupProblem = `The GNS3 server could not be put back the way it was: ${reason(error)}`;
      trouble(cleanupProblem);
    }

    const entries = entriesInOrder();
    const failed = entries.filter((each) => each.result === 'failed');
    const played = run.plan.map((item) => run.played.get(item.number)).filter(Boolean);
    const nothingRan = played.every((entry) => entry.result === NOT_RUN);

    let code;
    if (state.stopping) {
      trouble(`The run stopped early: ${state.stopping}.`);
      code = CANNOT_RUN;
    } else if (cleanupProblem) {
      code = CANNOT_RUN;
    } else if (changed.added.length > 0 || changed.gone.length > 0 || leftovers.length > 0) {
      if (leftovers.length > 0) trouble(`These labs could not be removed: ${leftovers.join(', ')}`);
      code = CANNOT_RUN;
    } else if (nothingRan) {
      trouble(
        `No item ran: none of items ${run.plan.map((item) => item.number).join(', ')} left a record or a failed test (see ${run.dataDir}).`
      );
      code = CANNOT_RUN;
    } else if (failed.length > 0) {
      code = FAILED;
    } else {
      code = PASSED;
    }

    run.finished = new Date();
    await writeResults({ final: true, code, changed, leftovers, cleanupProblem });

    for (const entry of failed) {
      trouble(`Item ${entry.number} failed: ${entry.kind} ${entry.id}`);
    }
    const count = (wanted) => entries.filter((each) => each.result === wanted).length;
    say(
      `\nTrack ${run.track}: ${count('passed')} passed, ${count('failed')} failed, ${count('needs a look')} needs a look, ${count('not run')} not run.`
    );
    say(`Exit ${code}. Results: ${join(run.dataDir, 'results.md')}`);
    return code;
  } finally {
    clearTimeout(closing);
    await stopSite();
    if (!cleanedUp) {
      // Only reached when the run threw: still leave the server as it was found.
      try {
        await removeOwnLabs(server, baseline);
      } catch {
        // The run is already failing; nothing better to do here.
      }
    }
  }
}

process.exitCode = await main();
