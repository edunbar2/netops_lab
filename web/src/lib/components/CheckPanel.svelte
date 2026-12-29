<!-- Check my work: what works, what doesn't yet, and where to look next. -->
<script lang="ts">
  import type { WorkCheck } from '#lib/api.ts';

  interface Props {
    check: WorkCheck;
    onstep: (step: number) => void;
    onfinish: () => void;
  }
  let { check, onstep, onfinish }: Props = $props();

  const MARKS = { waiting: '', asking: '…', works: '✓', fails: '✗', unknown: '?' };
  const WORDS = {
    waiting: 'not checked yet',
    asking: 'checking',
    works: 'works',
    fails: 'doesn’t work yet',
    unknown: 'couldn’t be checked'
  };

  const step = $derived(check.hint?.step);
  const time = $derived(
    check.at && new Date(check.at).toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' })
  );
  const headline = $derived.by(() => {
    if (check.state === 'running') {
      return check.settling_seconds
        ? `Not everything works yet. Giving the network ${check.settling_seconds} more seconds after your last change.`
        : 'Checking your work. You can keep typing, and it appears a moment later.';
    }
    const working = check.results.filter((each) => each.state === 'works').length;
    if (check.state === 'solved') return 'It all works. You solved it!';
    if (check.state === 'settling') {
      const minutes = check.minutes_left === 1 ? 'a minute' : `${check.minutes_left} minutes`;
      return `Not yet, but nothing looks wrong. This can take up to ${minutes} more, so check again later.`;
    }
    if (check.state === 'unclear') return 'Some of it couldn’t be checked.';
    return `Not solved yet. ${working} of ${check.results.length} checks pass.`;
  });
</script>

<section aria-labelledby="check-title">
  <div class="top">
    <h2 id="check-title">Your work</h2>
    {#if time}<span class="muted time">Checked at {time}</span>{/if}
  </div>
  <p class={['headline', check.state]} role="status">{headline}</p>
  <ul class="plain-list">
    {#each check.results as result}
      <li class={result.state}>
        <span class="mark" aria-hidden="true">{MARKS[result.state]}</span>
        <span>
          {result.title}<span class="for-readers">, {WORDS[result.state]}</span>
          {#if result.note}<span class="note">{result.note}</span>{/if}
        </span>
      </li>
    {/each}
  </ul>
  {#if check.hint}
    <div class="hint">
      <h3>Where to look</h3>
      <p>{check.hint.text}</p>
      {#if check.hint.not_read.length}
        <p>This hint is less exact, because not every device could be read. {check.hint.not_read.join(' ')}</p>
      {/if}
      {#if step != null}
        <button class="button" type="button" onclick={() => onstep(step)}>Go back to step {step + 1}</button>
      {:else if check.hint.level < check.hint.last_level}
        <p class="muted">If you’re still stuck, the next check says a little more.</p>
      {/if}
    </div>
  {/if}
  {#if check.state === 'solved'}
    <button class="button primary" type="button" onclick={onfinish}>Finish lab</button>
  {/if}
</section>

<style>
  section {
    display: grid;
    gap: 12px;
    justify-items: start;
    margin: 4px 0 20px;
    padding: 18px;
    border: 1px solid var(--line);
    border-radius: 12px;
  }
  .top {
    display: flex;
    flex-wrap: wrap;
    align-items: baseline;
    justify-content: space-between;
    gap: 10px;
    width: 100%;
  }
  h2 {
    font-size: 18px;
  }
  h3 {
    margin-bottom: 4px;
    font-size: 16px;
  }
  .headline {
    font-weight: 600;
  }
  .solved {
    color: var(--good);
  }
  ul {
    display: grid;
    gap: 8px;
  }
  li {
    display: flex;
    gap: 10px;
  }
  .mark {
    flex: none;
    width: 18px;
    font-weight: 700;
    text-align: center;
  }
  .works .mark {
    color: var(--good);
  }
  .fails .mark {
    color: var(--bad);
  }
  .waiting {
    color: var(--muted);
  }
  .note {
    display: block;
    color: var(--muted);
    font-size: 15px;
  }
  .for-readers {
    position: absolute;
    width: 1px;
    height: 1px;
    overflow: hidden;
    clip-path: inset(50%);
    white-space: nowrap;
  }
  .hint {
    display: grid;
    gap: 8px;
    justify-items: start;
    width: 100%;
    padding: 14px 16px;
    border-radius: 10px;
    background: var(--accent-soft);
  }
  .hint .muted,
  .time {
    font-size: 15px;
  }
</style>
