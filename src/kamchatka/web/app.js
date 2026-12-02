/*
 * Kamchatka browser MVP: plain HTML/CSS/JavaScript over the local JSON API.
 *
 * The pure core (`KamchatkaCore`) has no DOM dependency, so the geometry
 * picker, the selection state and the request guard can be checked from
 * Node.js. The wiring at the bottom runs only inside a browser.
 */
(function (global) {
  'use strict';

  var HIT_RADIUS_PX = 12;

  function pointSegmentDistance(px, py, ax, ay, bx, by) {
    var dx = bx - ax;
    var dy = by - ay;
    var lengthSquared = dx * dx + dy * dy;
    var t = lengthSquared === 0
      ? 0
      : ((px - ax) * dx + (py - ay) * dy) / lengthSquared;
    if (t < 0) {
      t = 0;
    } else if (t > 1) {
      t = 1;
    }
    var cx = ax + t * dx;
    var cy = ay + t * dy;
    var ex = px - cx;
    var ey = py - cy;
    return Math.sqrt(ex * ex + ey * ey);
  }

  function screenPoint(point, view) {
    return {
      x: point.x * view.scale + view.offsetX,
      y: point.y * view.scale + view.offsetY
    };
  }

  function nearestVertex(points, view, sx, sy) {
    var bestIndex = -1;
    var bestDistance = Infinity;
    for (var index = 0; index < points.length; index += 1) {
      var screen = screenPoint(points[index], view);
      if (!isFinite(screen.x) || !isFinite(screen.y)) {
        continue;
      }
      var distance = Math.hypot(sx - screen.x, sy - screen.y);
      if (distance < bestDistance) {
        bestDistance = distance;
        bestIndex = index;
      }
    }
    return bestIndex;
  }

  function lineDistance(points, view, sx, sy) {
    if (points.length === 1) {
      var single = screenPoint(points[0], view);
      if (!isFinite(single.x) || !isFinite(single.y)) {
        return Infinity;
      }
      return Math.hypot(sx - single.x, sy - single.y);
    }
    var distance = Infinity;
    for (var index = 0; index < points.length - 1; index += 1) {
      var first = screenPoint(points[index], view);
      var second = screenPoint(points[index + 1], view);
      if (
        !isFinite(first.x) || !isFinite(first.y)
        || !isFinite(second.x) || !isFinite(second.y)
      ) {
        continue;
      }
      var segment = pointSegmentDistance(
        sx, sy, first.x, first.y, second.x, second.y
      );
      if (segment < distance) {
        distance = segment;
      }
    }
    return distance;
  }

  function pickPoint(ways, view, sx, sy, radiusPx) {
    var bestWay = null;
    var bestDistance = Infinity;
    for (var index = 0; index < ways.length; index += 1) {
      var way = ways[index];
      if (!way || !way.world || way.world.length === 0) {
        continue;
      }
      var distance = lineDistance(way.world, view, sx, sy);
      if (distance < bestDistance) {
        bestDistance = distance;
        bestWay = way;
      }
    }
    if (bestWay === null || bestDistance > radiusPx) {
      return null;
    }
    var vertexIndex = nearestVertex(bestWay.world, view, sx, sy);
    if (vertexIndex < 0) {
      return null;
    }
    return { way_id: bestWay.way_id, vertex_index: vertexIndex };
  }

  function copyRef(ref) {
    if (!ref) {
      return null;
    }
    return { way_id: ref.way_id, vertex_index: ref.vertex_index };
  }

  function assertKind(kind) {
    if (kind !== 'start' && kind !== 'finish') {
      throw new Error('unknown point kind: ' + kind);
    }
  }

  function createSelection() {
    var start = null;
    var finish = null;
    var mode = null;

    return {
      get start() {
        return start;
      },
      get finish() {
        return finish;
      },
      get mode() {
        return mode;
      },
      beginPointMode: function (kind) {
        assertKind(kind);
        mode = kind;
        return mode;
      },
      cancelPointMode: function () {
        mode = null;
        return mode;
      },
      applyPoint: function (kind, ref) {
        assertKind(kind);
        if (kind === 'start') {
          start = copyRef(ref);
        } else {
          finish = copyRef(ref);
        }
        mode = null;
        return kind === 'start' ? start : finish;
      }
    };
  }

  function createRequestGuard() {
    var current = 0;
    var controller = null;

    function abortPending() {
      if (controller === null) {
        return;
      }
      var pending = controller;
      controller = null;
      try {
        pending.abort();
      } catch (error) {
        // A finished request may refuse to abort; that is harmless here.
      }
    }

    return {
      begin: function (makeController) {
        current += 1;
        abortPending();
        controller = typeof makeController === 'function'
          ? makeController()
          : null;
        return { token: current, controller: controller };
      },
      cancel: function () {
        current += 1;
        abortPending();
        return current;
      },
      isCurrent: function (token) {
        return token === current;
      },
      finish: function (token) {
        if (token === current) {
          controller = null;
        }
      }
    };
  }

  var MAX_MANUAL_TASKS = 5;

  function manualMessage(code) {
    if (code === 'limit') {
      return 'Достигнут лимит: ' + MAX_MANUAL_TASKS
        + ' участков. Удалите участок, чтобы добавить новый.';
    }
    if (code === 'different_road') {
      return 'Второй клик должен быть по той же дороге, что и первый.';
    }
    if (code === 'same_vertex') {
      return 'Начало и конец участка должны быть разными вершинами.';
    }
    return 'Не удалось добавить участок.';
  }

  function copySpan(span) {
    return {
      way_id: span.way_id,
      from_vertex: span.from_vertex,
      to_vertex: span.to_vertex
    };
  }

  /*
   * A manual scenario is a depot plus an ordered list of directed spans.
   * Every mutation invalidates the request guard, so a plan that is already in
   * flight can never paint an outdated result over the edited scenario.
   */
  function createManualScenario(options) {
    var opts = options || {};
    var limit = typeof opts.limit === 'number' ? opts.limit : MAX_MANUAL_TASKS;
    var guard = createRequestGuard();
    var onChange = typeof opts.onChange === 'function' ? opts.onChange : null;
    var depot = null;
    var spans = [];
    var pendingStart = null;
    var mode = null;

    function changed() {
      guard.cancel();
      if (onChange) {
        onChange();
      }
    }

    function copyRef(ref) {
      if (!ref) {
        return null;
      }
      return { way_id: ref.way_id, vertex_index: ref.vertex_index };
    }

    function snapshotSpans() {
      return spans.map(copySpan);
    }

    return {
      limit: limit,
      guard: guard,
      get depot() {
        return copyRef(depot);
      },
      get spans() {
        return snapshotSpans();
      },
      get pendingStart() {
        return copyRef(pendingStart);
      },
      get mode() {
        return mode;
      },
      get full() {
        return spans.length >= limit;
      },
      get ready() {
        return !!depot && spans.length > 0 && spans.length <= limit;
      },
      beginDepotMode: function () {
        mode = 'depot';
        pendingStart = null;
        return mode;
      },
      beginSpanMode: function () {
        if (spans.length >= limit) {
          return { ok: false, code: 'limit', message: manualMessage('limit') };
        }
        // Keep an already chosen start: pressing the button again must continue
        // the same span, so the next map click sets the end instead of
        // silently discarding the first click.
        mode = 'span';
        return { ok: true, code: null, message: null };
      },
      cancelMode: function () {
        mode = null;
        pendingStart = null;
        return mode;
      },
      applyDepot: function (ref) {
        depot = copyRef(ref);
        mode = null;
        pendingStart = null;
        changed();
        return copyRef(depot);
      },
      applySpanPoint: function (ref) {
        if (spans.length >= limit) {
          return { status: 'error', code: 'limit', message: manualMessage('limit') };
        }
        if (!pendingStart) {
          pendingStart = copyRef(ref);
          mode = 'span';
          changed();
          return { status: 'started', point: copyRef(pendingStart) };
        }
        if (ref.way_id !== pendingStart.way_id) {
          return {
            status: 'error',
            code: 'different_road',
            message: manualMessage('different_road')
          };
        }
        if (ref.vertex_index === pendingStart.vertex_index) {
          return {
            status: 'error',
            code: 'same_vertex',
            message: manualMessage('same_vertex')
          };
        }
        var span = {
          way_id: pendingStart.way_id,
          from_vertex: pendingStart.vertex_index,
          to_vertex: ref.vertex_index
        };
        spans.push(span);
        pendingStart = null;
        mode = null;
        changed();
        return { status: 'added', span: copySpan(span), index: spans.length - 1 };
      },
      removeSpan: function (index) {
        if (index < 0 || index >= spans.length) {
          return false;
        }
        spans.splice(index, 1);
        pendingStart = null;
        changed();
        return true;
      },
      clear: function () {
        depot = null;
        spans = [];
        pendingStart = null;
        mode = null;
        changed();
      },
      request: function (mapSha256) {
        if (typeof mapSha256 !== 'string' || !mapSha256) {
          return null;
        }
        if (!depot || spans.length < 1 || spans.length > limit) {
          return null;
        }
        return {
          map_sha256: mapSha256,
          depot: { way_id: depot.way_id, vertex_index: depot.vertex_index },
          tasks: snapshotSpans()
        };
      }
    };
  }

  var FLEET_PALETTE = [
    '#38bdf8', '#f472b6', '#a3e635', '#fbbf24', '#c084fc', '#34d399'
  ];

  function fleetColor(index) {
    var position = Number(index);
    if (!isFinite(position) || position < 0) {
      position = 0;
    }
    return FLEET_PALETTE[Math.floor(position) % FLEET_PALETTE.length];
  }

  global.KamchatkaCore = {
    FLEET_PALETTE: FLEET_PALETTE,
    HIT_RADIUS_PX: HIT_RADIUS_PX,
    MAX_MANUAL_TASKS: MAX_MANUAL_TASKS,
    fleetColor: fleetColor,
    pointSegmentDistance: pointSegmentDistance,
    pickPoint: pickPoint,
    createSelection: createSelection,
    createRequestGuard: createRequestGuard,
    createManualScenario: createManualScenario
  };

  if (typeof document === 'undefined' || typeof window === 'undefined') {
    return;
  }

  var canvas = document.getElementById('map');
  var pickStartButton = document.getElementById('pick-start');
  var pickFinishButton = document.getElementById('pick-finish');
  var profileSelect = document.getElementById('profile');
  var calculateButton = document.getElementById('calculate');
  var statusLine = document.getElementById('status');
  var resultBox = document.getElementById('result');
  var resultDistance = document.getElementById('result-distance');
  var resultDuration = document.getElementById('result-duration');
  var fleetPanel = document.getElementById('fleet-panel');
  var fleetMakespan = document.getElementById('fleet-makespan');
  var fleetLegend = document.getElementById('fleet-legend');
  var modeRouteButton = document.getElementById('mode-route');
  var modeManualButton = document.getElementById('mode-manual');
  var routeControls = document.getElementById('route-controls');
  var manualControls = document.getElementById('manual-controls');
  var pickDepotButton = document.getElementById('pick-depot');
  var addSpanButton = document.getElementById('add-span');
  var manualCalculateButton = document.getElementById('manual-calculate');
  var manualClearButton = document.getElementById('manual-clear');
  var manualPanel = document.getElementById('manual-panel');
  var manualDepotLabel = document.getElementById('manual-depot');
  var manualSpansList = document.getElementById('manual-spans');
  var manualHint = document.getElementById('manual-hint');
  var modeClusterButton = document.getElementById('mode-cluster');
  var clusterControls = document.getElementById('cluster-controls');
  var clusterSelect = document.getElementById('cluster-select');
  var clusterPlanButton = document.getElementById('cluster-plan');
  var clusterPanel = document.getElementById('cluster-panel');
  var clusterTitle = document.getElementById('cluster-title');
  var clusterStreetsLabel = document.getElementById('cluster-streets');
  var clusterTasksLabel = document.getElementById('cluster-tasks');
  var clusterLengthLabel = document.getElementById('cluster-length');
  var clusterVolumeLabel = document.getElementById('cluster-volume');
  var clusterTripsLabel = document.getElementById('cluster-trips');
  var clusterUnloadLabel = document.getElementById('cluster-unload');
  var tractorCountInput = document.getElementById('tractor-count');
  var tractorTransitInput = document.getElementById('tractor-transit');
  var tractorServiceInput = document.getElementById('tractor-service');
  var kamazCountInput = document.getElementById('kamaz-count');
  var kamazTransitInput = document.getElementById('kamaz-transit');
  var kamazCapacityInput = document.getElementById('kamaz-capacity');

  if (
    !canvas || !pickStartButton || !pickFinishButton || !profileSelect
    || !calculateButton || !statusLine || !resultBox
    || !resultDistance || !resultDuration
    || !fleetPanel || !fleetMakespan || !fleetLegend
    || !modeRouteButton || !modeManualButton || !routeControls
    || !manualControls || !pickDepotButton || !addSpanButton
    || !manualCalculateButton || !manualClearButton || !manualPanel
    || !manualDepotLabel || !manualSpansList || !manualHint
    || !modeClusterButton || !clusterControls || !clusterSelect
    || !clusterPlanButton || !clusterPanel || !clusterTitle
    || !clusterStreetsLabel || !clusterTasksLabel || !clusterLengthLabel
    || !clusterVolumeLabel || !clusterTripsLabel || !clusterUnloadLabel
    || !tractorCountInput || !tractorTransitInput || !tractorServiceInput
    || !kamazCountInput || !kamazTransitInput || !kamazCapacityInput
  ) {
    return;
  }

  var ctx = canvas.getContext('2d');
  var selection = createSelection();
  var guard = createRequestGuard();
  var manual = createManualScenario({ onChange: onManualChanged });
  var ways = [];
  var wayById = {};
  var projection = null;
  var roadPath = null;
  var routePath = null;
  var fleetPaths = [];
  var fleetDepot = null;
  var manualPaths = [];
  var mapSha256 = '';
  var appMode = 'manual';
  var mapLoaded = false;
  var view = null;
  var busy = false;
  var manualBusy = false;
  var drag = null;
  var clusters = [];
  var clusterPaths = [];
  var clusterExcludedPaths = [];
  var clusterBusy = false;
  var clusterGuard = createRequestGuard();

  function setStatus(text) {
    statusLine.textContent = text;
  }

  function formatDistance(meters) {
    if (typeof meters !== 'number' || !isFinite(meters)) {
      return '—';
    }
    return meters.toFixed(1) + ' м';
  }

  function formatDuration(seconds) {
    if (typeof seconds !== 'number' || !isFinite(seconds)) {
      return '—';
    }
    if (seconds >= 120) {
      return (seconds / 60).toFixed(1) + ' мин (' + seconds.toFixed(0) + ' с)';
    }
    return seconds.toFixed(1) + ' с';
  }

  function showResult(distance, duration) {
    resultDistance.textContent = formatDistance(distance);
    resultDuration.textContent = formatDuration(duration);
    resultBox.hidden = false;
  }

  function hideResult() {
    resultBox.hidden = true;
  }

  function updateCalculateState() {
    calculateButton.disabled = busy || !mapLoaded
      || !selection.start || !selection.finish;
  }

  function spanWorldPoints(span) {
    var way = wayById[span.way_id];
    if (!way || !way.world) {
      return null;
    }
    var from = span.from_vertex;
    var to = span.to_vertex;
    if (from < 0 || to < 0 || !way.world[from] || !way.world[to]) {
      return null;
    }
    var step = from <= to ? 1 : -1;
    var points = [];
    for (var index = from; ; index += step) {
      points.push(way.world[index]);
      if (index === to) {
        break;
      }
    }
    return points;
  }

  function drawArrow(from, to) {
    if (!from || !to) {
      return;
    }
    var angle = Math.atan2(to.y - from.y, to.x - from.x);
    var size = 9;
    ctx.beginPath();
    ctx.moveTo(to.x, to.y);
    ctx.lineTo(
      to.x - size * Math.cos(angle - 0.45),
      to.y - size * Math.sin(angle - 0.45)
    );
    ctx.lineTo(
      to.x - size * Math.cos(angle + 0.45),
      to.y - size * Math.sin(angle + 0.45)
    );
    ctx.closePath();
    ctx.fillStyle = '#22d3ee';
    ctx.fill();
  }

  function rebuildManualPaths() {
    manualPaths = [];
    if (typeof Path2D !== 'function') {
      return;
    }
    var spans = manual.spans;
    for (var index = 0; index < spans.length; index += 1) {
      var points = spanWorldPoints(spans[index]);
      if (!points || points.length < 2) {
        continue;
      }
      var path = new Path2D();
      path.moveTo(points[0].x, points[0].y);
      for (var pointIndex = 1; pointIndex < points.length; pointIndex += 1) {
        path.lineTo(points[pointIndex].x, points[pointIndex].y);
      }
      manualPaths.push({ path: path, points: points });
    }
  }

  function renderManualList() {
    var depot = manual.depot;
    manualDepotLabel.textContent = depot
      ? 'дорога ' + depot.way_id + ', вершина ' + depot.vertex_index
      : 'не выбрана';
    manualSpansList.textContent = '';
    var spans = manual.spans;
    for (var index = 0; index < spans.length; index += 1) {
      var span = spans[index];
      var item = document.createElement('li');
      item.className = 'manual-span-item';
      var label = document.createElement('span');
      label.className = 'manual-span-label';
      label.textContent = (index + 1) + '. дорога ' + span.way_id + ': '
        + span.from_vertex + ' → ' + span.to_vertex;
      var remove = document.createElement('button');
      remove.type = 'button';
      remove.className = 'manual-remove';
      remove.textContent = 'Удалить';
      remove.setAttribute('data-index', String(index));
      remove.addEventListener('click', (function (removeIndex) {
        return function () {
          if (manual.removeSpan(removeIndex)) {
            setStatus('Участок ' + (removeIndex + 1) + ' удалён. '
              + 'Нажмите «Рассчитать уборку» для нового плана.');
          }
        };
      })(index));
      item.appendChild(label);
      item.appendChild(remove);
      manualSpansList.appendChild(item);
    }
    if (manual.full) {
      manualHint.textContent = manualMessage('limit');
    } else if (manual.pendingStart) {
      manualHint.textContent = 'Начало участка выбрано. Кликните конечную точку '
        + 'на той же дороге: направление задаёт порядок кликов.';
    } else {
      manualHint.textContent = 'Лимит — ' + MAX_MANUAL_TASKS
        + ' участков. Участок задаётся двумя кликами по одной дороге.';
    }
  }

  function updateManualUI() {
    pickDepotButton.classList.toggle('active', manual.mode === 'depot');
    addSpanButton.classList.toggle('active', manual.mode === 'span');
    pickDepotButton.setAttribute(
      'aria-pressed', manual.mode === 'depot' ? 'true' : 'false'
    );
    addSpanButton.setAttribute(
      'aria-pressed', manual.mode === 'span' ? 'true' : 'false'
    );
    var ready = mapLoaded && !!mapSha256 && manual.ready;
    manualCalculateButton.disabled = manualBusy || !ready;
    manualClearButton.disabled = manualBusy
      || (!manual.depot && manual.spans.length === 0);
    renderManualList();
  }

  function onManualChanged() {
    manualBusy = false;
    rebuildManualPaths();
    clearFleet();
    updateManualUI();
    render();
  }

  function manualSpanErrorText(outcome) {
    return outcome && outcome.message
      ? outcome.message
      : 'Не удалось добавить участок.';
  }

  function applyManualPick(sx, sy) {
    if (!mapLoaded || !view) {
      return;
    }
    if (!manual.mode) {
      setStatus('В ручном режиме нажмите «Выбрать базу» или «Добавить участок».');
      return;
    }
    var ref = pickPoint(ways, view, sx, sy, HIT_RADIUS_PX);
    if (!ref) {
      setStatus('Клик слишком далеко от дороги — выберите точку ближе к линии.');
      return;
    }
    if (manual.mode === 'depot') {
      manual.applyDepot(ref);
      setStatus('База выбрана: дорога ' + ref.way_id + ', вершина '
        + ref.vertex_index + '.');
      return;
    }
    var outcome = manual.applySpanPoint(ref);
    if (outcome.status === 'started') {
      setStatus('Начало участка: дорога ' + ref.way_id + ', вершина '
        + ref.vertex_index + '. Кликните конечную точку на этой же дороге.');
    } else if (outcome.status === 'error') {
      setStatus(manualSpanErrorText(outcome));
    } else if (outcome.status === 'added') {
      setStatus('Участок ' + (outcome.index + 1) + ' добавлен: дорога '
        + outcome.span.way_id + ', ' + outcome.span.from_vertex + ' → '
        + outcome.span.to_vertex + '.');
    }
    updateManualUI();
    render();
  }

  function describePlanError(payload, status) {
    var error = payload && payload.error ? payload.error : {};
    var code = error.code;
    if (code === 'invalid_plan_request') {
      return 'Неверный ручной сценарий: '
        + (error.message || 'проверьте базу и участки') + '.';
    }
    if (code === 'map_mismatch') {
      return 'Карта изменилась с момента загрузки — обновите страницу '
        + 'и повторите расчёт.';
    }
    if (code === 'hgs_unavailable') {
      return 'Планировщик PyVRP не установлен на сервере — ручной план '
        + 'уборки недоступен.';
    }
    return describeError(payload, status);
  }

  function runManualPlan() {
    if (!mapSha256) {
      setStatus('Хеш карты ещё не получен — дождитесь загрузки карты.');
      return;
    }
    if (!manual.depot) {
      setStatus('Сначала выберите базу одним кликом.');
      return;
    }
    if (manual.spans.length === 0) {
      setStatus('Добавьте хотя бы один участок двумя кликами по одной дороге.');
      return;
    }
    if (manual.spans.length > manual.limit) {
      setStatus(manualMessage('limit'));
      return;
    }
    var requestBody = manual.request(mapSha256);
    if (!requestBody) {
      setStatus('Нельзя рассчитать пустой сценарий.');
      return;
    }
    manualBusy = true;
    clearFleet();
    updateManualUI();
    var pending = manual.guard.begin(function () {
      return typeof global.AbortController === 'function'
        ? new global.AbortController()
        : null;
    });
    setStatus('Считаем ручной план уборки…');

    global.fetch('/api/fleet/plan', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json; charset=utf-8' },
      body: JSON.stringify(requestBody),
      signal: pending.controller ? pending.controller.signal : undefined
    }).then(function (response) {
      return response.json().then(function (payload) {
        return { response: response, payload: payload };
      }).catch(function () {
        return { response: response, payload: null };
      });
    }).then(function (outcome) {
      if (!manual.guard.isCurrent(pending.token)) {
        return;
      }
      var response = outcome.response;
      var payload = outcome.payload;
      if (!response.ok) {
        clearFleet();
        setStatus(describePlanError(payload, response.status));
        return;
      }
      if (!payload || typeof payload !== 'object') {
        clearFleet();
        setStatus('Сервер вернул неожиданный ответ.');
        return;
      }
      if (payload.status === 'no_plan') {
        clearFleet();
        setStatus(
          'План уборки не найден: '
          + (payload.message || 'нет проверенного плана') + '.'
        );
        return;
      }
      if (payload.status === 'complete') {
        applyFleet(payload);
        return;
      }
      clearFleet();
      setStatus('Сервер вернул неожиданный статус плана.');
    }).catch(function (error) {
      if (!manual.guard.isCurrent(pending.token)) {
        return;
      }
      if (error && error.name === 'AbortError') {
        return;
      }
      clearFleet();
      setStatus('Не удалось связаться с сервером.');
    }).then(function () {
      if (!manual.guard.isCurrent(pending.token)) {
        return;
      }
      manualBusy = false;
      manual.guard.finish(pending.token);
      updateManualUI();
    });
  }

  function setMode(mode) {
    if (mode !== 'route' && mode !== 'manual' && mode !== 'cluster') {
      return;
    }
    appMode = mode;
    var isManual = mode === 'manual';
    var isCluster = mode === 'cluster';
    routeControls.hidden = isManual || isCluster;
    manualControls.hidden = !isManual;
    manualPanel.hidden = !isManual;
    clusterControls.hidden = !isCluster;
    modeRouteButton.classList.toggle('active', mode === 'route');
    modeManualButton.classList.toggle('active', isManual);
    modeClusterButton.classList.toggle('active', isCluster);
    modeRouteButton.setAttribute('aria-pressed', mode === 'route' ? 'true' : 'false');
    modeManualButton.setAttribute('aria-pressed', isManual ? 'true' : 'false');
    modeClusterButton.setAttribute('aria-pressed', isCluster ? 'true' : 'false');
    manual.guard.cancel();
    clusterGuard.cancel();
    manualBusy = false;
    clusterBusy = false;
    selection.cancelPointMode();
    if (isManual) {
      // Drop the old A -> B line so it cannot be mistaken for a chosen span.
      clearRoute();
    }
    manual.cancelMode();
    rebuildManualPaths();
    clearFleet();
    if (!isCluster) {
      clusterPaths = [];
      clusterExcludedPaths = [];
      clusterPanel.hidden = true;
    }
    updatePickButtons();
    updateManualUI();
    updateClusterUI();
    render();
    if (isCluster) {
      setStatus(
        clusters.length
          ? 'Режим района: выберите район и настройте машины.'
          : 'Режим района: список районов ещё загружается.'
      );
    } else {
      setStatus(
        isManual
          ? 'Ручной режим: выберите базу одним кликом или добавьте участок.'
          : 'Режим маршрута А → Б.'
      );
    }
  }

  function updatePickButtons() {
    var startActive = selection.mode === 'start';
    var finishActive = selection.mode === 'finish';
    pickStartButton.classList.toggle('active', startActive);
    pickFinishButton.classList.toggle('active', finishActive);
    pickStartButton.setAttribute('aria-pressed', startActive ? 'true' : 'false');
    pickFinishButton.setAttribute('aria-pressed', finishActive ? 'true' : 'false');
  }

  function canvasMetrics() {
    var dpr = global.devicePixelRatio || 1;
    var width = canvas.clientWidth;
    var height = canvas.clientHeight;
    if (!width || !height) {
      width = canvas.width / dpr;
      height = canvas.height / dpr;
    }
    if (!width || !height) {
      return null;
    }
    var deviceWidth = Math.max(1, Math.round(width * dpr));
    var deviceHeight = Math.max(1, Math.round(height * dpr));
    if (canvas.width !== deviceWidth) {
      canvas.width = deviceWidth;
    }
    if (canvas.height !== deviceHeight) {
      canvas.height = deviceHeight;
    }
    return { dpr: dpr, width: width, height: height };
  }

  function projectPoint(lon, lat) {
    if (!projection) {
      return null;
    }
    return {
      x: (lon - projection.centerLon) * projection.cosLat,
      y: -(lat - projection.centerLat)
    };
  }

  function fitView() {
    if (!mapLoaded) {
      return;
    }
    var metrics = canvasMetrics();
    if (!metrics) {
      return;
    }
    var minX = Infinity;
    var minY = Infinity;
    var maxX = -Infinity;
    var maxY = -Infinity;
    for (var wayIndex = 0; wayIndex < ways.length; wayIndex += 1) {
      var points = ways[wayIndex].world;
      for (var pointIndex = 0; pointIndex < points.length; pointIndex += 1) {
        var point = points[pointIndex];
        if (!isFinite(point.x) || !isFinite(point.y)) {
          continue;
        }
        if (point.x < minX) {
          minX = point.x;
        }
        if (point.x > maxX) {
          maxX = point.x;
        }
        if (point.y < minY) {
          minY = point.y;
        }
        if (point.y > maxY) {
          maxY = point.y;
        }
      }
    }
    if (!isFinite(minX) || !isFinite(minY)) {
      return;
    }
    var worldWidth = Math.max(maxX - minX, 1e-9);
    var worldHeight = Math.max(maxY - minY, 1e-9);
    var scale = Math.min(
      metrics.width / worldWidth,
      metrics.height / worldHeight
    ) * 0.9;
    if (!isFinite(scale) || scale <= 0) {
      scale = 1;
    }
    view = {
      scale: scale,
      offsetX: metrics.width / 2 - ((minX + maxX) / 2) * scale,
      offsetY: metrics.height / 2 - ((minY + maxY) / 2) * scale,
      fitScale: scale,
      autoFit: true
    };
  }

  function buildRoadPath() {
    if (typeof Path2D !== 'function') {
      roadPath = null;
      return;
    }
    roadPath = new Path2D();
    for (var wayIndex = 0; wayIndex < ways.length; wayIndex += 1) {
      var points = ways[wayIndex].world;
      var started = false;
      for (var pointIndex = 0; pointIndex < points.length; pointIndex += 1) {
        var point = points[pointIndex];
        if (!isFinite(point.x) || !isFinite(point.y)) {
          started = false;
          continue;
        }
        if (!started) {
          roadPath.moveTo(point.x, point.y);
          started = true;
        } else {
          roadPath.lineTo(point.x, point.y);
        }
      }
    }
  }

  function buildRoutePath(coordinates) {
    if (typeof Path2D !== 'function' || !projection || coordinates.length === 0) {
      return null;
    }
    var path = new Path2D();
    var started = false;
    for (var index = 0; index < coordinates.length; index += 1) {
      var coordinate = coordinates[index];
      if (!Array.isArray(coordinate) || coordinate.length < 2) {
        continue;
      }
      // The API publishes [longitude, latitude]; the projection wants the
      // same order, so the visualisation simply keeps it.
      var longitude = Number(coordinate[0]);
      var latitude = Number(coordinate[1]);
      if (!isFinite(longitude) || !isFinite(latitude)) {
        continue;
      }
      var world = projectPoint(longitude, latitude);
      if (!started) {
        path.moveTo(world.x, world.y);
        started = true;
      } else {
        path.lineTo(world.x, world.y);
      }
    }
    return started ? path : null;
  }

  function drawMarker(ref, color, label) {
    if (!ref || !view) {
      return;
    }
    var way = wayById[ref.way_id];
    if (!way || !way.world[ref.vertex_index]) {
      return;
    }
    var screen = screenPoint(way.world[ref.vertex_index], view);
    if (!isFinite(screen.x) || !isFinite(screen.y)) {
      return;
    }
    ctx.beginPath();
    ctx.arc(screen.x, screen.y, 9, 0, Math.PI * 2);
    ctx.fillStyle = color;
    ctx.fill();
    ctx.lineWidth = 2;
    ctx.strokeStyle = '#0b1120';
    ctx.stroke();
    ctx.fillStyle = '#ffffff';
    ctx.font = 'bold 11px system-ui, -apple-system, Segoe UI, sans-serif';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.fillText(label, screen.x, screen.y);
  }

  function render() {
    if (!view || !ctx) {
      return;
    }
    var metrics = canvasMetrics();
    if (!metrics) {
      return;
    }
    var dpr = metrics.dpr;
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    ctx.fillStyle = '#0b1120';
    ctx.fillRect(0, 0, canvas.width, canvas.height);

    ctx.setTransform(
      dpr * view.scale, 0, 0, dpr * view.scale,
      dpr * view.offsetX, dpr * view.offsetY
    );
    ctx.lineCap = 'round';
    ctx.lineJoin = 'round';
    if (roadPath) {
      ctx.strokeStyle = '#44506b';
      ctx.lineWidth = 1.1 / view.scale;
      ctx.stroke(roadPath);
    }
    if (routePath) {
      ctx.strokeStyle = '#fb923c';
      ctx.lineWidth = 4.5 / view.scale;
      ctx.stroke(routePath);
    }
    for (var fleetIndex = 0; fleetIndex < fleetPaths.length; fleetIndex += 1) {
      var fleetEntry = fleetPaths[fleetIndex];
      ctx.strokeStyle = fleetEntry.color;
      ctx.lineWidth = 4 / view.scale;
      ctx.setLineDash([]);
      for (
        var transitIndex = 0;
        transitIndex < fleetEntry.transit.length;
        transitIndex += 1
      ) {
        ctx.stroke(fleetEntry.transit[transitIndex]);
      }
      ctx.setLineDash([10 / view.scale, 7 / view.scale]);
      for (
        var serviceIndex = 0;
        serviceIndex < fleetEntry.service.length;
        serviceIndex += 1
      ) {
        ctx.stroke(fleetEntry.service[serviceIndex]);
      }
      ctx.setLineDash([]);
    }
    if (appMode === 'manual') {
      ctx.strokeStyle = '#22d3ee';
      ctx.lineWidth = 5 / view.scale;
      ctx.setLineDash([]);
      for (
        var manualIndex = 0;
        manualIndex < manualPaths.length;
        manualIndex += 1
      ) {
        ctx.stroke(manualPaths[manualIndex].path);
      }
    }
    if (appMode === 'cluster') {
      ctx.strokeStyle = '#38bdf8';
      ctx.lineWidth = 3 / view.scale;
      ctx.setLineDash([]);
      for (
        var clusterIndex = 0;
        clusterIndex < clusterPaths.length;
        clusterIndex += 1
      ) {
        ctx.stroke(clusterPaths[clusterIndex]);
      }
      if (clusterExcludedPaths.length) {
        ctx.strokeStyle = '#f87171';
        ctx.lineWidth = 3 / view.scale;
        ctx.setLineDash([6 / view.scale, 4 / view.scale]);
        for (
          var excludedIndex = 0;
          excludedIndex < clusterExcludedPaths.length;
          excludedIndex += 1
        ) {
          ctx.stroke(clusterExcludedPaths[excludedIndex]);
        }
        ctx.setLineDash([]);
      }
    }

    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    if (appMode === 'manual') {
      for (var arrowIndex = 0; arrowIndex < manualPaths.length; arrowIndex += 1) {
        var arrowPoints = manualPaths[arrowIndex].points;
        if (arrowPoints.length >= 2) {
          drawArrow(
            screenPoint(arrowPoints[arrowPoints.length - 2], view),
            screenPoint(arrowPoints[arrowPoints.length - 1], view)
          );
        }
      }
      drawMarker(manual.depot, '#facc15', 'Д');
      drawMarker(manual.pendingStart, '#22d3ee', '1');
    } else if (appMode === 'cluster') {
      drawMarker(fleetDepot, '#facc15', 'Д');
    } else {
      drawMarker(fleetDepot, '#facc15', 'Д');
      drawMarker(selection.start, '#22c55e', 'A');
      drawMarker(selection.finish, '#ef4444', 'Б');
    }
  }

  function clearRoute() {
    routePath = null;
    hideResult();
  }

  function invalidateRoute() {
    guard.cancel();
    busy = false;
    clearRoute();
    updateCalculateState();
  }

  function applyPick(sx, sy) {
    if (appMode === 'manual') {
      applyManualPick(sx, sy);
      return;
    }
    if (appMode === 'cluster') {
      setStatus(
        'В режиме района карта не выбирается кликами: выберите район '
        + 'и нажмите «Построить план района».'
      );
      return;
    }
    if (!selection.mode) {
      setStatus('Сначала нажмите «Выбрать старт» или «Выбрать финиш».');
      return;
    }
    if (!mapLoaded || !view) {
      return;
    }
    var kind = selection.mode;
    var ref = pickPoint(ways, view, sx, sy, HIT_RADIUS_PX);
    if (!ref) {
      setStatus('Клик слишком далеко от дороги — выберите точку ближе к линии.');
      return;
    }
    selection.applyPoint(kind, ref);
    invalidateRoute();
    updatePickButtons();
    render();
    if (kind === 'start') {
      setStatus('Точка А поставлена. Выберите финиш или нажмите «Рассчитать».');
    } else {
      setStatus('Точка Б поставлена. Нажмите «Рассчитать».');
    }
  }

  function showRoute(payload) {
    var coordinates = Array.isArray(payload.coordinates) ? payload.coordinates : [];
    routePath = buildRoutePath(coordinates);
    showResult(payload.distance_m, payload.duration_s);
    render();
    setStatus('Маршрут построен.');
  }

  function describeError(payload, status) {
    var error = payload && payload.error ? payload.error : {};
    var code = error.code;
    if (
      code === 'invalid_json' || code === 'invalid_request'
      || code === 'unknown_profile' || code === 'invalid_reference'
    ) {
      return 'Неверный запрос: ' + (error.message || code) + '.';
    }
    if (code === 'inconclusive_search') {
      return 'Поиск остановлен: строгие ограничения дорог не позволяют '
        + 'подтвердить маршрут.';
    }
    if (code === 'state_limit_exceeded') {
      return 'Превышен лимит состояний поиска — маршрут не подтверждён.';
    }
    if (code === 'method_not_allowed' || code === 'not_found') {
      return 'Сервер не поддерживает этот запрос.';
    }
    return 'Ошибка сервера (HTTP ' + status + ').';
  }

  function calculateRoute() {
    if (!selection.start || !selection.finish) {
      setStatus('Выберите старт и финиш на карте.');
      return;
    }
    if (!profileSelect.value) {
      setStatus('Профиль ещё не загружен.');
      return;
    }
    busy = true;
    clearRoute();
    updateCalculateState();
    var pending = guard.begin(function () {
      return typeof global.AbortController === 'function'
        ? new global.AbortController()
        : null;
    });
    setStatus('Считаем маршрут…');

    var requestBody = {
      profile_id: profileSelect.value,
      start: {
        way_id: selection.start.way_id,
        vertex_index: selection.start.vertex_index
      },
      finish: {
        way_id: selection.finish.way_id,
        vertex_index: selection.finish.vertex_index
      }
    };

    global.fetch('/api/route', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json; charset=utf-8' },
      body: JSON.stringify(requestBody),
      signal: pending.controller ? pending.controller.signal : undefined
    }).then(function (response) {
      return response.json().then(function (payload) {
        return { response: response, payload: payload };
      }).catch(function () {
        return { response: response, payload: null };
      });
    }).then(function (outcome) {
      if (!guard.isCurrent(pending.token)) {
        return;
      }
      var response = outcome.response;
      var payload = outcome.payload;
      if (!response.ok) {
        setStatus(describeError(payload, response.status));
        return;
      }
      if (!payload || typeof payload !== 'object') {
        setStatus('Сервер вернул неожиданный ответ.');
        return;
      }
      if (payload.status === 'no_route') {
        setStatus('Маршрут не найден: точки недостижимы по правилам дорог.');
        return;
      }
      if (payload.status === 'complete') {
        showRoute(payload);
        return;
      }
      setStatus('Сервер вернул неожиданный статус маршрута.');
    }).catch(function (error) {
      if (!guard.isCurrent(pending.token)) {
        return;
      }
      if (error && error.name === 'AbortError') {
        return;
      }
      setStatus('Не удалось связаться с сервером.');
    }).then(function () {
      if (!guard.isCurrent(pending.token)) {
        return;
      }
      busy = false;
      guard.finish(pending.token);
      updateCalculateState();
    });
  }

  function clearFleet() {
    fleetPaths = [];
    fleetDepot = null;
    fleetPanel.hidden = true;
    fleetLegend.textContent = '';
    fleetMakespan.textContent = '—';
    render();
  }

  function legendItem(vehicle, color) {
    var item = document.createElement('li');
    item.className = 'fleet-legend-item';
    var swatch = document.createElement('span');
    swatch.className = 'fleet-swatch';
    swatch.style.background = color;
    var label = document.createElement('span');
    var tasks = Array.isArray(vehicle.task_ids) ? vehicle.task_ids.join(', ') : '';
    label.textContent = (vehicle.vehicle_id || 'машина') + ' — '
      + formatDistance(vehicle.distance_m) + ', '
      + formatDuration(vehicle.total_s)
      + (tasks ? ' (' + tasks + ')' : '');
    item.appendChild(swatch);
    item.appendChild(label);
    return item;
  }

  function applyFleet(payload) {
    fleetPaths = [];
    fleetDepot = null;
    var depot = payload.depot;
    if (depot && typeof depot.way_id === 'number') {
      fleetDepot = { way_id: depot.way_id, vertex_index: depot.vertex_index };
    }
    var vehicles = Array.isArray(payload.vehicles) ? payload.vehicles : [];
    fleetLegend.textContent = '';
    for (var index = 0; index < vehicles.length; index += 1) {
      var vehicle = vehicles[index] || {};
      var transitList = [];
      var serviceList = [];
      var steps = Array.isArray(vehicle.steps) ? vehicle.steps : [];
      for (var stepIndex = 0; stepIndex < steps.length; stepIndex += 1) {
        var step = steps[stepIndex] || {};
        var coordinates = Array.isArray(step.coordinates) ? step.coordinates : [];
        var path = buildRoutePath(coordinates);
        if (!path) {
          continue;
        }
        if (step.mode === 'service') {
          serviceList.push(path);
        } else {
          transitList.push(path);
        }
      }
      var color = fleetColor(index);
      fleetPaths.push({
        vehicle_id: vehicle.vehicle_id,
        color: color,
        transit: transitList,
        service: serviceList
      });
      fleetLegend.appendChild(legendItem(vehicle, color));
    }
    fleetMakespan.textContent = formatDuration(payload.makespan_s);
    fleetPanel.hidden = false;
    render();
    setStatus(
      'План уборки построен: ' + vehicles.length + ' рейс(а), самое долгое '
      + formatDuration(payload.makespan_s) + '.'
    );
  }

  function formatVolume(cubicMeters) {
    if (typeof cubicMeters !== 'number' || !isFinite(cubicMeters)) {
      return '—';
    }
    return cubicMeters.toFixed(1) + ' м³';
  }

  function buildClusterPaths(lines, excluded) {
    clusterPaths = [];
    clusterExcludedPaths = [];
    if (typeof Path2D !== 'function' || !projection) {
      return;
    }
    for (var lineIndex = 0; lineIndex < lines.length; lineIndex += 1) {
      var line = lines[lineIndex];
      if (!Array.isArray(line) || line.length < 2) {
        continue;
      }
      var path = buildRoutePath(line);
      if (path) {
        clusterPaths.push(path);
      }
    }
    if (Array.isArray(excluded)) {
      for (var skipIndex = 0; skipIndex < excluded.length; skipIndex += 1) {
        var entry = excluded[skipIndex];
        var skipLine = entry && Array.isArray(entry.line) ? entry.line : null;
        if (!skipLine || skipLine.length < 2) {
          continue;
        }
        var skipPath = buildRoutePath(skipLine);
        if (skipPath) {
          clusterExcludedPaths.push(skipPath);
        }
      }
    }
  }

  function fitCluster(coordinates) {
    if (!projection || !Array.isArray(coordinates) || coordinates.length === 0) {
      return;
    }
    var metrics = canvasMetrics();
    if (!metrics) {
      return;
    }
    var minX = Infinity;
    var minY = Infinity;
    var maxX = -Infinity;
    var maxY = -Infinity;
    for (var index = 0; index < coordinates.length; index += 1) {
      var coordinate = coordinates[index];
      if (!Array.isArray(coordinate) || coordinate.length < 2) {
        continue;
      }
      var world = projectPoint(Number(coordinate[0]), Number(coordinate[1]));
      if (!world || !isFinite(world.x) || !isFinite(world.y)) {
        continue;
      }
      if (world.x < minX) minX = world.x;
      if (world.x > maxX) maxX = world.x;
      if (world.y < minY) minY = world.y;
      if (world.y > maxY) maxY = world.y;
    }
    if (!isFinite(minX) || !isFinite(minY)) {
      return;
    }
    var worldWidth = Math.max(maxX - minX, 1e-9);
    var worldHeight = Math.max(maxY - minY, 1e-9);
    var scale = Math.min(
      metrics.width / worldWidth,
      metrics.height / worldHeight
    ) * 0.85;
    if (!isFinite(scale) || scale <= 0) {
      scale = 1;
    }
    view = {
      scale: scale,
      offsetX: metrics.width / 2 - ((minX + maxX) / 2) * scale,
      offsetY: metrics.height / 2 - ((minY + maxY) / 2) * scale,
      fitScale: scale,
      autoFit: true
    };
  }

  function describeClusterError(payload, status) {
    var error = payload && payload.error ? payload.error : {};
    var code = error.code;
    if (code === 'invalid_cluster') {
      return 'Не удалось выбрать район: '
        + (error.message || 'проверьте улицы') + '.';
    }
    if (code === 'cluster_too_large') {
      return 'Район слишком большой для расчёта: '
        + (error.message || 'выберите меньше улиц') + '.';
    }
    if (code === 'invalid_request') {
      return 'Проверьте машины: ' + (error.message || 'неверные параметры') + '.';
    }
    if (code === 'map_mismatch') {
      return 'Карта изменилась с момента загрузки — обновите страницу.';
    }
    if (code === 'hgs_unavailable') {
      return 'Планировщик PyVRP не установлен на сервере — план района недоступен.';
    }
    if (code === 'inconclusive_search' || code === 'state_limit_exceeded') {
      return 'Планировщик не успел найти проверенный план: выберите меньший район.';
    }
    return describeError(payload, status);
  }

  function updateClusterUI() {
    clusterPlanButton.disabled = clusterBusy || !mapLoaded || !mapSha256
      || !clusterSelect.value;
    clusterSelect.disabled = clusters.length === 0;
  }

  function representClusterVehicles() {
    var vehicles = [];
    var tractorCount = Number(tractorCountInput.value);
    if (isFinite(tractorCount) && tractorCount > 0) {
      vehicles.push({
        kind: 'tractor',
        count: Math.min(10, Math.round(tractorCount)),
        transit_speed_kmh: Number(tractorTransitInput.value) || 25,
        service_speed_kmh: Number(tractorServiceInput.value) || 10
      });
    }
    var kamazCount = Number(kamazCountInput.value);
    if (isFinite(kamazCount) && kamazCount > 0) {
      vehicles.push({
        kind: 'kamaz',
        count: Math.min(10, Math.round(kamazCount)),
        transit_speed_kmh: Number(kamazTransitInput.value) || 45,
        capacity_m3: Number(kamazCapacityInput.value) || 12
      });
    }
    return vehicles;
  }

  function applyClusterSummary(payload) {
    var cluster = payload && payload.cluster ? payload.cluster : {};
    clusterTitle.textContent = cluster.title || '—';
    var streets = Array.isArray(cluster.streets) ? cluster.streets : [];
    clusterStreetsLabel.textContent = streets.length ? streets.join(', ') : '—';
    clusterTasksLabel.textContent = typeof cluster.task_count === 'number'
      ? String(cluster.task_count) : '—';
    clusterLengthLabel.textContent = typeof cluster.total_length_m === 'number'
      ? formatDistance(cluster.total_length_m) : '—';
    var haul = payload && payload.haul ? payload.haul : null;
    if (haul && haul.status === 'complete') {
      clusterVolumeLabel.textContent = formatVolume(haul.total_volume_m3);
      clusterTripsLabel.textContent = String(haul.trip_count);
      clusterUnloadLabel.textContent = formatDuration(haul.total_unload_s);
    } else {
      clusterVolumeLabel.textContent = '—';
      clusterTripsLabel.textContent = '0';
      clusterUnloadLabel.textContent = '—';
    }
    clusterPanel.hidden = false;
  }

  function applyClusterPlan(payload) {
    var cluster = payload && payload.cluster ? payload.cluster : {};
    var lines = Array.isArray(cluster.lines) && cluster.lines.length
      ? cluster.lines
      : (Array.isArray(cluster.geometry) ? [cluster.geometry] : []);
    buildClusterPaths(lines, cluster.excluded);
    applyFleet(payload);
    if (Array.isArray(cluster.geometry) && cluster.geometry.length) {
      fitCluster(cluster.geometry);
    }
    applyClusterSummary(payload);
    render();
    var skipNote = '';
    if (typeof cluster.excluded_count === 'number' && cluster.excluded_count > 0) {
      skipNote = ' ' + cluster.excluded_count
        + ' участок(ка) с запретом поворота не вошёл в план (красная штриховка).';
    }
    setStatus(
      'План района готов: ' + (payload.vehicles ? payload.vehicles.length : 0)
      + ' рейс(а), вся уборка за ' + formatDuration(payload.makespan_s) + '.'
      + skipNote
    );
  }

  function runClusterPlan() {
    if (!mapSha256) {
      setStatus('Хеш карты ещё не получен — дождитесь загрузки карты.');
      return;
    }
    var clusterId = clusterSelect.value;
    if (!clusterId) {
      setStatus('Выберите район из списка.');
      return;
    }
    var vehicles = representClusterVehicles();
    if (vehicles.length === 0) {
      setStatus('Добавьте хотя бы один трактор или камаз.');
      return;
    }
    var hasPlow = false;
    for (var index = 0; index < vehicles.length; index += 1) {
      if (vehicles[index].kind === 'tractor') {
        hasPlow = true;
      }
    }
    if (!hasPlow) {
      setStatus('Для уборки нужен хотя бы один трактор.');
      return;
    }
    clusterBusy = true;
    clusterPaths = [];
    clusterExcludedPaths = [];
    clusterPanel.hidden = true;
    clearFleet();
    updateClusterUI();
    var pending = clusterGuard.begin(function () {
      return typeof global.AbortController === 'function'
        ? new global.AbortController()
        : null;
    });
    setStatus('Считаем план района ' + clusterId + '…');

    global.fetch('/api/plan/cluster', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json; charset=utf-8' },
      body: JSON.stringify({
        map_sha256: mapSha256,
        cluster_id: clusterId,
        vehicles: vehicles
      }),
      signal: pending.controller ? pending.controller.signal : undefined
    }).then(function (response) {
      return response.json().then(function (payload) {
        return { response: response, payload: payload };
      }).catch(function () {
        return { response: response, payload: null };
      });
    }).then(function (outcome) {
      if (!clusterGuard.isCurrent(pending.token)) {
        return;
      }
      var response = outcome.response;
      var payload = outcome.payload;
      if (!response.ok) {
        clearFleet();
        setStatus(describeClusterError(payload, response.status));
        return;
      }
      if (!payload || typeof payload !== 'object') {
        clearFleet();
        setStatus('Сервер вернул неожиданный ответ.');
        return;
      }
      if (payload.status === 'no_plan') {
        clearFleet();
        setStatus(
          'План района не найден: '
          + (payload.message || 'нет проверенного плана') + '. '
          + 'Попробуйте выбрать другую улицу, уменьшить число тракторов '
          + 'или добавить ещё технику.'
        );
        return;
      }
      if (payload.status === 'complete') {
        applyClusterPlan(payload);
        return;
      }
      clearFleet();
      setStatus('Сервер вернул неожиданный статус плана.');
    }).catch(function (error) {
      if (!clusterGuard.isCurrent(pending.token)) {
        return;
      }
      if (error && error.name === 'AbortError') {
        return;
      }
      clearFleet();
      setStatus('Не удалось связаться с сервером.');
    }).then(function () {
      if (!clusterGuard.isCurrent(pending.token)) {
        return;
      }
      clusterBusy = false;
      clusterGuard.finish(pending.token);
      updateClusterUI();
    });
  }

  function loadClusters() {
    return global.fetch('/api/clusters').then(function (response) {
      if (!response.ok) {
        throw new Error('clusters request failed');
      }
      return response.json();
    }).then(function (payload) {
      var list = payload && Array.isArray(payload.clusters) ? payload.clusters : [];
      clusters = list;
      clusterSelect.textContent = '';
      if (list.length === 0) {
        var empty = document.createElement('option');
        empty.value = '';
        empty.textContent = 'Нет районов';
        clusterSelect.appendChild(empty);
      }
      for (var index = 0; index < list.length; index += 1) {
        var record = list[index];
        var option = document.createElement('option');
        option.value = record.cluster_id;
        var streets = Array.isArray(record.streets) ? record.streets : [];
        option.textContent = (record.label || record.cluster_id)
          + (streets.length > 1 ? ' (' + streets.length + ' улиц)' : '');
        clusterSelect.appendChild(option);
      }
      var preferred = 'lenina';
      var found = false;
      for (var check = 0; check < list.length; check += 1) {
        if (list[check].cluster_id === preferred) {
          clusterSelect.value = preferred;
          found = true;
          break;
        }
      }
      if (!found && list.length > 0) {
        clusterSelect.value = list[0].cluster_id;
      }
      clusterSelect.disabled = list.length === 0;
      updateClusterUI();
    }).catch(function () {
      clusterSelect.textContent = '';
      var option = document.createElement('option');
      option.value = '';
      option.textContent = 'Не удалось загрузить районы';
      clusterSelect.appendChild(option);
      clusterSelect.disabled = true;
      updateClusterUI();
    });
  }

  function loadProfiles() {
    return global.fetch('/api/profiles').then(function (response) {
      return response.json();
    }).then(function (profiles) {
      if (!Array.isArray(profiles) || profiles.length === 0) {
        throw new Error('empty profile list');
      }
      profileSelect.textContent = '';
      for (var index = 0; index < profiles.length; index += 1) {
        var profile = profiles[index];
        var option = document.createElement('option');
        option.value = profile.id;
        option.textContent = profile.name
          + ' (' + profile.transit_speed_kmh + ' км/ч)';
        profileSelect.appendChild(option);
      }
      profileSelect.disabled = false;
      updateCalculateState();
    }).catch(function () {
      profileSelect.disabled = true;
      setStatus('Не удалось загрузить профили машин.');
    });
  }

  function loadMap() {
    return global.fetch('/api/map').then(function (response) {
      if (!response.ok) {
        throw new Error('map request failed');
      }
      return response.json();
    }).then(function (documentPayload) {
      var center = documentPayload.center;
      if (!Array.isArray(center) || center.length < 2) {
        throw new Error('map has no center');
      }
      projection = {
        centerLon: Number(center[0]),
        centerLat: Number(center[1]),
        cosLat: Math.cos(Number(center[1]) * Math.PI / 180)
      };
      if (!isFinite(projection.cosLat) || projection.cosLat <= 0) {
        projection.cosLat = 1;
      }
      ways = [];
      wayById = {};
      var sourceWays = Array.isArray(documentPayload.ways)
        ? documentPayload.ways
        : [];
      for (var wayIndex = 0; wayIndex < sourceWays.length; wayIndex += 1) {
        var source = sourceWays[wayIndex];
        if (!source || !Array.isArray(source.vertices)) {
          continue;
        }
        var world = [];
        for (var pointIndex = 0; pointIndex < source.vertices.length; pointIndex += 1) {
          var vertex = source.vertices[pointIndex] || [];
          var longitude = Number(vertex[0]);
          var latitude = Number(vertex[1]);
          if (!isFinite(longitude) || !isFinite(latitude)) {
            world.push({ x: NaN, y: NaN });
            continue;
          }
          // Keep one entry per original vertex so that `vertex_index` stays
          // the index in the served array.
          world.push(projectPoint(longitude, latitude));
        }
        var way = { way_id: source.way_id, world: world };
        ways.push(way);
        wayById[source.way_id] = way;
      }
      mapSha256 = typeof documentPayload.map_sha256 === 'string'
        ? documentPayload.map_sha256
        : '';
      mapLoaded = true;
      buildRoadPath();
      fitView();
      rebuildManualPaths();
      updateManualUI();
      updateClusterUI();
      render();
      updateCalculateState();
      if (appMode === 'manual') {
        setStatus('Карта загружена. Выберите базу одним кликом.');
      } else if (appMode === 'cluster') {
        setStatus('Карта загружена. Выберите район и настройте машины.');
      } else {
        setStatus('Карта загружена. Выберите старт и финиш.');
      }
    }).catch(function () {
      setStatus('Не удалось загрузить карту.');
    });
  }

  modeRouteButton.addEventListener('click', function () {
    setMode('route');
  });

  modeManualButton.addEventListener('click', function () {
    setMode('manual');
  });

  modeClusterButton.addEventListener('click', function () {
    setMode('cluster');
  });

  clusterPlanButton.addEventListener('click', runClusterPlan);

  clusterSelect.addEventListener('change', function () {
    updateClusterUI();
    setStatus('Район выбран — нажмите «Построить план района».');
  });

  pickDepotButton.addEventListener('click', function () {
    manual.beginDepotMode();
    updateManualUI();
    render();
    setStatus('Кликните по дороге, чтобы выбрать базу.');
  });

  addSpanButton.addEventListener('click', function () {
    var outcome = manual.beginSpanMode();
    if (outcome && outcome.ok === false) {
      setStatus(manualMessage('limit'));
      updateManualUI();
      return;
    }
    updateManualUI();
    render();
    if (manual.pendingStart) {
      setStatus(
        'Начало участка уже выбрано (дорога '
        + manual.pendingStart.way_id + ', вершина '
        + manual.pendingStart.vertex_index
        + '). Кликните конечную точку на этой же дороге.'
      );
      return;
    }
    setStatus(
      'Кликните начало участка, затем его конец на той же дороге. '
      + 'Порядок кликов задаёт направление.'
    );
  });

  manualCalculateButton.addEventListener('click', runManualPlan);

  manualClearButton.addEventListener('click', function () {
    manual.clear();
    setStatus('Ручной сценарий очищен. Выберите базу и участки заново.');
  });

  pickStartButton.addEventListener('click', function () {
    selection.beginPointMode('start');
    updatePickButtons();
    setStatus('Кликните по дороге, чтобы поставить точку А.');
  });

  pickFinishButton.addEventListener('click', function () {
    selection.beginPointMode('finish');
    updatePickButtons();
    setStatus('Кликните по дороге, чтобы поставить точку Б.');
  });

  profileSelect.addEventListener('change', function () {
    invalidateRoute();
    setStatus('Профиль изменён — нажмите «Рассчитать».');
  });

  calculateButton.addEventListener('click', calculateRoute);

  document.addEventListener('keydown', function (event) {
    if (event.key === 'Escape') {
      if (appMode === 'manual') {
        manual.cancelMode();
        updateManualUI();
        render();
        setStatus('Выбор точки отменён.');
        return;
      }
      selection.cancelPointMode();
      updatePickButtons();
      setStatus('Выбор точки отменён.');
    }
  });

  canvas.addEventListener('pointerdown', function (event) {
    if (event.button !== undefined && event.button !== 0) {
      return;
    }
    drag = {
      pointerId: event.pointerId,
      startX: event.clientX,
      startY: event.clientY,
      lastX: event.clientX,
      lastY: event.clientY,
      moved: false
    };
    if (canvas.setPointerCapture) {
      try {
        canvas.setPointerCapture(event.pointerId);
      } catch (error) {
        // Pointer capture is an optimisation; a failure must not break a click.
      }
    }
  });

  canvas.addEventListener('pointermove', function (event) {
    if (!drag || event.pointerId !== drag.pointerId) {
      return;
    }
    var deltaX = event.clientX - drag.lastX;
    var deltaY = event.clientY - drag.lastY;
    if (!drag.moved) {
      var totalX = event.clientX - drag.startX;
      var totalY = event.clientY - drag.startY;
      if (Math.hypot(totalX, totalY) > 4) {
        drag.moved = true;
      }
    }
    if (drag.moved && view) {
      view.offsetX += deltaX;
      view.offsetY += deltaY;
      view.autoFit = false;
      render();
    }
    drag.lastX = event.clientX;
    drag.lastY = event.clientY;
  });

  function endDrag(event) {
    if (!drag || event.pointerId !== drag.pointerId) {
      return;
    }
    var wasClick = !drag.moved;
    var rect = canvas.getBoundingClientRect();
    var sx = event.clientX - rect.left;
    var sy = event.clientY - rect.top;
    drag = null;
    if (wasClick) {
      applyPick(sx, sy);
    }
  }

  canvas.addEventListener('pointerup', endDrag);
  canvas.addEventListener('pointercancel', function (event) {
    if (drag && event.pointerId === drag.pointerId) {
      drag = null;
    }
  });

  canvas.addEventListener('wheel', function (event) {
    if (!mapLoaded || !view) {
      return;
    }
    event.preventDefault();
    var rect = canvas.getBoundingClientRect();
    var sx = event.clientX - rect.left;
    var sy = event.clientY - rect.top;
    var factor = Math.exp(-event.deltaY * 0.0015);
    var minScale = view.fitScale * 0.25;
    var maxScale = view.fitScale * 2000;
    var nextScale = view.scale * factor;
    if (nextScale < minScale) {
      nextScale = minScale;
    }
    if (nextScale > maxScale) {
      nextScale = maxScale;
    }
    if (nextScale === view.scale) {
      return;
    }
    var worldX = (sx - view.offsetX) / view.scale;
    var worldY = (sy - view.offsetY) / view.scale;
    view.offsetX = sx - worldX * nextScale;
    view.offsetY = sy - worldY * nextScale;
    view.scale = nextScale;
    view.autoFit = false;
    render();
  }, { passive: false });

  function onResize() {
    if (!mapLoaded) {
      return;
    }
    if (!view || view.autoFit) {
      fitView();
    }
    render();
  }

  if (typeof global.ResizeObserver === 'function') {
    new global.ResizeObserver(function () {
      onResize();
    }).observe(canvas);
  } else {
    global.addEventListener('resize', onResize);
  }

  function boot() {
    updatePickButtons();
    updateCalculateState();
    updateManualUI();
    updateClusterUI();
    setStatus('Загрузка карты…');
    loadProfiles();
    loadClusters();
    loadMap();
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', boot, { once: true });
  } else {
    boot();
  }
})(typeof globalThis !== 'undefined' ? globalThis : this);
