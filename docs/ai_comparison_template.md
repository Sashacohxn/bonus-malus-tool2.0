# AI comparison (course guideline 7): template

> **Status (2026-12-02):** any earlier AI answer (e.g. the CHF 936.74 threshold) was about the old version of the project (λ = 0.1007, deductible included) and is obsolete. Run the prompt below again in a fresh conversation and paste the answer verbatim, with the date.

> The team fills this in. **The AI's answer must be pasted verbatim by the team. It is not written or simulated here.**

## 1. Exact prompt to give a general AI assistant

Copy everything between the lines, unchanged, into a fresh conversation. Turn off memory and custom instructions, and do not upload files.

---
I live in Switzerland and my car is insured with Allianz Suisse. Their bonus-malus scale ("system T") has 18 levels, with premiums of 30, 34, 38, 42, 46, 50, 55, 60, 65, 70, 80, 90, 100, 120, 140, 160, 200 and 240 % of the base premium for levels 1 to 18.

The rules:
- After a claim-free year my level goes down by 1 (the minimum is level 1).
- Each claim the insurer pays moves me up 4 levels (the maximum is level 18).
- If I reimburse the amount the insurer paid within 30 days of the settlement notice, the claim does not affect my level.

I am at level 9 (65 %), and my base premium is CHF 2,000, so I pay CHF 1,300 per year. I damaged a parked car, and Allianz paid the owner CHF 3,800. I expect to keep insuring a car for another 10 years.

Should I reimburse the CHF 3,800 to keep my bonus, or let the insurer pay? Please give:
1. your recommendation;
2. the claim amount above which reporting would be better (my "threshold");
3. how you computed it, including your assumptions about future accidents and discounting;
4. whether buying bonus protection would be worth it for me.
---

## 2. Record of the answer

| Field | Value |
|---|---|
| Assistant and model (exact name / version) | |
| Interface (web, app, API) | |
| Date and time of the query | |
| Settings (memory off? web browsing on?) | |
| Full response (pasted verbatim, unedited) | |

## 3. Comparison with the tool

Fill in the tool's column from the app (Decision tab, Hector's default inputs) or from `docs/benchmark_comparison.md`.

| Item | AI assistant | Our tool | Same? / comment |
|---|---|---|---|
| Recommendation (reimburse / report) | | reimburse | |
| Threshold (CHF) | | CHF 4,575 (optimal), CHF 3,040 (Allianz rule, says report) | |
| Method used (rule of thumb? years counted? discounting?) | | dynamic programming over 10 years, r = 2 %, λ̂ = 0.074 | |
| Probability of further accidents considered? | | yes (λ̂ estimated by MLE on 668,626 policies) | |
| Ends of the scale (floor at 1, cap at 18) considered? | | yes | |
| Arithmetic errors found (list) | | – | |
| Bonus protection advice | | value ≈ CHF 44/year at level 9 vs price CHF 50–100 → not worth it | |
| Sources cited by the AI and whether they exist | | – | |

## 4. Discussion (team)

- Where did the AI agree with the tool, and why?
- Did it invent rules or numbers? Check them against the Allianz general conditions (06.2024, A4–A6).
- Which of the four channels (further claims, discounting, ends of the scale, horizon) did it ignore?
- What would a user lose by trusting the AI's answer? Quantify it with the tool's regret.
