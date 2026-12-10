# Data sources

Where every number in the tool comes from, how the data were cleaned, and one result traced back to the raw rows. Retrieval date for all online sources: **25 November 2026**.

## 1. Sources at a glance

| # | Source | What we use it for |
|---|---|---|
| S1 | [Allianz Suisse, general conditions SMAA603](https://www.allianz.ch/content/dam/onemarketing/azch/common/allianz/fr/allianz-assurance_des_vehicules-conditions_generales.pdf) (06.2024) | 18-level scale, +4 per claim, −1 per claim-free year, 30 days to repay |
| S1b | [ELVIA (Allianz) conditions](https://www.elvia.ch/content/dam/onemarketing/azch/common/elvia/fr/ELVIA-Assurace_des_vehicules-CG-pour-l-assurance-des-vehicules.pdf) (01.2015) | Check that the rules have not changed; System Z |
| S2 | Allianz advice pages: [Système bonus-malus](https://www.allianz.ch/fr/clients-prives/guide/mobilite/systeme-bonus-malus.html), [Protection du bonus](https://www.allianz.ch/fr/clients-prives/guide/mobilite/protection-bonus.html) | The insurer's rule of thumb and its three worked examples |
| S3 | [Die Mobiliar, AVB](https://www.mobiliar.ch/media/8137/download?inline=1) (04.2022) and [guide pages](https://www.mobiliar.ch/ratgeber/praemienstufen-autoversicherung) | Mobiliar scale (+5 per claim), bonus protection |
| S4 | [BaloiseDirect conditions](https://www.baloise.ch/dam/baloise-ch/privatkunden/documents/de/vertragsbedingungen/240_1217_d.pdf) (2025) | Third scale |
| S5 | [freMTPL2freq](https://www.openml.org/d/41214), OpenML 41214 (CASdatasets) | Claim counts and exposure → claim frequency λ̂ |
| S6 | [freMTPL2sev](https://www.openml.org/d/41215), OpenML 41215 | Claim amounts → lognormal μ̂, σ̂ |
| S7 | [Swiss National Bank, EUR/CHF annual rates](https://data.snb.ch/en/topics/ziredev/cube/devkua) | Converting claim amounts to CHF (2025 rate: 0.937) |
| S8 | Swiss claim frequency (searched SVV/ASA, FINMA, BFS/OFS, insurers' reports) | **No public figure found**, so no Swiss benchmark |
| S9 | moneyland.ch, *Vollkasko Schweiz Ratgeber* (2026) | Price of bonus protection: CHF 50–100/year → default 75 [ASSUMPTION] |

**Details per source**

- **Insurers (S1–S4).** Public documents. Units: % of the base premium, levels, days. Transcribed into `config/scales/*.yaml`. The insurer's rule (S2) reproduces Allianz's three examples exactly (`tests/test_benchmarks.py`).
- **freMTPL2 (S5–S6).** French motor-liability portfolio, observed mostly over one year (the year itself is not documented). Fields used: IDpol, ClaimNb, Exposure (years), driver and vehicle features, ClaimAmount (EUR).
- **SNB (S7).** Series EUR1, 1970–2025; the file is committed in `data/raw/`.

**Licence.** freMTPL2 comes from the R package CASdatasets (GPL ≥ 2; OpenML lists it as CC0). We follow the stricter GPL: raw files are not committed; `make data` downloads them and checks their SHA-256 checksums. Only derived figures are in the repository.

## 2. Reproduce

```bash
make data       # download OpenML 41214/41215, verify checksums, clean
make estimate   # write data/processed/estimates.json and the figures
```

## 3. Cleaning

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

**Why each step**

1. **Artefact block (IDpol ≤ 24,951) removed.** Every policy in it has a claim, implying 1.4–4.6 claims a year against about 0.07 elsewhere, and 97 % have no amount. Wüthrich & Merz (2023, §13.1) flag the same block as incorrect. It is 1.4 % of rows.
2. **Exposure capped at 1 year**, the modelling unit (as in Wüthrich & Merz).
3. **Claim counts capped at 4**: counts of 5–16 are data errors (8 policies).
4. **Each claim amount linked to a kept policy** (inner join).

## 4. Claim frequency

<!-- BEGIN AUTO:frequency_variants -->
| Treatment | Policies | Claims | Exposure (years) | λ̂ (claims/year) | 95 % CI |
|---|---|---|---|---|---|
| Baseline (artefact block removed, caps) | 668,626 | 26,121 | 353,560 | 0.07388 | [0.07298; 0.07478] |
| Raw table (no removal, exposure capped) | 678,013 | 36,102 | 358,360 | 0.10074 | [0.09970; 0.10178] |
| Counts rebuilt from freMTPL2sev (all policies) | 678,013 | 26,405 | 358,360 | 0.07368 | [0.07279; 0.07457] |
<!-- END AUTO:frequency_variants -->

Removing the artefact block matters: the raw table overstates the frequency by a third. The two corrected versions agree within 0.3 %, and Wüthrich & Merz report 7.35 %.

**Reported claims only.** The data count *reported* claims, so small accidents are missing and the true accident frequency is higher. The app lets the user scale the frequency (multiplier 0.5–2) [ASSUMPTION].

## 5. Claim amounts

<!-- BEGIN AUTO:severity_fit -->
- **Severity sample.** 26,137 claims. Empirical mean EUR 2,267, median EUR 1,172, 99th percentile EUR 16,361.
- **Lognormal MLE (EUR).** μ = 6.8477 (s.e. 0.0070), σ = 1.1284 (s.e. 0.0049). Implied mean EUR 1,780, median EUR 942.
- **Gamma MLE.** Its log-likelihood is 7,470 lower than the lognormal's, so the lognormal is retained.
- **Conversion to CHF.** We multiply by the SNB 2025 annual average, 0.93703 CHF/EUR [ASSUMPTION on the year; DATA for the rate]. In log terms, μ_CHF = μ_EUR + ln(rate) = 6.7826. Since 2000 the annual rate has ranged from 0.937 (2025) to 1.643 (2007). That range is covered by the repair-cost multiplier in the app.
- **Sensitivity fits (EUR).**
  - Without conventional amounts: μ = 6.696, σ = 1.499.
  - Below the 99th percentile: μ = 6.809, σ = 1.063.
<!-- END AUTO:severity_fit -->

- **Fixed conventional amounts** (inter-insurer agreement IRSA-IDA) make up 45 % of claims. They are real payments, so we keep them; fits without them are a sensitivity.
- **Large claims are not truncated**: the model needs the probability that a future claim is too large to repay.
- **French amounts are a proxy for Swiss costs** [ASSUMPTION]: Swiss prices are higher and the data year is unknown.

<details><summary>Conventional amounts and large claims (tables)</summary>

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

<!-- BEGIN AUTO:large_claims -->
| Claims above (EUR) | Number | Share of claims | Share of total amount |
|---|---|---|---|
| 5,000 | 1,203 | 4.60% | 51.3% |
| 10,000 | 471 | 1.80% | 42.6% |
| 50,000 | 86 | 0.33% | 30.0% |
| 100,000 | 41 | 0.16% | 24.8% |
<!-- END AUTO:large_claims -->

</details>

## 6. One result traced end to end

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

The threshold moves by only a few francs between the cell estimate, the GLM and the portfolio average: the deterministic malus dominates.
