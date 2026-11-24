"use strict";
const fs = require("fs");
const path = require("path");
const vm = require("vm");
const root = path.join(__dirname, "..");
const workerSource = fs.readFileSync(path.join(root, "city-map-worker.js"), "utf8");

async function main() {
  const count = 50000;
  const graph = {
    nodes: Array.from({ length: count }, (_, i) => ({
      id: String(i), lon: 158.0 + i * 0.000001, lat: 53.0
    })),
    edges: Array.from({ length: count }, (_, i) => ({
      id: `e${i}`, u: String(i), v: String((i + 1) % count), length_m: 7.5,
      geometry: [[158.0 + i * 0.000001, 53.0],
        [158.0 + ((i + 1) % count) * 0.000001, 53.0]]
    }))
  };
  const bytes = Buffer.from(`window.GRAPH_DATA=${JSON.stringify(graph)};`);
  const messages = [];
  const self = { postMessage: message => messages.push(message) };
  const context = { self, TextDecoder, Uint8Array };
  vm.runInNewContext(workerSource, context, { filename: "city-map-worker.js" });
  let sent = false;
  const file = {
    size: bytes.length,
    stream: () => ({
      getReader: () => ({
        read: async () => {
          if (sent) return { done: true };
          sent = true;
          return { done: false, value: new Uint8Array(bytes) };
        }
      })
    })
  };
  const start = process.hrtime.bigint();
  await self.onmessage({ data: { file } });
  const elapsed = Number(process.hrtime.bigint() - start) / 1e9;
  const loaded = messages.find(message => message.type === "loaded");
  const error = messages.find(message => message.type === "error");
  if (error) throw new Error(error.message);
  if (!loaded || loaded.graph.nodes.length !== count || loaded.graph.edges.length !== count) {
    throw new Error("worker did not parse the synthetic 50k graph");
  }
  console.log(`city-map worker: ${count.toLocaleString()} nodes + edges parsed in ${elapsed.toFixed(3)}s`);
  if (elapsed > 5) throw new Error(`50k graph parse exceeded 5s (${elapsed.toFixed(3)}s)`);
}

main().catch(error => {
  console.error(error);
  process.exitCode = 1;
});
