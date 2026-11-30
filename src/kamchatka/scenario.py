"""Immutable scenario layer on top of a fixed map snapshot.

The map and its topology never change. Everything a caller may tune for one
run — closed edges, per-mode speeds, an override of the declared width — lives
here, keyed by directed edge, and is merged over the base map values on read.
Scenarios are values: every change returns a new instance, so one scenario can
never leak into another, and the opposite direction of an edge is untouched
unless it is patched explicitly.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from math import isfinite
from types import MappingProxyType
from typing import Final

from .errors import EdgeUnavailableError, ScenarioError, UnavailableReason, UnknownEdgeError
from .model import Direction, Edge, EdgeKey, TravelMode

_KMH_TO_MS: Final = 1.0 / 3.6


def _validate_speed(value: float | None, *, field_name: str) -> None:
    if value is None:
        return
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not isfinite(value):
        raise ScenarioError(f"{field_name} must be a finite number", field=field_name, value=value)
    if value <= 0:
        raise ScenarioError(f"{field_name} must be positive", field=field_name, value=value)


def _validate_width(value: float | None) -> None:
    if value is None:
        return
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not isfinite(value):
        raise ScenarioError("width_m must be a finite number", field="width_m", value=value)
    if value <= 0:
        raise ScenarioError("width_m must be positive", field="width_m", value=value)


@dataclass(frozen=True, slots=True)
class EdgeOverride:
    """Effective per-edge settings; ``None`` means "inherit the map value"."""

    closed: bool = False
    service_speed_kmh: float | None = None
    transit_speed_kmh: float | None = None
    width_m: float | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.closed, bool):
            raise ScenarioError("closed must be a boolean", field="closed", value=self.closed)
        _validate_speed(self.service_speed_kmh, field_name="service_speed_kmh")
        _validate_speed(self.transit_speed_kmh, field_name="transit_speed_kmh")
        _validate_width(self.width_m)

    def merged(self, patch: EdgePatch) -> EdgeOverride:
        """Apply a partial patch, keeping every field it does not set."""
        return EdgeOverride(
            closed=self.closed if patch.closed is None else patch.closed,
            service_speed_kmh=(
                self.service_speed_kmh
                if patch.service_speed_kmh is None
                else patch.service_speed_kmh
            ),
            transit_speed_kmh=(
                self.transit_speed_kmh
                if patch.transit_speed_kmh is None
                else patch.transit_speed_kmh
            ),
            width_m=self.width_m if patch.width_m is None else patch.width_m,
        )


@dataclass(frozen=True, slots=True)
class EdgePatch:
    """Partial override; ``None`` fields keep the current value.

    Width cannot be reset to "absent" through a patch: use
    :meth:`Scenario.without_override` to drop the whole override.
    """

    closed: bool | None = None
    service_speed_kmh: float | None = None
    transit_speed_kmh: float | None = None
    width_m: float | None = None

    def __post_init__(self) -> None:
        if self.closed is not None and not isinstance(self.closed, bool):
            raise ScenarioError("closed must be a boolean", field="closed", value=self.closed)
        _validate_speed(self.service_speed_kmh, field_name="service_speed_kmh")
        _validate_speed(self.transit_speed_kmh, field_name="transit_speed_kmh")
        _validate_width(self.width_m)


_EMPTY_OVERRIDE: Final = EdgeOverride()


@dataclass(frozen=True, slots=True)
class EdgeCost:
    """Distance and travel time of one directed atomic edge."""

    distance_m: float
    duration_s: float


@dataclass(frozen=True, slots=True)
class Scenario:
    """Overrides applied on top of one immutable set of edges.

    ``edges`` is the graph's edge mapping; it is excluded from equality and
    ``repr`` so scenarios stay cheap to compare and print.
    """

    edges: Mapping[EdgeKey, Edge] = field(repr=False, compare=False)
    overrides: Mapping[EdgeKey, EdgeOverride] = field(default_factory=dict)
    service_speed_kmh: float | None = None
    transit_speed_kmh: float | None = None

    def __post_init__(self) -> None:
        _validate_speed(self.service_speed_kmh, field_name="service_speed_kmh")
        _validate_speed(self.transit_speed_kmh, field_name="transit_speed_kmh")
        overrides = dict(self.overrides)
        for edge_key in overrides:
            self._edge(edge_key)
        object.__setattr__(self, "overrides", MappingProxyType(overrides))

    @classmethod
    def new(
        cls,
        edges: Mapping[EdgeKey, Edge],
        *,
        service_speed_kmh: float | None = None,
        transit_speed_kmh: float | None = None,
    ) -> Scenario:
        """Create a base scenario with no overrides."""
        return cls(
            edges=edges,
            service_speed_kmh=service_speed_kmh,
            transit_speed_kmh=transit_speed_kmh,
        )

    def _edge(self, edge_key: EdgeKey) -> Edge:
        try:
            return self.edges[edge_key]
        except KeyError:
            raise UnknownEdgeError(edge_key) from None

    def override_for(self, edge_key: EdgeKey) -> EdgeOverride:
        """Override of ``edge_key`` or the empty default."""
        return self.overrides.get(edge_key, _EMPTY_OVERRIDE)

    def is_closed(self, edge_key: EdgeKey) -> bool:
        return self.override_for(edge_key).closed

    def closed_edges(self) -> frozenset[EdgeKey]:
        return frozenset(key for key, value in self.overrides.items() if value.closed)

    def default_speed_kmh(self, mode: TravelMode) -> float | None:
        """Vehicle speed of ``mode`` when no per-edge override is present."""
        if mode is TravelMode.SERVICE:
            return self.service_speed_kmh
        if mode is TravelMode.TRANSIT:
            return self.transit_speed_kmh
        raise ScenarioError(f"unknown travel mode {mode!r}", field="mode", value=mode)

    def effective_speed_kmh(self, edge_key: EdgeKey, mode: TravelMode) -> float | None:
        """Per-edge speed, falling back to the vehicle speed of ``mode``."""
        override = self.override_for(edge_key)
        if mode is TravelMode.SERVICE:
            return (
                override.service_speed_kmh
                if override.service_speed_kmh is not None
                else self.service_speed_kmh
            )
        if mode is TravelMode.TRANSIT:
            return (
                override.transit_speed_kmh
                if override.transit_speed_kmh is not None
                else self.transit_speed_kmh
            )
        raise ScenarioError(f"unknown travel mode {mode!r}", field="mode", value=mode)

    def effective_width(self, edge_key: EdgeKey) -> float | None:
        """Scenario width if patched, otherwise the width declared by the map."""
        override = self.override_for(edge_key)
        return override.width_m if override.width_m is not None else self._edge(edge_key).width_m

    def with_override(self, edge_key: EdgeKey, patch: EdgePatch) -> Scenario:
        """Return a new scenario with ``patch`` merged into ``edge_key``."""
        self._edge(edge_key)
        overrides = dict(self.overrides)
        overrides[edge_key] = self.override_for(edge_key).merged(patch)
        return replace(self, overrides=overrides)

    def without_override(self, edge_key: EdgeKey) -> Scenario:
        """Return a new scenario without any override on ``edge_key``."""
        self._edge(edge_key)
        if edge_key not in self.overrides:
            return self
        overrides = dict(self.overrides)
        del overrides[edge_key]
        return replace(self, overrides=overrides)

    def cost(self, edge_key: EdgeKey, mode: TravelMode) -> EdgeCost:
        """Distance and time of ``edge_key`` or an explicit reason it is unavailable."""
        edge = self._edge(edge_key)
        if self.is_closed(edge_key):
            raise EdgeUnavailableError(edge_key=edge_key, reason=UnavailableReason.CLOSED)
        if edge.direction is Direction.UNKNOWN:
            raise EdgeUnavailableError(
                edge_key=edge_key,
                reason=UnavailableReason.UNKNOWN_DIRECTION,
                detail=f"way {edge.way_id} has unknown direction",
            )
        speed_kmh = self.effective_speed_kmh(edge_key, mode)
        if speed_kmh is None:
            raise EdgeUnavailableError(
                edge_key=edge_key,
                reason=UnavailableReason.MISSING_SPEED,
                detail=f"no {mode.value} speed configured",
            )
        return EdgeCost(
            distance_m=edge.length_m,
            duration_s=edge.length_m / (speed_kmh / 3.6),
        )