// Проверка данных и сборки. Запуск: npm run check. Выходит с кодом 1, если есть ошибки.
import {readFileSync, existsSync} from 'node:fs';
import {spawn, spawnSync} from 'node:child_process';
import {join, dirname} from 'node:path';
import {fileURLToPath} from 'node:url';

const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const errors = [];
const fail = msg => errors.push(msg);
const read = f => JSON.parse(readFileSync(join(root, f), 'utf8'));

// 1. Синтаксис JS
for (const f of ['server.mjs', 'public/app.js', 'tools/check-data.mjs']) {
  const r = spawnSync(process.execPath, ['--check', join(root, f)], {encoding: 'utf8'});
  if (r.status !== 0) fail(`Синтаксическая ошибка в ${f}:\n${r.stderr}`);
}

// 2. JSON и ссылки между данными
const own = read('data/ownership.json'), lots = read('data/lots.json'), city = read('data/city-network.json');
const streets = new Set(city.edges.map(e => e.name).filter(Boolean));
const orgIds = new Set(own.organizations.map(o => o.id));
const contractorIds = new Set(own.contractors.map(c => c.id));
const statuses = new Set(Object.keys(own.statuses));
const dup = (list, what) => { const s = new Set(); for (const x of list) { if (s.has(x)) fail(`Повтор ${what}: ${x}`); s.add(x); } };
dup(own.organizations.map(o => o.id), 'id организации'); dup(own.contractors.map(c => c.id), 'id подрядчика');

for (const [i, r] of own.rules.entries()) {
  if (!orgIds.has(r.owner)) fail(`rules[${i}]: неизвестный владелец ${r.owner}`);
  if (!statuses.has(r.status)) fail(`rules[${i}]: неизвестный статус ${r.status}`);
}
if (Object.keys(own.rules.at(-1).when).length) fail('Последнее правило в rules должно быть без условий (запасное)');

for (const a of own.streetAssignments) {
  if (!contractorIds.has(a.contractor)) fail(`streetAssignments: неизвестный подрядчик ${a.contractor}`);
  if (!statuses.has(a.status)) fail(`streetAssignments: неизвестный статус ${a.status}`);
  if (!a.basis) fail(`streetAssignments (${a.contractor}): нет основания (basis)`);
  for (const s of a.streets) if (!streets.has(s)) fail(`Улицы «${s}» (${a.contractor}) нет в сети OSM. Проверь написание`);
}
for (const l of own.lots) for (const s of l.streets) if (!streets.has(s)) fail(`Улицы «${s}» (лот ${l.id}) нет в сети OSM. Проверь написание`);
if (JSON.stringify(lots) !== JSON.stringify(own.lots)) fail('data/lots.json расходится с lots в data/ownership.json');

const ovFile = join(root, 'data', 'ownership-overrides.json');
if (existsSync(ovFile)) {
  const ov = JSON.parse(readFileSync(ovFile, 'utf8'));
  const ways = new Set(city.edges.map(e => String(e.osmWay)));
  for (const [way, v] of Object.entries(ov)) {
    if (!ways.has(way)) fail(`Правка для way ${way}: такого участка нет в сети`);
    if (!orgIds.has(v.owner)) fail(`Правка way ${way}: неизвестный владелец ${v.owner}`);
    if (v.contractor && !contractorIds.has(v.contractor)) fail(`Правка way ${way}: неизвестный подрядчик ${v.contractor}`);
    if (!statuses.has(v.status)) fail(`Правка way ${way}: неизвестный статус ${v.status}`);
  }
}

// 3. Сервер стартует и отдаёт данные
const port = 8900 + Math.floor(Math.random() * 90);
const srv = spawn(process.execPath, [join(root, 'server.mjs')], {env: {...process.env, PORT: String(port)}, stdio: 'ignore'});
try {
  let ok = false;
  for (let i = 0; i < 30 && !ok; i++) {
    await new Promise(r => setTimeout(r, 300));
    try { ok = (await fetch(`http://127.0.0.1:${port}/api/version`)).ok; } catch {}
  }
  if (!ok) fail('Сервер не запустился за 9 секунд');
  else for (const p of ['/', '/app.js', '/api/network', '/api/ownership', '/api/overrides', '/terrain-map.webp']) {
    const r = await fetch(`http://127.0.0.1:${port}${p}`);
    if (!r.ok) fail(`GET ${p} вернул ${r.status}`);
  }
} finally { srv.kill(); }

if (errors.length) { console.error(errors.map(e => '✗ ' + e).join('\n')); process.exit(1); }
console.log(`✓ данные и сервер в порядке: ${own.contractors.length - 1} подрядчиков, ${own.lots.length} лота, ${streets.size} названий улиц в сети`);
