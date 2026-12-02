'use strict';

/*
 * Node.js checks for the DOM-free core of src/kamchatka/web/app.js.
 *
 * The script prints one JSON object `{"checks": [...]}` and exits non-zero
 * when any check fails, so the Python test can report the exact failure.
 */

var path = require('path');

require(path.resolve(__dirname, '..', 'src', 'kamchatka', 'web', 'app.js'));

var core = globalThis.KamchatkaCore;
if (!core) {
  console.error('app.js did not export KamchatkaCore');
  process.exit(1);
}

var checks = [];

function record(name, body) {
  try {
    body();
    checks.push({ name: name, passed: true });
  } catch (error) {
    checks.push({
      name: name,
      passed: false,
      error: String((error && error.stack) || error)
    });
  }
}

function assert(condition, message) {
  if (!condition) {
    throw new Error(message);
  }
}

function assertEqual(actual, expected, label) {
  if (actual !== expected) {
    throw new Error(label + ': expected ' + expected + ', got ' + actual);
  }
}

function assertClose(actual, expected, label) {
  if (!(Math.abs(actual - expected) < 1e-9)) {
    throw new Error(label + ': expected ' + expected + ', got ' + actual);
  }
}

var identityView = { scale: 1, offsetX: 0, offsetY: 0 };

record('pointSegmentDistance covers the whole segment', function () {
  assertClose(core.pointSegmentDistance(5, 3, 0, 0, 10, 0), 3, 'middle');
  assertClose(core.pointSegmentDistance(-2, 0, 0, 0, 10, 0), 2, 'before');
  assertClose(core.pointSegmentDistance(12, 0, 0, 0, 10, 0), 2, 'after');
});

record('pickPoint rejects clicks far from every road', function () {
  var ways = [{ way_id: 7, world: [{ x: 0, y: 0 }, { x: 10, y: 0 }] }];
  assertEqual(core.pickPoint(ways, identityView, 5, 60, 12), null, 'far click');
});

record('pickPoint finds the nearest line and its nearest vertex', function () {
  var ways = [
    { way_id: 10, world: [{ x: 0, y: 0 }, { x: 100, y: 0 }, { x: 200, y: 0 }] },
    { way_id: 20, world: [{ x: 0, y: 40 }, { x: 200, y: 40 }] }
  ];

  var nearFirst = core.pickPoint(ways, identityView, 6, 2, 12);
  assert(nearFirst, 'expected a pick near the first line');
  assertEqual(nearFirst.way_id, 10, 'nearest way');
  assertEqual(nearFirst.vertex_index, 0, 'nearest vertex of way 10');

  var nearThird = core.pickPoint(ways, identityView, 194, 3, 12);
  assert(nearThird, 'expected a pick near the third vertex');
  assertEqual(nearThird.way_id, 10, 'nearest way');
  assertEqual(nearThird.vertex_index, 2, 'nearest vertex of way 10');

  var nearSecondLine = core.pickPoint(ways, identityView, 8, 43, 12);
  assert(nearSecondLine, 'expected a pick near the second line');
  assertEqual(nearSecondLine.way_id, 20, 'nearest way');
  assertEqual(nearSecondLine.vertex_index, 0, 'nearest vertex of way 20');
});

record('pickPoint separates neighbouring vertices at zoom', function () {
  var ways = [
    { way_id: 27242767, world: [{ x: 0, y: 0 }, { x: 0.0005, y: 0 }] }
  ];
  var view = { scale: 100000, offsetX: 50, offsetY: 50 };
  var start = core.pickPoint(ways, view, 51, 50, 12);
  var finish = core.pickPoint(ways, view, 99, 50, 12);
  assert(start, 'expected the start pick to hit the line');
  assert(finish, 'expected the finish pick to hit the line');
  assertEqual(start.vertex_index, 0, 'start vertex');
  assertEqual(finish.vertex_index, 1, 'finish vertex');
});

record('selection changes only the requested point', function () {
  var selection = core.createSelection();
  selection.beginPointMode('start');
  selection.applyPoint('start', { way_id: 1, vertex_index: 0 });
  selection.beginPointMode('finish');
  selection.applyPoint('finish', { way_id: 2, vertex_index: 3 });
  selection.beginPointMode('finish');
  selection.applyPoint('finish', { way_id: 4, vertex_index: 5 });

  assert(selection.start, 'start must stay set');
  assertEqual(selection.start.way_id, 1, 'start way');
  assertEqual(selection.start.vertex_index, 0, 'start vertex');
  assertEqual(selection.finish.way_id, 4, 'finish way');
  assertEqual(selection.finish.vertex_index, 5, 'finish vertex');
  assertEqual(selection.mode, null, 'mode resets after a pick');

  selection.beginPointMode('start');
  selection.applyPoint('start', { way_id: 6, vertex_index: 7 });
  assertEqual(selection.finish.way_id, 4, 're-picking start keeps finish');
});

record('request guard invalidates and aborts stale requests', function () {
  var guard = core.createRequestGuard();
  var aborted = 0;

  function makeController() {
    return {
      signal: {},
      abort: function () {
        aborted += 1;
      }
    };
  }

  var first = guard.begin(makeController);
  var second = guard.begin(makeController);
  assertEqual(aborted, 1, 'starting a request aborts the previous one');
  assert(!guard.isCurrent(first.token), 'first token must be stale');
  assert(guard.isCurrent(second.token), 'second token must be current');

  guard.cancel();
  assert(!guard.isCurrent(second.token), 'cancel invalidates the current token');
  assertEqual(aborted, 2, 'cancel aborts the pending controller');

  var third = guard.begin(makeController);
  assert(guard.isCurrent(third.token), 'a fresh request is current again');
  guard.finish(third.token);
});

record('fleetColor assigns distinct cycling colours per vehicle', function () {
  var first = core.fleetColor(0);
  var second = core.fleetColor(1);
  assert(typeof first === 'string' && first.length > 0, 'expected a colour string');
  assert(first !== second, 'consecutive vehicles get different colours');
  assertEqual(
    core.fleetColor(core.FLEET_PALETTE.length),
    core.fleetColor(0),
    'palette cycles back to the first colour'
  );
});

record('manual scenario builds an ordered directed request', function () {
  var scenario = core.createManualScenario();
  scenario.beginDepotMode();
  scenario.applyDepot({ way_id: 5, vertex_index: 1 });
  assertEqual(scenario.mode, null, 'depot mode ends after the pick');
  assertEqual(scenario.depot.way_id, 5, 'depot way is stored');
  assertEqual(scenario.depot.vertex_index, 1, 'depot vertex is stored');

  scenario.beginSpanMode();
  var started = scenario.applySpanPoint({ way_id: 7, vertex_index: 3 });
  assertEqual(started.status, 'started', 'first span click starts a span');
  assertEqual(scenario.pendingStart.vertex_index, 3, 'pending start vertex');
  var added = scenario.applySpanPoint({ way_id: 7, vertex_index: 5 });
  assertEqual(added.status, 'added', 'second click on the same way adds a span');
  assertEqual(added.span.from_vertex, 3, 'span starts at the first click');
  assertEqual(
    added.span.to_vertex,
    5,
    'span ends at the second click so click order sets direction'
  );

  scenario.beginSpanMode();
  scenario.applySpanPoint({ way_id: 7, vertex_index: 4 });
  scenario.applySpanPoint({ way_id: 7, vertex_index: 1 });

  var request = scenario.request('abc123');
  assert(request, 'a depot plus spans must produce a request');
  assertEqual(request.map_sha256, 'abc123', 'map hash is forwarded');
  assertEqual(request.depot.way_id, 5, 'depot in the request');
  assertEqual(request.depot.vertex_index, 1, 'depot vertex in the request');
  assertEqual(request.tasks.length, 2, 'both spans are sent');
  assertEqual(request.tasks[0].way_id, 7, 'first span way');
  assertEqual(request.tasks[0].from_vertex, 3, 'first span from');
  assertEqual(request.tasks[0].to_vertex, 5, 'first span to');
  assertEqual(request.tasks[1].from_vertex, 4, 'second span from keeps list order');
  assertEqual(request.tasks[1].to_vertex, 1, 'second span to keeps list order');
});

record('re-arming the span button keeps the chosen start', function () {
  var scenario = core.createManualScenario();
  scenario.applyDepot({ way_id: 5, vertex_index: 1 });
  assertEqual(scenario.ready, false, 'a depot alone is not ready');

  scenario.beginSpanMode();
  var started = scenario.applySpanPoint({ way_id: 7, vertex_index: 3 });
  assertEqual(started.status, 'started', 'the first click starts a span');

  // Pressing "Добавить участок" again must not drop the pending start.
  var rearm = scenario.beginSpanMode();
  assertEqual(rearm.ok, true, 're-arming is allowed');
  assert(scenario.pendingStart, 'the pending start survives the re-arm');
  assertEqual(scenario.pendingStart.way_id, 7, 'the start road is kept');
  assertEqual(scenario.pendingStart.vertex_index, 3, 'the start vertex is kept');
  assertEqual(scenario.mode, 'span', 'span mode stays active');
  assertEqual(scenario.ready, false, 'an unfinished span is not ready');

  var added = scenario.applySpanPoint({ way_id: 7, vertex_index: 5 });
  assertEqual(added.status, 'added', 'the next click sets the end');
  assertEqual(added.span.from_vertex, 3, 'direction follows the first click');
  assertEqual(added.span.to_vertex, 5, 'the second click is the end');
  assertEqual(scenario.spans.length, 1, 'one span is stored');
  assertEqual(scenario.ready, true, 'the completed scenario is ready to plan');

  var request = scenario.request('sha');
  assert(request, 'the completed scenario produces a request');
  assertEqual(request.tasks.length, 1, 'the span is sent');
  assertEqual(request.tasks[0].way_id, 7, 'the span way is sent');
  assertEqual(request.tasks[0].from_vertex, 3, 'the span from is sent');
  assertEqual(request.tasks[0].to_vertex, 5, 'the span to is sent');
});

record('a second click on another road is rejected without changing the span', function () {
  var scenario = core.createManualScenario();
  scenario.beginSpanMode();
  scenario.applySpanPoint({ way_id: 7, vertex_index: 2 });
  var outcome = scenario.applySpanPoint({ way_id: 8, vertex_index: 4 });
  assertEqual(outcome.status, 'error', 'other-road second click is an error');
  assertEqual(outcome.code, 'different_road', 'the error names the reason');
  assertEqual(scenario.spans.length, 0, 'no span was added');
  assertEqual(scenario.pendingStart.way_id, 7, 'the start stays on the first road');
  assertEqual(scenario.pendingStart.vertex_index, 2, 'the start vertex is unchanged');
  assertEqual(scenario.mode, 'span', 'the span mode is still active');
});

record('a span must start and end on different vertices', function () {
  var scenario = core.createManualScenario();
  scenario.beginSpanMode();
  scenario.applySpanPoint({ way_id: 7, vertex_index: 2 });
  var outcome = scenario.applySpanPoint({ way_id: 7, vertex_index: 2 });
  assertEqual(outcome.status, 'error', 'same vertex is an error');
  assertEqual(outcome.code, 'same_vertex', 'the error names the reason');
  assertEqual(scenario.spans.length, 0, 'no span was added');
  assertEqual(scenario.pendingStart.vertex_index, 2, 'the start vertex is unchanged');
});

record('the manual scenario caps the number of spans at five', function () {
  var scenario = core.createManualScenario();
  assertEqual(core.MAX_MANUAL_TASKS, 5, 'the UI limit matches the server');
  assertEqual(scenario.limit, 5, 'the default limit is five');

  scenario.beginSpanMode();
  for (var index = 0; index < core.MAX_MANUAL_TASKS; index += 1) {
    scenario.applySpanPoint({ way_id: 9, vertex_index: index });
    var added = scenario.applySpanPoint({ way_id: 9, vertex_index: index + 1 });
    assertEqual(added.status, 'added', 'span ' + (index + 1) + ' is added');
  }
  assertEqual(scenario.spans.length, 5, 'exactly five spans fit');
  assert(scenario.full, 'the scenario reports itself full');

  var blocked = scenario.beginSpanMode();
  assertEqual(blocked.ok, false, 'beginSpanMode refuses a sixth span');
  assertEqual(blocked.code, 'limit', 'the refusal is the limit code');
  assert(blocked.message && blocked.message.length > 0, 'the limit has a message');

  var direct = scenario.applySpanPoint({ way_id: 9, vertex_index: 6 });
  assertEqual(direct.status, 'error', 'a direct sixth span is rejected');
  assertEqual(direct.code, 'limit', 'the direct rejection is the limit code');
  assertEqual(scenario.spans.length, 5, 'no sixth span is stored');
});

record('removing a span keeps the remaining order and request', function () {
  var scenario = core.createManualScenario();
  scenario.applyDepot({ way_id: 1, vertex_index: 0 });
  scenario.beginSpanMode();
  scenario.applySpanPoint({ way_id: 2, vertex_index: 0 });
  scenario.applySpanPoint({ way_id: 2, vertex_index: 1 });
  scenario.beginSpanMode();
  scenario.applySpanPoint({ way_id: 3, vertex_index: 0 });
  scenario.applySpanPoint({ way_id: 3, vertex_index: 2 });

  assertEqual(scenario.spans.length, 2, 'two spans before removal');
  assert(scenario.removeSpan(0), 'the first span is removed');
  assertEqual(scenario.spans.length, 1, 'one span remains');
  assertEqual(scenario.spans[0].way_id, 3, 'the remaining span is the second one');

  var request = scenario.request('sha');
  assertEqual(request.tasks.length, 1, 'the request reflects the updated list');
  assertEqual(request.tasks[0].way_id, 3, 'only the remaining span is sent');
  assertEqual(request.tasks[0].to_vertex, 2, 'the remaining direction is preserved');
  assertEqual(scenario.removeSpan(5), false, 'an out-of-range removal is refused');
});

record('editing the scenario invalidates an in-flight plan request', function () {
  var scenario = core.createManualScenario();
  scenario.applyDepot({ way_id: 1, vertex_index: 0 });
  scenario.beginSpanMode();
  scenario.applySpanPoint({ way_id: 2, vertex_index: 0 });
  scenario.applySpanPoint({ way_id: 2, vertex_index: 1 });

  var aborted = 0;
  var pending = scenario.guard.begin(function () {
    return {
      signal: {},
      abort: function () {
        aborted += 1;
      }
    };
  });
  assert(scenario.guard.isCurrent(pending.token), 'the request starts current');

  scenario.removeSpan(0);
  assert(!scenario.guard.isCurrent(pending.token), 'editing invalidates the token');
  assertEqual(aborted, 1, 'the pending request is aborted');
  assertEqual(scenario.request('sha'), null, 'an empty span list cannot be planned');
});

record('the request needs an actual map hash, depot and span', function () {
  var scenario = core.createManualScenario();
  assertEqual(scenario.request('sha'), null, 'no depot and no spans');
  scenario.applyDepot({ way_id: 1, vertex_index: 0 });
  assertEqual(scenario.request('sha'), null, 'a depot alone is not enough');
  scenario.beginSpanMode();
  scenario.applySpanPoint({ way_id: 2, vertex_index: 0 });
  scenario.applySpanPoint({ way_id: 2, vertex_index: 1 });
  assertEqual(scenario.request(''), null, 'an empty map hash is refused');
  assertEqual(scenario.request(null), null, 'a missing map hash is refused');
  assert(scenario.request('sha'), 'a full scenario produces a request');
});

process.stdout.write(JSON.stringify({ checks: checks }) + '\n');
if (checks.some(function (check) { return !check.passed; })) {
  process.exitCode = 1;
}
