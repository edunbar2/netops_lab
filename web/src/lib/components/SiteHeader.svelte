<script lang="ts">
  import { page } from '$app/state';
  import type { Session } from '#lib/api.ts';
  import Logo from './Logo.svelte';
  import ThemeButton from './ThemeButton.svelte';

  let { sessions, track }: { sessions: Session[]; track: string | null } = $props();

  const current = (address: string) => (page.url.pathname === address ? 'page' : undefined);
  const labAddress = $derived(
    sessions[0]?.status === 'ready' ? `/sessions/${sessions[0].id}` : `/labs/${sessions[0]?.lab.id}`
  );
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
  .light {
    width: 9px;
    height: 9px;
    border-radius: 50%;
    background: var(--cable);
  }
</style>
