<script lang="ts">
  import '@fontsource-variable/schibsted-grotesk/wght.css';
  import '@fontsource/jetbrains-mono/latin-400.css';
  import '@fontsource/jetbrains-mono/latin-600.css';
  import '../app.css';
  import { page } from '$app/state';
  import SiteHeader from '#lib/components/SiteHeader.svelte';

  let { data, children } = $props();

  // The lab page fills the window and has a header of its own.
  const isLab = $derived(page.route.id === '/sessions/[id]' && !page.error);
</script>

{#if !isLab}<SiteHeader sessions={data.sessions} joined={data.mine.length > 0} />{/if}
{@render children()}
