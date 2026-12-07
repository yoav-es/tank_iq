// ui/src/services/api-service.ts
import type {
  FuelEntryDB,
  FuelEntryInput,
  EntryListResponse,
  BulkImportResult,
  DetailedStats,
} from '../types/FuelEntry';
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
 *   [{ loc: ['body', 'liters'], msg: 'Value error, Liters cannot exceed 200.' }].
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
  if (init.body !== undefined) headers.set('Content-Type', 'application/json');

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

// --- Entries ---

/** Create a new fuel entry. */
export const createEntry = (entry: FuelEntryInput): Promise<FuelEntryDB> =>
  request<FuelEntryDB>('/entries/', json('POST', entry));

/** Import many entries in one request. Invalid rows are skipped and reported. */
export const bulkImportEntries = (entries: FuelEntryInput[]): Promise<BulkImportResult> =>
  request<BulkImportResult>('/entries/bulk', json('POST', entries));

/**
 * Fetch all fuel entries.
 * Pass an AbortSignal to cancel the request (e.g. when a view unmounts).
 */
export const getEntries = (signal?: AbortSignal): Promise<EntryListResponse> =>
  request<EntryListResponse>('/entries/', { signal });

/** Update an existing fuel entry. */
export const updateEntry = (id: number, entry: FuelEntryInput): Promise<FuelEntryDB> =>
  request<FuelEntryDB>(`/entries/${id}`, json('PUT', entry));

/** Delete a fuel entry by ID. */
export const deleteEntry = (id: number): Promise<void> =>
  request<void>(`/entries/${id}`, { method: 'DELETE' });

/**
 * Fetch detailed statistics.
 * Pass an AbortSignal to cancel the request (e.g. when a view unmounts).
 */
export const getDetailedStats = (signal?: AbortSignal): Promise<DetailedStats> =>
  request<DetailedStats>('/stats/', { signal });

/** Delete all of the signed-in user's entries; the password must be confirmed (403 if wrong). */
export const purgeEntries = (password: string): Promise<void> =>
  request<void>('/entries/', json('DELETE', { password }));

// --- Vehicle ---

/** The user's vehicle: name, display units and currency (created with defaults if missing). */
export const getVehicle = (): Promise<Vehicle> => request<Vehicle>('/vehicle');

/** Change the vehicle's name, units or currency; stored entries do not change. */
export const updateVehicle = (settings: VehicleSettings): Promise<Vehicle> =>
  request<Vehicle>('/vehicle', json('PUT', settings));

// --- Account ---

/** Everything stored about the signed-in user: account details and all entries. */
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

/** Delete the account and all its entries (the password is required). */
export const deleteAccount = (password: string): Promise<void> =>
  request<void>('/account', json('DELETE', { password }));
