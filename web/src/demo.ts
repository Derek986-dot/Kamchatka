import type { FeatureCollection, LineString, Point } from "geojson";
import type { Plan } from "./api";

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
  geometry: LonLat[];
  reason: string;
  time_s: number;
  comment?: string;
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
