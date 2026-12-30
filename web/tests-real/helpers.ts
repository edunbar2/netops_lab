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
