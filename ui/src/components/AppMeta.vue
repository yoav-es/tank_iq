<!-- Author, version and the Privacy link: at the bottom of the sidebar, or of the page on phones -->
<template>
  <p class="app-meta">
    TankIQ by Yoav‑ES · Version {{ appVersion }} ·
    <router-link to="/privacy" class="app-meta__link">Privacy</router-link>
  </p>
</template>

<script setup lang="ts">
const appVersion = __APP_VERSION__;
</script>

<style scoped>
.app-meta {
  margin: 0;
  font-size: var(--font-size-xs);
  color: var(--color-muted);
  line-height: 1.5;
}

.app-meta__link {
  color: inherit;
  text-decoration: underline;
}

.app-meta__link:hover {
  color: var(--color-accent-text);
}
</style>
