<!-- Which car every page shows; only there when the account has more than one -->
<template>
  <label v-if="vehicles.length > 1" class="car-picker" :class="{ 'car-picker--busy': switching }">
    <span :class="compact ? 'u-visually-hidden' : 'car-picker__label'">Car</span>
    <span class="car-picker__box">
      <CarFront :size="16" aria-hidden="true" class="car-picker__icon" />
      <select
        class="car-picker__select"
        :value="currentId ?? undefined"
        :disabled="switching"
        @change="choose"
      >
        <option v-for="car in vehicles" :key="car.id" :value="car.id">{{ car.name }}</option>
      </select>
    </span>
  </label>
</template>

<script setup lang="ts">
import { ref } from 'vue';
import { storeToRefs } from 'pinia';
import { CarFront } from 'lucide-vue-next';
import { useVehicleStore } from '../stores/vehicleStore';

/** Compact (phone top bar): the label is read by screen readers only. */
defineProps<{ compact?: boolean }>();

const store = useVehicleStore();
const { vehicles, currentId } = storeToRefs(store);
const switching = ref(false);

async function choose(event: Event): Promise<void> {
  switching.value = true;
  try {
    await store.select(Number((event.target as HTMLSelectElement).value));
  } finally {
    switching.value = false;
  }
}
</script>

<style scoped>
.car-picker {
  display: flex;
  flex-direction: column;
  gap: 6px;
  min-width: 0;
}

.car-picker__label {
  padding: 0 var(--space-sm);
  font-size: var(--font-size-xs);
  font-weight: 600;
  letter-spacing: 0.04em;
  text-transform: uppercase;
  color: var(--color-muted);
}

/* The icon sits inside the box, before the car's name */
.car-picker__box {
  position: relative;
  display: flex;
  align-items: center;
  min-width: 0;
}

.car-picker__icon {
  position: absolute;
  left: 12px;
  color: var(--color-accent-text);
  pointer-events: none;
}

.car-picker__select {
  width: 100%;
  min-width: 0;
  height: 44px;
  padding: 0 12px 0 36px;
  border: 1px solid var(--color-input-line);
  border-radius: 10px;
  background-color: var(--color-surface);
  color: var(--color-text);
  font: inherit;
  font-weight: 600;
  text-overflow: ellipsis;
  cursor: pointer;
}

.car-picker__select:focus-visible {
  outline: 3px solid var(--color-ring);
  outline-offset: 2px;
}

.car-picker--busy .car-picker__select {
  cursor: progress;
  opacity: 0.7;
}
</style>
