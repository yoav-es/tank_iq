<!-- The fields of one fill-up, shared by the "New fill-up" card and the edit dialog.
     The wrapper uses display: contents, so the parent's grid lays out the fields. -->
<template>
  <div class="fill-up-fields">
    <div class="fill-up-fields__field">
      <label class="fill-up-fields__label" :for="`${idPrefix}-date`">Date</label>
      <input :id="`${idPrefix}-date`" v-model="form.date" type="date" required class="input" />
    </div>
    <div class="fill-up-fields__field">
      <label class="fill-up-fields__label" :for="`${idPrefix}-distance`">Distance (km)</label>
      <input
        :id="`${idPrefix}-distance`"
        v-model.number="form.distance"
        type="number"
        step="0.1"
        min="0"
        max="5000"
        inputmode="decimal"
        required
        class="input"
      />
    </div>
    <div class="fill-up-fields__field">
      <label class="fill-up-fields__label" :for="`${idPrefix}-liters`">Liters</label>
      <input
        :id="`${idPrefix}-liters`"
        v-model.number="form.liters"
        type="number"
        step="0.01"
        min="0.01"
        max="200"
        inputmode="decimal"
        required
        class="input"
      />
    </div>
    <div class="fill-up-fields__field">
      <label class="fill-up-fields__label" :for="`${idPrefix}-price`">Price per liter (₪)</label>
      <input
        :id="`${idPrefix}-price`"
        v-model.number="form.price_per_liter"
        type="number"
        step="0.01"
        min="0"
        max="1000"
        inputmode="decimal"
        required
        class="input"
      />
    </div>
    <div class="fill-up-fields__field">
      <label class="fill-up-fields__label" :for="`${idPrefix}-notes`">Notes (optional)</label>
      <input
        :id="`${idPrefix}-notes`"
        v-model="form.notes"
        type="text"
        maxlength="500"
        placeholder="e.g. highway trip"
        class="input"
      />
    </div>
  </div>
</template>

<script setup lang="ts">
import type { FuelEntryForm } from '../types/FuelEntry';

defineProps<{ idPrefix: string }>();
const form = defineModel<FuelEntryForm>({ required: true });
</script>

<style scoped>
.fill-up-fields {
  display: contents;
}

.fill-up-fields__field {
  display: flex;
  flex-direction: column;
  gap: 6px;
  min-width: 0;
}

.fill-up-fields__label {
  font-size: var(--font-size-sm);
  font-weight: 600;
  color: var(--color-text);
}

/* 44 px tall, easy to hit with a thumb at the pump */
.fill-up-fields .input {
  height: 44px;
  padding: 0 12px;
  border-radius: 10px;
  font-size: 1rem; /* 16 px or more keeps phones from zooming in on focus */
}
</style>
