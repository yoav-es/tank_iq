// ui/src/composables/useChart.ts
import { Chart as ChartJS } from 'chart.js/auto';
import type { ChartOptions, ChartType, ChartData } from 'chart.js';
import { markRaw } from 'vue';

// Charts use the app's font (Inter, bundled in main.ts)
ChartJS.defaults.font.family = "'Inter Variable', system-ui, sans-serif";

/**
 * Supported modes for statistics visualization.
 * - 'month': monthly stats
 * - 'year': yearly stats
 */
export type Mode = 'month' | 'year';

/**
 * Statistics entry structure (expanded for StatsView needs).
 */
export interface Stat {
  period_label: string; // e.g. "2025-11" or "2025"
  average_km_per_liter?: number; // efficiency
  average_cost_per_liter?: number; // price per liter
  total_cost?: number; // aggregated cost per period
  total_distance?: number; // aggregated distance per period
}

/**
 * Data source interface for statistics.
 */
export interface StatsDataSource {
  monthly_stats?: Stat[];
  yearly_stats?: Stat[];
}

/**
 * Check if stats exist for a given mode.
 */
export function hasStats(ds: StatsDataSource | null, mode: Mode): boolean {
  if (!ds) return false;
  const list = mode === 'month' ? ds.monthly_stats : ds.yearly_stats;
  return !!(list && list.length > 0);
}

/**
 * Extract statistics list from data source, sorted by period label.
 */
export function getStats(ds: StatsDataSource | null, mode: Mode): Stat[] {
  if (!ds) return [];
  const list: Stat[] =
    mode === 'month' ? [...(ds.monthly_stats ?? [])] : [...(ds.yearly_stats ?? [])];
  if (!list.length) return [];
  list.sort((a, b) => String(a.period_label).localeCompare(String(b.period_label)));
  return list;
}

/**
 * Build labels for chart based on mode.
 * - Month mode: "MM/YYYY"
 * - Year mode: "YYYY"
 */
export function getLabels(mode: Mode, stats: Stat[]): string[] {
  return stats.map((s) =>
    mode === 'month'
      ? `${String(s.period_label).split('-')[1]}/${String(s.period_label).split('-')[0]}`
      : String(s.period_label),
  );
}

/**
 * Extract numeric efficiency data from statistics (km/L).
 */
export function getData(stats: Stat[]): number[] {
  return stats.map((s) => Number(s.average_km_per_liter ?? 0));
}

/**
 * Extract numeric cost data from statistics.
 */
export function getCostData(stats: Stat[]): number[] {
  return stats.map((s) => Number(s.total_cost ?? 0));
}

/**
 * Extract numeric distance data from statistics.
 */
export function getDistanceData(stats: Stat[]): number[] {
  return stats.map((s) => Number(s.total_distance ?? 0));
}

/**
 * What a chart series shows; each has its own colour token in main.css
 * (--color-chart-<name>), with a light and a dark value.
 */
export type ChartColor = 'efficiency' | 'cost' | 'distance' | 'neutral';

type Dataset = ChartData<'bar' | 'line'>['datasets'][0];
/** A dataset that remembers its colour token, so a theme switch can re-colour it. */
type ColoredDataset = Dataset & { colorToken?: ChartColor; dashed?: boolean };

/** Set a dataset's colours from the current theme. */
function colorDataset(dataset: ColoredDataset): void {
  if (!dataset.colorToken) return;
  const color = cssVar(`--color-chart-${dataset.colorToken}`, '#5f6563');
  if ((dataset as { fill?: unknown }).fill) {
    // Line: coloured line, shaded area under it
    (dataset as { borderColor?: string }).borderColor = color;
    dataset.backgroundColor = cssVar('--color-chart-fill', 'rgba(95, 101, 99, 0.15)');
  } else if (dataset.dashed) {
    // Reference line: coloured line, no area
    (dataset as { borderColor?: string }).borderColor = color;
  } else {
    dataset.backgroundColor = color;
  }
}

/**
 * Build a dataset for bar or line charts, coloured from the theme.
 * - Line charts include a shaded area under the line.
 */
export function buildDataset(type: 'bar' | 'line', data: number[], color: ChartColor): Dataset {
  const dataset: ColoredDataset =
    type === 'bar'
      ? { data, colorToken: color }
      : { data, colorToken: color, tension: 0.3, fill: true };
  colorDataset(dataset);
  return dataset;
}

/**
 * A flat dashed line at one value, such as "your average", drawn under the data.
 */
export function buildReferenceLine(value: number, length: number, label: string): Dataset {
  const dataset: ColoredDataset = {
    type: 'line',
    label,
    data: Array(length).fill(value),
    colorToken: 'neutral',
    dashed: true,
    borderDash: [6, 6],
    borderWidth: 1.5,
    pointRadius: 0,
    pointHoverRadius: 0,
    fill: false,
  };
  colorDataset(dataset);
  return dataset;
}

/**
 * Utility: compare two arrays for changes.
 */
export function arraysChanged<T>(a: T[], b: T[]): boolean {
  if (a.length !== b.length) return true;
  return a.some((val, i) => val !== b[i]);
}

/**
 * Read a CSS custom property from the root element.
 * Chart.js draws on a <canvas>, which cannot resolve `var(--x)` strings,
 * so theme colors must be passed as concrete values.
 */
function cssVar(name: string, fallback: string): string {
  const value = getComputedStyle(document.documentElement).getPropertyValue(name).trim();
  return value || fallback;
}

/**
 * Current theme colors for chart text and grid lines.
 */
function themeColors(): { text: string; grid: string } {
  return {
    text: cssVar('--color-text', '#1a211e'),
    grid: cssVar('--color-line', '#dfe3e2'),
  };
}

/**
 * Apply the current theme colors to an existing chart's options.
 */
function applyThemeColors(chart: ChartJS): void {
  const { text, grid } = themeColors();
  // Only the parts of the options that carry theme colours
  type Colored = { color?: unknown };
  type Scale = { title?: Colored; ticks?: Colored; grid?: Colored };
  const opts = chart.options as {
    plugins?: { title?: Colored };
    scales?: Record<string, Scale | undefined>;
  };
  if (opts.plugins?.title) opts.plugins.title.color = text;
  for (const axis of ['x', 'y']) {
    const scale = opts.scales?.[axis];
    if (!scale) continue;
    if (scale.title) scale.title.color = text;
    if (scale.ticks) scale.ticks.color = text;
    if (scale.grid) scale.grid.color = grid;
  }
  chart.data.datasets.forEach((dataset) => colorDataset(dataset as ColoredDataset));
  chart.update('none');
}

/**
 * Re-color all live charts when the theme toggles (the `dark` class on <html>).
 * Registered once, at module load.
 */
if (typeof window !== 'undefined') {
  new MutationObserver(() => {
    Object.values(ChartJS.instances).forEach((chart) => applyThemeColors(chart));
  }).observe(document.documentElement, { attributes: true, attributeFilter: ['class'] });
}

/**
 * Build chart options with dynamic labels and title.
 * Unified styling for both Dashboard and Stats views, using the current theme colors.
 */
export function buildOptions(mode: Mode | null, yLabel: string, title: string): ChartOptions {
  const { text, grid } = themeColors();
  return {
    responsive: true,
    maintainAspectRatio: false,
    animation: { duration: 300 },
    plugins: {
      legend: { display: false },
      title: {
        display: true,
        text: title,
        color: text,
        font: { size: 16 },
      },
    },
    scales: {
      x: {
        title: {
          display: true,
          text: mode === 'month' ? 'Month' : mode === 'year' ? 'Year' : 'Period',
          color: text,
        },
        ticks: { color: text },
        grid: { color: grid },
      },
      y: {
        title: { display: true, text: yLabel, color: text },
        ticks: { color: text },
        grid: { color: grid },
      },
    },
  };
}

/**
 * Generic initializer/updater for charts.
 * Works for both DashboardView and StatsView.
 *
 * - Creates a new ChartJS instance if none exists.
 * - Updates labels/data/options if they changed.
 * - Safely re-binds to a different canvas if needed.
 */
export function initOrUpdateChart(
  chart: ChartJS | null,
  canvas: HTMLCanvasElement | null,
  type: ChartType,
  labels: string[],
  data: number[],
  dataset: ChartData<'bar' | 'line'>['datasets'][0],
  options: ChartOptions,
): ChartJS | null {
  if (!canvas) return chart;

  // If chart exists but is bound to a different canvas, destroy before re-creating
  if (chart && chart.canvas !== canvas) {
    chart.destroy();
    chart = null;
  }

  // Create chart if missing
  if (!chart) {
    return markRaw(new ChartJS(canvas, { type, data: { labels, datasets: [dataset] }, options }));
  }

  // Update chart if labels or data changed
  const needUpdate =
    arraysChanged(chart.data.labels as string[], labels) ||
    arraysChanged(chart.data.datasets[0].data as number[], data);

  if (needUpdate) {
    chart.data.labels = labels;
    chart.data.datasets[0].data = data;
    chart.options = options;
    chart.update();
  }

  return chart;
}

/**
 * Compute histogram bins for fuel efficiency values.
 * - Bins are 2 km/L wide for readability.
 * - Returns empty arrays if no valid data.
 */
export function computeEfficiencyHistogramBins(entries: { distance?: number; liters?: number }[]): {
  labels: string[];
  counts: number[];
} {
  if (!entries?.length) return { labels: [], counts: [] };

  const efficiencies = entries
    .filter((e) => e.distance && e.liters)
    .map((e) => e.distance! / e.liters!);

  if (!efficiencies.length) return { labels: [], counts: [] };

  const minEff = Math.floor(Math.min(...efficiencies) / 2) * 2;
  let maxEff = Math.ceil(Math.max(...efficiencies) / 2) * 2;

  if (minEff === maxEff) {
    maxEff = minEff + 2;
  }

  const labels: string[] = [];
  const counts: number[] = [];

  for (let b = minEff; b < maxEff; b += 2) {
    labels.push(`${b}–${b + 2} km/L`);
    counts.push(efficiencies.filter((v) => v >= b && v < b + 2).length);
  }

  // If all bins are zero, avoid rendering an empty chart
  if (counts.every((c) => c === 0)) {
    return { labels: [], counts: [] };
  }

  return { labels, counts };
}

/**
 * Build or update global efficiency histogram chart.
 * - Destroys chart if no data is available.
 * - Uses unified styling via buildOptions.
 */
export function buildGlobalEfficiencyHistogram(
  chart: ChartJS | null,
  canvas: HTMLCanvasElement | null,
  entries: { distance?: number; liters?: number }[],
): ChartJS | null {
  if (!canvas) return chart;

  const { labels, counts } = computeEfficiencyHistogramBins(entries);

  if (!labels.length || !counts.length) {
    if (chart) chart.destroy();
    return null;
  }

  if (!chart) {
    return new ChartJS(canvas, {
      type: 'bar',
      data: { labels, datasets: [buildDataset('bar', counts, 'neutral')] },
      options: buildOptions(null, 'Count', 'Fuel Efficiency Distribution'),
    });
  } else {
    const needUpdate =
      arraysChanged(chart.data.labels as string[], labels) ||
      arraysChanged(chart.data.datasets[0].data as number[], counts);
    if (needUpdate) {
      chart.data.labels = labels;
      chart.data.datasets[0].data = counts;
      chart.update();
    }
    return chart;
  }
}

/**
 * Reset multiple charts safely.
 * - Destroys chart instances without throwing if null.
 */
export function resetCharts(charts: (ChartJS | null)[]) {
  charts.forEach((c) => {
    if (c) c.destroy();
  });
}
