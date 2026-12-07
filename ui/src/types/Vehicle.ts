// ui/src/types/Vehicle.ts
import type { DistanceUnit, EfficiencyUnit, VolumeUnit } from '../utils/units';

/** The user's car and the units and currency the app shows (GET/PUT /vehicle). */
export interface VehicleSettings {
  name: string;
  distance_unit: DistanceUnit;
  volume_unit: VolumeUnit;
  efficiency_unit: EfficiencyUnit;
  /** ISO 4217 code, e.g. ILS */
  currency: string;
}

export interface Vehicle extends VehicleSettings {
  id: number;
}
