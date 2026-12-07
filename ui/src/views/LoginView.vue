<!-- ui/src/views/LoginView.vue -->
<template>
  <section class="login">
    <form class="login__card panel" novalidate @submit.prevent="submit">
      <h1 class="login__title">Sign in to TankIQ</h1>

      <p v-if="sessionExpired && !errorText" class="login__notice" role="status">
        Your session has ended. Please sign in again.
      </p>

      <label class="login__field">
        <span>Username or email</span>
        <input
          v-model.trim="loginName"
          class="input"
          name="username"
          autocomplete="username"
          autocapitalize="none"
          spellcheck="false"
          maxlength="254"
          required
          :disabled="submitting"
        />
      </label>

      <label class="login__field">
        <span>Password</span>
        <input
          v-model="password"
          class="input"
          type="password"
          name="password"
          autocomplete="current-password"
          maxlength="128"
          required
          :disabled="submitting"
        />
      </label>

      <!-- role="alert": screen readers announce the error as soon as it appears -->
      <p v-if="errorText" class="login__error" role="alert">{{ errorText }}</p>

      <button
        type="submit"
        class="button button--primary login__submit"
        :disabled="submitting || !canSubmit"
      >
        {{ submitting ? 'Signing in…' : 'Sign in' }}
      </button>

      <p class="login__hint">Accounts are created by the administrator.</p>

      <template v-if="demoAvailable">
        <div class="login__divider" aria-hidden="true"><span>or</span></div>
        <button
          type="button"
          class="button button--secondary login__submit"
          :disabled="submitting"
          @click="tryDemo"
        >
          Try the demo
        </button>
        <p class="login__hint">A shared account with sample data, reset every day.</p>
      </template>
    </form>
  </section>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import { useAuthStore } from '../stores/authStore';
import { safeRedirect } from '../utils/redirect';
import { ApiError, isDemoAvailable } from '../services/api-service';

const route = useRoute();
const router = useRouter();
const auth = useAuthStore();

const loginName = ref('');
const password = ref('');
const submitting = ref(false);
const errorText = ref('');

const demoAvailable = ref(false);

const sessionExpired = computed(() => route.query.expired === '1');

onMounted(async () => {
  demoAvailable.value = await isDemoAvailable();
});
const canSubmit = computed(() => loginName.value.length > 0 && password.value.length > 0);

/** Run a sign-in attempt; shows the reason when it fails. */
async function attempt(signIn: () => Promise<void>): Promise<boolean> {
  submitting.value = true;
  errorText.value = '';
  try {
    await signIn();
    await router.replace(safeRedirect(route.query.redirect));
    return true;
  } catch (err) {
    if (err instanceof ApiError && err.status === 429) {
      errorText.value = 'Too many sign-in attempts. Please wait a minute and try again.';
    } else if (err instanceof ApiError && err.status === 401) {
      errorText.value = 'Invalid username or password.';
    } else if (err instanceof ApiError && err.status === 404) {
      errorText.value = 'The demo is not available right now.';
    } else {
      errorText.value = 'Could not reach the server. Please try again.';
    }
    return false;
  } finally {
    submitting.value = false;
  }
}

async function submit(): Promise<void> {
  if (!canSubmit.value || submitting.value) return;
  if (!(await attempt(() => auth.signIn(loginName.value, password.value)))) {
    // Never keep a rejected password in the form
    password.value = '';
  }
}

async function tryDemo(): Promise<void> {
  if (!submitting.value) await attempt(() => auth.signInDemo());
}
</script>

<style scoped>
.login {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: var(--space-lg);
}

.login__card {
  width: min(100%, 22rem);
  display: flex;
  flex-direction: column;
  gap: var(--space-md);
  padding: var(--space-lg);
}

.login__title {
  margin: 0;
  font-size: var(--font-size-xl);
  color: var(--color-text);
}

.login__field {
  display: flex;
  flex-direction: column;
  gap: var(--space-xs);
  font-size: var(--font-size-md);
  color: var(--color-text);
}

.login__field .input {
  height: 2.5rem;
}

.login__submit {
  height: 2.5rem;
  font-weight: 600;
}

.login__submit:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

.login__error,
.login__notice {
  margin: 0;
  padding: var(--space-sm) var(--space-md);
  border-radius: var(--radius-sm);
  font-size: var(--font-size-md);
}

.login__error {
  color: var(--color-on-danger);
  background: var(--color-danger);
}

.login__notice {
  color: var(--color-text);
  background: var(--color-raised);
  border: 1px solid var(--color-line);
}

.login__divider {
  display: flex;
  align-items: center;
  gap: var(--space-sm);
  font-size: var(--font-size-sm);
  opacity: 0.7;
}

.login__divider::before,
.login__divider::after {
  content: '';
  flex: 1;
  border-top: 1px solid var(--color-line);
}

.login__hint {
  margin: 0;
  font-size: var(--font-size-sm);
  color: var(--color-text);
  opacity: 0.7;
  text-align: center;
}
</style>
