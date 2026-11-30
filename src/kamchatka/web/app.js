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

  global.KamchatkaCore = {
    HIT_RADIUS_PX: HIT_RADIUS_PX,
    pointSegmentDistance: pointSegmentDistance,
    pickPoint: pickPoint,
    createSelection: createSelection,
    createRequestGuard: createRequestGuard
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

  if (
    !canvas || !pickStartButton || !pickFinishButton || !profileSelect
    || !calculateButton || !statusLine || !resultBox
    || !resultDistance || !resultDuration
  ) {
    return;
  }

  var ctx = canvas.getContext('2d');
  var selection = createSelection();
  var guard = createRequestGuard();
  var ways = [];
  var wayById = {};
  var projection = null;
  var roadPath = null;
  var routePath = null;
  var mapLoaded = false;
  var view = null;
  var busy = false;
  var drag = null;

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

    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    drawMarker(selection.start, '#22c55e', 'A');
    drawMarker(selection.finish, '#ef4444', 'Б');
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
      mapLoaded = true;
      buildRoadPath();
      fitView();
      render();
      updateCalculateState();
      setStatus('Карта загружена. Выберите старт и финиш.');
    }).catch(function () {
      setStatus('Не удалось загрузить карту.');
    });
  }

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
    setStatus('Загрузка карты…');
    loadProfiles();
    loadMap();
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', boot, { once: true });
  } else {
    boot();
  }
})(typeof globalThis !== 'undefined' ? globalThis : this);
