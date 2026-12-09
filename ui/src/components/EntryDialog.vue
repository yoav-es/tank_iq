<!-- ui/src/components/EntryDialog.vue -->
<!-- A fill-up in a dialog: edit one, or (on a phone) add one. -->
<template>
  <dialog ref="dialog" class="entry-dialog" aria-labelledby="dialog-title" @close="editing = null">
    <form class="entry-dialog__form" @submit.prevent="emit('save', form, editing)">
      <h2 id="dialog-title" class="entry-dialog__title">
        {{
          editing
            ? `Edit ${u.label.entry} of ${formatShortDate(editing.date)}`
            : `New ${u.label.entry}`
        }}
      </h2>
      <p v-if="scanned" class="message message--info">
        <ScanLine :size="18" aria-hidden="true" />Filled in from your photos. Check the numbers
        before saving.
      </p>
      <div class="entry-dialog__fields">
        <FillUpFields v-model="form" id-prefix="dialog" :unread="unread" />
      </div>
      <div class="entry-dialog__actions">
        <button type="button" class="button button--secondary" @click="close">Cancel</button>
        <button type="submit" class="button button--primary" :disabled="saving">
          {{ editing ? 'Save' : `Add ${u.label.entry}` }}
        </button>
      </div>
    </form>
  </dialog>
</template>

<script setup lang="ts">
import { ref, useTemplateRef } from 'vue';
import { ScanLine } from 'lucide-vue-next';
import FillUpFields from './FillUpFields.vue';
import { useUnits } from '../composables/useUnits';
import { blankForm, formFromEntry, type FuelEntryDB, type FuelEntryForm } from '../types/FuelEntry';
import { formatShortDate } from '../utils/format';
import type { ScanFill, ScannedField } from '../utils/scan';

defineProps<{
  /** True while the parent is sending the fill-up: Save is disabled */
  saving: boolean;
}>();

/** Save: `entry` is the fill-up being edited, or null for a new one. The parent closes the dialog once it is saved. */
const emit = defineEmits<{ save: [form: FuelEntryForm, entry: FuelEntryDB | null] }>();

const u = useUnits();
const dialog = useTemplateRef<HTMLDialogElement>('dialog');
const form = ref<FuelEntryForm>(blankForm());
const editing = ref<FuelEntryDB | null>(null);
// A new fill-up filled in by a scan: which fields it could not read
const scanned = ref(false);
const unread = ref<ScannedField[]>([]);

/** A new fill-up; `scan`: filled in from photos, with the fields they did not give highlighted. */
function openAdd(scan?: ScanFill): void {
  editing.value = null;
  form.value = { ...blankForm(), ...scan?.values };
  // The note only when a photo filled something in (both steps can be typed instead)
  scanned.value = Object.keys(scan?.values ?? {}).length > 0;
  unread.value = scan?.unread ?? [];
  dialog.value?.showModal();
}

function openEdit(entry: FuelEntryDB): void {
  editing.value = entry;
  form.value = formFromEntry(entry, u.value);
  scanned.value = false;
  unread.value = [];
  dialog.value?.showModal();
}

function close(): void {
  dialog.value?.close();
}

defineExpose({ openAdd, openEdit, close });
</script>

<style scoped>
.entry-dialog {
  width: min(440px, calc(100vw - 32px));
  padding: 0;
  border: 1px solid var(--color-line);
  border-radius: 18px;
  background: var(--color-surface);
  color: var(--color-text);
  box-shadow: 0 24px 48px -16px rgba(0, 0, 0, 0.4);
}

.entry-dialog::backdrop {
  background: rgba(8, 20, 18, 0.55);
}

.entry-dialog__form {
  display: flex;
  flex-direction: column;
  gap: var(--space-md);
  padding: 20px 22px;
}

.entry-dialog__title {
  margin: 0;
  font-size: var(--font-size-lg);
  font-weight: 600;
  color: var(--color-text);
}

.entry-dialog__fields {
  display: grid;
  gap: 12px;
}

.entry-dialog__actions {
  display: flex;
  justify-content: flex-end;
  gap: var(--space-sm);
}
</style>
