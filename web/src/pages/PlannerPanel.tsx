import { useEffect, useRef, useState } from "react";
import { Button } from "@gravity-ui/uikit";
import type { Contractor, LonLatBbox } from "../api";
import { classLabel, fmtDateTime, fmtDuration, planStats, plural, workStreets, type Vehicle } from "../demo";
import { draftSignature, type PlannerBuildParams, type ShiftHistoryEntry } from "../params";

type Phase = "idle" | "building" | "done" | "error";

interface Props {
  contractors: Contractor[];
  vehicles: Vehicle[];
  shiftStart: string;
  initialBbox?: string[] | null;
  initialParams: PlannerBuildParams | null;
  builtSignature: string | null;
  onShiftStartChange: (value: string) => void;
  onBuild: (params: PlannerBuildParams, signature: string) => Promise<string>;
  onImportExcel: (file: File, params: PlannerBuildParams, signature: string) => Promise<string>;
  onParamsChange: (signature: string) => void;
  rebuildToken: number;
  onRebuild: () => void;
  stale: boolean;
  savedAt: number | null;
  onExportCsv: () => void;
  onExportGeoJson: () => void;
  onPrint: () => void;
  history: ShiftHistoryEntry[];
  onRestoreHistory: (entry: ShiftHistoryEntry) => void;
  onDeleteHistory: (id: string) => void;
}

const DEFAULT_DISTRICT: LonLatBbox = [158.453, 52.889, 158.833, 53.177];
const BBOX_HINTS = ["Запад (min lon)", "Юг (min lat)", "Восток (max lon)", "Север (max lat)"];

export function PlannerPanel({
  contractors,
  vehicles,
  shiftStart,
  initialBbox,
  initialParams,
  builtSignature,
  onShiftStartChange,
  onBuild,
  onImportExcel,
  onParamsChange,
  rebuildToken,
  onRebuild,
  stale,
  savedAt,
  onExportCsv,
  onExportGeoJson,
  onPrint,
  history,
  onRestoreHistory,
  onDeleteHistory,
}: Props) {
  const [contractorId, setContractorId] = useState(contractors[0]?.id ?? "");
  const [snow, setSnow] = useState(initialParams?.snow ?? 8);
  const [engine, setEngine] = useState(initialParams?.engine === "hgs" ? "hgs" : "swgi");
  const [phase, setPhase] = useState<Phase>("idle");
  const [excelPhase, setExcelPhase] = useState<Phase>("idle");
  const [message, setMessage] = useState<string | null>(null);

  const current = contractors.find((item) => item.id === contractorId) ?? contractors[0];
  const [bbox, setBbox] = useState<string[]>(() =>
    (initialBbox?.length ? initialBbox : (current?.district ?? DEFAULT_DISTRICT)).map(String),
  );
  const initialized = useRef(false);
  const appliedSignature = useRef<string | null>(null);
  const excelInput = useRef<HTMLInputElement | null>(null);

  useEffect(() => {
    if (!current || initialized.current) return;
    setContractorId((value) => value || current.id);
    if (!initialBbox?.length) setBbox(current.district.map(String));
    initialized.current = true;
    // Only react to the contractor list arriving / changing.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [current]);

  const signature = draftSignature(contractorId, bbox, snow, engine, shiftStart);
  useEffect(() => {
    onParamsChange(signature);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [signature]);

  // Restore the form values that produced the saved plan (after a page reload).
  useEffect(() => {
    if (!initialParams || !builtSignature) return;
    if (appliedSignature.current === builtSignature) return;
    appliedSignature.current = builtSignature;
    setContractorId(initialParams.contractorId);
    setBbox(initialParams.bbox.map(String));
    setSnow(initialParams.snow);
    setEngine(initialParams.engine === "hgs" ? "hgs" : "swgi");
  }, [initialParams, builtSignature]);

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
      setMessage("Проверьте район: запад < восток и юг < север.");
      return;
    }
    setPhase("building");
    setExcelPhase("idle");
    setMessage(null);
    try {
      const summary = await onBuild(
        {
          contractorId: contractorId || current?.id || "",
          bbox: numbers as LonLatBbox,
          snow,
          engine,
          shiftStart,
        },
        signature,
      );
      setPhase("done");
      setMessage(summary);
    } catch (error) {
      setPhase("error");
      setMessage("Ошибка: " + (error instanceof Error ? error.message : String(error)));
    }
  };

  const importExcel = async (file: File) => {
    setExcelPhase("building");
    setPhase("idle");
    setMessage(null);
    try {
      const summary = await onImportExcel(
        file,
        {
          contractorId: contractorId || current?.id || "",
          bbox: bbox.map(Number) as LonLatBbox,
          snow,
          engine,
          shiftStart,
        },
        signature,
      );
      setExcelPhase("done");
      setMessage(summary);
    } catch (error) {
      setExcelPhase("error");
      setMessage("Ошибка Excel: " + (error instanceof Error ? error.message : String(error)));
    }
  };

  const messagePhase = excelPhase !== "idle" ? excelPhase : phase;

  const lastRebuild = useRef(rebuildToken);
  useEffect(() => {
    if (rebuildToken !== lastRebuild.current) {
      lastRebuild.current = rebuildToken;
      void build();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [rebuildToken]);

  const savedClock = savedAt
    ? new Date(savedAt).toLocaleTimeString("ru-RU", { hour: "2-digit", minute: "2-digit" })
    : null;
  const planEnd = Math.max(
    1,
    ...vehicles.flatMap((vehicle) => vehicle.timeline.map((segment) => segment.end_s)),
  );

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
        <input
          ref={excelInput}
          type="file"
          accept=".xlsx,.xlsm"
          hidden
          onChange={(event) => {
            const file = event.target.files?.[0];
            if (file) void importExcel(file);
            event.currentTarget.value = "";
          }}
        />
        <Button
          view="outlined"
          size="s"
          loading={excelPhase === "building"}
          onClick={() => excelInput.current?.click()}
          title="Загрузить смену из Excel (.xlsx)"
        >
          Импорт Excel
        </Button>
        <Button
          view="outlined"
          size="s"
          onClick={() => window.open("/api/examples/demo_input.xlsx", "_blank")}
          title="Скачать шаблон Excel"
        >
          Шаблон
        </Button>
      </div>
      <p className="hint">Шаблон: листы смены, техники и рёбер. Подойдут файлы из data/examples/test_shift_*.xlsx.</p>

      <div className="field-group">
        <span className="field-title">Район обработки</span>
        <div className="bbox-grid">
          {bbox.map((value, index) => (
            <label className="bbox-cell" key={index}>
              <small>{BBOX_HINTS[index]}</small>
              <input
                value={value}
                onChange={(event) => {
                  const next = [...bbox];
                  next[index] = event.target.value;
                  setBbox(next);
                }}
                inputMode="decimal"
                aria-label={BBOX_HINTS[index]}
              />
            </label>
          ))}
        </div>
        <p className="hint">
          {current
            ? `Район ${current.name}: ${current.plows} ${plural(current.plows, ["плуг", "плуга", "плугов"])} · ${current.loaders} ${plural(current.loaders, ["погрузчик", "погрузчика", "погрузчиков"])} · ${current.trucks} ${plural(current.trucks, ["самосвал", "самосвала", "самосвалов"])}`
            : "район подставится после загрузки подрядчиков"}
        </p>
      </div>

      <label className="field">
        <span>Начало смены</span>
        <input
          type="datetime-local"
          value={shiftStart}
          onChange={(event) => onShiftStartChange(event.target.value)}
        />
      </label>
      <p className="hint">
        Смена в демо начинается с 00:00; выбор даты подключится к расчёту на этапе W2.
      </p>

      <div className="row">
        <label className="field grow">
          <span>Снег, см</span>
          <input
            type="number"
            min={1}
            max={60}
            value={snow}
            onChange={(event) => setSnow(Number(event.target.value))}
          />
        </label>
        <label className="field grow">
          <span>Движок</span>
          <select value={engine} onChange={(event) => setEngine(event.target.value)}>
            <option value="swgi">SWGI</option>
            <option value="hgs">HGS</option>
          </select>
        </label>
      </div>
      {engine === "hgs" && (
        <p className="hint">HGS: расчёт на городском графе, ~10 секунд.</p>
      )}

      <Button view="action" size="l" width="max" loading={phase === "building"} onClick={build}>
        {phase === "building" ? "Считаем план…" : "Спроектировать маршруты"}
      </Button>

      {stale && (
        <div className="stale-inline">
          <span>Параметры изменены — план устарел.</span>
          <button type="button" onClick={onRebuild}>
            Пересчитать
          </button>
        </div>
      )}

      {message && (
        <div
          className={`panel-message ${messagePhase === "done" ? "ok" : messagePhase === "error" ? "err" : ""}`}
          role={messagePhase === "error" ? "alert" : "status"}
          aria-live={messagePhase === "error" ? "assertive" : "polite"}
        >
          {message}
        </div>
      )}

      {savedClock && vehicles.length > 0 && (
        <p className="hint saved-hint">
          План сохранён в браузере в {savedClock} и вернётся после обновления страницы.
        </p>
      )}

      {history.length > 0 && (
        <div className="field-group history">
          <span className="field-title">История смен ({history.length})</span>
          {history.map((entry) => (
            <div className="history-row" key={entry.id}>
              <div className="history-main">
                <b>{entry.contractorName ?? "—"}</b>
                <small>
                  {fmtDateTime(entry.params.shiftStart)} ·{" "}
                  {entry.params.engine === "hgs" ? "HGS" : "SWGI"} · снег {entry.params.snow} см
                </small>
              </div>
              <button type="button" onClick={() => onRestoreHistory(entry)}>
                Открыть
              </button>
              <button
                type="button"
                className="history-del"
                title="Удалить из истории"
                onClick={() => onDeleteHistory(entry.id)}
              >
                ×
              </button>
            </div>
          ))}
          <p className="hint">История хранит настройки последних смен в этом браузере; план пересчитается при открытии.</p>
        </div>
      )}

      {vehicles.length > 0 && (
        <div className="field-group route-sheet">
          <span className="field-title">Маршрутный лист</span>
          <p className="hint">Кто, какие улицы и сколько времени убирает.</p>
          {vehicles.map((vehicle) => {
            const streets = workStreets(vehicle);
            const stats = planStats([vehicle]);
            const totalMinutes =
              Math.round(stats.workS / 60) +
              Math.round(stats.travelS / 60) +
              Math.round(stats.waitS / 60) +
              Math.round(stats.loadS / 60) +
              Math.round(stats.dumpS / 60);
            const total = totalMinutes * 60;
            const load = Math.round((total / planEnd) * 100);
            return (
              <details key={vehicle.id} className="route-vehicle">
                <summary>
                  <i style={{ background: vehicle.color }} />
                  <b>{vehicle.id}</b>
                  <span>{classLabel(vehicle.class)}</span>
                  <span className={`route-total ${load >= 95 ? "is-high" : ""}`}>
                    занято {fmtDuration(total)} · {load}%
                  </span>
                </summary>
                {streets.length === 0 ? (
                  <p className="hint">Уборки нет — только погрузка и вывоз.</p>
                ) : (
                  streets.map((row) => (
                    <div className="route-row" key={row.street}>
                      <span>{row.street}</span>
                      <small>
                        {Math.round(row.minutes)} мин
                        {row.passes > 1 ? ` · ${row.passes} прохода` : ""}
                      </small>
                    </div>
                  ))
                )}
                <div className="route-ops">
                  {stats.workS > 0 && <span>Уборка: {fmtDuration(stats.workS)}</span>}
                  <span>Перегоны: {fmtDuration(stats.travelS)}</span>
                  {vehicle.class === "loader" && stats.loads > 0 && (
                    <span>
                      Погрузки: {stats.loads} · {fmtDuration(stats.loadS)}
                    </span>
                  )}
                  {vehicle.class !== "loader" && stats.loads > 0 && (
                    <span>
                      Заездов под погрузку: {stats.loads} · {fmtDuration(stats.loadS)}
                    </span>
                  )}
                  {stats.dumps > 0 && (
                    <span>
                      Вывоз: {stats.dumps} · {fmtDuration(stats.dumpS)}
                    </span>
                  )}
                  {stats.waitS > 0 && <span>Ожидание: {fmtDuration(stats.waitS)}</span>}
                </div>
              </details>
            );
          })}
        </div>
      )}

      <div className="field-group">
        <span className="field-title">Выгрузка</span>
        <div className="row">
          <span className="disabled-hint" title="XLSX-экспорт пока недоступен — используйте CSV">
            <Button view="outlined" size="s" disabled>
              XLSX
            </Button>
          </span>
          <Button
            view="outlined"
            size="s"
            disabled={!vehicles.length || stale}
            onClick={onExportCsv}
            title={
              stale
                ? "План устарел — пересчитайте перед выгрузкой"
                : vehicles.length
                  ? "Скачать маршрутный лист CSV"
                  : "Сначала постройте план"
            }
          >
            CSV
          </Button>
          <Button
            view="outlined"
            size="s"
            disabled={!vehicles.length || stale}
            onClick={onExportGeoJson}
            title={
              stale
                ? "План устарел — пересчитайте перед выгрузкой"
                : vehicles.length
                  ? "Скачать маршруты GeoJSON"
                  : "Сначала постройте план"
            }
          >
            GeoJSON
          </Button>
          <Button
            view="outlined"
            size="s"
            disabled={!vehicles.length || stale}
            onClick={onPrint}
            title={
              stale
                ? "План устарел — пересчитайте перед печатью"
                : vehicles.length
                  ? "Открыть печатный маршрутный лист в новой вкладке"
                  : "Сначала постройте план"
            }
          >
            Печать
          </Button>
        </div>
        <p className="hint">
          CSV и GeoJSON скачиваются из браузера; «Печать» открывает лист в новой вкладке для проверки и печати.
        </p>
      </div>
    </div>
  );
}
