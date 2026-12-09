// ui/src/utils/scan.ts
//
// What a scan fills in: the numbers read from photos, in the car's units, and
// the fields that could not be read. A number the reader is not sure of is
// left empty to be typed, never filled in as a guess: a wrong number that
// looks filled in is easy to save without noticing.

import type { FuelEntryForm } from '../types/FuelEntry';
import type { ScanResult } from '../types/Scan';
import type { UnitFormat } from './units';

/** The form fields a scan can fill in. */
export type ScannedField = 'distance' | 'amount' | 'price_per_unit';

/** What one photo gave: values for the form, and the fields it should have given but did not. */
export interface ScanFill {
  values: Partial<Pick<FuelEntryForm, ScannedField>>;
  unread: ScannedField[];
}

/** Round to a number of decimals, without float noise like 7.5200000001. */
const round = (value: number, decimals: number): number => Number(value.toFixed(decimals));

/** The value of a field the reader is sure of, or null. */
function sureValue(field: ScanResult['amount']): number | null {
  return field?.sure && field.value != null ? field.value : null;
}

/**
 * The form values from a photo of a receipt or a pump's screen: the amount and
 * the price per unit, in the car's units, rounded as the form takes them.
 *
 * A pump screen often gives the amount and the total but not the price; the
 * price is then the total divided by the amount, which, rounded to the
 * form's 2 decimals, is the price the pump showed.
 */
export function fuelFromScan(result: ScanResult, u: UnitFormat): ScanFill {
  const litres = sureValue(result.amount);
  const total = sureValue(result.total);
  let pricePerLitre = sureValue(result.price_per_unit);
  if (pricePerLitre === null && litres && total !== null) pricePerLitre = total / litres;

  const fill: ScanFill = { values: {}, unread: [] };
  if (litres !== null) fill.values.amount = round(u.amountValue(litres), 2);
  else fill.unread.push('amount');
  if (pricePerLitre !== null) fill.values.price_per_unit = round(u.priceValue(pricePerLitre), 2);
  else fill.unread.push('price_per_unit');
  return fill;
}

/** The form value from a photo of the trip meter: the distance, in the car's units. */
export function distanceFromScan(result: ScanResult, u: UnitFormat): ScanFill {
  const km = sureValue(result.distance);
  return km === null
    ? { values: {}, unread: ['distance'] }
    : { values: { distance: round(u.distanceValue(km), 1) }, unread: [] };
}

/** Both steps together: one photo's values and unread fields after the other's. */
export function combine(...fills: ScanFill[]): ScanFill {
  return {
    values: Object.assign({}, ...fills.map((fill) => fill.values)),
    unread: fills.flatMap((fill) => fill.unread),
  };
}
