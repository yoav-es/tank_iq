// What a scan fills in (utils/scan.ts): only sure numbers, in the car's units.
import { describe, expect, it } from 'vitest';
import type { ScanResult } from '../types/Scan';
import { combine, distanceFromScan, fuelFromScan } from './scan';
import { DEFAULT_UNITS, unitFormat } from './units';

const km = unitFormat(DEFAULT_UNITS);
const miles = unitFormat({ ...DEFAULT_UNITS, distance: 'mi', amount: 'gal_us', currency: 'USD' });

const sure = (value: number) => ({ value, sure: true });
const unsure = (value: number | null) => ({ value, sure: false });

const receipt = (fields: Partial<ScanResult>): ScanResult => ({ kind: 'receipt', ...fields });

describe('fuelFromScan', () => {
  it('fills in a receipt that was read', () => {
    const scan = receipt({ amount: sure(39.23), price_per_unit: sure(7.7), total: sure(302.07) });
    expect(fuelFromScan(scan, km)).toEqual({
      values: { amount: 39.23, price_per_unit: 7.7 },
      unread: [],
    });
  });

  it('rounds to what the form takes', () => {
    // A pump's price row has 3 decimals; the form takes 2
    const scan = receipt({
      amount: sure(28.504),
      price_per_unit: sure(6.039),
      total: sure(172.14),
    });
    expect(fuelFromScan(scan, km).values).toEqual({ amount: 28.5, price_per_unit: 6.04 });
  });

  it('works out the price from a pump screen without a price row', () => {
    // 318.86 / 42.401 = 7.5201...: the 7.52 the pump showed
    const scan = receipt({
      kind: 'pump',
      amount: sure(42.401),
      total: sure(318.86),
      price_per_unit: unsure(null),
    });
    expect(fuelFromScan(scan, km)).toEqual({
      values: { amount: 42.4, price_per_unit: 7.52 },
      unread: [],
    });
  });

  it('leaves out every number it is not sure of', () => {
    const scan = receipt({
      amount: unsure(39.23),
      price_per_unit: unsure(7.7),
      total: unsure(302.07),
    });
    expect(fuelFromScan(scan, km)).toEqual({ values: {}, unread: ['amount', 'price_per_unit'] });
  });

  it('does not work out a price from an amount it is not sure of', () => {
    const scan = receipt({ kind: 'pump', amount: unsure(42.401), total: sure(318.86) });
    expect(fuelFromScan(scan, km).unread).toEqual(['amount', 'price_per_unit']);
  });

  it('gives gallons and the price per gallon for a car shown in them', () => {
    // 37.854 L = 10 US gallons; 2 a litre = 7.57 a gallon
    const scan = receipt({ amount: sure(37.854), price_per_unit: sure(2), total: sure(75.71) });
    expect(fuelFromScan(scan, miles).values).toEqual({ amount: 10, price_per_unit: 7.57 });
  });
});

describe('distanceFromScan', () => {
  it('fills in the trip', () => {
    expect(distanceFromScan({ kind: 'trip', distance: sure(722.9) }, km)).toEqual({
      values: { distance: 722.9 },
      unread: [],
    });
  });

  it('gives miles for a car shown in miles', () => {
    expect(distanceFromScan({ kind: 'trip', distance: sure(160.9344) }, miles).values).toEqual({
      distance: 100,
    });
  });

  it('leaves a trip it is not sure of to be typed', () => {
    expect(distanceFromScan({ kind: 'trip', distance: unsure(722.9) }, km)).toEqual({
      values: {},
      unread: ['distance'],
    });
  });
});

describe('combine', () => {
  it('joins the fuel and the trip', () => {
    const fuel = { values: { amount: 39.23 }, unread: ['price_per_unit' as const] };
    const trip = { values: { distance: 722.9 }, unread: [] };
    expect(combine(fuel, trip)).toEqual({
      values: { amount: 39.23, distance: 722.9 },
      unread: ['price_per_unit'],
    });
  });
});
