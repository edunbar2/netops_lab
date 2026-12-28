<script lang="ts">
  import { goto } from '$app/navigation';
  import {
    DIFFICULTY_CHOICES,
    TYPE_CHOICES,
    searchAddress,
    type Difficulty,
    type LabFilters,
    type LabType,
    type SearchResult
  } from '#lib/api.ts';

  let { data } = $props();

  const filters = $derived(data.filters);
  const results = $derived(data.results);
  const nothingChosen = $derived(!filters.q && !filters.difficulty && !filters.type && !filters.guided);
  const filtering = $derived(Boolean(filters.difficulty || filters.type || filters.guided));

  // The box and the filters as they are on screen. The address is the truth: a reload, Back, or a
  // search from anywhere else puts new words in the address and the controls follow them.
  let words = $state('');
  let difficulty = $state<Difficulty | ''>('');
  let type = $state<LabType | ''>('');
  let guided = $state(false);
  $effect(() => {
    words = filters.q;
    difficulty = filters.difficulty;
    type = filters.type;
    guided = filters.guided;
  });

  const difficultyName = (name: string) => DIFFICULTY_CHOICES.find((choice) => choice.value === name)?.label ?? name;
  const typeName = (name: string) => TYPE_CHOICES.find((choice) => choice.value === name)?.label ?? name;
  const where = (result: SearchResult) =>
    result.track ? [data.trackNames[result.track] ?? result.track, result.module].filter(Boolean).join(', ') : '';
  const count = (many: number) => (many === 1 ? '1 lab' : `${many} labs`);
  const withoutFilters = (keep: LabFilters) => searchAddress({ ...keep, difficulty: '', type: '', guided: false });

  function go(next: LabFilters) {
    // Keep the cursor in the box or the filter, and the page where it is, while the list changes.
    void goto(searchAddress(next), { reset: false });
  }
  function look(event: SubmitEvent) {
    event.preventDefault();
    go({ ...filters, q: words });
  }
</script>

<svelte:head><title>Find a lab | NetOps Labs</title></svelte:head>

<main class="page">
  <h1>Find a lab</h1>
  <p class="muted lede">
    A word from the title or the ticket is enough, or narrow it down by difficulty, kind and whether the lab has written
    steps.
  </p>

  <form class="controls" role="search" action="/search" method="get" onsubmit={look}>
    <p class="find">
      <label for="lab-search">Search labs</label>
      <span class="row">
        <input
          id="lab-search"
          name="q"
          type="search"
          autocomplete="off"
          placeholder="VLAN, OSPF…"
          bind:value={words}
        />
        <button class="button primary" type="submit">Search</button>
      </span>
    </p>
    <p class="pick">
      <label for="lab-difficulty">Difficulty</label>
      <select
        id="lab-difficulty"
        name="difficulty"
        bind:value={difficulty}
        onchange={(event) => go({ ...filters, q: words, difficulty: event.currentTarget.value as Difficulty | '' })}
      >
        <option value="">Any difficulty</option>
        {#each DIFFICULTY_CHOICES as choice (choice.value)}
          <option value={choice.value}>{choice.label}</option>
        {/each}
      </select>
    </p>
    <p class="pick">
      <label for="lab-type">Kind</label>
      <select
        id="lab-type"
        name="type"
        bind:value={type}
        onchange={(event) => go({ ...filters, q: words, type: event.currentTarget.value as LabType | '' })}
      >
        <option value="">Any kind</option>
        {#each TYPE_CHOICES as choice (choice.value)}
          <option value={choice.value}>{choice.label}</option>
        {/each}
      </select>
    </p>
    <p class="check">
      <input
        id="lab-guided"
        name="guided"
        type="checkbox"
        value="yes"
        bind:checked={guided}
        onchange={(event) => go({ ...filters, q: words, guided: event.currentTarget.checked })}
      />
      <label for="lab-guided">Guided steps only</label>
    </p>
  </form>

  <div class="found">
    <p role="status" aria-live="polite">
      {#if nothingChosen}
        {count(results.length)} in all
      {:else if results.length}
        {count(results.length)} found
      {:else}
        No labs found
      {/if}
    </p>
    {#if filtering}
      <a class="button" href={withoutFilters(filters)} data-sveltekit-noscroll>Clear the filters</a>
    {/if}
  </div>

  {#if results.length}
    <ol class="plain-list results">
      {#each results as result (result.id)}
        <li>
          <a class="result" href="/labs/{result.id}">
            <span class="title">
              <span>{result.title}</span>
              {#if result.guided}<span class="tag">Guided</span>{/if}
              {#if result.done}<span class="tag done">Done</span>{/if}
            </span>
            <span class="about">
              <span>{typeName(result.type)}</span>
              <span>{difficultyName(result.difficulty)}</span>
              <span>{result.minutes} min</span>
            </span>
            {#if where(result)}<span class="about">{where(result)}</span>{/if}
          </a>
        </li>
      {/each}
    </ol>
  {:else if nothingChosen}
    <p class="muted empty">There are no labs to show yet.</p>
  {:else}
    <div class="card empty">
      <h2>No lab matches that search</h2>
      <p class="muted">Try fewer words, or let the filters go, to see more labs.</p>
      <p><a class="button primary" href="/search">Clear the search and filters</a></p>
    </div>
  {/if}
</main>

<style>
  .lede {
    max-width: 62ch;
    margin: 8px 0 22px;
    font-size: 17px;
  }
  .controls {
    display: flex;
    flex-wrap: wrap;
    align-items: flex-end;
    gap: 14px 20px;
    margin-bottom: 24px;
    padding: 20px;
    border: 1px solid var(--line);
    border-radius: 16px;
  }
  .controls label {
    display: block;
    margin-bottom: 5px;
    font-weight: 600;
  }
  .find {
    flex: 1 1 320px;
    min-width: 0;
  }
  .row {
    display: flex;
    gap: 8px;
    min-width: 0;
  }
  input[type='search'] {
    flex: 1 1 auto;
    min-width: 0;
    min-height: 44px;
    padding: 0 12px;
    border: 1px solid var(--line);
    border-radius: 8px;
    background: var(--background);
  }
  input[type='search']::placeholder {
    color: var(--muted);
  }
  select {
    min-height: 44px;
    padding: 0 10px;
    border: 1px solid var(--line);
    border-radius: 8px;
    background: var(--background);
    color: var(--ink);
    font: inherit;
  }
  .check {
    display: flex;
    align-items: center;
    gap: 10px;
    min-height: 44px;
  }
  .check label {
    margin-bottom: 0;
    font-weight: 450;
  }
  .check input {
    flex: none;
    width: 20px;
    height: 20px;
    margin: 0;
    accent-color: var(--accent);
  }
  .found {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 10px 20px;
    margin-bottom: 12px;
    font-weight: 600;
  }
  .results {
    display: grid;
    gap: 8px;
  }
  .result {
    display: grid;
    gap: 4px;
    padding: 14px 16px;
    border: 1px solid var(--line);
    border-radius: 12px;
    color: var(--ink);
    text-decoration: none;
  }
  .result:hover {
    border-color: var(--ink);
    background: var(--surface);
  }
  .title {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 8px;
    font-size: 18px;
    font-weight: 650;
    line-height: 1.25;
  }
  .about {
    display: flex;
    flex-wrap: wrap;
    gap: 4px 14px;
    color: var(--muted);
    font-size: 15px;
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
  .tag.done {
    background: var(--surface);
    color: var(--good);
  }
  .empty {
    display: grid;
    gap: 10px;
  }
  .empty h2 {
    font-size: 22px;
  }
  @media (max-width: 700px) {
    .controls {
      padding: 16px;
    }
    .pick,
    .check {
      flex: 1 1 140px;
    }
  }
</style>
