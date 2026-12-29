import type { Suggestion, TrackProgress, TrackSummary } from '#lib/api.ts';

type Progress = TrackProgress & Pick<TrackSummary, 'labs_done' | 'lab_count'>;

/** Such as "3 of 55 labs and 1 of 8 lessons done". */
export function countDone(track: Progress) {
  const labs = `${track.labs_done} of ${track.lab_count} labs`;
  if (!track.lesson_count) return `${labs} done`;
  return `${labs} and ${track.lessons_done} of ${track.lesson_count} lesson${track.lesson_count === 1 ? '' : 's'} done`;
}

export const pathIsDone = (track: Progress) => track.module_progress.every((module) => module.done === module.count);

export function timeLeft(track: Progress) {
  if (pathIsDone(track)) return 'path finished';
  const minutes = track.minutes_left;
  return minutes < 90 ? `about ${minutes} minutes left` : `about ${Math.round(minutes / 60)} hours left`;
}

/** Why this is suggested, as a sentence. */
export function whySuggested(next: Suggestion) {
  switch (next.reason) {
    case 'start':
      return 'This is where the path starts.';
    case 'placed':
      return `Your skill check suggests starting with ${next.module}.`;
    case 'next':
      return `It comes next in ${next.module}.`;
    case 'retry':
      return 'You tried this one and haven’t solved it yet.';
    case 'skipped':
      return `You skipped this one in ${next.module}.`;
    case 'practice':
      return 'Your skill check says you know what’s left of the path. This is extra practice.';
    case 'known':
      return `Your skill check says you know ${next.module}. It’s here if you want the practice.`;
    case 'extra':
      return 'You’ve finished the path. This is extra practice.';
  }
}

export const goTo = (next: Suggestion) => {
  if (next.kind === 'lesson') return 'Read the lesson';
  return next.reason === 'retry' ? 'Try it again' : 'Go to the lab';
};
