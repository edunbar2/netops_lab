import type { PageLoad } from './$types';
import { labFilters, searchLabs, type SearchResult, type TrackSummary } from '#lib/api.ts';
import { orPage, readForPage } from '#lib/load.ts';

export const load: PageLoad = async ({ fetch, url }) => {
  // The address holds the words and the filters, so a reload or Back asks for the same list again.
  const filters = labFilters(url.searchParams);
  const [results, tracks] = await Promise.all([
    orPage<SearchResult[]>(searchLabs(fetch, filters)),
    readForPage<TrackSummary[]>(fetch, 'tracks')
  ]);
  // A result names its track by id; the track list is what turns that into something to read.
  const trackNames = Object.fromEntries(tracks.map((track) => [track.id, track.name]));
  return { filters, results, trackNames };
};
