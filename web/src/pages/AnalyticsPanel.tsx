import { useEffect, useState } from "react";
import { Button } from "@gravity-ui/uikit";
import { previewAnalyticsPolicy, type EdgePolicy, type GpsPoint, type PolicyPreview, type PolicyReview } from "../api";
import { normalizeReason, REASONS, reasonLabel } from "../reasons";
import {
  approvePolicy,
  changeDirection,
  deviationsToReviews,
  formatDelta,
  policyEdgeCount,
  previewCanApply,
  summarizeReasons,
} from "../policy";
import { ANALYTICS_EXAMPLES } from "../analyticsExamples";
import {
  fmtClock,
  fmtDateTime,
  fmtShiftClock,
  parseGps,
  plural,
  type CoverageStats,
  type Deviation,
} from "../demo";

export interface PlanRef {
  contractor: string;
  shiftStart: string;
  vehicles: number;
  workSegments: number;
  snowCm: number | null;
  engine: string;
}

interface Props {
  deviations: Deviation[];
  selectedDeviation: Deviation | null;
  onSelectDeviation: (id: string) => void;
  onSave: (id: string, reason: string, comment: string) => void;
  onBulkSave: (ids: string[]) => void;
  planRef: PlanRef | null;
  coverage: CoverageStats | null;
  gpsCount: number;
  gpsSource: string | null;
  deviationsFromGps: boolean;
  gpsMatched: boolean | null;
  onImportGps: (points: GpsPoint[], fileName: string) => void;
  closedAt: number | null;
  onCloseShift: () => void;
  onReopenShift: () => void;
  onExportProtocol: () => void;
  /** Утверждённая политика рёбер (для применения к следующему плану). */
  edgePolicy: EdgePolicy | null;
  onApplyPolicy: (policy: EdgePolicy) => void;
  /** Загрузить пример как сохранённые отклонения смены. */
  onLoadExample: (reviews: PolicyReview[]) => void;
  /** Плашка о том, что плановая аналитика недоступна (HGS), но примеры и GPS-импорт работают. */
  notice?: string | null;
}

export function AnalyticsPanel({
  deviations,
  selectedDeviation,
  onSelectDeviation,
  onSave,
  onBulkSave,
  planRef,
  coverage,
  gpsCount,
  gpsSource,
  deviationsFromGps,
  gpsMatched,
  onImportGps,
  closedAt,
  onCloseShift,
  onReopenShift,
  onExportProtocol,
  edgePolicy,
  onApplyPolicy,
  onLoadExample,
  notice,
}: Props) {
  const [gpsFile, setGpsFile] = useState<string | null>(null);
  const [importNote, setImportNote] = useState<string | null>(null);
  const [importError, setImportError] = useState<string | null>(null);
  const [match, setMatch] = useState<{ ok: boolean; text: string } | null>(null);
  const [reason, setReason] = useState("traffic");
  const [comment, setComment] = useState("");
  const [statusFilter, setStatusFilter] = useState("all");
  const [vehicleFilter, setVehicleFilter] = useState("all");
  const [preview, setPreview] = useState<PolicyPreview | null>(null);
  const [previewState, setPreviewState] = useState<"idle" | "loading" | "error">("idle");
  const [previewError, setPreviewError] = useState<string | null>(null);

  useEffect(() => {
    setReason(normalizeReason(selectedDeviation?.reason ?? "traffic"));
    setComment(selectedDeviation?.comment ?? "");
  }, [selectedDeviation]);

  const vehiclesWithDeviations = [
    ...new Set(deviations.map((item) => item.vehicle).filter((value): value is string => Boolean(value))),
  ];
  const visibleDeviations = deviations.filter(
    (item) =>
      (statusFilter === "all" || item.status === statusFilter) &&
      (vehicleFilter === "all" || item.vehicle === vehicleFilter),
  );
  const newIds = visibleDeviations.filter((item) => item.status === "new").map((item) => item.id);
  const newCount = deviations.filter((item) => item.status === "new").length;
  const savedDeviations = deviations.filter((item) => item.status === "saved");
  const reviews = deviationsToReviews(savedDeviations);

  const requestPreview = async (requestReviews: PolicyReview[]) => {
    setPreviewState("loading");
    setPreviewError(null);
    try {
      const result = await previewAnalyticsPolicy({ reviews: requestReviews, min_support: 1 });
      setPreview(result);
      setPreviewState("idle");
    } catch (error) {
      setPreviewState("error");
      setPreviewError(error instanceof Error ? error.message : String(error));
    }
  };

  const runPreview = () => void requestPreview(reviews);

  const loadExample = (exampleReviews: PolicyReview[]) => {
    onLoadExample(exampleReviews);
    void requestPreview(exampleReviews);
  };

  const applyPolicy = () => {
    if (!preview || !previewCanApply(preview)) return;
    onApplyPolicy(approvePolicy(preview.policy));
  };

  const handleGpsFile = async (file: File | undefined) => {
    if (!file) return;
    setGpsFile(file.name);
    setMatch(null);
    setImportError(null);
    setImportNote(null);
    try {
      const text = await file.text();
      const parsed = parseGps(text);
      if (!parsed.points.length) {
        setImportError("В файле не нашлись точки: нужны колонки lat и lon (CSV) или поля lat/lon (JSON).");
        return;
      }
      onImportGps(parsed.points, file.name);
      const skipped = parsed.skipped ? `, пропущено строк: ${parsed.skipped}` : "";
      setImportNote(`Загружено точек: ${parsed.points.length}${skipped}.`);
    } catch (error) {
      setImportError("Не удалось прочитать файл: " + (error instanceof Error ? error.message : String(error)));
    }
  };

  const runMatch = () => {
    if (!planRef) {
      setMatch({ ok: false, text: "Сначала постройте план в «Планировщике» — сопоставлять пока не с чем." });
      return;
    }
    if (!gpsCount) {
      setMatch({ ok: false, text: "Нет GPS-точек: загрузите GPS-файл или постройте план с демо-GPS." });
      return;
    }
    const coverageText = coverage
      ? `покрытие ${coverage.percent}% уборочных сегментов (${coverage.covered} из ${coverage.planned})`
      : "покрытие не рассчитано";
    if (coverage && coverage.percent === 0) {
      setMatch({
        ok: false,
        text: `GPS не совпал с планом: ${coverage.percent}% покрытия (${coverage.covered} из ${coverage.planned}). Проверьте район и время смены — отклонения не сформированы.`,
      });
      return;
    }
    setMatch({
      ok: true,
      text: `Сопоставлено: ${deviations.length} ${plural(deviations.length, ["отклонение", "отклонения", "отклонений"])} · ${coverageText} · ${gpsCount} ${plural(gpsCount, ["GPS-точка", "GPS-точки", "GPS-точек"])}.`,
    });
  };

  return (
    <div className="panel-content">
      <div className="panel-head">
        <span className="panel-kicker">Аналитика</span>
        <h2>Факт и отклонения</h2>
        <p className="muted">GPS, сопоставление с планом и причины отклонений.</p>
      </div>

      {notice && <div className="panel-message info">{notice}</div>}

      <div className="plan-ref">
        <span className="field-title">Смена / план</span>
        {planRef ? (
          <>
            <b>{planRef.contractor}</b>
            <small>
              {fmtDateTime(planRef.shiftStart)} · {planRef.vehicles}{" "}
              {plural(planRef.vehicles, ["машина", "машины", "машин"])} · {planRef.workSegments}{" "}
              {plural(planRef.workSegments, ["участок", "участка", "участков"])} уборки
              {planRef.snowCm != null ? ` · снег ${planRef.snowCm} см` : ""}
            </small>
          </>
        ) : (
          <small>План не построен. Смена появится здесь после расчёта в «Планировщике».</small>
        )}
      </div>

      <>
        <label className="field file-field">
            <span>GPS (CSV / JSON)</span>
            <input
              type="file"
              accept=".csv,.json,text/csv,application/json"
              onChange={(event) => void handleGpsFile(event.target.files?.[0])}
            />
            <small>
              {gpsFile
                ? `файл: ${gpsFile}`
                : gpsSource
                  ? `сейчас: ${gpsSource}, ${gpsCount} ${plural(gpsCount, ["точка", "точки", "точек"])}`
                  : "файл не выбран"}
            </small>
          </label>
          <p className="hint">CSV: колонки tracker_id, timestamp, lat, lon. Точки сразу появляются на карте.</p>
          {importNote && <div className="panel-message ok">{importNote}</div>}
          {importError && <div className="panel-message err">{importError}</div>}
          {gpsMatched === false && (
            <div className="panel-message err">
              GPS не совпал с планом: 0% покрытия. Проверьте район и время смены — отклонения не сформированы и в калибровку не пойдут.
            </div>
          )}

          <Button view="action" size="l" width="max" onClick={runMatch}>
            Сопоставить с планом
          </Button>

        {match && <div className={`panel-message ${match.ok ? "ok" : "err"}`}>{match.text}</div>}
      </>

      <div className={`shift-status ${closedAt ? "is-closed" : ""}`}>
        <div>
          <span className="field-title">Разбор смены</span>
          {closedAt ? (
            <b>Закрыт {new Date(closedAt).toLocaleString("ru-RU")}</b>
          ) : (
            <small>
              {newCount > 0
                ? `Новых: ${newCount} из ${deviations.length}`
                : `Все ${deviations.length} отклонений разобраны`}
            </small>
          )}
        </div>
        {closedAt ? (
          <Button view="outlined" size="s" onClick={onReopenShift}>
            Открыть заново
          </Button>
        ) : (
          <Button
            view="action"
            size="s"
            disabled={!planRef || !deviations.length || newCount > 0}
            onClick={onCloseShift}
            title={
              !deviations.length
                ? "Разбирать нечего"
                : newCount > 0
                  ? "Сначала разберите все новые отклонения"
                  : "Закрыть смену и сформировать протокол"
            }
          >
            Закрыть разбор
          </Button>
        )}
      </div>

      <div className="field-group" hidden={Boolean(closedAt)}>
        <span className="field-title">Отклонения ({deviations.length})</span>
        {planRef && deviations.length > 0 && (
          <p className="hint">
            {deviationsFromGps
              ? "Отклонения рассчитаны по загруженному GPS: пропущенные участки плана."
              : "Источник отклонений — демо-аналитика построенного плана; ваш GPS влияет на покрытие."}
          </p>
        )}
        {deviations.length > 0 && (
          <div className="deviation-filters">
            <select
              value={statusFilter}
              onChange={(event) => setStatusFilter(event.target.value)}
              aria-label="Фильтр отклонений по статусу"
            >
              <option value="all">Все статусы</option>
              <option value="new">Новые</option>
              <option value="saved">Сохранённые</option>
            </select>
            <select
              value={vehicleFilter}
              onChange={(event) => setVehicleFilter(event.target.value)}
              aria-label="Фильтр отклонений по машине"
            >
              <option value="all">Все машины</option>
              {vehiclesWithDeviations.map((id) => (
                <option key={id} value={id}>
                  {id}
                </option>
              ))}
            </select>
            <small>
              Показано {visibleDeviations.length} из {deviations.length}
            </small>
          </div>
        )}
        {newIds.length > 1 && (
          <Button
            view="outlined"
            size="s"
            width="max"
            disabled={Boolean(closedAt)}
            onClick={() => onBulkSave(newIds)}
          >
            Подтвердить все новые ({newIds.length})
          </Button>
        )}
        <div className="deviation-list">
          {visibleDeviations.length === 0 ? (
            <p className="hint">
              {deviations.length === 0
                ? "Отклонений нет — либо план ещё не построен."
                : "Под фильтр ничего не попало — измените статус или машину."}
            </p>
          ) : (
            visibleDeviations.map((deviation) => (
              <button
                key={deviation.id}
                type="button"
                className={`deviation-item ${selectedDeviation?.id === deviation.id ? "is-active" : ""}`}
                title={`Участок ${deviation.edge_id}${deviation.planned_street ? ` · по плану ${deviation.planned_street}` : ""}`}
                onClick={() => onSelectDeviation(deviation.id)}
              >
                <span className={`deviation-dot ${deviation.status}`} />
                <span className="deviation-main">
                  <b>
                    {deviation.vehicle ? `${deviation.vehicle} · ` : ""}
                    {deviation.street}
                  </b>
                  <small>
                    {planRef ? fmtShiftClock(planRef.shiftStart, deviation.time_s) : fmtClock(deviation.time_s)} ·{" "}
                    {reasonLabel(deviation.reason)}
                  </small>
                </span>
                <span className={`deviation-status ${deviation.status}`}>
                  {deviation.status === "saved" ? "сохранено" : "новое"}
                </span>
              </button>
            ))
          )}
        </div>
      </div>

      {selectedDeviation && (
        <div className="deviation-form" hidden={Boolean(closedAt)}>
          <span className="field-title">
            Причина для {selectedDeviation.vehicle ? `${selectedDeviation.vehicle} · ` : ""}
            {selectedDeviation.street}
            {planRef ? ` · ${fmtShiftClock(planRef.shiftStart, selectedDeviation.time_s)}` : ""}
          </span>
          {selectedDeviation.planned_street && selectedDeviation.planned_street !== selectedDeviation.street && (
            <p className="hint">
              По плану: «{selectedDeviation.planned_street}», факт: «{selectedDeviation.street}».
            </p>
          )}
          {selectedDeviation.note && <p className="hint">{selectedDeviation.note}</p>}
          <label className="field">
            <span>Код</span>
            <select
              value={reason}
              disabled={Boolean(closedAt)}
              onChange={(event) => setReason(event.target.value)}
            >
              {REASONS.map((item) => (
                <option key={item.code} value={item.code}>
                  {item.label}
                </option>
              ))}
            </select>
          </label>
          <label className="field">
            <span>Комментарий</span>
            <textarea
              rows={3}
              value={comment}
              disabled={Boolean(closedAt)}
              onChange={(event) => setComment(event.target.value)}
            />
          </label>
          <Button
            view="action"
            width="max"
            disabled={Boolean(closedAt)}
            onClick={() => onSave(selectedDeviation.id, reason, comment)}
          >
            Сохранить в обучение
          </Button>
          <p className="hint">
            {closedAt
              ? "Смена закрыта — откройте разбор заново, чтобы менять причины."
              : "Клик по красному участку на карте тоже выбирает отклонение."}
          </p>
        </div>
      )}

      <div className="field-group policy">
        <span className="field-title">Влияние на веса</span>
        <p className="hint">
          Сохранённые причины обучают политику рёбер: меняют стоимость проезда,
          срочность и разрешённый скип уборки.
        </p>
        {edgePolicy && (
          <p className="hint">
            Активная политика: {edgePolicy.version} ({policyEdgeCount(edgePolicy)}{" "}
            {plural(policyEdgeCount(edgePolicy), ["ребро", "ребра", "рёбер"])}).
          </p>
        )}
        <div className="row policy-actions">
          <Button
            view="action"
            size="s"
            loading={previewState === "loading"}
            disabled={Boolean(closedAt)}
            onClick={runPreview}
          >
            Рассчитать влияние
          </Button>
          <small className="muted">сохранённых отклонений: {savedDeviations.length}</small>
        </div>
        {previewState === "error" && <div className="panel-message err">{previewError}</div>}
        {preview && preview.edges.length === 0 && (
          <p className="hint">
            {savedDeviations.length === 0
              ? "Пока нет подтверждённых отклонений с причинами."
              : "Причины не меняют веса (поломка/очередь/GPS)."}
          </p>
        )}
        {preview && preview.edges.length > 0 && (
          <>
            <div className="policy-table-wrap">
              <table className="policy-table">
                <thead>
                  <tr>
                    <th>Ребро</th>
                    <th>Причина</th>
                    <th>travel</th>
                    <th>priority</th>
                    <th>Скип</th>
                  </tr>
                </thead>
                <tbody>
                  {preview.edges.map((row) => (
                    <tr key={row.edge_id}>
                      <td>
                        <code>{row.edge_id}</code>
                        <small>
                          {row.planned_edge_id ?? "—"}
                          {row.actual_edge_id && row.actual_edge_id !== row.planned_edge_id
                            ? ` → ${row.actual_edge_id}`
                            : ""}
                        </small>
                      </td>
                      <td>
                        <small>{summarizeReasons(row.reasons)}</small>
                      </td>
                      <td
                        className={`policy-delta ${changeDirection(row.travel_before, row.travel_after)}`}
                      >
                        {formatDelta(row.travel_before, row.travel_after)}
                      </td>
                      <td
                        className={`policy-delta ${changeDirection(row.priority_before, row.priority_after)}`}
                      >
                        {formatDelta(row.priority_before, row.priority_after)}
                      </td>
                      <td>{row.skip_service ? "да" : "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <ul className="policy-explain">
              {preview.explanation.map((line) => (
                <li key={line}>{line}</li>
              ))}
            </ul>
            <Button view="action" size="l" width="max" onClick={applyPolicy}>
              Утвердить и применить к следующему плану
            </Button>
          </>
        )}

        <span className="field-title">Примеры</span>
        {ANALYTICS_EXAMPLES.map((example) => (
          <div className="policy-example" key={example.id}>
            <b>{example.title}</b>
            <small>{example.description}</small>
            <div className="policy-example-meta">
              {example.reviews.map((review, index) => (
                <span key={index}>
                  {review.vehicle_id ? `${review.vehicle_id}: ` : ""}
                  {review.planned_edge_id ?? review.edge_id} → {review.actual_edge_id ?? "пропуск"}{" "}
                  · {reasonLabel(review.reason)}
                </span>
              ))}
            </div>
            <Button
              view="outlined"
              size="s"
              disabled={Boolean(closedAt)}
              onClick={() => loadExample(example.reviews)}
            >
              Загрузить пример
            </Button>
          </div>
        ))}
      </div>

      {closedAt && (
        <div className="protocol">
          <span className="field-title">Протокол разбора смены</span>
          {planRef && (
            <p className="hint">
              {planRef.contractor} · {fmtDateTime(planRef.shiftStart)} · закрыт{" "}
              {new Date(closedAt).toLocaleString("ru-RU")}
            </p>
          )}
          <p className="protocol-totals">
            Подтверждено: {savedDeviations.length} · GPS: {gpsCount}{" "}
            {plural(gpsCount, ["точка", "точки", "точек"])}
            {coverage ? ` · покрытие ${coverage.percent}%` : ""}
          </p>
          <Button view="outlined" size="s" onClick={onExportProtocol}>
            Скачать протокол CSV
          </Button>
          {savedDeviations.length === 0 ? (
            <p className="hint">Подтверждённых отклонений нет.</p>
          ) : (
            savedDeviations.map((deviation) => (
              <div className="protocol-row" key={deviation.id}>
                <b>
                  {deviation.vehicle ? `${deviation.vehicle} · ` : ""}
                  {deviation.street}
                </b>
                <small>
                  {planRef ? fmtShiftClock(planRef.shiftStart, deviation.time_s) : fmtClock(deviation.time_s)} ·{" "}
                  {reasonLabel(deviation.reason)}
                  {deviation.comment ? ` · «${deviation.comment}»` : ""}
                </small>
              </div>
            ))
          )}
        </div>
      )}
    </div>
  );
}
