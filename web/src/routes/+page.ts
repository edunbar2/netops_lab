import type { PageLoad } from './$types';
import type { MyTrack, Status, TrackSummary } from '#lib/api.ts';
import { readForPage } from '#lib/load.ts';

export const load: PageLoad = async ({ fetch }) => ({
  tracks: await readForPage<TrackSummary[]>(fetch, 'tracks'),
  // Asked again on every visit, because finishing a lab or a lesson moves the learner on.
  myTracks: await readForPage<MyTrack[]>(fetch, 'my-tracks'),
  status: await readForPage<Status>(fetch, 'status')
});
