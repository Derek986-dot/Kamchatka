"""Каноническая таксономия причин оператора (WP2, §2.2)."""

import os
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

from shiftplan.analytics.reasons import (  # noqa: E402
    CANONICAL_REASONS,
    REASON_ALIASES,
    REASON_LABELS,
    normalize_reason,
    reason_choices,
)


def test_labels_cover_every_canonical_code():
    assert set(REASON_LABELS) == set(CANONICAL_REASONS)
    assert all(label for label in REASON_LABELS.values())


def test_codes_are_unique_and_unknown_is_last():
    assert len(set(CANONICAL_REASONS)) == len(CANONICAL_REASONS)
    assert CANONICAL_REASONS[-1] == "unknown"


@pytest.mark.parametrize("code", CANONICAL_REASONS)
def test_canonical_codes_are_stable(code):
    assert normalize_reason(code) == code


@pytest.mark.parametrize(
    ("alias", "canonical"),
    [
        ("blocked", "closure"),
        ("equipment", "equipment_fault"),
        ("wrong_road", "wrong_street"),
        ("weather", "snow"),
        ("missing_pass", "other"),
    ],
)
def test_aliases_map_to_canonical(alias, canonical):
    assert REASON_ALIASES[alias] == canonical
    assert normalize_reason(alias) == canonical


def test_case_and_whitespace_are_tolerated():
    assert normalize_reason(" Wrong_Road ") == "wrong_street"
    assert normalize_reason("CLOSURE") == "closure"


@pytest.mark.parametrize("value", [None, "", "nonsense", 42, object()])
def test_unknown_values_fall_back_to_unknown(value):
    assert normalize_reason(value) == "unknown"


def test_reason_choices_follow_canonical_order():
    choices = reason_choices()
    assert [item["code"] for item in choices] == list(CANONICAL_REASONS)
    assert all(item["label"] for item in choices)
