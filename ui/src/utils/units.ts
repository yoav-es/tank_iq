// ui/src/utils/units.ts
// Entries are stored, and sent to and from the API, in kilometres, litres and
// price per litre. The user's vehicle chooses how they are shown and typed:
// this module converts between the two. No other file does unit maths.
//
// Comparisons ("better than your average", best month) are made on the stored
// km/L, so they stay right in every unit; only the number shown changes. That
// matters for units where a lower number is better (L/100 km, and later
// kWh/100 km for electric cars).
import { formatCurrency, formatNumber } from './format';

export type DistanceUnit = 'km' | 'mi';
export type VolumeUnit = 'L' | 'gal_us' | 'gal_uk';
export type EfficiencyUnit = 'km_per_l' | 'l_per_100km' | 'mpg_us' | 'mpg_uk';

export interface Units {
  distance: DistanceUnit;
  volume: VolumeUnit;
  efficiency: EfficiencyUnit;
  /** ISO 4217 code, e.g. ILS. Only a label: amounts are never converted. */
  currency: string;
}

/** How the app showed everything before vehicles existed (and still does by default). */
export const DEFAULT_UNITS: Units = {
  distance: 'km',
  volume: 'L',
  efficiency: 'km_per_l',
  currency: 'ILS',
};

const KM_PER: Record<DistanceUnit, number> = { km: 1, mi: 1.609344 };
const LITERS_PER: Record<VolumeUnit, number> = { L: 1, gal_us: 3.785411784, gal_uk: 4.54609 };

// --- Conversions (stored form <-> shown form) ---

export const distanceFromKm = (km: number, unit: DistanceUnit): number => km / KM_PER[unit];
export const distanceToKm = (value: number, unit: DistanceUnit): number => value * KM_PER[unit];
export const volumeFromLiters = (liters: number, unit: VolumeUnit): number =>
  liters / LITERS_PER[unit];
export const volumeToLiters = (value: number, unit: VolumeUnit): number => value * LITERS_PER[unit];
/** A price per litre as a price per the chosen volume unit (a gallon costs more than a litre). */
export const priceFromPerLiter = (price: number, unit: VolumeUnit): number =>
  price * LITERS_PER[unit];
export const priceToPerLiter = (price: number, unit: VolumeUnit): number =>
  price / LITERS_PER[unit];

/** Fuel efficiency in the chosen unit, from km per litre. 0 (no data) stays 0. */
export function efficiencyFromKmPerLiter(kmPerLiter: number, unit: EfficiencyUnit): number {
  if (!kmPerLiter) return 0;
  switch (unit) {
    case 'km_per_l':
      return kmPerLiter;
    case 'l_per_100km':
      return 100 / kmPerLiter;
    case 'mpg_us':
      return (kmPerLiter * LITERS_PER.gal_us) / KM_PER.mi;
    case 'mpg_uk':
      return (kmPerLiter * LITERS_PER.gal_uk) / KM_PER.mi;
  }
}

/** True when a higher number means less fuel used (km/L, mpg); false for L/100 km. */
export const higherIsBetter = (unit: EfficiencyUnit): boolean => unit !== 'l_per_100km';

// --- Names ---

const DISTANCE_LABEL: Record<DistanceUnit, string> = { km: 'km', mi: 'mi' };
const VOLUME_LABEL: Record<VolumeUnit, string> = { L: 'L', gal_us: 'gal', gal_uk: 'gal' };
const VOLUME_NAME: Record<VolumeUnit, string> = {
  L: 'Liters',
  gal_us: 'Gallons',
  gal_uk: 'Gallons',
};
const VOLUME_SINGULAR: Record<VolumeUnit, string> = {
  L: 'liter',
  gal_us: 'gallon',
  gal_uk: 'gallon',
};
const EFFICIENCY_LABEL: Record<EfficiencyUnit, string> = {
  km_per_l: 'km/L',
  l_per_100km: 'L/100 km',
  mpg_us: 'mpg',
  mpg_uk: 'mpg',
};
/** Width of one bar in the "How efficient your fill-ups were" chart. */
const HISTOGRAM_STEP: Record<EfficiencyUnit, number> = {
  km_per_l: 2,
  l_per_100km: 1,
  mpg_us: 5,
  mpg_uk: 5,
};

/** Choices for the vehicle settings form. */
export const DISTANCE_OPTIONS: { value: DistanceUnit; label: string }[] = [
  { value: 'km', label: 'Kilometres (km)' },
  { value: 'mi', label: 'Miles (mi)' },
];
export const VOLUME_OPTIONS: { value: VolumeUnit; label: string }[] = [
  { value: 'L', label: 'Liters (L)' },
  { value: 'gal_us', label: 'US gallons (gal)' },
  { value: 'gal_uk', label: 'UK gallons (gal)' },
];
export const EFFICIENCY_OPTIONS: { value: EfficiencyUnit; label: string }[] = [
  { value: 'km_per_l', label: 'Kilometres per liter (km/L)' },
  { value: 'l_per_100km', label: 'Liters per 100 km (L/100 km), lower is better' },
  { value: 'mpg_us', label: 'Miles per US gallon (mpg)' },
  { value: 'mpg_uk', label: 'Miles per UK gallon (mpg)' },
];
export const CURRENCY_CODES = [
  'ILS',
  'USD',
  'EUR',
  'GBP',
  'CAD',
  'AUD',
  'NZD',
  'CHF',
  'SEK',
  'NOK',
  'DKK',
  'PLN',
  'CZK',
  'HUF',
  'RON',
  'TRY',
  'AED',
  'INR',
  'JPY',
  'KRW',
  'CNY',
  'SGD',
  'ZAR',
  'BRL',
  'MXN',
];

/** A currency's symbol as shown: "₪", "$", "€" (the code when it has none). */
export function currencySymbol(code: string): string {
  const parts = new Intl.NumberFormat('en-GB', {
    style: 'currency',
    currency: code,
    currencyDisplay: 'narrowSymbol',
  }).formatToParts(0);
  return parts.find((part) => part.type === 'currency')?.value ?? code;
}

/** A currency's name and symbol, e.g. "Israeli New Shekel (₪)". */
export function currencyLabel(code: string): string {
  const name = new Intl.DisplayNames(['en'], { type: 'currency' }).of(code) ?? code;
  const symbol = currencySymbol(code);
  return symbol === code ? `${name} (${code})` : `${name} (${symbol})`;
}

const missing = (value?: number | null): value is null | undefined =>
  value === null || value === undefined || isNaN(value);

/**
 * Everything the pages need to show and take numbers in the user's units:
 * labels, values as numbers (for charts), values as text, and the way back
 * to the stored form. Built once per change of units (see useUnits).
 */
export function unitFormat(units: Units) {
  const label = {
    distance: DISTANCE_LABEL[units.distance],
    volume: VOLUME_LABEL[units.volume],
    volumeName: VOLUME_NAME[units.volume],
    volumeSingular: VOLUME_SINGULAR[units.volume],
    efficiency: EFFICIENCY_LABEL[units.efficiency],
    currency: currencySymbol(units.currency),
  };

  return {
    units,
    label,
    higherIsBetter: higherIsBetter(units.efficiency),
    histogramStep: HISTOGRAM_STEP[units.efficiency],

    // Numbers in the user's units (charts, maths on what is shown)
    distanceValue: (km: number) => distanceFromKm(km, units.distance),
    volumeValue: (liters: number) => volumeFromLiters(liters, units.volume),
    priceValue: (perLiter: number) => priceFromPerLiter(perLiter, units.volume),
    efficiencyValue: (kmPerLiter: number) => efficiencyFromKmPerLiter(kmPerLiter, units.efficiency),

    // Text: "478 mi", "10.88 gal", "$3.45", "$1,234", "34.6 mpg"
    distance(km?: number | null, decimals = 0): string {
      if (missing(km)) return '';
      return `${formatNumber(distanceFromKm(km, units.distance), decimals)} ${label.distance}`;
    },
    volume(liters?: number | null, decimals = 2): string {
      if (missing(liters)) return '';
      const value = volumeFromLiters(liters, units.volume);
      return `${formatNumber(value, decimals, decimals)} ${label.volume}`;
    },
    price(perLiter?: number | null): string {
      if (missing(perLiter)) return '';
      return formatCurrency(priceFromPerLiter(perLiter, units.volume), units.currency);
    },
    money(amount?: number | null, decimals = 2): string {
      return formatCurrency(amount, units.currency, undefined, decimals);
    },
    efficiency(kmPerLiter?: number | null, decimals = 1): string {
      if (missing(kmPerLiter)) return '';
      const value = efficiencyFromKmPerLiter(kmPerLiter, units.efficiency);
      return `${formatNumber(value, decimals, decimals)} ${label.efficiency}`;
    },

    // Back to the stored form (what the user typed -> what the API takes)
    toKm: (value: number) => distanceToKm(value, units.distance),
    toLiters: (value: number) => volumeToLiters(value, units.volume),
    toPerLiter: (value: number) => priceToPerLiter(value, units.volume),
  };
}

export type UnitFormat = ReturnType<typeof unitFormat>;
