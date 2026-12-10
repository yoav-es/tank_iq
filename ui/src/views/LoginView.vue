<!-- ui/src/views/LoginView.vue -->
<template>
  <section class="login">
    <!-- Name and what the app does -->
    <div class="login__brand rise">
      <span class="login__logo" aria-hidden="true"><Fuel :size="24" /></span>
      <p class="login__name">Tank<span class="login__accent">IQ</span></p>
      <p class="login__tagline">Log every fill-up. See what your car really uses.</p>
    </div>

    <form class="login__card panel rise" style="--i: 1" novalidate @submit.prevent="submit">
      <h1 class="login__title">Sign in</h1>

      <p v-if="sessionExpired && !errorText" class="message message--info" role="status">
        <Info :size="18" aria-hidden="true" />Your session has ended. Please sign in again.
      </p>

      <label class="field">
        <span class="field__label">Username or email</span>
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

      <label class="field">
        <span class="field__label">Password</span>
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
      <p v-if="errorText" class="message message--error" role="alert">
        <CircleAlert :size="18" aria-hidden="true" />{{ errorText }}
      </p>

      <button type="submit" class="button button--secondary" :disabled="submitting || !canSubmit">
        {{ submitting ? 'Signing in…' : 'Sign in' }}
      </button>

      <p class="login__hint">Accounts are created by the administrator.</p>

      <template v-if="demoAvailable">
        <div class="login__divider" aria-hidden="true"><span>or</span></div>
        <button
          type="button"
          class="button button--primary"
          :disabled="submitting"
          @click="tryDemo"
        >
          Try the demo
        </button>
        <p class="login__hint">
          A shared account with sample data, put back after 30 quiet minutes.
        </p>
      </template>
    </form>
  </section>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue';
import { CircleAlert, Fuel, Info } from 'lucide-vue-next';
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
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: var(--space-lg);
  padding: var(--space-lg) var(--space-md);
}

/* Logo, name and tagline above the card */
.login__brand {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: var(--space-xs);
  text-align: center;
}

.login__logo {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 48px;
  height: 48px;
  margin-bottom: var(--space-xs);
  border-radius: 14px;
  background: var(--color-hero);
  color: var(--color-hero-sub);
}

.login__name {
  margin: 0;
  font-family: var(--font-display);
  font-size: var(--font-size-2xl);
  font-weight: 700;
  letter-spacing: -0.01em;
  color: var(--color-text);
}

.login__accent {
  color: var(--color-accent-text);
}

.login__tagline {
  margin: 0;
  color: var(--color-muted);
}

.login__card {
  width: min(100%, 24rem);
  display: flex;
  flex-direction: column;
  gap: var(--space-md);
  padding: 28px;
  border-radius: 18px;
}

.login__title {
  margin: 0;
  font-size: var(--font-size-xl);
  font-weight: 700;
  letter-spacing: -0.01em;
  color: var(--color-text);
}

.login__divider {
  display: flex;
  align-items: center;
  gap: var(--space-sm);
  font-size: var(--font-size-sm);
  color: var(--color-muted);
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
  color: var(--color-muted);
  text-align: center;
}
</style>
