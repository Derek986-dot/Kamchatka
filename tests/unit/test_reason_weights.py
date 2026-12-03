"""Правила «причина оператора → эффект на веса рёбер» (WP2, §2.3)."""

import os
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from shiftplan.analytics.reason_weights import (  # noqa: E402
    EVENT_ROLE,
    NON_WEIGHT_REASONS,
    REASON_EFFECTS,
    apply_reason_effects,
)
from shiftplan.analytics.reasons import CANONICAL_REASONS  # noqa: E402

POSITIVE_REASONS = sorted(reason for reason, effect in REASON_EFFECTS.items() if effect)
NON_WEIGHT = sorted(NON_WEIGHT_REASONS)


def test_every_canonical_reason_has_an_effect_entry():
    assert set(REASON_EFFECTS) == set(CANONICAL_REASONS)


@pytest.mark.parametrize("reason", POSITIVE_REASONS)
def test_positive_reasons_move_weights_up(reason):
    effect = REASON_EFFECTS[reason]
    travel, priority, skip = apply_reason_effects([reason])
    assert travel == pytest.approx(effect.get("travel", 0.0))
    assert priority == pytest.approx(effect.get("priority", 0.0))
    assert travel > 0
    assert skip is bool(effect.get("skip_service", False))


@pytest.mark.parametrize("reason", NON_WEIGHT)
def test_non_weight_reasons_are_evidence_only(reason):
    assert reason in NON_WEIGHT_REASONS
    assert apply_reason_effects([reason]) == (0.0, 0.0, False)


def test_non_weight_reason_set_is_explicit():
    assert {
        "equipment_fault",
        "loading_queue",
        "gps_gap",
        "dispatcher_change",
    } == NON_WEIGHT_REASONS


def test_unknown_reason_does_not_change_weights():
    assert apply_reason_effects(["unknown"]) == (0.0, 0.0, False)


def test_effects_sum_and_skip_is_sticky():
    travel, priority, skip = apply_reason_effects(["wrong_street", "closure"])
    assert travel == pytest.approx(0.75)
    assert priority == pytest.approx(0.15)
    assert skip is True


def test_event_roles_are_canonical():
    assert EVENT_ROLE == {
        "missing_pass": "planned",
        "extra_pass": "actual",
        "deviation": "planned",
    }


def test_combined_reason_effect_stays_within_policy_bounds():
    # build_edge_policy клампит итог в travel [1,2] и priority [0.5,2];
    # сами коэффициенты причин не должны выходить за эти границы.
    reasons = ["wrong_street", "traffic", "snow", "closure", "other", "wrong_street"]
    travel, priority, _skip = apply_reason_effects(reasons)
    assert 0 < travel <= 2.0
    assert 0 < priority <= 2.0
