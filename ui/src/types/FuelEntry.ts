// ui/src/types/FuelEntry.ts
import type { UnitFormat } from '../utils/units';
import type { components } from './api';

// The API's own types, generated from the backend's OpenAPI description
// (src/types/api.ts, `npm run generate:api`): they cannot drift from the
// Python models, because CI fails when the generated file is out of date.
type Schemas = components['schemas'];

/**
 * A new or changed entry, as sent to the API. Amounts are in the car's base
 * unit (litres or kWh). The distance may be left out (null) when an odometer
 * reading is given: the server works it out from the previous reading.
 */
export type FuelEntryInput = Omit<Schemas['FuelEntryCreate'], 'amount' | 'price_per_unit'> & {
  // The API also takes these as text (they are exact decimals there); the app sends numbers
  amount: number;
  price_per_unit: number;
};

/** A stored entry, with its calculated total cost and km per unit (km/L or km/kWh). */
export type FuelEntryDB = Schemas['FuelEntryDB'];

/** Totals and averages over all of a car's entries. */
export type OverallStats = Schemas['OverallStats'];

/** Totals and averages for one month ("2024-07") or year ("2023"). */
export type TimePeriodStats = Schemas['TimePeriodStats'];

/** GET /stats/: overall, monthly and yearly statistics. */
export type DetailedStats = Schemas['DetailedStats'];

/** POST /entries/bulk: how many rows were imported, and why the others were skipped. */
export type BulkImportResult = Schemas['BulkImportResult'];

/** GET /entries/: a car's entries, newest first, with its overall statistics. */
export type EntryListResponse = Schemas['EntryList'];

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
export function formFromEntry(
  entry: Pick<
    FuelEntryDB,
    'date' | 'odometer' | 'distance' | 'amount' | 'price_per_unit' | 'notes'
  >,
  u: UnitFormat,
): FuelEntryForm {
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
