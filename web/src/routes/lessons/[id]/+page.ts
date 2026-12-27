import type { PageLoad } from './$types';
import type { Lesson } from '#lib/api.ts';
import { readForPage } from '#lib/load.ts';

export const load: PageLoad = async ({ fetch, params }) => ({
  lesson: await readForPage<Lesson>(fetch, `lessons/${encodeURIComponent(params.id)}`)
});
