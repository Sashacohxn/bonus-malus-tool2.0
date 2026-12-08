r"""Claim frequency and severity estimation by maximum likelihood.

Frequency (priority, TA point P3)
---------------------------------
Policy i is observed for e_i years (exposure) and reports N_i claims, with
N_i ~ Poisson(lambda e_i). The log-likelihood is

    l(lambda) = sum_i [ N_i ln(lambda e_i) - lambda e_i - ln N_i! ]

and l'(lambda) = sum_i N_i / lambda - sum_i e_i = 0 gives the closed form

    lambda_hat = sum_i N_i / sum_i e_i          [claims per year]

with Fisher information I(lambda) = sum_i e_i / lambda, hence the standard
error se = sqrt(lambda_hat / sum_i e_i) and the 95 % Wald interval
lambda_hat +/- 1.96 se.

The Poisson regression (log link, offset ln e_i) generalises this to
lambda_i = exp(x_i' b). With an intercept only, exp(b_0) = lambda_hat exactly
(the GLM score equation for the intercept is the same equation).

Severity
--------
Lognormal: ln X ~ N(mu, sigma^2). The MLE is closed form on log-amounts:
mu_hat = mean(ln x), sigma_hat^2 = mean((ln x - mu_hat)^2) (divide by n).
"""

from __future__ import annotations

import warnings
from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd
import statsmodels.api as sm
import statsmodels.formula.api as smf
from scipy import stats

#: z quantile for 95 % confidence intervals.
Z95: float = float(stats.norm.ppf(0.975))

# Feature engineering (interpretable bands; see docs/methodology.md)
DRIV_AGE_BINS = [18, 21, 26, 31, 41, 51, 61, 71, 200]  # left-closed: [18, 21) = "18-20"
DRIV_AGE_LABELS = ["18-20", "21-25", "26-30", "31-40", "41-50", "51-60", "61-70", "71+"]
VEH_AGE_BINS = [-1, 0, 3, 7, 12, 200]
VEH_AGE_LABELS = ["0", "1-3", "4-7", "8-12", "13+"]
VEH_POWER_CAP = 9  # power categories 4..8 and "9+"

#: Baseline GLM formula (French BonusMalus variable excluded, see brief 5.3).
GLM_FORMULA = (
    "ClaimNb ~ C(DrivAgeBand, Treatment('41-50')) + C(VehAgeBand, Treatment('4-7'))"
    " + C(VehPowerGroup, Treatment('6')) + C(VehGas, Treatment('Regular')) + logDensity"
)
#: Sensitivity formula including the French bonus-malus coefficient.
GLM_FORMULA_BM = GLM_FORMULA + " + logBonusMalus"


# ---------------------------------------------------------------------------
# Closed-form frequency MLE
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class FrequencyMLE:
    """Closed-form Poisson MLE with exposure."""

    lambda_hat: float  # claims per policy-year
    se: float
    ci_low: float
    ci_high: float
    total_claims: int
    total_exposure: float  # policy-years
    n_policies: int

    def as_dict(self) -> dict[str, float]:
        """Plain dict for JSON export."""
        return dict(self.__dict__)


def frequency_mle(counts: np.ndarray, exposure: np.ndarray) -> FrequencyMLE:
    """lambda_hat = sum N / sum e, se = sqrt(lambda_hat / sum e), 95 % Wald CI."""
    counts = np.asarray(counts, dtype=float)
    exposure = np.asarray(exposure, dtype=float)
    if counts.shape != exposure.shape or counts.size == 0:
        raise ValueError("counts and exposure must be non-empty arrays of equal length.")
    if np.any(exposure <= 0) or np.any(counts < 0):
        raise ValueError("Exposure must be > 0 and counts >= 0.")
    n, e = counts.sum(), exposure.sum()
    lam = n / e
    se = np.sqrt(lam / e)
    return FrequencyMLE(
        lambda_hat=float(lam),
        se=float(se),
        ci_low=float(lam - Z95 * se),
        ci_high=float(lam + Z95 * se),
        total_claims=int(round(n)),
        total_exposure=float(e),
        n_policies=int(counts.size),
    )


# ---------------------------------------------------------------------------
# Features and Poisson regression
# ---------------------------------------------------------------------------
def add_features(df: pd.DataFrame) -> pd.DataFrame:
    """Add interpretable rating factors used by the GLM.

    DrivAgeBand  driver age band [years]
    VehAgeBand   vehicle age band [years]
    VehPowerGroup vehicle power category (4..8, '9+') [French fiscal units]
    VehGas       'Regular' or 'Diesel'
    logDensity   ln(inhabitants per km^2 of the driver's municipality)
    logBonusMalus ln(French bonus-malus coefficient), sensitivity only
    """
    out = df.copy()
    out["DrivAgeBand"] = pd.cut(out["DrivAge"], DRIV_AGE_BINS, labels=DRIV_AGE_LABELS, right=False).astype(str)
    out["VehAgeBand"] = pd.cut(out["VehAge"], VEH_AGE_BINS, labels=VEH_AGE_LABELS).astype(str)
    out["VehPowerGroup"] = np.where(
        out["VehPower"] >= VEH_POWER_CAP, f"{VEH_POWER_CAP}+", out["VehPower"].astype(int).astype(str)
    )
    out["VehGas"] = out["VehGas"].astype(str).str.strip("'")
    out["logDensity"] = np.log(out["Density"].clip(lower=1))
    out["logBonusMalus"] = np.log(out["BonusMalus"])
    out["logExposure"] = np.log(out["Exposure"])
    return out


@dataclass
class GLMFit:
    """Fitted Poisson GLM and its main diagnostics."""

    result: Any
    formula: str
    coef: pd.Series
    se: pd.Series
    pearson_dispersion: float
    deviance: float
    aic: float
    n_obs: int


def fit_poisson_glm(df: pd.DataFrame, formula: str = GLM_FORMULA) -> GLMFit:
    """Poisson GLM, log link, offset ln(exposure), fitted by IRLS (= MLE)."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        res = smf.glm(formula, data=df, family=sm.families.Poisson(), offset=df["logExposure"]).fit()
    disp = float(res.pearson_chi2 / res.df_resid)
    return GLMFit(res, formula, res.params, res.bse, disp, float(res.deviance), float(res.aic), int(res.nobs))


def intercept_only_check(df: pd.DataFrame) -> dict[str, float]:
    """Fit ClaimNb ~ 1 with offset and compare exp(b0) with the closed form."""
    fit = fit_poisson_glm(df, "ClaimNb ~ 1")
    closed = frequency_mle(df["ClaimNb"].to_numpy(), df["Exposure"].to_numpy())
    glm_lam = float(np.exp(fit.coef["Intercept"]))
    glm_se = float(glm_lam * fit.se["Intercept"])  # delta method
    return {
        "lambda_closed_form": closed.lambda_hat,
        "lambda_glm": glm_lam,
        "abs_diff": abs(glm_lam - closed.lambda_hat),
        "se_closed_form": closed.se,
        "se_glm_delta_method": glm_se,
        "pearson_dispersion": fit.pearson_dispersion,
    }


def predict_frequency(fit: GLMFit, df: pd.DataFrame) -> np.ndarray:
    """Predicted annual claim frequency lambda_i (exposure set to 1 year)."""
    return np.asarray(fit.result.predict(df, offset=np.zeros(len(df))))


def poisson_deviance(y: np.ndarray, mu: np.ndarray) -> float:
    """Poisson deviance 2 sum [ y ln(y/mu) - (y - mu) ] (0 ln 0 = 0)."""
    y, mu = np.asarray(y, float), np.asarray(mu, float)
    term = np.where(y > 0, y * np.log(np.where(y > 0, y, 1.0) / mu), 0.0)
    return float(2.0 * np.sum(term - (y - mu)))


def out_of_sample(df: pd.DataFrame, seed: int, train_share: float = 0.8, n_bins: int = 10) -> dict[str, Any]:
    """Seeded split by policy, fit on train, evaluate on test.

    Returns train/test Poisson deviance (per policy) for the GLM and the
    intercept-only model, and a calibration table: observed vs predicted
    claim counts by decile of predicted frequency on the test set.
    """
    rng = np.random.default_rng(seed)
    is_train = rng.random(len(df)) < train_share
    train, test = df.loc[is_train], df.loc[~is_train]
    fit = fit_poisson_glm(train)
    lam_train = frequency_mle(train["ClaimNb"].to_numpy(), train["Exposure"].to_numpy()).lambda_hat
    mu_test = predict_frequency(fit, test) * test["Exposure"].to_numpy()
    mu_null = lam_train * test["Exposure"].to_numpy()
    y = test["ClaimNb"].to_numpy()
    lam_pred = predict_frequency(fit, test)
    bins = pd.qcut(lam_pred, n_bins, labels=False, duplicates="drop")
    calib = (
        pd.DataFrame({"bin": bins, "observed": y, "predicted": mu_test, "exposure": test["Exposure"].to_numpy()})
        .groupby("bin")
        .agg(observed=("observed", "sum"), predicted=("predicted", "sum"), exposure=("exposure", "sum"))
        .reset_index()
    )
    calib["obs_freq"] = calib["observed"] / calib["exposure"]
    calib["pred_freq"] = calib["predicted"] / calib["exposure"]
    n_test = len(test)
    return {
        "n_train": int(is_train.sum()),
        "n_test": int(n_test),
        "deviance_test_glm_per_policy": poisson_deviance(y, mu_test) / n_test,
        "deviance_test_null_per_policy": poisson_deviance(y, mu_null) / n_test,
        "total_observed_test": int(y.sum()),
        "total_predicted_test": float(mu_test.sum()),
        "calibration": calib,
        "fit": fit,
    }


def _nb2_loglik(counts: np.ndarray, mu: np.ndarray, alpha: float) -> float:
    """NB2 log-likelihood: mean mu, variance mu + alpha mu^2 (alpha > 0).

    P(N = n) = Gamma(n + 1/a) / (Gamma(1/a) n!) * (1/(1 + a mu))^(1/a) * (a mu/(1 + a mu))^n
    """
    from scipy.special import gammaln

    r = 1.0 / alpha
    return float(
        np.sum(
            gammaln(counts + r)
            - gammaln(r)
            - gammaln(counts + 1)
            + r * np.log(r / (r + mu))
            + counts * np.log(mu / (r + mu))
        )
    )


def negative_binomial_intercept(counts: np.ndarray, exposure: np.ndarray) -> dict[str, float]:
    """NB2 model with exposure and intercept only, fitted by MLE.

    N_i ~ NB with mean mu_i = lambda e_i and variance mu_i + alpha mu_i^2
    (a Poisson whose rate is multiplied by a Gamma(1/alpha, alpha) factor:
    unobserved heterogeneity between drivers). The likelihood is maximised
    numerically over (ln lambda, ln alpha); the Poisson model is the limit
    alpha -> 0, tested by a likelihood-ratio statistic.
    """
    from scipy.optimize import minimize

    y = np.asarray(counts, float)
    e = np.asarray(exposure, float)
    lam0 = y.sum() / e.sum()

    def nll(theta: np.ndarray) -> float:
        return -_nb2_loglik(y, np.exp(theta[0]) * e, float(np.exp(theta[1])))

    res = minimize(nll, x0=np.array([np.log(lam0), 0.0]), method="Nelder-Mead", options={"xatol": 1e-8, "fatol": 1e-6, "maxiter": 4000})
    lam, alpha = float(np.exp(res.x[0])), float(np.exp(res.x[1]))
    # Standard error of alpha from a numerical second derivative of the profile.
    h = 1e-3
    f0, fp, fm = nll(res.x), nll(res.x + [0, h]), nll(res.x - [0, h])
    d2 = (fp - 2 * f0 + fm) / h**2  # d2 nll / d(ln alpha)^2
    se_log_alpha = float(1 / np.sqrt(d2)) if d2 > 0 else float("nan")
    pois_ll = float(stats.poisson.logpmf(y, lam0 * e).sum())
    ll = -float(res.fun)
    return {
        "lambda_nb": lam,
        "alpha": alpha,
        "alpha_se": alpha * se_log_alpha,
        "loglik_nb": ll,
        "loglik_poisson": pois_ll,
        "lr_statistic": 2 * (ll - pois_ll),
        "converged": bool(res.success),
    }


def negative_binomial_glm(df: pd.DataFrame, poisson_fit: "GLMFit", formula: str = GLM_FORMULA) -> dict[str, Any]:
    """NB2 regression with the baseline features (MLE, started at the Poisson fit)."""
    y, X = _design(df, formula)
    start = np.append(poisson_fit.coef.reindex(X.columns).to_numpy(), 1.0)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        res = sm.NegativeBinomial(y, X, exposure=df["Exposure"].to_numpy(), loglike_method="nb2").fit(
            start_params=start, disp=0, maxiter=200, method="newton"
        )
    params = pd.Series(np.asarray(res.params), index=list(X.columns) + ["alpha"])
    bse = pd.Series(np.asarray(res.bse), index=params.index)
    return {
        "alpha": float(params["alpha"]),
        "alpha_se": float(bse["alpha"]),
        "loglik": float(res.llf),
        "aic": float(res.aic),
        "params": params,
        "converged": bool(res.mle_retvals.get("converged", False)),
    }


def _design(df: pd.DataFrame, formula: str) -> tuple[np.ndarray, pd.DataFrame]:
    """Design matrix from a formula (via patsy)."""
    import patsy

    y, X = patsy.dmatrices(formula, df, return_type="dataframe")
    return y.iloc[:, 0].to_numpy(), X


# ---------------------------------------------------------------------------
# Severity
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class LognormalFit:
    """Lognormal MLE on amounts (any currency)."""

    mu: float
    sigma: float
    se_mu: float
    se_sigma: float
    n: int
    loglik: float

    @property
    def mean(self) -> float:
        """Implied mean exp(mu + sigma^2/2)."""
        return float(np.exp(self.mu + 0.5 * self.sigma**2))

    @property
    def median(self) -> float:
        """Implied median exp(mu)."""
        return float(np.exp(self.mu))


def lognormal_mle(amounts: np.ndarray) -> LognormalFit:
    """Closed-form lognormal MLE: mu = mean(ln x), sigma^2 = mean((ln x - mu)^2).

    Standard errors from the Fisher information: se(mu) = sigma / sqrt(n),
    se(sigma) = sigma / sqrt(2 n).
    """
    x = np.asarray(amounts, dtype=float)
    if x.size < 2 or np.any(x <= 0):
        raise ValueError("Need at least two strictly positive amounts.")
    lx = np.log(x)
    mu = lx.mean()
    sigma = np.sqrt(np.mean((lx - mu) ** 2))
    n = x.size
    ll = float(stats.lognorm.logpdf(x, s=sigma, scale=np.exp(mu)).sum())
    return LognormalFit(float(mu), float(sigma), float(sigma / np.sqrt(n)), float(sigma / np.sqrt(2 * n)), int(n), ll)


def gamma_mle(amounts: np.ndarray) -> dict[str, float]:
    """Gamma MLE (location fixed at 0) for comparison with the lognormal."""
    x = np.asarray(amounts, dtype=float)
    shape, _, scale = stats.gamma.fit(x, floc=0)
    ll = float(stats.gamma.logpdf(x, shape, loc=0, scale=scale).sum())
    return {"shape": float(shape), "scale": float(scale), "mean": float(shape * scale), "loglik": ll, "aic": 4 - 2 * ll}


def conventional_amount_spikes(amounts: np.ndarray, min_count: int = 50) -> pd.DataFrame:
    """Exact amounts repeated at least ``min_count`` times (IRSA-IDA spikes).

    Returns amount, count and share of all claims, sorted by count.
    """
    s = pd.Series(np.round(np.asarray(amounts, float), 2))
    vc = s.value_counts()
    vc = vc[vc >= min_count]
    out = pd.DataFrame({"amount": vc.index.to_numpy(), "count": vc.to_numpy()})
    out["share"] = out["count"] / len(s)
    return out.reset_index(drop=True)


def large_claim_shares(amounts: np.ndarray, cutoffs: tuple[float, ...]) -> pd.DataFrame:
    """Share of claims (count and amount) above each cutoff."""
    x = np.asarray(amounts, float)
    rows = []
    for c in cutoffs:
        above = x > c
        rows.append(
            {
                "cutoff": c,
                "share_of_claims": float(above.mean()),
                "share_of_total_amount": float(x[above].sum() / x.sum()),
                "n_claims": int(above.sum()),
            }
        )
    return pd.DataFrame(rows)


def qq_points(amounts: np.ndarray, fit: LognormalFit, n_points: int = 200) -> pd.DataFrame:
    """Quantile-quantile points (log scale) of the data vs the fitted lognormal."""
    x = np.sort(np.asarray(amounts, float))
    probs = (np.arange(1, n_points + 1) - 0.5) / n_points
    emp = np.quantile(x, probs)
    theo = stats.lognorm.ppf(probs, s=fit.sigma, scale=np.exp(fit.mu))
    return pd.DataFrame({"prob": probs, "empirical": emp, "theoretical": theo})
