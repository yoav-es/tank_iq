// ui/src/types/Vehicle.ts
import type { DistanceUnit, EfficiencyUnit, VolumeUnit } from '../utils/units';

/** One of the user's cars, and the units and currency its fill-ups are shown in (/vehicles). */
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
