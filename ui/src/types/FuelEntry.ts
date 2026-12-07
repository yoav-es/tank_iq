// ui/src/types/fuelEntry.ts

/**
 * Base model shared across all fuel entry types.
 */
export interface FuelEntryBase {
  /** Date of entry in YYYY-MM-DD format (nullable) */
  date: string | null;
  /** Liters of fuel filled */
  liters: number;
  /** Price per liter of fuel */
  price_per_liter: number;
  /** Distance driven since last fill */
  distance: number;
  /** Optional notes for the entry */
  notes?: string | null;
  /** Odometer reading at this fill-up in km, when one was given */
  odometer?: number | null;
}

/**
 * Input model used for creating or updating entries.
 * The distance may be left out (null) when an odometer reading is given:
 * the server works it out from the previous reading.
 */
export interface FuelEntryInput extends Omit<FuelEntryBase, 'distance'> {
  distance: number | null;
}

/**
 * Database/output model including calculated fields.
 */
export interface FuelEntryDB extends FuelEntryBase {
  /** Unique identifier */
  id: number;
  /** Total cost for this entry */
  total_cost: number;
  /** Efficiency in km per liter */
  km_per_liter: number;
}

/**
 * Aggregated overall statistics across all entries.
 */
export interface OverallStats {
  total_distance: number;
  total_liters: number;
  total_cost: number;
  entry_count: number;
  average_km_per_liter: number;
  average_cost_per_liter: number;
  best_month_efficiency: number;
  best_year_efficiency: number;
}

/**
 * Aggregated statistics for a specific time period (month or year).
 */
export interface TimePeriodStats {
  /** Label for the period (e.g., "2024-07" or "2023") */
  period_label: string;
  total_liters: number;
  total_cost: number;
  total_distance: number;
  count: number;
  average_km_per_liter: number;
  average_cost_per_liter: number;
}

/**
 * Detailed statistics response model (GET /stats/).
 */
export interface DetailedStats {
  overall_stats: OverallStats;
  monthly_stats: TimePeriodStats[];
  yearly_stats: TimePeriodStats[];
}

/**
 * Bulk import response (POST /entries/bulk).
 * `skipped` lists rows that failed validation, by their position in the request.
 */
export interface BulkImportResult {
  imported: number;
  skipped: { index: number; error: string }[];
}

/**
 * List response model (GET /entries/).
 */
export interface EntryListResponse {
  entries: FuelEntryDB[];
  overall_stats: OverallStats;
}

/**
 * What the fill-up form holds: numbers stay empty (null) until typed, instead of showing 0.
 */
export interface FuelEntryForm {
  date: string;
  odometer: number | null;
  distance: number | null;
  liters: number | null;
  price_per_liter: number | null;
  notes: string;
}

/** Today's date as YYYY-MM-DD, in the user's own time zone. */
export function todayIso(): string {
  const now = new Date();
  const month = String(now.getMonth() + 1).padStart(2, '0');
  const day = String(now.getDate()).padStart(2, '0');
  return `${now.getFullYear()}-${month}-${day}`;
}

/** An empty form for a new fill-up, dated today (it is usually logged at the pump). */
export function blankForm(): FuelEntryForm {
  return {
    date: todayIso(),
    odometer: null,
    distance: null,
    liters: null,
    price_per_liter: null,
    notes: '',
  };
}

/** A form filled in from a saved fill-up, for editing it. */
export function formFromEntry(entry: FuelEntryBase): FuelEntryForm {
  return {
    date: entry.date ?? '',
    odometer: entry.odometer ?? null,
    distance: entry.distance,
    liters: entry.liters,
    price_per_liter: entry.price_per_liter,
    notes: entry.notes ?? '',
  };
}

/** An optional number field's value: empty (v-model.number gives '' once cleared) is null. */
function optionalNumber(value: number | null): number | null {
  return value === null || (value as unknown) === '' ? null : Number(value);
}

/**
 * The values to send to the server. An emptied liters or price field counts
 * as 0; an empty odometer or distance is left out (null).
 */
export function formToInput(form: FuelEntryForm): FuelEntryInput {
  return {
    date: form.date,
    odometer: optionalNumber(form.odometer),
    distance: optionalNumber(form.distance),
    liters: Number(form.liters) || 0,
    price_per_liter: Number(form.price_per_liter) || 0,
    notes: form.notes,
  };
}
