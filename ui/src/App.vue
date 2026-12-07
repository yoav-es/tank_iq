<!-- ui/src/App.vue -->
<template>
  <div id="app">
    <!-- Sign-in page: on its own, without the navigation -->
    <main v-if="$route.meta.public" class="content content--standalone">
      <router-view />
    </main>

    <div v-else class="app-layout">
      <!-- Sidebar -->
      <aside class="sidebar">
        <h2 class="sidebar__title">{{ appTitle }}</h2>
        <nav>
          <ul class="sidebar__list">
            <li v-for="item in navItems" :key="item.to" class="sidebar__item">
              <router-link :to="item.to" class="sidebar__link" active-class="sidebar__link--active">
                <svg
                  class="sidebar__icon"
                  viewBox="0 0 24 24"
                  width="18"
                  height="18"
                  fill="currentColor"
                  aria-hidden="true"
                >
                  <path :d="item.iconPath" />
                </svg>
                <span>{{ item.label }}</span>
              </router-link>
            </li>
          </ul>
        </nav>

        <!-- Signed-in user -->
        <div v-if="auth.user" class="sidebar__account">
          <span class="sidebar__user" :title="auth.user.email">{{ auth.user.username }}</span>
          <span v-if="auth.user.is_demo" class="sidebar__demo">Demo, reset daily</span>
          <button
            type="button"
            class="button button--secondary sidebar__signout"
            :disabled="signingOut"
            @click="signOut"
          >
            Sign out
          </button>
        </div>
      </aside>

      <!-- Main Content -->
      <main class="content" :class="{ 'content--no-scroll': $route.name === 'Dashboard' }">
        <router-view />
      </main>
    </div>

    <!-- Footer -->
    <footer class="footer">
      <span class="footer__brand">TankIQ by Yoav‑ES || Version {{ appVersion }} || </span>
      <router-link to="/privacy" class="footer__link">Privacy</router-link>
      <button
        type="button"
        class="button button--secondary button--small footer__button"
        @click="layoutStore.toggleDarkMode()"
      >
        <!-- Sun in dark mode (switch to light), moon in light mode -->
        <svg
          v-if="layoutStore.darkMode"
          width="16"
          height="16"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          stroke-width="2"
          stroke-linecap="round"
          aria-hidden="true"
        >
          <circle cx="12" cy="12" r="4" />
          <path
            d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"
          />
        </svg>
        <svg
          v-else
          width="16"
          height="16"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          stroke-width="2"
          stroke-linecap="round"
          stroke-linejoin="round"
          aria-hidden="true"
        >
          <path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z" />
        </svg>
        {{ layoutStore.darkMode ? 'Light Mode' : 'Dark Mode' }}
      </button>
    </footer>
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue';
import { useRouter } from 'vue-router';
import { useLayoutStore } from './stores/layoutStore';
import { useAuthStore } from './stores/authStore';

const appTitle = 'TankIQ';
const appVersion = __APP_VERSION__;
const layoutStore = useLayoutStore();
const auth = useAuthStore();
const router = useRouter();
const signingOut = ref(false);

async function signOut(): Promise<void> {
  signingOut.value = true;
  try {
    await auth.signOut();
  } catch (err) {
    // The UI is signed out either way (see authStore.signOut)
    console.warn('Sign-out request failed:', err);
  } finally {
    signingOut.value = false;
    await router.push({ name: 'Login' });
  }
}

// Sidebar navigation items
const navItems = [
  {
    to: '/dashboard',
    label: 'Dashboard',
    iconPath: 'M3 13h8V3H3v10zm0 8h8v-6H3v6zm10 0h8v-10h-8v10zm0-18v6h8V3h-8z',
  },
  {
    to: '/stats',
    label: 'Statistics',
    iconPath: 'M3 17h2v-7H3v7zm4 0h2V7H7v10zm4 0h2v-4h-2v4zm4 0h2V4h-2v13zm4 0h2v-9h-2v9z',
  },
  {
    to: '/log',
    label: 'Log',
    iconPath: 'M3 5v14h18V5H3zm16 12H5V7h14v10z',
  },
  {
    to: '/account',
    label: 'Account',
    iconPath:
      'M12 12c2.7 0 4.8-2.2 4.8-4.8S14.7 2.4 12 2.4 7.2 4.5 7.2 7.2 9.3 12 12 12zm0 2.4c-3.2 0-9.6 1.6-9.6 4.8v2.4h19.2v-2.4c0-3.2-6.4-4.8-9.6-4.8z',
  },
];
</script>

<style scoped>
/* ==========================================================================
   App layout (scoped to App.vue)
   ========================================================================== */
#app {
  display: flex;
  flex-direction: column;
  min-height: 100vh;
}

.app-layout {
  flex: 1;
  display: grid;
  grid-template-columns: clamp(100px, 12vw, 160px) 1fr;
  min-height: 0;
}

/* Sidebar */
.sidebar {
  background: var(--color-surface);
  padding: var(--space-md);
  border-right: 1px solid var(--color-line);
  display: flex;
  flex-direction: column;
}

.sidebar__title {
  color: var(--color-accent);
  margin-bottom: var(--space-md);
}

.sidebar__list {
  list-style: none;
  padding: 0;
  margin: 0;
}

.sidebar__item {
  margin-bottom: var(--space-md);
}

.sidebar__link {
  display: flex;
  align-items: center;
  gap: var(--space-sm);
  padding: var(--space-sm) var(--space-md);
  border-radius: var(--radius-sm);
  text-decoration: none;
  color: var(--color-text);
  transition:
    background-color var(--transition-fast),
    color var(--transition-fast);
}

/* Icons keep their size; otherwise a long label ("Dashboard") squeezes its icon to a dot */
.sidebar__icon {
  flex-shrink: 0;
}

.sidebar__link:hover {
  background-color: var(--color-raised);
}

/* :hover too, or hovering the current page's link would replace its highlight */
.sidebar__link--active,
.sidebar__link--active:hover {
  background-color: var(--color-tint);
  color: var(--color-accent-text);
  font-weight: 600;
}

/* Content */
.content {
  background: var(--color-bg);
  padding: var(--space-lg);
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  padding-bottom: var(--space-xl); /* use token instead of hard-coded 48px */
}

.content--standalone {
  min-height: 100vh;
}

/* Signed-in user, at the bottom of the sidebar */
.sidebar__account {
  margin-top: auto;
  display: flex;
  flex-direction: column;
  gap: var(--space-sm);
  padding-top: var(--space-md);
  padding-bottom: var(--space-xl); /* stay clear of the fixed footer */
  border-top: 1px solid var(--color-line);
}

.sidebar__user {
  font-weight: 600;
  color: var(--color-text);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.sidebar__demo {
  font-size: var(--font-size-xs);
  opacity: 0.8;
}

.sidebar__signout {
  font-size: var(--font-size-sm);
  padding: var(--space-xs) var(--space-sm);
}

.content--no-scroll {
  overflow-y: hidden;
}

/* Footer */
.footer {
  position: fixed;
  bottom: 0;
  left: 0;
  right: 0;
  background: var(--color-raised);
  color: var(--color-text);
  border-top: 1px solid var(--color-line);

  display: flex;
  justify-content: center;
  gap: var(--space-md);
  align-items: center;
  padding: 0 var(--space-md);
  font-size: var(--font-size-sm);
  box-shadow: var(--shadow-sm); /* use token */
}

.footer__brand {
  font-weight: 500;
  color: var(--color-text);
  opacity: 0.8;
}

.footer__link {
  color: var(--color-text);
  font-weight: 500;
}

.footer__button {
  font-size: var(--font-size-sm);
}

/* Responsive */
@media (max-width: 768px) {
  .app-layout {
    grid-template-columns: 1fr;
  }

  .sidebar {
    width: 100%;
    height: auto;
    position: relative;
    border-right: none;
    border-bottom: 1px solid var(--color-line);
  }
}
</style>
