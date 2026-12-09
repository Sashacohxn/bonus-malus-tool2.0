# Limitations, assumptions and when not to rely on the tool

> **Disclaimer.** This is an educational tool developed for an MSc course (HEC Lausanne). It is not insurance, financial or legal advice. Always declare an accident to your insurer. The tool only addresses the decision to **reimburse** an indemnity within the contractual deadline.

## When not to rely on the tool

- **Accidents with injuries** and **large claims** (tens of thousands of francs). Bodily-injury claims develop over years, and reserves are revised. The amount to reimburse is not known within 30 days.
- **Legal obligations.** The accident must always be declared. Hiding it is a breach of contract and can void the cover. The tool never suggests not declaring.
- **Insurers or scales not configured**, special contracts (fleets, leasing packages, young-driver products), or conditions that differ from the published general conditions. Check your policy and upload your own scale (YAML) if needed.
- **Drivers whose risk differs strongly from the data population** (new drivers, professional drivers, very high mileage), unless you adjust the claim frequency.
- **After the deadline** (30 days at Allianz, Mobiliar and BaloiseDirect). At Allianz the deadline runs from the settlement notice; check the wording for your insurer.
- **Collision (casco) claims.** We model liability only. Collision has its own level, and its claims distribution is not in our data.

## Modelling assumptions [ASSUMPTION]

| Assumption | Why | Effect / sensitivity |
|---|---|---|
| Observation period aligned with the policy year | simplicity (Allianz: 12 months ending 3 months before expiry) | a claim at the end of the year is charged one year later in reality; second-order effect through discounting |
| At most one claim per year (baseline) | tractable Bellman equation | fails in 3.6 % of claim years at λ̂; the extended model moves thresholds by ≤ 3.5 % (V6) |
| Base premium constant in real terms; stationary frequency and severity | no published tariff dynamics | the threshold scales with B; the discount rate is a real rate |
| The driver keeps the policy, or carries the claims history to a new insurer, for H years | Swiss insurers ask for the claims history; the new insurer sets the level again | if a new insurer were more lenient, the true threshold would be lower |
| Exchange rate: SNB 2025 annual average | the freMTPL2 collection year is undocumented | repair-cost multiplier; severity elasticity of x* ≈ 0.07 |
| Discount rate 2 % | user's opportunity cost | 0 % → CHF 4,999, 5 % → CHF 4,040 for Hector (tornado) |
| Protection price CHF 75/year | no insurer publishes a price; moneyland quotes CHF 50–100 | user input |
| Claims are reimbursed exactly at the indemnity paid (no fees or interest) | general conditions | – |
| The deductible is paid in both options | it cancels out of the comparison | X is the amount net of the deductible |

## Data limitations and biases

1. **French data, Swiss decision.** No public Swiss claim-frequency statistic was found (SVV/ASA, FINMA, BFS, insurers' reports, Swiss Re were searched). Claim frequency and severity therefore come from the French freMTPL2 portfolio. Swiss traffic, prices and claims practice differ. The repair-cost and frequency multipliers let the user adjust.
2. **Reported claims, not accidents (under-reporting).** French drivers also face a bonus-malus system and avoid reporting small claims (Walhin & Paris, 2000). So:
   - the observed frequency **understates** the true accident frequency;
   - observed amounts are **biased upwards**.

   A higher true frequency raises the threshold a little (elasticity ≈ 0.06). Use the multiplier m ∈ [0.5, 2].
3. **Unknown period and currency.** The data cover "mostly one year", which is not dated. Amounts are taken to be in EUR, which the source does not state.
4. **Data errors.** We drop a block of 9,387 policies whose claim counts are not credible, and we cap exposure and claim counts. See `data_sources.md` for row counts and alternative treatments; the corrected alternative (counts rebuilt from freMTPL2sev, as in Wüthrich & Merz) moves λ̂ by 0.3 %. Keeping the artefact block instead would raise λ̂ by 36 %.
5. **Conventional amounts.** About 45 % of claims sit at fixed IRSA-IDA conventional amounts. The lognormal is an approximation, but thresholds barely depend on severity.
6. **Heterogeneity.** The negative binomial fit shows large differences between drivers (α ≈ 1.65). A driver who just had a claim probably has a higher frequency than average; the posterior mean is about 2.4 × λ̂. The tool's portfolio default is a population average. Use the driver profile or your own estimate.

## What we do not claim

- We do not claim that the optimal rule beats the insurer's rule by much for typical drivers. It does not: see `benchmark_comparison.md`.
- We do not claim anything about how often Swiss drivers actually reimburse claims: no data was found.
- Results for Mobiliar's bonus protection rely on its guide pages, not on its general conditions (`mobiliar.yaml`, `todo_verify`).
