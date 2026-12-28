<!-- The screen of a device that has no text console, such as the ASAv firewall. -->
<script lang="ts">
  import RFB from '@novnc/novnc';
  import { onMount } from 'svelte';

  let { session, device, visible }: { session: string; device: string; visible: boolean } = $props();

  let screen: HTMLDivElement;
  let rfb: RFB | undefined;
  let connected = $state(false);
  let problem = $state('');
  /** Commands sent while the screen was still connecting. */
  let waiting: string[] = [];

  const SHIFT = 0xffe1;
  const ENTER = 0xff0d;
  // These need Shift on a US keyboard, which is what the device thinks it has.
  const SHIFTED = /[A-Z~!@#$%^&*()_+{}|:"<>?]/;
  const pause = (milliseconds: number) => new Promise((done) => setTimeout(done, milliseconds));

  let typing = Promise.resolve();
  async function type(commands: string[]) {
    for (const command of commands) {
      for (const letter of command) {
        const shift = SHIFTED.test(letter);
        if (shift) rfb?.sendKey(SHIFT, 'ShiftLeft', true);
        rfb?.sendKey(letter.charCodeAt(0), null);
        if (shift) rfb?.sendKey(SHIFT, 'ShiftLeft', false);
        // A screen drops keys that arrive all at once.
        await pause(10);
      }
      rfb?.sendKey(ENTER, 'Enter');
      await pause(300);
    }
  }

  function send(commands: string[]) {
    typing = typing.then(() => type(commands));
  }

  function connect() {
    problem = '';
    const address = new URL(`/api/sessions/${session}/screens/${encodeURIComponent(device)}`, location.href);
    address.protocol = address.protocol === 'https:' ? 'wss:' : 'ws:';
    const socket = new WebSocket(address);
    // The service gives its reason when it closes, which noVNC doesn't pass on.
    socket.addEventListener('close', ({ reason }) => (problem = reason || `The screen of ${device} was closed.`));
    screen.replaceChildren();
    rfb = new RFB(screen, socket);
    rfb.scaleViewport = true;
    rfb.addEventListener('connect', () => {
      connected = true;
      if (waiting.length) send(waiting);
      waiting = [];
      if (visible) rfb?.focus();
    });
    rfb.addEventListener('disconnect', () => {
      connected = false;
      rfb = undefined;
      problem ||= `The screen of ${device} was closed.`;
    });
  }

  /** Type commands on the device, now or as soon as the screen is there. */
  export function run(commands: string[]) {
    if (connected) send(commands);
    else waiting.push(...commands);
    if (!rfb) connect();
    else rfb.focus();
  }

  onMount(() => {
    connect();
    return () => rfb?.disconnect();
  });

  $effect(() => {
    if (visible) rfb?.focus();
  });
</script>

<div class="screen" hidden={!visible}>
  <div class="picture" bind:this={screen}></div>
  <div class="foot">
    {#if problem}
      <p role="alert">{problem}</p>
      <button type="button" onclick={connect}>Connect again</button>
    {:else}
      <p>{connected ? 'Click in the screen to type. Press Enter if it is blank.' : `Connecting to ${device}…`}</p>
    {/if}
  </div>
</div>

<style>
  .screen {
    display: flex;
    flex-direction: column;
    height: 100%;
  }
  .screen[hidden] {
    display: none;
  }
  .picture {
    flex: 1;
    min-height: 0;
  }
  .foot {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 10px;
    padding: 8px 14px;
    color: #9fadb3;
    font-size: 14px;
  }
  button {
    min-height: 44px;
    padding: 0 14px;
    border: 1px solid #5b6a70;
    border-radius: 8px;
    background: none;
    color: #fff;
  }
</style>
