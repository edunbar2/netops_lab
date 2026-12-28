<script lang="ts">
  import type { Diagram } from '#lib/api.ts';
  import { placeDevices, placePort, TALL } from '#lib/diagram.ts';
  import DeviceIcon from './DeviceIcon.svelte';

  interface Props {
    diagram: Diagram;
    /** The device whose console is open. */
    selected?: string;
    /** Makes the devices buttons. Without it, the diagram is only a picture. */
    onselect?: (device: string) => void;
  }
  let { diagram, selected, onselect }: Props = $props();

  const placed = $derived(placeDevices(diagram));
  const SMALLEST = 0.55;
  const tall = $derived(!!onselect && placed.rows >= TALL);
  const crowded = $derived(diagram.devices.length > 6);
  // The room between neighbors that leaves their port names clear of both boxes.
  const needed = $derived({
    width: ((placed.columns - 1) * (crowded || tall ? 150 : 180)) / 0.76,
    height: tall
      ? ((placed.rows - 1) * 52) / 0.76
      : ((placed.rows - 1) * (crowded ? 84 : 116)) / 0.64
  });
  let panelWidth = $state(0);
  let panelHeight = $state(0);
  // A lab that needs more than the panel has is shrunk to fit, but never so far that it can't be
  // read. Past that, the panel scrolls.
  const zoom = $derived(
    onselect && panelWidth
      ? Math.max(SMALLEST, Math.min(1, panelWidth / needed.width, panelHeight / needed.height))
      : 1
  );
  const canvas = $derived({
    width: Math.max(panelWidth / zoom, onselect ? needed.width : 0),
    height: Math.max(panelHeight / zoom, onselect ? needed.height : 0)
  });
  const ports = $derived(
    placed.cables.flatMap(({ a, b, a_port, b_port }) => {
      const box = tall
        ? { width: 112, height: 34 }
        : crowded
          ? { width: 84, height: 58 }
          : { width: 112, height: 84 };
      return [
        ...(a_port ? [placePort(a, b, a_port, canvas, box, -1)] : []),
        ...(b_port ? [placePort(b, a, b_port, canvas, box, 1)] : [])
      ];
    })
  );
  const description = $derived(
    `Lab diagram. ${diagram.links.map((link) => `${link.a} connects to ${link.b}`).join(', ')}.`
  );
</script>

<div
  class={['diagram', { picture: !onselect, crowded, tall }]}
  role={onselect ? 'group' : 'img'}
  aria-label={description}
  bind:clientWidth={panelWidth}
  bind:clientHeight={panelHeight}
>
  <div class="canvas" style:width="{canvas.width}px" style:height="{canvas.height}px" style:zoom>
  <svg aria-hidden="true" width="100%" height="100%">
    {#each placed.cables as cable}
      <line x1="{cable.a.left}%" y1="{cable.a.top}%" x2="{cable.b.left}%" y2="{cable.b.top}%" />
    {/each}
  </svg>
  {#if onselect}
    {#each ports as port}
      <span class="port" style:left="{port.x}px" style:top="{port.y}px">{port.name}</span>
    {/each}
  {/if}
  {#each placed.devices as device (device.name)}
    <svelte:element
      this={onselect ? 'button' : 'span'}
      class="device"
      style:left="{device.left}%"
      style:top="{device.top}%"
      type={onselect ? 'button' : undefined}
      role={onselect ? 'button' : undefined}
      aria-pressed={onselect ? device.name === selected : undefined}
      aria-label={onselect ? `Open the ${device.name} console` : undefined}
      onclick={onselect ? () => onselect(device.name) : undefined}
    >
      <DeviceIcon kind={device.kind} />
      <span>{device.name}</span>
    </svelte:element>
  {/each}
  </div>
</div>

<style>
  .diagram {
    overflow: auto;
    width: 100%;
    height: 100%;
    background: var(--surface);
  }
  .canvas {
    position: relative;
  }
  svg {
    position: absolute;
    inset: 0;
  }
  line {
    stroke: var(--cable);
    stroke-width: 4;
    stroke-linecap: round;
  }
  .device {
    position: absolute;
    transform: translate(-50%, -50%);
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    gap: 2px;
    width: 112px;
    min-height: 84px;
    padding: 6px 2px;
    border: 1.5px solid var(--line);
    border-radius: 12px;
    background: var(--background);
    font-size: 14px;
    font-weight: 600;
  }
  .device :global(svg) {
    position: static;
  }
  button.device:hover {
    border-color: var(--ink);
  }
  .device[aria-pressed='true'] {
    border-color: var(--cable);
    background: var(--accent-soft);
    box-shadow: 0 0 0 2px var(--cable);
  }
  .port {
    position: absolute;
    transform: translate(-50%, -50%);
    padding: 1px 5px;
    background: var(--surface);
    color: var(--muted);
    font: 13px var(--mono);
  }
  .crowded .device {
    width: 84px;
    min-height: 58px;
    padding: 3px 2px;
    font-size: 12px;
  }
  .crowded .device :global(svg) {
    width: 22px;
    height: 22px;
  }
  .crowded .port {
    font-size: 11px;
  }
  .tall .device {
    flex-direction: row;
    gap: 5px;
    width: auto;
    min-height: 34px;
    padding: 3px 8px;
    font-size: 12px;
    white-space: nowrap;
  }
  .tall .device :global(svg) {
    width: 20px;
    height: 20px;
  }
  .tall .port {
    font-size: 11px;
  }
  /* On the dark banner of the home page. */
  .picture {
    background: #134147;
    color: #fff;
  }
  .picture line {
    stroke: #2fc6d3;
  }
  .picture .device {
    width: 92px;
    min-height: 0;
    background: #0d2f33;
    border-color: #5d9aa0;
    font-size: 13px;
  }
  @media (max-width: 940px) {
    .device {
      width: 88px;
      font-size: 13px;
    }
  }
  @media (max-width: 560px) {
    .port {
      display: none;
    }
  }
</style>
