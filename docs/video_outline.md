# 3-minute mathematical video: outline

**Goal:** show the mathematics: a Markov chain on levels, the Bellman equation, the threshold proposition and its proof, the estimation, and one key figure.

| Time | Visual | Narration (key points) |
|---|---|---|
| 0:00–0:20 | Hector's situation: level 9, CHF 1,300/year, a CHF 3,800 claim | "Reimburse or let the insurer pay? The accident is declared either way. The only question is whether to pay the money back within 30 days." |
| 0:20–0:50 | Allianz scale (18 levels, 30–240 %); arrows −1 / +4; floor and cap | **Markov chain on levels**: d(ℓ) = max(ℓ−1, 1), u(ℓ) = min(ℓ+4, 18). Claims arrive as Poisson(λ), so q = 1 − e^(−λ) per year. |
| 0:50–1:30 | Bellman equation written step by step | Vⁿ(ℓ) = π(ℓ) + (1−q)βV^(n−1)(d) + q·E[min(X + βV^(n−1)(d), βV^(n−1)(u))]. Backward induction from V⁰ = 0. The lognormal expectation has a closed form. |
| 1:30–2:00 | Two cost lines against X: a flat one (report) and a 45° one (reimburse) | **Proposition and proof**: the reporting cost does not depend on X, and the reimbursing cost rises one-for-one with X. One crossing point gives x* = β[V(u) − V(d)], the discounted price of the malus. |
| 2:00–2:25 | λ̂ = ΣN/Σe; likelihood curve; CI | **MLE with exposure** on 668,626 policies: λ̂ = 0.0739 (CI 0.0730–0.0748). The intercept-only GLM reproduces it. Lognormal severity by MLE. Link to the course: §5.7.1, and the LLN/CLT for the Monte Carlo check. |
| 2:25–2:50 | Key figure: `thresholds_by_level_allianz_t.png` (optimal vs Allianz rule) | The threshold is 0 in the last year, grows with the horizon, peaks below the cap, and is lowest at the floor. Hector: x* = CHF 4,575 > 3,800, so reimburse. The Allianz rule says CHF 3,040: report, the opposite decision. |
| 2:50–3:00 | Validation icons (V1 to the cent, brute force over 16,384 policies, 200,000 simulations) | "Checked by hand, by brute force and by simulation." |

**Equations to show on screen:** the Markov transitions, the Bellman equation, x* with its two-line proof, λ̂ and se(λ̂), and the stationary distribution wP = w (one sentence on eigenvectors, §2.4).
