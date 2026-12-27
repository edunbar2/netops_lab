import adapter from '@sveltejs/adapter-static';
import { sveltekit } from '@sveltejs/kit/vite';
import { defineConfig } from 'vite';

// While developing, the pages come from Vite and everything else from the Python service.
const service = process.env.NETOPS_SERVICE ?? 'http://127.0.0.1:8600';

export default defineConfig({
  plugins: [
    sveltekit({
      compilerOptions: {
        runes: ({ filename }) => (filename.split(/[/\\]/).includes('node_modules') ? undefined : true)
      },
      // The Python service sends index.html for every page, and the browser draws it.
      adapter: adapter({ fallback: 'index.html' })
    })
  ],
  server: { proxy: { '/api': { target: service, ws: true } } }
});
