# Limitations, assumptions and when not to rely on the tool

> **Disclaimer.** This is an educational tool developed for an MSc course (HEC Lausanne). It is not insurance, financial or legal advice. Always declare an accident to your insurer. The tool only addresses the decision to **reimburse** an indemnity within the contractual deadline.

For each limitation we say what it is, **why we did not (or could not) remove it**, and **how much it matters**. Numbers are for the running example (Hector: Allianz level 9, base premium CHF 2,000, claim CHF 3,800, 10 years), whose optimal threshold is CHF 4,575.

## 1. Data

**1.1 French data for a Swiss decision.**
- *The limit.* Claim frequency and claim size are estimated on 668,626 French policies (freMTPL2), not on Swiss drivers. Traffic, repair prices and claims practice differ.
- *Why we did not fix it.* We could not: no public Swiss claim-frequency data exists. We searched SVV/ASA, FINMA, the Federal Statistical Office, insurers' annual reports and Swiss Re. Data from another European country would not be Swiss either.
- *How much it matters.* Little. Halving or doubling the frequency moves Hector's threshold only between CHF 4,511 and 4,694; doubling claim sizes gives CHF 4,730. His decision never changes. The user can adjust the frequency and a repair-cost multiplier.

**1.2 Reported claims, not accidents (under-reporting).**
- *The limit.* French drivers also have a bonus-malus and avoid reporting small claims. The data therefore understate how often accidents happen, and overstate the average claim size.
- *Why we did not fix it.* We could not: the unreported accidents are, by definition, not in any dataset. This is exactly the behaviour our tool models.
- *How much it matters.* Little: the threshold rises only slowly with frequency (elasticity ≈ 0.03 for Hector). The sidebar has a frequency multiplier from ×0.5 to ×2 to test it.

**1.3 Liability only, no collision (casco) cover.**
- *The limit.* The tool models third-party liability. Damage to your own car is not included.
- *Why we did not include it.* Our data contain liability claims only, so we have no data to estimate collision claims. Also, at Allianz collision has its own bonus level, so it is a separate decision.
- *How much it matters.* It is outside the scope: the tool answers the liability question only.

**1.4 Removed policies (data errors).**
- *The limit.* We removed 9,387 policies (1.4 % of the data).
- *Why we removed them.* Their claim counts are clearly wrong: every one of them has a claim, at 1.4 to 4.6 claims per year against 0.07 for everybody else, and 97 % of those claims have no amount. The reference textbook on this dataset (Wüthrich & Merz, 2023) flags the same block.
- *How much it matters.* Very little: the other standard correction (rebuilding the counts from the claim-amount file) gives the same frequency within 0.3 %. Keeping the wrong rows would overstate the frequency by a third.

**1.5 Fixed conventional amounts.**
- *The limit.* About 45 % of the claims are fixed amounts from French inter-insurer agreements, which the lognormal distribution fits only roughly.
- *Why we kept the lognormal.* It fits the bulk of the data far better than the alternative we tested (gamma), and it gives a closed formula.
- *How much it matters.* Little: the threshold depends very little on claim size (see 1.1).

## 2. Model

**2.1 At most one claim per year.**
- *The limit.* The main model ignores a second claim in the same year.
- *Why we kept it.* It keeps the Bellman equation simple (state = level and years left), as our TA suggested, on condition that we check it. We did: we also built the full model, which splits the year into 12 months and remembers the claims already reported.
- *How much it matters.* Little: a second claim follows the first in only 3.65 % of cases, and the full model moves the thresholds by at most CHF 105 (Hector: CHF 4,580–4,590). See validation V6.

**2.2 Every driver has the average frequency (by default).**
- *The limit.* Drivers differ a lot, and someone who just had a claim is probably riskier than average (about 2.4 times).
- *Why we did not impose it.* The right frequency depends on the person, so we let the user choose: portfolio average, a driver profile (age, car, region) or their own number.
- *How much it matters.* Moderately: at 2.4 times the average, Hector's threshold is CHF 4,734 instead of 4,575, same decision.

**2.3 Constant base premium.**
- *The limit.* We assume tariffs do not change over time (in real terms).
- *Why we did not model it.* No insurer publishes how its tariffs will evolve.
- *How much it matters.* Little: the threshold is simply proportional to the base premium, which the user enters.

**2.4 Discount rate of 2 %.**
- *The limit.* The rate is a choice, not an estimate.
- *Why.* It is each person's own opportunity cost, so it cannot be estimated for everybody. The user can change it.
- *How much it matters.* Little: Hector's threshold is CHF 4,999 at 0 % and 4,040 at 5 %, same decision.

**2.5 The horizon is entered by the user.**
- *The limit.* How many years the driver keeps the policy is the input that moves the threshold most.
- *Why.* Only the driver knows when they will sell the car or stop driving. Making the answer depend on it is the point of the tool.
- *How much it matters.* It is the input that matters most, on purpose: with 6 years left instead of 10, Hector's advice flips.

**2.6 Observation period = policy year.**
- *The limit.* At Allianz the period that counts ends 3 months before the policy's renewal; we align the two.
- *Why.* It keeps the model in whole years.
- *How much it matters.* Very little: a late claim is charged one year later in reality, which only changes discounting.

**2.7 Changing insurer.**
- *The limit.* We assume the claims history follows the driver.
- *Why.* That is Swiss practice: the new insurer asks for it and sets the level again.
- *How much it matters.* If a new insurer were more lenient, the true threshold would be lower.

## 3. Rules and prices

**3.1 Price of bonus protection (CHF 75 a year).**
- *The limit.* The price is an assumption.
- *Why.* No insurer publishes it; moneyland quotes CHF 50–100. The user can enter their own price.
- *How much it matters.* For Hector, protection is worth about CHF 44 a year, so it is not worth buying even at CHF 50.

**3.2 Mobiliar rules.**
- *The limit.* They come from Mobiliar's guide pages, not from its general conditions.
- *Why.* The general conditions were not available to us. Allianz, our main case, comes from its official conditions.

**3.3 Special contracts.**
- *The limit.* Fleets, leasing packages and young-driver products are not covered.
- *Why.* Their rules are not published.

## 4. When not to rely on the tool

- **Accidents with injuries** and **large claims** (tens of thousands of francs): the final amount is not known within 30 days.
- **After the deadline** (30 days at Allianz, Mobiliar and BaloiseDirect).
- **Legal questions.** The accident must always be declared; the tool never suggests hiding it.
- **Your insurer or scale is not configured**, or your contract differs from the published conditions.

## 5. What we do not claim

- For a typical driver low on the scale with a long horizon, the insurer's rule of thumb is almost as good as ours. The optimal rule matters most higher on the scale and with short horizons (see `benchmark_comparison.md`).
