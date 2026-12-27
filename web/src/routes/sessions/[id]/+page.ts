import type { PageLoad } from './$types';
import type { Session } from '#lib/api.ts';
import { readForPage } from '#lib/load.ts';

export const load: PageLoad = async ({ fetch, params }) => ({
  session: await readForPage<Session>(fetch, `sessions/${encodeURIComponent(params.id)}`)
});
