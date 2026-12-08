# 4-minute presentation (non-specialist audience): outline

**Hook (0:00–0:30).** "You scratched a car: CHF 1,800. Do you call your insurer?" Ask the audience to raise their hands for "let the insurer pay" or "pay it myself".

**Problem (0:30–1:00).**
- Swiss insurers raise your premium level by 4 or 5 steps after a claim: +4 at Allianz, +5 at Mobiliar.
- You can cancel this by paying the claim back within 30 days.
- The insurer's own rule of thumb is to add up the extra premiums until you are back at your old level.
- That rule ignores how long you will keep driving, the chance of another accident, and the value of money over time.

**Demo (1:00–2:30).** Streamlit app (`streamlit run app/streamlit_app.py`); backup if Python fails: open `app/offline_demo.html` in any browser (same model, same numbers). Three steps only:
1. **Léa → reimburse.** Decision tab with the default inputs (Allianz level 5, CHF 2,000 base, CHF 1,800 claim, 10 years). Verdict: pay it yourself; threshold CHF 2,518; saving about CHF 718. (Select "Portfolio estimate" in card 4 to get exactly these numbers; the pre-selected driver profile, age 41–50, gives λ = 0.0724 and CHF 2,515 / 715.)
2. **The horizon stops this year → the decision flips.** Choose "Stopping at the end of this policy year": the advice becomes *let the insurer pay* (threshold 0), while the insurer's rule still says CHF 2,040, i.e. pay.
3. **The curve by level.** Thresholds tab: the optimal curve and the insurer's rule are close at the bottom of the scale and far apart near the top.

Everything else (bonus protection, scenarios, GLM, negative binomial, stationary distribution, infinite horizon, Baloise, System Z) stays in the "Details (Q&A)" tab and in `docs/qa_prep.md`, for questions only.

**Key insight (2:30–3:20).**
- Paying small claims yourself is clearly worth it: about CHF 375 over 10 years compared with always reporting.
- The insurer's rule gets most of that value for a typical driver (regret about CHF 23 over 10 years).
- It matters for drivers near the top of the scale, drivers with a short horizon, and frequent claimants.

**Limitations (3:20–4:00).**
- French claim data: there are no public Swiss statistics, and the data count reported claims only.
- Liability only.
- Not for injury accidents or large claims.
- Always declare the accident.
- An educational tool, not advice.
