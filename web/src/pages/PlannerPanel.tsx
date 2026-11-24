import { useEffect, useState } from "react";
import { Button } from "@gravity-ui/uikit";
import type { Contractor, LonLatBbox } from "../api";

type Phase = "idle" | "building" | "done" | "error";

export interface PlannerBuildParams {
  contractorId: string;
  bbox: LonLatBbox;
  snow: number;
  engine: string;
}

interface Props {
  contractors: Contractor[];
  onBuild: (params: PlannerBuildParams) => Promise<string>;
}

const DEFAULT_DISTRICT: LonLatBbox = [158.453, 52.889, 158.833, 53.177];

export function PlannerPanel({ contractors, onBuild }: Props) {
  const [contractorId, setContractorId] = useState(contractors[0]?.id ?? "");
  const [shiftStart, setShiftStart] = useState("2026-11-24T08:00");
  const [snow, setSnow] = useState(8);
  const [engine, setEngine] = useState("swgi");
  const [phase, setPhase] = useState<Phase>("idle");
  const [message, setMessage] = useState<string | null>(null);

  const current = contractors.find((item) => item.id === contractorId) ?? contractors[0];
  const [bbox, setBbox] = useState<string[]>(() =>
    (current?.district ?? DEFAULT_DISTRICT).map(String),
  );

  useEffect(() => {
    if (!current) return;
    setContractorId((value) => value || current.id);
    setBbox(current.district.map(String));
    // Only react to the contractor list arriving / changing.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [contractors]);

  const chooseContractor = (id: string) => {
    setContractorId(id);
    const next = contractors.find((item) => item.id === id);
    if (next) setBbox(next.district.map(String));
    setPhase("idle");
    setMessage(null);
  };

  const build = async () => {
    const numbers = bbox.map(Number);
    if (
      numbers.length !== 4 ||
      numbers.some((value) => !Number.isFinite(value)) ||
      !(numbers[0] < numbers[2] && numbers[1] < numbers[3])
    ) {
      setPhase("error");
      setMessage("Проверьте bbox: minlon < maxlon и minlat < maxlat.");
      return;
    }
    setPhase("building");
    setMessage(null);
    try {
      const summary = await onBuild({
        contractorId: contractorId || current?.id || "",
        bbox: numbers as LonLatBbox,
        snow,
        engine,
      });
      setPhase("done");
      setMessage(summary);
    } catch (error) {
      setPhase("error");
      setMessage("Ошибка: " + (error instanceof Error ? error.message : String(error)));
    }
  };

  return (
    <div className="panel-content">
      <div className="panel-head">
        <span className="panel-kicker">Планировщик</span>
        <h2>Смена</h2>
        <p className="muted">Подрядчик, район обработки и параметры снегопада.</p>
      </div>

      <label className="field">
        <span>Подрядчик</span>
        <select
          value={contractorId}
          onChange={(event) => chooseContractor(event.target.value)}
          disabled={!contractors.length}
        >
          {contractors.length ? (
            contractors.map((item) => (
              <option key={item.id} value={item.id}>
                {item.name}
              </option>
            ))
          ) : (
            <option>Загрузка подрядчиков…</option>
          )}
        </select>
      </label>

      <div className="row">
        <Button view="outlined" size="s" onClick={() => setMessage("Импорт Excel/JSON: этап W2.")}>
          Импорт Excel
        </Button>
        <Button view="outlined" size="s" onClick={() => setMessage("Шаблон подрядчика: 7 листов, этап W2.")}>
          Шаблон
        </Button>
      </div>

      <div className="field-group">
        <span className="field-title">Район обработки (bbox)</span>
        <div className="bbox-grid">
          {bbox.map((value, index) => (
            <input
              key={index}
              value={value}
              onChange={(event) => {
                const next = [...bbox];
                next[index] = event.target.value;
                setBbox(next);
              }}
              inputMode="decimal"
              aria-label={["min lon", "min lat", "max lon", "max lat"][index]}
            />
          ))}
        </div>
        <p className="hint">
          {current
            ? `Район ${current.name}: ${current.plows} плугов · ${current.loaders} погрузчиков · ${current.trucks} самосвалов`
            : "район подставится после загрузки подрядчиков"}
        </p>
      </div>

      <label className="field">
        <span>Начало смены</span>
        <input
          type="datetime-local"
          value={shiftStart}
          onChange={(event) => setShiftStart(event.target.value)}
          disabled
          title="Пока не передаётся в расчёт: демо-генератор считает смену от 00:00 (этап W2)"
        />
      </label>
      <p className="hint">
        Смена в демо начинается с 00:00; выбор даты подключится к расчёту на этапе W2.
      </p>

      <div className="row">
        <label className="field grow">
          <span>Снег, см</span>
          <input type="number" min={1} max={60} value={snow} onChange={(event) => setSnow(Number(event.target.value))} />
        </label>
        <label className="field grow">
          <span>Движок</span>
          <select value={engine} onChange={(event) => setEngine(event.target.value)}>
            <option value="swgi">SWGI</option>
            <option value="hgs">HGS</option>
          </select>
        </label>
      </div>

      <Button view="action" size="l" width="max" loading={phase === "building"} onClick={build}>
        {phase === "building" ? "Считаем план…" : "Спроектировать маршруты"}
      </Button>

      {message && (
        <div
          className={`panel-message ${phase === "done" ? "ok" : phase === "error" ? "err" : ""}`}
          role={phase === "error" ? "alert" : "status"}
          aria-live={phase === "error" ? "assertive" : "polite"}
        >
          {message}
        </div>
      )}

      <div className="field-group">
        <span className="field-title">Выгрузка</span>
        <div className="row">
          <Button view="outlined" size="s" onClick={() => setMessage("Экспорт XLSX появится на этапе W2.")}>XLSX</Button>
          <Button view="outlined" size="s" onClick={() => setMessage("Экспорт CSV появится на этапе W2.")}>CSV</Button>
          <Button view="outlined" size="s" onClick={() => setMessage("Экспорт GeoJSON появится на этапе W2.")}>GeoJSON</Button>
        </div>
      </div>
    </div>
  );
}
