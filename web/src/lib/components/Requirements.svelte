<!-- What the learner is asked to build, with the names and addresses that the steps rely on. -->
<script lang="ts">
  let { requirements }: { requirements: string[] } = $props();
</script>

{#if requirements.length}
  <details open>
    <summary>Requirements</summary>
    <ul>
      {#each requirements as requirement}<li>{requirement}</li>{/each}
    </ul>
  </details>
{/if}

<style>
  details {
    margin: 12px 0 20px;
  }
  summary {
    min-height: 44px;
    display: flex;
    align-items: center;
    gap: 8px;
    font-weight: 700;
    cursor: pointer;
  }
  summary::after {
    content: '▾';
  }
  details:not([open]) summary::after {
    content: '▸';
  }
  ul {
    margin: 0;
    padding-left: 20px;
  }
  li + li {
    margin-top: 6px;
  }
</style>
