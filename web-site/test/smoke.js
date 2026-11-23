/* Снегоплан — функциональный smoke-тест без зависимостей (Node).
   Проверяет чистые модули (util, gps), демо-данные и валидацию входа/плана.
   DOM-модули (map/plan/analytics/app) проверяются синтаксически через node --check. */
"use strict";
const fs = require("fs");
const path = require("path");
const vm = require("vm");

const root = path.join(__dirname, "..");
let failures = 0;

function ok(cond, name) {
  if (cond) console.log("  ok  " + name);
  else { failures++; console.error("FAIL  " + name); }
}

/* --- загрузка чистых модулей в изолированный контекст --- */
const ctx = { window: {}, console, Date, Math, Number, String, Array, Object, JSON, Infinity, isFinite, RegExp, Error };
ctx.window = ctx; // модули пишут window.SP и используют глобальные ф-ции
vm.createContext(ctx);
for (const f of ["js/util.js", "js/gps.js", "js/data-demo.js"]) {
  vm.runInContext(fs.readFileSync(path.join(root, f), "utf8"), ctx, { filename: f });
}
const SP = ctx.SP;

console.log("smoke: модули util/gps/data-demo загружены");

/* --- утилиты --- */
ok(SP.escapeHtml('<b "x">') === "&lt;b &quot;x&quot;&gt;", "escapeHtml экранирует HTML");
ok(SP.fmtClock(3661) === "01:01:01", "fmtClock 3661 -> 01:01:01");
ok(SP.fmtClock(30 * 3600) === "30:00:00", "fmtClock 30 ч не заворачивается в 06:00 (смена через полночь)");
ok(SP.fmtClock(50 * 3600) === "02:00:00", "fmtClock свыше 48 ч считается новыми сутками");
ok(SP.fmtDur(3900) === "1 ч 5 мин", "fmtDur 3900 -> 1 ч 5 мин");
ok(SP.toCSV([["a;b", 'c"d']]).indexOf("﻿") === 0, "CSV начинается с BOM");
ok(SP.toCSV([['x"y']]).includes('"x""y"'), "CSV кавычки экранируются");
ok(SP.toCSV([["=1+1"]]).includes("'=1+1"), "CSV: формула '=' нейтрализуется апострофом");
ok(SP.toCSV([[" +2"], ["@x"], ["-y"]]).includes("' +2") &&
   SP.toCSV([[" +2"], ["@x"], ["-y"]]).includes("'@x") &&
   SP.toCSV([[" +2"], ["@x"], ["-y"]]).includes("'-y"), "CSV: '+', '-', '@' после пробелов тоже нейтрализуются");
ok(SP.toCSV([["08:00"]]) === "﻿08:00", "CSV: обычное время не трогается");
ok(SP.parseTrackTime("08:14", "2026-01-15") !== null, "время ЧЧ:ММ разбирается");
ok(SP.parseTrackTime("2026-01-15T08:14:00+12:00") !== null, "ISO-время разбирается");
ok(SP.parseTrackTime("bad-value-xyz") === null, "мусорное время -> null");
ok(SP.validCoord(53.0, 158.6) && !SP.validCoord(95, 0) && !SP.validCoord(0, 0), "validCoord диапазон и 0;0");

/* --- демо-данные --- */
ok(SP.DEMO_INPUT && SP.DEMO_INPUT.nodes.length === 13 && SP.DEMO_INPUT.edges.length === 28, "демовход: 13 узлов, 28 рёбер");
ok(SP.DEMO_INPUT.vehicles.plows.length === 2 && SP.DEMO_INPUT.vehicles.trucks.length === 2, "демовход: техника");
ok(SP.DEMO_PLAN && SP.DEMO_PLAN.vehicles.length === 5, "демоплан: 5 машин");
ok(SP.DEMO_PLAN.windrows.length === 64 && SP.DEMO_PLAN.loads.length === 146, "демоплан: валы и погрузки");
ok(SP.DEMO_PLAN.unreachable.length === 2, "демоплан: 2 непроходимых ребра");
const geomsOk = SP.DEMO_PLAN.vehicles.every(v =>
  v.timeline.every(s => s.geometry && (s.geometry.type === "LineString" || s.geometry.type === "Point") &&
    Array.isArray(s.geometry.coordinates)));
ok(geomsOk, "все сегменты таймлайнов имеют геометрию");
ok(SP.DEMO_PLAN.metrics.total.makespan_s > SP.DEMO_PLAN.meta.shift_s[1], "makespan за пределами смены -> переработка видна в демо");

/* --- GPS-импорт --- */
const csv = "id;time;lat;lon\nП-01;08:00:00;53.0;158.6\nП-01;08:00:30;53.0001;158.6001\nП-02;08:01:00;53.001;158.601\nП-01;08:00:00;53.0;158.6\nbad;;91;222\n";
const r1 = SP.importGps(csv, "auto", "2026-01-15");
ok(r1.points.length === 3, "CSV: 3 принятых точки (дубликат отброшен)");
ok(r1.diag.rejected === 2 && r1.diag.byVehicle["П-01"] === 2, "CSV: диагностика отклонений");
ok(r1.points[0].t < r1.points[1].t, "CSV: точки отсортированы по времени");

const jtxt = JSON.stringify({ tracks: [{ vehicle: "С-1", points: [{ t: "2026-01-15T08:00:00", lat: 53, lon: 158.6 }] }] });
const r2 = SP.importGps(jtxt, "auto", "2026-01-15");
ok(r2.points.length === 1 && r2.points[0].vehicle === "С-1", "JSON {tracks:[…]} разбирается");

let threw = false;
try { SP.importGps("{not json", "json", "2026-01-15"); } catch (e) { threw = true; }
ok(threw, "битый JSON бросает ошибку (набор сохраняется вызывающим кодом)");

// GPS-трек не должен соединять точки через молчание или телепорт.
const chunks = SP.splitTrack([
  { t: 0, lat: 53, lon: 158.6 },
  { t: 30, lat: 53.0001, lon: 158.6001 },
  { t: 900, lat: 53.0001, lon: 158.6001 },
  { t: 930, lat: 53.5, lon: 159.1 }
]);
ok(chunks.length === 3 && chunks[0].length === 2 && chunks[1].length === 1 && chunks[2].length === 1,
  "GPS: временной разрыв и физический скачок разбивают трек");

/* --- валидация входа/плана (из plan.js, проверим логику на данных) --- */
ok(SP.DEMO_PLAN.meta.shift_s[0] === 0 && SP.DEMO_PLAN.meta.shift_s[1] === 28800, "демоплан: смена 0–28800 с");
const inv1 = SP.DEMO_INPUT.edges.every(e => e.length_m > 0);
ok(inv1, "все рёбра имеют положительную длину");

console.log(failures ? "\nsmoke: ПРОВАЛОВ " + failures : "\nsmoke: ВСЕ ПРОВЕРКИ ПРОЙДЕНЫ");
process.exit(failures ? 1 : 0);
