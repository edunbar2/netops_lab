<script lang="ts">
  import '@fontsource-variable/schibsted-grotesk/wght.css';
  import '@fontsource/jetbrains-mono/latin-400.css';
  import '@fontsource/jetbrains-mono/latin-600.css';
  import '../app.css';
  import { page } from '$app/state';
  import { lastTrack } from '#lib/browser.ts';
  import SiteHeader from '#lib/components/SiteHeader.svelte';

  let { data, children } = $props();

  // The lab page fills the window and has a header of its own.
  const isLab = $derived(page.route.id === '/sessions/[id]' && !page.error);
  let track = $state(lastTrack.get());
  $effect(() => {
    if (page.route.id === '/tracks/[id]' && page.params.id && !page.error) {
      track = page.params.id;
      lastTrack.set(page.params.id);
    }
  });
</script>

{#if !isLab}<SiteHeader sessions={data.sessions} {track} />{/if}
{@render children()}
