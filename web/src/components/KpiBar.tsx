import { fmtDateTime, fmtDuration, fmtShiftWindow, passesCount, planStats, type Vehicle } from "../demo";

interface Props {
  vehicles: Vehicle[];
  meta: Record<string, unknown> | null;
  shiftStart: string;
  contractorName: string | null;
  savedAt: number | null;
  stale: boolean;
  onRebuild: () => void;
}

export function KpiBar({
  vehicles,
  meta,
  shiftStart,
  contractorName,
  savedAt,
  stale,
  onRebuild,
}: Props) {
  const stats = planStats(vehicles);
  const snow = Number(meta?.snow_cm);
  const passes = passesCount(vehicles) || Number(meta?.passes);
  const loadCycles = stats.loaderLoads || stats.loads;
  const engine = typeof meta?.engine === "string" ? meta.engine.toUpperCase() : null;

  if (!vehicles.length) {
    return (
      <div className="kpi-bar is-empty">
        <span className="kpi-empty">
          План не построен — выберите подрядчика и нажмите «Спроектировать маршруты».
        </span>
      </div>
    );
  }

  const savedClock = savedAt
    ? new Date(savedAt).toLocaleTimeString("ru-RU", { hour: "2-digit", minute: "2-digit" })
    : null;

  return (
    <div className={`kpi-bar ${stale ? "is-stale" : ""}`}>
      {stale && (
        <div className="stale-note">
          <b>Параметры изменены — план устарел.</b>
          <span>На экране план для прежних условий.</span>
          <button type="button" onClick={onRebuild}>
            Пересчитать
          </button>
        </div>
      )}
      <div className="kpi-items">
        <div className="kpi-item kpi-plan">
          <span className="kpi-label">Смена</span>
          <b>
            {contractorName ?? "—"}
            {engine && (
              <>
                {" "}
                <span className={`engine-badge ${engine === "HGS" ? "is-hgs" : ""}`}>{engine}</span>
              </>
            )}
          </b>
          <small>
            {fmtDateTime(shiftStart)} → {fmtShiftWindow(shiftStart, stats.shiftEndS)}
          </small>
        </div>
        <div className="kpi-item" title="Длительность плана от начала смены до последней операции">
          <span className="kpi-label">Окно</span>
          <b>{fmtDuration(stats.shiftEndS)}</b>
        </div>
        <div className="kpi-item">
          <span className="kpi-label">Машины</span>
          <b>{stats.vehicles}</b>
        </div>
        <div className="kpi-item" title="Сумма времени уборки по всем машинам">
          <span className="kpi-label">Уборка Σ</span>
          <b>{fmtDuration(stats.workS)}</b>
        </div>
        <div className="kpi-item" title="Суммарный пробег всех машин по плану">
          <span className="kpi-label">Пробег Σ</span>
          <b>{stats.totalKm.toFixed(1)} км</b>
        </div>
        <div className="kpi-item" title="Циклы погрузчиков; заезды самосвалов под погрузку считаются внутри рейса">
          <span className="kpi-label">Погрузок</span>
          <b>{loadCycles}</b>
        </div>
        <div className="kpi-item" title="Рейсы на снегополигон (разгрузки)">
          <span className="kpi-label">Вывозов</span>
          <b>{stats.dumps}</b>
        </div>
        {Number.isFinite(snow) && (
          <div className="kpi-item">
            <span className="kpi-label">Снег</span>
            <b>{snow} см</b>
          </div>
        )}
        {Number.isFinite(passes) && (
          <div className="kpi-item" title="Проходов по каждой улице (из плана)">
            <span className="kpi-label">Проходов</span>
            <b>{passes}</b>
          </div>
        )}
        {savedClock && (
          <div className="kpi-item kpi-saved" title="План хранится в этом браузере">
            <span className="kpi-label">Сохранено</span>
            <b>{savedClock}</b>
          </div>
        )}
      </div>
    </div>
  );
}
