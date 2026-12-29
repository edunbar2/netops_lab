<script lang="ts">
  import { goto, invalidate } from '$app/navigation';
  import { messageOf, resetLab, type Session } from '#lib/api.ts';

  let { session, ondevice }: { session: Session; ondevice: (session: Session) => Promise<void> } = $props();

  let dialog: HTMLDialogElement;
  let devices = $state<string[]>([]);
  let chosen = $state('');
  let what = $state<'device' | 'lab'>('device');
  let working = $state(false);
  let problem = $state('');

  export function open(device: string) {
    devices = session.lab.diagram.devices.map((each) => each.name);
    chosen = device;
    what = 'device';
    problem = '';
    dialog.showModal();
  }

  async function reset() {
    working = true;
    problem = '';
    try {
      if (what === 'lab') {
        await resetLab(session.id);
        dialog.close();
        // The lab's page shows how far the devices are.
        await goto(`/labs/${session.lab.id}`, { replaceState: true });
        await invalidate('labs:running');
      } else {
        await ondevice(await resetLab(session.id, chosen));
        dialog.close();
      }
    } catch (error) {
      problem = messageOf(error);
    } finally {
      working = false;
    }
  }
</script>

<dialog bind:this={dialog} aria-labelledby="reset-title" oncancel={(event) => working && event.preventDefault()}>
  <h2 id="reset-title">Start over</h2>
  <label class="option">
    <input type="radio" bind:group={what} value="device" />
    <span>
      <b>One device</b>
      <span class="muted">It goes back to how the lab began. The others keep your changes.</span>
    </span>
  </label>
  {#if what === 'device'}
    <label class="which">
      Device
      <select bind:value={chosen}>
        {#each devices as name (name)}<option>{name}</option>{/each}
      </select>
    </label>
  {/if}
  <label class="option">
    <input type="radio" bind:group={what} value="lab" />
    <span>
      <b>The whole lab</b>
      <span class="muted">All devices are built again and your place in the steps goes back to the start.</span>
    </span>
  </label>
  <p class="muted">Your notes are kept. Changes on a device that starts over are lost, saved ones too.</p>
  {#if problem}<p class="bad" role="alert">{problem}</p>{/if}
  <div class="buttons">
    <button class="button primary" type="button" disabled={working} onclick={reset}>
      {working ? 'Starting over…' : what === 'lab' ? 'Start the lab over' : `Start ${chosen} over`}
    </button>
    <button class="button" type="button" disabled={working} onclick={() => dialog.close()}>Keep working</button>
  </div>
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
  .option {
    display: flex;
    gap: 12px;
    padding: 14px;
    border: 1.5px solid var(--line);
    border-radius: 12px;
    cursor: pointer;
  }
  .option > span {
    display: grid;
  }
  .option:has(:checked) {
    border-color: var(--cable);
    background: var(--accent-soft);
  }
  input {
    width: 20px;
    height: 20px;
    margin: 2px 0 0;
    accent-color: var(--accent);
  }
  .which {
    display: flex;
    align-items: center;
    gap: 10px;
    font-weight: 600;
  }
  select {
    min-height: 44px;
    padding: 0 12px;
    border: 1px solid var(--line);
    border-radius: 8px;
    background: var(--background);
    color: var(--ink);
  }
  .muted {
    font-size: 15px;
  }
  .bad {
    color: var(--bad);
  }
  .buttons {
    display: flex;
    flex-wrap: wrap;
    gap: 10px;
  }
</style>
