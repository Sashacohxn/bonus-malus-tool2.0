"""V8: invalid inputs give clear messages and never raise."""

from __future__ import annotations

import pytest

from bmtool.inputs import validate_inputs

GOOD = dict(level_display=5, base_premium=2000, claim=1800, horizon=10, discount_rate_pct=2, frequency=0.07)


def test_valid_inputs_pass(allianz):
    clean, errs = validate_inputs(allianz, **GOOD)
    assert errs == [] and clean.level == 5 and clean.discount_rate == pytest.approx(0.02)


@pytest.mark.parametrize(
    "override, fragment",
    [
        (dict(level_display=19), "outside the scale"),
        (dict(level_display=0), "outside the scale"),
        (dict(level_display=2.5), "outside the scale"),
        (dict(level_display="five"), "not a number"),
        (dict(claim=-1), ">= 0"),
        (dict(claim=None), "please enter"),
        (dict(horizon=0), "between 1"),
        (dict(horizon=-3), "between 1"),
        (dict(horizon=2.5), "whole number"),
        (dict(discount_rate_pct=-100), "-100"),
        (dict(discount_rate_pct=-250), "-100"),
        (dict(base_premium="abc"), "not a number"),
        (dict(base_premium=0), "> 0"),
        (dict(base_premium=float("nan")), "finite"),
        (dict(frequency=-0.1), "between 0"),
        (dict(frequency_multiplier=0), "> 0"),
    ],
)
def test_invalid_inputs_return_messages(allianz, override, fragment):
    clean, errs = validate_inputs(allianz, **{**GOOD, **override})
    assert clean is None
    assert any(fragment in e for e in errs), errs


def test_mobiliar_numbering_starts_at_zero(scales):
    mob = scales["mobiliar"]
    clean, errs = validate_inputs(mob, **{**GOOD, "level_display": 0})
    assert errs == [] and clean.level == 1
    _, errs = validate_inputs(mob, **{**GOOD, "level_display": 25})
    assert errs


def test_frequency_times_multiplier_is_bounded(allianz):
    clean, errs = validate_inputs(allianz, **{**GOOD, "frequency": 4.0, "frequency_multiplier": 2.0})
    assert clean is None and any("multiplier" in e for e in errs)


def test_huge_claim_gets_its_own_message(allianz):
    _, errs = validate_inputs(allianz, **{**GOOD, "claim": 1e9})
    assert any("at most" in e for e in errs)
