"""Fast, offline tests for the background job queue.

The in-process :class:`FakeRunner` replaces the process pool, so these tests
never import PyVRP and finish in well under a second.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable, Iterator
from concurrent.futures import Future
from itertools import pairwise
from typing import Any

import pytest

from kamchatka.jobs import JobManager, JobStatus

TERMINAL = {JobStatus.DONE, JobStatus.FAILED, JobStatus.CANCELLED}


class FakeHandle:
    """Minimal stand-in for a process-pool future."""

    def __init__(self) -> None:
        self.future: Future[Any] = Future()
        self.cancelled = False

    def result(self, timeout: float | None = None) -> object:
        return self.future.result(timeout)

    def cancel(self) -> bool:
        self.cancelled = True
        return not self.future.done()

    def done(self) -> bool:
        return self.future.done()


class FakeRunner:
    """Runs every submission on its own daemon thread."""

    def __init__(self, *, gate: threading.Event | None = None) -> None:
        self.gate = gate
        self.entered = threading.Event()
        self.submitted: list[tuple[Callable[..., Any], tuple[Any, ...], dict[str, Any]]] = []
        self.handles: list[FakeHandle] = []
        self.cancel_calls = 0
        self.shutdown_calls = 0

    def submit(
        self,
        fn: Callable[..., Any],
        args: tuple[Any, ...],
        kwargs: dict[str, Any],
        on_progress: Callable[..., None],
    ) -> FakeHandle:
        self.entered.set()
        if self.gate is not None:
            self.gate.wait(timeout=5.0)
        handle = FakeHandle()
        self.handles.append(handle)
        self.submitted.append((fn, tuple(args), dict(kwargs)))

        def run() -> None:
            try:
                value = fn(*args, on_progress=on_progress, **kwargs)
            except Exception as exc:
                handle.future.set_exception(exc)
            else:
                handle.future.set_result(value)

        threading.Thread(target=run, daemon=True).start()
        return handle

    def cancel(self) -> None:
        self.cancel_calls += 1

    def shutdown(self) -> None:
        self.shutdown_calls += 1


def wait_for(predicate: Callable[[], bool], timeout: float = 2.0) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(0.005)
    return predicate()


def solve_fast(on_progress: Callable[..., None], seed: int | None = None) -> dict[str, Any]:
    on_progress(best_cost=1.0)
    return {"cost": 1.0, "seed": seed}


def solve_slow(on_progress: Callable[..., None], seed: int | None = None) -> float:
    on_progress(best_cost=42.0)
    end = time.monotonic() + 0.3
    while time.monotonic() < end:
        time.sleep(0.01)
    return 42.0


def solve_boom(on_progress: Callable[..., None], seed: int | None = None) -> None:
    raise RuntimeError("boom: infeasible")


def solve_seeded(on_progress: Callable[..., None], seed: int | None = None) -> tuple[Any, int]:
    value = 0 if seed is None else seed
    return seed, value * 7


def solve_progress(on_progress: Callable[..., None], seed: int | None = None) -> str:
    for step in range(5):
        on_progress(best_cost=float(step), progress=0.2 * (step + 1))
        time.sleep(0.02)
    return "ok"


def solve_reporting(on_progress: Callable[..., None], seed: int | None = None) -> float:
    on_progress(best_cost=7.5)
    return 7.5


@pytest.fixture
def manager() -> Iterator[JobManager]:
    instance = JobManager(FakeRunner())
    yield instance
    instance.shutdown()


def test_fast_job_is_done_and_keeps_result(manager: JobManager) -> None:
    job_id = manager.submit(solve_fast, time_limit_sec=0.5, seed=7)

    assert wait_for(lambda: manager.get(job_id).status is JobStatus.DONE)
    job = manager.get(job_id)
    assert job.status is JobStatus.DONE
    assert job.progress == 1.0
    assert job.seed == 7
    assert job.error is None
    assert job.best_cost == 1.0
    assert manager.result(job_id) == {"cost": 1.0, "seed": 7}
    assert job.event_log
    assert job.event_log[0][1] is JobStatus.QUEUED
    assert job.event_log[-1][1] is JobStatus.DONE
    assert job.created_at <= job.updated_at


def test_cancel_running_job_keeps_best_solution(manager: JobManager) -> None:
    job_id = manager.submit(solve_slow, time_limit_sec=0.5)

    assert wait_for(lambda: manager.get(job_id).status is JobStatus.RUNNING)
    assert wait_for(lambda: manager.get(job_id).best_cost == 42.0)

    job = manager.cancel(job_id)

    assert job.status is JobStatus.CANCELLED
    assert job.best_cost == 42.0
    assert manager.get(job_id).status is JobStatus.CANCELLED
    assert manager.result(job_id) is None
    assert 0.0 <= job.progress <= 1.0


def test_cancel_queued_job() -> None:
    gate = threading.Event()
    runner = FakeRunner(gate=gate)
    manager = JobManager(runner)
    try:
        job_id = manager.submit(solve_slow, time_limit_sec=0.5)
        assert runner.entered.wait(timeout=2.0)
        assert manager.get(job_id).status is JobStatus.QUEUED

        job = manager.cancel(job_id)
        assert job.status is JobStatus.CANCELLED

        gate.set()
        assert wait_for(lambda: runner.handles and runner.handles[0].done())
        time.sleep(0.05)
        assert manager.get(job_id).status is JobStatus.CANCELLED
    finally:
        gate.set()
        manager.shutdown()


def test_cancel_while_submit_blocked_ends_cancelled() -> None:
    """Regression: cancel() racing runner.submit() must still win."""
    gate = threading.Event()
    runner = FakeRunner(gate=gate)
    manager = JobManager(runner)
    try:
        job_id = manager.submit(solve_reporting, time_limit_sec=0.5)
        assert runner.entered.wait(timeout=2.0)
        assert manager.get(job_id).status is JobStatus.QUEUED

        # cancel() runs while the monitor thread is blocked inside submit().
        cancelled = manager.cancel(job_id)
        assert cancelled.status is JobStatus.CANCELLED

        gate.set()  # submit() returns and hands the work to the manager

        assert wait_for(lambda: runner.handles and runner.handles[0].done())
        assert runner.handles[0].cancelled is True
        time.sleep(0.05)
        job = manager.get(job_id)
        assert job.status is JobStatus.CANCELLED
        assert job.best_cost == 7.5
        terminal_events = [entry for entry in job.event_log if entry[1] in TERMINAL]
        assert len(terminal_events) == 1
    finally:
        gate.set()
        manager.shutdown()


def test_exception_marks_job_failed(manager: JobManager) -> None:
    job_id = manager.submit(solve_boom, time_limit_sec=0.5)

    assert wait_for(lambda: manager.get(job_id).status is JobStatus.FAILED)
    job = manager.get(job_id)
    assert job.status is JobStatus.FAILED
    assert job.error is not None
    assert "boom: infeasible" in job.error
    assert manager.result(job_id) is None


def test_same_seed_is_forwarded_and_deterministic() -> None:
    runner = FakeRunner()
    manager = JobManager(runner)
    try:
        first = manager.submit(solve_seeded, time_limit_sec=0.5, seed=123)
        second = manager.submit(solve_seeded, time_limit_sec=0.5, seed=123)

        assert wait_for(
            lambda: manager.get(first).status is JobStatus.DONE
            and manager.get(second).status is JobStatus.DONE
        )
        assert manager.result(first) == manager.result(second) == (123, 861)
        assert manager.get(first).seed == manager.get(second).seed == 123
        assert [kwargs["seed"] for _, _, kwargs in runner.submitted] == [123, 123]
    finally:
        manager.shutdown()


def test_progress_is_monotonic_and_clamped(manager: JobManager) -> None:
    job_id = manager.submit(solve_progress, time_limit_sec=0.2)

    samples: list[float] = []
    deadline = time.monotonic() + 2.0
    while time.monotonic() < deadline:
        job = manager.get(job_id)
        samples.append(job.progress)
        if job.status in TERMINAL:
            break
        time.sleep(0.005)

    assert samples
    assert all(0.0 <= value <= 1.0 for value in samples)
    assert all(later >= earlier for earlier, later in pairwise(samples))
    assert manager.get(job_id).status is JobStatus.DONE
    assert samples[-1] == 1.0


def test_cancel_is_idempotent_after_completion(manager: JobManager) -> None:
    job_id = manager.submit(solve_fast, time_limit_sec=0.5)
    assert wait_for(lambda: manager.get(job_id).status is JobStatus.DONE)

    job = manager.cancel(job_id)

    assert job.status is JobStatus.DONE
    assert manager.result(job_id) == {"cost": 1.0, "seed": None}
