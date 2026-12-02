"""Saved-run contract from ``data/runs/README.md`` (schema version 1).

The exact solver never writes files. :func:`build_run_document` turns a solved
result into immutable DTOs, :func:`write_run` writes one JSON file atomically,
and :func:`read_run` validates the document on the way back in.

Every DTO validates its own shape, and :class:`RunDocument` additionally
cross-checks the scenario tasks against the published steps. ``from_dict`` is
strict: missing or unknown keys are rejected so a typo cannot silently change
a saved run.
"""

from __future__ import annotations

import json
import os
import re
import tempfile
from collections.abc import Mapping, Sequence
from contextlib import suppress
from dataclasses import dataclass, field
from enum import StrEnum
from math import isclose, isfinite
from pathlib import Path
from types import MappingProxyType
from typing import Any, Final

from .errors import (
    InvalidSolverInputError,
    RunFormatError,
    ScenarioError,
    UnsupportedShiftLimitError,
)
from .exact import (
    ExactResult,
    SolveLimits,
    SolveStatus,
    Task,
    UnservedReason,
    verify_no_route_binding,
    verify_solution,
)
from .graph import RoadGraph
from .model import EdgeKey, TravelMode, VertexRef
from .scenario import EdgeOverride, Scenario

__all__ = [
    "SCHEMA_VERSION",
    "RunDocument",
    "RunResult",
    "RunScenario",
    "RunStatus",
    "RunStep",
    "RunTask",
    "RunTotals",
    "SolverInfo",
    "Unserved",
    "Vehicle",
    "build_run_document",
    "read_run",
    "restore_limits",
    "restore_scenario",
    "write_run",
]

SCHEMA_VERSION: Final = 2
"""Version of the saved-run format understood by this module."""

_HEX64 = re.compile(r"^[0-9a-f]{64}$")
_TOLERANCE = 1e-6


class RunStatus(StrEnum):
    """Saved-run status values from the contract."""

    COMPLETE = "complete"
    PARTIAL = "partial"
    NO_ROUTE = "no_route"


def _require_str(value: Any, *, field_name: str, allow_empty: bool = False) -> str:
    if not isinstance(value, str) or (not allow_empty and not value):
        raise RunFormatError(f"{field_name} must be a non-empty string")
    return value


def _require_int(
    value: Any,
    *,
    field_name: str,
    minimum: int | None = None,
) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise RunFormatError(f"{field_name} must be an integer")
    if minimum is not None and value < minimum:
        raise RunFormatError(f"{field_name} must be >= {minimum}")
    return value


def _require_float(
    value: Any,
    *,
    field_name: str,
    positive: bool = False,
) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not isfinite(value):
        raise RunFormatError(f"{field_name} must be a finite number")
    result = float(value)
    if positive and result <= 0:
        raise RunFormatError(f"{field_name} must be positive")
    if not positive and result < 0:
        raise RunFormatError(f"{field_name} must be non-negative")
    return result


def _as_mapping(value: Any, *, context: str) -> Mapping[str, Any]:
    if not isinstance(value, Mapping):
        raise RunFormatError(f"{context} must be a JSON object")
    return value


def _require_exact_keys(
    value: Any,
    expected: set[str],
    *,
    context: str,
) -> Mapping[str, Any]:
    mapping = _as_mapping(value, context=context)
    actual = set(mapping)
    missing = expected - actual
    extra = actual - expected
    if missing:
        raise RunFormatError(f"{context} is missing keys: {sorted(missing)!r}")
    if extra:
        raise RunFormatError(f"{context} has unknown keys: {sorted(extra)!r}")
    return mapping


@dataclass(frozen=True, slots=True)
class Vehicle:
    """The single vehicle of a run."""

    vehicle_id: str
    service_speed_kmh: float
    transit_speed_kmh: float
    max_shift_s: float | None = None

    def __post_init__(self) -> None:
        object.__setattr__(
            self, "vehicle_id", _require_str(self.vehicle_id, field_name="vehicle_id")
        )
        object.__setattr__(
            self,
            "service_speed_kmh",
            _require_float(self.service_speed_kmh, field_name="service_speed_kmh", positive=True),
        )
        object.__setattr__(
            self,
            "transit_speed_kmh",
            _require_float(self.transit_speed_kmh, field_name="transit_speed_kmh", positive=True),
        )
        if self.max_shift_s is not None:
            object.__setattr__(
                self,
                "max_shift_s",
                _require_float(self.max_shift_s, field_name="max_shift_s", positive=True),
            )


@dataclass(frozen=True, slots=True)
class RunTask:
    """One mandatory directed pass as stored in a saved run."""

    task_id: str
    way_id: int
    from_vertex: int
    to_vertex: int
    priority: int

    def __post_init__(self) -> None:
        object.__setattr__(
            self, "task_id", _require_str(self.task_id, field_name="task_id")
        )
        object.__setattr__(
            self, "way_id", _require_int(self.way_id, field_name="way_id", minimum=0)
        )
        object.__setattr__(
            self,
            "from_vertex",
            _require_int(self.from_vertex, field_name="from_vertex", minimum=0),
        )
        object.__setattr__(
            self,
            "to_vertex",
            _require_int(self.to_vertex, field_name="to_vertex", minimum=0),
        )
        object.__setattr__(
            self,
            "priority",
            _require_int(self.priority, field_name="priority", minimum=1),
        )
        if self.from_vertex == self.to_vertex:
            raise RunFormatError("a task must not start and end at the same vertex")


@dataclass(frozen=True, slots=True)
class RunScenario:
    """Depot, vehicle and tasks of a saved run."""

    depot: VertexRef
    vehicle: Vehicle
    tasks: tuple[RunTask, ...]
    overrides: Mapping[EdgeKey, EdgeOverride] = field(default_factory=dict)

    def __post_init__(self) -> None:
        try:
            depot = self.depot if isinstance(self.depot, VertexRef) else VertexRef(*self.depot)
        except (TypeError, ValueError) as error:
            raise RunFormatError(f"invalid depot {self.depot!r}") from error
        _require_int(depot.way_id, field_name="depot.way_id", minimum=0)
        _require_int(depot.vertex_index, field_name="depot.vertex_index", minimum=0)
        object.__setattr__(self, "depot", depot)

        if not isinstance(self.vehicle, Vehicle):
            raise RunFormatError("scenario.vehicle must be a Vehicle")
        tasks = tuple(self.tasks)
        for task in tasks:
            if not isinstance(task, RunTask):
                raise RunFormatError(f"scenario.tasks contains {task!r}")
        ids = [task.task_id for task in tasks]
        if len(ids) != len(set(ids)):
            raise RunFormatError("scenario.tasks contains duplicate task ids")
        object.__setattr__(self, "tasks", tasks)
        overrides = dict(self.overrides)
        if any(not isinstance(key, EdgeKey) or not isinstance(value, EdgeOverride)
               for key, value in overrides.items()):
            raise RunFormatError("scenario.overrides must map EdgeKey to EdgeOverride")
        object.__setattr__(self, "overrides", MappingProxyType(overrides))


@dataclass(frozen=True, slots=True)
class SolverInfo:
    """Name, version, seed and actual parameters of the solver."""

    name: str
    version: str
    seed: int | None = None
    parameters: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        object.__setattr__(self, "name", _require_str(self.name, field_name="solver.name"))
        object.__setattr__(
            self, "version", _require_str(self.version, field_name="solver.version")
        )
        if self.seed is not None:
            object.__setattr__(
                self, "seed", _require_int(self.seed, field_name="solver.seed")
            )
        if not isinstance(self.parameters, Mapping):
            raise RunFormatError("solver.parameters must be a JSON object")
        object.__setattr__(self, "parameters", MappingProxyType(dict(self.parameters)))


@dataclass(frozen=True, slots=True)
class RunStep:
    """One published step of a saved run."""

    way_id: int
    from_vertex: int
    to_vertex: int
    mode: TravelMode
    task_id: str | None
    distance_m: float
    duration_s: float

    def __post_init__(self) -> None:
        object.__setattr__(
            self, "way_id", _require_int(self.way_id, field_name="step.way_id", minimum=0)
        )
        object.__setattr__(
            self,
            "from_vertex",
            _require_int(self.from_vertex, field_name="step.from_vertex", minimum=0),
        )
        object.__setattr__(
            self,
            "to_vertex",
            _require_int(self.to_vertex, field_name="step.to_vertex", minimum=0),
        )
        if self.from_vertex == self.to_vertex:
            raise RunFormatError("a step must not start and end at the same vertex")
        try:
            mode = self.mode if isinstance(self.mode, TravelMode) else TravelMode(self.mode)
        except ValueError as error:
            raise RunFormatError(f"unknown step mode {self.mode!r}") from error
        object.__setattr__(self, "mode", mode)
        if mode is TravelMode.SERVICE:
            object.__setattr__(
                self, "task_id", _require_str(self.task_id, field_name="step.task_id")
            )
        elif self.task_id is not None:
            raise RunFormatError("a transit step must not name a task")
        object.__setattr__(
            self,
            "distance_m",
            _require_float(self.distance_m, field_name="step.distance_m"),
        )
        object.__setattr__(
            self,
            "duration_s",
            _require_float(self.duration_s, field_name="step.duration_s"),
        )


@dataclass(frozen=True, slots=True)
class Unserved:
    """A task omitted from the accepted trip, with a contract reason."""

    task_id: str
    reason: UnservedReason

    def __post_init__(self) -> None:
        object.__setattr__(
            self, "task_id", _require_str(self.task_id, field_name="unserved.task_id")
        )
        try:
            reason = (
                self.reason
                if isinstance(self.reason, UnservedReason)
                else UnservedReason(self.reason)
            )
        except ValueError as error:
            raise RunFormatError(f"unknown unserved reason {self.reason!r}") from error
        object.__setattr__(self, "reason", reason)


@dataclass(frozen=True, slots=True)
class RunTotals:
    """Published totals in metres and seconds."""

    service_distance_m: float
    transit_distance_m: float
    service_duration_s: float
    transit_duration_s: float

    def __post_init__(self) -> None:
        for name in (
            "service_distance_m",
            "transit_distance_m",
            "service_duration_s",
            "transit_duration_s",
        ):
            object.__setattr__(
                self,
                name,
                _require_float(getattr(self, name), field_name=f"totals.{name}"),
            )


@dataclass(frozen=True, slots=True)
class RunResult:
    """Status, steps, omissions and totals of a saved run."""

    status: RunStatus
    steps: tuple[RunStep, ...]
    unserved: tuple[Unserved, ...]
    totals: RunTotals

    def __post_init__(self) -> None:
        try:
            status = self.status if isinstance(self.status, RunStatus) else RunStatus(self.status)
        except ValueError as error:
            raise RunFormatError(f"unknown run status {self.status!r}") from error
        object.__setattr__(self, "status", status)

        steps = tuple(self.steps)
        for step in steps:
            if not isinstance(step, RunStep):
                raise RunFormatError(f"result.steps contains {step!r}")
        object.__setattr__(self, "steps", steps)

        unserved = tuple(self.unserved)
        for item in unserved:
            if not isinstance(item, Unserved):
                raise RunFormatError(f"result.unserved contains {item!r}")
        object.__setattr__(self, "unserved", unserved)

        if not isinstance(self.totals, RunTotals):
            raise RunFormatError("result.totals must be RunTotals")

        service_ids = [
            step.task_id for step in steps if step.mode is TravelMode.SERVICE
        ]
        if any(task_id is None for task_id in service_ids):
            raise RunFormatError("a service step is missing its task id")
        if len(service_ids) != len(set(service_ids)):
            raise RunFormatError("a task is serviced more than once")

        unserved_ids = [item.task_id for item in unserved]
        if len(unserved_ids) != len(set(unserved_ids)):
            raise RunFormatError("an unserved task is listed more than once")

        service_distance = sum(
            step.distance_m for step in steps if step.mode is TravelMode.SERVICE
        )
        transit_distance = sum(
            step.distance_m for step in steps if step.mode is TravelMode.TRANSIT
        )
        service_duration = sum(
            step.duration_s for step in steps if step.mode is TravelMode.SERVICE
        )
        transit_duration = sum(
            step.duration_s for step in steps if step.mode is TravelMode.TRANSIT
        )
        for name, actual, expected in (
            ("service_distance_m", self.totals.service_distance_m, service_distance),
            ("transit_distance_m", self.totals.transit_distance_m, transit_distance),
            ("service_duration_s", self.totals.service_duration_s, service_duration),
            ("transit_duration_s", self.totals.transit_duration_s, transit_duration),
        ):
            if not isclose(actual, expected, rel_tol=1e-9, abs_tol=_TOLERANCE):
                raise RunFormatError(
                    f"totals.{name}={actual!r} is not the step sum {expected!r}"
                )

        if status is RunStatus.NO_ROUTE:
            if steps:
                raise RunFormatError("no_route must not contain steps")
            if any(
                value != 0.0
                for value in (
                    self.totals.service_distance_m,
                    self.totals.transit_distance_m,
                    self.totals.service_duration_s,
                    self.totals.transit_duration_s,
                )
            ):
                raise RunFormatError("no_route totals must be zero")
        elif status is RunStatus.COMPLETE:
            if unserved:
                raise RunFormatError("complete must not contain unserved tasks")
        elif not unserved:
            raise RunFormatError("partial must contain at least one unserved task")


def _plain(value: Any) -> Any:
    """Recursively convert mapping proxies and tuples into JSON-ready values."""
    if isinstance(value, Mapping):
        return {str(key): _plain(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_plain(item) for item in value]
    return value


@dataclass(frozen=True, slots=True)
class RunDocument:
    """A complete ``data/runs/<run_id>.json`` document."""

    run_id: str
    map_sha256: str
    solver: SolverInfo
    scenario: RunScenario
    result: RunResult
    schema_version: int = SCHEMA_VERSION

    def __post_init__(self) -> None:
        if (
            isinstance(self.schema_version, bool)
            or not isinstance(self.schema_version, int)
            or self.schema_version not in (1, SCHEMA_VERSION)
        ):
            raise RunFormatError(
                f"unsupported schema_version {self.schema_version!r}"
            )
        object.__setattr__(
            self, "run_id", _require_str(self.run_id, field_name="run_id")
        )
        checksum = _require_str(self.map_sha256, field_name="map_sha256")
        if not _HEX64.fullmatch(checksum):
            raise RunFormatError("map_sha256 must be 64 lowercase hex digits")
        object.__setattr__(self, "map_sha256", checksum)
        if not isinstance(self.solver, SolverInfo):
            raise RunFormatError("solver must be a SolverInfo")
        if not isinstance(self.scenario, RunScenario):
            raise RunFormatError("scenario must be a RunScenario")
        if self.schema_version == 1 and self.scenario.overrides:
            raise RunFormatError(
                "schema_version 1 does not support scenario.overrides"
            )
        if not isinstance(self.result, RunResult):
            raise RunFormatError("result must be a RunResult")

        task_by_id = {task.task_id: task for task in self.scenario.tasks}
        serviced: set[str] = set()
        for step in self.result.steps:
            if step.mode is not TravelMode.SERVICE:
                continue
            task = task_by_id.get(step.task_id)
            if task is None:
                raise RunFormatError(
                    f"service step names unknown task {step.task_id!r}"
                )
            if (step.way_id, step.from_vertex, step.to_vertex) != (
                task.way_id,
                task.from_vertex,
                task.to_vertex,
            ):
                raise RunFormatError(
                    f"service step for {task.task_id!r} does not match its span"
                )
            serviced.add(step.task_id)

        unserved_ids = {item.task_id for item in self.result.unserved}
        unknown_unserved = unserved_ids - set(task_by_id)
        if unknown_unserved:
            raise RunFormatError(
                f"unserved names unknown tasks: {sorted(unknown_unserved)!r}"
            )
        if serviced & unserved_ids:
            raise RunFormatError("a task cannot be serviced and unserved at once")
        covered = serviced | unserved_ids
        missing = set(task_by_id) - covered
        if missing:
            raise RunFormatError(
                f"tasks missing from the result: {sorted(missing)!r}"
            )
        if self.result.status is RunStatus.NO_ROUTE and covered != set(task_by_id):
            raise RunFormatError("no_route must list every task as unserved")

    def to_dict(self) -> dict[str, Any]:
        """Return exactly the keys documented in ``data/runs/README.md``."""
        depot = self.scenario.depot
        vehicle = self.scenario.vehicle
        return {
            "schema_version": self.schema_version,
            "run_id": self.run_id,
            "map_sha256": self.map_sha256,
            "solver": {
                "name": self.solver.name,
                "version": self.solver.version,
                "seed": self.solver.seed,
                "parameters": _plain(self.solver.parameters),
            },
            "scenario": {
                "depot": {
                    "way_id": depot.way_id,
                    "vertex_index": depot.vertex_index,
                },
                "vehicle": {
                    "vehicle_id": vehicle.vehicle_id,
                    "service_speed_kmh": vehicle.service_speed_kmh,
                    "transit_speed_kmh": vehicle.transit_speed_kmh,
                    "max_shift_s": vehicle.max_shift_s,
                },
                **({"overrides": [
                    {"way_id": key.way_id, "from_vertex": key.from_vertex,
                     "to_vertex": key.to_vertex, "closed": override.closed,
                     "service_speed_kmh": override.service_speed_kmh,
                     "transit_speed_kmh": override.transit_speed_kmh, "width_m": override.width_m}
                    for key, override in sorted(self.scenario.overrides.items())
                ]} if self.schema_version >= 2 else {}),
                "tasks": [
                    {
                        "task_id": task.task_id,
                        "way_id": task.way_id,
                        "from_vertex": task.from_vertex,
                        "to_vertex": task.to_vertex,
                        "priority": task.priority,
                    }
                    for task in self.scenario.tasks
                ],
            },
            "result": {
                "status": self.result.status.value,
                "steps": [
                    {
                        "way_id": step.way_id,
                        "from_vertex": step.from_vertex,
                        "to_vertex": step.to_vertex,
                        "mode": step.mode.value,
                        "task_id": step.task_id,
                        "distance_m": step.distance_m,
                        "duration_s": step.duration_s,
                    }
                    for step in self.result.steps
                ],
                "unserved": [
                    {"task_id": item.task_id, "reason": item.reason.value}
                    for item in self.result.unserved
                ],
                "totals": {
                    "service_distance_m": self.result.totals.service_distance_m,
                    "transit_distance_m": self.result.totals.transit_distance_m,
                    "service_duration_s": self.result.totals.service_duration_s,
                    "transit_duration_s": self.result.totals.transit_duration_s,
                },
            },
        }

    @classmethod
    def from_dict(cls, payload: Any) -> RunDocument:
        """Parse a saved run, rejecting missing or unknown keys."""
        top = _require_exact_keys(
            payload,
            {"schema_version", "run_id", "map_sha256", "solver", "scenario", "result"},
            context="run document",
        )
        schema_version = _require_int(
            top["schema_version"], field_name="schema_version", minimum=1
        )

        solver_map = _require_exact_keys(
            top["solver"],
            {"name", "version", "seed", "parameters"},
            context="solver",
        )
        seed = solver_map["seed"]
        if seed is not None:
            seed = _require_int(seed, field_name="solver.seed")
        solver = SolverInfo(
            name=_require_str(solver_map["name"], field_name="solver.name"),
            version=_require_str(solver_map["version"], field_name="solver.version"),
            seed=seed,
            parameters=dict(
                _as_mapping(solver_map["parameters"], context="solver.parameters")
            ),
        )

        if schema_version not in (1, SCHEMA_VERSION):
            raise RunFormatError(f"unsupported schema_version {schema_version}")
        scenario_keys = {"depot", "vehicle", "tasks"}
        if schema_version >= 2:
            scenario_keys.add("overrides")
        scenario_map = _require_exact_keys(top["scenario"], scenario_keys, context="scenario")
        depot_map = _require_exact_keys(
            scenario_map["depot"], {"way_id", "vertex_index"}, context="scenario.depot"
        )
        depot = VertexRef(
            _require_int(depot_map["way_id"], field_name="depot.way_id", minimum=0),
            _require_int(
                depot_map["vertex_index"], field_name="depot.vertex_index", minimum=0
            ),
        )
        vehicle_map = _require_exact_keys(
            scenario_map["vehicle"],
            {"vehicle_id", "service_speed_kmh", "transit_speed_kmh", "max_shift_s"},
            context="scenario.vehicle",
        )
        max_shift_s = vehicle_map["max_shift_s"]
        if max_shift_s is not None:
            max_shift_s = _require_float(
                max_shift_s, field_name="vehicle.max_shift_s", positive=True
            )
        vehicle = Vehicle(
            vehicle_id=_require_str(
                vehicle_map["vehicle_id"], field_name="vehicle.vehicle_id"
            ),
            service_speed_kmh=_require_float(
                vehicle_map["service_speed_kmh"],
                field_name="vehicle.service_speed_kmh",
                positive=True,
            ),
            transit_speed_kmh=_require_float(
                vehicle_map["transit_speed_kmh"],
                field_name="vehicle.transit_speed_kmh",
                positive=True,
            ),
            max_shift_s=max_shift_s,
        )

        tasks_payload = scenario_map["tasks"]
        if not isinstance(tasks_payload, Sequence) or isinstance(tasks_payload, (str, bytes)):
            raise RunFormatError("scenario.tasks must be a JSON array")
        run_tasks = []
        for index, item in enumerate(tasks_payload):
            task_map = _require_exact_keys(
                item,
                {"task_id", "way_id", "from_vertex", "to_vertex", "priority"},
                context=f"scenario.tasks[{index}]",
            )
            run_tasks.append(
                RunTask(
                    task_id=_require_str(task_map["task_id"], field_name="task.task_id"),
                    way_id=_require_int(
                        task_map["way_id"], field_name="task.way_id", minimum=0
                    ),
                    from_vertex=_require_int(
                        task_map["from_vertex"], field_name="task.from_vertex", minimum=0
                    ),
                    to_vertex=_require_int(
                        task_map["to_vertex"], field_name="task.to_vertex", minimum=0
                    ),
                    priority=_require_int(
                        task_map["priority"], field_name="task.priority", minimum=1
                    ),
                )
            )
        run_scenario = RunScenario(
            depot=depot, vehicle=vehicle, tasks=tuple(run_tasks),
            overrides=_parse_overrides(scenario_map.get("overrides", [])),
        )

        result_map = _require_exact_keys(
            top["result"], {"status", "steps", "unserved", "totals"}, context="result"
        )
        steps_payload = result_map["steps"]
        if not isinstance(steps_payload, Sequence) or isinstance(steps_payload, (str, bytes)):
            raise RunFormatError("result.steps must be a JSON array")
        run_steps = []
        for index, item in enumerate(steps_payload):
            step_map = _require_exact_keys(
                item,
                {
                    "way_id",
                    "from_vertex",
                    "to_vertex",
                    "mode",
                    "task_id",
                    "distance_m",
                    "duration_s",
                },
                context=f"result.steps[{index}]",
            )
            raw_task = step_map["task_id"]
            task_id = (
                None
                if raw_task is None
                else _require_str(raw_task, field_name="step.task_id")
            )
            run_steps.append(
                RunStep(
                    way_id=_require_int(
                        step_map["way_id"], field_name="step.way_id", minimum=0
                    ),
                    from_vertex=_require_int(
                        step_map["from_vertex"], field_name="step.from_vertex", minimum=0
                    ),
                    to_vertex=_require_int(
                        step_map["to_vertex"], field_name="step.to_vertex", minimum=0
                    ),
                    mode=step_map["mode"],
                    task_id=task_id,
                    distance_m=_require_float(
                        step_map["distance_m"], field_name="step.distance_m"
                    ),
                    duration_s=_require_float(
                        step_map["duration_s"], field_name="step.duration_s"
                    ),
                )
            )

        unserved_payload = result_map["unserved"]
        if not isinstance(unserved_payload, Sequence) or isinstance(
            unserved_payload, (str, bytes)
        ):
            raise RunFormatError("result.unserved must be a JSON array")
        run_unserved = []
        for index, item in enumerate(unserved_payload):
            item_map = _require_exact_keys(
                item, {"task_id", "reason"}, context=f"result.unserved[{index}]"
            )
            run_unserved.append(
                Unserved(
                    task_id=_require_str(
                        item_map["task_id"], field_name="unserved.task_id"
                    ),
                    reason=item_map["reason"],
                )
            )

        totals_map = _require_exact_keys(
            result_map["totals"],
            {
                "service_distance_m",
                "transit_distance_m",
                "service_duration_s",
                "transit_duration_s",
            },
            context="result.totals",
        )
        totals = RunTotals(
            service_distance_m=_require_float(
                totals_map["service_distance_m"], field_name="totals.service_distance_m"
            ),
            transit_distance_m=_require_float(
                totals_map["transit_distance_m"], field_name="totals.transit_distance_m"
            ),
            service_duration_s=_require_float(
                totals_map["service_duration_s"], field_name="totals.service_duration_s"
            ),
            transit_duration_s=_require_float(
                totals_map["transit_duration_s"], field_name="totals.transit_duration_s"
            ),
        )

        run_result = RunResult(
            status=result_map["status"],
            steps=tuple(run_steps),
            unserved=tuple(run_unserved),
            totals=totals,
        )
        return cls(
            run_id=_require_str(top["run_id"], field_name="run_id"),
            map_sha256=_require_str(top["map_sha256"], field_name="map_sha256"),
            solver=solver,
            scenario=run_scenario,
            result=run_result,
            schema_version=schema_version,
        )


def _parse_overrides(payload: Any) -> dict[EdgeKey, EdgeOverride]:
    if not isinstance(payload, list):
        raise RunFormatError("scenario.overrides must be a JSON array")
    overrides: dict[EdgeKey, EdgeOverride] = {}
    key_fields = ("way_id", "from_vertex", "to_vertex")
    setting_fields = ("closed", "service_speed_kmh", "transit_speed_kmh", "width_m")
    for index, entry in enumerate(payload):
        context = f"scenario.overrides[{index}]"
        row = _require_exact_keys(entry, set(key_fields + setting_fields), context=context)
        key = EdgeKey(*(_require_int(row[name], field_name=name, minimum=0)
                        for name in key_fields))
        if abs(key.from_vertex - key.to_vertex) != 1 or key in overrides:
            raise RunFormatError(f"{context}: duplicate or non-atomic edge {key}")
        try:
            overrides[key] = EdgeOverride(**{name: row[name] for name in setting_fields})
        except (ScenarioError, TypeError, OverflowError) as error:
            raise RunFormatError(f"{context}: {error}") from error
    return overrides


def restore_scenario(document: RunDocument, graph: RoadGraph) -> Scenario:
    """Restore v2 inputs against the exact map and turn restriction mode."""
    if document.schema_version == 1:
        raise RunFormatError("v1 may have lost edge overrides and cannot be replayed reliably")
    if document.map_sha256 != graph.map_sha256:
        raise RunFormatError("run map SHA-256 does not match the graph")
    strict = document.solver.parameters.get("strict_restrictions")
    if not isinstance(strict, bool) or strict != graph.strict_restrictions:
        raise RunFormatError("run restriction mode does not match the graph")
    for key in document.scenario.overrides:
        if key not in graph.edges:
            raise RunFormatError(f"override references unknown edge {key}")
    vehicle = document.scenario.vehicle
    return Scenario(
        edges=graph.edges, overrides=document.scenario.overrides,
        service_speed_kmh=vehicle.service_speed_kmh, transit_speed_kmh=vehicle.transit_speed_kmh,
    )


def restore_limits(document: RunDocument) -> SolveLimits | None:
    """Return the exact search budget recorded in ``document``, if known.

    Old or hand-built documents without ``solver.parameters.limits`` do not
    record a budget. ``None`` then means the budget is unknown; the current
    defaults are never substituted.
    """
    if not isinstance(document, RunDocument):
        raise RunFormatError("document must be a RunDocument")
    payload = document.solver.parameters.get("limits")
    if payload is None:
        return None
    row = _require_exact_keys(
        payload, {"max_tasks", "max_states"}, context="solver.parameters.limits"
    )
    return SolveLimits(
        max_tasks=_require_int(
            row["max_tasks"], field_name="limits.max_tasks", minimum=0
        ),
        max_states=_require_int(
            row["max_states"], field_name="limits.max_states", minimum=0
        ),
    )


def build_run_document(
    *,
    run_id: str,
    graph: RoadGraph,
    scenario: Scenario,
    depot: VertexRef,
    tasks: Sequence[Task],
    vehicle_id: str,
    result: ExactResult,
    solver: SolverInfo | None = None,
    seed: int | None = None,
    max_shift_s: float | None = None,
) -> RunDocument:
    """Turn a solved ``ExactResult`` into a validated run document.

    The solver itself never writes anything; this is the explicit boundary
    between computation and persistence. Before any DTO is built, the claimed
    result is replayed with :func:`verify_solution` against the supplied graph,
    scenario, depot, and tasks, so a document cannot assert a trip that its own
    inputs do not support. A ``no_route`` result is additionally required to be
    bound to exactly these inputs (:func:`verify_no_route_binding`), without
    repeating the search. When the result records the exact search budget, it is
    written to ``solver.parameters.limits`` as the single source of truth; an
    unknown budget is left unrecorded instead of substituting the defaults.
    ``max_shift_s`` is outside the exact benchmark
    contract and is rejected instead of being silently ignored.
    """
    if not isinstance(result, ExactResult):
        raise InvalidSolverInputError(f"result must be an ExactResult, got {result!r}")
    if max_shift_s is not None:
        raise UnsupportedShiftLimitError(max_shift_s)
    if scenario.service_speed_kmh is None or scenario.transit_speed_kmh is None:
        raise InvalidSolverInputError(
            "scenario must define both service_speed_kmh and transit_speed_kmh"
        )

    task_list = tuple(tasks)
    verify_solution(graph, scenario, depot, task_list, result)
    if result.status is SolveStatus.NO_ROUTE:
        verify_no_route_binding(graph, scenario, depot, task_list, result)
    run_tasks = tuple(
        RunTask(
            task_id=task.task_id,
            way_id=task.span.way_id,
            from_vertex=task.span.from_vertex,
            to_vertex=task.span.to_vertex,
            priority=task.priority,
        )
        for task in task_list
    )
    run_scenario = RunScenario(
        depot=depot,
        vehicle=Vehicle(
            vehicle_id=vehicle_id,
            service_speed_kmh=scenario.service_speed_kmh,
            transit_speed_kmh=scenario.transit_speed_kmh,
            max_shift_s=max_shift_s,
        ),
        tasks=run_tasks,
        overrides=scenario.overrides,
    )

    if result.status is SolveStatus.COMPLETE:
        status = RunStatus.COMPLETE
    elif result.status is SolveStatus.NO_ROUTE:
        status = RunStatus.NO_ROUTE
    else:  # pragma: no cover - SolveStatus currently has two members
        raise InvalidSolverInputError(
            f"unsupported solve status {result.status!r}"
        )

    run_steps = tuple(
        RunStep(
            way_id=step.ref.way_id,
            from_vertex=step.ref.from_vertex,
            to_vertex=step.ref.to_vertex,
            mode=step.mode,
            task_id=step.task_id,
            distance_m=step.distance_m,
            duration_s=step.duration_s,
        )
        for step in result.steps
    )
    run_unserved = tuple(
        Unserved(task_id=item.task_id, reason=item.reason) for item in result.unserved
    )
    totals = RunTotals(
        service_distance_m=result.totals.service_distance_m,
        transit_distance_m=result.totals.transit_distance_m,
        service_duration_s=result.totals.service_duration_s,
        transit_duration_s=result.totals.transit_duration_s,
    )
    run_result = RunResult(
        status=status, steps=run_steps, unserved=run_unserved, totals=totals
    )

    parameters: dict[str, Any]
    if solver is None:
        from . import __version__

        name, version, seed_value = "exact", __version__, seed
        parameters = {
            "quantization": {
                "distance": "floor(m*1000+0.5) mm",
                "duration": "floor(s*1000000+0.5) us",
            },
            "strict_restrictions": result.strict_restrictions,
            "task_count": result.stats.task_count,
            "expanded_states": result.stats.expanded_states,
            "discovered_states": result.stats.discovered_states,
        }
    else:
        name, version, seed_value = solver.name, solver.version, solver.seed
        parameters = dict(solver.parameters)
        parameters["strict_restrictions"] = result.strict_restrictions

    # The result of the original solve is the single source of truth for the
    # budget. A user-supplied SolverInfo can neither hide the actual limits nor
    # pass its own values off as the budget of a run that never recorded one.
    if result.limits is None:
        parameters.pop("limits", None)
    else:
        parameters["limits"] = {
            "max_tasks": result.limits.max_tasks,
            "max_states": result.limits.max_states,
        }

    solver = SolverInfo(
        name=name, version=version, seed=seed_value, parameters=parameters
    )

    return RunDocument(
        run_id=run_id,
        map_sha256=graph.map_sha256,
        solver=solver,
        scenario=run_scenario,
        result=run_result,
        schema_version=SCHEMA_VERSION,
    )


def write_run(document: RunDocument, path: str | Path) -> Path:
    """Write ``document`` atomically to ``<run_id>.json`` and return the path."""
    if not isinstance(document, RunDocument):
        raise RunFormatError("document must be a RunDocument")
    target = Path(path)
    if target.suffix.lower() != ".json" or target.stem != document.run_id:
        raise RunFormatError(
            f"saved run must be {document.run_id!r}.json, got {target.name!r}"
        )
    target.parent.mkdir(parents=True, exist_ok=True)
    payload = document.to_dict()
    descriptor, temporary = tempfile.mkstemp(
        dir=target.parent, prefix=f".{document.run_id}.", suffix=".tmp"
    )
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, indent=2, ensure_ascii=False)
            handle.write("\n")
        os.replace(temporary, target)
    except BaseException:
        with suppress(FileNotFoundError):
            os.unlink(temporary)
        raise
    return target


def read_run(path: str | Path) -> RunDocument:
    """Read and validate one saved run from ``path``."""
    source = Path(path)
    try:
        text = source.read_text(encoding="utf-8")
    except OSError as error:
        raise RunFormatError(f"cannot read run {source}: {error}") from error
    try:
        payload = json.loads(text)
    except json.JSONDecodeError as error:
        raise RunFormatError(f"run {source} is not valid JSON: {error}") from error
    return RunDocument.from_dict(payload)
