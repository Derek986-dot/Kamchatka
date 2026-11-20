// Минимальный сервер карты принадлежности дорог. Только Node.js, без зависимостей.
import {createServer} from 'node:http';
import {spawn} from 'node:child_process';
import {readFileSync, writeFileSync, existsSync, readdirSync} from 'node:fs';
import {join, dirname} from 'node:path';
import {fileURLToPath} from 'node:url';

const root = dirname(fileURLToPath(import.meta.url));
const publicDir = join(root, 'public');
const overridesFile = join(root, 'data', 'ownership-overrides.json');
const mime = {html:'text/html; charset=utf-8', js:'text/javascript; charset=utf-8', css:'text/css; charset=utf-8',
  json:'application/json; charset=utf-8', webp:'image/webp', png:'image/png', svg:'image/svg+xml', txt:'text/plain; charset=utf-8'};

// Сеть отдаём облегчённой: только то, что нужно карте.
const city = JSON.parse(readFileSync(join(root, 'data', 'city-network.json'), 'utf8'));
const network = JSON.stringify({
  version: city.version, bounds: city.bounds, attribution: city.attribution, license: city.license,
  edges: city.edges.map(e => ({id: e.id, way: e.osmWay, name: e.name || '', highway: e.highway, km: e.km,
    bus: e.busRoutes?.length ? e.busRoutes.filter(r => !r.startsWith('OSM')) : undefined,
    g: (e.geometry?.coordinates || e.geometry || [city.nodes[e.from], city.nodes[e.to]])
      .map(([lon, lat]) => [+lat.toFixed(6), +lon.toFixed(6)])}))
});
const ownership = () => readFileSync(join(root, 'data', 'ownership.json'), 'utf8');
const loadOverrides = () => existsSync(overridesFile) ? JSON.parse(readFileSync(overridesFile, 'utf8')) : {};

const files = new Set(readdirSync(publicDir, {recursive: true, withFileTypes: true}).filter(f => f.isFile())
  .map(f => join(f.parentPath, f.name).slice(publicDir.length).replaceAll('\\', '/')));

function send(res, status, body, type = mime.json) {
  res.writeHead(status, {'Content-Type': type, 'Cache-Control': 'no-store'});
  res.end(body);
}

const server = createServer(async (req, res) => {
  try {
    const path = new URL(req.url, 'http://x').pathname;
    if (path === '/api/version') return send(res, 200, 'sever-map-1', mime.txt);
    if (path === '/api/network') return send(res, 200, network);
    if (path === '/api/ownership') return send(res, 200, ownership());
    if (path === '/api/overrides' && req.method === 'GET') return send(res, 200, JSON.stringify(loadOverrides()));
    if (path === '/api/overrides' && req.method === 'PUT') {
      let body = '';
      for await (const chunk of req) { body += chunk; if (body.length > 1e6) return send(res, 413, '{}'); }
      const {way, value} = JSON.parse(body);
      if (!/^\d+$/.test(String(way))) return send(res, 400, '{"error":"bad way"}');
      const all = loadOverrides();
      if (value) all[way] = {...value, updatedAt: new Date().toISOString()}; else delete all[way];
      writeFileSync(overridesFile, JSON.stringify(all, null, 2));
      return send(res, 200, JSON.stringify(all));
    }
    const file = path === '/' ? '/index.html' : path;
    if (files.has(file)) return send(res, 200, readFileSync(join(publicDir, file)), mime[file.split('.').at(-1)] || 'application/octet-stream');
    send(res, 404, 'Not found', mime.txt);
  } catch (e) { console.error(e); send(res, 500, '{"error":"server"}'); }
});

const port = Number(process.env.PORT || 8792);
server.listen(port, '127.0.0.1', () => {
  const url = 'http://127.0.0.1:' + port;
  console.log(url);
  if (process.platform === 'win32' && process.argv.includes('--open'))
    spawn('rundll32.exe', ['url.dll,FileProtocolHandler', url], {windowsHide: true, detached: true, stdio: 'ignore'}).unref();
});
