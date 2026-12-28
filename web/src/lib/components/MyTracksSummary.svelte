<!-- The home page stays short however many tracks are joined. The rest is on the My tracks page. -->
<script lang="ts">
  import type { MyTrack } from '#lib/api.ts';

  let { tracks }: { tracks: MyTrack[] } = $props();

  const SHOWN = 3;
</script>

<section aria-labelledby="my-tracks-title">
  <div class="head">
    <h2 id="my-tracks-title">My tracks</h2>
    <a href="/my-tracks">{tracks.length > SHOWN ? `See all ${tracks.length}` : 'See details'}</a>
  </div>
  <ul class="plain-list">
    {#each tracks.slice(0, SHOWN) as track (track.id)}
      <li style:--color={track.color}>
        <a href="/tracks/{track.id}">{track.name}</a>
        <span>{track.labs_done} of {track.lab_count} labs done</span>
      </li>
    {/each}
  </ul>
</section>

<style>
  section {
    margin-top: 40px;
  }
  .head {
    display: flex;
    flex-wrap: wrap;
    align-items: baseline;
    gap: 6px 18px;
    margin-bottom: 14px;
  }
  h2 {
    font-size: 24px;
  }
  ul {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(260px, 1fr));
    gap: 12px;
  }
  li {
    display: grid;
    padding: 12px 18px;
    border: 1px solid var(--line);
    border-left: 9px solid var(--color);
    border-radius: 12px;
  }
  li a {
    color: var(--ink);
    font-size: 18px;
    font-weight: 650;
  }
  li span {
    color: var(--muted);
    font-size: 14px;
  }
</style>
