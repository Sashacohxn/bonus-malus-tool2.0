"""Shared chart style (matplotlib figures for docs; colors reused by the app).

Palette: a validated colour-blind-safe categorical order (blue, orange, aqua,
yellow) used in a fixed order and never cycled; one-hue blue ramp for
magnitudes (regret maps); thin marks, recessive grid, one y-axis per chart.
"""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402

SURFACE = "#fcfcfb"
TEXT = "#0b0b0b"
TEXT_2 = "#52514e"
GRID = "#e4e3df"
#: Categorical slots in fixed order.
SERIES = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#6250d6", "#e34948"]
#: Fixed colour per decision rule (colour follows the entity, never its rank).
RULE_COLORS = {"optimal": SERIES[0], "B1": SERIES[1], "B2": SERIES[2], "B3": SERIES[3]}
BLUE_RAMP = ["#cde2fb", "#9ec5f4", "#6da7ec", "#3987e5", "#256abf", "#184f95", "#0d366b"]
SEQ_CMAP = LinearSegmentedColormap.from_list("bm_blue", BLUE_RAMP)


def apply_style() -> None:
    """Set global matplotlib defaults (thin lines, recessive axes)."""
    plt.rcParams.update(
        {
            "figure.facecolor": SURFACE,
            "axes.facecolor": SURFACE,
            "savefig.facecolor": SURFACE,
            "axes.edgecolor": GRID,
            "axes.labelcolor": TEXT_2,
            "axes.titlecolor": TEXT,
            "axes.titlesize": 12,
            "axes.titleweight": "bold",
            "axes.titlelocation": "left",
            "axes.labelsize": 10,
            "axes.grid": True,
            "grid.color": GRID,
            "grid.linewidth": 0.6,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "xtick.color": TEXT_2,
            "ytick.color": TEXT_2,
            "xtick.labelsize": 9,
            "ytick.labelsize": 9,
            "lines.linewidth": 2.0,
            "lines.markersize": 5,
            "legend.frameon": False,
            "legend.fontsize": 9,
            "font.family": "DejaVu Sans",
            "figure.dpi": 110,
        }
    )


def chf(x: float, _pos: int | None = None) -> str:
    """Axis formatter: CHF with thousands separator."""
    return f"{x:,.0f}"


def save(fig: plt.Figure, path: Path) -> Path:
    """Save a figure as PNG (tight layout) and close it."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return path
