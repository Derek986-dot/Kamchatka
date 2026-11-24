import { useEffect, useState } from "react";
import { Button } from "@gravity-ui/uikit";
import { fmtClock, type Deviation } from "../demo";

const REASONS = [
  { value: "wrong_street", label: "Не та улица / объезд" },
  { value: "traffic", label: "Пробки / объезд" },
  { value: "equipment", label: "Поломка техники" },
  { value: "snow", label: "Снегопад / видимость" },
  { value: "blocked", label: "Перекрытие / ДТП" },
  { value: "other", label: "Другое" },
];

interface Props {
  deviations: Deviation[];
  selectedDeviation: Deviation | null;
  onSelectDeviation: (id: string) => void;
  onSave: (id: string, reason: string, comment: string) => void;
}

export function AnalyticsPanel({ deviations, selectedDeviation, onSelectDeviation, onSave }: Props) {
  const [gpsFile, setGpsFile] = useState<string | null>(null);
  const [trackersFile, setTrackersFile] = useState<string | null>(null);
  const [shift, setShift] = useState("kamchatka-demo/2026-11-24");
  const [phase, setPhase] = useState<"idle" | "matching" | "done">("idle");
  const [reason, setReason] = useState("traffic");
  const [comment, setComment] = useState("");

  useEffect(() => {
    setReason(selectedDeviation?.reason ?? "traffic");
    setComment(selectedDeviation?.comment ?? "");
  }, [selectedDeviation]);

  const match = () => {
    setPhase("matching");
    window.setTimeout(() => setPhase("done"), 1000);
  };

  return (
    <div className="panel-content">
      <div className="panel-head">
        <span className="panel-kicker">Аналитика</span>
        <h2>Факт и отклонения</h2>
        <p className="muted">GPS, сопоставление с планом и причины отклонений.</p>
      </div>

      <label className="field file-field">
        <span>GPS (CSV / JSON)</span>
        <input
          type="file"
          accept=".csv,.json,text/csv,application/json"
          onChange={(event) => setGpsFile(event.target.files?.[0]?.name ?? null)}
        />
        <small>{gpsFile ?? "файл не выбран"}</small>
      </label>

      <label className="field file-field">
        <span>Справочник трекеров</span>
        <input
          type="file"
          accept=".csv,text/csv"
          onChange={(event) => setTrackersFile(event.target.files?.[0]?.name ?? null)}
        />
        <small>{trackersFile ?? "необязательно"}</small>
      </label>

      <label className="field">
        <span>Смена / план</span>
        <select value={shift} onChange={(event) => setShift(event.target.value)}>
          <option value="kamchatka-demo/2026-11-24">kamchatka-demo / 24.11.2026</option>
          <option value="kamchatka-demo/2026-11-23">kamchatka-demo / 23.11.2026</option>
        </select>
      </label>

      <Button view="action" size="l" width="max" loading={phase === "matching"} onClick={match}>
        {phase === "matching" ? "Сопоставляем…" : "Сопоставить с планом"}
      </Button>

      {phase === "done" && (
        <div className="panel-message ok">Сопоставлено: 2 отклонения, покрытие 87%.</div>
      )}

      <div className="field-group">
        <span className="field-title">Отклонения ({deviations.length})</span>
        <div className="deviation-list">
          {deviations.map((deviation) => (
            <button
              key={deviation.id}
              type="button"
              className={`deviation-item ${selectedDeviation?.id === deviation.id ? "is-active" : ""}`}
              onClick={() => onSelectDeviation(deviation.id)}
            >
              <span className={`deviation-dot ${deviation.status}`} />
              <span className="deviation-main">
                <b>{deviation.street}</b>
                <small>
                  {deviation.edge_id} · {fmtClock(deviation.time_s)} · {REASONS.find((r) => r.value === deviation.reason)?.label}
                </small>
              </span>
              <span className={`deviation-status ${deviation.status}`}>
                {deviation.status === "saved" ? "сохранено" : "новое"}
              </span>
            </button>
          ))}
        </div>
      </div>

      {selectedDeviation && (
        <div className="deviation-form">
          <span className="field-title">Причина для {selectedDeviation.edge_id}</span>
          <label className="field">
            <span>Код</span>
            <select value={reason} onChange={(event) => setReason(event.target.value)}>
              {REASONS.map((item) => (
                <option key={item.value} value={item.value}>{item.label}</option>
              ))}
            </select>
          </label>
          <label className="field">
            <span>Комментарий</span>
            <textarea rows={3} value={comment} onChange={(event) => setComment(event.target.value)} />
          </label>
          <Button view="action" width="max" onClick={() => onSave(selectedDeviation.id, reason, comment)}>
            Сохранить в обучение
          </Button>
          <p className="hint">клик по красному участку на карте тоже выбирает отклонение</p>
        </div>
      )}
    </div>
  );
}
