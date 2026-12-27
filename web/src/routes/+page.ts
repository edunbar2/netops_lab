import type { PageLoad } from './$types';
import type { Status, TrackSummary } from '#lib/api.ts';
import { readForPage } from '#lib/load.ts';

export const load: PageLoad = async ({ fetch }) => ({
  tracks: await readForPage<TrackSummary[]>(fetch, 'tracks'),
  status: await readForPage<Status>(fetch, 'status')
});
