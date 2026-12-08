"""Load global settings (config/settings.yaml) and pipeline estimates.

The app and the pipeline read the same files, so every default shown in the
app is traceable to either a documented assumption (settings.yaml) or an
estimate produced by ``make estimate`` (data/processed/estimates.json).
"""

from __future__ import annotations

import json
from functools import lru_cache
from typing import Any

import numpy as np
import yaml

from . import CONFIG_DIR, PROCESSED_DIR
from .model import LognormalSeverity

ESTIMATES_FILE = PROCESSED_DIR / "estimates.json"
RESULTS_FILE = PROCESSED_DIR / "results.json"


@lru_cache(maxsize=1)
def load_settings() -> dict[str, Any]:
    """Parsed config/settings.yaml."""
    return yaml.safe_load((CONFIG_DIR / "settings.yaml").read_text(encoding="utf-8"))


def load_estimates() -> dict[str, Any]:
    """Estimates written by the pipeline (raises FileNotFoundError if absent)."""
    return json.loads(ESTIMATES_FILE.read_text(encoding="utf-8"))


def load_results() -> dict[str, Any]:
    """Analysis results written by the pipeline (raises FileNotFoundError if absent)."""
    return json.loads(RESULTS_FILE.read_text(encoding="utf-8"))


def baseline_frequency(est: dict[str, Any]) -> float:
    """Estimated claim frequency lambda_hat [claims/year]."""
    return float(est["frequency"]["baseline"]["lambda_hat"])


def baseline_severity(est: dict[str, Any], repair_multiplier: float = 1.0) -> LognormalSeverity:
    """Lognormal severity in CHF, optionally scaled by a repair-cost multiplier."""
    s = est["severity"]["lognormal_chf"]
    return LognormalSeverity(float(s["mu"]), float(s["sigma"])).scaled(repair_multiplier)


def glm_frequency(est: dict[str, Any], profile: dict[str, Any]) -> float:
    """Personalised frequency from the Poisson GLM coefficients.

    profile keys: DrivAgeBand, VehAgeBand, VehPowerGroup, VehGas (strings
    among the levels stored in the estimates) and Density [inhabitants/km^2].
    lambda = exp(b0 + sum of the profile's coefficients + b_density ln(density)).
    """
    coef: dict[str, float] = est["frequency"]["glm"]["coef"]
    eta = coef["Intercept"]
    for var in ("DrivAgeBand", "VehAgeBand", "VehPowerGroup", "VehGas"):
        level = str(profile[var])
        key = next((k for k in coef if k.startswith(f"C({var},") and k.endswith(f"[T.{level}]")), None)
        if key is not None:  # the reference level has no coefficient
            eta += coef[key]
    eta += coef["logDensity"] * float(np.log(max(float(profile["Density"]), 1.0)))
    return float(np.exp(eta))
