<!-- How far a path is done, with one part for each module. -->
<script lang="ts">
  import type { MyTrack, Track } from '#lib/api.ts';
  import { countDone } from '#lib/progress.ts';

  let { track }: { track: MyTrack | Track } = $props();
</script>

<div
  role="img"
  aria-label={countDone(track)}
  style:grid-template-columns={track.module_progress.map((module) => `minmax(0, ${module.count}fr)`).join(' ')}
>
  {#each track.module_progress as module (module.title)}
    <span title="{module.title}, {module.done} of {module.count}" style:--done="{(100 * module.done) / module.count}%"
    ></span>
  {/each}
</div>

<style>
  div {
    display: grid;
    gap: var(--bar-gap, 3px);
  }
  span {
    height: var(--bar-height, 10px);
    border-radius: 6px;
    background: linear-gradient(90deg, var(--bar-done, var(--cable)) var(--done), var(--bar-left, var(--line)) var(--done));
  }
</style>
