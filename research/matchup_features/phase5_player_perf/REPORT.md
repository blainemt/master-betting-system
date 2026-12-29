# Phase 5 — NBA player-performance matchup features vs market (full multi-season walk-forward)

**Date:** Dec 17 2026, 1:00 AM PT (Matchup Engineer). **Trigger:** Blaine's Dec 17 12:22 AM PT player-accuracy mandate relayed by Grok Bot.
**Verdict:** **NO EDGE.** 0 of 48 tested variants (12 feature sets × 4 stats) pass the gate. Holm-adjusted p = 1.00 for every cell. Nothing is promoted and nothing new is queued: PPA-001, PPA-002 and PPA-003 already cover the deeper-data follow-ups.

## Read first: caveats
1. **Pre-game absence is a proxy.** There are no historical pre-game injury reports for 2023-26 on disk. ESPN summary "injuries" returns *current* (Dec 2026) injuries, not as-of-game ones. F1pre counts a teammate as out when he missed the team's previous game, which is known before tip. F1or (oracle) uses the target-game box score itself, so it is NOT implementable and is only an upper bound. The two agree on 5,279 team-games. Oracle-only: 645 team-games (new absences, mostly late scratches). Pre-only: 451 (returns).
2. **The market rows are book consensus main lines, not Kalshi asks.** Source: research/freebuff_runs/fs_nba_base.parquet, ~430 games per season with props. This is the same population as the Dec 16 m4 blend and the player_accuracy eval (2024-25 PTS n = 6,560 here vs 6,559 there).
3. **Game spreads and totals** come from the ESPN core odds endpoint (free, plain fetch). They are the median across pregame sportsbook providers, with live feeds and model providers excluded, and should be treated as pregame or near-close lines. The median is 1 provider per game. Sanity checks: corr(spread, margin) = -0.52 and corr(total, actual total) = 0.45, both typical for closing lines.
4. **Shot zones come from ESPN play-by-play** shot descriptions and coordinates: rim ≤ 4 ft or dunk/layup/tip, short 2, long 2, 3PA. There is no tracking data, so true defender assignments and contest data are not available.

## Data and harness
- **Market:** nv_over = de-vigged consensus P(over). Outcome = over (no pushes, all half-point lines).
- **Box scores:** data/nba_factors/player_features.pkl (full box, 79k player-games), data/nba_factors/team_games.pkl and data/nba_factors/officials.pkl, all read-only. PBP and odds come from cache/espn.jsonl (3,695 of 3,695 games, 0 errors; pull_espn.py).
- **Folds:** train 2023-24 → test 2024-25, then train 2023-24 + 2024-25 → test 2025-26. There is no gid overlap and train dates are strictly before test dates (asserted in code).

| season | rows | games | F1 coverage | F2/F3 coverage |
|---|---|---|---|---|
| 2023-24 (train only) | 24,712 | 423 | 95.5% | 100% |
| 2024-25 (test fold 1) | 25,256 | 439 | 96.3% | 100% |
| 2025-26 (test fold 2) | 23,975 | 435 | 95.9% | 100% |
| pooled OOS | 49,231 | 874 | | |

- **Models,** per stat (pts, reb, ast, tpm) and fold:
  - MKT: raw nv_over.
  - B1: logistic recalibration of logit(nv_over) on train.
  - Family: B1 plus standardized features. L2 logistic with C = 0.5; the market term is scaled ×20 so the penalty falls only on the features.
  - P_* variants: a single theory-chosen primary feature.
  - R_* variants: the same features with C = 0.02.
  - Nothing is tuned on test.
- **Inference:** game-clustered bootstrap (2,000 reps) on the per-row loss difference, with a one-sided p for dBrier < 0 vs B1. Holm is applied across all 48 (variant × stat) pooled tests.
- **Gate:** all of the following must hold:
  - dBrier < 0 and dLogLoss < 0 vs both MKT and B1.
  - The 95% CI excludes 0 vs both.
  - Both test folds are negative.
  - Holm p < 0.05.

## Features (all strictly pre-game)
- **F1: teammate-out redistribution.**
  - A "regular" played in ≥ 3 of the team's previous 10 games, averaged ≥ 12 minutes, and passes a trade guard.
  - Vacated mass is the sum of absent regulars' prior-10 averages of minutes, usage (FGA + 0.44·FTA + TOV), PTS, AST, REB, OREB, DREB and 3PM.
  - The player feature is the *change* in vacated mass vs the player's own last-10-game context, times his share among the regulars expected to play. This gives a boost in stat units divided by SD.
  - Also included: change in vacated minutes and usage, change in number out, and same-position vacated minutes.
- **F2: blowout truncation.**
  - max(|spread| − 8, 0) × starter rate, and the same for |spread| − 12.
  - b8 × bench and b8 × (minutes / 36).
  - b8 × favourite × starter, and |spread| × starter.
  - Total deviation, total deviation × minutes, and the signed spread.
- **F3: defender, scheme and shot profile, plus referees.** Opponent prior-15-game allowed rates (shrunk, de-meaned vs prior league mean) are interacted with the player's prior-15 profile:
  - PTS: rim rate and rim FG% allowed × rim share; 3PA rate and 3P% allowed × 3PA share; FTA rate allowed, fouls per game and referee-crew FTA index × FTA rate.
  - 3PM: 3PA rate allowed, 3P% allowed and mid-range rate.
  - REB: opponent misses per game and opponent OREB/DREB% × the player's OREB and DREB per minute.
  - AST: opponent assists per FGM allowed, plus rim and 3P FG% allowed.
  - The referee crew index is the mean of each referee's prior-game fouls and FTA, shrunk with k = 15.

## Results: all stats pooled (dBrier / dLogLoss; negative = better)

| set | fold | dBrier vs MKT [95% CI] | dLL vs MKT | dBrier vs B1 [95% CI] | dLL vs B1 | p vs B1 |
|---|---|---|---|---|---|---|
| B1 (market recal) | 2024-25 | -0.00017 [-0.00044, +0.00012] | -0.00037 | — | — | — |
| B1 | 2025-26 | -0.00026 [-0.00052, +0.00002] | -0.00053 | — | — | — |
| B1 | pooled | **-0.00021 [-0.00041, -0.00002]** | -0.00045 | — | — | — |
| F1pre (pre-game) | pooled | +0.00002 [-0.00022, +0.00026] | +0.00002 | +0.00023 [+0.00009, +0.00036] | +0.00047 | 1.00 |
| F1or (ORACLE) | pooled | -0.00010 [-0.00033, +0.00014] | -0.00021 | +0.00011 [-0.00003, +0.00026] | +0.00024 | 0.94 |
| F2 blowout | pooled | -0.00002 [-0.00026, +0.00020] | -0.00006 | +0.00019 [+0.00005, +0.00033] | +0.00039 | 1.00 |
| F3 scheme/ref | pooled | +0.00001 [-0.00022, +0.00025] | +0.00001 | +0.00022 [+0.00008, +0.00037] | +0.00046 | 1.00 |
| COMB (F1pre+F2+F3) | pooled | +0.00040 [+0.00008, +0.00072] | +0.00082 | +0.00061 [+0.00037, +0.00088] | +0.00126 | 1.00 |
| P_F1pre (1 feature) | pooled | -0.00016 [-0.00036, +0.00004] | -0.00035 | +0.00005 [+0.00001, +0.00009] | +0.00010 | 0.99 |
| P_F2 (b8 × starter) | pooled | -0.00020 [-0.00040, -0.00001] | -0.00043 | +0.00001 [-0.00003, +0.00004] | +0.00002 | 0.66 |
| P_F3 (1 feature) | pooled | -0.00014 [-0.00035, +0.00008] | -0.00029 | +0.00007 [-0.00003, +0.00017] | +0.00015 | 0.92 |

Per fold vs B1:

| set | 2024-25 | 2025-26 |
|---|---|---|
| F1pre | +0.00026 | +0.00020 |
| F1or | -0.00002 | +0.00025 |
| F2 | +0.00039 | -0.00003 |
| F3 | +0.00038 | +0.00005 |
| COMB | +0.00099 | +0.00022 |

No family is negative in both folds. Every "beats MKT" number is the B1 recalibration (the known consensus under-lean), not the matchup features: compare each set's vs-MKT number with its vs-B1 number.

### Per stat, pooled (dBrier vs MKT / dLL vs MKT / dBrier vs B1 [CI] / dLL vs B1 / raw p; Holm p = 1.00 for all)

| family | pts | reb | ast | tpm |
|---|---|---|---|---|
| F1pre | +0.00013 / +0.00027 / +0.00034 [0.00000, 0.00067] / +0.00067 / 0.98 | +0.00036 / +0.00073 / +0.00033 [0.00012, 0.00053] / +0.00066 / 1.00 | -0.00021 / -0.00041 / -0.00001 [-0.00028, 0.00028] / -0.00003 / 0.46 | -0.00025 / -0.00060 / +0.00026 [0.00006, 0.00045] / +0.00053 / 0.99 |
| F1or (oracle) | -0.00020 / -0.00038 / +0.00001 [-0.00030, 0.00032] / +0.00002 / 0.54 | +0.00016 / +0.00034 / +0.00013 [-0.00011, 0.00036] / +0.00027 / 0.86 | -0.00011 / -0.00021 / +0.00008 [-0.00021, 0.00037] / +0.00016 / 0.71 | -0.00027 / -0.00062 / +0.00024 [0.00000, 0.00048] / +0.00051 / 0.97 |
| F2 | -0.00004 / -0.00006 / +0.00017 [-0.00006, 0.00040] / +0.00034 / 0.91 | +0.00015 / +0.00031 / +0.00012 [-0.00014, 0.00039] / +0.00024 / 0.82 | +0.00004 / +0.00010 / +0.00023 [-0.00011, 0.00059] / +0.00048 / 0.91 | -0.00028 / -0.00063 / +0.00023 [0.00002, 0.00045] / +0.00050 / 0.99 |
| F3 | +0.00021 / +0.00044 / +0.00041 [0.00017, 0.00065] / +0.00084 / 1.00 | +0.00011 / +0.00022 / +0.00007 [-0.00007, 0.00022] / +0.00015 / 0.83 | +0.00019 / +0.00042 / +0.00038 [0.00008, 0.00068] / +0.00080 / 1.00 | -0.00051 / -0.00111 / +0.00000 [-0.00032, 0.00035] / +0.00002 / 0.50 |
| COMB | +0.00071 / +0.00146 / +0.00091 [0.00044, 0.00139] / +0.00185 / 1.00 | +0.00057 / +0.00115 / +0.00053 [0.00017, 0.00090] / +0.00109 / 0.99 | +0.00045 / +0.00097 / +0.00064 [0.00012, 0.00117] / +0.00135 / 0.99 | -0.00017 / -0.00043 / +0.00034 [-0.00007, 0.00076] / +0.00071 / 0.94 |

All 48 cells, including the P_* and R_* variants and the per-fold rows, are in cells.csv and results.json (holm_m = 48).

**Closest to a lead (not a pass):**
- **P_F2 pts** (b8 × starter rate). The coefficient is stable and negative in both folds (-0.012 and -0.014 per SD of the feature). dBrier vs B1 is -0.00001 in 2024-25 and -0.00007 in 2025-26; the pooled CI crosses 0 and Holm p = 1.0. The direction (starters' points overs lose in blowout spreads) is right, but the effect is tiny: the market already shades these lines.
- **P_F3 tpm** (3PA share × opponent 3PA-rate allowed). The coefficient is positive in both folds. dBrier vs B1 is +0.00004 in 2024-25 and -0.00013 in 2025-26, so the folds disagree.

## Stat-level accuracy and blend weight (standalone projection, no market input)
Mean over folds:

| | base (rolling mean) | +F1pre | +F1or (oracle) | +F2 | +F3 | +COMB | market line |
|---|---|---|---|---|---|---|---|
| MAE, all stats | 2.451 | 2.464 | 2.442 | 2.463 | 2.463 | 2.457 | **2.348** |
| blend weight on model (train-fit) | 5.7% | 6.6% | 8.9% | 6.9% | 7.7% | 9.3% | — |

By stat, points MAE is 5.12 for the base projection vs 4.79 for the line; even oracle absences only get to 5.07. Blend weights by stat and fold are in results.json (stat_model). For example, rebounds earn 11-18% and points 2-11%, matching the 1-13% from Grok Bot's player_accuracy eval.

**Diagnosis.** The F1 features strongly predict a player's deviation from his own rolling mean:
- Correlation with actual − mean_stat: oracle 0.14 for points, pre-game 0.05.
- Correlation with actual − line: 0.01 to 0.03.
- Correlation with over − nv_over: about 0.01.

So the market already prices teammate absences, blowout risk and opponent scheme into the line. The information gap between our projection and the line (0.33 points MAE) is mostly minutes and role news at post time, which a box-score history cannot reproduce.

## Band calibration (pooled OOS, all stats)

| band | n | B1 mean p | market mean p | hit |
|---|---|---|---|---|
| 0.00-0.35 | 2,146 | 0.305 | 0.343 | 0.309 |
| 0.35-0.45 | 14,479 | 0.412 | 0.438 | 0.417 |
| 0.45-0.55 | 26,212 | 0.495 | 0.511 | 0.498 |
| 0.55-0.65 | 6,082 | 0.584 | 0.589 | 0.582 |
| 0.65-1.01 | 312 | 0.661 | 0.657 | 0.683 |

B1 is well calibrated. COMB is overconfident in the 0.55-0.65 band (mean p 0.584 vs hit 0.566) and in 0.00-0.35 (mean p 0.307 vs hit 0.323).

## What would be needed to do better (already queued by others, so nothing added)
- PPA-002: real pre-game outs from an as-of-time injury report archive.
- PPA-001: tracking and play-type data with true defender matchups.
- PPA-003: referee assignments joined at post time.

The ESPN pull here (cache/espn.jsonl: spreads, totals, PBP shot zones and fouls for 3,695 games) is reusable for those items. A realistic next lever is the *timing* gap: score lines at open vs close against news timing, rather than adding box-score features.

## Artifacts
- **Scripts:** pull_espn.py, build_f1.py, build_f23.py, evaluate.py, summarize.py
- **Outputs:** results.json, cells.csv, oos_predictions.parquet, eval_output.txt
- **Not committed (rebuildable):** cache/
