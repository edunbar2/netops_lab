<script lang="ts">
  import Requirements from '#lib/components/Requirements.svelte';
  import { goto, invalidate } from '$app/navigation';
  import { finishLab, guidedLabsAddress, itemAddress, messageOf, readSession, startLab, type Mode, type Session } from '#lib/api.ts';
  import BuildProgress from '#lib/components/BuildProgress.svelte';

  let { data } = $props();
  const lab = $derived(data.lab);
  const deviceCount = $derived(lab.diagram.devices.length);

  let wantedMode = $state<Mode>('guided');
  // Without written steps there is nothing to guide with.
  const mode = $derived<Mode>(lab.guided ? wantedMode : 'challenge');

  // What this page knows is newer than what the site loaded with.
  let latest = $state<Session>();
  const listed = $derived(data.sessions.find((session) => session.lab.id === lab.id));
  const session = $derived(latest?.lab.id === lab.id ? latest : listed);
  const running = $derived(session && session.status !== 'removed' ? session : undefined);
  const other = $derived(data.sessions.find((each) => each.lab.id !== lab.id));

  let busy = $state(false);
  let problem = $state('');

  async function attempt(action: () => Promise<void>) {
    busy = true;
    problem = '';
    try {
      await action();
    } catch (error) {
      problem = messageOf(error);
    } finally {
      busy = false;
    }
  }
  const start = () =>
    attempt(async () => {
      latest = await startLab(lab.id, mode);
      await invalidate('labs:running');
    });
  const remove = (another: Session) =>
    attempt(async () => {
      latest = await finishLab(another.id, another.notes, false);
      await invalidate('labs:running');
    });

  // Follow the lab while it starts.
  const following = $derived(running?.status === 'building' ? running.id : undefined);
  $effect(() => {
    if (!following) return;
    const id = following;
    const timer = setInterval(async () => {
      try {
        const now = await readSession(id);
        if (following !== id) return;
        latest = now;
        problem = '';
        if (now.status !== 'building') await invalidate('labs:running');
      } catch (error) {
        problem = messageOf(error);
      }
    }, 1000);
    return () => clearInterval(timer);
  });

  const readyCount = $derived(
    Object.values(running?.device_states ?? {}).filter((state) => state === 'ready').length
  );
</script>

<svelte:head><title>{lab.title} | NetOps Labs</title></svelte:head>

<main class="page with-panel">
  <article>
    {#if lab.place}<a href="/tracks/{lab.place.track}">{lab.place.track_name}, {lab.place.module}</a>{/if}
    <h1>{lab.title}</h1>
    <p>{lab.situation}</p>
    <Requirements requirements={lab.requirements} />
    {#if !lab.rewritten}
      <p class="muted">This lab still has its older, shorter description. A full rewrite is on its way.</p>
    {/if}
    {#if (running?.mode ?? mode) === 'challenge' && lab.guided}
      <h2>What this teaches</h2>
      <p>We’ll tell you when you finish, so the topic doesn’t give away the cause.</p>
    {:else if lab.teaches}
      <h2>What this teaches</h2>
      <p>
        {lab.teaches}.
        {#if lab.lesson}
          If this is new to you, or it’s been a while, read
          <a href={itemAddress(lab.lesson)}>{lab.lesson.title}</a> first. It takes about {lab.lesson.minutes} minutes.
        {/if}
      </p>
      {#if lab.outcomes.length}
        <h2>After this lab you can</h2>
        <ul>{#each lab.outcomes as outcome}<li>{outcome}</li>{/each}</ul>
      {/if}
    {/if}
    {#each lab.notes as note}<p class="muted">{note}</p>{/each}
  </article>

  <aside class="card">
    <div>
      <h2>Your lab</h2>
      <p class="muted">About {lab.minutes} minutes, {deviceCount} device{deviceCount === 1 ? '' : 's'}</p>
      <p class="muted">
        {lab.checked ? 'Can check your work' : 'Can’t check your work yet, so you test it yourself'}
      </p>
    </div>

    {#if running}
      <p class="status" aria-live="polite">
        {#if running.status === 'building'}
          Starting your lab, {readyCount} of {deviceCount} ready
        {:else if running.status === 'ready'}
          {running.problems.length ? 'Your lab is running, with a problem' : 'Your lab is ready'}
        {:else}
          Your lab could not start
        {/if}
      </p>
      <BuildProgress session={running} />
      {#if running.problems.length}
        <div class="problem">
          <h3>What went wrong</h3>
          {#each running.problems as text}<p>{text}</p>{/each}
        </div>
      {/if}
      {#if running.status === 'ready'}
        <button class="button primary big" type="button" onclick={() => goto(`/sessions/${running.id}`)}>
          Open the lab
        </button>
      {:else if running.status === 'failed'}
        <button class="button primary big" type="button" disabled={busy} onclick={() => remove(running)}>
          {busy ? 'Removing what was built…' : 'Remove it so I can try again'}
        </button>
      {:else}
        <p class="muted small">Keep reading while it starts. The lab waits for you.</p>
        <button class="button" type="button" disabled={busy} onclick={() => remove(running)}>
          {busy ? 'Stopping and removing…' : 'Cancel and remove'}
        </button>
      {/if}
    {:else}
      {#if other}
        <p class="muted">
          <a href={other.status === 'ready' ? `/sessions/${other.id}` : `/labs/${other.lab.id}`}>{other.lab.title}</a>
          is still running. If you’re done with it, finish it first, so that its devices don’t slow this lab down.
        </p>
      {/if}
      <fieldset>
        <legend>How do you want to take it?</legend>
        <label class={lab.guided ? undefined : 'unavailable'}>
          <input type="radio" name="mode" value="guided" disabled={!lab.guided} checked={mode === 'guided'}
            onchange={() => (wantedMode = 'guided')} />
          <span>
            <b>Guided</b>
            <span class="small">
              {lab.guided
                ? 'Every step explained, with what to type and what you should see.'
                : 'The steps for this lab aren’t written yet.'}
            </span>
          </span>
        </label>
        <label>
          <input type="radio" name="mode" value="challenge" checked={mode === 'challenge'}
            onchange={() => (wantedMode = 'challenge')} />
          <span>
            <b>Challenge</b>
            <span class="small">Just the ticket. Hints open one at a time if you need them.</span>
          </span>
        </label>
      </fieldset>
      {#if !lab.guided && lab.place}
        <p class="small"><a href={guidedLabsAddress(lab.place.track)}>See the labs that have Guided steps</a></p>
      {/if}
      <button class="button primary big" type="button" disabled={busy} onclick={start}>Start lab</button>
    {/if}
    {#if problem}<p class="bad" role="alert">{problem}</p>{/if}
  </aside>
</main>

<style>
  article ul {
    padding-left: 22px;
  }
  article .muted {
    margin-top: 16px;
    font-size: 16px;
  }
  aside {
    display: grid;
    gap: 16px;
  }
  aside h2 {
    margin-bottom: 6px;
    font-size: 25px;
  }
  .status {
    font-size: 18px;
    font-weight: 650;
  }
  .small {
    font-size: 15px;
  }
  .big {
    min-height: 50px;
    font-size: 17px;
  }
  fieldset {
    display: grid;
    gap: 10px;
    padding: 0;
    border: 0;
  }
  legend {
    margin-bottom: 8px;
    font-weight: 600;
  }
  label {
    display: flex;
    gap: 12px;
    padding: 14px;
    border: 1.5px solid var(--line);
    border-radius: 12px;
    cursor: pointer;
  }
  label:has(:checked) {
    border-color: var(--cable);
    background: var(--accent-soft);
  }
  label.unavailable {
    color: var(--muted);
    cursor: default;
  }
  label > span > * {
    display: block;
  }
  input {
    flex: none;
    width: 20px;
    height: 20px;
    margin: 2px 0 0;
    accent-color: var(--accent);
  }
  .bad {
    color: var(--bad);
  }
</style>
