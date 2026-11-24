/* Heavy city graph download and JSON parsing stay off the UI thread. */
const GRAPH_PREFIX = "window.GRAPH_DATA=";
const LFS_PREFIX = "version https://git-lfs.github.com/spec/v1";

function parseGraphText(text) {
  const source = text.trim();
  if (source.startsWith(LFS_PREFIX)) {
    throw new Error("Обнаружен LFS pointer. Выполните: python scripts/fetch_city_map.py");
  }
  let payload = source;
  if (payload.startsWith(GRAPH_PREFIX)) payload = payload.slice(GRAPH_PREFIX.length).trim();
  if (payload.endsWith(";")) payload = payload.slice(0, -1);
  const graph = JSON.parse(payload);
  if (!graph || !Array.isArray(graph.nodes) || !Array.isArray(graph.edges)) {
    throw new Error("В файле нет массивов nodes и edges");
  }
  return graph;
}

async function readSource(message) {
  let stream;
  let total = 0;
  if (message.file) {
    total = message.file.size;
    stream = message.file.stream();
  } else {
    const response = await fetch(message.url);
    if (!response.ok) throw new Error(`HTTP ${response.status} при загрузке графа`);
    total = Number(response.headers.get("content-length")) || 0;
    if (!response.body) return await response.text();
    stream = response.body;
  }
  const reader = stream.getReader();
  const chunks = [];
  let loaded = 0;
  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    chunks.push(value);
    loaded += value.byteLength;
    self.postMessage({ type: "progress", loaded, total });
  }
  const bytes = new Uint8Array(loaded);
  let offset = 0;
  for (const chunk of chunks) {
    bytes.set(chunk, offset);
    offset += chunk.byteLength;
  }
  return new TextDecoder("utf-8").decode(bytes);
}

self.onmessage = async ({ data }) => {
  try {
    const text = await readSource(data);
    const graph = parseGraphText(text);
    self.postMessage({ type: "loaded", graph });
  } catch (error) {
    self.postMessage({ type: "error", message: error?.message || String(error) });
  }
};
