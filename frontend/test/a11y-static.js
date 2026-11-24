/* Снегоплан — статическая проверка доступности без браузера (Node):
   контраст WCAG AA, подписи полей, aria-live у статусов, фокус/клавиатура,
   состояния loading/empty/error и мобильная ширина 360 px.
   Значения цветов берутся из реальных файлов: если CSS изменится, тест
   напомнит пересчитать контраст. */
"use strict";
const fs = require("fs");
const path = require("path");
const root = path.join(__dirname, "..");
const css = fs.readFileSync(path.join(root, "css/style.css"), "utf8");
const index = fs.readFileSync(path.join(root, "index.html"), "utf8");
const city = fs.readFileSync(path.join(root, "city-map.html"), "utf8");
const app = fs.readFileSync(path.join(root, "js/app.js"), "utf8");
const map = fs.readFileSync(path.join(root, "js/map.js"), "utf8");

let failures = 0;
function ok(cond, name) {
  if (cond) console.log("  ok  " + name);
  else { failures++; console.error("FAIL  " + name); }
}

/* ---------- WCAG 2.1: относительная яркость и контраст ---------- */
function channels(hex) {
  const h = hex.replace("#", "");
  return [0, 2, 4].map(i => parseInt(h.slice(i, i + 2), 16) / 255);
}
function luminance(hex) {
  const lin = channels(hex).map(c => (c <= 0.04045 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4)));
  return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2];
}
function contrast(a, b) {
  const la = luminance(a), lb = luminance(b);
  const hi = Math.max(la, lb), lo = Math.min(la, lb);
  return (hi + 0.05) / (lo + 0.05);
}

/* ---------- контраст текста (AA >= 4.5) и графики (AA >= 3) ---------- */
const SOURCES = { css: css, city: city, map: map };
const PAIRS = [
  { name: "основной текст", fg: "#202124", bg: "#faf9f6", src: "css" },
  { name: "приглушённый текст", fg: "#687076", bg: "#faf9f6", src: "css" },
  { name: "подписи полей", fg: "#60676d", bg: "#faf9f6", src: "css" },
  { name: "вкладки (неактивные)", fg: "#646a70", bg: "#ffffff", src: "css" },
  { name: "подсказка «Форматы и запуск»", fg: "#6b6347", bg: "#fffdf5", src: "css" },
  { name: "ошибка (.bad)", fg: "#b3261e", bg: "#faf9f6", src: "css" },
  { name: "backend online", fg: "#15803d", bg: "#ffffff", src: "css" },
  { name: "backend offline", fg: "#92400e", bg: "#ffffff", src: "css" },
  { name: "пустое состояние (.msg.is-empty)", fg: "#4a5157", bg: "#f7f5f0", src: "css" },
  { name: "подсказка пустого блока", fg: "#5b636a", bg: "#fbfaf7", src: "css" },
  { name: "предупреждение о графе", fg: "#5b4a12", bg: "#fff8df", src: "css" },
  { name: "ось таймлайна", fg: "#4f5961", bg: "#faf9f6", src: "css" },
  { name: "city: приглушённый текст", fg: "#697586", bg: "#ffffff", src: "city" },
  { name: "city: мелкий текст", fg: "#5f6b79", bg: "#ffffff", src: "city" },
  { name: "city: статус ok", fg: "#1f6b45", bg: "#ffffff", src: "city" },
  { name: "city: статус error", fg: "#a52a2a", bg: "#ffffff", src: "city" },
  { name: "city: пустое состояние", fg: "#4a5563", bg: "#ffffff", src: "city" }
];
PAIRS.forEach(p => {
  ok(SOURCES[p.src].toLowerCase().indexOf(p.fg.toLowerCase()) >= 0,
    "цвет " + p.name + " (" + p.fg + ") есть в исходнике");
  const r = contrast(p.fg, p.bg);
  ok(r >= 4.5, "AA 4.5:1 — " + p.name + ": " + r.toFixed(2) + ":1");
});

/* базовый слой графа — графика, порог 3:1 (WCAG 1.4.11) */
[["дороги", "#838e9c", "#fbfaf7"], ["дороги p1", "#5b7799", "#fbfaf7"], ["дороги p2", "#6f7d8d", "#fbfaf7"]]
  .forEach(([name, fg, bg]) => {
    const r = contrast(fg, bg);
    ok(r >= 3, "AA 3:1 (графика) — " + name + ": " + r.toFixed(2) + ":1");
  });
ok(map.indexOf("#838e9c") >= 0 || css.indexOf("#838e9c") >= 0, "цвет линий базового графа задан явно");

/* ---------- фокус и клавиатура ---------- */
ok(/:focus-visible/.test(css) && /outline: 3px solid #1d4ed8/.test(css), "видимый фокус :focus-visible в style.css");
ok(/\.skip-link/.test(css) && /class="skip-link"/.test(index), "skip-link к содержимому");
ok(/tabindex="0"/.test(index.match(/<svg id="map"[^>]*>/)[0]), "карта диспетчерской фокусируема");
ok(/ArrowLeft/.test(app) && /ArrowRight/.test(app), "вкладки переключаются стрелками");
ok(/tabindex="0"/.test(city.match(/<canvas id="map"[^>]*>/)[0]) &&
   /aria-label=/.test(city.match(/<canvas id="map"[^>]*>/)[0]), "canvas карты: tabindex и aria-label");
ok(/ArrowLeft/.test(city) && /e\.key==='0'/.test(city), "карта города: сдвиг/масштаб с клавиатуры");

/* строки таймлайна и сегменты рисуются из JS: проверяем, что они клавиатурные */
const planJs = fs.readFileSync(path.join(root, "js/plan.js"), "utf8");
ok(/class='tl-label' role='button' tabindex='0'/.test(planJs), "строка таймлайна: role=button + tabindex");
ok(/seg\.setAttribute\("role", "button"\)/.test(planJs) && /seg\.setAttribute\("tabindex", "0"\)/.test(planJs),
  "сегмент маршрута: role=button + tabindex");
ok(/addEventListener\("keydown"/.test(planJs), "строка/сегмент таймлайна: выбор с клавиатуры");

/* ---------- подписи полей и кнопок ---------- */
function checkLabels(html, file) {
  const labelFor = new Set([...html.matchAll(/<label\b[^>]*\bfor="([^"]+)"/g)].map(m => m[1]));
  const blocks = [...html.matchAll(/<label\b[^>]*>[\s\S]*?<\/label>/g)].map(m => m[0]);
  const bad = [];
  for (const m of html.matchAll(/<(input|select|textarea)\b[^>]*>/g)) {
    const t = m[0];
    if (/\btype="(hidden|file)"[^>]*\baria-label=/.test(t)) continue;
    const idm = /\bid="([^"]+)"/.exec(t);
    if (!idm) continue;
    const id = idm[1];
    if (/\baria-label="/.test(t)) continue;
    const wrapped = blocks.some(b => b.indexOf('id="' + id + '"') >= 0);
    if (!labelFor.has(id) && !wrapped) bad.push(id);
  }
  ok(bad.length === 0, file + ": у всех полей есть подпись" + (bad.length ? " (нет: " + bad.join(", ") + ")" : ""));
}
checkLabels(index, "index.html");
checkLabels(city, "city-map.html");
ok(/aria-label="Увеличить масштаб"/.test(index) && /aria-label="Уменьшить масштаб"/.test(index),
  "иконочные кнопки масштаба подписаны");
ok(/aria-label="Поиск по адресному перечню КСОДД"/.test(city), "поиск КСОДД подписан");

/* ---------- состояния и aria-live ---------- */
ok(/class="msg is-empty"[^>]*role="status"[^>]*aria-live="polite"/.test(index) ||
   /class="msg is-empty"[^>]*aria-live="polite"/.test(index), "index: пустые сообщения с aria-live");
ok(/role="status"[^>]*aria-live="polite"/.test(city) || /aria-live="polite"[^>]*role="status"/.test(city),
  "city-map: статус объявляется (aria-live)");
[".is-loading", ".is-empty", ".is-error"].forEach(s => {
  ok(css.indexOf(s) >= 0, "style.css: класс состояния " + s);
  ok(city.indexOf(s) >= 0, "city-map.html: класс состояния " + s);
});
ok(/aria-busy="false"/.test(index) && /setAttribute\("aria-busy"/.test(
  fs.readFileSync(path.join(root, "js/plan.js"), "utf8")), "кнопка расчёта: aria-busy");

/* ---------- мобильная ширина 360 px ---------- */
ok(/@media \(max-width: 420px\)/.test(css), "style.css: медиазапрос 420 px (360 px без скролла)");
ok(/@media\(max-width:420px\)/.test(city), "city-map.html: медиазапрос 420 px");
ok(/flex-direction:\s*column/.test(css), "style.css: одноколоночный макет на узком экране");
ok(!/min-width:\s*(3[6-9]\d|4\d\d|5\d\d)px/.test(css) && !/min-width:\s*(3[6-9]\d|4\d\d|5\d\d)px/.test(city),
  "нет фиксированной ширины, ломающей 360 px");

console.log(failures ? "\na11y-static: ПРОВАЛОВ " + failures : "\na11y-static: ВСЕ ПРОВЕРКИ ПРОЙДЕНЫ");
process.exit(failures ? 1 : 0);
