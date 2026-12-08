"""V5: estimation checks on synthetic data (fast) and on the real estimates (if built)."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from bmtool.estimation import (
    fit_poisson_glm,
    frequency_mle,
    lognormal_mle,
    negative_binomial_intercept,
    poisson_deviance,
)

EST = Path(__file__).resolve().parents[1] / "data" / "processed" / "estimates.json"


@pytest.fixture(scope="module")
def synthetic():
    rng = np.random.default_rng(42)
    n = 50_000
    e = rng.uniform(0.1, 1.0, n)
    y = rng.poisson(0.08 * e)
    return pd.DataFrame({"ClaimNb": y, "Exposure": e, "logExposure": np.log(e)})


def test_closed_form_mle_and_standard_error(synthetic):
    r = frequency_mle(synthetic["ClaimNb"], synthetic["Exposure"])
    assert r.lambda_hat == pytest.approx(synthetic["ClaimNb"].sum() / synthetic["Exposure"].sum())
    assert r.se == pytest.approx(np.sqrt(r.lambda_hat / synthetic["Exposure"].sum()))
    assert r.ci_low < 0.08 < r.ci_high


def test_intercept_only_glm_equals_closed_form(synthetic):
    fit = fit_poisson_glm(synthetic, "ClaimNb ~ 1")
    closed = frequency_mle(synthetic["ClaimNb"], synthetic["Exposure"]).lambda_hat
    assert np.exp(fit.coef["Intercept"]) == pytest.approx(closed, rel=1e-10)


def test_lognormal_mle_recovers_parameters():
    x = np.random.default_rng(1).lognormal(7.0, 1.2, 200_000)
    f = lognormal_mle(x)
    assert f.mu == pytest.approx(7.0, abs=0.01) and f.sigma == pytest.approx(1.2, abs=0.01)


def test_negative_binomial_detects_heterogeneity():
    rng = np.random.default_rng(3)
    n, alpha, lam = 100_000, 1.5, 0.1
    e = np.ones(n)
    rates = rng.gamma(1 / alpha, lam * alpha, n)
    y = rng.poisson(rates)
    nb = negative_binomial_intercept(y, e)
    assert nb["alpha"] == pytest.approx(alpha, rel=0.15)
    assert nb["lr_statistic"] > 10


def test_poisson_deviance_zero_at_perfect_fit():
    y = np.array([0, 1, 2, 0])
    assert poisson_deviance(y, np.where(y > 0, y, 1e-12)) == pytest.approx(0.0, abs=1e-9)


@pytest.mark.skipif(not EST.exists(), reason="run `make estimate` first")
def test_real_estimates_consistency():
    est = json.loads(EST.read_text())
    ic = est["frequency"]["intercept_check"]
    assert ic["abs_diff"] < 1e-10
    assert 0.06 < est["frequency"]["baseline"]["lambda_hat"] < 0.09
    assert est["frequency"]["out_of_sample"]["deviance_test_glm_per_policy"] < est["frequency"]["out_of_sample"]["deviance_test_null_per_policy"]
