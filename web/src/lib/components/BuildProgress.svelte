<script lang="ts">
  import type { DeviceState, Session } from '#lib/api.ts';

  let { session }: { session: Session } = $props();

  const STATES: Record<DeviceState, { text: string; percent: number }> = {
    waiting: { text: 'Waiting', percent: 0 },
    creating: { text: 'Creating', percent: 25 },
    starting: { text: 'Starting up', percent: 50 },
    configuring: { text: 'Loading its settings', percent: 75 },
    ready: { text: 'Ready', percent: 100 },
    problem: { text: 'Had a problem', percent: 100 }
  };
</script>

<ul class="plain-list">
  {#each Object.entries(session.device_states) as [name, state] (name)}
    <li class={state === 'problem' ? 'problem-state' : undefined}>
      <div class="names"><code>{name}</code><span class="muted">{STATES[state].text}</span></div>
      <div class="track"><div class="bar" style:width="{STATES[state].percent}%"></div></div>
    </li>
  {/each}
</ul>

<style>
  ul {
    display: grid;
    gap: 14px;
  }
  .names {
    display: flex;
    justify-content: space-between;
    gap: 10px;
    font-size: 15px;
  }
  code {
    font-weight: 600;
  }
  .track {
    height: 8px;
    margin-top: 6px;
    border-radius: 4px;
    background: var(--line);
    overflow: hidden;
  }
  .bar {
    height: 100%;
    border-radius: 4px;
    background: var(--cable);
    transition: width 0.3s;
  }
  .problem-state .bar {
    background: var(--bad);
  }
</style>
