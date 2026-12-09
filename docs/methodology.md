# Methodology

This document derives everything the tool computes:
- the model and the proposition, with its proof;
- the properties of the threshold;
- the extended model and the matrix form;
- the estimators;
- a worked numerical example that can be checked by hand.

Code references point to `src/bmtool/`.

## 1. Decision problem

Hector caused an accident. He **declares** it, as the law and the contract require, and the insurer pays the injured party an amount X. The insurer pays X net of any deductible, since the deductible is paid in both options. Within the contractual deadline he can do one of two things:

- **Report** (do nothing). The insurer keeps the claim, and his bonus level rises by s levels at the next observation date.
- **Reimburse X.** The claim is cancelled for bonus purposes, and his level follows the claim-free path.

At Allianz the deadline is 30 days after the settlement notice (general conditions A5.2). Mobiliar and BaloiseDirect also allow 30 days. The decision is taken claim by claim, without knowing whether another claim will follow.

## 2. Notation and units

| Symbol | Meaning | Unit | Label |
|---|---|---|---|
| ℓ ∈ {1,…,L} | bonus level (internal numbering; Mobiliar and Baloise print 0…24) | – | DATA |
| p(ℓ) | premium of level ℓ, in % of the base premium | % | DATA |
| B | base premium (the 100 % level) | CHF/year | ASSUMPTION (user input) |
| π(ℓ) = B·p(ℓ)/100 | annual premium | CHF/year | – |
| s | levels added per reported claim (Allianz 4, Mobiliar 5, Baloise 4) | levels | DATA |
| u(ℓ) = min(ℓ+s, L) | level after a reported claim | – | DATA |
| d(ℓ) = max(ℓ−1, 1) | level after a claim-free year | – | DATA |
| λ | at-fault claim frequency | claims/year | ESTIMATED |
| q = 1 − e^(−λ) | probability of at least one claim in a year | – | – |
| X ~ LN(μ, σ²) | amount paid by the insurer | CHF | ESTIMATED |
| r, β = 1/(1+r) | discount rate, discount factor | %/year, – | ASSUMPTION |
| H | future policy years after the year of the claim | years | ASSUMPTION |
| Vⁿ(ℓ) | expected discounted cost of the next n policy years, starting at level ℓ at the start of a year | CHF | – |

**Indexing.** We count *remaining* years, with V⁰ = 0. The brief's V_t, with t = 1..H and V_{H+1} = 0, is the same object: V_t = V^{H−t+1}.

## 3. Timing within the year

1. At the start of the year the driver is at level ℓ and pays π(ℓ).
2. During the year, at most one at-fault claim occurs, with probability q. This is the baseline model; section 7 relaxes it.
3. At settlement, X is known. The driver reports or reimburses. A reimbursed amount counts in the year it occurs, **undiscounted relative to that year's premium**. This convention assumes the premium and the settlement fall in the same policy year.
4. At the end of the year the level becomes u(ℓ) if a claim was reported, and d(ℓ) otherwise.

**Observation period.**
- Allianz observes claims over 12 months ending three months before expiry.
- Mobiliar counts claims reported up to 4 months before the end of the year.

We align the observation period with the policy year. The effect is that a claim late in the policy year is charged one year later in reality, which only shifts the discounting slightly.

## 4. Bellman equation

V^n(ℓ) = π(ℓ) + (1 − q)·β·V^(n−1)(d(ℓ)) + q·E[ min( X + β·V^(n−1)(d(ℓ)),  β·V^(n−1)(u(ℓ)) ) ],   V⁰ ≡ 0.

Reading the equation:
- The driver pays the premium.
- With probability 1 − q there is no claim, and they continue from d(ℓ).
- With probability q a claim of amount X occurs, and they choose the cheaper option.
  - Reimbursing costs X now and continues from d(ℓ).
  - Reporting costs nothing now and continues from u(ℓ).

The code is `model.solve_finite`, which runs backward induction for n = 1, …, H.

### 4.1 Closed-form expectation (lognormal)

Let a = β·V^(n−1)(d(ℓ)) and b = β·V^(n−1)(u(ℓ)), and set c = b − a. Then

min(X + a, b) = X + a if X ≤ c, and b otherwise.

So

E[min(X+a, b)] = E[X·1{X ≤ c}] + a·P(X ≤ c) + b·P(X > c).

For ln X ~ N(μ, σ²) and c > 0, write Φ for the standard normal cdf:

- P(X ≤ c) = Φ((ln c − μ)/σ)
- E[X·1{X ≤ c}] = e^(μ+σ²/2)·Φ((ln c − μ − σ²)/σ)

The second formula follows from completing the square:

∫₀^c x·f(x) dx = e^(μ+σ²/2)·P(Z ≤ (ln c − μ − σ²)/σ).

If c ≤ 0, the minimum is always b. In the code this is `LognormalSeverity.expected_min`. It is tested against a 2-million-draw Monte Carlo in `tests/test_model.py`.

## 5. Central result (TA point P1)

**Proposition.** Consider a year at level ℓ followed by h further policy years. It is optimal to reimburse a claim of amount X if and only if

X < x*_h(ℓ) = β·[ V^h(u(ℓ)) − V^h(d(ℓ)) ].

**Proof.**
- The cost of reporting, C_R = β·V^h(u(ℓ)), **does not depend on X**: once reported, the claim is paid by the insurer, and only the future level changes.
- The cost of reimbursing, C_P(X) = X + β·V^h(d(ℓ)), is strictly increasing in X with slope 1.
- Hence C_P(X) < C_R if and only if X < C_R − β·V^h(d(ℓ)) = x*_h(ℓ).
- There is exactly one crossing point. Both options cost the same at X = x*. ∎

**Interpretation.** x* is the **discounted price of the malus**: the expected present value of everything that changes between starting next year at u(ℓ) rather than d(ℓ). That includes higher premiums, but also the changed consequences of every possible future claim and of the driver's own future optimal decisions.

**Two remarks.**
1. x* depends on the claim distribution only through future claims. The current claim amount does not enter x* at all.
2. Because report − reimburse = x* − X, the saving from following the rule is |x* − X|. The app reports this number.

**Properties** (verified numerically in V4, `docs/validation_report.md`):

1. **Last year.** When h = 0, V⁰ = 0, so x*₀ = 0. When no future premium can change, reporting is free.
2. **One future year.** x*₁(ℓ) = β·[π(u(ℓ)) − π(d(ℓ))], because V¹ = π: in the last year the driver always reports, so its cost is just the premium.
3. **Horizon.** x* increases with h up to about 20 years. With λ > 0 it then converges with tiny wiggles, of at most about one centime (CHF 0.011 at λ̂); these are explained in the validation report. With λ = 0 it is exactly non-decreasing: x*_h equals the discounted deterministic surcharge truncated at h, a sum of non-negative terms.
4. **Ends of the scale.**
   - *Top.* From level L − s + 1 upwards, u(ℓ) = L and the malus is truncated. The threshold falls towards the top. At ℓ = L the only cost of reporting is losing one step of descent.
   - *Bottom.* At ℓ = 1 the claim-free path stays at level 1 (the floor), so reimbursing saves less. The threshold is lowest at level 1.

## 6. Matrix form, infinite horizon and long-run distribution

### 6.1 Policy evaluation

Fix a threshold policy x(ℓ): reimburse if X < x(ℓ). Write F(x) = P(X < x). The policy defines an L×L transition matrix P and a cost vector c:

- P(ℓ, d(ℓ)) = (1 − q) + q·F(x(ℓ))
- P(ℓ, u(ℓ)) = q·(1 − F(x(ℓ)))
- c(ℓ) = π(ℓ) + q·E[X·1{X < x(ℓ)}]

Then, as matrix-vector products,

Vⁿ = c + β·P·V^(n−1).

This is `model.evaluate_policy`. It evaluates the benchmark rules and computes regrets. Evaluating the optimal thresholds this way reproduces the Bellman values to 1e-8, which checks the two implementations against each other.

### 6.2 Infinite horizon

The Bellman operator T is a **contraction** of modulus β < 1 in the sup norm: ‖TV − TW‖ ≤ β‖V − W‖, because min(·,·) and expectations are non-expansive. By Banach's fixed-point theorem, value iteration V ← TV converges to the unique fixed point (`model.solve_infinite`). We stop when the sup-norm change falls below 1e-9 CHF. For the resulting stationary policy we solve the linear system (I − βP)V = c as a cross-check.

### 6.3 Long-run distribution (eigenvectors)

Under a stationary policy the level is a Markov chain with transition matrix P. The chain is irreducible on the levels it reaches and aperiodic, since level 1 has a self-loop. Its stationary distribution w solves wP = w with Σw = 1. That is, w is the **left eigenvector of P for eigenvalue 1**, an eigenvalue that exists because P is stochastic. We compute it with `numpy.linalg.eig` on Pᵀ and cross-check it by power iteration w_(k+1) = w_k·P.

The long-run average premium is Σ w(ℓ)·π(ℓ). For each strategy it is reported in `figures/stationary_distribution.png`.

## 7. Extended model: several claims per year (TA points P1, P4)

The baseline allows at most one claim per year. With N ~ Poisson(λ), it fails in a fraction

P(N ≥ 2 | N ≥ 1) = (1 − e^(−λ) − λe^(−λ)) / (1 − e^(−λ))

of the years with a claim. This is **3.6 %** at λ̂ = 0.0739.

To relax the assumption we split the year into M sub-periods (default M = 12). Each sub-period has claim probability ρ = 1 − e^(−λ/M), so the yearly count is Binomial(M, ρ), which tends to Poisson(λ). The within-year state is (ℓ, k): the level at the start of the year and the number k of claims **already reported** this year.

- W_M(ℓ, k) = β·V^(n−1)(f(ℓ, k))
- W_m(ℓ, k) = (1 − ρ)·W_(m+1)(ℓ, k) + ρ·E[ min( X + W_(m+1)(ℓ, k),  W_(m+1)(ℓ, k+1) ) ]
- Vⁿ(ℓ) = π(ℓ) + W_0(ℓ, 0)

Next year's level f is:
- without protection: f(ℓ, 0) = d(ℓ), and f(ℓ, k) = min(ℓ + s·k, L) for k ≥ 1;
- with protection: f(ℓ, 1) = ℓ, and f(ℓ, k) = min(ℓ + s·(k−1), L) for k ≥ 2.

The same proof gives a threshold W_(m+1)(ℓ, k+1) − W_(m+1)(ℓ, k), which now depends on when in the year the claim occurs and on k. With M = 1 the model reduces exactly to the baseline, which is tested.

**Result.** At λ̂ the first-claim threshold moves by at most CHF 105 (3.5 %) across levels. The expected cost under the baseline rule, simulated in a Poisson world, is within simulation noise of the extended-optimal rule (V3, V6).

## 8. Bonus protection

Protection keeps the level unchanged after (at most) one claim per period. In the baseline model this means u(ℓ) is replaced by ℓ. Its value is

- **value** = V^H(ℓ) without protection − V^H(ℓ) with protection;
- **equivalent annual amount** = value / ä_H, where ä_H = Σ_(t=0)^(H−1) β^t is the annuity-due factor.

Both value functions use *optimal* reimbursement decisions. Because the driver can still reimburse small claims, protection is only worth the extra cost of the *large* claims it covers.

The net value includes the price paid every year. The price is a user input [ASSUMPTION]: no insurer publishes one, and moneyland.ch quotes "around CHF 50 to 100 per year".

## 9. Benchmarks

| Rule | Threshold | Source |
|---|---|---|
| **B1** insurer | Σ_(j=1)^J [π(R_j) − π(N_j)]. R and N are the paths after reporting and after reimbursing, with no further claim, and J = min{j : R_j ≤ ℓ} (back at the former level) | Allianz advice page. It reproduces Allianz's three published examples exactly. |
| B1_full | same sum, but until R_j = N_j (the paths rejoin) | the brief's formulation (§4.8) |
| B2 myopic | π(u(ℓ)) − π(d(ℓ)) | – |
| B3 | 0 (always report) | – |

**Regret.**
- Ex ante: V_rule − V_opt, computed exactly by the matrix form.
- Per claim: E[|X − x*|·1{X between x_rule and x*}], computed in closed form with the partial expectations of section 4.1 (`analysis.per_claim_regret`).

**Decomposition** (`docs/benchmark_comparison.md`). Starting from B1, we add one effect at a time:
1. count all the years until the paths rejoin;
2. truncate at the horizon;
3. discount;
4. add the probability of further claims, which gives the optimal threshold.

When λ = 0 the optimal threshold equals the truncated, discounted B1_full exactly. This is tested.

## 10. Estimation

### 10.1 Claim frequency: closed-form MLE with exposure

Policy i is observed for eᵢ years (its exposure) and reports Nᵢ ~ Poisson(λeᵢ) claims, independently across policies. The log-likelihood is

ℓ(λ) = Σᵢ [Nᵢ·ln(λeᵢ) − λeᵢ − ln Nᵢ!].

The score is ℓ'(λ) = ΣNᵢ/λ − Σeᵢ, which is zero at

**λ̂ = ΣNᵢ / Σeᵢ**   (claims per policy-year).

The second derivative ℓ''(λ) = −ΣNᵢ/λ² < 0 confirms a maximum.

The Fisher information is I(λ) = E[−ℓ''] = Σeᵢ/λ. By the asymptotic normality of the MLE,

se(λ̂) = √(λ̂/Σeᵢ),   95 % CI: λ̂ ± 1.96·se.

**Result:** λ̂ = 0.07388 claims per year, with 95 % CI [0.07298, 0.07478]. It is based on 26,121 claims over 353,560 policy-years.

### 10.2 Poisson regression

We model λᵢ = exp(xᵢ'b) with offset ln eᵢ, so that E[Nᵢ] = eᵢ·exp(xᵢ'b). The features are:
- driver-age bands;
- vehicle-age bands;
- power class;
- fuel;
- ln(population density).

The French `BonusMalus` coefficient is excluded: it encodes past claims under another system. It is used only in a sensitivity fit.

The fit is by maximum likelihood, using IRLS (statsmodels). With only an intercept, the score equation is Σ(Nᵢ − eᵢe^(b₀)) = 0, so e^(b₀) = λ̂ exactly. The two estimates agree to 8e-14.

### 10.3 Overdispersion and the negative binomial

- The Pearson statistic Σ(Nᵢ − μ̂ᵢ)²/μ̂ᵢ/(n − p) is about 1.7. A Poisson model would give 1.
- The NB2 model, N | Λ ~ Poisson(Λe) with Λ ~ Gamma(mean λ, variance αλ²), gives α̂ ≈ 1.65. The likelihood-ratio statistic against Poisson is about 1,040.
- **Implication.** Individual frequencies differ a lot from driver to driver. By Gamma–Poisson conjugacy, a driver who just had one claim in one year has posterior mean (1/α + 1)/(1/(αλ̂) + 1) ≈ 0.17, more than twice λ̂.
- The threshold rises with frequency, but slowly: elasticity ≈ 0.06. So this changes Hector's threshold by about +CHF 160, not his decision.
- For the population-average driver, the NB also lowers the probability of a claim year to q = 1 − (1+αλ)^(−1/α), because claims concentrate on fewer drivers. The DP solved with this q is reported in the validation report (V6).

### 10.4 Severity: lognormal MLE

With yⱼ = ln xⱼ ~ N(μ, σ²), the MLE is μ̂ = ȳ and σ̂² = (1/n)Σ(yⱼ − ȳ)². The asymptotic standard errors are σ̂/√n and σ̂/√(2n).

A gamma fit is clearly worse: its log-likelihood is about 7,470 lower. The QQ-plot (`figures/severity_qqplot.png`) shows a good fit in the body, flat steps at the IRSA conventional amounts, and a heavier tail. Converting to CHF at rate k shifts μ by ln k (σ is unchanged), and so does the repair-cost multiplier.

## 11. Worked example by hand (Hector)

Hector is at Allianz level 9 (65 %), base premium CHF 2,000, so he pays CHF 1,300 a year. Allianz paid CHF 3,800 for his claim.

Inputs:
- Allianz system T, B = CHF 2,000, r = 2 % (β = 1/1.02).
- λ̂ = 0.07388, so q = 1 − e^(−0.07388) = 0.07122.
- μ = 6.7826 and σ = 1.1284 (CHF). The median claim is CHF 882 and the mean CHF 1,668.

Premiums at the relevant levels:

| Level | 1 | 4 | 5 | 7 | 8 | 9 | 12 | 13 | 17 |
|---|---|---|---|---|---|---|---|---|---|
| % | 30 | 42 | 46 | 55 | 60 | 65 | 90 | 100 | 200 |
| π (CHF) | 600 | 840 | 920 | 1,100 | 1,200 | 1,300 | 1,800 | 2,000 | 4,000 |

**(a) One future year.** x*₁(9) = β·(π(13) − π(8)) = (2,000 − 1,200)/1.02 = **CHF 784.31**. The validation report checks the same formula at levels 5 and 1 (V1): (1,300 − 840)/1.02 = CHF 450.98 and (920 − 600)/1.02 = CHF 313.73.

**(b) Two future years.** Hector's claim happens now, and he keeps the policy for two more years.

We first need V²(8) and V²(13), using V¹ = π.

- At level 8: d = 7, u = 12.
  - a = β·π(7) = 1,100/1.02 = 1,078.43 and b = β·π(12) = 1,800/1.02 = 1,764.71, so c = 686.27.
  - P(X ≤ 686.27) = Φ((ln 686.27 − 6.7826)/1.1284) = Φ(−0.223) = 0.4119.
  - E[X·1{X ≤ c}] = 1,667.78·Φ(−0.223 − 1.1284) = 147.31.
  - E[min] = 147.31 + 1,078.43·0.4119 + 1,764.71·0.5881 = 1,629.36.
  - V²(8) = 1,200 + (1 − 0.07122)·1,078.43 + 0.07122·1,629.36 = **2,317.67**.
- At level 13: d = 12, u = 17.
  - a = 1,764.71 and b = 4,000/1.02 = 3,921.57, so c = 2,156.86.
  - P(X ≤ c) = Φ(0.792) = 0.7858 and E[X·1{X ≤ c}] = 614.28.
  - E[min] = 614.28 + 1,764.71·0.7858 + 3,921.57·0.2142 = 2,840.89.
  - V²(13) = 2,000 + 0.92878·1,764.71 + 0.07122·2,840.89 = **3,841.35**.
- Threshold: x*₂(9) = β·(V²(13) − V²(8)) = (3,841.35 − 2,317.67)/1.02 = **CHF 1,493.81**.

With only two years left, Hector should therefore *report* his CHF 3,800 claim. The program gives exactly the same numbers (`solve_finite(…, 2)`).

**(c) Ten future years (the app's default).** Backward induction over ten years gives x*₁₀(9) = **CHF 4,575**, so he should *reimburse*.
- Expected discounted cost if he reports: β·V¹⁰(13) = CHF 12,669. If he reimburses: 3,800 + β·V¹⁰(8) = CHF 11,894. The saving is CHF 775 = 4,575 − 3,800.
- Allianz's rule of thumb (B1) gives (100−60)+(90−55)+(80−50)+(70−46)+(65−42) = 152 % of 2,000 = **CHF 3,040**. It says *report*: the opposite advice.

**(d) Simpler approach and when the difference matters.** For Hector the two rules disagree, because his claim falls between B1 (CHF 3,040) and the optimal threshold (CHF 4,575): following the insurer's rule would cost him about CHF 775 in expected value. More generally:
- with a long horizon, B1 is too low in the middle and upper part of the scale, so it makes drivers report claims that are cheaper to reimburse;
- with a short horizon, B1 is too high: in the last year it still says to reimburse up to CHF 3,040 at level 9, while the optimum says report.

`docs/benchmark_comparison.md` quantifies for whom the difference matters.

## 12. Link with the course (Mathematics for Economics and Finance)

| Course concept | Where it is used |
|---|---|
| Random variables, Poisson and lognormal distributions, expectations of functions of random variables (ch. 4) | claim counts, claim amounts, E[min(X+a, b)] in closed form (§4.1) |
| Maximum likelihood and its properties: consistency, asymptotic normality, Fisher information (§5.7.1) | λ̂ = ΣN/Σe and its standard error (§10.1); lognormal MLE (§10.4) |
| Law of large numbers and central limit theorem (§5.5) | Monte Carlo validation: convergence of the sample mean, 95 % CI mean ± 1.96·sd/√n (V3) |
| Eigenvalues and eigenvectors (§2.4) | long-run level distribution = left eigenvector of P for eigenvalue 1 (§6.3) |
| Dynamic programming and the Bellman equation (ch. 7) | finite-horizon backward induction, threshold proposition, value iteration and contraction (§4–6) |
| *Beyond the course (independently researched)* | Poisson regression with offset, negative binomial regression, Gamma–Poisson credibility |
