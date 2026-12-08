"""Monte Carlo simulation of driving histories (validation item V3, TA point P5).

Each simulated history follows one driver for ``n_years`` policy years under a
given threshold policy. The discounted cost of a history is

    C = sum_{t=0}^{H-1} beta^t [ pi(l_t) + X_t 1{claim in year t, reimbursed} ]

By the law of large numbers the sample mean converges to the expected cost
V^H(l_0); by the central limit theorem the 95 % confidence interval is
mean +/- 1.96 * sd / sqrt(n). The simulation is an independent check of the
analytical value functions because it never uses the Bellman equation: it
only applies the decision rule path by path.

Two worlds are available:

* ``baseline`` -- at most one claim per year with probability q = 1 - e^-lambda
  (the assumption of the baseline model);
* ``poisson`` -- N ~ Poisson(lambda) claims per year, each decided in turn,
  every reported claim adding s levels (used to test the baseline assumption).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .model import ModelInputs
from .scales import Scale

Z95: float = 1.959963984540054


@dataclass(frozen=True)
class SimulationSummary:
    """Mean discounted cost of simulated histories with a CLT interval [CHF]."""

    mean: float
    sd: float
    se: float
    ci_low: float
    ci_high: float
    n: int
    share_years_reimbursed: float
    share_years_reported: float

    @staticmethod
    def from_costs(costs: np.ndarray, reimbursed: float, reported: float) -> "SimulationSummary":
        """Build the summary from per-history costs."""
        n = costs.size
        mean, sd = float(costs.mean()), float(costs.std(ddof=1))
        se = sd / np.sqrt(n)
        return SimulationSummary(mean, sd, se, mean - Z95 * se, mean + Z95 * se, n, reimbursed, reported)


def _policy_table(policy_thresholds: np.ndarray, n_years: int, n_levels: int) -> np.ndarray:
    """Return thresholds of shape (n_years+1, L) from (L,) or (n_years+1, L) input."""
    pol = np.asarray(policy_thresholds, dtype=float)
    if pol.ndim == 1:
        pol = np.broadcast_to(pol, (n_years + 1, n_levels))
    return pol


def simulate_policy(
    scale: Scale,
    inputs: ModelInputs,
    policy_thresholds: np.ndarray,
    start_level: int,
    n_years: int,
    n_sims: int,
    seed: int,
    world: str = "baseline",
) -> SimulationSummary:
    """Simulate ``n_sims`` histories under a threshold policy.

    The policy is "reimburse a claim of amount X iff X < x[h, l]", where h is
    the number of policy years remaining *after* the current one and l the
    level at the start of the current year. In the ``poisson`` world the same
    rule is applied to every claim of the year (a driver who uses the
    baseline rule ignores that several claims may occur).

    Using the same ``seed`` for different policies gives common random
    numbers, which makes the comparison between policies much more precise.
    """
    if world not in ("baseline", "poisson"):
        raise ValueError("world must be 'baseline' or 'poisson'.")
    rng = np.random.default_rng(seed)
    L = scale.n_levels
    pol = _policy_table(policy_thresholds, n_years, L)
    prem = scale.premiums(inputs.base_premium)
    beta = inputs.beta
    level = np.full(n_sims, scale.check_level(start_level))
    cost = np.zeros(n_sims)
    n_reimb = n_rep = 0
    for t in range(n_years):
        h = n_years - 1 - t
        disc = beta**t
        cost += disc * prem[level - 1]
        thr = pol[h, level - 1]
        if world == "baseline":
            claim = rng.random(n_sims) < inputs.q
            x = inputs.severity.sample(rng, n_sims)
            reimb = claim & (x < thr)
            rep = claim & ~reimb
            cost += disc * np.where(reimb, x, 0.0)
            n_reported = rep.astype(int)
        else:
            n_claims = rng.poisson(inputs.claim_frequency, n_sims)
            max_k = int(n_claims.max()) if n_sims else 0
            n_reported = np.zeros(n_sims, dtype=int)
            reimb_any = np.zeros(n_sims, dtype=bool)
            for k in range(max_k):
                active = n_claims > k
                x = inputs.severity.sample(rng, n_sims)
                r = active & (x < thr)
                cost += disc * np.where(r, x, 0.0)
                n_reported += (active & ~r).astype(int)
                reimb_any |= r
            reimb = reimb_any
            rep = n_reported > 0
        n_reimb += int(reimb.sum())
        n_rep += int(rep.sum())
        down = np.maximum(level - scale.levels_down_per_claim_free_year, 1)
        up = np.minimum(level + scale.levels_up_per_claim * n_reported, L)
        level = np.where(n_reported > 0, up, down)
    total_years = n_sims * n_years
    return SimulationSummary.from_costs(cost, n_reimb / total_years, n_rep / total_years)


def simulate_extended_policy(
    scale: Scale,
    inputs: ModelInputs,
    thr_by_k: np.ndarray,
    start_level: int,
    n_years: int,
    n_sims: int,
    seed: int,
) -> SimulationSummary:
    """Simulate the Poisson world under the extended-model optimal policy.

    ``thr_by_k[h, m, l-1, k]`` is the threshold for a claim in sub-period m
    when k claims were already reported this year (see model.solve_extended).
    Claim times are uniform within the year, mapped to sub-period floor(U M).
    """
    rng = np.random.default_rng(seed)
    L = scale.n_levels
    n_sub, K = thr_by_k.shape[1], thr_by_k.shape[3]
    prem = scale.premiums(inputs.base_premium)
    beta = inputs.beta
    level = np.full(n_sims, scale.check_level(start_level))
    cost = np.zeros(n_sims)
    n_reimb = n_rep = 0
    for t in range(n_years):
        h = n_years - 1 - t
        disc = beta**t
        cost += disc * prem[level - 1]
        n_claims = rng.poisson(inputs.claim_frequency, n_sims)
        max_k = int(n_claims.max()) if n_sims else 0
        # Draw ordered claim times for every history (unused columns ignored).
        times = np.sort(rng.random((n_sims, max(max_k, 1))), axis=1)
        n_reported = np.zeros(n_sims, dtype=int)
        reimb_any = np.zeros(n_sims, dtype=bool)
        for j in range(max_k):
            active = n_claims > j
            x = inputs.severity.sample(rng, n_sims)
            m = np.minimum((times[:, j] * n_sub).astype(int), n_sub - 1)
            k = np.minimum(n_reported, K - 1)
            thr = thr_by_k[h, m, level - 1, k]
            r = active & (x < thr)
            cost += disc * np.where(r, x, 0.0)
            n_reported += (active & ~r).astype(int)
            reimb_any |= r
        n_reimb += int(reimb_any.sum())
        n_rep += int((n_reported > 0).sum())
        down = np.maximum(level - scale.levels_down_per_claim_free_year, 1)
        up = np.minimum(level + scale.levels_up_per_claim * n_reported, L)
        level = np.where(n_reported > 0, up, down)
    total_years = n_sims * n_years
    return SimulationSummary.from_costs(cost, n_reimb / total_years, n_rep / total_years)
