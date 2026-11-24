import { useState } from "react";
import { Button } from "@gravity-ui/uikit";

type Phase = "idle" | "building" | "done";

export function PlannerPanel() {
  const [contractor, setContractor] = useState("МУП «Спецавтохозяйство»");
  const [shiftStart, setShiftStart] = useState("2026-11-24T08:00");
  const [snow, setSnow] = useState(8);
  const [engine, setEngine] = useState("swgi");
  const [phase, setPhase] = useState<Phase>("idle");
  const [message, setMessage] = useState<string | null>(null);
  const [bbox, setBbox] = useState(["158.600", "52.980", "158.680", "53.040"]);

  const build = () => {
    setPhase("building");
    setMessage(null);
    window.setTimeout(() => {
      setPhase("done");
      setMessage("План готов: 4 машины · 52 вала · 57 рейсов · makespan 3:50");
    }, 1200);
  };

  const exportAs = (format: string) => {
    setMessage(`Экспорт ${format.toUpperCase()} появится на этапе W2 (API выгрузки).`);
  };

  return (
    <div className="panel-content">
      <div className="panel-head">
        <span className="panel-kicker">Планировщик</span>
        <h2>Смена</h2>
        <p className="muted">Подрядчик, регион и параметры снегопада.</p>
      </div>

      <label className="field">
        <span>Подрядчик</span>
        <select value={contractor} onChange={(event) => setContractor(event.target.value)}>
          <option>МУП «Спецавтохозяйство»</option>
          <option>ООО «Камчатка-Дорсервис»</option>
          <option>ИП Снегов А.А.</option>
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
        <span className="field-title">Регион (bbox на карте)</span>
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
        <p className="hint">рамка на карте: этап W3 · сейчас демо-значения</p>
      </div>

      <label className="field">
        <span>Начало смены</span>
        <input type="datetime-local" value={shiftStart} onChange={(event) => setShiftStart(event.target.value)} />
      </label>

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

      {message && <div className={`panel-message ${phase === "done" ? "ok" : ""}`}>{message}</div>}

      {phase === "done" && (
        <div className="summary">
          <div><b>52</b><span>вала</span></div>
          <div><b>57</b><span>рейсов</span></div>
          <div><b>3:50</b><span>makespan</span></div>
          <div><b>0</b><span>недостижимых</span></div>
        </div>
      )}

      <div className="field-group">
        <span className="field-title">Выгрузка</span>
        <div className="row">
          <Button view="outlined" size="s" onClick={() => exportAs("xlsx")}>XLSX</Button>
          <Button view="outlined" size="s" onClick={() => exportAs("csv")}>CSV</Button>
          <Button view="outlined" size="s" onClick={() => exportAs("geojson")}>GeoJSON</Button>
        </div>
      </div>
    </div>
  );
}
