<!-- ui/src/views/DashboardView.vue -->
<template>
  <section class="dashboard">
    <!-- Greeting, period switch, Add fill-up -->
    <header class="page-header rise">
      <div class="page-header__title">
        <h1 class="headline">{{ greeting }}</h1>
        <p class="page-header__sub">{{ subtitle }}</p>
      </div>
      <div class="page-header__actions">
        <div v-if="hasEntries" class="segmented" role="group" aria-label="Period">
          <button
            type="button"
            class="segmented__option"
            :aria-pressed="viewMode === 'month'"
            @click="viewMode = 'month'"
          >
            Monthly
          </button>
          <button
            type="button"
            class="segmented__option"
            :aria-pressed="viewMode === 'year'"
            @click="viewMode = 'year'"
          >
            Yearly
          </button>
        </div>
        <router-link to="/log" class="button button--primary dashboard__add">
          <Plus :size="18" aria-hidden="true" />Add {{ u.label.entry }}
        </router-link>
      </div>
    </header>

    <!-- No fill-ups yet -->
    <div v-if="!hasEntries && !fuelStore.isLoadingEntries" class="panel dashboard__empty rise">
      <h2 class="dashboard__card-title">Nothing to show yet</h2>
      <p>
        Log your first {{ u.label.entry }}, and your efficiency, distance and spending will appear
        here.
      </p>
    </div>

    <template v-if="hasEntries">
      <!-- The key number on deep teal, then three stat tiles -->
      <div class="dashboard__tiles">
        <div class="dashboard__hero rise" style="--i: 1">
          <div class="dashboard__hero-text">
            <span class="dashboard__hero-label">Average efficiency, {{ latestName }}</span>
            <span class="dashboard__hero-value num">
              {{ formatNumber(heroShown, 1, 1) || '—'
              }}<span class="dashboard__hero-unit"> {{ u.label.efficiency }}</span>
            </span>
            <span v-if="heroNote" class="dashboard__hero-note">
              <component :is="heroNote.icon" :size="14" aria-hidden="true" />{{ heroNote.text }}
            </span>
          </div>
          <svg
            v-if="sparkline"
            class="dashboard__spark"
            viewBox="0 0 160 60"
            width="160"
            height="60"
            aria-hidden="true"
          >
            <polyline :points="sparkline.points" />
            <circle :cx="sparkline.lastX" :cy="sparkline.lastY" r="4" />
          </svg>
          <div class="dashboard__hero-glow" aria-hidden="true"></div>
        </div>

        <div
          v-for="(tile, index) in tiles"
          :key="tile.label"
          class="panel dashboard__tile rise"
          :style="{ '--i': index + 2 }"
        >
          <span class="dashboard__tile-label">
            <span class="dashboard__dot" aria-hidden="true"></span>{{ tile.label }}
          </span>
          <span class="dashboard__tile-value num">
            {{ tile.value
            }}<span v-if="tile.unit" class="dashboard__tile-unit"> {{ tile.unit }}</span>
          </span>
          <span class="dashboard__tile-note">{{ tile.note }}</span>
        </div>
      </div>

      <!-- Efficiency chart, with your average as a dashed line -->
      <section
        class="panel dashboard__chart-card rise"
        style="--i: 5"
        aria-labelledby="chart-title"
      >
        <div class="dashboard__chart-head">
          <h2 id="chart-title" class="dashboard__card-title">{{ chartTitle }}</h2>
          <span class="dashboard__legend" aria-hidden="true">
            <span class="dashboard__legend-item">
              <span class="dashboard__legend-line"></span>{{ u.label.efficiency }}
            </span>
            <span class="dashboard__legend-item">
              <span class="dashboard__legend-line dashboard__legend-line--dashed"></span>Your
              average
            </span>
          </span>
        </div>
        <div class="dashboard__chart">
          <canvas ref="chartRef" role="img" :aria-label="chartSummary"></canvas>
        </div>
      </section>

      <!-- The latest fill-ups -->
      <section class="panel dashboard__recent rise" style="--i: 6" aria-labelledby="recent-title">
        <div class="dashboard__recent-head">
          <h2 id="recent-title" class="dashboard__card-title">Recent {{ u.label.entry }}s</h2>
          <router-link to="/log" class="dashboard__view-all">
            View all<ArrowRight :size="16" aria-hidden="true" />
          </router-link>
        </div>
        <ul class="dashboard__recent-list">
          <li v-for="entry in recent" :key="entry.id" class="dashboard__recent-row num">
            <span class="dashboard__recent-date">{{ formatShortDate(entry.date) }}</span>
            <span class="dashboard__muted">{{ u.distance(entry.distance) }}</span>
            <span>
              <span class="tag" :class="{ 'tag--good': isAboveAverage(entry) }">
                {{ u.efficiency(entry.km_per_unit, 1) }}
                <span v-if="isAboveAverage(entry)" class="u-visually-hidden">
                  , better than your average
                </span>
              </span>
            </span>
            <span class="dashboard__recent-cost">{{ u.money(entry.total_cost) }}</span>
          </li>
        </ul>
      </section>
    </template>
  </section>
</template>

<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, ref, shallowRef, watch } from 'vue';
import type { Chart as ChartJS, ChartData } from 'chart.js';
import { ArrowDown, ArrowRight, ArrowUp, Minus, Plus } from 'lucide-vue-next';
import { useFuelStore } from '../stores/fuelStore';
import { useCountUp } from '../composables/useCountUp';
import {
  type Mode,
  type Stat,
  buildDataset,
  buildReferenceLine,
  chartOptions,
  drawChart,
  getStats,
} from '../composables/useChart';
import { dateParts, formatNumber, formatShortDate } from '../utils/format';
import { useUnits } from '../composables/useUnits';
import type { FuelEntryDB } from '../types/FuelEntry';

const fuelStore = useFuelStore();
const viewMode = ref<Mode>('month');
// Numbers in the user's units; comparisons stay on the stored km/L (utils/units.ts)
const u = useUnits();

// -------------------- Data --------------------
const overall = computed(() => fuelStore.overallStats);
const hasEntries = computed(() => fuelStore.entries.length > 0);
const average = computed(() => overall.value?.average_km_per_unit ?? null);

/** Periods of the chosen view, oldest first */
const periods = computed<Stat[]>(() => getStats(fuelStore.detailedStats, viewMode.value));
const latest = computed(() => periods.value.at(-1) ?? null);
const previous = computed(() => periods.value.at(-2) ?? null);

/** First and last fill-up dates (YYYY-MM-DD sorts as text) */
const dates = computed(() =>
  fuelStore.entries
    .map((e) => e.date)
    .filter((d): d is string => !!d)
    .sort(),
);

/** "2025-11" → "November 2025"; "2025" stays "2025" */
function periodName(label?: string | null): string {
  if (!label) return '';
  const [year, month] = label.split('-').map(Number);
  if (!month) return String(year);
  return new Date(Date.UTC(year, month - 1, 1)).toLocaleDateString('en-GB', {
    month: 'long',
    year: 'numeric',
    timeZone: 'UTC',
  });
}

/** "2025-11" → "Nov 2025" (chart labels, spelt like the Log's dates) */
function shortPeriodName(label: string): string {
  const parts = dateParts(`${label}-01`);
  return parts ? `${parts.month} ${parts.year}` : label;
}

// -------------------- Header --------------------
const greeting = computed(() => {
  const hour = new Date().getHours();
  if (hour < 12) return 'Good morning';
  if (hour < 18) return 'Good afternoon';
  return 'Good evening';
});

const subtitle = computed(() => {
  const count = overall.value?.entry_count ?? fuelStore.entries.length;
  if (!count) return `No ${u.value.label.entry}s yet`;
  const since = periodName(dates.value[0]?.slice(0, 7));
  return `${formatNumber(count, 0)} ${count === 1 ? u.value.label.entry : `${u.value.label.entry}s`} since ${since}`;
});

// -------------------- Key number --------------------
const latestName = computed(() => periodName(latest.value?.period_label));
const heroShown = useCountUp(() => {
  const value = latest.value?.average_km_per_unit;
  return value === undefined ? undefined : u.value.efficiencyValue(value);
});

/** How the latest month compares with your average, or the latest year with the year before */
const heroNote = computed(() => {
  const value = latest.value?.average_km_per_unit;
  if (value === undefined) return null;
  const isMonth = viewMode.value === 'month';
  const base = isMonth ? average.value : previous.value?.average_km_per_unit;
  if (base === null || base === undefined) return null;
  const against = isMonth ? 'your average' : previous.value!.period_label;
  // The gap in the user's unit; better or worse decided on km/L, where higher
  // is always better (in L/100 km the better number is the lower one)
  const gap = Math.abs(u.value.efficiencyValue(value) - u.value.efficiencyValue(base));
  if (gap < 0.05) return { icon: Minus, text: `Same as ${against}` };
  const amount = `${formatNumber(gap, 1, 1)} ${u.value.label.efficiency}`;
  return value > base
    ? { icon: ArrowUp, text: `${amount} better than ${against}` }
    : { icon: ArrowDown, text: `${amount} worse than ${against}` };
});

/** A small line of the last 12 periods, drawn in a 160 × 60 box */
const sparkline = computed(() => {
  const values = periods.value
    .slice(-12)
    .map((p) => u.value.efficiencyValue(p.average_km_per_unit ?? 0));
  if (values.length < 2) return null;
  const min = Math.min(...values);
  const span = Math.max(...values) - min || 1;
  const xy = values.map((v, i) => [
    4 + (i * 152) / (values.length - 1),
    54 - ((v - min) / span) * 48,
  ]);
  const [lastX, lastY] = xy[xy.length - 1];
  return { points: xy.map(([x, y]) => `${x.toFixed(1)},${y.toFixed(1)}`).join(' '), lastX, lastY };
});

// -------------------- Stat tiles --------------------
const distanceShown = useCountUp(() => {
  const km = overall.value?.total_distance;
  return km === undefined ? undefined : u.value.distanceValue(km);
});
const costShown = useCountUp(() => overall.value?.total_cost);
const priceShown = useCountUp(() => {
  const perLiter = overall.value?.average_cost_per_unit;
  return perLiter === undefined ? undefined : u.value.priceValue(perLiter);
});

/** Calendar months from the first fill-up to the last, both included */
const monthsSpanned = computed(() => {
  const first = dates.value[0];
  const last = dates.value.at(-1);
  if (!first || !last) return 0;
  const [y1, m1] = first.split('-').map(Number);
  const [y2, m2] = last.split('-').map(Number);
  return (y2 - y1) * 12 + (m2 - m1) + 1;
});

const tiles = computed(() => {
  const o = overall.value;
  const perMonth =
    o && monthsSpanned.value ? u.value.money(o.total_cost / monthsSpanned.value, 0) : '';
  return [
    {
      label: 'Distance driven',
      value: formatNumber(distanceShown.value, 0) || '—',
      unit: u.value.label.distance,
      note: dates.value.length ? `since ${periodName(dates.value[0].slice(0, 7))}` : '',
    },
    {
      label: `Spent on ${u.value.label.spentOn}`,
      value: u.value.money(costShown.value, 0) || '—',
      unit: '',
      note: perMonth ? `${perMonth} a month on average` : '',
    },
    {
      label: 'Average price',
      // priceShown is already per the user's volume unit
      value: u.value.money(priceShown.value) || '—',
      unit: `per ${u.value.label.amount}`,
      note:
        latest.value?.average_cost_per_unit !== undefined
          ? `${u.value.price(latest.value.average_cost_per_unit)} in ${latestName.value}`
          : '',
    },
  ];
});

// -------------------- Recent fill-ups --------------------
const recent = computed<FuelEntryDB[]>(() =>
  [...fuelStore.entries].sort((a, b) => (b.date ?? '').localeCompare(a.date ?? '')).slice(0, 3),
);

function isAboveAverage(entry: FuelEntryDB): boolean {
  return average.value !== null && entry.km_per_unit >= average.value;
}

// -------------------- Chart --------------------
const chartRef = ref<HTMLCanvasElement | null>(null);
const chart = shallowRef<ChartJS | null>(null);

/** The last 12 months, or every year */
const chartPeriods = computed(() =>
  viewMode.value === 'month' ? periods.value.slice(-12) : periods.value,
);
const chartTitle = computed(() =>
  viewMode.value === 'month' ? 'Efficiency, last 12 months' : 'Efficiency by year',
);

/** What the chart shows, in words, for screen readers */
const chartSummary = computed(() => {
  const list = chartPeriods.value;
  if (!list.length) return 'No data yet';
  const values = list.map((p) => u.value.efficiencyValue(p.average_km_per_unit ?? 0));
  const lowest = list[values.indexOf(Math.min(...values))];
  const highest = list[values.indexOf(Math.max(...values))];
  const km = (p: Stat) => u.value.efficiency(p.average_km_per_unit);
  return (
    `${chartTitle.value}, ${periodName(list[0].period_label)} to ${periodName(list.at(-1)!.period_label)}. ` +
    `Highest ${km(highest)} in ${periodName(highest.period_label)}, ` +
    `lowest ${km(lowest)} in ${periodName(lowest.period_label)}, ` +
    `latest ${km(list.at(-1)!)}. Your average is ${u.value.efficiency(average.value)}.`
  );
});

function draw(): void {
  const list = chartPeriods.value;
  const f = u.value;
  const data = list.map((p) => f.efficiencyValue(Number(p.average_km_per_unit ?? 0)));
  const datasets: ChartData<'line' | 'bar'>['datasets'] = [
    { ...buildDataset('line', data, 'efficiency'), label: f.label.efficiency },
  ];
  if (average.value !== null) {
    datasets.push(
      buildReferenceLine(f.efficiencyValue(average.value), data.length, 'Your average'),
    );
  }
  chart.value = drawChart(
    chart.value,
    chartRef.value,
    'line',
    list.map((p) => shortPeriodName(p.period_label)),
    datasets,
    chartOptions(f.label.efficiency),
  );
}

onMounted(async () => {
  await Promise.all([fuelStore.fetchEntriesAndStats(), fuelStore.fetchDetailedStats()]);
  await nextTick();
  draw();
});

// Also when another car is chosen: its months replace the chart's
watch([viewMode, u, chartPeriods], async () => {
  await nextTick();
  draw();
});

onUnmounted(() => {
  chart.value?.destroy();
  chart.value = null;
});
</script>

<style scoped>
/* ==========================================================================
   Dashboard (see docs/design.md, "Pages")
   ========================================================================== */
.dashboard {
  display: flex;
  flex-direction: column;
  gap: var(--space-lg);
}

.dashboard__add {
  gap: var(--space-sm);
  text-decoration: none;
}

.dashboard__card-title {
  margin: 0;
  font-size: var(--font-size-lg);
  font-weight: 600;
  color: var(--color-text);
}

.dashboard__empty {
  display: flex;
  flex-direction: column;
  gap: var(--space-sm);
  padding: var(--space-lg);
  border-radius: 18px;
}

.dashboard__empty p {
  margin: 0;
  color: var(--color-muted);
}

/* Tiles: the deep-teal key number takes two shares of the row */
.dashboard__tiles {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-md);
}

.dashboard__hero {
  position: relative;
  overflow: hidden;
  flex: 2 1 320px;
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: var(--space-md);
  padding: 22px 24px;
  border-radius: 18px;
  background: var(--color-hero);
  color: var(--color-hero-text);
}

.dashboard__hero-text {
  position: relative;
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.dashboard__hero-label,
.dashboard__hero-note {
  font-size: var(--font-size-sm);
  color: var(--color-hero-sub);
}

.dashboard__hero-label {
  font-weight: 600;
}

.dashboard__hero-value {
  font-size: 2.75rem;
  font-weight: 700;
  letter-spacing: -0.03em;
  line-height: 1.05;
}

.dashboard__hero-unit {
  /* "kWh/100 km" stays whole: on a narrow card it moves below the number
     instead of breaking after "kWh/100" */
  display: inline-block;
  white-space: nowrap;
  margin-left: 0.15em;
  font-size: var(--font-size-lg);
  font-weight: 500;
  color: var(--color-hero-sub);
}

.dashboard__hero-note {
  display: inline-flex;
  align-items: center;
  gap: 6px;
}

.dashboard__spark {
  position: relative;
  flex-shrink: 0;
  width: 130px;
  height: 50px;
}

.dashboard__spark polyline {
  fill: none;
  stroke: var(--color-hero-sub);
  stroke-width: 2.5;
  stroke-linecap: round;
  stroke-linejoin: round;
  stroke-dasharray: 400;
  animation: spark-draw 1.2s ease-out both 0.3s;
}

.dashboard__spark circle {
  fill: var(--color-hero-text);
  animation: spark-dot 0.3s ease-out both 1.4s;
  transform-origin: center;
  transform-box: fill-box;
}

@keyframes spark-draw {
  from {
    stroke-dashoffset: 400;
  }
  to {
    stroke-dashoffset: 0;
  }
}

@keyframes spark-dot {
  from {
    transform: scale(0);
  }
}

/* A soft teal ring in the corner of the key number tile */
.dashboard__hero-glow {
  position: absolute;
  top: -80px;
  right: -60px;
  width: 220px;
  height: 220px;
  border: 28px solid var(--color-accent);
  border-radius: 50%;
  opacity: 0.35;
  pointer-events: none;
}

.dashboard__tile {
  flex: 1 1 180px;
  display: flex;
  flex-direction: column;
  gap: 6px;
  padding: 22px 20px;
  border-radius: 18px;
  transition:
    transform var(--transition-fast),
    box-shadow var(--transition-fast);
}

.dashboard__tile:hover {
  transform: translateY(-2px);
}

.dashboard__tile-label {
  display: flex;
  align-items: center;
  gap: var(--space-sm);
  font-size: var(--font-size-sm);
  font-weight: 600;
  color: var(--color-muted);
}

.dashboard__dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: var(--color-accent);
}

.dashboard__tile-value {
  font-size: var(--font-size-2xl);
  font-weight: 700;
  letter-spacing: -0.02em;
  color: var(--color-text);
}

.dashboard__tile-unit {
  margin-left: 0.25em;
  font-size: var(--font-size-md);
  font-weight: 500;
  color: var(--color-muted);
}

.dashboard__tile-note {
  font-size: var(--font-size-sm);
  color: var(--color-muted);
}

/* Chart */
.dashboard__chart-card {
  display: flex;
  flex-direction: column;
  gap: var(--space-md);
  padding: var(--space-lg);
  border-radius: 18px;
}

.dashboard__chart-head {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  justify-content: space-between;
  gap: var(--space-sm);
}

.dashboard__legend {
  display: flex;
  gap: var(--space-md);
  font-size: var(--font-size-sm);
  color: var(--color-muted);
}

.dashboard__legend-item {
  display: inline-flex;
  align-items: center;
  gap: 6px;
}

.dashboard__legend-line {
  width: 16px;
  height: 3px;
  border-radius: 2px;
  background: var(--color-chart-efficiency);
}

.dashboard__legend-line--dashed {
  height: 0;
  border-top: 2px dashed var(--color-chart-neutral);
  background: none;
}

.dashboard__chart {
  position: relative;
  height: 280px;
}

/* Recent fill-ups */
.dashboard__recent {
  padding: var(--space-sm) var(--space-lg);
  border-radius: 18px;
}

.dashboard__recent-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 12px 0;
}

.dashboard__view-all {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  min-height: 36px;
  padding: 0 10px;
  border-radius: var(--radius-md);
  color: var(--color-accent-text);
  font-weight: 600;
  text-decoration: none;
}

.dashboard__view-all:hover {
  background: var(--color-tint);
}

.dashboard__recent-list {
  list-style: none;
  margin: 0;
  padding: 0;
}

.dashboard__recent-row {
  display: grid;
  grid-template-columns: 1.2fr 1fr 1fr 1fr;
  align-items: center;
  gap: 12px;
  padding: 12px 8px;
  margin: 0 -8px;
  border-top: 1px solid var(--color-line);
}

.dashboard__recent-date {
  font-weight: 500;
}

.dashboard__muted {
  color: var(--color-muted);
}

.dashboard__recent-cost {
  text-align: right;
  font-weight: 600;
}

/* Phone */
@media (max-width: 768px) {
  .dashboard {
    gap: var(--space-md);
  }

  .dashboard__hero {
    padding: 18px;
  }

  .dashboard__hero-value {
    font-size: 2.25rem;
  }

  .dashboard__spark {
    width: 110px;
    height: 44px;
  }

  .dashboard__chart-card {
    padding: var(--space-md);
  }

  .dashboard__chart {
    height: 220px;
  }

  .dashboard__recent {
    padding: var(--space-xs) var(--space-md);
  }

  .dashboard__recent-row {
    grid-template-columns: 1fr auto;
    gap: 4px 12px;
  }

  .dashboard__recent-row > :nth-child(2) {
    grid-row: 2;
  }
}
</style>
