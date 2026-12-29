<script lang="ts">
  import { invalidate } from '$app/navigation';
  import { page } from '$app/state';
  import {
    guidedLabsAddress,
    itemAddress,
    joinTrack,
    leaveTrack,
    messageOf,
    useTrack,
    type Item,
    type Module,
    type PathItem
  } from '#lib/api.ts';

  import PathBar from '#lib/components/PathBar.svelte';
  import { countDone, goTo, pathIsDone, timeLeft, whySuggested } from '#lib/progress.ts';

  let { data } = $props();

  const track = $derived(data.track);
  const items = $derived(track.modules.flatMap((module) => module.items));
  const next = $derived(track.next);
  // Labs to come back to, besides the suggested one and one that runs now.
  const unsolved = $derived(items.filter((item) => item.tried && item.id !== next?.id));
  const running = $derived(data.sessions.find((session) => session.lab.place?.track === track.id));

  // Tells the site which track this is, so a lab that is in several leads back here.
  // Looking at a joined track also puts it first on the home page.
  const visited = $derived(track.id);
  $effect(() => {
    if (visited) useTrack(visited).catch(() => {});
  });

  let busy = $state(false);
  let problem = $state('');
  async function change(action: (id: string) => Promise<void>) {
    busy = true;
    problem = '';
    try {
      await action(track.id);
      await invalidate('tracks:mine');
    } catch (error) {
      problem = messageOf(error);
    } finally {
      busy = false;
    }
  }

  const guidedCount = $derived(items.filter((item) => item.guided).length);
  const onlyGuided = $derived(page.url.searchParams.get('show') === 'guided');
  const shownIn = (module: Module) => module.items.filter((item) => item.guided || !onlyGuided);
  const shownModules = $derived(track.modules.filter((module) => shownIn(module).length));

  const labsIn = (module: Module) => module.items.filter((item) => item.kind === 'lab');
  const isDone = (module: Module) => module.items.every((item) => item.done);
  const isCurrent = (module: Module) => next?.module === module.title;
  function progressOf(module: Module) {
    if (isDone(module)) return 'Done';
    const labs = labsIn(module);
    const done = labs.filter((lab) => lab.done).length;
    const count = done ? `${done} of ${labs.length} labs` : `${labs.length} labs`;
    const minutes = module.items.reduce((total, item) => total + item.minutes, 0);
    return `${count}, ${minutes < 90 ? `${minutes} min` : `${Math.round(minutes / 60)} h`}`;
  }

  // A long list of extra labs starts short.
  const EXTRA_AT_FIRST = 6;
  let allExtraFor = $state('');
  const extra = $derived(
    allExtraFor === track.id ? track.extra_practice : track.extra_practice.slice(0, EXTRA_AT_FIRST)
  );
  const extraDone = $derived(track.extra_practice.filter((item) => item.done).length);

  // The module that holds the next item starts open.
  let chosen = $state<Record<string, string>>({});
  const open = $derived(chosen[track.id] ?? (track.modules.find(isCurrent) ?? track.modules[0])?.title);
</script>

<svelte:head><title>{track.name} | NetOps Labs</title></svelte:head>

{#snippet guidedTag()}
  {' '}<span class="tag">Guided</span>
{/snippet}
{#snippet triedTag()}
  {' '}<span class="tag tried">Not solved yet</span>
{/snippet}
{#snippet row(item: PathItem)}
  <a class={['item', { next: item.id === next?.id && item.kind === next.kind, done: item.done }]} href={itemAddress(item)}>
    <span class="mark {item.kind}">
      {#if item.kind === 'lesson'}
        <svg aria-hidden="true" width="14" height="14" viewBox="0 0 14 14"><path d="M3 4h8M3 7h8M3 10h5" /></svg>
      {:else if item.done}✓{/if}
    </span>
    <span>{item.title}{#if item.guided}{@render guidedTag()}{/if}{#if item.tried}{@render triedTag()}{/if}{#if item.done}<span class="for-readers">, done</span>{/if}</span>
    <span class="small topic">{item.kind === 'lesson' ? 'Lesson' : item.topic}</span>
    <span class="small minutes">{item.minutes} min</span>
  </a>
{/snippet}

<div class="banner">
  <div>
    <a href="/">All tracks</a>
    <h1>{track.name}</h1>
    <p class="introduction">{track.introduction || track.summary}</p>
    {#if track.modules.length}
      <div class="progress"><PathBar {track} /></div>
      <p>{countDone(track)}, {timeLeft(track)}</p>
      <div class="mine">
        {#if track.mine}
          <span>In <a href="/my-tracks">my tracks</a></span>
          <button type="button" disabled={busy} onclick={() => change(leaveTrack)}>Leave this track</button>
        {:else}
          <button type="button" class="join" disabled={busy} onclick={() => change(joinTrack)}>Add to my tracks</button>
        {/if}
      </div>
      {#if problem}<p role="alert">{problem}</p>{/if}
    {/if}
  </div>
</div>

<main class="page">
  <div id="labs">
    {#if track.lab_count}
      <p class="filter">
        <span>
          {guidedCount} of {track.lab_count} labs in the path have <span class="tag">Guided</span> steps so far. The others are Challenge
          only.
        </span>
        {#if onlyGuided}
          <a class="button" href="/tracks/{track.id}" data-sveltekit-noscroll>Show all labs</a>
        {:else if guidedCount}
          <a class="button" href={guidedLabsAddress(track.id)} data-sveltekit-noscroll>Show only Guided labs</a>
        {/if}
      </p>
    {/if}
    <ol class="plain-list">
      {#each shownModules as module (module.title)}
        {const isOpen = $derived(onlyGuided || module.title === open)}
        <li class={{ done: isDone(module), current: isCurrent(module) }}>
          <h2>
            <button
              type="button"
              aria-expanded={isOpen}
              disabled={onlyGuided}
              onclick={() => (chosen[track.id] = isOpen ? '' : module.title)}
            >
              <span class="number">{isDone(module) ? '✓' : track.modules.indexOf(module) + 1}</span>
              <span class="name">
                {module.title}
                {#if module.known && !isDone(module)}<span class="tag">You know this</span>{/if}
              </span>
              <span class="count">{progressOf(module)}</span>
            </button>
          </h2>
          <div class="inside">
            <p class="muted">{module.goal}</p>
            {#if isOpen}
              <div class="items">{#each shownIn(module) as item (item.id)}{@render row(item)}{/each}</div>
            {/if}
          </div>
        </li>
      {:else}
        <li class="muted">The path for this track is still being written.</li>
      {/each}
    </ol>
  </div>

  <aside>
    {#if running}
      <section class="up-next">
        <h2>Up next</h2>
        <p class="title">{running.lab.title}</p>
        <p>
          {#if running.status !== 'ready'}
            Starting up
          {:else if running.mode === 'guided' && running.step < running.step_count}
            Step {running.step + 1} of {running.step_count}, still running
          {:else}
            Still running
          {/if}
        </p>
        <a class="button primary" href={running.status === 'ready' ? `/sessions/${running.id}` : `/labs/${running.lab.id}`}>
          Resume lab
        </a>
      </section>
    {:else if next}
      <section class="up-next">
        <h2>Suggested next</h2>
        <p class="title">{next.title}</p>
        <p>{whySuggested(next)}</p>
        <p>A {next.kind}, about {next.minutes} minutes</p>
        <a class="button primary" href={itemAddress(next)}>{goTo(next)}</a>
      </section>
    {/if}
    {#if track.skill_check && !pathIsDone(track)}
      <section>
        <h2>{track.skill_check.taken ? 'Skill check' : 'Not sure where to start?'}</h2>
        <p class="muted">
          {#if track.skill_check.taken}
            The suggestions follow your last result. You can take it again at any time.
          {:else}
            Answer {track.skill_check.question_count} quick questions, and we’ll suggest a module. It takes about
            {track.skill_check.minutes} minutes.
          {/if}
        </p>
        <a class="button check" href="/tracks/{track.id}/skill-check">
          {track.skill_check.taken ? 'Take it again' : 'Take the skill check'}
        </a>
      </section>
    {/if}
    {#if pathIsDone(track) && track.leads_to.length}
      <section>
        <h2>Tracks to take after this one</h2>
        <ul class="plain-list">
          {#each track.leads_to as after (after.id)}<li><a href="/tracks/{after.id}">{after.name}</a></li>{/each}
        </ul>
      </section>
    {/if}
    {#if unsolved.length}
      <section>
        <h2>Not solved yet</h2>
        <p class="muted">Labs you tried. Come back to them when you like.</p>
        <ul class="plain-list">
          {#each unsolved as item (item.id)}<li><a href={itemAddress(item)}>{item.title}</a></li>{/each}
        </ul>
      </section>
    {/if}
    {#if track.extra_practice.length}
      <section>
        <h2>Extra practice</h2>
        <p class="muted">
          More labs for this track. Do them in any order.
          {#if extraDone}{extraDone} of {track.extra_practice.length} done.{/if}
        </p>
        <ul class="plain-list">
          {#each extra as item (item.id)}
            <li>
              <a href={itemAddress(item)}>
                <span>
                  {item.title}{#if item.guided}{@render guidedTag()}{/if}{#if item.tried}{@render triedTag()}{/if}
                  {#if item.done}<span class="good">✓ Done</span>{/if}
                </span>
              </a>
            </li>
          {/each}
        </ul>
        {#if extra.length < track.extra_practice.length}
          <button type="button" class="button" onclick={() => (allExtraFor = track.id)}>
            Show all {track.extra_practice.length}
          </button>
        {/if}
      </section>
    {/if}
  </aside>
</main>

<style>
  .banner {
    background: var(--banner);
    color: var(--banner-text);
  }
  .banner > div {
    max-width: 1240px;
    margin: 0 auto;
    padding: 40px 24px 44px;
  }
  .banner a {
    color: var(--banner-link);
  }
  .banner a:hover,
  h1 {
    color: #fff;
  }
  h1 {
    margin-top: 8px;
    font-size: clamp(36px, 4.6vw, 58px);
  }
  .introduction {
    max-width: 60ch;
    margin-top: 12px;
    font-size: 18px;
  }
  .mine {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 10px 16px;
    margin-top: 18px;
  }
  .mine button {
    min-height: 44px;
    padding: 0 18px;
    border: 1px solid #6ea6ab;
    border-radius: 9px;
    background: none;
    color: #fff;
    font-weight: 650;
  }
  .mine button:hover {
    border-color: #fff;
  }
  .mine .join {
    border-color: #fff;
    background: #fff;
    color: var(--banner);
  }
  .progress {
    --bar-gap: 5px;
    --bar-height: 12px;
    --bar-done: #2fc6d3;
    --bar-left: #2b585d;
    margin: 28px 0 10px;
  }

  main {
    display: grid;
    grid-template-columns: minmax(0, 1fr) 320px;
    gap: 56px;
    align-items: start;
  }
  .filter {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 10px 20px;
    margin-bottom: 20px;
  }
  .tag {
    padding: 2px 8px;
    border-radius: 6px;
    background: var(--accent-soft);
    color: var(--accent);
    font-size: 14px;
    font-weight: 600;
    white-space: nowrap;
  }
  .tried {
    background: var(--surface);
    color: var(--ink);
  }
  .good {
    color: var(--good);
    font-size: 14px;
    font-weight: 600;
    white-space: nowrap;
  }
  .next .tag {
    background: var(--background);
  }
  ol > li {
    position: relative;
    padding-bottom: 18px;
  }
  /* The cable between the module numbers. */
  ol > li:not(:last-child)::before {
    content: '';
    position: absolute;
    left: 19px;
    top: 44px;
    bottom: -14px;
    width: 6px;
    background: var(--line);
  }
  ol > li.done:not(:last-child)::before {
    background: var(--cable);
  }
  h2 button {
    display: grid;
    grid-template-columns: 44px minmax(0, 1fr) auto;
    gap: 18px;
    align-items: center;
    width: 100%;
    min-height: 64px;
    padding: 10px 0;
    border: 0;
    background: none;
    text-align: left;
  }
  .number {
    position: relative;
    display: grid;
    place-items: center;
    width: 44px;
    height: 44px;
    border: 3px solid var(--line);
    border-radius: 50%;
    background: var(--background);
    font-size: 18px;
    font-weight: 700;
  }
  .current .number {
    border-color: var(--button);
    background: var(--button);
    color: var(--button-text);
  }
  .done .number {
    border-color: var(--cable);
    background: var(--cable);
    color: var(--on-cable);
  }
  .name {
    font-size: 23px;
    font-weight: 650;
    letter-spacing: -0.015em;
    line-height: 1.2;
  }
  .count {
    color: var(--muted);
    font-size: 15px;
    font-weight: 500;
  }
  .inside {
    padding-left: 62px;
  }
  .items {
    margin: 14px 0 10px -12px;
  }
  .item {
    display: grid;
    grid-template-columns: 28px minmax(0, 1fr) 150px 60px;
    gap: 14px;
    align-items: center;
    min-height: 50px;
    padding: 6px 14px 6px 12px;
    border-radius: 9px;
    color: var(--ink);
    font-weight: 450;
    text-decoration: none;
  }
  .item:hover {
    background: var(--surface);
  }
  .item.next {
    background: var(--accent-soft);
    font-weight: 650;
  }
  .mark {
    display: grid;
    place-items: center;
    width: 24px;
    height: 24px;
    border: 2px solid var(--line);
    border-radius: 50%;
    color: var(--muted);
    font-size: 13px;
    font-weight: 700;
  }
  .mark.lesson {
    border-radius: 5px;
  }
  .mark path {
    fill: none;
    stroke: currentColor;
    stroke-width: 1.8;
    stroke-linecap: round;
  }
  .next .mark {
    border-color: var(--accent);
  }
  .item.done .mark {
    border-color: var(--cable);
    background: var(--cable);
    color: var(--on-cable);
  }
  .small {
    color: var(--muted);
    font-size: 15px;
    font-weight: 400;
  }
  .minutes {
    text-align: right;
  }
  .for-readers {
    position: absolute;
    width: 1px;
    height: 1px;
    overflow: hidden;
    clip-path: inset(50%);
  }

  aside {
    display: grid;
    gap: 30px;
  }
  aside h2 {
    margin-bottom: 6px;
    font-size: 19px;
  }
  .up-next {
    padding: 22px;
    border-radius: 14px;
    background: var(--accent-soft);
  }
  .up-next h2 {
    font-size: 16px;
    font-weight: 600;
    letter-spacing: 0;
  }
  .up-next .title {
    margin-bottom: 6px;
    font-size: 22px;
    font-weight: 650;
    line-height: 1.2;
    letter-spacing: -0.015em;
  }
  .up-next .button {
    width: 100%;
    margin-top: 16px;
  }
  .check {
    margin-top: 12px;
  }
  aside li a {
    display: flex;
    align-items: center;
    min-height: 44px;
    padding: 4px 0;
  }
  @media (max-width: 860px) {
    main {
      grid-template-columns: minmax(0, 1fr);
      gap: 32px;
    }
    aside {
      order: -1;
    }
    h2 button {
      gap: 12px;
    }
    .inside {
      position: relative;
      padding: 8px 0;
      background: var(--background);
    }
    .items {
      margin-inline: -12px;
    }
    .item {
      grid-template-columns: 26px minmax(0, 1fr) auto;
      gap: 10px;
    }
    .topic {
      display: none;
    }
  }
</style>
