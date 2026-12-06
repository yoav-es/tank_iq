// ui/src/main.ts
import { createApp } from 'vue';
import { createPinia } from 'pinia';
import App from './App.vue';
import router from './router';
import { useLayoutStore } from './stores/layoutStore';
import { useAuthStore } from './stores/authStore';
import { setUnauthorizedHandler } from './services/api-service';
import './main.css';

const app = createApp(App);
const pinia = createPinia();

app.use(pinia);
app.use(router);

// ✅ Apply persisted layout state safely
useLayoutStore(pinia).init();

// When the API says the session is gone (expired, or signed out in another
// tab), forget the user and show the sign-in page, then return to this page.
setUnauthorizedHandler(() => {
  const auth = useAuthStore(pinia);
  if (!auth.isSignedIn) return; // already handled
  auth.clear();
  const current = router.currentRoute.value;
  void router.push({ name: 'Login', query: { redirect: current.fullPath, expired: '1' } });
});

app.mount('#app');
