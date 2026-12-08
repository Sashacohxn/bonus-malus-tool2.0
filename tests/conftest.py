"""Shared fixtures for the test-suite (validation items V1-V8)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from bmtool.model import LognormalSeverity, ModelInputs  # noqa: E402
from bmtool.scales import load_all_scales  # noqa: E402


@pytest.fixture(scope="session")
def scales():
    """All scale files, keyed by id."""
    return load_all_scales()


@pytest.fixture(scope="session")
def allianz(scales):
    """Allianz Suisse system T."""
    return scales["allianz_t"]


@pytest.fixture(scope="session")
def typical_inputs():
    """Typical inputs: B = 2000 CHF, lambda = 0.07/yr, lognormal(7, 1), r = 2 %."""
    return ModelInputs(
        base_premium=2000.0,
        claim_frequency=0.07,
        severity=LognormalSeverity(mu=7.0, sigma=1.0),
        discount_rate=0.02,
    )
