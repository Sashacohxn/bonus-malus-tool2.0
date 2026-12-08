"""Load and validate insurer bonus-malus scales from YAML configuration files.

A *scale* describes how an insurer moves a driver between premium levels:

* ``percentages[l-1]`` is the premium of level ``l`` as a percentage of the
  base premium B (the 100 % level). Levels are numbered 1..L, level 1 being
  the best (cheapest) level.
* After a claim-free year the level goes **down** by ``levels_down_per_claim_free_year``
  (floor at level 1): ``d(l) = max(l - down, 1)``.
* Each reported claim moves the level **up** by ``levels_up_per_claim``
  (cap at level L): ``u(l) = min(l + s, L)``.

Scales are configuration-driven: adding an insurer only requires a new YAML
file in ``config/scales/`` following the schema documented in
``config/scales/README.md``. No code change is needed.

Throughout the code, *levels* (1..L) are used in the public API and *indices*
(0..L-1) are used for numpy arrays: ``index = level - 1``.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
import yaml

from . import SCALES_DIR

#: Allowed values of the ``status`` field of a scale file.
VALID_STATUSES = ("verified", "partially_verified", "placeholder", "hypothetical")

#: Statuses for which the scale can be used in computations.
USABLE_STATUSES = ("verified", "partially_verified", "hypothetical")


class ScaleError(ValueError):
    """Raised when a scale configuration is invalid (clear message for users)."""


@dataclass(frozen=True)
class Scale:
    """A bonus-malus scale (immutable).

    Attributes
    ----------
    id : short identifier, e.g. ``"allianz_t"``.
    name : human-readable name.
    insurer : insurer name.
    percentages : premium of each level in % of the base premium; index 0 is level 1.
    levels_up_per_claim : s, levels added per reported claim [levels].
    levels_down_per_claim_free_year : levels removed after a claim-free year [levels].
    reimbursement_deadline_days : contractual deadline to reimburse a claim [days].
    protection_available : whether a bonus protection option exists.
    protection_claims_per_period : number of claims per period covered by the protection.
    status : one of VALID_STATUSES (``placeholder`` scales cannot be used).
    source : dict with url, document, edition, retrieved_on.
    notes : free-text notes (list of strings).
    todo_verify : items that still need to be checked by hand.
    """

    id: str
    name: str
    insurer: str
    percentages: tuple[float, ...]
    levels_up_per_claim: int
    levels_down_per_claim_free_year: int
    reimbursement_deadline_days: int | None
    protection_available: bool
    protection_claims_per_period: int
    status: str
    source: dict[str, Any] = field(default_factory=dict)
    protection: dict[str, Any] = field(default_factory=dict)
    notes: tuple[str, ...] = ()
    todo_verify: tuple[str, ...] = ()
    extra: dict[str, Any] = field(default_factory=dict)
    first_level: int = 1

    # ------------------------------------------------------- display numbering
    def to_display(self, level: int) -> int:
        """Insurer's own level number for internal level 1..L (e.g. 0..24 at Mobiliar)."""
        return int(level) - 1 + self.first_level

    def from_display(self, display_level: int) -> int:
        """Internal level 1..L for the insurer's own level number (validated)."""
        try:
            d = int(display_level)
        except (TypeError, ValueError) as exc:
            raise ScaleError(f"Level must be an integer, got {display_level!r}.") from exc
        if d != display_level or not self.first_level <= d <= self.first_level + self.n_levels - 1:
            raise ScaleError(
                f"Level {display_level!r} is outside the scale '{self.name}' "
                f"(valid levels: {self.first_level} to {self.first_level + self.n_levels - 1})."
            )
        return d - self.first_level + 1

    # ------------------------------------------------------------------ basics
    @property
    def n_levels(self) -> int:
        """Number of levels L."""
        return len(self.percentages)

    @property
    def usable(self) -> bool:
        """True if the scale can be used in computations (not a placeholder)."""
        return self.status in USABLE_STATUSES

    def pct_array(self) -> np.ndarray:
        """Premium percentages as a float array (index 0 = level 1) [%]."""
        return np.asarray(self.percentages, dtype=float)

    def premiums(self, base_premium: float) -> np.ndarray:
        """Annual premium of every level, pi(l) = B * p(l) / 100 [CHF/year]."""
        return base_premium * self.pct_array() / 100.0

    def check_level(self, level: int) -> int:
        """Validate a level (1..L) and return it as an int; raise ScaleError otherwise."""
        try:
            lvl = int(level)
        except (TypeError, ValueError) as exc:  # non-numeric input
            raise ScaleError(f"Level must be an integer, got {level!r}.") from exc
        if lvl != level or not 1 <= lvl <= self.n_levels:
            raise ScaleError(
                f"Level {level!r} is outside the scale '{self.name}' (valid levels: 1 to {self.n_levels})."
            )
        return lvl

    def premium(self, level: int, base_premium: float) -> float:
        """Annual premium at a given level [CHF/year]."""
        lvl = self.check_level(level)
        return float(base_premium * self.percentages[lvl - 1] / 100.0)

    # ------------------------------------------------------------- transitions
    def up(self, level: int, n_claims: int = 1) -> int:
        """Level after ``n_claims`` reported claims in a year: min(l + s*k, L)."""
        lvl = self.check_level(level)
        return min(lvl + self.levels_up_per_claim * n_claims, self.n_levels)

    def down(self, level: int) -> int:
        """Level after a claim-free year: max(l - down, 1)."""
        lvl = self.check_level(level)
        return max(lvl - self.levels_down_per_claim_free_year, 1)

    def up_index(self, n_claims: int = 1) -> np.ndarray:
        """Vector of 0-based indices u(l)-1 for every level (vectorised ``up``)."""
        idx = np.arange(self.n_levels) + self.levels_up_per_claim * n_claims
        return np.minimum(idx, self.n_levels - 1)

    def down_index(self) -> np.ndarray:
        """Vector of 0-based indices d(l)-1 for every level (vectorised ``down``)."""
        idx = np.arange(self.n_levels) - self.levels_down_per_claim_free_year
        return np.maximum(idx, 0)

    def after_claims_index(self, n_claims: int, protection: bool = False) -> np.ndarray:
        """0-based index of the next level after ``n_claims`` reported claims in a year.

        Without protection: f(l, 0) = d(l), f(l, k) = min(l + s*k, L) for k >= 1.
        With protection (covers one claim per period): f(l, 1) = l and
        f(l, k) = min(l + s*(k-1), L) for k >= 2.
        """
        if n_claims == 0:
            return self.down_index()
        effective = n_claims - 1 if protection else n_claims
        idx = np.arange(self.n_levels) + self.levels_up_per_claim * effective
        return np.minimum(idx, self.n_levels - 1)

    def summary(self) -> str:
        """One-line description used in the app."""
        return (
            f"{self.name}: {self.n_levels} levels, {self.percentages[0]:g}%-{self.percentages[-1]:g}% "
            f"of base, +{self.levels_up_per_claim} per claim, -{self.levels_down_per_claim_free_year} per claim-free year"
        )


# ---------------------------------------------------------------------------
# Parsing and validation
# ---------------------------------------------------------------------------
_REQUIRED = (
    "id",
    "name",
    "insurer",
    "status",
    "percentages",
    "levels_up_per_claim",
    "levels_down_per_claim_free_year",
)


def _as_int(value: Any, name: str, minimum: int = 0) -> int:
    """Convert to a non-negative integer or raise a clear ScaleError."""
    if isinstance(value, bool) or value is None:
        raise ScaleError(f"Field '{name}' must be an integer >= {minimum}, got {value!r}.")
    try:
        out = int(value)
    except (TypeError, ValueError) as exc:
        raise ScaleError(f"Field '{name}' must be an integer >= {minimum}, got {value!r}.") from exc
    if out != value or out < minimum:
        raise ScaleError(f"Field '{name}' must be an integer >= {minimum}, got {value!r}.")
    return out


def scale_from_dict(d: dict[str, Any]) -> Scale:
    """Build and validate a Scale from a parsed YAML dictionary.

    Raises
    ------
    ScaleError with an explicit message if a field is missing or invalid.
    """
    if not isinstance(d, dict):
        raise ScaleError("The scale file must contain a YAML mapping (key: value pairs).")
    missing = [k for k in _REQUIRED if k not in d]
    if missing:
        raise ScaleError(f"Missing required field(s): {', '.join(missing)}.")

    status = str(d["status"])
    if status not in VALID_STATUSES:
        raise ScaleError(f"Field 'status' must be one of {VALID_STATUSES}, got {status!r}.")

    pcts_raw = d["percentages"]
    if status == "placeholder":
        # Placeholder scales keep TODO markers instead of numbers; they are
        # loaded for documentation but never used in computations.
        pcts: tuple[float, ...] = ()
    else:
        if not isinstance(pcts_raw, (list, tuple)) or len(pcts_raw) == 0:
            raise ScaleError("Field 'percentages' must be a non-empty list of numbers.")
        try:
            pcts = tuple(float(x) for x in pcts_raw)
        except (TypeError, ValueError) as exc:
            raise ScaleError("Every entry of 'percentages' must be a number (in % of the base premium).") from exc
        if any(not np.isfinite(p) or p <= 0 for p in pcts):
            raise ScaleError("Every premium percentage must be a finite number > 0.")
        if "n_levels" in d and _as_int(d["n_levels"], "n_levels", 1) != len(pcts):
            raise ScaleError(
                f"'n_levels' ({d['n_levels']}) does not match the number of percentages ({len(pcts)})."
            )

    up = _as_int(d["levels_up_per_claim"], "levels_up_per_claim", 0) if status != "placeholder" else 0
    down = (
        _as_int(d["levels_down_per_claim_free_year"], "levels_down_per_claim_free_year", 0)
        if status != "placeholder"
        else 0
    )
    deadline_raw = d.get("reimbursement_deadline_days")
    deadline = None
    if isinstance(deadline_raw, (int, float)) and not isinstance(deadline_raw, bool):
        deadline = _as_int(deadline_raw, "reimbursement_deadline_days", 0)

    prot = d.get("protection") or {}
    if not isinstance(prot, dict):
        raise ScaleError("Field 'protection' must be a mapping.")
    prot_claims = prot.get("claims_covered_per_period", 1)
    if bool(prot.get("available", False)) and prot_claims != 1:
        raise ScaleError(
            "protection.claims_covered_per_period: only protection covering exactly 1 claim per period is modelled."
        )
    prot_claims = int(prot_claims) if isinstance(prot_claims, int) and not isinstance(prot_claims, bool) else 0

    known = set(_REQUIRED) | {
        "n_levels",
        "reimbursement_deadline_days",
        "protection",
        "source",
        "notes",
        "todo_verify",
        "first_level",
    }
    return Scale(
        id=str(d["id"]),
        name=str(d["name"]),
        insurer=str(d["insurer"]),
        percentages=pcts,
        levels_up_per_claim=up,
        levels_down_per_claim_free_year=down,
        reimbursement_deadline_days=deadline,
        protection_available=bool(prot.get("available", False)),
        protection_claims_per_period=prot_claims,
        status=status,
        source=dict(d.get("source") or {}),
        protection=dict(prot),
        notes=tuple(str(n) for n in (d.get("notes") or [])),
        todo_verify=tuple(str(n) for n in (d.get("todo_verify") or [])),
        extra={k: v for k, v in d.items() if k not in known},
        first_level=_as_int(d.get("first_level", 1), "first_level", 0),
    )


def load_scale_text(text: str) -> Scale:
    """Parse a YAML string (e.g. an uploaded custom file) into a validated Scale."""
    try:
        data = yaml.safe_load(text)
    except yaml.YAMLError as exc:
        raise ScaleError(f"The file is not valid YAML: {exc}") from exc
    return scale_from_dict(data)


def load_scale(path: str | Path) -> Scale:
    """Load and validate one scale from a YAML file."""
    path = Path(path)
    try:
        return load_scale_text(path.read_text(encoding="utf-8"))
    except ScaleError as exc:
        raise ScaleError(f"{path.name}: {exc}") from exc


def load_all_scales(directory: str | Path = SCALES_DIR, usable_only: bool = False) -> dict[str, Scale]:
    """Load every ``*.yaml`` scale of a directory, keyed by scale id.

    Parameters
    ----------
    usable_only : if True, skip placeholder scales (no verified numbers).
    """
    scales: dict[str, Scale] = {}
    for path in sorted(Path(directory).glob("*.yaml")):
        sc = load_scale(path)
        if usable_only and not sc.usable:
            continue
        scales[sc.id] = sc
    return scales
