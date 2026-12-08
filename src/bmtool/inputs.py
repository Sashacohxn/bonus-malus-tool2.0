"""Validation of user inputs (validation item V8).

The app never passes raw widget values to the model: it calls
``validate_inputs``, which returns either clean values or a list of clear,
human-readable error messages. Nothing here raises on bad input.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

from .scales import Scale, ScaleError

#: Plausibility limits (documented in the app's help texts).
MAX_HORIZON_YEARS = 80
MAX_BASE_PREMIUM = 100_000.0
MAX_CLAIM = 10_000_000.0
MAX_FREQUENCY = 5.0
MAX_DISCOUNT_RATE_PCT = 50.0


@dataclass(frozen=True)
class CleanInputs:
    """Validated inputs, in model units."""

    level: int  # internal level 1..L
    base_premium: float  # CHF/year
    claim: float  # CHF
    horizon: int  # future policy years after the claim year
    discount_rate: float  # decimal
    frequency: float  # claims/year (after multiplier)


def _number(value: Any, name: str, errors: list[str]) -> float | None:
    """Parse a finite number or record an error."""
    if isinstance(value, bool) or value is None:
        errors.append(f"{name}: please enter a number.")
        return None
    try:
        x = float(str(value).replace("'", "").replace(",", "").strip()) if isinstance(value, str) else float(value)
    except (TypeError, ValueError):
        errors.append(f"{name}: '{value}' is not a number.")
        return None
    if not math.isfinite(x):
        errors.append(f"{name}: the value must be finite.")
        return None
    return x


def validate_inputs(
    scale: Scale,
    level_display: Any,
    base_premium: Any,
    claim: Any,
    horizon: Any,
    discount_rate_pct: Any,
    frequency: Any,
    frequency_multiplier: Any = 1.0,
) -> tuple[CleanInputs | None, list[str]]:
    """Check every input and return (clean inputs or None, list of error messages).

    level_display is the insurer's own level number (e.g. 0..24 at Mobiliar).
    """
    errors: list[str] = []
    if not scale.usable:
        errors.append(f"The scale '{scale.name}' has no verified numbers yet and cannot be used.")
        return None, errors

    level: int | None = None
    lv = _number(level_display, "Current level", errors)
    if lv is not None:
        try:
            level = scale.from_display(int(lv) if float(lv).is_integer() else lv)
        except ScaleError as exc:
            errors.append(f"Current level: {exc}")

    b = _number(base_premium, "Base premium (CHF/year)", errors)
    if b is not None and not 0 < b <= MAX_BASE_PREMIUM:
        errors.append(f"Base premium (CHF/year): must be > 0 and at most {MAX_BASE_PREMIUM:,.0f}.")
    x = _number(claim, "Claim amount (CHF)", errors)
    if x is not None and x < 0:
        errors.append("Claim amount (CHF): must be >= 0 (a negative amount is not a claim).")
    elif x is not None and x > MAX_CLAIM:
        errors.append(f"Claim amount (CHF): at most {MAX_CLAIM:,.0f}; very large claims are outside the tool's scope.")
    h = _number(horizon, "Horizon (years)", errors)
    if h is not None and (not float(h).is_integer() or not 1 <= h <= MAX_HORIZON_YEARS):
        errors.append(f"Horizon (years): must be a whole number between 1 and {MAX_HORIZON_YEARS}.")
    r = _number(discount_rate_pct, "Discount rate (%)", errors)
    if r is not None and not -100 < r <= MAX_DISCOUNT_RATE_PCT:
        errors.append(f"Discount rate (%): must be greater than -100 % and at most {MAX_DISCOUNT_RATE_PCT:g} %.")
    f = _number(frequency, "Claim frequency (claims/year)", errors)
    if f is not None and not 0 <= f <= MAX_FREQUENCY:
        errors.append(f"Claim frequency: must be between 0 and {MAX_FREQUENCY:g} claims per year.")
    m = _number(frequency_multiplier, "Frequency multiplier", errors)
    if m is not None and not 0 < m <= 10:
        errors.append("Frequency multiplier: must be > 0 and at most 10.")
    elif f is not None and m is not None and 0 <= f <= MAX_FREQUENCY and f * m > MAX_FREQUENCY:
        errors.append(f"Claim frequency x multiplier = {f * m:.2f}: must be at most {MAX_FREQUENCY:g} claims per year.")

    if errors:
        return None, errors
    assert level is not None and b is not None and x is not None and h is not None
    assert r is not None and f is not None and m is not None
    return CleanInputs(level, b, x, int(h), r / 100.0, f * m), []
