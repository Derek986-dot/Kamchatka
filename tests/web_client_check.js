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

process.stdout.write(JSON.stringify({ checks: checks }) + '\n');
if (checks.some(function (check) { return !check.passed; })) {
  process.exitCode = 1;
}
