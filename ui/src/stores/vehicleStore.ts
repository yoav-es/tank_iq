// ui/src/stores/vehicleStore.ts
import { defineStore } from 'pinia';
import * as apiService from '../services/api-service';
import type { Vehicle, VehicleSettings } from '../types/Vehicle';
import { DEFAULT_UNITS, type Units } from '../utils/units';
import { useFuelStore } from './fuelStore';

/**
 * The car chosen last, so a reload or the next visit opens on it. Only an id,
 * used only when it is one of the signed-in user's cars.
 */
const STORAGE_KEY = 'tankiq.vehicle';

interface VehicleState {
  /** The user's cars, oldest first (an account always has at least one). */
  vehicles: Vehicle[];
  /** The car every page shows; null until the list has loaded. */
  currentId: number | null;
}

function rememberedId(): number | null {
  try {
    const id = Number(localStorage.getItem(STORAGE_KEY));
    return Number.isInteger(id) && id > 0 ? id : null;
  } catch {
    return null;
  }
}

function remember(id: number): void {
  try {
    localStorage.setItem(STORAGE_KEY, String(id));
  } catch {
    // Storage off (private mode): the first car is chosen next time
  }
}

/**
 * The signed-in user's cars and the one every page shows. Loaded once after
 * sign-in (by the router, before the first page shows numbers) and cleared on
 * sign-out with the rest of the user's data.
 *
 * Choosing another car reloads the fill-ups and statistics: every page reads
 * them from the fuel store, so they all follow.
 */
export const useVehicleStore = defineStore('vehicle', {
  state: (): VehicleState => ({ vehicles: [], currentId: null }),

  getters: {
    /** The car every page shows, or null before the list has loaded. */
    current(state): Vehicle | null {
      return state.vehicles.find((v) => v.id === state.currentId) ?? null;
    },

    /** The units to show numbers in: the current car's; the defaults until it has loaded. */
    units(): Units {
      const v = this.current;
      if (!v) return DEFAULT_UNITS;
      return {
        energy: v.energy,
        distance: v.distance_unit,
        amount: v.amount_unit,
        efficiency: v.efficiency_unit,
        currency: v.currency,
      };
    },
  },

  actions: {
    /** Load the cars unless they already are. A failure leaves the default units. */
    async ensureLoaded(): Promise<void> {
      if (this.vehicles.length) return;
      try {
        this.vehicles = await apiService.listVehicles();
        // The car chosen last time, if it is still one of this user's
        const remembered = rememberedId();
        const known = this.vehicles.some((v) => v.id === remembered);
        this.currentId = known ? remembered : (this.vehicles[0]?.id ?? null);
      } catch (err) {
        console.error('Failed to load the cars; showing the default units', err);
      }
    },

    /** The current car's id; throws if the cars have not loaded (no request can name one). */
    currentIdOrThrow(): number {
      if (this.currentId === null) throw new Error('The cars have not loaded yet.');
      return this.currentId;
    },

    /** Show another car on every page: its fill-ups, statistics and units. */
    async select(id: number): Promise<void> {
      if (id === this.currentId || !this.vehicles.some((v) => v.id === id)) return;
      this.currentId = id;
      remember(id);
      const fuel = useFuelStore();
      fuel.$reset();
      await Promise.all([fuel.fetchEntriesAndStats(), fuel.fetchDetailedStats()]);
    },

    /** Save the current car's name, units and currency. */
    async save(settings: VehicleSettings): Promise<void> {
      const saved = await apiService.updateVehicle(this.currentIdOrThrow(), settings);
      this.vehicles = this.vehicles.map((v) => (v.id === saved.id ? saved : v));
    },

    /** Add a car and switch to it. */
    async add(settings: VehicleSettings): Promise<Vehicle> {
      const created = await apiService.createVehicle(settings);
      this.vehicles = [...this.vehicles, created];
      await this.select(created.id);
      return created;
    },

    /** Delete a car and its fill-ups (the password confirms it); then show the first car. */
    async remove(id: number, password: string): Promise<void> {
      await apiService.deleteVehicle(id, password);
      this.vehicles = this.vehicles.filter((v) => v.id !== id);
      if (this.currentId === id && this.vehicles.length) {
        this.currentId = null; // select() skips the car already shown
        await this.select(this.vehicles[0].id);
      }
    },
  },
});
