"""Tests for the clustering and coarse-grained parallel solving helpers."""

from __future__ import annotations

import math
import random
from dataclasses import dataclass

import pytest

from kamchatka.cluster import (
    ClusterCoverageError,
    ClusterError,
    ClusterResult,
    KMeansResult,
    allocate_vehicles,
    kmeans,
    merge_results,
    partition_tasks,
    solve_by_cluster,
)


@dataclass(frozen=True, slots=True)
class SyntheticTask:
    """Picklable stand-in for a cleaning task with a 2D position."""

    task_id: str
    x: float
    y: float


def trivial_solver(cluster_tasks: tuple[SyntheticTask, ...], vehicle_count: int) -> tuple[str, ...]:
    """Module-level solver stub, picklable by ``ProcessPoolExecutor``."""
    return tuple(task.task_id for task in cluster_tasks)


def served_ids(output: tuple[str, ...]) -> tuple[str, ...]:
    return output


def linear_effort(task: SyntheticTask) -> float:
    return task.x + 1.0


def make_grid_tasks(count: int) -> list[SyntheticTask]:
    return [
        SyntheticTask(
            task_id=f"t{index:06d}",
            x=float(index % 100),
            y=float(index // 100),
        )
        for index in range(count)
    ]


def test_kmeans_assigns_every_point_and_converges() -> None:
    rng = random.Random(7)
    points = [
        (rng.uniform(-1.0, 1.0), rng.uniform(-1.0, 1.0)),
        (10.0 + rng.uniform(-1.0, 1.0), 10.0 + rng.uniform(-1.0, 1.0)),
        (-10.0 + rng.uniform(-1.0, 1.0), 10.0 + rng.uniform(-1.0, 1.0)),
    ]
    points = points * 100

    result = kmeans(points, 3, seed=3)

    assert isinstance(result, KMeansResult)
    assert len(result.centers) == 3
    assert len(result.assignments) == len(points)
    assert set(result.assignments) <= {0, 1, 2}
    assert result.converged
    assert 1 <= result.iterations <= 100
    assert result == kmeans(points, 3, seed=3)


def test_kmeans_respects_max_iter() -> None:
    points = [(float(index), 0.0) for index in range(20)]

    result = kmeans(points, 2, seed=1, max_iter=1)

    assert result.iterations == 1


def test_partition_tasks_covers_each_task_once() -> None:
    tasks = make_grid_tasks(250)

    clusters = partition_tasks(tasks, 40, seed=7)

    assert len(clusters) == math.ceil(250 / 40)
    seen = [task.task_id for cluster in clusters for task in cluster.members]
    assert len(seen) == len(set(seen)) == 250
    assert sorted(seen) == sorted(task.task_id for task in tasks)
    assert all(0 < cluster.size <= 40 for cluster in clusters)


def test_partition_tasks_rebalances_skewed_points() -> None:
    tasks = [SyntheticTask(f"a{index}", 0.0, 0.0) for index in range(95)]
    tasks += [SyntheticTask(f"b{index}", 100.0, 100.0) for index in range(5)]

    clusters = partition_tasks(tasks, 20, seed=1)

    assert sum(cluster.size for cluster in clusters) == 100
    assert all(cluster.size <= 20 for cluster in clusters)
    seen = [task.task_id for cluster in clusters for task in cluster.members]
    assert len(seen) == len(set(seen)) == 100


def test_partition_tasks_accepts_placements_and_positions() -> None:
    placements = [(f"p{index}", float(index), 0.0) for index in range(10)]
    from_placements = partition_tasks(placements, 5, seed=2)
    placement_ids = [task for cluster in from_placements for task in cluster.members]
    assert sorted(placement_ids) == sorted(f"p{index}" for index in range(10))

    tasks = [
        SyntheticTask(f"q{index}", 0.0, float(index)) for index in range(10)
    ]
    positions = [(float(index), 0.0) for index in range(10)]
    from_positions = partition_tasks(tasks, 5, seed=2, positions=positions)
    position_ids = [task.task_id for cluster in from_positions for task in cluster.members]
    assert sorted(position_ids) == sorted(task.task_id for task in tasks)


def test_allocate_vehicles_spreads_pool_proportionally() -> None:
    clusters = partition_tasks(make_grid_tasks(200), 50, seed=5)
    assert len(clusters) == 4

    allocation = allocate_vehicles(clusters, 10, linear_effort)

    assert sum(allocation) == 10
    assert len(allocation) == 4
    assert all(count >= 1 for count in allocation)
    efforts = [sum(linear_effort(task) for task in cluster.members) for cluster in clusters]
    smallest = min(range(4), key=lambda index: efforts[index])
    largest = max(range(4), key=lambda index: efforts[index])
    assert allocation[largest] >= allocation[smallest]


def test_allocate_vehicles_handles_tiny_and_empty_pools() -> None:
    clusters = partition_tasks(make_grid_tasks(200), 50, seed=5)

    tiny = allocate_vehicles(clusters, 2, linear_effort)

    assert len(tiny) == 4
    assert sum(tiny) == 2
    assert sum(1 for count in tiny if count == 1) == 2
    assert all(count in (0, 1) for count in tiny)
    assert allocate_vehicles(clusters, 0, linear_effort) == (0, 0, 0, 0)


def test_solve_by_cluster_covers_5000_tasks_once() -> None:
    tasks = make_grid_tasks(5000)
    expected = {task.task_id for task in tasks}

    result = solve_by_cluster(
        tasks,
        2000,
        6,
        trivial_solver,
        seed=11,
        max_workers=2,
        served_ids_fn=served_ids,
    )

    assert len(result.clusters) == 3
    assert len(result.allocations) == 3
    assert sum(result.allocations) == 6
    assert all(count >= 1 for count in result.allocations)
    assert result.total_vehicles == 6

    merged = merge_results(result.results, expected)

    assert len(merged.task_ids) == 5000
    assert set(merged.task_ids) == expected
    assert set(merge_results(result.results).task_ids) == expected
    combined = [
        task_id for cluster_result in result.results for task_id in cluster_result.task_ids
    ]
    assert len(combined) == len(set(combined)) == 5000


def test_solve_by_cluster_handles_empty_input() -> None:
    result = solve_by_cluster([], 10, 4, trivial_solver)

    assert result.clusters == ()
    assert result.allocations == ()
    assert result.results == ()
    assert merge_results(result.results, ()).task_ids == ()


def test_solve_by_cluster_rejects_unpicklable_solver() -> None:
    tasks = make_grid_tasks(20)

    with pytest.raises(ClusterError, match="picklable"):
        solve_by_cluster(tasks, 5, 2, lambda cluster_tasks, _: cluster_tasks)


def test_merge_results_rejects_duplicates_and_missing_ids() -> None:
    duplicate = [
        ClusterResult(0, ("a", "b"), 1, None),
        ClusterResult(1, ("b", "c"), 1, None),
    ]
    with pytest.raises(ClusterCoverageError, match="duplicate"):
        merge_results(duplicate, ("a", "b", "c"))

    with pytest.raises(ClusterCoverageError, match="missing"):
        merge_results([ClusterResult(0, ("a",), 1, None)], ("a", "b"))

    with pytest.raises(ClusterCoverageError, match="unexpected"):
        merge_results([ClusterResult(0, ("a", "b"), 1, None)], ("a",))


def test_merge_results_detects_dropped_tasks_from_member_ids() -> None:
    results = [
        ClusterResult(0, ("a",), 1, None, member_ids=("a", "b")),
        ClusterResult(1, ("c",), 1, None, member_ids=("c",)),
    ]

    with pytest.raises(ClusterCoverageError, match="missing 1 mandatory"):
        merge_results(results)


def test_merge_results_accepts_full_member_coverage() -> None:
    results = [
        ClusterResult(0, ("a", "b"), 1, None, member_ids=("a", "b")),
        ClusterResult(1, ("c",), 1, None, member_ids=("c",)),
    ]

    merged = merge_results(results)

    assert merged.task_ids == ("a", "b", "c")


@pytest.mark.parametrize("vehicles", range(25))
def test_allocate_vehicles_always_sums_exactly(vehicles: int) -> None:
    clusters = partition_tasks(make_grid_tasks(60), 20, seed=3)

    allocation = allocate_vehicles(
        clusters, vehicles, lambda task: math.pi * task.x + 0.001
    )

    assert len(clusters) == 3
    assert len(allocation) == 3
    assert sum(allocation) == vehicles
    if vehicles >= 3:
        assert all(count >= 1 for count in allocation)
    else:
        assert sum(1 for count in allocation if count == 1) == vehicles
