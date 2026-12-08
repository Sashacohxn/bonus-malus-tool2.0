"""Download, cache, checksum and clean the freMTPL2 motor insurance data.

Data sources (see docs/data_sources.md for full provenance):

* freMTPL2freq -- OpenML data_id 41214: one row per policy, with the number
  of third-party liability claims ``ClaimNb`` observed during ``Exposure``
  years, plus rating factors.
* freMTPL2sev  -- OpenML data_id 41215: one row per claim, with the claim
  amount ``ClaimAmount`` in EUR and the policy identifier ``IDpol``.

Raw files are written to ``data/raw/`` as deterministic gzip-compressed CSV
files (gzip timestamp fixed to 0) so that their SHA-256 checksums are stable
and can be committed in ``data/raw/CHECKSUMS.sha256``.

Every cleaning step is recorded in a *cleaning log* (list of dicts) with the
number of rows before and after, so that the documentation can report the
effect of each step (course requirement 4).
"""

from __future__ import annotations

import datetime as _dt
import gzip
import hashlib
import io
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from . import PROCESSED_DIR, RAW_DIR

# ---------------------------------------------------------------------------
# Constants (documented, no magic numbers)
# ---------------------------------------------------------------------------
OPENML_FREQ_ID: int = 41214
OPENML_SEV_ID: int = 41215
OPENML_URL: str = "https://www.openml.org/d/{data_id}"

FREQ_FILE: str = "freMTPL2freq.csv.gz"
SEV_FILE: str = "freMTPL2sev.csv.gz"
CHECKSUM_FILE: str = "CHECKSUMS.sha256"
META_FILE: str = "download_metadata.json"

#: Exposure is capped at one year (a policy-year is the modelling unit;
#: values above 1 are data errors documented in the literature).
EXPOSURE_CAP_YEARS: float = 1.0

#: Claim counts above this value are capped (Noll, Salzmann & Wuthrich, 2020,
#: treat counts > 4 as data errors). The effect on the total is reported.
CLAIM_COUNT_CAP: int = 4


# ---------------------------------------------------------------------------
# Download and caching
# ---------------------------------------------------------------------------
def _write_deterministic_csv_gz(df: pd.DataFrame, path: Path) -> None:
    """Write ``df`` as gzip CSV with a fixed gzip header (mtime=0).

    A fixed header makes the file byte-for-byte reproducible, so that its
    SHA-256 checksum can be committed and re-checked after a fresh download.
    """
    buf = io.StringIO()
    df.to_csv(buf, index=False, float_format="%.10g", lineterminator="\n")
    raw = buf.getvalue().encode("utf-8")
    with open(path, "wb") as fh:
        with gzip.GzipFile(filename="", mode="wb", fileobj=fh, mtime=0) as gz:
            gz.write(raw)


def sha256_of(path: Path) -> str:
    """Return the SHA-256 hex digest of a file."""
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _fetch_openml_frame(data_id: int, cache_dir: Path) -> pd.DataFrame:
    """Fetch an OpenML dataset as a pandas DataFrame (features + target)."""
    from sklearn.datasets import fetch_openml  # imported lazily (slow import)

    bunch = fetch_openml(data_id=data_id, as_frame=True, data_home=str(cache_dir), parser="auto")
    frame = bunch.frame.copy()
    # Categorical columns are stored as pandas 'category'; convert to plain
    # strings so that the CSV is simple and stable.
    for col in frame.columns:
        if isinstance(frame[col].dtype, pd.CategoricalDtype):
            frame[col] = frame[col].astype(str)
    return frame


def download_raw(raw_dir: Path = RAW_DIR, force: bool = False) -> dict[str, Any]:
    """Download freMTPL2freq and freMTPL2sev from OpenML and cache them.

    Parameters
    ----------
    raw_dir : directory where the raw CSV files and checksums are written.
    force : re-download even if the files already exist.

    Returns
    -------
    Metadata dictionary (also written to ``download_metadata.json``).
    """
    raw_dir.mkdir(parents=True, exist_ok=True)
    cache_dir = raw_dir / "openml_cache"
    freq_path, sev_path = raw_dir / FREQ_FILE, raw_dir / SEV_FILE

    if force or not freq_path.exists():
        freq = _fetch_openml_frame(OPENML_FREQ_ID, cache_dir)
        freq["IDpol"] = freq["IDpol"].astype(np.int64)
        freq["ClaimNb"] = freq["ClaimNb"].astype(np.int64)
        freq = freq.sort_values("IDpol").reset_index(drop=True)
        _write_deterministic_csv_gz(freq, freq_path)
    if force or not sev_path.exists():
        sev = _fetch_openml_frame(OPENML_SEV_ID, cache_dir)
        sev["IDpol"] = sev["IDpol"].astype(np.int64)
        sev = sev.sort_values(["IDpol", "ClaimAmount"]).reset_index(drop=True)
        _write_deterministic_csv_gz(sev, sev_path)

    meta_path = raw_dir / META_FILE
    if meta_path.exists() and not force:
        meta = json.loads(meta_path.read_text())
    else:
        meta = {
            "retrieved_on": _dt.date.today().isoformat(),
            "sources": {
                FREQ_FILE: OPENML_URL.format(data_id=OPENML_FREQ_ID),
                SEV_FILE: OPENML_URL.format(data_id=OPENML_SEV_ID),
            },
            "method": "sklearn.datasets.fetch_openml(data_id=..., as_frame=True, parser='auto')",
        }
    meta["sha256"] = {FREQ_FILE: sha256_of(freq_path), SEV_FILE: sha256_of(sev_path)}
    meta_path.write_text(json.dumps(meta, indent=2) + "\n")
    (raw_dir / CHECKSUM_FILE).write_text(
        "".join(f"{digest}  {name}\n" for name, digest in meta["sha256"].items())
    )
    return meta


def verify_checksums(raw_dir: Path = RAW_DIR) -> dict[str, bool]:
    """Compare the raw files with the committed checksums.

    Returns a mapping file name -> True if the checksum matches.
    """
    result: dict[str, bool] = {}
    lines = (raw_dir / CHECKSUM_FILE).read_text().strip().splitlines()
    for line in lines:
        digest, name = line.split()
        path = raw_dir / name
        result[name] = path.exists() and sha256_of(path) == digest
    return result


def load_raw(raw_dir: Path = RAW_DIR) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Load the cached raw frequency and severity tables (download if absent)."""
    if not (raw_dir / FREQ_FILE).exists() or not (raw_dir / SEV_FILE).exists():
        download_raw(raw_dir)
    freq = pd.read_csv(raw_dir / FREQ_FILE)
    sev = pd.read_csv(raw_dir / SEV_FILE)
    return freq, sev


# ---------------------------------------------------------------------------
# Cleaning
# ---------------------------------------------------------------------------
@dataclass
class CleaningLog:
    """Ordered record of cleaning steps and their effect on row counts."""

    steps: list[dict[str, Any]] = field(default_factory=list)

    def add(self, table: str, step: str, rows_before: int, rows_after: int, note: str = "") -> None:
        """Record one step: table name, description, rows before / after, note."""
        self.steps.append(
            {
                "table": table,
                "step": step,
                "rows_before": int(rows_before),
                "rows_after": int(rows_after),
                "note": note,
            }
        )

    def to_frame(self) -> pd.DataFrame:
        """Return the log as a DataFrame."""
        return pd.DataFrame(self.steps)

    def to_markdown(self) -> str:
        """Render the log as a Markdown table."""
        lines = [
            "| # | Table | Step | Rows before | Rows after | Note |",
            "|---|---|---|---:|---:|---|",
        ]
        for i, s in enumerate(self.steps, start=1):
            lines.append(
                f"| {i} | {s['table']} | {s['step']} | {s['rows_before']:,} | "
                f"{s['rows_after']:,} | {s['note']} |"
            )
        return "\n".join(lines)


def claims_without_amounts(freq: pd.DataFrame, sev: pd.DataFrame) -> pd.DataFrame:
    """Compare ``ClaimNb`` in the frequency table with the number of severity rows.

    Returns one row per policy with ``ClaimNb`` (frequency table) and
    ``n_sev`` (number of amounts in the severity table), for every policy
    where the two differ.
    """
    n_sev = sev.groupby("IDpol").size().rename("n_sev")
    merged = freq[["IDpol", "ClaimNb"]].merge(n_sev, how="left", left_on="IDpol", right_index=True)
    merged["n_sev"] = merged["n_sev"].fillna(0).astype(int)
    return merged.loc[merged["ClaimNb"] != merged["n_sev"]].reset_index(drop=True)


def artefact_block_end(freq: pd.DataFrame) -> int:
    """Return the last IDpol of the initial run of policies that all have claims.

    Sorting the frequency table by IDpol, the file starts with a block of
    policies that *all* report ``ClaimNb >= 1``. The block ends just before
    the first policy with ``ClaimNb == 0``. Returns that boundary IDpol (or 0
    if the file starts with a claim-free policy).
    """
    srt = freq.sort_values("IDpol")
    zero_pos = np.flatnonzero(srt["ClaimNb"].to_numpy() == 0)
    if len(zero_pos) == 0 or zero_pos[0] == 0:
        return 0
    return int(srt["IDpol"].iloc[zero_pos[0] - 1])


def clean_frequency(freq: pd.DataFrame, log: CleaningLog) -> pd.DataFrame:
    """Clean the frequency table (baseline treatment, documented in the log).

    Steps
    -----
    1. drop exact duplicate policy identifiers (none expected);
    2. strip the quotes stored around the ``VehGas`` labels (no row change);
    3. drop the *low-IDpol artefact block* (see ``artefact_block_end``):
       the first policies of the file (sorted by IDpol) all report at least
       one claim, with a claim frequency 15-40 times higher than the rest of
       the portfolio and, for 97 % of them, no amount in freMTPL2sev. These
       counts are not a random sample of the portfolio;
    4. drop rows with non-positive exposure (none expected);
    5. cap exposure at ``EXPOSURE_CAP_YEARS``;
    6. cap claim counts at ``CLAIM_COUNT_CAP``.

    Outside the artefact block, claim counts are kept as recorded in
    freMTPL2freq (the standard frequency source). Two alternatives are
    reported as sensitivities in ``estimation.frequency_variants``: the raw
    table without step 3, and counts rebuilt from the severity table.
    """
    df = freq.copy()
    n0 = len(df)
    df = df.drop_duplicates(subset="IDpol")
    log.add("freq", "Drop duplicate IDpol", n0, len(df))

    df["VehGas"] = df["VehGas"].astype(str).str.strip("'")
    log.add("freq", "Strip quotes from VehGas labels", len(df), len(df))

    end_id = artefact_block_end(df)
    n_block = len(df)
    block_claims = int(df.loc[df["IDpol"] <= end_id, "ClaimNb"].sum())
    df = df.loc[df["IDpol"] > end_id]
    log.add(
        "freq",
        f"Drop low-IDpol artefact block (IDpol <= {end_id:,})",
        n_block,
        len(df),
        f"every policy in the block has ClaimNb >= 1; {block_claims:,} claims removed",
    )

    n1 = len(df)
    df = df.loc[df["Exposure"] > 0]
    log.add("freq", "Drop non-positive exposure", n1, len(df))

    n_cap = int((df["Exposure"] > EXPOSURE_CAP_YEARS).sum())
    df["Exposure"] = df["Exposure"].clip(upper=EXPOSURE_CAP_YEARS)
    log.add(
        "freq",
        f"Cap exposure at {EXPOSURE_CAP_YEARS:g} year",
        len(df),
        len(df),
        f"{n_cap:,} rows capped",
    )

    n_big = int((df["ClaimNb"] > CLAIM_COUNT_CAP).sum())
    claims_before = int(df["ClaimNb"].sum())
    df["ClaimNb"] = df["ClaimNb"].clip(upper=CLAIM_COUNT_CAP)
    claims_after = int(df["ClaimNb"].sum())
    log.add(
        "freq",
        f"Cap ClaimNb at {CLAIM_COUNT_CAP}",
        len(df),
        len(df),
        f"{n_big:,} rows capped; total claims {claims_before:,} -> {claims_after:,}",
    )
    return df.reset_index(drop=True)


def clean_severity(
    sev: pd.DataFrame, freq_clean: pd.DataFrame, log: CleaningLog
) -> pd.DataFrame:
    """Clean the severity table.

    Steps
    -----
    1. keep strictly positive amounts;
    2. keep claims whose policy exists in the cleaned frequency table and
       attach the policy's rating factors (inner join on IDpol). This drops
       claims whose IDpol is absent from freMTPL2freq and claims of the
       artefact block removed in ``clean_frequency``.

    Conventional IRSA-IDA amounts and very large claims are *kept* in the
    cleaned table; they are analysed (and handled in sensitivities) in
    ``estimation.py``.
    """
    df = sev.copy()
    n0 = len(df)
    df = df.loc[df["ClaimAmount"] > 0]
    log.add("sev", "Keep ClaimAmount > 0", n0, len(df))

    n1 = len(df)
    df = df.merge(freq_clean.drop(columns=["ClaimNb", "Exposure"]), on="IDpol", how="inner")
    log.add(
        "sev",
        "Inner join with cleaned frequency table",
        n1,
        len(df),
        "drops claims of policies absent from freMTPL2freq and of the artefact block",
    )
    return df.reset_index(drop=True)


def build_processed(raw_dir: Path = RAW_DIR, out_dir: Path = PROCESSED_DIR) -> dict[str, Any]:
    """Run the full cleaning and write the processed tables and log.

    Outputs (``data/processed/``)
    -----------------------------
    freq_clean.parquet, sev_clean.parquet, cleaning_log.csv, cleaning_log.md,
    claim_mismatch_summary.json.
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    freq, sev = load_raw(raw_dir)
    log = CleaningLog()
    log.add("freq", "Raw freMTPL2freq (OpenML 41214)", len(freq), len(freq))
    log.add("sev", "Raw freMTPL2sev (OpenML 41215)", len(sev), len(sev))

    mismatch = claims_without_amounts(freq, sev)
    no_amount = mismatch.loc[mismatch["n_sev"] == 0]
    mismatch_summary = {
        "policies_with_count_mismatch": int(len(mismatch)),
        "policies_with_claims_but_no_amount": int(len(no_amount)),
        "claims_without_amount": int(no_amount["ClaimNb"].sum()),
        "max_IDpol_with_claims_but_no_amount": int(no_amount["IDpol"].max()) if len(no_amount) else None,
        "share_of_no_amount_policies_with_IDpol_le_25000": float((no_amount["IDpol"] <= 25_000).mean())
        if len(no_amount)
        else None,
        "sev_rows_without_policy": int((~sev["IDpol"].isin(freq["IDpol"])).sum()),
        "total_claims_freq": int(freq["ClaimNb"].sum()),
        "artefact_block_end_IDpol": artefact_block_end(freq),
        "artefact_block_policies": int((freq["IDpol"] <= artefact_block_end(freq)).sum()),
        "total_rows_sev": int(len(sev)),
    }

    freq_c = clean_frequency(freq, log)
    sev_c = clean_severity(sev, freq_c, log)

    freq_c.to_parquet(out_dir / "freq_clean.parquet", index=False)
    sev_c.to_parquet(out_dir / "sev_clean.parquet", index=False)
    log.to_frame().to_csv(out_dir / "cleaning_log.csv", index=False)
    (out_dir / "cleaning_log.md").write_text(log.to_markdown() + "\n")
    (out_dir / "claim_mismatch_summary.json").write_text(json.dumps(mismatch_summary, indent=2) + "\n")
    return {"log": log, "mismatch": mismatch_summary, "n_freq": len(freq_c), "n_sev": len(sev_c)}


if __name__ == "__main__":  # pragma: no cover - CLI helper
    m = download_raw()
    print(json.dumps(m, indent=2))


# ---------------------------------------------------------------------------
# SNB exchange rates (EUR -> CHF)
# ---------------------------------------------------------------------------
SNB_URL: str = "https://data.snb.ch/api/cube/devkua/data/csv/en"
SNB_FILE: str = "snb_devkua_annual.csv"


def download_snb(raw_dir: Path = RAW_DIR, force: bool = False) -> Path:
    """Download the SNB cube 'devkua' (annual average exchange rates, CHF).

    The file is small, open data, and committed to the repository, so the
    download only happens if it is absent (or ``force``).
    """
    path = raw_dir / SNB_FILE
    if force or not path.exists():
        import urllib.request

        raw_dir.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(SNB_URL, timeout=60) as resp:  # noqa: S310 (fixed https URL)
            path.write_bytes(resp.read())
    return path


def load_eur_chf_annual(raw_dir: Path = RAW_DIR) -> pd.Series:
    """Annual average EUR/CHF rate (CHF per 1 EUR), indexed by year.

    Parses the SNB CSV: a 3-line header, then rows "Date";"D1";"Value"
    where D1 = 'EUR1' is the euro series.
    """
    path = download_snb(raw_dir)
    df = pd.read_csv(path, sep=";", skiprows=3, encoding="utf-8-sig")
    eur = df.loc[df["D1"] == "EUR1"].dropna(subset=["Value"])
    return pd.Series(eur["Value"].astype(float).to_numpy(), index=eur["Date"].astype(int).to_numpy(), name="EURCHF")
