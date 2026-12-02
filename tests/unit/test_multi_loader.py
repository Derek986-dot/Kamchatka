"""T3.1: несколько погрузчиков (F-01/D1).

Раньше loading.py и plan.py брали только problem.loaders[0], поэтому второй
погрузчик молча игнорировался. Здесь зафиксировано: план с одним погрузчиком
не изменился побайтово (золотой тест), а с двумя погрузчиками работают оба,
без двойной погрузки вала и без пересечения событий одного погрузчика.
"""

import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, ROOT)

from shiftplan.domain.model import Problem, load_problem  # noqa: E402
from shiftplan.plan import build_plan  # noqa: E402

DATA = os.path.normpath(os.path.join(ROOT, "data", "examples"))
INPUT = os.path.join(DATA, "input.json")
GOLDEN = os.path.normpath(os.path.join(ROOT, "tests", "golden", "single_loader_plan.json"))
EPS = 1e-3


def _load_data():
    with open(INPUT, encoding="utf-8") as stream:
        return json.load(stream)


def _problem(loaders=1, trucks_mult=1):
    """Копия input.json с N погрузчиками и trucks_mult комплектами самосвалов."""
    data = _load_data()
    base_loader = data["vehicles"]["loaders"][0]
    data["vehicles"]["loaders"] = [
        dict(base_loader, id=f"Погрузчик-{index:02d}") for index in range(1, loaders + 1)
    ]
    trucks = []
    for copy_index in range(trucks_mult):
        for truck in data["vehicles"]["trucks"]:
            duplicate = dict(truck)
            if copy_index:
                duplicate["id"] = f"{truck['id']}-{copy_index}"
            trucks.append(duplicate)
    data["vehicles"]["trucks"] = trucks
    return Problem(data)


def test_single_loader_output_is_byte_identical():
    """Золотой план одного погрузчика: код не должен измениться."""
    problem = load_problem(INPUT)
    plan = build_plan(problem, engine="swgi")
    got = json.dumps(plan, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n"
    with open(GOLDEN, encoding="utf-8") as stream:
        want = stream.read()
    assert got == want


def test_two_loaders_have_two_non_empty_timelines():
    plan = build_plan(_problem(loaders=2), engine="swgi")
    loaders = [vehicle for vehicle in plan["vehicles"] if vehicle["class"] == "loader"]
    assert len(loaders) == 2
    assert all(vehicle["timeline"] for vehicle in loaders)
    assert set(plan["metrics"]["loaders"]) == {vehicle["id"] for vehicle in loaders}


def test_two_loaders_load_more_with_enough_trucks():
    """Второй погрузчик больше не игнорируется: он вывозит строго больше."""
    one = build_plan(_problem(loaders=1), engine="swgi")["metrics"]["total"]
    two = build_plan(_problem(loaders=2), engine="swgi")["metrics"]["total"]
    assert two["loaded_m3"] > one["loaded_m3"]
    assert two["leftover_m3"] < one["leftover_m3"]


def test_no_windrow_is_loaded_twice():
    plan = build_plan(_problem(loaders=2), engine="swgi")
    loaded = {}
    for load in plan["loads"]:
        loaded[load["windrow_id"]] = loaded.get(load["windrow_id"], 0.0) + load["volume_m3"]
    volume = {windrow["id"]: windrow["volume_m3"] for windrow in plan["windrows"]}
    for windrow_id, amount in loaded.items():
        assert amount <= volume[windrow_id] + EPS


def test_loader_load_events_do_not_overlap():
    plan = build_plan(_problem(loaders=2), engine="swgi")
    for vehicle in plan["vehicles"]:
        if vehicle["class"] != "loader":
            continue
        events = sorted(
            (segment for segment in vehicle["timeline"] if segment["kind"] == "load"),
            key=lambda segment: segment["start_s"],
        )
        for earlier, later in zip(events, events[1:], strict=False):
            assert earlier["end_s"] <= later["start_s"] + EPS


def test_every_load_references_a_real_loader():
    plan = build_plan(_problem(loaders=2), engine="swgi")
    loader_ids = {vehicle["id"] for vehicle in plan["vehicles"] if vehicle["class"] == "loader"}
    assert plan["loads"]
    assert {load["loader_id"] for load in plan["loads"]} <= loader_ids
