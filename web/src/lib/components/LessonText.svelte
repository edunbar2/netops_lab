<script lang="ts">
  import { Marked } from 'marked';
  import NetworkGroups from './NetworkGroups.svelte';

  let { text }: { text: string } = $props();

  // Lessons are plain Markdown. HTML in them is shown as text, never run.
  const escape = (html: string) => html.replace(/&/g, '&amp;').replace(/</g, '&lt;');
  const markdown = new Marked({ renderer: { html: (token) => escape(token.text) } });

  const parts = $derived(
    markdown.lexer(text).map((token) =>
      token.type === 'code' && token.lang === 'networks'
        ? { networks: token.text as string }
        : { html: markdown.parser([token]) }
    )
  );
</script>

<div>
  {#each parts as part}
    {#if part.networks !== undefined}
      <NetworkGroups source={part.networks} />
    {:else}
      {@html part.html}
    {/if}
  {/each}
</div>

<style>
  div > :global(p + p),
  div :global(p + ul),
  div :global(ul + p),
  div > :global(div + p) {
    margin-top: 16px;
  }
  /* The JSON example in a lesson needs room above and below. */
  div :global(pre) {
    margin: 16px 0;
  }
  div :global(ul) {
    display: grid;
    gap: 8px;
    padding-left: 22px;
  }
  /* Examples of what a device shows. They wrap, so that nothing is hidden in a narrow panel. */
  div :global(pre) {
    padding: 10px 12px;
    border-left: 4px solid var(--line);
    font-size: 13px;
    line-height: 1.5;
    white-space: pre-wrap;
  }
  div :global(pre + p),
  div :global(pre + ul),
  div :global(p + pre) {
    margin-top: 10px;
  }
</style>
