<!-- ui/src/views/LogView.vue -->
<template>
  <section class="log">
    <!-- Title, count, CSV import and export -->
    <header class="page-header">
      <div class="page-header__title">
        <h1 class="headline">Log</h1>
        <p class="page-header__sub">{{ countText }}</p>
      </div>
      <div class="page-header__actions log__header-actions">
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
          @change="onCsvChosen"
        />
        <button
          type="button"
          class="button button--secondary"
          :disabled="!entries.length"
          @click="exportAll"
        >
          <Download :size="18" aria-hidden="true" />Export CSV
        </button>
      </div>
    </header>

    <!-- Laptop: the new fill-up form in a card -->
    <form class="panel log__new" aria-labelledby="new-title" @submit.prevent="onAddEntry">
      <div class="log__card-head">
        <h2 id="new-title" class="log__card-title">
          <span class="log__card-icon" aria-hidden="true"><Plus :size="16" /></span>New
          {{ u.label.entry }}
        </h2>
        <button
          v-if="canScan"
          type="button"
          class="button button--secondary log__scan"
          @click="openScanner"
        >
          <ScanLine :size="18" aria-hidden="true" />Scan photos
        </button>
      </div>
      <div class="log__new-grid">
        <FillUpFields v-model="newForm" id-prefix="new" />
        <button type="submit" class="button button--primary" :disabled="saving">
          Add {{ u.label.entry }}
        </button>
      </div>
    </form>

    <!-- Phone: one large button opens the same form in a dialog (and one scans photos) -->
    <div class="log__add-phone">
      <button type="button" class="button button--primary" @click="dialog?.openAdd()">
        <Plus :size="20" aria-hidden="true" />Add {{ u.label.entry }}
      </button>
      <button v-if="canScan" type="button" class="button button--secondary" @click="openScanner">
        <ScanLine :size="20" aria-hidden="true" />Scan
      </button>
    </div>

    <!-- The fill-ups: search, sort, one page of them, and the page buttons -->
    <section class="panel log__list" aria-labelledby="list-title">
      <h2 id="list-title" class="u-visually-hidden">{{ u.label.Entry }}s</h2>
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
        No {{ u.label.entry }}s yet. Add your first one above, or import a CSV file.
      </p>
      <p v-else-if="entries.length && !visibleEntries.length" class="log__empty">
        No {{ u.label.entry }}s have notes matching “{{ filterText }}”.
      </p>

      <EntryList
        v-if="visibleEntries.length"
        :entries="visibleEntries"
        :highlight-id="highlightId"
        :average="overallStats?.average_km_per_unit"
        @edit="dialog?.openEdit($event)"
        @delete="remove"
      />

      <PageNav
        :page="currentPage"
        :pages="totalPages"
        :label="`${u.label.Entry} pages`"
        @prev="prevPage"
        @next="nextPage"
      />
    </section>

    <p id="csv-format" class="log__hint">
      Import expects a CSV file with the columns
      <code>date,distance,amount,price_per_unit,odometer,notes</code>, in that order, with that
      header row (files without the odometer column work too). CSV files always use kilometres,
      litres (kWh for an electric car) and the price per litre or kWh, whatever units you show.
    </p>

    <EntryDialog ref="dialog" :saving="saving" @save="onSaveDialog" />
    <ScanDialog v-if="canScan" ref="scanner" @done="dialog?.openAdd($event)" />
  </section>
</template>

<script setup lang="ts">
import { computed, onMounted, ref, useTemplateRef } from 'vue';
import { storeToRefs } from 'pinia';
import { Download, Plus, ScanLine, Search, Upload } from 'lucide-vue-next';
import EntryDialog from '../components/EntryDialog.vue';
import EntryList from '../components/EntryList.vue';
import FillUpFields from '../components/FillUpFields.vue';
import PageNav from '../components/PageNav.vue';
import ScanDialog from '../components/ScanDialog.vue';
import { useCsv } from '../composables/useCsv';
import { useEntries, type SortField, type SortOrder } from '../composables/useEntries';
import { useEntryActions } from '../composables/useEntryActions';
import { useToast } from '../composables/useToast';
import { useUnits } from '../composables/useUnits';
import { isScanAvailable } from '../services/api-service';
import { useAuthStore } from '../stores/authStore';
import { useFuelStore } from '../stores/fuelStore';
import { useVehicleStore } from '../stores/vehicleStore';
import { blankForm, type FuelEntryDB, type FuelEntryForm } from '../types/FuelEntry';

// -------------------- Store --------------------
const fuelStore = useFuelStore();
const { entries, overallStats } = storeToRefs(fuelStore);

// Numbers are shown and typed in the user's units (utils/units.ts)
const u = useUnits();
const { showToast } = useToast();

// Add, save and delete (with Undo); the changed fill-up glows briefly
const { highlightId, saving, add, update, remove } = useEntryActions();

// -------------------- Scanning --------------------
// Offered when the server can read photos, for cars that run on fuel (the
// reader reads fuel receipts, pump screens and trip meters, not chargers)
const vehicleStore = useVehicleStore();
const scanAvailable = ref(false);
const canScan = computed(() => scanAvailable.value && vehicleStore.units.energy === 'fuel');
const scanner = useTemplateRef<InstanceType<typeof ScanDialog>>('scanner');
// The shared demo cannot send photos (the server refuses them): the buttons
// stay, so visitors see the feature, and say why instead of opening
const auth = useAuthStore();
function openScanner(): void {
  if (auth.user?.is_demo) {
    showToast(
      'Scanning is turned off in the demo. With your own account, it reads receipts.',
      'error',
    );
    return;
  }
  scanner.value?.open();
}

// -------------------- Lifecycle --------------------
onMounted(async () => {
  void isScanAvailable().then((available) => (scanAvailable.value = available));
  await fuelStore.fetchEntriesAndStats();
  if (fuelStore.error) showToast(`Could not load your ${u.value.label.entry}s.`, 'error');
});

// -------------------- List: search, sort, pages --------------------
const SORTS: Record<string, { label: string; field: SortField; order: SortOrder }> = {
  newest: { label: 'Newest first', field: 'date', order: 'newest' },
  oldest: { label: 'Oldest first', field: 'date', order: 'oldest' },
  best: { label: 'Best efficiency', field: 'km_per_unit', order: 'newest' },
  worst: { label: 'Worst efficiency', field: 'km_per_unit', order: 'oldest' },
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
  const noun = total === 1 ? u.value.label.entry : `${u.value.label.entry}s`;
  if (filterText.value) return `${filteredEntries.value.length} of ${total} ${noun} match`;
  return `${total.toLocaleString('en-GB')} ${noun}, ${SORTS[sortKey.value].label.toLowerCase()}`;
});

// -------------------- Add (laptop form) --------------------
const newForm = ref<FuelEntryForm>(blankForm());

async function onAddEntry(): Promise<void> {
  if (await add(newForm.value)) newForm.value = blankForm();
}

// -------------------- Dialog: edit, or add on a phone --------------------
const dialog = useTemplateRef<InstanceType<typeof EntryDialog>>('dialog');

async function onSaveDialog(form: FuelEntryForm, entry: FuelEntryDB | null): Promise<void> {
  // If saving fails the dialog stays open with what was typed, so it can be corrected
  const saved = entry ? await update(entry, form) : await add(form);
  if (saved) dialog.value?.close();
}

// -------------------- CSV --------------------
const { importFile, exportAll } = useCsv();
const fileInput = useTemplateRef<HTMLInputElement>('fileInput');

async function onCsvChosen(): Promise<void> {
  const input = fileInput.value;
  const file = input?.files?.[0];
  if (!input || !file) return;
  try {
    await importFile(file);
  } finally {
    input.value = ''; // so the same file, once fixed, can be chosen again
  }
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

.log__card-head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-sm);
}

.log__scan {
  gap: var(--space-sm);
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

.log__hint {
  margin: calc(-1 * var(--space-sm)) 0 0;
  font-size: var(--font-size-sm);
  color: var(--color-muted);
}

/* ==========================================================================
   Phone: the form in a dialog (EntryList shows cards instead of the table)
   ========================================================================== */
@media (max-width: 768px) {
  .log {
    gap: var(--space-md);
  }

  .log__new {
    display: none;
  }

  .log__add-phone {
    display: flex;
    gap: var(--space-sm);
  }

  .log__add-phone .button {
    flex: 1;
    gap: var(--space-sm);
    min-height: 52px;
    font-size: 1rem;
  }

  .log__add-phone .button--secondary {
    flex: 0 0 auto;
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
}
</style>
