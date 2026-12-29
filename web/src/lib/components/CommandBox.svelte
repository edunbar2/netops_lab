<script lang="ts">
  import { copyText } from '#lib/browser.ts';

  interface Props {
    devices: string[];
    commands: string[];
    onsend: (device: string, commands: string[]) => void;
  }
  let { devices, commands, onsend }: Props = $props();

  let copyLabel = $state('Copy');
  // A word such as <file-name> is for the learner to fill in, so it can't be sent as it stands.
  const incomplete = $derived(commands.some((command) => /<[a-z][a-z -]*>/.test(command)));

  async function copy() {
    copyLabel = (await copyText(commands.join('\n'))) ? 'Copied' : 'Could not copy';
    setTimeout(() => (copyLabel = 'Copy'), 2000);
  }
</script>

<div class="box">
  <div class="bar">
    <span class="on">On <b>{devices.join(', ')}</b></span>
    <button class="quiet" type="button" onclick={copy}>{copyLabel}</button>
    {#each incomplete ? [] : devices as device}
      <button class="quiet send" type="button" onclick={() => onsend(device, commands)}>Send to {device}</button>
    {/each}
  </div>
  <pre>{commands.join('\n')}</pre>
</div>

<style>
  .box {
    border: 1px solid var(--line);
    border-radius: 10px;
    overflow: hidden;
  }
  .bar {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 4px;
    padding: 2px 4px 2px 14px;
    border-bottom: 1px solid var(--line);
    background: var(--surface);
    font-size: 14px;
  }
  .on {
    margin-right: auto;
    color: var(--muted);
  }
  b {
    color: var(--ink);
  }
  .send {
    color: var(--accent);
    font-weight: 700;
  }
  pre {
    padding: 12px 14px;
    font-size: 14px;
    line-height: 1.65;
    white-space: pre-wrap;
    overflow-wrap: anywhere;
  }
</style>
