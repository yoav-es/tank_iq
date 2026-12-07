<!-- The message after adding, saving or deleting (with Undo), and errors: top right,
     at the top on a phone. The region is always there, so screen readers announce
     each new message. -->
<template>
  <div class="app-toast" role="status">
    <transition name="app-toast">
      <div
        v-if="toast"
        :key="toast.id"
        class="app-toast__message"
        :class="`app-toast__message--${toast.type}`"
      >
        <CircleCheck v-if="toast.type === 'success'" :size="20" aria-hidden="true" />
        <CircleAlert v-else :size="20" aria-hidden="true" />
        <span>{{ toast.text }}</span>
        <button v-if="toast.undo" type="button" class="app-toast__undo" @click="undoToast">
          Undo
        </button>
      </div>
    </transition>
  </div>
</template>

<script setup lang="ts">
import { CircleAlert, CircleCheck } from 'lucide-vue-next';
import { useToast } from '../composables/useToast';

const { toast, undoToast } = useToast();
</script>

<style scoped>
.app-toast {
  position: fixed;
  top: var(--space-lg);
  right: var(--space-lg);
  z-index: var(--z-toast);
}

.app-toast__message {
  display: flex;
  align-items: center;
  gap: 12px;
  max-width: 420px;
  padding: 12px 12px 12px 16px;
  border-radius: 14px;
  background: var(--color-hero);
  color: var(--color-hero-text);
  box-shadow: 0 16px 36px -12px rgba(0, 0, 0, 0.45);
  font-weight: 500;
}

.app-toast__message svg {
  flex-shrink: 0;
  color: var(--color-hero-sub);
}

.app-toast__message--error {
  background: var(--color-danger);
  color: var(--color-on-danger);
}

.app-toast__message--error svg {
  color: inherit;
}

.app-toast__undo {
  min-height: 36px;
  padding: 0 12px;
  border: 0;
  border-radius: 8px;
  background: transparent;
  color: var(--color-hero-sub);
  font: inherit;
  font-weight: 700;
  text-decoration: underline;
  cursor: pointer;
}

.app-toast__undo:hover {
  background: rgba(255, 255, 255, 0.1);
}

.app-toast__undo:focus-visible {
  outline: 3px solid var(--color-hero-sub);
  outline-offset: 1px;
}

.app-toast-enter-active,
.app-toast-leave-active {
  transition:
    opacity 0.25s ease,
    transform 0.25s ease;
}

.app-toast-enter-from,
.app-toast-leave-to {
  opacity: 0;
  transform: translateY(-12px);
}

@media (max-width: 768px) {
  .app-toast {
    top: 72px;
    left: var(--space-md);
    right: var(--space-md);
  }
}
</style>
