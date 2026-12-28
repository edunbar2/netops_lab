<script lang="ts">
  import { itemAddress, useTrack, type MyTrack, type Session } from '#lib/api.ts';
  import PathBar from '#lib/components/PathBar.svelte';
  import { countDone, goTo, pathIsDone, timeLeft, whySuggested } from '#lib/progress.ts';

  let { tracks, sessions }: { tracks: MyTrack[]; sessions: Session[] } = $props();

  const runningIn = (track: MyTrack) => sessions.find((session) => track.running.includes(session.id));
</script>

<section aria-label="My tracks">
  <ul class="plain-list">
    {#each tracks as track (track.id)}
      {const session = $derived(runningIn(track))}
      <li style:--color={track.color}>
        <h2><a href="/tracks/{track.id}">{track.name}</a></h2>
        <PathBar {track} />
        <p class="count">{countDone(track)}, {timeLeft(track)}</p>
        <dl>
          {#if track.last && track.last.id !== (session?.lab.id ?? track.next?.id)}
            <dt>Left off at</dt>
            <dd>{track.last.title}</dd>
          {/if}
          {#if session}
            <dt>Still running</dt>
            <dd>{session.lab.title}</dd>
          {:else if track.next}
            <dt>Suggested next</dt>
            <dd>
              {track.next.title}
              <span class="why">{whySuggested(track.next)} About {track.next.minutes} minutes.</span>
            </dd>
          {:else}
            <dt>Status</dt>
            <dd>You’ve done everything in this track</dd>
          {/if}
          {#if pathIsDone(track) && track.leads_to.length}
            <dt>Tracks to take after this one</dt>
            {#each track.leads_to as after (after.id)}<dd><a href="/tracks/{after.id}">{after.name}</a></dd>{/each}
          {/if}
        </dl>
        <details>
          <summary>Progress in each module</summary>
          <ol>
            {#each track.module_progress as module (module.title)}
              <li>
                <span>{module.title}</span>
                <span class="count">{module.done === module.count ? 'Done' : `${module.done} of ${module.count}`}</span>
              </li>
            {/each}
          </ol>
        </details>
        {#if session}
          <a class="button primary" href={session.status === 'ready' ? `/sessions/${session.id}` : `/labs/${session.lab.id}`}>
            Resume lab
          </a>
        {:else if track.next}
          <a class="button primary" href={itemAddress(track.next)} onclick={() => useTrack(track.id)}>
            {goTo(track.next)}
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
  ul > li {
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
  .why {
    display: block;
    color: var(--muted);
    font-size: 15px;
  }
  summary {
    min-height: 32px;
    color: var(--muted);
    font-size: 15px;
    cursor: pointer;
  }
  ol {
    display: grid;
    gap: 6px;
    margin: 4px 0 6px;
    padding: 0;
    list-style: none;
    font-size: 15px;
  }
  ol li {
    display: flex;
    justify-content: space-between;
    gap: 12px;
  }
  ol .count {
    white-space: nowrap;
  }
  .button {
    align-self: flex-start;
    margin-top: auto;
  }
</style>
