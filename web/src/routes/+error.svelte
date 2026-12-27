<script lang="ts">
  import { page } from '$app/state';
</script>

<svelte:head><title>Something went wrong | NetOps Labs</title></svelte:head>

<main class="page">
  <h1>{page.status === 404 ? 'We couldn’t find that page' : 'Something went wrong'}</h1>
  <p class="muted">{page.error?.message}</p>
  <p><a class="button" href="/">Back to all tracks</a></p>
</main>

<style>
  main {
    display: grid;
    gap: 16px;
  }
</style>
