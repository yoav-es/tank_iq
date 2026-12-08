// ui/src/utils/units.ts
// Entries are stored, and sent to and from the API, in kilometres and the
// car's base unit: an `amount` of litres (fuel car) or kWh (electric car), and
// a `price_per_unit`. What the car runs on (its energy type, as in
// app/energy.py) decides which units it can be shown in and what an entry is
// called; the car's chosen units decide how numbers are shown and typed. This
// module converts between the stored and the shown form. No other file does
// unit maths.
//
// Comparisons ("better than your average", best month) are made on the stored
// km per unit, where higher is always better, so they stay right in every
// unit; only the number shown changes. That matters for units where a lower
// number is better (L/100 km, kWh/100 km).
import { formatCurrency, formatNumber } from './format';

export type Energy = 'fuel' | 'electric';
export type DistanceUnit = 'km' | 'mi';
export type AmountUnit = 'L' | 'gal_us' | 'gal_uk' | 'kWh';
export type EfficiencyUnit =
  'km_per_l' | 'l_per_100km' | 'mpg_us' | 'mpg_uk' | 'kwh_per_100km' | 'km_per_kwh' | 'mi_per_kwh';

export interface Units {
  energy: Energy;
  distance: DistanceUnit;
  amount: AmountUnit;
  efficiency: EfficiencyUnit;
  /** ISO 4217 code, e.g. ILS. Only a label: amounts are never converted. */
  currency: string;
}

/** A car before it has loaded, and every account's first car: fuel, km, litres, km/L, shekels. */
export const DEFAULT_UNITS: Units = {
  energy: 'fuel',
  distance: 'km',
  amount: 'L',
  efficiency: 'km_per_l',
  currency: 'ILS',
};

// --- Energy types (the same as app/energy.py) ---

export interface EnergyType {
  key: Energy;
  /** The unit amounts are stored in */
  unit: string;
  /** The most one entry can be, in the base unit (the server checks it too) */
  maxAmount: number;
  /** What one entry is called: "fill-up" or "charge" */
  entryName: string;
  /** What the money goes on: "Spent on fuel", "Spent on charging" */
  spentOn: string;
  /** What efficiency measures: "fuel consumption", "energy use" */
  consumption: string;
  /** A chart's title: "Fuel efficiency", "Efficiency" */
  efficiencyTitle: string;
  /** Units amounts and efficiency can be shown in; the first are the defaults */
  amountUnits: AmountUnit[];
  efficiencyUnits: EfficiencyUnit[];
}

export const ENERGY_TYPES: Record<Energy, EnergyType> = {
  fuel: {
    key: 'fuel',
    unit: 'L',
    maxAmount: 200,
    entryName: 'fill-up',
    spentOn: 'fuel',
    consumption: 'fuel consumption',
    efficiencyTitle: 'Fuel efficiency',
    amountUnits: ['L', 'gal_us', 'gal_uk'],
    efficiencyUnits: ['km_per_l', 'l_per_100km', 'mpg_us', 'mpg_uk'],
  },
  electric: {
    key: 'electric',
    unit: 'kWh',
    maxAmount: 250,
    entryName: 'charge',
    spentOn: 'charging',
    consumption: 'energy use',
    efficiencyTitle: 'Efficiency',
    amountUnits: ['kWh'],
    efficiencyUnits: ['kwh_per_100km', 'km_per_kwh', 'mi_per_kwh'],
  },
};

// --- Conversions (stored form <-> shown form) ---

const KM_PER: Record<DistanceUnit, number> = { km: 1, mi: 1.609344 };
/** How many of the base unit (litres or kWh) one shown unit is */
const BASE_PER: Record<AmountUnit, number> = {
  L: 1,
  gal_us: 3.785411784,
  gal_uk: 4.54609,
  kWh: 1,
};

export const distanceFromKm = (km: number, unit: DistanceUnit): number => km / KM_PER[unit];
export const distanceToKm = (value: number, unit: DistanceUnit): number => value * KM_PER[unit];
export const amountFromBase = (amount: number, unit: AmountUnit): number => amount / BASE_PER[unit];
export const amountToBase = (value: number, unit: AmountUnit): number => value * BASE_PER[unit];
/** A price per base unit as a price per the shown unit (a gallon costs more than a litre). */
export const priceFromPerBase = (price: number, unit: AmountUnit): number => price * BASE_PER[unit];
export const priceToPerBase = (price: number, unit: AmountUnit): number => price / BASE_PER[unit];

/** Efficiency in the chosen unit, from km per base unit. 0 (no data) stays 0. */
export function efficiencyFromKmPerUnit(kmPerUnit: number, unit: EfficiencyUnit): number {
  if (!kmPerUnit) return 0;
  switch (unit) {
    case 'km_per_l':
    case 'km_per_kwh':
      return kmPerUnit;
    case 'l_per_100km':
    case 'kwh_per_100km':
      return 100 / kmPerUnit;
    case 'mpg_us':
      return (kmPerUnit * BASE_PER.gal_us) / KM_PER.mi;
    case 'mpg_uk':
      return (kmPerUnit * BASE_PER.gal_uk) / KM_PER.mi;
    case 'mi_per_kwh':
      return kmPerUnit / KM_PER.mi;
  }
}

/** True when a higher number means less energy used (km/L, mpg); false for L/100 km. */
export const higherIsBetter = (unit: EfficiencyUnit): boolean =>
  unit !== 'l_per_100km' && unit !== 'kwh_per_100km';

// --- Names ---

const DISTANCE_LABEL: Record<DistanceUnit, string> = { km: 'km', mi: 'mi' };
const AMOUNT_LABEL: Record<AmountUnit, string> = {
  L: 'L',
  gal_us: 'gal',
  gal_uk: 'gal',
  kWh: 'kWh',
};
/** Column and field names */
const AMOUNT_NAME: Record<AmountUnit, string> = {
  L: 'Liters',
  gal_us: 'Gallons',
  gal_uk: 'Gallons',
  kWh: 'kWh',
};
/** "Price per liter" */
const AMOUNT_SINGULAR: Record<AmountUnit, string> = {
  L: 'liter',
  gal_us: 'gallon',
  gal_uk: 'gallon',
  kWh: 'kWh',
};
const EFFICIENCY_LABEL: Record<EfficiencyUnit, string> = {
  km_per_l: 'km/L',
  l_per_100km: 'L/100 km',
  mpg_us: 'mpg',
  mpg_uk: 'mpg',
  kwh_per_100km: 'kWh/100 km',
  km_per_kwh: 'km/kWh',
  mi_per_kwh: 'mi/kWh',
};
/** Width of one bar in the "How efficient your fill-ups were" chart. */
const HISTOGRAM_STEP: Record<EfficiencyUnit, number> = {
  km_per_l: 2,
  l_per_100km: 1,
  mpg_us: 5,
  mpg_uk: 5,
  kwh_per_100km: 2,
  km_per_kwh: 1,
  mi_per_kwh: 0.5,
};

/** Choices for the car settings form. */
export const ENERGY_OPTIONS: { value: Energy; label: string }[] = [
  { value: 'fuel', label: 'Petrol or diesel' },
  { value: 'electric', label: 'Electric' },
];
export const DISTANCE_OPTIONS: { value: DistanceUnit; label: string }[] = [
  { value: 'km', label: 'Kilometres (km)' },
  { value: 'mi', label: 'Miles (mi)' },
];
export const AMOUNT_OPTIONS: { value: AmountUnit; label: string }[] = [
  { value: 'L', label: 'Liters (L)' },
  { value: 'gal_us', label: 'US gallons (gal)' },
  { value: 'gal_uk', label: 'UK gallons (gal)' },
  { value: 'kWh', label: 'Kilowatt-hours (kWh)' },
];
export const EFFICIENCY_OPTIONS: { value: EfficiencyUnit; label: string }[] = [
  { value: 'km_per_l', label: 'Kilometres per liter (km/L)' },
  { value: 'l_per_100km', label: 'Liters per 100 km (L/100 km), lower is better' },
  { value: 'mpg_us', label: 'Miles per US gallon (mpg)' },
  { value: 'mpg_uk', label: 'Miles per UK gallon (mpg)' },
  { value: 'kwh_per_100km', label: 'kWh per 100 km (kWh/100 km), lower is better' },
  { value: 'km_per_kwh', label: 'Kilometres per kWh (km/kWh)' },
  { value: 'mi_per_kwh', label: 'Miles per kWh (mi/kWh)' },
];

/** The amount and efficiency choices that suit a kind of car. */
export function optionsFor(energy: Energy) {
  const kind = ENERGY_TYPES[energy];
  return {
    amount: AMOUNT_OPTIONS.filter((o) => kind.amountUnits.includes(o.value)),
    efficiency: EFFICIENCY_OPTIONS.filter((o) => kind.efficiencyUnits.includes(o.value)),
  };
}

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

const capitalize = (text: string): string => text.charAt(0).toUpperCase() + text.slice(1);

/**
 * Everything the pages need to show and take numbers in the car's units:
 * labels, values as numbers (for charts), values as text, and the way back
 * to the stored form. Built once per change of car or units (see useUnits).
 */
export function unitFormat(units: Units) {
  const kind = ENERGY_TYPES[units.energy];
  const label = {
    distance: DISTANCE_LABEL[units.distance],
    amount: AMOUNT_LABEL[units.amount],
    amountName: AMOUNT_NAME[units.amount],
    amountSingular: AMOUNT_SINGULAR[units.amount],
    efficiency: EFFICIENCY_LABEL[units.efficiency],
    currency: currencySymbol(units.currency),
    /** "fill-up" or "charge", and with a capital: "Fill-up" */
    entry: kind.entryName,
    Entry: capitalize(kind.entryName),
    /** "fuel" or "charging": "Spent on fuel" */
    spentOn: kind.spentOn,
    /** "fuel consumption" or "energy use" */
    consumption: kind.consumption,
    /** "Fuel efficiency" or "Efficiency" */
    efficiencyTitle: kind.efficiencyTitle,
  };

  return {
    units,
    energy: kind,
    label,
    higherIsBetter: higherIsBetter(units.efficiency),
    histogramStep: HISTOGRAM_STEP[units.efficiency],

    // Numbers in the car's units (charts, maths on what is shown)
    distanceValue: (km: number) => distanceFromKm(km, units.distance),
    amountValue: (base: number) => amountFromBase(base, units.amount),
    priceValue: (perBase: number) => priceFromPerBase(perBase, units.amount),
    efficiencyValue: (kmPerUnit: number) => efficiencyFromKmPerUnit(kmPerUnit, units.efficiency),

    // Text: "478 mi", "10.88 gal", "42.00 kWh", "$3.45", "$1,234", "34.6 mpg"
    distance(km?: number | null, decimals = 0): string {
      if (missing(km)) return '';
      return `${formatNumber(distanceFromKm(km, units.distance), decimals)} ${label.distance}`;
    },
    amount(base?: number | null, decimals = 2): string {
      if (missing(base)) return '';
      const value = amountFromBase(base, units.amount);
      return `${formatNumber(value, decimals, decimals)} ${label.amount}`;
    },
    price(perBase?: number | null): string {
      if (missing(perBase)) return '';
      return formatCurrency(priceFromPerBase(perBase, units.amount), units.currency);
    },
    money(amount?: number | null, decimals = 2): string {
      return formatCurrency(amount, units.currency, undefined, decimals);
    },
    efficiency(kmPerUnit?: number | null, decimals = 1): string {
      if (missing(kmPerUnit)) return '';
      const value = efficiencyFromKmPerUnit(kmPerUnit, units.efficiency);
      return `${formatNumber(value, decimals, decimals)} ${label.efficiency}`;
    },

    // Back to the stored form (what the user typed -> what the API takes)
    toKm: (value: number) => distanceToKm(value, units.distance),
    toBase: (value: number) => amountToBase(value, units.amount),
    toPerBase: (value: number) => priceToPerBase(value, units.amount),
  };
}

export type UnitFormat = ReturnType<typeof unitFormat>;
