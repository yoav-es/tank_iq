// The unit conversions, checked against values worked out by hand.
// Stored form: km, litres (or kWh), price per litre (or kWh), km per litre (or kWh).
import { describe, expect, it } from 'vitest';
import {
  amountFromBase,
  amountToBase,
  DEFAULT_UNITS,
  distanceFromKm,
  distanceToKm,
  efficiencyFromKmPerUnit,
  ENERGY_TYPES,
  higherIsBetter,
  optionsFor,
  priceFromPerBase,
  priceToPerBase,
  unitFormat,
  type AmountUnit,
  type EfficiencyUnit,
  type Units,
} from './units';

const ALL_AMOUNTS: AmountUnit[] = ['L', 'gal_us', 'gal_uk', 'kWh'];
const ALL_EFFICIENCIES: EfficiencyUnit[] = [
  'km_per_l',
  'l_per_100km',
  'mpg_us',
  'mpg_uk',
  'kwh_per_100km',
  'km_per_kwh',
  'mi_per_kwh',
];

describe('distance', () => {
  it('converts km to miles and back', () => {
    expect(distanceFromKm(160.9344, 'mi')).toBeCloseTo(100, 10);
    expect(distanceToKm(100, 'mi')).toBeCloseTo(160.9344, 10);
  });

  it('leaves km as it is', () => {
    expect(distanceFromKm(450.5, 'km')).toBe(450.5);
    expect(distanceToKm(450.5, 'km')).toBe(450.5);
  });
});

describe('amount', () => {
  it('converts gallons to litres', () => {
    expect(amountToBase(10, 'gal_us')).toBeCloseTo(37.85411784, 10);
    expect(amountToBase(10, 'gal_uk')).toBeCloseTo(45.4609, 10);
  });

  it('converts litres to gallons', () => {
    expect(amountFromBase(37.85411784, 'gal_us')).toBeCloseTo(10, 10);
    expect(amountFromBase(45.4609, 'gal_uk')).toBeCloseTo(10, 10);
  });

  it('leaves litres and kWh as they are', () => {
    expect(amountFromBase(40, 'L')).toBe(40);
    expect(amountFromBase(40, 'kWh')).toBe(40);
  });

  it.each(ALL_AMOUNTS)('round-trips %s', (unit) => {
    expect(amountFromBase(amountToBase(42.401, unit), unit)).toBeCloseTo(42.401, 10);
  });
});

describe('price', () => {
  it('turns a price per litre into a price per gallon', () => {
    // A gallon holds more, so it costs more
    expect(priceFromPerBase(1, 'gal_us')).toBeCloseTo(3.785411784, 10);
    expect(priceFromPerBase(1, 'gal_uk')).toBeCloseTo(4.54609, 10);
  });

  it('turns a price per gallon into a price per litre', () => {
    expect(priceToPerBase(4.54609, 'gal_uk')).toBeCloseTo(1, 10);
  });

  it.each(ALL_AMOUNTS)('round-trips %s', (unit) => {
    expect(priceToPerBase(priceFromPerBase(7.52, unit), unit)).toBeCloseTo(7.52, 10);
  });

  it('keeps the cost of a fill-up the same in every unit', () => {
    // 40 L at 7.70 a litre is 308, however it is shown
    for (const unit of ALL_AMOUNTS) {
      expect(amountFromBase(40, unit) * priceFromPerBase(7.7, unit)).toBeCloseTo(308, 10);
    }
  });
});

describe('efficiency', () => {
  it('shows km/L and km/kWh as they are', () => {
    expect(efficiencyFromKmPerUnit(15, 'km_per_l')).toBe(15);
    expect(efficiencyFromKmPerUnit(6, 'km_per_kwh')).toBe(6);
  });

  it('turns km/L into L/100 km', () => {
    expect(efficiencyFromKmPerUnit(20, 'l_per_100km')).toBe(5);
    expect(efficiencyFromKmPerUnit(5, 'kwh_per_100km')).toBe(20);
  });

  it('turns km/L into mpg', () => {
    // 15 km/L = 15 / 1.609344 miles per litre = x 3.785411784 per US gallon
    expect(efficiencyFromKmPerUnit(15, 'mpg_us')).toBeCloseTo(35.2822, 4);
    expect(efficiencyFromKmPerUnit(15, 'mpg_uk')).toBeCloseTo(42.3721, 4);
  });

  it('turns km/kWh into mi/kWh', () => {
    expect(efficiencyFromKmPerUnit(1.609344, 'mi_per_kwh')).toBeCloseTo(1, 10);
  });

  it.each(ALL_EFFICIENCIES)('shows no data (0) as 0 in %s', (unit) => {
    // Not 100 / 0 = Infinity for L/100 km
    expect(efficiencyFromKmPerUnit(0, unit)).toBe(0);
  });

  it('knows which units are better when lower', () => {
    const lowerIsBetter = ALL_EFFICIENCIES.filter((unit) => !higherIsBetter(unit));
    expect(lowerIsBetter).toEqual(['l_per_100km', 'kwh_per_100km']);
  });
});

describe('optionsFor', () => {
  it('offers litres and gallons for a fuel car', () => {
    const options = optionsFor('fuel');
    expect(options.amount.map((o) => o.value)).toEqual(['L', 'gal_us', 'gal_uk']);
    expect(options.efficiency.map((o) => o.value)).toEqual(ENERGY_TYPES.fuel.efficiencyUnits);
  });

  it('offers only kWh units for an electric car', () => {
    const options = optionsFor('electric');
    expect(options.amount.map((o) => o.value)).toEqual(['kWh']);
    expect(options.efficiency.map((o) => o.value)).toEqual([
      'kwh_per_100km',
      'km_per_kwh',
      'mi_per_kwh',
    ]);
  });

  it('puts the default units first', () => {
    expect(ENERGY_TYPES.fuel.amountUnits[0]).toBe(DEFAULT_UNITS.amount);
    expect(ENERGY_TYPES.fuel.efficiencyUnits[0]).toBe(DEFAULT_UNITS.efficiency);
  });
});

describe('unitFormat', () => {
  const american: Units = {
    energy: 'fuel',
    distance: 'mi',
    amount: 'gal_us',
    efficiency: 'mpg_us',
    currency: 'USD',
  };

  it('writes numbers with their unit', () => {
    const f = unitFormat(american);
    expect(f.distance(160.9344)).toBe('100 mi');
    expect(f.amount(37.85411784)).toBe('10.00 gal');
    expect(f.price(1)).toBe('$3.79');
    expect(f.money(1234.5)).toBe('$1,234.50');
    expect(f.efficiency(15)).toBe('35.3 mpg');
  });

  it('writes the default units', () => {
    const f = unitFormat(DEFAULT_UNITS);
    expect(f.distance(450)).toBe('450 km');
    expect(f.amount(40)).toBe('40.00 L');
    expect(f.efficiency(12.5)).toBe('12.5 km/L');
    expect(f.label.currency).toBe('₪'); // the shekel sign
  });

  it('writes nothing for a missing number', () => {
    const f = unitFormat(american);
    for (const missing of [null, undefined, NaN]) {
      expect(f.distance(missing)).toBe('');
      expect(f.amount(missing)).toBe('');
      expect(f.price(missing)).toBe('');
      expect(f.money(missing)).toBe('');
      expect(f.efficiency(missing)).toBe('');
    }
  });

  it('turns what the user typed back into the stored form', () => {
    const f = unitFormat(american);
    expect(f.toKm(f.distanceValue(450))).toBeCloseTo(450, 10);
    expect(f.toBase(f.amountValue(40))).toBeCloseTo(40, 10);
    expect(f.toPerBase(f.priceValue(7.7))).toBeCloseTo(7.7, 10);
  });

  it('names an electric car entry a charge', () => {
    const f = unitFormat({
      ...DEFAULT_UNITS,
      energy: 'electric',
      amount: 'kWh',
      efficiency: 'kwh_per_100km',
    });
    expect(f.label.entry).toBe('charge');
    expect(f.label.Entry).toBe('Charge');
    expect(f.higherIsBetter).toBe(false);
  });
});
