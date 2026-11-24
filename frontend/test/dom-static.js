/* Снегоплан — статическая проверка связности DOM без зависимостей (Node):
   все id, запрошенные из JS, существуют в index.html; экраны имеют состояния
   loading/empty/error и базовую доступность (aria-live, подписи, фокус). */
"use strict";
const fs = require("fs");
const path = require("path");
const root = path.join(__dirname, "..");
const html = fs.readFileSync(path.join(root, "index.html"), "utf8");
const css = fs.readFileSync(path.join(root, "css/style.css"), "utf8");
const ids = new Set([...html.matchAll(/id="([^"]+)"/g)].map(m => m[1]));
const miss = [];
// id, создаваемые динамически через innerHTML (маршрутный лист)
const DYNAMIC = new Set(["btnPrint", "btnCsv"]);
for (const f of ["js/plan.js", "js/analytics.js", "js/app.js"]) {
  const src = fs.readFileSync(path.join(root, f), "utf8");
  for (const m of src.matchAll(/\$\("([^"]+)"\)/g))
    if (!ids.has(m[1]) && !DYNAMIC.has(m[1])) miss.push(f + ": " + m[1]);
  for (const m of src.matchAll(/getElementById\("([^"]+)"\)/g))
    if (!ids.has(m[1])) miss.push(f + ": " + m[1]);
}
["mapSlot-plan", "mapSlot-analytics"].forEach(s => {
  if (!ids.has(s)) miss.push("slot: " + s);
});
// порядок подключения скриптов: util и gps до DOM-модулей
const order = [...html.matchAll(/<script src="([^"]+)"/g)].map(m => m[1]);
const needBefore = order.indexOf("js/map.js");
ok2(order.indexOf("js/util.js") < needBefore && order.indexOf("js/gps.js") < needBefore &&
   order.indexOf("js/data-demo.js") < needBefore, "порядок скриптов корректен");
ok2(order.indexOf("js/api.js") >= 0 && order.indexOf("js/api.js") < order.indexOf("js/app.js"),
   "api.js подключён до app.js");
function ok2(c, n) { if (!c) miss.push(n); }

/* ---------- WEB-02: обязательные id, aria-live и состояния ---------- */
function tag(id) {
  const re = new RegExp("<[^>]*\\bid=\"" + id + "\"[^>]*>");
  const m = html.match(re);
  return m ? m[0] : "";
}
const REQUIRED = [
  "apiStatus", "planMsg", "anMsg", "graphNote", "graphNoteText",
  "btnBboxLimit", "btnBboxReset", "tabBtn-plan", "tabBtn-analytics",
  "tlBox", "sheetBox", "diagBox", "anTl", "notesList", "legendBox"
];
REQUIRED.forEach(id => { if (!ids.has(id)) miss.push("нет обязательного id: " + id); });

// статусы объявляются скринридеру
["planMsg", "anMsg", "apiStatus", "graphNote", "shiftInfo", "anInfo"].forEach(id => {
  const t = tag(id);
  if (!t) return;
  if (!/aria-live="(polite|assertive)"/.test(t)) miss.push(id + ": нет aria-live");
  if (!/role="(status|alert|log)"/.test(t)) miss.push(id + ": нет role=status/alert");
});
// начальное пустое состояние сообщений задано в разметке, а не только в JS
if (!/class="msg is-empty"/.test(tag("planMsg"))) miss.push("planMsg: нет начального класса is-empty");
if (!/class="msg is-empty"/.test(tag("anMsg"))) miss.push("anMsg: нет начального класса is-empty");
if (!/\bhidden\b/.test(tag("graphNote"))) miss.push("graphNote: должен быть скрыт до данных");

// классы состояний и общий компонент сообщения есть в CSS
[".msg {", ".msg.is-ok", ".msg.is-err", ".msg.is-warn", ".msg.is-loading",
 ".msg.is-empty", ".is-loading", ".is-empty", ".is-error", ".state-block",
 ":focus-visible", ".skip-link"].forEach(sel => {
  if (css.indexOf(sel) < 0) miss.push("style.css: нет правила " + sel);
});

// вкладки — ARIA tabs, панели связаны с кнопками
if (!/role="tablist"/.test(html)) miss.push("нет role=tablist");
["plan", "analytics"].forEach(t => {
  const btn = tag("tabBtn-" + t), panel = tag("tab-" + t);
  if (!/role="tab"/.test(btn)) miss.push("tabBtn-" + t + ": нет role=tab");
  if (btn.indexOf('aria-controls="tab-' + t + '"') < 0) miss.push("tabBtn-" + t + ": нет aria-controls");
  if (!/aria-selected="(true|false)"/.test(btn)) miss.push("tabBtn-" + t + ": нет aria-selected");
  if (!/role="tabpanel"/.test(panel)) miss.push("tab-" + t + ": нет role=tabpanel");
  if (panel.indexOf('aria-labelledby="tabBtn-' + t + '"') < 0) miss.push("tab-" + t + ": нет aria-labelledby");
});

// у каждого поля есть подпись: label[for] или обёртка label
const labelFor = new Set([...html.matchAll(/<label\b[^>]*\bfor="([^"]+)"/g)].map(m => m[1]));
const labelBlocks = [...html.matchAll(/<label\b[^>]*>[\s\S]*?<\/label>/g)].map(m => m[0]);
for (const m of html.matchAll(/<(input|select|textarea)\b[^>]*>/g)) {
  const t = m[0];
  const idm = /\bid="([^"]+)"/.exec(t);
  if (!idm) continue;
  const id = idm[1];
  const wrapped = labelBlocks.some(b => b.indexOf('id="' + id + '"') >= 0);
  if (!labelFor.has(id) && !wrapped) miss.push("поле без подписи: " + id);
}

// файловый импорт доступен с клавиатуры: не hidden, а sr-only
["fileInput", "filePlan", "fileGps"].forEach(id => {
  const t = tag(id);
  if (/\bhidden\b/.test(t)) miss.push(id + ": hidden делает импорт недоступным с клавиатуры");
  if (!/class="[^"]*sr-only/.test(t)) miss.push(id + ": нужен class=sr-only");
});
// иконочные кнопки подписаны
["btnZoomIn", "btnZoomOut", "btnZoomIn2", "btnZoomOut2"].forEach(id => {
  if (!/aria-label="/.test(tag(id))) miss.push(id + ": нет aria-label");
});
if (!/class="skip-link"/.test(html)) miss.push("нет skip-link к содержимому");

if (miss.length) { console.error("ОТСУТСТВУЮТ: " + miss.join(", ")); process.exit(1); }
console.log("dom-static: id из JS найдены, aria-live/подписи/фокус и состояния loading|empty|error на месте");
