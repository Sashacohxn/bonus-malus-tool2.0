"""Independent checks of the dynamic programme (validation items V2 and V4).

V2 -- brute-force enumeration (TA point P5)
    For a short horizon and a severity discretised to K atoms, we enumerate
    *every* deterministic policy, i.e. every map

        (year t, level l, claim atom k)  ->  {report, reimburse}

    on the states reachable from the start level, and compute its exact
    expected discounted cost by enumerating every possible history (path) of
    claims. This uses neither the Bellman equation nor the threshold result,
    so it is an independent check that (i) the DP value is the minimum over
    all policies and (ii) the minimising policy has threshold structure.

V4 -- structural properties of the thresholds.
"""

from __future__ import annotations

import itertools
from dataclasses import dataclass

import numpy as np

from .model import DiscreteSeverity, ModelInputs, solve_finite
from .scales import Scale


@dataclass
class BruteForceResult:
    """Summary of the brute-force check."""

    n_policies: int
    n_decision_points: int
    n_paths: int
    min_cost: float
    dp_cost: float
    abs_diff: float
    dp_policy_cost: float
    n_optimal_policies: int
    all_optimal_are_threshold: bool
    n_threshold_policies: int
    worst_cost: float


def _reachable_levels(scale: Scale, start_level: int, n_years: int) -> list[list[int]]:
    """Levels reachable at the start of each year t = 0..n_years-1."""
    out = [[start_level]]
    for _ in range(1, n_years):
        nxt = sorted({scale.down(l) for l in out[-1]} | {scale.up(l) for l in out[-1]})
        out.append(nxt)
    return out


def brute_force_check(
    scale: Scale,
    inputs: ModelInputs,
    start_level: int,
    n_years: int,
    tol: float = 1e-7,
) -> BruteForceResult:
    """Enumerate all deterministic policies and all claim histories (V2).

    Parameters
    ----------
    inputs : must use a ``DiscreteSeverity`` (K atoms).
    start_level : level at the start of year 0.
    n_years : horizon (number of policy years, e.g. 3).
    """
    sev = inputs.severity
    if not isinstance(sev, DiscreteSeverity):
        raise TypeError("brute_force_check needs a DiscreteSeverity.")
    K = len(sev.values)
    q, beta = inputs.q, inputs.beta
    prem = scale.premiums(inputs.base_premium)
    reach = _reachable_levels(scale, start_level, n_years)

    # Decision points (t, level, k) and their column index in the policy matrix.
    points = [(t, l, k) for t in range(n_years) for l in reach[t] for k in range(K)]
    col = {p: i for i, p in enumerate(points)}
    n_pts = len(points)
    n_pol = 2**n_pts
    # Policy matrix: bit i of policy j = 1 -> reimburse at decision point i.
    pol = ((np.arange(n_pol)[:, None] >> np.arange(n_pts)[None, :]) & 1).astype(bool)

    # Lookup table dec[j, t, l-1, k] (unreachable entries: report, irrelevant).
    dec = np.zeros((n_pol, n_years, scale.n_levels, K), dtype=bool)
    for (t, l, k), i in col.items():
        dec[:, t, l - 1, k] = pol[:, i]

    # Enumerate histories: each year has outcome -1 (no claim) or k (claim of atom k).
    outcomes = [-1] + list(range(K))
    paths = list(itertools.product(outcomes, repeat=n_years))
    total = np.zeros(n_pol)
    for path in paths:
        prob = 1.0
        level = np.full(n_pol, start_level)
        cost = np.zeros(n_pol)
        for t, o in enumerate(path):
            cost += beta**t * prem[level - 1]
            if o == -1:
                prob *= 1.0 - q
                level = np.maximum(level - scale.levels_down_per_claim_free_year, 1)
            else:
                prob *= q * sev.probs[o]
                reimb = dec[np.arange(n_pol), t, level - 1, o]
                cost += beta**t * np.where(reimb, sev.values[o], 0.0)
                up = np.minimum(level + scale.levels_up_per_claim, scale.n_levels)
                down = np.maximum(level - scale.levels_down_per_claim_free_year, 1)
                level = np.where(reimb, down, up)
        total += prob * cost

    dp = solve_finite(scale, inputs, n_years)
    dp_cost = float(dp.V[n_years][start_level - 1])
    # DP threshold policy: reimburse iff x_k < x*_{h}(l), h = n_years - 1 - t further years.
    dp_bits = np.array(
        [sev.values[k] < dp.thresholds[n_years - 1 - t, l - 1] for (t, l, k) in points], dtype=bool
    )
    dp_index = int(np.sum(dp_bits.astype(np.int64) << np.arange(n_pts)))

    # Threshold structure: at each (t, l) the set of reimbursed atoms must be
    # {k : x_k < c} for some c, i.e. monotone in the claim amount.
    order = np.argsort(sev.values)

    def is_threshold_policy(bits: np.ndarray) -> bool:
        for t in range(n_years):
            for l in reach[t]:
                b = [bits[col[(t, l, k)]] for k in order]
                # reimbursed atoms must be a prefix of the sorted amounts
                if any((not b[i]) and b[i + 1] for i in range(len(b) - 1)):
                    return False
        return True

    min_cost = float(total.min())
    opt = np.flatnonzero(total <= min_cost + tol)

    # Only decision points reachable under the policy itself matter; compare
    # optimal policies on states they actually reach.
    def reachable_points(bits: np.ndarray) -> set[tuple[int, int, int]]:
        pts: set[tuple[int, int, int]] = set()
        levels = {start_level}
        for t in range(n_years):
            nxt = set()
            for l in levels:
                nxt.add(scale.down(l))
                for k in range(K):
                    pts.add((t, l, k))
                    nxt.add(scale.down(l) if bits[col[(t, l, k)]] else scale.up(l))
            levels = nxt
        return pts

    def agrees_with_threshold_on_reach(bits: np.ndarray) -> bool:
        for (t, l, k) in reachable_points(bits):
            thr_dec = sev.values[k] < dp.thresholds[n_years - 1 - t, l - 1]
            if bits[col[(t, l, k)]] != thr_dec:
                return False
        return True

    all_thr = all(agrees_with_threshold_on_reach(pol[j]) for j in opt)
    n_thr = sum(is_threshold_policy(pol[j]) for j in range(n_pol)) if n_pol <= 2**16 else -1
    return BruteForceResult(
        n_policies=n_pol,
        n_decision_points=n_pts,
        n_paths=len(paths),
        min_cost=min_cost,
        dp_cost=dp_cost,
        abs_diff=abs(min_cost - dp_cost),
        dp_policy_cost=float(total[dp_index]),
        n_optimal_policies=int(len(opt)),
        all_optimal_are_threshold=bool(all_thr),
        n_threshold_policies=int(n_thr),
        worst_cost=float(total.max()),
    )


# ---------------------------------------------------------------------------
# V4: structural properties
# ---------------------------------------------------------------------------
def structural_checks(scale: Scale, inputs: ModelInputs, n_years: int) -> dict[str, object]:
    """Check the predicted patterns of the optimal thresholds.

    Returns a dict of named boolean checks plus supporting numbers:
    * zero_in_last_year: x*_0(l) = 0 for every l;
    * nondecreasing_in_horizon: x*_h(l) <= x*_{h+1}(l) (within 1e-9);
    * nonnegative: every threshold >= 0;
    * report_large / reimburse_zero: decisions for X = 0 and X very large;
    * top_cap: at level L, u(L) = L so the malus is the loss of the descent only.
    """
    dp = solve_finite(scale, inputs, n_years)
    thr = dp.thresholds
    diffs = np.diff(thr, axis=0)
    big = 1e9
    lvl = scale.n_levels
    opts_zero = dp.cost_of_options(1, n_years, 0.0)
    opts_big = dp.cost_of_options(lvl, n_years, big)
    return {
        "zero_in_last_year": bool(np.allclose(thr[0], 0.0)),
        "nondecreasing_in_horizon": bool(np.all(diffs >= -1e-9)),
        "min_increment": float(diffs.min()) if diffs.size else 0.0,
        "nonnegative": bool(np.all(thr >= -1e-12)),
        "reimburse_zero_damage": bool(opts_zero["reimburse"] <= opts_zero["report"] + 1e-12),
        "report_huge_damage": bool(opts_big["report"] < opts_big["reimburse"]),
        "top_level_up_is_capped": bool(scale.up(lvl) == lvl),
        "bottom_level_down_is_floored": bool(scale.down(1) == 1),
        "argmax_level_long_horizon": int(np.argmax(thr[n_years]) + 1),
    }
