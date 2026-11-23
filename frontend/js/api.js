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

  function hasFetch() {
    return typeof window.fetch === "function";
  }

  function request(path, options) {
    if (!hasFetch()) {
      return Promise.reject(new Error("fetch недоступен (открыто через file://)"));
    }
    return window.fetch(path, options || {}).then(function (response) {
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
