# Round 27762 — NFL reception-count dispersion

## Coach review

R27761 produced a useful clock comparison but had no authenticated in-game prices, possession data, or independent holdout; a score improvement against a weak baseline is not a betting edge. Earlier rounds too often recycled samples or waited on status. Drill a fixed equation on a distinct eligible historical target, register it before scoring, and keep the market claim separate. R27760's NHL work and R27761's clock comparison were already completed. The existing player-prop study already contains the requested market/side reliability splits and a forward recalibration protocol; this round did not reopen its forward cohort.

## Fixed B6 equation

The preregistration and look record were committed as `8fba610a8` before the data were scored. The fixed negative-binomial equation from the quant queue uses variance `mu + 0.15*mu²`; the comparator is Poisson with the identical mu, the mean receptions from the player's last eight recorded games, requiring at least five earlier games. No coefficients were fit or tuned. The three preselected events are 1+, 3+, and 5+ receptions. Historical weekly records for 2024 and 2025 yielded **9,634 player-games in 544 games** (4,749 and 4,885 by season), each scored at all three thresholds. The six source files span 2020–2025; early seasons supply previous games only. There were no duplicate player-game or player-week rows after eligibility filtering. Full counts and source hashes are in [results.json](results.json).

| Reception threshold | Metric | Poisson | Negative binomial | Difference | 95% game-cluster CI | Holm-adjusted p |
|---|---|---:|---:|---:|---|---:|
| 1+ | Brier | 0.141817 | 0.141085 | −0.000732 | [−0.001140, −0.000310] | 0.00240 |
| 1+ | Log loss | 0.454621 | 0.449555 | −0.005067 | [−0.007452, −0.002695] | 0.00240 |
| 3+ | Brier | 0.160582 | 0.158458 | −0.002124 | [−0.002794, −0.001481] | 0.00240 |
| 3+ | Log loss | 0.497437 | 0.488611 | −0.008825 | [−0.011273, −0.006523] | 0.00240 |
| 5+ | Brier | 0.099527 | 0.098416 | −0.001111 | [−0.001682, −0.000585] | 0.00240 |
| 5+ | Log loss | 0.324735 | 0.317684 | −0.007051 | [−0.009201, −0.005081] | 0.00240 |

Differences are candidate minus baseline; lower is better. The six bootstrap sign tests use 5,000 whole-game resamples, a fixed seed and Holm correction across all six; percentile intervals are unadjusted and do not account for players shared across games or week-level dependence. All six comparisons pass this within-study threshold. The adjusted p-value is limited by the finite bootstrap resolution. Descriptively, among candidate probabilities from 70% to under 90%, 1+ had 2,936 observations, mean prediction 81.73% and hit rate 80.86%; 3+ had 1,377, 79.42% and 80.03%; 5+ had 181, 75.05% and 75.14%. These are correlated, threshold-specific counts, not independent validation of a 70–90% selection rule.

The target seasons are held out from the fixed equation and each input mean uses earlier weeks only. The archive and general ideas have been exposed to prior research; this is not an independently blinded season. Weekly stat records select players with a recorded row, not a prospectively frozen roster: players missing a row, DNP/void behavior, selection of a listed contract and the timing or finality of historical data are not verified. Receptions and player role can be affected by injuries and schedule changes that the eight-game mean does not model. No timestamped contract lines, Kalshi asks, sizes, or fees were available. It is unknown whether this simple candidate improves on a real market or a stronger count model. **No promotion or live wiring.** The separate sealed `fwd_dec3_quant` outcomes were not accessed, and its gate was not checked.

## Scoreboard and parlay readiness

NFL reception threshold historical, conditional on weekly row: candidate log losses 0.449555 / 0.488611 / 0.317684 for 1+ / 3+ / 5+; model-vs-ask log loss and paper ROI at ask are unavailable. No priced paper 750x+ tickets were created or graded; joint probabilities, fills and paper hits are unavailable. Gross fair break-even is 0.1333% at 750x and 0.1000% at 1000x, before costs. This model comparison cannot establish either payout's EV. Other sports and market types retain the prior scoreboard results. The shared scoreboard has unrelated uncommitted changes; [SCOREBOARD_ENTRY.md](SCOREBOARD_ENTRY.md) contains this round's scoped update without staging those edits.

## Reproduction and integrity

`OPENBLAS_NUM_THREADS=1 python3 study.py` reproduces the fixed study using the hashed local files. Two synthetic tests cover prior-only rolling history, same-week duplicate exclusion, probability boundaries and Holm adjustment; they passed. There were no bets, orders, RFQs, live-DB accesses, protected-process changes, sealed-outcome reads, or production modifications. Disk was approximately 4.5 GB free at inspection, below the 25 GB threshold. This round made no bulky derived artifacts to compress, and no other process's files were deleted or archived.
