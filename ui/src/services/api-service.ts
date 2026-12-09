// ui/src/services/api-service.ts
import type {
  FuelEntryDB,
  FuelEntryInput,
  EntryListResponse,
  BulkImportResult,
  DetailedStats,
} from '../types/FuelEntry';
import type { ScanKind, ScanResult } from '../types/Scan';
import type { AccountExport, User } from '../types/User';
import type { Vehicle, VehicleSettings } from '../types/Vehicle';

/**
 * Base URL for API requests.
 * Defaults to the same-origin `/api` prefix, which is forwarded to the backend
 * by nginx (Docker) or by the Vite dev server proxy (local development).
 * Override at build time with VITE_API_BASE_URL to call a backend elsewhere.
 */
const BASE_URL = import.meta.env.VITE_API_BASE_URL || '/api';

/**
 * Called when the API answers 401 to a signed-in request: the session has
 * expired or was ended elsewhere. main.ts sets it to sign the user out of the
 * UI and show the login page. Kept as a setting (not an import of the router)
 * so this module does not depend on the UI.
 */
let onUnauthorized: () => void = () => {};

export const setUnauthorizedHandler = (handler: () => void): void => {
  onUnauthorized = handler;
};

/**
 * Turn a FastAPI error `detail` into a readable message.
 * - HTTP errors carry a string.
 * - Validation errors (422) carry a list like
 *   [{ loc: ['body', 'amount'], msg: 'Value error, The amount cannot exceed 250.' }].
 */
export const errorMessage = (detail: unknown, fallback: string): string => {
  if (typeof detail === 'string' && detail) return detail;
  if (Array.isArray(detail) && detail.length) {
    return detail
      .map((e: { msg?: string }) => String(e?.msg ?? '').replace(/^Value error, /, ''))
      .filter(Boolean)
      .join(' ');
  }
  return fallback;
};

/** An API error with its HTTP status, so callers can tell e.g. 401 from 500. */
export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message);
    this.name = 'ApiError';
  }
}

/**
 * Send a request to the API and return the parsed JSON body (undefined for
 * 204 No Content). Throws ApiError with a readable message on failure.
 *
 * The browser attaches the session cookie by itself (same origin), so no
 * request handles tokens. A 401 outside /auth/ means the session is gone.
 */
async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  // JSON unless the caller says otherwise (a photo is sent as it is)
  if (init.body !== undefined && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json');
  }

  const response = await fetch(`${BASE_URL}${path}`, {
    ...init,
    headers,
    credentials: 'same-origin',
  });

  if (!response.ok) {
    const body = (await response.json().catch(() => ({}))) as { detail?: unknown };
    if (response.status === 401 && !path.startsWith('/auth/')) onUnauthorized();
    throw new ApiError(
      errorMessage(body.detail, response.statusText || 'Unknown API error'),
      response.status,
    );
  }
  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}

const json = (method: string, body: unknown): RequestInit => ({
  method,
  body: JSON.stringify(body),
});

// --- Authentication ---

/** Sign in with username (or email) and password; the server sets the session cookie. */
export const login = (loginName: string, password: string): Promise<User> =>
  request<User>('/auth/login', json('POST', { login: loginName, password }));

/** Whether the sign-in page should offer "Try the demo". False when it cannot be asked. */
export const isDemoAvailable = async (): Promise<boolean> => {
  try {
    return (await request<{ available: boolean }>('/auth/demo')).available;
  } catch {
    return false;
  }
};

/** Sign in to the shared demo account (no password needed). */
export const demoLogin = (): Promise<User> => request<User>('/auth/demo', { method: 'POST' });

/** Sign out: ends the session on the server. */
export const logout = (): Promise<void> => request<void>('/auth/logout', { method: 'POST' });

/**
 * How long to wait for the session check. The app appears only after it (see
 * main.ts), so a server that hangs must not keep the page on "Loading".
 */
const SESSION_CHECK_TIMEOUT_MS = 5000;

/**
 * The signed-in user, or null when not signed in.
 * Throws when the server does not answer within SESSION_CHECK_TIMEOUT_MS.
 */
export const getCurrentUser = async (): Promise<User | null> => {
  try {
    return await request<User>('/auth/me', {
      signal: AbortSignal.timeout(SESSION_CHECK_TIMEOUT_MS),
    });
  } catch (err) {
    if (err instanceof ApiError && err.status === 401) return null;
    throw err;
  }
};

// --- Entries (always of one car) ---

/** A path on one car: the entry routes take the car as ?vehicle_id= */
const onCar = (path: string, vehicleId: number): string => `${path}?vehicle_id=${vehicleId}`;

/** Create a new fuel entry for a car. */
export const createEntry = (vehicleId: number, entry: FuelEntryInput): Promise<FuelEntryDB> =>
  request<FuelEntryDB>(onCar('/entries/', vehicleId), json('POST', entry));

/** Import many entries into a car in one request. Invalid rows are skipped and reported. */
export const bulkImportEntries = (
  vehicleId: number,
  entries: FuelEntryInput[],
): Promise<BulkImportResult> =>
  request<BulkImportResult>(onCar('/entries/bulk', vehicleId), json('POST', entries));

/**
 * Fetch all of a car's fuel entries.
 * Pass an AbortSignal to cancel the request (e.g. when a view unmounts).
 */
export const getEntries = (vehicleId: number, signal?: AbortSignal): Promise<EntryListResponse> =>
  request<EntryListResponse>(onCar('/entries/', vehicleId), { signal });

/** Update an existing fuel entry of a car. */
export const updateEntry = (
  vehicleId: number,
  id: number,
  entry: FuelEntryInput,
): Promise<FuelEntryDB> =>
  request<FuelEntryDB>(onCar(`/entries/${id}`, vehicleId), json('PUT', entry));

/** Delete a fuel entry of a car by ID. */
export const deleteEntry = (vehicleId: number, id: number): Promise<void> =>
  request<void>(onCar(`/entries/${id}`, vehicleId), { method: 'DELETE' });

/**
 * Fetch a car's detailed statistics.
 * Pass an AbortSignal to cancel the request (e.g. when a view unmounts).
 */
export const getDetailedStats = (vehicleId: number, signal?: AbortSignal): Promise<DetailedStats> =>
  request<DetailedStats>(onCar('/stats/', vehicleId), { signal });

/** Delete all of a car's entries; the password must be confirmed (403 if wrong). */
export const purgeEntries = (vehicleId: number, password: string): Promise<void> =>
  request<void>(onCar('/entries/', vehicleId), json('DELETE', { password }));

// --- Cars ---

/** The user's cars, oldest first (never empty: the first is created with defaults). */
export const listVehicles = (): Promise<Vehicle[]> => request<Vehicle[]>('/vehicles');

/** Add a car (up to 10 per account). */
export const createVehicle = (settings: VehicleSettings): Promise<Vehicle> =>
  request<Vehicle>('/vehicles', json('POST', settings));

/** Change a car's name, units or currency; stored entries do not change. */
export const updateVehicle = (id: number, settings: VehicleSettings): Promise<Vehicle> =>
  request<Vehicle>(`/vehicles/${id}`, json('PUT', settings));

/** Delete a car and all its fill-ups (the password is required; not the last car). */
export const deleteVehicle = (id: number, password: string): Promise<void> =>
  request<void>(`/vehicles/${id}`, json('DELETE', { password }));

// --- Account ---

/** Everything stored about the signed-in user: account details, cars and all entries. */
export const exportAccount = (): Promise<AccountExport> =>
  request<AccountExport>('/account/export');

/** Change the email address (the password is required); returns the updated user. */
export const changeEmail = (password: string, newEmail: string): Promise<User> =>
  request<User>('/account/email', json('POST', { password, new_email: newEmail }));

/** Change the password. Signs out every other browser; this one stays signed in. */
export const changePassword = (currentPassword: string, newPassword: string): Promise<void> =>
  request<void>(
    '/account/password',
    json('POST', { current_password: currentPassword, new_password: newPassword }),
  );

/** Delete the account, its cars and all entries (the password is required). */
export const deleteAccount = (password: string): Promise<void> =>
  request<void>('/account', json('DELETE', { password }));

// --- Scanning ---

/** Whether this server can read photos. False when it cannot be asked. */
export const isScanAvailable = async (): Promise<boolean> => {
  try {
    return (await request<{ available: boolean }>('/scan')).available;
  } catch {
    return false;
  }
};

/**
 * Read the numbers of a fill-up from a photo (already shrunk, see utils/photo.ts).
 * Nothing is stored on the server: not the photo, not the numbers.
 */
export const scanPhoto = (kind: ScanKind, photo: Blob): Promise<ScanResult> =>
  request<ScanResult>(`/scan/${kind}`, {
    method: 'POST',
    body: photo,
    headers: { 'Content-Type': photo.type || 'image/jpeg' },
  });
