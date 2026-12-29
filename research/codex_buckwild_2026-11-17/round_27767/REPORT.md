# Round 27767 — NFL reception-and-yardage joint probability

## Coach review

R27766 improved receiving-yard scores against a weak normal comparison but substantially overstated some low-yardage floors and had no matched market prices. Earlier rounds repeatedly reused exposed samples, hopped windows or reported gate status as progress. Proper parlay research needs joint probabilities, honest calibration and a real priced forward test. The six ideas considered are in the prereg; only the fixed same-player joint equation was tested.

## Result

Registration was committed as `fe09c89ce` before this joint was scored. For recorded WR/TE/RB appearances, the fixed pair is **3+ receptions AND 40+ receiving yards by the same player**. Reception and yardage marginals use the prior eight recorded appearances, minimum five, with the previously studied fixed negative-binomial and gamma formulas. A Gaussian copula with latent correlation 0.15 is compared with multiplying the same marginals. The correlation was fixed in advance, not estimated from this test. The two-leg adaptation tests the joint idea in backlog B-SCI-03; it does not score or amend the sealed forward quant cohort.

The 2024–25 test contains **6,677 player-games in 544 games**: 3,370 in 2024 and 3,307 in 2025. There were no duplicate player-game or player-week rows after initial eligibility. Both marginal formulas and these player-game records were examined in earlier rounds, including R27762 and R27766. The joint event is a new target for this comparison, but the archive is exposed, not an independently blinded holdout. Inputs use only earlier player-weeks and the tested seasons were held out from the fixed equation.

| Metric | Independence | Copula | Copula − independence | 95% game-cluster CI | Holm-adjusted p |
|---|---:|---:|---:|---|---:|
| Brier | 0.172667 | 0.170227 | −0.002441 | [−0.002769, −0.002118] | 0.000400 |
| Log loss | 0.586024 | 0.567800 | −0.018223 | [−0.020152, −0.016374] | 0.000400 |

Both preregistered comparisons survive Holm; lower is better. Percentile intervals use 5,000 whole-game bootstrap resamples and are unadjusted; the two-sided centered bootstrap p-values have finite-draw resolution. Clustering does not separately capture repeated players across games or common week shocks.

**Calibration is still poor.** The joint occurred in **29.47%** of appearances, compared with a mean **19.56%** from independence and **20.78%** from the copula. The marginal 3+ reception forecast averaged 48.19% versus 48.38% observed; 40+ yards averaged 29.27% versus 31.90%. An improved joint score can reflect marginal error as well as dependence; it does not prove that 0.15 is the correct latent correlation. Because 40+ yards often co-occurs with 3+ receptions, independence is a weak comparator for this pair. No threshold, coefficient, or follow-up variant was chosen after seeing this result.

Weekly records condition on appearances and do not establish pregame contract availability, DNP/void rules, source receipt times, or actual settlement terms. No timestamped single-leg or combo asks, fills, or fees were matched; the result cannot establish a market edge or ticket EV. **No promotion or live wiring.** A separately registered and genuinely forward, priced test is needed for any such claim.

## Scoreboard and custody

NFL same-player reception/yardage joint on exposed history: copula log loss **0.567800**, Brier **0.170227**; independence **0.586024 / 0.172667**; calibration **20.78% predicted vs 29.47% observed**. Market log loss and paper ROI at ask are unavailable. No 750x+ paper ticket or paper hit was created or graded; fill and ticket joint probability are unavailable. Gross fair break-even is 0.1333% at 750x and 0.1000% at 1000x before fees. The shared scoreboard already contained unrelated working-tree changes; the scoped entry is saved separately and appended to the working copy without including other edits in this round's commit.

Reproduce with `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 research/codex_buckwild_2026-11-17/round_27767/study.py`. Synthetic tests check prior-only means, duplicate-week exclusion, deterministic copula integration and Holm. Exact values and source hashes are in [results.json](results.json). No sealed outcomes or forward gate were checked; no live DB, real-bet data, protected process, betting or placement code was touched. Available disk fluctuated between approximately 5.8 and 21 GB, below the 25 GB trigger; this round produced no bulky derived files to compress and did not delete or archive another process's files.
