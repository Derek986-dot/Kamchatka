/* Снегоплан — самодельная SVG-карта: пан/зум колесом, подгонка, слои, легенда.
   Без CDN и сборки; координаты — реальные lon/lat WGS84. */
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

  SP.Map = function (svg) {
    this.svg = svg;
    this.lat0 = 53.0;
    this.view = { x: 0, y: 0, k: 1 }; // мировые метры -> экран
    this.items = {};   // id -> {el, geom}
    this.baseNodes = [];
    this.baseEdges = [];
    this.bounds = null;
    this.selectedId = null;
    this.onSelect = null;

    svg.innerHTML = "";
    // светлый фон и контрастная сетка (паттерны, без внешних подложек)
    var defs = el("defs", {}, svg);
    var patMinor = el("pattern", { id: "spGridMinor", width: 44, height: 44, patternUnits: "userSpaceOnUse" }, defs);
    el("path", { d: "M44 0H0V44", fill: "none", stroke: "#e9e5dc", "stroke-width": 1 }, patMinor);
    var patMajor = el("pattern", { id: "spGridMajor", width: 220, height: 220, patternUnits: "userSpaceOnUse" }, defs);
    el("path", { d: "M220 0H0V220", fill: "none", stroke: "#dcd7cb", "stroke-width": 1 }, patMajor);
    el("rect", { x: 0, y: 0, width: "100%", height: "100%", fill: "#fbfaf7" }, svg);
    el("rect", { x: 0, y: 0, width: "100%", height: "100%", fill: "url(#spGridMinor)" }, svg);
    el("rect", { x: 0, y: 0, width: "100%", height: "100%", fill: "url(#spGridMajor)" }, svg);
    this.root = el("g", {}, svg);
    this.layBase = el("g", {}, this.root);
    this.layGeo = el("g", {}, this.root);
    this.layHi = el("g", {}, this.root);

    var self = this, drag = null;
    svg.addEventListener("pointerdown", function (e) {
      drag = { x: e.clientX, y: e.clientY, vx: self.view.x, vy: self.view.y };
      svg.setPointerCapture(e.pointerId);
      svg.classList.add("grabbing");
    });
    svg.addEventListener("pointermove", function (e) {
      if (!drag) return;
      self.view.x = drag.vx + (e.clientX - drag.x) / self.view.k;
      self.view.y = drag.vy + (e.clientY - drag.y) / self.view.k;
      self.apply();
    });
    svg.addEventListener("pointerup", function () { drag = null; svg.classList.remove("grabbing"); });
    svg.addEventListener("wheel", function (e) {
      e.preventDefault();
      var rect = svg.getBoundingClientRect();
      var mx = e.clientX - rect.left, my = e.clientY - rect.top;
      var f = e.deltaY < 0 ? 1.2 : 1 / 1.2;
      var k2 = Math.min(1e7, Math.max(1e-3, self.view.k * f));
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
    window.addEventListener("resize", function () { self.fit(); });
  };

  /* lon/lat -> мировые метры (эquirectangular, масштаб верен по обеим осям). */
  SP.Map.prototype.project = function (lon, lat) {
    var R = 6378137;
    return [R * lon * Math.PI / 180 * Math.cos(this.lat0 * Math.PI / 180),
            -R * lat * Math.PI / 180];
  };

  SP.Map.prototype.apply = function () {
    var v = this.view;
    this.root.setAttribute("transform",
      "translate(" + v.x + " " + v.y + ") scale(" + v.k + ")");
  };

  SP.Map.prototype.setBaseGraph = function (nodes, edges) {
    this.layBase.innerHTML = "";
    this.baseNodes = nodes || [];
    this.baseEdges = edges || [];
    var nodeById = {};
    this.baseNodes.forEach(function (n) { nodeById[n.id] = n; });
    var self = this, minx = 1e18, miny = 1e18, maxx = -1e18, maxy = -1e18;
    this.baseEdges.forEach(function (e) {
      var a = nodeById[e.from_node], b = nodeById[e.to_node];
      if (!a || !b) return;
      var pa = self.project(a.lon, a.lat), pb = self.project(b.lon, b.lat);
      minx = Math.min(minx, pa[0], pb[0]); maxx = Math.max(maxx, pa[0], pb[0]);
      miny = Math.min(miny, pa[1], pb[1]); maxy = Math.max(maxy, pa[1], pb[1]);
      var cls = "edge p" + (e.priority || 3) + (e.required === false ? " noreq" : "");
      var ln = el("line", { x1: pa[0], y1: pa[1], x2: pb[0], y2: pb[1], "class": cls }, self.layBase);
      ln.__itemId = "edge:" + e.id;
    });
    // Nodes define graph topology and bounds. A circle for every node looks
    // like dense speckle at city scale and hides the route lines.
    this.baseNodes.forEach(function (n) {
      var p = self.project(n.lon, n.lat);
      minx = Math.min(minx, p[0]); maxx = Math.max(maxx, p[0]);
      miny = Math.min(miny, p[1]); maxy = Math.max(maxy, p[1]);
    });
    this.bounds = (minx <= maxx) ? [minx, miny, maxx, maxy] : null;
    this.fit();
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
    var k2 = Math.min(1e7, Math.max(1e-3, this.view.k * f));
    this.view.x = mx - (mx - this.view.x) * (k2 / this.view.k);
    this.view.y = my - (my - this.view.y) * (k2 / this.view.k);
    this.view.k = k2;
    this.apply();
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
})(window.SP);
