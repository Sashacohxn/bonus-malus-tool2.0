"""V2: brute-force enumeration of every deterministic policy (TA point P5)."""

from __future__ import annotations

import pytest

from bmtool.model import DiscreteSeverity, ModelInputs
from bmtool.validation import brute_force_check


@pytest.mark.parametrize("start_level", [1, 5, 15, 18])
def test_dp_attains_minimum_over_all_policies_k2_h3(allianz, start_level):
    inp = ModelInputs(2000, 0.3, DiscreteSeverity((300.0, 3000.0), (0.6, 0.4)), 0.02)
    res = brute_force_check(allianz, inp, start_level, 3)
    assert res.n_policies >= 2**12
    assert res.abs_diff < 1e-8  # min over all policies == DP value
    assert res.dp_policy_cost == pytest.approx(res.min_cost, abs=1e-8)
    assert res.all_optimal_are_threshold  # minimisers have threshold structure
    assert res.worst_cost > res.min_cost


def test_dp_attains_minimum_k3_h2(allianz):
    inp = ModelInputs(2000, 0.3, DiscreteSeverity((200.0, 900.0, 5000.0), (0.5, 0.3, 0.2)), 0.02)
    res = brute_force_check(allianz, inp, 5, 2)
    assert res.abs_diff < 1e-8 and res.all_optimal_are_threshold
