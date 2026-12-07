// ui/src/composables/useUnits.ts
import { computed } from 'vue';
import { useVehicleStore } from '../stores/vehicleStore';
import { unitFormat } from '../utils/units';

/**
 * Numbers in the user's units, e.g. `u.distance(entry.distance)` -> "478 mi".
 * Returns a computed value: it follows the vehicle when the units change.
 * See utils/units.ts for what it offers.
 */
export function useUnits() {
  const vehicle = useVehicleStore();
  return computed(() => unitFormat(vehicle.units));
}
