// ui/src/composables/useEntryActions.ts
import { onScopeDispose, ref } from 'vue';
import { useFuelStore } from '../stores/fuelStore';
import { formToInput, type FuelEntryDB, type FuelEntryForm } from '../types/FuelEntry';
import { formatShortDate } from '../utils/format';
import { useToast } from './useToast';
import { useUnits } from './useUnits';

/**
 * Add, save and delete fill-ups, with a message for each and Undo after a delete.
 * The fill-up just added, saved or restored is in `highlightId` for two seconds,
 * so the list can make it glow.
 */
export function useEntryActions() {
  const fuelStore = useFuelStore();
  const u = useUnits();
  const { showToast } = useToast();

  // -------------------- Highlight --------------------
  const highlightId = ref<number | null>(null);
  let highlightTimer: ReturnType<typeof setTimeout> | undefined;
  function highlight(id: number): void {
    clearTimeout(highlightTimer);
    highlightId.value = id;
    highlightTimer = setTimeout(() => (highlightId.value = null), 2000);
  }
  onScopeDispose(() => clearTimeout(highlightTimer));

  // True while a fill-up is being sent, so the form cannot send it twice
  const saving = ref(false);

  // -------------------- Add --------------------
  /** Add a fill-up from the form. False if it failed (the message says why). */
  async function add(form: FuelEntryForm): Promise<boolean> {
    saving.value = true;
    try {
      const created = await fuelStore.addEntry(formToInput(form, u.value));
      highlight(created.id);
      showToast(
        `${u.value.label.Entry} added: ${u.value.efficiency(created.km_per_unit, 1)}`,
        'success',
      );
      return true;
    } catch (err) {
      console.error('Failed to add entry', err);
      showToast(
        err instanceof Error ? err.message : `Could not add the ${u.value.label.entry}.`,
        'error',
      );
      return false;
    } finally {
      saving.value = false;
    }
  }

  // -------------------- Save an edit --------------------
  /** Save the form over an existing fill-up. False if it failed, so the form stays open. */
  async function update(entry: FuelEntryDB, form: FuelEntryForm): Promise<boolean> {
    saving.value = true;
    try {
      await fuelStore.updateExistingEntry(entry.id, formToInput(form, u.value));
      highlight(entry.id);
      showToast(`${u.value.label.Entry} of ${formatShortDate(form.date)} saved`, 'success');
      return true;
    } catch (err) {
      console.error('Failed to update entry', err);
      showToast(
        err instanceof Error ? err.message : `Could not save the ${u.value.label.entry}.`,
        'error',
      );
      return false;
    } finally {
      saving.value = false;
    }
  }

  // -------------------- Delete, with Undo --------------------
  /** Delete at once, without asking: the message's Undo adds the fill-up back. */
  async function remove(entry: FuelEntryDB): Promise<void> {
    const when = formatShortDate(entry.date);
    try {
      await fuelStore.removeEntry(entry.id);
      showToast(`${u.value.label.Entry} of ${when} deleted`, 'success', () => restore(entry, when));
    } catch (err) {
      console.error('Failed to delete entry', err);
      showToast(`Could not delete the ${u.value.label.entry}.`, 'error');
    }
  }

  async function restore(entry: FuelEntryDB, when: string): Promise<void> {
    try {
      // Straight from the deleted entry, already in km and the base unit: nothing is rounded
      const { date, odometer, distance, amount, price_per_unit, notes } = entry;
      // ...and back on its own car, also if another car is shown by now
      const restored = await fuelStore.addEntry(
        { date, odometer, distance, amount, price_per_unit, notes },
        entry.vehicle_id,
      );
      highlight(restored.id);
      showToast(`${u.value.label.Entry} of ${when} restored`, 'success');
    } catch (err) {
      console.error('Failed to restore entry', err);
      showToast(`Could not restore the ${u.value.label.entry}.`, 'error');
    }
  }

  return { highlightId, saving, add, update, remove };
}
