// ui/src/types/fuelEntry.ts
import type { UnitFormat } from '../utils/units';

/**
 * Base model shared across all fuel entry types.
 */
export interface FuelEntryBase {
  /** Date of entry in YYYY-MM-DD format (nullable) */
  date: string | null;
  /** How much went in, in the car's base unit: litres of fuel or kWh */
  amount: number;
  /** Price per base unit (per litre or per kWh) */
  price_per_unit: number;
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
  /** The car this fill-up belongs to */
  vehicle_id: number;
  /** Total cost for this entry */
  total_cost: number;
  /** Efficiency in km per base unit (km/L or km/kWh) */
  km_per_unit: number;
}

/**
 * Aggregated overall statistics across all entries.
 */
export interface OverallStats {
  total_distance: number;
  total_amount: number;
  total_cost: number;
  entry_count: number;
  average_km_per_unit: number;
  average_cost_per_unit: number;
  best_month_efficiency: number;
  best_year_efficiency: number;
}

/**
 * Aggregated statistics for a specific time period (month or year).
 */
export interface TimePeriodStats {
  /** Label for the period (e.g., "2024-07" or "2023") */
  period_label: string;
  total_amount: number;
  total_cost: number;
  total_distance: number;
  count: number;
  average_km_per_unit: number;
  average_cost_per_unit: number;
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
 * They are in the user's units (miles, gallons, price per gallon...); formToInput
 * converts them to the km, base unit (litres or kWh) and price per base unit the API takes.
 */
export interface FuelEntryForm {
  date: string;
  odometer: number | null;
  distance: number | null;
  amount: number | null;
  price_per_unit: number | null;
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
    amount: null,
    price_per_unit: null,
    notes: '',
  };
}

/** Round to a number of decimals, without float noise like 612.5000000001. */
const round = (value: number, decimals: number): number => Number(value.toFixed(decimals));

/**
 * A form filled in from a saved fill-up, for editing it, in the user's units.
 * Values are rounded to what the fields take (odometer to whole units, distance
 * to 0.1, the rest to 0.01): saving unchanged in miles or gallons can move a
 * stored value by that rounding; in km, litres and kWh nothing changes.
 */
export function formFromEntry(entry: FuelEntryBase, u: UnitFormat): FuelEntryForm {
  return {
    date: entry.date ?? '',
    odometer: entry.odometer == null ? null : round(u.distanceValue(entry.odometer), 0),
    distance: round(u.distanceValue(entry.distance), 1),
    amount: round(u.amountValue(entry.amount), 2),
    price_per_unit: round(u.priceValue(entry.price_per_unit), 2),
    notes: entry.notes ?? '',
  };
}

/** An optional number field's value: empty (v-model.number gives '' once cleared) is null. */
function optionalNumber(value: number | null): number | null {
  return value === null || (value as unknown) === '' ? null : Number(value);
}

/**
 * The values to send to the server, converted from the user's units to km,
 * the base unit (litres or kWh) and the price per base unit. An emptied amount or price field counts as 0;
 * an empty odometer or distance is left out (null).
 */
export function formToInput(form: FuelEntryForm, u: UnitFormat): FuelEntryInput {
  const odometer = optionalNumber(form.odometer);
  const distance = optionalNumber(form.distance);
  return {
    date: form.date,
    odometer: odometer === null ? null : round(u.toKm(odometer), 1),
    distance: distance === null ? null : round(u.toKm(distance), 2),
    amount: round(u.toBase(Number(form.amount) || 0), 3),
    price_per_unit: round(u.toPerBase(Number(form.price_per_unit) || 0), 4),
    notes: form.notes,
  };
}
