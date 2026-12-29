<script lang="ts">
  /** A sentence in which `backquotes` mark commands and code. */
  let { text }: { text: string } = $props();
</script>

{#each text.split('`') as part, index (index)}{#if index % 2}<code>{part}</code>{:else}{part}{/if}{/each}
