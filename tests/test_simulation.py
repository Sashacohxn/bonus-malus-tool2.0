"""V3: Monte Carlo agrees with the analytical values; optimal policy is cheapest."""

from __future__ import annotations

from bmtool.benchmarks import all_rule_thresholds
from bmtool.model import evaluate_policy, solve_finite
from bmtool.simulate import simulate_policy


def test_monte_carlo_matches_analytic_and_optimal_is_lowest(allianz, typical_inputs):
    H, lvl, n = 10, 5, 100_000
    dp = solve_finite(allianz, typical_inputs, H)
    rules = all_rule_thresholds(allianz, 2000, H, 0.02)
    means = {}
    for name, pol in [("opt", dp.thresholds), ("B1", rules["B1"]), ("B3", rules["B3"])]:
        sim = simulate_policy(allianz, typical_inputs, pol, lvl, H, n, seed=7)
        analytic = evaluate_policy(allianz, typical_inputs, pol, H)[H][lvl - 1]
        # 99.9 % band to keep the test deterministic-in-practice
        assert abs(sim.mean - analytic) < 3.3 * sim.se
        means[name] = sim.mean
    assert means["opt"] < means["B3"]
    assert dp.V[H][lvl - 1] <= evaluate_policy(allianz, typical_inputs, rules["B1"], H)[H][lvl - 1]
