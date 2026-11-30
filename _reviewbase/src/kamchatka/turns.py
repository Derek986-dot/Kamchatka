"""Turn restriction engine.

The engine answers one question: given the node we just reached and the edge
we used to reach it, which outgoing edges are legal? Two families of OSM
restrictions are supported.

* Node based ``no_*`` / ``only_*`` relations. They fire for one directed entry:
  the incoming edge must belong to ``from_way_id`` and must end at the via
  node. ``no_u_turn`` with the same from/to way only blocks the exact reverse
  edge, because driving straight through an intersection is not a U-turn.
* Via way relations. The via line is compiled into directed edge-key sequences
  for every orientation that connects the from-way entry to the to-way exit.
  Partial matches travel inside :class:`TurnState`, an immutable and hashable
  value, so a restriction is armed only after the whole via line was driven.

Several restrictions can overlap. Every applicable ``no_*`` blocks, every
applicable ``only_*`` narrows the allowed set by intersection, and a blocked
edge stays blocked even if an ``only_*`` rule would allow it.

Strict mode raises for a relation whose applicability is unproven. The error
is localized to the known via node or to the known from-way/via-way entry
nodes. If no entry can be located, it is still scoped to the relation's
from-way when that way is known; without even a from-way, strict mode fails
closed for every non-start traversal. ``TurnState()`` without an incoming edge
keeps the normal start contract.

The engine is built once per map snapshot. It never scans the whole map while
answering a neighbour query: only the sorted local index of the current node is
consulted.
"""

from __future__ import annotations

from dataclasses import dataclass

from .errors import UnsupportedRestrictionError
from .model import (
    Diagnostic,
    Diagnostics,
    Direction,
    Edge,
    EdgeKey,
    MapData,
    NodeId,
    Restriction,
    RestrictionKind,
    RestrictionStatus,
    Severity,
    opposite_key,
)
from .scenario import Scenario

__all__ = ["AllowedNext", "TurnRules", "TurnState"]


@dataclass(frozen=True, slots=True)
class _ViaProgress:
    """How far one via-way sequence was followed.

    ``remaining`` never contains consumed edges. An empty tuple means the whole
    sequence was traversed and the restriction is armed at ``exit_node``.
    """

    relation_id: int
    exit_node: NodeId
    remaining: tuple[EdgeKey, ...]

    def sort_key(self) -> tuple[int, str, tuple[EdgeKey, ...]]:
        return (self.relation_id, str(self.exit_node), self.remaining)


@dataclass(frozen=True, slots=True)
class TurnState:
    """Incoming edge plus the progress of still active via-way matches."""

    incoming: EdgeKey | None = None
    progress: tuple[_ViaProgress, ...] = ()


@dataclass(frozen=True, slots=True)
class AllowedNext:
    """One legal continuation and the turn state that follows it."""

    edge: Edge
    state: TurnState


@dataclass(frozen=True, slots=True)
class _NodeRule:
    relation_id: int
    kind: RestrictionKind
    from_way_id: int
    to_way_id: int
    node_id: NodeId
    reverse_only: bool
    """``True`` for ``no_u_turn`` with the same from/to way."""


@dataclass(frozen=True, slots=True)
class _ViaRule:
    relation_id: int
    kind: RestrictionKind
    from_way_id: int
    to_way_id: int
    entry_node: NodeId
    exit_node: NodeId
    sequence: tuple[EdgeKey, ...]


@dataclass(frozen=True, slots=True)
class _ViaInfo:
    kind: RestrictionKind
    to_way_id: int


@dataclass(frozen=True, slots=True)
class _Unproven:
    """An APPLIED-but-uncompilable or non-APPLIED relation."""

    relation_id: int
    from_way_id: int | None
    via_node_id: NodeId | None
    entry_nodes: frozenset[NodeId]
    reason: str


@dataclass(frozen=True, slots=True)
class _Blocker:
    relation_id: int
    exact_key: EdgeKey | None
    way_id: int | None

    def blocks(self, edge: Edge) -> bool:
        if self.exact_key is not None and self.exact_key == edge.key:
            return True
        return self.way_id is not None and self.way_id == edge.way_id


@dataclass(frozen=True, slots=True)
class _OnlyAllow:
    """Union of the continuations one ``only_*`` relation permits here.

    ``ways`` covers a completed alternative that leaves on the to-way;
    ``keys`` covers a still open via alternative that must keep moving along
    the via line. An edge satisfies the relation when it matches either part,
    so alternatives of one relation no longer block each other.
    """

    ways: frozenset[int] = frozenset()
    keys: frozenset[EdgeKey] = frozenset()

    def allows(self, edge: Edge) -> bool:
        return edge.way_id in self.ways or edge.key in self.keys


def _kind_from_name(name: str | None) -> RestrictionKind | None:
    if name is None:
        return None
    if name.startswith("no_"):
        return RestrictionKind.NO
    if name.startswith("only_"):
        return RestrictionKind.ONLY
    return None


def _node_sort_key(node_id: NodeId) -> tuple[int, object]:
    return (0, node_id) if isinstance(node_id, int) else (1, node_id)


def _diagnostic(relation_id: int, message: str) -> Diagnostic:
    return Diagnostic(
        code="restriction_compile",
        message=message,
        severity=Severity.WARNING,
        relation_id=relation_id,
    )


class TurnRules:
    """Compiled turn restrictions of one immutable map snapshot."""

    def __init__(self, data: MapData, *, strict: bool = False) -> None:
        self._data = data
        self._strict = strict

        outgoing: dict[NodeId, list[Edge]] = {}
        for edge in data.edges.values():
            outgoing.setdefault(edge.from_node, []).append(edge)
        self._outgoing: dict[NodeId, tuple[Edge, ...]] = {
            node: tuple(sorted(edges, key=lambda item: item.key))
            for node, edges in outgoing.items()
        }

        node_rules: dict[NodeId, list[_NodeRule]] = {}
        via_rules: list[_ViaRule] = []
        via_info: dict[int, _ViaInfo] = {}
        unproven: list[_Unproven] = []
        diagnostics: list[Diagnostic] = []

        for restriction in sorted(data.restrictions, key=lambda item: item.relation_id):
            kind = restriction.kind or _kind_from_name(restriction.restriction)
            if kind is None or not restriction.applied:
                unproven.append(self._unproven_from(restriction, kind))
                continue
            if restriction.from_way_id is None or restriction.to_way_id is None:
                via_node = restriction.via_node_id
                unproven.append(
                    _Unproven(
                        relation_id=restriction.relation_id,
                        from_way_id=restriction.from_way_id,
                        # Keep an existing via node so strict mode stays local
                        # instead of falling back to a graph-wide failure.
                        via_node_id=via_node if via_node in data.nodes else None,
                        entry_nodes=self._via_entry_nodes(
                            restriction.from_way_id,
                            restriction.via_way_id,
                        ),
                        reason="missing from or to way",
                    )
                )
                continue
            if restriction.via_way_id is not None:
                compiled = self._compile_via(restriction, kind, diagnostics)
                via_rules.extend(compiled)
                via_info[restriction.relation_id] = _ViaInfo(
                    kind=kind,
                    to_way_id=restriction.to_way_id,
                )
                entry_nodes = self._via_entry_nodes(
                    restriction.from_way_id,
                    restriction.via_way_id,
                )
                if not compiled:
                    unproven.append(
                        _Unproven(
                            relation_id=restriction.relation_id,
                            from_way_id=restriction.from_way_id,
                            via_node_id=None,
                            entry_nodes=entry_nodes,
                            reason="via way cannot be compiled into directed edges",
                        )
                    )
                else:
                    # Compilation is per approach: one working entry must not
                    # hide another entry that has no directed via-to sequence.
                    resolved = {rule.entry_node for rule in compiled}
                    for entry in sorted(entry_nodes - resolved, key=_node_sort_key):
                        diagnostics.append(
                            _diagnostic(
                                restriction.relation_id,
                                f"via way entry at {entry!r} has no directed "
                                "sequence onto the to-way",
                            )
                        )
                        unproven.append(
                            _Unproven(
                                relation_id=restriction.relation_id,
                                from_way_id=restriction.from_way_id,
                                via_node_id=None,
                                entry_nodes=frozenset({entry}),
                                reason=(
                                    "via way entry has no directed sequence "
                                    "onto the to-way"
                                ),
                            )
                        )
                continue
            if restriction.via_node_id is None:
                unproven.append(
                    _Unproven(
                        relation_id=restriction.relation_id,
                        from_way_id=restriction.from_way_id,
                        via_node_id=None,
                        entry_nodes=frozenset(),
                        reason="no via node to anchor the restriction",
                    )
                )
                continue
            node = restriction.via_node_id
            if node not in data.nodes:
                diagnostics.append(
                    _diagnostic(
                        restriction.relation_id,
                        f"via node {node!r} is not present in the graph",
                    )
                )
                unproven.append(
                    _Unproven(
                        relation_id=restriction.relation_id,
                        from_way_id=restriction.from_way_id,
                        via_node_id=None,
                        entry_nodes=frozenset(),
                        reason="via node is missing from the graph",
                    )
                )
                continue
            reverse_only = (
                kind is RestrictionKind.NO
                and restriction.from_way_id == restriction.to_way_id
                and (restriction.restriction or "").startswith("no_u_turn")
            )
            node_rules.setdefault(node, []).append(
                _NodeRule(
                    relation_id=restriction.relation_id,
                    kind=kind,
                    from_way_id=restriction.from_way_id,
                    to_way_id=restriction.to_way_id,
                    node_id=node,
                    reverse_only=reverse_only,
                )
            )

        # Distinct directed via sequences from one entry to the to-way cannot be
        # chosen between. The map does not disambiguate them, so the approach is
        # ambiguous: strict mode must not claim it proved the restriction, while
        # lenient mode keeps the union of the alternatives (see _only_constraints).
        sequences: dict[tuple[int, int, NodeId], set[tuple[EdgeKey, ...]]] = {}
        for rule in via_rules:
            key = (rule.relation_id, rule.from_way_id, rule.entry_node)
            sequences.setdefault(key, set()).add(rule.sequence)
        from_ways = {rule.relation_id: rule.from_way_id for rule in via_rules}
        ambiguous: dict[int, set[NodeId]] = {}
        for (relation_id, _from_way, entry_node), found in sorted(
            sequences.items(), key=lambda item: (item[0][0], str(item[0][2]))
        ):
            if len(found) < 2:
                continue
            ambiguous.setdefault(relation_id, set()).add(entry_node)
            diagnostics.append(
                _diagnostic(
                    relation_id,
                    f"via way alternatives entering at {entry_node!r} are ambiguous",
                )
            )
        for relation_id, entry_nodes in sorted(ambiguous.items()):
            unproven.append(
                _Unproven(
                    relation_id=relation_id,
                    from_way_id=from_ways[relation_id],
                    via_node_id=None,
                    entry_nodes=frozenset(entry_nodes),
                    reason="ambiguous via way alternatives for one approach",
                )
            )

        self._node_rules: dict[NodeId, tuple[_NodeRule, ...]] = {
            node: tuple(sorted(rules, key=lambda item: item.relation_id))
            for node, rules in node_rules.items()
        }
        self._via_rules: tuple[_ViaRule, ...] = tuple(
            sorted(
                via_rules,
                key=lambda item: (
                    item.relation_id,
                    str(item.entry_node),
                    str(item.exit_node),
                    item.sequence,
                ),
            )
        )
        via_by_entry: dict[NodeId, list[_ViaRule]] = {}
        for rule in self._via_rules:
            via_by_entry.setdefault(rule.entry_node, []).append(rule)
        self._via_by_entry: dict[NodeId, tuple[_ViaRule, ...]] = {
            node: tuple(rules) for node, rules in via_by_entry.items()
        }
        self._via_info = via_info
        self._unproven: tuple[_Unproven, ...] = tuple(
            sorted(unproven, key=lambda item: item.relation_id)
        )
        self._diagnostics: Diagnostics = Diagnostics(tuple(diagnostics))

    # ------------------------------------------------------------------ public

    @property
    def diagnostics(self) -> Diagnostics:
        """Problems met while compiling restrictions, never ERROR severity."""
        return self._diagnostics

    def allowed_next(
        self,
        node_id: NodeId,
        state: TurnState,
        scenario: Scenario,
    ) -> tuple[AllowedNext, ...]:
        """Legal continuations from ``node_id`` after ``state``."""
        incoming = self._incoming_edge(state)
        if self._strict and incoming is not None:
            self._check_strict(node_id, incoming)

        blockers = self._blockers(node_id, state)
        constraints = self._only_constraints(node_id, state)
        result: list[AllowedNext] = []
        for edge in self._outgoing.get(node_id, ()):
            if not edge.traversable:
                continue
            if scenario.is_closed(edge.key):
                continue
            if any(not allow.allows(edge) for allow in constraints.values()):
                continue
            if any(blocker.blocks(edge) for blocker in blockers):
                continue
            result.append(AllowedNext(edge=edge, state=self._advance(edge, state, node_id)))
        return tuple(result)

    def blocking_relation(
        self,
        node_id: NodeId,
        state: TurnState,
        edge_key: EdgeKey,
    ) -> int | None:
        """Relation that forbids ``edge_key`` after ``state``, if any."""
        edge = self._data.edges.get(edge_key)
        if edge is None:
            return None
        blockers = self._blockers(node_id, state)
        for blocker in blockers:
            if blocker.blocks(edge):
                return blocker.relation_id
        rejected = [
            relation_id
            for relation_id, allow in self._only_constraints(node_id, state).items()
            if not allow.allows(edge)
        ]
        return min(rejected, default=None)

    # --------------------------------------------------------------- internals

    def _blockers(
        self, node_id: NodeId, state: TurnState
    ) -> tuple[_Blocker, ...]:
        """Applicable ``no_*`` continuations that must be excluded."""
        blockers: list[_Blocker] = []
        incoming = self._incoming_edge(state)
        if incoming is not None and incoming.to_node == node_id:
            for rule in self._node_rules.get(node_id, ()):
                if rule.from_way_id != incoming.way_id:
                    continue
                if rule.kind is RestrictionKind.NO:
                    blockers.append(
                        _Blocker(
                            relation_id=rule.relation_id,
                            exact_key=(
                                opposite_key(incoming.key)
                                if rule.reverse_only
                                else None
                            ),
                            way_id=None if rule.reverse_only else rule.to_way_id,
                        )
                    )
        for item in state.progress:
            if item.remaining or item.exit_node != node_id:
                continue
            info = self._via_info.get(item.relation_id)
            if info is None or info.kind is not RestrictionKind.NO:
                continue
            blockers.append(
                _Blocker(
                    relation_id=item.relation_id,
                    exact_key=None,
                    way_id=info.to_way_id,
                )
            )
        return tuple(sorted(blockers, key=lambda item: item.relation_id))

    def _only_constraints(
        self, node_id: NodeId, state: TurnState
    ) -> dict[int, _OnlyAllow]:
        """Per-relation union of every ``only_*`` continuation allowed here.

        A completed alternative contributes its to-way; an unfinished via
        alternative contributes the next via edge. Alternatives of one relation
        are unioned, while independent relations are intersected by the caller.
        """
        ways: dict[int, set[int]] = {}
        keys: dict[int, set[EdgeKey]] = {}
        incoming = self._incoming_edge(state)
        if incoming is not None and incoming.to_node == node_id:
            for rule in self._node_rules.get(node_id, ()):
                if rule.kind is not RestrictionKind.ONLY:
                    continue
                if rule.from_way_id != incoming.way_id:
                    continue
                ways.setdefault(rule.relation_id, set()).add(rule.to_way_id)
            for rule in self._via_by_entry.get(node_id, ()):
                if rule.from_way_id != incoming.way_id:
                    continue
                if self._via_info[rule.relation_id].kind is not RestrictionKind.ONLY:
                    continue
                keys.setdefault(rule.relation_id, set()).add(rule.sequence[0])
        for item in state.progress:
            info = self._via_info.get(item.relation_id)
            if info is None or info.kind is not RestrictionKind.ONLY:
                continue
            if item.remaining:
                keys.setdefault(item.relation_id, set()).add(item.remaining[0])
            elif item.exit_node == node_id:
                ways.setdefault(item.relation_id, set()).add(info.to_way_id)
        relations = set(ways) | set(keys)
        return {
            relation_id: _OnlyAllow(
                ways=frozenset(ways.get(relation_id, ())),
                keys=frozenset(keys.get(relation_id, ())),
            )
            for relation_id in relations
        }

    def _incoming_edge(self, state: TurnState) -> Edge | None:
        if state.incoming is None:
            return None
        return self._data.edges.get(state.incoming)

    def _advance(self, edge: Edge, state: TurnState, node_id: NodeId) -> TurnState:
        progress: list[_ViaProgress] = []
        for item in state.progress:
            if item.remaining and item.remaining[0] == edge.key:
                progress.append(
                    _ViaProgress(
                        relation_id=item.relation_id,
                        exit_node=item.exit_node,
                        remaining=item.remaining[1:],
                    )
                )
        incoming = self._incoming_edge(state)
        if incoming is not None:
            for rule in self._via_by_entry.get(node_id, ()):
                if rule.from_way_id == incoming.way_id and rule.sequence[0] == edge.key:
                    progress.append(
                        _ViaProgress(
                            relation_id=rule.relation_id,
                            exit_node=rule.exit_node,
                            remaining=rule.sequence[1:],
                        )
                    )
        unique = {item: None for item in progress}
        ordered = tuple(sorted(unique, key=_ViaProgress.sort_key))
        return TurnState(incoming=edge.key, progress=ordered)


    def _compile_via(
        self,
        restriction: Restriction,
        kind: RestrictionKind,
        diagnostics: list[Diagnostic],
    ) -> tuple[_ViaRule, ...]:
        from_way = self._data.ways.get(restriction.from_way_id)  # type: ignore[arg-type]
        to_way = self._data.ways.get(restriction.to_way_id)  # type: ignore[arg-type]
        via_way = self._data.ways.get(restriction.via_way_id)  # type: ignore[arg-type]
        if from_way is None or to_way is None or via_way is None:
            diagnostics.append(
                _diagnostic(
                    restriction.relation_id,
                    "from, to or via way is not present in the graph",
                )
            )
            return ()
        if via_way.direction is Direction.UNKNOWN:
            diagnostics.append(
                _diagnostic(
                    restriction.relation_id,
                    f"via way {via_way.way_id} has unknown direction and is not traversable",
                )
            )
            return ()

        from_nodes = set(from_way.node_ids)
        to_nodes = set(to_way.node_ids)
        via_nodes = via_way.node_ids
        via_set = set(via_nodes)
        entry_nodes = sorted(from_nodes & via_set, key=_node_sort_key)
        # A via sequence only counts as an alternative when the vehicle can
        # actually leave the via line onto the to-way. A shared node with no
        # directed, traversable to-way edge is not a usable exit, so it must not
        # create a phantom alternative (and a false ambiguity).
        exit_nodes = [
            node
            for node in sorted(to_nodes & via_set, key=_node_sort_key)
            if self._has_to_way_exit(node, to_way.way_id)
        ]

        rules: list[_ViaRule] = []
        for entry in entry_nodes:
            for exit_node in exit_nodes:
                if entry == exit_node:
                    continue
                entry_indices = [index for index, node in enumerate(via_nodes) if node == entry]
                exit_indices = [
                    index for index, node in enumerate(via_nodes) if node == exit_node
                ]
                for start in entry_indices:
                    for finish in exit_indices:
                        if start == finish:
                            continue
                        if start < finish:
                            if via_way.direction not in (
                                Direction.BOTH,
                                Direction.FORWARD,
                            ):
                                continue
                            keys = tuple(
                                EdgeKey(via_way.way_id, index, index + 1)
                                for index in range(start, finish)
                            )
                        else:
                            if via_way.direction not in (
                                Direction.BOTH,
                                Direction.REVERSE,
                            ):
                                continue
                            keys = tuple(
                                EdgeKey(via_way.way_id, index, index - 1)
                                for index in range(start, finish, -1)
                            )
                        missing = [key for key in keys if key not in self._data.edges]
                        if missing:
                            diagnostics.append(
                                _diagnostic(
                                    restriction.relation_id,
                                    f"via way {via_way.way_id} misses edge {tuple(missing[0])!r}",
                                )
                            )
                            continue
                        rules.append(
                            _ViaRule(
                                relation_id=restriction.relation_id,
                                kind=kind,
                                from_way_id=restriction.from_way_id,  # type: ignore[arg-type]
                                to_way_id=restriction.to_way_id,  # type: ignore[arg-type]
                                entry_node=entry,
                                exit_node=exit_node,
                                sequence=keys,
                            )
                        )
        return tuple(rules)

    def _has_to_way_exit(self, node_id: NodeId, to_way_id: int) -> bool:
        """Whether the to-way has a directed, traversable edge leaving ``node_id``.

        Scenario closures are deliberately ignored: this is a static property of
        the map snapshot, not of a particular run.
        """
        return any(
            edge.way_id == to_way_id and edge.traversable
            for edge in self._outgoing.get(node_id, ())
        )

    def _via_entry_nodes(
        self,
        from_way_id: int | None,
        via_way_id: int | None,
    ) -> frozenset[NodeId]:
        """Shared nodes of the from-way and via-way, even if they cannot compile."""
        if from_way_id is None or via_way_id is None:
            return frozenset()
        from_way = self._data.ways.get(from_way_id)
        via_way = self._data.ways.get(via_way_id)
        if from_way is None or via_way is None:
            return frozenset()
        return frozenset(set(from_way.node_ids) & set(via_way.node_ids))

    def _unproven_from(
        self,
        restriction: Restriction,
        kind: RestrictionKind | None,
    ) -> _Unproven:
        entry_nodes = self._via_entry_nodes(
            restriction.from_way_id,
            restriction.via_way_id,
        )
        reason = restriction.reason
        if not reason:
            reason = (
                restriction.status.value
                if isinstance(restriction.status, RestrictionStatus)
                else "not applied"
            )
        return _Unproven(
            relation_id=restriction.relation_id,
            from_way_id=restriction.from_way_id,
            via_node_id=restriction.via_node_id,
            entry_nodes=entry_nodes,
            reason=reason,
        )

    def _check_strict(self, node_id: NodeId, incoming: Edge) -> None:
        for item in self._unproven:
            if item.via_node_id is not None:
                if (
                    item.from_way_id is not None
                    and item.from_way_id != incoming.way_id
                ):
                    continue
                if item.via_node_id == node_id:
                    raise UnsupportedRestrictionError(
                        relation_id=item.relation_id,
                        reason=item.reason,
                        detail=f"approach at node {node_id!r}",
                    )
                continue
            if item.entry_nodes:
                if (
                    item.from_way_id is not None
                    and item.from_way_id != incoming.way_id
                ):
                    continue
                if node_id in item.entry_nodes:
                    raise UnsupportedRestrictionError(
                        relation_id=item.relation_id,
                        reason=item.reason,
                        detail=f"via way entry at node {node_id!r}",
                    )
                continue
            # No via node or entry can anchor this relation. Fail closed for
            # every approach of its from-way; only a fully unknown from-way
            # widens the failure to every non-start traversal. The start state
            # without an incoming edge is handled before this call.
            if (
                item.from_way_id is not None
                and item.from_way_id != incoming.way_id
            ):
                continue
            raise UnsupportedRestrictionError(
                relation_id=item.relation_id,
                reason=item.reason,
                detail=f"unlocalized approach at node {node_id!r}",
            )
