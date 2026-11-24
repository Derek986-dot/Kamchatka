/* Снегоплан — функциональный DOM-smoke без зависимостей (Node).
   Мини-шим DOM: грузим все модули, инициализируем приложение,
   разворачиваем демо-план и демотреки, переключаем вкладки.
   Покрытие: время смены (plStart/plEnd, полночь), импорт входа/плана
   (валидный/ошибочный, сброс демо), маршрутный лист, пометки. */
"use strict";
const fs = require("fs");
const path = require("path");
const vm = require("vm");

let failures = 0;
function ok(cond, name) {
  if (cond) console.log("  ok  " + name);
  else { failures++; console.error("FAIL  " + name); }
}

/* ---------- мини-DOM ---------- */
function FakeEl(tag) {
  this.tag = tag || "div";
  this.children = [];
  this.parentNode = null;
  this.attrs = {};
  this.style = { setProperty: function (k, v) { this[k] = String(v); } };
  this.listeners = {};
  this._innerHTML = "";
  this.textContent = "";
  this.value = "";
  var self = this;
  this.classList = {
    add: function () {}, remove: function () {}, toggle: function () {}, contains: function () { return false; }
  };
}
Object.defineProperty(FakeEl.prototype, "innerHTML", {
  get: function () { return this._innerHTML; },
  set: function (v) { this._innerHTML = String(v); this.children = []; }
});
FakeEl.prototype.appendChild = function (c) {
  if (c.parentNode) c.remove();
  c.parentNode = this; this.children.push(c); return c;
};
FakeEl.prototype.remove = function () {
  if (this.parentNode) {
    var i = this.parentNode.children.indexOf(this);
    if (i >= 0) this.parentNode.children.splice(i, 1);
    this.parentNode = null;
  }
};
FakeEl.prototype.setAttribute = function (k, v) { this.attrs[k] = String(v); };
FakeEl.prototype.getAttribute = function (k) { return this.attrs[k] !== undefined ? this.attrs[k] : null; };
FakeEl.prototype.addEventListener = function (t, f) { (this.listeners[t] = this.listeners[t] || []).push(f); };
FakeEl.prototype.fire = function (t, ev) {
  ev = ev || {};
  if (!ev.target) ev.target = this;
  (this.listeners[t] || []).forEach(function (f) { f(ev); });
};
FakeEl.prototype.querySelectorAll = function () { return { forEach: function () {} }; };
FakeEl.prototype.querySelector = function () { return null; };

var byId = {};
var documentStub = {
  getElementById: function (id) { return byId[id] || (byId[id] = new FakeEl("div")); },
  createElement: function (t) { return new FakeEl(t); },
  createElementNS: function (ns, t) { return new FakeEl(t); },
  querySelectorAll: function () { return { forEach: function () {} }; },
  addEventListener: function (t, f) { (documentStub._l[t] = documentStub._l[t] || []).push(f); },
  _l: {},
  body: new FakeEl("body")
};
// элементы, к которым обращается тест напрямую: создаём через getElementById
function el(id) { return documentStub.getElementById(id); }

// SVG-карта: размеры для fit()
byId["map"] = new FakeEl("svg");
byId["map"].clientWidth = 800;
byId["map"].clientHeight = 600;
byId["map"].getBoundingClientRect = function () { return { left: 0, top: 0, width: 800, height: 600 }; };
byId["map"].setPointerCapture = function () {};

var storage = {};
var localStorageStub = {
  getItem: function (k) { return storage[k] !== undefined ? storage[k] : null; },
  setItem: function (k, v) { storage[k] = String(v); },
  removeItem: function (k) { delete storage[k]; }
};

/* ---------- контекст ---------- */
var ctx = {
  console: console, Date: Date, Math: Math, Number: Number, String: String,
  Array: Array, Object: Object, JSON: JSON, Infinity: Infinity, isFinite: isFinite,
  isNaN: isNaN, RegExp: RegExp, Error: Error, parseInt: parseInt, parseFloat: parseFloat,
  Set: Set, Map: Map, Promise: Promise, URL: URL, Blob: function () {},
  TextDecoder: TextDecoder, TextEncoder: TextEncoder,
  document: documentStub, localStorage: localStorageStub,
  setTimeout: function (f) { return 0; }
};
ctx.window = ctx;
ctx.addEventListener = function () {};
vm.createContext(ctx);

var root = path.join(__dirname, "..");
["js/util.js", "js/gps.js", "js/data-demo.js", "js/map.js", "js/api.js", "js/plan.js", "js/analytics.js", "js/app.js"]
  .forEach(function (f) {
    vm.runInContext(fs.readFileSync(path.join(root, f), "utf8"), ctx, { filename: f });
  });
var SP = ctx.SP;

/* ---------- сценарий ---------- */
ok(typeof SP.Map === "function" && SP.plan && SP.analytics, "модули загружены");

SP.app.init();
ok(SP.app.map && SP.app.tab === "plan", "app.init: карта создана, вкладка «Планирование»");
ok(byId["legendBox"].innerHTML.length > 0, "легенда отрисована");

// демо: вход + заранее рассчитанный план
byId["btnDemoPlan"].fire("click");
ok(SP.plan.getPlan() && SP.plan.getInput(), "демо-план развёрнут (вход + plan.json)");
ok(SP.plan.getPlan().vehicles[0].id === "П-01", "id машин демо-плана корректны (П-01)");
ok(byId["diagBox"].innerHTML.indexOf("Непройденные задания") >= 0, "диагностика: непройденные задания показаны");
ok(byId["tlBox"].innerHTML.indexOf("tl-row") >= 0, "таймлайны отрисованы");
ok(byId["tlBox"].innerHTML.indexOf("overtime") >= 0, "переработка видна в таймлайне (makespan > конца смены)");
ok(Object.keys(SP.app.map.items).length > 100, "карта: добавлено " + Object.keys(SP.app.map.items).length + " объектов маршрутов");

// выбор машины и маршрутный лист
SP.plan.state.selectedVehicle = "П-01";
SP.plan.render();
ok(byId["sheetBox"].innerHTML.indexOf("Маршрутный лист") >= 0, "маршрутный лист построен");
ok(byId["sheetBox"].innerHTML.indexOf("Погрузка") >= 0 || byId["sheetBox"].innerHTML.indexOf("Уборка") >= 0, "лист содержит операции");

// ---- время смены: plStart/plEnd сдвигают операции и границу переработки ----
byId["plStart"].value = "06:00";
byId["plStart"].fire("change");
byId["plEnd"].value = "14:00";
byId["plEnd"].fire("change");
ok(byId["shiftInfo"].textContent.indexOf("смена 06:00:00–14:00:00") >= 0,
  "plStart/plEnd задали смену 06:00–14:00");
SP.plan.render();
ok(byId["sheetBox"].innerHTML.indexOf("06:00:00") >= 0,
  "экспорт/маршрутный лист после сдвига: операции от 06:00");
byId["plEnd"].value = "16:00"; // демоплан по длительности > 8 ч — берём окно пограннее
byId["plEnd"].fire("change");
ok(byId["tlBox"].innerHTML.indexOf("overtime") >= 0 === false,
  "переработки нет: все операции укладываются в смену 06:00–16:00");

// смена через полночь
byId["plStart"].value = "22:00";
byId["plStart"].fire("change");
byId["plEnd"].value = "06:00";
byId["plEnd"].fire("change");
ok(byId["shiftInfo"].textContent.indexOf("смена 22:00:00–30:00:00") >= 0,
  "смена через полночь: конец 06:00 показан как 30:00");
ok(byId["tlBox"].innerHTML.indexOf("overtime") >= 0,
  "переработка видна относительно границы через полночь");

// демо GPS после сдвига привязан к экранному времени
SP.app.switchTab("analytics");
byId["btnDemoGps"].fire("click");
ok(SP.analytics && byId["anMsg"].innerHTML.indexOf("ДЕМО") >= 0, "демотреки сгенерированы и промаркированы");
ok(byId["anTl"].innerHTML.indexOf("tl-row") >= 0, "GPS-таймлайн отрисован");
ok(!Object.keys(SP.app.map.items).some(function (k) { return k.indexOf("gps:") === 0; }) &&
  Object.keys(SP.app.map.items).some(function (k) { return k.indexOf("gps-last:") === 0; }),
  "обзор GPS показывает позиции без соединяющих линий");
SP.analytics.state.selectedVehicle = "П-01";
SP.analytics.render();
ok(Object.keys(SP.app.map.items).some(function (k) { return k === "gps:П-01"; }) &&
  Object.keys(SP.app.map.items).some(function (k) { return k === "plan:П-01"; }),
  "выбор машины показывает её факт и пунктирный план");
ok(SP.analytics.state.gps.length > 0 && SP.analytics.state.gps[0].t >= 22 * 3600,
  "демо GPS после сдвига: точки в экранном времени (от 22:00)");

// ---- импорт: пользовательский вход сбрасывает демо ----
var userInput = {
  meta: { priority_weights: { "1": 10, "3": 1 } },
  nodes: [{ id: 1, lon: 158.6, lat: 53.0 }],
  edges: [{ id: "A1", from_node: 1, to_node: 1, length_m: 100 }],
  dump: { node: 1, name: "Полигон", unload_s: 120, polygon: [[158.6, 53], [158.61, 53], [158.61, 53.01], [158.6, 53.01]] },
  vehicles: { plows: [], loaders: [], trucks: [] }
};
SP.plan.importInput(JSON.stringify(userInput), "user-input.json");
ok(SP.plan.getInput() && byId["planMsg"].className.indexOf("ok") >= 0, "валидный вход импортирован (сообщение ok)");
ok(SP.plan.getPlan() === null && SP.plan.state.demo === false,
  "пользовательский вход сбросил демо-план и demo-флаг");
byId["btnBuild"].fire("click");
ok(SP.plan.getPlan() === null && byId["planMsg"].innerHTML.indexOf("backend/api/server.py") >= 0 &&
  byId["planMsg"].innerHTML.indexOf("Демо: вход + план") < 0,
  "Build после пользовательского входа не подменяет его демо-планом");

// ---- отказы импорта: сообщение + сохранение данных ----
var keptInput = SP.plan.getInput();
function expectReject(text, name) {
  SP.plan.importInput(text, name);
  var clsOk = byId["planMsg"].className.indexOf("err") >= 0;
  var kept = SP.plan.getInput() === keptInput;
  ok(clsOk && kept, "отказ импорта (" + name + "): ошибка показана, данные сохранены");
}
expectReject("{not json", "битый JSON");
expectReject("null", "null вместо объекта");
expectReject(JSON.stringify({ meta: {}, nodes: "not-array", edges: [], dump: {}, vehicles: { plows: [], loaders: [], trucks: [] } }), "неверный тип массива");
expectReject(JSON.stringify({ meta: { priority_weights: {} }, nodes: [{ id: 1, lon: "x", lat: 53 }], edges: [null], dump: {}, vehicles: { plows: [], loaders: [], trucks: [] } }), "битые записи узлов/рёбер");
SP.plan.importPlan(JSON.stringify({ meta: {}, unreachable: [], road_events: [], windrows: [], leftovers: [], loads: [], vehicles: [{ id: "X", timeline: [{ kind: "work", start_s: 100, end_s: 50 }] }], metrics: { total: {}, plows: {} } }), "bad-plan.json");
ok(byId["planMsg"].className.indexOf("err") >= 0 && SP.plan.getPlan() === null,
  "план с end_s < start_s отклонён, данные сохранены");

// ---- импортированный план хранит своё время; расхождение с панелью показано ----
var userPlan = {
  meta: { input: "user-plan", shift_s: [3600, 32400] },
  unreachable: [], road_events: [], windrows: [], leftovers: [], loads: [],
  vehicles: [{ id: "X-1", class: "plow", timeline: [{ kind: "work", start_s: 3600, end_s: 7200, edge_id: "A1", pass: 1 }] }],
  metrics: { total: {}, plows: {} }
};
SP.plan.importPlan(JSON.stringify(userPlan), "user-plan.json");
var keptPlan = SP.plan.getPlan();
ok(keptPlan && keptPlan.meta.input === "user-plan" && byId["planMsg"].className.indexOf("ok") >= 0,
  "валидный план импортирован");
ok(byId["diagBox"].innerHTML.indexOf("Расхождение") >= 0 &&
  byId["diagBox"].innerHTML.indexOf("python -m shiftplan.cli") >= 0,
  "расхождение смены плана и панели показано с подсказкой пересчёта");
SP.plan.state.selectedVehicle = "X-1";
SP.plan.render();
ok(byId["sheetBox"].innerHTML.indexOf("01:00:00") >= 0,
  "импортированный план показан по собственному времени (01:00, без сдвига на 22:00 панели)");
SP.plan.importPlan("{broken", "broken-plan.json");
ok(byId["planMsg"].className.indexOf("err") >= 0 && SP.plan.getPlan() === keptPlan,
  "отказ импорта плана: сообщение и сохранение текущего плана");

// ---- пометка оператора -> localStorage ----
el("ntVehicle").value = "X-1";
el("ntFrom").value = "08:14";
el("ntTo").value = "08:28";
el("ntComment").value = "тест";
byId["btnNoteAdd"].fire("click");
var stored = Object.keys(storage).filter(function (k) { return k.indexOf("snegoplan.notes.") === 0; });
ok(stored.length === 1 && storage[stored[0]].indexOf("X-1") >= 0, "пометка сохранена в localStorage по смене");
ok(byId["anMsg"].className.indexOf("ok") >= 0, "сохранение пометки подтверждено сообщением");
ok(byId["notesList"].innerHTML.indexOf("X-1") >= 0, "пометка отрисована в списке");

// ---- смена плана перечитывает пометки (ключ = план + дата смены) ----
var otherPlan = {
  meta: { input: "other-plan", shift_s: [0, 28800] },
  unreachable: [], road_events: [], windrows: [], leftovers: [], loads: [],
  vehicles: [{ id: "Y-9", class: "plow", timeline: [{ kind: "work", start_s: 0, end_s: 600, edge_id: "A1", pass: 1 }] }],
  metrics: { total: {}, plows: {} }
};
SP.plan.importPlan(JSON.stringify(otherPlan), "other-plan.json");
ok(byId["notesList"].innerHTML.indexOf("X-1") < 0,
  "после импорта другого плана пометки прошлой смены убраны из списка");
ok(SP.analytics.state.notes.length === 0,
  "после импорта другого плана список пометок пуст (не переезжает в чужую смену)");
SP.plan.importPlan(JSON.stringify(userPlan), "user-plan.json");
ok(byId["notesList"].innerHTML.indexOf("X-1") >= 0,
  "при возврате к прежнему плану пометки той смены снова видны");

// ---- план без metrics.plows отклоняется, а не ломает renderAll ----
var noPlows = JSON.parse(JSON.stringify(userPlan));
noPlows.metrics = { total: {} };
var planErrors = SP.validatePlan(noPlows);
ok(planErrors.some(function (e) { return e.indexOf("metrics.plows") >= 0; }),
  "план без metrics.plows отклоняется с понятной ошибкой");

// ---- WEB-05: 50k рёбер в canvas, без DOM-узла на ребро ----
(function () {
  var bigSvg = new FakeEl("svg");
  var host = new FakeEl("div");
  host.appendChild(bigSvg);
  bigSvg.clientWidth = 800; bigSvg.clientHeight = 600;
  bigSvg.getBoundingClientRect = function () {
    return { left: 0, top: 0, width: 800, height: 600 };
  };
  var bigMap = new SP.Map(bigSvg);
  var N = 50000, nodes = [], edges = [];
  for (var i = 0; i < N; i++) {
    var r = Math.floor(i / 250), c = i % 250;
    nodes.push({ id: i, lon: 158.6 + c * 0.0004, lat: 53.0 + r * 0.0004 });
    if (c) edges.push({ id: "E" + i, from_node: i - 1, to_node: i, priority: 3 });
  }
  var t0 = Date.now();
  bigMap.setBaseGraph(nodes, edges);
  var elapsed = Date.now() - t0;
  ok(bigMap.stats.total === edges.length,
    "WEB-05: 50k рёбер в памяти (" + bigMap.stats.total + ")");
  ok(bigMap.layBase.children.length === 0,
    "WEB-05: ни одного DOM-узла на ребро");
  ok(bigMap.stats.warn === true, "WEB-05: предупреждение о большом графе");
  ok(elapsed < 3000, "WEB-05: setBaseGraph 50k рёбер за " + elapsed + " мс");
  bigMap.drawBaseNow();
  ok(bigMap.stats.drawn <= bigMap.stats.total,
    "WEB-05: culling/LOD не рисует больше рёбер, чем есть");
})();

console.log(failures ? "\ndom-smoke: ПРОВАЛОВ " + failures : "\ndom-smoke: ВСЕ ПРОВЕРКИ ПРОЙДЕНЫ");
process.exit(failures ? 1 : 0);
