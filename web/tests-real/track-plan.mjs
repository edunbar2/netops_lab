// The track runner's decisions (issue #438): which items a track holds, the way a lab is
// played, and which items a run still has to do.
//
// Nothing here opens a browser, contacts a server or touches the file system. Every function
// takes what it needs as an argument and returns a plain value, so the ordering, mode and
// resume logic can be tested with `node --test` and no server (track-plan.test.mjs).

/** A result a finished item can have. Any of these counts as done when a run resumes. */
export const TERMINAL_RESULTS = ['passed', 'failed', 'needs a look'];

/** The result of an item that has not been played yet, and so is played again on resume. */
export const NOT_RUN = 'not run';

/** The ways a lab can be played, in order of precedence (see labMode). */
export const LAB_MODES = ['walkthrough', 'checks', 'questions', 'needs-a-look'];

/**
 * The items of a track, in the order a learner meets them.
 *
 * Reads `modules[].items` module by module and item by item; `extra_practice` and anything
 * else outside `modules[].items` is left out. An item is either `{lesson: "<id>"}` or
 * `{lab: "<id>"}`, and anything else throws.
 *
 * @param {object} track the parsed catalogs/tracks/<track>.json
 * @returns {{number: number, kind: 'lesson' | 'lab', id: string}[]} number 1..N in reading order
 */
export function trackItems(track) {
  if (!track || typeof track !== 'object' || Array.isArray(track)) {
    throw new Error('A track is an object with a modules list.');
  }
  const modules = track.modules;
  if (!Array.isArray(modules)) {
    throw new Error(`The track ${track.name ? `"${track.name}"` : 'given'} has no modules list.`);
  }
  const items = [];
  modules.forEach((module, moduleIndex) => {
    const where = `module ${moduleIndex + 1}${module?.title ? ` ("${module.title}")` : ''}`;
    const listed = module?.items;
    if (listed === undefined) return; // a module that lists no items holds nothing to play
    if (!Array.isArray(listed)) throw new Error(`${where}: its items are not a list.`);
    listed.forEach((item, itemIndex) => {
      const at = `Track ${where}, item ${itemIndex + 1}`;
      const lesson = typeof item?.lesson === 'string' ? item.lesson.trim() : '';
      const lab = typeof item?.lab === 'string' ? item.lab.trim() : '';
      if (lesson && lab) {
        throw new Error(`${at} is both a lesson (${lesson}) and a lab (${lab}): an item is one or the other.`);
      }
      if (!lesson && !lab) {
        throw new Error(`${at} is neither a lesson nor a lab: ${JSON.stringify(item)}`);
      }
      items.push({ number: items.length + 1, kind: lesson ? 'lesson' : 'lab', id: lesson || lab });
    });
  });
  return items;
}

/**
 * The way a lab is played, from the files the lab has.
 *
 * A walkthrough beats a check, a check beats questions, and a lab with none of the three is
 * one a person has to look at. A value other than a boolean is read as truthy or falsy.
 *
 * @param {{walkthrough?: boolean, checks?: boolean, questions?: boolean}} files
 * @returns {'walkthrough' | 'checks' | 'questions' | 'needs-a-look'}
 */
export function labMode(files) {
  const have = files ?? {};
  if (have.walkthrough) return 'walkthrough';
  if (have.checks) return 'checks';
  if (have.questions) return 'questions';
  return 'needs-a-look';
}

/**
 * What finishes a walkthrough lab once its steps are done: its `checks.json` when it has one,
 * its `questions.md` when it has questions instead, and a person looking at its screen when it
 * has neither. Checks beat questions, as in labMode.
 *
 * @param {{walkthrough?: boolean, checks?: boolean, questions?: boolean}} files
 * @returns {'checks' | 'questions' | 'needs-a-look'}
 */
export function walkthroughOutcome(files) {
  const have = files ?? {};
  if (have.checks) return 'checks';
  if (have.questions) return 'questions';
  return 'needs-a-look';
}

/**
 * What finishes a lab — its checks, its questions, or a person looking at its screen.
 *
 * `mode` is what labMode returns. A lab played by its checks, its questions or a person is
 * finished by that same thing; a walkthrough lab is finished by what follows its steps
 * (walkthroughOutcome). This is the one decision both the spec's switch and the walkthrough
 * lab read, so a walkthrough lab with no checks.json and no questions.md is recorded
 * `needs a look` and is not counted done by the track.
 *
 * @param {'walkthrough' | 'checks' | 'questions' | 'needs-a-look'} mode from labMode
 * @param {{walkthrough?: boolean, checks?: boolean, questions?: boolean}} files
 * @returns {'checks' | 'questions' | 'needs-a-look'}
 */
export function labOutcome(mode, files) {
  if (!LAB_MODES.includes(mode)) {
    throw new Error(`${JSON.stringify(mode)} is not a lab mode (${LAB_MODES.join(', ')}).`);
  }
  return mode === 'walkthrough' ? walkthroughOutcome(files) : mode;
}

// ---------------------------------------------------------------------------------------
// The ASAv rule: never two ASAv labs at once (the lab's GNS3 server runs one at a time)

/**
 * The nodes of a topology that are an ASAv firewall.
 *
 * A topology (`catalogs/topologies/<name>.json`) lists its nodes by name under `nodes`, each
 * with the `template` it is built from; `catalogs/device_templates.json` names the templates.
 * A node is an ASAv when its template's key is `asav` or its template's name says ASAv.
 *
 * @param {unknown} topology the parsed topology
 * @param {unknown} templates the parsed catalogs/device_templates.json
 * @returns {string[]} the ASAv nodes' names, in the order the topology lists them
 */
export function asavDevices(topology, templates) {
  const nodes = topology && typeof topology === 'object' ? topology.nodes : null;
  if (!nodes || typeof nodes !== 'object') return [];
  const listed = Array.isArray(nodes)
    ? nodes.map((node, index) => [String(node?.name ?? index), node])
    : Object.entries(nodes);
  const names = [];
  for (const [name, node] of listed) {
    const key = String(node?.template ?? '').trim();
    if (!key) continue;
    const named = templates && typeof templates === 'object' ? templates[key]?.name : '';
    if (key.toLowerCase() === 'asav' || (typeof named === 'string' && /asav/i.test(named))) {
      names.push(name);
    }
  }
  return names;
}

/**
 * Whether a lab's topology holds an ASAv — the firewall only one lab at a time may use.
 *
 * @param {unknown} topology the parsed topology
 * @param {unknown} templates the parsed catalogs/device_templates.json
 */
export function isAsavLab(topology, templates) {
  return asavDevices(topology, templates).length > 0;
}

/** Does this project name carry the lab id, as a whole run of underscore-separated words? */
function carriesLab(name, labId) {
  return name === labId || name.endsWith(`_${labId}`) || name.includes(`_${labId}_`);
}

/**
 * The projects on the GNS3 server that are an ASAv lab someone else has open.
 *
 * `names` is the server's project list (GET /v2/projects). This run's own prefix is left out —
 * this runner plays one item at a time, so its own processes are not a wait. What is left is
 * every name that carries a lab id from `asavLabs` (the ids of the catalog's ASAv labs), so a
 * project named `NetOpsLabs_browser_senk_asav_inside_outside_nat_1234abcd`,
 * `NetOpsLabsTrack_...` or `NetOpsLabsTrial_x_senk_asav_inside_outside_nat` all count.
 *
 * @param {string[]} names the server's project names
 * @param {string} ownPrefix the start of every name this run makes (NetOpsLabs_<instance>_)
 * @param {string[]} asavLabs the ids of the catalog's ASAv labs
 * @returns {string[]} the names that are an ASAv lab this run did not make
 */
export function otherAsavProjects(names, ownPrefix, asavLabs) {
  const own = typeof ownPrefix === 'string' ? ownPrefix : '';
  const labs = (asavLabs ?? []).filter((each) => typeof each === 'string' && each.trim()).map((each) => each.trim());
  const list = Array.isArray(names) ? names : [];
  return list.filter((name) => {
    if (typeof name !== 'string' || !name) return false;
    // An empty prefix matches nothing, so every ASAv project counts as someone else's: waiting
    // is the safe side of this rule.
    if (own && name.startsWith(own)) return false;
    return labs.some((lab) => carriesLab(name, lab));
  });
}

/**
 * The projects on the GNS3 server that belong to one run: those whose name starts its prefix.
 *
 * `names` is the server's project list (GET /v2/projects); `prefix` is the start of every name
 * the run makes, `NetOpsLabs_<instance>_` — with the trailing underscore, so `NetOpsLabs_track_`
 * does not take `NetOpsLabs_track-rhel9_...`. Everything else is someone else's and is left out:
 * another instance's labs, `NetOpsLabs_browser_*` (`npm run test:real`), `NetOpsLabsTrial_*` and
 * any project a person made by hand. An empty prefix matches nothing, so a run that names no
 * prefix never takes a project for its own.
 *
 * @param {string[]} names the server's project names
 * @param {string} prefix the start of every name this run makes (NetOpsLabs_<instance>_)
 * @returns {string[]} the names that start with the prefix, in the order given
 */
export function ownProjects(names, prefix) {
  const start = typeof prefix === 'string' ? prefix : '';
  if (!start) return [];
  const list = Array.isArray(names) ? names : [];
  return list.filter((name) => typeof name === 'string' && name.startsWith(start));
}

/**
 * The `--only` value: `"4,5,6"` or `["4", "5"]` -> the sorted, unique item numbers it names.
 *
 * Throws on anything that is not an item number of a track with `total` items, naming the
 * value that was wrong.
 *
 * @param {string | (string | number)[]} value
 * @param {number} total how many items the track has (numbers 1..total)
 * @returns {number[]} sorted ascending, no duplicates
 */
export function parseOnly(value, total) {
  if (!Number.isInteger(total) || total < 1) {
    throw new Error(`--only needs the number of items in the track (1 or more), not ${JSON.stringify(total)}.`);
  }
  const parts = Array.isArray(value) ? value : typeof value === 'string' ? value.split(',') : null;
  if (parts === null) {
    throw new Error(`--only takes item numbers such as "4,5,6", not ${JSON.stringify(value)}.`);
  }
  const numbers = [];
  for (const part of parts) {
    const text = String(part ?? '').trim();
    if (!/^[0-9]+$/.test(text)) {
      throw new Error(`--only: "${text}" is not an item number. Give numbers such as "4,5,6".`);
    }
    const number = Number(text);
    if (number < 1 || number > total) {
      throw new Error(`--only: item ${number} is not in this track: it has items 1 to ${total}.`);
    }
    if (!numbers.includes(number)) numbers.push(number);
  }
  if (numbers.length === 0) throw new Error('--only needs at least one item number, such as "4,5,6".');
  return numbers.sort((a, b) => a - b);
}

/**
 * The items to play now, in track order.
 *
 * `only` given (not undefined and not null): exactly those items, whatever `records` say, so
 * named items can be played again. Otherwise every item whose recorded result is missing or
 * `'not run'`: a recorded `passed`, `failed` or `needs a look` counts as done, which is what
 * makes a stopped run continue at the next item with the same data folder.
 *
 * `records` may be a list of `{item, result}` (what a results file holds), a list indexed by
 * item number (entry 0 is item 1), a Map or a plain object keyed by item number; each entry
 * is either a result string or an object with a `result`.
 *
 * @param {{number: number, kind: string, id: string}[]} items from trackItems
 * @param {unknown} records the recorded results so far
 * @param {string | (string | number)[] | null} [only] the item numbers to play again
 * @returns {object[]} the items to play, in track order
 */
export function itemsToRun(items, records, only) {
  if (!Array.isArray(items)) throw new Error("itemsToRun needs the track's items list.");
  if (only !== undefined && only !== null) {
    const wanted = parseOnly(only, items.length);
    return items.filter((item) => wanted.includes(item.number));
  }
  const recorded = recordLookup(records);
  return items.filter((item) => !TERMINAL_RESULTS.includes(resultOf(recorded(item.number))));
}

// ---------------------------------------------------------------------------------------
// Reading the recorded results

function recordLookup(records) {
  if (records === null || records === undefined) return () => undefined;
  if (Array.isArray(records)) {
    const named = records.filter((record) => record && typeof record === 'object' && (record.item !== undefined || record.number !== undefined));
    if (named.length > 0) {
      const byItem = new Map();
      for (const record of named) {
        const key = Number(record.item ?? record.number);
        if (Number.isInteger(key)) byItem.set(key, record);
      }
      return (number) => byItem.get(number);
    }
    return (number) => records[number - 1];
  }
  if (records instanceof Map) return (number) => records.get(number) ?? records.get(String(number));
  if (typeof records === 'object') return (number) => records[number] ?? records[String(number)];
  throw new Error('The recorded results are a list of {item, result}, a list by item number, or an object keyed by item number.');
}

function resultOf(record) {
  const value = record && typeof record === 'object' ? record.result : record;
  return typeof value === 'string' ? value.trim().toLowerCase() : '';
}

// ---------------------------------------------------------------------------------------
// When a console has finished with a command: the decide-if-done decision (issue #438)

// A shell prompt as the whole of a line: `[cloud-user@localhost ~]$`, `/ #`, `R1#`, `VPCS>`.
const PROMPT = String.raw`(?:[\w.-]+(?:\([^()]*\))?[>#]|(?:\[[^\]]+\]|[\w.@:~/+-]+ ?)[#$])`;

/** A prompt as the whole of a line. */
export const terminalPrompt = new RegExp(`^${PROMPT}$`);

/** The same prompt at the start of a line, with whatever a background job printed after it. */
const promptLine = new RegExp(`^${PROMPT}`);

// iputils and BusyBox use these forms; a portable `host` can also resolve to VPCS.
export const linuxPing = /(?:^PING .*\b(?:bytes of data|data bytes)\b|\bbytes from .*\bicmp_seq[= ])/m;

/**
 * Whether a console has finished with the last command sent to it.
 *
 * `text` is what the console printed from the mark taken before the command was sent; `echo` is
 * the last command's echo tail with its spaces removed (`kill %1` -> `kill%1`), which must be on
 * the console before the wait can end. The prompt that came before the click, or between two
 * commands, is not this command's, so the echo is looked for first and the prompt only counts
 * when it comes after it.
 *
 * The answer is one of:
 *
 * - `'no echo'`  the command's echo is not in the text at all: it has not been typed yet;
 * - `'running'`  the echo is there but no prompt came after it: the command is still going;
 * - `'ping'`     (`mayPing` only) the command left a Linux ping printing: the wait ends here;
 * - `'done'`     the shell's prompt came back after the echo.
 *
 * A prompt counts when it starts a line at or after the end of the echo, and it counts even when
 * something was printed on the same line after it. BusyBox's shell writes a background job's
 * last words after the prompt: `kill %1` ends the `nc ... &` job of the rsyslog lab and the
 * console's last line reads `/ # punt!`. The shell only writes its prompt when it is ready for
 * the next command, so anything after that prompt is a job's output, never the command's own —
 * a command that is still running has not returned the prompt, and is `'running'`. Output the
 * command itself printed *before* the prompt (a line that merely starts like a prompt, say a
 * `R1# ...` line in a captured config) is not enough on its own: the prompt has to come after
 * the echo.
 *
 * @param {string} text the console's text since the mark
 * @param {string} echo the last command's echo tail, spaces removed (helpers.ts terminalDone)
 * @param {boolean} [mayPing] whether this command may leave a Linux ping running
 * @returns {'done' | 'ping' | 'running' | 'no echo'}
 */
export function consoleDone(text, echo, mayPing = false) {
  const shown = typeof text === 'string' ? text : '';
  const tail = String(echo ?? '').replace(/\s/g, '');
  const flat = shown.replace(/\s/g, '');
  const lines = shown.trimEnd().split('\n');

  // An empty echo (`echo` is the last command's tail; a command of only spaces has none) is
  // nothing to look for, so the only prompt that can be trusted is the whole of the last line.
  if (!tail) {
    if (terminalPrompt.test(lines.at(-1)?.trim() ?? '')) return 'done';
    return mayPing && linuxPing.test(shown) ? 'ping' : 'running';
  }
  if (!flat.includes(tail)) return 'no echo';

  // Where the echo ended, in text with all its whitespace removed, so a long echo that wraps
  // across lines still counts.
  const echoEnd = flat.lastIndexOf(tail) + tail.length;

  let offset = 0;
  for (const line of lines) {
    const start = offset;
    offset += line.replace(/\s/g, '').length;
    if (start < echoEnd) continue; // the prompt of the line the command was typed on
    if (promptLine.test(line.trimStart())) return 'done';
  }
  if (mayPing && linuxPing.test(shown)) return 'ping';
  return 'running';
}
