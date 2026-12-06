// ui/src/services/api-service.ts
import {
  FuelEntryDB,
  FuelEntryInput,
  EntryListResponse,
  DetailedStats,
} from '../types/FuelEntry';

/**
 * Base URL for API requests.
 * Defaults to the same-origin `/api` prefix, which is forwarded to the backend
 * by nginx (Docker) or by the Vite dev server proxy (local development).
 * Override at build time with VITE_API_BASE_URL to call a backend elsewhere.
 */
const BASE_URL = import.meta.env.VITE_API_BASE_URL || '/api';

/**
 * Handle API responses consistently.
 *
 * @param response - Fetch API response object
 * @returns Parsed JSON body of type T
 * @throws Error if response is not ok
 */
const handleJsonResponse = async <T>(response: Response): Promise<T> => {
  if (!response.ok) {
    const errorBody = await response.json().catch(() => ({ detail: 'Unknown API error' }));
    throw new Error(errorBody.detail || response.statusText);
  }
  return response.json() as Promise<T>;
};

/**
 * Create a new fuel entry.
 */
export const createEntry = async (entry: FuelEntryInput): Promise<FuelEntryDB> => {
  const response = await fetch(`${BASE_URL}/entries/`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(entry),
  });
  return handleJsonResponse<FuelEntryDB>(response);
};

/**
 * Fetch all fuel entries.
 * Pass an AbortSignal to cancel the request (e.g. when a view unmounts).
 */
export const getEntries = async (signal?: AbortSignal): Promise<EntryListResponse> => {
  const response = await fetch(`${BASE_URL}/entries/`, { signal });
  return handleJsonResponse<EntryListResponse>(response);
};

/**
 * Update an existing fuel entry.
 */
export const updateEntry = async (id: number, entry: FuelEntryInput): Promise<FuelEntryDB> => {
  const response = await fetch(`${BASE_URL}/entries/${id}`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(entry),
  });
  return handleJsonResponse<FuelEntryDB>(response);
};

/**
 * Delete a fuel entry by ID.
 */
export const deleteEntry = async (id: number): Promise<void> => {
  const response = await fetch(`${BASE_URL}/entries/${id}`, { method: 'DELETE' });
  if (!response.ok) {
    const errorBody = await response.json().catch(() => ({ detail: 'Unknown API error' }));
    throw new Error(errorBody.detail || `Failed to delete entry ${id}. Status: ${response.status}`);
  }
};

/**
 * Fetch detailed statistics.
 * Pass an AbortSignal to cancel the request (e.g. when a view unmounts).
 */
export const getDetailedStats = async (signal?: AbortSignal): Promise<DetailedStats> => {
  const response = await fetch(`${BASE_URL}/stats/`, { signal });
  return handleJsonResponse<DetailedStats>(response);
};

/**
 * Purge all fuel entries.
 */
export async function purgeEntries(): Promise<void> {
  const response = await fetch(`${BASE_URL}/entries/`, { method: 'DELETE' });
  if (!response.ok) {
    const errorBody = await response.json().catch(() => ({ detail: 'Unknown API error' }));
    throw new Error(errorBody.detail || 'Failed to purge entries');
  }
}
