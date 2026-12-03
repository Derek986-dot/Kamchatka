import type { FeatureCollection, LineString, Point } from "geojson";
import type { components } from "./api/generated";
import type { ReasonChoice } from "./reasons";

/**
 * Типы ответов API сгенерированы из `docs/openapi.json` (`npm run gen:api`).
 * Схема пока покрывает только `/api/health`, поэтому остальные типы ниже
 * остаются ручными до расширения контракта (T6.2).
 */
type GeneratedEngineStatus = components["schemas"]["EngineStatus"];
type GeneratedHealth = components["schemas"]["HealthResponse"];

/**
 * Статус одного движка. `reason` есть только в расширенном ответе
 * (TZ §4 T4.3) и пока не описан в OpenAPI.
 */
export interface EngineStatus extends GeneratedEngineStatus {
  reason?: string;
}

export interface Health extends Partial<Omit<GeneratedHealth, "engines">> {
  status: string;
  api_version: string;
  /** Новый сервер отдаёт объекты со статусом; legacy — просто имена. */
  engines: Array<string | EngineStatus>;
  default_engine: string;
  /** Legacy-поле, которого нет в расширенной схеме. */
  hgs?: { available: boolean; path: string | null };
}

/**
 * Приводит список движков к единому виду. Строки (legacy `/api/health`)
 * считаются доступными; объекты берутся как есть.
 */
export function engineOptions(health: Health | null): EngineStatus[] {
  if (!health || !Array.isArray(health.engines)) return [];
  return health.engines.map((engine) =>
    typeof engine === "string"
      ? { name: engine, available: true }
      : {
          name: engine.name,
          available: engine.available !== false,
          reason: engine.reason,
          version: engine.version,
          path: engine.path,
        },
  );
}

/** Ошибка API с кодом и request_id (TZ §4, T6.4). */
export class ApiError extends Error {
  readonly status: number;
  readonly code?: string;
  readonly requestId?: string;

  constructor(
    message: string,
    options: { status?: number; code?: string; requestId?: string } = {},
  ) {
    super(message);
    this.name = "ApiError";
    this.status = options.status ?? 0;
    this.code = options.code;
    this.requestId = options.requestId;
  }
}

interface ErrorPayload {
  ok?: boolean;
  request_id?: string;
  error?: {
    code?: string;
    message?: string;
    details?: unknown;
    request_id?: string;
  };
}

async function errorFromResponse(response: Response): Promise<ApiError> {
  const payload = (await response.json().catch(() => null)) as ErrorPayload | null;
  const message = payload?.error?.message ?? `HTTP ${response.status}`;
  return new ApiError(message, {
    status: response.status,
    code: payload?.error?.code,
    requestId: payload?.error?.request_id ?? payload?.request_id,
  });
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
  /** Плановое ребро и фактическое (у объезда) для обучения политики. */
  planned_edge_id?: string;
  actual_edge_id?: string;
  geometry: [number, number][];
  reason: string;
  time_s: number;
  comment?: string;
  status: "new" | "saved";
}

/**
 * Отзыв оператора для обучения edge policy (WP3). Форма совпадает с
 * телом `POST /api/analytics/policy/preview`.
 */
export interface PolicyReview {
  edge_id?: string;
  planned_edge_id?: string;
  actual_edge_id?: string;
  event_type: "missing_pass" | "extra_pass" | "deviation";
  reason?: string;
  vehicle_id?: string;
  shift_id?: string;
  comment?: string;
  planned_street?: string;
  actual_street?: string;
}

/** Правило одного ребра в политике (`shiftplan-edge-policy/1`). */
export interface PolicyEdgeRule {
  travel_multiplier: number;
  priority_multiplier: number;
  skip_service: boolean;
}

export interface PolicyEdge extends Partial<PolicyEdgeRule> {
  evidence?: Record<string, unknown>;
}

/** Версионируемая политика рёбер, которую строит backend. */
export interface EdgePolicy {
  schema_version: string;
  version: string;
  status: "candidate" | "approved";
  defaults?: Partial<PolicyEdgeRule>;
  edges: Record<string, PolicyEdge>;
  based_on?: string[];
}

/** Строка таблицы «Влияние на веса» из preview. */
export interface PolicyEdgeRow {
  edge_id: string;
  planned_edge_id: string | null;
  actual_edge_id: string | null;
  travel_before: number;
  travel_after: number;
  priority_before: number;
  priority_after: number;
  skip_service: boolean;
  reasons: Record<string, number>;
  explanation: string;
}

/** Пример объезда/пропуска для карточек UI. */
export interface PolicyExample {
  kind: string;
  vehicle_id?: string | null;
  planned_edge_id: string;
  actual_edge_id: string;
  planned_street?: string | null;
  actual_street?: string | null;
  reason?: string;
}

export interface PolicyPreview {
  ok: boolean;
  policy: EdgePolicy;
  edges: PolicyEdgeRow[];
  examples: PolicyExample[];
  explanation: string[];
}

export interface PreviewPolicyRequest {
  reviews: PolicyReview[];
  min_support?: number;
  current_policy?: EdgePolicy | null;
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
  /** Утверждённая политика рёбер влияет на веса проезда/срочности. */
  edge_policy?: EdgePolicy | null;
}

export interface BuildResult {
  contractor: Contractor;
  bbox: LonLatBbox;
  plan: Plan;
  /** `null` для HGS-района: сервер явно сообщает, что аналитики нет (T2.12). */
  analytics: AnalyticsDemo | null;
  engine: string;
  /** Применена ли edge policy к этому плану и её версия. */
  edge_policy_applied?: boolean;
  edge_policy_version?: string | null;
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
  excel: 180_000,
  preview: 30_000,
} as const;

/**
 * Собственный таймаут поверх внешнего сигнала отмены (кнопка Cancel).
 * Внутренний контроллер срабатывает и по времени, и по внешнему abort.
 */
function timeoutSignal(ms: number, external?: AbortSignal) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), ms);
  const onAbort = () => controller.abort();
  if (external) {
    if (external.aborted) controller.abort();
    else external.addEventListener("abort", onAbort, { once: true });
  }
  return {
    signal: controller.signal,
    done: () => {
      clearTimeout(timer);
      external?.removeEventListener("abort", onAbort);
    },
  };
}

function abortedError(ms: number): Error {
  return new Error(`backend не ответил за ${Math.round(ms / 1000)} с`);
}

function cancelledError(): Error {
  return new Error("Запрос отменён");
}

function toApiError(error: unknown, ms: number): Error {
  if (error instanceof ApiError) return error;
  if (error instanceof DOMException && error.name === "AbortError") {
    return abortedError(ms);
  }
  return error instanceof Error ? error : new Error(String(error));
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
  const { signal, done } = timeoutSignal(TIMEOUTS.graph, query.signal);
  try {
    const response = await fetch(
      `/api/maps/${encodeURIComponent(name)}?${params.toString()}`,
      { signal },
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
    if (!response.ok) throw await errorFromResponse(response);
    const payload = (await response.json()) as { contractors?: Contractor[] };
    if (!Array.isArray(payload.contractors)) {
      throw new ApiError("backend не вернул список подрядчиков");
    }
    return payload.contractors;
  } catch (error) {
    throw toApiError(error, TIMEOUTS.contractors);
  } finally {
    done();
  }
}

export async function buildDemoPlan(
  request: BuildRequest,
  external?: AbortSignal,
): Promise<BuildResult> {
  const { signal, done } = timeoutSignal(TIMEOUTS.build, external);
  try {
    const response = await fetch("/api/plans/build", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(request),
      signal,
    });
    if (!response.ok) throw await errorFromResponse(response);
    const payload = (await response.json()) as
      | (BuildResult & { ok?: boolean; error?: { message?: string } })
      | null;
    if (!payload) throw new ApiError("backend вернул пустой ответ");
    if (payload.ok === false) {
      throw new ApiError(payload.error?.message ?? "backend вернул ошибку");
    }
    if (!payload.plan) throw new ApiError("backend не вернул план");
    const engine = payload.engine ?? request.engine;
    if (!engine) throw new ApiError("backend не указал движок плана");
    return { ...payload, engine };
  } catch (error) {
    if (external?.aborted) throw cancelledError();
    throw toApiError(error, TIMEOUTS.build);
  } finally {
    done();
  }
}

export async function previewAnalyticsPolicy(
  request: PreviewPolicyRequest,
  external?: AbortSignal,
): Promise<PolicyPreview> {
  const { signal, done } = timeoutSignal(TIMEOUTS.preview, external);
  try {
    const response = await fetch("/api/analytics/policy/preview", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(request),
      signal,
    });
    if (!response.ok) throw await errorFromResponse(response);
    const payload = (await response.json().catch(() => null)) as
      | (PolicyPreview & { ok?: boolean; error?: { message?: string } })
      | null;
    if (!payload) throw new ApiError("backend вернул пустой preview");
    if (payload.ok === false) {
      throw new ApiError(payload.error?.message ?? "preview вернул ошибку");
    }
    if (!payload.policy) throw new ApiError("preview не вернул политику");
    return payload;
  } catch (error) {
    if (external?.aborted) throw cancelledError();
    throw toApiError(error, TIMEOUTS.preview);
  } finally {
    done();
  }
}

/** Список причин с сервера; `null` — сервер недоступен (есть локальный). */
export async function fetchAnalyticsReasons(): Promise<ReasonChoice[] | null> {
  const { signal, done } = timeoutSignal(TIMEOUTS.contractors);
  try {
    const response = await fetch("/api/analytics/reasons", { signal });
    if (!response.ok) return null;
    const payload = (await response.json()) as { reasons?: ReasonChoice[] };
    return Array.isArray(payload.reasons) ? payload.reasons : null;
  } catch {
    return null;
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
  external?: AbortSignal,
): Promise<EnginePlanResult> {
  const { signal, done } = timeoutSignal(TIMEOUTS.excel, external);
  try {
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
      signal,
    });
    if (!response.ok) throw await errorFromResponse(response);
    const payload = (await response.json().catch(() => null)) as
      | (EnginePlanResult & { ok?: boolean; error?: { message?: string } })
      | null;
    if (!payload) throw new ApiError("backend вернул пустой ответ Excel");
    if (payload.ok === false) {
      throw new ApiError(payload.error?.message ?? "backend вернул ошибку Excel");
    }
    if (!payload.plan) throw new ApiError("backend не вернул план из Excel");
    if (!payload.engine) throw new ApiError("backend не указал движок Excel-плана");
    return payload;
  } catch (error) {
    if (external?.aborted) throw cancelledError();
    throw toApiError(error, TIMEOUTS.excel);
  } finally {
    done();
  }
}
