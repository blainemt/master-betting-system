# Round 27772 — linebacker tackle-count dispersion

## Head-coach review

R27771 improved one QB passing-yard score against a weak normal baseline, but it used exposed history and no actual prices; that overlapping quarterback sample is now closed. Earlier rounds repeatedly recycled outcomes or treated gate checks as progress. This round takes a different defensive target, fixes the comparison before scoring and reports the limits rather than calling a historical model win a betting edge. The six ideas considered are in the preregistration; only the tackle-count equation was tested.

## Result

The [preregistration](PREREG.md) and planned shared-ledger look were committed as `7826f23ba` before reading 2024–25 outcomes. The IDEAS_BANK prop-distribution idea is tested with a fixed negative-binomial variance of μ + 0.15μ² against a Poisson baseline with the same μ. For players listed as linebackers, μ is the mean of the previous eight recorded regular-season appearances, requiring at least five. The target is solo tackles plus tackle assists; no current-game outcomes are used in the forecast.

The sample has **4,873 player-games in 544 games**: 2,200 observations in 2024 and 2,673 in 2025. No duplicated player/game or player/week rows were found after eligibility filtering. The two seasons were excluded from equation fitting, and each input is prior-only; the historical archive was already exposed, so this is not a blinded prospective holdout.

| Threshold | Metric | Poisson | Negative binomial | Difference | 95% game-cluster CI | Holm p |
|---|---|---:|---:|---:|---|---:|
| 3+ tackles | Brier | 0.186008 | 0.182391 | −0.003617 | [−0.004639, −0.002554] | 0.000800 |
| 3+ tackles | Log loss | 0.556512 | 0.540817 | −0.015695 | [−0.021126, −0.010225] | 0.000800 |
| 6+ tackles | Brier | 0.132856 | 0.131365 | −0.001491 | [−0.002765, −0.000246] | 0.021996 |
| 6+ tackles | Log loss | 0.438550 | 0.423081 | −0.015470 | [−0.020416, −0.010560] | 0.000800 |

Differences are candidate minus baseline; lower is better. All four comparisons survive the preregistered Holm correction. Intervals are unadjusted 95% percentile intervals from 5,000 whole-game bootstrap draws; centered two-sided p-values have finite-draw resolution. Whole-game clustering preserves dependence within each game but does not separately handle repeated players or common week shocks. The 0.15 dispersion was fixed rather than tuned, and the prior-mean Poisson is a weak comparator.

Among candidate probabilities in the inclusive 70–90% band, 3+ had **1,053** observations with **81.77%** mean prediction and **81.29%** hits; 6+ had **295** observations with **75.46%** mean prediction and **78.31%** hits. These are descriptive, correlated rows, not independent validation of a selection rule. A recorded appearance does not establish a pregame roster, playing-time forecast, listed contract or void rules. Historical stat receipt times were not authenticated. No matched Kalshi prices, fees, size or fills were available, so market log loss, paper ROI and executable edge are unknown. **No promotion or live wiring.**

## Custody and next drill

The [scoreboard entry](SCOREBOARD_ENTRY.md) gives the thresholds and available calibration; the shared scoreboard also received that entry, but already had unrelated working-tree edits and is not staged by this round. No priced 750x+ tickets or paper hits were created. Gross break-even is 0.1333% at 750x and 0.1000% at 1000x before costs; this study cannot establish either EV. The next valid test needs prospectively frozen player availability, contract settlement rules, independently captured exact-side Kalshi asks and a nonoverlapping eligible look.

[Study code](study.py), [results](results.json), and the shared planned and scored ledger records preserve the method, source hashes, counts and all comparisons. Reproduce with `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 research/codex_buckwild_2026-11-17/round_27772/study.py`; source files may change. Two synthetic checks cover prior-only inputs, duplicate exclusion, probability boundaries and Holm adjustment. The prepared lane R76 preregistration was already scored in R27771; no new forward preregistration was opened. No fwd_dec3 gate check, sealed outcome, live database, protected process, placement code or real-bet data was accessed.

Disk was about 21 GB free, below the 25 GB trigger; this round created no bulky derived files to compress. No files were deleted.
