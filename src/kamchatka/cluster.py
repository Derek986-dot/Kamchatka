"""Task clustering and coarse-grained parallel solving for large scenarios.

The guide's stage 9 divides a city-wide scenario into districts so that every
district builds its own, much smaller, travel time matrix and is solved on its
own CPU core. This module owns the dependency-free algorithmic part of that
idea:

* :func:`kmeans` - a small deterministic k-means over 2D points;
* :func:`partition_tasks` - split tasks into spatial clusters with a size cap;
* :func:`allocate_vehicles` - spread a vehicle pool over clusters in proportion
  to the cleaning effort each cluster needs;
* :func:`solve_by_cluster` - run an injected solver per cluster in parallel; and
* :func:`merge_results` - verify that every mandatory task was solved exactly once.

Everything here is standard library only. The module never imports PyVRP; the
solver is injected, which keeps the orchestration testable without the optional
extra. In real use the injected solver must be a module-level (picklable)
function, because :class:`~concurrent.futures.ProcessPoolExecutor` ships it to
worker processes.
"""

from __future__ import annotations

import math
import os
import pickle
import random
from collections.abc import Callable, Iterable, Sequence
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from typing import Any, Generic, TypeVar

__all__ = [
    "ClusterCoverageError",
    "ClusterError",
    "ClusterResult",
    "ClusterSolveResult",
    "KMeansResult",
    "MergedResult",
    "Point",
    "TaskCluster",
    "allocate_vehicles",
    "kmeans",
    "merge_results",
    "partition_tasks",
    "solve_by_cluster",
    "task_id_of",
]

Point = tuple[float, float]
"""A 2D position, typically ``(longitude, latitude)`` or projected metres."""

T = TypeVar("T")
R = TypeVar("R")


class ClusterError(ValueError):
    """Base class for clustering failures."""


class ClusterCoverageError(ClusterError):
    """Raised when merged cluster results do not cover tasks exactly once."""


# --------------------------------------------------------------------- helpers


def _is_number(value: object) -> bool:
    """``True`` for a real, finite number (booleans excluded)."""
    return (
        isinstance(value, int | float)
        and not isinstance(value, bool)
        and math.isfinite(value)
    )


def _require_int(value: object, name: str, minimum: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{name} must be an integer, got {value!r}")
    if value < minimum:
        raise ValueError(f"{name} must be >= {minimum}, got {value}")
    return value


def _coerce_point(value: object) -> Point:
    if isinstance(value, tuple | list) and len(value) == 2:
        first, second = value
        if _is_number(first) and _is_number(second):
            return float(first), float(second)
    raise ValueError(f"expected a 2D numeric point, got {value!r}")


def _distance_squared(first: Point, second: Point) -> float:
    dx = first[0] - second[0]
    dy = first[1] - second[1]
    return dx * dx + dy * dy


def _mean_point(points: Sequence[Point]) -> Point:
    if not points:
        return 0.0, 0.0
    count = float(len(points))
    return (
        sum(point[0] for point in points) / count,
        sum(point[1] for point in points) / count,
    )


_EFFORT_SCALE = 1_000_000


def _effort_weights(efforts: Sequence[float]) -> list[int]:
    """Scale finite, non-negative efforts to integer weights for exact shares."""
    return [max(0, round(effort * _EFFORT_SCALE)) for effort in efforts]


def _summarize(values: Sequence[str], limit: int = 10) -> str:
    sample = ", ".join(repr(value) for value in values[:limit])
    if len(values) > limit:
        sample += f", ... ({len(values)} total)"
    return sample


def _is_placement(item: object) -> bool:
    """``True`` for an explicit ``(task, x, y)`` placement triple."""
    return (
        isinstance(item, tuple | list)
        and len(item) == 3
        and _is_number(item[1])
        and _is_number(item[2])
    )


def _default_position(task: object) -> Point:
    for attribute in ("position", "coordinates", "point", "location"):
        value = getattr(task, attribute, None)
        if value is not None:
            return _coerce_point(value)
    x = getattr(task, "x", None)
    y = getattr(task, "y", None)
    if _is_number(x) and _is_number(y):
        return float(x), float(y)
    if isinstance(task, tuple | list) and len(task) == 2:
        return _coerce_point(task)
    raise ValueError(
        f"cannot derive a 2D position from {task!r}; pass positions= or position_fn="
    )


def _resolve_item(
    item: object, position_fn: Callable[[Any], Point] | None
) -> tuple[Any, Point]:
    """Split an input item into ``(task, point)``.

    Explicit ``(task, x, y)`` triples are recognised first, then ``position_fn``,
    then the task's own attributes.
    """
    if _is_placement(item):
        task, x, y = item  # type: ignore[misc]
        return task, (float(x), float(y))
    if position_fn is not None:
        return item, _coerce_point(position_fn(item))
    return item, _default_position(item)


def task_id_of(task: object) -> str:
    """Return the identifier of ``task``.

    Accepts plain strings and objects exposing a non-empty ``task_id`` attribute.
    """
    if isinstance(task, str):
        return task
    task_id = getattr(task, "task_id", None)
    if isinstance(task_id, str) and task_id:
        return task_id
    raise ValueError(
        f"cannot derive a task id from {task!r}; expected a string or '.task_id'"
    )


# ---------------------------------------------------------------------- kmeans


@dataclass(frozen=True, slots=True)
class KMeansResult:
    """Outcome of :func:`kmeans`.

    ``assignments[i]`` is the index of the centre that owns ``points[i]``.
    ``converged`` tells whether assignments stopped changing within ``max_iter``.
    """

    centers: tuple[Point, ...]
    assignments: tuple[int, ...]
    iterations: int
    converged: bool

    def clusters(self) -> list[list[int]]:
        """Point indices grouped per centre, in point order."""
        groups: list[list[int]] = [[] for _ in self.centers]
        for index, label in enumerate(self.assignments):
            groups[label].append(index)
        return groups


def _initial_centers(points: Sequence[Point], k: int, seed: int) -> list[Point]:
    """Farthest-point initialisation, deterministic for a given ``seed``."""
    rng = random.Random(seed)
    count = len(points)
    chosen = [rng.randrange(count)]
    chosen_flags = [False] * count
    chosen_flags[chosen[0]] = True
    nearest = [_distance_squared(point, points[chosen[0]]) for point in points]
    while len(chosen) < k:
        best_index = -1
        best_distance = -1.0
        for index in range(count):
            if chosen_flags[index]:
                continue
            if nearest[index] > best_distance:
                best_distance = nearest[index]
                best_index = index
        if best_index < 0:
            # Every point is already a centre; only possible with duplicates.
            best_index = next(index for index in range(count) if not chosen_flags[index])
        chosen.append(best_index)
        chosen_flags[best_index] = True
        for index in range(count):
            distance = _distance_squared(points[index], points[best_index])
            if distance < nearest[index]:
                nearest[index] = distance
    return [points[index] for index in chosen]


def _assign_points(points: Sequence[Point], centers: Sequence[Point]) -> list[int]:
    assignments: list[int] = []
    for point in points:
        best_label = 0
        best_distance = _distance_squared(point, centers[0])
        for label in range(1, len(centers)):
            distance = _distance_squared(point, centers[label])
            if distance < best_distance:
                best_distance = distance
                best_label = label
        assignments.append(best_label)
    return assignments


def _update_centers(
    points: Sequence[Point], assignments: Sequence[int], centers: Sequence[Point]
) -> list[Point]:
    sums = [[0.0, 0.0, 0] for _ in centers]
    for point, label in zip(points, assignments, strict=True):
        bucket = sums[label]
        bucket[0] += point[0]
        bucket[1] += point[1]
        bucket[2] += 1
    updated: list[Point] = []
    for label, (sum_x, sum_y, count) in enumerate(sums):
        if count == 0:
            updated.append(centers[label])
        else:
            updated.append((sum_x / count, sum_y / count))
    return updated


def kmeans(
    points: Sequence[Point],
    k: int,
    seed: int = 42,
    max_iter: int = 100,
) -> KMeansResult:
    """Cluster 2D ``points`` into at most ``k`` groups with Lloyd's algorithm.

    Initialisation is farthest-point, seeded by ``seed``, so the result is
    deterministic. ``k`` is clamped to the number of points. Iteration stops as
    soon as assignments are stable or after ``max_iter`` passes.
    """
    _require_int(k, "k", 1)
    max_iter = _require_int(max_iter, "max_iter", 1)
    coordinates = tuple(_coerce_point(point) for point in points)
    if not coordinates:
        raise ValueError("points must not be empty")

    effective_k = min(k, len(coordinates))
    centers = _initial_centers(coordinates, effective_k, seed)
    assignments = [-1] * len(coordinates)
    converged = False
    iterations = 0
    for iteration in range(1, max_iter + 1):
        iterations = iteration
        updated = _assign_points(coordinates, centers)
        if updated == assignments:
            converged = True
            break
        assignments = updated
        centers = _update_centers(coordinates, assignments, centers)
    return KMeansResult(
        centers=tuple(centers),
        assignments=tuple(assignments),
        iterations=iterations,
        converged=converged,
    )


# ------------------------------------------------------------------- partition


@dataclass(frozen=True, slots=True)
class TaskCluster(Generic[T]):
    """One spatial cluster of tasks with its mean position."""

    index: int
    members: tuple[T, ...]
    centroid: Point

    @property
    def size(self) -> int:
        return len(self.members)


def _ensure_non_empty(groups: list[list[int]]) -> None:
    for empty_index, group in enumerate(groups):
        if group:
            continue
        donor = max(range(len(groups)), key=lambda index: len(groups[index]))
        if len(groups[donor]) <= 1:  # pragma: no cover - impossible when n >= k
            continue
        groups[empty_index].append(groups[donor].pop())


def _enforce_capacity(
    groups: list[list[int]], points: Sequence[Point], capacity: int
) -> None:
    anchors = [_mean_point([points[index] for index in group]) for group in groups]
    overflow: list[int] = []
    for cluster_idx, group in enumerate(groups):
        if len(group) <= capacity:
            continue
        anchor = anchors[cluster_idx]
        group.sort(key=lambda index: (_distance_squared(points[index], anchor), index))
        overflow.extend(group[capacity:])
        del group[capacity:]
    for index in overflow:
        point = points[index]
        best: tuple[float, int, int] | None = None
        for cluster_idx, group in enumerate(groups):
            if len(group) >= capacity:
                continue
            candidate = (
                _distance_squared(point, anchors[cluster_idx]),
                len(group),
                cluster_idx,
            )
            if best is None or candidate < best:
                best = candidate
        if best is None:  # pragma: no cover - k = ceil(n / capacity) guarantees room
            raise ClusterError("cannot rebalance clusters within the size cap")
        groups[best[2]].append(index)


def partition_tasks(
    tasks: Sequence[T],
    max_tasks_per_cluster: int,
    seed: int = 42,
    *,
    positions: Sequence[Point] | None = None,
    position_fn: Callable[[T], Point] | None = None,
) -> list[TaskCluster[T]]:
    """Split ``tasks`` into spatial clusters of at most ``max_tasks_per_cluster``.

    ``k = ceil(n / max_tasks_per_cluster)`` clusters are requested from
    :func:`kmeans`, and a deterministic rebalancing pass moves overflow away from
    overfull clusters while filling empty ones. Every task therefore appears in
    exactly one returned cluster.

    Positions come from, in order of precedence:

    * ``positions`` - one ``(x, y)`` point per task, in the same order;
    * explicit ``(task, x, y)`` triples passed as tasks;
    * ``position_fn(task)``;
    * attributes of the task itself (``position``, ``coordinates``, ``point``,
      ``location``, or a pair of ``x`` and ``y`` fields).
    """
    capacity = _require_int(max_tasks_per_cluster, "max_tasks_per_cluster", 1)
    items = tuple(tasks)
    if not items:
        return []
    if positions is not None and len(positions) != len(items):
        raise ValueError("positions must have the same length as tasks")
    if positions is not None and position_fn is not None:
        raise ValueError("pass either positions or position_fn, not both")

    members: list[T] = []
    points: list[Point] = []
    for offset, item in enumerate(items):
        if positions is not None:
            task, point = item, _coerce_point(positions[offset])
        else:
            task, point = _resolve_item(item, position_fn)
        members.append(task)
        points.append(point)

    requested = (len(members) + capacity - 1) // capacity
    k = min(requested, len(members))
    result = kmeans(points, k, seed=seed)
    groups = result.clusters()
    _ensure_non_empty(groups)
    _enforce_capacity(groups, points, capacity)

    clusters: list[TaskCluster[T]] = []
    for index, group in enumerate(groups):
        if not group:  # pragma: no cover - defensive
            continue
        ordered = sorted(group)
        centroid = _mean_point([points[position] for position in ordered])
        clusters.append(
            TaskCluster(
                index=index,
                members=tuple(members[position] for position in ordered),
                centroid=centroid,
            )
        )
    return clusters


# ------------------------------------------------------------------ allocation


def allocate_vehicles(
    clusters: Sequence[TaskCluster[Any]],
    vehicle_counts: int,
    effort_fn: Callable[[Any], float],
) -> tuple[int, ...]:
    """Spread ``vehicle_counts`` vehicles over ``clusters``.

    Every cluster first receives one vehicle while the pool allows it; the rest
    is shared in proportion to the total effort ``effort_fn`` reports for each
    cluster. When there are fewer vehicles than clusters, the available vehicles
    go to the clusters with the largest effort. Shares use integer arithmetic and
    are topped up in ``leftover`` order (largest effort first), so the returned
    allocation always sums to exactly ``vehicle_counts`` and no vehicle is
    dropped.
    """
    total = _require_int(vehicle_counts, "vehicle_counts", 0)
    cluster_count = len(clusters)
    if cluster_count == 0:
        return ()

    efforts: list[float] = []
    for cluster in clusters:
        effort = 0.0
        for task in cluster.members:
            value = effort_fn(task)
            if not _is_number(value):
                raise ValueError(f"effort_fn must return a finite number, got {value!r}")
            effort += float(value)
        efforts.append(max(effort, 0.0))

    if total < cluster_count:
        allocation = [0] * cluster_count
        order = sorted(range(cluster_count), key=lambda index: (-efforts[index], index))
        for index in order[:total]:
            allocation[index] = 1
    else:
        allocation = [1] * cluster_count
        remaining = total - cluster_count
        if remaining:
            weights = _effort_weights(efforts)
            total_weight = sum(weights)
            if total_weight <= 0:
                base_share, extra = divmod(remaining, cluster_count)
                shares = [base_share] * cluster_count
                for index in range(extra):
                    shares[index] += 1
            else:
                shares = [
                    (remaining * weight) // total_weight for weight in weights
                ]
                leftover = remaining - sum(shares)
                order = sorted(
                    range(cluster_count), key=lambda index: (-efforts[index], index)
                )
                for index in order[:leftover]:
                    shares[index] += 1
            allocation = [
                base + share for base, share in zip(allocation, shares, strict=True)
            ]
    allocated = sum(allocation)
    if allocated != total:
        raise ClusterError(
            f"vehicle allocation sums to {allocated}, expected {total}"
        )
    return tuple(allocation)


# --------------------------------------------------------------- parallel solve


@dataclass(frozen=True, slots=True)
class ClusterResult(Generic[R]):
    """Solver output for one cluster.

    ``task_ids`` are the ids the solver reported as served. ``member_ids`` are
    the ids that were handed to the solver; :func:`merge_results` uses them to
    detect tasks the solver silently dropped.
    """

    cluster_index: int
    task_ids: tuple[str, ...]
    vehicle_count: int
    output: R
    member_ids: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class ClusterSolveResult(Generic[R]):
    """Everything :func:`solve_by_cluster` produced, before coverage checks."""

    clusters: tuple[TaskCluster[Any], ...]
    allocations: tuple[int, ...]
    results: tuple[ClusterResult[R], ...]

    @property
    def total_vehicles(self) -> int:
        return sum(result.vehicle_count for result in self.results)


@dataclass(frozen=True, slots=True)
class MergedResult(Generic[R]):
    """Verified union of per-cluster results."""

    results: tuple[ClusterResult[R], ...]
    task_ids: tuple[str, ...]

    @property
    def total_vehicles(self) -> int:
        return sum(result.vehicle_count for result in self.results)


def _unit_effort(_: object) -> float:
    return 1.0


def _solve_cluster_worker(
    payload: tuple[Callable[[Sequence[Any], int], Any], tuple[Any, ...], int],
) -> Any:
    solve_fn, members, vehicle_count = payload
    return solve_fn(members, vehicle_count)


def solve_by_cluster(
    tasks: Sequence[T],
    max_tasks_per_cluster: int,
    vehicle_count: int,
    solve_fn: Callable[[Sequence[T], int], R],
    *,
    seed: int = 42,
    positions: Sequence[Point] | None = None,
    position_fn: Callable[[T], Point] | None = None,
    effort_fn: Callable[[T], float] | None = None,
    max_workers: int | None = None,
    served_ids_fn: Callable[[R], Iterable[str]] | None = None,
) -> ClusterSolveResult[R]:
    """Partition ``tasks``, allocate vehicles and solve every cluster in parallel.

    ``solve_fn(cluster_tasks, vehicle_count)`` is injected so that this function
    is usable without PyVRP. It must be a **module-level** function (a lambda or
    a closure cannot be pickled) because it is sent to worker processes of a
    :class:`~concurrent.futures.ProcessPoolExecutor`. When only one cluster is
    produced it is solved in-process.

    ``effort_fn(task)`` estimates cleaning seconds and defaults to ``1.0`` per
    task. ``served_ids_fn(output)`` extracts the ids the solver actually served;
    when omitted, the cluster member ids are used instead. Coverage itself is
    checked by :func:`merge_results`.
    """
    _require_int(vehicle_count, "vehicle_count", 0)
    clusters = partition_tasks(
        tasks,
        max_tasks_per_cluster,
        seed,
        positions=positions,
        position_fn=position_fn,
    )
    if not clusters:
        return ClusterSolveResult((), (), ())

    active_effort = _unit_effort if effort_fn is None else effort_fn
    allocation = allocate_vehicles(clusters, vehicle_count, active_effort)
    payloads = [
        (solve_fn, tuple(cluster.members), count)
        for cluster, count in zip(clusters, allocation, strict=True)
    ]

    if len(payloads) == 1:
        outputs = [_solve_cluster_worker(payloads[0])]
    else:
        try:
            pickle.dumps(solve_fn)
        except (AttributeError, TypeError, pickle.PicklingError) as error:
            raise ClusterError(
                "solve_fn must be picklable (a module-level function) when clusters "
                "are solved in worker processes"
            ) from error
        workers = max_workers
        if workers is None:
            workers = min(len(payloads), os.cpu_count() or 1)
        workers = max(1, workers)
        with ProcessPoolExecutor(max_workers=workers) as executor:
            outputs = list(executor.map(_solve_cluster_worker, payloads))

    results: list[ClusterResult[R]] = []
    for cluster, count, output in zip(clusters, allocation, outputs, strict=True):
        member_ids = tuple(task_id_of(task) for task in cluster.members)
        task_ids = (
            member_ids if served_ids_fn is None else tuple(served_ids_fn(output))
        )
        results.append(
            ClusterResult(
                cluster_index=cluster.index,
                task_ids=task_ids,
                vehicle_count=count,
                output=output,
                member_ids=member_ids,
            )
        )
    return ClusterSolveResult(
        clusters=tuple(clusters),
        allocations=allocation,
        results=tuple(results),
    )


def merge_results(
    results: Sequence[ClusterResult[Any]],
    expected_task_ids: Iterable[str] | None = None,
) -> MergedResult[Any]:
    """Check that cluster results cover mandatory tasks exactly once.

    Every id must occur exactly once across all ``results``. When
    ``expected_task_ids`` is given, missing and unexpected ids are errors as well.
    Without it the mandatory set is taken from the ``member_ids`` recorded by
    :func:`solve_by_cluster`, so a solver that silently drops tasks is still
    caught; if no ``member_ids`` were recorded the expected set is empty and any
    reported id is unexpected. Raises :class:`ClusterCoverageError` on any
    violation.
    """
    seen: dict[str, int] = {}
    for result in results:
        for task_id in result.task_ids:
            seen[task_id] = seen.get(task_id, 0) + 1

    duplicates = sorted(task_id for task_id, count in seen.items() if count > 1)
    if duplicates:
        raise ClusterCoverageError(
            f"duplicate task ids across clusters: {_summarize(duplicates)}"
        )

    if expected_task_ids is None:
        expected = tuple(
            dict.fromkeys(
                task_id for result in results for task_id in result.member_ids
            )
        )
    else:
        expected = tuple(expected_task_ids)
        if len(expected) != len(set(expected)):
            raise ValueError("expected_task_ids contains duplicate ids")
    expected_set = set(expected)
    missing = [task_id for task_id in expected if task_id not in seen]
    unexpected = [task_id for task_id in seen if task_id not in expected_set]
    if missing:
        raise ClusterCoverageError(
            f"missing {len(missing)} mandatory task ids: {_summarize(missing)}"
        )
    if unexpected:
        raise ClusterCoverageError(
            f"unexpected {len(unexpected)} task ids: {_summarize(unexpected)}"
        )
    return MergedResult(results=tuple(results), task_ids=expected)
