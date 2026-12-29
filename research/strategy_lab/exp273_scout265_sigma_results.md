# Exp 273 — Scout #265 CBB total sigma vs total level on Kalshi ladders — results (6:27 PM PT Dec 9 2026)
Spec exp273_SPEC_scout265_sigma_total.md (sha256 9bef003c…b252, hash-locked 6:26 PM PT before any run). Script hash + one crash-fix NOTE in exp273_SHA256.txt. JSON: exp273_scout265_sigma_results.json. Exploratory, in-sample, n_days 8 (TOO SHORT).
Data: Exp 267 ladders (latest recorder run 0-3h pre-tip), 367 CBB games Dec 1-8 with a total fit; 3,957 far NO legs (|X-T_fit| >= 8), all 3,957 Kalshi-settled (0 excluded, 0 GETs needed; settle_status, no cap). T terciles cut at 143.48 / 151.58.
| cell | HIGH-T | LOW-T | HIGH-LOW, 95% game-cluster CI |
|---|---|---|---|
| P1 all far NO legs (e, c) | +0.04 (1,349 legs/122 g) | -0.32 (1,418/123) | **+0.37 [-5.06, +5.95]** |
| P2 one leg per game | -2.77 | +2.00 | -4.77 [-16.08, +6.20] |
| P3 above-T tail (under cushions) | +4.95 | -0.83 | +5.79 [-0.53, +12.00] |
| P4 below-T tail | -4.26 | +0.38 | -4.63 [-12.19, +2.86] |
- D1 Kalshi fitted sd DOES scale with T: slope +0.052 pts sd per pt of T [0.041, 0.063] (n 367; tercile means 15.88 / 17.06 / 16.86).
- D2 realized sd of final - T_fit: HIGH 15.08 vs LOW 17.02, diff -1.94 [-4.97, +1.24] (wrong direction for "sd scales", CI includes 0). Mean resid -1.78.
- B1 books, season 2027 closes (1,665 games): resid sd Q5 17.77 vs Q1 16.65, diff +1.11 [-0.95, +3.27]; quintiles 16.65 / 17.03 / 17.43 / 14.92 / 17.77 (not monotonic).
- **Verdict: INCONCLUSIVE** by the locked rule (P1 > 0 but CI spans 0; P2 opposite sign). No forward ledger, no spec curve. The P3/P4 split (above-T up, below-T down) mirrors the above/below price-structure pattern already seen in Exps 267/272, so it is not evidence for the sigma story.
- Strongest counterargument: 8 dates, 245 games in the two terciles; tercile of T is confounded with tempo/early-season uncertainty; Kalshi's sd slope could be right (2024-25 books rose 15.3->17.4). Confidence that a total-scaled-sigma edge exists on Kalshi: low.
- m: 6 cells.
