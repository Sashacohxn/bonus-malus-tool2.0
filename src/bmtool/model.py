r"""Dynamic programme for the "report or reimburse?" decision.

Notation (see docs/methodology.md)
----------------------------------
l                bonus level, 1..L (array index l-1)
pi(l) = B p(l)   annual premium at level l                      [CHF/year]
u(l), d(l)       level after a reported claim / a claim-free year
lambda           at-fault claim frequency                        [claims/year]
q = 1 - e^-lambda  probability of at least one claim in a year (baseline)
X ~ F            claim amount (lognormal baseline)               [CHF]
beta = 1/(1+r)   discount factor
V^n(l)           expected discounted cost of the next n policy years,
                 starting at level l at the beginning of a year   [CHF]

Indexing convention
-------------------
We index value functions by the number ``n`` of *remaining* policy years
(including the current one), with V^0 = 0. The brief's V_t with t = 1..H and
V_{H+1} = 0 is the same object: V_t = V^{H-t+1}.

Baseline Bellman equation (at most one claim per year)::

    V^n(l) = pi(l) + (1-q) beta V^{n-1}(d(l))
                   + q E[ min( X + beta V^{n-1}(d(l)),  beta V^{n-1}(u(l)) ) ]

Proposition (threshold rule). In a year followed by h further policy years,
at level l, it is optimal to reimburse a claim of amount X if and only if::

    X < x*_h(l) = beta [ V^h(u(l)) - V^h(d(l)) ]

because the cost of reporting does not depend on X, while the cost of
reimbursing increases one-for-one with X. ``x*_h(l)`` is the discounted price
of the malus. In this module ``thresholds[h, l-1]`` stores x*_h(l); the
driver's decision "I have a claim now and will keep the policy for H more
years" uses ``thresholds[H]``.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol

import numpy as np
from scipy import stats

from .scales import Scale

#: Default tolerance for value iteration (CHF).
VALUE_ITERATION_TOL: float = 1e-9
#: Maximum number of value iterations.
VALUE_ITERATION_MAX_ITER: int = 100_000


# ---------------------------------------------------------------------------
# Severity distributions
# ---------------------------------------------------------------------------
class SeverityDist(Protocol):
    """Interface of a claim-amount distribution X >= 0 (amounts in CHF)."""

    def cdf(self, x: np.ndarray | float) -> np.ndarray: ...

    def partial_expectation(self, c: np.ndarray | float) -> np.ndarray: ...

    def expected_min(self, a: np.ndarray, b: np.ndarray) -> np.ndarray: ...

    def mean(self) -> float: ...

    def sample(self, rng: np.random.Generator, size: int | tuple[int, ...]) -> np.ndarray: ...


@dataclass(frozen=True)
class LognormalSeverity:
    """Lognormal claim amount: ln X ~ Normal(mu, sigma^2), X in CHF.

    Closed forms used by the dynamic programme (Phi = standard normal cdf)::

        P(X <= c)        = Phi((ln c - mu) / sigma)
        E[X 1{X <= c}]   = exp(mu + sigma^2/2) * Phi((ln c - mu - sigma^2) / sigma)
        E[min(X + a, b)] = E[X 1{X <= c}] + a P(X <= c) + b P(X > c),  c = b - a
    """

    mu: float
    sigma: float

    def __post_init__(self) -> None:
        if not np.isfinite(self.mu) or not np.isfinite(self.sigma) or self.sigma <= 0:
            raise ValueError("Lognormal severity needs a finite mu and sigma > 0.")

    def mean(self) -> float:
        """E[X] = exp(mu + sigma^2 / 2) [CHF]."""
        return float(np.exp(self.mu + 0.5 * self.sigma**2))

    def median(self) -> float:
        """Median exp(mu) [CHF]."""
        return float(np.exp(self.mu))

    def cdf(self, x: np.ndarray | float) -> np.ndarray:
        """P(X <= x); equals 0 for x <= 0."""
        x = np.asarray(x, dtype=float)
        out = np.zeros_like(x)
        pos = x > 0
        out[pos] = stats.norm.cdf((np.log(x[pos]) - self.mu) / self.sigma)
        return out

    def partial_expectation(self, c: np.ndarray | float) -> np.ndarray:
        """E[X 1{X <= c}] [CHF]; equals 0 for c <= 0."""
        c = np.asarray(c, dtype=float)
        out = np.zeros_like(c)
        pos = c > 0
        z = (np.log(c[pos]) - self.mu - self.sigma**2) / self.sigma
        out[pos] = self.mean() * stats.norm.cdf(z)
        return out

    def expected_min(self, a: np.ndarray, b: np.ndarray) -> np.ndarray:
        """E[min(X + a, b)] for arrays a, b (broadcast) [CHF].

        If b <= a the minimum is always b (X >= 0).
        """
        a, b = np.broadcast_arrays(np.asarray(a, dtype=float), np.asarray(b, dtype=float))
        c = b - a
        F = self.cdf(c)
        return self.partial_expectation(c) + a * F + b * (1.0 - F)

    def sample(self, rng: np.random.Generator, size: int | tuple[int, ...]) -> np.ndarray:
        """Draw claim amounts [CHF]."""
        return rng.lognormal(mean=self.mu, sigma=self.sigma, size=size)

    def scaled(self, factor: float) -> "LognormalSeverity":
        """Distribution of factor * X (e.g. repair-cost multiplier): mu + ln(factor)."""
        if factor <= 0:
            raise ValueError("Scaling factor must be > 0.")
        return LognormalSeverity(self.mu + float(np.log(factor)), self.sigma)


@dataclass(frozen=True)
class DiscreteSeverity:
    """Discrete claim amount: X = values[k] with probability probs[k] (CHF).

    Used for the brute-force validation (V2), where the severity is
    discretised to K points so that every policy can be enumerated.
    """

    values: tuple[float, ...]
    probs: tuple[float, ...]

    def __post_init__(self) -> None:
        v, p = np.asarray(self.values, float), np.asarray(self.probs, float)
        if v.shape != p.shape or v.ndim != 1 or len(v) == 0:
            raise ValueError("values and probs must be 1-D arrays of equal length.")
        if np.any(v < 0) or np.any(p < 0) or not np.isclose(p.sum(), 1.0):
            raise ValueError("values must be >= 0 and probs must be >= 0 and sum to 1.")

    def mean(self) -> float:
        """E[X] [CHF]."""
        return float(np.dot(self.values, self.probs))

    def cdf(self, x: np.ndarray | float) -> np.ndarray:
        """P(X <= x)."""
        x = np.asarray(x, dtype=float)
        v, p = np.asarray(self.values), np.asarray(self.probs)
        return (p[None, :] * (v[None, :] <= x.reshape(-1, 1))).sum(axis=1).reshape(x.shape)

    def cdf_strict(self, x: np.ndarray | float) -> np.ndarray:
        """P(X < x) (differs from cdf at the atoms)."""
        x = np.asarray(x, dtype=float)
        v, p = np.asarray(self.values), np.asarray(self.probs)
        return (p[None, :] * (v[None, :] < x.reshape(-1, 1))).sum(axis=1).reshape(x.shape)

    def partial_expectation(self, c: np.ndarray | float) -> np.ndarray:
        """E[X 1{X <= c}] [CHF]."""
        c = np.asarray(c, dtype=float)
        v, p = np.asarray(self.values), np.asarray(self.probs)
        return ((p * v)[None, :] * (v[None, :] <= c.reshape(-1, 1))).sum(axis=1).reshape(c.shape)

    def partial_expectation_strict(self, c: np.ndarray | float) -> np.ndarray:
        """E[X 1{X < c}] [CHF]."""
        c = np.asarray(c, dtype=float)
        v, p = np.asarray(self.values), np.asarray(self.probs)
        return ((p * v)[None, :] * (v[None, :] < c.reshape(-1, 1))).sum(axis=1).reshape(c.shape)

    def expected_min(self, a: np.ndarray, b: np.ndarray) -> np.ndarray:
        """E[min(X + a, b)] by direct summation over the atoms [CHF]."""
        a, b = np.broadcast_arrays(np.asarray(a, dtype=float), np.asarray(b, dtype=float))
        out = np.zeros(a.shape)
        for v, p in zip(self.values, self.probs):
            out += p * np.minimum(v + a, b)
        return out

    def sample(self, rng: np.random.Generator, size: int | tuple[int, ...]) -> np.ndarray:
        """Draw claim amounts [CHF]."""
        return rng.choice(np.asarray(self.values), p=np.asarray(self.probs), size=size)


# ---------------------------------------------------------------------------
# Inputs and results
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class ModelInputs:
    """Economic inputs of the model.

    Attributes
    ----------
    base_premium : B, premium of the 100 % level [CHF/year], > 0.
    claim_frequency : lambda, at-fault claims per year [claims/year], >= 0.
    severity : claim-amount distribution [CHF].
    discount_rate : r, annual discount rate as a decimal (0.02 = 2 %), > -1.
    """

    base_premium: float
    claim_frequency: float
    severity: SeverityDist
    discount_rate: float

    def __post_init__(self) -> None:
        if not np.isfinite(self.base_premium) or self.base_premium <= 0:
            raise ValueError("Base premium must be a positive number of CHF per year.")
        if not np.isfinite(self.claim_frequency) or self.claim_frequency < 0:
            raise ValueError("Claim frequency must be >= 0 claims per year.")
        if not np.isfinite(self.discount_rate) or self.discount_rate <= -1:
            raise ValueError("Discount rate must be greater than -100 %.")

    @property
    def beta(self) -> float:
        """Discount factor beta = 1 / (1 + r)."""
        return 1.0 / (1.0 + self.discount_rate)

    @property
    def q(self) -> float:
        """Probability of at least one claim in a year, 1 - exp(-lambda)."""
        return float(-np.expm1(-self.claim_frequency))


@dataclass(frozen=True)
class ProtectionPrice:
    """Price of bonus protection, charged every year on top of the premium.

    annual = fixed_chf + pct_of_premium/100 * pi(l)   [CHF/year]
    """

    fixed_chf: float = 0.0
    pct_of_premium: float = 0.0

    def annual(self, premiums: np.ndarray) -> np.ndarray:
        """Annual protection price at each level [CHF/year]."""
        return self.fixed_chf + self.pct_of_premium / 100.0 * premiums


@dataclass
class DPResult:
    """Output of the finite-horizon dynamic programme.

    V[n, l-1]          expected discounted cost of n remaining years at level l [CHF]
    thresholds[h, l-1] optimal threshold x*_h(l) for a claim in a year followed
                       by h further policy years [CHF]
    """

    V: np.ndarray
    thresholds: np.ndarray
    premiums: np.ndarray
    up_idx: np.ndarray
    down_idx: np.ndarray
    beta: float
    q: float
    protection: bool = False
    info: dict = field(default_factory=dict)

    @property
    def n_years(self) -> int:
        """Largest horizon solved (number of remaining years in V)."""
        return self.V.shape[0] - 1

    def threshold(self, level: int, future_years: int) -> float:
        """x* for a claim now at ``level`` when ``future_years`` policy years follow [CHF]."""
        return float(self.thresholds[future_years, level - 1])

    def cost_of_options(self, level: int, future_years: int, amount: float) -> dict[str, float]:
        """Discounted future cost of each option for a claim of ``amount`` CHF now.

        report    = beta V^H(u(l))
        reimburse = X + beta V^H(d(l))
        Both exclude the current year's premium, which is sunk.
        """
        i = level - 1
        vh = self.V[future_years]
        report = self.beta * vh[self.up_idx[i]]
        reimburse = amount + self.beta * vh[self.down_idx[i]]
        return {"report": float(report), "reimburse": float(reimburse)}


# ---------------------------------------------------------------------------
# Finite horizon: baseline Bellman recursion
# ---------------------------------------------------------------------------
def _transition_indices(scale: Scale, protection: bool) -> tuple[np.ndarray, np.ndarray]:
    """0-based indices of u(l) and d(l); with protection a claim leaves the level unchanged."""
    down_idx = scale.down_index()
    up_idx = np.arange(scale.n_levels) if protection else scale.up_index(1)
    return up_idx, down_idx


def solve_finite(
    scale: Scale,
    inputs: ModelInputs,
    n_years: int,
    protection: bool = False,
    protection_price: ProtectionPrice | None = None,
) -> DPResult:
    """Solve the baseline DP for 0..n_years remaining years (backward induction).

    Parameters
    ----------
    scale : bonus-malus scale.
    inputs : base premium, frequency, severity, discount rate.
    n_years : largest number of remaining policy years to solve (>= 0).
    protection : if True, a reported claim leaves the level unchanged
        (bonus protection covering one claim per year; baseline has at most
        one claim per year so every claim is covered).
    protection_price : if given, added to every year's premium [CHF/year].

    Returns
    -------
    DPResult with V of shape (n_years+1, L) and thresholds of shape (n_years+1, L).
    """
    if not scale.usable:
        raise ValueError(f"Scale '{scale.name}' is a placeholder and cannot be used.")
    n_years = int(n_years)
    if n_years < 0:
        raise ValueError("The horizon must be >= 0 years.")
    L = scale.n_levels
    beta, q = inputs.beta, inputs.q
    premiums = scale.premiums(inputs.base_premium)
    paid = premiums.copy()
    if protection_price is not None:
        paid = paid + protection_price.annual(premiums)
    up_idx, down_idx = _transition_indices(scale, protection)

    V = np.zeros((n_years + 1, L))
    thresholds = np.zeros((n_years + 1, L))
    for n in range(1, n_years + 1):
        cont_down = beta * V[n - 1][down_idx]  # beta V^{n-1}(d(l))
        cont_up = beta * V[n - 1][up_idx]  # beta V^{n-1}(u(l)), independent of X
        # E[min(X + beta V(d), beta V(u))]: the closed form of the expectation
        exp_claim = inputs.severity.expected_min(cont_down, cont_up)
        V[n] = paid + (1.0 - q) * cont_down + q * exp_claim
        thresholds[n - 1] = cont_up - cont_down
    # thresholds[n_years] needs V[n_years] (claim now, n_years further years).
    thresholds[n_years] = beta * (V[n_years][up_idx] - V[n_years][down_idx])
    return DPResult(V, thresholds, premiums, up_idx, down_idx, beta, q, protection)


# ---------------------------------------------------------------------------
# Matrix form for a fixed threshold policy (policy evaluation)
# ---------------------------------------------------------------------------
def _reimburse_prob_and_partial(severity: SeverityDist, x: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """P(X < x) and E[X 1{X < x}] for thresholds x (reimburse iff X < x)."""
    if isinstance(severity, DiscreteSeverity):
        return severity.cdf_strict(x), severity.partial_expectation_strict(x)
    return severity.cdf(x), severity.partial_expectation(x)


def policy_matrices(
    scale: Scale,
    inputs: ModelInputs,
    x: np.ndarray,
    protection: bool = False,
    premiums_paid: np.ndarray | None = None,
) -> tuple[np.ndarray, np.ndarray]:
    """Transition matrix P (L x L) and cost vector c (L) for threshold policy x.

    For a policy "reimburse iff X < x(l)":

        c(l)       = pi(l) + q E[X 1{X < x(l)}]
        P(l, d(l)) += (1 - q) + q P(X < x(l))
        P(l, u(l)) += q P(X >= x(l))

    so that V^n = c + beta P V^{n-1} (the TA's matrix-vector form).
    """
    L = scale.n_levels
    q = inputs.q
    up_idx, down_idx = _transition_indices(scale, protection)
    prem = scale.premiums(inputs.base_premium) if premiums_paid is None else premiums_paid
    x = np.broadcast_to(np.asarray(x, dtype=float), (L,))
    F, part = _reimburse_prob_and_partial(inputs.severity, x)
    c = prem + q * part
    P = np.zeros((L, L))
    rows = np.arange(L)
    np.add.at(P, (rows, down_idx), (1.0 - q) + q * F)
    np.add.at(P, (rows, up_idx), q * (1.0 - F))
    return P, c


def evaluate_policy(
    scale: Scale,
    inputs: ModelInputs,
    policy_thresholds: np.ndarray,
    n_years: int,
    protection: bool = False,
) -> np.ndarray:
    """Expected discounted cost of a threshold policy, by matrix recursion.

    Parameters
    ----------
    policy_thresholds : array of shape (L,) (stationary policy) or
        (n_years+1, L) where row h is used in a year followed by h further years.
    n_years : number of remaining years to evaluate.

    Returns
    -------
    W of shape (n_years+1, L): W[n] = cost of n remaining years under the policy.
    """
    L = scale.n_levels
    pol = np.asarray(policy_thresholds, dtype=float)
    if pol.ndim == 1:
        pol = np.broadcast_to(pol, (n_years + 1, L))
    W = np.zeros((n_years + 1, L))
    for n in range(1, n_years + 1):
        P, c = policy_matrices(scale, inputs, pol[n - 1], protection)
        W[n] = c + inputs.beta * P @ W[n - 1]
    return W


# ---------------------------------------------------------------------------
# Infinite horizon
# ---------------------------------------------------------------------------
@dataclass
class InfiniteResult:
    """Infinite-horizon solution: stationary V, thresholds and diagnostics."""

    V: np.ndarray
    thresholds: np.ndarray
    iterations: int
    max_abs_diff_linear_solve: float
    V_linear: np.ndarray
    converged: bool = True


def solve_infinite(
    scale: Scale,
    inputs: ModelInputs,
    protection: bool = False,
    tol: float = VALUE_ITERATION_TOL,
    max_iter: int = VALUE_ITERATION_MAX_ITER,
) -> InfiniteResult:
    """Value iteration V <- T V until sup|V_new - V| < tol (beta < 1 required).

    The Bellman operator T is a contraction of modulus beta in the sup norm,
    so the iteration converges to the unique fixed point. The resulting
    stationary threshold policy is then evaluated exactly by solving the
    linear system (I - beta P) V = c, as a cross-check.
    """
    if inputs.beta >= 1:
        raise ValueError("The infinite-horizon problem requires a positive discount rate (beta < 1).")
    up_idx, down_idx = _transition_indices(scale, protection)
    prem = scale.premiums(inputs.base_premium)
    beta, q = inputs.beta, inputs.q
    V = np.zeros(scale.n_levels)
    converged = False
    for it in range(1, max_iter + 1):
        cd, cu = beta * V[down_idx], beta * V[up_idx]
        V_new = prem + (1 - q) * cd + q * inputs.severity.expected_min(cd, cu)
        if np.max(np.abs(V_new - V)) < tol:
            V = V_new
            converged = True
            break
        V = V_new
    thr = beta * (V[up_idx] - V[down_idx])
    P, c = policy_matrices(scale, inputs, thr, protection)
    V_lin = np.linalg.solve(np.eye(scale.n_levels) - beta * P, c)
    return InfiniteResult(V, thr, it, float(np.max(np.abs(V_lin - V))), V_lin, converged)


# ---------------------------------------------------------------------------
# Long-run (stationary) level distribution
# ---------------------------------------------------------------------------
@dataclass
class StationaryResult:
    """Stationary distribution of levels under a fixed policy."""

    dist_eigen: np.ndarray
    dist_power: np.ndarray
    eigenvalue: float
    power_iterations: int
    avg_premium: float
    avg_total_cost: float


def stationary_distribution(
    scale: Scale,
    inputs: ModelInputs,
    policy_thresholds: np.ndarray,
    protection: bool = False,
    tol: float = 1e-13,
    max_iter: int = 1_000_000,
) -> StationaryResult:
    """Long-run level distribution w with w P = w (left eigenvector, eigenvalue 1).

    Computed with numpy's eigen-decomposition of P^T and cross-checked by power
    iteration w_{k+1} = w_k P. Also returns the long-run average premium
    sum_l w(l) pi(l) and average total annual cost (premium + self-paid claims).
    """
    P, c = policy_matrices(scale, inputs, policy_thresholds, protection)
    evals, evecs = np.linalg.eig(P.T)
    k = int(np.argmin(np.abs(evals - 1.0)))
    w = np.real(evecs[:, k])
    w = w / w.sum()
    w = np.where(np.abs(w) < 1e-15, 0.0, w)
    wp = np.full(scale.n_levels, 1.0 / scale.n_levels)
    for it in range(1, max_iter + 1):
        w_next = wp @ P
        if np.max(np.abs(w_next - wp)) < tol:
            wp = w_next
            break
        wp = w_next
    prem = scale.premiums(inputs.base_premium)
    return StationaryResult(
        dist_eigen=w,
        dist_power=wp,
        eigenvalue=float(np.real(evals[k])),
        power_iterations=it,
        avg_premium=float(w @ prem),
        avg_total_cost=float(w @ c),
    )


# ---------------------------------------------------------------------------
# Bonus protection valuation
# ---------------------------------------------------------------------------
def annuity_due_factor(beta: float, n_years: int) -> float:
    """Present value of 1 CHF paid at the start of each of n years: sum_{t<n} beta^t."""
    return float(sum(beta**t for t in range(n_years)))


@dataclass
class ProtectionValue:
    """Value of bonus protection at every level for an n-year horizon (CHF)."""

    gross_value: np.ndarray  # V without protection - V with protection (price excluded)
    equivalent_annual: np.ndarray  # gross_value / annuity factor [CHF/year]
    price_pv: np.ndarray  # increase in expected cost caused by paying the price (= PV of a fixed CHF price) [CHF]
    net_value: np.ndarray  # V without - V with protection *including* its price
    annuity_factor: float


def protection_value(
    scale: Scale,
    inputs: ModelInputs,
    n_years: int,
    price: ProtectionPrice,
) -> ProtectionValue:
    """Value of bonus protection bought for the next ``n_years`` policy years.

    gross value = V^n(l) without protection - V^n(l) with protection (price excluded)
    equivalent annual amount = gross value / annuity-due factor
    net value = V^n(l) without protection - V^n(l) with protection, price included
    (positive net value: protection is worth its price).
    """
    no = solve_finite(scale, inputs, n_years)
    yes = solve_finite(scale, inputs, n_years, protection=True)
    yes_paid = solve_finite(scale, inputs, n_years, protection=True, protection_price=price)
    gross = no.V[n_years] - yes.V[n_years]
    a = annuity_due_factor(inputs.beta, n_years)
    price_pv = yes_paid.V[n_years] - yes.V[n_years]
    return ProtectionValue(
        gross_value=gross,
        equivalent_annual=gross / a if a > 0 else np.zeros_like(gross),
        price_pv=price_pv,
        net_value=no.V[n_years] - yes_paid.V[n_years],
        annuity_factor=a,
    )


# ---------------------------------------------------------------------------
# Extended model: several claims per year (sub-periods)
# ---------------------------------------------------------------------------
@dataclass
class ExtendedResult:
    """Output of the extended (several claims per year) model.

    V[n, l-1]                      value with n remaining years [CHF]
    first_claim_thr[h, m, l-1]     threshold for the *first* claim of a year,
                                   occurring in sub-period m (0..M-1), in a year
                                   followed by h further years [CHF]
    thr_by_k[h, m, l-1, k]         threshold when k claims were already reported
                                   this year [CHF]
    """

    V: np.ndarray
    first_claim_thr: np.ndarray
    thr_by_k: np.ndarray
    n_sub: int
    rho: float


def solve_extended(
    scale: Scale,
    inputs: ModelInputs,
    n_years: int,
    n_sub: int = 12,
    protection: bool = False,
) -> ExtendedResult:
    """Extended DP with several claims per year (brief, Section 4.5).

    The year is split into M = ``n_sub`` sub-periods, each with claim
    probability rho = 1 - exp(-lambda / M) (at most one claim per
    sub-period, so N ~ Binomial(M, rho) -> Poisson(lambda) as M grows).
    The within-year state is (l, k): level at the start of the year and
    number k of claims already *reported* this year. Each decision is taken
    claim by claim, without knowing future claims::

        W_M(l, k) = beta V^{n-1}( f(l, k) )
        W_m(l, k) = (1-rho) W_{m+1}(l, k)
                    + rho E[ min( X + W_{m+1}(l, k),  W_{m+1}(l, k+1) ) ]
        V^n(l)    = pi(l) + W_0(l, 0)

    with f(l, 0) = d(l) and f(l, k) = min(l + s k, L) for k >= 1
    (with protection: f(l, 1) = l, f(l, k) = min(l + s (k-1), L) for k >= 2).
    With M = 1 this reduces exactly to the baseline model.
    """
    if n_sub < 1:
        raise ValueError("The number of sub-periods must be >= 1.")
    L = scale.n_levels
    K = n_sub  # at most one claim per sub-period -> k <= M
    beta = inputs.beta
    rho = float(-np.expm1(-inputs.claim_frequency / n_sub))
    prem = scale.premiums(inputs.base_premium)
    # f_idx[l, k]: 0-based next-year level after k reported claims
    f_idx = np.stack([scale.after_claims_index(k, protection) for k in range(K + 1)], axis=1)

    V = np.zeros((n_years + 2, L))
    first_thr = np.zeros((n_years + 1, n_sub, L))
    thr_by_k = np.zeros((n_years + 1, n_sub, L, K))

    def year_backward(V_next: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """Backward induction through the M sub-periods of one year."""
        W = beta * V_next[f_idx]  # W_M(l, k), shape (L, K+1)
        thr = np.zeros((n_sub, L, K))
        for m in range(n_sub - 1, -1, -1):
            keep, rep = W[:, :K], W[:, 1:]  # W_{m+1}(l,k), W_{m+1}(l,k+1)
            thr[m] = rep - keep  # threshold at sub-period m given k
            W_new = W.copy()
            W_new[:, :K] = (1 - rho) * keep + rho * inputs.severity.expected_min(keep, rep)
            W = W_new
        return W[:, 0], thr

    for n in range(1, n_years + 2):
        w0, thr = year_backward(V[n - 1])
        V[n] = prem + w0
        thr_by_k[n - 1] = thr
        first_thr[n - 1] = thr[:, :, 0]
    # V has one extra row so that thresholds[n_years] (claim now + n_years
    # further years) uses V[n_years]; trim back to n_years + 1 rows.
    return ExtendedResult(V[: n_years + 1], first_thr, thr_by_k, n_sub, rho)


def prob_two_or_more_given_one(claim_frequency: float) -> float:
    """P(N >= 2 | N >= 1) for N ~ Poisson(lambda).

    = (1 - e^-l - l e^-l) / (1 - e^-l). Quantifies how often the baseline
    assumption "at most one claim per year" fails among years with a claim.
    """
    lam = float(claim_frequency)
    if lam <= 0:
        return 0.0
    p0 = np.exp(-lam)
    return float((1 - p0 - lam * p0) / (1 - p0))
