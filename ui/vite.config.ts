import { defineConfig } from 'vite';
import vue from '@vitejs/plugin-vue';
import { VitePWA } from 'vite-plugin-pwa';
import { version } from './package.json';

export default defineConfig({
  plugins: [
    vue(),
    // Installable app (PWA): a web app manifest and a service worker.
    // The service worker keeps the app's own files (HTML, JS, CSS, fonts, icons)
    // so it opens at once; API calls always go to the server, so the numbers are
    // never out of date. A new version takes over as soon as the browser finds
    // it, and the page reloads onto it (see src/serviceWorker.ts).
    VitePWA({
      registerType: 'autoUpdate',
      // Registered by the app itself (src/serviceWorker.ts), not by a separate
      // script, so the page can reload onto a new version instead of running
      // the cached old one
      injectRegister: false,
      manifest: {
        id: '/',
        name: 'TankIQ',
        short_name: 'TankIQ',
        description: 'Log every fill-up. See what your car really uses.',
        lang: 'en',
        start_url: '/',
        scope: '/',
        display: 'standalone',
        // Status bar and title bar: the logo's deep teal; splash screen: the page colour
        theme_color: '#0d3d38',
        background_color: '#f4f7f6',
        icons: [
          { src: '/icon-192.png', sizes: '192x192', type: 'image/png' },
          { src: '/icon-512.png', sizes: '512x512', type: 'image/png' },
          {
            src: '/icon-maskable-512.png',
            sizes: '512x512',
            type: 'image/png',
            purpose: 'maskable',
          },
        ],
      },
      workbox: {
        // Fonts: only the Latin subsets; the others load when a page needs them
        globPatterns: ['**/*.{js,css,html,ico,png,svg}', 'assets/*latin*.woff2'],
        // Pages (/log, /stats ...) open from the cached index.html; Vue Router does the rest
        navigateFallback: '/index.html',
        // ... except the API, which must always reach the server
        navigateFallbackDenylist: [/^\/api\//],
        cleanupOutdatedCaches: true,
        // A new version takes over as soon as it is installed. Without this it
        // waits until every TankIQ tab (and the installed app) is closed, and
        // open pages keep running the old app against the new server
        skipWaiting: true,
        // Take charge of the page that installed it too, not only from the next visit
        clientsClaim: true,
      },
    }),
  ],
  // The app version from package.json, shown in the footer (set with scripts/bump_version.py)
  define: {
    __APP_VERSION__: JSON.stringify(version),
  },
  resolve: {
    alias: {
      '@': '/src',
    },
  },
  server: {
    proxy: {
      // Dev only: forward /api/* to the backend, mirroring nginx in Docker.
      // Override the target with VITE_PROXY_TARGET if the backend runs elsewhere.
      '/api': {
        target: process.env.VITE_PROXY_TARGET || 'http://localhost:8000',
        changeOrigin: true,
        rewrite: (path) => path.replace(/^\/api/, ''),
      },
    },
  },
});
