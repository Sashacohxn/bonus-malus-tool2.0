# Plan for the TA: "Should I report this claim?"

**Team:** Sasha and Malo · **TA:** Paul · MSc Finance, HEC Lausanne, Mathematics for Economics and Finance

## 1. Positioning

> For a Swiss car owner who has just caused a minor accident, our tool helps decide whether to let the insurer pay the claim or reimburse it to keep their bonus level, and whether bonus protection is worth buying, using the insurer's published bonus-malus scale, claim frequency and severity estimated by maximum likelihood on real motor insurance data, and dynamic programming. Compared with the insurer's own rule of thumb, it contributes a level-specific threshold that accounts for the probability of further claims, discounting, the ends of the scale and the driver's horizon.

**Running example.** Hector is at Allianz level 9 (65 %), base premium CHF 2,000, so he pays CHF 1,300 a year. He damages a parked car and Allianz pays the owner CHF 3,800. Should he reimburse the CHF 3,800 within 30 days to cancel the malus? The accident is always declared. The only decision modelled is whether to **reimburse** within the contractual deadline.

## 2. Model: states, decisions, transitions, timing

| Symbol | Meaning | Unit |
|---|---|---|
| ℓ ∈ {1,…,L} | bonus level (L = 18 at Allianz, 25 at Mobiliar) | – |
| π(ℓ) = B·p(ℓ) | annual premium at level ℓ | CHF/year |
| u(ℓ) = min(ℓ+s, L), d(ℓ) = max(ℓ−1, 1) | level after a reported claim / after a claim-free year (s = 4 Allianz, 5 Mobiliar) | – |
| λ, q = 1−e^(−λ) | at-fault claim frequency; probability of a claim in a year | claims/year, – |
| X ~ lognormal(μ, σ²) | amount the insurer pays (net of any deductible), i.e. the amount to reimburse | CHF |
| β = 1/(1+r) | discount factor | – |
| V^n(ℓ) | expected discounted cost of the next n policy years at level ℓ | CHF |

**Timing within a policy year (baseline).**
1. At the start of the year the driver is at level ℓ and pays π(ℓ).
2. At most one at-fault claim occurs, with probability q.
3. At settlement, X is known. The driver either **reports** (the insurer pays and the level will rise) or **reimburses** within 30 days (the driver pays X and the level is unaffected). X is counted undiscounted in the year it occurs.
4. At the end of the year the level becomes u(ℓ) if a claim was reported, and d(ℓ) otherwise. The terminal value is V⁰ = 0.

**Bellman equation (n = number of remaining policy years).**

V^n(ℓ) = π(ℓ) + (1−q)·β·V^(n−1)(d(ℓ)) + q·E[ min( X + β·V^(n−1)(d(ℓ)),  β·V^(n−1)(u(ℓ)) ) ]

For a lognormal X, the expectation has a closed form. With c = b − a:

E[min(X+a, b)] = e^(μ+σ²/2)·Φ((ln c − μ − σ²)/σ) + a·Φ((ln c − μ)/σ) + b·[1 − Φ((ln c − μ)/σ)].

**Proposition (threshold rule).** At level ℓ, with h policy years still to come after the year of the claim, it is optimal to reimburse if and only if

X < x*_h(ℓ) = β·[V^h(u(ℓ)) − V^h(d(ℓ))].

*Proof.* The cost of reporting, β·V^h(u(ℓ)), does not depend on X. The cost of reimbursing, X + β·V^h(d(ℓ)), increases one-for-one in X. The two lines cross exactly once. x* is the **discounted price of the malus**, including every future claim and decision.

**Patterns to show numerically.**
- x* = 0 in the last year of the horizon.
- x* grows with the remaining horizon.
- x* falls near the top of the scale, where the malus is capped.
- x* is smallest at the bottom, where the floor at level 1 limits the value of the descent.

**Matrix form.** For a fixed threshold policy, V^n = c + β·P·V^(n−1), with an L×L transition matrix P. The infinite horizon is solved by value iteration and cross-checked by V = (I−βP)⁻¹c. The long-run level distribution is the left eigenvector of P for eigenvalue 1, cross-checked by power iteration.

**Several claims per year (P1).** We do both of the following:
- Report P(N ≥ 2 | N ≥ 1) at the estimated λ. This is about 3.6 % at λ ≈ 0.074.
- Solve an extended model where the year is split into M = 12 sub-periods. The state is (ℓ, k), with k the number of claims already reported that year. Decisions are taken claim by claim.

**Bonus protection.** The value at level ℓ is V without protection minus V with protection, where a protected claim leaves the level unchanged. We also give the equivalent annual amount (value divided by the annuity factor) and compare it with the price, which the user enters.

## 3. Scales and rules (verified 2026-11-25)

| Insurer | Levels | % of base | Up per claim | Down per claim-free year | Reimbursement | Protection | Source |
|---|---|---|---|---|---|---|---|
| Allianz Suisse, system T | 1–18 | 30 … 240 | +4 | −1 | 30 days after the settlement notice | level unchanged, 1 claim per period | General conditions, edition 06.2024, A4–A6 (same scale and +4/−1/30-day rules as ELVIA 01.2015) |
| Die Mobiliar | 0–24 | 35 … 250 | **+5 (verified)** | −1 | 30 days after payment | first claim per observation period | AVB Fahrzeugversicherung, edition 04.2022, art. 8 |
| BaloiseDirect (extra) | 0–24 | 30 … 270 | +4 | −1 | 30 days after knowledge of the settlement | first claim per period | Vertragsbedingungen 2025, A4 |
| System Z (scenario) | – | always 100 | – | – | – | – | ELVIA 01.2015 (no longer in the 06.2024 edition) |

Other rules:
- **Covers.** Liability and collision each have their own level. We model liability only.
- **Changing insurer.** The new insurer sets the level again from the claims history, which it obtains from the previous insurer. Changing insurer therefore does not erase claims, and the model assumes the history persists.

**Insurer benchmark (P2).** Allianz's advice page (allianz.ch, "Système bonus-malus") tells customers to add up the extra premiums until they are back at their former level, assuming no further claim, and compare that sum with the amount to pay. Its published examples are CHF 400 and CHF 1,600 at level T01, and CHF 5,750 at level T11. All three are reproduced exactly by

x^B1(ℓ) = Σ_{j=1..J} [π(R_j) − π(N_j)]

where R is the level path after reporting, N is the no-claim path, and J is the first year with R_j ≤ ℓ. This is our main benchmark. We also report a myopic rule (next year only) and "always report".

## 4. Data and estimation (P3)

- **Claims data.** freMTPL2freq/sev, OpenML 41214/41215: 678,013 French third-party-liability policies and 26,639 claim amounts.
  - We drop the documented low-IDpol block (IDpol ≤ 24,951). There, every policy has a claim and 97 % have no amount (see Wüthrich & Merz, 2023).
  - Exposure is capped at 1 year and claim counts at 4.
- **Frequency.** Closed-form Poisson MLE with exposure, λ̂ = ΣN/Σe, with standard error √(λ̂/Σe). Then a Poisson GLM with offset ln e using driver age, vehicle age, power, fuel and density.
  - The French BonusMalus variable is used only as a sensitivity check.
  - Checks: the intercept-only GLM equals λ̂; Pearson dispersion; negative binomial fit; an 80/20 out-of-sample calibration by decile.
  - The data record *reported* claims, so frequency is understated. A multiplier m ∈ [0.5, 2] lets the user correct this, and we show how sensitive the threshold is to it.
- **Severity.** Lognormal MLE in closed form on log-amounts, converted to CHF at the SNB annual EUR/CHF rate, with a repair-cost multiplier.
  - The data period is not documented, so the rate is an assumption.
  - We show the IRSA-IDA fixed-amount spikes and the share of large claims.
- **No Swiss public claim-frequency figure was found.** We state this explicitly.

## 5. Validation plan (P5)

| Item | Check |
|---|---|
| V1 | Hand calculation: 1 future year, B = 2,000, r = 2 %. Level 5 gives x* = (1/1.02)(1300−840) = CHF 450.98; level 1 gives (1/1.02)(920−600) = CHF 313.73 (to the cent). |
| V2 | Brute force with H = 3 and a 2-point severity. Enumerate all 2¹⁴ deterministic policies and every claim history. The DP value must equal the minimum, and the minimiser must have threshold structure. |
| V3 | Monte Carlo with 200,000 seeded histories under the optimal rule, B1, the myopic rule and always-report. Report means with CLT 95 % intervals and compare them with the analytical V. |
| V4 | Structural properties: zero in the last year, growth with the horizon, behaviour at both ends of the scale, X = 0 → reimburse, huge X → report. |
| V5 | λ̂ equals the intercept-only GLM; dispersion; out-of-sample deviance and calibration. |
| V6 | At most one claim per year vs the extended model; Poisson vs negative binomial; frequency multiplier. |
| V7 | Tornado chart of the threshold against frequency, discount rate, severity and scale (Allianz vs Mobiliar). |
| V8 | Invalid inputs: level outside the scale, negative amounts, horizon ≤ 0, r ≤ −100 %, non-numeric entries. Each must give a clear message, never a crash. |

**Main assumptions.**
- The observation period is aligned with the policy year.
- Frequency and severity are stationary.
- The base premium is constant in real terms.
- Liability cover only.
- The driver keeps the policy, or carries the claims history to another insurer, for H years.

**When not to rely on the tool:**
- accidents with injuries or large claims;
- legal questions (the accident must always be declared);
- scales that are not configured;
- drivers whose risk is very different from the data population.
