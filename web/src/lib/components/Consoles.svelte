<script lang="ts">
  import { untrack } from 'svelte';
  import type { Device } from '#lib/api.ts';
  import Screen from './Screen.svelte';
  import Terminal from './Terminal.svelte';

  interface Props {
    session: string;
    devices: Device[];
    selected: string;
    onselect: (device: string) => void;
    /** Devices that are being started over or put back, which have no console for now. */
    starting?: string[];
  }
  let { session, devices, selected, onselect, starting = [] }: Props = $props();

  // A console connects when it is first shown, and then stays.
  let opened = $state<string[]>([]);
  const terminals: Record<string, Terminal | Screen | undefined> = $state({});
  $effect(() => {
    const device = selected;
    untrack(() => {
      if (!opened.includes(device)) opened.push(device);
    });
  });

  export function run(device: string, commands: string[]) {
    onselect(device);
    // The terminal may only just be appearing.
    const send = () => {
      if (starting.includes(device)) return;
      const terminal = terminals[device];
      if (terminal) terminal.run(commands);
      else requestAnimationFrame(send);
    };
    requestAnimationFrame(send);
  }
</script>

<section aria-label="Console">
  <div class="tabs">
    {#each devices as device (device.name)}
      <button type="button" aria-pressed={device.name === selected} onclick={() => onselect(device.name)}>
        {device.name}
      </button>
    {/each}
    <span class="way-out">Shift+Tab leaves the console</span>
  </div>
  <div class="screens">
    <!-- A device that was started over gets a new terminal, so nothing of the old one stays. -->
    {#each opened as device (device)}
      {#if !starting.includes(device)}
        {const Console = $derived(devices.find((each) => each.name === device)?.console === 'vnc' ? Screen : Terminal)}
        <Console bind:this={terminals[device]} {session} {device} visible={device === selected} />
      {:else if device === selected}
        <p>{device} is being set up again. Its console opens again when it is ready.</p>
      {/if}
    {/each}
  </div>
</section>

<style>
  section {
    display: flex;
    flex-direction: column;
    min-width: 0;
    min-height: 0;
    background: #0c1012;
  }
  .tabs {
    flex: none;
    display: flex;
    overflow-x: auto;
    border-bottom: 1px solid #263035;
  }
  .way-out {
    align-self: center;
    margin-left: auto;
    padding: 0 14px;
    color: #9fadb3;
    font-size: 13px;
    white-space: nowrap;
  }
  button {
    min-height: 44px;
    padding: 0 14px;
    border: 0;
    border-bottom: 3px solid transparent;
    background: none;
    color: #9fadb3;
    font: 600 14px var(--mono);
  }
  button:hover,
  button[aria-pressed='true'] {
    color: #fff;
  }
  button[aria-pressed='true'] {
    border-color: #19b9c7;
  }
  button:focus-visible {
    outline-offset: -3px;
  }
  .screens {
    flex: 1;
    min-height: 0;
  }
  p {
    padding: 24px;
    color: #dbe4e7;
  }
</style>
