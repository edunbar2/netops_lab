<script lang="ts">
  import { switchTheme } from '#lib/browser.ts';
</script>

<button class="quiet" type="button" onclick={switchTheme} aria-label="Switch between light and dark">
  <svg aria-hidden="true" width="20" height="20" viewBox="0 0 20 20">
    <circle cx="10" cy="10" r="7.2" fill="none" stroke="currentColor" stroke-width="1.6" />
    <path d="M10 2.8a7.2 7.2 0 0 1 0 14.4z" fill="currentColor" />
  </svg>
</button>
