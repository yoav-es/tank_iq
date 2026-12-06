// ui/src/main.ts
import { createApp } from 'vue';
import { createPinia } from 'pinia';
import App from './App.vue';
import router from './router';
import { useLayoutStore } from './stores/layoutStore';
import './main.css';

const app = createApp(App);
const pinia = createPinia();

app.use(pinia);
app.use(router);

// ✅ Apply persisted layout state safely
useLayoutStore(pinia).init();

app.mount('#app');
