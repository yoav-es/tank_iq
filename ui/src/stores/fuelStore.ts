// ui/src/stores/fuel-store.ts
import { defineStore } from 'pinia';
import {
  FuelEntryDB,
  FuelEntryInput,
  OverallStats,
  DetailedStats,
  BulkImportResult,
} from '../types/FuelEntry';
import * as apiService from '../services/api-service';
import { useVehicleStore } from './vehicleStore';

/** The car every request is about: the one the vehicle store shows. */
const car = (): number => useVehicleStore().currentIdOrThrow();

/**
 * State interface for fuel store.
 */
interface FuelState {
  entries: FuelEntryDB[];
  overallStats: OverallStats | null;
  detailedStats: DetailedStats | null;
  isLoadingEntries: boolean;
  isLoadingStats: boolean;
  error: string | null;
  lastUpdated: number;
}

/**
 * Pinia store for the current car's fuel entries and statistics (see vehicleStore).
 * Provides actions for CRUD operations, stats fetching, purge, and bulk import.
 */
export const useFuelStore = defineStore('fuel', {
  state: (): FuelState => ({
    entries: [],
    overallStats: null,
    detailedStats: null,
    isLoadingEntries: false,
    isLoadingStats: false,
    error: null,
    lastUpdated: 0,
  }),

  getters: {
    /**
     * Indicates whether entries and overall stats are loaded.
     */
    isDataLoaded: (state): boolean => state.entries.length > 0 && state.overallStats !== null,
  },

  actions: {
    /**
     * Fetch entries and overall stats from backend.
     */
    async fetchEntriesAndStats(): Promise<void> {
      this.isLoadingEntries = true;
      this.error = null;
      try {
        const { entries, overall_stats } = await apiService.getEntries(car());
        this.entries = entries;
        this.overallStats = overall_stats;
        this.lastUpdated = Date.now();
      } catch (err: unknown) {
        this.error = err instanceof Error ? err.message : 'Unknown error';
        this.entries = [];
        this.overallStats = null;
      } finally {
        this.isLoadingEntries = false;
      }
    },

    /**
     * Add a new entry and refresh stats. The entry goes to the current car,
     * or to the car given (Undo puts a fill-up back on the car it came from).
     */
    async addEntry(newEntryData: FuelEntryInput, vehicleId = car()): Promise<FuelEntryDB> {
      try {
        const createdEntry = await apiService.createEntry(vehicleId, newEntryData);
        if (vehicleId === car()) this.entries.unshift(createdEntry);
        await this.fetchEntriesAndStats();
        return createdEntry;
      } catch (err: unknown) {
        this.error = err instanceof Error ? err.message : 'Unknown error';
        throw err;
      }
    },

    /**
     * Update an existing entry and refresh stats.
     */
    async updateExistingEntry(id: number, updatedData: FuelEntryInput): Promise<FuelEntryDB> {
      try {
        const updatedEntry = await apiService.updateEntry(car(), id, updatedData);
        const index = this.entries.findIndex((entry) => entry.id === id);
        if (index !== -1) {
          this.entries[index] = updatedEntry;
        }
        await this.fetchEntriesAndStats();
        return updatedEntry;
      } catch (err: unknown) {
        this.error = err instanceof Error ? err.message : 'Unknown error';
        throw err;
      }
    },

    /**
     * Remove an entry and refresh stats.
     */
    async removeEntry(id: number): Promise<void> {
      try {
        await apiService.deleteEntry(car(), id);
        this.entries = this.entries.filter((entry) => entry.id !== id);
        await this.fetchEntriesAndStats();
      } catch (err: unknown) {
        this.error = err instanceof Error ? err.message : 'Unknown error';
        throw err;
      }
    },

    /**
     * Fetch detailed statistics from backend.
     */
    async fetchDetailedStats(): Promise<void> {
      this.isLoadingStats = true;
      this.error = null;
      try {
        const stats = await apiService.getDetailedStats(car());
        this.detailedStats = stats;
        this.lastUpdated = Date.now();
      } catch (err: unknown) {
        this.error = err instanceof Error ? err.message : 'Unknown error';
        this.detailedStats = null;
      } finally {
        this.isLoadingStats = false;
      }
    },

    /**
     * Delete all entries on the server (the password confirms it) and reset local state.
     */
    async clearAllEntries(password: string): Promise<void> {
      try {
        await apiService.purgeEntries(car(), password);
        this.entries = [];
        this.overallStats = null;
        this.detailedStats = null;
        this.lastUpdated = Date.now();
      } catch (err: unknown) {
        this.error = err instanceof Error ? err.message : 'Unknown error';
        throw err;
      }
    },

    /**
     * Import many entries in one request, then refresh entries and stats.
     * @returns How many rows were imported, and which were skipped and why
     */
    async bulkImport(entriesToImport: FuelEntryInput[]): Promise<BulkImportResult> {
      try {
        // One request for all rows, then one refresh (not one request per row,
        // which would also run into the API's rate limits on larger files)
        const result = await apiService.bulkImportEntries(car(), entriesToImport);
        if (result.skipped.length) {
          console.warn('Rows skipped during import:', result.skipped);
        }
        await this.fetchEntriesAndStats();
        return result;
      } catch (err: unknown) {
        this.error = err instanceof Error ? err.message : 'Unknown error';
        throw err;
      }
    },
  },
});
