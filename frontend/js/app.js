/* Снегоплан — точка входа: общая карта для обеих вкладок, переключение вкладок,
   статус backend, предупреждение о большом графе (WEB-05). */
window.SP = window.SP || {};
(function (SP) {
  "use strict";
  var TABS = ["plan", "analytics"];

  function setApiStatus(text, cls) {
    var el = document.getElementById("apiStatus");
    if (!el) return;
    el.textContent = text;
    el.className = "muted " + (cls || "");
  }

  function $(id) { return document.getElementById(id); }

  /* Вкладки — ARIA tabs: aria-selected, aria-controls, стрелки/Home/End. */
  function syncTabs(name) {
    document.querySelectorAll(".tab-btn").forEach(function (b) {
      var on = b.getAttribute("data-tab") === name;
      b.classList.toggle("active", on);
      b.setAttribute("aria-selected", on ? "true" : "false");
      b.setAttribute("tabindex", on ? "0" : "-1");
    });
    document.querySelectorAll(".tab-page").forEach(function (p) {
      p.classList.toggle("active", p.id === "tab-" + name);
    });
  }

  function onTabKeys(e) {
    var key = e.key;
    if (key !== "ArrowLeft" && key !== "ArrowRight" && key !== "Home" && key !== "End") return;
    e.preventDefault();
    var i = TABS.indexOf(SP.app.tab);
    if (key === "ArrowLeft") i = (i + TABS.length - 1) % TABS.length;
    else if (key === "ArrowRight") i = (i + 1) % TABS.length;
    else if (key === "Home") i = 0;
    else i = TABS.length - 1;
    SP.app.switchTab(TABS[i]);
    var next = $("tabBtn-" + TABS[i]);
    if (next && next.focus) next.focus();
  }

  /* WEB-05: большой граф — предупреждение и выбор bbox, без блокировки UI. */
  function noteGraph(stats) {
    var box = $("graphNote"), txt = $("graphNoteText");
    var bLimit = $("btnBboxLimit"), bReset = $("btnBboxReset");
    if (!box) return;
    var limit = (SP.Map && SP.Map.EDGE_WARN_LIMIT) || 20000;
    if (!stats || !stats.total || stats.total <= limit) {
      box.hidden = true;
      if (txt) txt.textContent = "";
      if (bLimit) bLimit.hidden = true;
      if (bReset) bReset.hidden = true;
      return;
    }
    var parts = ["Граф: " + SP.fmtNum(stats.total, 0) + " рёбер."];
    if (stats.limited) {
      parts.push("Показана только выбранная область: видимых " + SP.fmtNum(stats.visible, 0) + ".");
    } else {
      parts.push("Базовый слой — canvas с отсечением по экрану; на дальнем масштабе рёбра прореживаются.");
    }
    if (stats.stride > 1) parts.push("Прореживание ×" + stats.stride + ".");
    parts.push("Отрисовано " + SP.fmtNum(stats.drawn, 0) + ".");
    box.hidden = false;
    if (txt) txt.textContent = parts.join(" ");
    if (bLimit) bLimit.hidden = !!stats.limited;
    if (bReset) bReset.hidden = !stats.limited;
  }

  SP.app = {
    map: null,
    tab: "plan",
    setApiStatus: setApiStatus,
    noteGraph: noteGraph,
    switchTab: function (name) {
      SP.app.tab = name;
      syncTabs(name);
      // одна общая карта для обеих вкладок: переносим контейнер (canvas + svg)
      var slot = $("mapSlot-" + name);
      var node = SP.app.map && (SP.app.map.el || SP.app.map.svg);
      if (slot && node && node.parentNode !== slot) slot.appendChild(node);
      if (name === "plan") SP.plan.render();
      else SP.analytics.render();
    },
    init: function () {
      SP.app.map = new SP.Map($("map"));
      SP.app.map.onStats = noteGraph;
      document.querySelectorAll(".tab-btn").forEach(function (b) {
        b.addEventListener("click", function () { SP.app.switchTab(b.getAttribute("data-tab")); });
      });
      var tablist = document.querySelector ? document.querySelector(".tabs") : null;
      if (tablist && tablist.addEventListener) tablist.addEventListener("keydown", onTabKeys);
      var bLimit = $("btnBboxLimit"), bReset = $("btnBboxReset");
      if (bLimit && bLimit.addEventListener) bLimit.addEventListener("click", function () {
        SP.app.map.setBboxLimit();
        noteGraph(SP.app.map.stats);
      });
      if (bReset && bReset.addEventListener) bReset.addEventListener("click", function () {
        SP.app.map.clearBboxLimit();
        noteGraph(SP.app.map.stats);
      });
      SP.plan.init();
      SP.analytics.init();
      SP.app.switchTab("plan");
      if (SP.api) {
        SP.api.health().then(function (info) {
          setApiStatus("backend: online · " + info.default_engine, "api-ok");
        }).catch(function () {
          setApiStatus("backend: offline · запустите python backend/api/server.py", "api-warn");
        });
      }
    }
  };
  document.addEventListener("DOMContentLoaded", SP.app.init);
})(window.SP);
