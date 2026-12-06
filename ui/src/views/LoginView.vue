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
    </form>
  </section>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue';
import { useRoute, useRouter } from 'vue-router';
import { useAuthStore } from '../stores/authStore';
import { safeRedirect } from '../utils/redirect';
import { ApiError } from '../services/api-service';

const route = useRoute();
const router = useRouter();
const auth = useAuthStore();

const loginName = ref('');
const password = ref('');
const submitting = ref(false);
const errorText = ref('');

const sessionExpired = computed(() => route.query.expired === '1');
const canSubmit = computed(() => loginName.value.length > 0 && password.value.length > 0);

async function submit(): Promise<void> {
  if (!canSubmit.value || submitting.value) return;
  submitting.value = true;
  errorText.value = '';
  try {
    await auth.signIn(loginName.value, password.value);
    await router.replace(safeRedirect(route.query.redirect));
  } catch (err) {
    if (err instanceof ApiError && err.status === 429) {
      errorText.value = 'Too many sign-in attempts. Please wait a minute and try again.';
    } else if (err instanceof ApiError && err.status === 401) {
      errorText.value = 'Invalid username or password.';
    } else {
      errorText.value = 'Could not reach the server. Please try again.';
    }
    // Never keep a rejected password in the form
    password.value = '';
  } finally {
    submitting.value = false;
  }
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
  color: var(--color-text-strong);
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
  color: #fff;
  background: var(--color-danger);
}

.login__notice {
  color: var(--color-text);
  background: var(--color-surface);
  border: 1px solid var(--color-border);
}

.login__hint {
  margin: 0;
  font-size: var(--font-size-sm);
  color: var(--color-text);
  opacity: 0.7;
  text-align: center;
}
</style>
