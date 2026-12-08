r"""Benchmark decision rules, all of the threshold form "reimburse iff X < x(l)".

B1 -- insurer rule of thumb (main benchmark, TA point P2)
    Allianz Suisse's advice page ("Systeme bonus-malus", allianz.ch, see
    config/settings.yaml) tells the customer to look at the evolution of the
    premium: add up the extra premiums paid, assuming no further claim, until
    the level is back at the level held before the claim, and compare with
    the amount to pay. Its published examples (CHF 400 and CHF 1,600 at level
    T01, CHF 5,750 at level T11) are reproduced exactly by::

        x^B1(l) = sum_{j=1}^{J(l)} [ pi(R_j) - pi(N_j) ]
        R_1 = u(l), R_{j+1} = d(R_j)          (path after reporting)
        N_1 = d(l), N_{j+1} = d(N_j)          (path after reimbursing)
        J(l) = min{ j >= 1 : R_j <= l }       (back at the former level)

    i.e. the undiscounted extra premium relative to the no-claim path, summed
    until the post-claim level is back at the former level (J = s + 1 = 5
    years for Allianz when the cap at level L does not bind). These examples
    are checked in tests/test_benchmarks.py.

B1_full -- the brief's variant: same sum, but continued until the two paths
    rejoin (R_j = N_j, which happens only at the floor, level 1). It is the
    complete undiscounted surcharge with no further claim.

B2 -- myopic rule: x^B2(l) = pi(u(l)) - pi(d(l))  (next year only, undiscounted).

B3 -- always report: x^B3(l) = 0.

Decomposition variants (used to explain *why* the optimal rule differs):
    B1_full_H   : B1_full truncated at the driver's horizon (j <= h),
    B1_full_H_r : B1_full truncated at the horizon and discounted (beta^j).
    B1_full_H_r is the exact optimal threshold when no further claim can
    occur (lambda -> 0); the remaining gap to the optimal threshold is the
    effect of the probability of further claims.
"""

from __future__ import annotations

import numpy as np

from .scales import Scale

#: Identifiers and labels of the benchmark rules (used in tables and the app).
RULE_LABELS: dict[str, str] = {
    "optimal": "Optimal (dynamic programming)",
    "B1": "B1 - Insurer rule (Allianz: extra premiums until back at former level)",
    "B2": "B2 - Myopic rule (next year's extra premium)",
    "B3": "B3 - Always report",
    "B1_full": "B1 continued until the paths rejoin (no further claim)",
    "B1_full_H": "B1_full truncated at the horizon",
    "B1_full_H_r": "B1_full truncated at the horizon and discounted",
}

#: Stopping rules of the deterministic surcharge sum.
STOP_FORMER_LEVEL = "former_level"
STOP_REJOIN = "rejoin"


def level_paths(
    scale: Scale, level: int, stop: str = STOP_REJOIN, max_years: int | None = None
) -> tuple[list[int], list[int]]:
    """Paths of levels after reporting (R) and after reimbursing (N), no further claim.

    Both paths start in the year after the claim (j = 1).

    stop = "former_level": follow the paths until R_j <= level (Allianz rule).
    stop = "rejoin": follow the paths until R_j == N_j (included).

    Returns
    -------
    (R, N) lists of levels 1..L for j = 1, 2, ...
    """
    lvl = scale.check_level(level)
    if stop not in (STOP_FORMER_LEVEL, STOP_REJOIN):
        raise ValueError(f"Unknown stopping rule {stop!r}.")
    R, N = [scale.up(lvl)], [scale.down(lvl)]
    limit = max_years if max_years is not None else 10 * scale.n_levels + 10

    def done() -> bool:
        return R[-1] <= lvl if stop == STOP_FORMER_LEVEL else R[-1] == N[-1]

    while not done() and len(R) < limit:
        R.append(scale.down(R[-1]))
        N.append(scale.down(N[-1]))
    return R, N


def surcharge_threshold(
    scale: Scale,
    base_premium: float,
    level: int,
    horizon: int | None = None,
    discount_rate: float = 0.0,
    stop: str = STOP_FORMER_LEVEL,
) -> float:
    """Deterministic surcharge threshold (insurer-type rule) at one level [CHF].

    sum_{j=1}^{J} beta^j [pi(R_j) - pi(N_j)] with beta = 1 / (1 + r), where J
    is set by the stopping rule (see ``level_paths``) and capped at
    ``horizon`` if given. With the defaults (no horizon, r = 0,
    stop="former_level") this is the Allianz rule B1.
    """
    if horizon is not None and horizon <= 0:
        return 0.0
    beta = 1.0 / (1.0 + discount_rate)
    R, N = level_paths(scale, level, stop=stop)
    total = 0.0
    for j, (r_lvl, n_lvl) in enumerate(zip(R, N), start=1):
        if horizon is not None and j > horizon:
            break
        total += beta**j * (scale.premium(r_lvl, base_premium) - scale.premium(n_lvl, base_premium))
    return float(total)


def insurer_rule_thresholds(scale: Scale, base_premium: float, stop: str = STOP_FORMER_LEVEL) -> np.ndarray:
    """B1 thresholds for every level (array of length L) [CHF].

    ``stop="rejoin"`` gives the B1_full variant.
    """
    return np.array(
        [surcharge_threshold(scale, base_premium, l, stop=stop) for l in range(1, scale.n_levels + 1)]
    )


def myopic_thresholds(scale: Scale, base_premium: float) -> np.ndarray:
    """B2 thresholds pi(u(l)) - pi(d(l)) for every level [CHF]."""
    prem = scale.premiums(base_premium)
    return prem[scale.up_index(1)] - prem[scale.down_index()]


def always_report_thresholds(scale: Scale) -> np.ndarray:
    """B3 thresholds (all zero) [CHF]."""
    return np.zeros(scale.n_levels)


def horizon_thresholds(
    scale: Scale, base_premium: float, n_years: int, discount_rate: float = 0.0, stop: str = STOP_REJOIN
) -> np.ndarray:
    """Surcharge rule truncated at the remaining horizon, shape (n_years+1, L) [CHF].

    Row h is the threshold for a claim in a year followed by h further
    policy years (row 0 is zero: no future premium is affected).
    """
    out = np.zeros((n_years + 1, scale.n_levels))
    for h in range(n_years + 1):
        for l in range(1, scale.n_levels + 1):
            out[h, l - 1] = surcharge_threshold(
                scale, base_premium, l, horizon=h, discount_rate=discount_rate, stop=stop
            )
    return out


def all_rule_thresholds(
    scale: Scale, base_premium: float, n_years: int, discount_rate: float
) -> dict[str, np.ndarray]:
    """Threshold arrays of shape (n_years+1, L) for every benchmark rule.

    Stationary rules (B1, B2, B3, B1_full) are repeated over h. Returned
    keys: 'B1', 'B2', 'B3', 'B1_full', 'B1_full_H', 'B1_full_H_r'.
    """
    L = scale.n_levels

    def rep(x: np.ndarray) -> np.ndarray:
        return np.broadcast_to(x, (n_years + 1, L)).copy()

    return {
        "B1": rep(insurer_rule_thresholds(scale, base_premium)),
        "B2": rep(myopic_thresholds(scale, base_premium)),
        "B3": rep(always_report_thresholds(scale)),
        "B1_full": rep(insurer_rule_thresholds(scale, base_premium, stop=STOP_REJOIN)),
        "B1_full_H": horizon_thresholds(scale, base_premium, n_years, 0.0),
        "B1_full_H_r": horizon_thresholds(scale, base_premium, n_years, discount_rate),
    }


def premium_path(scale: Scale, base_premium: float, level: int, n_years: int, report: bool) -> np.ndarray:
    """Premiums of the next n_years after a claim, assuming no further claim [CHF/year].

    ``report=True`` starts at u(l), otherwise at d(l); the level then goes
    down by one step every claim-free year.
    """
    lvl = scale.up(level) if report else scale.down(level)
    out = []
    for _ in range(n_years):
        out.append(scale.premium(lvl, base_premium))
        lvl = scale.down(lvl)
    return np.asarray(out)
