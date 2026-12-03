#!/usr/bin/env node
/*
 * Browser smoke scenarios for the Snegoplan React SPA (web/).
 *
 * The script is self-contained: unless APP_URL is provided it picks a free
 * port, starts `python -m shiftplan.cli serve --port <port>` and waits for
 * /api/health. Then it launches a headless Chromium/Edge, drives the real UI
 * over the DevTools Protocol and asserts on what is rendered.
 *
 *   node tests/e2e/browser_scenarios.cjs
 *   APP_URL=http://127.0.0.1:5173/ node tests/e2e/browser_scenarios.cjs
 *   BROWSER_BIN="C:\...\msedge.exe" node tests/e2e/browser_scenarios.cjs
 *
 * Exit code is 1 if the browser is missing, the server does not come up or
 * any check fails.
 */
const http = require("http");
const net = require("net");
const os = require("os");
const path = require("path");
const fs = require("fs");
const { spawn } = require("child_process");

const REPO_ROOT = path.resolve(__dirname, "..", "..");
const APP_URL = process.env.APP_URL || null;

const BROWSER_CANDIDATES = [
  process.env.BROWSER_BIN,
  "C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe",
  "C:\\Program Files\\Microsoft\\Edge\\Application\\msedge.exe",
  "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe",
  "C:\\Program Files (x86)\\Google\\Chrome\\Application\\chrome.exe",
  "/usr/bin/google-chrome",
  "/usr/bin/google-chrome-stable",
  "/usr/bin/chromium",
  "/usr/bin/chromium-browser",
].filter(Boolean);

const PYTHON_CANDIDATES = [
  path.join(REPO_ROOT, ".venv", "Scripts", "python.exe"),
  path.join(REPO_ROOT, ".venv", "bin", "python"),
];

const BUILD_TIMEOUT_MS = 120_000;
const STARTUP_TIMEOUT_MS = 60_000;

function findBrowser() {
  for (const candidate of BROWSER_CANDIDATES) {
    if (fs.existsSync(candidate)) return candidate;
  }
  console.error(
    [
      "FAIL  browser not found",
      "",
      "Install Microsoft Edge or Google Chrome, or point to the binary via BROWSER_BIN:",
      '  BROWSER_BIN="C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe" node tests/e2e/browser_scenarios.cjs',
      "",
      "Checked:",
      ...BROWSER_CANDIDATES.map((item) => "  - " + item),
    ].join("\n"),
  );
  process.exit(1);
}

function findPython() {
  for (const candidate of PYTHON_CANDIDATES) {
    if (fs.existsSync(candidate)) return candidate;
  }
  return "python";
}

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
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

function httpGet(url, timeoutMs = 3000) {
  return new Promise((resolve, reject) => {
    const request = http.get(url, (response) => {
      let body = "";
      response.setEncoding("utf8");
      response.on("data", (chunk) => (body += chunk));
      response.on("end", () => resolve({ status: response.statusCode, body }));
    });
    request.on("error", reject);
    request.setTimeout(timeoutMs, () => request.destroy(new Error("timeout")));
  });
}

async function httpGetJson(url, timeoutMs = 3000) {
  const { status, body } = await httpGet(url, timeoutMs);
  let json = null;
  try {
    json = JSON.parse(body);
  } catch {
    // Non-JSON body is reported as null and handled by the caller.
  }
  return { status, json };
}

function baseUrlOf(url) {
  const parsed = new URL(url);
  return parsed.origin;
}

async function startServer() {
  const port = await freePort();
  const python = findPython();
  const child = spawn(python, ["-m", "shiftplan.cli", "serve", "--port", String(port)], {
    cwd: REPO_ROOT,
    stdio: "ignore",
    env: { ...process.env, PYTHONUNBUFFERED: "1" },
  });
  let exited = null;
  child.on("exit", (code, signal) => {
    exited = { code, signal };
  });
  const baseUrl = `http://127.0.0.1:${port}`;

  const deadline = Date.now() + STARTUP_TIMEOUT_MS;
  let lastError = "no response";
  while (Date.now() < deadline) {
    if (exited) {
      throw new Error(
        `server process exited during startup (code=${exited.code}, signal=${exited.signal}); ` +
          `command: ${python} -m shiftplan.cli serve --port ${port}`,
      );
    }
    try {
      const { status, json } = await httpGetJson(`${baseUrl}/api/health`, 1500);
      if (status === 200 && json) {
        return {
          baseUrl,
          stop: () => {
            try {
              child.kill("SIGKILL");
            } catch {
              // already gone
            }
          },
        };
      }
      lastError = `HTTP ${status}`;
    } catch (error) {
      lastError = error.message;
    }
    await sleep(250);
  }
  try {
    child.kill("SIGKILL");
  } catch {
    // ignore
  }
  throw new Error(
    `server did not become healthy within ${STARTUP_TIMEOUT_MS / 1000}s ` +
      `(${baseUrl}/api/health: ${lastError}); ` +
      `command: ${python} -m shiftplan.cli serve --port ${port}`,
  );
}

async function waitForPage(port, timeoutMs = 45000) {
  const deadline = Date.now() + timeoutMs;
  let seen = [];
  while (Date.now() < deadline) {
    try {
      const { json } = await httpGetJson(`http://127.0.0.1:${port}/json`, 1500);
      const pages = Array.isArray(json) ? json : [];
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
        const details = message.params.exceptionDetails || {};
        const text = details.exception?.description || details.text || "?";
        this.errors.push("exception: " + text);
      } else if (
        message.method === "Runtime.consoleAPICalled" &&
        message.params.type === "error"
      ) {
        this.errors.push(
          "console: " +
            message.params.args
              .map((arg) => arg.value ?? arg.description ?? "")
              .join(" "),
        );
      }
    };
  }

  open() {
    return new Promise((resolve, reject) => {
      this.ws.onopen = () => resolve();
      this.ws.onerror = () => reject(new Error("CDP websocket error"));
    });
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
    if (!response || response.error || response.result?.exceptionDetails) return undefined;
    return response.result?.result?.value;
  }

  close() {
    try {
      this.ws.close();
    } catch {
      // ignore
    }
  }
}

// Snapshot of everything the checks need, read straight from the live DOM and
// the maplibre-gl instance that MapView exposes as window.__snegoplanMap.
const STATE = `(() => {
  const $ = (selector) => document.querySelector(selector);
  const all = (selector) => [...document.querySelectorAll(selector)];
  const map = window.__snegoplanMap;
  const panel = $(".panel-content");
  const selects = panel ? [...panel.querySelectorAll("select")] : [];
  const contractorSelect = selects[0] || null;
  const engineField = $('[aria-label="Движок планирования"]');
  const messageEl = $(".panel-message");
  const buildButton = all("button").find((button) =>
    (button.textContent || "").includes("Спроектировать"),
  );

  let routesLayer = false;
  let routesSource = -1;
  let routesQuery = -1;
  let deviationsFeatures = -1;
  let deviationsCoords = -1;
  let deviationsHasSource = false;
  // maplibre v6 stores setData() input as _data = {geojson} | {url},
  // so unwrap .geojson before counting features.
  const sourceData = (source) => {
    if (!source) return null;
    const raw = source._data || (source.serialize && source.serialize().data);
    if (!raw) return null;
    return raw.geojson || raw.data || raw;
  };
  const featureCount = (source, layer) => {
    const data = sourceData(source);
    if (data && Array.isArray(data.features)) return data.features.length;
    try {
      return map && layer ? map.querySourceFeatures(layer).length : 0;
    } catch {
      return 0;
    }
  };
  try {
    if (map) {
      routesLayer = Boolean(map.getLayer("routes-line"));
      const source = map.getSource("routes");
      routesSource = source ? featureCount(source, "routes") : -1;
      try {
        routesQuery = map.querySourceFeatures("routes").length;
      } catch {
        routesQuery = -1;
      }
      const devSource = map.getSource("deviations");
      deviationsHasSource = Boolean(devSource);
      if (devSource) {
        const devData = sourceData(devSource);
        if (devData && Array.isArray(devData.features)) {
          deviationsFeatures = devData.features.length;
          const geometry = deviationsFeatures > 0 ? devData.features[0].geometry : null;
          deviationsCoords =
            geometry && Array.isArray(geometry.coordinates) ? geometry.coordinates.length : 0;
        } else {
          const queried = map.querySourceFeatures("deviations");
          deviationsFeatures = queried.length;
          const geometry = deviationsFeatures > 0 ? queried[0].geometry : null;
          deviationsCoords =
            geometry && Array.isArray(geometry.coordinates) ? geometry.coordinates.length : 0;
        }
      }
    }
  } catch {
    routesSource = -1;
    routesQuery = -1;
  }

  return JSON.stringify({
    readyState: document.readyState,
    app: Boolean($(".app")),
    brand: $(".brand") ? ($(".brand").textContent || "").trim() : "",
    canvas: Boolean($("canvas.maplibregl-canvas")),
    map: Boolean(map),
    routesLayer,
    routesSource,
    routesQuery,
    deviationsFeatures,
    deviationsCoords,
    deviationsHasSource,
    contractorCount: contractorSelect ? contractorSelect.options.length : 0,
    contractorNames: contractorSelect
      ? [...contractorSelect.options].map((option) => (option.textContent || "").trim())
      : [],
    engine: engineField ? engineField.value : "",
    engineOptions: engineField && engineField.tagName === "SELECT"
      ? [...engineField.options].map((option) => option.value)
      : [],
    engineDisabled: engineField ? Boolean(engineField.disabled) : null,
    engineReadOnly: engineField ? Boolean(engineField.readOnly) : null,
    staticDemo: Boolean(window.__snegoplanStaticDemo),
    buildPresent: Boolean(buildButton),
    rows: all(".timeline-row").length,
    message: messageEl ? (messageEl.textContent || "").trim() : "",
    messageClass: messageEl ? messageEl.className : "",
    playDisabled: $(".playback .play") ? $(".playback .play").disabled : null,
    kpiText: $(".kpi-bar") ? ($(".kpi-bar").textContent || "").trim() : "",
    splitter: Boolean($(".splitter")),
    timelineHeight: (() => {
      const main = $(".main");
      return main ? getComputedStyle(main).getPropertyValue("--timeline").trim() : "";
    })(),
    presets: all(".bbox-presets button").map((button) => (button.textContent || "").trim()),
    bboxValues: all(".bbox-cell input").map((input) => input.value),
    mapBounds: (() => {
      try {
        if (!map) return null;
        const bounds = map.getBounds();
        return [bounds.getWest(), bounds.getSouth(), bounds.getEast(), bounds.getNorth()];
      } catch {
        return null;
      }
    })(),
    mapCenter: (() => {
      try {
        if (!map) return null;
        const center = map.getCenter();
        return [center.lng, center.lat];
      } catch {
        return null;
      }
    })(),
    analyticsExamples: all(".policy-example").length,
    analyticsNotice: $(".panel-message.info") ? ($(".panel-message.info").textContent || "").trim() : "",
    deviationsTitle: (() => {
      const span = all(".field-title").find((item) => (item.textContent || "").includes("Отклонения"));
      return span ? (span.textContent || "").trim() : "";
    })(),
    savedCountText: (() => {
      const el = all(".muted").find((item) => (item.textContent || "").includes("сохранённых отклонений"));
      return el ? (el.textContent || "").trim() : "";
    })(),
    toastText: $(".toast") ? ($(".toast").textContent || "").trim() : "",
  });
})()`;

const CLICK_BUILD = `(() => {
  const button = [...document.querySelectorAll("button")].find((item) =>
    (item.textContent || "").includes("Спроектировать"),
  );
  if (!button) return false;
  button.click();
  return true;
})()`;

async function waitForState(cdp, predicate, timeoutMs, label) {
  const deadline = Date.now() + timeoutMs;
  let last;
  while (Date.now() < deadline) {
    try {
      const raw = await cdp.eval(STATE);
      if (typeof raw === "string") {
        last = JSON.parse(raw);
        if (predicate(last)) return { ok: true, state: last };
      }
    } catch {
      // Page can be navigating/reloading; keep polling until the deadline.
    }
    await sleep(150);
  }
  return { ok: false, state: last, label };
}

(async () => {
  const browser = findBrowser();
  const explicitUrl = APP_URL;
  let server = null;
  let baseUrl;

  const failures = [];
  const results = [];
  const check = (name, condition, info = "") => {
    results.push({ name, ok: Boolean(condition), info });
    if (!condition) failures.push(`${name}${info ? " :: " + info : ""}`);
  };

  let child = null;
  let cdp = null;
  let profile = null;

  try {
    if (explicitUrl) {
      baseUrl = baseUrlOf(explicitUrl);
    } else {
      server = await startServer();
      baseUrl = server.baseUrl;
    }
    const url = explicitUrl || `${baseUrl}/`;

    let health = null;
    try {
      health = (await httpGetJson(`${baseUrl}/api/health`, 5000)).json;
    } catch {
      // The SPA checks below will surface the real problem.
    }
    const defaultEngine = health?.default_engine || null;

    const port = await freePort();
    profile = fs.mkdtempSync(path.join(os.tmpdir(), "snegoplan-e2e-"));
    child = spawn(
      browser,
      [
        "--headless",
        "--disable-gpu",
        "--no-sandbox",
        "--enable-unsafe-swiftshader",
        "--disable-dev-shm-usage",
        "--no-first-run",
        "--no-default-browser-check",
        "--disable-extensions",
        "--disable-background-networking",
        `--remote-debugging-port=${port}`,
        `--user-data-dir=${profile}`,
        "--window-size=1440,900",
        "about:blank",
      ],
      { stdio: "ignore" },
    );

    const page = await waitForPage(port);
    cdp = new Cdp(page.webSocketDebuggerUrl);
    await cdp.open();
    await cdp.send("Runtime.enable");
    await cdp.send("Page.enable");
    await cdp.send("Page.navigate", { url });

    // 1. Page + map boot.
    const boot = await waitForState(
      cdp,
      (state) => state.app && state.brand.includes("Снегоплан"),
      40000,
      "app root",
    );
    check("page loaded", boot.ok, boot.state ? boot.state.brand : "no state");

    const mapBoot = await waitForState(
      cdp,
      (state) => state.map && state.canvas,
      40000,
      "map",
    );
    check(
      "map initialized",
      mapBoot.ok,
      mapBoot.state
        ? `canvas=${mapBoot.state.canvas} map=${mapBoot.state.map}`
        : "no state",
    );

    const layerReady = await waitForState(
      cdp,
      (state) => state.routesLayer,
      20000,
      "routes layer",
    );
    check("routes layer ready", layerReady.ok);

    // 1b. The map/timeline splitter is present and resizes the timeline (issue #4).
    const splitter = await waitForState(
      cdp,
      (state) => state.splitter && /px$/.test(state.timelineHeight),
      10000,
      "splitter",
    );
    check(
      "resizable splitter present",
      splitter.ok,
      splitter.state ? `timeline=${splitter.state.timelineHeight}` : "no state",
    );
    const beforeResize = splitter.state ? splitter.state.timelineHeight : "";
    const dispatched = await cdp.eval(`(() => {
      const el = document.querySelector(".splitter");
      if (!el) return false;
      el.focus();
      el.dispatchEvent(new KeyboardEvent("keydown", { key: "ArrowUp", bubbles: true, cancelable: true }));
      return true;
    })()`);
    await sleep(200);
    const resizedRaw = await cdp.eval(STATE);
    const resized = typeof resizedRaw === "string" ? JSON.parse(resizedRaw) : null;
    check(
      "splitter resizes timeline (ArrowUp)",
      Boolean(dispatched && resized && resized.timelineHeight && resized.timelineHeight !== beforeResize),
      `${beforeResize} -> ${resized ? resized.timelineHeight : "?"}`,
    );

    // 1c. The big-region preset fills the full-city bbox (issue #5).
    const presets = await waitForState(
      cdp,
      (state) => state.presets.includes("Весь город"),
      10000,
      "bbox presets",
    );
    check(
      "big-region preset present",
      presets.ok,
      presets.state ? presets.state.presets.join(" | ") : "no state",
    );
    const presetClicked = await cdp.eval(`(() => {
      const button = [...document.querySelectorAll(".bbox-presets button")].find(
        (item) => (item.textContent || "").trim() === "Весь город",
      );
      if (!button) return false;
      button.click();
      return true;
    })()`);
    const fullCity = "158.453,52.8895,158.8332,53.1771";
    const presetApplied = await waitForState(
      cdp,
      (state) => state.bboxValues.join(",") === fullCity,
      10000,
      "full-city bbox",
    );
    check(
      "big-region preset fills bbox",
      Boolean(presetClicked && presetApplied.ok),
      presetApplied.state ? presetApplied.state.bboxValues.join(",") : "no state",
    );

    // 2. Contractor selector is populated from /api/contractors.
    const contractors = await waitForState(
      cdp,
      (state) => state.contractorCount > 0,
      20000,
      "contractors",
    );
    check(
      "contractor select has options",
      contractors.ok && contractors.state.contractorCount === 3,
      contractors.state ? `${contractors.state.contractorCount}: ${contractors.state.contractorNames.join(" | ")}` : "no state",
    );

    // 3. Engine field is a static, read-only HGS (SWGI removed).
    const engines = await waitForState(
      cdp,
      (state) => Boolean(state.engine) && state.engine.toLowerCase() === "hgs",
      20000,
      "engine field",
    );
    check(
      "engine field is HGS",
      engines.ok && engines.state.engineReadOnly === true,
      engines.state ? `value=${engines.state.engine}` : "no state",
    );

    const defaultSelected = await waitForState(
      cdp,
      (state) => Boolean(state.engine) && (!defaultEngine || state.engine.toLowerCase() === defaultEngine),
      20000,
      "default engine",
    );
    check(
      "default engine selected",
      defaultSelected.ok,
      defaultSelected.state
        ? `selected=${defaultSelected.state.engine}, default=${defaultEngine}`
        : `default=${defaultEngine}`,
    );

    // 4. Clean start: no timeline rows until the plan is built.
    const initial = await waitForState(
      cdp,
      (state) =>
        state.staticDemo
          ? state.rows > 0 && state.message.includes("Снег")
          : state.rows === 0 && state.playDisabled === true,
      15000,
      "initial state",
    );
    check(
      initial.state && initial.state.staticDemo ? "static demo auto-builds plan" : "starts without a plan",
      initial.ok,
      initial.state ? `rows=${initial.state.rows} playDisabled=${initial.state.playDisabled}` : "no state",
    );
    check("build button present", initial.state ? initial.state.buildPresent : false);

    // 5. Build the plan and read the rendered timeline + success message.
    const clicked = await cdp.eval(CLICK_BUILD);
    check("build button clicked", clicked === true, String(clicked));

    if (clicked === true) {
      const built = await waitForState(
        cdp,
        (state) =>
          state.rows > 0 &&
          state.messageClass.includes("ok") &&
          state.message.includes("Снег"),
        BUILD_TIMEOUT_MS,
        "plan build",
      );
      check(
        "build produces timeline rows",
        built.ok && built.state.rows > 0,
        built.state ? `rows=${built.state.rows}` : "no state",
      );
      check(
        "build success message",
        built.ok && built.state.message.includes("машин"),
        built.state ? built.state.message : "no state",
      );

      const routes = await waitForState(
        cdp,
        (state) => state.routesSource > 0 || state.routesQuery > 0,
        20000,
        "routes source",
      );
      check(
        "routes drawn on map",
        routes.ok,
        routes.state
          ? `features=${Math.max(routes.state.routesSource, routes.state.routesQuery)}`
          : "no state",
      );

      const play = await waitForState(
        cdp,
        (state) => state.playDisabled === false,
        10000,
        "playback",
      );
      check(
        "playback enabled after build",
        play.ok,
        play.state ? `playDisabled=${play.state.playDisabled}` : "no state",
      );
    }

    // 6. Switching the contractor re-focuses the map on that district
    //    (жалоба «карта ООО Камчатка-Дорсервис не переезжает»).
    const switched = await cdp.eval(`(() => {
      const panel = document.querySelector(".panel-content");
      const select = panel ? panel.querySelector("select") : null;
      if (!select) return "";
      const option = [...select.options].find((item) => (item.textContent || "").includes("Дорсервис"));
      if (!option) return "";
      select.value = option.value;
      select.dispatchEvent(new Event("change", { bubbles: true }));
      return option.value;
    })()`);
    check("contractor switch is selectable", typeof switched === "string" && switched.length > 0, String(switched));
    if (typeof switched === "string" && switched.length > 0) {
      const focused = await waitForState(
        cdp,
        (state) =>
          Array.isArray(state.mapCenter) &&
          Math.abs(state.mapCenter[0] - 158.61) < 0.04 &&
          Math.abs(state.mapCenter[1] - 53.12) < 0.04,
        8000,
        "contractor focus",
      );
      check(
        "contractor switch focuses map on its district",
        focused.ok,
        focused.state && focused.state.mapCenter
          ? focused.state.mapCenter.map((v) => v.toFixed(3)).join(",")
          : "no state",
      );
    }

    // 7. Analytics tab exposes the three built-in scenarios (incl. truck detour).
    const opened = await cdp.eval(`(() => {
      const button = [...document.querySelectorAll("button")].find(
        (item) => (item.textContent || "").trim() === "Аналитика",
      );
      if (!button) return false;
      button.click();
      return true;
    })()`);
    check("analytics tab opens", opened === true, String(opened));
    if (opened === true) {
      const examples = await waitForState(
        cdp,
        (state) => state.analyticsExamples >= 3,
        8000,
        "analytics examples",
      );
      check(
        "analytics shows 3 example scenarios",
        examples.ok,
        examples.state ? `examples=${examples.state.analyticsExamples}` : "no state",
      );

      const exampleClicked = await cdp.eval(`(() => {
        const button = [...document.querySelectorAll("button")].find((item) =>
          (item.textContent || "").includes("Загрузить пример"),
        );
        if (!button) return false;
        button.click();
        return true;
      })()`);
      check("analytics example load button", exampleClicked === true, String(exampleClicked));
      if (exampleClicked === true) {
        const visible = await waitForState(
          cdp,
          (state) => state.deviationsFeatures > 0 && state.deviationsCoords >= 2,
          8000,
          "example on map",
        );
        check(
          "loaded example is visible on the map",
          visible.ok,
          visible.state
            ? `features=${visible.state.deviationsFeatures} coords=${visible.state.deviationsCoords} title=${visible.state.deviationsTitle} saved=${visible.state.savedCountText} toast=${visible.state.toastText}`
            : "no state",
        );
      }
    }
  } catch (error) {
    failures.push("fatal: " + (error && error.stack ? error.stack.split("\n")[0] : String(error)));
  } finally {
    cdp?.close();
    if (child) {
      try {
        child.kill("SIGKILL");
      } catch {
        // ignore
      }
    }
    server?.stop();
    await sleep(400);
    if (profile) {
      try {
        fs.rmSync(profile, { recursive: true, force: true });
      } catch {
        // A locked profile directory on Windows must not fail the run.
      }
    }
  }

  // 6. Console must stay clean (favicon 404s are part of every headless run).
  const errors = [];
  if (cdp) {
    errors.push(...cdp.errors.filter((line) => !line.includes("favicon")));
  }
  check("no browser console errors", errors.length === 0, errors.join(" | "));

  for (const result of results) {
    console.log(
      `${result.ok ? "PASS" : "FAIL"}  ${result.name}${result.info ? "  (" + result.info + ")" : ""}`,
    );
  }
  console.log(`\n${results.filter((r) => r.ok).length}/${results.length} checks passed`);
  if (failures.length) {
    console.error("\nfailures:\n  - " + failures.join("\n  - "));
    process.exit(1);
  }
})().catch((error) => {
  console.error("fatal: " + (error && error.stack ? error.stack : error));
  process.exit(1);
});
