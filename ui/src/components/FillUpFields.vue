<!-- The fields of one fill-up, shared by the "New fill-up" card and the edit dialog.
     The wrapper uses display: contents, so the parent's grid lays out the fields. -->
<template>
  <div class="fill-up-fields">
    <div class="field">
      <label class="field__label" :for="`${idPrefix}-date`">Date</label>
      <input :id="`${idPrefix}-date`" v-model="form.date" type="date" required class="input" />
    </div>
    <div class="field">
      <label class="field__label" :for="`${idPrefix}-odometer`">
        Odometer ({{ u.label.distance }})
      </label>
      <input
        :id="`${idPrefix}-odometer`"
        v-model.number="form.odometer"
        type="number"
        step="1"
        min="0"
        :max="limits.odometer"
        inputmode="numeric"
        placeholder="Optional"
        class="input"
      />
    </div>
    <div class="field">
      <label class="field__label" :for="`${idPrefix}-distance`">
        Distance ({{ u.label.distance }})
      </label>
      <input
        :id="`${idPrefix}-distance`"
        v-model.number="form.distance"
        type="number"
        step="0.1"
        min="0"
        :max="limits.distance"
        inputmode="decimal"
        :required="!hasOdometer"
        :placeholder="hasOdometer ? 'Automatic' : undefined"
        class="input"
      />
    </div>
    <div class="field">
      <label class="field__label" :for="`${idPrefix}-amount`">{{ u.label.amountName }}</label>
      <input
        :id="`${idPrefix}-amount`"
        v-model.number="form.amount"
        type="number"
        step="0.01"
        min="0.01"
        :max="limits.amount"
        inputmode="decimal"
        required
        class="input"
      />
    </div>
    <div class="field">
      <label class="field__label" :for="`${idPrefix}-price`">
        Price per {{ u.label.amountSingular }} ({{ u.label.currency }})
      </label>
      <input
        :id="`${idPrefix}-price`"
        v-model.number="form.price_per_unit"
        type="number"
        step="0.01"
        min="0"
        :max="limits.price"
        inputmode="decimal"
        required
        class="input"
      />
    </div>
    <div class="field">
      <label class="field__label" :for="`${idPrefix}-notes`">Notes (optional)</label>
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
import { computed } from 'vue';
import { useUnits } from '../composables/useUnits';
import type { FuelEntryForm } from '../types/FuelEntry';

defineProps<{ idPrefix: string }>();
const form = defineModel<FuelEntryForm>({ required: true });

// Values are typed in the user's units (see FuelEntryForm)
const u = useUnits();

// The server's limits (app/models.py, and the car's energy type in
// app/energy.py), in the car's units, so the browser stops a value that is too
// large before it is sent
const limits = computed(() => ({
  odometer: Math.floor(u.value.distanceValue(2_000_000)),
  distance: Math.floor(u.value.distanceValue(5000)),
  amount: Math.floor(u.value.amountValue(u.value.energy.maxAmount)),
  price: Math.floor(u.value.priceValue(1000)),
}));

// With an odometer reading the distance may stay empty: the server works it
// out from the previous reading (and says so when there is none).
const hasOdometer = computed(
  () => form.value.odometer !== null && (form.value.odometer as unknown) !== '',
);
</script>

<style scoped>
.fill-up-fields {
  display: contents;
}
</style>
