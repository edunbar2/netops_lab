<script lang="ts">
  import { invalidate } from '$app/navigation';
  import { answerLabQuestions, changeSession, checkWork, guidedLabsAddress, labQuestions, messageOf, readSession, type LabQuestions, type Mode, type Session, type Step } from '#lib/api.ts';
  import CheckPanel from '#lib/components/CheckPanel.svelte';
  import ChallengePanel from '#lib/components/ChallengePanel.svelte';
  import CheckpointDialog from '#lib/components/CheckpointDialog.svelte';
  import Consoles from '#lib/components/Consoles.svelte';
  import FinishDialog from '#lib/components/FinishDialog.svelte';
  import LabDiagram from '#lib/components/LabDiagram.svelte';
  import Logo from '#lib/components/Logo.svelte';
  import QuestionsPanel from '#lib/components/QuestionsPanel.svelte';
  import Requirements from '#lib/components/Requirements.svelte';
  import ResetDialog from '#lib/components/ResetDialog.svelte';
  import StepList from '#lib/components/StepList.svelte';
  import ThemeButton from '#lib/components/ThemeButton.svelte';

  let { data } = $props();

  // The service answers every change with the new state, which then replaces the loaded one.
  let changed = $state<Session>();
  const session = $derived(changed?.id === data.session.id ? changed : data.session);
  const lab = $derived(session.lab);
  const devices = $derived(lab.diagram.devices);

  const firstDevice = (step?: Step) => (step?.solution?.command_groups[0] ?? step?.command_groups[0])?.devices[0];

  let chosenDevice = $state('');
  // Start on the device that the first commands are for.
  const device = $derived(
    chosenDevice || firstDevice(data.session.steps[data.session.step]) || (devices[0]?.name ?? '')
  );
  /** On a narrow screen, only one half fits. */
  let pane = $state<'steps' | 'console'>('steps');
  let askingForGuided = $state(false);
  let problem = $state('');
  let openedQuestions = $state<{ id: string; questions: LabQuestions }>();
  let openingQuestions = $state(false);
  let gradingQuestions = $state<string>();
  let unsyncedQuestions = $state<string>();
  const questionsSolved = $derived(lab.questions && session.check?.state === 'solved');
  let main: HTMLElement;
  let finishDialog: FinishDialog;
  let resetDialog: ResetDialog;
  let checkpointDialog: CheckpointDialog;
  let consoles = $state<Consoles>();
  let stepList = $state<StepList>();

  const where = $derived.by(() => {
    if (session.mode === 'challenge') return `Challenge, ${session.hints.length} of ${session.hint_count} hints opened`;
    if (session.step >= session.step_count) return 'All steps done';
    return `Step ${session.step + 1} of ${session.step_count}`;
  });

  // Devices that are being started over or put back to a checkpoint. Their consoles open again once they are ready.
  const starting = $derived(
    session.status === 'ready'
      ? Object.entries(session.device_states)
          .filter(([, state]) => state !== 'ready' && state !== 'problem')
          .map(([name]) => name)
      : []
  );
  const checking = $derived(session.check?.state === 'running');
  const polling = $derived(starting.length > 0 || checking);
  $effect(() => {
    if (!polling) return;
    const id = data.session.id;
    const timer = setInterval(async () => {
      try {
        changed = await readSession(id);
        problem = '';
      } catch (error) {
        problem = messageOf(error);
      }
    }, 1000);
    return () => clearInterval(timer);
  });

  async function show(now: Session) {
    changed = now;
    // The home and track pages also say how far this lab is.
    await invalidate('labs:running');
  }
  async function change(what: { mode?: Mode; step?: number; hints_shown?: number }) {
    problem = '';
    try {
      await show(await changeSession(session.id, what));
    } catch (error) {
      problem = messageOf(error);
    }
  }
  async function check() {
    problem = '';
    // On a narrow screen, the result is in the other half.
    pane = 'steps';
    try {
      changed = await checkWork(session.id);
      // The result appears below the title.
      main.scrollTo({ top: 0 });
    } catch (error) {
      problem = messageOf(error);
    }
  }
  async function openQuestions() {
    pane = 'steps';
    const id = session.id;
    if (openedQuestions?.id === id) {
      main.scrollTo({ top: 0 });
      return;
    }
    problem = '';
    openingQuestions = true;
    try {
      const questions = await labQuestions(id);
      if (session.id !== id) return;
      openedQuestions = { id, questions };
      main.scrollTo({ top: 0 });
    } catch (error) {
      if (session.id === id) problem = messageOf(error);
    } finally {
      openingQuestions = false;
    }
  }
  async function gradeQuestions(answers: (number | null)[]) {
    const id = session.id;
    gradingQuestions = id;
    try {
      const result = await answerLabQuestions(id, answers);
      if (result.all_right && session.id === id) {
        // Finish lab reads the saved solved state when it opens.
        try {
          const now = await readSession(id);
          if (session.id === id) await show(now);
        } catch (error) {
          if (session.id === id && !questionsSolved) {
            unsyncedQuestions = id;
            problem = `The lab is solved, but the page could not refresh. Reload before finishing. ${messageOf(error)}`;
          }
        }
      }
      return result;
    } finally {
      if (gradingQuestions === id) gradingQuestions = undefined;
    }
  }
  function askForGuided() {
    askingForGuided = session.mode !== 'guided';
    // On a narrow screen, the answer is in the other half.
    if (askingForGuided) pane = 'steps';
  }
  function toGuided() {
    askingForGuided = false;
    change({ mode: 'guided' });
  }
  function openConsole(name: string) {
    chosenDevice = name;
    pane = 'console';
  }
</script>

<svelte:head><title>{lab.title} | NetOps Labs</title></svelte:head>

<div class="lab" data-pane={pane}>
  <header>
    <a class="home" href="/" aria-label="NetOps Labs home"><Logo /></a>
    <div class="where">
      {#if lab.place}
        <a href="/tracks/{lab.place.track}">{lab.place.track_name}, {lab.place.module}</a>
      {/if}
      <div class="muted">{where}</div>
    </div>
    <div class="choice" role="group" aria-label="Lab mode">
      <!-- Without written steps, the button still works and says why there is no Guided mode. -->
      <button type="button" aria-pressed={session.mode === 'guided'} onclick={askForGuided}>
        Guided{#if !session.step_count}<span class="not-yet">, not ready yet</span>{/if}
      </button>
      <button
        type="button"
        aria-pressed={session.mode === 'challenge'}
        onclick={() => session.mode !== 'challenge' && change({ mode: 'challenge' })}>Challenge</button
      >
    </div>
    <ThemeButton />
    {#if session.status === 'ready' && devices.some((each) => each.checkpoints)}
      <button class="button" type="button" disabled={starting.length > 0} onclick={() => checkpointDialog.open(device)}>
        Checkpoints
      </button>
    {/if}
    {#if session.status !== 'removed'}
      <button class="button" type="button" disabled={starting.length > 0} onclick={() => resetDialog.open(device)}>
        Start over
      </button>
      <button class="button" type="button" onclick={() => finishDialog.open(true)}>Discard</button>
    {/if}
    {#if lab.checked && session.status === 'ready'}
      <button class="button" type="button" disabled={polling || openingQuestions} onclick={lab.questions ? openQuestions : check}>
        {openingQuestions ? 'Loading questions…' : checking ? 'Checking…' : 'Check my work'}
      </button>
    {/if}
    <button
      class="button primary"
      type="button"
      disabled={lab.questions && (gradingQuestions === session.id || unsyncedQuestions === session.id)}
      onclick={() => finishDialog.open()}>Finish lab</button
    >
    <div class="choice panes" role="group" aria-label="View">
      <button type="button" aria-pressed={pane === 'steps'} onclick={() => (pane = 'steps')}>
        {session.mode === 'guided' ? 'Steps' : 'Ticket'}
      </button>
      <button type="button" aria-pressed={pane === 'console'} onclick={() => (pane = 'console')}>Console</button>
    </div>
  </header>

  <main bind:this={main}>
    <h1>{lab.title}</h1>
    {#if askingForGuided}
      <div class="question" role="alert">
        {#if session.step_count}
          <p><b>Show the full walkthrough?</b> It tells you what is wrong and how to fix it.</p>
          <div>
            <button class="button primary" type="button" onclick={toGuided}>Show the steps</button>
            <button class="button" type="button" onclick={() => (askingForGuided = false)}>Keep trying</button>
          </div>
        {:else}
          <p><b>This lab has no Guided steps yet.</b> They still have to be written. You can solve it as a Challenge.</p>
          <div>
            <button class="button primary" type="button" onclick={() => (askingForGuided = false)}>OK</button>
            {#if lab.place}
              <a class="button" href={guidedLabsAddress(lab.place.track)}>See labs with Guided steps</a>
            {/if}
          </div>
        {/if}
      </div>
    {/if}
    {#if problem}<p class="problem" role="alert">{problem}</p>{/if}
    {#if starting.length}
      <p class="starting" role="status">Setting up {starting.join(', ')} again. You can keep using the other devices.</p>
    {/if}
    {#if session.problems.length}
      <div class="problem">
        <h3>This lab started with a problem</h3>
        {#each session.problems as text}<p>{text}</p>{/each}
      </div>
    {/if}
    {#if !lab.checked}
      <p class="muted">This lab can’t check your work yet. Test it yourself before you finish.</p>
    {:else if lab.questions}
      {#if session.status === 'ready' && openedQuestions?.id === session.id}
        {#key session.id}
          <QuestionsPanel questions={openedQuestions.questions} solved={questionsSolved} ongrade={gradeQuestions} />
        {/key}
      {:else if session.status === 'ready' && questionsSolved}
        <p role="status">You solved this lab and can finish it now.</p>
      {/if}
    {:else if session.check}
      <CheckPanel
        check={session.check}
        onstep={(step) => stepList?.show(step)}
        onfinish={() => finishDialog.open()}
      />
    {/if}
    {#each lab.notes as note}<p class="muted">{note}</p>{/each}
    {#if session.mode === 'guided'}
      <p class="situation">{lab.situation}</p>
      <Requirements requirements={lab.requirements} />
      <StepList
        bind:this={stepList}
        steps={session.steps}
        reached={session.step}
        onadvance={(step) => change({ step })}
        onsend={(name, commands) => {
          pane = 'console';
          consoles?.run(name, commands);
        }}
        onfinish={() => finishDialog.open()}
      />
    {:else}
      <ChallengePanel
        {session}
        onhint={() => change({ hints_shown: session.hints.length + 1 })}
        onwalkthrough={toGuided}
      />
    {/if}
  </main>

  <div class="work">
    <LabDiagram diagram={lab.diagram} selected={device} onselect={openConsole} />
    {#if session.status === 'ready'}
      <Consoles
        bind:this={consoles}
        session={session.id}
        {devices}
        {starting}
        selected={device}
        onselect={openConsole}
      />
    {:else}
      <div class="gone">
        {#if session.status === 'removed'}
          <p>This lab is finished and removed from the server.</p>
        {:else}
          <p>This lab isn’t ready. <a href="/labs/{lab.id}">See how it is doing</a></p>
        {/if}
      </div>
    {/if}
  </div>
</div>
<FinishDialog bind:this={finishDialog} {session} onfinished={show} />
<ResetDialog bind:this={resetDialog} {session} ondevice={show} />
<CheckpointDialog bind:this={checkpointDialog} {session} onchange={show} />

<style>
  .lab {
    display: grid;
    grid-template-columns: minmax(400px, 38%) minmax(0, 1fr);
    grid-template-rows: auto minmax(0, 1fr);
    height: 100vh;
    height: 100dvh;
    min-height: 620px;
  }
  header {
    grid-column: 1 / -1;
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 8px 18px;
    padding: 9px 16px;
    border-bottom: 1px solid var(--line);
  }
  .home {
    display: flex;
    align-items: center;
    min-height: 44px;
  }
  .where {
    flex: 1 1 160px;
    min-width: 0;
    font-size: 15px;
    line-height: 1.35;
  }
  .where a {
    font-size: 14px;
  }
  .choice {
    display: flex;
    padding: 3px;
    border: 1px solid var(--line);
    border-radius: 10px;
    background: var(--surface);
  }
  .choice button {
    min-height: 38px;
    padding: 0 14px;
    border: 0;
    border-radius: 7px;
    background: none;
    color: var(--muted);
    font-weight: 600;
  }
  .choice button[aria-pressed='true'] {
    background: var(--background);
    color: var(--ink);
    box-shadow: 0 0 0 1px var(--line);
  }
  .not-yet {
    font-weight: 400;
  }
  .panes {
    display: none;
    flex: 1 0 100%;
  }
  .panes button {
    flex: 1;
  }
  main {
    padding: 24px 28px 32px;
    border-right: 1px solid var(--line);
    overflow-y: auto;
  }
  h1 {
    margin-bottom: 12px;
    font-size: 27px;
  }
  .situation {
    margin-bottom: 18px;
  }
  .problem,
  .starting {
    margin-bottom: 16px;
  }
  .starting {
    padding: 12px 16px;
    border-radius: 12px;
    background: var(--accent-soft);
  }
  .question {
    display: grid;
    gap: 12px;
    margin-bottom: 16px;
    padding: 16px;
    border-radius: 12px;
    background: var(--accent-soft);
  }
  .question div {
    display: flex;
    flex-wrap: wrap;
    gap: 10px;
  }
  .work {
    display: grid;
    grid-template-columns: minmax(0, 1fr);
    grid-template-rows: 264px minmax(0, 1fr);
    min-width: 0;
  }
  .gone {
    padding: 24px;
    background: #0c1012;
    color: #dbe4e7;
  }
  .gone a {
    color: #6fdbe5;
  }
  @media (max-width: 940px) {
    .lab {
      grid-template-columns: minmax(0, 1fr);
      min-height: 0;
    }
    header {
      gap: 8px;
    }
    .panes {
      display: flex;
    }
    main {
      padding: 20px 16px 40px;
      border: 0;
    }
    .work {
      grid-template-rows: 230px minmax(0, 1fr);
    }
    [data-pane='steps'] .work,
    [data-pane='console'] main {
      display: none;
    }
  }
</style>
