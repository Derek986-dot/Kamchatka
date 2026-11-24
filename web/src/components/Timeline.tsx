import {
  KIND_LABEL,
  SHIFT_END_S,
  fmtClock,
  kindColor,
  type Vehicle,
} from "../demo";

interface Props {
  vehicles: Vehicle[];
  selectedVehicle: string | null;
  time: number;
  mode: "planner" | "analytics";
  onSelect: (vehicleId: string, time: number) => void;
}

const TICKS = [0, 7200, 14400, 21600, SHIFT_END_S];

export function Timeline({ vehicles, selectedVehicle, time, mode, onSelect }: Props) {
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
          {TICKS.map((tick) => (
            <span
              key={tick}
              className="timeline-tick"
              style={{ left: `${(tick / SHIFT_END_S) * 100}%` }}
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
                onClick={(event) => {
                  const rect = event.currentTarget.getBoundingClientRect();
                  const share = Math.min(1, Math.max(0, (event.clientX - rect.left) / rect.width));
                  onSelect(vehicle.id, share * SHIFT_END_S);
                }}
              >
                {vehicle.timeline.map((segment, index) => (
                  <span
                    key={index}
                    className="timeline-segment"
                    style={{
                      left: `${(segment.start_s / SHIFT_END_S) * 100}%`,
                      width: `${Math.max(0.4, ((segment.end_s - segment.start_s) / SHIFT_END_S) * 100)}%`,
                      background: kindColor(segment.kind),
                    }}
                    title={`${KIND_LABEL[segment.kind]} ${fmtClock(segment.start_s)}–${fmtClock(segment.end_s)}`}
                  />
                ))}
                <span className="timeline-cursor" style={{ left: `${(time / SHIFT_END_S) * 100}%` }} />
              </div>
            </div>
          );
        })}
      </div>
    </section>
  );
}
