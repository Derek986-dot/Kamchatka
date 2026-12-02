"""Background job queue for long-running solves.

Standard library only: this module never imports the solver or PyVRP, so an
HTTP layer can describe a job even when the heavy dependencies are missing.

The :class:`JobManager` owns the bookkeeping (status, progress, best solution,
event log) while a :class:`Runner` seam owns the actual execution.  The default
:class:`ProcessRunner` runs work in a small process pool; tests and the HTTP
layer may inject any runner that only needs to start a callable and expose a
cancellable handle.
"""

from __future__ import annotations

import inspect
import queue as queue_module
import threading
import time
import uuid
from collections.abc import Callable
from concurrent.futures import ProcessPoolExecutor
from contextlib import suppress
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any, Protocol, runtime_checkable


class JobStatus(StrEnum):
    """Lifecycle of one background job."""

    QUEUED = "queued"
    RUNNING = "running"
    DONE = "done"
    FAILED = "failed"
    CANCELLED = "cancelled"


TERMINAL_STATUSES: frozenset[JobStatus] = frozenset(
    {JobStatus.DONE, JobStatus.FAILED, JobStatus.CANCELLED}
)

ProgressCallback = Callable[..., None]
EventEntry = tuple[float, JobStatus, float]

_PROGRESS_LOG_STEP = 0.05
_MISSING = object()


def _accepts(fn: Callable[..., Any], name: str) -> bool:
    """Whether ``fn`` can receive ``name`` as a positional-or-keyword argument."""
    try:
        parameters = inspect.signature(fn).parameters
    except (TypeError, ValueError):  # builtins and C callables expose no signature
        return False
    parameter = parameters.get(name)
    if parameter is None:
        return False
    return parameter.kind in (
        inspect.Parameter.POSITIONAL_OR_KEYWORD,
        inspect.Parameter.KEYWORD_ONLY,
    )


def _clamp(value: float) -> float:
    return max(0.0, min(1.0, value))


def _invoke(
    fn: Callable[..., Any],
    args: tuple[Any, ...],
    kwargs: dict[str, Any],
    on_progress: ProgressCallback,
) -> Any:
    """Call the user function, passing progress reporting when it accepts it."""
    call_kwargs = dict(kwargs)
    if "on_progress" not in call_kwargs and _accepts(fn, "on_progress"):
        call_kwargs["on_progress"] = on_progress
    return fn(*args, **call_kwargs)


@runtime_checkable
class RunnerHandle(Protocol):
    """Handle returned by :meth:`Runner.submit` for one unit of work."""

    def result(self, timeout: float | None = None) -> object:
        """Block until the work finishes and return its value or raise its error."""
        ...

    def cancel(self) -> bool:
        """Ask for cancellation. ``False`` means the work already left the queue."""
        ...

    def done(self) -> bool:
        """Whether the work has finished, failed or been cancelled."""
        ...


@runtime_checkable
class Runner(Protocol):
    """Execution seam: start work and cancel what is still outstanding."""

    def submit(
        self,
        fn: Callable[..., Any],
        args: tuple[Any, ...],
        kwargs: dict[str, Any],
        on_progress: ProgressCallback,
    ) -> RunnerHandle:
        ...

    def cancel(self) -> None:
        ...

    def shutdown(self) -> None:
        ...


class _ThreadHandle:
    """A handle backed by a plain :class:`concurrent.futures.Future`."""

    def __init__(self, future: Any) -> None:
        self._future = future

    def result(self, timeout: float | None = None) -> object:
        return self._future.result(timeout)

    def cancel(self) -> bool:
        return self._future.cancel()

    def done(self) -> bool:
        return self._future.done()


def _process_entry(
    progress_queue: Any,
    fn: Callable[..., Any],
    args: tuple[Any, ...],
    kwargs: dict[str, Any],
) -> Any:
    """Run one job in a worker process, relaying progress to the parent."""

    def report(best_cost: float | None = None, progress: float | None = None) -> None:
        progress_queue.put((best_cost, progress))

    return _invoke(fn, args, kwargs, report)


class ProcessRunner:
    """Default runner: a small :class:`ProcessPoolExecutor` plus a progress relay."""

    def __init__(self, max_workers: int = 2) -> None:
        if isinstance(max_workers, bool) or not isinstance(max_workers, int) or max_workers < 1:
            raise ValueError(f"max_workers must be an integer >= 1, got {max_workers!r}")
        self._max_workers = max_workers
        self._lock = threading.Lock()
        self._executor: ProcessPoolExecutor | None = None
        self._manager: Any = None
        self._futures: set[Any] = set()

    def _ensure(self) -> tuple[Any, ProcessPoolExecutor]:
        with self._lock:
            if self._manager is None:
                import multiprocessing

                self._manager = multiprocessing.Manager()
            if self._executor is None:
                self._executor = ProcessPoolExecutor(max_workers=self._max_workers)
            return self._manager, self._executor

    def submit(
        self,
        fn: Callable[..., Any],
        args: tuple[Any, ...],
        kwargs: dict[str, Any],
        on_progress: ProgressCallback,
    ) -> RunnerHandle:
        manager, executor = self._ensure()
        proxy_queue = manager.Queue()
        future = executor.submit(_process_entry, proxy_queue, fn, args, kwargs)
        stop = threading.Event()

        def drain() -> None:
            while True:
                try:
                    item = proxy_queue.get(timeout=0.05)
                except queue_module.Empty:
                    if stop.is_set():
                        break
                    continue
                best_cost, progress = item
                on_progress(best_cost=best_cost, progress=progress)

        drainer = threading.Thread(target=drain, daemon=True, name="job-progress-relay")
        drainer.start()
        with self._lock:
            self._futures.add(future)

        def forget(_: Any) -> None:
            with self._lock:
                self._futures.discard(future)

        future.add_done_callback(forget)
        return _ProcessHandle(future, stop, drainer)

    def cancel(self) -> None:
        with self._lock:
            pending = list(self._futures)
        for future in pending:
            future.cancel()

    def shutdown(self) -> None:
        with self._lock:
            executor, manager = self._executor, self._manager
            self._executor = None
            self._manager = None
        if executor is not None:
            executor.shutdown(wait=False, cancel_futures=True)
        if manager is not None:
            manager.shutdown()


class _ProcessHandle:
    """A process-pool future plus the progress-relay thread that feeds it."""

    def __init__(self, future: Any, stop: threading.Event, drainer: threading.Thread) -> None:
        self._future = future
        self._stop = stop
        self._drainer = drainer

    def result(self, timeout: float | None = None) -> object:
        try:
            return self._future.result(timeout)
        finally:
            self._stop.set()
            self._drainer.join(timeout=1.0)

    def cancel(self) -> bool:
        return self._future.cancel()

    def done(self) -> bool:
        return self._future.done()


@dataclass(frozen=True, slots=True)
class Job:
    """An immutable snapshot of one job, safe to hand to another thread."""

    job_id: str
    status: JobStatus
    progress: float
    best_cost: float | None
    elapsed_sec: float
    error: str | None
    seed: int | None
    created_at: float
    updated_at: float
    event_log: tuple[EventEntry, ...] = ()


@dataclass(slots=True)
class _JobState:
    """Mutable state guarded by the manager's lock."""

    job_id: str
    status: JobStatus
    time_limit_sec: float
    seed: int | None
    created_at: float
    updated_at: float
    progress: float = 0.0
    best_cost: float | None = None
    error: str | None = None
    started_mono: float | None = None
    finished_mono: float | None = None
    event_log: list[EventEntry] = field(default_factory=list)
    result: object = _MISSING
    handle: RunnerHandle | None = None
    cancel_requested: bool = False


class JobManager:
    """Track background solves without ever propagating their exceptions."""

    def __init__(self, runner: Runner | None = None) -> None:
        self._runner: Runner = ProcessRunner() if runner is None else runner
        self._lock = threading.RLock()
        self._jobs: dict[str, _JobState] = {}

    # -- submission ---------------------------------------------------------

    def submit(
        self,
        fn: Callable[..., Any],
        *args: Any,
        time_limit_sec: float,
        seed: int | None = None,
        **kwargs: Any,
    ) -> str:
        """Queue ``fn(*args, **kwargs)`` and return its job id immediately."""
        if not callable(fn):
            raise TypeError(f"fn must be callable, got {fn!r}")
        if (
            isinstance(time_limit_sec, bool)
            or not isinstance(time_limit_sec, (int, float))
            or time_limit_sec <= 0
        ):
            raise ValueError(f"time_limit_sec must be positive, got {time_limit_sec!r}")
        if seed is not None and (isinstance(seed, bool) or not isinstance(seed, int)):
            raise ValueError(f"seed must be an int or None, got {seed!r}")

        call_kwargs = dict(kwargs)
        if seed is not None and "seed" not in call_kwargs and _accepts(fn, "seed"):
            call_kwargs["seed"] = seed

        now = time.time()
        job_id = uuid.uuid4().hex
        state = _JobState(
            job_id=job_id,
            status=JobStatus.QUEUED,
            time_limit_sec=float(time_limit_sec),
            seed=seed,
            created_at=now,
            updated_at=now,
        )
        with self._lock:
            self._jobs[job_id] = state
            self._record(state, force=True)

        monitor = threading.Thread(
            target=self._monitor,
            args=(job_id, fn, tuple(args), call_kwargs),
            daemon=True,
            name=f"job-{job_id[:8]}",
        )
        monitor.start()
        return job_id

    def _monitor(
        self,
        job_id: str,
        fn: Callable[..., Any],
        args: tuple[Any, ...],
        kwargs: dict[str, Any],
    ) -> None:
        with self._lock:
            state = self._jobs[job_id]
            if state.cancel_requested or state.status in TERMINAL_STATUSES:
                # Cancelled before the runner ever saw the work.
                self._finish(state, JobStatus.CANCELLED)
                return

        try:
            handle = self._runner.submit(fn, args, kwargs, self._progress_callback(job_id))
        except Exception as exc:  # a runner refusing work is still a job failure
            with self._lock:
                if state.cancel_requested:
                    self._finish(state, JobStatus.CANCELLED)
                else:
                    self._fail(state, exc)
            return

        with self._lock:
            state.handle = handle
            # Re-check under the lock: cancel() may have run while submit() blocked.
            cancelled = state.cancel_requested
            if not cancelled:
                state.status = JobStatus.RUNNING
                state.started_mono = time.monotonic()
                self._record(state)
        if cancelled:
            self._request_handle_cancel(handle)

        try:
            result = handle.result()
        except Exception as exc:
            with self._lock:
                if state.cancel_requested:
                    self._finish(state, JobStatus.CANCELLED)
                else:
                    self._fail(state, exc)
            return

        with self._lock:
            state.result = result
            if state.cancel_requested:
                self._finish(state, JobStatus.CANCELLED)
            else:
                state.progress = 1.0
                self._finish(state, JobStatus.DONE)

    # -- progress -----------------------------------------------------------

    def _progress_callback(self, job_id: str) -> ProgressCallback:
        def report(
            best_cost: float | None = None,
            progress: float | None = None,
        ) -> None:
            with self._lock:
                state = self._jobs.get(job_id)
                if state is None:
                    return
                state.updated_at = time.time()
                if best_cost is not None:
                    state.best_cost = float(best_cost)
                if progress is not None:
                    state.progress = max(state.progress, _clamp(float(progress)))
                self._record(state)

        return report

    # -- lookup and cancellation -------------------------------------------

    def get(self, job_id: str) -> Job:
        """A consistent snapshot of the current state of ``job_id``."""
        with self._lock:
            return self._snapshot(self._job(job_id))

    def progress(self, job_id: str) -> float:
        """Fraction of the time budget consumed, clamped to ``[0.0, 1.0]``."""
        return self.get(job_id).progress

    def result(self, job_id: str) -> object:
        """The stored return value, or ``None`` while the job has none."""
        with self._lock:
            state = self._job(job_id)
            return None if state.result is _MISSING else state.result

    def cancel(self, job_id: str) -> Job:
        """Cancel a queued or running job; terminal jobs are left untouched."""
        with self._lock:
            state = self._job(job_id)
            if state.status in TERMINAL_STATUSES:
                return self._snapshot(state)
            state.cancel_requested = True
            handle = state.handle
            self._finish(state, JobStatus.CANCELLED)
            snapshot = self._snapshot(state)
        self._request_handle_cancel(handle)
        return snapshot

    def shutdown(self) -> None:
        """Cancel whatever is still active and release the runner."""
        with self._lock:
            job_ids = [
                state.job_id
                for state in self._jobs.values()
                if state.status not in TERMINAL_STATUSES
            ]
        for job_id in job_ids:
            self.cancel(job_id)
        # Shutdown must not raise into a calling request handler.
        with suppress(Exception):
            self._runner.shutdown()

    # -- helpers ------------------------------------------------------------

    def _job(self, job_id: str) -> _JobState:
        try:
            return self._jobs[job_id]
        except KeyError:
            raise KeyError(f"unknown job {job_id!r}") from None

    def _request_handle_cancel(self, handle: RunnerHandle | None) -> None:
        if handle is None:
            return
        # Cancellation is best effort; ``cancel_requested`` already decided the outcome.
        with suppress(Exception):
            handle.cancel()

    def _finish(self, state: _JobState, status: JobStatus) -> bool:
        """Move a live job to a terminal state exactly once."""
        if state.status in TERMINAL_STATUSES:
            return False
        state.status = status
        state.finished_mono = time.monotonic()
        self._record(state, force=True)
        return True

    def _fail(self, state: _JobState, exc: BaseException) -> None:
        if state.status in TERMINAL_STATUSES:
            return
        state.error = f"{type(exc).__name__}: {exc}"
        self._finish(state, JobStatus.FAILED)

    def _record(self, state: _JobState, *, force: bool = False) -> None:
        state.updated_at = time.time()
        if not force and state.event_log:
            _, last_status, last_progress = state.event_log[-1]
            if last_status is state.status and state.progress - last_progress < _PROGRESS_LOG_STEP:
                return
        state.event_log.append((state.updated_at, state.status, state.progress))

    def _snapshot(self, state: _JobState) -> Job:
        now_mono = time.monotonic()
        elapsed = 0.0
        if state.started_mono is not None:
            end = state.finished_mono if state.finished_mono is not None else now_mono
            elapsed = max(0.0, end - state.started_mono)
        progress = max(state.progress, _clamp(elapsed / state.time_limit_sec))
        if state.status is JobStatus.DONE:
            progress = 1.0
        return Job(
            job_id=state.job_id,
            status=state.status,
            progress=_clamp(progress),
            best_cost=state.best_cost,
            elapsed_sec=elapsed,
            error=state.error,
            seed=state.seed,
            created_at=state.created_at,
            updated_at=state.updated_at,
            event_log=tuple(state.event_log),
        )
