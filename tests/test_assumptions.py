"""V6-V7: key modelling assumption and sensitivity (bounded, monotone effects)."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from bmtool.analysis import nb_claim_probability
from bmtool.estimation import add_features
from bmtool.model import LognormalSeverity, ModelInputs, prob_two_or_more_given_one, solve_extended, solve_finite
from bmtool.scales import ScaleError, load_scale_text


def test_v6_extended_model_close_to_baseline_at_realistic_frequency(allianz, typical_inputs):
    """At lambda ~ 0.07 two claims in a year are rare (~3.5 %), so allowing them
    changes the first-claim threshold by only a few percent."""
    H = 10
    base = solve_finite(allianz, typical_inputs, H).thresholds[H]
    ext = solve_extended(allianz, typical_inputs, H, n_sub=12).first_claim_thr[H, 0]
    assert prob_two_or_more_given_one(0.07) < 0.04
    assert np.max(np.abs(ext - base) / np.maximum(base, 1.0)) < 0.06


def test_v6_negative_binomial_lowers_claim_probability():
    lam, alpha = 0.074, 1.65
    q_pois = 1 - np.exp(-lam)
    q_nb = nb_claim_probability(lam, alpha)
    assert 0 < q_nb < q_pois
    assert nb_claim_probability(lam, 1e-6) == pytest.approx(q_pois, rel=1e-4)  # alpha -> 0 gives Poisson


@pytest.mark.parametrize("level", [1, 5, 9, 13])
def test_v7_threshold_increases_with_frequency_multiplier(allianz, level):
    sev = LognormalSeverity(6.78, 1.13)
    thr = [solve_finite(allianz, ModelInputs(2000, 0.0739 * m, sev, 0.02), 10).threshold(level, 10) for m in (0.5, 1.0, 1.5, 2.0)]
    assert all(b >= a - 1e-9 for a, b in zip(thr, thr[1:]))


def test_v7_threshold_decreases_with_discount_rate(allianz):
    sev = LognormalSeverity(6.78, 1.13)
    thr = [solve_finite(allianz, ModelInputs(2000, 0.0739, sev, r), 10).threshold(5, 10) for r in (0.0, 0.02, 0.05)]
    assert thr[0] > thr[1] > thr[2]


def test_driver_age_bands_are_left_closed():
    df = pd.DataFrame({"DrivAge": [18, 20, 21, 25, 26, 50, 51, 71], "VehAge": 5, "VehPower": 6, "VehGas": "Regular", "Density": 300, "BonusMalus": 50, "Exposure": 1.0})
    bands = add_features(df)["DrivAgeBand"].tolist()
    assert bands == ["18-20", "18-20", "21-25", "21-25", "26-30", "41-50", "51-60", "71+"]


def test_protection_other_than_one_claim_is_rejected():
    text = "id: x\nname: x\ninsurer: x\nstatus: hypothetical\npercentages: [50, 100]\nlevels_up_per_claim: 1\nlevels_down_per_claim_free_year: 1\nprotection: {available: true, claims_covered_per_period: 2}"
    with pytest.raises(ScaleError, match="exactly 1"):
        load_scale_text(text)
