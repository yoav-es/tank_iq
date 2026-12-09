// The CSV file format: which files are accepted, how rows are read, and what an export writes.
import { describe, expect, it } from 'vitest';
import type { FuelEntryDB } from '../types/FuelEntry';
import { isKnownHeader, parseCsvRows, toCsv } from './csv';

const HEADER = 'date,distance,amount,price_per_unit,odometer,notes';

function entry(fields: Partial<FuelEntryDB>): FuelEntryDB {
  return {
    id: 1,
    vehicle_id: 1,
    date: '2026-03-01',
    distance: 450,
    amount: 40,
    price_per_unit: 7.7,
    odometer: null,
    notes: null,
    total_cost: 308,
    km_per_unit: 11.25,
    ...fields,
  };
}

describe('isKnownHeader', () => {
  it('accepts the current header and the older ones', () => {
    expect(isKnownHeader(HEADER)).toBe(true);
    expect(isKnownHeader('date,distance,amount,price_per_unit,notes')).toBe(true);
    expect(isKnownHeader('date,distance,liters,price_per_liter,notes')).toBe(true);
  });

  it('ignores capitals, spaces around the line and a Windows line ending', () => {
    expect(isKnownHeader(`  ${HEADER.toUpperCase()}\r`)).toBe(true);
  });

  it('refuses any other file', () => {
    expect(isKnownHeader('name,email')).toBe(false);
    expect(isKnownHeader(`${HEADER},extra`)).toBe(false);
    expect(isKnownHeader('distance,date,amount,price_per_unit,odometer,notes')).toBe(false);
    expect(isKnownHeader('')).toBe(false);
    expect(isKnownHeader(undefined)).toBe(false);
  });
});

describe('parseCsvRows', () => {
  it('reads a row with an odometer reading', () => {
    expect(parseCsvRows([HEADER, '2026-03-01,450.5,40.018,7.7,12345,Highway'])).toEqual([
      {
        date: '2026-03-01',
        distance: 450.5,
        amount: 40.018,
        price_per_unit: 7.7,
        odometer: 12345,
        notes: 'Highway',
      },
    ]);
  });

  it('leaves the odometer out when the cell is empty', () => {
    const [row] = parseCsvRows([HEADER, '2026-03-01,450,40,7.7,,']);
    expect(row).not.toHaveProperty('odometer');
    expect(row.notes).toBe('');
  });

  it('reads files from before the odometer column', () => {
    const rows = parseCsvRows([
      'date,distance,liters,price_per_liter,notes',
      '2026-03-01,450,40,7.7,Old file',
    ]);
    expect(rows).toEqual([
      { date: '2026-03-01', distance: 450, amount: 40, price_per_unit: 7.7, notes: 'Old file' },
    ]);
  });

  it('keeps commas and quotes inside a quoted note', () => {
    const [row] = parseCsvRows([HEADER, '2026-03-01,450,40,7.7,,"Eilat, then ""home"""']);
    expect(row.notes).toBe('Eilat, then "home"');
  });

  it('reads rows that end in a Windows line ending', () => {
    const [row] = parseCsvRows([HEADER, '2026-03-01,450,40,7.7,12345,Note\r']);
    expect(row.notes).toBe('Note');
    expect(row.odometer).toBe(12345);
  });

  it('drops rows without a date or with a number that is not one', () => {
    const rows = parseCsvRows([
      HEADER,
      ',450,40,7.7,,No date',
      '2026-03-01,far,40,7.7,,Bad distance',
      '2026-03-02,450,40,7.7,,Good',
    ]);
    expect(rows.map((r) => r.notes)).toEqual(['Good']);
  });

  it('returns nothing for an empty file', () => {
    expect(parseCsvRows([])).toEqual([]);
  });
});

describe('toCsv', () => {
  it('writes the header and one line per fill-up', () => {
    const csv = toCsv([entry({ odometer: 12345, notes: 'Highway' }), entry({ id: 2 })]);
    expect(csv.split('\n')).toEqual([
      HEADER,
      '2026-03-01,450,40,7.7,12345,Highway',
      '2026-03-01,450,40,7.7,,',
    ]);
  });

  it('quotes a note with a comma, a quote or a line break', () => {
    const csv = toCsv([entry({ notes: 'Eilat, then "home"' })]);
    expect(csv.split('\n')[1]).toBe('2026-03-01,450,40,7.7,,"Eilat, then ""home"""');
  });

  it('stops a spreadsheet from running a note as a formula', () => {
    const csv = toCsv([entry({ notes: '=HYPERLINK("http://example.com")' })]);
    expect(csv.split('\n')[1]).toBe(
      '2026-03-01,450,40,7.7,,"\'=HYPERLINK(""http://example.com"")"',
    );
  });

  it('gives back the same fill-ups when its file is imported', () => {
    const entries = [
      entry({ odometer: 12345, notes: 'Eilat, then "home"' }),
      entry({ date: '2026-03-15', distance: 512.3, amount: 42.401, price_per_unit: 7.52 }),
      entry({ notes: '-5% discount' }),
    ];
    const imported = parseCsvRows(toCsv(entries).split('\n'));
    expect(imported).toEqual(
      entries.map(({ date, distance, amount, price_per_unit, odometer, notes }) => ({
        date,
        distance,
        amount,
        price_per_unit,
        ...(odometer != null && { odometer }),
        notes: notes ?? '',
      })),
    );
  });
});
