// ui/src/router/index.ts
import { createRouter, createWebHistory } from 'vue-router';
import type { RouteRecordRaw } from 'vue-router';

import DashboardView from '../views/DashboardView.vue';
import StatsView from '../views/StatsView.vue';
import LogView from '../views/LogView.vue';
import LoginView from '../views/LoginView.vue';
import AccountView from '../views/AccountView.vue';
import PrivacyView from '../views/PrivacyView.vue';
import { useAuthStore } from '../stores/authStore';
import { useVehicleStore } from '../stores/vehicleStore';
import { HOME, safeRedirect } from '../utils/redirect';

declare module 'vue-router' {
  interface RouteMeta {
    /** Reachable without signing in (all other pages need a signed-in user). */
    public?: boolean;
  }
}

/**
 * Application routes definition.
 * Each route maps a path to a view component.
 */
const routes: RouteRecordRaw[] = [
  { path: '/', redirect: HOME },
  { path: '/login', name: 'Login', component: LoginView, meta: { public: true } },
  { path: '/privacy', name: 'Privacy', component: PrivacyView, meta: { public: true } },
  { path: '/dashboard', name: 'Dashboard', component: DashboardView },
  { path: '/stats', name: 'Stats', component: StatsView },
  { path: '/log', name: 'Log', component: LogView },
  { path: '/account', name: 'Account', component: AccountView },
  { path: '/:pathMatch(.*)*', redirect: HOME }, // catch-all fallback
];

/**
 * Create and export Vue Router instance.
 * Uses HTML5 history mode for clean URLs.
 */
const router = createRouter({
  history: createWebHistory(),
  routes,
});

/**
 * Route guard: pages need a signed-in user; the login page is for signed-out
 * visitors. The server is asked once per page load (see authStore).
 */
router.beforeEach(async (to) => {
  const auth = useAuthStore();
  await auth.ensureChecked();

  if (to.name === 'Login' && auth.isSignedIn) return safeRedirect(to.query.redirect);
  // The units every page shows numbers in, before the first page appears
  if (auth.isSignedIn) await useVehicleStore().ensureLoaded();
  if (to.meta.public || auth.isSignedIn) return true;
  return { name: 'Login', query: to.fullPath === HOME ? {} : { redirect: to.fullPath } };
});

export default router;
