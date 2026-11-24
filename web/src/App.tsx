import { useEffect, useMemo, useState } from "react";
import {
  buildDemoPlan,
  fetchContractors,
  fetchHealth,
  type Contractor,
  type GpsPoint,
  type Health,
  type PlanDump,
  type PlanLoadPoint,
} from "./api";
import {
  KIND_LABEL,
  fmtClock,
  segmentAt,
  vehiclesFromPlan,
  type Deviation,
  type Vehicle,
} from "./demo";
import { MapView } from "./components/MapView";
import { Timeline } from "./components/Timeline";
import { PlannerPanel, type PlannerBuildParams } from "./pages/PlannerPanel";
import { AnalyticsPanel } from "./pages/AnalyticsPanel";

type Tab = "planner" | "analytics";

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
  const [depot, setDepot] = useState<PlanLoadPoint | null>(null);
  const [dump, setDump] = useState<PlanDump | null>(null);
  const [loadPoints, setLoadPoints] = useState<PlanLoadPoint[]>([]);
  const [selectedDeviationId, setSelectedDeviationId] = useState<string | null>(null);
  const [toast, setToast] = useState<string | null>(null);

  const vehicle = vehicles.find((item) => item.id === selectedVehicle);
  const segment = vehicle ? segmentAt(vehicle, time) : null;
  const selectedDeviation = deviations.find((item) => item.id === selectedDeviationId) ?? null;

  useEffect(() => {
    void fetchHealth().then(setHealth);
    void fetchContractors().then(setContractors);
  }, []);

  const shiftEnd = useMemo(() => {
    let end = 0;
    vehicles.forEach((item) =>
      item.timeline.forEach((segment) => {
        if (segment.end_s > end) end = segment.end_s;
      }),
    );
    return end > 0 ? end : 8 * 3600;
  }, [vehicles]);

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

  const handleBuild = async (params: PlannerBuildParams): Promise<string> => {
    // Clear the previous routes first, so the map visibly recalculates.
    setPlaying(false);
    setTime(0);
    setVehicles([]);
    setGps([]);
    setDeviations([]);
    setDump(null);
    setDepot(null);
    setLoadPoints([]);
    setSelectedVehicle(null);

    const result = await buildDemoPlan({
      contractor_id: params.contractorId,
      bbox: params.bbox,
      snow_cm: params.snow,
      engine: params.engine,
    });
    if (!result) throw new Error("backend не вернул план");

    const loaded = vehiclesFromPlan(result.plan);
    // Демо-генератор отдаёт dump/load_points на верхнем уровне, а конвейерный
    // план (/api/plan) — внутри meta. Читаем оба варианта, иначе при переходе
    // на /api/plan карта молча теряла полигон и точки погрузки.
    const meta = result.plan.meta ?? {};
    setVehicles(loaded);
    setDump(result.plan.dump ?? meta.dump ?? null);
    setDepot(result.plan.depot ?? meta.depot ?? null);
    setLoadPoints(result.plan.load_points ?? meta.load_points ?? []);
    setGps(result.analytics.gps);
    setDeviations(result.analytics.deviations as unknown as Deviation[]);
    setSelectedVehicle(loaded[0]?.id ?? null);
    setToast(`План готов: ${result.contractor.name}`);
    setSelectedDeviationId(result.analytics.deviations[0]?.id ?? null);

    const segments = result.plan.vehicles.reduce((sum, item) => sum + item.timeline.length, 0);
    const snowCm = Number(result.plan.meta?.snow_cm ?? params.snow);
    return `Снег ${snowCm} см · ${loaded.length} машин · ${segments} сегментов · район ${result.bbox
      .map((value) => Number(value).toFixed(3))
      .join(", ")}`;
  };

  useEffect(() => {
    if (!toast) return;
    const timer = window.setTimeout(() => setToast(null), 3200);
    return () => window.clearTimeout(timer);
  }, [toast]);

  const select = (vehicleId: string, nextTime: number) => {
    setSelectedVehicle(vehicleId);
    setTime(nextTime);
  };

  const selectDeviation = (id: string) => {
    setSelectedDeviationId(id);
    if (tab === "planner") setTab("analytics");
  };

  const saveDeviation = (id: string, reason: string, comment: string) => {
    setDeviations((prev) =>
      prev.map((item) =>
        item.id === id ? { ...item, reason, comment, status: "saved" as const } : item,
      ),
    );
    setToast(`Причина по ${id} сохранена и уйдёт в калибровку.`);
  };

  const inspectorMeta = segment
    ? [
        segment.street ?? segment.edge_id ?? `${segment.from_node ?? "—"} → ${segment.to_node ?? "—"}`,
        `${fmtClock(segment.start_s)}–${fmtClock(segment.end_s)}`,
        segment.pass ? `проход ${segment.pass}` : null,
      ]
        .filter(Boolean)
        .join(" · ")
    : "";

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
            <span className="playback-clock">{fmtClock(time)}</span>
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
            <PlannerPanel contractors={contractors} onBuild={handleBuild} />
          ) : (
            <AnalyticsPanel
              deviations={deviations}
              selectedDeviation={selectedDeviation}
              onSelectDeviation={selectDeviation}
              onSave={saveDeviation}
            />
          )}
        </aside>

        <main className="main">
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
            onSelectVehicle={(id) => setSelectedVehicle(id)}
            onSelectDeviation={selectDeviation}
          >
            {vehicle && segment && (
              <div className="inspector">
                <div className="inspector-head">
                  <i style={{ background: vehicle.color }} />
                  <b>{vehicle.id}</b>
                  <span>{vehicle.class}</span>
                </div>
                <div className="inspector-action">{KIND_LABEL[segment.kind]}</div>
                <div className="inspector-meta">{inspectorMeta}</div>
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

          <Timeline
            vehicles={vehicles}
            selectedVehicle={selectedVehicle}
            time={time}
            shiftEnd={shiftEnd}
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
    </div>
  );
}
