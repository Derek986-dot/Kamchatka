"""T2.7: единая целевая функция плана только по таймлайнам машин."""

import pytest

from shiftplan.domain.quality import ObjectiveBreakdown, objective


def _leg(kind, start, end, **extra):
    return {"kind": kind, "start_s": float(start), "end_s": float(end), **extra}


def _manual_plan():
    return {
        "meta": {"shift_s": [0.0, 400.0]},
        "vehicles": [
            {
                "id": "П-01",
                "class": "plow",
                "timeline": [
                    _leg("travel", 0, 100),
                    _leg("work", 100, 400, weight=1.0),
                    _leg("wait", 400, 430),
                    _leg("work", 430, 500, weight=1.0),
                    _leg("travel", 500, 550),
                ],
            },
            {
                "id": "П-02",
                "class": "plow",
                "timeline": [
                    _leg("work", 0, 200, weight=1.0),
                    _leg("travel", 200, 260),
                ],
            },
        ],
    }


def test_objective_sums_known_timeline_components():
    result = objective(_manual_plan())
    assert isinstance(result, ObjectiveBreakdown)
    # latency = 400 + 500 + 200 (взвешенные завершения work)
    assert result.latency == pytest.approx(1100.0)
    # deadhead = 100 + 50 + 60
    assert result.deadhead == pytest.approx(210.0)
    assert result.wait == pytest.approx(30.0)
    # переработка П-01: 550 - 400 = 150; П-02 укладывается в смену
    assert result.overtime == pytest.approx(150.0)
    assert result.makespan == pytest.approx(550.0)
    # 1100 + 210 + 0.5*30 + 1000*150 + 0*makespan
    assert result.total == pytest.approx(151325.0)


def test_zero_plan_is_zero():
    result = objective({})
    assert result == ObjectiveBreakdown()
    assert result.total == 0.0
    assert objective({"vehicles": []}).total == 0.0


def test_custom_weights_replace_defaults():
    plan = _manual_plan()
    result = objective(
        plan,
        weights={
            "w_latency": 2.0,
            "w_deadhead": 0.0,
            "w_wait": 0.0,
            "w_overtime": 0.0,
            "w_makespan": 0.0,
        },
    )
    assert result.total == pytest.approx(2200.0)

    short_keys = objective(
        plan,
        weights={"latency": 0.0, "deadhead": 0.0, "wait": 0.0, "overtime": 0.0, "makespan": 2.0},
    )
    assert short_keys.total == pytest.approx(1100.0)


def test_unknown_weight_is_rejected():
    with pytest.raises(ValueError):
        objective(_manual_plan(), weights={"priority": 1.0})


def test_overtime_is_zero_without_known_shift_end():
    plan = {
        "vehicles": [{"id": "С-1", "class": "truck", "timeline": [_leg("travel", 0, 500)]}],
    }
    result = objective(plan)
    assert result.overtime == 0.0
    assert result.makespan == pytest.approx(500.0)


def test_vehicle_shift_end_overrides_plan_shift():
    plan = {
        "meta": {"shift_s": [0.0, 10_000.0]},
        "vehicles": [
            {
                "id": "П-01",
                "class": "plow",
                "shift_end_s": 100.0,
                "timeline": [_leg("work", 0, 150)],
            }
        ],
    }
    result = objective(plan)
    assert result.overtime == pytest.approx(50.0)


def test_work_weight_scales_latency():
    plan = {"vehicles": [{"id": "П-01", "timeline": [_leg("work", 0, 10, weight=3.0)]}]}
    result = objective(plan, weights={"latency": 1.0, "makespan": 0.0})
    assert result.latency == pytest.approx(30.0)
    assert result.total == pytest.approx(30.0)
