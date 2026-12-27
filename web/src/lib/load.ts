import { error } from '@sveltejs/kit';
import { read, ServiceError } from './api.ts';

/** Read something a page can't be shown without. If that fails, the error page explains why. */
export async function readForPage<T>(fetch: typeof globalThis.fetch, path: string): Promise<T> {
  try {
    return await read<T>(fetch, path);
  } catch (problem) {
    if (problem instanceof ServiceError) error(problem.status, problem.message);
    throw problem;
  }
}
