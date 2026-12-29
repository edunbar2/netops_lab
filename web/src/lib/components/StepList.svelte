<script lang="ts">
  import type { Step } from '#lib/api.ts';
  import CommandBox from './CommandBox.svelte';
  import LessonText from './LessonText.svelte';

  interface Props {
    steps: Step[];
    /** The step the learner has reached. Equal to the number of steps when all are done. */
    reached: number;
    onadvance: (step: number) => Promise<void>;
    onsend: (device: string, commands: string[]) => void;
    onfinish: () => void;
  }
  let { steps, reached, onadvance, onsend, onfinish }: Props = $props();

  // svelte-ignore state_referenced_locally
  let open = $state(Math.min(reached, steps.length - 1));
  let list: HTMLOListElement;

  /** Open a step and bring it into view. */
  export function show(index: number) {
    open = index;
    requestAnimationFrame(() => list.children[index]?.scrollIntoView({ block: 'start' }));
  }

  async function advance(index: number) {
    const saving = index + 1 > reached ? onadvance(index + 1) : undefined;
    if (index === steps.length - 1) {
      await saving;
      onfinish();
      return;
    }
    open = index + 1;
    // Wait until the finished step has folded, then bring the next one into view.
    requestAnimationFrame(() => list.children[index + 1]?.scrollIntoView({ block: 'nearest' }));
  }
</script>

<ol class="plain-list" bind:this={list}>
  {#each steps as step, index}
    {const done = $derived(index < reached)}
    <li class={{ done, current: index === reached, open: index === open }}>
      <h2>
        <button
          type="button"
          aria-expanded={index === open}
          onclick={() => (open = index === open ? -1 : index)}
        >
          <span class="number">{done ? '✓' : index + 1}</span>
          <span class="title">{step.title}</span>
        </button>
      </h2>
      {#if index === open}
        <div class="body">
          <LessonText text={step.instructions} />
          {#if step.solution}
            <details>
              <summary>Show the commands</summary>
              <div class="solution">
                <p class="muted">Try it yourself first. These are here when you want them.</p>
                <LessonText text={step.solution.why} />
                {#each step.solution.command_groups as group}
                  <CommandBox devices={group.devices} commands={group.commands} {onsend} />
                {/each}
              </div>
            </details>
            {#if step.command_groups.length}<h3>Then check your work</h3>{/if}
          {/if}
          {#each step.command_groups as group}
            <CommandBox devices={group.devices} commands={group.commands} {onsend} />
          {/each}
          {#if step.how}
            <div>
              <h3>How it works</h3>
              <LessonText text={step.how} />
            </div>
          {/if}
          <div>
            <h3>What you should see</h3>
            <LessonText text={step.see} />
          </div>
          {#if step.why}
            <div>
              <h3>Why this matters</h3>
              <div class="muted"><LessonText text={step.why} /></div>
            </div>
          {/if}
          <div>
            <button class="button primary" type="button" onclick={() => advance(index)}>
              {index === steps.length - 1 ? 'Finish lab' : 'I see it, next step'}
            </button>
          </div>
        </div>
      {/if}
    </li>
  {/each}
</ol>

<style>
  li {
    position: relative;
    padding-bottom: 6px;
  }
  /* The cable between the numbers. */
  li:not(:last-child)::before {
    content: '';
    position: absolute;
    left: 13px;
    top: 30px;
    bottom: -22px;
    width: 4px;
    background: var(--line);
  }
  li.done:not(:last-child)::before {
    background: var(--cable);
  }
  h2 button {
    display: flex;
    align-items: center;
    gap: 14px;
    width: 100%;
    min-height: 52px;
    padding: 4px 0;
    border: 0;
    background: none;
    color: var(--muted);
    font-size: 16px;
    font-weight: 600;
    letter-spacing: 0;
    line-height: 1.3;
    text-align: left;
  }
  .done h2 button,
  .current h2 button {
    color: var(--ink);
  }
  .open h2 button {
    font-size: 19px;
  }
  .number {
    position: relative;
    flex: none;
    display: grid;
    place-items: center;
    width: 30px;
    height: 30px;
    border: 2px solid var(--line);
    border-radius: 50%;
    background: var(--background);
    color: var(--muted);
    font-size: 14px;
    font-weight: 700;
  }
  .done .number {
    border-color: var(--cable);
    background: var(--cable);
    color: var(--on-cable);
  }
  .current .number {
    border-color: var(--button);
    background: var(--button);
    color: var(--button-text);
  }
  .body {
    display: flex;
    flex-direction: column;
    gap: 14px;
    padding: 2px 0 18px 44px;
  }
  summary {
    cursor: pointer;
    color: var(--accent);
    font-weight: 700;
  }
  .solution {
    display: flex;
    flex-direction: column;
    gap: 14px;
    padding-top: 10px;
  }
  h3 {
    margin-bottom: 3px;
    font-size: 15px;
  }
</style>
