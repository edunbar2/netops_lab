import type { PageLoad } from './$types';
import type { Lab } from '#lib/api.ts';
import { readForPage } from '#lib/load.ts';

export const load: PageLoad = async ({ fetch, params }) => ({
  lab: await readForPage<Lab>(fetch, `labs/${encodeURIComponent(params.id)}`)
});
