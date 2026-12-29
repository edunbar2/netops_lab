<script lang="ts">
  import { tick } from 'svelte';
  import { goto, invalidate } from '$app/navigation';
  import {
    forgetSkillCheck,
    itemAddress,
    messageOf,
    takeSkillCheck,
    type ModuleResult,
    type SkillCheck,
    type SkillCheckResult
  } from '#lib/api.ts';
  import CodeText from '#lib/components/CodeText.svelte';
  import { goTo } from '#lib/progress.ts';

  let { trackId, check }: { trackId: string; check: SkillCheck } = $props();

  // A question that is not answered yet has no entry. Null means "I'm not sure".
  let answers = $state<Record<number, number | null>>({});
  let position = $state(-1);
  let result = $state<SkillCheckResult | null>(null);
  let busy = $state(false);
  let problem = $state('');
  let heading = $state<HTMLElement>();

  const question = $derived(check.questions[position]);
  const isLast = $derived(position === check.questions.length - 1);
  const isAnswered = $derived(position in answers);
  const missed = $derived(result?.questions.filter((each) => each.chosen !== each.right_answer) ?? []);

  /** Move on, and let keyboards and screen readers start at the top of what is new. */
  async function show(next: number) {
    problem = '';
    position = next;
    await tick();
    heading?.focus();
  }

  async function finish() {
    busy = true;
    problem = '';
    try {
      result = await takeSkillCheck(
        trackId,
        check.questions.map((_, index) => answers[index] ?? null)
      );
      // The check also joins the track, and the header shows that.
      await invalidate('tracks:mine');
      await tick();
      heading?.focus();
    } catch (error) {
      problem = messageOf(error);
    } finally {
      busy = false;
    }
  }

  async function startFromTheBeginning() {
    busy = true;
    problem = '';
    try {
      await forgetSkillCheck(trackId);
      await invalidate('tracks:mine');
      await goto(`/tracks/${trackId}`);
    } catch (error) {
      problem = messageOf(error);
    } finally {
      busy = false;
    }
  }

  function again() {
    answers = {};
    result = null;
    void show(0);
  }

  function adviceFor(module: ModuleResult) {
    if (module.known) return 'You know this, so it can wait';
    return module.title === result?.start ? 'Start here' : 'On your path';
  }
</script>

{#if result}
  <h1 tabindex="-1" bind:this={heading}>
    {result.start ? `Start with ${result.start}` : 'You already know the basics of this track'}
  </h1>
  {#if result.start}
    <p class="lead">
      That’s the first module with something new for you. This is only a suggestion. Every module stays open, and you
      can work on any of them whenever you like.
    </p>
  {:else}
    <p class="lead">
      Nice work. The labs are still good practice, because fixing a network is different from answering questions about
      it.
      {#if result.leads_to.length}You could also look at a track that comes after this one:{/if}
    </p>
    {#if result.leads_to.length}
      <ul>
        {#each result.leads_to as after (after.id)}<li><a href="/tracks/{after.id}">{after.name}</a></li>{/each}
      </ul>
    {/if}
  {/if}

  <ol class="plain-list modules">
    {#each result.modules as module (module.title)}
      <li class={{ start: module.title === result.start }}>
        <span class="name">{module.title}</span>
        <span class="advice">{adviceFor(module)}</span>
        <span class="muted score">{module.answered ? `${module.right} of ${module.count} right` : 'No answers'}</span>
      </li>
    {/each}
  </ol>

  <div class="buttons">
    {#if result.next}
      <a class="button primary" href={itemAddress(result.next)}>{goTo(result.next)}: {result.next.title}</a>
    {/if}
    <a class="button" href="/tracks/{trackId}">See the track</a>
  </div>
  {#if problem}<p class="bad" role="alert">{problem}</p>{/if}

  {#if missed.length}
    <details>
      <summary>See the answers to the {missed.length === 1 ? 'question' : `${missed.length} questions`} you missed or skipped</summary>
      {#each missed as each (each.question)}
        <section>
          <h2><CodeText text={each.question} /></h2>
          <p><b class="good">Answer:</b> <CodeText text={each.answers[each.right_answer]} /></p>
          {#if each.chosen !== null}<p class="muted">You chose: <CodeText text={each.answers[each.chosen]} /></p>{/if}
          <p><CodeText text={each.explanation} /></p>
        </section>
      {/each}
    </details>
  {/if}

  <div class="buttons">
    <button class="button" type="button" disabled={busy} onclick={again}>Take it again</button>
    {#if result.modules.some((module) => module.known)}
      <button class="button" type="button" disabled={busy} onclick={startFromTheBeginning}>
        Ignore this and start from the beginning
      </button>
    {/if}
  </div>
{:else if question}
  <p class="muted place">{question.module}, question {position + 1} of {check.questions.length}</p>
  <progress aria-label="Questions answered" max={check.questions.length} value={Object.keys(answers).length}></progress>
  <h1 class="question" tabindex="-1" bind:this={heading}><CodeText text={question.question} /></h1>
  <div class="answers">
    {#each question.answers as answer, index (index)}
      <button type="button" aria-pressed={answers[position] === index} onclick={() => (answers[position] = index)}>
        <CodeText text={answer} />
      </button>
    {/each}
    <button
      type="button"
      class="unsure"
      aria-pressed={answers[position] === null}
      onclick={() => (answers[position] = null)}>I’m not sure</button
    >
  </div>
  {#if problem}<p class="bad" role="alert">{problem}</p>{/if}
  <div class="buttons">
    <button
      class="button primary"
      type="button"
      disabled={!isAnswered || busy}
      onclick={() => (isLast ? finish() : show(position + 1))}>{isLast ? 'See where to start' : 'Next question'}</button
    >
    {#if position > 0}
      <button class="button" type="button" disabled={busy} onclick={() => show(position - 1)}>Back</button>
      {#if !isLast}
        <button class="quiet" type="button" disabled={busy} onclick={finish}>Stop here and see where to start</button>
      {/if}
    {/if}
  </div>
{:else}
  <h1>{check.title}</h1>
  <p class="lead">{check.introduction}</p>
  <p class="lead">
    There are {check.question_count} questions, and they take about {check.minutes} minutes. It isn’t a test: there’s no
    grade, nothing gets locked, and you can stop at any time.
  </p>
  {#if check.taken}
    <p class="lead">You’ve taken this before. A new result replaces the old one.</p>
  {/if}
  <div class="buttons">
    <button class="button primary" type="button" onclick={() => show(0)}>Start the skill check</button>
    <a class="button" href="/tracks/{trackId}">Not now</a>
  </div>
{/if}

<style>
  h1 {
    margin: 10px 0 16px;
    font-size: clamp(30px, 3.8vw, 44px);
  }
  h1:focus {
    outline: none;
  }
  .question {
    margin: 22px 0 20px;
    font-size: clamp(22px, 2.6vw, 28px);
    line-height: 1.3;
  }
  .lead {
    margin-bottom: 14px;
    font-size: 18px;
  }
  .place {
    margin-top: 14px;
  }
  progress {
    display: block;
    width: 100%;
    height: 8px;
    margin-top: 10px;
    border: 0;
    border-radius: 4px;
    background: var(--line);
    appearance: none;
    overflow: hidden;
  }
  progress::-webkit-progress-bar {
    background: var(--line);
  }
  progress::-webkit-progress-value {
    background: var(--cable);
  }
  progress::-moz-progress-bar {
    background: var(--cable);
  }
  .answers {
    display: grid;
    gap: 10px;
  }
  .answers button {
    min-height: 52px;
    padding: 12px 16px;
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
  .answers button[aria-pressed='true'] {
    border-color: var(--accent);
    background: var(--accent-soft);
  }
  .answers .unsure {
    border-style: dashed;
  }
  .buttons {
    display: flex;
    flex-wrap: wrap;
    gap: 12px;
    margin: 24px 0;
  }
  .button {
    padding-block: 8px;
    white-space: normal;
  }
  .modules {
    margin-top: 24px;
    border-top: 1px solid var(--line);
  }
  .modules li {
    display: grid;
    grid-template-columns: minmax(0, 1fr) minmax(0, 1fr) 100px;
    gap: 4px 16px;
    align-items: baseline;
    padding: 12px 14px;
    border-bottom: 1px solid var(--line);
  }
  .modules .start {
    background: var(--accent-soft);
  }
  .name,
  .start .advice {
    font-weight: 650;
  }
  .score {
    font-size: 15px;
    text-align: right;
  }
  summary {
    min-height: 44px;
    padding: 10px 0;
    color: var(--accent);
    font-weight: 600;
    cursor: pointer;
  }
  section {
    padding: 16px 0;
    border-top: 1px solid var(--line);
  }
  section h2 {
    margin-bottom: 8px;
    font-size: 18px;
    line-height: 1.35;
  }
  .good {
    color: var(--good);
  }
  .bad {
    color: var(--bad);
  }
  @media (max-width: 600px) {
    .modules li {
      grid-template-columns: minmax(0, 1fr) auto;
    }
    .advice {
      grid-row: 2;
      grid-column: 1 / -1;
    }
  }
</style>
