# AI comparison (course guideline 7)

We asked two general AI assistants (ChatGPT and Claude), each with two prompts, the decision of our running example, Hector: Allianz level 9, base premium CHF 2,000, claim CHF 3,800, 10 years. The answers in section 5 are copied verbatim; only the layout of the tables (lost when copying from the web page) was tidied.

## 1. Protocol

- **Test 1, full information.** The full Allianz scale and rules are given in the prompt.
- **Test 2, realistic user.** The question as an ordinary driver would ask it, without the scale.

**Contamination check.** A first ChatGPT run was discarded: the assistant found and used the link to our own GitHub repository, so its answer simply repeated our results. All runs below are free of our own material: ChatGPT logged out in a private browser window, Claude in an incognito conversation (no memory, no history). No files were uploaded. Web search was on for both; none of the cited sources is our own site or repository.

| Run | Assistant | Interface and settings | Date |
|---|---|---|---|
| A | ChatGPT, free version (model name not displayed) | Web, logged out, private window | 10 Dec 2026 |
| B | ChatGPT, same | same | 10 Dec 2026 |
| C | Claude Opus 5.5 | claude.ai, incognito conversation | 10 Dec 2026 |
| D | Claude Opus 5.5 | same | 10 Dec 2026 |

## 2. Prompts

**Test 1 (runs A and D), full information**

> I live in Switzerland and my car is insured with Allianz Suisse. Their bonus-malus scale ("system T") has 18 levels, with premiums of 30, 34, 38, 42, 46, 50, 55, 60, 65, 70, 80, 90, 100, 120, 140, 160, 200 and 240 % of the base premium for levels 1 to 18.
>
> The rules:
> - After a claim-free year my level goes down by 1 (the minimum is level 1).
> - Each claim the insurer pays moves me up 4 levels (the maximum is level 18).
> - If I reimburse the amount the insurer paid within 30 days of the settlement notice, the claim does not affect my level.
>
> I am at level 9 (65 %), and my base premium is CHF 2,000, so I pay CHF 1,300 per year. I damaged a parked car, and Allianz paid the owner CHF 3,800. I expect to keep insuring a car for another 10 years.
>
> Should I reimburse the CHF 3,800 to keep my bonus, or let the insurer pay? Please give:
> 1. your recommendation;
> 2. the claim amount above which reporting would be better (my "threshold");
> 3. how you computed it, including your assumptions about future accidents and discounting;
> 4. whether buying bonus protection would be worth it for me.

**Test 2 (runs B and C), realistic user**

> I'm insured with Allianz in Switzerland, at bonus level 9, base premium CHF 2,000. Allianz just paid CHF 3,800 for an accident I caused. I'll keep my car about 10 years. Should I reimburse it to keep my bonus? Give a threshold and explain your calculation.

## 3. Comparison with the tool

| Item | A: ChatGPT, full info | B: ChatGPT, realistic | C: Claude, realistic | D: Claude, full info | Our tool |
|---|---|---|---|---|---|
| Recommendation | Reimburse ✓ | **Do not reimburse ✗** | Reimburse ✓ | Reimburse ✓ | Reimburse |
| Threshold (10 years) | CHF 4,860 | **CHF 1,600** | CHF 4,860 | ≈ CHF 4,530 | **CHF 4,575** |
| **Gap with the tool's threshold** | +285 (+6 %) | **−2,975 (−65 %)** | +285 (+6 %) | −45 (−1 %) | – |
| How the threshold is obtained | extra premiums over 10 years, simply added | extra premiums over 4 years vs *staying* at level 9 | same as A | extra premiums over 10 years, discounted | Bellman equation: discounted, future claims from data, optimal future decisions |
| Saving announced | CHF 1,060 | −CHF 2,200 (advises against) | CHF 1,060 | ≈ CHF 700 | **CHF 775** (expected) |
| Path without the accident | Correct: keeps going down | **Wrong: stays at level 9** | Correct | Correct | Correct |
| Horizon used | 10 years | **4 years** (time to return to level 9) | 10 years | 10 years | 10 years |
| Discounting | No | No | No ("barely changes the result") | **Yes, 2 %** (first premium undiscounted) | Yes, r = 2 % |
| Future claims | No | No | Mentioned, not computed | Estimated by judgement: +CHF 50–150 | Yes, λ̂ = 0.0739 by MLE |
| Arithmetic | Correct | Correct (the reasoning is wrong) | **Error at 5 years:** CHF 3,840 instead of 3,040 | Correct | Validated (hand, brute force, Monte Carlo) |
| Bonus protection | "Check whether you have it" | Not addressed | "Check your policy" | **Overvalued:** CHF 150–200/year, "roughly break-even" | Not worth it: value ≈ CHF 44/year vs price CHF 50–100 |
| Sources cited | allianz.ch, "Bamuk" | allianz.ch, Allianz conditions SMAA603 | allianz.ch (Bonusschutz), HelloSafe | None (claim rate 6 % and price 10–15 % not sourced) | Allianz SMAA603 (06.2024) and advice pages |

**Where the CHF 4,860 comes from.** Our model reproduces it exactly when discounting and future claims are switched off:

| What is included | Hector's threshold |
|---|---|
| Nothing (r = 0, no future claims), as in runs A and C | CHF 4,860 |
| + discounting, first premium paid at once (run D's convention) | ≈ CHF 4,534 |
| + discounting, first premium paid one year later (our convention) | CHF 4,445 (= 4,534 / 1.02) |
| + future claims (λ̂ = 0.0739) | **CHF 4,575** (+130) |

## 4. Discussion

**What the assistants do well.** With full information, Claude (run D) came very close to the tool: right decision, discounting included, and a threshold of about CHF 4,530 against CHF 4,575 (1 % apart; the gap is mainly a timing convention). It also estimated the effect of future claims (+CHF 50–150) in line with our +CHF 130. All runs knew the real Allianz rules (+4 levels, −1 per claim-free year, 30-day reimbursement). Runs A, C and D reached the right decision, with a correct path without the accident and the right horizon. Run B asked a relevant question (is CHF 2,000 the base or the actual premium?), and runs A and B noted that liability and collision have separate levels. We report this honestly.

**What a knowledgeable user must specify and check.**

- **The path without the accident.** Run B compared the accident path with *staying at level 9*, forgetting that without the accident Hector keeps moving down. That alone turns "repay" into "don't repay".
- **The horizon.** Run B counted only the four years needed to return to level 9, although the user said ten years.
- **Discounting.** Only run D discounted. Run C even stated that discounting "barely changes the result", whereas at 2 % it lowers the threshold by CHF 415, more than the effect of future claims.
- **Future claims.** No run computed them. Run C only noted that they widen the gap; run D guessed +CHF 50–150 (our model: +CHF 130).
- **Bonus protection.** Run D valued it at CHF 150–200 a year by multiplying the claim probability by the full malus, although it noted that small claims would be reimbursed anyway. Taking that into account, the tool finds about CHF 44 a year at level 9: not worth it at the CHF 50–100 quoted by moneyland.ch. Run D's inputs (6 % claim rate, price of 10–15 % of the premium) are not sourced.
- **Arithmetic.** Run C gave CHF 3,840 for a 5-year horizon instead of CHF 3,040, and concluded "roughly break-even" where the right answer is to report (the tool's 5-year threshold is CHF 2,991).

**What a user would lose.** The quality of the answer depends heavily on what the user already knows: with the full scale in the prompt, run D is close to the tool; asked naively, run B gives the wrong advice. Following run B costs Hector **CHF 775 in expectation**, the tool's expected saving from reimbursing. Runs A and C give the right decision for Hector but overstate the saving by 37 %, and they would wrongly advise reimbursing any claim between CHF 4,575 and CHF 4,860.

**None of the four thresholds is the tool's threshold.** The assistants add up extra premiums along one scenario; they do not solve the decision problem. Run D's ≈ CHF 4,530 is close only because discounting (applied) and future claims (guessed) partly offset each other.

**With good data and more information, AI gets very close.** Given the full scale and rules, run D came within 1 % of the tool. What the tool adds is exactly what the user would otherwise have to supply.

**What the tool adds.** The same answer every time; an explicit and correct path without the accident; discounting and future claims estimated from data; every level and every horizon at once (for Hector the advice flips at 7 years); and a validated solver.

## 5. Full answers (verbatim)

### Run A: ChatGPT, Test 1 (full information)

```text
Recommendation: reimburse the CHF 3,800
Based on Allianz Switzerland's published bonus-malus scale, reimbursing the claim is financially worthwhile if you keep the insurance for another 10 years and the CHF 2,000 is the base premium for the affected insurance coverage.
My estimated break-even threshold is:
Maximum claim amount worth reimbursing
CHF 4,860
Claim Allianz paid
CHF 3,800
Estimated future premium savings
CHF 4,860
Net benefit of reimbursement
CHF 1,060
Here's the calculation.
1. Allianz's bonus-malus system
According to Allianz's published Swiss tariff:
Your current bonus level is 9, corresponding to 65% of the base premium.
An at-fault accident increases your level by four steps.
Each subsequent claim-free year reduces it by one step.
Source: allianz.ch +1
Your premium progression would therefore be:
Without the accident: level 8 next year.
With the accident: level 13 next year.
The difference is substantial because you move from paying 60% to paying 100% of the base premium in the first year.
2. Calculate the additional premiums over 10 years
Your base premium is CHF 2,000.
The following table compares the two scenarios, assuming no further accidents and an unchanged base premium.
Year | No claim: level | Premium | Claim: level | Premium | Extra cost
1 | 8 (60%) | 1,200 | 13 (100%) | 2,000 | 800
2 | 7 (55%) | 1,100 | 12 (90%) | 1,800 | 700
3 | 6 (50%) | 1,000 | 11 (80%) | 1,600 | 600
4 | 5 (46%) | 920 | 10 (70%) | 1,400 | 480
5 | 4 (42%) | 840 | 9 (65%) | 1,300 | 460
6 | 3 (38%) | 760 | 8 (60%) | 1,200 | 440
7 | 2 (34%) | 680 | 7 (55%) | 1,100 | 420
8 | 1 (30%) | 600 | 6 (50%) | 1,000 | 400
9 | 1 (30%) | 600 | 5 (46%) | 920 | 320
10 | 1 (30%) | 600 | 4 (42%) | 840 | 240
Total | | 8,300 | | 13,160 | 4,860
The calculation is:
Extra premiums = 4,860
Net saving = 4,860 − 3,800 = CHF 1,060
In other words, reimbursing Allianz CHF 3,800 now should save you approximately CHF 1,060 over the next decade.
3. Important conditions to check
There are three things I would verify before paying:
Separate bonus levels: Allianz calculates bonus levels separately for liability insurance (Haftpflicht) and comprehensive collision insurance (Vollkasko). Make sure level 9 and the CHF 2,000 base premium refer to the coverage actually affected by this accident.
Bonus protection: Check whether your policy includes Bonus Protection (Bonusschutz). If it does, the accident might not increase your premium level.
Reimbursement deadline: Allianz's conditions provide for reimbursement within 30 days of the claim settlement notification to avoid the bonus-level increase. Confirm the deadline in your own policy. Bamuk +1
4. My conclusion
Reimbursement looks worthwhile
Metric | Amount
Claim reimbursement | CHF 3,800
Break-even threshold | CHF 4,860
Expected saving | CHF 1,060
Return on reimbursement | 27.9%
One important qualification: this assumes you remain with Allianz, have no further claims, and the base premium stays at CHF 2,000. It also excludes discounting future savings for the time value of money.
My advice: I would reimburse the CHF 3,800, provided the actual affected base premium is CHF 2,000 and Allianz confirms the four-level increase would otherwise apply.
You can also ask Allianz for a written calculation of the premium difference over the next four years, which is the period needed to recover your original bonus level.
```

### Run B: ChatGPT, Test 2 (realistic user)

```text
My conclusion: Don't reimburse CHF 3,800 — unless your actual premium calculation is different from the assumptions below.
Based on Allianz Switzerland's published bonus-malus scale, the estimated cost of losing your bonus level 9 over the next four years is only CHF 1,600 (assuming CHF 2,000 is your annual base premium).
That gives you a reimbursement threshold of approximately CHF 1,600, not CHF 3,800.
Let's work through the calculation.
1. What happens to your bonus?
According to Allianz Switzerland:
Every claim that affects the bonus increases your level by four steps.
Every subsequent claim-free year reduces it by one step.
Allianz allows you to reverse the increase by repaying the claim within 30 days of receiving the claim settlement notification. allianz.ch +1
Your progression would therefore be:
Year | Bonus level | % of base premium
Today | 9 | 65%
Year 1 | 13 | 100%
Year 2 | 12 | 90%
Year 3 | 11 | 80%
Year 4 | 10 | 70%
Year 5 | 9 | 65%
In other words, you would return to your original bonus level after four claim-free years. allianz.ch +1
2. Calculate the financial impact
Assuming CHF 2,000 is your annual base premium:
ANNUAL PREMIUM COMPARISON
Year | Without accident | With accident | Extra cost
1 | CHF 1,300 | CHF 2,000 | CHF 700
2 | CHF 1,300 | CHF 1,800 | CHF 500
3 | CHF 1,300 | CHF 1,600 | CHF 300
4 | CHF 1,300 | CHF 1,400 | CHF 100
Total | CHF 5,200 | CHF 6,800 | CHF 1,600
The calculation is:
2000 × [(100−65)+(90−65)+(80−65)+(70−65)] / 100 = CHF 1,600
3. Compare that with the CHF 3,800 claim
Repay Allianz now | CHF 3,800
Extra premiums over 4 years | CHF 1,600
Financial advantage of not repaying | CHF 2,200
Therefore:
If Allianz charges you CHF 3,800 to reverse the claim, don't do it.
If the repayment amount were below CHF 1,600, repaying would be financially attractive.
At CHF 1,600, you would be approximately indifferent.
4. Two important qualifications
First: Check what the CHF 2,000 represents.
My calculation assumes CHF 2,000 is the technical base premium before applying your 65% bonus factor.
If CHF 2,000 is actually your current annual bill after the bonus discount, the threshold changes to approximately CHF 2,462.
Second: Check which insurance component was affected.
Allianz calculates liability and collision bonus levels separately. Since you caused an accident, the relevant calculation should use the liability premium if Allianz paid the other party's damages. allianz.ch +1
5. What I would do
I'm not a financial advisor, but based on these numbers, I would keep the CHF 3,800 and accept the temporary premium increase.
One final thing: Allianz's published conditions specify a 30-day repayment window following notification of the claim settlement. So don't let that deadline pass while investigating the figures. SMAA603D.docx +1
One question that could materially change the answer: Is CHF 2,000 the base premium before your 65% bonus discount, or is it the actual annual amount you currently pay?
That distinction changes your reimbursement threshold from CHF 1,600 to approximately CHF 2,462.
```

### Run C: Claude Opus 5.5, Test 2 (realistic user)

```text
Yes, reimburse. Repaying makes sense for any claim up to about CHF 4,860. Your CHF 3,800 claim is well under that, so repaying saves you roughly CHF 1,060 over 10 years.

The scale

Allianz Suisse publishes its scale: level 9 is 65% of the base premium, level 13 is 100%, and level 1 is the floor at 30%. After a reported claim you move up 4 levels, and each claim-free year moves you down one level.
[hellosafe](https://hellosafe.ch/?p=121282)
[allianz](https://www.allianz.ch/de/privatkunden/ratgeber/mobilitaet/bonusschutz.html)

Premiums over 10 years (base CHF 2,000)

Year	Repay: level / %	Keep claim: level / %
1	8 / 60%	13 / 100%
2	7 / 55%	12 / 90%
3	6 / 50%	11 / 80%
4	5 / 46%	10 / 70%
5	4 / 42%	9 / 65%
6	3 / 38%	8 / 60%
7	2 / 34%	7 / 55%
8	1 / 30%	6 / 50%
9	1 / 30%	5 / 46%
10	1 / 30%	4 / 42%
Total	415% = CHF 8,300	658% = CHF 13,160

The extra premium if you keep the claim is 13,160 − 8,300 = CHF 4,860. That is your break-even point. Paying back CHF 3,800 avoids CHF 4,860 in extra premiums.

Assumptions and caveats

No further accidents. A second claim would make the gap even larger, because you'd be climbing from a higher level.
Base premium stays at CHF 2,000. It often drifts with the tariff or as the car ages. If you drop collision (Vollkasko) coverage later, only liability carries the bonus and the gap shrinks.
Shorter ownership lowers the threshold. Keeping the car 5 years instead of 10 gives a gap of about CHF 3,840, which is roughly break-even. Your bonus usually carries over to your next car, though, so the 10-year view is reasonable.
No discounting. At today's low Swiss interest rates, this barely changes the result.
Check your own policy. Make sure it uses this scale, has no bonus protection, and note the repayment deadline. Allianz usually sends a letter offering the repayment option with a time limit.

Sources:

[Allianz Suisse – Bonusschutz](https://www.allianz.ch/de/privatkunden/ratgeber/mobilitaet/bonusschutz.html)
[HelloSafe – Bonus-Malus Allianz](https://hellosafe.ch/?p=121282)
```

### Run D: Claude Opus 5.5, Test 1 (full information)

```text
1. Recommendation

Reimburse the CHF 3,800. If you let Allianz pay, your premiums over the next 10 years rise by about CHF 4,500 in present value (CHF 4,860 before discounting). That is roughly CHF 700 more than the claim.

2. Your threshold

About CHF 4,500. For damage below that, reimburse it. Above it, let Allianz pay. The exact figure depends on the discount rate:

Discount rate	Threshold
0 %	CHF 4,860
2 %	≈ CHF 4,530
3 %	≈ CHF 4,380
3. How I computed it

Two paths, starting from level 9 (premiums as % of CHF 2,000):

Year	Reimburse: level / %	Let Allianz pay: level / %	Extra cost
1 (2027)	8 / 60	13 / 100	CHF 800
2	7 / 55	12 / 90	700
3	6 / 50	11 / 80	600
4	5 / 46	10 / 70	480
5	4 / 42	9 / 65	460
6	3 / 38	8 / 60	440
7	2 / 34	7 / 55	420
8	1 / 30	6 / 50	400
9	1 / 30	5 / 46	320
10	1 / 30	4 / 42	240
Total			CHF 4,860

If Allianz pays, the claim puts you at level 13 (9 + 4) instead of level 8. You stay 5 levels behind until the reimburse path reaches the level-1 floor, and after that the gap starts to close.

Assumptions:

Discounting: 2 % per year, a bit above Swiss savings rates. Each premium is discounted from the start of its year. This gives a present value of about CHF 4,530.
Base premium: stays at CHF 2,000. If tariffs rise, the penalty is larger, which makes reimbursing look even better.
Future accidents: I assumed no further claims in the main calculation. A realistic claim rate of about 5–7 % per year pushes the threshold up slightly, by roughly CHF 50–150. A later claim lifts both paths by 4 levels, so the reimburse path reaches the level-1 floor later and the gap closes later. This also means you would face the same reimburse-or-not choice again, which is another reason to keep the decision rule simple.
Horizon: the comparison stops after 10 years. Any effect beyond that is ignored, which slightly understates the cost of reporting.

Practical point: pay within 30 days of the settlement notice. Confirm the amount and deadline in writing with Allianz first.

4. Bonus protection

It is probably not worth it for you unless it is cheap. Its value is the expected penalty it saves you each year:

Now (level 8): about 6 % claim probability × a penalty of about CHF 2,500–4,500 (but you would reimburse small claims anyway) ≈ CHF 150–200 per year.
Within a few years: a claim from level 1 only costs about 40 % of base, roughly CHF 800 in total. The protection is then worth only about CHF 50 per year.

Bonus protection is usually priced as a surcharge of about 10–15 % of the premium, which is CHF 120–200 now. That is roughly break-even today and a poor deal as you approach level 1. Ask Allianz for the exact surcharge and conditions, such as how many claims per year are covered and any minimum level required.

I'm not a financial advisor. Please check the exact rules in your policy terms (AVB) for system T.
```
