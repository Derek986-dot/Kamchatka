/**
 * One row of the vehicle fleet table (stage 7в of the guide).
 *
 * Field names follow the Russian column list from the guide: name, count,
 * capacity, blade width, service/transit speed, max slope, costs, shift and
 * the starting base / finish references.
 */
export interface VehicleType {
  id: string;
  name: string;
  /** How many vehicles of this type are available. */
  count: number;
  /** Body capacity in cubic metres. */
  capacityM3: number;
  /** Plow blade width in metres. */
  bladeWidthM: number;
  /** Working speed in km/h. */
  serviceSpeedKmh: number;
  /** Travel (deadhead) speed in km/h. */
  transitSpeedKmh: number;
  /** Maximum slope the vehicle can work on, in degrees. */
  maxSlopeDeg: number;
  /** Fixed cost of using the vehicle at all. */
  fixedCost: number;
  /** Cost per working hour. */
  hourCost: number;
  /** Shift start as `"HH:MM"`. */
  shiftStart: string;
  /** Shift length in hours. */
  shiftDurationH: number;
  /** Id of the starting depot from the scenario's `depots` list. */
  baseId?: string;
  /** Id of the finish point from the scenario's `finishes` list. */
  finishId?: string;
}
