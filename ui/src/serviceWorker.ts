// ui/src/serviceWorker.ts
import { registerSW } from 'virtual:pwa-register';
import type { Router } from 'vue-router';

/** How often an open page asks the server whether there is a new version */
const CHECK_EVERY_MS = 60 * 60 * 1000;
/** Right after opening, a new version is loaded at once: nothing is typed yet */
const RELOAD_AT_ONCE_WITHIN_MS = 10_000;

/**
 * Register the service worker, and make sure the page never keeps running an
 * old version of the app.
 *
 * The service worker keeps the app's files so it opens at once, which means a
 * page first opens on the version it had before. The browser then finds the
 * new version and installs it. Without this, the old code would keep running
 * until the next visit, and an old app can break against a new server (3.0.0
 * renamed the entry fields: the old app showed empty values and a chart at 0).
 *
 * When a new version takes over:
 * - right after the page opened, it reloads at once;
 * - later (an open page checks every hour), it switches at the next move to
 *   another page, so nothing being typed is lost.
 */
export function keepAppUpToDate(router: Router): void {
  let updateWaiting = false;

  registerSW({
    immediate: true,
    onNeedReload() {
      if (performance.now() < RELOAD_AT_ONCE_WITHIN_MS) window.location.reload();
      else updateWaiting = true;
    },
    onRegisteredSW(_url, registration) {
      if (!registration) return;
      setInterval(() => void registration.update(), CHECK_EVERY_MS);
    },
  });

  router.beforeEach((to) => {
    if (!updateWaiting) return true;
    // A full page load of the page asked for, which gets the new version
    window.location.assign(to.fullPath);
    return false;
  });
}
