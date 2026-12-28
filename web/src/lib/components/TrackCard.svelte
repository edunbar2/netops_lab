<script lang="ts">
  import type { TrackSummary } from '#lib/api.ts';

  interface Props {
    track: TrackSummary;
    /** Where a cable plugs into the card. */
    cableIn?: boolean;
    cableOut?: boolean;
    topics?: string[];
  }
  let { track, cableIn = false, cableOut = false, topics }: Props = $props();

  const status = $derived.by(() => {
    const labs = `${track.lab_count} lab${track.lab_count === 1 ? '' : 's'}`;
    if (!track.has_path) return track.lab_count ? `${labs}, path coming soon` : 'Coming soon';
    return track.labs_done ? `${track.labs_done} of ${track.lab_count} path labs done` : `${labs} in the path`;
  });
</script>

<!-- A track without a path has no page to open yet. -->
<svelte:element
  this={track.has_path ? 'a' : 'div'}
  class={['track', topics && 'large']}
  href={track.has_path ? `/tracks/${track.id}` : undefined}
  style:--color={track.color}
>
  {#if cableIn}<span class="plug in"></span>{/if}
  {#if cableOut}<span class="plug out"></span>{/if}
  <h3>{track.name}</h3>
  {#if track.mine}<span class="joined">In my tracks</span>{/if}
  <p class="summary">{track.summary}</p>
  {#if topics}
    <ul>
      {#each topics as topic}<li>{topic}</li>{/each}
    </ul>
  {/if}
  <p class="status">{status}</p>
</svelte:element>

<style>
  .track {
    position: relative;
    display: flex;
    flex-direction: column;
    height: 100%;
    min-height: 128px;
    padding: 18px 22px 16px;
    border: 1px solid var(--line);
    border-radius: 12px;
    background: var(--background);
    color: var(--ink);
    text-decoration: none;
    overflow: hidden;
  }
  a.track:hover {
    border-color: var(--ink);
  }
  .plug {
    position: absolute;
    top: 50%;
    width: 9px;
    height: 30px;
    margin-top: -15px;
    background: var(--color);
  }
  .in {
    left: 0;
    border-radius: 0 3px 3px 0;
  }
  .out {
    right: 0;
    border-radius: 3px 0 0 3px;
  }
  h3 {
    font-size: 19px;
  }
  .joined {
    align-self: flex-start;
    margin-top: 4px;
    padding: 2px 8px;
    border-radius: 6px;
    background: var(--accent-soft);
    color: var(--accent);
    font-size: 14px;
    font-weight: 600;
  }
  .large h3 {
    font-size: 26px;
  }
  .summary {
    margin-top: 5px;
    color: var(--muted);
    font-size: 15px;
  }
  ul {
    margin-top: 16px;
    padding-left: 20px;
    font-size: 17px;
    line-height: 1.9;
  }
  .large .summary {
    font-size: 17px;
  }
  .status {
    margin-top: auto;
    padding-top: 10px;
    font-size: 14px;
    font-weight: 600;
  }
  div .status {
    color: var(--muted);
  }
  /* The cards stand below each other, with the cable between them. */
  @media (max-width: 860px) {
    .plug {
      display: none;
    }
  }
</style>
