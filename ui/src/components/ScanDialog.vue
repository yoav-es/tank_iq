<!-- ui/src/components/ScanDialog.vue -->
<!--
  Scan a fill-up from photos, in two steps (docs/design.md, section 11):
  1. fuel: a photo of the receipt or of the pump's screen, or type it in;
  2. trip meter: a photo of it, or type it in.
  Then `done` hands what was read to the usual form, which opens filled in,
  with the fields that could not be read highlighted. Nothing is saved here.
  Photos are shrunk in the browser first (utils/photo.ts), which also leaves
  their metadata behind, and the server keeps neither them nor the numbers.
-->
<template>
  <dialog ref="dialog" class="scan-dialog" aria-labelledby="scan-title" @close="busy = false">
    <div class="scan-dialog__body">
      <h2 id="scan-title" class="scan-dialog__title">Scan a {{ u.label.entry }}</h2>
      <p class="scan-dialog__step">Step {{ step === 'fuel' ? 1 : 2 }} of 2</p>

      <template v-if="step === 'fuel'">
        <p class="scan-dialog__ask">Take a photo of the receipt, or of the pump's screen.</p>
        <div class="scan-dialog__choices">
          <button
            type="button"
            class="button button--primary"
            :disabled="busy"
            @click="pick('receipt')"
          >
            <Receipt :size="18" aria-hidden="true" />Receipt
          </button>
          <button
            type="button"
            class="button button--primary"
            :disabled="busy"
            @click="pick('pump')"
          >
            <Fuel :size="18" aria-hidden="true" />Pump screen
          </button>
          <button type="button" class="button button--secondary" :disabled="busy" @click="skip">
            Type it in
          </button>
        </div>
      </template>

      <template v-else>
        <p class="scan-dialog__ask">
          Take a photo of the trip meter: the distance since you last filled up.
        </p>
        <div class="scan-dialog__choices">
          <button
            type="button"
            class="button button--primary"
            :disabled="busy"
            @click="pick('trip')"
          >
            <Gauge :size="18" aria-hidden="true" />Trip meter
          </button>
          <button type="button" class="button button--secondary" :disabled="busy" @click="skip">
            Type it in
          </button>
        </div>
      </template>

      <!-- Read out by screen readers as it changes -->
      <p class="scan-dialog__status" role="status">{{ status }}</p>
      <p v-if="error" class="message message--error">{{ error }}</p>

      <p class="scan-dialog__privacy">
        Photos are read and then forgotten: they are not stored.
        <router-link to="/privacy#photos-you-scan">More</router-link>
      </p>

      <div class="scan-dialog__actions">
        <button type="button" class="button button--secondary" @click="close">Cancel</button>
      </div>
    </div>
    <input
      ref="file"
      type="file"
      accept="image/*"
      class="scan-dialog__file"
      tabindex="-1"
      aria-hidden="true"
      @change="onPhoto"
    />
  </dialog>
</template>

<script setup lang="ts">
import { ref, useTemplateRef } from 'vue';
import { Fuel, Gauge, Receipt } from 'lucide-vue-next';
import { useUnits } from '../composables/useUnits';
import { scanPhoto } from '../services/api-service';
import type { ScanKind } from '../types/Scan';
import { shrinkPhoto } from '../utils/photo';
import { combine, distanceFromScan, fuelFromScan, type ScanFill } from '../utils/scan';

/** What the photos gave, for the form to open with. */
const emit = defineEmits<{ done: [fill: ScanFill] }>();

const u = useUnits();
const dialog = useTemplateRef<HTMLDialogElement>('dialog');
const file = useTemplateRef<HTMLInputElement>('file');

const step = ref<'fuel' | 'trip'>('fuel');
const kind = ref<ScanKind>('receipt');
const busy = ref(false);
const status = ref('');
const error = ref('');
let fuel: ScanFill = { values: {}, unread: [] };

const NAMES: Record<ScanKind, string> = {
  receipt: 'the receipt',
  pump: "the pump's screen",
  trip: 'the trip meter',
};
const NOTHING: ScanFill = { values: {}, unread: [] };

function open(): void {
  step.value = 'fuel';
  fuel = NOTHING;
  busy.value = false;
  status.value = '';
  error.value = '';
  dialog.value?.showModal();
}

function close(): void {
  dialog.value?.close();
}

/** Open the phone's camera or photo picker for one kind of photo. */
function pick(what: ScanKind): void {
  kind.value = what;
  error.value = '';
  file.value?.click();
}

/** Go on without a photo: the fields of this step are typed in the form. */
function skip(): void {
  if (step.value === 'fuel') {
    fuel = NOTHING;
    status.value = '';
    step.value = 'trip';
  } else {
    finish(NOTHING);
  }
}

function finish(trip: ScanFill): void {
  emit('done', combine(fuel, trip));
  close();
}

async function onPhoto(): Promise<void> {
  const input = file.value;
  const chosen = input?.files?.[0];
  if (!input || !chosen) return;
  busy.value = true;
  error.value = '';
  status.value = `Reading ${NAMES[kind.value]}…`;
  try {
    const photo = await shrinkPhoto(chosen).catch(() => {
      throw new Error('This file could not be opened as a photo.');
    });
    const result = await scanPhoto(kind.value, photo);
    const fill =
      kind.value === 'trip' ? distanceFromScan(result, u.value) : fuelFromScan(result, u.value);
    const read = Object.keys(fill.values).length;

    if (read === 0) {
      // Nothing to show for it: stay on this step, to try another photo or type it in
      status.value = '';
      error.value = `Nothing could be read from ${NAMES[kind.value]}. Try another photo, closer and straight on, or type it in.`;
    } else if (step.value === 'fuel') {
      fuel = fill;
      status.value = fill.unread.length
        ? `Part of ${NAMES[kind.value]} was read; type in the rest at the end.`
        : `${capitalised(NAMES[kind.value])} was read.`;
      step.value = 'trip';
    } else {
      finish(fill);
    }
  } catch (err) {
    status.value = '';
    // The server's messages are written for people (app/scan.py)
    error.value = err instanceof Error ? err.message : 'The photo could not be read.';
  } finally {
    busy.value = false;
    input.value = ''; // the same photo can be chosen again
  }
}

const capitalised = (text: string): string => text.charAt(0).toUpperCase() + text.slice(1);

defineExpose({ open, close });
</script>

<style scoped>
.scan-dialog {
  width: min(440px, calc(100vw - 32px));
  padding: 0;
  border: 1px solid var(--color-line);
  border-radius: 18px;
  background: var(--color-surface);
  color: var(--color-text);
  box-shadow: 0 24px 48px -16px rgba(0, 0, 0, 0.4);
}

.scan-dialog::backdrop {
  background: rgba(8, 20, 18, 0.55);
}

.scan-dialog__body {
  display: flex;
  flex-direction: column;
  gap: var(--space-md);
  padding: 20px 22px;
}

.scan-dialog__title {
  margin: 0;
  font-size: var(--font-size-lg);
  font-weight: 600;
}

.scan-dialog__step {
  margin: calc(-1 * var(--space-sm)) 0 0;
  font-size: var(--font-size-sm);
  color: var(--color-muted);
}

.scan-dialog__ask {
  margin: 0;
}

.scan-dialog__choices {
  display: flex;
  flex-direction: column;
  gap: var(--space-sm);
}

.scan-dialog__choices .button {
  gap: var(--space-sm);
  min-height: 48px;
}

.scan-dialog__status {
  margin: 0;
  color: var(--color-accent-text);
}

.scan-dialog__privacy {
  margin: 0;
  font-size: var(--font-size-sm);
  color: var(--color-muted);
}

.scan-dialog__file {
  display: none;
}

.scan-dialog__actions {
  display: flex;
  justify-content: flex-end;
}
</style>
