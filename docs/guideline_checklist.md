# Guideline checklist

Each course requirement (brief §2.1) and each TA point (brief §2.2) is mapped to the file, figure or app tab that satisfies it.

## Course guidelines

| # | Requirement | Where it is satisfied |
|---|---|---|
| 1 | Useful financial decision: specific user, decision, situation, clear output | Positioning sentence (README, app header, `plan_for_TA.md`). Hector's story (README; `methodology.md` §11). App **Decision** tab: recommendation card, threshold, costs, saving, premium paths. |
| 2a | Need: at least two credible sources documenting the problem | `literature.md` § "Sources documenting the need": Allianz advice page, Comparis, VZ VermögensZentrum, TCS |
| 2b | At least two existing alternatives and what each does well | `literature.md`: Allianz rule of thumb, comparison-site guidance, TCS rule, bonus protection, Stiftung Warentest calculator (Germany), products without bonus-malus. Quantified comparison with the insurer rule in `benchmark_comparison.md`. |
| 2c | Facts vs assumptions vs untested claims | `literature.md` (last paragraph), `limitations.md` ("What we do not claim"), [DATA]/[ESTIMATED]/[ASSUMPTION] labels throughout |
| 3a | One concept explored rigorously, with variables, units, formulas and assumptions | `methodology.md` §2–5: notation table with units, timing, Bellman equation, closed-form expectation, proposition with proof |
| 3b | Fully worked numerical example | `methodology.md` §11 (one- and two-year cases by hand; numbers match `solve_finite`) |
| 3c | Comparison with a simpler approach and when the difference matters | `benchmark_comparison.md` (B1 insurer rule, B2 myopic, B3 always report; decomposition; regret maps); `figures/decomposition_allianz.png`, `figures/regret_map_*.png`; app **Thresholds** tab |
| 4a | Provider, link, period, retrieval date, units and fields for every source | `data_sources.md` §1 (provenance table S1–S9); each `config/scales/*.yaml` has a `source` block |
| 4b | Cleaning steps and exclusions with row counts | `data_sources.md` §3 (generated cleaning log) and §4–5; `data/processed/cleaning_log.csv` |
| 4c | Data shared where the licence permits, otherwise reproduction instructions | `data/raw/README.md` (licence notice); `make data` with SHA-256 checksums; SNB file committed |
| 4d | Every number labelled as data / estimate / assumption | App (coloured badges on every number shown in cards, chips, the gauge and tables; chart values follow their chart title and tab labels; legend in the **Decision** tab and the **Method and data** section of the Details (Q&A) tab); `config/settings.yaml` comments; docs tables |
| 4e | One result traced end to end from raw rows to output | `data_sources.md` §6 (profile → raw rows → λ̂ → GLM → Hector's threshold); `estimates.json["trace"]` |
| 5a | Users never edit code | Streamlit app; custom scales by YAML upload |
| 5b | At least two financial controls | Sidebar: base premium, claim amount, horizon, discount rate, claim frequency (portfolio / driver profile / own), under-reporting multiplier, repair-cost multiplier, protection price, insurer and level |
| 5c | Baseline and alternative scenario | **Scenarios** section (Details (Q&A) tab): presets for horizon 2 years, other insurer, frequency ×1.3, System Z, 5 % discount rate, and a custom scenario |
| 5d | Graphs | Plotly charts in the Decision, Thresholds, Protection, Scenarios and Validation tabs |
| 5e | Graceful handling of invalid inputs | `src/bmtool/inputs.py`; error messages in the app; `tests/test_inputs.py`; `validation_report.md` V8 |
| 5f | Usage instructions | README Quickstart; "How to use this tool" expander in the Decision tab; tooltips on every input |
| 6a | Independent check | V2 brute force (`tests/test_bruteforce.py`); V3 Monte Carlo (`tests/test_simulation.py`); matrix form vs Bellman; linear solve vs value iteration |
| 6b | Hand calculation | V1 (`tests/test_model.py::test_v1_hand_calculation_to_the_cent`); `methodology.md` §11 |
| 6c | Extreme and invalid inputs | V4 (`tests/test_structure.py`: zero damage, CHF 10⁹ damage, caps); V8 |
| 6d | Effect of a key modelling assumption | V6 (at most one claim per year vs the extended model; Poisson vs NB; frequency multiplier) in `validation_report.md` |
| 6e | Explicit statement of when not to rely on the tool | `limitations.md`; app **Limitations** section (Details (Q&A) tab) |
| 7 | AI comparison | `ai_comparison_template.md`: ChatGPT and Claude Opus 5.5, two prompts each, verbatim answers, comparison and discussion; summary in the app (Details tab) |

## TA requirements (Paul)

| Point | Requirement | Where it is satisfied |
|---|---|---|
| P1 | Cost of reporting independent of the amount → threshold rule | `methodology.md` §5 (proposition with proof); `tests/test_model.py::test_reporting_cost_independent_of_amount_and_single_crossing` |
| P1 | Threshold shrinks as the horizon shortens | `figures/threshold_vs_horizon.png`; V4; app **Thresholds** tab (second chart) |
| P1 | Behaviour at the ends of the scale | `methodology.md` §5 property 4; `figures/thresholds_by_level_*.png`; `validation_report.md` V4; `tests/test_structure.py::test_ends_of_scale` |
| P1 | Claims already reported in the state, **or** quantify how often ≤1 claim/year fails | **Both:** P(N ≥ 2 \| N ≥ 1) = 3.6 % at λ̂ (V6), and the extended model with state (ℓ, k) in `model.solve_extended` (app toggle "Several claims per year") |
| P2 | Find and replicate the insurer's rule | Allianz advice pages found (URLs in `settings.yaml` and `data_sources.md` S2). The rule reproduces Allianz's three published examples exactly (`tests/test_benchmarks.py`). |
| P2 | Use it as the main benchmark; say so if differences are small; show for whom they matter | `benchmark_comparison.md` §4: "almost as good for a typical driver" (regret ≈ CHF 23 over 10 years); matters most at levels 16–18 and for short horizons (hundreds of francs per claim), more moderately for high frequencies (about CHF 39 per claim at λ = 0.30); `figures/regret_map_level_horizon.png`, `figures/regret_map_frequency_horizon.png` |
| P3 | Real Swiss scales, ideally two (Allianz +4, Mobiliar +5, verify) | `config/scales/allianz.yaml` (06.2024) and `mobiliar.yaml` (04.2022, **+5 verified**), plus `baloise.yaml` |
| P3 | Frequency by MLE with exposure, compared with Swiss figures, adjustable | `methodology.md` §10.1; `estimates.json`; no Swiss figure found (stated in `data_sources.md` S8); adjustable in the app (three sources and a multiplier) |
| P3 | Reported claims, not accidents → frequency understated; threshold sensitivity to frequency | `data_sources.md` §4; `limitations.md`; `figures/threshold_vs_frequency_multiplier.png`; tornado (V7) |
| P3 | freMTPL2 is liability only; data for collision | Liability only is modelled (stated in `limitations.md` and the yaml `covers` fields); collision not modelled |
| P4 | Reimbursement deadline; decision claim by claim | yaml `reimbursement_deadline_days` (30, 30, 30); `methodology.md` §1 and §7 |
| P4 | Do liability and collision move the same scale? | No: each cover has its own level (Allianz A5.1 "de l'assurance concernée"; Mobiliar art. 8/10; Baloise A4.8), in the yaml `covers` fields |
| P4 | What bonus protection covers and costs | yaml `protection` blocks; `methodology.md` §8; app **Bonus protection** tab; price: moneyland "CHF 50–100/year" (S9) |
| P4 | Changing insurer does not erase the claims history | `limitations.md` (assumption table); `plan_for_TA.md` §3; Allianz advice page ("level recalculated") and Mobiliar/Baloise customer information (claims history requested from the previous insurer) |
| P5 | DP vs brute-force enumeration (short horizon) | V2: 16,384 policies (H = 3, K = 2), plus K = 3 |
| P5 | Simulate histories under the optimal rule, the insurer rule and always report | V3: 200,000 histories, CLT confidence intervals; `figures/simulation_costs.png` |
| P5 | Lemaire (1995) in the literature | `literature.md` (verified ISBN and DOI) |
| P6 | Short plan with the Bellman equation, states, decisions, transitions, timing, scales, data | `plan_for_TA.md` |

## Definition of done (brief §13)

| Item | Status |
|---|---|
| `make all` reproduces every figure, table and number; all tests pass | yes (final QA from a clean clone; see the final summary) |
| App runs with one command; seven sections (four tabs, the last grouping scenarios, validation, method and limitations); invalid inputs never crash it | yes |
| Proposition proved; patterns shown numerically | `methodology.md` §5; V4 |
| At least two real Swiss scales configured with sources | Allianz, Mobiliar (and BaloiseDirect) |
| Insurer benchmark sourced and compared honestly, with regret maps | `benchmark_comparison.md` |
| Frequency by MLE with exposure, validated out of sample, adjustable; under-reporting explained | V5; `data_sources.md` §4; app |
| V1–V8 implemented and reported | `tests/` (one test file per item, V6–V7 in `test_assumptions.py`); `validation_report.md` |
| Every requirement mapped | this file |
| Every displayed number labelled | app badges; docs |
| Final summary lists every `TODO(verify)` | see the final summary and the `todo_verify` fields in `config/scales/*.yaml` |
