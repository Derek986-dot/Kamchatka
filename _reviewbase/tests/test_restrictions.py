"""Tests for parsing and binding turn restriction relations."""

from __future__ import annotations

from pathlib import Path

from factories import line_feature, restriction_relation, synthetic_map

from kamchatka.loader import load_map
from kamchatka.model import (
    MapData,
    RestrictionKind,
    RestrictionStatus,
)

FROM_WAY = 100
TO_WAY = 101
VIA_NODE = 2000


def _base_features() -> list[dict]:
    return [
        line_feature(FROM_WAY, [(0.0, 0.0), (0.001, 0.0)], osm_nodes=[1000, VIA_NODE]),
        line_feature(TO_WAY, [(0.001, 0.0), (0.002, 0.0)], osm_nodes=[VIA_NODE, 3000]),
    ]


def _load(tmp_path: Path, relation: dict, name: str = "map.geojson") -> MapData:
    return load_map(synthetic_map(tmp_path, _base_features(), [relation], name=name))


def _has_relation_diagnostic(data: MapData, relation_id: int) -> bool:
    return bool(data.diagnostics.for_relation(relation_id))


def test_role_order_does_not_matter(tmp_path: Path) -> None:
    orders = [
        [["via", VIA_NODE, 0], ["from", FROM_WAY, 1], ["to", TO_WAY, 1]],
        [["to", TO_WAY, 1], ["via", VIA_NODE, 0], ["from", FROM_WAY, 1]],
        [["from", FROM_WAY, 1], ["to", TO_WAY, 1], ["via", VIA_NODE, 0]],
    ]

    parsed = []
    for index, members in enumerate(orders):
        relation = restriction_relation(1, "no_left_turn", members=members)
        data = load_map(
            synthetic_map(
                tmp_path,
                _base_features(),
                [relation],
                name=f"order-{index}.geojson",
            )
        )
        parsed.append(data.restrictions[0])

    assert all(item == parsed[0] for item in parsed)
    assert parsed[0].status is RestrictionStatus.APPLIED
    assert parsed[0].from_way_id == FROM_WAY
    assert parsed[0].to_way_id == TO_WAY
    assert parsed[0].via_node_id == VIA_NODE


def test_missing_from_or_to_is_unsupported(tmp_path: Path) -> None:
    relation = restriction_relation(2, "no_left_turn", members=[["via", VIA_NODE, 0]])

    restriction = _load(tmp_path, relation).restrictions[0]

    assert restriction.status is RestrictionStatus.UNSUPPORTED
    assert restriction.reason == "missing_from_or_to"


def test_multiple_via_is_ambiguous(tmp_path: Path) -> None:
    members = [
        ["from", FROM_WAY, 1],
        ["via", VIA_NODE, 0],
        ["via", VIA_NODE, 0],
        ["to", TO_WAY, 1],
    ]
    relation = restriction_relation(3, "no_left_turn", members=members)

    restriction = _load(tmp_path, relation).restrictions[0]

    assert restriction.status is RestrictionStatus.AMBIGUOUS
    assert restriction.reason == "multiple_via"


def test_missing_via_is_unsupported(tmp_path: Path) -> None:
    members = [["from", FROM_WAY, 1], ["to", TO_WAY, 1]]
    relation = restriction_relation(4, "no_left_turn", members=members)

    restriction = _load(tmp_path, relation).restrictions[0]

    assert restriction.status is RestrictionStatus.UNSUPPORTED
    assert restriction.reason == "missing_via"


def test_unknown_restriction_tag_is_ignored(tmp_path: Path) -> None:
    relation = restriction_relation(
        5, "foo_bar", from_way=FROM_WAY, to_way=TO_WAY, via_node=VIA_NODE
    )

    data = _load(tmp_path, relation)
    restriction = data.restrictions[0]

    assert restriction.status is RestrictionStatus.IGNORED
    assert restriction.reason == "unknown_restriction"
    assert restriction.kind is None
    assert restriction.restriction == "foo_bar"
    assert _has_relation_diagnostic(data, 5)


def test_unbound_reasons(tmp_path: Path) -> None:
    cases = [
        (
            "from_way_missing",
            restriction_relation(
                6, "no_left_turn", from_way=999, to_way=TO_WAY, via_node=VIA_NODE
            ),
        ),
        (
            "to_way_missing",
            restriction_relation(
                7, "no_left_turn", from_way=FROM_WAY, to_way=999, via_node=VIA_NODE
            ),
        ),
        (
            "via_node_missing",
            restriction_relation(
                8, "no_left_turn", from_way=FROM_WAY, to_way=TO_WAY, via_node=8888
            ),
        ),
        (
            "via_way_missing",
            restriction_relation(
                9,
                "no_left_turn",
                members=[
                    ["from", FROM_WAY, 1],
                    ["via", 999, 1],
                    ["to", TO_WAY, 1],
                ],
            ),
        ),
    ]

    for index, (expected_reason, relation) in enumerate(cases):
        data = load_map(
            synthetic_map(
                tmp_path,
                _base_features(),
                [relation],
                name=f"unbound-{index}.geojson",
            )
        )
        restriction = data.restrictions[0]
        assert restriction.status is RestrictionStatus.UNBOUND
        assert restriction.reason == expected_reason
        assert _has_relation_diagnostic(data, relation["id"])


def test_duplicate_relation_id_is_counted_once(tmp_path: Path) -> None:
    first = restriction_relation(
        10, "no_left_turn", from_way=FROM_WAY, to_way=TO_WAY, via_node=VIA_NODE
    )
    second = restriction_relation(
        10, "no_right_turn", from_way=FROM_WAY, to_way=TO_WAY, via_node=VIA_NODE
    )

    data = load_map(synthetic_map(tmp_path, _base_features(), [first, second]))

    assert len(data.restrictions) == 1
    assert data.restrictions[0].restriction == "no_left_turn"
    duplicates = [item for item in data.diagnostics if item.code == "duplicate_relation_id"]
    assert len(duplicates) == 1
    assert duplicates[0].relation_id == 10


def test_via_way_relation_parses_with_via_way_flag(tmp_path: Path) -> None:
    relation = restriction_relation(
        11,
        "no_left_turn",
        members=[
            ["from", FROM_WAY, 1],
            ["via", TO_WAY, 1],
            ["to", TO_WAY, 1],
        ],
    )

    restriction = _load(tmp_path, relation).restrictions[0]

    assert restriction.status is RestrictionStatus.APPLIED
    assert restriction.via_way is True
    assert restriction.via_way_id == TO_WAY
    assert restriction.via_node_id is None


def test_restriction_report_balances_and_ids_are_unique(tmp_path: Path) -> None:
    relations = [
        restriction_relation(
            20, "no_left_turn", from_way=FROM_WAY, to_way=TO_WAY, via_node=VIA_NODE
        ),
        restriction_relation(
            21, "foo_bar", from_way=FROM_WAY, to_way=TO_WAY, via_node=VIA_NODE
        ),
        restriction_relation(
            22, "no_left_turn", from_way=999, to_way=TO_WAY, via_node=VIA_NODE
        ),
        restriction_relation(23, "no_left_turn", members=[["via", VIA_NODE, 0]]),
        restriction_relation(
            20, "no_right_turn", from_way=FROM_WAY, to_way=TO_WAY, via_node=VIA_NODE
        ),
    ]

    data = load_map(synthetic_map(tmp_path, _base_features(), relations))
    report = data.restriction_report

    assert sum(report.counts().values()) == report.total
    assert len(report.relation_ids) == len(report)
    assert len(data.restrictions) == len({item.relation_id for item in data.restrictions})


def test_every_non_applied_relation_has_a_diagnostic(tmp_path: Path) -> None:
    relations = [
        restriction_relation(
            40, "no_left_turn", from_way=FROM_WAY, to_way=TO_WAY, via_node=VIA_NODE
        ),
        restriction_relation(
            41, "foo_bar", from_way=FROM_WAY, to_way=TO_WAY, via_node=VIA_NODE
        ),
        restriction_relation(
            42, "no_left_turn", from_way=999, to_way=TO_WAY, via_node=VIA_NODE
        ),
        restriction_relation(43, "no_left_turn", members=[["via", VIA_NODE, 0]]),
        restriction_relation(
            44,
            "no_left_turn",
            members=[
                ["from", FROM_WAY, 1],
                ["via", VIA_NODE, 0],
                ["via", VIA_NODE, 0],
                ["to", TO_WAY, 1],
            ],
        ),
    ]

    data = load_map(synthetic_map(tmp_path, _base_features(), relations))

    non_applied = [
        item
        for item in data.restrictions
        if item.status is not RestrictionStatus.APPLIED
    ]
    assert non_applied
    for restriction in non_applied:
        assert data.diagnostics.for_relation(restriction.relation_id)


def test_no_u_turn_with_same_from_and_to_is_applied(tmp_path: Path) -> None:
    relation = restriction_relation(
        30, "no_u_turn", from_way=FROM_WAY, to_way=FROM_WAY, via_node=VIA_NODE
    )

    restriction = _load(tmp_path, relation).restrictions[0]

    assert restriction.status is RestrictionStatus.APPLIED
    assert restriction.kind is RestrictionKind.NO
    assert restriction.from_way_id == restriction.to_way_id == FROM_WAY


def test_only_tag_sets_only_kind(tmp_path: Path) -> None:
    relation = restriction_relation(
        31, "only_straight_on", from_way=FROM_WAY, to_way=TO_WAY, via_node=VIA_NODE
    )

    restriction = _load(tmp_path, relation).restrictions[0]

    assert restriction.kind is RestrictionKind.ONLY
    assert restriction.status is RestrictionStatus.APPLIED
