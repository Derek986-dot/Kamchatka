/* Снегоплан — вкладка «Планирование»: импорт входа/плана, таймлайны,
   подсветка маршрутов, диагностика, маршрутные листы, демо-режим. */
window.SP = window.SP || {};
(function (SP) {
  "use strict";

  var S = {
    input: null,        // shiftplan input.json (граф + машины)
    plan: null,         // out/plan.json (таймлайны, валы, метрики)
    inputName: "", planName: "",
    demo: false,        // true — данные из штатных демо-артефактов
    planDemo: false,    // true — загруженный план является демо-планом
    demoShiftMin: 0,    // сдвиг демо-времени, мин (переработка видна)
    selectedVehicle: null, selectedSeg: -1
  };

  function $(id) { return document.getElementById(id); }
  function esc(s) { return SP.escapeHtml(s); }
  function clone(o) { return JSON.parse(JSON.stringify(o)); }

  function hhmmToS(v) {
    var m = /^(\d{1,2}):(\d{2})$/.exec(v || "");
    return m ? (+m[1]) * 3600 + (+m[2]) * 60 : null;
  }

  /* Границы смены, секунды от начала условных суток.
     Демо: берутся из полей «Начало»/«Конец» панели; конец <= начала
     означает смену через полночь (+24 ч). Импортированный план: его
     собственные meta.shift_s (время не сдвигается). */
  function shiftStartS() {
    if (S.demo) {
      var st = hhmmToS($("plStart").value);
      return st === null ? 0 : st;
    }
    if (S.plan && S.plan.meta && S.plan.meta.shift_s) return S.plan.meta.shift_s[0];
    if (S.input && S.input.vehicles && S.input.vehicles.plows && S.input.vehicles.plows.length)
      return S.input.vehicles.plows[0].shift_start_s || 0;
    return 0;
  }

  function shiftEndS() {
    if (S.demo) {
      var st = shiftStartS();
      var en = hhmmToS($("plEnd").value);
      if (en === null) en = st + 28800;
      if (en <= st) en += 86400; // смена через полночь
      return en;
    }
    if (S.plan && S.plan.meta && S.plan.meta.shift_s) return S.plan.meta.shift_s[1];
    if (S.input && S.input.vehicles && S.input.vehicles.plows && S.input.vehicles.plows.length)
      return S.input.vehicles.plows[0].shift_end_s;
    return 28800;
  }

  /* Настройки смены из панели (для сверки с импортированным планом). */
  function panelShiftS() {
    var st = hhmmToS($("plStart").value);
    var en = hhmmToS($("plEnd").value);
    if (st === null) st = 0;
    if (en === null) en = st + 28800;
    if (en <= st) en += 86400;
    return [st, en];
  }

  /* Эффективное (экранное) время. Демо: секунды плана переносятся на
     «Начало» смены плюс сдвиг ползунка. Импортированный план — по его времени. */
  function eff(s) {
    if (!S.demo) return s;
    var base = (S.plan && S.plan.meta && S.plan.meta.shift_s) ? S.plan.meta.shift_s[0] : 0;
    return s - base + shiftStartS();
  }

  /* ---------- Валидация импорта (по CONTRACT.md) ---------- */
  var MAX_ERRS = 20; // больше ошибок не перечисляем — иначе отказ превращается в простыню

  function pushErr(errs, msg) {
    if (errs.length < MAX_ERRS) errs.push(msg);
  }

  function validPoint(c) {
    return Array.isArray(c) && c.length >= 2 && isFinite(c[0]) && isFinite(c[1]);
  }

  SP.validateInput = function (d) {
    var errs = [];
    if (!d || typeof d !== "object") return ["не объект JSON"];
    ["meta", "nodes", "edges", "dump", "vehicles"].forEach(function (k) {
      if (!d[k]) errs.push("нет обязательного ключа: " + k);
    });
    if (d.meta && !d.meta.priority_weights) errs.push("meta.priority_weights обязателен");
    if (d.nodes && !Array.isArray(d.nodes)) errs.push("nodes должен быть массивом");
    if (Array.isArray(d.nodes)) d.nodes.forEach(function (n, i) {
      if (!n || typeof n !== "object") return pushErr(errs, "nodes[" + i + "]: не объект");
      if (!isFinite(n.lon) || !isFinite(n.lat)) pushErr(errs, "nodes[" + i + "]: координаты не числа");
    });
    if (d.edges && !Array.isArray(d.edges)) errs.push("edges должен быть массивом");
    if (Array.isArray(d.edges)) d.edges.forEach(function (e, i) {
      if (!e || typeof e !== "object") return pushErr(errs, "edges[" + i + "]: не объект");
      ["id", "from_node", "to_node", "length_m"].forEach(function (k) {
        if (e[k] === undefined) pushErr(errs, "edges[" + i + "]: нет " + k);
      });
      if (e.length_m !== undefined && !(isFinite(e.length_m) && e.length_m > 0))
        pushErr(errs, "edges[" + i + "]: length_m должна быть положительным числом");
    });
    if (d.vehicles) ["plows", "loaders", "trucks"].forEach(function (k) {
      if (!Array.isArray(d.vehicles[k])) errs.push("vehicles." + k + " должен быть массивом");
    });
    return errs;
  };

  SP.validatePlan = function (d) {
    var errs = [];
    if (!d || typeof d !== "object") return ["не объект JSON"];
    ["meta", "unreachable", "road_events", "windrows", "leftovers", "loads", "vehicles", "metrics"]
      .forEach(function (k) { if (d[k] === undefined) errs.push("нет ключа: " + k); });
    if (d.meta && d.meta.shift_s !== undefined &&
        (!Array.isArray(d.meta.shift_s) || !isFinite(d.meta.shift_s[0]) || !isFinite(d.meta.shift_s[1])))
      errs.push("meta.shift_s должен быть парой чисел");
    if (d.metrics !== undefined) {
      // Без этих двух объектов renderDiagnostics падал на Object.keys(undefined)
      // и обрывал renderAll: план «импортировался» молча и ничего не рисовал.
      if (!d.metrics || typeof d.metrics !== "object") {
        errs.push("metrics должен быть объектом");
      } else {
        if (!d.metrics.total || typeof d.metrics.total !== "object")
          errs.push("нет metrics.total");
        if (!d.metrics.plows || typeof d.metrics.plows !== "object")
          errs.push("нет metrics.plows");
      }
    }
    ["unreachable", "road_events", "windrows", "leftovers", "loads"].forEach(function (k) {
      if (d[k] !== undefined && !Array.isArray(d[k])) errs.push(k + " должен быть массивом");
    });
    if (d.windrows !== undefined && Array.isArray(d.windrows)) d.windrows.forEach(function (w, i) {
      if (!w || !w.geometry || !Array.isArray(w.geometry.coordinates) || !w.geometry.coordinates.length ||
          !w.geometry.coordinates.every(validPoint))
        pushErr(errs, "windrows[" + i + "]: битая геометрия");
    });
    if (d.vehicles && !Array.isArray(d.vehicles)) errs.push("vehicles должен быть массивом");
    if (Array.isArray(d.vehicles)) d.vehicles.forEach(function (v, i) {
      if (!v || typeof v !== "object" || !v.id || !Array.isArray(v.timeline)) {
        pushErr(errs, "vehicles[" + i + "]: нужны id и timeline");
        return;
      }
      v.timeline.forEach(function (seg, j) {
        if (!seg || typeof seg !== "object") return pushErr(errs, "vehicles[" + i + "].timeline[" + j + "]: не объект");
        if (!isFinite(seg.start_s) || !isFinite(seg.end_s))
          return pushErr(errs, "vehicles[" + i + "].timeline[" + j + "]: start_s/end_s не числа");
        if (seg.end_s < seg.start_s)
          pushErr(errs, "vehicles[" + i + "].timeline[" + j + "]: end_s раньше start_s");
        if (seg.geometry !== undefined && seg.geometry !== null) {
          var g = seg.geometry, okG = false;
          if (g.type === "Point") okG = validPoint(g.coordinates);
          else if (g.type === "LineString") okG = Array.isArray(g.coordinates) && g.coordinates.length > 0 && g.coordinates.every(validPoint);
          if (!okG) pushErr(errs, "vehicles[" + i + "].timeline[" + j + "]: битая геометрия");
        }
      });
    });
    return errs;
  };

  function detectKind(d) {
    if (d && d.meta && d.nodes && d.edges && d.vehicles) return "input";
    if (d && d.windrows !== undefined && d.road_events !== undefined && d.vehicles) return "plan";
    return "unknown";
  }

  /* ---------- Импорт ---------- */

  function readFile(file, cb) {
    var r = new FileReader();
    r.onload = function () { cb(null, r.result); };
    r.onerror = function () { cb(new Error("не удалось прочитать файл")); };
    r.readAsText(file, "utf-8");
  }

  function importInputJson(text, name) {
    var d;
    try { d = JSON.parse(text); }
    catch (e) { return showDiag("Ошибка JSON входа: " + esc(e.message), "err"); }
    if (detectKind(d) === "plan") return importPlanJson(text, name); // plan.json в поле входа
    var errs = SP.validateInput(d);
    if (errs.length) {
      showDiag("Вход отклонён (текущие данные сохранены):<br>" + errs.map(esc).join("<br>"), "err");
      return;
    }
    S.input = d; S.inputName = name;
    /* Пользовательский вход отменяет демо-режим: иначе «Построить маршруты»
       молча подменял бы пользовательский вход встроенным демо-планом. */
    S.demo = false; S.demoShiftMin = 0;
    if (S.planDemo) { S.plan = null; S.planName = ""; S.planDemo = false; }
    S.selectedVehicle = null; S.selectedSeg = -1;
    renderAll();
    showDiag("Вход импортирован: " + esc(name) +
      " — узлов " + d.nodes.length + ", рёбер " + d.edges.length + ". " +
      "Для таймлайнов и маршрутов импортируйте plan.json из штатного конвейера " +
      "(<code>python -m shiftplan.cli input.json out/plan.json</code>) — браузер не запускает HGS.", "ok");
  }

  function importPlanJson(text, name) {
    var d;
    try { d = JSON.parse(text); }
    catch (e) { return showDiag("Ошибка JSON плана: " + esc(e.message), "err"); }
    var errs = SP.validatePlan(d);
    if (errs.length) {
      showDiag("План отклонён (текущие данные сохранены):<br>" + errs.map(esc).join("<br>"), "err");
      return;
    }
    S.plan = d; S.planName = name; S.demo = false; S.planDemo = false; S.demoShiftMin = 0;
    S.selectedVehicle = null; S.selectedSeg = -1;
    syncNotes();
    renderAll();
    var m = d.metrics && d.metrics.total || {};
    showDiag("План импортирован: " + esc(name) + " — машин " + d.vehicles.length +
      ", валов " + (m.windrows !== undefined ? m.windrows : d.windrows.length) +
      ", погрузок " + d.loads.length + ". План показан по его собственному времени (без сдвига).", "ok");
  }

  /* ---------- Демо ---------- */

  function loadDemo(withPlan) {
    S.input = clone(SP.DEMO_INPUT);
    S.inputName = "data/examples/input.json (штатный демовход, синтетика)";
    if (withPlan) {
      S.plan = clone(SP.DEMO_PLAN);
      S.planName = "встроенный демо-план (SWGI)";
    }
    S.demo = true; S.demoShiftMin = 0; S.planDemo = !!withPlan;
    S.selectedVehicle = null; S.selectedSeg = -1;
    if (withPlan) syncNotes();
    renderAll();
    showDiag(withPlan ? "Демо-план загружен." : "Демо-вход загружен.", "ok");
  }

  function buildRoutes() {
    /* Основной путь: backend считает план и возвращает plan.json.
       Если backend не запущен — остаёмся статическим просмотрщиком. */
    if (SP.api && SP.api.state.online && S.input) {
      showDiag("Расчёт плана на сервере… (" + esc(S.inputName || "input.json") + ")", "loading");
      setBusy(true);
      SP.api.plan(S.input).then(function (res) {
        setBusy(false);
        if (!res || !res.plan) throw new Error("ответ backend без plan");
        importPlanJson(JSON.stringify(res.plan), "backend:plan.json");
        var m = res.metrics || {};
        showDiag("План рассчитан backend (" + esc(res.engine || "?") + "): валов " +
          (m.windrows !== undefined ? m.windrows : "?") + ", погрузок " +
          (m.loads !== undefined ? m.loads : "?") + ", makespan " +
          SP.fmtDur(m.makespan_s || 0) + ".", "ok");
      }).catch(function (e) {
        setBusy(false);
        showDiag("Ошибка расчёта на сервере: " + esc(e.message) + "<br>" +
          "Проверьте, что backend запущен: <code>python backend/api/server.py</code>.", "err");
      });
      return;
    }
    if (S.input && S.demo) return loadDemo(true);
    if (S.plan) return showDiag("Маршруты уже загружены из plan.json.", "ok");
    showDiag("Backend не запущен, а браузер не выполняет HGS. Запустите " +
      "<code>python backend/api/server.py</code> и откройте интерфейс по адресу сервера — " +
      "кнопка «Построить маршруты» рассчитает план через backend. " +
      "Либо импортируйте готовый <code>plan.json</code>.", "warn");
  }

  /* ---------- Пометки аналитики ---------- */

  /* Ключ localStorage у пометок — (план, дата смены). После смены плана или
     даты список надо перечитать, иначе оператор видит пометки прошлой смены
     и сохраняет их в ключ новой. */
  function syncNotes() {
    if (SP.analytics && typeof SP.analytics.reloadNotes === "function") {
      SP.analytics.reloadNotes();
    }
  }

  /* ---------- Отрисовка ---------- */

  function timelineMax() {
    var mx = shiftEndS();
    (S.plan ? S.plan.vehicles : []).forEach(function (v) {
      v.timeline.forEach(function (s) { mx = Math.max(mx, eff(s.end_s)); });
    });
    return Math.max(mx, 3600);
  }

  function segClass(seg) {
    var over = eff(seg.end_s) > shiftEndS() + 0.5;
    return "seg kind-" + seg.kind + (over ? " overtime" : "");
  }

  function vehicleRow(v) {
    var mx = timelineMax();
    var col = SP.vehicleColor(v.id, v.class);
    var m = S.plan && S.plan.metrics && S.plan.metrics.plows[v.id];
    var over = m && m.overtime_s > 0.5 ? " · <span class='bad'>переработка " + esc(SP.fmtDur(m.overtime_s)) + "</span>" : "";
    var h = "<div class='tl-row" + (S.selectedVehicle === v.id ? " active" : "") + "' data-v='" + esc(v.id) + "'>";
    h += "<div class='tl-label' role='button' tabindex='0' aria-label='Машина " + esc(v.id) + "' style='border-left:4px solid " + col + "'>" +
      "<b>" + esc(v.id) + "</b><span class='muted'>" + esc(v.class) + "</span>" + over + "</div>";
    h += "<div class='tl-track'>";
    v.timeline.forEach(function (seg, i) {
      var l = eff(seg.start_s) / mx * 100, w = Math.max(0.15, (eff(seg.end_s) - eff(seg.start_s)) / mx * 100);
      var title = SP.kindLabel(seg.kind) + " " + SP.fmtClock(eff(seg.start_s)) + "–" + SP.fmtClock(eff(seg.end_s));
      h += "<div class='" + segClass(seg) + "' data-v='" + esc(v.id) + "' data-i='" + i + "'" +
        " style='left:" + l.toFixed(3) + "%;width:" + w.toFixed(3) + "%;background:" + col + "'" +
        " title='" + esc(title) + "'></div>";
    });
    h += "<div class='tl-end' style='left:" + (shiftEndS() / mx * 100).toFixed(3) + "%' title='конец смены'></div>";
    h += "</div></div>";
    return h;
  }

  function renderTimelines() {
    var box = $("tlBox");
    if (!S.plan) {
      SP.ui.setState(box, "empty");
      box.innerHTML = SP.ui.emptyBlock("Таймлайнов нет",
        "Импортируйте plan.json или нажмите «Демо: вход + план» — здесь появятся полосы операций по машинам.");
      return;
    }
    SP.ui.setState(box, null);
    var mx = timelineMax();
    var axis = "";
    for (var t = 0; t <= mx; t += 3600)
      axis += "<span style='left:" + (t / mx * 100).toFixed(2) + "%'>" + esc(SP.fmtClockShort(t)) + "</span>";
    box.innerHTML = "<div class='tl-axis'>" + axis + "</div>" +
      S.plan.vehicles.map(vehicleRow).join("");
    box.querySelectorAll(".tl-label").forEach(function (lbl) {
      var pick = function () {
        selectVehicle(lbl.parentNode.getAttribute("data-v"), -1);
      };
      lbl.addEventListener("click", pick);
      // Клавиатура: без этого машину можно было выбрать только мышью.
      lbl.addEventListener("keydown", function (e) {
        if (e.key === "Enter" || e.key === " " || e.key === "Spacebar") {
          e.preventDefault();
          pick();
        }
      });
    });
    box.querySelectorAll(".seg").forEach(function (seg) {
      var pick = function (e) {
        if (e) e.stopPropagation();
        selectVehicle(seg.getAttribute("data-v"), +seg.getAttribute("data-i"));
      };
      seg.addEventListener("click", pick);
      seg.setAttribute("role", "button");
      seg.setAttribute("tabindex", "0");
      seg.setAttribute("aria-label", seg.getAttribute("title") || "сегмент маршрута");
      seg.addEventListener("keydown", function (e) {
        if (e.key === "Enter" || e.key === " " || e.key === "Spacebar") {
          e.preventDefault();
          pick(e);
        }
      });
    });
  }

  function segDetails(v, seg) {
    var rows = [
      ["Машина", v.id], ["Класс", v.class], ["Операция", SP.kindLabel(seg.kind)],
      ["Начало", SP.fmtClock(eff(seg.start_s))], ["Конец", SP.fmtClock(eff(seg.end_s))],
      ["Длительность", SP.fmtDur(eff(seg.end_s) - eff(seg.start_s))]
    ];
    if (seg.kind === "travel") rows.push(["Перегон", (seg.from_node != null ? "узел " + seg.from_node : "—") + " → " + (seg.to_node != null ? "узел " + seg.to_node : "—"), SP.purposeLabel(seg.purpose)]);
    if (seg.kind === "work") rows.push(["Задание", "ребро " + seg.edge_id + ", проход " + seg.pass]);
    if (seg.kind === "load") rows.push(["Погрузка", seg.event_id + ", вал " + seg.windrow_id + ", " + SP.fmtNum(seg.volume_m3) + " м³"]);
    if (seg.kind === "dump") rows.push(["Разгрузка", SP.fmtNum(seg.volume_m3) + " м³"]);
    if (seg.reason) rows.push(["Причина ожидания", seg.reason]);
    if (eff(seg.end_s) > shiftEndS()) rows.push(["<span class='bad'>Переработка</span>", "конец смены " + SP.fmtClock(shiftEndS())]);
    return "<table class='kv'>" + rows.map(function (r) {
      return "<tr><th>" + r[0] + "</th><td>" + esc(r[1]) + (r[2] ? " <span class='muted'>(" + esc(r[2]) + ")</span>" : "") + "</td></tr>";
    }).join("") + "</table>";
  }

  function renderDetails() {
    var box = $("segDetails");
    if (S.selectedVehicle && S.selectedSeg >= 0 && S.plan) {
      var v = S.plan.vehicles.find(function (x) { return x.id === S.selectedVehicle; });
      if (v && v.timeline[S.selectedSeg]) {
        box.innerHTML = "<h4>Сегмент маршрута</h4>" + segDetails(v, v.timeline[S.selectedSeg]);
        return;
      }
    }
    if (S.selectedVehicle && S.plan) {
      var v2 = S.plan.vehicles.find(function (x) { return x.id === S.selectedVehicle; });
      if (v2) {
        var m = S.plan.metrics.plows[v2.id];
        box.innerHTML = "<h4>Машина " + esc(v2.id) + "</h4><p class='muted'>" +
          (m ? "задач: " + m.tasks + ", ожидание: " + SP.fmtDur(m.wait_s) +
            ", холостой ход: " + SP.fmtDur(m.deadhead_s) +
            (m.overtime_s > 0.5 ? ", <span class='bad'>переработка: " + SP.fmtDur(m.overtime_s) + "</span>" : "")
            : "класс " + esc(v2.class) + ", сегментов: " + v2.timeline.length) +
          "</p><p class='muted'>Кликните по сегменту в таймлайне, чтобы увидеть детали.</p>";
        return;
      }
    }
    box.innerHTML = "";
  }

  /* ---------- Карта ---------- */

  function renderMap() {
    var map = SP.app.map;
    map.clearItems();
    var stats = null;
    if (S.input) stats = map.setBaseGraph(S.input.nodes, S.input.edges);
    else if (S.plan) {
      // графа нет: масштаб по геометриям плана
      stats = map.setBaseGraph([], []);
      var lines = [];
      S.plan.vehicles.forEach(function (v) {
        v.timeline.forEach(function (s) {
          if (s.geometry && s.geometry.type === "LineString") lines.push(s.geometry.coordinates);
        });
      });
      (S.plan.windrows || []).forEach(function (w) { lines.push(w.geometry.coordinates); });
      var bs = [[], []];
      lines.forEach(function (l) { l.forEach(function (c) { bs.push(c); }); });
      if (bs.length) {
        var minx = 1e9, miny = 1e9, maxx = -1e9, maxy = -1e9;
        bs.forEach(function (c) {
          var p = map.project(c[0], c[1]);
          minx = Math.min(minx, p[0]); maxx = Math.max(maxx, p[0]);
          miny = Math.min(miny, p[1]); maxy = Math.max(maxy, p[1]);
        });
        map.bounds = [minx, miny, maxx, maxy]; map.fit();
      }
    } else {
      stats = map.setBaseGraph([], []);
    }
    // WEB-05: предупреждение о большом графе (не блокирует интерфейс).
    if (SP.app.noteGraph) SP.app.noteGraph(stats);
    if (!S.plan) { map.highlight(null); return; }

    // валы
    var wind = { type: "MultiLineString", coordinates: S.plan.windrows.map(function (w) { return w.geometry.coordinates; }) };
    map.addItem("windrows", wind, { stroke: "#7dd3fc", width: 3, opacity: 0.8 });
    // полигон
    if (S.plan.meta.dump && S.plan.meta.dump.polygon)
      map.addItem("dump", { type: "Polygon", coordinates: [S.plan.meta.dump.polygon] },
        { stroke: "#92400e", fill: "rgba(180,120,40,0.25)", width: 2 });
    // непроходимые рёбра
    if (S.input && S.plan.unreachable.length) {
      var nodeById = {};
      S.input.nodes.forEach(function (n) { nodeById[n.id] = n; });
      var unl = S.plan.unreachable.map(function (u) {
        var e = S.input.edges.find(function (x) { return x.id === u.edge_id; });
        return (e && nodeById[e.from_node] && nodeById[e.to_node])
          ? [[nodeById[e.from_node].lon, nodeById[e.from_node].lat], [nodeById[e.to_node].lon, nodeById[e.to_node].lat]]
          : null;
      }).filter(Boolean);
      if (unl.length) map.addItem("unreachable", { type: "MultiLineString", coordinates: unl },
        { stroke: "#dc2626", width: 3, dash: "6 4" });
    }
    // маршруты
    S.plan.vehicles.forEach(function (v) {
      var col = SP.vehicleColor(v.id, v.class);
      v.timeline.forEach(function (seg, i) {
        var id = "seg:" + v.id + ":" + i;
        var opts;
        if (seg.kind === "travel") opts = { stroke: col, width: 4.5, opacity: 0.82, dash: "8 5" };
        else if (seg.kind === "work") opts = { stroke: col, width: 7 };
        else if (seg.kind === "wait") opts = { stroke: "#6b7280", width: 5, dash: "5 5" };
        else if (seg.kind === "load") opts = { stroke: "#ea580c", width: 7 };
        else opts = { stroke: "#92400e", width: 7 };
        if (eff(seg.end_s) > shiftEndS() + 0.5) opts.dash = "8 4";
        map.addItem(id, seg.geometry, opts);
      });
    });
    highlightSelection();
  }

  function highlightSelection() {
    var map = SP.app.map;
    if (S.selectedVehicle && S.selectedSeg >= 0)
      map.highlight("seg:" + S.selectedVehicle + ":" + S.selectedSeg);
    else if (S.selectedVehicle) {
      var first = null;
      if (S.plan) {
        var v = S.plan.vehicles.find(function (x) { return x.id === S.selectedVehicle; });
        if (v) v.timeline.forEach(function (s, i) {
          if (!first && (s.kind === "work" || s.kind === "travel")) first = "seg:" + v.id + ":" + i;
        });
      }
      if (first) map.highlight(first);
      else map.highlight(null);
      // приглушение прочих машин
      var self = S.selectedVehicle;
      Object.keys(map.items).forEach(function (k) {
        if (k.indexOf("seg:") === 0 && k.indexOf("seg:" + self + ":") !== 0)
          map.items[k].el.style.opacity = 0.08;
      });
    } else map.highlight(null);
  }

  function selectVehicle(vid, segIdx) {
    S.selectedVehicle = vid;
    S.selectedSeg = segIdx === undefined ? -1 : segIdx;
    renderTimelines(); renderDetails(); highlightSelection(); renderSheet();
  }

  /* ---------- Диагностика и сводка ---------- */

  function renderDiagnostics() {
    var box = $("diagBox");
    SP.ui.setState(box, null);
    var h = "";
    if (S.plan) {
      var m = (S.plan.metrics && S.plan.metrics.total) || {};
      h += "<div class='kpis'>" +
        kpi("Валов, м³", SP.fmtNum(m.windrow_volume_m3, 0)) +
        kpi("Вывезено, м³", SP.fmtNum(m.loaded_m3, 0)) +
        kpi("Остаток, м³", SP.fmtNum(m.leftover_m3, 0)) +
        kpi("Погрузок", m.loads) +
        kpi("Makespan", SP.fmtDur(m.makespan_s)) +
        kpi("Недоступно рёбер", m.unreachable, m.unreachable ? "bad" : "") +
        "</div>";
      if (S.plan.unreachable.length)
        h += "<details open><summary class='bad'>Непройденные задания: " + S.plan.unreachable.length + "</summary><ul class='diag'>" +
          S.plan.unreachable.map(function (u) {
            return "<li><b>" + esc(u.edge_id) + "</b> — " + esc(u.reason) + "</li>";
          }).join("") + "</ul></details>";
      if (S.plan.leftovers.length)
        h += "<details><summary>Невывезенные валы: " + S.plan.leftovers.length + "</summary><ul class='diag'>" +
          S.plan.leftovers.map(function (l) {
            return "<li><b>" + esc(l.windrow_id) + "</b> (" + esc(l.edge_id) + "), " +
              SP.fmtNum(l.volume_m3) + " м³ — " + esc(l.reason) + "</li>";
          }).join("") + "</ul></details>";
      var plowsMetrics = (S.plan.metrics && S.plan.metrics.plows) || {};
      var over = Object.keys(plowsMetrics).filter(function (k) { return plowsMetrics[k].overtime_s > 0.5; });
      if (over.length)
        h += "<p class='bad'>Переработка: " + over.map(function (k) {
          return esc(k) + " (+" + SP.fmtDur(plowsMetrics[k].overtime_s) + ")";
        }).join(", ") + "</p>";
    } else if (S.input) {
      h += "<p class='muted'>Вход загружен: " + S.input.nodes.length + " узлов, " + S.input.edges.length +
        " рёбер, машин: плугов " + S.input.vehicles.plows.length + ", погрузчиков " + S.input.vehicles.loaders.length +
        ", самосвалов " + S.input.vehicles.trucks.length + ". Импортируйте plan.json для маршрутов.</p>";
    } else {
      SP.ui.setState(box, "empty");
      h += SP.ui.emptyBlock("Нет данных",
        "Загрузите демовход или импортируйте вход/план: диагностика появится после расчёта.");
    }
    // Расхождение: импортированный план живёт по своему времени, панель — по своей смене.
    if (S.plan && !S.demo && S.plan.meta && Array.isArray(S.plan.meta.shift_s)) {
      var ps = S.plan.meta.shift_s;
      var pn = panelShiftS();
      if (ps[0] !== pn[0] || ps[1] !== pn[1]) {
        h += "<p class='bad'>Расхождение: план рассчитан для смены " + esc(SP.fmtClock(ps[0])) + "–" +
          esc(SP.fmtClock(ps[1])) + ", а в панели задано " + esc(SP.fmtClock(pn[0])) + "–" +
          esc(SP.fmtClock(pn[1])) + ". План показан по его собственному времени. " +
          "Чтобы сместить операции, пересчитайте план конвейером со сдвинутыми сменами машин " +
          "(<code>shift_start_s</code>/<code>shift_end_s</code> во входе): " +
          "<code>python -m shiftplan.cli input.json out/plan.json</code>.</p>";
      }
    }
    box.innerHTML = h;
  }

  function kpi(label, val, cls) {
    return "<div class='kpi " + (cls || "") + "'><div class='kpi-v'>" + esc(String(val)) + "</div><div class='kpi-l'>" + esc(label) + "</div></div>";
  }

  /* Единый компонент сообщения: состояние -> класс .msg.is-<state> + aria-live.
     Классы сохранены совместимыми со старыми именами (ok/err/warn). */
  function showDiag(html, cls) {
    return SP.ui.message($("planMsg"), cls || "info", html);
  }

  /* Кнопка «Построить маршруты»: aria-busy на время расчёта. */
  function setBusy(busy) {
    var b = $("btnBuild");
    if (b) b.setAttribute("aria-busy", busy ? "true" : "false");
  }

  /* ---------- Легенда ---------- */

  function renderLegend() {
    var box = $("legendBox");
    var items = [["#94a3b8", "дороги"]];
    if (S.plan) {
      items.push(["#7dd3fc", "валы"]);
      S.plan.vehicles.forEach(function (v) {
        items.push([SP.vehicleColor(v.id, v.class), v.id]);
      });
    }
    box.innerHTML = items.map(function (it) {
      return "<span class='lg'><i style='background:" + it[0] + "'></i>" + esc(it[1]) + "</span>";
    }).join("");
  }

  /* ---------- Маршрутный лист ---------- */

  function sheetRows(v) {
    var rows = [["№", "Начало", "Конец", "Длительность", "Операция", "Детали"]];
    v.timeline.forEach(function (seg, i) {
      var det = "";
      if (seg.kind === "travel") det = "узел " + seg.from_node + " → узел " + seg.to_node + " (" + SP.purposeLabel(seg.purpose) + ")";
      if (seg.kind === "work") det = "ребро " + seg.edge_id + ", проход " + seg.pass;
      if (seg.kind === "load") det = seg.event_id + ", вал " + seg.windrow_id + ", " + SP.fmtNum(seg.volume_m3) + " м³";
      if (seg.kind === "dump") det = SP.fmtNum(seg.volume_m3) + " м³";
      if (seg.reason) det += (det ? "; " : "") + "причина: " + seg.reason;
      rows.push([i + 1, SP.fmtClock(eff(seg.start_s)), SP.fmtClock(eff(seg.end_s)),
        SP.fmtDur(eff(seg.end_s) - eff(seg.start_s)), SP.kindLabel(seg.kind), det]);
    });
    return rows;
  }

  function renderSheet() {
    var box = $("sheetBox");
    if (!S.plan || !S.selectedVehicle) {
      SP.ui.setState(box, "empty");
      box.innerHTML = SP.ui.emptyBlock("Маршрутный лист не выбран",
        "Выберите машину в таймлайне — здесь появится маршрутный лист (печать / CSV UTF-8 с BOM).");
      return;
    }
    SP.ui.setState(box, null);
    var v = S.plan.vehicles.find(function (x) { return x.id === S.selectedVehicle; });
    if (!v) return;
    var rows = sheetRows(v);
    var h = "<div class='sheet-head'><h4>Маршрутный лист: " + esc(v.id) + " (" + esc(v.class) + ")</h4>" +
      "<span><button id='btnPrint' class='btn small'>Печать (HTML)</button> " +
      "<button id='btnCsv' class='btn small'>Скачать CSV (UTF-8 BOM)</button></span></div>";
    h += "<div class='sheet-wrap'><table class='sheet'><thead><tr>" +
      rows[0].map(function (c) { return "<th>" + esc(c) + "</th>"; }).join("") +
      "</tr></thead><tbody>" +
      rows.slice(1).map(function (r) { return "<tr>" + r.map(function (c) { return "<td>" + esc(c) + "</td>"; }).join("") + "</tr>"; }).join("") +
      "</tbody></table></div>";
    box.innerHTML = h;
    $("btnPrint").addEventListener("click", function () { printSheet(v, rows); });
    $("btnCsv").addEventListener("click", function () {
      SP.download("marshrutny_list_" + v.id + ".csv", SP.toCSV(rows), "text/csv");
    });
  }

  function printSheet(v, rows) {
    var body = rows.slice(1).map(function (r) {
      return "<tr>" + r.map(function (c) { return "<td>" + esc(c) + "</td>"; }).join("") + "</tr>";
    }).join("");
    var html = "<!doctype html><html lang='ru'><head><meta charset='utf-8'><title>Маршрутный лист " + esc(v.id) +
      "</title><style>body{font-family:Arial,sans-serif;font-size:12px}table{border-collapse:collapse;width:100%}" +
      "td,th{border:1px solid #999;padding:4px;text-align:left}th{background:#eee}h2{margin-bottom:4px}" +
      ".muted{color:#666}</style></head><body>" +
      "<h2>Маршрутный лист: " + esc(v.id) + " (" + esc(v.class) + ")</h2>" +
      "<p class='muted'>Снегоплан · смена " + esc(S.plan.meta.input || "") + " · сгенерировано интерфейсом</p>" +
      "<table><thead><tr>" + rows[0].map(function (c) { return "<th>" + esc(c) + "</th>"; }).join("") +
      "</tr></thead><tbody>" + body + "</tbody></table>" +
      "<script>window.onload=function(){window.print();};<\/script></body></html>";
    var w = window.open("", "_blank");
    if (!w) { showDiag("Браузер заблокировал всплывающее окно — разрешите всплывающие окна для печати.", "err"); return; }
    w.document.write(html);
    w.document.close();
  }

  /* ---------- Общая отрисовка ---------- */

  function renderAll() {
    $("shiftInfo").textContent = S.plan
      ? "План: " + S.planName + (S.demo ? " · ДЕМО" : "") +
        (S.demo && S.demoShiftMin ? " · сдвиг +" + S.demoShiftMin + " мин" : "") +
        " · смена " + SP.fmtClock(shiftStartS()) + "–" + SP.fmtClock(shiftEndS())
      : (S.input ? S.input.nodes.length + " узлов · " + S.input.edges.length + " дорог" : "");
    renderDiagnostics();
    renderTimelines();
    renderDetails();
    renderMap();
    renderLegend();
    renderSheet();
  }

  /* ---------- Инициализация ---------- */

  SP.plan = {
    state: S,
    importInput: function (text, name) { importInputJson(text, name || "input.json"); },
    importPlan: function (text, name) { importPlanJson(text, name || "plan.json"); },
    init: function () {
      $("btnDemoInput").addEventListener("click", function () { loadDemo(false); });
      $("btnDemoPlan").addEventListener("click", function () { loadDemo(true); });
      $("btnBuild").addEventListener("click", buildRoutes);
      $("btnFit").addEventListener("click", function () { SP.app.map.fit(); });
      $("btnZoomIn").addEventListener("click", function () { SP.app.map.zoomBy(1.4); });
      $("btnZoomOut").addEventListener("click", function () { SP.app.map.zoomBy(1 / 1.4); });

      $("fileInput").addEventListener("change", function (e) {
        var f = e.target.files[0];
        if (!f) return;
        showDiag("Чтение входа: " + esc(f.name) + "…", "loading");
        readFile(f, function (err, text) {
          if (err) return showDiag(esc(err.message), "err");
          importInputJson(text, f.name);
        });
        e.target.value = "";
      });
      $("filePlan").addEventListener("change", function (e) {
        var f = e.target.files[0];
        if (!f) return;
        showDiag("Чтение плана: " + esc(f.name) + "…", "loading");
        readFile(f, function (err, text) {
          if (err) return showDiag(esc(err.message), "err");
          importPlanJson(text, f.name);
        });
        e.target.value = "";
      });

        var d = new Date();
      var today = d.getFullYear() + "-" +
        String(d.getMonth() + 1).padStart(2, "0") + "-" + String(d.getDate()).padStart(2, "0");
      $("plShiftDate").value = today;
      $("plShiftDate").addEventListener("change", function () {
        // дата смены единая для обеих вкладок
        var an = $("anShiftDate");
        if (an) an.value = $("plShiftDate").value;
        syncNotes(); // ключ пометок зависит от даты
        renderAll();
      });
      ["plStart", "plEnd"].forEach(function (id) {
        $(id).addEventListener("change", renderAll); // границы демо-смены и сверка с планом
      });
      SP.app.map.onSelect = function (id) {
        var m = id.match(/^seg:(.*):(\d+)$/);
        if (m) selectVehicle(m[1], +m[2]);
      };
      renderAll();
    },
    /* Вызывается при переключении на вкладку и после изменений аналитики. */
    render: renderAll,
    getPlan: function () { return S.plan; },
    getInput: function () { return S.input; },
    /* API для тестов и аналитики. */
    importInput: importInputJson,
    importPlan: importPlanJson,
    displayS: eff,                 // секунды плана -> экранные секунды (сдвиг демо)
    shiftS: function () { return [shiftStartS(), shiftEndS() ]; }
  };
})(window.SP);
