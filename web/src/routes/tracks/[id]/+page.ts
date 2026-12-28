import type { PageLoad } from './$types';
import type { Track } from '#lib/api.ts';
import { readForPage } from '#lib/load.ts';

export const load: PageLoad = async ({ fetch, params, depends }) => {
  depends('tracks:mine');
  return {
    track: await readForPage<Track>(fetch, `tracks/${encodeURIComponent(params.id)}`)
  };
};
