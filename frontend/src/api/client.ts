/**
 * Typed access to the stdlib HTTP backend.
 *
 * Only the endpoints that actually exist in `src/kamchatka/api.py` are wrapped
 * here: `GET /api/profiles`, `GET /api/map` and `POST /api/route`. Every helper
 * either resolves with a typed value or rejects with an {@link ApiError}.
 */

const API_BASE = '/api';

/** One server-defined vehicle profile from `GET /api/profiles`. */
export interface Profile {
  id: string;
  name: string;
  service_speed_kmh: number;
  transit_speed_kmh: number;
}

/** `[longitude, latitude]`, matching GeoJSON position order. */
export type LngLat = [number, number];

/** One road line from `GET /api/map`. */
export interface MapWay {
  way_id: number;
  vertices: LngLat[];
  /**
   * Optional slope in degrees. The current backend does not send it, but the
   * map layer colours roads by this value when it is present.
   */
  slope?: number | null;
}

/** Body of `GET /api/map`. */
export interface MapDocument {
  map_sha256: string;
  center: LngLat;
  /** `[min_lon, min_lat, max_lon, max_lat]`. */
  bbox: [number, number, number, number];
  ways: MapWay[];
}

/** A single graph vertex, as accepted by `POST /api/route`. */
export interface VertexRef {
  way_id: number;
  vertex_index: number;
}

/** Request body of `POST /api/route`. */
export interface RouteRequest {
  profile_id: string;
  start: VertexRef;
  finish: VertexRef;
}

/** Successful `POST /api/route` reply. */
export interface RouteComplete {
  status: 'complete';
  distance_m: number;
  duration_s: number;
  coordinates: LngLat[];
}

/** `POST /api/route` reply when no path exists between the endpoints. */
export interface RouteNoRoute {
  status: 'no_route';
}

export type RouteResponse = RouteComplete | RouteNoRoute;

interface ApiErrorPayload {
  error: {
    code: string;
    message: string;
  };
}

function isApiErrorPayload(value: unknown): value is ApiErrorPayload {
  if (typeof value !== 'object' || value === null) {
    return false;
  }
  const candidate = value as { error?: unknown };
  if (typeof candidate.error !== 'object' || candidate.error === null) {
    return false;
  }
  const error = candidate.error as { code?: unknown; message?: unknown };
  return typeof error.code === 'string' && typeof error.message === 'string';
}

/** A failed API call: HTTP error, malformed reply or unreachable backend. */
export class ApiError extends Error {
  readonly status: number | null;
  readonly code: string;
  readonly detail: unknown;

  constructor(
    message: string,
    options: { status?: number | null; code?: string; detail?: unknown } = {},
  ) {
    super(message);
    this.name = 'ApiError';
    this.status = options.status ?? null;
    this.code = options.code ?? (this.status === null ? 'network_error' : 'http_error');
    this.detail = options.detail;
  }
}

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${API_BASE}${path}`, init);
  } catch (error) {
    throw new ApiError(`network request to ${API_BASE}${path} failed`, {
      status: null,
      code: 'network_error',
      detail: error,
    });
  }

  const raw = await response.text();
  let parsed: unknown = null;
  if (raw.length > 0) {
    try {
      parsed = JSON.parse(raw) as unknown;
    } catch (error) {
      throw new ApiError(`malformed JSON from ${API_BASE}${path}`, {
        status: response.status,
        code: 'invalid_json',
        detail: error,
      });
    }
  }

  if (!response.ok) {
    const payload = isApiErrorPayload(parsed) ? parsed.error : null;
    throw new ApiError(payload?.message ?? `HTTP ${response.status} from ${path}`, {
      status: response.status,
      code: payload?.code ?? 'http_error',
      detail: parsed,
    });
  }

  if (parsed === null) {
    throw new ApiError(`empty reply from ${API_BASE}${path}`, {
      status: response.status,
      code: 'empty_response',
    });
  }

  return parsed as T;
}

/** `GET /api/profiles` — the fixed list of demo vehicles. */
export function getProfiles(): Promise<Profile[]> {
  return requestJson<Profile[]>('/profiles');
}

/** `GET /api/map` — road geometry of the loaded snapshot. */
export function getMap(): Promise<MapDocument> {
  return requestJson<MapDocument>('/map');
}

/** `POST /api/route` — shortest open route between two graph vertices. */
export function postRoute(request: RouteRequest): Promise<RouteResponse> {
  return requestJson<RouteResponse>('/route', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(request),
  });
}
