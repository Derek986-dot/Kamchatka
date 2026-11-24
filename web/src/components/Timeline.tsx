import {
  KIND_LABEL,
  fmtClock,
  kindColor,
  type Vehicle,
} from "../demo";

interface Props {
  vehicles: Vehicle[];
  selectedVehicle: string | null;
  time: number;
  shiftEnd: number;
  mode: "planner" | "analytics";
  onSelect: (vehicleId: string, time: number) => void;
}

export function Timeline({ vehicles, selectedVehicle, time, shiftEnd, mode, onSelect }: Props) {
  const span = Math.max(1, shiftEnd);
  const ticks = [0, span * 0.25, span * 0.5, span * 0.75, span];
  return (
    <section className={`timeline ${mode === "analytics" ? "timeline-analytics" : ""}`}>
      <div className="timeline-head">
        <span className="timeline-title">Таймлайн смены</span>
        <span className="timeline-now">{fmtClock(time)}</span>
        <span className="timeline-legend">
          {(["travel", "work", "wait", "load", "dump"] as const).map((kind) => (
            <span key={kind} className="legend-item">
              <i style={{ background: kindColor(kind) }} />
              {KIND_LABEL[kind]}
            </span>
          ))}
        </span>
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
              {fmtClock(tick)}
            </span>
          ))}
        </div>
      </div>

      <div className="timeline-rows">
        {vehicles.map((vehicle) => {
          const active = vehicle.id === selectedVehicle;
          return (
            <div key={vehicle.id} className={`timeline-row ${active ? "is-active" : ""}`}>
              <button
                type="button"
                className="timeline-label timeline-vehicle"
                onClick={() => onSelect(vehicle.id, time)}
                title={vehicle.class}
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
                    title={`${KIND_LABEL[segment.kind]} ${fmtClock(segment.start_s)}–${fmtClock(segment.end_s)}`}
                  />
                ))}
                <span className="timeline-cursor" style={{ left: `${(time / span) * 100}%` }} />
              </div>
            </div>
          );
        })}
      </div>
    </section>
  );
}
