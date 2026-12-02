from shiftplan.simulator.demo import _observation_rows


def test_demo_observations_require_explicit_blade_signal():
    snapshot = {
        "graph": {
            "nodes": [{"id": 0, "lon": 0, "lat": 0}, {"id": 1, "lon": 0.01, "lat": 0}],
            "edges": [{"id": "A1", "from_node": 0, "to_node": 1}],
        },
        "versions": [
            {
                "steps": [
                    {
                        "type": "work",
                        "vehicle_id": "П-01",
                        "edge_ids": ["A1"],
                        "priority": 1,
                        "start_utc": "2026-11-22T12:00:00Z",
                        "end_utc": "2026-11-22T12:01:00Z",
                    }
                ]
            }
        ],
    }
    matched = {
        "_points": [
            {
                "source_point_id": "a",
                "equipment_state": "blade_down",
                "timestamp": "2026-11-22T12:00:10Z",
                "lat": 0,
                "lon": 0.002,
            },
            {
                "source_point_id": "b",
                "equipment_state": "blade_down",
                "timestamp": "2026-11-22T12:00:50Z",
                "lat": 0,
                "lon": 0.008,
            },
        ],
        "observed_passages": [
            {
                "vehicle_id": "П-01",
                "edge_id": "A1",
                "confidence": 0.9,
                "covered_fraction": 1.0,
                "entry_utc": "2026-11-22T12:00:10Z",
                "exit_utc": "2026-11-22T12:00:50Z",
                "point_refs": ["a", "b"],
                "ambiguous": False,
                "fragment_id": "F0",
            }
        ],
    }
    rows = _observation_rows(matched, snapshot, "zone/2026-11-22")
    assert len(rows) == 1
    assert rows[0]["confirmed"] is True

    matched["_points"][0]["equipment_state"] = None
    matched["_points"][1]["equipment_state"] = None
    assert _observation_rows(matched, snapshot, "zone/2026-11-22") == []


def test_separated_passes_are_not_merged():
    snapshot = {
        "graph": {
            "nodes": [{"id": 0, "lon": 0, "lat": 0}, {"id": 1, "lon": 0.01, "lat": 0}],
            "edges": [{"id": "A1", "from_node": 0, "to_node": 1}],
        },
        "versions": [
            {
                "steps": [
                    {
                        "type": "work",
                        "vehicle_id": "П-01",
                        "edge_ids": ["A1"],
                        "start_utc": "2026-11-22T12:00:00Z",
                        "end_utc": "2026-11-22T12:01:00Z",
                    },
                    {
                        "type": "work",
                        "vehicle_id": "П-01",
                        "edge_ids": ["A1"],
                        "start_utc": "2026-11-22T12:03:00Z",
                        "end_utc": "2026-11-22T12:04:00Z",
                    },
                ]
            }
        ],
    }
    points = []
    refs = []
    for i, (t, x) in enumerate(
        (("12:00:10", 0.002), ("12:00:50", 0.008), ("12:03:10", 0.002), ("12:03:50", 0.008))
    ):
        ref = f"p{i}"
        refs.append(ref)
        points.append(
            {
                "source_point_id": ref,
                "equipment_state": "blade_down",
                "timestamp": f"2026-11-22T{t}Z",
                "lat": 0,
                "lon": x,
            }
        )
    matched = {
        "_points": points,
        "observed_passages": [
            {
                "vehicle_id": "П-01",
                "edge_id": "A1",
                "fragment_id": "F0",
                "confidence": 0.9,
                "covered_fraction": 0.5,
                "entry_utc": "2026-11-22T12:00:10Z",
                "exit_utc": "2026-11-22T12:00:50Z",
                "point_refs": refs[:2],
                "ambiguous": False,
            },
            {
                "vehicle_id": "П-01",
                "edge_id": "A1",
                "fragment_id": "F0",
                "confidence": 0.9,
                "covered_fraction": 0.5,
                "entry_utc": "2026-11-22T12:03:10Z",
                "exit_utc": "2026-11-22T12:03:50Z",
                "point_refs": refs[2:],
                "ambiguous": False,
            },
        ],
    }
    rows = _observation_rows(matched, snapshot, "zone/2026-11-22")
    assert len(rows) == 2
    assert all(row["observed_s"] == 40 for row in rows)
