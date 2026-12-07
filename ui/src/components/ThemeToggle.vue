<!-- Sun/moon button that switches between the light and the dark theme -->
<template>
  <button
    type="button"
    class="theme-toggle"
    :aria-label="label"
    :title="label"
    @click="layoutStore.toggleDarkMode()"
  >
    <!-- Sun in dark mode (switch to light), moon in light mode -->
    <Sun v-if="layoutStore.darkMode" :size="18" aria-hidden="true" class="theme-toggle__icon" />
    <Moon v-else :size="18" aria-hidden="true" class="theme-toggle__icon" />
  </button>
</template>

<script setup lang="ts">
import { computed } from 'vue';
import { Moon, Sun } from 'lucide-vue-next';
import { useLayoutStore } from '../stores/layoutStore';

const layoutStore = useLayoutStore();
const label = computed(() =>
  layoutStore.darkMode ? 'Switch to light mode' : 'Switch to dark mode',
);
</script>

<style scoped>
.theme-toggle {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 44px;
  height: 44px;
  flex-shrink: 0;
  border: 1px solid var(--color-input-line);
  border-radius: var(--radius-lg);
  background: var(--color-surface);
  color: var(--color-text);
  cursor: pointer;
  transition:
    background-color var(--transition-fast),
    border-color var(--transition-fast);
}

.theme-toggle:hover {
  background: var(--color-raised);
}

.theme-toggle:focus-visible {
  outline: 3px solid var(--color-ring);
  outline-offset: 2px;
}

/* The new icon spins in after a switch */
.theme-toggle__icon {
  animation: theme-spin 0.4s ease;
}

@keyframes theme-spin {
  from {
    transform: rotate(-90deg) scale(0.6);
    opacity: 0;
  }
}
</style>
