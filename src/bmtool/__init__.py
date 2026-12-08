"""bmtool: optimal claiming decisions under Swiss bonus-malus systems.

Modules
-------
scales      load and validate insurer bonus-malus scales (YAML)
model       dynamic programme (finite / infinite horizon), thresholds,
            extended multi-claim model, protection, matrix form
benchmarks  insurer rule of thumb, myopic rule, always report
estimation  claim frequency and severity by maximum likelihood
simulate    Monte Carlo driving histories
data_io     download, cleaning and caching of the freMTPL2 data
pipeline    reproduces every figure, table and number of the project
"""

from pathlib import Path

#: Repository root (two levels above this file: src/bmtool/__init__.py).
ROOT: Path = Path(__file__).resolve().parents[2]
CONFIG_DIR: Path = ROOT / "config"
SCALES_DIR: Path = CONFIG_DIR / "scales"
DATA_DIR: Path = ROOT / "data"
RAW_DIR: Path = DATA_DIR / "raw"
PROCESSED_DIR: Path = DATA_DIR / "processed"
FIGURES_DIR: Path = ROOT / "figures"
DOCS_DIR: Path = ROOT / "docs"

__version__ = "1.0.0"
