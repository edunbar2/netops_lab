/** What the Python service sends. See netops_labs/learning/student_view.py. */

export interface Item {
  kind: 'lab' | 'lesson';
  id: string;
  title: string;
  topic: string;
  minutes: number;
  /** A lab with written steps for Guided mode. */
  guided: boolean;
}
export interface PathItem extends Item {
  done: boolean;
  /** A lab that was taken and finished without being solved. */
  tried: boolean;
}
/** What to do next on a track. */
export interface Suggestion extends Item {
  /** Empty for extra practice. */
  module: string;
  /** Start: nothing is done yet. Retry: a lab that was not solved. Skipped: from earlier in the path.
   *  Extra: the path is done, and this is from its extra practice. The others follow a skill check.
   *  Placed: the first thing to do in the module it suggests. Practice: extra practice, while modules
   *  the learner knew are still open. Known: something from such a module. */
  reason: 'start' | 'placed' | 'next' | 'retry' | 'skipped' | 'practice' | 'extra' | 'known';
}
export interface Place {
  track: string;
  track_name: string;
  module: string;
  /** What to do after this. Null when nothing else is left on the track. */
  next: Suggestion | null;
}
export interface TrackSummary {
  id: string;
  name: string;
  summary: string;
  color: string;
  leads_to: string[];
  has_path: boolean;
  /** The learner has joined this track. */
  mine: boolean;
  lab_count: number;
  labs_done: number;
}
export interface ModuleProgress {
  title: string;
  /** Labs and lessons together. */
  count: number;
  done: number;
}
export interface TrackProgress {
  lesson_count: number;
  lessons_done: number;
  minutes_left: number;
  module_progress: ModuleProgress[];
  /** Null when the path and its extra practice are done. */
  next: Suggestion | null;
  /** The tracks with a path that this one prepares for. */
  leads_to: { id: string; name: string }[];
}
/** A joined track, with where the learner left off in it. */
export interface MyTrack extends Omit<TrackSummary, 'leads_to'>, TrackProgress {
  last: Item | null;
  /** The labs of this track that are running, as session ids. */
  running: string[];
}
export interface Status {
  instance: string;
  build: string;
  /** Null when the site has no backup folder. */
  backups: { last: string | null; working: boolean } | null;
}
export interface Module {
  title: string;
  goal: string;
  /** The skill check says that the learner knows this already. */
  known: boolean;
  items: PathItem[];
}
export interface Track extends Omit<TrackSummary, 'leads_to'>, TrackProgress {
  introduction: string;
  /** Null when the track has no skill check. */
  skill_check: SkillCheckSummary | null;
  modules: Module[];
  extra_practice: PathItem[];
}
export interface Question {
  question: string;
  answers: string[];
  right_answer: number;
  explanation: string;
}
export interface SkillCheckSummary {
  question_count: number;
  minutes: number;
  /** There is a result, which the suggestions follow. */
  taken: boolean;
}
/** Questions that suggest where in a track to start. The right answers come with the result. */
export interface SkillCheck extends SkillCheckSummary {
  track_name: string;
  title: string;
  introduction: string;
  questions: (Pick<Question, 'question' | 'answers'> & { module: string })[];
}
export interface ModuleResult {
  title: string;
  count: number;
  answered: number;
  right: number;
  known: boolean;
}
export interface SkillCheckResult {
  modules: ModuleResult[];
  /** The module to start with. Empty when the learner knows all of them. */
  start: string;
  next: Suggestion | null;
  leads_to: { id: string; name: string }[];
  questions: (Question & { chosen: number | null })[];
}
/** A lab's questions, without the answer key or explanations. */
export interface LabQuestions {
  title: string;
  introduction: string;
  questions: Pick<Question, 'question' | 'answers'>[];
}
export interface LabQuestionsResult {
  questions: (LabQuestions['questions'][number] & {
    chosen: number | null;
    right: boolean;
    explanation: string | null;
  })[];
  all_right: boolean;
}
export interface Lesson {
  id: string;
  title: string;
  minutes: number;
  text: string;
  questions: Question[];
  place: Place | null;
}
export interface Device {
  name: string;
  x: number;
  y: number;
  kind: string;
  console: string;
  /** Whether its settings can be saved, to go back to them later. */
  checkpoints: boolean;
}
export interface Link {
  a: string;
  a_port: string;
  b: string;
  b_port: string;
}
export interface Diagram {
  devices: Device[];
  links: Link[];
}
export interface Lab extends Item {
  place: Place | null;
  situation: string;
  /** What a build or skill-check lab asks for. */
  requirements: string[];
  rewritten: boolean;
  teaches: string;
  outcomes: string[];
  lesson: Item | null;
  notes: string[];
  diagram: Diagram;
  /** Whether "Check my work" can tell if this lab is solved. */
  checked: boolean;
  /** "Check my work" asks questions instead of checking devices. */
  questions: boolean;
}
export type Difficulty = 'intro' | 'easy' | 'medium' | 'hard';
export type LabType = 'troubleshooting' | 'build' | 'interpretation' | 'skill-check' | 'hardening';

/** One line of GET /api/search. It holds only what the site already shows: never the topic, the
 *  tags, the situation, the hints, the steps or anything about the fault. */
export interface SearchResult {
  kind: 'lab';
  id: string;
  title: string;
  minutes: number;
  /** A lab with written steps for Guided mode. */
  guided: boolean;
  difficulty: Difficulty;
  type: LabType;
  done: boolean;
  /** The id of the track it sits on, or null when it is not on a track path. */
  track: string | null;
  /** The title of its module on that track. */
  module: string | null;
}

/** What /search asks for. An empty word, difficulty or type, and a false guided, are left out. */
export interface LabFilters {
  q: string;
  difficulty: Difficulty | '';
  type: LabType | '';
  /** True asks only for labs that have written steps. */
  guided: boolean;
}

export const DIFFICULTY_CHOICES: { value: Difficulty; label: string }[] = [
  { value: 'intro', label: 'Intro' },
  { value: 'easy', label: 'Easy' },
  { value: 'medium', label: 'Medium' },
  { value: 'hard', label: 'Hard' }
];
export const TYPE_CHOICES: { value: LabType; label: string }[] = [
  { value: 'troubleshooting', label: 'Troubleshooting' },
  { value: 'build', label: 'Build' },
  { value: 'interpretation', label: 'Interpretation' },
  { value: 'skill-check', label: 'Skill check' },
  { value: 'hardening', label: 'Hardening' }
];

export type Mode = 'guided' | 'challenge';
export type DeviceState = 'waiting' | 'creating' | 'starting' | 'configuring' | 'ready' | 'problem';
export interface CommandGroup {
  devices: string[];
  commands: string[];
}

export interface Step {
  title: string;
  instructions: string;
  command_groups: CommandGroup[];
  /** The configuration the step asks for. Closed until the learner opens it. */
  solution?: { why: string; command_groups: CommandGroup[] };
  how: string;
  see: string;
  why: string;
}
/** What "Check my work" found out. It never holds what was asked, or for what answer. */
export interface WorkCheck {
  /** Settling: nothing is left to repair, but this lab needs time. Unclear: a device could not be asked. */
  state: 'running' | 'solved' | 'failed' | 'settling' | 'unclear';
  at: string | null;
  results: { title: string; state: 'waiting' | 'asking' | 'works' | 'fails' | 'unknown'; note: string }[];
  /** While it runs: how long the network still gets after the last change. */
  settling_seconds: number;
  minutes_left: number;
  /** `step` is the step to go back to in Guided mode, counted from 0. */
  /** `not_read` says which devices could not be compared for the hint, and what to do about it. */
  hint: { text: string; level: number; last_level: number; step: number | null; not_read: string[] } | null;
}
/** Saved settings of one device. The settings themselves stay in the service. */
export interface Checkpoint {
  id: string;
  device: string;
  name: string;
  saved_at: string;
}
export interface Session {
  id: string;
  status: 'building' | 'ready' | 'failed' | 'removed';
  mode: Mode;
  step: number;
  step_count: number;
  notes: string;
  completed: boolean;
  problems: string[];
  device_states: Record<string, DeviceState>;
  /** In Challenge mode, the parts that give the topic away are missing. */
  lab: Omit<Lab, 'topic' | 'teaches' | 'outcomes' | 'lesson'> & Partial<Pick<Lab, 'topic' | 'teaches' | 'lesson'>>;
  goals: string[];
  hints: string[];
  hint_count: number;
  steps: Step[];
  /** Null before the first check. */
  check: WorkCheck | null;
  /** Newest first. */
  checkpoints: Checkpoint[];
}

export class ServiceError extends Error {
  constructor(
    message: string,
    readonly status: number
  ) {
    super(message);
  }
}

type Fetch = typeof fetch;

async function request<T>(fetch: Fetch, method: string, path: string, body?: unknown): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`/api/${path}`, {
      method,
      headers: body === undefined ? {} : { 'content-type': 'application/json' },
      body: body === undefined ? undefined : JSON.stringify(body)
    });
  } catch {
    throw new ServiceError('NetOps Labs is not answering. Check that it is still running.', 503);
  }
  if (!response.ok) {
    const answer = await response.json().catch(() => null);
    const detail = typeof answer?.detail === 'string' ? answer.detail : `Something went wrong (${response.status}).`;
    throw new ServiceError(detail, response.status);
  }
  return response.status === 204 ? (undefined as T) : response.json();
}

/** Pages pass in the fetch function that SvelteKit gives them. */
export const read = <T>(fetch: Fetch, path: string) => request<T>(fetch, 'GET', path);

const searchQuery = (filters: LabFilters) => {
  const params = new URLSearchParams();
  const words = filters.q.trim();
  if (words) params.set('q', words);
  if (filters.difficulty) params.set('difficulty', filters.difficulty);
  if (filters.type) params.set('type', filters.type);
  if (filters.guided) params.set('guided', 'yes');
  return params.toString();
};

/** The address of the search page, which keeps the words and the filters so reload and Back work. */
export const searchAddress = (filters: LabFilters) => {
  const query = searchQuery(filters);
  return query ? `/search?${query}` : '/search';
};

export const searchLabs = (fetch: Fetch, filters: LabFilters) => {
  const query = searchQuery(filters);
  return read<SearchResult[]>(fetch, query ? `search?${query}` : 'search');
};

/** What the address asks for. Words the site no longer knows are left out, as the track page does. */
export const labFilters = (params: URLSearchParams): LabFilters => {
  const read = (name: string) => (params.get(name) ?? '').trim();
  const difficulty = read('difficulty');
  const type = read('type');
  return {
    q: read('q'),
    difficulty: DIFFICULTY_CHOICES.find((choice) => choice.value === difficulty)?.value ?? '',
    type: TYPE_CHOICES.find((choice) => choice.value === type)?.value ?? '',
    guided: ['yes', 'true', 'on', '1'].includes(read('guided').toLowerCase())
  };
};

export const finishLesson = (id: string) => request<void>(fetch, 'POST', `lessons/${id}/finish`);
export const joinTrack = (id: string) => request<void>(fetch, 'PUT', `my-tracks/${id}`);
export const leaveTrack = (id: string) => request<void>(fetch, 'DELETE', `my-tracks/${id}`);
export const useTrack = (id: string) => request<void>(fetch, 'POST', `my-tracks/${id}/used`);
/** Each answer is its position, or null for "I'm not sure". */
export const takeSkillCheck = (track: string, answers: (number | null)[]) =>
  request<SkillCheckResult>(fetch, 'POST', `tracks/${track}/skill-check`, { answers });
export const forgetSkillCheck = (track: string) => request<void>(fetch, 'DELETE', `tracks/${track}/skill-check`);
export const startLab = (lab: string, mode: Mode) =>
  request<Session>(fetch, 'POST', 'sessions', { lab_id: lab, mode });
export const readSession = (id: string) => request<Session>(fetch, 'GET', `sessions/${id}`);
export const changeSession = (
  id: string,
  change: { mode?: Mode; step?: number; hints_shown?: number; notes?: string }
) => request<Session>(fetch, 'PATCH', `sessions/${id}`, change);
export const checkWork = (id: string) => request<Session>(fetch, 'POST', `sessions/${id}/check`);
export const labQuestions = (id: string) => request<LabQuestions>(fetch, 'GET', `sessions/${id}/questions`);
export const answerLabQuestions = (id: string, answers: (number | null)[]) =>
  request<LabQuestionsResult>(fetch, 'POST', `sessions/${id}/questions`, { answers });
export const finishLab = (id: string, notes: string, completed: boolean) =>
  request<Session>(fetch, 'POST', `sessions/${id}/finish`, { notes, completed });

/** The track page with only the labs that have steps for Guided mode. */
export const guidedLabsAddress = (track: string) => `/tracks/${track}?show=guided#labs`;
/** Start the whole lab over, or with a device name, only that device. */
export const resetLab = (id: string, device?: string) =>
  request<Session>(fetch, 'POST', `sessions/${id}/reset`, { device: device ?? null });
export const saveCheckpoint = (id: string, device: string, name: string) =>
  request<Session>(fetch, 'POST', `sessions/${id}/checkpoints`, { device, name });
/** Only the device of the checkpoint goes back. The others keep running. */
export const putBack = (id: string, checkpoint: string) =>
  request<Session>(fetch, 'POST', `sessions/${id}/checkpoints/${checkpoint}/put-back`);
export const discardLab = (id: string) => request<void>(fetch, 'POST', `sessions/${id}/discard`);

export const itemAddress = (item: Item) => `/${item.kind}s/${item.id}`;
export const messageOf = (error: unknown) => (error instanceof Error ? error.message : String(error));
