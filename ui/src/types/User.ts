// ui/src/types/User.ts
// Generated from the backend's models (see FuelEntry.ts and src/types/api.ts).
import type { components } from './api';

/**
 * The signed-in user, as returned by /auth/login and /auth/me. `is_demo`: the
 * shared demo account, whose password cannot be changed and which cannot be deleted.
 */
export type User = components['schemas']['UserOut'];

/** Everything stored about the user, as downloaded from the Account page. */
export type AccountExport = components['schemas']['AccountExport'];
