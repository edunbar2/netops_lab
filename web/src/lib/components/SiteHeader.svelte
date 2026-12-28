<script lang="ts">
  import { goto } from '$app/navigation';
  import { page } from '$app/state';
  import type { Session } from '#lib/api.ts';
  import Logo from './Logo.svelte';
  import ThemeButton from './ThemeButton.svelte';

  let { sessions, track }: { sessions: Session[]; track: string | null } = $props();

  const current = (address: string) => (page.url.pathname === address ? 'page' : undefined);
  const labAddress = $derived(
    sessions[0]?.status === 'ready' ? `/sessions/${sessions[0].id}` : `/labs/${sessions[0]?.lab.id}`
  );
  // The search page keeps its own, larger box, so there is only one search on that page.
  const showSearch = $derived(page.url.pathname !== '/search');

  function look(event: SubmitEvent) {
    event.preventDefault();
    const words = String(new FormData(event.currentTarget as HTMLFormElement).get('q') ?? '').trim();
    void goto(words ? `/search?q=${encodeURIComponent(words)}` : '/search');
  }
</script>

<header>
  <div>
    <a class="home" href="/"><Logo />NetOps Labs</a>
    <nav aria-label="Main">
      <a class="quiet" href="/" aria-current={current('/')}>Tracks</a>
      {#if track}
        <a class="quiet" href="/tracks/{track}" aria-current={current(`/tracks/${track}`)}>My track</a>
      {/if}
    </nav>
    {#if showSearch}
      <form class="search" role="search" action="/search" method="get" onsubmit={look}>
        <label class="for-readers" for="header-search">Search labs</label>
        <input id="header-search" name="q" type="search" autocomplete="off" placeholder="VLAN, OSPF…" />
        <button type="submit">Search</button>
      </form>
    {/if}
    {#if sessions.length === 1}
      <a class="button" href={labAddress}><span class="light"></span>1 lab running</a>
    {:else if sessions.length}
      <a class="button" href="/#running"><span class="light"></span>{sessions.length} labs running</a>
    {/if}
    <ThemeButton />
  </div>
</header>

<style>
  header {
    border-bottom: 1px solid var(--line);
  }
  div {
    max-width: 1240px;
    margin: 0 auto;
    padding: 10px 24px;
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 6px 20px;
  }
  .home {
    display: flex;
    align-items: center;
    gap: 10px;
    min-height: 44px;
    color: var(--ink);
    font-size: 18px;
    font-weight: 700;
    text-decoration: none;
    white-space: nowrap;
  }
  nav {
    display: flex;
    gap: 4px;
    margin-right: auto;
  }
  .search {
    display: flex;
    gap: 6px;
    flex: 1 1 220px;
    max-width: 320px;
    min-width: 0;
  }
  .search input {
    flex: 1 1 auto;
    min-width: 0;
    min-height: 44px;
    padding: 0 12px;
    border: 1px solid var(--line);
    border-radius: 8px;
    background: var(--background);
  }
  .search input::placeholder {
    color: var(--muted);
  }
  .search button {
    flex: none;
    min-height: 44px;
    padding: 0 14px;
    border: 1px solid var(--line);
    border-radius: 8px;
    background: var(--surface);
    color: var(--ink);
    font-weight: 600;
  }
  .search button:hover {
    border-color: var(--ink);
  }
  .light {
    width: 9px;
    height: 9px;
    border-radius: 50%;
    background: var(--cable);
  }
  /* On a phone the box takes a row of its own, under the links. */
  @media (max-width: 700px) {
    .search {
      order: 9;
      flex-basis: 100%;
      max-width: none;
    }
  }
</style>
