<script lang="ts">
  import LabDiagram from '#lib/components/LabDiagram.svelte';
  import MyTracksSummary from '#lib/components/MyTracksSummary.svelte';
  import TrackMap from '#lib/components/TrackMap.svelte';
  import { itemAddress, useTrack, type Diagram, type Session } from '#lib/api.ts';
  import { countDone, goTo, whySuggested } from '#lib/progress.ts';

  let { data } = $props();

  const running = $derived(data.sessions[0]);
  // The track used last leads the page, unless a lab is running.
  // Extra practice only leads when no path has anything new left.
  const leading = $derived(
    data.myTracks.find((track) => track.next && !['extra', 'practice', 'known'].includes(track.next.reason)) ??
      data.myTracks.find((track) => track.next)
  );
  const started = $derived(data.tracks.find((track) => track.labs_done && track.has_path));
  const first = $derived(started ?? data.tracks.find((track) => track.has_path));

  const labAddress = (session: Session) =>
    session.status === 'ready' ? `/sessions/${session.id}` : `/labs/${session.lab.id}`;
  function whereItStands(session: Session) {
    if (session.status === 'building') return 'The lab is starting.';
    if (session.status === 'failed') return 'The lab could not start.';
    if (session.mode === 'challenge' || !session.step_count) return 'The lab is still running.';
    if (session.step >= session.step_count) return 'You’ve done every step. The lab is still running.';
    return `You’re on step ${session.step + 1} of ${session.step_count}. The lab is still running.`;
  }

  const lastBackup = $derived(data.status.backups?.last);
  const day = (time: string) => new Date(time).toLocaleDateString('en', { dateStyle: 'long' });

  const EXAMPLE: Diagram = {
    devices: [
      { name: 'R1', x: 0, y: 50, kind: 'router', console: '', checkpoints: false },
      { name: 'SW1', x: 100, y: 50, kind: 'switch', console: '', checkpoints: false },
      { name: 'USER_PC', x: 200, y: 0, kind: 'computer', console: '', checkpoints: false },
      { name: 'MGMT_PC', x: 200, y: 100, kind: 'computer', console: '', checkpoints: false }
    ],
    links: [
      { a: 'R1', a_port: '', b: 'SW1', b_port: '' },
      { a: 'SW1', a_port: '', b: 'USER_PC', b_port: '' },
      { a: 'SW1', a_port: '', b: 'MGMT_PC', b_port: '' }
    ]
  };
</script>

<svelte:head><title>NetOps Labs</title></svelte:head>

<main class="page">
  {#if data.status.backups?.working === false}
    <p class="notice" role="status">
      <strong>Backups have stopped working.</strong>
      {lastBackup ? `The last one is from ${day(lastBackup)}.` : 'There are none yet.'}
      Labs still work. Please tell the person who runs this site.
    </p>
  {/if}
  <section class="banner" id="running">
    <div class="words">
      {#if running}
        <p class="eyebrow">Pick up where you left off</p>
        <h1>{running.lab.title}</h1>
        <p>
          {#if running.lab.place}{running.lab.place.track_name}, {running.lab.place.module}.{/if}
          {whereItStands(running)}
        </p>
        <div class="buttons">
          <a class="light" href={labAddress(running)}>{running.status === 'ready' ? 'Resume lab' : 'Go to the lab'}</a>
          {#if running.lab.place}<a class="outline" href="/tracks/{running.lab.place.track}">See the track</a>{/if}
        </div>
        {#each data.sessions.slice(1) as session (session.id)}
          <p>Also running: <a href={labAddress(session)}>{session.lab.title}</a></p>
        {/each}
      {:else if leading?.next}
        <p class="eyebrow">{leading.last ? 'Pick up where you left off' : 'Ready when you are'}</p>
        <h1>{leading.next.title}</h1>
        <p>{leading.name}. {whySuggested(leading.next)} {countDone(leading)}.</p>
        <div class="buttons">
          <a class="light" href={itemAddress(leading.next)} onclick={() => useTrack(leading.id)}>
            {goTo(leading.next)}
          </a>
          <a class="outline" href="/tracks/{leading.id}">See the track</a>
        </div>
      {:else}
        <h1>Learn IT by fixing real things</h1>
        <p>
          Each lab gives you real machines and a problem from the job, with hints when you want them. Labs with
          Guided steps also explain what to type and why. You can’t break anything that matters.
        </p>
        {#if first}
          <div class="buttons">
            <a class="light" href="/tracks/{first.id}">{started ? 'Continue' : 'Start with'} {first.name}</a>
          </div>
        {/if}
      {/if}
    </div>
    <div class="picture"><LabDiagram diagram={running?.lab.diagram ?? EXAMPLE} /></div>
  </section>

  {#if data.myTracks.length}
    <MyTracksSummary tracks={data.myTracks} />
  {/if}

  <h2>Choose a track</h2>
  <p class="muted introduction">
    Follow a cable from left to right. Each track gets you ready for the one it connects to.
  </p>
  <TrackMap tracks={data.tracks} />
</main>

<style>
  main {
    padding-top: 28px;
  }
  .notice {
    margin-bottom: 20px;
    padding: 14px 18px;
    border-left: 4px solid var(--bad);
    border-radius: 6px;
    background: var(--surface);
  }
  .banner {
    display: grid;
    grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
    border-radius: 18px;
    background: var(--banner);
    color: #fff;
    overflow: hidden;
  }
  .words {
    display: flex;
    flex-direction: column;
    align-items: flex-start;
    justify-content: center;
    gap: 12px;
    padding: clamp(24px, 3.4vw, 46px);
  }
  .words p {
    color: var(--banner-text);
    font-size: 17px;
  }
  .words .eyebrow,
  .words p a {
    color: var(--banner-link);
  }
  .eyebrow {
    font-weight: 600;
  }
  h1 {
    font-size: clamp(30px, 3.6vw, 47px);
  }
  .buttons {
    display: flex;
    flex-wrap: wrap;
    gap: 12px;
    margin-top: 10px;
  }
  .buttons a {
    display: inline-flex;
    align-items: center;
    min-height: 48px;
    padding: 0 20px;
    border: 1px solid #6ea6ab;
    border-radius: 9px;
    font-weight: 650;
    text-decoration: none;
  }
  .buttons .light {
    background: #fff;
    border-color: #fff;
    color: var(--banner);
  }
  .buttons .outline {
    color: #fff;
  }
  .buttons .outline:hover {
    border-color: #fff;
  }
  .picture {
    min-height: 290px;
  }
  main > h2 {
    margin-top: 52px;
    font-size: 32px;
  }
  .introduction {
    margin: 8px 0 24px;
    font-size: 17px;
  }
  @media (max-width: 860px) {
    .banner {
      grid-template-columns: minmax(0, 1fr);
    }
  }
</style>
