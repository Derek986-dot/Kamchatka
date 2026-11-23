/* Снегоплан — точка входа: общая карта для обеих вкладок, переключение вкладок. */
window.SP = window.SP || {};
(function (SP) {
  "use strict";
  function setApiStatus(text, cls) {
    var el = document.getElementById("apiStatus");
    if (!el) return;
    el.textContent = text;
    el.className = "muted " + (cls || "");
  }

  SP.app = {
    map: null,
    tab: "plan",
    setApiStatus: setApiStatus,
    switchTab: function (name) {
      SP.app.tab = name;
      document.querySelectorAll(".tab-btn").forEach(function (b) {
        b.classList.toggle("active", b.getAttribute("data-tab") === name);
      });
      document.querySelectorAll(".tab-page").forEach(function (p) {
        p.classList.toggle("active", p.id === "tab-" + name);
      });
      // одна общая карта для обеих вкладок: переносим SVG в активную вкладку
      var slot = document.getElementById("mapSlot-" + name);
      if (slot && SP.app.map && SP.app.map.svg.parentNode !== slot)
        slot.appendChild(SP.app.map.svg);
      if (name === "plan") SP.plan.render();
      else SP.analytics.render();
    },
    init: function () {
      SP.app.map = new SP.Map(document.getElementById("map"));
      document.querySelectorAll(".tab-btn").forEach(function (b) {
        b.addEventListener("click", function () { SP.app.switchTab(b.getAttribute("data-tab")); });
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
