<script lang="ts">
  import { invalidate } from '$app/navigation';
  import { finishLesson, itemAddress, messageOf, type Lesson } from '#lib/api.ts';

  let { lesson }: { lesson: Lesson } = $props();

  let position = $state(0);
  let chosen = $state<number | null>(null);
  let problem = $state('');

  const question = $derived(lesson.questions[position]);
  const isLast = $derived(position === lesson.questions.length - 1);
  const isRight = $derived(chosen === question?.right_answer);
  const next = $derived(lesson.place?.next);

  async function goOn() {
    problem = '';
    if (isLast) {
      try {
        await finishLesson(lesson.id);
        // Finishing can join a track, and the header and the track page show that.
        await invalidate('tracks:mine');
      } catch (error) {
        problem = messageOf(error);
        return;
      }
    }
    position += 1;
    chosen = null;
  }
  function restart() {
    position = 0;
    chosen = null;
  }
</script>

<aside class="card">
  {#if question}
    <div>
      <p class="muted">Check yourself, {position + 1} of {lesson.questions.length}</p>
      <h2>{question.question}</h2>
    </div>
    <div class="answers">
      {#each question.answers as answer, index}
        <button
          type="button"
          class={chosen === index ? (isRight ? 'right' : 'wrong') : undefined}
          aria-pressed={chosen === index}
          onclick={() => (chosen = index)}>{answer}</button
        >
      {/each}
    </div>
    <div aria-live="polite">
      {#if chosen !== null}
        <p>
          {#if isRight}
            <b class="good">That’s right.</b> {question.explanation}
          {:else}
            <b class="bad">Not quite.</b> Look at the page again, then try another answer.
          {/if}
        </p>
      {/if}
      {#if problem}<p class="bad">{problem}</p>{/if}
    </div>
    {#if isRight}
      <button class="button primary" type="button" onclick={goOn}>
        {isLast ? 'Finish lesson' : 'Next question'}
      </button>
    {/if}
  {:else}
    <div>
      <h2>You’ve got it</h2>
      <p class="muted">This lesson has no lab.{next?.reason === 'next' && next.kind === 'lab' ? ' The next item puts it to use.' : ''}</p>
    </div>
    {#if next}
      <div class="next">
        <p>Next, a {next.kind}{next.topic ? ` on ${next.topic}` : ''}</p>
        <p class="title">{next.title}</p>
      </div>
      <a class="button primary" href={itemAddress(next)}>Continue</a>
    {/if}
    <button class="button" type="button" onclick={restart}>Try the questions again</button>
  {/if}
</aside>

<style>
  aside {
    display: grid;
    gap: 16px;
  }
  h2 {
    margin-top: 4px;
    font-size: 21px;
    line-height: 1.3;
  }
  .answers {
    display: grid;
    gap: 10px;
  }
  .answers button {
    min-height: 52px;
    padding: 12px 14px;
    border: 1.5px solid var(--line);
    border-radius: 12px;
    background: var(--background);
    font-weight: 550;
    line-height: 1.35;
    text-align: left;
  }
  .answers button:hover {
    border-color: var(--ink);
  }
  .answers .right {
    border-color: var(--good);
    background: var(--accent-soft);
  }
  .answers .wrong {
    border-color: var(--bad);
  }
  .good {
    color: var(--good);
  }
  .bad {
    color: var(--bad);
  }
  .next {
    padding: 16px;
    border-radius: 12px;
    background: var(--accent-soft);
    font-size: 15px;
  }
  .next .title {
    font-size: 19px;
    font-weight: 650;
  }
</style>
