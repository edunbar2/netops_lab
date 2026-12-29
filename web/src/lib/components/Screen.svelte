<!-- The screen of a device that has no text console, such as the ASAv firewall. -->
<script lang="ts">
  import RFB from '@novnc/novnc';
  import { onMount } from 'svelte';
  import { isMac } from '#lib/browser.ts';

  let { session, device, visible }: { session: string; device: string; visible: boolean } = $props();

  let screen: HTMLDivElement;
  let rfb: RFB | undefined;
  let connected = $state(false);
  let problem = $state('');
  /** What was sent while the screen was still connecting. */
  let waiting = '';
  let paste = $state('Ctrl+V');

  const SHIFT = 0xffe1;
  const ENTER = 0xff0d;
  const TAB = 0xff09;
  // Keys that change what a letter means. The person may still hold one after pasting.
  const HELD = [
    [0xffe3, 'ControlLeft'],
    [0xffe4, 'ControlRight'],
    [0xffe9, 'AltLeft'],
    [0xffeb, 'MetaLeft'],
    [0xffec, 'MetaRight']
  ] as const;
  // These need Shift on a US keyboard, which is what the device thinks it has.
  const SHIFTED = /[A-Z~!@#$%^&*()_+{}|:"<>?]/;
  const pause = (milliseconds: number) => new Promise((done) => setTimeout(done, milliseconds));
  // A screen can't be read, and keys typed while a command still runs are lost. So wait for as long as
  // the command can take: a ping that gets no answer runs for ten seconds.
  const timeFor = (command: string) => {
    if (/^ping\b/.test(command)) return 12000;
    if (/^traceroute\b/.test(command)) return 30000;
    if (/^(write|copy)\b/.test(command)) return 5000;
    return 500;
  };
  let busy = $state(0);

  let typing = Promise.resolve();
  /** Press the keys for a text. A new line is Enter, and what follows waits for the command to end. */
  async function type(text: string) {
    let line = '';
    for (const letter of text) {
      if (letter === '\n') {
        rfb?.sendKey(ENTER, 'Enter');
        await pause(timeFor(line));
        line = '';
        continue;
      }
      const code = letter.codePointAt(0)!;
      const shift = SHIFTED.test(letter);
      if (shift) rfb?.sendKey(SHIFT, 'ShiftLeft', true);
      // VNC names a character past Latin-1 by its number plus this.
      rfb?.sendKey(letter === '\t' ? TAB : code > 0xff ? 0x01000000 + code : code, null);
      if (shift) rfb?.sendKey(SHIFT, 'ShiftLeft', false);
      line += letter;
      // A screen drops keys that arrive all at once.
      await pause(10);
    }
  }

  function send(text: string) {
    busy += 1;
    typing = typing.then(() => type(text)).finally(() => (busy -= 1));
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
      if (waiting) send(waiting);
      waiting = '';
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
    const text = commands.map((command) => `${command}\n`).join('');
    if (connected) send(text);
    else waiting += text;
    if (!rfb) connect();
    else rfb.focus();
  }

  /**
   * Keep two keys from the device. Shift+Tab is for someone using the keyboard to get out of the screen.
   * The paste shortcut is for the browser, which then raises a paste event.
   */
  function keep(event: KeyboardEvent) {
    const pasting =
      (event.code === 'KeyV' && (isMac() ? event.metaKey : event.ctrlKey)) || (event.key === 'Insert' && event.shiftKey);
    if ((event.key === 'Tab' && event.shiftKey) || pasting) event.stopPropagation();
  }

  // VNC can offer a clipboard, but the firewall's screen has none. So the text is typed, key by key.
  function pasteText(event: ClipboardEvent) {
    event.preventDefault();
    const text = event.clipboardData?.getData('text/plain').replace(/\r\n?/g, '\n');
    if (!text || !connected) return;
    for (const [key, code] of HELD) rfb?.sendKey(key, code, false);
    send(text);
  }

  onMount(() => {
    // Before noVNC sees the key, which it would otherwise keep.
    screen.addEventListener('keydown', keep, true);
    screen.addEventListener('paste', pasteText);
    if (isMac()) paste = 'Cmd+V';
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
      <p aria-live="polite">
        {#if !connected}
          Connecting to {device}…
        {:else if busy}
          Typing for you. Wait until this is done before you type.
        {:else}
          Click in the screen to type, and paste with {paste}. Press Enter if it is blank.
        {/if}
      </p>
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
