<!-- ui/src/components/EntryList.vue -->
<!-- The fill-ups of one page: a table on a laptop, cards on a phone. -->
<template>
  <div class="entry-list__table-wrap">
    <table class="entry-list__table">
      <thead>
        <tr>
          <th scope="col" class="entry-list__cell--text">Date</th>
          <th scope="col">Distance</th>
          <th scope="col">{{ u.label.amountName }}</th>
          <th scope="col">Price/{{ u.label.amount }}</th>
          <th scope="col">Total</th>
          <th scope="col">Efficiency</th>
          <th scope="col" class="entry-list__cell--text">Notes</th>
          <th scope="col"><span class="u-visually-hidden">Actions</span></th>
        </tr>
      </thead>
      <tbody>
        <tr
          v-for="entry in entries"
          :key="entry.id"
          :class="{ 'entry-list__item--new': entry.id === highlightId }"
        >
          <td class="entry-list__cell--text entry-list__cell--strong">
            {{ formatShortDate(entry.date) }}
            <span v-if="entry.odometer != null" class="entry-list__odometer">
              at {{ u.distance(entry.odometer, 0) }}
            </span>
          </td>
          <td>{{ u.distance(entry.distance, 1) }}</td>
          <td>{{ formatNumber(u.amountValue(entry.amount), 2, 2) }}</td>
          <td>{{ u.price(entry.price_per_unit) }}</td>
          <td class="entry-list__cell--strong">{{ u.money(entry.total_cost) }}</td>
          <td>
            <span class="tag" :class="{ 'tag--good': isAboveAverage(entry) }">
              {{ u.efficiency(entry.km_per_unit, 1) }}
              <span v-if="isAboveAverage(entry)" class="u-visually-hidden">
                , better than your average
              </span>
            </span>
          </td>
          <td class="entry-list__cell--text entry-list__cell--muted">{{ entry.notes }}</td>
          <td class="entry-list__actions">
            <button
              type="button"
              class="entry-list__icon-button"
              :aria-label="`Edit ${u.label.entry} of ${formatShortDate(entry.date)}`"
              title="Edit"
              @click="emit('edit', entry)"
            >
              <Pencil :size="18" aria-hidden="true" />
            </button>
            <button
              type="button"
              class="entry-list__icon-button entry-list__icon-button--danger"
              :aria-label="`Delete ${u.label.entry} of ${formatShortDate(entry.date)}`"
              title="Delete"
              @click="emit('delete', entry)"
            >
              <Trash2 :size="18" aria-hidden="true" />
            </button>
          </td>
        </tr>
      </tbody>
    </table>
  </div>

  <ul class="entry-list__cards">
    <li
      v-for="entry in entries"
      :key="entry.id"
      class="entry-list__card"
      :class="{ 'entry-list__item--new': entry.id === highlightId }"
    >
      <span
        class="entry-list__badge"
        :class="{ 'entry-list__badge--good': isAboveAverage(entry) }"
        aria-hidden="true"
      >
        <strong>{{ dateParts(entry.date)?.day }}</strong>
        <span>{{ dateParts(entry.date)?.month }}</span>
      </span>
      <div class="entry-list__card-body">
        <p class="entry-list__card-line">
          <span class="entry-list__cell--strong">
            <span class="u-visually-hidden">{{ formatShortDate(entry.date) }}: </span>
            {{ u.distance(entry.distance, 1) }}
          </span>
          <span class="entry-list__cell--strong">{{ u.money(entry.total_cost) }}</span>
        </p>
        <p class="entry-list__card-line entry-list__card-line--sub">
          <span>{{ u.amount(entry.amount) }}</span>
          <span :class="{ 'entry-list__good-text': isAboveAverage(entry) }">
            {{ u.efficiency(entry.km_per_unit, 1) }}
          </span>
          <span v-if="entry.odometer != null"> at {{ u.distance(entry.odometer, 0) }} </span>
          <span v-if="entry.notes" class="entry-list__card-notes">{{ entry.notes }}</span>
        </p>
      </div>
      <button
        type="button"
        class="entry-list__icon-button"
        :aria-label="`Edit ${u.label.entry} of ${formatShortDate(entry.date)}`"
        @click="emit('edit', entry)"
      >
        <Pencil :size="18" aria-hidden="true" />
      </button>
      <button
        type="button"
        class="entry-list__icon-button entry-list__icon-button--danger"
        :aria-label="`Delete ${u.label.entry} of ${formatShortDate(entry.date)}`"
        @click="emit('delete', entry)"
      >
        <Trash2 :size="18" aria-hidden="true" />
      </button>
    </li>
  </ul>
</template>

<script setup lang="ts">
import { Pencil, Trash2 } from 'lucide-vue-next';
import { useUnits } from '../composables/useUnits';
import type { FuelEntryDB } from '../types/FuelEntry';
import { dateParts, formatNumber, formatShortDate } from '../utils/format';

const props = defineProps<{
  entries: FuelEntryDB[];
  /** The fill-up to make glow (just added, saved or restored) */
  highlightId: number | null;
  /** The car's average km per unit; fill-ups at or above it get a teal tag */
  average?: number | null;
}>();

const emit = defineEmits<{
  edit: [entry: FuelEntryDB];
  delete: [entry: FuelEntryDB];
}>();

const u = useUnits();

function isAboveAverage(entry: FuelEntryDB): boolean {
  return !!props.average && entry.km_per_unit >= props.average;
}
</script>

<style scoped>
/* Table (laptop) */
.entry-list__table-wrap {
  overflow-x: auto;
}

.entry-list__table {
  width: 100%;
  min-width: 760px;
  border-collapse: collapse;
  font-variant-numeric: tabular-nums;
}

.entry-list__table th {
  padding: 10px 12px;
  background: var(--color-raised);
  color: var(--color-muted);
  font-size: var(--font-size-xs);
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.04em;
  text-align: right;
}

.entry-list__table td {
  padding: 6px 12px;
  border-top: 1px solid var(--color-line);
  text-align: right;
  color: var(--color-text);
}

.entry-list__table th:first-child,
.entry-list__table td:first-child {
  padding-left: 20px;
}

.entry-list__table th:last-child,
.entry-list__table td:last-child {
  padding-right: 20px;
}

.entry-list__table tbody tr {
  transition: background-color var(--transition-fast);
}

.entry-list__table tbody tr:hover {
  background: var(--color-raised);
}

/* Numbers right, words left */
.entry-list__table .entry-list__cell--text {
  text-align: left;
}

.entry-list__cell--strong {
  font-weight: 600;
}

.entry-list__table .entry-list__cell--muted {
  color: var(--color-muted);
  max-width: 220px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.entry-list__odometer {
  display: block;
  font-size: 0.8125rem;
  font-weight: 400;
  color: var(--color-muted);
  white-space: nowrap;
}

.entry-list__actions {
  white-space: nowrap;
}

/* Quiet icon buttons for Edit and Delete, repeated on every row */
.entry-list__icon-button {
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

.entry-list__icon-button:hover {
  background: var(--color-tint);
  color: var(--color-accent-text);
}

.entry-list__icon-button--danger:hover {
  background: var(--color-raised);
  color: var(--color-danger);
}

.entry-list__icon-button:focus-visible {
  outline: 3px solid var(--color-ring);
  outline-offset: 1px;
}

/* A new or restored fill-up glows briefly */
.entry-list__item--new {
  animation: entry-list-glow 2s ease-out;
}

@keyframes entry-list-glow {
  from {
    background-color: var(--color-tint);
  }
}

/* Cards (phone) */
.entry-list__cards {
  display: none;
  list-style: none;
  margin: 0;
  padding: 12px;
  flex-direction: column;
  gap: 10px;
}

.entry-list__card {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 12px 4px 12px 12px;
  border: 1px solid var(--color-line);
  border-radius: 14px;
  background: var(--color-surface);
  font-variant-numeric: tabular-nums;
}

.entry-list__badge {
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

.entry-list__badge strong {
  font-size: 15px;
}

.entry-list__badge span {
  font-size: 11px;
  font-weight: 600;
}

.entry-list__badge--good {
  background: var(--color-tint);
  color: var(--color-accent-text);
}

.entry-list__card-body {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.entry-list__card-line {
  display: flex;
  justify-content: space-between;
  gap: var(--space-sm);
  margin: 0;
  white-space: nowrap;
}

.entry-list__card-line--sub {
  flex-wrap: wrap;
  justify-content: flex-start;
  gap: 2px 10px;
  font-size: var(--font-size-sm);
  color: var(--color-muted);
}

.entry-list__good-text {
  color: var(--color-accent-text);
  font-weight: 600;
}

.entry-list__card-notes {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.entry-list__card .entry-list__icon-button {
  width: 44px;
  height: 44px;
  flex-shrink: 0;
}

/* Phone: cards instead of the table */
@media (max-width: 768px) {
  .entry-list__table-wrap {
    display: none;
  }

  .entry-list__cards {
    display: flex;
    padding: 0;
  }

  .entry-list__card {
    gap: 10px;
  }
}
</style>
