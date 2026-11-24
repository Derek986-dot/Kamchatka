/* Снегоплан — общие утилиты. Чистые функции, без DOM (для smoke-тестов в Node). */
window.SP = window.SP || {};
(function (SP) {
  "use strict";

  /* Экранирование любых пользовательских/входных строк перед выводом в HTML.
     Внешние данные никогда не вставляются в разметку без escapeHtml. */
  SP.escapeHtml = function (s) {
    if (s === null || s === undefined) return "";
    return String(s)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  };

  /* Секунды от начала условных суток -> "ЧЧ:ММ:СС".
     Часы не заворачиваются по модулю 24 до 48 ч — чтобы смена через полночь
     (например 22:00–26:00) отображалась честно; сверх 48 ч считаем новыми сутками. */
  SP.fmtClock = function (s) {
    if (!isFinite(s)) return "—";
    s = Math.max(0, Math.round(s));
    var h = Math.floor(s / 3600);
    if (h >= 48) h %= 24;
    var m = Math.floor(s / 60) % 60, ss = s % 60;
    function p(n) { return (n < 10 ? "0" : "") + n; }
    return p(h) + ":" + p(m) + ":" + p(ss);
  };

  SP.fmtClockShort = function (s) {
    if (!isFinite(s)) return "—";
    s = Math.max(0, Math.round(s));
    var h = Math.floor(s / 3600), m = Math.floor(s / 60) % 60;
    function p(n) { return (n < 10 ? "0" : "") + n; }
    return p(h) + ":" + p(m);
  };

  /* Длительность в секундах -> "1 ч 05 мин" / "12 мин 03 с". */
  SP.fmtDur = function (s) {
    if (!isFinite(s)) return "—";
    s = Math.round(s);
    var sign = s < 0 ? "−" : "";
    s = Math.abs(s);
    var h = Math.floor(s / 3600), m = Math.floor(s % 3600 / 60), ss = s % 60;
    if (h) return sign + h + " ч " + (m ? m + " мин" : "");
    if (m) return sign + m + " мин " + (ss ? ss + " с" : "");
    return sign + ss + " с";
  };

  SP.fmtNum = function (x, nd) {
    if (!isFinite(x)) return "—";
    return Number(x).toLocaleString("ru-RU", { maximumFractionDigits: nd === undefined ? 1 : nd });
  };

  SP.uid = function () {
    return "id-" + Date.now().toString(36) + "-" + Math.random().toString(36).slice(2, 8);
  };

  /* Детерминированный ГПСЧ для демотреков. */
  SP.seedRandom = function (seed) {
    var a = seed >>> 0;
    return function () {
      a |= 0; a = (a + 0x6D2B79F5) | 0;
      var t = Math.imul(a ^ (a >>> 15), 1 | a);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  };

  /* CSV с BOM (Excel понимает UTF-8).
     Нейтрализация CSV-инъекций: ячейки, начинающиеся с = + - @ или табуляции
     (в т.ч. после пробелов), получают ведущий апостроф — импортированный
     текст не превращается в формулу при открытии в Excel/Calc. */
  SP.toCSV = function (rows) {
    var lines = rows.map(function (r) {
      return r.map(function (c) {
        c = c === null || c === undefined ? "" : String(c);
        if (/^\s*[=+\-@]/.test(c)) c = "'" + c;
        return /[",;\n\r]/.test(c) ? '"' + c.replace(/"/g, '""') + '"' : c;
      }).join(";");
    });
    return "﻿" + lines.join("\r\n");
  };

  SP.download = function (name, text, mime) {
    var blob = new Blob([text], { type: (mime || "text/plain") + ";charset=utf-8" });
    var url = URL.createObjectURL(blob);
    var a = document.createElement("a");
    a.href = url; a.download = name;
    document.body.appendChild(a); a.click();
    setTimeout(function () { URL.revokeObjectURL(url); a.remove(); }, 100);
  };

  /* Разбор времени GPS-точки: ISO, epoch (с/мс), "HH:MM[:SS]" в дату смены.
     Возвращает epoch-секунды либо null. */
  SP.parseTrackTime = function (v, shiftDateStr) {
    if (v === null || v === undefined || v === "") return null;
    if (typeof v === "number") {
      if (!isFinite(v)) return null;
      return v > 1e12 ? v / 1000 : (v > 1e9 ? v : null); // мс либо epoch-с
    }
    var s = String(v).trim();
    var m = s.match(/^(\d{1,2}):(\d{2})(?::(\d{2}))?$/);
    if (m && shiftDateStr) {
      var base = new Date(shiftDateStr + "T00:00:00");
      if (!isNaN(base.getTime())) {
        return base.getTime() / 1000 + (+m[1]) * 3600 + (+m[2]) * 60 + (+(m[3] || 0));
      }
      return null;
    }
    var t = Date.parse(s);
    if (!isNaN(t)) return t / 1000;
    var num = Number(s);
    if (isFinite(num) && num > 1e9) return num > 1e12 ? num / 1000 : num;
    return null;
  };

  /* ---------- Общий компонент сообщения/состояния ----------
     Один визуальный язык для статусов на всех экранах:
       .msg.is-ok | .is-err | .is-warn | .is-loading | .is-empty | .is-info
     Состояние объявляется в aria-live, поэтому скринридер слышит статус. */
  SP.ui = SP.ui || {};
  SP.ui.STATES = ["ok", "err", "warn", "loading", "empty", "info"];
  SP.ui.normState = function (state) {
    return SP.ui.STATES.indexOf(state) >= 0 ? state : "info";
  };
  SP.ui.message = function (el, state, html) {
    if (!el) return null;
    var s = SP.ui.normState(state);
    el.className = "msg is-" + s;
    el.setAttribute("data-state", s);
    // Ошибки объявляем настойчиво, остальное — вежливо.
    el.setAttribute("role", s === "err" ? "alert" : "status");
    el.setAttribute("aria-live", s === "err" ? "assertive" : "polite");
    el.innerHTML = html === null || html === undefined ? "" : String(html);
    el.hidden = false;
    return el;
  };
  /* Переключить класс состояния у произвольного контейнера (список, карточка). */
  SP.ui.setState = function (el, state) {
    if (!el || !el.classList) return;
    SP.ui.STATES.forEach(function (s) { el.classList.remove("is-" + s); });
    if (state) el.classList.add("is-" + SP.ui.normState(state));
  };
  /* Пустое состояние: заголовок + подсказка. Текст экранируется. */
  SP.ui.emptyBlock = function (title, hint) {
    return "<div class='state-block'><div class='state-title'>" + SP.escapeHtml(title) + "</div>" +
      (hint ? "<p class='state-hint'>" + SP.escapeHtml(hint) + "</p>" : "") + "</div>";
  };

  /* Валидация координат WGS84. */
  SP.validCoord = function (lat, lon) {
    return isFinite(lat) && isFinite(lon) &&
      lat >= -90 && lat <= 90 && lon >= -180 && lon <= 180 &&
      !(lat === 0 && lon === 0);
  };

  /* Палитра машин: устойчивый цвет по id (одинаковый между вкладками). */
  var PALETTE = [
    "#2563eb", "#16a34a", "#ea580c", "#7c3aed", "#db2777",
    "#0891b2", "#ca8a04", "#dc2626", "#4f46e5", "#0d9488"
  ];
  SP.vehicleColor = function (id, cls) {
    if (cls === "plow") return "#2563eb";
    if (cls === "loader") return "#ea580c";
    if (cls === "truck") return "#16a34a";
    var h = 0, s = String(id);
    for (var i = 0; i < s.length; i++) h = (h * 31 + s.charCodeAt(i)) >>> 0;
    return PALETTE[h % PALETTE.length];
  };

  SP.kindLabel = function (kind) {
    return {
      travel: "Перегон", work: "Уборка", wait: "Ожидание",
      load: "Погрузка", dump: "Разгрузка"
    }[kind] || kind;
  };

  SP.purposeLabel = function (p) {
    return {
      deadhead: "холостой", return: "возврат на базу",
      to_windrow: "к валу", to_dump: "на полигон"
    }[p] || (p || "");
  };
})(window.SP);
