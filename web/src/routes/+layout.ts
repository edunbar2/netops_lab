import type { LayoutLoad } from './$types';
import { read, type Session } from '#lib/api.ts';

// The Python service has no pages of its own to send, so everything is drawn in the browser.
export const ssr = false;

export const load: LayoutLoad = async ({ fetch, depends }) => {
  depends('labs:running');
  // A page that needs the service says so itself when it is away.
  const sessions = await read<Session[]>(fetch, 'sessions').catch(() => []);
  return { sessions };
};
