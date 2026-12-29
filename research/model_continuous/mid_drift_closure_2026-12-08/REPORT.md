# REPORT: IDEA-263 mid drift toward calibrated model p (paper only)

PREREG commit 4448a802e (sha256 dbb917c9...4328, verified unchanged before scoring). Scored 2026-12-08 ~3:25 PM PT.
Data: `research/forward_tracker/log.jsonl` (primary; has cal_p). `data/leg_prob_sidecar.jsonl` snapshot rows are copies of it. Secondary: quote-time `snap_*.parquet` (model_p only, no cal_p).
Bootstrap: game-clustered (game_id), 2,000 draws, seed 20261203. All slices cover 6 days (Dec 3-8), so every row is TOO SHORT on days.

## Counterarguments first
1. The only formal pass (NCAAB) comes from wide books. 42.6% of NCAAB eligible legs have a first spread > 10c. On wide books closure 0.535 equals its placebo 0.528 (pure mean reversion of a noisy first mid). On clean books (spread <= 10c at first and last, pre-declared S1) closure is -0.004 [-0.024, 0.015].
2. NCAAB same-model_generated runs are about 1 h long (median 1.04 h), so there is little time for real information to arrive.
3. NBA/NHL cal_p is ask-anchored (w = 0.13 / 0.35 on the model, rest on the ask). NBA eligible legs are 92% wide-spread (median first spread 14c).
4. The forward tracker only logs legs with max(model_p, cal_p) >= 0.70, a selected high-probability pool.
5. NBA (15 games) and NHL (36 games) are far below the 100-game bar.

## Primary (tracker, cal_p target, same model_generated, |cal_p_first - mid_first| >= .05)
| Sport | Legs | Games | Median span h | Closure [95% CI] | P1 Exp201 const placebo | Closure - P1 [95% CI] | P2 other-leg cal placebo | Pass |
|---|---|---|---|---|---|---|---|---|
| NBA | 248 | 15 | 14.5 | 1.050 [1.025, 1.213] | 0.657 [-0.063, 0.955] | 0.393 [0.086, 1.242] | 0.415 | NO (<100 games, wide books) |
| NCAAB | 1,249 | 196 | 1.04 | 0.339 [0.246, 0.416] | 0.277 [0.186, 0.354] | 0.063 [0.045, 0.080] | 0.194 | Literal YES, overturned by S1 |
| NHL | 90 | 36 | 7.0 | 0.936 [-0.093, 1.216] | 0.274 [0.116, 0.478] | 0.662 [-0.251, 0.981] | 0.146 | NO (<100 games, CI incl. 0) |
| NFL | 0 | 0 | - | not in tracker | | | | n/a |

## Pre-declared sensitivities
| Block | Sport | Legs | Games | Closure [95% CI] | P1 | Closure - P1 [95% CI] |
|---|---|---|---|---|---|---|
| S1 clean book (spread <= 10c) | NCAAB | 710 | 176 | -0.004 [-0.024, 0.015] | -0.005 | 0.001 [-0.006, 0.009] |
| S1 clean book | NHL | 47 | 29 | 0.625 [-0.202, 1.381] | 0.091 | 0.533 [-0.260, 1.278] |
| S1 clean book | NBA | 19 | 9 | n < 20 | | |
| S2 span >= 3 h | NCAAB | 252 | 38 | 0.115 [-0.017, 0.289] | 0.072 | 0.043 [0.010, 0.070] |
| S2 span >= 3 h | NBA | 239 | 15 | 1.051 [1.022, 1.224] | 0.668 | 0.383 [0.087, 1.230] |
| S2 span >= 3 h | NHL | 74 | 32 | 0.634 [-0.562, 0.689] | 0.235 | 0.399 [-0.757, 0.484] |
| S3 model_p target | NBA | 969 | 20 | 0.384 [0.123, 0.573] | 0.318 | 0.067 [0.017, 0.099] |
| S3 model_p target | NCAAB | 1,232 | 186 | 0.347 [0.247, 0.433] | 0.278 | 0.069 [0.052, 0.088] |
| S3 model_p target | NHL | 282 | 48 | 0.243 [0.092, 0.420] | 0.125 | 0.118 [0.019, 0.223] |
| S4 quote-time, model_p | NBA | 3,088 | 20 | 0.346 [0.142, 0.524] | 0.004 | 0.342 [0.134, 0.518] |
| S4 quote-time, model_p | NCAAB | 6,773 | 236 | 0.034 [0.016, 0.056] | -0.003 | 0.037 [0.018, 0.061] |
| S4 quote-time, model_p | NHL | 1,380 | 48 | 0.175 [-0.017, 0.400] | 0.004 | 0.171 [-0.023, 0.398] |
| S4 quote-time, model_p | NFL | 1,154 | 14 | 0.009 [0.003, 0.015] | 0.007 | 0.002 [-0.000, 0.003] |
| S4b quote-time clean book | NBA | 2,718 | 20 | 0.091 [0.056, 0.124] | 0.012 | 0.079 [0.045, 0.112] |
| S4b quote-time clean book | NCAAB | 5,882 | 229 | 0.011 [0.002, 0.020] | 0.002 | 0.009 [0.001, 0.018] |
| S4b quote-time clean book | NHL | 1,325 | 48 | -0.021 [-0.039, -0.003] | -0.001 | -0.020 [-0.041, 0.001] |

Post-hoc split (diag_spread.json, descriptive): NCAAB wide books 539 legs / 120 games closure 0.535 [0.443, 0.623], P1 0.528 [0.430, 0.616].

Notes: P3 (shuffled own gap) point values are single permutations, so a point can sit outside its bootstrap band (e.g. NHL primary P3 0.615 vs band [-0.29, 0.43]); P3 is a sanity check only. Closure reproduced by numpy polyfit to 4 decimals.

## Verdict
- NCAAB: formal primary criteria met (0.339 > 0.2, CI lower 0.246 > 0, above P1, 196 games), but the pre-declared clean-book sensitivity is -0.004, and on wide books the closure equals the placebo. **Not a pass. Wide-book / mean-reversion artifact.** Confidence high (~85%).
- NBA: 15 games, 92% wide books. Cannot pass. No evidence. Confidence low.
- NHL: 36 games, CI includes 0, clean-book and quote-time clean-book near or below 0. Cannot pass. Confidence low-moderate.
- Overall IDEA-263: **FAIL / not supported.** No live change.
- One lead, not a result: NBA quote-time model_p closure 0.346 [0.142, 0.524], clean-book 0.091 [0.056, 0.124], both above placebo, but 20 games, model_p not cal_p, both sides logged. Too few games to read.

Plain English: Kalshi's price does not reliably move toward our model before tip; the apparent movement is wide, thin order books snapping back, and on normal books there is none.
