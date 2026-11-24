import { useState } from "react";
import {
  KIND_LABEL,
  classLabel,
  fmtShiftTick,
  fmtShiftWindow,
  kindColor,
  type Vehicle,
} from "../demo";

interface Props {
  vehicles: Vehicle[];
  selectedVehicle: string | null;
  time: number;
  shiftEnd: number;
  shiftStart: string;
  mode: "planner" | "analytics";
  onSelect: (vehicleId: string, time: number) => void;
}

export function Timeline({ vehicles, selectedVehicle, time, shiftEnd, shiftStart, mode, onSelect }: Props) {
  const span = Math.max(1, shiftEnd);
  const step = Math.max(1800, Math.ceil(span / 5 / 1800) * 1800);
  const ticks: number[] = [];
  for (let tick = 0; tick < span; tick += step) ticks.push(tick);
  ticks.push(span);
  const [query, setQuery] = useState("");
  const [classFilter, setClassFilter] = useState("all");
  const normalizedQuery = query.trim().toLowerCase();
  const filtered = vehicles.filter(
    (vehicle) =>
      (classFilter === "all" || vehicle.class === classFilter) &&
      vehicle.id.toLowerCase().includes(normalizedQuery),
  );
  const pinned =
    selectedVehicle && !filtered.some((vehicle) => vehicle.id === selectedVehicle)
      ? vehicles.find((vehicle) => vehicle.id === selectedVehicle)
      : undefined;
  const rows = pinned ? [pinned, ...filtered] : filtered;
  return (
    <section className={`timeline ${mode === "analytics" ? "timeline-analytics" : ""}`}>
      <div className="timeline-head">
        <span className="timeline-title">Таймлайн смены</span>
        <span className="timeline-now">{fmtShiftTick(shiftStart, time)}</span>
        <span className="timeline-range">
          {fmtShiftTick(shiftStart, 0)}–{fmtShiftWindow(shiftStart, span)} — окно смены
        </span>
        <span className="timeline-legend">
          {(["travel", "work", "wait", "load", "dump"] as const).map((kind) => (
            <span key={kind} className="legend-item">
              <i style={{ background: kindColor(kind) }} />
              {KIND_LABEL[kind]}
            </span>
          ))}
        </span>
      </div>

      <div className="timeline-filter">
        <input
          value={query}
          onChange={(event) => setQuery(event.target.value)}
          placeholder="Найти машину: П-03, С-1…"
          aria-label="Поиск машины"
        />
        <select
          value={classFilter}
          onChange={(event) => setClassFilter(event.target.value)}
          aria-label="Фильтр по классу техники"
        >
          <option value="all">Все классы</option>
          <option value="plow">Плуги</option>
          <option value="loader">Погрузчики</option>
          <option value="truck">Самосвалы</option>
        </select>
        <small>
          Показано {filtered.length} из {vehicles.length}
          {pinned ? " · выбранная машина закреплена" : ""}
        </small>
      </div>

      <div className="timeline-axis">
        <span className="timeline-label" />
        <div className="timeline-track">
          {ticks.map((tick) => (
            <span
              key={tick}
              className="timeline-tick"
              style={{ left: `${(tick / span) * 100}%` }}
            >
              {fmtShiftTick(shiftStart, tick)}
            </span>
          ))}
        </div>
      </div>

      <div className="timeline-rows">
        {rows.map((vehicle) => {
          const active = vehicle.id === selectedVehicle;
          return (
            <div
              key={vehicle.id}
              className={`timeline-row ${active ? "is-active" : ""} ${vehicle.id === pinned?.id ? "is-pinned" : ""}`}
            >
              <button
                type="button"
                className="timeline-label timeline-vehicle"
                onClick={() => onSelect(vehicle.id, time)}
                title={classLabel(vehicle.class)}
              >
                <i style={{ background: vehicle.color }} />
                {vehicle.id}
              </button>
              <div
                className="timeline-track"
                role="button"
                tabIndex={0}
                aria-label={`Таймлайн ${vehicle.id}: стрелки — выбрать время`}
                onClick={(event) => {
                  const rect = event.currentTarget.getBoundingClientRect();
                  const share = Math.min(1, Math.max(0, (event.clientX - rect.left) / rect.width));
                  onSelect(vehicle.id, share * span);
                }}
                onKeyDown={(event) => {
                  // Трек был доступен только мышью: клавиатурой машину не выбрать.
                  const step = span / 20;
                  if (event.key === "ArrowRight") {
                    event.preventDefault();
                    onSelect(vehicle.id, Math.min(span, time + step));
                  } else if (event.key === "ArrowLeft") {
                    event.preventDefault();
                    onSelect(vehicle.id, Math.max(0, time - step));
                  } else if (event.key === "Enter" || event.key === " ") {
                    event.preventDefault();
                    onSelect(vehicle.id, time);
                  }
                }}
              >
                {vehicle.timeline.map((segment, index) => (
                  <span
                    key={index}
                    className="timeline-segment"
                    style={{
                      left: `${(segment.start_s / span) * 100}%`,
                      width: `${Math.max(0.4, ((segment.end_s - segment.start_s) / span) * 100)}%`,
                      background: kindColor(segment.kind),
                    }}
                    title={`${KIND_LABEL[segment.kind]}${segment.street ? ` · ${segment.street}` : ""} ${fmtShiftTick(shiftStart, segment.start_s)}–${fmtShiftTick(shiftStart, segment.end_s)}`}
                  />
                ))}
                <span className="timeline-cursor" style={{ left: `${(time / span) * 100}%` }} />
              </div>
            </div>
          );
        })}
        {filtered.length === 0 && (
          <p className="timeline-empty">Машины не найдены — очистите поиск или выберите другой класс.</p>
        )}
      </div>
    </section>
  );
}
