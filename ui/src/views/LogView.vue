<!-- ui/src/views/LogView.vue -->
<template>
  <section class="log">
    <!-- Title, count, CSV import and export -->
    <header class="log__header">
      <div class="log__heading">
        <h1 class="headline">
          <NotebookPen class="headline__icon" :size="26" aria-hidden="true" />Log
        </h1>
        <p class="log__count">{{ countText }}</p>
      </div>
      <div class="log__header-actions">
        <button
          type="button"
          class="button button--secondary"
          aria-describedby="csv-format"
          @click="fileInput?.click()"
        >
          <Upload :size="18" aria-hidden="true" />Import CSV
        </button>
        <input
          ref="fileInput"
          type="file"
          accept=".csv,text/csv"
          class="log__file"
          aria-label="CSV file to import"
          tabindex="-1"
          @change="onCsvUpload"
        />
        <button
          type="button"
          class="button button--secondary"
          :disabled="!entries.length"
          @click="onExportCsv"
        >
          <Download :size="18" aria-hidden="true" />Export CSV
        </button>
      </div>
    </header>

    <!-- Laptop: the new fill-up form in a card -->
    <form class="panel log__new" aria-labelledby="new-title" @submit.prevent="onAddEntry">
      <h2 id="new-title" class="log__card-title">
        <span class="log__card-icon" aria-hidden="true"><Plus :size="16" /></span>New fill-up
      </h2>
      <div class="log__new-grid">
        <FillUpFields v-model="newForm" id-prefix="new" />
        <button type="submit" class="button button--primary" :disabled="saving">Add fill-up</button>
      </div>
    </form>

    <!-- Phone: one large button opens the same form in a dialog -->
    <button type="button" class="button button--primary log__add-phone" @click="openAdd">
      <Plus :size="20" aria-hidden="true" />Add fill-up
    </button>

    <!-- The fill-ups: a table on a laptop, cards on a phone -->
    <section class="panel log__list" aria-labelledby="list-title">
      <h2 id="list-title" class="u-visually-hidden">Fill-ups</h2>
      <div class="log__toolbar">
        <label class="log__search">
          <Search :size="18" aria-hidden="true" />
          <input
            v-model="filterText"
            type="search"
            class="log__search-input"
            aria-label="Search notes"
            placeholder="Search notes"
          />
        </label>
        <label class="log__sort">
          Sort by
          <select v-model="sortKey" class="select log__sort-select">
            <option v-for="(option, key) in SORTS" :key="key" :value="key">
              {{ option.label }}
            </option>
          </select>
        </label>
      </div>

      <p v-if="!entries.length && !fuelStore.isLoadingEntries" class="log__empty">
        No fill-ups yet. Add your first one above, or import a CSV file.
      </p>
      <p v-else-if="entries.length && !visibleEntries.length" class="log__empty">
        No fill-ups have notes matching “{{ filterText }}”.
      </p>

      <template v-if="visibleEntries.length">
        <div class="log__table-wrap">
          <table class="log__table">
            <thead>
              <tr>
                <th scope="col" class="log__cell--text">Date</th>
                <th scope="col">Distance</th>
                <th scope="col">Liters</th>
                <th scope="col">Price/L</th>
                <th scope="col">Total</th>
                <th scope="col">Efficiency</th>
                <th scope="col" class="log__cell--text">Notes</th>
                <th scope="col"><span class="u-visually-hidden">Actions</span></th>
              </tr>
            </thead>
            <tbody>
              <tr
                v-for="entry in visibleEntries"
                :key="entry.id"
                :class="{ 'log__row--new': entry.id === highlightId }"
              >
                <td class="log__cell--text log__cell--strong">
                  {{ formatShortDate(entry.date) }}
                </td>
                <td>{{ formatDistance(entry.distance, 1) }}</td>
                <td>{{ formatNumber(entry.liters, 2, 2) }}</td>
                <td>{{ formatCurrency(entry.price_per_liter) }}</td>
                <td class="log__cell--strong">{{ formatCurrency(entry.total_cost) }}</td>
                <td>
                  <span class="log__tag" :class="{ 'log__tag--good': isAboveAverage(entry) }">
                    {{ formatEfficiency(entry.km_per_liter, 1) }}
                    <span v-if="isAboveAverage(entry)" class="u-visually-hidden">
                      , better than your average
                    </span>
                  </span>
                </td>
                <td class="log__cell--text log__cell--muted">{{ entry.notes }}</td>
                <td class="log__actions">
                  <button
                    type="button"
                    class="log__icon-button"
                    :aria-label="`Edit fill-up of ${formatShortDate(entry.date)}`"
                    title="Edit"
                    @click="openEdit(entry)"
                  >
                    <Pencil :size="18" aria-hidden="true" />
                  </button>
                  <button
                    type="button"
                    class="log__icon-button log__icon-button--danger"
                    :aria-label="`Delete fill-up of ${formatShortDate(entry.date)}`"
                    title="Delete"
                    @click="onDeleteEntry(entry)"
                  >
                    <Trash2 :size="18" aria-hidden="true" />
                  </button>
                </td>
              </tr>
            </tbody>
          </table>
        </div>

        <ul class="log__cards">
          <li
            v-for="entry in visibleEntries"
            :key="entry.id"
            class="log__card"
            :class="{ 'log__row--new': entry.id === highlightId }"
          >
            <span
              class="log__badge"
              :class="{ 'log__badge--good': isAboveAverage(entry) }"
              aria-hidden="true"
            >
              <strong>{{ dateParts(entry.date)?.day }}</strong>
              <span>{{ dateParts(entry.date)?.month }}</span>
            </span>
            <div class="log__card-body">
              <p class="log__card-line">
                <span class="log__cell--strong">
                  <span class="u-visually-hidden">{{ formatShortDate(entry.date) }}: </span>
                  {{ formatDistance(entry.distance, 1) }}
                </span>
                <span class="log__cell--strong">{{ formatCurrency(entry.total_cost) }}</span>
              </p>
              <p class="log__card-line log__card-line--sub">
                <span>{{ formatNumber(entry.liters, 2, 2) }} L</span>
                <span :class="{ 'log__good-text': isAboveAverage(entry) }">
                  {{ formatEfficiency(entry.km_per_liter, 1) }}
                </span>
                <span v-if="entry.notes" class="log__card-notes">{{ entry.notes }}</span>
              </p>
            </div>
            <button
              type="button"
              class="log__icon-button"
              :aria-label="`Edit fill-up of ${formatShortDate(entry.date)}`"
              @click="openEdit(entry)"
            >
              <Pencil :size="18" aria-hidden="true" />
            </button>
            <button
              type="button"
              class="log__icon-button log__icon-button--danger"
              :aria-label="`Delete fill-up of ${formatShortDate(entry.date)}`"
              @click="onDeleteEntry(entry)"
            >
              <Trash2 :size="18" aria-hidden="true" />
            </button>
          </li>
        </ul>
      </template>

      <!-- Pagination (hidden when everything fits on one page) -->
      <nav v-if="totalPages > 1" class="log__pagination" aria-label="Fill-up pages">
        <button
          type="button"
          class="button button--secondary button--small"
          :disabled="currentPage <= 1"
          @click="prevPage"
        >
          Previous
        </button>
        <span class="log__page">Page {{ currentPage }} of {{ totalPages }}</span>
        <button
          type="button"
          class="button button--secondary button--small"
          :disabled="currentPage >= totalPages"
          @click="nextPage"
        >
          Next
        </button>
      </nav>
    </section>

    <p id="csv-format" class="log__hint">
      Import expects a CSV file with the columns
      <code>date,distance,liters,price_per_liter,notes</code>, in that order, with that header row.
    </p>

    <!-- Edit a fill-up (and, on a phone, add one) -->
    <dialog ref="dialog" class="log__dialog" aria-labelledby="dialog-title" @close="onDialogClosed">
      <form class="log__dialog-form" @submit.prevent="onSaveDialog">
        <h2 id="dialog-title" class="log__card-title">
          {{
            editingEntry ? `Edit fill-up of ${formatShortDate(editingEntry.date)}` : 'New fill-up'
          }}
        </h2>
        <div class="log__dialog-fields">
          <FillUpFields v-model="dialogForm" id-prefix="dialog" />
        </div>
        <div class="log__dialog-actions">
          <button type="button" class="button button--secondary" @click="dialog?.close()">
            Cancel
          </button>
          <button type="submit" class="button button--primary" :disabled="saving">
            {{ editingEntry ? 'Save' : 'Add fill-up' }}
          </button>
        </div>
      </form>
    </dialog>

    <!-- Messages: after adding, saving or deleting (with Undo), and errors -->
    <div class="log__toast-region" role="status">
      <transition name="toast">
        <div v-if="toast" :key="toast.id" class="log__toast" :class="`log__toast--${toast.type}`">
          <CircleCheck v-if="toast.type === 'success'" :size="20" aria-hidden="true" />
          <CircleAlert v-else :size="20" aria-hidden="true" />
          <span>{{ toast.text }}</span>
          <button v-if="toast.undo" type="button" class="log__toast-undo" @click="onUndo">
            Undo
          </button>
        </div>
      </transition>
    </div>
  </section>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue';
import { storeToRefs } from 'pinia';
import {
  CircleAlert,
  CircleCheck,
  Download,
  NotebookPen,
  Pencil,
  Plus,
  Search,
  Trash2,
  Upload,
} from 'lucide-vue-next';
import FillUpFields from '../components/FillUpFields.vue';
import { useFuelStore } from '../stores/fuelStore';
import { useEntries, type SortField, type SortOrder } from '../composables/useEntries';
import { parseCsvRows, toCsv, downloadCsv } from '../utils/csv';
import {
  dateParts,
  formatCurrency,
  formatDistance,
  formatEfficiency,
  formatNumber,
  formatShortDate,
} from '../utils/format';
import {
  blankForm,
  formFromEntry,
  formToInput,
  type FuelEntryDB,
  type FuelEntryForm,
} from '../types/FuelEntry';

// -------------------- Store --------------------
const fuelStore = useFuelStore();
const { entries, overallStats } = storeToRefs(fuelStore);

// -------------------- Messages --------------------
interface Toast {
  id: number;
  text: string;
  type: 'success' | 'error';
  undo?: () => Promise<void>;
}
const toast = ref<Toast | null>(null);
let toastTimer: ReturnType<typeof setTimeout> | undefined;

/** Show a message; one with Undo stays longer, to leave time to use it. */
function showToast(text: string, type: Toast['type'], undo?: Toast['undo']): void {
  clearTimeout(toastTimer);
  toast.value = { id: Date.now(), text, type, undo };
  toastTimer = setTimeout(() => (toast.value = null), undo ? 8000 : 4000);
}

async function onUndo(): Promise<void> {
  const undo = toast.value?.undo;
  toast.value = null;
  await undo?.();
}

onBeforeUnmount(() => clearTimeout(toastTimer));

// A new or restored fill-up glows briefly
const highlightId = ref<number | null>(null);
let highlightTimer: ReturnType<typeof setTimeout> | undefined;
function highlight(id: number): void {
  clearTimeout(highlightTimer);
  highlightId.value = id;
  highlightTimer = setTimeout(() => (highlightId.value = null), 2000);
}

// -------------------- Lifecycle --------------------
onMounted(async () => {
  await fuelStore.fetchEntriesAndStats();
  if (fuelStore.error) showToast('Could not load your fill-ups.', 'error');
});

// -------------------- List: search, sort, pages --------------------
const SORTS: Record<string, { label: string; field: SortField; order: SortOrder }> = {
  newest: { label: 'Newest first', field: 'date', order: 'newest' },
  oldest: { label: 'Oldest first', field: 'date', order: 'oldest' },
  best: { label: 'Best efficiency', field: 'km_per_liter', order: 'newest' },
  worst: { label: 'Lowest efficiency', field: 'km_per_liter', order: 'oldest' },
  cost: { label: 'Highest cost', field: 'total_cost', order: 'newest' },
  distance: { label: 'Longest distance', field: 'distance', order: 'newest' },
};
const sortKey = ref('newest');
const sortField = computed(() => SORTS[sortKey.value].field);
const sortOrder = computed(() => SORTS[sortKey.value].order);
const filterText = ref('');

const PAGE_SIZE = 10;
const { filteredEntries, visibleEntries, currentPage, totalPages, prevPage, nextPage } = useEntries(
  entries,
  sortField,
  sortOrder,
  filterText,
  PAGE_SIZE,
);

const countText = computed(() => {
  const total = entries.value.length;
  const noun = total === 1 ? 'fill-up' : 'fill-ups';
  if (filterText.value) return `${filteredEntries.value.length} of ${total} ${noun} match`;
  return `${total.toLocaleString('en-GB')} ${noun}, ${SORTS[sortKey.value].label.toLowerCase()}`;
});

/** Teal tag: this fill-up did better than the overall average. */
function isAboveAverage(entry: FuelEntryDB): boolean {
  const average = overallStats.value?.average_km_per_liter;
  return !!average && entry.km_per_liter >= average;
}

// -------------------- Add --------------------
const newForm = ref<FuelEntryForm>(blankForm());
const saving = ref(false);

async function addFillUp(form: FuelEntryForm): Promise<boolean> {
  saving.value = true;
  try {
    const created = await fuelStore.addEntry(formToInput(form));
    highlight(created.id);
    showToast(`Fill-up added: ${formatEfficiency(created.km_per_liter, 1)}`, 'success');
    return true;
  } catch (err) {
    console.error('Failed to add entry', err);
    showToast(err instanceof Error ? err.message : 'Could not add the fill-up.', 'error');
    return false;
  } finally {
    saving.value = false;
  }
}

async function onAddEntry(): Promise<void> {
  if (await addFillUp(newForm.value)) newForm.value = blankForm();
}

// -------------------- Dialog: edit, or add on a phone --------------------
const dialog = ref<HTMLDialogElement | null>(null);
const dialogForm = ref<FuelEntryForm>(blankForm());
const editingEntry = ref<FuelEntryDB | null>(null);

function openAdd(): void {
  editingEntry.value = null;
  dialogForm.value = blankForm();
  dialog.value?.showModal();
}

function openEdit(entry: FuelEntryDB): void {
  editingEntry.value = entry;
  dialogForm.value = formFromEntry(entry);
  dialog.value?.showModal();
}

function onDialogClosed(): void {
  editingEntry.value = null;
}

async function onSaveDialog(): Promise<void> {
  const entry = editingEntry.value;
  if (!entry) {
    if (await addFillUp(dialogForm.value)) dialog.value?.close();
    return;
  }
  saving.value = true;
  try {
    await fuelStore.updateExistingEntry(entry.id, formToInput(dialogForm.value));
    dialog.value?.close();
    highlight(entry.id);
    showToast(`Fill-up of ${formatShortDate(dialogForm.value.date)} saved`, 'success');
  } catch (err) {
    // The dialog stays open with what was typed, so it can be corrected
    console.error('Failed to update entry', err);
    showToast(err instanceof Error ? err.message : 'Could not save the fill-up.', 'error');
  } finally {
    saving.value = false;
  }
}

// -------------------- Delete, with Undo --------------------
// A single fill-up is deleted at once, without asking: Undo adds it back.
async function onDeleteEntry(entry: FuelEntryDB): Promise<void> {
  const when = formatShortDate(entry.date);
  try {
    await fuelStore.removeEntry(entry.id);
    showToast(`Fill-up of ${when} deleted`, 'success', async () => {
      try {
        const restored = await fuelStore.addEntry(formToInput(formFromEntry(entry)));
        highlight(restored.id);
        showToast(`Fill-up of ${when} restored`, 'success');
      } catch (err) {
        console.error('Failed to restore entry', err);
        showToast('Could not restore the fill-up.', 'error');
      }
    });
  } catch (err) {
    console.error('Failed to delete entry', err);
    showToast('Could not delete the fill-up.', 'error');
  }
}

// -------------------- CSV --------------------
const fileInput = ref<HTMLInputElement | null>(null);

function onCsvUpload(event: Event): void {
  const input = event.target as HTMLInputElement;
  if (!input.files?.length) return;

  const file = input.files[0];
  const reader = new FileReader();
  reader.onload = async (e) => {
    const text = e.target?.result as string;
    const rows = text.trim().split('\n');

    const headerFields = rows[0].trim().toLowerCase().split(',');
    const expectedFields = ['date', 'distance', 'liters', 'price_per_liter', 'notes'];
    if (
      headerFields.length !== expectedFields.length ||
      !headerFields.every((f, i) => f === expectedFields[i])
    ) {
      showToast(`Invalid CSV format. Expected header: ${expectedFields.join(',')}`, 'error');
      input.value = ''; // so the same file, once fixed, can be chosen again
      return;
    }

    try {
      const entriesToImport = parseCsvRows(rows);
      const { imported, skipped } = await fuelStore.bulkImport(entriesToImport);
      if (skipped.length) {
        showToast(
          `Imported ${imported} entries; skipped ${skipped.length} invalid rows (first: ${skipped[0].error})`,
          'error',
        );
      } else {
        showToast(`Imported ${imported} entries successfully.`, 'success');
      }
    } catch (err) {
      console.error('Failed to import CSV', err);
      showToast(err instanceof Error ? err.message : 'CSV import failed.', 'error');
    } finally {
      input.value = ''; // reset file input so same file can be re‑uploaded
    }
  };

  reader.readAsText(file);
}

// -------------------- Export CSV --------------------
function onExportCsv(): void {
  const rows = entries.value.map((e) => ({
    id: e.id,
    date: e.date,
    distance: e.distance,
    liters: e.liters,
    price_per_liter: e.price_per_liter,
    notes: e.notes,
    total_cost: e.total_cost ?? (e.liters && e.price_per_liter ? e.liters * e.price_per_liter : 0),
    km_per_liter: e.km_per_liter ?? (e.distance && e.liters ? e.distance / e.liters : 0),
  }));

  const csvContent = toCsv(rows);
  downloadCsv(csvContent, 'fuel_log.csv');
  showToast(`Exported ${entries.value.length} fill-ups to fuel_log.csv.`, 'success');
}
</script>

<style scoped>
/* ==========================================================================
   Log view (see docs/design.md, "Pages")
   ========================================================================== */
.log {
  display: flex;
  flex-direction: column;
  gap: var(--space-lg);
}

/* Header: title and count on the left, CSV buttons on the right */
.log__header {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 12px;
  margin-right: 60px; /* room for the theme button the layout puts at the top right */
}

.log__heading {
  flex: 1 1 240px;
}

.log__count {
  margin: 2px 0 0;
  color: var(--color-muted);
}

.log__header-actions {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-sm);
}

.log__header-actions .button {
  gap: var(--space-sm);
}

/* The file picker opens from the Import button */
.log__file {
  display: none;
}

/* Cards */
.log__new,
.log__list {
  border-radius: 18px;
}

.log__new {
  display: flex;
  flex-direction: column;
  gap: var(--space-md);
  padding: 20px 22px;
}

.log__card-title {
  display: flex;
  align-items: center;
  gap: 10px;
  margin: 0;
  font-size: var(--font-size-lg);
  font-weight: 600;
  color: var(--color-text);
}

.log__card-icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 28px;
  height: 28px;
  border-radius: var(--radius-md);
  background: var(--color-tint);
  color: var(--color-accent-text);
}

.log__new-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(140px, 1fr));
  gap: 12px;
  align-items: end;
}

.log__add-phone {
  display: none;
}

/* Toolbar: search and sort */
.log__list {
  padding: 0;
  overflow: hidden;
}

.log__toolbar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 12px;
  padding: 16px 20px;
  border-bottom: 1px solid var(--color-line);
}

.log__search {
  flex: 1 1 260px;
  display: flex;
  align-items: center;
  gap: var(--space-sm);
  height: 44px;
  padding: 0 12px;
  border: 1px solid var(--color-input-line);
  border-radius: 10px;
  background: var(--color-surface);
  color: var(--color-muted);
}

.log__search:focus-within {
  outline: 3px solid var(--color-ring);
  outline-offset: 1px;
}

.log__search-input {
  flex: 1;
  min-width: 0;
  height: 100%;
  border: 0;
  background: transparent;
  color: var(--color-text);
  font-size: 1rem;
  outline: none; /* the whole search box shows the focus ring */
}

.log__sort {
  display: flex;
  align-items: center;
  gap: var(--space-sm);
  font-size: var(--font-size-sm);
  color: var(--color-muted);
  white-space: nowrap;
}

.log__sort-select {
  width: auto;
  height: 44px;
  padding: 0 10px;
  border-radius: 10px;
  font-size: var(--font-size-md);
}

.log__empty {
  margin: 0;
  padding: var(--space-xl) var(--space-lg);
  text-align: center;
  color: var(--color-muted);
}

/* Table (laptop) */
.log__table-wrap {
  overflow-x: auto;
}

.log__table {
  width: 100%;
  min-width: 760px;
  border-collapse: collapse;
  font-variant-numeric: tabular-nums;
}

.log__table th {
  padding: 10px 12px;
  background: var(--color-raised);
  color: var(--color-muted);
  font-size: var(--font-size-xs);
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.04em;
  text-align: right;
}

.log__table td {
  padding: 6px 12px;
  border-top: 1px solid var(--color-line);
  text-align: right;
  color: var(--color-text);
}

.log__table th:first-child,
.log__table td:first-child {
  padding-left: 20px;
}

.log__table th:last-child,
.log__table td:last-child {
  padding-right: 20px;
}

.log__table tbody tr {
  transition: background-color var(--transition-fast);
}

.log__table tbody tr:hover {
  background: var(--color-raised);
}

/* Numbers right, words left */
.log__table .log__cell--text {
  text-align: left;
}

.log__cell--strong {
  font-weight: 600;
}

.log__table .log__cell--muted {
  color: var(--color-muted);
  max-width: 220px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

/* Efficiency tag: teal when better than the average, grey otherwise; the number is always shown */
.log__tag {
  display: inline-block;
  padding: 2px 10px;
  border-radius: 999px;
  background: var(--color-raised);
  color: var(--color-muted);
  font-size: var(--font-size-sm);
  font-weight: 600;
  white-space: nowrap;
}

.log__tag--good {
  background: var(--color-tint);
  color: var(--color-accent-text);
}

.log__actions {
  white-space: nowrap;
}

/* Quiet icon buttons for Edit and Delete, repeated on every row */
.log__icon-button {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 40px;
  height: 40px;
  border: 0;
  border-radius: 10px;
  background: transparent;
  color: var(--color-muted);
  cursor: pointer;
  transition:
    background-color var(--transition-fast),
    color var(--transition-fast);
}

.log__icon-button:hover {
  background: var(--color-tint);
  color: var(--color-accent-text);
}

.log__icon-button--danger:hover {
  background: var(--color-raised);
  color: var(--color-danger);
}

.log__icon-button:focus-visible {
  outline: 3px solid var(--color-ring);
  outline-offset: 1px;
}

/* A new or restored fill-up glows briefly */
.log__row--new {
  animation: log-glow 2s ease-out;
}

@keyframes log-glow {
  from {
    background-color: var(--color-tint);
  }
}

/* Cards (phone) */
.log__cards {
  display: none;
  list-style: none;
  margin: 0;
  padding: 12px;
  flex-direction: column;
  gap: 10px;
}

.log__card {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 12px 4px 12px 12px;
  border: 1px solid var(--color-line);
  border-radius: 14px;
  background: var(--color-surface);
  font-variant-numeric: tabular-nums;
}

.log__badge {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  width: 44px;
  height: 44px;
  border-radius: 12px;
  background: var(--color-raised);
  color: var(--color-muted);
  line-height: 1.05;
}

.log__badge strong {
  font-size: 15px;
}

.log__badge span {
  font-size: 11px;
  font-weight: 600;
}

.log__badge--good {
  background: var(--color-tint);
  color: var(--color-accent-text);
}

.log__card-body {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.log__card-line {
  display: flex;
  justify-content: space-between;
  gap: var(--space-sm);
  margin: 0;
  white-space: nowrap;
}

.log__card-line--sub {
  flex-wrap: wrap;
  justify-content: flex-start;
  gap: 2px 10px;
  font-size: var(--font-size-sm);
  color: var(--color-muted);
}

.log__good-text {
  color: var(--color-accent-text);
  font-weight: 600;
}

.log__card-notes {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.log__card .log__icon-button {
  width: 44px;
  height: 44px;
  flex-shrink: 0;
}

/* Pagination */
.log__pagination {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: var(--space-md);
  padding: 12px 20px;
  border-top: 1px solid var(--color-line);
}

.log__page {
  color: var(--color-muted);
  font-size: var(--font-size-sm);
}

.log__hint {
  margin: calc(-1 * var(--space-sm)) 0 0;
  font-size: var(--font-size-sm);
  color: var(--color-muted);
}

/* Dialog */
.log__dialog {
  width: min(440px, calc(100vw - 32px));
  padding: 0;
  border: 1px solid var(--color-line);
  border-radius: 18px;
  background: var(--color-surface);
  color: var(--color-text);
  box-shadow: 0 24px 48px -16px rgba(0, 0, 0, 0.4);
}

.log__dialog::backdrop {
  background: rgba(8, 20, 18, 0.55);
}

.log__dialog-form {
  display: flex;
  flex-direction: column;
  gap: var(--space-md);
  padding: 20px 22px;
}

.log__dialog-fields {
  display: grid;
  gap: 12px;
}

.log__dialog-actions {
  display: flex;
  justify-content: flex-end;
  gap: var(--space-sm);
}

/* Messages */
.log__toast-region {
  position: fixed;
  top: var(--space-lg);
  right: var(--space-lg);
  z-index: 20;
}

.log__toast {
  display: flex;
  align-items: center;
  gap: 12px;
  max-width: 420px;
  padding: 12px 12px 12px 16px;
  border-radius: 14px;
  background: var(--color-hero);
  color: var(--color-hero-text);
  box-shadow: 0 16px 36px -12px rgba(0, 0, 0, 0.45);
  font-weight: 500;
}

.log__toast svg {
  flex-shrink: 0;
  color: var(--color-hero-sub);
}

.log__toast--error {
  background: var(--color-danger);
  color: var(--color-on-danger);
}

.log__toast--error svg {
  color: inherit;
}

.log__toast-undo {
  min-height: 36px;
  padding: 0 12px;
  border: 0;
  border-radius: 8px;
  background: transparent;
  color: var(--color-hero-sub);
  font: inherit;
  font-weight: 700;
  text-decoration: underline;
  cursor: pointer;
}

.log__toast-undo:hover {
  background: rgba(255, 255, 255, 0.1);
}

.log__toast-undo:focus-visible {
  outline: 3px solid var(--color-hero-sub);
  outline-offset: 1px;
}

.toast-enter-active,
.toast-leave-active {
  transition:
    opacity 0.25s ease,
    transform 0.25s ease;
}

.toast-enter-from,
.toast-leave-to {
  opacity: 0;
  transform: translateY(-12px);
}

/* ==========================================================================
   Phone: cards instead of the table, the form in a dialog
   ========================================================================== */
@media (max-width: 768px) {
  .log {
    gap: var(--space-md);
  }

  .log__header {
    margin-right: 0; /* the theme button is in the top bar */
  }

  .log__new,
  .log__table-wrap {
    display: none;
  }

  .log__add-phone {
    display: inline-flex;
    gap: var(--space-sm);
    min-height: 52px;
    font-size: 1rem;
  }

  /* No box around the list: the cards get the full width */
  .log__list {
    background: transparent;
    border: 0;
    box-shadow: none;
    overflow: visible;
  }

  .log__toolbar {
    padding: 0 0 12px;
    border-bottom: 0;
  }

  .log__cards {
    display: flex;
    padding: 0;
  }

  .log__card {
    gap: 10px;
  }

  .log__pagination {
    padding: 12px 0 0;
    border-top: 0;
  }

  .log__toast-region {
    top: 72px;
    left: var(--space-md);
    right: var(--space-md);
  }
}
</style>
