<script lang="ts">
  import { itemAddress, useTrack, type MyTrack, type Session } from '#lib/api.ts';

  let { tracks, sessions }: { tracks: MyTrack[]; sessions: Session[] } = $props();

  const runningIn = (track: MyTrack) => sessions.find((session) => track.running.includes(session.id));
</script>

<section aria-label="My tracks">
  <ul class="plain-list">
    {#each tracks as track (track.id)}
      {const session = $derived(runningIn(track))}
      <li style:--color={track.color}>
        <h2><a href="/tracks/{track.id}">{track.name}</a></h2>
        <div
          class="progress"
          role="img"
          aria-label="{track.labs_done} of {track.lab_count} labs done"
          style:--done="{(100 * track.labs_done) / Math.max(track.lab_count, 1)}%"
        ></div>
        <p class="count">{track.labs_done} of {track.lab_count} labs done</p>
        <dl>
          {#if track.last}
            <dt>Left off at</dt>
            <dd>{track.last.title}</dd>
          {/if}
          <dt>{track.next ? 'Next' : 'Status'}</dt>
          <dd>{track.next ? track.next.title : 'Everything in this path is done'}</dd>
        </dl>
        {#if session}
          <a class="button primary" href={session.status === 'ready' ? `/sessions/${session.id}` : `/labs/${session.lab.id}`}>
            Resume lab
          </a>
        {:else if track.next}
          <a class="button primary" href={itemAddress(track.next)} onclick={() => useTrack(track.id)}>
            {track.next.kind === 'lab' ? 'Go to the lab' : 'Read the lesson'}
          </a>
        {:else}
          <a class="button" href="/tracks/{track.id}">Look back over it</a>
        {/if}
      </li>
    {/each}
  </ul>
</section>

<style>
  ul {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));
    gap: 16px;
  }
  li {
    display: flex;
    flex-direction: column;
    gap: 10px;
    padding: 18px 22px;
    border: 1px solid var(--line);
    border-left: 9px solid var(--color);
    border-radius: 12px;
  }
  h2 {
    font-size: 21px;
  }
  h2 a {
    color: var(--ink);
    text-decoration: none;
  }
  h2 a:hover {
    text-decoration: underline;
  }
  .progress {
    height: 10px;
    border-radius: 5px;
    background: linear-gradient(90deg, var(--cable) var(--done), var(--line) var(--done));
  }
  .count,
  dt {
    color: var(--muted);
    font-size: 14px;
  }
  dl {
    margin: 0;
  }
  dt:not(:first-child) {
    margin-top: 8px;
  }
  dd {
    margin: 0;
  }
  .button {
    align-self: flex-start;
    margin-top: auto;
  }
</style>
