// ui/src/composables/useStats.ts
import { computed, Ref } from 'vue';
import type { DetailedStats, FuelEntryDB } from '../types/FuelEntry';
import { useFuelStore } from '../stores/fuelStore';
import { formatCurrency } from '../utils/format';

/**
 * Provide insight into fuel efficiency compared to average.
 *
 * Efficiency is in km/L, so a HIGHER value means LOWER fuel consumption.
 *
 * @param value - Current efficiency value (km/L)
 * @param avg - Average efficiency value (km/L)
 * @returns Textual insight string
 */
export function efficiencyInsight(value: number, avg: number): string {
  if (value > avg * 1.1) return 'fuel consumption was lower than usual';
  if (value < avg * 0.9) return 'fuel consumption was higher than usual';
  return 'fuel consumption was close to average';
}

/**
 * Provide insight into driving distance compared to average.
 *
 * @param distance - Current distance value
 * @param avg - Average distance value
 * @returns Textual insight string
 */
export function distanceInsight(distance: number, avg: number): string {
  if (distance > avg * 1.1) return 'you drove a lot more than usual';
  if (distance < avg * 0.9) return 'you drove less than you normally do';
  return 'your driving distance was typical';
}

/**
 * A period label for reading: "2025" stays as is, "2025-11" becomes
 * "November 2025".
 */
export function formatPeriod(label: string): string {
  const [year, month] = label.split('-').map(Number);
  if (!month) return label;
  return new Date(year, month - 1).toLocaleDateString('en-GB', { month: 'long', year: 'numeric' });
}

/** A distance for reading, e.g. 15,347. */
const formatDistance = (km: number): string => Math.round(km).toLocaleString('en-GB');

/**
 * One sentence comparing a period with the average period it is measured
 * against, e.g. "Your efficiency was higher than in an average year, and you
 * spent less."
 */
function compareWithAverage(moreEfficient: boolean, spentMore: boolean, average: string): string {
  return (
    `Your efficiency was ${moreEfficient ? 'higher' : 'lower'} than in ${average}, ` +
    `and you spent ${spentMore ? 'more' : 'less'}.`
  );
}

/**
 * Build summary block for yearly or monthly view.
 *
 * @param viewMode - Reactive mode ('yearly' or 'monthly')
 * @param selectedYearRow - Reactive selected yearly stats row
 * @param selectedMonthRow - Reactive selected monthly stats row
 * @param currencyCode - Reactive currency code for formatting
 *
 * @returns summaryBlock - Computed summary object or null
 */
export function useSummaryBlock(
  viewMode: Ref<'yearly' | 'monthly'>,
  selectedYearRow: Ref<DetailedStats['yearly_stats'][0] | null>,
  selectedMonthRow: Ref<DetailedStats['monthly_stats'][0] | null>,
  currencyCode: Ref<string>,
) {
  const store = useFuelStore();
  const detailedStats = computed<DetailedStats | null>(() => store.detailedStats ?? null);

  const summaryBlock = computed(() => {
    const ds = detailedStats.value;
    if (!ds) return null;

    // Yearly summary
    if (viewMode.value === 'yearly' && selectedYearRow.value) {
      const row = selectedYearRow.value;
      const avgAllYears =
        ds.yearly_stats.reduce((s, y) => s + y.average_km_per_liter, 0) / ds.yearly_stats.length;
      const avgAllCost =
        ds.yearly_stats.reduce((s, y) => s + y.total_cost, 0) / ds.yearly_stats.length;

      return {
        period: formatPeriod(row.period_label),
        totalDistance: formatDistance(row.total_distance),
        averageEfficiency: row.average_km_per_liter.toFixed(2),
        totalCost: formatCurrency(row.total_cost, currencyCode.value),
        comparison: compareWithAverage(
          row.average_km_per_liter >= avgAllYears,
          row.total_cost >= avgAllCost,
          'an average year',
        ),
      };
    }

    // Monthly summary
    if (viewMode.value === 'monthly' && selectedMonthRow.value) {
      const row = selectedMonthRow.value;
      const yearKey = row.period_label.slice(0, 4);
      const monthsSameYear = ds.monthly_stats.filter((m) => m.period_label.startsWith(yearKey));
      const avgYearEff = monthsSameYear.length
        ? monthsSameYear.reduce((s, m) => s + m.average_km_per_liter, 0) / monthsSameYear.length
        : row.average_km_per_liter;
      const avgYearCost = monthsSameYear.length
        ? monthsSameYear.reduce((s, m) => s + m.total_cost, 0) / monthsSameYear.length
        : row.total_cost;

      return {
        period: formatPeriod(row.period_label),
        totalDistance: formatDistance(row.total_distance ?? 0),
        averageEfficiency: row.average_km_per_liter.toFixed(2),
        totalCost: formatCurrency(row.total_cost, currencyCode.value),
        comparison: compareWithAverage(
          row.average_km_per_liter >= avgYearEff,
          row.total_cost >= avgYearCost,
          `an average month of ${yearKey}`,
        ),
      };
    }

    return null;
  });

  return { summaryBlock };
}

/**
 * Build yearly and monthly labels from detailed stats.
 *
 * @param detailedStats - Reactive DetailedStats object
 * @returns yearlyLabels and monthlyLabels as computed arrays
 */
export function usePeriodLabels(detailedStats: Ref<DetailedStats | null>) {
  const yearlyLabels = computed(
    () => detailedStats.value?.yearly_stats.map((y) => y.period_label).reverse() ?? [],
  );
  const monthlyLabels = computed(
    () => detailedStats.value?.monthly_stats.map((m) => m.period_label).reverse() ?? [],
  );
  return { yearlyLabels, monthlyLabels };
}

/**
 * Get entries for a given month key.
 *
 * @param entries - Array of FuelEntryDB items
 * @param monthKey - Month key string (e.g. "2025-11")
 * @returns Filtered and reversed entries for that month
 */
export function getEntriesForMonth(entries: FuelEntryDB[], monthKey: string): FuelEntryDB[] {
  return entries.filter((e) => e.date?.startsWith(monthKey)).reverse();
}
