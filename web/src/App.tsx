import {
  useEffect,
  useMemo,
  useRef,
  useState,
  type CSSProperties,
  type PointerEvent as ReactPointerEvent,
} from "react";
import {
  ApiError,
  buildDemoPlan,
  buildPlanFromExcel,
  fetchContractors,
  fetchHealth,
  type Contractor,
  type EdgePolicy,
  type GpsPoint,
  type Health,
  type PlanDump,
  type PlanLoadPoint,
  type PolicyReview,
} from "./api";
import {
  KIND_LABEL,
  classLabel,
  deriveGpsDeviations,
  fmtDateTime,
  fmtDuration,
  fmtShiftClock,
  gpsCoverage,
  plural,
  segmentAt,
  vehiclesFromPlan,
  workStreets,
  type Deviation,
  type Vehicle,
} from "./demo";
import { downloadText, openRouteSheet, planFileName, planToCsv, planToGeoJson, protocolToCsv, routeSheetHtml } from "./export";
import { draftSignature, paramsSignature, type PlannerBuildParams, type ShiftHistoryEntry } from "./params";
import { approvePolicy, attachPlanGeometry, policyEdgeCount, reviewsToDeviations } from "./policy";
import { MapView } from "./components/MapView";
import { KpiBar } from "./components/KpiBar";
import { Timeline } from "./components/Timeline";
import { PlannerPanel } from "./pages/PlannerPanel";
import { AnalyticsPanel, type PlanRef } from "./pages/AnalyticsPanel";
import { STATIC_DEMO } from "./staticDemo";

type Tab = "planner" | "analytics";

const STORAGE_KEY = "snegoplan:last-shift:v1";
const STORAGE_HISTORY = "snegoplan:shift-history:v1";
const STORAGE_POLICY = "snegoplan.edgePolicy";
const DEFAULT_SHIFT_START = "2026-11-24T08:00";

function deviationKey(deviation: Deviation): string {
  return `${deviation.vehicle ?? ""}|${deviation.street}`;
}

function errorMessage(error: unknown): string {
  return error instanceof Error ? error.message : String(error);
}

interface StoredShift {
  version: 1;
  savedAt: number;
  signature: string;
  params: PlannerBuildParams;
  shiftStart: string;
  contractorName: string | null;
  planMeta: Record<string, unknown> | null;
  vehicles: Vehicle[];
  dump: PlanDump | null;
  depot: PlanLoadPoint | null;
  loadPoints: PlanLoadPoint[];
  gps: GpsPoint[];
  gpsSource: string | null;
  deviations: Deviation[];
  tab: Tab;
  closedAt?: number | null;
}

export function App() {
  const [tab, setTab] = useState<Tab>("planner");
  const [collapsed, setCollapsed] = useState(false);
  const [vehicles, setVehicles] = useState<Vehicle[]>([]);
  const [selectedVehicle, setSelectedVehicle] = useState<string | null>(null);
  const [time, setTime] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [speed, setSpeed] = useState(60);
  const [health, setHealth] = useState<Health | null>(null);
  const [contractors, setContractors] = useState<Contractor[]>([]);
  const [deviations, setDeviations] = useState<Deviation[]>([]);
  const [gps, setGps] = useState<GpsPoint[]>([]);
  const [gpsSource, setGpsSource] = useState<string | null>(null);
  const [depot, setDepot] = useState<PlanLoadPoint | null>(null);
  const [dump, setDump] = useState<PlanDump | null>(null);
  const [loadPoints, setLoadPoints] = useState<PlanLoadPoint[]>([]);
  const [selectedDeviationId, setSelectedDeviationId] = useState<string | null>(null);
  const [toast, setToast] = useState<string | null>(null);
  const [errorToast, setErrorToast] = useState<{ message: string; requestId?: string } | null>(null);
  /** Сервер вернул analytics: null (HGS-район, T2.12) — прячем панель разбора. */
  const [analyticsUnavailable, setAnalyticsUnavailable] = useState(false);

  const [shiftStart, setShiftStart] = useState(DEFAULT_SHIFT_START);
  const [planMeta, setPlanMeta] = useState<Record<string, unknown> | null>(null);
  const [contractorName, setContractorName] = useState<string | null>(null);
  const [builtParams, setBuiltParams] = useState<PlannerBuildParams | null>(null);
  const [builtSignature, setBuiltSignature] = useState<string | null>(null);
  const [draftSig, setDraftSig] = useState<string | null>(null);
  const [restoredBbox, setRestoredBbox] = useState<string[] | null>(null);
  const [rebuildToken, setRebuildToken] = useState(0);
  const [savedAt, setSavedAt] = useState<number | null>(null);
  const [storageError, setStorageError] = useState<string | null>(null);
  const [history, setHistory] = useState<ShiftHistoryEntry[]>([]);
  const [closedAt, setClosedAt] = useState<number | null>(null);
  /** Утверждённая политика рёбер, применённая к следующему плану (WP3). */
  const [edgePolicy, setEdgePolicy] = useState<EdgePolicy | null>(null);
  /** Высота таймлайна: её меняет разделитель между картой и лентами. */
  const [timelineHeight, setTimelineHeight] = useState(320);
  /** Район выбранного подрядчика — карта переезжает при смене подрядчика. */
  const [focusBbox, setFocusBbox] = useState<string[] | null>(null);
  const splitDrag = useRef<{ startY: number; startHeight: number } | null>(null);
  /** Статическое демо: однократное автопостроение записанного плана. */
  const staticBoot = useRef(false);

  const clampTimeline = (height: number) => {
    const max = Math.min(760, Math.max(240, Math.round(window.innerHeight * 0.72)));
    return Math.min(max, Math.max(160, Math.round(height)));
  };

  const onSplitterDown = (event: ReactPointerEvent<HTMLDivElement>) => {
    event.preventDefault();
    splitDrag.current = { startY: event.clientY, startHeight: timelineHeight };
    event.currentTarget.setPointerCapture(event.pointerId);
  };

  const onSplitterMove = (event: ReactPointerEvent<HTMLDivElement>) => {
    const drag = splitDrag.current;
    if (!drag) return;
    setTimelineHeight(clampTimeline(drag.startHeight - (event.clientY - drag.startY)));
  };

  const onSplitterUp = (event: ReactPointerEvent<HTMLDivElement>) => {
    if (!splitDrag.current) return;
    splitDrag.current = null;
    if (event.currentTarget.hasPointerCapture(event.pointerId)) {
      event.currentTarget.releasePointerCapture(event.pointerId);
    }
  };

  const onSplitterKey = (event: React.KeyboardEvent<HTMLDivElement>) => {
    if (event.key !== "ArrowUp" && event.key !== "ArrowDown") return;
    event.preventDefault();
    const step = event.key === "ArrowUp" ? 24 : -24;
    setTimelineHeight((value) => clampTimeline(value + step));
  };

  const vehicle = vehicles.find((item) => item.id === selectedVehicle);
  const segment = vehicle ? segmentAt(vehicle, time) : null;
  const selectedDeviation = deviations.find((item) => item.id === selectedDeviationId) ?? null;
  const stale = Boolean(builtSignature && draftSig && builtSignature !== draftSig);
  const deviationsFromGps = Boolean(gpsSource && !gpsSource.startsWith("демо"));

  const workSegments = useMemo(
    () =>
      vehicles.reduce(
        (total, item) => total + item.timeline.filter((part) => part.kind === "work").length,
        0,
      ),
    [vehicles],
  );

  const coverage = useMemo(
    () => (vehicles.length && gps.length ? gpsCoverage(vehicles, gps) : null),
    [vehicles, gps],
  );

  const planRef: PlanRef | null = useMemo(() => {
    if (!builtParams || !contractorName) return null;
    const metaSnow = Number(planMeta?.snow_cm);
    return {
      contractor: contractorName,
      shiftStart,
      vehicles: vehicles.length,
      workSegments,
      snowCm: Number.isFinite(metaSnow) ? metaSnow : builtParams.snow,
      engine:
        typeof planMeta?.engine === "string" ? planMeta.engine : builtParams.engine,
    };
  }, [builtParams, contractorName, planMeta, shiftStart, vehicles.length, workSegments]);

  const shiftEnd = useMemo(() => {
    let end = 0;
    vehicles.forEach((item) =>
      item.timeline.forEach((part) => {
        if (part.end_s > end) end = part.end_s;
      }),
    );
    return end > 0 ? end : 8 * 3600;
  }, [vehicles]);

  useEffect(() => {
    void fetchHealth().then(setHealth);
    void fetchContractors()
      .then(setContractors)
      .catch((error) => {
        setToast("Не удалось загрузить подрядчиков: " + errorMessage(error));
      });
  }, []);

  // Restore the last saved shift once per session.
  useEffect(() => {
    try {
      const raw = window.localStorage.getItem(STORAGE_KEY);
      if (!raw) return;
      const stored = JSON.parse(raw) as StoredShift;
      if (stored?.version !== 1 || !Array.isArray(stored.vehicles) || !stored.vehicles.length) return;
      setVehicles(stored.vehicles);
      setDeviations(Array.isArray(stored.deviations) ? stored.deviations : []);
      setGps(Array.isArray(stored.gps) ? stored.gps : []);
      setGpsSource(stored.gpsSource ?? null);
      setDump(stored.dump ?? null);
      setDepot(stored.depot ?? null);
      setLoadPoints(Array.isArray(stored.loadPoints) ? stored.loadPoints : []);
      setPlanMeta(stored.planMeta ?? null);
      setContractorName(stored.contractorName ?? null);
      setShiftStart(stored.shiftStart ?? DEFAULT_SHIFT_START);
      setBuiltParams(stored.params ?? null);
      setBuiltSignature(stored.signature ?? null);
      setDraftSig(stored.signature ?? null);
      setRestoredBbox(stored.params?.bbox?.map(String) ?? null);
      setSavedAt(stored.savedAt ?? null);
      setTab(stored.tab === "analytics" ? "analytics" : "planner");
      setClosedAt(stored.closedAt ?? null);
      setSelectedVehicle(stored.vehicles[0]?.id ?? null);
      const firstDeviation = stored.deviations?.[0];
      setSelectedDeviationId(firstDeviation?.id ?? null);
      if (firstDeviation) {
        setTime(firstDeviation.time_s);
        if (firstDeviation.vehicle) setSelectedVehicle(firstDeviation.vehicle);
      }
      setToast("Восстановлен последний сохранённый план смены");
    } catch {
      // Broken storage should never block the app.
    }
  }, []);

  useEffect(() => {
    try {
      const raw = window.localStorage.getItem(STORAGE_HISTORY);
      if (!raw) return;
      const list = JSON.parse(raw) as ShiftHistoryEntry[];
      if (Array.isArray(list)) {
        setHistory(list.filter((item) => item?.params).slice(0, 6));
      }
    } catch {
      // History is optional.
    }
  }, []);

  // Restore the approved edge policy (a separate key from the shift).
  useEffect(() => {
    try {
      const raw = window.localStorage.getItem(STORAGE_POLICY);
      if (!raw) return;
      const stored = JSON.parse(raw) as EdgePolicy | null;
      if (stored && stored.status === "approved" && stored.version && stored.edges) {
        setEdgePolicy(stored);
      }
    } catch {
      // A broken policy should never block the app.
    }
  }, []);

  // Persist only an approved policy; a candidate must never reach the planner.
  useEffect(() => {
    try {
      if (edgePolicy && edgePolicy.status === "approved") {
        window.localStorage.setItem(STORAGE_POLICY, JSON.stringify(edgePolicy));
      } else {
        window.localStorage.removeItem(STORAGE_POLICY);
      }
    } catch {
      // Quota/private-mode failures are not fatal.
    }
  }, [edgePolicy]);

  useEffect(() => {
    if (!builtSignature || !builtParams) return;
    if (contractorName?.startsWith("Excel")) return;
    setHistory((previous) => {
      const entry: ShiftHistoryEntry = {
        id: builtSignature,
        savedAt: Date.now(),
        contractorName,
        params: builtParams,
        edgePolicy: edgePolicy && edgePolicy.status === "approved" ? edgePolicy : null,
      };
      const next = [entry, ...previous.filter((item) => item.id !== builtSignature)].slice(0, 6);
      try {
        window.localStorage.setItem(STORAGE_HISTORY, JSON.stringify(next));
      } catch {
        // A full storage should not break the current shift.
      }
      return next;
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [builtSignature, edgePolicy]);

  // Persist the current shift; a refresh returns the dispatcher to work.
  useEffect(() => {
    if (!builtParams || !builtSignature || !vehicles.length) return;
    const payload: StoredShift = {
      version: 1,
      savedAt: Date.now(),
      signature: builtSignature,
      params: builtParams,
      shiftStart,
      contractorName,
      planMeta,
      vehicles,
      dump,
      depot,
      loadPoints,
      gps,
      gpsSource,
      deviations,
      tab,
      closedAt,
    };
    try {
      window.localStorage.setItem(STORAGE_KEY, JSON.stringify(payload));
      setSavedAt(payload.savedAt);
      setStorageError(null);
    } catch {
      setStorageError("Не удалось сохранить план в браузере: локальное хранилище переполнено.");
    }
  }, [builtParams, builtSignature, shiftStart, contractorName, planMeta, vehicles, dump, depot, loadPoints, gps, gpsSource, deviations, tab, closedAt]);

  useEffect(() => {
    if (!playing) return;
    const timer = window.setInterval(() => {
      setTime((previous) => previous + speed * 0.1);
    }, 100);
    return () => window.clearInterval(timer);
  }, [playing, speed]);

  useEffect(() => {
    if (time < shiftEnd) return;
    setTime(shiftEnd);
    setPlaying(false);
  }, [time, shiftEnd]);

  const togglePlay = () => {
    if (!playing && time >= shiftEnd - 0.5) setTime(0);
    setPlaying((value) => !value);
  };

  const restart = () => {
    setPlaying(false);
    setTime(0);
  };

  const handleBuild = async (
    params: PlannerBuildParams,
    signature: string,
    signal?: AbortSignal,
    policyOverride?: EdgePolicy | null,
  ): Promise<string> => {    // Keep the morning GPS review alive across a recalculation.
    const previousGps = gps;
    const previousSource = gpsSource;
    const keepImportedGps = Boolean(
      previousSource && !previousSource.startsWith("демо") && previousGps.length,
    );
    const savedReasons = new Map<string, { reason: string; comment?: string }>();
    for (const deviation of deviations) {
      if (deviation.status === "saved") {
        savedReasons.set(deviationKey(deviation), {
          reason: deviation.reason,
          comment: deviation.comment,
        });
      }
    }

    // Clear the previous routes first, so the map visibly recalculates.
    setPlaying(false);
    setTime(0);
    setVehicles([]);
    setGps([]);
    setGpsSource(null);
    setDeviations([]);
    setDump(null);
    setDepot(null);
    setLoadPoints([]);
    setPlanMeta(null);
    setSelectedVehicle(null);
    setSelectedDeviationId(null);
    setSavedAt(null);
    setClosedAt(null);

    const activePolicy = policyOverride !== undefined ? policyOverride : edgePolicy;
    const result = await buildDemoPlan(
      {
        contractor_id: params.contractorId,
        bbox: params.bbox,
        snow_cm: params.snow,
        engine: params.engine,
        shift_start: params.shiftStart,
        edge_policy:
          activePolicy && activePolicy.status === "approved" ? activePolicy : undefined,
      },
      signal,
    );

    const loaded = vehiclesFromPlan(result.plan);
    const meta = result.plan.meta ?? {};
    const analytics = result.analytics;
    const gpsDerivation = keepImportedGps
      ? deriveGpsDeviations(loaded, previousGps)
      : null;
    const baseDeviations: Deviation[] = keepImportedGps
      ? gpsDerivation?.deviations ?? []
      : ((analytics?.deviations ?? []) as unknown as Deviation[]);
    const nextDeviations = baseDeviations.map((deviation) => {
      const saved = savedReasons.get(deviationKey(deviation));
      return saved
        ? { ...deviation, reason: saved.reason, comment: saved.comment, status: "saved" as const }
        : deviation;
    });

    setVehicles(loaded);
    setDump(result.plan.dump ?? meta.dump ?? null);
    setDepot(result.plan.depot ?? meta.depot ?? null);
    setLoadPoints(result.plan.load_points ?? meta.load_points ?? []);
    setPlanMeta(meta);
    setGps(keepImportedGps ? previousGps : analytics?.gps ?? []);
    setGpsSource(
      keepImportedGps
        ? previousSource
        : analytics?.gps.length
          ? "демо-GPS из плана"
          : null,
    );
    setAnalyticsUnavailable(analytics === null);
    setDeviations(nextDeviations);
    setSelectedVehicle(loaded[0]?.id ?? null);
    setSelectedDeviationId(nextDeviations[0]?.id ?? null);
    setShiftStart(params.shiftStart);
    setContractorName(result.contractor.name);
    setBuiltParams(params);
    setBuiltSignature(signature);
    setRestoredBbox(null);
    if (keepImportedGps) {
      setToast(
        gpsDerivation?.matched
          ? "План готов: загруженный GPS и сохранённые причины остались"
          : "План готов, но загруженный GPS не совпал с новым планом",
      );
    } else {
      setToast(`План готов: ${result.contractor.name}`);
    }

    const segments = result.plan.vehicles.reduce((sum, item) => sum + item.timeline.length, 0);
    const snowCm = Number(result.plan.meta?.snow_cm ?? params.snow);
    return `Снег ${snowCm} см · ${loaded.length} ${plural(loaded.length, ["машина", "машины", "машин"])} · ${segments} ${plural(segments, ["сегмент", "сегмента", "сегментов"])} · смена ${fmtDateTime(
      params.shiftStart,
    )} · район ${result.bbox.map((value) => Number(value).toFixed(3)).join(", ")}`;
  };

  // GitHub Pages: бэкенда нет, поэтому один раз строим записанный демо-план.
  useEffect(() => {
    if (!STATIC_DEMO || staticBoot.current || !contractors.length) return;
    staticBoot.current = true;
    const contractor = contractors[0];
    const snow = 8;
    const params: PlannerBuildParams = {
      contractorId: contractor.id,
      bbox: contractor.district,
      snow,
      engine: "hgs",
      shiftStart: DEFAULT_SHIFT_START,
    };
    const signature = draftSignature(
      contractor.id,
      contractor.district.map(String),
      snow,
      "hgs",
      DEFAULT_SHIFT_START,
    );
    void handleBuild(params, signature).catch((error) => {
      setToast("Демо-план недоступен: " + errorMessage(error));
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [contractors]);

  const handleExcelImport = async (
    file: File,
    params: PlannerBuildParams,
    signature: string,
    signal?: AbortSignal,
  ): Promise<string> => {
    setPlaying(false);
    setTime(0);
    setVehicles([]);
    setGps([]);
    setGpsSource(null);
    setDeviations([]);
    setDump(null);
    setDepot(null);
    setLoadPoints([]);
    setPlanMeta(null);
    setSelectedVehicle(null);
    setSelectedDeviationId(null);
    setSavedAt(null);
    setClosedAt(null);
    setBuiltParams(null);
    setBuiltSignature(null);
    setDraftSig(null);
    setRestoredBbox(null);
    setAnalyticsUnavailable(false);

    const result = await buildPlanFromExcel(file, params.engine, {}, signal);
    if (!result) throw new Error("backend не вернул план из Excel");
    const loaded = vehiclesFromPlan(result.plan);
    const metrics = result.metrics ?? {};
    setVehicles(loaded);
    setPlanMeta({ ...(result.input_meta ?? {}), ...(result.plan.meta ?? {}), ...metrics, engine: result.engine });
    setDump(result.plan.dump ?? null);
    setDepot(result.plan.depot ?? null);
    setLoadPoints(result.plan.load_points ?? []);
    let effectiveShift = params.shiftStart;
    const scale = result.input_meta?.scale_start_utc ?? result.plan.meta?.scale_start_utc;
    if (typeof scale === "string") {
      const local = scale.slice(0, 16);
      if (/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$/.test(local)) effectiveShift = local;
    }
    setShiftStart(effectiveShift);
    const effectiveParams = { ...params, shiftStart: effectiveShift };
    const effectiveSignature = paramsSignature(effectiveParams);
    setBuiltParams(effectiveParams);
    setBuiltSignature(effectiveSignature);
    setDraftSig(effectiveSignature);
    setContractorName(`Excel · ${file.name}`);
    setSelectedVehicle(loaded[0]?.id ?? null);
    setToast("План из Excel готов");

    const segments = result.plan.vehicles.reduce((sum, item) => sum + item.timeline.length, 0);
    const makespan = Number(metrics.makespan_s);
    return `Excel · ${file.name} · ${loaded.length} ${plural(loaded.length, ["машина", "машины", "машин"])} · ${segments} ${plural(segments, ["сегмент", "сегмента", "сегментов"])} · движок ${result.engine}${Number.isFinite(makespan) ? ` · ${fmtDuration(makespan)}` : ""}`;
  };

  useEffect(() => {
    if (!toast) return;
    const timer = window.setTimeout(() => setToast(null), 3200);
    return () => window.clearTimeout(timer);
  }, [toast]);

  useEffect(() => {
    if (!errorToast) return;
    const timer = window.setTimeout(() => setErrorToast(null), 12_000);
    return () => window.clearTimeout(timer);
  }, [errorToast]);

  useEffect(() => {
    if (storageError) setToast(storageError);
  }, [storageError]);

  const select = (vehicleId: string, nextTime: number) => {
    setSelectedVehicle(vehicleId);
    setTime(nextTime);
  };

  const reportError = (error: unknown) => {
    setErrorToast({
      message: errorMessage(error),
      requestId: error instanceof ApiError ? error.requestId : undefined,
    });
  };

  const copyRequestId = (value: string) => {
    void navigator.clipboard?.writeText(value).catch(() => undefined);
  };

  const selectDeviation = (id: string) => {
    setSelectedDeviationId(id);
    const deviation = deviations.find((item) => item.id === id);
    if (deviation) {
      setPlaying(false);
      setTime(deviation.time_s);
      if (deviation.vehicle) setSelectedVehicle(deviation.vehicle);
    }
    if (tab === "planner") setTab("analytics");
  };

  const saveDeviation = (id: string, reason: string, comment: string) => {
    const deviation = deviations.find((item) => item.id === id);
    setDeviations((prev) =>
      prev.map((item) =>
        item.id === id ? { ...item, reason, comment, status: "saved" as const } : item,
      ),
    );
    const label = deviation
      ? `${deviation.vehicle ? `${deviation.vehicle} · ` : ""}${deviation.street} · ${fmtShiftClock(
          shiftStart,
          deviation.time_s,
        )}`
      : id;
    setToast(`Причина по ${label} сохранена и уйдёт в калибровку.`);
  };

  const bulkSaveDeviations = (ids: string[]) => {
    const idsSet = new Set(ids);
    setDeviations((prev) =>
      prev.map((item) => (idsSet.has(item.id) ? { ...item, status: "saved" as const } : item)),
    );
    setToast(`Сохранено новых отклонений: ${ids.length}.`);
  };

  const closeShift = () => {
    setClosedAt(Date.now());
    setToast("Разбор смены закрыт — протокол сформирован.");
  };

  const handleApplyPolicy = (policy: EdgePolicy) => {
    const approved = approvePolicy(policy);
    setEdgePolicy(approved);
    const count = policyEdgeCount(approved);
    setToast(
      `Политика рёбер применена: ${count} ${plural(count, ["ребро", "ребра", "рёбер"])}`,
    );
  };

  const resetEdgePolicy = () => {
    setEdgePolicy(null);
    setToast("Политика рёбер сброшена");
  };

  const loadExample = (reviews: PolicyReview[]) => {
    const exampleDeviations = attachPlanGeometry(reviewsToDeviations(reviews), vehicles);
    setDeviations(exampleDeviations);
    setSelectedDeviationId(exampleDeviations[0]?.id ?? null);
    setClosedAt(null);
    setToast(
      `Пример загружен: ${exampleDeviations.length} ${plural(exampleDeviations.length, ["отклонение", "отклонения", "отклонений"])}`,
    );
  };

  const reopenShift = () => {
    setClosedAt(null);
    setToast("Разбор смены открыт заново.");
  };

  const importGps = (points: GpsPoint[], fileName: string) => {
    setGps(points);
    setGpsSource(fileName);
    setClosedAt(null);
    const derived = deriveGpsDeviations(vehicles, points);
    setDeviations(derived.deviations);
    setSelectedDeviationId(derived.deviations[0]?.id ?? null);
    if (derived.deviations[0]) {
      setTime(derived.deviations[0].time_s);
      if (derived.deviations[0].vehicle) setSelectedVehicle(derived.deviations[0].vehicle);
    }
    const tail = derived.matched
      ? ` · отклонений: ${derived.deviations.length}`
      : " · GPS не совпал с планом";
    setToast(`GPS: ${points.length} точек из ${fileName}${tail}`);
  };

  const exportCsv = () => {
    if (!vehicles.length) return;
    if (stale) {
      setToast("План устарел — сначала пересчитайте его");
      return;
    }
    downloadText(
      planFileName(contractorName, shiftStart, "csv"),
      planToCsv(vehicles, shiftStart, planMeta),
      "text/csv;charset=utf-8",
    );
    setToast("Маршрутный лист CSV скачан");
  };

  const exportGeoJson = () => {
    if (!vehicles.length) return;
    if (stale) {
      setToast("План устарел — сначала пересчитайте его");
      return;
    }
    downloadText(
      planFileName(contractorName, shiftStart, "geojson"),
      JSON.stringify(planToGeoJson(vehicles, shiftStart), null, 2),
      "application/geo+json",
    );
    setToast("Маршруты GeoJSON скачаны");
  };

  const exportProtocol = () => {
    const saved = deviations.filter((item) => item.status === "saved");
    if (!saved.length) {
      setToast("Нет подтверждённых отклонений для протокола");
      return;
    }
    downloadText(
      planFileName(contractorName, shiftStart, "protocol.csv"),
      protocolToCsv(saved, shiftStart),
      "text/csv;charset=utf-8",
    );
    setToast(`Протокол разбора скачан: ${saved.length} отклонений`);
  };

  const printRouteSheet = () => {
    if (!vehicles.length) return;
    if (stale) {
      setToast("План устарел — сначала пересчитайте его");
      return;
    }
    const opened = openRouteSheet(
      routeSheetHtml(vehicles, shiftStart, contractorName, planMeta, {
        dumpName: dump?.name ?? null,
        depotName: depot?.name ?? null,
      }),
    );
    setToast(opened ? "Лист открыт в новой вкладке — проверьте и нажмите «Печать»" : "Открыт печатный маршрутный лист");
  };

  const restoreHistory = (entry: ShiftHistoryEntry) => {
    setToast("Открываю смену из истории…");
    const restoredPolicy = entry.edgePolicy ?? null;
    setEdgePolicy(restoredPolicy);
    void handleBuild(entry.params, paramsSignature(entry.params), undefined, restoredPolicy)
      .then(() => {
        setToast(
          `Смена из истории открыта: ${entry.contractorName ?? "—"} · ${fmtDateTime(
            entry.params.shiftStart,
          )} · снег ${entry.params.snow} см`,
        );
      })
      .catch((error) => {
        setToast("Не удалось открыть смену: " + (error instanceof Error ? error.message : String(error)));
      });
  };

  const deleteHistory = (id: string) => {
    setHistory((previous) => {
      const next = previous.filter((item) => item.id !== id);
      try {
        window.localStorage.setItem(STORAGE_HISTORY, JSON.stringify(next));
      } catch {
        // Ignore storage errors when deleting a history row.
      }
      return next;
    });
  };

  const segmentStreet = segment
    ? segment.street ??
      (segment.kind === "work"
        ? "участок уборки"
        : segment.kind === "travel"
          ? "перегон"
          : KIND_LABEL[segment.kind])
    : "";
  const inspectorMeta = segment
    ? [
        segmentStreet,
        `${fmtShiftClock(shiftStart, segment.start_s)}–${fmtShiftClock(shiftStart, segment.end_s)}`,
        segment.pass != null ? `проход ${Number(segment.pass) + 1}` : null,
      ]
        .filter(Boolean)
        .join(" · ")
    : "";
  const inspectorStreets = vehicle ? workStreets(vehicle) : [];

  return (
    <div className="app">
      <header className="header">
        <div className="brand">
          <span className="brand-dot" />
          Снегоплан
        </div>

        <nav className="tabs" aria-label="Разделы">
          <button type="button" className={tab === "planner" ? "tab active" : "tab"} onClick={() => setTab("planner")}>
            Планировщик
          </button>
          <button type="button" className={tab === "analytics" ? "tab active" : "tab"} onClick={() => setTab("analytics")}>
            Аналитика
          </button>
        </nav>

        <div className="header-right">
          <div className="playback" role="group" aria-label="Запуск маршрутов">
            <button
              type="button"
              className={`play ${playing ? "is-playing" : ""}`}
              onClick={togglePlay}
              disabled={!vehicles.length}
            >
              {playing ? "Пауза" : "Запуск"}
            </button>
            <button type="button" className="restart" onClick={restart} title="С начала">
              ↺
            </button>
            <label className="speed" title="Скорость: игровых секунд за реальную">
              <span>×</span>
              <select value={speed} onChange={(event) => setSpeed(Number(event.target.value))}>
                <option value={1}>1</option>
                <option value={10}>10</option>
                <option value={60}>60</option>
                <option value={300}>300</option>
              </select>
            </label>
            <span
              className="playback-clock"
              title={vehicles.length ? `Смена с ${fmtDateTime(shiftStart)}` : "Смена не построена"}
            >
              {fmtShiftClock(shiftStart, time)}
            </span>
          </div>
          <span className={`backend ${health ? "online" : "offline"}`} title={health ? `api ${health.api_version}` : "backend не отвечает"}>
            <i />
            {health ? "backend online" : "backend offline"}
          </span>
          <button type="button" className="collapse" onClick={() => setCollapsed((value) => !value)}>
            {collapsed ? "Открыть панель ›" : "‹ Свернуть панель"}
          </button>
        </div>
      </header>

      <div className={`workspace ${collapsed ? "is-collapsed" : ""}`}>
        <aside className="side">
          {collapsed ? (
            <div className="side-rail">
              <button type="button" title="Открыть панель" onClick={() => setCollapsed(false)}>›</button>
              <button type="button" title="Планировщик" className={tab === "planner" ? "active" : ""} onClick={() => setTab("planner")}>П</button>
              <button type="button" title="Аналитика" className={tab === "analytics" ? "active" : ""} onClick={() => setTab("analytics")}>А</button>
            </div>
          ) : tab === "planner" ? (
            <PlannerPanel
              contractors={contractors}
              vehicles={vehicles}
              shiftStart={shiftStart}
              initialBbox={restoredBbox}
              initialParams={builtParams}
              builtSignature={builtSignature}
              onShiftStartChange={setShiftStart}
              onBuild={handleBuild}
              onImportExcel={handleExcelImport}
              onError={reportError}
              onParamsChange={setDraftSig}
              rebuildToken={rebuildToken}
              onRebuild={() => setRebuildToken((value) => value + 1)}
              stale={stale}
              savedAt={savedAt}
              onExportCsv={exportCsv}
              onExportGeoJson={exportGeoJson}
              onPrint={printRouteSheet}
              history={history}
              onRestoreHistory={restoreHistory}
              onDeleteHistory={deleteHistory}
              edgePolicy={edgePolicy}
              onResetPolicy={resetEdgePolicy}
              onFocusDistrict={setFocusBbox}
            />
          ) : (
            <AnalyticsPanel
              notice={
                analyticsUnavailable
                  ? "Для этого плана движок HGS не строит GPS-разбор, поэтому отклонений нет. Ниже работают примеры причин и импорт своего GPS: загрузите пример, разберите причины и утвердите политику рёбер."
                  : null
              }
              deviations={deviations}
              selectedDeviation={selectedDeviation}
              onSelectDeviation={selectDeviation}
              onSave={saveDeviation}
              onBulkSave={bulkSaveDeviations}
              planRef={planRef}
              coverage={coverage}
              gpsCount={gps.length}
              gpsSource={gpsSource}
              deviationsFromGps={deviationsFromGps}
              gpsMatched={coverage ? coverage.covered > 0 : null}
              onImportGps={importGps}
              closedAt={closedAt}
              onCloseShift={closeShift}
              onReopenShift={reopenShift}
              onExportProtocol={exportProtocol}
              edgePolicy={edgePolicy}
              onApplyPolicy={handleApplyPolicy}
              onLoadExample={loadExample}
            />
          )}
        </aside>

        <main
          className="main"
          style={{ "--timeline": `${timelineHeight}px` } as CSSProperties}
        >
          <MapView
            mode={tab}
            vehicles={vehicles}
            selectedVehicle={selectedVehicle}
            time={time}
            deviations={deviations}
            dump={dump}
            depot={depot}
            loadPoints={loadPoints}
            gps={gps}
            focusBbox={focusBbox}
            onSelectVehicle={(id) => setSelectedVehicle(id)}
            onSelectDeviation={selectDeviation}
          >
            {vehicle && segment && (
              <div className="inspector">
                <div className="inspector-head">
                  <i style={{ background: vehicle.color }} />
                  <b>{vehicle.id}</b>
                  <span>{classLabel(vehicle.class)}</span>
                </div>
                <div className="inspector-action">{KIND_LABEL[segment.kind]}</div>
                <div className="inspector-meta">{inspectorMeta}</div>
                {inspectorStreets.length > 0 && (
                  <div className="inspector-route">
                    <span className="field-title">Улицы в смене</span>
                    {inspectorStreets.slice(0, 5).map((row) => (
                      <div className="route-row" key={row.street}>
                        <span>{row.street}</span>
                        <small>{Math.round(row.minutes)} мин</small>
                      </div>
                    ))}
                    {inspectorStreets.length > 5 && (
                      <small className="hint">и ещё {inspectorStreets.length - 5} — в маршрутном листе</small>
                    )}
                  </div>
                )}
              </div>
            )}
            <div className="map-legend">
              <span><i className="lg-work" />уборка</span>
              <span><i className="lg-travel" />проезд</span>
              <span><i className="lg-load" />погрузка</span>
              <span><i className="lg-dump" />снегополигон</span>
              <span><i className="lg-gps" />GPS-факт</span>
              <span><i className="lg-dev" />отклонение</span>
            </div>
          </MapView>

          <KpiBar
            vehicles={vehicles}
            meta={planMeta}
            shiftStart={shiftStart}
            contractorName={contractorName}
            savedAt={savedAt}
            stale={stale}
            onRebuild={() => setRebuildToken((value) => value + 1)}
          />

          <div
            className="splitter"
            role="separator"
            aria-orientation="horizontal"
            aria-label="Изменить высоту таймлайна"
            aria-valuenow={timelineHeight}
            tabIndex={0}
            title="Потяните, чтобы изменить высоту таймлайна (двойной клик — сброс)"
            onPointerDown={onSplitterDown}
            onPointerMove={onSplitterMove}
            onPointerUp={onSplitterUp}
            onPointerCancel={onSplitterUp}
            onDoubleClick={() => setTimelineHeight(320)}
            onKeyDown={onSplitterKey}
          />

          <Timeline
            vehicles={vehicles}
            selectedVehicle={selectedVehicle}
            time={time}
            shiftEnd={shiftEnd}
            shiftStart={shiftStart}
            mode={tab}
            onSelect={select}
          />
        </main>
      </div>

      {toast && (
        <div className="toast" role="status" aria-live="polite">
          {toast}
        </div>
      )}

      {errorToast && (
        <div className="toast toast-error" role="alert" aria-live="assertive">
          <span>{errorToast.message}</span>
          {errorToast.requestId && (
            <span className="toast-request">
              <span>request_id:</span>
              <code>{errorToast.requestId}</code>
              <button type="button" onClick={() => copyRequestId(errorToast.requestId ?? "")}>
                Копировать
              </button>
            </span>
          )}
        </div>
      )}
    </div>
  );
}
