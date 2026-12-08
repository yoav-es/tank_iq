<!-- ui/src/views/StatsView.vue -->
<template>
  <section class="stats">
    <!-- Title, view and period -->
    <header class="page-header rise">
      <div class="page-header__title">
        <h1 class="headline">Statistics</h1>
        <p class="page-header__sub">A report for one year or one month</p>
      </div>
      <div v-if="periodLabels.length" class="page-header__actions">
        <div class="segmented" role="group" aria-label="Report period">
          <button
            type="button"
            class="segmented__option"
            :aria-pressed="viewMode === 'yearly'"
            @click="viewMode = 'yearly'"
          >
            Yearly
          </button>
          <button
            type="button"
            class="segmented__option"
            :aria-pressed="viewMode === 'monthly'"
            @click="viewMode = 'monthly'"
          >
            Monthly
          </button>
        </div>
        <label class="stats__period" for="report-period">
          {{ viewMode === 'yearly' ? 'Year' : 'Month' }}
          <select id="report-period" v-model="selectedPeriod" class="select stats__select">
            <option v-for="label in periodLabels" :key="label" :value="label">
              {{ formatPeriod(label) }}
            </option>
          </select>
        </label>
      </div>
    </header>

    <div
      v-if="!store.isLoadingEntries && !store.entries.length"
      class="panel stats__card stats__empty rise"
    >
      <h2 class="stats__card-title">Nothing to report yet</h2>
      <p>Log a few {{ u.label.entry }}s, and a report for each year and month will appear here.</p>
    </div>

    <!-- The period at a glance -->
    <section
      v-if="summaryBlock && selectedRow"
      class="panel stats__card stats__summary rise"
      style="--i: 1"
      aria-labelledby="summary-title"
    >
      <h2 id="summary-title" class="stats__card-title">{{ summaryBlock.period }} at a glance</h2>
      <dl class="stats__figures">
        <div class="stats__figure">
          <dt>Distance</dt>
          <dd class="num">{{ u.distance(selectedRow.total_distance) }}</dd>
        </div>
        <div class="stats__figure">
          <dt>Efficiency</dt>
          <dd class="num">{{ u.efficiency(selectedRow.average_km_per_unit, 2) }}</dd>
        </div>
        <div class="stats__figure">
          <dt>Spent on {{ u.label.spentOn }}</dt>
          <dd class="num">{{ u.money(selectedRow.total_cost, 0) }}</dd>
        </div>
        <div class="stats__figure">
          <dt>{{ u.label.Entry }}s</dt>
          <dd class="num">{{ formatNumber(selectedRow.count, 0) }}</dd>
        </div>
      </dl>
      <p class="stats__sentence">
        In {{ summaryBlock.period }} you drove {{ summaryBlock.totalDistance }} at an average of
        {{ summaryBlock.averageEfficiency }}, and spent {{ summaryBlock.totalCost }} on
        {{ u.label.spentOn }}.
        {{ summaryBlock.comparison }}
      </p>
      <ul v-if="insights" class="stats__insights">
        <li>{{ capitalize(insights.efficiency) }}.</li>
        <li>{{ capitalize(insights.distance) }}.</li>
      </ul>
      <p class="stats__note">
        Compared with
        {{
          viewMode === 'yearly'
            ? 'your average year'
            : `the average month of ${selectedPeriod?.slice(0, 4)}`
        }}. Driving habits, routes, the season and the car's condition all affect efficiency.
      </p>
    </section>

    <!-- Charts for the period -->
    <div v-if="selectedRow" class="stats__charts">
      <section
        class="panel stats__card stats__chart-card stats__chart-card--wide rise"
        style="--i: 2"
        aria-labelledby="efficiency-title"
      >
        <div class="stats__chart-head">
          <h2 id="efficiency-title" class="stats__card-title">{{ titles.efficiency }}</h2>
          <span class="stats__legend" aria-hidden="true">
            <span class="stats__legend-item">
              <span class="stats__legend-line"></span>{{ u.label.efficiency }}
            </span>
            <span class="stats__legend-item">
              <span class="stats__legend-line stats__legend-line--dashed"></span>Your average
            </span>
          </span>
        </div>
        <div class="stats__chart">
          <canvas ref="efficiencyCanvas" role="img" :aria-label="descriptions.efficiency"></canvas>
        </div>
      </section>

      <section
        class="panel stats__card stats__chart-card rise"
        style="--i: 3"
        aria-labelledby="cost-title"
      >
        <h2 id="cost-title" class="stats__card-title">{{ titles.cost }}</h2>
        <div class="stats__chart">
          <canvas ref="costCanvas" role="img" :aria-label="descriptions.cost"></canvas>
        </div>
      </section>

      <section
        class="panel stats__card stats__chart-card rise"
        style="--i: 4"
        aria-labelledby="distance-title"
      >
        <h2 id="distance-title" class="stats__card-title">{{ titles.distance }}</h2>
        <div class="stats__chart">
          <canvas ref="distanceCanvas" role="img" :aria-label="descriptions.distance"></canvas>
        </div>
      </section>

      <section
        class="panel stats__card stats__chart-card stats__chart-card--wide rise"
        style="--i: 5"
        aria-labelledby="spread-title"
      >
        <h2 id="spread-title" class="stats__card-title">
          How efficient your {{ u.label.entry }}s were
        </h2>
        <p class="stats__note">
          Every {{ u.label.entry }} since you started, grouped by {{ u.label.efficiency }}.
        </p>
        <div class="stats__chart">
          <canvas ref="spreadCanvas" role="img" :aria-label="descriptions.spread"></canvas>
        </div>
      </section>
    </div>
  </section>
</template>

<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from 'vue';
import type { Chart as ChartJS, ChartData } from 'chart.js';
import { useFuelStore } from '../stores/fuelStore';
import type { DetailedStats, FuelEntryDB } from '../types/FuelEntry';
import {
  buildDataset,
  buildReferenceLine,
  chartOptions,
  computeEfficiencyHistogramBins,
  drawChart,
} from '../composables/useChart';
import {
  distanceInsight,
  efficiencyInsight,
  formatPeriod,
  usePeriodLabels,
  useSummaryBlock,
} from '../composables/useStats';
import { dateParts, formatNumber } from '../utils/format';
import { useUnits } from '../composables/useUnits';

const store = useFuelStore();
const detailedStats = computed<DetailedStats | null>(() => store.detailedStats ?? null);

const viewMode = ref<'yearly' | 'monthly'>('yearly');
const selectedPeriod = ref<string | null>(null);
// Numbers in the user's units; comparisons stay on the stored km/L (utils/units.ts)
const u = useUnits();

// -------------------- Periods --------------------
const { yearlyLabels, monthlyLabels } = usePeriodLabels(detailedStats);
const periodLabels = computed(() =>
  viewMode.value === 'yearly' ? yearlyLabels.value : monthlyLabels.value,
);

/** The newest period of the chosen view */
function selectLatestPeriod(): void {
  const labels = [...periodLabels.value].sort();
  selectedPeriod.value = labels.at(-1) ?? null;
}

const selectedYearRow = computed(
  () =>
    detailedStats.value?.yearly_stats.find((y) => y.period_label === selectedPeriod.value) ?? null,
);
const selectedMonthRow = computed(
  () =>
    detailedStats.value?.monthly_stats.find((m) => m.period_label === selectedPeriod.value) ?? null,
);
const selectedRow = computed(() =>
  viewMode.value === 'yearly' ? selectedYearRow.value : selectedMonthRow.value,
);

// -------------------- Summary and insights --------------------
const { summaryBlock } = useSummaryBlock(viewMode, selectedYearRow, selectedMonthRow, u);

/** Rows the selected period is compared with: every year, or the months of its year */
const comparisonRows = computed(() => {
  const ds = detailedStats.value;
  const row = selectedRow.value;
  if (!ds || !row) return [];
  if (viewMode.value === 'yearly') return ds.yearly_stats;
  return ds.monthly_stats.filter((m) => m.period_label.startsWith(row.period_label.slice(0, 4)));
});

const insights = computed(() => {
  const row = selectedRow.value;
  const rows = comparisonRows.value;
  if (!row || !rows.length) return null;
  const mean = (pick: (r: (typeof rows)[number]) => number) =>
    rows.reduce((sum, r) => sum + pick(r), 0) / rows.length;
  return {
    efficiency: efficiencyInsight(
      row.average_km_per_unit,
      mean((r) => r.average_km_per_unit),
      u.value.label.consumption,
    ),
    distance: distanceInsight(
      row.total_distance,
      mean((r) => r.total_distance),
    ),
  };
});

function capitalize(text: string): string {
  return text.charAt(0).toUpperCase() + text.slice(1);
}

// -------------------- Chart data --------------------
/** A yearly report shows each month of the year; a monthly one each fill-up of the month */
const points = computed(() => {
  const period = selectedPeriod.value;
  if (!period) return [];
  if (viewMode.value === 'yearly') {
    return (detailedStats.value?.monthly_stats ?? [])
      .filter((m) => m.period_label.startsWith(period))
      .sort((a, b) => a.period_label.localeCompare(b.period_label))
      .map((m) => ({
        label: dateParts(`${m.period_label}-01`)?.month ?? m.period_label,
        efficiency: u.value.efficiencyValue(m.average_km_per_unit),
        cost: m.total_cost,
        distance: u.value.distanceValue(m.total_distance),
      }));
  }
  return store.entries
    .filter((e: FuelEntryDB) => e.date?.startsWith(period))
    .sort((a, b) => (a.date ?? '').localeCompare(b.date ?? ''))
    .map((e) => {
      const parts = dateParts(e.date);
      return {
        label: parts ? `${parts.day} ${parts.month}` : (e.date ?? ''),
        efficiency: u.value.efficiencyValue(e.km_per_unit),
        cost: e.total_cost,
        distance: u.value.distanceValue(e.distance),
      };
    });
});

const titles = computed(() => {
  const name = formatPeriod(selectedPeriod.value ?? '');
  const each = viewMode.value === 'yearly' ? 'by month' : `by ${u.value.label.entry}`;
  return {
    efficiency: `${u.value.label.efficiencyTitle} ${each}, ${name}`,
    cost: `Spent on ${u.value.label.spentOn} ${each}`,
    distance: `Distance ${each}`,
  };
});

const average = computed(() => store.overallStats?.average_km_per_unit ?? null);
const spread = computed(() => computeEfficiencyHistogramBins(store.entries, u.value));

/** A chart's highest and lowest point, in words, for screen readers */
function describe(title: string, values: number[], show: (value: number) => string): string {
  const list = points.value;
  if (!list.length) return `${title}: no data`;
  const high = values.indexOf(Math.max(...values));
  const low = values.indexOf(Math.min(...values));
  return (
    `${title}. ${list.length} ${viewMode.value === 'yearly' ? 'months' : `${u.value.label.entry}s`}. ` +
    `Highest ${show(values[high])} (${list[high].label}), lowest ${show(values[low])} (${list[low].label}).`
  );
}

const descriptions = computed(() => {
  const list = points.value;
  const bins = spread.value;
  const most = bins.counts.indexOf(Math.max(...bins.counts));
  const f = u.value;
  // Chart points are already in the user's units
  return {
    efficiency:
      describe(
        titles.value.efficiency,
        list.map((p) => p.efficiency),
        (v) => `${formatNumber(v, 1, 1)} ${f.label.efficiency}`,
      ) + ` Your average is ${f.efficiency(average.value, 1)}.`,
    cost: describe(
      titles.value.cost,
      list.map((p) => p.cost),
      (v) => f.money(v, 0),
    ),
    distance: describe(
      titles.value.distance,
      list.map((p) => p.distance),
      (v) => `${formatNumber(v, 0)} ${f.label.distance}`,
    ),
    spread: bins.labels.length
      ? `How efficient your ${u.value.label.entry}s were: most ${u.value.label.entry}s (${bins.counts[most]}) were ${bins.labels[most]}.`
      : `How efficient your ${u.value.label.entry}s were: no data`,
  };
});

// -------------------- Charts --------------------
const efficiencyCanvas = ref<HTMLCanvasElement | null>(null);
const costCanvas = ref<HTMLCanvasElement | null>(null);
const distanceCanvas = ref<HTMLCanvasElement | null>(null);
const spreadCanvas = ref<HTMLCanvasElement | null>(null);
const charts: Record<'efficiency' | 'cost' | 'distance' | 'spread', ChartJS | null> = {
  efficiency: null,
  cost: null,
  distance: null,
  spread: null,
};

function drawPeriodCharts(): void {
  const list = points.value;
  const f = u.value;
  const labels = list.map((p) => p.label);
  const efficiency = list.map((p) => p.efficiency);
  // A month's fill-ups are separate points: bars; a year's months form a trend: a line
  const trend = viewMode.value === 'yearly';
  const efficiencySets: ChartData<'line' | 'bar'>['datasets'] = [
    {
      ...buildDataset(trend ? 'line' : 'bar', efficiency, 'efficiency'),
      label: f.label.efficiency,
    },
  ];
  if (average.value !== null) {
    const line = f.efficiencyValue(average.value);
    efficiencySets.push(buildReferenceLine(line, labels.length, 'Your average'));
  }
  charts.efficiency = drawChart(
    charts.efficiency,
    efficiencyCanvas.value,
    trend ? 'line' : 'bar',
    labels,
    efficiencySets,
    chartOptions(f.label.efficiency),
  );

  const cost = list.map((p) => p.cost);
  charts.cost = drawChart(
    charts.cost,
    costCanvas.value,
    'bar',
    labels,
    [{ ...buildDataset('bar', cost, 'cost'), label: f.label.currency }],
    chartOptions(f.label.currency),
  );

  const distance = list.map((p) => p.distance);
  charts.distance = drawChart(
    charts.distance,
    distanceCanvas.value,
    'bar',
    labels,
    [{ ...buildDataset('bar', distance, 'distance'), label: f.label.distance }],
    chartOptions(f.label.distance),
  );
}

function drawSpread(): void {
  const { labels, counts } = spread.value;
  charts.spread = drawChart(
    charts.spread,
    spreadCanvas.value,
    'bar',
    labels,
    [{ ...buildDataset('bar', counts, 'neutral'), label: `${u.value.label.Entry}s` }],
    chartOptions(`${u.value.label.Entry}s`),
  );
}

// -------------------- Lifecycle --------------------
onMounted(async () => {
  // Load the data here too: opened directly (a link, a refresh), no other page
  // has filled the store, and the page used to stay empty.
  await Promise.all([store.fetchEntriesAndStats(), store.fetchDetailedStats()]);
  selectLatestPeriod();
  await nextTick();
  drawPeriodCharts();
  drawSpread();
});

// A new view starts at its newest period
watch(viewMode, selectLatestPeriod);
watch(periodLabels, (labels) => {
  if (!selectedPeriod.value || !labels.includes(selectedPeriod.value)) selectLatestPeriod();
});

watch(points, async () => {
  await nextTick();
  drawPeriodCharts();
});

watch(spread, async () => {
  await nextTick();
  drawSpread();
});

onUnmounted(() => {
  for (const key of Object.keys(charts) as (keyof typeof charts)[]) {
    charts[key]?.destroy();
    charts[key] = null;
  }
});
</script>

<style scoped>
/* ==========================================================================
   Statistics (see docs/design.md, "Pages")
   ========================================================================== */
.stats {
  display: flex;
  flex-direction: column;
  gap: var(--space-lg);
}

.stats__period {
  display: flex;
  align-items: center;
  gap: var(--space-sm);
  font-size: var(--font-size-sm);
  color: var(--color-muted);
}

.stats__select {
  width: auto;
  min-width: 150px;
  height: 44px;
  padding: 0 10px;
  border-radius: 10px;
  font-size: var(--font-size-md);
}

.stats__card {
  display: flex;
  flex-direction: column;
  gap: var(--space-md);
  padding: var(--space-lg);
  border-radius: 18px;
}

.stats__card-title {
  margin: 0;
  font-size: var(--font-size-lg);
  font-weight: 600;
  color: var(--color-text);
}

.stats__empty p,
.stats__note {
  margin: 0;
  font-size: var(--font-size-sm);
  color: var(--color-muted);
}

/* Four figures in a row (two on a phone) */
.stats__figures {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(140px, 1fr));
  gap: 12px;
  margin: 0;
}

.stats__figure {
  display: flex;
  flex-direction: column;
  gap: 2px;
  padding: 14px 16px;
  border-radius: 12px;
  background: var(--color-raised);
}

.stats__figure dt {
  font-size: var(--font-size-sm);
  font-weight: 600;
  color: var(--color-muted);
}

.stats__figure dd {
  margin: 0;
  font-size: var(--font-size-xl);
  font-weight: 700;
  letter-spacing: -0.01em;
  color: var(--color-text);
}

.stats__sentence {
  margin: 0;
  max-width: 70ch;
  line-height: 1.6;
}

.stats__insights {
  display: flex;
  flex-direction: column;
  gap: var(--space-xs);
  margin: 0;
  padding-left: 1.25rem;
}

.stats__insights li::marker {
  color: var(--color-accent);
}

/* Charts: efficiency and the spread across the page, cost and distance side by side */
.stats__charts {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: var(--space-lg);
}

.stats__chart-card--wide {
  grid-column: 1 / -1;
}

.stats__chart-head {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  justify-content: space-between;
  gap: var(--space-sm);
}

.stats__legend {
  display: flex;
  gap: var(--space-md);
  font-size: var(--font-size-sm);
  color: var(--color-muted);
}

.stats__legend-item {
  display: inline-flex;
  align-items: center;
  gap: 6px;
}

.stats__legend-line {
  width: 16px;
  height: 3px;
  border-radius: 2px;
  background: var(--color-chart-efficiency);
}

.stats__legend-line--dashed {
  height: 0;
  border-top: 2px dashed var(--color-chart-neutral);
  background: none;
}

.stats__chart {
  position: relative;
  height: 280px;
}

/* Phone */
@media (max-width: 768px) {
  .stats {
    gap: var(--space-md);
  }

  .stats__card {
    padding: var(--space-md);
  }

  .stats__figures {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .stats__charts {
    grid-template-columns: minmax(0, 1fr);
    gap: var(--space-md);
  }

  .stats__chart {
    height: 220px;
  }
}

/* Print: the report on paper, without the controls */
@media print {
  .page-header__actions {
    display: none;
  }

  .stats__card {
    break-inside: avoid;
    box-shadow: none;
    border: 1pt solid #000;
  }

  .stats__chart {
    height: 240px;
  }
}
</style>
