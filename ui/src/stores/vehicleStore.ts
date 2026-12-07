// ui/src/stores/vehicleStore.ts
import { defineStore } from 'pinia';
import * as apiService from '../services/api-service';
import type { Vehicle, VehicleSettings } from '../types/Vehicle';
import { DEFAULT_UNITS, type Units } from '../utils/units';

interface VehicleState {
  vehicle: Vehicle | null;
}

/**
 * The signed-in user's vehicle: its name and display units. Loaded once after
 * sign-in (by the router, before the first page shows numbers) and cleared on
 * sign-out with the rest of the user's data.
 */
export const useVehicleStore = defineStore('vehicle', {
  state: (): VehicleState => ({ vehicle: null }),

  getters: {
    /** The units to show numbers in; the defaults until the vehicle has loaded. */
    units(state): Units {
      const v = state.vehicle;
      if (!v) return DEFAULT_UNITS;
      return {
        distance: v.distance_unit,
        volume: v.volume_unit,
        efficiency: v.efficiency_unit,
        currency: v.currency,
      };
    },
  },

  actions: {
    /** Load the vehicle unless it already is. A failure leaves the default units. */
    async ensureLoaded(): Promise<void> {
      if (this.vehicle) return;
      try {
        this.vehicle = await apiService.getVehicle();
      } catch (err) {
        console.error('Failed to load the vehicle; showing the default units', err);
      }
    },

    async save(settings: VehicleSettings): Promise<void> {
      this.vehicle = await apiService.updateVehicle(settings);
    },
  },
});
