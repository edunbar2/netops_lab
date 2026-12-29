<!-- Save the settings of one device, or put it back to settings saved before. -->
<script lang="ts">
  import { messageOf, putBack, saveCheckpoint, type Checkpoint, type Session } from '#lib/api.ts';

  let { session, onchange }: { session: Session; onchange: (session: Session) => Promise<void> } = $props();

  let dialog: HTMLDialogElement;
  let chosen = $state('');
  let name = $state('');
  /** What is going on: "save", or the id of the checkpoint that a device goes back to. */
  let working = $state('');
  let saved = $state('');
  let problem = $state('');

  const devices = $derived(session.lab.diagram.devices.filter((each) => each.checkpoints).map((each) => each.name));
  const checkpoints = $derived(session.checkpoints.filter((each) => each.device === chosen));

  export function open(device: string) {
    chosen = devices.includes(device) ? device : devices[0];
    name = saved = problem = '';
    dialog.showModal();
  }

  const timeOf = (checkpoint: Checkpoint) => {
    const at = new Date(checkpoint.saved_at);
    const day = at.toDateString() === new Date().toDateString() ? {} : ({ month: 'short', day: 'numeric' } as const);
    return at.toLocaleString([], { ...day, hour: 'numeric', minute: '2-digit' });
  };

  async function attempt(what: string, work: () => Promise<void>) {
    working = what;
    saved = problem = '';
    try {
      await work();
    } catch (error) {
      problem = messageOf(error);
    } finally {
      working = '';
    }
  }
  function save(event: SubmitEvent) {
    event.preventDefault();
    attempt('save', async () => {
      await onchange(await saveCheckpoint(session.id, chosen, name));
      saved = `Saved ${chosen}.`;
      name = '';
    });
  }
  const goBack = (checkpoint: Checkpoint) =>
    attempt(checkpoint.id, async () => {
      await onchange(await putBack(session.id, checkpoint.id));
      dialog.close();
    });
</script>

<dialog bind:this={dialog} aria-labelledby="checkpoint-title" oncancel={(event) => working && event.preventDefault()}>
  <h2 id="checkpoint-title">Checkpoints</h2>
  <p>Save a device before you try something. If it goes wrong, put only that device back.</p>
  <label class="which">
    Device
    <select bind:value={chosen} disabled={!!working} onchange={() => (saved = problem = '')}>
      {#each devices as each (each)}<option>{each}</option>{/each}
    </select>
  </label>
  <form onsubmit={save}>
    <label>
      <span>Name <span class="muted">(optional)</span></span>
      <input bind:value={name} maxlength="60" placeholder="Before I change the VLANs" disabled={!!working} />
    </label>
    <button class="button primary" type="submit" disabled={!!working}>
      {working === 'save' ? `Reading ${chosen}…` : `Save ${chosen}`}
    </button>
  </form>
  <p class="message" role="status">{saved}</p>
  {#if problem}<p class="bad" role="alert">{problem}</p>{/if}
  {#if checkpoints.length}
    <ul class="plain-list" aria-label="Checkpoints of {chosen}">
      {#each checkpoints as checkpoint (checkpoint.id)}
        <li>
          <span>
            <b>{checkpoint.name || 'Checkpoint'}</b>
            <span class="muted">{timeOf(checkpoint)}</span>
          </span>
          <button class="button" type="button" disabled={!!working} onclick={() => goBack(checkpoint)}>
            {working === checkpoint.id ? 'Putting back…' : 'Put back'}
          </button>
        </li>
      {/each}
    </ul>
    <p class="muted">
      Putting {chosen} back sets it up again, which takes a few minutes. What you changed on it since is lost. The other
      devices keep running.
    </p>
  {:else}
    <p class="muted">{chosen} has no checkpoints yet. The newest five are kept until you finish the lab.</p>
  {/if}
  <div><button class="button" type="button" disabled={!!working} onclick={() => dialog.close()}>Close</button></div>
</dialog>

<style>
  dialog {
    width: min(560px, calc(100vw - 32px));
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
  .which {
    display: flex;
    align-items: center;
    gap: 10px;
    font-weight: 600;
  }
  select,
  input {
    min-height: 44px;
    padding: 0 12px;
    border: 1px solid var(--line);
    border-radius: 8px;
    background: var(--background);
    color: var(--ink);
    font: inherit;
  }
  form {
    display: flex;
    flex-wrap: wrap;
    align-items: end;
    gap: 10px;
  }
  form label {
    display: grid;
    flex: 1 1 240px;
    gap: 6px;
    font-weight: 600;
  }
  form .muted {
    font-weight: 400;
  }
  .message {
    color: var(--good);
    font-weight: 600;
  }
  .message:empty {
    display: none;
  }
  li {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    padding: 10px 0;
    border-top: 1px solid var(--line);
  }
  li > span {
    display: grid;
    min-width: 0;
    overflow-wrap: anywhere;
  }
  .muted {
    font-size: 15px;
  }
  .bad {
    color: var(--bad);
  }
</style>
