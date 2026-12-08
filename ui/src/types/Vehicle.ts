// ui/src/types/Vehicle.ts
import type { AmountUnit, DistanceUnit, EfficiencyUnit, Energy } from '../utils/units';

/**
 * One of the user's cars (/vehicles): what it runs on, and the units and
 * currency its entries are shown in. Its energy decides which units fit.
 */
export interface VehicleSettings {
  name: string;
  /** fuel or electric; cannot change once the car has entries */
  energy: Energy;
  distance_unit: DistanceUnit;
  amount_unit: AmountUnit;
  efficiency_unit: EfficiencyUnit;
  /** ISO 4217 code, e.g. ILS */
  currency: string;
}

export interface Vehicle extends VehicleSettings {
  id: number;
}
