# IDEA-237: same-game correlation of ~80%-floor NBA leg hits by pair type (Fri Dec 4 2026, PT)
Paper only. Look 1 of this design. PREREG commit 2871b6465, scripts+deviation log 409a983ab. Files: PREREG.md, DEVIATIONS.md, score_nba.py, score_nhl.py, results_nba_primary.json, results_nba_sens22.json, results_nhl.json.

## Verdict (blunt)
- **The hunch is false.** Teammate points-points rho on TEST is **+0.022 [-0.019, +0.065]** (RC tetrachoric; Pearson +0.011). Pooled all seasons +0.019 [-0.003, +0.041]. Teammate same-stat is ~0 for pts/reb/ast/3PM, never negative. H1 FAILS (Holm p = 1.0).
- **Pre-registered pass test = NOT PASSED.** Typed rho beats flat .12 in log score only at k=10 (+0.0067 per set [+0.0028, +0.0104], Holm p = .005). At k=2, 3, 5 it is a tie (CIs span 0).
- **But the practical point stands:** flat .12 over-predicts long same-game stacks. All-hit obs/pred at k=10 is **0.78 [0.70, 0.86]** for flat vs **0.96 [0.86, 1.06]** for typed (k=5: flat 0.95 [0.90, 1.00], typed 1.01 [0.96, 1.06]). The Dec 1-3 live miss (.091 vs .174) is the same direction, though that sample is too short on its own.
- The reason is structure, not a negative teammate effect: almost all dependence is **same player, different stat (SP ~ +0.28)**. Every other pair type is within ~+/-0.05 of 0. A flat .12 puts too much on the many cross-player pairs and too little on SP pairs.

## Counterarguments first
1. Thresholds are fixed pre-game ~80% floors from my own mu/NB, not live Kalshi rungs or asks. Nothing here is priced; it says nothing about edge, only about dependence at a 80% hit level.
2. Legs exist only for players who played (scratched players would void on Kalshi). Early-exit injuries count as misses and are kept. This slightly raises tail dependence within a team in the real game but is not modeled.
3. The literal PREREG estimator (LIT) gave TM-S -0.17 and TM-D -0.09 (TEST: -0.15 [-0.33, -0.002]) while the Pearson residual correlation was +0.004/+0.02. That sign conflict is a marginal-miscalibration artifact; I switched to the residual-centred estimator (RC) before viewing any set score (DEVIATIONS D1). If you read the PREREG as written (LIT): H1 raw p=.049, Holm .245, so it still fails the Holm bar, and LIT typed beats flat at no k (k=10 +0.0026 [-0.0060, +0.0111]). LIT is a worse model: its o/p at k=10 is 1.26. RC is a post-hoc fix, so treat the RC-based typed > flat at k=10 as moderately, not strongly, supported.
4. The k=10 test uses random 10-subsets of ~20 legs/game, so sets are dense in SP pairs (a 10-leg set from 6-7 players always has same-player pairs). The no-SP variant cannot make k=10 sets at all and has only 902 sets at k=5 (typed-flat +0.0048 [-0.0007, +0.0103]), so I cannot say typed > flat for cross-player-only sets.
5. Marginals are recalibrated with a per-stat logit shift (TRAIN shift on TEST). TEST all-hit obs/pred for independence is 1.25 at k=10 mostly because of SP correlation, but part could be marginal drift (TEST hit rates: pts .818, reb .788, ast .811, 3PM .797 vs model mean .80).
6. Sets of one game are scored with 4 random subsets per game, clustered by game. Results at k=10 rest on 1,163 games; Monte Carlo noise (40k draws) is small next to the CI.
7. Shipped data/parlay_corr_v1.json (TM-S -0.039, TM-D -0.001, SP 0.257) was fit through 2026-10-20, so it overlaps TEST and is not a clean comparator. It also beats flat at k=10 (+0.0063 [+0.0003, +0.0121]). Its TM-S -0.039 is not supported by this analysis.

## Data and n
player_features.pkl (box scores), seasons 2023, 2024 = TRAIN, 2025 = TEST. mu = min_ewm10 (verified pre-game) x shrunk per-minute rate (last 25 prior games, K=150 min to running league rate), NB r per stat fit on TRAIN: pts 8, reb 20, ast 20, 3PM 12. Floor k with P(X>=k) closest to .80, kept if in [.74, .86]; min_ewm10 >= 28 and >=5 prior games.
- TRAIN: 53,029 legs, 2,389 games. TEST: 24,453 legs, 1,226 games (~20 legs/game). Pairs: TRAIN 60.8k SP, 65.5k TM-S, 180.9k TM-D, 78.3k OP-S, 217.2k OP-D; TEST 27.7k / 27.7k / 76.2k / 32.8k / 89.8k.
- Hit vs model p (TRAIN / TEST): pts .806/.818, reb .788/.788, ast .816/.811, 3PM .808/.797 (model mean ~ .80).
- Estimator: latent-Gaussian (tetrachoric), the dependence engine/sim.py applies (Gaussian copula, rho by relationship type). Primary RC = residual-centred pooled pair moment; Pearson/phi reported next to it. Game-clustered bootstrap, 2000 draws, seed 20261203, 95% percentile CI.

## Rho table by pair type (RC tetrachoric, pooled over stats; Pearson in brackets)
| type | TRAIN | TEST | pooled TRAIN+TEST |
|---|---|---|---|
| SP same player, cross-stat | 0.284 [0.264, 0.304] (ph .152) | 0.286 [0.254, 0.317] (ph .154) | 0.285 [0.268, 0.302] |
| TM-S teammate same stat | 0.008 [-0.010, 0.025] (ph .004) | 0.017 [-0.010, 0.046] (ph .008) | 0.010 [-0.004, 0.025] |
| TM-D teammate cross-stat | 0.047 [0.034, 0.061] (ph .023) | 0.042 [0.021, 0.066] (ph .021) | 0.046 [0.034, 0.058] |
| OP-S opponent same stat | 0.030 [0.016, 0.044] (ph .015) | 0.019 [-0.005, 0.043] (ph .009) | 0.026 [0.014, 0.040] |
| OP-D opponent cross-stat | 0.004 [-0.007, 0.015] (ph .002) | -0.014 [-0.031, 0.004] (ph -.007) | -0.001 [-0.010, 0.009] |

By stat (pooled, RC, selected). TM-S: pts|pts +0.019 [-0.003, 0.041] (TEST +0.022 [-0.019, 0.065]), reb|reb +0.004, ast|ast -0.007, 3PM|3PM +0.039 [-0.009, 0.086]. SP: pts|3PM **0.655** [0.628, 0.684] (mechanical: 3PMs are points), pts|reb 0.297, ast|pts 0.226, ast|reb 0.202, ast|3PM 0.141, reb|3PM 0.095. TM-D: ast|pts 0.089, ast|3PM 0.094, pts|reb 0.035, reb|3PM 0.032, ast|reb 0.018, pts|3PM 0.017. OP-S: pts 0.028, reb 0.033, ast 0.027. OP-D: pts|reb -0.018 [-0.034, -0.003]. Full cells in results JSON.
Sensitivity (min_ewm10 >= 22, ~34 legs/game, descriptive): same pattern. TEST SP 0.301, TM-S 0.002 [-0.014, 0.018], TM-D 0.026, OP-S -0.001, OP-D -0.014; TM-S pts|pts TEST -0.004 [-0.027, 0.019].

## Log score and obs/pred, TEST sets (4 random k-subsets per game, game-clustered)
Mean log-score difference per set, typed (TRAIN RC rhos) minus flat .12 [95% CI]; Holm family of 5 = {H1, k=2,3,5,10}:
| k | sets (games) | obs all-hit | pred: indep / flat / typed / shipped | typed - flat | Holm p |
|---|---|---|---|---|---|
| 2 | 4,904 (1,226) | .655 | .648 / .653 / .648 / .646 | -0.00003 [-0.00054, 0.00054] | 1.0 |
| 3 | 4,900 (1,225) | .528 | .520 / .539 / .528 / .523 | +0.00025 [-0.00079, 0.00125] | 1.0 |
| 5 | 4,856 (1,214) | .362 | .336 / .380 / .359 / .347 | +0.00045 [-0.00147, 0.00229] | 1.0 |
| 10 | 4,652 (1,163) | .142 | .113 / .183 / .148 / .130 | **+0.00672 [0.00280, 0.01040]** | **.005** |
obs/pred (sum y / sum p, CI): 
| k | indep | flat .12 | typed | shipped | typed-LIT |
|---|---|---|---|---|---|
| 2 | 1.011 [0.986, 1.035] | 1.002 [0.977, 1.026] | 1.009 [0.985, 1.034] | 1.013 | 1.017 |
| 3 | 1.015 [0.982, 1.049] | 0.979 [0.947, 1.012] | 0.999 [0.966, 1.033] | 1.010 | 1.020 |
| 5 | 1.079 [1.023, 1.135] | 0.953 [0.903, 1.002] | 1.011 [0.958, 1.063] | 1.044 | 1.079 |
| 10 | 1.253 [1.126, 1.384] | 0.777 [0.698, 0.858] | 0.961 [0.864, 1.061] | 1.088 [0.978, 1.201] | 1.262 |
Typed vs independence log score at k=10: +0.0049 [+0.0002, +0.0098]; flat vs independence -0.0019 [-0.0099, +0.0064] (flat is no better than ignoring correlation).

## NHL skater legs (V-237a), descriptive, TOO SHORT
Only 2026-27 box scores exist (335 games to Dec 3). TRAIN = date < Nov 15 (133 games, 2,533 legs), TEST = 127 games, 2,624 legs. Legs: SOG >= k (NB r from TRAIN) and points = 0 (NO), band [.74, .86]; hit TEST sog .821, pts-NO .808. RC tetrachoric (TRAIN / TEST): TM-S -0.023 [-0.065, 0.021] / +0.025 [-0.023, 0.077]; TM-D -0.045 / +0.003 [-0.055, 0.056]; OP-S -0.012 / -0.012; OP-D +0.032 / -0.030; SP too few pairs (40 / 61). Points-NO teammates TEST +0.121 [0.003, 0.241] (n 1,265 pairs, not replicated in TRAIN -0.010 [-0.187, 0.170]). NHL rho is ~0 everywhere within +/-0.06. Sets (508, 127 games): typed-flat k=10 +0.004 [-0.020, 0.027], k=5 +0.001; obs all-hit k=10 .144 vs indep .121, flat .191, typed .114. Not enough data to say anything beyond "close to independent, flat .12 over-predicts at k>=5 (o/p .75 at k=10)".

## Confidence
- TM-S points-points not negative, about 0 (|rho| < ~0.04): moderate-high (1,226 + 2,389 games, consistent across folds and filters).
- SP ~ +0.28, TM-D ~ +0.045 (small, consistent): moderate-high at the 80% floor level.
- Flat .12 over-predicts k=10 same-game all-hit; typed fixes it: moderate (CI on one design, RC estimator is a documented post-hoc fix, Dec 1-3 live data agrees in direction but n tiny).
- Carry-over to real Kalshi rungs / asks / NHL: low.

## Recommended builder rho set (PAPER ONLY, no live code or data/parlay_corr_v1.json changed)
Gaussian-copula latent rho by relationship type, with SP split by stat pair:
- SP: pts|3PM 0.65, pts|reb 0.30, ast|pts 0.23, ast|reb 0.20, ast|3PM 0.14, reb|3PM 0.10 (single-number SP fallback 0.28).
- TM-S: 0.00 (do NOT use negative; CI [-0.004, 0.025]). 3PM|3PM could be 0.04 but CI includes 0.
- TM-D: 0.045 (ast|pts 0.09, ast|3PM 0.09, others 0.02-0.035).
- OP-S: 0.025. OP-D: 0.00.
- Do not use flat 0.12 for same-game stacks; if one number is required, ~0.04 averaged over all pair types is closer to the data, but the typed set is better. For 10+ leg same-game stacks the main error is the flat assumption, not a hidden negative teammate effect. Shipped parlay_corr_v1 values are close on SP (0.257) but TM-S -0.039 and TM-D -0.001 disagree with this data (+0.01, +0.046).
- Next (not done): confirm on live graded legs once >= ~500 same-game k>=5 sets accumulate; one look only.
