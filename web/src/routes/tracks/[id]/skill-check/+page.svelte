<script lang="ts">
  import SkillCheck from '#lib/components/SkillCheck.svelte';

  let { data } = $props();
</script>

<svelte:head><title>Skill check, {data.check.track_name} | NetOps Labs</title></svelte:head>

<main class="page">
  <a href="/tracks/{data.trackId}">{data.check.track_name}</a>
  {#key data.trackId}<SkillCheck trackId={data.trackId} check={data.check} />{/key}
</main>

<style>
  main {
    max-width: 800px;
  }
</style>
