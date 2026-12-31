import type { Page } from '@playwright/test';

/**
 * The helpers the real-server specs share. Nothing here talks to the site on its own: the
 * runner (`tests-real/run.mjs`) builds the pages, starts the site on port 8602 and stops it.
 */

/**
 * The GNS3 server the run may use. There is no default: the address comes from
 * NETOPS_GNS3_SERVER, the same variable the runner reads before it starts the site.
 */
export function server(): string {
  const address = process.env.NETOPS_GNS3_SERVER?.trim();
  if (!address) {
    throw new Error(
      'NETOPS_GNS3_SERVER is not set. Point it at the GNS3 server the real-server run may use ' +
        'and run `npm run test:real` from web/.'
    );
  }
  return address.replace(/\/+$/, '');
}

/** The name every lab this run starts has on the server. The runner removes all of them again. */
export const LAB_PREFIX = 'NetOpsLabs_browser_';

/** The names of every project on the GNS3 server, sorted. */
export async function names(page: Page): Promise<string[]> {
  const answer = await page.request.get(`${server()}/v2/projects`);
  if (!answer.ok()) {
    throw new Error(`The GNS3 server answered HTTP ${answer.status()} for its project list.`);
  }
  const projects = (await answer.json()) as { name: string }[];
  return projects.map((each) => each.name).sort();
}

/** The projects on the GNS3 server that this browser run owns, sorted. */
export async function madeLabs(page: Page): Promise<string[]> {
  return (await names(page)).filter((name) => name.startsWith(LAB_PREFIX));
}

/** One lab the site lists, as `GET /api/search` gives it. */
export type LabSummary = {
  kind: 'lab';
  id: string;
  title: string;
  minutes: number;
  guided: boolean;
  difficulty: 'intro' | 'easy' | 'medium' | 'hard';
  type: string;
  done: boolean;
  track: string | null;
  module: string | null;
};

/** The labs the site's catalog lists, optionally narrowed the way the search page narrows them. */
export async function labs(page: Page, query = ''): Promise<LabSummary[]> {
  const answer = await page.request.get(`/api/search${query ? `?q=${encodeURIComponent(query)}` : ''}`);
  if (!answer.ok()) {
    throw new Error(`The site answered HTTP ${answer.status()} for /api/search.`);
  }
  return (await answer.json()) as LabSummary[];
}

/** One track the site lists, as `GET /api/tracks` gives it. */
export type TrackSummary = {
  id: string;
  name: string;
  summary: string;
  color: string;
  leads_to: string[];
  has_path: boolean;
  mine: boolean;
  lab_count: number;
  labs_done: number;
};

/** The tracks in the site's catalog. */
export async function tracks(page: Page): Promise<TrackSummary[]> {
  const answer = await page.request.get('/api/tracks');
  if (!answer.ok()) {
    throw new Error(`The site answered HTTP ${answer.status()} for /api/tracks.`);
  }
  return (await answer.json()) as TrackSummary[];
}

/** One lab as its page shows it, as `GET /api/labs/{id}` gives it. */
export type Lab = {
  kind: 'lab';
  id: string;
  title: string;
  checked: boolean;
  questions: boolean;
  situation: string;
  teaches: string;
  outcomes: string[];
  requirements: string[];
  notes: string[];
  [field: string]: unknown;
};

/** The catalog entry for one lab. */
export async function lab(page: Page, id: string): Promise<Lab> {
  const answer = await page.request.get(`/api/labs/${encodeURIComponent(id)}`);
  if (!answer.ok()) {
    throw new Error(`The site answered HTTP ${answer.status()} for /api/labs/${id}.`);
  }
  return (await answer.json()) as Lab;
}

type ConsoleChunk = { seq: number; device: string; bytes: Buffer };
type ConsoleWatch = { counter: number; chunks: ConsoleChunk[] };

const consoleWatches = new WeakMap<Page, ConsoleWatch>();

/**
 * Record what each device's console WebSocket receives, from the first navigation on.
 * The console keeps one socket per page load (and a fresh one after a reload), so every socket
 * for a device is merged into one stream. Call once per test before the page navigates.
 */
export function watchConsoles(page: Page): void {
  if (consoleWatches.has(page)) return;
  const watch: ConsoleWatch = { counter: 0, chunks: [] };
  consoleWatches.set(page, watch);
  page.on('websocket', (socket) => {
    const path = new URL(socket.url()).pathname;
    const marker = '/consoles/';
    const at = path.lastIndexOf(marker);
    if (at < 0) return;
    const device = decodeURIComponent(path.slice(at + marker.length).replace(/\/.*$/, ''));
    if (!device) return;
    socket.on('framereceived', ({ payload }) => {
      // Binary frames are the console's raw terminal output; text frames are JSON error notices.
      if (typeof payload === 'string') return;
      watch.counter += 1;
      watch.chunks.push({ seq: watch.counter, device, bytes: Buffer.from(payload) });
    });
  });
}

function consoleWatch(page: Page): ConsoleWatch {
  const watch = consoleWatches.get(page);
  if (!watch) throw new Error('watchConsoles(page) must be called before the page navigates.');
  return watch;
}

/** A monotonic mark; consoleText(device, mark) then reads only what arrived after it. */
export function consoleMark(page: Page): number {
  return consoleWatch(page).counter;
}

/** One device console's received bytes as plain text, optionally only after a mark. */
export function consoleText(page: Page, device: string, since = 0): string {
  const chunks = consoleWatch(page).chunks.filter((chunk) => chunk.device === device && chunk.seq > since);
  if (!chunks.length) return '';
  return plainText(Buffer.concat(chunks.map((chunk) => chunk.bytes)).toString('utf8'));
}

/** Strip escape sequences and control characters; call `\r\n` and lone `\r` newlines. */
function plainText(raw: string): string {
  return raw
    .replace(/\u001b\][^\u0007\u001b\u009c]*(?:\u0007|\u001b\\|\u009c|$)/g, '')
    .replace(/\u001b[PX^_][^\u001b]*(?:\u001b\\|$)/g, '')
    .replace(/(?:\u001b\[|\u009b)[0-?]*[ -/]*[@-~]/g, '')
    .replace(/\u001b[ -/]*[0-~]/g, '')
    .replace(/\r\n/g, '\n')
    .replace(/\r/g, '\n')
    .replace(/[\u0000-\u0008\u000b\u000c\u000e-\u001f\u007f-\u009f]/g, '');
}
