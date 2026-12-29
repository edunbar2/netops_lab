import type { PageLoad } from './$types';
import type { SkillCheck } from '#lib/api.ts';
import { readForPage } from '#lib/load.ts';

export const load: PageLoad = async ({ fetch, params }) => ({
  trackId: params.id,
  check: await readForPage<SkillCheck>(fetch, `tracks/${encodeURIComponent(params.id)}/skill-check`)
});
