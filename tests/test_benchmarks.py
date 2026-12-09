"""Benchmark rules: the insurer rule reproduces Allianz's published examples."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
import yaml

from bmtool.benchmarks import (
    all_rule_thresholds,
    insurer_rule_thresholds,
    level_paths,
    myopic_thresholds,
    premium_path,
    surcharge_threshold,
)
from bmtool.model import LognormalSeverity, ModelInputs, solve_finite

SETTINGS = yaml.safe_load((Path(__file__).resolve().parents[1] / "config" / "settings.yaml").read_text())


@pytest.mark.parametrize("ex", SETTINGS["insurer_rule"]["published_examples"])
def test_b1_reproduces_allianz_published_examples(allianz, ex):
    assert surcharge_threshold(allianz, ex["base_premium"], ex["level"]) == pytest.approx(ex["surcharge"])


def test_b1_at_level_5(allianz):
    # Level 5, B = 2000: report path 9,8,7,6,5 vs no-claim path 4,3,2,1,1
    # (65-42)+(60-38)+(55-34)+(50-30)+(46-30) = 102 % of 2000 = CHF 2040
    R, N = level_paths(allianz, 5, stop="former_level")
    assert R == [9, 8, 7, 6, 5] and N == [4, 3, 2, 1, 1]
    assert surcharge_threshold(allianz, 2000, 5) == pytest.approx(2040.0)


def test_b1_full_and_myopic(allianz):
    full = insurer_rule_thresholds(allianz, 2000, stop="rejoin")
    assert full[4] == pytest.approx(2520.0)  # paths rejoin at level 1
    assert np.all(full >= insurer_rule_thresholds(allianz, 2000) - 1e-9)
    assert myopic_thresholds(allianz, 2000)[4] == pytest.approx(1300 - 840)


def test_discounted_truncated_rule_equals_optimum_without_further_claims(allianz):
    """With lambda = 0 no further claim can occur: the optimal threshold equals
    the discounted surcharge until the paths rejoin, truncated at the horizon."""
    inp = ModelInputs(2000, 0.0, LognormalSeverity(7, 1), 0.02)
    dp = solve_finite(allianz, inp, 30)
    rules = all_rule_thresholds(allianz, 2000, 30, 0.02)
    assert np.max(np.abs(rules["B1_full_H_r"] - dp.thresholds)) < 1e-8


def test_premium_paths(allianz):
    rep = premium_path(allianz, 2000, 5, 5, report=True)
    no = premium_path(allianz, 2000, 5, 5, report=False)
    assert rep.tolist() == [1300, 1200, 1100, 1000, 920]
    assert no.tolist() == [840, 760, 680, 600, 600]
