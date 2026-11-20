import {cityContext} from './city-context.js';
const L = window.L;

// Границы подложки рельефа (тайлы z11), как в исходном прототипе.
const reliefBounds = [[663, 1924], [671, 1931]].map(([y, x]) => [
  Math.atan(Math.sinh(Math.PI * (1 - 2 * y / 2048))) * 180 / Math.PI, x / 2048 * 360 - 180]);
const STATUS_COLORS = {verified: '#2f9e44', document: '#1c7ed6', assumed: '#f2b134', unknown: '#868e96'};
const WEIGHT = {primary: 4, primary_link: 3, secondary: 3.4, secondary_link: 2.6, tertiary: 2.6, tertiary_link: 2,
  unclassified: 2, residential: 1.8, living_street: 1.6, road: 1.6, service: 1.1, track: 1};

const [network, own, overrides] = await Promise.all(['/api/network', '/api/ownership', '/api/overrides']
  .map(u => fetch(u).then(r => r.json())));
const orgs = new Map(own.organizations.map(o => [o.id, o]));
const contractors = new Map(own.contractors.map(c => [c.id, c]));
const lotByStreet = new Map();
for (const l of own.lots) for (const st of l.streets) lotByStreet.set(st, l);
const lotOf = edge => (['service', 'track'].includes(edge.highway) ? null : lotByStreet.get(edge.name)) || null;
const assignByStreet = new Map();
for (const a of own.streetAssignments) for (const st of a.streets) assignByStreet.set(st, a);
let mode = new URLSearchParams(location.search).get('m') || 'contractor', hideService = true, selected = null;
const hidden = new Set(); // ключи легенды, скрытые фильтром

// Принадлежность участка: ручная правка по OSM way > первое подходящее правило.
function ownerOf(edge) {
  if (overrides[edge.way]) return {contractor: 'none', ...overrides[edge.way], source: 'override'};
  for (const rule of own.rules) {
    const w = rule.when;
    if (w.bus && !edge.bus) continue;
    if (w.highway && !w.highway.includes(edge.highway)) continue;
    const a = assignByStreet.get(edge.name);
    if (a && !['service', 'track'].includes(edge.highway))
      return {...rule, source: 'rule', contractor: a.contractor, work: a.work,
        executor: contractors.get(a.contractor).name, executorBasis: a.basis, executorStatus: a.status};
    return {...rule, source: 'rule', contractor: 'none'};
  }
}

// ---------- карта ----------
const map = L.map('map', {preferCanvas: true, zoomControl: true, minZoom: 9, maxZoom: 19, zoomSnap: .25,
  attributionControl: false, renderer: L.canvas({tolerance: 4, padding: .15})});
map.setMaxBounds(L.latLngBounds(reliefBounds).pad(.05));
L.imageOverlay('/terrain-map.webp', reliefBounds, {pane: 'tilePane', interactive: false}).addTo(map);
addStreetDetail(map);

const lines = new Map(); // edge.id -> {edge, line}
const bounds = L.latLngBounds();
for (const edge of network.edges) {
  const line = L.polyline(edge.g, {weight: WEIGHT[edge.highway] || 1.5, opacity: .95, bubblingMouseEvents: false});
  line.on('click', () => select(edge.way));
  line.bindTooltip(() => (edge.name || 'Без названия') + ' · ' + orgs.get(ownerOf(edge).owner).short + (ownerOf(edge).contractor && ownerOf(edge).contractor !== 'none' ? ' · ' + contractors.get(ownerOf(edge).contractor).name : ''), {sticky: true});
  lines.set(edge.id, {edge, line});
  if (['primary', 'secondary', 'tertiary'].includes(edge.highway)) bounds.extend(line.getBounds());
}
map.fitBounds(bounds, {padding: [20, 20]});

const isYard = edge => ['service', 'track'].includes(edge.highway);
// Синтетические категории вместо одного серого «нет данных»: видно, где именно пробел.
const SYN = {
  tender: {color: '#ffd43b', label: 'Идут торги (лот 902), победителя нет'},
  open: {color: '#343a40', label: 'Дорога города: подрядчик не определён'},
  yard: {color: '#adb5bd', label: 'Дворы и проезды (УК / собственники)'},
  nolot: {color: '#343a40', label: 'Вне лотов 902 (улицы лотов 917 и 903 неизвестны)'}};
// ДЕМО-слой: пробелы закрашены подрядчиком ближайшего известного участка. Это предположение для презентации, не факт.
const mid = e => e.g[Math.floor(e.g.length / 2)];
const demoOf = new Map();
{
  const known = [], todo = [];
  for (const {edge} of lines.values()) {
    if (isYard(edge)) continue;
    const c = ownerOf(edge).contractor || 'none';
    (c !== 'none' ? known : todo).push([edge, c]);
  }
  const kp = known.map(([e, c]) => [mid(e), c]);
  for (const [e] of todo) {
    const [la, lo] = mid(e); let best = 'none', d = 1e9;
    for (const [[a, b], c] of kp) { const dd = (a - la) ** 2 + ((b - lo) * .6) ** 2; if (dd < d) { d = dd; best = c; } }
    demoOf.set(e.id, best);
  }
}
function keyOf(edge) {
  const o = ownerOf(edge);
  if (mode === 'demo') { const c = o.contractor || 'none'; return c !== 'none' ? c : isYard(edge) ? 'yard' : demoOf.get(edge.id); }
  if (mode === 'owner') return o.owner;
  if (mode === 'contractor') { const c = o.contractor || 'none'; return c !== 'none' ? c : isYard(edge) ? 'yard' : lotOf(edge) ? 'tender' : demoOf.get(edge.id); }
  if (mode === 'lot') return lotOf(edge)?.id || (isYard(edge) ? 'yard' : 'nolot');
  return o.status;
}
function colorOf(key) {
  if (SYN[key]) return SYN[key].color;
  return mode === 'owner' ? orgs.get(key)?.color : (mode === 'contractor' || mode === 'demo') ? contractors.get(key)?.color : mode === 'lot' ? own.lots.find(l => l.id === key).color : STATUS_COLORS[key];
}

function redraw() {
  const counts = new Map();
  for (const {edge, line} of lines.values()) {
    const key = keyOf(edge);
    const c = counts.get(key) || {n: 0, km: 0}; c.n++; c.km += edge.km; counts.set(key, c);
    const visible = !hidden.has(key) && !(hideService && ['service', 'track'].includes(edge.highway));
    const isSel = selected && edge.way === selected;
    const guess = mode === 'contractor' && !isYard(edge) && (ownerOf(edge).contractor || 'none') === 'none' && !lotOf(edge);
    if (!visible && !isSel) { line.remove(); continue; }
    line.setStyle({opacity: guess ? .45 : .95, color: isSel ? '#00e5ff' : colorOf(key), weight: (WEIGHT[edge.highway] || 1.5) + (isSel ? 4 : 0)});
    if (!map.hasLayer(line)) line.addTo(map);
    if (isSel) line.bringToFront();
  }
  const keys = mode === 'owner' ? own.organizations.map(o => o.id) : (mode === 'contractor' || mode === 'demo') ? [...own.contractors.filter(c => c.id !== 'none').map(c => c.id), ...(mode === 'demo' ? ['yard'] : ['tender', 'yard'])] : mode === 'lot' ? [...own.lots.filter(l => l.streets.length).map(l => l.id), 'nolot', 'yard'] : Object.keys(own.statuses);
  document.getElementById('legend').innerHTML = keys.map(k => {
    const c = counts.get(k) || {n: 0, km: 0};
    const label = SYN[k] ? SYN[k].label : mode === 'owner' ? orgs.get(k).short : (mode === 'contractor' || mode === 'demo') ? contractors.get(k).name : mode === 'lot' ? own.lots.find(l => l.id === k).short : own.statuses[k];
    return `<li data-key="${k}" class="${hidden.has(k) ? 'off' : ''}"><i style="background:${colorOf(k)}"></i>
      <span>${label}</span><b>${c.km < 10 ? c.km.toFixed(1) : c.km.toFixed(0)} км</b></li>`;
  }).join('');
}

document.getElementById('legend').addEventListener('click', e => {
  const k = e.target.closest('li')?.dataset.key; if (!k) return;
  hidden.has(k) ? hidden.delete(k) : hidden.add(k); redraw();
});
document.getElementById('mode').value = mode;
document.getElementById('mode').addEventListener('change', e => { mode = e.target.value; hidden.clear(); redraw(); });
document.getElementById('hide-service').addEventListener('change', e => { hideService = e.target.checked; redraw(); });

// ---------- поиск ----------
const byName = new Map();
for (const {edge} of lines.values()) if (edge.name) (byName.get(edge.name) || byName.set(edge.name, []).get(edge.name)).push(edge);
document.getElementById('streets').innerHTML = [...byName.keys()].sort().map(n => `<option value="${n}">`).join('');
document.getElementById('search').addEventListener('change', e => {
  const list = byName.get(e.target.value); if (!list) return;
  const b = L.latLngBounds(list.flatMap(x => x.g)); map.fitBounds(b, {maxZoom: 16});
  select(list[0].way);
});

// ---------- карточка участка ----------
function esc(s) { return String(s ?? '').replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c])); }
function select(way) {
  selected = way; redraw();
  const card = document.getElementById('card');
  if (!way) { card.hidden = true; return; }
  const segs = [...lines.values()].filter(x => x.edge.way === way).map(x => x.edge);
  const edge = segs[0], o = ownerOf(edge), km = segs.reduce((s, e) => s + e.km, 0);
  card.hidden = false;
  card.innerHTML = `
    <h2>${esc(edge.name || 'Участок без названия')}</h2>
    <dl>
      <dt>OSM</dt><dd><a href="https://www.openstreetmap.org/way/${way}" target="_blank">way ${way}</a> · ${edge.highway} · ${km.toFixed(2)} км</dd>
      ${edge.bus ? `<dt>Автобусы</dt><dd>${esc(edge.bus.join(', '))}</dd>` : ''}
      <dt>Владелец</dt><dd><i class="dot" style="background:${orgs.get(o.owner).color}"></i>${esc(orgs.get(o.owner).name)}</dd>
      <dt>Исполнитель</dt><dd>${esc(o.executor)}${o.work ? '<br><small>' + esc(o.work) + '</small>' : ''}${o.executorBasis ? '<br><small>' + esc(o.executorBasis) + '</small>' : ''}</dd>
      <dt>Основание</dt><dd>${esc(o.basis)}</dd>
      ${lotOf(edge) ? `<dt>Закупка</dt><dd><b>Лот ${lotOf(edge).id}</b>: ${esc(lotOf(edge).name)}<br><small>НМЦК ${(lotOf(edge).nmck / 1e6).toFixed(1)} млн ₽ · итоги ${lotOf(edge).results} · срок до ${lotOf(edge).term_until} · подрядчик не определён<br>${esc(lotOf(edge).source)}</small></dd>` : ''}
      <dt>Статус</dt><dd><span class="badge" style="background:${STATUS_COLORS[o.status]}">${esc(own.statuses[o.status])}</span>
        ${o.source === 'override' ? ' · ручная правка' : ' · правило'}</dd>
    </dl>
    <details ${o.source === 'override' ? 'open' : ''}><summary>Уточнить принадлежность</summary>
      <form id="edit">
        <label>Владелец<select name="owner">${own.organizations.map(g => `<option value="${g.id}" ${g.id === o.owner ? 'selected' : ''}>${esc(g.short)}</option>`).join('')}</select></label>
        <label>Исполнитель<select name="contractor">${own.contractors.map(c => `<option value="${c.id}" ${c.id === (o.contractor || 'none') ? 'selected' : ''}>${esc(c.name)}</option>`).join('')}</select></label>
        <label>Основание (документ, ссылка)<input name="basis" value="${esc(o.basis)}"></label>
        <label>Статус<select name="status">${Object.entries(own.statuses).map(([k, v]) => `<option value="${k}" ${k === o.status ? 'selected' : ''}>${v}</option>`).join('')}</select></label>
        <div class="row"><button>Сохранить</button>${o.source === 'override' ? '<button type="button" id="reset">Сбросить правку</button>' : ''}<button type="button" id="close">Закрыть</button></div>
      </form>
    </details>`;
  card.querySelector('#edit').addEventListener('submit', e => {
    e.preventDefault(); const v = Object.fromEntries(new FormData(e.target)); v.executor = contractors.get(v.contractor).name; save(way, v);
  });
  card.querySelector('#reset')?.addEventListener('click', () => save(way, null));
  card.querySelector('#close').addEventListener('click', () => select(null));
}
async function save(way, value) {
  const r = await fetch('/api/overrides', {method: 'PUT', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({way, value})});
  const all = await r.json();
  for (const k of Object.keys(overrides)) delete overrides[k];
  Object.assign(overrides, all);
  select(way);
}
map.on('click', () => select(null));
redraw();

// Контекст города (здания, вода, лес) из исходного прототипа — грузится по видимой области.
function addStreetDetail(map) {
  map.createPane('geography').style.zIndex = '320';
  map.getPane('geography').style.pointerEvents = 'none';
  const renderer = L.canvas({pane: 'geography', padding: .2});
  const group = L.layerGroup().addTo(map);
  const colors = {building: '#a9a99f', forest: '#bbceb6', park: '#c6d9bb', brush: '#d0d9c1', urban: '#e8e6dd',
    industrial: '#dad7ce', water: '#aacacd', river: '#81afb4', coast: '#73a7ac'};
  function refresh() {
    group.clearLayers();
    if (map.getZoom() < 11.5) return;
    const rect = map.getBounds().pad(.1), ids = new Set();
    for (let x = Math.floor(rect.getWest() * 100); x <= Math.floor(rect.getEast() * 100); x++)
      for (let y = Math.floor(rect.getSouth() * 100); y <= Math.floor(rect.getNorth() * 100); y++)
        for (const id of cityContext.cells[x + '/' + y] || []) ids.add(id);
    for (const id of ids) {
      const [kind, rings] = cityContext.records[id];
      if (kind === 'building' && map.getZoom() < 14.5) continue;
      const ll = rings.map(ring => { const out = []; let x = 0, y = 0;
        for (let i = 0; i < ring.length; i += 2) { x += ring[i]; y += ring[i + 1]; out.push([y / 1e5, x / 1e5]); } return out; });
      const style = {pane: 'geography', renderer, interactive: false, color: colors[kind], weight: 1,
        fillOpacity: kind === 'building' ? .76 : kind === 'water' ? 1 : .4, opacity: .45};
      (kind === 'coast' || kind === 'river' ? L.polyline : L.polygon)(ll, style).addTo(group);
    }
  }
  map.on('moveend', refresh);
}
