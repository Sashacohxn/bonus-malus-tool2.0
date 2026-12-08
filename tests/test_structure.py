"""V4: structural properties of the optimal thresholds (TA point P1)."""

from __future__ import annotations

import numpy as np
import pytest

from bmtool.model import LognormalSeverity, ModelInputs, solve_finite
from bmtool.validation import structural_checks

SHORT_HORIZON = 15  # strict monotonicity is checked up to this horizon


@pytest.mark.parametrize("lam", [0.0, 0.03, 0.07, 0.15, 0.3])
def test_threshold_zero_in_last_year_and_nonnegative(allianz, lam):
    dp = solve_finite(allianz, ModelInputs(2000, lam, LognormalSeverity(7, 1), 0.02), 40)
    assert np.allclose(dp.thresholds[0], 0.0)
    assert np.all(dp.thresholds >= -1e-12)


@pytest.mark.parametrize("lam", [0.0, 0.03, 0.07, 0.15, 0.3])
def test_threshold_nondecreasing_in_horizon_for_short_horizons(allianz, lam):
    dp = solve_finite(allianz, ModelInputs(2000, lam, LognormalSeverity(7, 1), 0.02), SHORT_HORIZON)
    assert np.all(np.diff(dp.thresholds, axis=0) >= -1e-9)


@pytest.mark.parametrize("lam", [0.03, 0.07, 0.15, 0.3])
def test_long_horizon_wiggles_are_tiny(allianz, lam):
    """Documented finding (validation report, V4): beyond ~20 years the
    thresholds converge with tiny non-monotone wiggles when lambda > 0.
    Drivers who start lower report more often (lower thresholds), so very
    distant years can slightly favour the higher starting level. We check
    that the wiggles stay below 0.01 % of the threshold."""
    dp = solve_finite(allianz, ModelInputs(2000, lam, LognormalSeverity(7, 1), 0.02), 80)
    d = np.diff(dp.thresholds, axis=0)
    rel = np.where(d < 0, -d / np.maximum(dp.thresholds[1:], 1.0), 0.0)
    assert rel.max() < 1e-4


def test_strictly_monotone_without_claims(allianz):
    dp = solve_finite(allianz, ModelInputs(2000, 0.0, LognormalSeverity(7, 1), 0.02), 60)
    assert np.all(np.diff(dp.thresholds, axis=0) >= -1e-9)


def test_ends_of_scale(allianz, typical_inputs):
    chk = structural_checks(allianz, typical_inputs, 10)
    assert chk["top_level_up_is_capped"] and chk["bottom_level_down_is_floored"]
    assert chk["reimburse_zero_damage"] and chk["report_huge_damage"]
    dp = solve_finite(allianz, typical_inputs, 10)
    thr = dp.thresholds[10]
    # Near the top the malus is capped: from level 15 upward u(l) = 18 and
    # the threshold falls; level 18 only loses the one-step descent.
    assert thr[17] < thr[16] < thr[15] < thr[14]
    # Near the bottom the floor limits the benefit of reimbursing: the
    # threshold at level 1 is the smallest of the lower half of the scale.
    assert thr[0] == thr[:9].min()
