import type { FeatureCollection, LineString, Point } from "geojson";
import type { GpsPoint, Plan } from "./api";

export type SegmentKind = "travel" | "work" | "wait" | "load" | "dump";
export type LonLat = [number, number];

export interface Segment {
  kind: SegmentKind;
  start_s: number;
  end_s: number;
  edge_id?: string;
  street?: string;
  pass?: number;
  from_node?: number | string;
  to_node?: number | string;
  geometry: LonLat[];
}

export interface Vehicle {
  id: string;
  class: string;
  color: string;
  timeline: Segment[];
}

export interface Deviation {
  id: string;
  edge_id: string;
  street: string;
  vehicle?: string;
  planned_street?: string;
  /** Плановое/фактическое ребро — основа обучения edge policy (WP3). */
  planned_edge_id?: string;
  actual_edge_id?: string;
  geometry: LonLat[];
  reason: string;
  time_s: number;
  comment?: string;
  note?: string;
  status: "new" | "saved";
}

export const SHIFT_END_S = 8 * 3600;

export const KIND_LABEL: Record<SegmentKind, string> = {
  travel: "проезд",
  work: "уборка",
  wait: "ожидание",
  load: "погрузка",
  dump: "разгрузка",
};

const KIND_COLOR: Record<SegmentKind, string> = {
  travel: "#B9C2D0",
  work: "#FFCC00",
  wait: "#E6E0D6",
  load: "#12A05C",
  dump: "#8A4FFF",
};

export function kindColor(kind: SegmentKind): string {
  return KIND_COLOR[kind];
}

export function fmtClock(seconds: number): string {
  const total = Math.max(0, Math.round(seconds));
  const h = Math.floor(total / 3600);
  const m = Math.floor((total % 3600) / 60);
  return `${String(h).padStart(2, "0")}:${String(m).padStart(2, "0")}`;
}

export function segmentAt(vehicle: Vehicle, time: number): Segment | null {
  if (!vehicle.timeline.length) return null;
  return (
    vehicle.timeline.find((s) => time >= s.start_s && time < s.end_s) ??
    vehicle.timeline[vehicle.timeline.length - 1]
  );
}

export function positionAt(vehicle: Vehicle, time: number): LonLat | null {
  const segment = segmentAt(vehicle, time);
  if (!segment || segment.geometry.length < 2) return null;
  const span = Math.max(1, segment.end_s - segment.start_s);
  const f = Math.min(1, Math.max(0, (time - segment.start_s) / span));
  return pointAlong(segment.geometry, f);
}

const METERS_PER_DEGREE = 111_320;

function segmentLength(a: LonLat, b: LonLat): number {
  const lat = ((a[1] + b[1]) / 2) * (Math.PI / 180);
  const dx = (b[0] - a[0]) * METERS_PER_DEGREE * Math.cos(lat);
  const dy = (b[1] - a[1]) * METERS_PER_DEGREE;
  return Math.hypot(dx, dy);
}

/** Position at [0..1] of the polyline length, following the real road shape. */
export function pointAlong(coordinates: LonLat[], fraction: number): LonLat {
  if (coordinates.length === 1) return coordinates[0];
  const lengths = coordinates.map((point, index) =>
    index === 0 ? 0 : segmentLength(coordinates[index - 1], point),
  );
  const total = lengths.reduce((sum, value) => sum + value, 0);
  if (total <= 0) return coordinates[0];
  let remaining = Math.min(1, Math.max(0, fraction)) * total;
  for (let index = 1; index < coordinates.length; index += 1) {
    if (remaining <= lengths[index] || index === coordinates.length - 1) {
      const share = lengths[index] > 0 ? remaining / lengths[index] : 0;
      const a = coordinates[index - 1];
      const b = coordinates[index];
      return [a[0] + (b[0] - a[0]) * share, a[1] + (b[1] - a[1]) * share];
    }
    remaining -= lengths[index];
  }
  return coordinates[coordinates.length - 1];
}

const PLAN_COLORS = [
  "#FC3F1D", "#1E6FFF", "#12A05C", "#8A4FFF", "#E0A100", "#0E9AA7",
  "#C2410C", "#2563EB", "#059669", "#7C3AED", "#DB2777", "#0891B2",
];

/** Adapt a real shiftplan plan.json (edge geometry from the city graph). */
export function vehiclesFromPlan(plan: Plan): Vehicle[] {
  const source = Array.isArray(plan?.vehicles) ? plan.vehicles : [];
  return source.map((vehicle, index) => ({
    id: vehicle.id,
    class: vehicle.class,
    color: PLAN_COLORS[index % PLAN_COLORS.length],
    timeline: (Array.isArray(vehicle.timeline) ? vehicle.timeline : [])
      .map((segment) => {
        const geometry = segment.geometry;
        let coordinates: LonLat[] = [];
        if (geometry?.type === "LineString" && Array.isArray(geometry.coordinates)) {
          coordinates = geometry.coordinates as LonLat[];
        } else if (geometry?.type === "Point" && Array.isArray(geometry.coordinates)) {
          const point = geometry.coordinates as unknown as LonLat;
          coordinates = [point, point];
        }
        return {
          kind: segment.kind as SegmentKind,
          start_s: Number(segment.start_s) || 0,
          end_s: Number(segment.end_s) || 0,
          edge_id: segment.edge_id,
          street: segment.street,
          pass: segment.pass,
          from_node: segment.from_node,
          to_node: segment.to_node,
          geometry: coordinates,
        };
      })
      .filter((segment) => segment.geometry.length >= 1)
      .sort((a, b) => a.start_s - b.start_s),
  }));
}

const route = (coords: LonLat[]): LonLat[] => coords;

export const demoVehicles: Vehicle[] = [
  {
    id: "П-01",
    class: "plow",
    color: "#FC3F1D",
    timeline: [
      { kind: "travel", start_s: 0, end_s: 1500, from_node: 1, to_node: 10, geometry: route([[158.6005, 53.0008], [158.6091, 53.0042]]) },
      { kind: "work", start_s: 1500, end_s: 3300, edge_id: "E-101", street: "ул. Ленинская", pass: 1, geometry: route([[158.6091, 53.0042], [158.6192, 53.0071]]) },
      { kind: "work", start_s: 3300, end_s: 5100, edge_id: "E-102", street: "ул. Ленинская", pass: 2, geometry: route([[158.6192, 53.0071], [158.6293, 53.0102]]) },
      { kind: "load", start_s: 5100, end_s: 5700, edge_id: "E-102", street: "ул. Ленинская", geometry: route([[158.6293, 53.0102], [158.6293, 53.0102]]) },
      { kind: "travel", start_s: 5700, end_s: 6900, from_node: 20, to_node: 31, geometry: route([[158.6293, 53.0102], [158.6370, 53.0138]]) },
      { kind: "work", start_s: 6900, end_s: 8400, edge_id: "E-201", street: "ул. Рябиновая", pass: 1, geometry: route([[158.6370, 53.0138], [158.6482, 53.0161]]) },
      { kind: "dump", start_s: 8400, end_s: 9300, geometry: route([[158.6482, 53.0161], [158.6570, 53.0188]]) },
    ],
  },
  {
    id: "П-02",
    class: "plow",
    color: "#1E6FFF",
    timeline: [
      { kind: "travel", start_s: 0, end_s: 2100, geometry: route([[158.5960, 53.0120], [158.6060, 53.0100]]) },
      { kind: "work", start_s: 2100, end_s: 4200, edge_id: "E-301", street: "ул. Советская", pass: 1, geometry: route([[158.6060, 53.0100], [158.6170, 53.0088]]) },
      { kind: "wait", start_s: 4200, end_s: 4800, geometry: route([[158.6170, 53.0088], [158.6170, 53.0088]]) },
      { kind: "work", start_s: 4800, end_s: 6900, edge_id: "E-302", street: "ул. Советская", pass: 2, geometry: route([[158.6170, 53.0088], [158.6280, 53.0093]]) },
      { kind: "travel", start_s: 6900, end_s: 8100, geometry: route([[158.6280, 53.0093], [158.6360, 53.0110]]) },
      { kind: "work", start_s: 8100, end_s: 10200, edge_id: "E-303", street: "ул. Партизанская", pass: 1, geometry: route([[158.6360, 53.0110], [158.6460, 53.0122]]) },
    ],
  },
  {
    id: "Погрузчик-01",
    class: "loader",
    color: "#12A05C",
    timeline: [
      { kind: "travel", start_s: 0, end_s: 900, geometry: route([[158.6192, 53.0071], [158.6205, 53.0075]]) },
      { kind: "load", start_s: 900, end_s: 2400, edge_id: "E-101", street: "ул. Ленинская", geometry: route([[158.6205, 53.0075], [158.6205, 53.0075]]) },
      { kind: "travel", start_s: 2400, end_s: 3000, geometry: route([[158.6205, 53.0075], [158.6280, 53.0093]]) },
      { kind: "load", start_s: 3000, end_s: 4800, edge_id: "E-302", street: "ул. Советская", geometry: route([[158.6280, 53.0093], [158.6280, 53.0093]]) },
      { kind: "load", start_s: 4800, end_s: 6600, edge_id: "E-102", street: "ул. Ленинская", geometry: route([[158.6280, 53.0093], [158.6280, 53.0093]]) },
      { kind: "travel", start_s: 6600, end_s: 7200, geometry: route([[158.6280, 53.0093], [158.6205, 53.0075]]) },
    ],
  },
  {
    id: "Самосвал-01",
    class: "truck",
    color: "#8A4FFF",
    timeline: [
      { kind: "travel", start_s: 600, end_s: 1800, geometry: route([[158.6205, 53.0075], [158.6360, 53.0110]]) },
      { kind: "load", start_s: 1800, end_s: 2400, edge_id: "E-101", street: "ул. Ленинская", geometry: route([[158.6360, 53.0110], [158.6360, 53.0110]]) },
      { kind: "travel", start_s: 2400, end_s: 3900, geometry: route([[158.6360, 53.0110], [158.6570, 53.0188]]) },
      { kind: "dump", start_s: 3900, end_s: 4500, geometry: route([[158.6570, 53.0188], [158.6570, 53.0188]]) },
      { kind: "travel", start_s: 4500, end_s: 6000, geometry: route([[158.6570, 53.0188], [158.6360, 53.0110]]) },
      { kind: "load", start_s: 6000, end_s: 6600, edge_id: "E-302", street: "ул. Советская", geometry: route([[158.6360, 53.0110], [158.6360, 53.0110]]) },
      { kind: "travel", start_s: 6600, end_s: 8100, geometry: route([[158.6360, 53.0110], [158.6570, 53.0188]]) },
      { kind: "dump", start_s: 8100, end_s: 8700, geometry: route([[158.6570, 53.0188], [158.6570, 53.0188]]) },
    ],
  },
];

export const demoDeviations: Deviation[] = [
  {
    id: "D-001",
    edge_id: "E-201",
    street: "ул. Рябиновая",
    geometry: [[158.6400, 53.0145], [158.6430, 53.0152]],
    reason: "traffic",
    time_s: 7800,
    status: "new",
  },
  {
    id: "D-002",
    edge_id: "E-303",
    street: "ул. Партизанская",
    geometry: [[158.6400, 53.0116], [158.6430, 53.0119]],
    reason: "equipment",
    time_s: 9300,
    status: "new",
  },
];

export const demoBaseGraph: FeatureCollection<LineString> = {
  type: "FeatureCollection",
  features: [
    { type: "Feature", properties: {}, geometry: { type: "LineString", coordinates: [[158.5900, 53.0050], [158.6100, 53.0040], [158.6300, 53.0045], [158.6500, 53.0060]] } },
    { type: "Feature", properties: {}, geometry: { type: "LineString", coordinates: [[158.5950, 53.0150], [158.6150, 53.0140], [158.6350, 53.0135], [158.6550, 53.0145]] } },
    { type: "Feature", properties: {}, geometry: { type: "LineString", coordinates: [[158.6000, 53.0000], [158.6050, 53.0100], [158.6070, 53.0200]] } },
    { type: "Feature", properties: {}, geometry: { type: "LineString", coordinates: [[158.6250, 53.0010], [158.6270, 53.0110], [158.6290, 53.0200]] } },
    { type: "Feature", properties: {}, geometry: { type: "LineString", coordinates: [[158.6480, 53.0020], [158.6500, 53.0120], [158.6520, 53.0210]] } },
  ],
};

export function routeFeatures(vehicles: Vehicle[], selected: string | null) {
  const features = vehicles.flatMap((vehicle) =>
    vehicle.timeline
      .filter((segment) => segment.geometry.length >= 2)
      .map((segment) => ({
        type: "Feature" as const,
        properties: {
          vehicle: vehicle.id,
          color: vehicle.color,
          selected: vehicle.id === selected,
          kind: segment.kind,
        },
        geometry: {
          type: "LineString" as const,
          coordinates: segment.geometry,
        },
      })),
  );
  return { type: "FeatureCollection" as const, features };
}

export function deviationFeatures(deviations: Deviation[]) {
  return {
    type: "FeatureCollection" as const,
    features: deviations.map((deviation) => ({
      type: "Feature" as const,
      properties: { id: deviation.id, reason: deviation.reason },
      geometry: { type: "LineString" as const, coordinates: deviation.geometry },
    })),
  };
}

export function selectedPosition(vehicle: Vehicle | undefined, time: number): { point: Point; label: string } | null {
  if (!vehicle) return null;
  const position = positionAt(vehicle, time);
  if (!position) return null;
  return {
    point: { type: "Point", coordinates: position },
    label: vehicle.id,
  };
}


// ---------------------------------------------------------------------------
// Human-friendly formatting and shift-level statistics.

export const CLASS_LABEL: Record<string, string> = {
  plow: "плуг",
  loader: "погрузчик",
  truck: "самосвал",
};

export function classLabel(value: string): string {
  return CLASS_LABEL[value] ?? value;
}

function parseShiftStart(shiftStart?: string | null): Date | null {
  if (!shiftStart) return null;
  const date = new Date(shiftStart);
  return Number.isNaN(date.getTime()) ? null : date;
}

export function fmtDateTime(shiftStart?: string | null): string {
  const date = parseShiftStart(shiftStart);
  if (!date) return shiftStart ?? "—";
  const dd = String(date.getDate()).padStart(2, "0");
  const mm = String(date.getMonth() + 1).padStart(2, "0");
  const hh = String(date.getHours()).padStart(2, "0");
  const mi = String(date.getMinutes()).padStart(2, "0");
  return `${dd}.${mm}.${date.getFullYear()} ${hh}:${mi}`;
}

/** Clock label of `seconds` from the shift start (absolute wall clock). */
export function fmtShiftClock(shiftStart: string | null | undefined, seconds: number): string {
  const date = parseShiftStart(shiftStart);
  if (!date) return fmtClock(seconds);
  const at = new Date(date.getTime() + Math.max(0, seconds) * 1000);
  const hh = String(at.getHours()).padStart(2, "0");
  const mi = String(at.getMinutes()).padStart(2, "0");
  return `${hh}:${mi}`;
}

/** Absolute day offset from the shift start (0 = same day, 1 = next day). */
export function shiftDayOffset(shiftStart: string | null | undefined, seconds: number): number {
  const date = parseShiftStart(shiftStart);
  if (!date) return 0;
  const at = new Date(date.getTime() + Math.max(0, seconds) * 1000);
  const startMidnight = new Date(date.getFullYear(), date.getMonth(), date.getDate()).getTime();
  const atMidnight = new Date(at.getFullYear(), at.getMonth(), at.getDate()).getTime();
  return Math.round((atMidnight - startMidnight) / 86_400_000);
}

export function fmtShiftTick(shiftStart: string | null | undefined, seconds: number): string {
  const clock = fmtShiftClock(shiftStart, seconds);
  const offset = shiftDayOffset(shiftStart, seconds);
  return offset > 0 ? `${clock} +${offset}д` : clock;
}

export function fmtShiftDateTime(shiftStart: string | null | undefined, seconds: number): string {
  const date = parseShiftStart(shiftStart);
  if (!date) return fmtClock(seconds);
  const at = new Date(date.getTime() + Math.max(0, seconds) * 1000);
  const dd = String(at.getDate()).padStart(2, "0");
  const mm = String(at.getMonth() + 1).padStart(2, "0");
  return `${dd}.${mm}.${at.getFullYear()} ${fmtShiftClock(shiftStart, seconds)}`;
}

/** "24.11.2026 20:00 → 25.11.2026 03:21" (date repeated only across midnight). */
export function fmtShiftWindow(shiftStart: string | null | undefined, seconds: number): string {
  const offset = shiftDayOffset(shiftStart, seconds);
  if (offset === 0) return fmtShiftClock(shiftStart, seconds);
  const at = parseShiftStart(shiftStart);
  if (!at) return fmtClock(seconds);
  const end = new Date(at.getTime() + Math.max(0, seconds) * 1000);
  const dd = String(end.getDate()).padStart(2, "0");
  const mm = String(end.getMonth() + 1).padStart(2, "0");
  return `${dd}.${mm}.${end.getFullYear()} ${fmtShiftClock(shiftStart, seconds)} (+${offset} дн.)`;
}

export function plural(count: number, forms: [string, string, string]): string {
  const value = Math.abs(Math.trunc(count)) % 100;
  const last = value % 10;
  if (value > 10 && value < 20) return forms[2];
  if (last === 1) return forms[0];
  if (last >= 2 && last <= 4) return forms[1];
  return forms[2];
}


export function fmtDuration(seconds: number): string {
  const total = Math.max(0, Math.round(seconds));
  const h = Math.floor(total / 3600);
  const m = Math.round((total % 3600) / 60);
  if (h <= 0) return `${m} мин`;
  return `${h} ч ${String(m).padStart(2, "0")} мин`;
}

export function polylineLengthMeters(coordinates: LonLat[]): number {
  let total = 0;
  for (let index = 1; index < coordinates.length; index += 1) {
    total += segmentLength(coordinates[index - 1], coordinates[index]);
  }
  return total;
}

export interface PlanStats {
  vehicles: number;
  shiftEndS: number;
  workS: number;
  travelS: number;
  waitS: number;
  loadS: number;
  dumpS: number;
  loads: number;
  dumps: number;
  loaderLoads: number;
  truckLoads: number;
  workKm: number;
  totalKm: number;
}

export function planStats(vehicles: Vehicle[]): PlanStats {
  const stats: PlanStats = {
    vehicles: vehicles.length,
    shiftEndS: 0,
    workS: 0,
    travelS: 0,
    waitS: 0,
    loadS: 0,
    dumpS: 0,
    loads: 0,
    dumps: 0,
    loaderLoads: 0,
    truckLoads: 0,
    workKm: 0,
    totalKm: 0,
  };
  for (const vehicle of vehicles) {
    for (const segment of vehicle.timeline) {
      const duration = Math.max(0, segment.end_s - segment.start_s);
      const meters = polylineLengthMeters(segment.geometry);
      stats.totalKm += meters / 1000;
      if (segment.end_s > stats.shiftEndS) stats.shiftEndS = segment.end_s;
      if (segment.kind === "work") {
        stats.workS += duration;
        stats.workKm += meters / 1000;
      } else if (segment.kind === "travel") stats.travelS += duration;
      else if (segment.kind === "wait") stats.waitS += duration;
      else if (segment.kind === "load") {
        stats.loadS += duration;
        stats.loads += 1;
        if (vehicle.class === "loader") stats.loaderLoads += 1;
        else stats.truckLoads += 1;
      } else if (segment.kind === "dump") {
        stats.dumpS += duration;
        stats.dumps += 1;
      }
    }
  }
  return stats;
}

export interface WorkStreetRow {
  street: string;
  minutes: number;
  passes: number;
  start_s: number;
  end_s: number;
}

/** Streets a vehicle actually cleans, in first-visit order. */
export function workStreets(vehicle: Vehicle): WorkStreetRow[] {
  const rows = new Map<string, { seconds: number; passes: Set<number>; start_s: number; end_s: number }>();
  for (const segment of vehicle.timeline) {
    if (segment.kind !== "work") continue;
    const street = (segment.street ?? "").trim() || "Участок без названия";
    const row = rows.get(street) ?? {
      seconds: 0,
      passes: new Set<number>(),
      start_s: segment.start_s,
      end_s: segment.end_s,
    };
    row.seconds += Math.max(0, segment.end_s - segment.start_s);
    row.start_s = Math.min(row.start_s, segment.start_s);
    row.end_s = Math.max(row.end_s, segment.end_s);
    const passNumber = Number(segment.pass);
    row.passes.add(segment.pass != null && Number.isFinite(passNumber) ? passNumber + 1 : 1);
    rows.set(street, row);
  }
  return [...rows.entries()].map(([street, row]) => ({
    street,
    minutes: row.seconds / 60,
    passes: row.passes.size,
    start_s: row.start_s,
    end_s: row.end_s,
  }));
}

/** How many passes the plan actually performs (1-based). */
export function passesCount(vehicles: Vehicle[]): number {
  let max = 0;
  for (const vehicle of vehicles) {
    for (const segment of vehicle.timeline) {
      if (segment.kind !== "work" || segment.pass == null) continue;
      const passNumber = Number(segment.pass);
      if (Number.isFinite(passNumber)) max = Math.max(max, passNumber + 1);
    }
  }
  return max;
}

// ---------------------------------------------------------------------------
// GPS import and plan coverage.

function toXY(point: LonLat, lat: number): [number, number] {
  return [
    point[0] * METERS_PER_DEGREE * Math.cos((lat * Math.PI) / 180),
    point[1] * METERS_PER_DEGREE,
  ];
}

function pointToPolylineMeters(point: LonLat, line: LonLat[]): number {
  if (!line.length) return Infinity;
  if (line.length === 1) return segmentLength(point, line[0]);
  let best = Infinity;
  for (let index = 1; index < line.length; index += 1) {
    const a = line[index - 1];
    const b = line[index];
    const midLat = (a[1] + b[1] + point[1]) / 3;
    const [px, py] = toXY(point, midLat);
    const [ax, ay] = toXY(a, midLat);
    const [bx, by] = toXY(b, midLat);
    const dx = bx - ax;
    const dy = by - ay;
    const lengthSq = dx * dx + dy * dy;
    const t = lengthSq > 0 ? Math.max(0, Math.min(1, ((px - ax) * dx + (py - ay) * dy) / lengthSq)) : 0;
    best = Math.min(best, Math.hypot(px - (ax + dx * t), py - (ay + dy * t)));
  }
  return best;
}

function pointNearLine(point: LonLat, line: LonLat[], thresholdM: number): boolean {
  // Cheap bbox reject first; GPS and work geometry are dense.
  const pad = thresholdM / (METERS_PER_DEGREE * 0.6);
  let minLon = Infinity, minLat = Infinity, maxLon = -Infinity, maxLat = -Infinity;
  for (const [lon, lat] of line) {
    if (lon < minLon) minLon = lon;
    if (lon > maxLon) maxLon = lon;
    if (lat < minLat) minLat = lat;
    if (lat > maxLat) maxLat = lat;
  }
  if (
    point[0] < minLon - pad || point[0] > maxLon + pad ||
    point[1] < minLat - pad || point[1] > maxLat + pad
  ) {
    return false;
  }
  return pointToPolylineMeters(point, line) <= thresholdM;
}

export interface CoverageStats {
  planned: number;
  covered: number;
  percent: number;
  gpsPoints: number;
}

/** Share of planned work segments with at least one GPS fix nearby. */
export function gpsCoverage(vehicles: Vehicle[], gps: GpsPoint[], thresholdM = 45): CoverageStats {
  const work = vehicles.flatMap((vehicle) =>
    vehicle.timeline.filter((segment) => segment.kind === "work" && segment.geometry.length >= 2),
  );
  if (!work.length) return { planned: 0, covered: 0, percent: 0, gpsPoints: gps.length };
  const covered = work.filter((segment) =>
    gps.some((point) => pointNearLine([point.lon, point.lat], segment.geometry, thresholdM)),
  ).length;
  return {
    planned: work.length,
    covered,
    percent: Math.round((covered / work.length) * 100),
    gpsPoints: gps.length,
  };
}

export interface GpsDerivation {
  deviations: Deviation[];
  matched: boolean;
}

/** Build deviations from a real GPS file: planned work without a nearby fix. */
export function deriveGpsDeviations(
  vehicles: Vehicle[],
  gps: GpsPoint[],
  thresholdM = 45,
  limit = 30,
): GpsDerivation {
  const work = vehicles.flatMap((vehicle) =>
    vehicle.timeline
      .filter((segment) => segment.kind === "work" && segment.geometry.length >= 2)
      .map((segment) => ({ vehicle, segment })),
  );
  if (!work.length || !gps.length) return { deviations: [], matched: false };
  const uncovered = work.filter(
    ({ segment }) =>
      !gps.some((point) => pointNearLine([point.lon, point.lat], segment.geometry, thresholdM)),
  );
  // Nothing matched at all: the file is probably from another district or shift.
  if (uncovered.length === work.length) return { deviations: [], matched: false };

  const groups = new Map<string, { vehicle: Vehicle; segment: Segment; count: number }>();
  for (const { vehicle, segment } of uncovered) {
    const key = `${vehicle.id}|${segment.street ?? segment.edge_id ?? "?"}`;
    const group = groups.get(key);
    if (group) group.count += 1;
    else groups.set(key, { vehicle, segment, count: 1 });
  }

  const deviations = [...groups.values()].slice(0, limit).map((group, index) => ({
    id: `G-${String(index + 1).padStart(3, "0")}`,
    edge_id: group.segment.edge_id ?? "—",
    street: group.segment.street ?? "Участок без названия",
    vehicle: group.vehicle.id,
    planned_street: group.segment.street,
    planned_edge_id: group.segment.edge_id,
    geometry: group.segment.geometry,
    reason: "missing_pass",
    time_s: group.segment.start_s,
    note: group.count > 1 ? `Пропущено участков: ${group.count}` : undefined,
    status: "new" as const,
  }));
  return { deviations, matched: true };
}

export interface ParsedGps {
  points: GpsPoint[];
  skipped: number;
}
function splitCsvLine(line: string, delimiter: string): string[] {
  const cells: string[] = [];
  let current = "";
  let quoted = false;
  for (let index = 0; index < line.length; index += 1) {
    const char = line[index];
    if (char === '"') {
      if (quoted && line[index + 1] === '"') {
        current += '"';
        index += 1;
      } else quoted = !quoted;
    } else if (char === delimiter && !quoted) {
      cells.push(current);
      current = "";
    } else current += char;
  }
  cells.push(current);
  return cells.map((cell) => cell.trim());
}

/** Parse a GPS CSV/JSON file into map points; tolerant to column order. */
export function parseGps(text: string): ParsedGps {
  const trimmed = text.replace(/^\uFEFF/, "").trim();
  if (!trimmed) return { points: [], skipped: 0 };
  if (trimmed.startsWith("[") || trimmed.startsWith("{")) {
    try {
      const payload = JSON.parse(trimmed) as unknown;
      const list = Array.isArray(payload)
        ? payload
        : (payload as { points?: unknown; gps?: unknown }).points ??
          (payload as { points?: unknown; gps?: unknown }).gps;
      if (!Array.isArray(list)) return { points: [], skipped: 0 };
      const points: GpsPoint[] = [];
      let skipped = 0;
      for (const item of list as Array<Record<string, unknown>>) {
        const lon = Number(item.lon ?? item.lng ?? item.longitude);
        const lat = Number(item.lat ?? item.latitude);
        const vehicle = String(item.vehicle ?? item.vehicle_id ?? item.tracker_id ?? "GPS");
        const rawT = Number(item.t ?? item.time_s ?? item.time);
        if (!Number.isFinite(lon) || !Number.isFinite(lat) || !Number.isFinite(rawT)) {
          skipped += 1;
          continue;
        }
        points.push({ vehicle, t: rawT, lon, lat });
      }
      return { points, skipped };
    } catch {
      return { points: [], skipped: 0 };
    }
  }

  const lines = trimmed.split(/\r?\n/).filter((line) => line.trim().length > 0);
  if (lines.length < 2) return { points: [], skipped: 0 };
  const delimiter = [",", ";", "\t"]
    .map((value) => ({ value, count: lines[0].split(value).length }))
    .sort((a, b) => b.count - a.count)[0].value;
  const header = splitCsvLine(lines[0], delimiter).map((cell) => cell.toLowerCase());
  const find = (patterns: RegExp[]) => header.findIndex((cell) => patterns.some((re) => re.test(cell)));
  const latIndex = find([/^lat/, /latitude/, /широт/]);
  const lonIndex = find([/^lon/, /^lng/, /longitude/, /долгот/]);
  const timeIndex = find([/timestamp/, /^time/, /^utc/, /дата/]);
  const vehicleIndex = find([/tracker/, /vehicle/, /unit/, /машин/]);
  if (latIndex < 0 || lonIndex < 0) return { points: [], skipped: lines.length - 1 };

  const rows: Array<{ vehicle: string; lon: number; lat: number; ms: number | null; order: number }> = [];
  let skipped = 0;
  for (let index = 1; index < lines.length; index += 1) {
    const cells = splitCsvLine(lines[index], delimiter);
    const lon = Number(cells[lonIndex]);
    const lat = Number(cells[latIndex]);
    if (!Number.isFinite(lon) || !Number.isFinite(lat) || Math.abs(lon) > 180 || Math.abs(lat) > 90) {
      skipped += 1;
      continue;
    }
    const ms = timeIndex >= 0 ? Date.parse(cells[timeIndex] ?? "") : NaN;
    rows.push({
      vehicle: (vehicleIndex >= 0 ? cells[vehicleIndex] : "") || "GPS",
      lon,
      lat,
      ms: Number.isFinite(ms) ? ms : null,
      order: index,
    });
  }
  const times = rows.map((row) => row.ms).filter((value): value is number => value != null);
  const base = times.length ? Math.min(...times) : null;
  let lastT = 0;
  const points: GpsPoint[] = rows.map((row) => {
    const t = base != null && row.ms != null ? (row.ms - base) / 1000 : (lastT += 10, lastT);
    lastT = t;
    return { vehicle: row.vehicle, t, lon: row.lon, lat: row.lat };
  });
  return { points, skipped };
}
