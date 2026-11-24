import type { FeatureCollection, LineString, Point } from "geojson";

export interface Health {
  status: string;
  api_version: string;
  default_engine: string;
  engines: string[];
  hgs?: { available: boolean; path: string | null };
}

export interface PlanGeometry {
  type: "LineString" | "Point";
  coordinates: [number, number] | [number, number][];
}

export interface PlanSegment {
  kind: string;
  start_s: number;
  end_s: number;
  edge_id?: string;
  street?: string;
  pass?: number;
  from_node?: number | string;
  to_node?: number | string;
  geometry?: PlanGeometry | null;
}

export interface PlanVehicle {
  id: string;
  class: string;
  timeline: PlanSegment[];
}

export interface PlanDump {
  node: number | string;
  name: string;
  lon: number;
  lat: number;
  polygon: [number, number][];
}

export interface PlanLoadPoint {
  node: number | string;
  name: string;
  lon: number;
  lat: number;
}

export interface PlanMeta {
  snow_cm?: number;
  /** Конвейерный план (`/api/plan`) кладёт полигон и точки погрузки внутрь meta. */
  dump?: PlanDump;
  depot?: PlanLoadPoint;
  load_points?: PlanLoadPoint[];
  [key: string]: unknown;
}

export interface Plan {
  vehicles: PlanVehicle[];
  depot?: PlanLoadPoint;
  dump?: PlanDump;
  load_points?: PlanLoadPoint[];
  meta?: PlanMeta;
}

export interface GpsPoint {
  vehicle: string;
  t: number;
  lon: number;
  lat: number;
}

export interface GpsDeviation {
  id: string;
  edge_id: string;
  street: string;
  vehicle?: string;
  planned_street?: string;
  geometry: [number, number][];
  reason: string;
  time_s: number;
  comment?: string;
  status: "new" | "saved";
}

export interface AnalyticsDemo {
  vehicles: string[];
  gps: GpsPoint[];
  deviations: GpsDeviation[];
}

export interface Contractor {
  id: string;
  name: string;
  district: LonLatBbox;
  plows: number;
  loaders: number;
  trucks: number;
  color?: string;
}

export interface BuildRequest {
  contractor_id: string;
  bbox?: LonLatBbox;
  snow_cm?: number;
  engine?: string;
  shift_start?: string;
  ways_per_plow?: number;
}

export interface BuildResult {
  contractor: Contractor;
  bbox: LonLatBbox;
  plan: Plan;
  analytics: AnalyticsDemo;
  engine?: string;
}

export type LonLatBbox = [number, number, number, number];

/**
 * Таймауты запросов. Без них зависший backend (HGS, разбор 50 МБ графа,
 * тайл-сервер) навсегда оставлял интерфейс в состоянии «Считаем план…».
 */
export const TIMEOUTS = {
  health: 5_000,
  demo: 20_000,
  graph: 30_000,
  contractors: 10_000,
  build: 180_000,
} as const;

function timeoutSignal(ms: number) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), ms);
  return { signal: controller.signal, done: () => clearTimeout(timer) };
}

function abortedError(ms: number): Error {
  return new Error(`backend не ответил за ${Math.round(ms / 1000)} с`);
}

export async function fetchHealth(): Promise<Health | null> {
  const { signal, done } = timeoutSignal(TIMEOUTS.health);
  try {
    const response = await fetch("/api/health", { signal });
    if (!response.ok) return null;
    return (await response.json()) as Health;
  } catch {
    return null;
  } finally {
    done();
  }
}

export async function fetchDemoPlan(): Promise<Plan | null> {
  const { signal, done } = timeoutSignal(TIMEOUTS.demo);
  try {
    const response = await fetch("/api/plans/demo", { signal });
    if (!response.ok) return null;
    const payload = (await response.json()) as { plan?: Plan } | Plan;
    const plan = "plan" in payload && payload.plan ? payload.plan : (payload as Plan);
    return Array.isArray(plan.vehicles) && plan.vehicles.length ? plan : null;
  } catch {
    return null;
  } finally {
    done();
  }
}

export async function fetchDemoAnalytics(): Promise<AnalyticsDemo | null> {
  const { signal, done } = timeoutSignal(TIMEOUTS.demo);
  try {
    const response = await fetch("/api/analytics/demo", { signal });
    if (!response.ok) return null;
    const payload = (await response.json()) as { demo?: AnalyticsDemo } | AnalyticsDemo;
    const demo = "demo" in payload && payload.demo ? payload.demo : (payload as AnalyticsDemo);
    return Array.isArray(demo.gps) ? demo : null;
  } catch {
    return null;
  } finally {
    done();
  }
}

export interface GraphQuery {
  maxEdges?: number;
  priorityMax?: number;
  simplify?: number;
  nodes?: boolean;
  signal?: AbortSignal;
}

export async function fetchGraphBbox(
  name: string,
  bbox: LonLatBbox,
  query: GraphQuery = {},
): Promise<FeatureCollection<LineString | Point> | null> {
  const params = new URLSearchParams({
    format: "geojson",
    bbox: bbox.map((value) => value.toFixed(6)).join(","),
    max_edges: String(query.maxEdges ?? 12000),
    priority_max: String(query.priorityMax ?? 2),
  });
  if (query.simplify != null) params.set("simplify", String(query.simplify));
  if (query.nodes) params.set("nodes", "1");
  const { signal, done } = timeoutSignal(TIMEOUTS.graph);
  try {
    const response = await fetch(
      `/api/maps/${encodeURIComponent(name)}?${params.toString()}`,
      { signal: query.signal ?? signal },
    );
    if (!response.ok) return null;
    return (await response.json()) as FeatureCollection<LineString | Point>;
  } catch {
    return null;
  } finally {
    done();
  }
}
export async function fetchContractors(): Promise<Contractor[]> {
  const { signal, done } = timeoutSignal(TIMEOUTS.contractors);
  try {
    const response = await fetch("/api/contractors", { signal });
    if (!response.ok) return [];
    const payload = (await response.json()) as { contractors?: Contractor[] };
    return Array.isArray(payload.contractors) ? payload.contractors : [];
  } catch {
    return [];
  } finally {
    done();
  }
}

export async function buildDemoPlan(request: BuildRequest): Promise<BuildResult | null> {
  const { signal, done } = timeoutSignal(TIMEOUTS.build);
  try {
    const response = await fetch("/api/plans/build", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(request),
      signal,
    });
    if (!response.ok) {
      const error = (await response.json().catch(() => null)) as
        | { error?: { message?: string } }
        | null;
      throw new Error(error?.error?.message ?? `HTTP ${response.status}`);
    }
    const payload = (await response.json()) as BuildResult & { ok: boolean };
    return payload?.plan ? payload : null;
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") {
      throw abortedError(TIMEOUTS.build);
    }
    throw error instanceof Error ? error : new Error(String(error));
  } finally {
    done();
  }
}


export interface EnginePlanResult {
  plan: Plan;
  metrics: Record<string, number>;
  engine: string;
  input_meta?: Record<string, unknown> | null;
}

export async function buildPlanFromExcel(
  file: File,
  engine: string,
  options: { time_limit_s?: number; seed?: number } = {},
): Promise<EnginePlanResult | null> {
  const buffer = await file.arrayBuffer();
  const bytes = new Uint8Array(buffer);
  let binary = "";
  const chunk = 0x8000;
  for (let index = 0; index < bytes.length; index += chunk) {
    binary += String.fromCharCode(...bytes.subarray(index, index + chunk));
  }
  const response = await fetch("/api/plan", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      input_xlsx_base64: btoa(binary),
      filename: file.name,
      engine,
      options,
    }),
  });
  const payload = (await response.json().catch(() => null)) as
    | (EnginePlanResult & { ok?: boolean; error?: { message?: string } })
    | null;
  if (!response.ok) {
    throw new Error(payload?.error?.message ?? `HTTP ${response.status}`);
  }
  return payload?.plan ? payload : null;
}
