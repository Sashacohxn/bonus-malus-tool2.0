"""All dynamic-programming analyses and validation items (V1-V8).

``run_analysis`` returns one JSON-serialisable dictionary (written to
data/processed/results.json) and produces the figures and generated
reports. Every number quoted in docs/validation_report.md and
docs/benchmark_comparison.md comes from this dictionary.
"""

from __future__ import annotations

from typing import Any

import numpy as np

from . import benchmarks as bm
from .config import baseline_frequency, baseline_severity, load_estimates, load_settings
from .inputs import validate_inputs
from .model import (
    DiscreteSeverity,
    LognormalSeverity,
    ModelInputs,
    ProtectionPrice,
    evaluate_policy,
    prob_two_or_more_given_one,
    protection_value,
    solve_extended,
    solve_finite,
    solve_infinite,
    stationary_distribution,
)
from .scales import Scale, ScaleError, load_all_scales, load_scale_text
from .simulate import simulate_extended_policy, simulate_policy
from .validation import brute_force_check, structural_checks

#: Longest horizon shown in horizon charts and regret maps [years].
H_MAX: int = 30
#: Frequency grid for the frequency x horizon regret map [claims/year].
LAMBDA_GRID = np.round(np.linspace(0.02, 0.30, 15), 3)
#: Frequency multipliers for the under-reporting sensitivity.
MULTIPLIER_GRID = np.round(np.linspace(0.5, 2.0, 16), 2)
#: Levels (Allianz numbering) highlighted in horizon charts.
HIGHLIGHT_LEVELS = [1, 5, 9, 13, 16, 18]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def per_claim_regret(sev: Any, x_rule: np.ndarray, x_opt: np.ndarray) -> np.ndarray:
    """Expected loss of a rule, given a claim, relative to the optimal decision [CHF].

    The cost difference report - reimburse equals x* - X. A rule with
    threshold a differs from the optimum only when X lies between a and x*,
    and then loses |X - x*|. Hence, with PE(c) = E[X 1{X <= c}]:

        a > x*: E[(X - x*) 1{x* < X < a}] = PE(a) - PE(x*) - x* (F(a) - F(x*))
        a < x*: E[(x* - X) 1{a < X < x*}] = x* (F(x*) - F(a)) - (PE(x*) - PE(a))
    """
    a, xs = np.broadcast_arrays(np.asarray(x_rule, float), np.asarray(x_opt, float))
    lo, hi = np.minimum(a, xs), np.maximum(a, xs)
    F_lo, F_hi = sev.cdf(lo), sev.cdf(hi)
    PE_lo, PE_hi = sev.partial_expectation(lo), sev.partial_expectation(hi)
    above = (PE_hi - PE_lo) - xs * (F_hi - F_lo)  # case a > x*
    below = xs * (F_hi - F_lo) - (PE_hi - PE_lo)  # case a < x*
    return np.where(a > xs, above, below)


def _levels_display(scale: Scale) -> list[int]:
    return [scale.to_display(l) for l in range(1, scale.n_levels + 1)]


def _equivalent_level(scale: Scale, pct: float) -> int:
    """Internal level whose premium % is closest to ``pct`` (for cross-scale comparisons)."""
    return int(np.argmin(np.abs(scale.pct_array() - pct))) + 1


# ---------------------------------------------------------------------------
# Analyses
# ---------------------------------------------------------------------------
def example_case(scale: Scale, inp: ModelInputs, level: int, claim: float, H: int) -> dict[str, Any]:
    """Recommendation, costs and premium paths for the running example."""
    dp = solve_finite(scale, inp, H)
    x_star = dp.threshold(level, H)
    costs = dp.cost_of_options(level, H, claim)
    b1 = bm.surcharge_threshold(scale, inp.base_premium, level)
    b1_full = bm.surcharge_threshold(scale, inp.base_premium, level, stop=bm.STOP_REJOIN)
    b2 = float(bm.myopic_thresholds(scale, inp.base_premium)[level - 1])
    R, N = bm.level_paths(scale, level, stop=bm.STOP_FORMER_LEVEL)
    years = max(H, 1)
    return {
        "scale": scale.id,
        "level": scale.to_display(level),
        "premium_now": scale.premium(level, inp.base_premium),
        "claim": claim,
        "horizon": H,
        "threshold": x_star,
        "recommendation": "reimburse" if claim < x_star else "report",
        "cost_report": costs["report"],
        "cost_reimburse": costs["reimburse"],
        "saving": abs(costs["report"] - costs["reimburse"]),
        "b1_threshold": b1,
        "b1_full_threshold": b1_full,
        "b2_threshold": b2,
        "b1_recommendation": "reimburse" if claim < b1 else "report",
        "b1_paths": {"report": [scale.to_display(x) for x in R], "no_claim": [scale.to_display(x) for x in N]},
        "premium_path_report": bm.premium_path(scale, inp.base_premium, level, years, report=True).tolist(),
        "premium_path_reimburse": bm.premium_path(scale, inp.base_premium, level, years, report=False).tolist(),
    }


def thresholds_by_level(scale: Scale, inp: ModelInputs, H: int) -> dict[str, Any]:
    """Optimal (horizon H and long run), B1, B1_full and B2 thresholds per level."""
    dp = solve_finite(scale, inp, H)
    inf = solve_infinite(scale, inp)
    return {
        "levels": _levels_display(scale),
        "pct": list(scale.percentages),
        "optimal_H": dp.thresholds[H].tolist(),
        "optimal_long_run": inf.thresholds.tolist(),
        "B1": bm.insurer_rule_thresholds(scale, inp.base_premium).tolist(),
        "B1_full": bm.insurer_rule_thresholds(scale, inp.base_premium, stop=bm.STOP_REJOIN).tolist(),
        "B2": bm.myopic_thresholds(scale, inp.base_premium).tolist(),
        "value_iteration_iterations": inf.iterations,
        "linear_solve_max_abs_diff": inf.max_abs_diff_linear_solve,
    }


def threshold_vs_horizon(scale: Scale, inp: ModelInputs, levels: list[int]) -> dict[str, Any]:
    """x*_h(l) for h = 0..H_MAX at a few levels, plus the B1 value."""
    dp = solve_finite(scale, inp, H_MAX)
    b1 = bm.insurer_rule_thresholds(scale, inp.base_premium)
    return {
        "horizons": list(range(H_MAX + 1)),
        "levels": levels,
        "optimal": {str(l): dp.thresholds[:, l - 1].tolist() for l in levels},
        "B1": {str(l): float(b1[l - 1]) for l in levels},
    }


def decomposition(scale: Scale, inp: ModelInputs, H: int) -> dict[str, Any]:
    """From the insurer rule to the optimal threshold, one effect at a time.

    B1 (insurer) -> B1_full (all extra premiums until the paths rejoin) ->
    B1_full_H (only years within the horizon) -> B1_full_H_r (discounted) ->
    optimal (probability of further claims).
    """
    dp = solve_finite(scale, inp, H)
    rules = bm.all_rule_thresholds(scale, inp.base_premium, H, inp.discount_rate)
    rows = {
        "B1": rules["B1"][H],
        "B1_full": rules["B1_full"][H],
        "B1_full_H": rules["B1_full_H"][H],
        "B1_full_H_r": rules["B1_full_H_r"][H],
        "optimal": dp.thresholds[H],
    }
    return {"levels": _levels_display(scale), "horizon": H, **{k: v.tolist() for k, v in rows.items()}}


def regret_maps(scale: Scale, inp: ModelInputs, level: int) -> dict[str, Any]:
    """Regret of B1 (and B2, B3) relative to the optimal rule.

    * per-claim expected regret [CHF] by level x horizon and by frequency x horizon
    * ex-ante regret V_rule - V_opt [CHF and %] from the start of a year
    """
    dp = solve_finite(scale, inp, H_MAX)
    b1 = bm.insurer_rule_thresholds(scale, inp.base_premium)
    b2 = bm.myopic_thresholds(scale, inp.base_premium)
    # per-claim regret: claim now with h further years, rule threshold vs x*_h
    pc_b1 = per_claim_regret(inp.severity, np.broadcast_to(b1, dp.thresholds.shape), dp.thresholds)
    pc_b2 = per_claim_regret(inp.severity, np.broadcast_to(b2, dp.thresholds.shape), dp.thresholds)
    pc_b3 = per_claim_regret(inp.severity, np.zeros_like(dp.thresholds), dp.thresholds)
    # ex-ante regret: n remaining years from the start of a year
    ex = {}
    for name, pol in [("B1", b1), ("B2", b2), ("B3", np.zeros(scale.n_levels))]:
        W = evaluate_policy(scale, inp, pol, H_MAX)
        ex[name] = {
            "chf": (W - dp.V).tolist(),
            "pct": (100 * (W - dp.V) / np.where(dp.V > 0, dp.V, 1.0)).tolist(),
        }
    # frequency x horizon at a given level
    pc_freq = np.zeros((len(LAMBDA_GRID), H_MAX + 1))
    gap_freq = np.zeros_like(pc_freq)
    for i, lam in enumerate(LAMBDA_GRID):
        inp_l = ModelInputs(inp.base_premium, float(lam), inp.severity, inp.discount_rate)
        d = solve_finite(scale, inp_l, H_MAX)
        pc_freq[i] = per_claim_regret(inp.severity, np.full(H_MAX + 1, b1[level - 1]), d.thresholds[:, level - 1])
        gap_freq[i] = b1[level - 1] - d.thresholds[:, level - 1]
    return {
        "levels": _levels_display(scale),
        "horizons": list(range(H_MAX + 1)),
        "per_claim_B1": pc_b1.tolist(),
        "per_claim_B2": pc_b2.tolist(),
        "per_claim_B3": pc_b3.tolist(),
        "gap_B1_minus_opt": (b1[None, :] - dp.thresholds).tolist(),
        "ex_ante": ex,
        "lambda_grid": LAMBDA_GRID.tolist(),
        "level_for_frequency_map": scale.to_display(level),
        "per_claim_B1_by_frequency": pc_freq.tolist(),
        "gap_B1_by_frequency": gap_freq.tolist(),
    }


def sensitivity(scales: dict[str, Scale], inp: ModelInputs, level: int, H: int, est: dict[str, Any]) -> dict[str, Any]:
    """Tornado data for Hector's threshold, elasticities and under-reporting curve."""
    allianz = scales["allianz_t"]

    def thr(i: ModelInputs, sc: Scale = allianz, lvl: int = level, h: int = H) -> float:
        return solve_finite(sc, i, h).threshold(lvl, h)

    base = thr(inp)
    lam, sev, r, B = inp.claim_frequency, inp.severity, inp.discount_rate, inp.base_premium
    mk = lambda **kw: ModelInputs(kw.get("B", B), kw.get("lam", lam), kw.get("sev", sev), kw.get("r", r))  # noqa: E731
    nb = est["frequency"]["negative_binomial_intercept"]
    alpha = nb["alpha"]
    shape = 1.0 / alpha  # Gamma heterogeneity: Lambda ~ Gamma(shape, scale = lam*alpha)
    from scipy import stats

    q10, q90 = (float(stats.gamma.ppf(p, shape, scale=lam / shape)) for p in (0.10, 0.90))
    posterior_after_claim = (shape + 1.0) / (shape / lam + 1.0)
    bars = [
        ("Claim frequency x0.5 / x2 (under-reporting)", thr(mk(lam=0.5 * lam)), thr(mk(lam=2 * lam))),
        ("Frequency: 95 % CI of lambda_hat", thr(mk(lam=est["frequency"]["baseline"]["ci_low"])), thr(mk(lam=est["frequency"]["baseline"]["ci_high"]))),
        ("Driver heterogeneity: Gamma 10th / 90th pct of lambda (NB)", thr(mk(lam=q10)), thr(mk(lam=q90))),
        ("Discount rate 0 % / 5 %", thr(mk(r=0.0)), thr(mk(r=0.05))),
        ("Horizon 5 / 20 years", thr(inp, h=5), thr(inp, h=20)),
        ("Claim size: repair-cost multiplier x0.5 / x2", thr(mk(sev=sev.scaled(0.5))), thr(mk(sev=sev.scaled(2.0)))),
        (
            f"EUR/CHF rate of {est['eur_chf']['year']} / of 2005 (data year unknown)",
            base,
            thr(mk(sev=sev.scaled(est["eur_chf"].get("rate_2005", est["eur_chf"]["rate"]) / est["eur_chf"]["rate"]))),
        ),
        ("Claim-size dispersion sigma x0.75 / x1.25", thr(mk(sev=LognormalSeverity(sev.mu, 0.75 * sev.sigma))), thr(mk(sev=LognormalSeverity(sev.mu, 1.25 * sev.sigma)))),
    ]
    if "mobiliar" in scales:
        mob = scales["mobiliar"]
        lvl_m = _equivalent_level(mob, allianz.percentages[level - 1])
        bars.append(("Scale: Mobiliar at the level with the closest % (vs Allianz)", thr(inp, sc=mob, lvl=lvl_m), base))
    ext = solve_extended(allianz, inp, H, n_sub=12)
    bars.append(("Several claims per year (extended model, first claim in month 1 / 12)", float(ext.first_claim_thr[H, 0, level - 1]), float(ext.first_claim_thr[H, 11, level - 1])))

    # elasticities by finite differences (+/- 10 %)
    eps = 0.10
    el_lam = (np.log(thr(mk(lam=lam * (1 + eps)))) - np.log(thr(mk(lam=lam * (1 - eps))))) / (np.log(1 + eps) - np.log(1 - eps))
    el_mean = (np.log(thr(mk(sev=sev.scaled(1 + eps)))) - np.log(thr(mk(sev=sev.scaled(1 - eps))))) / (np.log(1 + eps) - np.log(1 - eps))
    el_sig = (
        np.log(thr(mk(sev=LognormalSeverity(sev.mu, sev.sigma * (1 + eps))))) - np.log(thr(mk(sev=LognormalSeverity(sev.mu, sev.sigma * (1 - eps)))))
    ) / (np.log(1 + eps) - np.log(1 - eps))

    curve = {}
    for lvl in (1, 5, 9, 13):
        curve[str(lvl)] = [thr(mk(lam=lam * m), lvl=lvl) for m in MULTIPLIER_GRID]
    return {
        "base": base,
        "bars": [{"label": a, "low": lo, "high": hi} for a, lo, hi in bars],
        "elasticity_frequency": float(el_lam),
        "elasticity_mean_severity": float(el_mean),
        "elasticity_sigma": float(el_sig),
        "multiplier_grid": MULTIPLIER_GRID.tolist(),
        "multiplier_curve": curve,
        "heterogeneity": {"alpha": alpha, "lambda_q10": q10, "lambda_q90": q90, "posterior_after_one_claim": posterior_after_claim, "threshold_posterior": thr(mk(lam=posterior_after_claim))},
    }


def protection_analysis(scale: Scale, inp: ModelInputs, H: int, price: ProtectionPrice) -> dict[str, Any]:
    """Value of bonus protection by level vs its price."""
    pv = protection_value(scale, inp, H, price)
    return {
        "levels": _levels_display(scale),
        "horizon": H,
        "price_fixed_chf": price.fixed_chf,
        "price_pct": price.pct_of_premium,
        "gross_value": pv.gross_value.tolist(),
        "equivalent_annual": pv.equivalent_annual.tolist(),
        "price_pv": pv.price_pv.tolist(),
        "net_value": pv.net_value.tolist(),
        "annuity_factor": pv.annuity_factor,
        "worth_buying_levels": [scale.to_display(l + 1) for l in np.flatnonzero(pv.net_value > 0)],
    }


def stationary_analysis(scale: Scale, inp: ModelInputs) -> dict[str, Any]:
    """Long-run level distribution and average premium under each strategy."""
    inf = solve_infinite(scale, inp)
    pols = {
        "optimal": inf.thresholds,
        "B1": bm.insurer_rule_thresholds(scale, inp.base_premium),
        "B2": bm.myopic_thresholds(scale, inp.base_premium),
        "B3": bm.always_report_thresholds(scale),
    }
    out: dict[str, Any] = {"levels": _levels_display(scale)}
    for name, pol in pols.items():
        st = stationary_distribution(scale, inp, pol)
        out[name] = {
            "dist": st.dist_eigen.tolist(),
            "max_abs_diff_power_iteration": float(np.max(np.abs(st.dist_eigen - st.dist_power))),
            "power_iterations": st.power_iterations,
            "eigenvalue": st.eigenvalue,
            "avg_premium": st.avg_premium,
            "avg_total_cost": st.avg_total_cost,
        }
    return out


# ---------------------------------------------------------------------------
# Validation items
# ---------------------------------------------------------------------------
def v1(scale: Scale, s: dict[str, Any]) -> dict[str, Any]:
    """Hand calculation, one remaining future year."""
    inp = ModelInputs(2000.0, 0.07, LognormalSeverity(7.0, 1.0), 0.02)
    dp = solve_finite(scale, inp, 1)
    exp = s["validation"]["v1_expected"]
    got5, got1 = round(dp.threshold(5, 1), 2), round(dp.threshold(1, 1), 2)
    return {"level_5": got5, "level_1": got1, "expected_level_5": exp["level_5"], "expected_level_1": exp["level_1"], "pass": got5 == exp["level_5"] and got1 == exp["level_1"]}


def v2(scale: Scale, s: dict[str, Any]) -> list[dict[str, Any]]:
    """Brute-force enumeration for each configured start level (+ a K = 3 case)."""
    cfg = s["validation"]["brute_force"]
    out = []
    sev2 = DiscreteSeverity(tuple(cfg["severity_values_chf"]), tuple(cfg["severity_probs"]))
    for lvl in cfg["start_levels"]:
        inp = ModelInputs(2000.0, cfg["claim_frequency"], sev2, 0.02)
        r = brute_force_check(scale, inp, lvl, cfg["horizon_years"])
        out.append({"K": 2, "H": cfg["horizon_years"], "start_level": lvl, **r.__dict__})
    sev3 = DiscreteSeverity((200.0, 900.0, 5000.0), (0.5, 0.3, 0.2))
    r = brute_force_check(scale, ModelInputs(2000.0, cfg["claim_frequency"], sev3, 0.02), 5, 2)
    out.append({"K": 3, "H": 2, "start_level": 5, **r.__dict__})
    return out


def v3(scale: Scale, inp: ModelInputs, s: dict[str, Any]) -> dict[str, Any]:
    """Monte Carlo under the optimal rule and the benchmarks (common random numbers)."""
    cfg = s["validation"]["monte_carlo"]
    H, lvl, n, seed = cfg["horizon_years"], cfg["start_level"], cfg["n_histories"], cfg["seed"]
    dp = solve_finite(scale, inp, H)
    rules = bm.all_rule_thresholds(scale, inp.base_premium, H, inp.discount_rate)
    out: dict[str, Any] = {"n": n, "seed": seed, "horizon": H, "start_level": lvl, "policies": {}}
    for name, pol in [("optimal", dp.thresholds), ("B1", rules["B1"]), ("B2", rules["B2"]), ("B3", rules["B3"])]:
        sim = simulate_policy(scale, inp, pol, lvl, H, n, seed)
        analytic = float(evaluate_policy(scale, inp, pol, H)[H][lvl - 1])
        out["policies"][name] = {**sim.__dict__, "analytic": analytic, "analytic_in_ci": sim.ci_low <= analytic <= sim.ci_high}
    means = {k: v["mean"] for k, v in out["policies"].items()}
    out["optimal_is_lowest_simulated"] = min(means, key=means.get) == "optimal"
    # Poisson world (several claims per year): baseline rule vs extended-optimal rule
    ext = solve_extended(scale, inp, H, n_sub=s["defaults"]["sub_periods"])
    pw_base = simulate_policy(scale, inp, dp.thresholds, lvl, H, n, seed + 1, world="poisson")
    pw_ext = simulate_extended_policy(scale, inp, ext.thr_by_k, lvl, H, n, seed + 1)
    out["poisson_world"] = {"baseline_rule": pw_base.__dict__, "extended_rule": pw_ext.__dict__, "extended_model_value": float(ext.V[H][lvl - 1])}
    return out


def v4(scale: Scale, inp: ModelInputs) -> dict[str, Any]:
    """Structural properties, including the documented long-horizon wiggles."""
    chk = structural_checks(scale, inp, H_MAX)
    dp = solve_finite(scale, inp, 80)
    d = np.diff(dp.thresholds, axis=0)
    neg = np.argwhere(d < -1e-9)
    first_neg_h = int(neg[:, 0].min() + 1) if len(neg) else None
    rel = np.where(d < 0, -d / np.maximum(dp.thresholds[1:], 1.0), 0.0)
    return {
        **chk,
        "first_horizon_with_decrease": first_neg_h,
        "largest_decrease_chf": float(-d.min()) if d.min() < 0 else 0.0,
        "largest_relative_decrease": float(rel.max()),
        "monotone_up_to_15_years": bool(np.all(np.diff(dp.thresholds[:16], axis=0) >= -1e-9)),
        "dp_lambda0_monotone": bool(np.all(np.diff(solve_finite(scale, ModelInputs(inp.base_premium, 0.0, inp.severity, inp.discount_rate), 80).thresholds, axis=0) >= -1e-9)),
    }


def v6(scale: Scale, inp: ModelInputs, H: int, est: dict[str, Any]) -> dict[str, Any]:
    """Key assumption: at most one claim per year vs the extended model."""
    out: dict[str, Any] = {"p_two_given_one": {}, "thresholds": {}}
    for mult in (1.0, 3.0):
        lam = inp.claim_frequency * mult
        i2 = ModelInputs(inp.base_premium, lam, inp.severity, inp.discount_rate)
        base = solve_finite(scale, i2, H).thresholds[H]
        ext = solve_extended(scale, i2, H, n_sub=12)
        out["p_two_given_one"][f"x{mult:g}"] = prob_two_or_more_given_one(lam)
        out["thresholds"][f"x{mult:g}"] = {
            "lambda": lam,
            "baseline": base.tolist(),
            "extended_month1": ext.first_claim_thr[H, 0].tolist(),
            "extended_month12": ext.first_claim_thr[H, 11].tolist(),
            "extended_second_claim_month6": ext.thr_by_k[H, 5, :, 1].tolist(),
            "max_abs_diff_first_claim": float(np.max(np.abs(ext.first_claim_thr[H, 0] - base))),
            "max_rel_diff_first_claim": float(np.max(np.abs(ext.first_claim_thr[H, 0] - base) / np.maximum(base, 1.0))),
        }
    return out


def nb_claim_probability(lam: float, alpha: float) -> float:
    """P(N >= 1) when N is negative binomial (NB2) with mean lam and dispersion alpha.

    P(N = 0) = (1 + alpha*lam)^(-1/alpha), so q_NB = 1 - (1 + alpha*lam)^(-1/alpha).
    """
    return float(1.0 - (1.0 + alpha * lam) ** (-1.0 / alpha))


def v6_negative_binomial(scale: Scale, inp: ModelInputs, H: int, level: int, alpha: float) -> dict[str, Any]:
    """Solve the DP with the NB probability of a claim year instead of the Poisson one.

    The baseline DP only uses q = P(at least one claim in a year). Under the
    negative binomial fitted on the portfolio (same mean, extra dispersion)
    q is lower: claims concentrate on fewer drivers. We feed the DP the
    equivalent Poisson rate lambda' = -ln(1 - q_NB), which gives the same q.
    """
    q_nb = nb_claim_probability(inp.claim_frequency, alpha)
    lam_eq = float(-np.log1p(-q_nb))
    i_nb = ModelInputs(inp.base_premium, lam_eq, inp.severity, inp.discount_rate)
    thr_p = solve_finite(scale, inp, H).thresholds[H]
    thr_nb = solve_finite(scale, i_nb, H).thresholds[H]
    return {
        "alpha": alpha,
        "q_poisson": inp.q,
        "q_negative_binomial": q_nb,
        "equivalent_lambda": lam_eq,
        "threshold_level_poisson": float(thr_p[level - 1]),
        "threshold_level_nb": float(thr_nb[level - 1]),
        "max_abs_diff_all_levels": float(np.max(np.abs(thr_nb - thr_p))),
    }


def numerical_crosschecks(scale: Scale, inp: ModelInputs, H: int, seed: int) -> dict[str, float]:
    """Cross-checks quoted in the validation report (computed, not typed)."""
    dp = solve_finite(scale, inp, H)
    W = evaluate_policy(scale, inp, dp.thresholds, H)
    sev = inp.severity
    rng = np.random.default_rng(seed)
    x = sev.sample(rng, 2_000_000)
    rel = []
    for a, b in [(100.0, 1500.0), (0.0, 800.0), (745.1, 1176.5)]:
        mc = float(np.minimum(x + a, b).mean())
        rel.append(abs(float(sev.expected_min(a, b)) - mc) / mc)
    return {
        "matrix_vs_bellman_max_abs_diff": float(np.max(np.abs(W - dp.V))),
        "lognormal_closed_form_max_rel_error_vs_mc": float(max(rel)),
        "lognormal_mc_draws": 2_000_000,
        "top_capped_from_level": scale.to_display(max(scale.n_levels - scale.levels_up_per_claim + 1, 1)),
    }


def v8(scale: Scale) -> list[dict[str, str]]:
    """Run invalid inputs through the app's validator and record the messages."""
    cases = [
        ("Level outside the scale (19)", dict(level_display=19)),
        ("Level outside the scale (0)", dict(level_display=0)),
        ("Negative claim amount", dict(claim=-500)),
        ("Horizon <= 0", dict(horizon=0)),
        ("Discount rate <= -100 %", dict(discount_rate_pct=-100)),
        ("Non-numeric base premium", dict(base_premium="abc")),
        ("Non-numeric level", dict(level_display="five")),
        ("Negative frequency", dict(frequency=-0.1)),
        ("Empty claim field", dict(claim=None)),
        ("Infinite base premium", dict(base_premium=float("inf"))),
    ]
    good = dict(level_display=5, base_premium=2000, claim=1800, horizon=10, discount_rate_pct=2, frequency=0.07)
    out = []
    for label, override in cases:
        clean, errs = validate_inputs(scale, **{**good, **override})
        out.append({"case": label, "accepted": clean is not None, "message": " | ".join(errs)})
    bad_yaml = "id: x\nname: x\ninsurer: x\nstatus: verified\npercentages: [100, -5]\nlevels_up_per_claim: 1\nlevels_down_per_claim_free_year: 1"
    try:
        load_scale_text(bad_yaml)
        out.append({"case": "Custom YAML with a negative percentage", "accepted": True, "message": ""})
    except ScaleError as exc:
        out.append({"case": "Custom YAML with a negative percentage", "accepted": False, "message": str(exc)})
    clean, errs = validate_inputs(scale, **good)
    out.append({"case": "Valid inputs (control)", "accepted": clean is not None, "message": " | ".join(errs)})
    return out


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------
def run_analysis() -> dict[str, Any]:
    """Compute everything, draw the figures, write the generated reports."""
    s = load_settings()
    est = load_estimates()
    scales = load_all_scales(usable_only=True)
    allianz = scales["allianz_t"]
    d = s["defaults"]
    lea = s["hector"]
    lam = baseline_frequency(est)
    sev = baseline_severity(est, d["repair_cost_multiplier"])
    inp = ModelInputs(float(lea["base_premium_chf"]), lam * d["frequency_multiplier"], sev, float(d["discount_rate"]))
    H, lvl = int(lea["horizon_years"]), int(lea["level"])
    price = ProtectionPrice(fixed_chf=float(d["protection_price_chf"]), pct_of_premium=float(d["protection_price_pct"]))

    res: dict[str, Any] = {"inputs": {"base_premium": inp.base_premium, "lambda": inp.claim_frequency, "mu_chf": sev.mu, "sigma": sev.sigma, "discount_rate": inp.discount_rate, "horizon": H, "level": lvl, "claim": lea["claim_chf"]}}
    res["hector"] = example_case(allianz, inp, lvl, float(lea["claim_chf"]), H)
    # Mobiliar comparison for Hector: level with the closest premium percentage
    if "mobiliar" in scales:
        mob = scales["mobiliar"]
        lvl_m = _equivalent_level(mob, allianz.percentages[lvl - 1])
        res["hector_mobiliar"] = example_case(mob, inp, lvl_m, float(lea["claim_chf"]), H)
    res["thresholds"] = {sid: thresholds_by_level(sc, inp, H) for sid, sc in scales.items() if sc.n_levels > 1}
    res["threshold_vs_horizon"] = threshold_vs_horizon(allianz, inp, HIGHLIGHT_LEVELS)
    res["decomposition"] = {sid: decomposition(sc, inp, H) for sid, sc in scales.items() if sc.n_levels > 1}
    res["decomposition_short"] = decomposition(allianz, inp, 3)
    res["regret"] = regret_maps(allianz, inp, lvl)
    if "mobiliar" in scales:
        res["regret_mobiliar"] = regret_maps(scales["mobiliar"], inp, _equivalent_level(scales["mobiliar"], allianz.percentages[lvl - 1]))
    res["sensitivity"] = sensitivity(scales, inp, lvl, H, est)
    res["protection"] = {sid: protection_analysis(sc, inp, H, price) for sid, sc in scales.items() if sc.protection_available}
    res["stationary"] = stationary_analysis(allianz, inp)
    res["system_z"] = {"threshold": float(solve_finite(scales["system_z"], inp, H).threshold(1, H))} if "system_z" in scales else {}
    res["validation"] = {
        "V1": v1(allianz, s),
        "V2": v2(allianz, s),
        "V3": v3(allianz, inp, s),
        "V4": v4(allianz, inp),
        "V6": v6(allianz, inp, H, est),
        "V8": v8(allianz),
        "V6_negative_binomial": v6_negative_binomial(allianz, inp, H, lvl, est["frequency"]["negative_binomial_intercept"]["alpha"]),
        "crosschecks": numerical_crosschecks(allianz, inp, H, s["validation"]["monte_carlo"]["seed"]),
    }

    from .figures import analysis_figures
    from .report import write_reports

    analysis_figures(res, est)
    write_reports(res, est, s)
    return res
