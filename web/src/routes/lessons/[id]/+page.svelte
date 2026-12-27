<script lang="ts">
  import LessonText from '#lib/components/LessonText.svelte';
  import Quiz from '#lib/components/Quiz.svelte';

  let { data } = $props();
  const lesson = $derived(data.lesson);
</script>

<svelte:head><title>{lesson.title} | NetOps Labs</title></svelte:head>

<main class="page with-panel">
  <article>
    {#if lesson.place}<a href="/tracks/{lesson.place.track}">{lesson.place.track_name}, {lesson.place.module}</a>{/if}
    <h1>{lesson.title}</h1>
    <LessonText text={lesson.text} />
  </article>
  {#key lesson.id}<Quiz {lesson} />{/key}
</main>
