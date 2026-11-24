/* Снегоплан — карта: canvas под базовый граф (81k рёбер без DOM-узлов),
   SVG — только оверлеи (маршруты, валы, подсветка). Пан/зум колесом, подгонка,
   отсечение по экрану (culling), прореживание на дальнем масштабе (LOD),
   предупреждение о большом графе и выбор bbox. Без CDN и сборки;
   координаты — реальные lon/lat WGS84. */
window.SP = window.SP || {};
(function (SP) {
  "use strict";

  var SVGNS = "http://www.w3.org/2000/svg";

  function el(name, attrs, parent) {
    var n = document.createElementNS(SVGNS, name);
    if (attrs) Object.keys(attrs).forEach(function (k) { n.setAttribute(k, attrs[k]); });
    if (parent) parent.appendChild(n);
    return n;
  }

  function nowMs() {
    return (typeof performance !== "undefined" && performance.now) ? performance.now() : Date.now();
  }

  function rafFn() {
    return (typeof requestAnimationFrame === "function") ? requestAnimationFrame : null;
  }

  /* Стили групп рёбер. Порядок отрисовки: необязательные (пунктир) -> p3 -> p2 -> p1.
     Цвета подобраны под контраст >= 3:1 на фоне #fbfaf7 (WCAG 1.4.11). */
  var EDGE_STYLES = [
    { color: "#a9b1bc", width: 1.2, dash: [4, 4] }, // required:false
    { color: "#838e9c", width: 1.2, dash: null },    // приоритет 3
    { color: "#6f7d8d", width: 1.6, dash: null },    // приоритет 2
    { color: "#5b7799", width: 2.2, dash: null }     // приоритет 1
  ];

  function drawGrid(ctx, w, h) {
    ctx.lineWidth = 1;
    ctx.strokeStyle = "#eeeae0";
    ctx.beginPath();
    var x, y;
    for (x = 0; x < w; x += 44) { ctx.moveTo(x + 0.5, 0); ctx.lineTo(x + 0.5, h); }
    for (y = 0; y < h; y += 44) { ctx.moveTo(0, y + 0.5); ctx.lineTo(w, y + 0.5); }
    ctx.stroke();
    ctx.strokeStyle = "#e2dcd0";
    ctx.beginPath();
    for (x = 0; x < w; x += 220) { ctx.moveTo(x + 0.5, 0); ctx.lineTo(x + 0.5, h); }
    for (y = 0; y < h; y += 220) { ctx.moveTo(0, y + 0.5); ctx.lineTo(w, y + 0.5); }
    ctx.stroke();
  }

  function overlaps(r, b) {
    return r.maxx >= b[0] && r.minx <= b[2] && r.maxy >= b[1] && r.miny <= b[3];
  }

  SP.Map = function (svg) {
    this.svg = svg;
    this.lat0 = 53.0;
    this.view = { x: 0, y: 0, k: 1 }; // мировые метры -> экран
    this.items = {};   // id -> {el, geom} — только оверлеи (SVG)
    this.baseNodes = [];
    this.baseEdges = [];
    this.edgeRecs = [];
    this.groups = [[], [], [], []];
    this.bounds = null;
    this.selectedId = null;
    this.onSelect = null;
    this.onStats = null;
    this.bboxLimit = null;
    this.stats = { total: 0, visible: 0, drawn: 0, culled: 0, stride: 1, limited: false, ms: 0 };
    this.canvas = null;
    this.ctx = null;
    this._raf = null;
    this._suspend = false;

    svg.innerHTML = "";
    // Слои SVG: базовый граф ушёл в canvas, здесь остаются оверлеи.
    this.root = el("g", {}, svg);
    this.layBase = el("g", {}, this.root); // оставлен пустым для совместимости
    this.layGeo = el("g", {}, this.root);
    this.layHi = el("g", {}, this.root);
    this.el = this._mountCanvas(svg);

    var self = this, drag = null;
    svg.addEventListener("pointerdown", function (e) {
      drag = { x: e.clientX, y: e.clientY, vx: self.view.x, vy: self.view.y };
      if (svg.setPointerCapture) svg.setPointerCapture(e.pointerId);
      svg.classList.add("grabbing");
    });
    svg.addEventListener("pointermove", function (e) {
      if (!drag) return;
      self.view.x = drag.vx + (e.clientX - drag.x);
      self.view.y = drag.vy + (e.clientY - drag.y);
      self.apply();
    });
    svg.addEventListener("pointerup", function () { drag = null; svg.classList.remove("grabbing"); });
    svg.addEventListener("wheel", function (e) {
      if (e.preventDefault) e.preventDefault();
      var rect = svg.getBoundingClientRect();
      var mx = e.clientX - rect.left, my = e.clientY - rect.top;
      var f = e.deltaY < 0 ? 1.2 : 1 / 1.2;
      var k2 = Math.min(1e7, Math.max(1e-6, self.view.k * f));
      // зум к курсору
      self.view.x = mx - (mx - self.view.x) * (k2 / self.view.k);
      self.view.y = my - (my - self.view.y) * (k2 / self.view.k);
      self.view.k = k2;
      self.apply();
    }, { passive: false });
    svg.addEventListener("click", function (e) {
      var t = e.target;
      if (t && t.__itemId && self.onSelect) self.onSelect(t.__itemId);
    });
    // Клавиатура: карта доступна без мыши (стрелки — сдвиг, +/−, 0 — подогнать).
    svg.addEventListener("keydown", function (e) {
      var k = e.key, step = 64, used = true;
      if (k === "ArrowLeft") self.view.x += step;
      else if (k === "ArrowRight") self.view.x -= step;
      else if (k === "ArrowUp") self.view.y += step;
      else if (k === "ArrowDown") self.view.y -= step;
      else if (k === "+" || k === "=") { self.zoomBy(1.2); return; }
      else if (k === "-" || k === "_") { self.zoomBy(1 / 1.2); return; }
      else if (k === "0") { self.fit(); return; }
      else used = false;
      if (!used) return;
      if (e.preventDefault) e.preventDefault();
      self.apply();
    });
    if (typeof window !== "undefined" && window.addEventListener)
      window.addEventListener("resize", function () { self.fit(); });
  };

  /* canvas под SVG; если DOM оторван (Node-тесты) — остаёмся на SVG без canvas. */
  SP.Map.prototype._mountCanvas = function (svg) {
    var doc = (typeof document !== "undefined") ? document : null;
    if (!doc || typeof doc.createElement !== "function") return svg;
    var parent = svg.parentNode;
    if (!parent) return svg;
    var host = doc.createElement("div");
    host.className = "sp-map";
    if (parent.replaceChild) {
      parent.replaceChild(host, svg);
    } else if (parent.appendChild) {
      if (svg.remove) svg.remove();
      parent.appendChild(host);
    } else {
      return svg;
    }
    host.appendChild(svg);
    var cv = doc.createElement("canvas");
    cv.className = "sp-map-canvas";
    cv.setAttribute("aria-hidden", "true");
    if (typeof cv.getContext === "function") {
      try { this.ctx = cv.getContext("2d"); } catch (e) { this.ctx = null; }
    }
    if (this.ctx) {
      if (host.insertBefore) host.insertBefore(cv, svg);
      else host.appendChild(cv);
      this.canvas = cv;
    }
    return host;
  };

  /* lon/lat -> мировые метры (equirectangular, масштаб верен по обеим осям). */
  SP.Map.prototype.project = function (lon, lat) {
    var R = 6378137;
    return [R * lon * Math.PI / 180 * Math.cos(this.lat0 * Math.PI / 180),
            -R * lat * Math.PI / 180];
  };

  SP.Map.prototype.apply = function () {
    var v = this.view;
    this.root.setAttribute("transform",
      "translate(" + v.x + " " + v.y + ") scale(" + v.k + ")");
    this.scheduleDraw();
  };

  /* Перерисовка базового слоя — не чаще одного кадра (requestAnimationFrame). */
  SP.Map.prototype.scheduleDraw = function () {
    if (this._suspend) return;
    if (this._raf != null) return;
    var self = this;
    var raf = rafFn();
    if (!raf) { this.drawBase(); return; } // Node-шим без rAF: рисуем синхронно
    this._raf = raf(function () { self._raf = null; self.drawBase(); });
  };

  SP.Map.prototype.drawBaseNow = function () {
    if (this._raf != null) {
      if (typeof cancelAnimationFrame === "function") cancelAnimationFrame(this._raf);
      this._raf = null;
    }
    return this.drawBase();
  };

  SP.Map.prototype._emitStats = function () {
    if (!this.onStats) return;
    try { this.onStats(this.stats); } catch (e) { /* статус не должен ломать карту */ }
  };

  /* Базовый граф: рёбра живут в памяти (edgeRecs) и рисуются в canvas.
     Ни одного DOM-узла на ребро — 81k рёбер не вешают вкладку. */
  SP.Map.prototype.setBaseGraph = function (nodes, edges) {
    var self = this;
    this.layBase.innerHTML = "";
    this.baseNodes = nodes || [];
    this.baseEdges = edges || [];
    this.bboxLimit = null;
    var nodeById = {};
    this.baseNodes.forEach(function (n) { nodeById[n.id] = n; });

    var recs = [], groups = [[], [], [], []];
    var minx = 1e18, miny = 1e18, maxx = -1e18, maxy = -1e18;
    var t0 = nowMs();
    for (var i = 0; i < this.baseEdges.length; i++) {
      var e = this.baseEdges[i];
      var a = nodeById[e.from_node], b = nodeById[e.to_node];
      if (!a || !b) continue;
      var pa = this.project(a.lon, a.lat), pb = this.project(b.lon, b.lat);
      if (!isFinite(pa[0]) || !isFinite(pa[1]) || !isFinite(pb[0]) || !isFinite(pb[1])) continue;
      var p = e.priority === 1 ? 1 : e.priority === 2 ? 2 : 3;
      var rec = {
        id: e.id, prio: p, required: e.required !== false,
        x1: pa[0], y1: pa[1], x2: pb[0], y2: pb[1],
        minx: Math.min(pa[0], pb[0]), maxx: Math.max(pa[0], pb[0]),
        miny: Math.min(pa[1], pb[1]), maxy: Math.max(pa[1], pb[1])
      };
      recs.push(rec);
      groups[e.required === false ? 0 : p].push(rec);
      if (rec.minx < minx) minx = rec.minx;
      if (rec.maxx > maxx) maxx = rec.maxx;
      if (rec.miny < miny) miny = rec.miny;
      if (rec.maxy > maxy) maxy = rec.maxy;
    }
    // Узлы задают топологию и границы, даже если рёбер нет.
    this.baseNodes.forEach(function (n) {
      var q = self.project(n.lon, n.lat);
      if (!isFinite(q[0]) || !isFinite(q[1])) return;
      minx = Math.min(minx, q[0]); maxx = Math.max(maxx, q[0]);
      miny = Math.min(miny, q[1]); maxy = Math.max(maxy, q[1]);
    });
    this.edgeRecs = recs;
    this.groups = groups;
    this.bounds = (minx <= maxx) ? [minx, miny, maxx, maxy] : null;
    this._suspend = true;
    try { this.fit(); } finally { this._suspend = false; }
    this.stats = { total: recs.length, visible: 0, drawn: 0, culled: 0, stride: 1,
                   limited: false, ms: Math.round(nowMs() - t0) };
    this.drawBaseNow();
    return this.stats;
  };

  SP.Map.prototype.fit = function () {
    if (!this.bounds) { this.apply(); return; }
    var b = this.bounds, w = this.svg.clientWidth || 600, h = this.svg.clientHeight || 400;
    var pad = 30;
    var kx = (w - 2 * pad) / Math.max(1e-9, b[2] - b[0]);
    var ky = (h - 2 * pad) / Math.max(1e-9, b[3] - b[1]);
    var k = Math.min(kx, ky);
    this.view.k = isFinite(k) && k > 0 ? k : 1;
    this.view.x = (w - (b[2] - b[0]) * this.view.k) / 2 - b[0] * this.view.k;
    this.view.y = (h - (b[3] - b[1]) * this.view.k) / 2 - b[1] * this.view.k;
    this.apply();
  };

  SP.Map.prototype.zoomBy = function (f) {
    var rect = this.svg.getBoundingClientRect();
    var mx = rect.width / 2, my = rect.height / 2;
    var k2 = Math.min(1e7, Math.max(1e-6, this.view.k * f));
    this.view.x = mx - (mx - this.view.x) * (k2 / this.view.k);
    this.view.y = my - (my - this.view.y) * (k2 / this.view.k);
    this.view.k = k2;
    this.apply();
  };

  /* Ограничить отрисовку текущей видимой областью (bbox-выбор для 81k рёбер). */
  SP.Map.prototype.setBboxLimit = function () {
    var v = this.view, w = this.svg.clientWidth || 600, h = this.svg.clientHeight || 400;
    var x0 = (0 - v.x) / v.k, y0 = (0 - v.y) / v.k;
    var x1 = (w - v.x) / v.k, y1 = (h - v.y) / v.k;
    var m = 0.05 * Math.max(Math.abs(x1 - x0), Math.abs(y1 - y0));
    this.bboxLimit = [Math.min(x0, x1) - m, Math.min(y0, y1) - m,
                      Math.max(x0, x1) + m, Math.max(y0, y1) + m];
    this.drawBaseNow();
    return this.bboxLimit;
  };

  SP.Map.prototype.clearBboxLimit = function () {
    this.bboxLimit = null;
    this.drawBaseNow();
    return null;
  };

  /* Отрисовка видимых рёбер: culling по экранному bbox + LOD по масштабу.
     Одна path на группу приоритета — минимум вызовов canvas. */
  SP.Map.prototype.drawBase = function () {
    var t0 = nowMs();
    var total = this.edgeRecs.length;
    var st = {
      total: total, visible: 0, drawn: 0, culled: 0, stride: 1,
      limited: !!this.bboxLimit, ms: 0, warn: total > SP.Map.EDGE_WARN_LIMIT
    };
    this.stats = st;
    var cv = this.canvas, ctx = this.ctx;
    if (!cv || !ctx) { st.ms = Math.round(nowMs() - t0); this._emitStats(); return st; }

    var rect = this.svg.getBoundingClientRect ? this.svg.getBoundingClientRect() : null;
    var w = (rect && rect.width) || this.svg.clientWidth || 600;
    var h = (rect && rect.height) || this.svg.clientHeight || 400;
    var dpr = (typeof window !== "undefined" && window.devicePixelRatio) || 1;
    var pw = Math.max(1, Math.round(w * dpr)), ph = Math.max(1, Math.round(h * dpr));
    if (cv.width !== pw || cv.height !== ph) { cv.width = pw; cv.height = ph; }
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, w, h);
    ctx.fillStyle = "#fbfaf7";
    ctx.fillRect(0, 0, w, h);
    drawGrid(ctx, w, h);
    if (!total) { st.ms = Math.round(nowMs() - t0); this._emitStats(); return st; }

    var v = this.view, k = v.k, ox = v.x, oy = v.y;
    var pad = 24;
    // LOD: на дальнем масштабе прореживаем и отбрасываем субпиксельные рёбра.
    var stride = 1;
    if (total > SP.Map.MAX_DRAW_EDGES) {
      stride = Math.ceil(total / SP.Map.MAX_DRAW_EDGES);
      if (k < 0.02) stride *= 2;
    }
    var minPx = k < 0.02 ? 2 : k < 0.06 ? 1 : 0.5;
    var minPx2 = minPx * minPx;
    st.stride = stride;

    ctx.lineCap = "round";
    ctx.lineJoin = "round";
    for (var g = 0; g < EDGE_STYLES.length; g++) {
      var arr = this.groups[g];
      if (!arr || !arr.length) continue;
      var style = EDGE_STYLES[g];
      var n = 0;
      ctx.beginPath();
      for (var i = 0; i < arr.length; i += stride) {
        var r = arr[i];
        var sx1 = r.minx * k + ox, sx2 = r.maxx * k + ox;
        var sy1 = r.miny * k + oy, sy2 = r.maxy * k + oy;
        if (sx2 < -pad || sx1 > w + pad || sy2 < -pad || sy1 > h + pad) { st.culled++; continue; }
        if (this.bboxLimit && !overlaps(r, this.bboxLimit)) { st.culled++; continue; }
        st.visible++;
        var ex = (r.x2 - r.x1) * k, ey = (r.y2 - r.y1) * k;
        if (ex * ex + ey * ey < minPx2) continue; // LOD: субпиксельное ребро
        ctx.moveTo(r.x1 * k + ox, r.y1 * k + oy);
        ctx.lineTo(r.x2 * k + ox, r.y2 * k + oy);
        st.drawn++;
        n++;
      }
      if (!n) continue;
      ctx.strokeStyle = style.color;
      ctx.lineWidth = style.width;
      if (style.dash && ctx.setLineDash) ctx.setLineDash(style.dash);
      else if (ctx.setLineDash) ctx.setLineDash([]);
      ctx.stroke();
    }
    if (ctx.setLineDash) ctx.setLineDash([]);
    st.ms = Math.round(nowMs() - t0);
    this._emitStats();
    return st;
  };

  /* Добавить геометрию: geom = {type:"LineString",coordinates:[[lon,lat],…]}
     или {type:"Point",coordinates:[lon,lat]} или {type:"Polygon"}. */
  SP.Map.prototype.addItem = function (id, geom, opts) {
    this.removeItem(id);
    var g = el("g", { "class": "item " + (opts && opts.cls || "") }, this.layGeo);
    var self = this, proj = function (c) { return self.project(c[0], c[1]); };
    if (!geom) { this.items[id] = { el: g, opts: opts || {} }; return; }
    var node;
    if (geom.type === "LineString") {
      var pts = geom.coordinates.map(proj);
      node = el("polyline", {
        points: pts.map(function (p) { return p[0] + "," + p[1]; }).join(" "),
        fill: "none"
      }, g);
      node.style.setProperty("fill", "none");
    } else if (geom.type === "MultiLineString") {
      node = el("g", {}, g);
      geom.coordinates.forEach(function (line) {
        var pts = line.map(proj);
        var pl = el("polyline", {
          points: pts.map(function (p) { return p[0] + "," + p[1]; }).join(" "),
          fill: "none"
        }, node);
        pl.style.setProperty("fill", "none");
        pl.__itemId = id;
      });
    } else if (geom.type === "Point") {
      var p = proj(geom.coordinates);
      node = el("circle", {
        cx: p[0], cy: p[1], r: (opts && opts.r) || 6,
        fill: (opts && (opts.fill || opts.stroke)) || "#333333"
      }, g);
    } else if (geom.type === "Polygon") {
      var rings = geom.coordinates.map(function (ring) {
        return ring.map(proj).map(function (p) { return p[0] + "," + p[1]; }).join(" ");
      });
      node = el("polygon", {
        points: rings.join(" "),
        "fill-rule": "evenodd",
        fill: (opts && opts.fill) || "rgba(120,120,120,0.15)"
      }, g);
    } else {
      node = el("g", {}, g);
    }
    // Стили — через setProperty (kebab-case): camelCase-назначение ломает
    // stroke-dasharray/stroke-width, из-за чего пунктир молча не рисовался.
    var st = {};
    if (opts && opts.stroke) st.stroke = opts.stroke;
    if (opts && opts.fill) st.fill = opts.fill;
    if (opts && opts.width) st["stroke-width"] = opts.width;
    if (opts && opts.dash) st["stroke-dasharray"] = opts.dash;
    if (opts && opts.opacity) st.opacity = String(opts.opacity);
    Object.keys(st).forEach(function (k) {
      g.setAttribute("data-" + k, st[k]);
      g.style.setProperty(k, st[k]);
    });
    node.__itemId = id;
    this.items[id] = { el: g, geom: geom, opts: opts || {} };
    return g;
  };

  SP.Map.prototype.removeItem = function (id) {
    if (this.items[id]) { this.items[id].el.remove(); delete this.items[id]; }
  };

  SP.Map.prototype.clearItems = function () {
    var self = this;
    Object.keys(this.items).forEach(function (id) { self.removeItem(id); });
  };

  /* Подсветка одного элемента: остальные приглушаются. */
  SP.Map.prototype.highlight = function (id) {
    this.selectedId = id;
    var self = this;
    Object.keys(this.items).forEach(function (k) {
      var it = self.items[k];
      var dim = id && k !== id;
      it.el.style.opacity = dim ? 0.15 : ((it.opts && it.opts.opacity) || 1);
      it.el.classList.toggle("selected", k === id);
    });
    if (id && this.items[id]) this.items[id].el.parentNode.appendChild(this.items[id].el);
  };

  /* Порог предупреждения и бюджет отрисовки (WEB-05). */
  SP.Map.EDGE_WARN_LIMIT = 20000;
  SP.Map.MAX_DRAW_EDGES = 12000;
})(window.SP);
