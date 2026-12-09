<!-- ui/src/components/PageNav.vue -->
<!-- Previous / Next with "Page 2 of 5"; hidden when everything fits on one page. -->
<template>
  <nav v-if="pages > 1" class="page-nav" :aria-label="label">
    <button
      type="button"
      class="button button--secondary button--small"
      :disabled="page <= 1"
      @click="emit('prev')"
    >
      Previous
    </button>
    <span class="page-nav__page">Page {{ page }} of {{ pages }}</span>
    <button
      type="button"
      class="button button--secondary button--small"
      :disabled="page >= pages"
      @click="emit('next')"
    >
      Next
    </button>
  </nav>
</template>

<script setup lang="ts">
defineProps<{
  page: number;
  pages: number;
  /** What the pages are of, for screen readers: "Fill-up pages" */
  label: string;
}>();

const emit = defineEmits<{ prev: []; next: [] }>();
</script>

<style scoped>
.page-nav {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: var(--space-md);
  padding: 12px 20px;
  border-top: 1px solid var(--color-line);
}

.page-nav__page {
  color: var(--color-muted);
  font-size: var(--font-size-sm);
}

@media (max-width: 768px) {
  .page-nav {
    padding: 12px 0 0;
    border-top: 0;
  }
}
</style>
