// ui/src/composables/useStats.ts
import { computed, Ref } from 'vue';
import type { DetailedStats } from '../types/FuelEntry';
import { useFuelStore } from '../stores/fuelStore';
import type { UnitFormat } from '../utils/units';

/**
 * Provide insight into efficiency compared to average.
 *
 * Always given in km/L (the stored form, whatever the user's units), so a
 * HIGHER value means LOWER consumption (km/L, or km/kWh for an electric car).
 *
 * @param value - Current efficiency value (km per base unit)
 * @param avg - Average efficiency value (km per base unit)
 * @param consumption - What is consumed: "fuel consumption" or "energy use"
 * @returns Textual insight string
 */
export function efficiencyInsight(
  value: number,
  avg: number,
  consumption = 'fuel consumption',
): string {
  if (value > avg * 1.1) return `${consumption} was lower than usual`;
  if (value < avg * 0.9) return `${consumption} was higher than usual`;
  return `${consumption} was close to average`;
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

/**
 * One sentence comparing a period with the average period it is measured
 * against, e.g. "Your efficiency was slightly higher than in an average year,
 * and you spent less." Within 10% counts as "slightly", the same margin the
 * insights use for "close to average".
 */
function compareWithAverage(efficiencyRatio: number, spentMore: boolean, average: string): string {
  const direction = efficiencyRatio >= 1 ? 'higher' : 'lower';
  const slightly = Math.abs(efficiencyRatio - 1) <= 0.1 ? 'slightly ' : '';
  return (
    `Your efficiency was ${slightly}${direction} than in ${average}, ` +
    `and you spent ${spentMore ? 'more' : 'less'}.`
  );
}

/**
 * Build summary block for yearly or monthly view.
 *
 * @param viewMode - Reactive mode ('yearly' or 'monthly')
 * @param selectedYearRow - Reactive selected yearly stats row
 * @param selectedMonthRow - Reactive selected monthly stats row
 * @param units - The user's units, for the numbers in the sentence
 *
 * @returns summaryBlock - Computed summary object or null
 */
export function useSummaryBlock(
  viewMode: Ref<'yearly' | 'monthly'>,
  selectedYearRow: Ref<DetailedStats['yearly_stats'][0] | null>,
  selectedMonthRow: Ref<DetailedStats['monthly_stats'][0] | null>,
  units: Ref<UnitFormat>,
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
        ds.yearly_stats.reduce((s, y) => s + y.average_km_per_unit, 0) / ds.yearly_stats.length;
      const avgAllCost =
        ds.yearly_stats.reduce((s, y) => s + y.total_cost, 0) / ds.yearly_stats.length;

      return {
        period: formatPeriod(row.period_label),
        totalDistance: units.value.distance(row.total_distance),
        averageEfficiency: units.value.efficiency(row.average_km_per_unit, 2),
        totalCost: units.value.money(row.total_cost),
        comparison: compareWithAverage(
          row.average_km_per_unit / avgAllYears,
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
        ? monthsSameYear.reduce((s, m) => s + m.average_km_per_unit, 0) / monthsSameYear.length
        : row.average_km_per_unit;
      const avgYearCost = monthsSameYear.length
        ? monthsSameYear.reduce((s, m) => s + m.total_cost, 0) / monthsSameYear.length
        : row.total_cost;

      return {
        period: formatPeriod(row.period_label),
        totalDistance: units.value.distance(row.total_distance ?? 0),
        averageEfficiency: units.value.efficiency(row.average_km_per_unit, 2),
        totalCost: units.value.money(row.total_cost),
        comparison: compareWithAverage(
          row.average_km_per_unit / avgYearEff,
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
