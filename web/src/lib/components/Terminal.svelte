<!-- The console of one device. It stays connected while other consoles are on screen. -->
<script lang="ts">
  import '@xterm/xterm/css/xterm.css';
  import { FitAddon } from '@xterm/addon-fit';
  import { Terminal } from '@xterm/xterm';
  import { onMount } from 'svelte';
  import { isMac } from '#lib/browser.ts';

  let { session, device, visible }: { session: string; device: string; visible: boolean } = $props();

  let screen: HTMLDivElement;
  let terminal: Terminal;
  let fit: FitAddon;
  let socket: WebSocket;
  let problem = $state('');
  let connected = $state(false);
  /** What was typed or sent while the console was still connecting. */
  let waiting: string[] = [];

  function connect() {
    problem = '';
    const address = new URL(`/api/sessions/${session}/consoles/${encodeURIComponent(device)}`, location.href);
    address.protocol = address.protocol === 'https:' ? 'wss:' : 'ws:';
    socket = new WebSocket(address);
    socket.binaryType = 'arraybuffer';
    // The service sends the earlier text again, so start with an empty screen.
    terminal.reset();
    socket.onopen = () => {
      connected = true;
      for (const message of waiting) socket.send(message);
      waiting = [];
    };
    socket.onmessage = ({ data }) => {
      if (typeof data === 'string') problem = JSON.parse(data).error;
      else terminal.write(new Uint8Array(data));
    };
    socket.onclose = () => {
      connected = false;
      problem ||= `The connection to ${device} was closed.`;
    };
  }

  function send(message: { type: string } | { run: string[] }) {
    const text = JSON.stringify(message);
    if (socket.readyState === WebSocket.OPEN) socket.send(text);
    else waiting.push(text);
  }

  /** Type commands on the device, now or as soon as it is connected. */
  export function run(commands: string[]) {
    send({ run: commands });
    if (socket.readyState === WebSocket.CLOSED) connect();
    terminal.focus();
  }

  onMount(() => {
    terminal = new Terminal({
      cursorBlink: true,
      fontFamily: '"JetBrains Mono", ui-monospace, Menlo, monospace',
      fontSize: 14,
      lineHeight: 1.3,
      scrollback: 5000,
      theme: { background: '#0c1012', foreground: '#dbe4e7', cursor: '#6fdbe5', selectionBackground: '#2b585d' }
    });
    fit = new FitAddon();
    terminal.loadAddon(fit);
    terminal.open(screen);
    // false leaves a key to the browser. Tab completes commands on the device, so Shift+Tab is the way out
    // for someone using the keyboard. Ctrl+V pastes, as people expect outside a Mac, where Cmd+V already does.
    terminal.attachCustomKeyEventHandler((event) => {
      if (event.key === 'Tab' && event.shiftKey) return false;
      return !(event.code === 'KeyV' && event.ctrlKey && !event.altKey && !isMac());
    });
    terminal.onData((text) => {
      // Keys pressed after the connection closed are lost, as the notice on screen explains.
      if (socket.readyState !== WebSocket.CLOSED) send({ type: text });
    });
    // The first text can arrive before the font. Measuring again then keeps the columns straight.
    document.fonts.load('14px "JetBrains Mono"').then(() => fit.fit());
    const resizing = new ResizeObserver(() => screen.offsetParent && fit.fit());
    resizing.observe(screen);
    connect();
    return () => {
      resizing.disconnect();
      socket.onclose = null;
      socket.close();
      terminal.dispose();
    };
  });

  $effect(() => {
    if (visible) terminal.focus();
  });
</script>

<div class="console" hidden={!visible}>
  <div class="screen" bind:this={screen}></div>
  {#if problem && !connected}
    <div class="notice" role="status">
      <p>{problem}</p>
      <button class="button" type="button" onclick={connect}>Connect again</button>
    </div>
  {/if}
</div>

<style>
  .console {
    position: relative;
    height: 100%;
    padding: 12px 6px 8px 18px;
  }
  .console[hidden] {
    display: none;
  }
  .screen {
    height: 100%;
  }
  .notice {
    position: absolute;
    left: 18px;
    right: 18px;
    bottom: 18px;
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    padding: 12px 16px;
    border-radius: 10px;
    background: #263035;
    color: #fff;
  }
</style>
