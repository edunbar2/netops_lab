import { error } from '@sveltejs/kit';
import { read, ServiceError } from './api.ts';

/** A call a page can't be shown without. If it fails, the error page explains why. */
export async function orPage<T>(work: Promise<T>): Promise<T> {
  try {
    return await work;
  } catch (problem) {
    if (problem instanceof ServiceError) error(problem.status, problem.message);
    throw problem;
  }
}

/** Read something a page can't be shown without. If that fails, the error page explains why. */
export const readForPage = <T>(fetch: typeof globalThis.fetch, path: string) => orPage(read<T>(fetch, path));
