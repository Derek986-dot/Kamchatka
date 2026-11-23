/* Проверка frontend/js/api.js без браузера: контракт запросов и offline. */
"use strict";
const fs = require("fs");
const path = require("path");
const vm = require("vm");

let failures = 0;
function ok(cond, name) {
  if (cond) console.log("  ok  " + name);
  else { failures++; console.error("FAIL  " + name); }
}

const source = fs.readFileSync(path.join(__dirname, "..", "js", "api.js"), "utf8");

function makeApi(fetchImpl) {
  const calls = [];
  const ctx = { console: console, Promise: Promise, JSON: JSON, String: String,
                Error: Error, window: {} };
  ctx.window.fetch = fetchImpl ? fetchImpl(calls) : undefined;
  vm.createContext(ctx);
  vm.runInContext(source, ctx, { filename: "api.js" });
  return { api: ctx.window.SP.api, calls: calls };
}

function jsonResponse(payload) {
  return Promise.resolve({
    ok: true, status: 200,
    text: function () { return Promise.resolve(JSON.stringify(payload)); }
  });
}

(async function () {
  const online = makeApi(function (calls) {
    return function (url, opts) {
      calls.push({ url: url, opts: opts || {} });
      if (url === "/api/health") return jsonResponse({ status: "ok", default_engine: "swgi" });
      if (url === "/api/plan") return jsonResponse({ ok: true, engine: "swgi", plan: {}, metrics: {} });
      return jsonResponse({ ok: true });
    };
  });
  const health = await online.api.health();
  ok(health.status === "ok" && online.api.state.online === true, "health: online");

  const result = await online.api.plan({ meta: { name: "x" } }, { engine: "swgi" });
  ok(result.ok === true && result.engine === "swgi", "plan: ответ разобран");
  const post = online.calls.filter(function (c) { return c.url === "/api/plan"; })[0];
  ok(post && post.opts.method === "POST", "plan: POST");
  const body = JSON.parse(post.opts.body);
  ok(body.input && body.input.meta.name === "x" && body.engine === "swgi",
     "plan: тело содержит input и engine");

  const offline = makeApi(null);
  let rejected = false;
  try { await offline.api.health(); } catch (e) { rejected = true; }
  ok(rejected && offline.api.state.online === false, "offline: health отклонён");

  if (failures) process.exit(1);
  console.log("api-smoke: ВСЕ ПРОВЕРКИ ПРОЙДЕНЫ");
}());
