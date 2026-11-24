/* Снегоплан — вкладка «Анализ»: импорт GPS, демотреки (план vs факт),
   статичные причины с уровнями важности, пометки оператора в localStorage. */
window.SP = window.SP || {};
(function (SP) {
  "use strict";

  /* Статичный справочник причин с уровнями важности. */
  var REASONS = [
    { code: "traffic", label: "Пробка", level: "средний" },
    { code: "closure", label: "Перекрытие", level: "высокий" },
    { code: "equipment_fault", label: "Неисправность", level: "высокий" },
    { code: "loading_queue", label: "Ожидание", level: "низкий" },
    { code: "stop", label: "Остановка", level: "средний" }
  ];
  var LEVELS = ["низкий", "средний", "высокий"];

  var A = {
    gps: [],            // точки {vehicle,t,lat,lon,raw,demo?}
    demoTracks: false,  // true — текущий набор сгенерирован демо-генератором
    selectedVehicle: null,
    fromT: null, toT: null,  // выбранный интервал, epoch-с
    notes: []
  };

  function $(id) { return document.getElementById(id); }
  function esc(s) { return SP.escapeHtml(s); }

  function shiftDateStr() { return $("anShiftDate").value || "2026-01-15"; }

  function storageKey() {
    var p = SP.plan.getPlan();
    var name = p ? String(p.meta.input || "plan") : "noplan";
    return "snegoplan.notes." + name + "." + shiftDateStr();
  }

  function showMsg(html, cls) {
    return SP.ui.message($("anMsg"), cls || "info", html);
  }

  /* ---------- Демотреки: факт с отличием от плана ---------- */

  function lerpGeom(geom, f) {
    // доля f вдоль LineString -> [lon,lat]
    var c = geom.coordinates;
    if (c.length === 1 || geom.type !== "LineString") return c[0];
    var segs = [], total = 0;
    for (var i = 0; i < c.length - 1; i++) {
      var d = Math.hypot(c[i + 1][0] - c[i][0], c[i + 1][1] - c[i][1]);
      segs.push(d); total += d;
    }
    if (!total) return c[0];
    var target = f * total;
    for (i = 0; i < segs.length; i++) {
      if (target <= segs[i] || i === segs.length - 1) {
        var k = segs[i] ? target / segs[i] : 0;
        return [c[i][0] + (c[i + 1][0] - c[i][0]) * k, c[i][1] + (c[i + 1][1] - c[i][1]) * k];
      }
      target -= segs[i];
    }
    return c[c.length - 1];
  }

  function offsetPt(p, dx, dy) { return [p[0] + dx, p[1] + dy]; }

  function genDemoTracks() {
    var plan = SP.plan.getPlan();
    if (!plan) return showMsg("Сначала загрузите план (вкладка «Планирование» → демо или импорт plan.json) — демотреки строятся по его таймлайнам.", "warn");
    var rnd = SP.seedRandom(20261123);
    var pts = [];
    plan.vehicles.forEach(function (v, vi) {
      var late = v.id === "П-01" ? 720 : 0;          // опоздание 12 мин у первого плуга
      var detourDone = false, stopDone = false, gapDone = false;
      var detourA = -1, detourB = -1;                // объезд: смещённый участок без разрывов
      v.timeline.forEach(function (seg) {
        if (!seg.geometry) return;
        var dur = seg.end_s - seg.start_s;
        if (dur <= 0) return;
        var step = 45; // секунд между точками
        var geom = seg.geometry;
        var segBase = SP.plan.displayS(seg.start_s); // экранное время начала (сдвиг демо-смены)
        if (v.id === "П-01" && seg.kind === "travel" && !detourDone && dur > 120) {
          detourDone = true; // объезд: непрерывный участок рядом с геометрией маршрута
          detourA = dur / 3;
          detourB = Math.min(dur, detourA + 240);
        }
        for (var t = 0; t <= dur; t += step) {
          var tt = segBase + late + t;
          // разрыв GPS у П-02 (10 минут без точек)
          if (v.id === "П-02" && !gapDone && seg.kind === "work" && t > dur / 2) {
            gapDone = true; late += 600;
            tt += 600;
          }
          var p = geom.type === "Point" ? geom.coordinates : lerpGeom(geom, t / dur);
          if (detourA >= 0 && t >= detourA && t <= detourB) {
            // Плавный объезд: смещение нарастает и возвращается к линии,
            // поэтому демо не создаёт искусственных диагоналей/петель.
            var edge = Math.min(t - detourA, detourB - t);
            var detourK = Math.min(1, edge / 120);
            p = offsetPt(p, 0.0007 * detourK, 0.0005 * detourK);
          }
          // остановка: серия точек в одном месте, 5 минут
          if (v.id === "Самосвал-01" && !stopDone && seg.kind === "travel" && t > dur / 3) {
            stopDone = true;
            for (var s2 = 0; s2 < 5; s2++)
              pts.push({ vehicle: v.id, t: tt + s2 * 60, lat: p[1], lon: p[0], demo: true });
            late += 300;
            tt += 300;
          }
          var jit = 0.00004;
          pts.push({
            vehicle: v.id, t: tt,
            lat: p[1] + (rnd() - 0.5) * jit,
            lon: p[0] + (rnd() - 0.5) * jit,
            demo: true
          });
        }
      });
    });
    pts.sort(function (a, b) { return a.t - b.t; });
    A.gps = pts;
    A.demoTracks = true;
    var byV = {};
    pts.forEach(function (p) { byV[p.vehicle] = (byV[p.vehicle] || 0) + 1; });
    showMsg("ДЕМО: треки построены по геометриям плана; факт отличается: опоздание 12 мин и объезд у П-01, " +
      "разрыв GPS 10 мин у П-02, остановка 5 мин у Самосвал-01. Точек: " + pts.length +
      ". Данные синтетические.", "ok");
    renderAll();
  }

  /* ---------- Импорт GPS ---------- */

  function importGpsFile(file) {
    showMsg("Чтение GPS: " + esc(file.name) + "…", "loading");
    var r = new FileReader();
    r.onload = function () {
      try {
        var res = SP.importGps(r.result, "auto", shiftDateStr());
        A.gps = res.points;
        A.demoTracks = false;
        var d = res.diag;
        showMsg("Импорт GPS: принято " + d.accepted + ", отклонено " + d.rejected +
          ", конфликтов " + d.conflicts + ". Машины: " +
          Object.keys(d.byVehicle).map(function (k) { return esc(k) + " (" + d.byVehicle[k] + ")"; }).join(", ") +
          (d.errors.length ? "<br><span class='muted'>" + d.errors.map(esc).join("; ") + "</span>" : ""), "ok");
        A.selectedVehicle = null; A.fromT = null; A.toT = null;
        renderAll();
      } catch (e) {
        // Ошибка импорта: текущий набор точек сохраняется.
        showMsg("Ошибка импорта GPS: " + esc(e.message) + ". Текущий набор точек (" + A.gps.length + ") сохранён.", "err");
      }
    };
    r.onerror = function () {
      showMsg("Ошибка чтения файла. Текущий набор точек (" + A.gps.length + ") сохранён.", "err");
    };
    r.readAsText(file, "utf-8");
  }

  /* ---------- Интервал и выбор машины ---------- */

  function vehiclesInGps() {
    var s = {}, out = [];
    A.gps.forEach(function (p) { if (!s[p.vehicle]) { s[p.vehicle] = 1; out.push(p.vehicle); } });
    return out;
  }

  function parseInterval() {
    var f = $("anFrom").value, t = $("anTo").value;
    var base = new Date(shiftDateStr() + "T00:00:00").getTime() / 1000;
    function toSec(hhmm) {
      var m = /^(\d{1,2}):(\d{2})(?::(\d{2}))?$/.exec(hhmm || "");
      return m ? (+m[1]) * 3600 + (+m[2]) * 60 + (+(m[3] || 0)) : null;
    }
    var fs = toSec(f), ts = toSec(t);
    A.fromT = fs === null ? null : base + fs;
    A.toT = ts === null ? null : base + ts;
  }

  function filtered() {
    return A.gps.filter(function (p) {
      if (A.selectedVehicle && p.vehicle !== A.selectedVehicle) return false;
      if (A.fromT !== null && p.t < A.fromT) return false;
      if (A.toT !== null && p.t > A.toT) return false;
      return true;
    });
  }

  /* ---------- Карта и таймлайн ---------- */

  function renderMap() {
    var map = SP.app.map;
    map.clearItems();
    var input = SP.plan.getInput();
    var stats = input ? map.setBaseGraph(input.nodes, input.edges) : map.setBaseGraph([], []);
    if (SP.app.noteGraph) SP.app.noteGraph(stats);
    var plan = SP.plan.getPlan();
    if (plan) {
      map.addItem("windrows", { type: "MultiLineString", coordinates: plan.windrows.map(function (w) { return w.geometry.coordinates; }) },
        { stroke: "#7dd3fc", width: 4, opacity: 0.72 });
      // план выбранной машины — пунктиром
      if (A.selectedVehicle) {
        var v = plan.vehicles.find(function (x) { return x.id === A.selectedVehicle; });
        if (v) map.addItem("plan:" + v.id,
          { type: "MultiLineString", coordinates: v.timeline.filter(function (s) { return s.geometry && s.geometry.type === "LineString"; }).map(function (s) { return s.geometry.coordinates; }) },
          { stroke: SP.vehicleColor(v.id, v.class), width: 4, dash: "8 5", opacity: 0.85 });
      }
    }
    // факт — по машинам
    var byV = {};
    filtered().forEach(function (p) { (byV[p.vehicle] = byV[p.vehicle] || []).push(p); });
    Object.keys(byV).forEach(function (vid) {
      var planV = plan ? plan.vehicles.find(function (x) { return x.id === vid; }) : null;
      // GPS is chronological, but a silent period or an impossible jump must
      // never become a diagonal line across the map. Keep each continuous
      // chunk as its own LineString in a MultiLineString.
      var chunks = SP.splitTrack(byV[vid]);
      var lines = chunks.filter(function (chunk) { return chunk.length > 1; }).map(function (chunk) {
        return chunk.map(function (p) { return [p.lon, p.lat]; });
      });
      // Обзор остаётся чистым: здесь только последние позиции всех машин.
      // Полную фактическую линию показываем после выбора конкретной машины.
      if (A.selectedVehicle === vid && lines.length)
        map.addItem("gps:" + vid, { type: "MultiLineString", coordinates: lines },
          { stroke: planV ? SP.vehicleColor(vid, planV.class) : "#dc2626", width: 4.5, opacity: 0.95 });
      if (byV[vid].length) {
        var last = byV[vid][byV[vid].length - 1];
        map.addItem("gps-last:" + vid,
          { type: "Point", coordinates: [last.lon, last.lat] },
          { stroke: "#111827", fill: planV ? SP.vehicleColor(vid, planV.class) : "#dc2626", r: 5 });
      }
    });
    if (A.selectedVehicle) map.highlight("gps:" + A.selectedVehicle);
  }

  function renderTimeline() {
    var box = $("anTl");
    if (!A.gps.length) {
      SP.ui.setState(box, "empty");
      box.innerHTML = SP.ui.emptyBlock("Нет GPS-точек",
        "Импортируйте CSV/JSON или нажмите «Демотреки (план vs факт)».");
      return;
    }
    SP.ui.setState(box, null);
    var t0 = Infinity, t1 = -Infinity;
    A.gps.forEach(function (p) { t0 = Math.min(t0, p.t); t1 = Math.max(t1, p.t); });
    if (A.fromT !== null) t0 = Math.min(t0, A.fromT);
    if (A.toT !== null) t1 = Math.max(t1, A.toT);
    var span = Math.max(1, t1 - t0);
    function X(t) { return ((t - t0) / span * 100).toFixed(2) + "%"; }
    var h = "";
    if (A.fromT !== null || A.toT !== null)
      h += "<div class='ivl-band' style='left:" + X(A.fromT !== null ? A.fromT : t0) +
        ";width:" + ((A.toT !== null ? A.toT : t1) - (A.fromT !== null ? A.fromT : t0)) / span * 100 + "%'></div>";
    vehiclesInGps().forEach(function (vid) {
      var planV = SP.plan.getPlan();
      var col = planV ? SP.vehicleColor(vid, (planV.vehicles.find(function (x) { return x.id === vid; }) || {}).class) : "#dc2626";
      h += "<div class='tl-row" + (A.selectedVehicle === vid ? " active" : "") + "'>" +
        "<div class='tl-label' style='border-left:4px solid " + col + "'><b>" + esc(vid) + "</b>" +
        (A.demoTracks ? " <span class='demo-badge'>ДЕМО</span>" : "") + "</div>" +
        "<div class='tl-track'>";
      A.gps.forEach(function (p) {
        if (p.vehicle !== vid) return;
        h += "<i class='dot' style='left:" + X(p.t) + ";background:" + col + "' title='" +
          esc(vid + " " + SP.fmtClock(p.t % 86400) + " (" + p.lat.toFixed(5) + ", " + p.lon.toFixed(5) + ")") + "'></i>";
      });
      h += "</div></div>";
    });
    var axis = "";
    for (var tt = Math.ceil(t0 / 1800) * 1800; tt <= t1; tt += 1800)
      axis += "<span style='left:" + X(tt) + "'>" + esc(SP.fmtClockShort(tt % 86400)) + "</span>";
    box.innerHTML = "<div class='tl-axis'>" + axis + "</div>" + h;
    box.querySelectorAll(".tl-label").forEach(function (lbl) {
      lbl.addEventListener("click", function () {
        var vid = lbl.parentNode.querySelector("b").textContent;
        A.selectedVehicle = A.selectedVehicle === vid ? null : vid;
        renderAll();
      });
    });
  }

  /* ---------- Пометки (localStorage) ---------- */

  function loadNotes() {
    try {
      var raw = localStorage.getItem(storageKey());
      A.notes = raw ? JSON.parse(raw) : [];
      if (!Array.isArray(A.notes)) A.notes = [];
    } catch (e) {
      A.notes = [];
      showMsg("Не удалось прочитать сохранённые пометки: " + esc(e.message) + ". Начат новый список.", "warn");
    }
  }

  function saveNotes() {
    try {
      localStorage.setItem(storageKey(), JSON.stringify(A.notes));
      return true;
    } catch (e) {
      showMsg("Ошибка сохранения в localStorage: " + esc(e.message) + " — пометки не сохранены.", "err");
      return false;
    }
  }

  function renderNotes() {
    var box = $("notesList");
    if (!A.notes.length) {
      SP.ui.setState(box, "empty");
      box.innerHTML = SP.ui.emptyBlock("Пометок по смене нет",
        "Пометки оператора сохраняются в localStorage по смене (план + дата).");
      return;
    }
    SP.ui.setState(box, null);
    box.innerHTML = A.notes.map(function (n, i) {
      var r = REASONS.find(function (x) { return x.code === n.reason; }) || {};
      return "<div class='note lvl-" + esc(n.level) + "'>" +
        "<div><b>" + esc(n.vehicle) + "</b> · " + esc(SP.fmtClockShort(n.fromS)) + "–" + esc(SP.fmtClockShort(n.toS)) +
        " · <span class='badge'>" + esc(n.level) + "</span> <b>" + esc(r.label || n.reason) + "</b>" +
        (n.demo ? " <span class='demo-badge'>ДЕМО</span>" : "") + "</div>" +
        (n.comment ? "<div class='muted'>" + esc(n.comment) + "</div>" : "") +
        "<button class='btn small danger' data-i='" + i + "'>Удалить</button></div>";
    }).join("");
    box.querySelectorAll("button[data-i]").forEach(function (b) {
      b.addEventListener("click", function () {
        A.notes.splice(+b.getAttribute("data-i"), 1);
        if (saveNotes()) renderNotes();
      });
    });
  }

  function addNote(demo) {
    var vehicle = $("ntVehicle").value.trim();
    var r = /^(\d{1,2}):(\d{2})$/.exec($("ntFrom").value.trim());
    var r2 = /^(\d{1,2}):(\d{2})$/.exec($("ntTo").value.trim());
    if (!vehicle) return showMsg("Укажите машину.", "err");
    if (!r || !r2) return showMsg("Интервал должен быть в формате ЧЧ:ММ.", "err");
    var fromS = (+r[1]) * 3600 + (+r[2]) * 60, toS = (+r2[1]) * 3600 + (+r2[2]) * 60;
    if (toS <= fromS) return showMsg("Конец интервала должен быть позже начала.", "err");
    A.notes.push({
      id: SP.uid(), vehicle: vehicle, fromS: fromS, toS: toS,
      level: $("ntLevel").value, reason: $("ntReason").value,
      comment: $("ntComment").value.trim(), demo: !!demo
    });
    if (saveNotes()) {
      $("ntComment").value = "";
      showMsg("Пометка сохранена (смена «" + esc(SP.plan.getPlan() ? SP.plan.getPlan().meta.input : "—") + "», " + esc(shiftDateStr()) + ").", "ok");
      renderNotes();
    }
  }

  function renderReasons() {
    $("reasonsList").innerHTML = REASONS.map(function (r) {
      return "<div class='reason'><span class='badge lvl-" + esc(r.level) + "'>" + esc(r.level) + "</span> " +
        "<b>" + esc(r.label) + "</b> <span class='muted'>" + esc(r.code) + "</span></div>";
    }).join("");
    $("ntReason").innerHTML = REASONS.map(function (r) {
      return "<option value='" + esc(r.code) + "'>" + esc(r.label) + " (" + esc(r.level) + ")</option>";
    }).join("");
    $("ntLevel").innerHTML = LEVELS.map(function (l) {
      return "<option value='" + esc(l) + "'" + (l === "средний" ? " selected" : "") + ">" + esc(l) + "</option>";
    }).join("");
  }

  function fillVehicleSelect() {
    var sel = $("ntVehicle");
    var plan = SP.plan.getPlan();
    var opts = [];
    if (plan) plan.vehicles.forEach(function (v) { opts.push(v.id); });
    vehiclesInGps().forEach(function (v) { if (opts.indexOf(v) < 0) opts.push(v); });
    var cur = sel.value;
    sel.innerHTML = (opts.length ? opts : [""]).map(function (v) {
      return "<option value='" + esc(v) + "'>" + esc(v) + "</option>";
    }).join("");
    if (opts.indexOf(cur) >= 0) sel.value = cur;
  }

  function renderDiag() {
    var box = $("anDiag");
    if (!A.gps.length) { box.innerHTML = ""; return; }
    var byV = {};
    A.gps.forEach(function (p) {
      var v = byV[p.vehicle] = byV[p.vehicle] || { n: 0, t0: Infinity, t1: -Infinity };
      v.n++; v.t0 = Math.min(v.t0, p.t); v.t1 = Math.max(v.t1, p.t);
    });
    box.innerHTML = "<h4>Импортированные треки" + (A.demoTracks ? " <span class='demo-badge'>ДЕМО-ДАННЫЕ</span>" : "") + "</h4><ul class='diag'>" +
      Object.keys(byV).map(function (k) {
        var v = byV[k];
        return "<li><b>" + esc(k) + "</b>: " + v.n + " точек, " +
          esc(SP.fmtClock(v.t0 % 86400)) + "–" + esc(SP.fmtClock(v.t1 % 86400)) + "</li>";
      }).join("") + "</ul>";
  }

  function renderAll() {
    parseInterval();
    renderMap();
    renderTimeline();
    renderDiag();
    fillVehicleSelect();
    renderNotes();
    $("anInfo").textContent = "Точек GPS: " + A.gps.length +
      (A.demoTracks ? " · ДЕМО-треки" : "") +
      (A.selectedVehicle ? " · машина: " + A.selectedVehicle : "") +
      (A.fromT !== null || A.toT !== null ? " · интервал выбран" : "");
  }

  SP.analytics = {
    REASONS: REASONS,
    state: A, // для тестов и отладки
    /* Перечитать пометки: ключ localStorage зависит от плана и даты смены,
       поэтому после импорта другого плана старые пометки не должны
       оставаться на экране (и уезжать в чужую смену при сохранении). */
    reloadNotes: function () {
      loadNotes();
      if (typeof renderNotes === "function") renderNotes();
    },
    init: function () {
      renderReasons();
      var d = new Date();
      $("anShiftDate").value = d.getFullYear() + "-" +
        String(d.getMonth() + 1).padStart(2, "0") + "-" + String(d.getDate()).padStart(2, "0");
      loadNotes();
      $("btnDemoGps").addEventListener("click", genDemoTracks);
      $("fileGps").addEventListener("change", function (e) {
        var f = e.target.files[0];
        if (f) importGpsFile(f);
        e.target.value = "";
      });
      ["anFrom", "anTo", "anShiftDate"].forEach(function (id) {
        $(id).addEventListener("change", function () {
          if (id === "anShiftDate") {
            loadNotes();
            // дата смены единая для обеих вкладок
            var pl = $("plShiftDate");
            if (pl) pl.value = $("anShiftDate").value;
          }
          renderAll();
        });
      });
      $("btnNoteAdd").addEventListener("click", function () { addNote(false); });
      $("btnNoteDemo").addEventListener("click", function () { addNote(true); });
      $("btnFit2").addEventListener("click", function () { SP.app.map.fit(); });
      $("btnZoomIn2").addEventListener("click", function () { SP.app.map.zoomBy(1.4); });
      $("btnZoomOut2").addEventListener("click", function () { SP.app.map.zoomBy(1 / 1.4); });
      renderAll();
    },
    render: renderAll
  };
})(window.SP);
