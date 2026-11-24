#!/usr/bin/env node
/*
 * Browser smoke scenarios for the Snegoplan SPA.
 *
 * Requires the backend (http://127.0.0.1:8080) and Vite (http://127.0.0.1:5173)
 * to be running. The script starts a headless Chromium/Edge with the DevTools
 * protocol, drives the real UI and asserts on what is rendered.
 *
 *   node tests/e2e/browser_scenarios.cjs
 *   BROWSER_BIN="C:\...\msedge.exe" APP_URL=http://127.0.0.1:5173 node tests/e2e/browser_scenarios.cjs
 */
const http = require("http");
const net = require("net");
const os = require("os");
const path = require("path");
const fs = require("fs");
const { spawn } = require("child_process");

const APP_URL = process.env.APP_URL || "http://127.0.0.1:5173/";
const BROWSER_CANDIDATES = [
  process.env.BROWSER_BIN,
  "C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe",
  "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe",
  "/usr/bin/google-chrome",
  "/usr/bin/chromium",
  "/usr/bin/chromium-browser",
].filter(Boolean);

function findBrowser() {
  for (const candidate of BROWSER_CANDIDATES) {
    if (fs.existsSync(candidate)) return candidate;
  }
  throw new Error("browser not found; set BROWSER_BIN");
}

function freePort() {
  return new Promise((resolve, reject) => {
    const server = net.createServer();
    server.on("error", reject);
    server.listen(0, "127.0.0.1", () => {
      const port = server.address().port;
      server.close(() => resolve(port));
    });
  });
}

function getJson(url) {
  return new Promise((resolve, reject) => {
    http.get(url, (response) => {
      let body = "";
      response.on("data", (chunk) => (body += chunk));
      response.on("end", () => {
        try {
          resolve(JSON.parse(body));
        } catch (error) {
          reject(error);
        }
      });
    }).on("error", reject);
  });
}

async function waitForPage(port, timeoutMs = 45000) {
  // На холодном CI-раннере headless-Chrome стартует 20-30 с: 15 с не хватало,
  // прогон падал с «page did not open» до первой проверки. Берём любой
  // page-target — навигацию всё равно задаём через Page.navigate.
  const deadline = Date.now() + timeoutMs;
  let seen = [];
  while (Date.now() < deadline) {
    try {
      const pages = await getJson(`http://127.0.0.1:${port}/json`);
      seen = pages.map((item) => `${item.type}:${item.url}`);
      const page = pages.find((item) => item.type === "page");
      if (page) return page;
    } catch {
      // browser is still starting
    }
    await sleep(250);
  }
  throw new Error(`page did not open (targets: ${seen.join(", ") || "none"})`);
}

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

class Cdp {
  constructor(url) {
    this.ws = new WebSocket(url);
    this.id = 0;
    this.pending = new Map();
    this.errors = [];
    this.ws.onmessage = (event) => {
      const message = JSON.parse(event.data);
      if (message.id && this.pending.has(message.id)) {
        this.pending.get(message.id)(message);
        this.pending.delete(message.id);
      } else if (message.method === "Runtime.exceptionThrown") {
        this.errors.push("exception: " + (message.params.exceptionDetails.text || "?"));
      } else if (message.method === "Runtime.consoleAPICalled" && message.params.type === "error") {
        this.errors.push(
          "console: " +
            message.params.args.map((arg) => arg.value || arg.description || "").join(" "),
        );
      }
    };
  }

  open() {
    return new Promise((resolve) => (this.ws.onopen = resolve));
  }

  send(method, params = {}) {
    return new Promise((resolve) => {
      const id = ++this.id;
      this.pending.set(id, resolve);
      this.ws.send(JSON.stringify({ id, method, params }));
    });
  }

  async eval(expression) {
    const response = await this.send("Runtime.evaluate", {
      expression,
      returnByValue: true,
      awaitPromise: true,
    });
    return response.result?.result?.value;
  }

  close() {
    this.ws.close();
  }
}

const SET_INPUT = (selector, index, value) => `(() => {
  const el = document.querySelectorAll(${JSON.stringify(selector)})[${index}];
  if (!el) return false;
  const setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value").set;
  setter.call(el, ${JSON.stringify(String(value))});
  el.dispatchEvent(new Event("input", { bubbles: true }));
  return el.value;
})()`;

const SET_SELECT = (value) => `(() => {
  const el = document.querySelector(".panel-content select");
  if (!el) return false;
  el.value = ${JSON.stringify(value)};
  el.dispatchEvent(new Event("change", { bubbles: true }));
  return el.value;
})()`;

const CLICK_BUILD = `(() => {
  const button = [...document.querySelectorAll(".panel-content button")]
    .find((item) => item.textContent.includes("Спроектировать"));
  if (!button) return false;
  button.click();
  return true;
})()`;

const STATE = `(() => {
  const map = window.__snegoplanMap;
  // Слой может появиться позже первого кадра: без проверки getLayer запрос
  // писал в консоль "layer does not exist" и ломал проверку «нет ошибок».
  const count = (layer) => {
    try {
      if (!map.getLayer(layer)) return -1;
      return map.queryRenderedFeatures({ layers: [layer] }).length;
    } catch { return -1; }
  };
  const hints = [...document.querySelectorAll(".panel-content .hint")].map((el) => el.textContent || "");
  return JSON.stringify({
    rows: document.querySelectorAll(".timeline-row").length,
    routes: count("routes-line"),
    loadPoints: count("load-points"),
    message: document.querySelector(".panel-message")?.textContent || "",
    messageClass: document.querySelector(".panel-message")?.className || "",
    clock: document.querySelector(".playback-clock")?.textContent || "",
    contractors: document.querySelector(".panel-content select")?.options.length || 0,
    playDisabled: document.querySelector(".playback .play")?.disabled,
    basemap: Boolean(document.querySelector(".basemap-toggle")),
    shiftStartEnabled: document.querySelector(".panel-content input[type=datetime-local]")
      ? !document.querySelector(".panel-content input[type=datetime-local]").disabled
      : false,
    districtHint: hints.find((text) => text.includes("Район")) || "",
  });
})()`;

(async () => {
  const browser = findBrowser();
  const port = await freePort();
  const profile = fs.mkdtempSync(path.join(os.tmpdir(), "snegoplan-e2e-"));
  const child = spawn(
    browser,
    [
      "--headless",
      "--disable-gpu",
      "--no-sandbox",
      "--enable-unsafe-swiftshader",
      // CI: без этих флагов холодный старт тянется и падает на /dev/shm.
      "--disable-dev-shm-usage",
      "--no-first-run",
      "--no-default-browser-check",
      "--disable-extensions",
      "--disable-background-networking",
      `--remote-debugging-port=${port}`,
      `--user-data-dir=${profile}`,
      "--window-size=1440,900",
      APP_URL,
    ],
    { stdio: "ignore" },
  );

  const failures = [];
  const results = [];
  const check = (name, condition, info = "") => {
    results.push({ name, ok: Boolean(condition), info });
    if (!condition) failures.push(`${name}${info ? " :: " + info : ""}`);
  };

  let cdp;
  try {
    const page = await waitForPage(port);
    cdp = new Cdp(page.webSocketDebuggerUrl);
    await cdp.open();
    await cdp.send("Runtime.enable");
    await cdp.send("Page.enable");
    // Навигацию задаём сами: если браузер успел открыть about:blank или
    // страницу ошибки, target-URL не совпадает с APP_URL и прогон зависал.
    await cdp.send("Page.navigate", { url: APP_URL });

    const state = async () => JSON.parse(await cdp.eval(STATE));
    // Ждём состояние, а не фиксированные 3.5 с: на медленной машине расчёт
    // занимает больше, и проверки уезжали на шаг назад (0 машин, чужое сообщение).
    const waitForState = async (predicate, timeoutMs = 60000) => {
      const deadline = Date.now() + timeoutMs;
      let last = await state();
      while (Date.now() < deadline) {
        if (predicate(last)) return last;
        await sleep(200);
        last = await state();
      }
      return last;
    };
    const waitForMap = async () => {
      // После явной Page.navigate приложение грузится заново: 15 с хватало не
      // всегда (тяжёлый бандл + холодный раннер).
      const deadline = Date.now() + 40000;
      while (Date.now() < deadline) {
        if (await cdp.eval("Boolean(window.__snegoplanMap)")) return true;
        await sleep(200);
      }
      return false;
    };
    // Слой маршрутов создаётся в обработчике map.on("load"): до него count()
    // возвращает -1, и проверка «стартуем без маршрутов» падала на тайминге.
    const waitForLayer = async (layer, timeoutMs = 20000) => {
      const deadline = Date.now() + timeoutMs;
      while (Date.now() < deadline) {
        if (await cdp.eval(
          `Boolean(window.__snegoplanMap && window.__snegoplanMap.getLayer(${JSON.stringify(layer)}))`,
        )) return true;
        await sleep(200);
      }
      return false;
    };

    check("map booted", await waitForMap());
    check("routes layer ready", await waitForLayer("routes-line"));
    await sleep(800);

    let current = await state();
    check("starts without routes", current.rows === 0 && current.routes === 0,
      JSON.stringify(current));
    check("playback disabled before build", current.playDisabled === true);
    check("contractors loaded", current.contractors === 3, String(current.contractors));
    check("basemap toggle rendered", current.basemap === true);
    check("shift-start field is editable", current.shiftStartEnabled === true);

    await cdp.eval(CLICK_BUILD);
    const mup = await waitForState(
      (s) => s.rows === 11 && s.routes > 0 && s.message.includes("Снег 8 см"));
    check("MUP build: 11 vehicles", mup.rows === 11, String(mup.rows));
    check("MUP build: routes rendered", mup.routes > 0, String(mup.routes));
    check("MUP message is ok", mup.message.includes("Снег 8 см") && mup.messageClass.includes("ok"),
      mup.message);
    check("MUP message carries the shift start", mup.message.includes("смена"), mup.message);

    await cdp.eval(SET_INPUT(".bbox-grid input", 0, "159.0"));
    await sleep(150);
    await cdp.eval(CLICK_BUILD);
    const bad = await waitForState(
      (s) => s.messageClass.includes("err") && s.message.includes("Проверьте"), 10000);
    check("invalid bbox shows an error", bad.message.includes("Проверьте")
      && bad.messageClass.includes("err"), bad.message);

    await cdp.eval(SET_SELECT("dorservice"));
    await sleep(300);
    const hint = (await state()).districtHint;
    check("contractor hint updates", hint.includes("Камчатка-Дорсервис"), hint);
    await cdp.eval(CLICK_BUILD);
    const north = await waitForState((s) => s.rows === 9);
    check("Dorservice: 9 vehicles", north.rows === 9, String(north.rows));

    await cdp.eval(SET_SELECT("snegov"));
    await sleep(300);
    await cdp.eval(CLICK_BUILD);
    const west = await waitForState((s) => s.rows === 6);
    check("Snegov: 6 vehicles", west.rows === 6, String(west.rows));

    await cdp.eval(SET_SELECT("mup"));
    await sleep(300);
    await cdp.eval(SET_INPUT(".panel-content input[type=number]", 0, "60"));
    await sleep(150);
    await cdp.eval(CLICK_BUILD);
    const heavy = await waitForState(
      (s) => s.rows === 11 && s.routes > 0 && s.message.includes("Снег 60 см"));
    check("heavy snow (60 cm) still builds", heavy.rows === 11 && heavy.routes > 0,
      JSON.stringify({ rows: heavy.rows, routes: heavy.routes }));
    check("heavy snow message", heavy.message.includes("Снег 60 см"), heavy.message);
    check("heavy snow adds segments", heavy.routes > mup.routes,
      `${mup.routes} -> ${heavy.routes}`);

    const beforePlay = (await state()).clock;
    await cdp.eval('document.querySelector(".playback .play")?.click()');
    const playing = await waitForState((s) => s.clock !== beforePlay, 10000);
    await cdp.eval('document.querySelector(".playback .play")?.click()');
    check("playback advances the clock", playing.clock !== beforePlay,
      `${beforePlay} -> ${playing.clock}`);

    const errors = cdp.errors.filter((line) => !line.includes("favicon"));
    check("no browser console errors", errors.length === 0, errors.join(" | "));
  } catch (error) {
    failures.push("fatal: " + error.message);
  } finally {
    cdp?.close();
    child.kill("SIGKILL");
    await sleep(300);
    fs.rmSync(profile, { recursive: true, force: true });
  }

  for (const result of results) {
    console.log(`${result.ok ? "PASS" : "FAIL"}  ${result.name}${result.info ? "  (" + result.info + ")" : ""}`);
  }
  console.log(`\n${results.filter((r) => r.ok).length}/${results.length} checks passed`);
  if (failures.length) {
    console.error("\nfailures:\n  - " + failures.join("\n  - "));
    process.exit(1);
  }
})();
