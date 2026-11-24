"use strict";
const fs = require("fs");
const path = require("path");
const root = path.join(__dirname, "..");
const html = fs.readFileSync(path.join(root, "city-map.html"), "utf8");
const worker = fs.readFileSync(path.join(root, "city-map-worker.js"), "utf8");
function assert(condition, message) {
  if (!condition) throw new Error(message);
}

assert(!/<script[^>]+src=["'][^"']*graph_city_data\.js/i.test(html),
  "the 50 MB graph must not be loaded as a synchronous script");
assert(html.includes('id="loadCityMap"') && html.includes('id="loadCityMapEmpty"'),
  "both empty and side panels need an explicit load action");
assert(html.includes("new Worker(new URL('./city-map-worker.js'"),
  "large graph parsing must use a Web Worker");
assert(html.includes('aria-live="polite"'),
  "load status should be announced to assistive technology");
assert(worker.includes("JSON.parse(payload)") && worker.includes("type: \"progress\""),
  "worker should parse JSON and report download progress");
assert(html.includes("esc(sourceNames[k]||k)"),
  "coverage source names come from the graph file and must be escaped");
assert(html.includes("e._bbox=[bw,bs,be,bn]") && html.includes("function viewBounds"),
  "render must cull edges by the visible viewport instead of drawing all 81k");
assert(html.includes("overlaps(e._bbox,vb)") && html.includes("overlaps(e._bbox,v)"),
  "both render and hit-test must use per-edge bounding boxes");
console.log("city-map static: all checks passed");
