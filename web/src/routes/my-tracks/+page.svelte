<script lang="ts">
  import MyTracks from '#lib/components/MyTracks.svelte';

  let { data } = $props();
</script>

<svelte:head><title>My tracks | NetOps Labs</title></svelte:head>

<main class="page">
  <h1>My tracks</h1>
  {#if data.myTracks.length}
    <p class="muted">The one you used last comes first.</p>
    <MyTracks tracks={data.myTracks} sessions={data.sessions} />
  {:else}
    <p>You haven’t added a track yet. <a href="/">Choose one</a> and add it, or just start one of its labs.</p>
  {/if}
</main>

<style>
  h1 {
    margin-bottom: 8px;
    font-size: 32px;
  }
  p {
    margin-bottom: 20px;
  }
</style>
