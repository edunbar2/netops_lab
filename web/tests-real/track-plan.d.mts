// Types for tests-real/track-plan.mjs, for the specs written in TypeScript: web/tsconfig.json
// includes tests-real/**/*.ts with strict: true. The module itself stays plain JavaScript so
// `node --test tests-real/track-plan.test.mjs` runs it with no build step.

export type TrackItemKind = 'lesson' | 'lab';

/** One item of a track, numbered as trackItems() numbers them: 1 up, in reading order. */
export type TrackItem = { number: number; kind: TrackItemKind; id: string };

/** Which files a lab has under catalogs/labs/<id>/: together they decide how it is played. */
export type LabFiles = { walkthrough?: boolean; checks?: boolean; questions?: boolean };

/** The ways a lab can be played, in order of precedence (see labMode). */
export type LabMode = 'walkthrough' | 'checks' | 'questions' | 'needs-a-look';

/** What finishes a lab: its checks, its questions, or a person looking at its screen. */
export type LabOutcome = 'checks' | 'questions' | 'needs-a-look';

/** A result a finished item can have. Any of these counts as done when a run resumes. */
export const TERMINAL_RESULTS: string[];
/** The result of an item that has not been played yet, and so is played again on resume. */
export const NOT_RUN: 'not run';
/** The ways a lab can be played, in order of precedence (see labMode). */
export const LAB_MODES: LabMode[];

/** The items of a track, in the order a learner meets them. Throws on a malformed track. */
export function trackItems(track: unknown): TrackItem[];
/** The way a lab is played, from the files the lab has. */
export function labMode(files: LabFiles | null | undefined): LabMode;
/**
 * What finishes a walkthrough lab once its steps are done: its checks.json when it has one, its
 * questions.md when it has questions instead, and a person looking at its screen otherwise.
 */
export function walkthroughOutcome(files: LabFiles | null | undefined): LabOutcome;
/**
 * What finishes a lab: the mode itself for a checks, questions or needs-a-look lab, and
 * walkthroughOutcome(files) for a walkthrough lab.
 */
export function labOutcome(mode: LabMode, files: LabFiles | null | undefined): LabOutcome;
/**
 * The server's project names that belong to one run: those that start with its prefix
 * (`NetOpsLabs_<instance>_`, the trailing underscore included). An empty prefix matches nothing.
 */
export function ownProjects(names: string[], prefix: string): string[];

/** The `--only` value: `"4,5,6"` or `["4", "5"]` -> the sorted, unique item numbers it names. */
export function parseOnly(value: string | (string | number)[], total: number): number[];
/** The items to play now, in track order. */
export function itemsToRun(
  items: TrackItem[],
  records: unknown,
  only?: string | (string | number)[] | null
): TrackItem[];

/** The nodes of a topology that are an ASAv firewall, by name. */
export function asavDevices(topology: unknown, templates: unknown): string[];
/** Whether a lab's topology holds an ASAv. */
export function isAsavLab(topology: unknown, templates: unknown): boolean;
/**
 * The server's open projects that are an ASAv lab someone else has: not this run's own prefix,
 * and the name carries an id from `asavLabs`.
 */
export function otherAsavProjects(names: string[], ownPrefix: string, asavLabs: string[]): string[];

/** When a console has finished with the last command sent to it (see consoleDone). */
export type ConsoleDone = 'done' | 'ping' | 'running' | 'no echo';

/** A shell prompt as the whole of a line: `[cloud-user@localhost ~]$`, `/ #`, `R1#`, `VPCS>`. */
export const terminalPrompt: RegExp;
/** The output of a Linux ping still running: iputils' and BusyBox's forms. */
export const linuxPing: RegExp;
/**
 * Whether a console has finished with the last command sent to it: `'done'` when the prompt came
 * back after the command's echo (even with a background job's late output after it, `/ # punt!`),
 * `'running'` when the echo is there and no prompt came after it, `'ping'` when `mayPing` and a
 * Linux ping is still printing, `'no echo'` when the command has not been typed yet.
 */
export function consoleDone(text: string, echo: string, mayPing?: boolean): ConsoleDone;
