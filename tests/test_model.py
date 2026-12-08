"""Dynamic programme: V1 hand calculation, matrix form, infinite horizon, extensions."""

from __future__ import annotations

import numpy as np
import pytest

from bmtool.model import (
    DiscreteSeverity,
    LognormalSeverity,
    ModelInputs,
    ProtectionPrice,
    annuity_due_factor,
    evaluate_policy,
    prob_two_or_more_given_one,
    protection_value,
    solve_extended,
    solve_finite,
    solve_infinite,
    stationary_distribution,
)


# --------------------------------------------------------------------- V1
def test_v1_hand_calculation_to_the_cent(allianz, typical_inputs):
    """One remaining future year, B = 2000, r = 2 %:
    level 5: x* = (1/1.02)(1300 - 840) = 450.98; level 1: (1/1.02)(920 - 600) = 313.73."""
    dp = solve_finite(allianz, typical_inputs, 1)
    assert round(dp.threshold(5, 1), 2) == 450.98
    assert round(dp.threshold(1, 1), 2) == 313.73


def test_v1_does_not_depend_on_frequency_or_severity(allianz):
    for lam, sev in [(0.0, LognormalSeverity(6, 0.5)), (0.5, LognormalSeverity(8, 2))]:
        dp = solve_finite(allianz, ModelInputs(2000, lam, sev, 0.02), 1)
        assert dp.threshold(5, 1) == pytest.approx(460 / 1.02)


# ------------------------------------------------------ closed forms / E[min]
def test_lognormal_expected_min_matches_numerical_integration():
    sev = LognormalSeverity(7.0, 1.1)
    rng = np.random.default_rng(1)
    x = sev.sample(rng, 2_000_000)
    for a, b in [(100.0, 1500.0), (0.0, 800.0), (2000.0, 1000.0)]:
        mc = np.minimum(x + a, b).mean()
        assert float(sev.expected_min(a, b)) == pytest.approx(mc, rel=2e-3)
    assert float(sev.partial_expectation(1e12)) == pytest.approx(sev.mean())
    assert float(sev.cdf(0.0)) == 0.0


# ------------------------------------------------------- proposition (P1)
def test_reporting_cost_independent_of_amount_and_single_crossing(allianz, typical_inputs):
    dp = solve_finite(allianz, typical_inputs, 10)
    x_star = dp.threshold(5, 10)
    costs = [dp.cost_of_options(5, 10, x) for x in (0.0, x_star * 0.5, x_star * 1.5, 1e6)]
    assert len({round(c["report"], 9) for c in costs}) == 1  # report cost does not depend on X
    assert costs[1]["reimburse"] < costs[1]["report"]
    assert costs[2]["reimburse"] > costs[2]["report"]
    at = dp.cost_of_options(5, 10, x_star)
    assert at["reimburse"] == pytest.approx(at["report"])


# ---------------------------------------------------------- matrix form
def test_policy_evaluation_of_optimal_policy_equals_bellman(allianz, typical_inputs):
    dp = solve_finite(allianz, typical_inputs, 25)
    W = evaluate_policy(allianz, typical_inputs, dp.thresholds, 25)
    assert np.max(np.abs(W - dp.V)) < 1e-8


def test_optimal_beats_any_other_threshold_policy(allianz, typical_inputs):
    dp = solve_finite(allianz, typical_inputs, 10)
    rng = np.random.default_rng(0)
    for _ in range(20):
        pol = dp.thresholds * rng.uniform(0.3, 1.7, size=dp.thresholds.shape)
        W = evaluate_policy(allianz, typical_inputs, pol, 10)
        assert np.all(W[10] >= dp.V[10] - 1e-9)


# ------------------------------------------------------- infinite horizon
def test_infinite_horizon_value_iteration_and_linear_solve(allianz, typical_inputs):
    inf = solve_infinite(allianz, typical_inputs)
    assert inf.max_abs_diff_linear_solve < 1e-6
    dp = solve_finite(allianz, typical_inputs, 400)
    assert np.max(np.abs(dp.thresholds[400] - inf.thresholds)) < 1e-4


def test_stationary_distribution_eigen_vs_power(allianz, typical_inputs):
    inf = solve_infinite(allianz, typical_inputs)
    st = stationary_distribution(allianz, typical_inputs, inf.thresholds)
    assert st.dist_eigen.sum() == pytest.approx(1.0)
    assert np.all(st.dist_eigen >= -1e-12)
    assert np.max(np.abs(st.dist_eigen - st.dist_power)) < 1e-9
    assert st.eigenvalue == pytest.approx(1.0)


# ------------------------------------------------------ extended model (P1)
def test_extended_model_with_one_subperiod_equals_baseline(allianz, typical_inputs):
    base = solve_finite(allianz, typical_inputs, 12)
    ext = solve_extended(allianz, typical_inputs, 12, n_sub=1)
    assert np.max(np.abs(ext.V - base.V)) < 1e-8
    assert np.max(np.abs(ext.first_claim_thr[:, 0, :] - base.thresholds)) < 1e-8


def test_prob_two_or_more_given_one():
    lam = 0.1
    p0, p1 = np.exp(-lam), lam * np.exp(-lam)
    assert prob_two_or_more_given_one(lam) == pytest.approx((1 - p0 - p1) / (1 - p0))
    assert prob_two_or_more_given_one(0.0) == 0.0


# ------------------------------------------------------- bonus protection
def test_protection_value_positive_and_price_accounting(allianz, typical_inputs):
    pv = protection_value(allianz, typical_inputs, 10, ProtectionPrice(fixed_chf=100.0))
    assert np.all(pv.gross_value > 0)
    a = annuity_due_factor(typical_inputs.beta, 10)
    assert pv.price_pv == pytest.approx(np.full(18, 100.0 * a))
    assert pv.net_value == pytest.approx(pv.gross_value - pv.price_pv)
    assert pv.equivalent_annual == pytest.approx(pv.gross_value / a)


def test_system_z_threshold_is_zero(scales, typical_inputs):
    dp = solve_finite(scales["system_z"], typical_inputs, 10)
    assert np.allclose(dp.thresholds, 0.0)


# ------------------------------------------------------- invalid inputs (V8)
@pytest.mark.parametrize(
    "kwargs",
    [
        dict(base_premium=-1.0),
        dict(base_premium=0.0),
        dict(claim_frequency=-0.1),
        dict(discount_rate=-1.0),
        dict(discount_rate=-1.5),
        dict(base_premium=float("nan")),
    ],
)
def test_invalid_inputs_raise_value_error(kwargs):
    base = dict(base_premium=2000.0, claim_frequency=0.07, severity=LognormalSeverity(7, 1), discount_rate=0.02)
    base.update(kwargs)
    with pytest.raises(ValueError):
        ModelInputs(**base)


def test_invalid_horizon_and_severity(allianz, typical_inputs):
    with pytest.raises(ValueError):
        solve_finite(allianz, typical_inputs, -1)
    with pytest.raises(ValueError):
        LognormalSeverity(7.0, 0.0)
    with pytest.raises(ValueError):
        DiscreteSeverity((100.0, -1.0), (0.5, 0.5))


def test_methodology_worked_example_two_years(allianz):
    """docs/methodology.md section 11(b): numbers quoted in the hand calculation."""
    inp = ModelInputs(2000.0, 0.07387997883540812, LognormalSeverity(6.78261208454142, 1.1283953159593547), 0.02)
    dp = solve_finite(allianz, inp, 2)
    assert round(dp.V[2][3], 2) == 1612.37
    assert round(dp.V[2][8], 2) == 2519.65
    assert round(dp.threshold(5, 2), 2) == 889.49
