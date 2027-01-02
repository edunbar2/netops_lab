<script lang="ts">
  import { goto, invalidate } from '$app/navigation';
  import { discardLab, finishLab, itemAddress, messageOf, type Session } from '#lib/api.ts';
  import { whySuggested } from '#lib/progress.ts';

  let { session, onfinished }: { session: Session; onfinished: (session: Session) => Promise<void> } = $props();

  let dialog: HTMLDialogElement;
  let works = $state(false);
  let notes = $state('');
  let removing = $state(false);
  let discarding = $state(false);
  let problem = $state('');

  const deviceCount = $derived(session.lab.diagram.devices.length);
  const next = $derived(session.lab.place?.next);

  export function open(discard = false) {
    discarding = discard;
    works = session.check
      ? session.check.state === 'solved'
      : session.step_count > 0 && session.step >= session.step_count;
    notes = session.notes;
    problem = '';
    dialog.showModal();
  }

  async function discard() {
    removing = true;
    problem = '';
    try {
      const after = session.lab.place ? `/tracks/${session.lab.place.track}` : '/';
      await discardLab(session.id);
      dialog.close();
      // The lab's page has nothing to show any more, so Back must not return to it.
      await goto(after, { replaceState: true });
      await invalidate('labs:running');
    } catch (error) {
      problem = messageOf(error);
    } finally {
      removing = false;
    }
  }

  async function finish() {
    removing = true;
    problem = '';
    try {
      await onfinished(await finishLab(session.id, notes, works));
    } catch (error) {
      problem = messageOf(error);
    } finally {
      removing = false;
    }
  }
</script>

<dialog bind:this={dialog} aria-labelledby="finish-title" oncancel={(event) => removing && event.preventDefault()}>
  {#if session.status === 'removed'}
    <h2 id="finish-title">Lab finished</h2>
    <p>Your notes are saved. The lab is being removed from the server, and you don’t need to wait for that.</p>
    {#if session.lab.teaches}
      <p>
        This lab was about <b>{session.lab.teaches}</b>.
        {#if session.lab.lesson}<a href={itemAddress(session.lab.lesson)}>Read the lesson</a>{/if}
      </p>
    {/if}
    {#if next && session.lab.place}
      <a class="next" href={itemAddress(next)}>
        <span class="muted">Suggested next in {session.lab.place.track_name}</span>
        <b>{next.title}</b>
        <span>{whySuggested(next)} About {next.minutes} minutes.</span>
      </a>
    {/if}
    <div class="buttons">
      <a class="button primary" href={session.lab.place ? `/tracks/${session.lab.place.track}` : '/'}>
        {session.lab.place ? 'Back to my track' : 'Back to all tracks'}
      </a>
      <a class="button" href="/labs/{session.lab.id}">Run this lab again</a>
    </div>
  {:else if discarding}
    <h2 id="finish-title">Discard this lab?</h2>
    <p>
      This removes {deviceCount === 1 ? 'the device' : `all ${deviceCount} devices`} from the server. Your notes, your
      place in the steps and any changes to the devices are thrown away. You can’t undo this.
    </p>
    {#if problem}<p class="bad" role="alert">{problem}</p>{/if}
    <div class="buttons">
      <button class="button danger" type="button" disabled={removing} onclick={discard}>
        {removing ? 'Removing the lab…' : 'Discard lab'}
      </button>
      <button class="button" type="button" disabled={removing} onclick={() => dialog.close()}>Keep working</button>
    </div>
  {:else}
    <h2 id="finish-title">Finish this lab?</h2>
    <label class="works">
      <input type="checkbox" bind:checked={works} />
      <span>I solved it and tested that it works</span>
    </label>
    <label class="notes">
      Notes for next time
      <textarea rows="3" placeholder="What was wrong, and how did you find it?" bind:value={notes}></textarea>
    </label>
    <p class="muted">
      Finishing saves your notes and removes {deviceCount === 1 ? 'the device' : `all ${deviceCount} devices`} from
      the server.
    </p>
    {#if problem}<p class="bad" role="alert">{problem}</p>{/if}
    <div class="buttons">
      <button class="button primary" type="button" disabled={removing} onclick={finish}>
        {removing ? 'Saving…' : 'Save and remove lab'}
      </button>
      <button class="button" type="button" disabled={removing} onclick={() => dialog.close()}>Keep working</button>
    </div>
    <button class="quiet" type="button" disabled={removing} onclick={() => (discarding = true)}>
      Discard without saving
    </button>
  {/if}
</dialog>

<style>
  dialog {
    width: min(520px, calc(100vw - 32px));
    padding: 28px;
    border: 0;
    border-radius: 16px;
    background: var(--background);
    color: var(--ink);
  }
  dialog[open] {
    display: flex;
    flex-direction: column;
    gap: 16px;
  }
  dialog::backdrop {
    background: rgb(8 12 14 / 0.6);
  }
  h2 {
    font-size: 25px;
  }
  .works {
    display: flex;
    gap: 12px;
    padding: 14px;
    border: 1.5px solid var(--line);
    border-radius: 12px;
    font-weight: 600;
    cursor: pointer;
  }
  .works input {
    width: 20px;
    height: 20px;
    margin: 2px 0 0;
    accent-color: var(--accent);
  }
  .works:has(:checked) {
    border-color: var(--cable);
    background: var(--accent-soft);
  }
  .notes {
    display: grid;
    gap: 6px;
    font-weight: 600;
  }
  textarea {
    padding: 12px;
    border: 1px solid var(--line);
    border-radius: 8px;
    background: var(--background);
    font-weight: 400;
    resize: vertical;
  }
  .muted {
    font-size: 15px;
  }
  .danger {
    border-color: var(--bad);
    color: var(--bad);
  }
  .quiet {
    align-self: flex-start;
  }
  .bad {
    color: var(--bad);
  }
  .buttons {
    display: flex;
    flex-wrap: wrap;
    gap: 10px;
  }
  .next {
    display: grid;
    gap: 2px;
    padding: 16px;
    border-radius: 12px;
    background: var(--surface);
    color: var(--ink);
    font-size: 15px;
    text-decoration: none;
  }
  .next b {
    font-size: 19px;
    font-weight: 650;
  }
</style>
