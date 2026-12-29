<!-- The Check my work panel for labs the server checks by asking questions. -->
<script lang="ts">
  import { messageOf, type LabQuestions, type LabQuestionsResult } from '#lib/api.ts';
  import CodeText from '#lib/components/CodeText.svelte';

  let { questions, solved, ongrade }: {
    questions: LabQuestions;
    solved: boolean;
    ongrade: (answers: (number | null)[]) => Promise<LabQuestionsResult>;
  } = $props();

  // A missing entry is unanswered. Null is an explicit “I’m not sure”.
  let answers = $state<Record<number, number | null>>({});
  let result = $state<LabQuestionsResult>();
  let busy = $state(false);
  let problem = $state('');
  const answered = $derived(questions.questions.every((_, index) => index in answers));
  const headingId = $props.id();

  async function submit(event: SubmitEvent) {
    event.preventDefault();
    if (!answered || busy || solved || result?.all_right) return;
    busy = true;
    problem = '';
    try {
      result = await ongrade(questions.questions.map((_, index) => answers[index] ?? null));
    } catch (error) {
      problem = messageOf(error);
    } finally {
      busy = false;
    }
  }
</script>

<section aria-labelledby={headingId}>
  <h2 id={headingId}>{questions.title}</h2>
  {#if questions.introduction}<p class="introduction"><CodeText text={questions.introduction} /></p>{/if}
  {#if solved && !result}
    <p class="right">Every answer is right. You solved the lab and can finish it now.</p>
  {:else}
    <form onsubmit={submit}>
      {#each questions.questions as question, index (index)}
        {const grade = $derived(result?.questions[index])}
        <fieldset disabled={busy || result?.all_right}>
          <legend><CodeText text={question.question} /></legend>
          {#each question.answers as answer, position (position)}
            <label>
              <input type="radio" name="answer-{index}" value={position} bind:group={answers[index]} />
              <span><CodeText text={answer} /></span>
            </label>
          {/each}
          <label>
            <input type="radio" name="answer-{index}" value={null} bind:group={answers[index]} />
            <span>I’m not sure</span>
          </label>
          {#if grade && grade.chosen === answers[index]}
            <p class={{ right: grade.right, wrong: !grade.right }}>{grade.right ? 'Right.' : 'Not right yet.'}</p>
            {#if grade.explanation}<p><CodeText text={grade.explanation} /></p>{/if}
          {/if}
        </fieldset>
      {/each}
      <div role="status">
        {#if result?.all_right}
          <p class="right">Every answer is right. You solved the lab and can finish it now.</p>
        {:else if result}
          <p>Change your answers and submit again.</p>
        {/if}
      </div>
      {#if problem}<p class="wrong" role="alert">{problem}</p>{/if}
      {#if !result?.all_right}
        <button class="button primary" type="submit" disabled={!answered || busy}>
          {busy ? 'Checking…' : 'Submit answers'}
        </button>
      {/if}
    </form>
  {/if}
</section>

<style>
  section {
    margin: 16px 0;
    padding: 16px;
    border: 1px solid var(--line);
    border-radius: 12px;
  }
  .introduction {
    white-space: pre-line;
  }
  fieldset {
    min-width: 0;
    margin: 16px 0;
    padding: 8px 12px 12px;
    border: 1px solid var(--line);
    border-radius: 8px;
  }
  legend {
    padding-inline: 4px;
    font-weight: 650;
  }
  label {
    display: flex;
    align-items: baseline;
    gap: 8px;
    padding-block: 4px;
  }
  .right {
    color: var(--good);
  }
  .wrong {
    color: var(--bad);
  }
</style>
