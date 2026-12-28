<script lang="ts">
  import type { TrackSummary } from '#lib/api.ts';
  import {
    FOUNDATION_ROWS,
    NETWORKING_EXTRA,
    NETWORKING_ROW,
    ON_THE_MAP,
    START_HERE,
    START_TOPICS
  } from '#lib/track-map.ts';
  import TrackCard from './TrackCard.svelte';

  let { tracks }: { tracks: TrackSummary[] } = $props();

  const byId = $derived(new Map(tracks.map((track) => [track.id, track])));
  const others = $derived(tracks.filter((track) => !ON_THE_MAP.includes(track.id)));
  const start = $derived(byId.get(START_HERE));
</script>

{#snippet cable(color = 'transparent')}
  <div class="cable" aria-hidden="true" style:--color={color}></div>
{/snippet}
{#snippet card(id: string, cableIn: boolean, cableOut: boolean)}
  {const track = $derived(byId.get(id))}
  {#if track}<TrackCard {track} {cableIn} {cableOut} />{:else}<div></div>{/if}
{/snippet}

<div class="map">
  {#if start}
    <div class="start"><TrackCard track={start} cableOut topics={START_TOPICS} /></div>
    <!-- One cable from the first track to each of the three rows. -->
    <svg class="fan" aria-hidden="true" viewBox="0 0 72 300" preserveAspectRatio="none">
      {#each FOUNDATION_ROWS as [id], row}
        {const from = $derived(138 + row * 12)}
        {const to = $derived(48 + row * 102)}
        <path d="M0 {from}C44 {from} 28 {to} 72 {to}" stroke={byId.get(id)?.color} />
      {/each}
    </svg>
  {/if}
  {#each FOUNDATION_ROWS as [first, second], row}
    <div class="cell" style:grid-area="{row + 1} / 3">{@render card(first, true, true)}</div>
    <div class="cell joint" style:grid-area="{row + 1} / 4">{@render cable(byId.get(first)?.color)}</div>
    <div class="cell" style:grid-area="{row + 1} / 5">{@render card(second, true, false)}</div>
  {/each}
</div>

<h2>Networking and automation</h2>
<div class="map">
  <div class="cell" style:grid-area="1 / 1">{@render card(NETWORKING_ROW[0], false, true)}</div>
  <div class="cell joint" style:grid-area="1 / 2">{@render cable(byId.get(NETWORKING_ROW[0])?.color)}</div>
  <div class="cell" style:grid-area="1 / 3">{@render card(NETWORKING_ROW[1], true, true)}</div>
  <div class="cell joint" style:grid-area="1 / 4">{@render cable(byId.get(NETWORKING_ROW[1])?.color)}</div>
  <div class="cell" style:grid-area="1 / 5">{@render card(NETWORKING_ROW[2], true, false)}</div>
  <div class="cell" style:grid-area="2 / 1">{@render card(NETWORKING_EXTRA, false, false)}</div>
</div>

{#if others.length}
  <h2>More tracks</h2>
  <div class="others">
    {#each others as track (track.id)}<TrackCard {track} />{/each}
  </div>
{/if}

<style>
  .map {
    display: grid;
    grid-template-columns: minmax(0, 1fr) 72px minmax(0, 1.15fr) 72px minmax(0, 1.15fr);
    grid-auto-rows: minmax(132px, auto);
    row-gap: 16px;
  }
  .start {
    grid-area: 1 / 1 / 4 / 2;
  }
  .fan {
    grid-area: 1 / 2 / 4 / 3;
    width: 100%;
    height: 100%;
  }
  .fan path {
    fill: none;
    stroke-width: 6;
    vector-effect: non-scaling-stroke;
  }
  .joint {
    display: grid;
    align-items: center;
  }
  .cable {
    height: 6px;
    background: var(--color);
  }
  h2 {
    margin: 44px 0 20px;
    font-size: 24px;
  }
  .others {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));
    gap: 16px;
  }
  @media (max-width: 860px) {
    .map {
      grid-template-columns: minmax(0, 1fr);
      grid-auto-rows: auto;
      row-gap: 0;
    }
    .map > .start,
    .map > .cell {
      grid-area: auto !important;
    }
    .map > :not(.joint, .fan) {
      margin-bottom: 14px;
    }
    .map > .joint {
      margin-top: -14px;
      justify-items: center;
    }
    .fan {
      display: none;
    }
    .cable {
      width: 6px;
      height: 22px;
    }
  }
</style>
