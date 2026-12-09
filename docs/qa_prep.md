# Q&A preparation

## 1. One version of the project only

The project is **this repository**. Every number in the app, the offline demo (`app/offline_demo.html`), the docs and the figures comes from the same pipeline (`make all`):

| Quantity | Value | Label |
|---|---|---|
| Claim frequency λ̂ | 0.07388 claims/year (95 % CI 0.0730–0.0748) | ESTIMATED |
| Claim size X | lognormal, μ = 6.7826, σ = 1.1284 (CHF), median ≈ CHF 882 | ESTIMATED |
| Hector | Allianz level 9, base CHF 2,000, claim CHF 3,800, 10 years, r = 2 % | ASSUMPTION |
| Hector's optimal threshold | CHF 4,575 → reimburse, saving ≈ CHF 775 (insurer rule CHF 3,040 → report) | ESTIMATED |
| Allianz rule of thumb | CHF 2,040 | DATA |
| Hand check (1 future year) | CHF 450.98 (level 5), CHF 313.73 (level 1) | – |

The claim X is the amount the insurer pays **net of the deductible** (the deductible is paid either way, so it does not enter the decision). An earlier draft (outside this repository) used λ = 0.1007, a deductible inside the model and a threshold of CHF 936.74. **Those numbers are obsolete and must not be quoted.**

## 2. "Why did λ go from 0.1007 to 0.0739?"

Short answer: 0.1007 is the **raw** freMTPL2 frequency; 0.0739 is the frequency **after cleaning a documented data error**.

- Raw table: 678,013 policies, 36,102 claims, 358,360 policy-years → λ̂ = 36,102 / 358,360 = **0.1007**.
- Sorted by policy ID, the file starts with a block (IDpol ≤ 24,951, 1.4 % of rows) in which **every** policy has a claim, with implied frequencies of 1.4 to 4.6 claims/year, and 97 % of these claims have no amount in the severity file. Wüthrich & Merz (2023, §13.1) state that these counts "do not seem to be correct".
- We drop this block, cap exposure at 1 year and claim counts at 4: **668,626 policies**, 26,121 claims, 353,560 policy-years → λ̂ = 26,121 / 353,560 = **0.0739**.
- Cross-check: rebuilding the counts from the severity file instead (Wüthrich & Merz's treatment) gives 0.0737, within 0.3 %. Wüthrich & Merz report 7.35 % after their own cleaning.

Effect on the result: the threshold is not very sensitive to λ (elasticity ≈ 0.06); the user can also scale λ with the under-reporting multiplier. Full log: `docs/data_sources.md` §3–4.

## 3. Questions likely in the Q&A (answers are in the Details tab)

- **Is ≤ 1 claim per year realistic?** P(N ≥ 2 | N ≥ 1) = 3.6 % at λ̂; the extended model (12 sub-periods, state (ℓ, k)) moves thresholds very little.
- **Poisson vs heterogeneity?** Pearson dispersion ≈ 1.7, negative binomial α = 1.65; using the NB claim probability changes the threshold little.
- **GLM?** Poisson GLM with offset ln e (driver age, vehicle age, power, fuel, density) gives the "driver profile" frequency in the app.
- **Long run?** Infinite horizon by value iteration, checked by the linear solve V = (I − βP)⁻¹c; stationary distribution = left eigenvector of P.
- **Other insurers?** Mobiliar (+5, 25 levels) and BaloiseDirect are configured; System Z (no bonus-malus) → always report.
- **Bonus protection?** Worth ≈ CHF 44/year at Hector's level vs CHF 50–100 price → not worth it.
- **Validation?** V1 hand calculation, V2 brute force over 16,384 policies, V3 Monte Carlo 200,000 histories, V4 structure, V8 invalid inputs.

## 4. Day-of-presentation checklist

1. On the presentation laptop, the day before: `make setup` (or `pip install -e .`), then `streamlit run app/streamlit_app.py`. Check that Hector's verdict shows CHF 4,575.
2. Backup without Python: double-click `app/offline_demo.html` (works offline, same model and numbers).
3. Last backup: screenshots of the three demo steps.
