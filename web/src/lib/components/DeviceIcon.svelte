<script lang="ts">
  let { kind, size = 30 }: { kind: string; size?: number } = $props();
</script>

<svg
  aria-hidden="true"
  width={size}
  height={size}
  viewBox="0 0 32 32"
  fill="none"
  stroke="currentColor"
  stroke-width="1.7"
  stroke-linecap="round"
  stroke-linejoin="round"
>
  {#if kind === 'router'}
    <circle cx="16" cy="16" r="12" />
    <path
      d="M16 6v7m-3-3 3 3 3-3M16 26v-7m-3 3 3-3 3 3M6 16h6m-3-3-3 3 3 3M26 16h-6m3-3 3 3-3 3"
    />
  {:else if kind === 'switch'}
    <rect x="3" y="8" width="26" height="16" rx="2.5" />
    <path d="M8 13h12m-3-2.5 3 2.5-3 2.5M24 19H12m3-2.5L12 19l3 2.5" />
  {:else if kind === 'firewall'}
    <rect x="4" y="6" width="24" height="20" rx="2" />
    <path d="M4 12.7h24M4 19.3h24M12 6v6.7M20 6v6.7M16 12.7v6.6M12 19.3V26M20 19.3V26" />
  {:else}
    <rect x="4" y="5" width="24" height="16" rx="2" />
    <path d="M12 27h8M16 21v6" />
  {/if}
</svg>
