// ui/src/utils/csv.ts
import type { FuelEntryInput, FuelEntryDB } from '../types/FuelEntry';

/**
 * Parse a single CSV row into fields, supporting quoted values and commas inside quotes.
 * - Fields may be wrapped in double quotes.
 * - Double quotes inside quoted fields are escaped by doubling them ("").
 */
function parseCsvRow(row: string): string[] {
  const fields: string[] = [];
  let current = '';
  let inQuotes = false;

  for (let i = 0; i < row.length; i++) {
    const char = row[i];

    if (inQuotes) {
      if (char === '"') {
        // Check for escaped quote
        if (row[i + 1] === '"') {
          current += '"';
          i++; // skip the escaped quote
        } else {
          inQuotes = false; // closing quote
        }
      } else {
        current += char;
      }
    } else {
      if (char === '"') {
        inQuotes = true;
      } else if (char === ',') {
        fields.push(current);
        current = '';
      } else {
        current += char;
      }
    }
  }
  fields.push(current);
  return fields;
}

/** The header rows TankIQ reads: current first, then older files'. */
export const CSV_HEADERS = [
  ['date', 'distance', 'amount', 'price_per_unit', 'odometer', 'notes'],
  ['date', 'distance', 'amount', 'price_per_unit', 'notes'],
  ['date', 'distance', 'liters', 'price_per_liter', 'notes'],
];

/**
 * True when a file's first line is one of CSV_HEADERS exactly (spaces and
 * capitals aside), so a file of some other kind is refused before anything is added.
 */
export function isKnownHeader(line: string | undefined): boolean {
  const fields = (line ?? '').trim().toLowerCase().split(',');
  return CSV_HEADERS.some(
    (expected) => fields.length === expected.length && fields.every((f, i) => f === expected[i]),
  );
}

// A cell starting with one of these is run as a formula by spreadsheet programs.
const FORMULA_START = /^[=+\-@\t\r]/;

/**
 * Text a spreadsheet would run as a formula gets a leading ', so it shows as
 * text: a note like "=HYPERLINK(...)" must not become a live link.
 */
function protect(text: string): string {
  return FORMULA_START.test(text) ? `'${text}` : text;
}

/** Undo protect() on import, so a note survives an export and import unchanged. */
function unprotect(text: string): string {
  return text.startsWith("'") && FORMULA_START.test(text.slice(1)) ? text.slice(1) : text;
}

/**
 * Parse CSV rows into FuelEntryInput objects.
 * Expects header row: date,distance,amount,price_per_unit,odometer,notes.
 * Files from TankIQ before 3.1.7 have no odometer column, and files from before
 * 3.0 (date,distance,liters,price_per_liter,notes) are read the same way: the
 * columns are in the same order, only their names changed.
 *
 * - Supports quoted notes containing commas and quotes.
 * - Filters out rows with missing date or non-numeric distance/amount/price_per_unit.
 *
 * @param rows - Array of CSV rows including a header
 * @returns Array of FuelEntryInput objects
 */
export function parseCsvRows(rows: string[]): FuelEntryInput[] {
  if (!rows.length) return [];

  // Optionally validate header (lenient: trims and lowercases)
  const header = rows[0].split(',').map((h) => h.trim().toLowerCase());
  const headerValid = CSV_HEADERS.some(
    (expected) =>
      header.length >= expected.length && expected.every((col, idx) => header[idx] === col),
  );

  const dataRows = headerValid ? rows.slice(1) : rows;
  const withOdometer = headerValid && header[4] === 'odometer';

  return dataRows
    .map((row) => {
      const fields = parseCsvRow(row);
      const [date, distance, amount, pricePerUnit] = fields;
      const odometer = withOdometer ? (fields[4] ?? '').trim() : '';
      const notesParts = fields.slice(withOdometer ? 5 : 4);
      const notesRaw = notesParts.length ? notesParts.join(',') : '';
      const entry: FuelEntryInput & { distance: number } = {
        date: (date ?? '').trim(),
        distance: Number((distance ?? '').trim()),
        amount: Number((amount ?? '').trim()),
        price_per_unit: Number((pricePerUnit ?? '').trim()),
        notes: unprotect(notesRaw.trim()),
      };
      if (odometer !== '' && !isNaN(Number(odometer))) entry.odometer = Number(odometer);
      return entry;
    })
    .filter((e) => !!e.date && !isNaN(e.distance) && !isNaN(e.amount) && !isNaN(e.price_per_unit));
}

/**
 * Escape a CSV field according to RFC 4180-style rules:
 * - Wrap in double quotes if it contains a comma, quote, or newline.
 * - Escape internal quotes by doubling them.
 */
function escapeCsvField(value: string | number | null | undefined): string {
  const s = value == null ? '' : String(value);
  const needsQuoting = /[",\n]/.test(s);
  if (!needsQuoting) return s;
  return `"${s.replace(/"/g, '""')}"`;
}

/**
 * Convert entries to a CSV string.
 * Properly escapes fields that contain commas, quotes, or newlines.
 *
 * @param entries - Array of FuelEntryDB objects
 * @returns CSV string with header row
 */
export function toCsv(entries: FuelEntryDB[]): string {
  const header = `${CSV_HEADERS[0].join(',')}\n`;
  const rows = entries.map((e) =>
    [
      escapeCsvField(e.date),
      escapeCsvField(e.distance),
      escapeCsvField(e.amount),
      escapeCsvField(e.price_per_unit),
      escapeCsvField(e.odometer),
      escapeCsvField(protect(e.notes ?? '')),
    ].join(','),
  );
  return header + rows.join('\n');
}

/**
 * Trigger a CSV file download in the browser.
 *
 * @param csvText - CSV content as string
 * @param filename - Optional filename (default: fuel_log.csv)
 */
export function downloadCsv(csvText: string, filename = 'fuel_log.csv'): void {
  const blob = new Blob([csvText], { type: 'text/csv;charset=utf-8;' });
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.setAttribute('download', filename);
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  URL.revokeObjectURL(url);
}
