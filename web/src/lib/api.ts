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
}
export interface Place {
  track: string;
  track_name: string;
  module: string;
  next: Item | null;
}
export interface TrackSummary {
  id: string;
  name: string;
  summary: string;
  color: string;
  leads_to: string[];
  has_path: boolean;
  lab_count: number;
  labs_done: number;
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
  items: PathItem[];
}
export interface Track extends Omit<TrackSummary, 'leads_to'> {
  introduction: string;
  leads_to: { id: string; name: string }[];
  modules: Module[];
  extra_practice: Item[];
}
export interface Question {
  question: string;
  answers: string[];
  right_answer: number;
  explanation: string;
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
  rewritten: boolean;
  teaches: string;
  outcomes: string[];
  lesson: Item | null;
  notes: string[];
  diagram: Diagram;
}
export type Mode = 'guided' | 'challenge';
export type DeviceState = 'waiting' | 'creating' | 'starting' | 'configuring' | 'ready' | 'problem';
export interface Step {
  title: string;
  instructions: string;
  command_groups: { devices: string[]; commands: string[] }[];
  see: string;
  why: string;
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

export const finishLesson = (id: string) => request<void>(fetch, 'POST', `lessons/${id}/finish`);
export const startLab = (lab: string, mode: Mode) =>
  request<Session>(fetch, 'POST', 'sessions', { lab_id: lab, mode });
export const readSession = (id: string) => request<Session>(fetch, 'GET', `sessions/${id}`);
export const changeSession = (
  id: string,
  change: { mode?: Mode; step?: number; hints_shown?: number; notes?: string }
) => request<Session>(fetch, 'PATCH', `sessions/${id}`, change);
export const finishLab = (id: string, notes: string, completed: boolean) =>
  request<Session>(fetch, 'POST', `sessions/${id}/finish`, { notes, completed });

/** The track page with only the labs that have steps for Guided mode. */
export const guidedLabsAddress = (track: string) => `/tracks/${track}?show=guided#labs`;
export const discardLab = (id: string) => request<void>(fetch, 'POST', `sessions/${id}/discard`);

export const itemAddress = (item: Item) => `/${item.kind}s/${item.id}`;
export const messageOf = (error: unknown) => (error instanceof Error ? error.message : String(error));
