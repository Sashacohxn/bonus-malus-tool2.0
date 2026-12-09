# Literature and documentary sources

Each reference below was checked on 2026-11-25 (publisher page, Crossref record or DOI). No reference has been added without verification.

## Academic references

| Reference | Verified identifier | How we use it |
|---|---|---|
| Lemaire, J. (1995). *Bonus-Malus Systems in Automobile Insurance*. Kluwer Academic Publishers (Huebner International Series on Risk, Insurance and Economic Security, vol. 19). | ISBN 0-7923-9545-X; DOI 10.1007/978-94-011-0631-3 | Standard reference on bonus-malus systems: Markov-chain representation of the levels, stationary distribution, and the "hunger for bonus" (drivers who pay small claims themselves). It is the framework for our matrix form and long-run analysis. |
| Lemaire, J. (1977). "La soif du bonus". *ASTIN Bulletin* 9(1–2), 181–190. | DOI 10.1017/S051503610001148X | First dynamic-programming treatment of the optimal claiming decision under a bonus-malus system (Belgian system). It is the direct ancestor of our threshold rule. |
| De Pril, N. (1979). "Optimal claim decisions for a bonus-malus system: a continuous approach". *ASTIN Bulletin* 10(2), 215–222. | DOI 10.1017/S0515036100006528 | Optimal claim thresholds in continuous time; supports the threshold structure we prove. |
| Walhin, J.-F. & Paris, J. (2000). "The true claim amount and frequency distributions within a bonus-malus system". *ASTIN Bulletin* 30(2), 391–403. | DOI 10.2143/AST.30.2.504642 | Shows that observed (reported) claim frequencies and amounts are distorted by the hunger for bonus. This is the basis for our under-reporting discussion and frequency multiplier. |
| Zacks, S. & Levikson, B. (2004). "Claiming strategies and premium levels for bonus malus systems". *Scandinavian Actuarial Journal* 2004(1), 14–27. | DOI 10.1080/03461230110106444 | Optimal claiming strategies and their effect on premium levels (metadata verified). |
| Denuit, M., Maréchal, X., Pitrebois, S. & Walhin, J.-F. (2007). *Actuarial Modelling of Claim Counts: Risk Classification, Credibility and Bonus-Malus Systems*. Wiley. | ISBN 978-0-470-02677-9; DOI 10.1002/9780470517420 | Poisson and mixed-Poisson (negative binomial) claim-count models with exposure, Gamma–Poisson credibility, and bonus-malus systems. Ch. 5 "Efficiency and Bonus Hunger" (pp. 217–258) covers optimal claiming thresholds. Ch. 9 analyses the French bonus-malus system. |
| Charpentier, A., David, A. & Elie, R. (2017). "Optimal claiming strategies in bonus malus systems and implied Markov chains". *Risks* 5(4), 58. | DOI 10.3390/risks5040058 (open access) | Recent treatment of optimal claim thresholds and the Markov chains they imply. It supports our combination of the threshold rule with the stationary distribution. |
| Noll, A., Salzmann, R. & Wüthrich, M. V. (2018, revised 2020). "Case Study: French Motor Third-Party Liability Claims". SSRN working paper 3164764. | DOI 10.2139/ssrn.3164764 | Reference case study on freMTPL2freq: Poisson GLM with offset, capping of exposure and claim counts, out-of-sample Poisson deviance. Crossref dates it 2018; some sources cite it as 2020. |
| Wüthrich, M. V. & Merz, M. (2023). *Statistical Foundations of Actuarial Learning and its Applications*. Springer (open access, CC BY 4.0), ch. 13.1. | DOI 10.1007/978-3-031-12409-9 | Documents the data issues of freMTPL2: wrong claim counts for low IDpol, exposure censoring, implausible counts. It justifies our cleaning steps. |

## Insurer and institutional documents

The insurer and institutional documents (Allianz Suisse, Mobiliar and BaloiseDirect general conditions, the Allianz advice pages, OpenML and CASdatasets, the SNB data portal) are listed with URLs and retrieval dates in `docs/data_sources.md`.

## Sources documenting the need and existing alternatives (course guideline 2)

| Source | What it documents | Type |
|---|---|---|
| Allianz Suisse, *Système bonus-malus* advice page (allianz.ch, page dated 2026-10-12) | It is "not always wise" to report small claims, and liability claims can be reimbursed. It gives a premium-evolution rule of thumb with a worked example. | **Problem + existing alternative 1** (insurer rule of thumb) |
| Comparis, *Selbstbehalt* (25.03.2022) and *Bonusschutz* (28.05.2025) pages, comparis.ch | Small claims can be worth paying yourself; weigh the claim against the cost of a higher level. Worked example: 40 % → 80 % over four years. | **Problem + existing alternative 2** (comparison-site guidance) |
| VZ VermögensZentrum, car insurance guide (vermoegenszentrum.ch, modified 2026-11-19) | Moving from 30 % to 50 % on a CHF 2,000 base premium raises the premium from CHF 600 to CHF 1,000. Most providers protect only one claim. | **Problem** (size of the malus) |
| TCS, *Zusatzleistungen* guide (tcs.ch) | Rule of thumb: pay smaller claims yourself, especially if they barely exceed the deductible. Bonus protection usually covers one claim a year. | **Existing alternative 3** (consumer-organisation rule of thumb) |
| moneyland.ch, *Bonusschutz* and *Vollkasko* guides (2026) | Paying the claim yourself is named as the alternative to bonus protection. Bonus protection typically costs "around CHF 50 to 100 per year". | **Existing alternative 4** (bonus protection) and price information |
| Stiftung Warentest, *Rückstufungsrechner* (test.de, 17.11.2026) | A break-even calculator for the **German** system. No Swiss calculator was found. | **Existing alternative 5** (calculator, other country) |
| Zurich (AVB 08/2025) and Visana/TSM (02/2026) | Products *without* a bonus-malus level: the premium is unchanged after a claim. | **Existing alternative 6** (products without the problem) |

**What each alternative does well and where our tool adds value:**
- *The insurer's rule (Allianz)* is simple and transparent, and it is right for most drivers in the lower half of the scale. It ignores the horizon, discounting and further claims, and it stops summing too early. Our regret maps show for whom this matters.
- *The comparison sites and the TCS* give good qualitative advice but no level-specific number.
- *Bonus protection* removes the decision for one claim per year. Our tool prices it, and finds it worth about CHF 44 per year at Hector's level at the estimated frequency.
- *Stiftung Warentest's calculator* is the closest tool, but it covers the German system only.

**Documented facts vs assumptions vs untested claims.**
- *Documented facts:* the scales, the 30-day deadlines, the insurer rule and its examples, and the data issues.
- *Assumptions:* everything labelled [ASSUMPTION] in the app and listed in `limitations.md`.
- *Untested claims:* how often Swiss drivers actually reimburse claims. We found no Swiss statistic, and we make no claim about it.
