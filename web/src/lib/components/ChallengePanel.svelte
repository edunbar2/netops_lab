<script lang="ts">
  import Requirements from './Requirements.svelte';
  import type { Session } from '#lib/api.ts';

  interface Props {
    session: Session;
    onhint: () => void;
    onwalkthrough: () => void;
  }
  let { session, onhint, onwalkthrough }: Props = $props();

  const allOpen = $derived(session.hints.length >= session.hint_count);
</script>

<section class="ticket">
  <h2>The ticket</h2>
  <p>{session.lab.situation}</p>
  <Requirements requirements={session.lab.requirements} />
</section>

<h2>Your job</h2>
<ul class="goals">
  {#each session.goals as goal}<li>{goal}</li>{/each}
</ul>

<h2>Hints</h2>
<p class="muted">Open one only when you’re stuck.</p>
<ol class="plain-list">
  {#each { length: session.hint_count } as _, index}
    {const isOpen = $derived(index < session.hints.length)}
    {const isNext = $derived(index === session.hints.length)}
    <li>
      {#if isOpen}
        <h3>Hint {index + 1}</h3>
        <p>{session.hints[index]}</p>
      {:else}
        <button type="button" disabled={!isNext} onclick={onhint}>
          <span>Hint {index + 1}</span><span class="muted">{isNext ? 'Show' : 'Locked'}</span>
        </button>
      {/if}
    </li>
  {/each}
</ol>

{#if session.step_count && allOpen}
  <button class="button" type="button" onclick={onwalkthrough}>Show the full walkthrough</button>
{:else if session.step_count}
  <p class="muted note">The full walkthrough opens after the last hint, or when you switch to Guided.</p>
{:else}
  <p class="muted note">The step-by-step walkthrough for this lab isn’t written yet.</p>
{/if}

<style>
  .ticket {
    margin-top: 16px;
    padding: 18px;
    border: 1px solid var(--line);
    border-radius: 12px;
    background: var(--surface);
  }
  h2 {
    margin-top: 28px;
    font-size: 18px;
  }
  .ticket h2 {
    margin: 0 0 6px;
    font-size: 16px;
  }
  .goals {
    display: grid;
    gap: 5px;
    margin-top: 8px;
    padding-left: 20px;
  }
  ol {
    display: grid;
    gap: 10px;
    margin: 12px 0 16px;
  }
  li:has(> h3),
  li button {
    padding: 14px 16px;
    border: 1px solid var(--line);
    border-radius: 10px;
  }
  h3 {
    margin-bottom: 6px;
    font-size: 16px;
  }
  li button {
    display: flex;
    justify-content: space-between;
    width: 100%;
    background: none;
    font-weight: 600;
  }
  li button:disabled {
    color: var(--muted);
  }
  li button:not(:disabled):hover {
    border-color: var(--ink);
  }
  li button .muted,
  .note {
    font-size: 15px;
  }
</style>
