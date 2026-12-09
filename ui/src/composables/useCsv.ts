// ui/src/composables/useCsv.ts
import { useFuelStore } from '../stores/fuelStore';
import { CSV_HEADERS, downloadCsv, isKnownHeader, parseCsvRows, toCsv } from '../utils/csv';
import { useToast } from './useToast';
import { useUnits } from './useUnits';

const FILENAME = 'fuel_log.csv';

/**
 * Import fill-ups from a CSV file and export the current car's to one.
 * The file format itself (columns, quoting, formula guard) is in utils/csv.ts.
 */
export function useCsv() {
  const fuelStore = useFuelStore();
  const u = useUnits();
  const { showToast } = useToast();

  /** Read a CSV file and add its rows to the current car. */
  async function importFile(file: File): Promise<void> {
    const rows = (await file.text()).trim().split('\n');
    if (!isKnownHeader(rows[0])) {
      showToast(`Invalid CSV format. Expected header: ${CSV_HEADERS[0].join(',')}`, 'error');
      return;
    }
    try {
      const { imported, skipped } = await fuelStore.bulkImport(parseCsvRows(rows));
      if (skipped.length) {
        showToast(
          `Imported ${imported} entries; skipped ${skipped.length} invalid rows (first: ${skipped[0].error})`,
          'error',
        );
      } else {
        showToast(`Imported ${imported} entries successfully.`, 'success');
      }
    } catch (err) {
      console.error('Failed to import CSV', err);
      showToast(err instanceof Error ? err.message : 'CSV import failed.', 'error');
    }
  }

  /** Download the current car's fill-ups as a CSV file. */
  function exportAll(): void {
    const entries = fuelStore.entries;
    downloadCsv(toCsv(entries), FILENAME);
    showToast(`Exported ${entries.length} ${u.value.label.entry}s to ${FILENAME}.`, 'success');
  }

  return { importFile, exportAll };
}
