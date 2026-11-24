import { useEffect, useState } from "react";
import { fetchHealth, type Health } from "./api";
import {
  KIND_LABEL,
  demoDeviations,
  demoVehicles,
  fmtClock,
  segmentAt,
  type Deviation,
} from "./demo";
import { MapView } from "./components/MapView";
import { Timeline } from "./components/Timeline";
import { PlannerPanel } from "./pages/PlannerPanel";
import { AnalyticsPanel } from "./pages/AnalyticsPanel";

type Tab = "planner" | "analytics";

export function App() {
  const [tab, setTab] = useState<Tab>("planner");
  const [collapsed, setCollapsed] = useState(false);
  const [selectedVehicle, setSelectedVehicle] = useState<string | null>("П-01");
  const [time, setTime] = useState(4200);
  const [health, setHealth] = useState<Health | null>(null);
  const [deviations, setDeviations] = useState<Deviation[]>(demoDeviations);
  const [selectedDeviationId, setSelectedDeviationId] = useState<string | null>(null);
  const [toast, setToast] = useState<string | null>(null);

  const vehicles = demoVehicles;
  const vehicle = vehicles.find((item) => item.id === selectedVehicle);
  const segment = vehicle ? segmentAt(vehicle, time) : null;
  const selectedDeviation = deviations.find((item) => item.id === selectedDeviationId) ?? null;

  useEffect(() => {
    void fetchHealth().then(setHealth);
  }, []);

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
            <PlannerPanel />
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
              <span><i className="lg-dev" />отклонение</span>
            </div>
          </MapView>

          <Timeline
            vehicles={vehicles}
            selectedVehicle={selectedVehicle}
            time={time}
            mode={tab}
            onSelect={select}
          />
        </main>
      </div>

      {toast && <div className="toast">{toast}</div>}
    </div>
  );
}
