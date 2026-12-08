<!-- ui/src/App.vue -->
<template>
  <div id="app">
    <!-- Signed out (sign-in page, or the privacy notice): the page on its own -->
    <div v-if="standalone" class="standalone">
      <WheelBackground />
      <div class="standalone__bar"><ThemeToggle /></div>
      <main class="standalone__main">
        <router-view />
      </main>
      <AppMeta class="standalone__meta" />
    </div>

    <div v-else class="app-layout">
      <!-- Laptop: the sidebar -->
      <aside class="sidebar">
        <p class="brand sidebar__title">
          <span class="brand__logo" aria-hidden="true"><Fuel :size="18" /></span>
          <span>Tank<span class="brand__accent">IQ</span></span>
        </p>
        <CarPicker />
        <nav aria-label="Main">
          <ul class="sidebar__list">
            <li v-for="item in navItems" :key="item.to">
              <router-link :to="item.to" class="sidebar__link" active-class="sidebar__link--active">
                <component :is="item.icon" class="sidebar__icon" :size="18" aria-hidden="true" />
                <span>{{ item.label }}</span>
              </router-link>
            </li>
          </ul>
        </nav>

        <!-- Signed-in user, sign out, version and privacy -->
        <div class="sidebar__account">
          <div v-if="auth.user" class="sidebar__who">
            <span class="sidebar__avatar" aria-hidden="true">{{ initial }}</span>
            <div class="sidebar__names">
              <span class="sidebar__user" :title="auth.user.email">{{ auth.user.username }}</span>
              <span v-if="auth.user.is_demo" class="sidebar__demo">Demo, reset daily</span>
            </div>
          </div>
          <button
            type="button"
            class="button button--secondary button--small"
            :disabled="signingOut"
            @click="signOut"
          >
            Sign out
          </button>
          <AppMeta />
        </div>
      </aside>

      <!-- Phone: a top bar instead of the sidebar -->
      <header class="topbar">
        <p class="brand">
          <span class="brand__logo" aria-hidden="true"><Fuel :size="16" /></span>
          <span>Tank<span class="brand__accent">IQ</span></span>
        </p>
        <CarPicker compact class="topbar__car" />
        <ThemeToggle />
        <button
          type="button"
          class="topbar__signout"
          aria-label="Sign out"
          title="Sign out"
          :disabled="signingOut"
          @click="signOut"
        >
          <LogOut :size="18" aria-hidden="true" />
        </button>
      </header>

      <!-- Content, with the wheel behind it -->
      <div class="main">
        <WheelBackground />
        <main class="content">
          <div class="content__theme"><ThemeToggle /></div>
          <router-view />
          <AppMeta class="content__meta" />
        </main>
      </div>

      <!-- Messages after an action, with Undo where it applies -->
      <AppToast />

      <!-- Phone: the menu at the bottom, within reach of the thumb -->
      <nav class="tabbar" aria-label="Main">
        <router-link
          v-for="item in navItems"
          :key="item.to"
          :to="item.to"
          class="tabbar__link"
          active-class="tabbar__link--active"
        >
          <component :is="item.icon" :size="22" aria-hidden="true" />
          <span>{{ item.label }}</span>
        </router-link>
      </nav>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import {
  ChartColumn,
  Fuel,
  LayoutDashboard,
  LogOut,
  NotebookPen,
  UserRound,
} from 'lucide-vue-next';
import AppMeta from './components/AppMeta.vue';
import AppToast from './components/AppToast.vue';
import CarPicker from './components/CarPicker.vue';
import ThemeToggle from './components/ThemeToggle.vue';
import WheelBackground from './components/WheelBackground.vue';
import { useAuthStore } from './stores/authStore';

const auth = useAuthStore();
const route = useRoute();
const router = useRouter();
const signingOut = ref(false);

// The sign-in page always stands alone; the privacy notice does when nobody is signed in
const standalone = computed(() => route.name === 'Login' || (!!route.meta.public && !auth.user));
const initial = computed(() => auth.user?.username.charAt(0).toUpperCase() ?? '');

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

// Navigation items, shared by the sidebar and the phone menu
const navItems = [
  { to: '/dashboard', icon: LayoutDashboard, label: 'Dashboard' },
  { to: '/stats', icon: ChartColumn, label: 'Statistics' },
  { to: '/log', icon: NotebookPen, label: 'Log' },
  { to: '/account', icon: UserRound, label: 'Account' },
];
</script>

<style scoped>
/* ==========================================================================
   App layout (scoped to App.vue)
   Laptop: sidebar | content. Phone (768 px and less): top bar, content, menu bar.
   ========================================================================== */
.app-layout {
  display: grid;
  grid-template-columns: 220px minmax(0, 1fr);
  height: 100vh;
  height: 100dvh; /* phones: the visible height, without the browser's bars */
}

/* Logo and name, in the sidebar and the phone top bar */
.brand {
  display: flex;
  align-items: center;
  gap: 10px;
  margin: 0;
  font-family: var(--font-display);
  font-weight: 700;
  font-size: var(--font-size-xl);
  letter-spacing: -0.01em;
  color: var(--color-text);
}

.brand__accent {
  color: var(--color-accent-text);
}

/* Deep-teal square behind the fuel pump */
.brand__logo {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 34px;
  height: 34px;
  border-radius: 10px;
  background: var(--color-hero);
  color: var(--color-hero-sub);
}

/* Sidebar */
.sidebar {
  display: flex;
  flex-direction: column;
  gap: var(--space-lg);
  padding: var(--space-lg) var(--space-md);
  background: var(--color-surface);
  border-right: 1px solid var(--color-line);
  overflow-y: auto;
}

.sidebar__title {
  padding: 0 var(--space-sm);
}

.sidebar__list {
  display: flex;
  flex-direction: column;
  gap: var(--space-xs);
  list-style: none;
  padding: 0;
  margin: 0;
}

.sidebar__link {
  display: flex;
  align-items: center;
  gap: 12px;
  min-height: 44px;
  padding: 0 12px;
  border-radius: 10px;
  text-decoration: none;
  color: var(--color-muted);
  font-weight: 500;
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
  color: var(--color-text);
}

/* :hover too, or hovering the current page's link would replace its highlight */
.sidebar__link--active,
.sidebar__link--active:hover {
  background-color: var(--color-tint);
  color: var(--color-accent-text);
  font-weight: 600;
  box-shadow: inset 3px 0 0 var(--color-accent);
}

.sidebar__account {
  margin-top: auto;
  display: flex;
  flex-direction: column;
  gap: 12px;
  padding: var(--space-md) var(--space-sm) 0;
  border-top: 1px solid var(--color-line);
}

.sidebar__who {
  display: flex;
  align-items: center;
  gap: 10px;
  min-width: 0;
}

.sidebar__avatar {
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  width: 32px;
  height: 32px;
  border-radius: 50%;
  background: var(--color-tint);
  color: var(--color-accent-text);
  font-weight: 700;
  font-size: var(--font-size-sm);
}

.sidebar__names {
  display: flex;
  flex-direction: column;
  min-width: 0;
  line-height: 1.25;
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
  color: var(--color-muted);
}

/* Content area: the wheel sits behind the content, above the background */
.main {
  position: relative;
  isolation: isolate;
  overflow: hidden;
  min-height: 0;
  background: var(--color-bg);
}

.content {
  position: relative;
  height: 100%;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  padding: var(--space-xl) 40px var(--space-xl);
}

/* Theme switch at the top right of the page, in line with the page title */
.content__theme {
  position: absolute;
  top: var(--space-lg);
  right: var(--space-lg);
  z-index: 1;
}

/* Only on phones; on a laptop the sidebar shows this */
.content__meta {
  display: none;
}

.topbar,
.tabbar {
  display: none;
}

/* Signed out: the sign-in page or the privacy notice on its own */
.standalone {
  position: relative;
  isolation: isolate; /* the wheel sits behind the content, above the background */
  overflow: hidden;
  display: flex;
  flex-direction: column;
  min-height: 100vh;
  background: var(--color-bg);
}

.standalone__bar {
  display: flex;
  justify-content: flex-end;
  padding: var(--space-md) var(--space-md) 0;
}

.standalone__main {
  flex: 1;
  display: flex;
  flex-direction: column;
}

.standalone__meta {
  padding: var(--space-md);
  text-align: center;
}

/* ==========================================================================
   Phone
   ========================================================================== */
@media (max-width: 768px) {
  .app-layout {
    grid-template-columns: minmax(0, 1fr);
    grid-template-rows: auto minmax(0, 1fr) auto;
  }

  .sidebar,
  .content__theme {
    display: none;
  }

  .topbar {
    display: flex;
    align-items: center;
    gap: var(--space-sm);
    padding: 12px var(--space-md);
    background: var(--color-bg);
    border-bottom: 1px solid var(--color-line);
  }

  .topbar .brand {
    flex: 1;
  }

  /* Room for the logo, the theme and sign-out buttons beside it */
  .topbar__car {
    max-width: 45vw;
  }

  .topbar__signout {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 44px;
    height: 44px;
    border: 0;
    border-radius: var(--radius-lg);
    background: transparent;
    color: var(--color-muted);
    cursor: pointer;
  }

  .topbar__signout:hover {
    background: var(--color-raised);
    color: var(--color-text);
  }

  .topbar__signout:focus-visible {
    outline: 3px solid var(--color-ring);
    outline-offset: 2px;
  }

  .content {
    padding: var(--space-md);
  }

  .content__meta {
    display: block;
    margin-top: auto;
    padding-top: var(--space-lg);
    text-align: center;
  }

  .tabbar {
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    padding: 6px var(--space-sm);
    padding-bottom: calc(6px + env(safe-area-inset-bottom));
    background: var(--color-surface);
    border-top: 1px solid var(--color-line);
  }

  .tabbar__link {
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    gap: 2px;
    min-height: 52px;
    border-radius: var(--radius-lg);
    font-size: var(--font-size-xs);
    font-weight: 500;
    color: var(--color-muted);
    text-decoration: none;
    transition:
      background-color var(--transition-fast),
      color var(--transition-fast);
  }

  .tabbar__link--active {
    background: var(--color-tint);
    color: var(--color-accent-text);
    font-weight: 600;
  }
}
</style>
