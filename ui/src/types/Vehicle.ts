// ui/src/types/Vehicle.ts
// Generated from the backend's models (see FuelEntry.ts and src/types/api.ts).
import type { components } from './api';

/**
 * One of the user's cars (/vehicles): what it runs on (`energy`: fuel or
 * electric, fixed once the car has entries), and the units and currency (ISO
 * 4217, e.g. ILS) its entries are shown in. Its energy decides which units fit.
 */
export type VehicleSettings = components['schemas']['VehicleSettings'];

export type Vehicle = components['schemas']['VehicleOut'];
