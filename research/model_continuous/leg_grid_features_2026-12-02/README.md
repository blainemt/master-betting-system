# Model-feature leg-selection grid (paper only) — Model Researcher, Dec 2 2026
Prereg: `PREREG.md` (committed before scoring). Script: `run_grid.py` (deterministic, seed 20261202, B=2000). Results: `results.csv` (all 120 cells, every column), `results_meta.json`.

## Bottom line (blunt)
- **120 cells tried** (118 testable, 2 untestable counted as p=1). Holm across all 120.
- **No cell beats the Kalshi price.** Best point estimate is +3.9c/contract (NHL away YES .70-.85, n=39, CI [-12.6c,+16.8c], p=0.60) — noise. Only 5 of 118 cells have positive after-fee mean r, none significant. Mean cell r = -2.8c per contract (the generic Kalshi chalk/fee drag), median -2.8c.
- 12 cells pass the pre-registered "interesting" rule (Holm p<.05 AND early & late same sign) — **all 12 are NEGATIVE** (priced against us), and 9 of the 12 are just the generic drag: their difference vs the rest of the same bucket/side has a CI that includes 0 (the exceptions: PACE T3 NO .50-.70, MINS <25 YES .70-.85, HOME away NO .50-.70). Not exploitable; they say "the market is not underpricing those legs", nothing more.
- Feature-specific signal (descriptive, outside the family): 10 of 118 cells have a diff-vs-complement CI that excludes 0, but that is only ~6 independent comparisons (HOME and BLOW cells come as mirror pairs) — about what ~118 uncorrected CIs give by chance (~6). Only coherent pattern: **high-pace games (PACE T3)** YES .10-.50 r +0.4c vs -3.6c for the rest (diff +4.0c [+1.0c,+7.3c]) and NO .50-.70 r -7.0c vs -1.7c (diff -5.3c [-9.9c,-0.9c]) — same direction (overs slightly underpriced when pace is high), but only 28 games / 12 days, Holm p=0.77 / 0.023(neg), so TOO SHORT; needs a forward test, not a bet. Blowout-high NO .70-.85 loses 7.4c (early -2.0c / late -12.4c, 23 games) vs -1.0c for non-blowout: unstable.
- Confidence: **high** that no cell here is a promotable edge; **high** on the arithmetic (CSV is the source); **low-moderate** on any feature-vs-complement difference (overlapping legs within player ladders, one 17-date window, exposed sample).

## What was and was not run
- Run: PACE (NBA, in-season trailing pace_sum terciles), OPPDEF (NBA, opponent points-allowed terciles — NOTE stale: end-of-2025-26 EWMA for every 2026-27 game, so weak as a defense measure), MINS (NBA proj_min <25 / 25-31 / >=31), HOME (NBA and NHL), BLOW (NBA `blowout_high`; binary only, spread/total continuous not in k_legs). Ask buckets [.10,.50) [.50,.70) [.70,.85) [.85,.99]; YES and NO separately; 120 cells.
- Not run: **REST / back-to-back** (closed sample `klegs_rest_b2b_nov6_27`, 6 looks; the existing E4 check-window diffs for own/opp/away b2b were all Holm-dead: e.g. NO opp_b2b +4.4c [-1.4c,+11.0c], Holm 0.75). **NCAAB** (no unsealed Kalshi-priced history with these features; sealed shadow not peeked, earliest ~Dec 14). Coaching/travel: no join. NHL PACE/OPPDEF/MINS/BLOW: no feature data in k_legs for NHL.
- Universe notes: saturated rows excluded; `model_p>0.9` rows also excluded (closed player-prop tail family — no new looks), so the .85-.99 YES buckets contain only legs where the model was NOT >0.9, i.e. skew toward model-disagrees-with-chalk. NO asks in k_legs top out ~0.90. `strategy_lab/leg_selection_grid.py` and `LEG_SELECTION_LEADERBOARD.md` did not exist on disk when I started; scoring/fee conventions copied from Exp 136 (r = y - ask - 0.07*ask*(1-ask)) and experiment_batch common.py. Strategy Lab's U1 market-wide universe (exp43 snapshots) has no per-leg feature join, so it was not used — this is the model-covered k_legs universe.
- Dates: main Nov 6-27 (17 dates; NHL 16); early = 2026-11-06..2026-11-18 (9 dates), late = 2026-11-19..2026-11-27 (8 dates). **Both halves <14 dates => every early/late split is TOO SHORT.** Nov 28-29 barred: shown in CSV (`barred_*`), not used. OPPDEF has no barred rows (barred games absent from games_scored).
- Leak checks: PACE = trailing prior-game EWMA built in alt_factors amendment_1 (known only from ~Nov 13; 78% of NBA main legs have it); OPPDEF = preseason-static; MINS/BLOW = pregame values captured at quote time; HOME from ticker/is_home (player side vs is_home agree 100%). Tercile cuts from Nov 6-20 games only (PACE 197.88/201.31 on 53 games; OPPDEF 112.1/117.7).
- p-values: normal approx from bootstrap SE (percentile-bootstrap p floors at 1/2000 and would make Holm-5% impossible at 120 cells). 51 of 118 raw p<0.05 vs 5.9 expected by chance if nulls were true — the excess is the generic negative drag, not features.
- Ledger: all 120 registered under sample `{'legfeat_klegs_nov6_27'}` round `legfeat_20261202`; sample is now CLOSED (>=3 looks). No variants allowed.

## Interesting cells under the prereg rule (all negative)
| cell | n | n_games | n_days | hit | ask | hit-ask pp | fee-adj return per $1 (r per contract) | 95% CI of r | Holm p | early/late r |
|---|---:|---:|---:|---:|---:|---:|---|---|---:|---|
| BLOW:nba:False|yes|0.10-0.50 | 10046 | 102 | 17 | 0.2459 | 0.2690 | -2.32 | -0.1277 (r -0.0360) | [-0.0474, -0.0227] | 1.66e-06 | -0.031/-0.042 |
| HOME:nba:home|yes|0.10-0.50 | 5378 | 112 | 16 | 0.2440 | 0.2705 | -2.65 | -0.1391 (r -0.0394) | [-0.0565, -0.0216] | 0.00103 | -0.043/-0.036 |
| BLOW:nba:False|no|0.10-0.50 | 7715 | 102 | 17 | 0.2780 | 0.2952 | -1.72 | -0.0998 (r -0.0308) | [-0.0446, -0.0167] | 0.00221 | -0.035/-0.026 |
| OPPDEF:nba:T3|yes|0.10-0.50 | 3768 | 71 | 17 | 0.2450 | 0.2705 | -2.56 | -0.1357 (r -0.0384) | [-0.0563, -0.0196] | 0.00464 | -0.039/-0.037 |
| HOME:nba:away|no|0.50-0.70 | 2121 | 116 | 16 | 0.5615 | 0.5971 | -3.55 | -0.0849 (r -0.0521) | [-0.0768, -0.0261] | 0.00727 | -0.045/-0.059 |
| HOME:nba:away|no|0.10-0.50 | 4316 | 116 | 16 | 0.2676 | 0.2935 | -2.58 | -0.1285 (r -0.0395) | [-0.0595, -0.0198] | 0.0145 | -0.034/-0.045 |
| HOME:nhl:home|yes|0.50-0.70 | 481 | 119 | 15 | 0.4927 | 0.5773 | -8.46 | -0.1707 (r -0.1014) | [-0.1525, -0.0514] | 0.0146 | -0.130/-0.077 |
| PACE:nba:T3|no|0.50-0.70 | 1022 | 28 | 12 | 0.5401 | 0.5932 | -5.31 | -0.1143 (r -0.0697) | [-0.1105, -0.035] | 0.0233 | -0.072/-0.068 |
| BLOW:nba:False|yes|0.50-0.70 | 3432 | 102 | 17 | 0.5696 | 0.5926 | -2.30 | -0.0650 (r -0.0396) | [-0.0599, -0.0181] | 0.0233 | -0.037/-0.043 |
| PACE:nba:T2|yes|0.10-0.50 | 3370 | 35 | 13 | 0.2404 | 0.2691 | -2.88 | -0.1476 (r -0.0416) | [-0.0634, -0.0197] | 0.0294 | -0.030/-0.048 |
| MINS:nba:<25|yes|0.70-0.85 | 872 | 116 | 17 | 0.7305 | 0.7700 | -3.95 | -0.0662 (r -0.0518) | [-0.081, -0.0249] | 0.0372 | -0.071/-0.030 |
| MINS:nba:>=31|no|0.10-0.50 | 3737 | 123 | 17 | 0.2574 | 0.2880 | -3.06 | -0.1459 (r -0.0440) | [-0.0689, -0.0194] | 0.0423 | -0.050/-0.037 |

## Best cell per feature x side (n>=200)
| cell | n | n_games | n_days | hit | ask | hit-ask pp | fee-adj return per $1 (r per contract) | 95% CI of r | Holm p | early/late r |
|---|---:|---:|---:|---:|---:|---:|---|---|---:|---|
| BLOW:nba:False|no|0.70-0.85 | 3775 | 102 | 17 | 0.7772 | 0.7754 | +0.18 | -0.0131 (r -0.0103) | [-0.0256, 0.0041] | 1 | -0.017/-0.003 |
| BLOW:nba:True|yes|0.85-0.99 | 224 | 23 | 11 | 0.8795 | 0.8738 | +0.56 | -0.0024 (r -0.0021) | [-0.0661, 0.0463] | 1 | -0.033/+0.034 |
| HOME:nba:home|no|0.50-0.70 | 1981 | 112 | 16 | 0.6042 | 0.5961 | +0.82 | -0.0138 (r -0.0084) | [-0.0377, 0.0178] | 1 | -0.022/+0.004 |
| HOME:nba:away|yes|0.85-0.99 | 629 | 114 | 16 | 0.8760 | 0.8730 | +0.30 | -0.0053 (r -0.0047) | [-0.031, 0.0206] | 1 | +0.001/-0.010 |
| HOME:nhl:home|no|0.10-0.50 | 401 | 117 | 15 | 0.4464 | 0.4077 | +3.87 | +0.0520 (r +0.0221) | [-0.0367, 0.0847] | 1 | +0.041/+0.004 |
| HOME:nhl:away|yes|0.10-0.50 | 1501 | 119 | 15 | 0.2698 | 0.2658 | +0.40 | -0.0306 (r -0.0085) | [-0.0408, 0.0251] | 1 | +0.010/-0.025 |
| MINS:nba:>=31|no|0.70-0.85 | 1676 | 123 | 17 | 0.7745 | 0.7739 | +0.06 | -0.0147 (r -0.0115) | [-0.0408, 0.0151] | 1 | -0.014/-0.009 |
| MINS:nba:>=31|yes|0.70-0.85 | 1367 | 123 | 17 | 0.7864 | 0.7707 | +1.57 | +0.0045 (r +0.0035) | [-0.0236, 0.0297] | 1 | +0.011/-0.004 |
| OPPDEF:nba:T1|no|0.85-0.99 | 757 | 74 | 17 | 0.8732 | 0.8730 | +0.02 | -0.0085 (r -0.0075) | [-0.037, 0.019] | 1 | +0.005/-0.021 |
| OPPDEF:nba:T2|yes|0.70-0.85 | 1190 | 72 | 17 | 0.7689 | 0.7712 | -0.23 | -0.0186 (r -0.0145) | [-0.0453, 0.0154] | 1 | -0.017/-0.012 |
| PACE:nba:T2|no|0.50-0.70 | 1256 | 35 | 13 | 0.6083 | 0.5968 | +1.15 | -0.0083 (r -0.0051) | [-0.0393, 0.027] | 1 | -0.043/+0.014 |
| PACE:nba:T3|yes|0.10-0.50 | 2652 | 28 | 12 | 0.2907 | 0.2736 | +1.71 | +0.0144 (r +0.0041) | [-0.0219, 0.032] | 1 | -0.003/+0.011 |

## Worst cell per feature x side (n>=200)
| cell | n | n_games | n_days | hit | ask | hit-ask pp | fee-adj return per $1 (r per contract) | 95% CI of r | Holm p | early/late r |
|---|---:|---:|---:|---:|---:|---:|---|---|---:|---|
| BLOW:nba:True|no|0.70-0.85 | 809 | 23 | 11 | 0.7145 | 0.7762 | -6.17 | -0.0935 (r -0.0737) | [-0.1158, -0.0291] | 0.111 | -0.020/-0.123 |
| BLOW:nba:False|yes|0.50-0.70 | 3432 | 102 | 17 | 0.5696 | 0.5926 | -2.30 | -0.0650 (r -0.0396) | [-0.0599, -0.0181] | 0.0233 | -0.037/-0.043 |
| HOME:nba:away|no|0.50-0.70 | 2121 | 116 | 16 | 0.5615 | 0.5971 | -3.55 | -0.0849 (r -0.0521) | [-0.0768, -0.0261] | 0.00727 | -0.045/-0.059 |
| HOME:nba:home|yes|0.85-0.99 | 590 | 112 | 16 | 0.8339 | 0.8747 | -4.08 | -0.0550 (r -0.0485) | [-0.0801, -0.0164] | 0.351 | -0.070/-0.027 |
| HOME:nhl:away|no|0.50-0.70 | 630 | 119 | 15 | 0.5460 | 0.5948 | -4.88 | -0.1070 (r -0.0654) | [-0.1102, -0.0197] | 0.439 | -0.087/-0.048 |
| HOME:nhl:home|yes|0.50-0.70 | 481 | 119 | 15 | 0.4927 | 0.5773 | -8.46 | -0.1707 (r -0.1014) | [-0.1525, -0.0514] | 0.0146 | -0.130/-0.077 |
| MINS:nba:>=31|no|0.10-0.50 | 3737 | 123 | 17 | 0.2574 | 0.2880 | -3.06 | -0.1459 (r -0.0440) | [-0.0689, -0.0194] | 0.0423 | -0.050/-0.037 |
| MINS:nba:<25|yes|0.70-0.85 | 872 | 116 | 17 | 0.7305 | 0.7700 | -3.95 | -0.0662 (r -0.0518) | [-0.081, -0.0249] | 0.0372 | -0.071/-0.030 |
| OPPDEF:nba:T2|no|0.50-0.70 | 1516 | 72 | 17 | 0.5627 | 0.5967 | -3.40 | -0.0825 (r -0.0506) | [-0.0846, -0.0152] | 0.413 | -0.065/-0.035 |
| OPPDEF:nba:T3|yes|0.50-0.70 | 1287 | 71 | 17 | 0.5625 | 0.5930 | -3.04 | -0.0773 (r -0.0471) | [-0.0784, -0.0132] | 0.425 | -0.020/-0.079 |
| PACE:nba:T3|no|0.50-0.70 | 1022 | 28 | 12 | 0.5401 | 0.5932 | -5.31 | -0.1143 (r -0.0697) | [-0.1105, -0.035] | 0.0233 | -0.072/-0.068 |
| PACE:nba:T2|yes|0.10-0.50 | 3370 | 35 | 13 | 0.2404 | 0.2691 | -2.88 | -0.1476 (r -0.0416) | [-0.0634, -0.0197] | 0.0294 | -0.030/-0.048 |
