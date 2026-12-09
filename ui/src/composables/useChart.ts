// ui/src/composables/useChart.ts
import type { UnitFormat } from '../utils/units';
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
  average_km_per_unit?: number; // efficiency
  average_cost_per_unit?: number; // price per unit (litre or kWh)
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
      ? { data, colorToken: color, maxBarThickness: 56 }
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
    order: -1, // drawn over bars, not hidden behind them
  };
  colorDataset(dataset);
  return dataset;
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
 * Chart options in the app's style, from the current theme: no title inside the chart
 * (the card around it has a heading), no legend (the card shows one where needed),
 * a labelled value axis, and a short draw-in animation.
 */
export function chartOptions(yLabel: string): ChartOptions {
  const { text, grid } = themeColors();
  return {
    responsive: true,
    maintainAspectRatio: false,
    animation: { duration: 900, easing: 'easeOutCubic' },
    plugins: {
      legend: { display: false },
      title: { display: false, color: text },
    },
    scales: {
      x: { ticks: { color: text }, grid: { color: grid } },
      y: {
        title: { display: true, text: yLabel, color: text },
        ticks: { color: text },
        grid: { color: grid },
      },
    },
  };
}

/**
 * Draw a chart on a canvas, replacing the one drawn there before (if any).
 * Returns the new chart, or null when there is nothing to draw.
 */
export function drawChart(
  previous: ChartJS | null,
  canvas: HTMLCanvasElement | null,
  type: ChartType,
  labels: string[],
  datasets: ChartData<'bar' | 'line'>['datasets'],
  options: ChartOptions,
): ChartJS | null {
  previous?.destroy();
  if (!canvas || !labels.length) return null;
  return markRaw(new ChartJS(canvas, { type, data: { labels, datasets }, options }));
}

/**
 * Compute histogram bins for fuel efficiency values, in the user's unit.
 * - Bins are u.histogramStep wide (2 km/L, 1 L/100 km, 5 mpg) for readability.
 * - Returns empty arrays if no valid data.
 */
export function computeEfficiencyHistogramBins(
  entries: { distance?: number; amount?: number }[],
  u: UnitFormat,
): {
  labels: string[];
  counts: number[];
} {
  if (!entries?.length) return { labels: [], counts: [] };

  const step = u.histogramStep;
  const efficiencies = entries
    .filter((e) => e.distance && e.amount)
    .map((e) => u.efficiencyValue(e.distance! / e.amount!));

  if (!efficiencies.length) return { labels: [], counts: [] };

  const minEff = Math.floor(Math.min(...efficiencies) / step) * step;
  let maxEff = Math.ceil(Math.max(...efficiencies) / step) * step;

  if (minEff === maxEff) {
    maxEff = minEff + step;
  }

  const labels: string[] = [];
  const counts: number[] = [];

  for (let b = minEff; b < maxEff; b += step) {
    labels.push(`${b}–${b + step} ${u.label.efficiency}`);
    counts.push(efficiencies.filter((v) => v >= b && v < b + step).length);
  }

  // If all bins are zero, avoid rendering an empty chart
  if (counts.every((c) => c === 0)) {
    return { labels: [], counts: [] };
  }

  return { labels, counts };
}
