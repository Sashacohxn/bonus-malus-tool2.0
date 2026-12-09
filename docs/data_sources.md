# Data sources, provenance and cleaning log

Each number in the tool is labelled **[DATA]** (read from a source below), **[ESTIMATED]** (produced by our estimation pipeline) or **[ASSUMPTION]** (a modelling choice the user can change).

The tables between `AUTO` markers are written by `make analysis`. Do not edit them by hand.

## 1. Provenance table

| # | Source | Provider and link | Period covered | Retrieved | Units | Fields used | Licence | Transformations |
|---|---|---|---|---|---|---|---|---|
| S1 | Allianz Suisse, general conditions *L'assurance des véhicules*, form SMAA603, articles A4–A6 | Allianz Suisse, https://www.allianz.ch/content/dam/onemarketing/azch/common/allianz/fr/allianz-assurance_des_vehicules-conditions_generales.pdf (German: …/de/allianz-fahrzeugversicherung_allgemeine_bedingungen.pdf; linked from the official downloads page) | edition 06.2024, in force | 2026-11-25 | % of base premium; levels; days | system T table (18 levels), +4 per claim, −1 per claim-free year, 30-day reimbursement, bonus protection | public document, cited | transcribed into `config/scales/allianz.yaml` |
| S1b | ELVIA (Allianz) general conditions, edition 01.2015, form SMAA503F | https://www.elvia.ch/content/dam/onemarketing/azch/common/elvia/fr/ELVIA-Assurace_des_vehicules-CG-pour-l-assurance-des-vehicules.pdf | edition 01.2015 | 2026-11-25 | as above | same rules; system Z (always 100 %) | public, cited | used to check that the rules have not changed; system Z → `system_z.yaml` |
| S2 | Allianz advice pages: *Système bonus-malus* and *Protection du bonus* | https://www.allianz.ch/fr/clients-prives/guide/mobilite/systeme-bonus-malus.html, https://www.allianz.ch/fr/clients-prives/guide/mobilite/protection-bonus.html (German versions under /de/privatkunden/ratgeber/mobilitaet/) | page dated 2026-10-12 | 2026-11-25 | CHF | insurer rule of thumb and three worked examples (CHF 400, 1,600, 5,750) | public, cited | benchmark B1 (`benchmarks.py`), examples encoded in `config/settings.yaml` and tested |
| S3 | Die Mobiliar, AVB *Fahrzeugversicherung für Strassenfahrzeuge*, art. 8 and 10 | https://www.mobiliar.ch/media/8137/download?inline=1 (French CGA: https://www.mobiliere.ch/media/8764/download?inline=1) | edition 04.2022 (newest road-vehicle edition found) | 2026-11-25 | % of base premium; levels; days | table of levels 0–24, +5 per claim, −1 per claim-free year, 30-day reimbursement | public, cited | `config/scales/mobiliar.yaml` |
| S3b | Mobiliar guide pages *Prämienstufen* and *Bonusschutz* | https://www.mobiliar.ch/ratgeber/praemienstufen-autoversicherung, https://www.mobiliar.ch/ratgeber/bonusschutz-autoversicherung | updated Oct–Nov 2026 | 2026-11-25 | – | bonus protection: first claim per observation period | public, cited | notes in `mobiliar.yaml` |
| S4 | BaloiseDirect *Motorfahrzeug* conditions, article A4 | https://www.baloise.ch/dam/baloise-ch/privatkunden/documents/de/vertragsbedingungen/240_1217_d.pdf | edition 2025 | 2026-11-25 | % of base premium | levels 0–24, +4, −1, 30 days, protection | public, cited | `config/scales/baloise.yaml` (third scale) |
| S5 | freMTPL2freq | OpenML data_id 41214, https://www.openml.org/d/41214 (originally R package CASdatasets, Dutang & Charpentier) | "observed mostly on one year"; collection year **not documented** | 2026-11-25 | ClaimNb: count; Exposure: years | IDpol, ClaimNb, Exposure, DrivAge, VehAge, VehPower, VehGas, Density (BonusMalus for a sensitivity only) | OpenML: CC0. CASdatasets: GPL (≥ 2) | see the cleaning log below |
| S6 | freMTPL2sev | OpenML data_id 41215, https://www.openml.org/d/41215 | same | 2026-11-25 | ClaimAmount: EUR (currency not stated in the manual; EUR is the standard reading) | IDpol, ClaimAmount | as S5 | see the cleaning log below |
| S7 | SNB annual average exchange rates, cube `devkua` | Swiss National Bank, https://data.snb.ch/api/cube/devkua/data/csv/en (page https://data.snb.ch/en/topics/ziredev/cube/devkua) | 1970–2025, published 2026-11-02 | 2026-11-25 | CHF per 1 EUR | series EUR1, year 2025 | SNB open data, cited | file `data/raw/snb_devkua_annual.csv` (committed) |
| S8 | Swiss motor liability claim frequency | searched: SVV/ASA, FINMA, BFS/OFS, insurers' annual reports, Swiss Re | – | 2026-11-25 | – | – | – | **no credible public figure found.** We compare with no Swiss benchmark and say so. |
| S9 | Price of bonus protection | moneyland.ch, *Vollkasko Schweiz Ratgeber* (3 Aug 2026): "around CHF 50 to 100 per year" | 2026 | 2026-11-25 | CHF/year | indicative range | public, cited | default price CHF 75/year [ASSUMPTION]; no insurer publishes a price |

### Licence notice for freMTPL2

freMTPL2freq and freMTPL2sev come from the R package **CASdatasets** (C. Dutang and A. Charpentier), which is distributed under the GNU GPL (≥ 2). OpenML lists the same tables under CC0.

To stay on the safe side we follow the stricter GPL terms:

- The raw files are **not committed**. `make data` downloads them from OpenML and checks them against `data/raw/CHECKSUMS.sha256`.
- Anyone who redistributes the CSV files must keep this attribution and ship the GPL-2 text (https://www.gnu.org/licenses/old-licenses/gpl-2.0.txt).

Only derived aggregates are committed: estimates, calibration tables and the counts in this document.

## 2. Reproduction

```bash
make data       # downloads OpenML 41214/41215 via scikit-learn, verifies SHA-256, cleans
make estimate   # writes data/processed/estimates.json and the estimation figures
```

The raw downloads are written as deterministic gzip files, so their SHA-256 checksums are stable. The OpenML download date and the checksums are in `data/raw/download_metadata.json`.

## 3. Cleaning log (row counts)

<!-- BEGIN AUTO:cleaning_log -->
| # | Table | Step | Rows before | Rows after | Note |
|---|---|---|---:|---:|---|
| 1 | freq | Raw freMTPL2freq (OpenML 41214) | 678,013 | 678,013 |  |
| 2 | sev | Raw freMTPL2sev (OpenML 41215) | 26,639 | 26,639 |  |
| 3 | freq | Drop duplicate IDpol | 678,013 | 678,013 |  |
| 4 | freq | Strip quotes from VehGas labels | 678,013 | 678,013 |  |
| 5 | freq | Drop low-IDpol artefact block (IDpol <= 24,951) | 678,013 | 668,626 | every policy in the block has ClaimNb >= 1; 9,942 claims removed |
| 6 | freq | Drop non-positive exposure | 668,626 | 668,626 |  |
| 7 | freq | Cap exposure at 1 year | 668,626 | 668,626 | 1,224 rows capped |
| 8 | freq | Cap ClaimNb at 4 | 668,626 | 668,626 | 8 rows capped; total claims 26,160 -> 26,121 |
| 9 | sev | Keep ClaimAmount > 0 | 26,639 | 26,639 |  |
| 10 | sev | Inner join with cleaned frequency table | 26,639 | 26,137 | drops claims of policies absent from freMTPL2freq and of the artefact block |
<!-- END AUTO:cleaning_log -->

**Justification of each step.**

1. **Low-IDpol artefact block (IDpol ≤ 24,951).** Sorted by IDpol, the frequency file starts with a run of policies that *all* report at least one claim. Their implied frequency is 1.4 to 4.6 claims per year, against about 0.07 elsewhere, and 97 % of them have no amount in freMTPL2sev.
   - Wüthrich & Merz (2023, *Statistical Foundations of Actuarial Learning and its Applications*, Springer, section 13.1) note that the claim counts of policies with IDpol ≤ 24,500 "do not seem to be correct". F. Loser's public Kaggle analysis uses the same boundary as ours (IDpol ≤ 24,950).
   - We drop the block (1.4 % of rows). The treatment of Wüthrich & Merz, which rebuilds the counts from freMTPL2sev, gives almost the same λ̂ (table below).
2. **Exposure capped at 1 year.** Some exposures reach about 2 years. A policy-year is the modelling unit, and the literature caps at 1 (Wüthrich & Merz, 2023, "censor exposures at one accounting year").
3. **Claim counts capped at 4.** Counts of 5 to 16 are attributed to data errors (Wüthrich & Merz, 2023: they "may be data error … they all seem to belong to the same driver"). The cap affects 8 policies.
4. **Severity: inner join with the cleaned frequency table.** This removes claims whose IDpol is absent from freMTPL2freq and claims of the artefact block. Every remaining claim is linked to a policy.

## 4. Frequency under alternative treatments

<!-- BEGIN AUTO:frequency_variants -->
| Treatment | Policies | Claims | Exposure (years) | λ̂ (claims/year) | 95 % CI |
|---|---|---|---|---|---|
| Baseline (artefact block removed, caps) | 668,626 | 26,121 | 353,560 | 0.07388 | [0.07298; 0.07478] |
| Raw table (no removal, exposure capped) | 678,013 | 36,102 | 358,360 | 0.10074 | [0.09970; 0.10178] |
| Counts rebuilt from freMTPL2sev (all policies) | 678,013 | 26,405 | 358,360 | 0.07368 | [0.07279; 0.07457] |
<!-- END AUTO:frequency_variants -->

The raw table overstates frequency by about a third because of the artefact block. The two corrected treatments agree to within 0.3 %. Wüthrich & Merz report a portfolio frequency of 7.35 % after their cleaning, in line with our λ̂.

**Reported claims, not accidents.** freMTPL2 records *reported* claims. French drivers, like Swiss ones, face a bonus-malus system (the BonusMalus coefficient in the data) and have the same incentive not to report small claims. So:

- small claims are under-represented;
- the accident frequency is understated;
- the severity distribution is shifted towards larger amounts.

In the app the user can correct the frequency with a multiplier m ∈ [0.5, 2] [ASSUMPTION]. Its effect on the threshold is shown in `figures/threshold_vs_frequency_multiplier.png`.

## 5. Severity: conventional amounts and large claims

Many amounts are fixed conventional amounts paid between French insurers under the IRSA-IDA convention (CASdatasets manual). They create spikes in the distribution:

<!-- BEGIN AUTO:severity_spikes -->
| Amount (EUR) | Claims | Share of claims |
|---|---|---|
| 1,204.00 | 4,792 | 18.3% |
| 1,128.12 | 2,975 | 11.4% |
| 1,172.00 | 2,071 | 7.9% |
| 1,128.00 | 831 | 3.2% |
| 602.00 | 433 | 1.7% |
| 1,320.00 | 175 | 0.7% |
| 556.14 | 154 | 0.6% |
| 586.00 | 103 | 0.4% |

Total share of claims at amounts repeated at least 50 times: 45.4%.
<!-- END AUTO:severity_spikes -->

**Treatment.** We **keep** these amounts in the baseline fit: they are real indemnities paid under the convention. Fits without them, and below the 99th percentile, are reported as sensitivities. The decision threshold barely depends on severity (validation report, V7).

Large claims, which are always reported in practice, account for a small share of claims but a large share of the total amount:

<!-- BEGIN AUTO:large_claims -->
| Claims above (EUR) | Number | Share of claims | Share of total amount |
|---|---|---|---|
| 5,000 | 1,203 | 4.60% | 51.3% |
| 10,000 | 471 | 1.80% | 42.6% |
| 50,000 | 86 | 0.33% | 30.0% |
| 100,000 | 41 | 0.16% | 24.8% |
<!-- END AUTO:large_claims -->

**Treatment.** We do **not** truncate large claims. The dynamic programme needs the whole distribution, and in particular P(X > c), the probability that a future claim is too large to reimburse. Truncating would overstate the share of future claims that can be reimbursed.

<!-- BEGIN AUTO:severity_fit -->
- **Severity sample.** 26,137 claims. Empirical mean EUR 2,267, median EUR 1,172, 99th percentile EUR 16,361.
- **Lognormal MLE (EUR).** μ = 6.8477 (s.e. 0.0070), σ = 1.1284 (s.e. 0.0049). Implied mean EUR 1,780, median EUR 942.
- **Gamma MLE.** Its log-likelihood is 7,470 lower than the lognormal's, so the lognormal is retained.
- **Conversion to CHF.** We multiply by the SNB 2025 annual average, 0.93703 CHF/EUR [ASSUMPTION on the year; DATA for the rate]. In log terms, μ_CHF = μ_EUR + ln(rate) = 6.7826. Since 2000 the annual rate has ranged from 0.937 (2025) to 1.643 (2007). That range is covered by the repair-cost multiplier in the app.
- **Sensitivity fits (EUR).**
  - Without conventional amounts: μ = 6.696, σ = 1.499.
  - Below the 99th percentile: μ = 6.809, σ = 1.063.
<!-- END AUTO:severity_fit -->

**Repair-cost multiplier [ASSUMPTION].** French amounts converted at today's exchange rate are only a proxy for Swiss repair costs: Swiss price levels are higher, and the data year is unknown. The app multiplies every amount by a user-chosen factor (default 1.0), which shifts μ by ln(factor).

## 6. End-to-end trace: from raw rows to the threshold

<!-- BEGIN AUTO:trace -->
| Step | Value | Label |
|---|---|---|
| 1. Profile | driver 41-50 years, vehicle 4-7 years, power 6, Regular, density 200-1000 inhabitants/km² | [ASSUMPTION] |
| 2a. Raw rows matching the profile (raw freMTPL2freq, before cleaning) | 760 policies, 40 claims | [DATA] |
| 2b. Rows left after cleaning (artefact block removed, caps) | 750 policies, e.g. IDpol 25012, 25013, 29692, 30036, 30037 | [DATA] |
| 3. Claims and exposure | 29 claims over 452.9 policy-years | [DATA] |
| 4. Cell MLE λ̂ = ΣN/Σe | 0.0640 (s.e. 0.0119) | [ESTIMATED] |
| 5. GLM prediction for the profile at density 300 (cell median 418); reproducible in the app with 'My driver profile' | 0.0724 | [ESTIMATED] |
| 6. Portfolio λ̂ used by default | 0.0739 | [ESTIMATED] |
| 7. Hector's threshold (Allianz level 9, B = 2,000, 10 years, r = 2 %) with the cell / GLM / portfolio λ | CHF 4,558 / CHF 4,572 / CHF 4,575 | [ESTIMATED] |
<!-- END AUTO:trace -->

The trace shows how a driver profile maps to raw rows and then to a frequency. It also shows that the threshold changes by only a few francs between the cell estimate, the GLM and the portfolio average. The deterministic malus dominates the threshold.
