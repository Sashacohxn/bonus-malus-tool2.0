"""Reproduce every figure, table and number of the project.

Usage (from the repository root)::

    python -m bmtool.pipeline data       # download + clean (data/raw, data/processed)
    python -m bmtool.pipeline estimate   # frequency & severity MLE -> estimates.json
    python -m bmtool.pipeline analysis   # DP analyses, validation, figures, reports
    python -m bmtool.pipeline all        # the three steps in order

Outputs: data/processed/*.json|csv, figures/*.png, docs/validation_report.md,
docs/benchmark_comparison.md and the auto-generated sections of
docs/data_sources.md.
"""

from __future__ import annotations

import argparse
import datetime as _dt
import json
import time
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from . import PROCESSED_DIR, RAW_DIR
from . import data_io, estimation as est
from .config import ESTIMATES_FILE, RESULTS_FILE, load_settings


def _jsonable(obj: Any) -> Any:
    """Convert numpy / pandas objects to JSON-serialisable Python types."""
    if isinstance(obj, dict):
        return {str(k): _jsonable(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_jsonable(v) for v in obj]
    if isinstance(obj, np.ndarray):
        return _jsonable(obj.tolist())
    if isinstance(obj, (np.floating,)):
        return float(obj)
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.bool_,)):
        return bool(obj)
    if isinstance(obj, pd.Series):
        return _jsonable(obj.to_dict())
    if isinstance(obj, pd.DataFrame):
        return _jsonable(obj.to_dict(orient="records"))
    if isinstance(obj, float) and not np.isfinite(obj):
        return None
    return obj


def write_json(obj: Any, path: Path) -> None:
    """Write an object as indented JSON."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(_jsonable(obj), indent=2) + "\n", encoding="utf-8")


# ---------------------------------------------------------------------------
# Step 1: data
# ---------------------------------------------------------------------------
def step_data() -> dict[str, Any]:
    """Download (if needed), verify checksums and build the processed tables."""
    if not (RAW_DIR / data_io.FREQ_FILE).exists() or not (RAW_DIR / data_io.SEV_FILE).exists():
        data_io.download_raw()
    checks = data_io.verify_checksums()
    if not all(checks.values()):
        raise RuntimeError(f"Checksum mismatch for raw data: {checks}")
    data_io.download_snb()
    out = data_io.build_processed()
    print(f"[data] checksums OK; {out['n_freq']:,} policies and {out['n_sev']:,} claims after cleaning")
    return out


# ---------------------------------------------------------------------------
# Step 2: estimation
# ---------------------------------------------------------------------------

#: Profile used for the end-to-end trace (brief Section 5.5). [ASSUMPTION]
TRACE_PROFILE: dict[str, Any] = {
    "DrivAgeBand": "41-50",
    "VehAgeBand": "4-7",
    "VehPowerGroup": "6",
    "VehGas": "Regular",
    "density_range": (200, 1000),  # inhabitants per km^2 (a suburban municipality)
}
#: Density used for the GLM prediction in the trace (one of the app's options).
TRACE_APP_DENSITY: int = 300


def frequency_variants(freq_raw: pd.DataFrame, sev_raw: pd.DataFrame, freq_clean: pd.DataFrame) -> pd.DataFrame:
    """Closed-form lambda_hat under alternative treatments of the data issues."""
    rows = []

    def add(name: str, counts: np.ndarray, exposure: np.ndarray, note: str) -> None:
        r = est.frequency_mle(counts, exposure)
        rows.append({"variant": name, **r.as_dict(), "note": note})

    exp_raw = freq_raw["Exposure"].clip(upper=data_io.EXPOSURE_CAP_YEARS).to_numpy()
    add("Baseline (artefact block removed, caps)", freq_clean["ClaimNb"].to_numpy(), freq_clean["Exposure"].to_numpy(), "used in the model")
    add(
        "Raw table (no removal, exposure capped)",
        freq_raw["ClaimNb"].to_numpy(),
        exp_raw,
        "includes the low-IDpol block where every policy has a claim",
    )
    n_sev = sev_raw.groupby("IDpol").size()
    rebuilt = freq_raw["IDpol"].map(n_sev).fillna(0).clip(upper=data_io.CLAIM_COUNT_CAP).to_numpy()
    add("Counts rebuilt from freMTPL2sev (all policies)", rebuilt, exp_raw, "Wuthrich & Merz (2023) treatment")
    return pd.DataFrame(rows)


def end_to_end_trace(freq_clean: pd.DataFrame, glm: est.GLMFit, est_json: dict[str, Any]) -> dict[str, Any]:
    """Trace one result from raw rows to the threshold (brief Section 5.5)."""
    from .config import glm_frequency
    from .model import LognormalSeverity, ModelInputs, solve_finite
    from .scales import load_all_scales

    df = est.add_features(freq_clean)
    lo, hi = TRACE_PROFILE["density_range"]
    mask = (
        (df["DrivAgeBand"] == TRACE_PROFILE["DrivAgeBand"])
        & (df["VehAgeBand"] == TRACE_PROFILE["VehAgeBand"])
        & (df["VehPowerGroup"] == TRACE_PROFILE["VehPowerGroup"])
        & (df["VehGas"] == TRACE_PROFILE["VehGas"])
        & df["Density"].between(lo, hi)
    )
    cell = df.loc[mask]
    mle = est.frequency_mle(cell["ClaimNb"].to_numpy(), cell["Exposure"].to_numpy())
    median_density = float(cell["Density"].median())
    prof = {k: TRACE_PROFILE[k] for k in ("DrivAgeBand", "VehAgeBand", "VehPowerGroup", "VehGas")}
    # The app's density selector offers 30/100/300/1000/...: use 300 so that the
    # GLM frequency and the threshold below can be reproduced in the app.
    lam_glm = glm_frequency(est_json, {**prof, "Density": TRACE_APP_DENSITY})
    raw = est.add_features(data_io.load_raw()[0].assign(VehGas=lambda d: d["VehGas"].astype(str).str.strip("'")))
    raw_mask = (
        (raw["DrivAgeBand"] == TRACE_PROFILE["DrivAgeBand"])
        & (raw["VehAgeBand"] == TRACE_PROFILE["VehAgeBand"])
        & (raw["VehPowerGroup"] == TRACE_PROFILE["VehPowerGroup"])
        & (raw["VehGas"] == TRACE_PROFILE["VehGas"])
        & raw["Density"].between(lo, hi)
    )
    s = load_settings()["hector"]
    scale = load_all_scales()[s["scale"]]
    sev = est_json["severity"]["lognormal_chf"]
    r = load_settings()["defaults"]["discount_rate"]
    thr = {}
    for name, lam in [("portfolio", est_json["frequency"]["baseline"]["lambda_hat"]), ("cell_mle", mle.lambda_hat), ("glm", lam_glm)]:
        dp = solve_finite(scale, ModelInputs(s["base_premium_chf"], lam, LognormalSeverity(sev["mu"], sev["sigma"]), r), s["horizon_years"])
        thr[name] = dp.threshold(s["level"], s["horizon_years"])
    sample_ids = cell["IDpol"].head(5).tolist()
    return {
        "profile": {**prof, "density_range": [lo, hi]},
        "n_rows_raw": int(raw_mask.sum()),
        "claims_raw": int(raw.loc[raw_mask, "ClaimNb"].sum()),
        "n_rows": int(len(cell)),
        "first_IDpol": sample_ids,
        "claims": int(cell["ClaimNb"].sum()),
        "exposure_years": float(cell["Exposure"].sum()),
        "lambda_cell_mle": mle.lambda_hat,
        "lambda_cell_se": mle.se,
        "median_density": median_density,
        "app_density": TRACE_APP_DENSITY,
        "lambda_glm": lam_glm,
        "threshold_hector_portfolio_lambda": thr["portfolio"],
        "threshold_hector_cell_lambda": thr["cell_mle"],
        "threshold_hector_glm_lambda": thr["glm"],
    }


def step_estimate() -> dict[str, Any]:
    """Estimate frequency and severity; write estimates.json and tables."""
    t0 = time.time()
    s = load_settings()
    freq_raw, sev_raw = data_io.load_raw()
    freq = pd.read_parquet(PROCESSED_DIR / "freq_clean.parquet")
    sev = pd.read_parquet(PROCESSED_DIR / "sev_clean.parquet")
    df = est.add_features(freq)

    # --- frequency -----------------------------------------------------
    base = est.frequency_mle(df["ClaimNb"].to_numpy(), df["Exposure"].to_numpy())
    variants = frequency_variants(freq_raw, sev_raw, freq)
    variants.to_csv(PROCESSED_DIR / "frequency_variants.csv", index=False)
    icheck = est.intercept_only_check(df)
    glm = est.fit_poisson_glm(df)
    glm_bm = est.fit_poisson_glm(df, est.GLM_FORMULA_BM)
    nb0 = est.negative_binomial_intercept(df["ClaimNb"].to_numpy(), df["Exposure"].to_numpy())
    nbg = est.negative_binomial_glm(df, glm)
    oos = est.out_of_sample(df, seed=s["validation"]["train_test_seed"], train_share=s["validation"]["train_share"])
    oos["calibration"].to_csv(PROCESSED_DIR / "frequency_calibration.csv", index=False)
    coef_table = pd.DataFrame({"term": glm.coef.index, "coef": glm.coef.values, "se": glm.se.values})
    coef_table["rate_ratio"] = np.exp(coef_table["coef"])
    coef_table.to_csv(PROCESSED_DIR / "glm_coefficients.csv", index=False)
    count_table = df["ClaimNb"].value_counts().sort_index()
    empirical_by_band = (
        df.groupby("DrivAgeBand").apply(lambda d: d["ClaimNb"].sum() / d["Exposure"].sum(), include_groups=False).to_dict()
    )

    # --- currency ------------------------------------------------------
    rates = data_io.load_eur_chf_annual()
    eur_chf_year = int(s["currency"]["eur_chf_year"])  # [ASSUMPTION], see settings.yaml
    rate = float(rates.loc[eur_chf_year])
    window = rates.loc[2000:eur_chf_year]

    # --- severity ------------------------------------------------------
    amounts = sev["ClaimAmount"].to_numpy()
    ln_eur = est.lognormal_mle(amounts)
    gam = est.gamma_mle(amounts)
    spikes = est.conventional_amount_spikes(amounts, min_count=50)
    spikes.to_csv(PROCESSED_DIR / "severity_spikes.csv", index=False)
    large = est.large_claim_shares(amounts, (5_000, 10_000, 50_000, 100_000))
    large.to_csv(PROCESSED_DIR / "severity_large_claims.csv", index=False)
    no_spike = amounts[~np.isin(np.round(amounts, 2), spikes["amount"].to_numpy())]
    p99 = float(np.quantile(amounts, 0.99))
    sens_fits = {
        "all_amounts": ln_eur,
        "without_conventional_spikes": est.lognormal_mle(no_spike),
        "below_99th_percentile": est.lognormal_mle(amounts[amounts <= p99]),
    }
    qq = est.qq_points(amounts, ln_eur)
    qq.to_csv(PROCESSED_DIR / "severity_qq.csv", index=False)

    def ln_dict(f: est.LognormalFit, to_chf: bool = False) -> dict[str, float]:
        shift = np.log(rate) if to_chf else 0.0
        return {
            "mu": f.mu + shift,
            "sigma": f.sigma,
            "se_mu": f.se_mu,
            "se_sigma": f.se_sigma,
            "n": f.n,
            "mean": f.mean * (rate if to_chf else 1.0),
            "median": f.median * (rate if to_chf else 1.0),
            "loglik": f.loglik,
        }

    from .model import prob_two_or_more_given_one

    estimates: dict[str, Any] = {
        "generated_on": _dt.date.today().isoformat(),
        "eur_chf": {
            "rate": rate,
            "year": eur_chf_year,
            "source": data_io.SNB_URL,
            "label": "ASSUMPTION (rate) / DATA (SNB series)",
            "note": "Collection year of freMTPL2 is not documented; SNB annual average of the latest complete year.",
            "rate_2005": float(rates.loc[2005]),
            "min_2000_on": float(window.min()),
            "max_2000_on": float(window.max()),
            "year_min": int(window.idxmin()),
            "year_max": int(window.idxmax()),
        },
        "frequency": {
            "baseline": base.as_dict(),
            "variants": variants.to_dict(orient="records"),
            "intercept_check": icheck,
            "claim_count_distribution": {int(k): int(v) for k, v in count_table.items()},
            "empirical_by_driver_age": empirical_by_band,
            "glm": {
                "formula": glm.formula,
                "coef": glm.coef.to_dict(),
                "se": glm.se.to_dict(),
                "pearson_dispersion": glm.pearson_dispersion,
                "deviance": glm.deviance,
                "aic": glm.aic,
                "n": glm.n_obs,
            },
            "glm_with_bonusmalus": {
                "coef_logBonusMalus": float(glm_bm.coef["logBonusMalus"]),
                "se_logBonusMalus": float(glm_bm.se["logBonusMalus"]),
                "aic": glm_bm.aic,
                "aic_baseline": glm.aic,
            },
            "negative_binomial_intercept": nb0,
            "negative_binomial_glm": {k: v for k, v in nbg.items() if k != "params"} | {"aic_poisson": glm.aic},
            "out_of_sample": {k: v for k, v in oos.items() if k not in ("calibration", "fit")},
            "p_two_or_more_given_one": prob_two_or_more_given_one(base.lambda_hat),
            "levels": {
                "DrivAgeBand": est.DRIV_AGE_LABELS,
                "VehAgeBand": est.VEH_AGE_LABELS,
                "VehPowerGroup": ["4", "5", "6", "7", "8", f"{est.VEH_POWER_CAP}+"],
                "VehGas": ["Regular", "Diesel"],
                "reference": {"DrivAgeBand": "41-50", "VehAgeBand": "4-7", "VehPowerGroup": "6", "VehGas": "Regular"},
            },
        },
        "severity": {
            "currency_of_data": "EUR (assumed; the CASdatasets manual states no currency)",
            "lognormal_eur": ln_dict(ln_eur),
            "lognormal_chf": ln_dict(ln_eur, to_chf=True),
            "gamma_eur": gam,
            "loglik_difference_lognormal_minus_gamma": ln_eur.loglik - gam["loglik"],
            "sensitivity_fits_eur": {k: ln_dict(v) for k, v in sens_fits.items()},
            "empirical_mean_eur": float(amounts.mean()),
            "empirical_median_eur": float(np.median(amounts)),
            "p99_eur": p99,
            "n_claims": int(amounts.size),
            "spikes_total_share": float(spikes["share"].sum()),
            "spikes": spikes.to_dict(orient="records"),
            "large_claims": large.to_dict(orient="records"),
        },
    }
    estimates["trace"] = end_to_end_trace(freq, glm, estimates)
    write_json(estimates, ESTIMATES_FILE)

    from .figures import estimation_figures

    estimation_figures(estimates, oos["calibration"], qq, amounts)
    print(f"[estimate] lambda_hat = {base.lambda_hat:.5f}/yr; lognormal(CHF) mu = {estimates['severity']['lognormal_chf']['mu']:.4f}, sigma = {ln_eur.sigma:.4f} ({time.time() - t0:.0f} s)")
    return estimates


# ---------------------------------------------------------------------------
# Step 3: analysis (implemented in analysis.py)
# ---------------------------------------------------------------------------
def step_analysis() -> dict[str, Any]:
    """Run every DP analysis, validation and report; write results.json."""
    from .analysis import run_analysis

    t0 = time.time()
    results = run_analysis()
    write_json(results, RESULTS_FILE)
    print(f"[analysis] done in {time.time() - t0:.0f} s")
    return results


def main(argv: list[str] | None = None) -> None:
    """Command-line entry point."""
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("step", choices=["data", "estimate", "analysis", "all"])
    args = p.parse_args(argv)
    if args.step in ("data", "all"):
        step_data()
    if args.step in ("estimate", "all"):
        step_estimate()
    if args.step in ("analysis", "all"):
        step_analysis()


if __name__ == "__main__":
    main()
