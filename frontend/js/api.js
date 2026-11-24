/* Снегоплан — клиент HTTP API backend'а.
   Работает только по http(s); при открытии через file:// остаётся offline
   (интерфейс продолжает работать как статический просмотрщик). */
window.SP = window.SP || {};
(function (SP) {
  "use strict";

  var state = {
    online: false,
    info: null,
    lastError: null
  };

  // Без таймаута зависший backend (HGS, разбор 50 МБ графа) навсегда оставлял
  // «Расчёт плана на сервере…» без выхода и без отмены.
  var TIMEOUT_MS = 180000;

  function hasFetch() {
    return typeof window.fetch === "function";
  }

  function request(path, options) {
    if (!hasFetch()) {
      return Promise.reject(new Error("fetch недоступен (открыто через file://)"));
    }
    var opts = options || {};
    var controller = null;
    var timer = null;
    if (typeof window.AbortController === "function") {
      controller = new window.AbortController();
      opts.signal = controller.signal;
      timer = window.setTimeout(function () { controller.abort(); }, TIMEOUT_MS);
    }
    function done() {
      if (timer !== null) { window.clearTimeout(timer); timer = null; }
    }
    return window.fetch(path, opts).then(function (response) {
      return response.text().then(function (text) {
        var data = null;
        if (text) {
          try { data = JSON.parse(text); }
          catch (e) { throw new Error("backend вернул не JSON"); }
        }
        if (!response.ok || (data && data.ok === false)) {
          var err = data && data.error;
          var msg = (err && (err.message || err)) || ("HTTP " + response.status);
          throw new Error(msg);
        }
        return data;
      });
    }).then(function (data) {
      done();
      return data;
    }, function (e) {
      done();
      if (e && e.name === "AbortError") {
        throw new Error("backend не ответил за " + Math.round(TIMEOUT_MS / 1000) + " с");
      }
      throw e;
    });
  }

  function postJson(path, payload) {
    return request(path, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload)
    });
  }

  SP.api = {
    state: state,
    health: function () {
      return request("/api/health").then(function (data) {
        state.online = true;
        state.info = data;
        state.lastError = null;
        return data;
      }).catch(function (e) {
        state.online = false;
        state.lastError = e.message;
        throw e;
      });
    },
    maps: function () { return request("/api/maps"); },
    examples: function () { return request("/api/examples"); },
    plan: function (input, options) {
      var payload = { input: input };
      if (options && options.engine) payload.engine = options.engine;
      if (options && options.options) payload.options = options.options;
      return postJson("/api/plan", payload);
    },
    adaptCity: function (graph, scenario, snowCm) {
      var payload = { graph: graph, scenario: scenario };
      if (snowCm !== undefined && snowCm !== null) payload.snow_cm = snowCm;
      return postJson("/api/city/adapt", payload);
    }
  };
})(window.SP);
