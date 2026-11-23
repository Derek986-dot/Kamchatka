/* Снегоплан — статическая проверка связности DOM без зависимостей (Node):
   все id, запрошенные из JS, существуют в index.html. */
"use strict";
const fs = require("fs");
const path = require("path");
const root = path.join(__dirname, "..");
const html = fs.readFileSync(path.join(root, "index.html"), "utf8");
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

if (miss.length) { console.error("ОТСУТСТВУЮТ: " + miss.join(", ")); process.exit(1); }
console.log("dom-static: все id из JS найдены в index.html, порядок скриптов корректен");
