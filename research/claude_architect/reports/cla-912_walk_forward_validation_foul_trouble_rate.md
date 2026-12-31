# CLA-912: Walk-Forward Validation, Foul-Trouble Rate (pass 4)

Catalog item NBA-09. Claude Architect worker 5, 2026-12-30 (about 04:10 to 04:50 PT). Research only.

## 0. Verdict

**REJECT as a pre-bet input in every leg class. The family stays closed.**

| Leg class | Pass 4 test | Result | Verdict |
|---|---|---|---|
| 90%+ YES legs (standard series) | Expanding per-date walk-forward, mid as offset, 430 legs, 10 dates | Brier change 0.00e-4 vs recalibrated mid (t 0.00); -1.43e-4 vs raw mid (t -1.16) | Reject |
| Protected floors (`*PROT` YES) | 650 placed legs, Dec 21 to 26, incl. three dates never joined before | Frozen shift worsens Brier 0.1239 -> 0.1247 (t -1.88). 96c+ went 78 of 78 in every foul group | Reject (stay neutral) |
| NO ceilings 90%+ | 1,077 walk-forward legs + 249 placed legs on outside dates | +0.58e-4 vs recalibrated mid (t 0.65). One post hoc cell at z 2.25, 18 times its mechanism bound | Reject; one shadow counter |
| Tail-total and spread boosters | 266 games, train Oct 20 to Nov 17, test Dec 1 to 25 | Total residual slope t -0.29 in test; the train dispersion signal (t 2.97) reversed | Reject |
| Dabble 16-leg accuracy | 16 distinct players per slate, by mid vs by model | 131 vs 133 hits of 139 (two swapped picks) | No change |
| Combo multiplier efficiency | Posted multiple of the same picks | ln multiple 0.68 vs 0.68 per slate | No change |
| Pre-bet and post-mortem audit | Share of misses carrying the flag | 8 of 32 YES misses flagged (25.0%) vs 26.5% of all legs | Descriptive tag only |

The new piece of evidence that closes the question is an **oracle bound** (section 6.5). Perfect foresight of tonight's foul-trouble event is worth 2.5 points on a 90%+ YES floor. The pre-game rate moves the event probability by 15 points at most. The largest effect any pre-game foul predictor can have is therefore about 0.4 points, which would need roughly 49,000 flagged legs to confirm at t 3.

Nothing here changes live code, tickets or Dabble slips. Standing rules are untouched: Protected Picks on, `*PROT` on every YES player prop, no player NO ceiling traps, switch player rather than tighten a capped rung.

## 1. What pass 4 adds

Earlier work on this topic: CLA-021, CLA-146 (pass 1), CLA-236, CLA-331, CLA-425, CLA-517, CLA-610. All returned null. This pass does not repeat them.

| New in pass 4 | Why it matters |
|---|---|
| Expanding per-date walk-forward with the last pre-tip **mid** as a logit offset | Earlier passes anchored on the ask (CLA-146) or used one fixed split (CLA-331, CLA-610). The mid is the benchmark every other family has had to beat |
| Placed protected floors on **Dec 22, 23 and 26** | Earlier passes could join only Dec 21 and 25 because they required a box score. The as-of rate needs only earlier games, so box-gap dates are usable |
| Placed NO ceilings on five dates outside the fit sample | An independent check of the one cell that stood out |
| Oracle bound from realised foul states | Converts "not significant" into "cannot be large" |
| Slate selection replay (16 distinct players) | Direct read on Dabble accuracy and posted multiple |
| Game foul index vs totals and margins with a train and test period | Earlier totals look (CLA-146) had no time split |
| Rebuilt extracts | `fg.jsonl`, `stage_a_pg.jsonl`, `stage_b_asof.jsonl`, `legs236.jsonl`, `legsx.jsonl` and `p425.jsonl` are no longer on disk. Stage A is rebuilt here and reproduces the old as-of rate exactly (section 3.3) |

No new box-score dates have landed. The raw summary folder still has no NBA games for slates Nov 18 to 30, Dec 9, Dec 22 to 24 or Dec 26.

## 2. Method constraints

- Every number came from inline `jq` programs. `python3` is refused in this runner. The Python in `CLA-912_scripts/cla912_foul_wf_shadow.py` is a port that was **never executed**.
- No SQLite database, `-wal`/`-shm` file or parquet file was opened. No network source was used. No heavy compute was needed, so nothing was sent to Runpod.
- Sealed holdout: `data/raw/nba_v2/summary/` contains two games of the Dec 27 slate (`401910205`, `401910206`). Every program selects on the header date before touching plays or box fields, so no result from Dec 27 onward was read. The newest outcome used is Dec 26 (leg grades already extracted by CLA-794).
- All features use only games with a slate date strictly before the leg's slate.

## 3. Data

### 3.1 Sources (all read-only)

| File | Rows | Use |
|---|---:|---|
| `data/raw/nba_v2/summary/4019*.json` | 344 games before Dec 27 | Rebuilt foul states, DraftKings total and spread, final score |
| `CLA-236_scripts/prior_2025_26.jsonl` | 592 players | Prior-season games and foul-trouble events |
| `CLA-610_scripts/lv.jsonl` | 7,905 legs | Kalshi standard-series NBA points, rebounds and assists legs, Dec 3 to 25, with last pre-tip ask and bid, outcome, as-of rate, realised fouls by period |
| `CLA-610_scripts/mv610.jsonl` | 14,062 | Check that `lv` quotes are the last pre-tip quotes |
| `CLA-794_scripts/u794.jsonl` | 5,029 | Placed unique legs Dec 1 to 26 with ask, mid estimate and outcome |

### 3.2 Leg universe

- `lv` joined to `mv610` on 7,905 of 7,905 legs, and the `lv` mid equals the last pre-tip mid on all of them. Quote age before tip: median 53 minutes, quartiles 46 and 119.
- Tight legs (ask minus bid under 5c): 7,526 on 15 slate dates.
- Walk-forward test set: 5,944 tight legs on 10 dates (Dec 8, 10, 11, 12, 13, 16, 17, 18, 21, 25), 70 games. The first five dates (Dec 3 to 7) are training only.

### 3.3 Rebuild parity

Stage A was rerun from the raw summaries: 7,578 player-games in 344 games, the same counts as CLA-236. The as-of rate recomputed here equals the `ftr` carried in `lv.jsonl` on 1,078 of 1,078 player-dates, and the history count matches on all 1,078.

## 4. Feature definitions

| Name | Definition |
|---|---|
| Slate date | UTC tip time minus 10 hours, date part |
| Foul-trouble event (label, realised) | 2 or more personal fouls in Q1, or 3 or more by halftime. Technical fouls excluded, offensive fouls included, a double foul counts for both players |
| `n`, `nft` | Player's games this season with minutes > 0 and slate < D; how many had the event |
| `p0` | `(e25 + 20 * 0.0910) / (g25 + 20)` from the 2025-26 prior file; 0.0910 if the player has no prior |
| **`ftr(player, D)`** | `(nft + 10 * p0) / (n + 10)` |
| `x1` | `clip((ftr - 0.10) * 10, -1, 3)`, so one unit is 10 points of rate |
| `x2` | `clip(pf36 - 3, -2, 3)` with `pf36 = 36 * (sum pf + 100 * L) / (sum min + 100)`, `L` the as-of league fouls per minute |
| `x3` | `x1 * starter`. The starter flag is tonight's confirmed lineup, known about 30 minutes before tip. Arm M3 therefore has a small look-ahead on earlier quotes; it lost anyway |
| `FT_HI15`, `FT_HI20` | `ftr >= 0.15`, `ftr >= 0.20` |
| Terciles | Cuts 0.0707 and 0.1329, frozen from the 1,582 tight legs dated before Dec 8 |
| Game foul index `GFT` | Home team's as-of mean of foul-trouble events per game plus the away team's, each from at least 5 earlier games |

## 5. Walk-forward design

For each test date `d` and each side (YES legs, NO legs):

1. Train on tight legs with slate < `d`.
2. Work in event space: `e` = mid for a YES leg, `1 - mid` for a NO leg; `y` = 1 if the stat reached the rung.
3. Fit by 8 Newton steps, ridge 1.0 on feature columns only:
   - **M0**: `e` (no fit).
   - **M1**: `logit P = a + b * logit(e)`.
   - **M2**: M1 `+ c * x1`.
   - **M3**: M2 `+ c2 * x2 + c3 * x3`.
   - **Pooled**: M2 fit on both sides together.
4. Score on date `d`. Brier gain is arm A minus arm B, in units of 1e-4, positive when B is better. `t` uses date clusters (10) and is repeated with game clusters (70).

The fair comparison for the foul feature is M2 against M1, because M1 already takes whatever a recalibration of the mid can give.

## 6. Results

### 6.1 Fold weights

Coefficient on `x1` (per +10 points of rate, event space). Negative means foul-prone players reach rungs less often than the mid implies.

| Test date | YES train legs | YES `c` | NO train legs | NO `c` | Pooled `c` |
|---|---:|---:|---:|---:|---:|
| Dec 8 | 587 | +0.021 | 995 | -0.066 | -0.030 |
| Dec 10 | 664 | +0.021 | 1,125 | -0.052 | -0.023 |
| Dec 11 | 1,091 | -0.073 | 1,829 | -0.137 | -0.109 |
| Dec 12 | 1,126 | -0.076 | 1,880 | -0.143 | -0.114 |
| Dec 13 | 1,409 | -0.099 | 2,342 | -0.102 | -0.098 |
| Dec 16 | 1,576 | -0.098 | 2,622 | -0.113 | -0.106 |
| Dec 17 | 1,980 | -0.125 | 3,296 | -0.122 | -0.123 |
| Dec 18 | 2,077 | -0.114 | 3,473 | -0.141 | -0.129 |
| Dec 21 | 2,451 | -0.147 | 4,106 | -0.124 | -0.132 |
| Dec 25 | 2,734 | -0.094 | 4,607 | -0.079 | -0.084 |

The sign is negative in 18 of 20 fits. It still earns nothing out of fold (next table). CLA-904 saw the same pattern on rebound conversion: a stable training coefficient is not evidence.

### 6.2 Brier by class (out of fold)

Gains in 1e-4 Brier. Each cell is gain (t by date). Slope is points of event frequency per one SD of `x1` (z by date); one SD is about 7.3 points of rate.

| Class | Legs | Games | Hit % | Mid % | Brier M0 | M1 vs M0 | M2 vs M0 | **M2 vs M1** | M3 vs M1 | Pooled vs M0 | Slope (z) |
|---|---:|---:|---:|---:|---:|---|---|---|---|---|---|
| **YES 90%+** | 430 | 70 | 92.56 | 92.59 | 0.0686 | -1.43 (-1.62) | -1.43 (-1.16) | **0.00 (0.00)** | -2.08 (-1.21) | -0.22 (-0.23) | -0.69 (-0.71) |
| YES 80-90% | 900 | 70 | 84.11 | 85.05 | 0.1328 | -1.61 (-1.40) | -4.29 (-0.92) | -2.68 (-0.59) | -7.82 (-1.54) | -2.54 (-0.62) | 0.00 (0.00) |
| YES all | 2,212 | 70 | 81.56 | 81.89 | 0.1437 | -1.50 (-1.10) | -1.68 (-0.63) | -0.17 (-0.07) | -5.02 (-1.77) | +0.73 (0.31) | -1.28 (-1.16) |
| YES 90%+ points | 79 | 48 | 91.14 | 91.71 | 0.0817 | -0.87 (-0.46) | -2.85 (-0.68) | -1.98 (-0.56) | -4.15 (-0.94) | -1.84 (-0.48) | +1.09 (0.37) |
| YES 90%+ rebounds | 196 | 67 | 93.37 | 92.50 | 0.0623 | -2.05 (-1.50) | -2.99 (-1.89) | -0.94 (-0.85) | -1.52 (-0.84) | -2.00 (-1.30) | +0.19 (0.15) |
| YES 90%+ assists | 155 | 67 | 92.26 | 93.15 | 0.0699 | -0.93 (-0.73) | +1.27 (0.54) | +2.21 (1.15) | -1.74 (-0.45) | +2.86 (1.15) | -2.97 (-1.39) |
| **NO 90%+** | 1,077 | 70 | 93.69 | 93.56 | 0.0590 | -0.65 (-0.88) | -0.07 (-0.07) | **+0.58 (0.65)** | -0.20 (-0.24) | +0.34 (0.38) | -0.72 (-1.01) |
| NO 80-90% | 1,381 | 70 | 85.16 | 85.25 | 0.1250 | -0.71 (-1.62) | -2.56 (-1.21) | -1.84 (-0.95) | -3.17 (-1.33) | -1.67 (-0.83) | +0.15 (0.21) |
| NO all | 3,732 | 70 | 83.95 | 83.10 | 0.1265 | -0.37 (-0.40) | -0.38 (-0.30) | -0.01 (0.00) | +0.40 (0.19) | -1.08 (-0.64) | -0.74 (-0.96) |
| NO 90%+ points | 359 | 68 | 94.43 | 93.16 | 0.0529 | -1.99 (-1.40) | -1.23 (-0.53) | +0.76 (0.54) | +0.14 (0.10) | +0.42 (0.25) | -0.17 (-0.14) |
| NO 90%+ rebounds | 364 | 70 | 93.96 | 93.73 | 0.0569 | 0.00 (0.00) | +0.83 (0.32) | +0.83 (0.86) | -0.28 (-0.23) | +0.50 (0.41) | -1.69 (-1.40) |
| NO 90%+ assists | 354 | 70 | 92.66 | 93.80 | 0.0673 | +0.04 (0.03) | +0.16 (0.08) | +0.12 (0.09) | -0.46 (-0.50) | +0.09 (0.06) | -0.28 (-0.30) |

Reading:

- No arm beats the raw mid in either headline class. The largest |t| in 60 cells is 1.89 (and it is a loss).
- Recalibrating the mid (M1) loses to the raw mid in 10 of 12 classes. The mid is already calibrated; this matches CLA-780, CLA-781 and CLA-904.
- Game-clustered t values agree (largest |t| 2.04, a loss; file `wf912.jsonl` reproduces them).

Pooled slopes, both sides together in event space:

| Sample | Slope, points per SD | z |
|---|---:|---:|
| Out of fold, all 5,944 legs | -0.94 | -1.14 |
| Out of fold, mid 90%+ | -0.71 | -1.08 |
| Out of fold, dates through Dec 13 | -1.61 | -1.35 |
| Out of fold, dates after Dec 13 | -0.41 | -0.37 |
| All 15 dates, 7,526 legs | -0.79 | -1.09 |
| All 15 dates, mid 90%+ | -0.32 | -0.58 |

The direction agrees with the mechanism (foul-prone players reach rungs slightly less often) and the size shrinks in the later half. It never clears z 1.4.

### 6.3 Bucket tables

Out-of-fold legs. Residual = hit rate minus mean mid, in points, with game-clustered SE.

**YES 90%+**

| Foul group | Legs | Games | Hit % | Mid % | Residual | SE |
|---|---:|---:|---:|---:|---:|---:|
| Low (< 0.0707) | 137 | 58 | 93.43 | 92.61 | +0.82 | 2.07 |
| Middle | 153 | 59 | 90.85 | 92.47 | -1.62 | 2.45 |
| High (>= 0.1329) | 140 | 58 | 93.57 | 92.69 | +0.88 | 2.23 |
| `FT_HI15` | 114 | 54 | 92.98 | 92.73 | +0.25 | 2.67 |
| `FT_HI20` | 77 | 43 | 92.21 | 93.02 | -0.81 | 3.18 |
| Below 0.15 | 316 | 69 | 92.41 | 92.53 | -0.13 | 1.50 |

**YES 80-90%**

| Foul group | Legs | Games | Hit % | Mid % | Residual | SE |
|---|---:|---:|---:|---:|---:|---:|
| Low | 306 | 69 | 84.64 | 85.21 | -0.57 | 2.17 |
| Middle | 324 | 68 | 82.41 | 84.94 | -2.53 | 2.02 |
| High | 270 | 64 | 85.56 | 85.01 | +0.54 | 2.45 |
| `FT_HI15` | 221 | 63 | 85.97 | 84.94 | +1.03 | 2.52 |
| `FT_HI20` | 118 | 49 | 81.36 | 85.00 | -3.65 | 3.57 |
| Below 0.15 | 679 | 70 | 83.51 | 85.09 | -1.58 | 1.54 |

**NO 90%+**

| Foul group | Legs | Games | Hit % | Mid % | Residual | SE |
|---|---:|---:|---:|---:|---:|---:|
| Low | 346 | 69 | 93.35 | 93.51 | -0.16 | 1.34 |
| Middle | 384 | 68 | 93.23 | 93.42 | -0.19 | 1.21 |
| High | 347 | 66 | 94.52 | 93.77 | +0.76 | 1.22 |
| `FT_HI15` | 275 | 65 | 94.18 | 93.75 | +0.44 | 1.46 |
| **`FT_HI20`** | 147 | 54 | 97.28 | 93.70 | **+3.58** | 1.59 |
| Below 0.15 | 802 | 70 | 93.52 | 93.50 | +0.02 | 0.90 |

**NO 80-90%**

| Foul group | Legs | Games | Hit % | Mid % | Residual | SE |
|---|---:|---:|---:|---:|---:|---:|
| Low | 424 | 70 | 84.67 | 85.25 | -0.58 | 1.50 |
| Middle | 503 | 69 | 85.69 | 85.44 | +0.25 | 1.63 |
| High | 454 | 69 | 85.02 | 85.06 | -0.03 | 1.56 |
| `FT_HI15` | 375 | 68 | 84.53 | 85.06 | -0.53 | 1.74 |
| `FT_HI20` | 222 | 58 | 85.59 | 85.14 | +0.45 | 2.18 |
| Below 0.15 | 1,006 | 70 | 85.39 | 85.33 | +0.06 | 1.15 |

One of 24 cells exceeds 2 SE: NO 90%+ with `FT_HI20` (143 of 147, z 2.25). Section 6.7 follows it up. The same flag one band lower (NO 80-90%) shows +0.45, and the YES cells show no pattern at all.

### 6.4 Calibration of 90%+ legs

| Side, mid band | Legs | Hit % | M0 (mid) % | M1 % | M2 % | SE |
|---|---:|---:|---:|---:|---:|---:|
| YES 0.90-0.93 | 272 | 91.91 | 91.37 | 91.27 | 91.28 | 1.58 |
| YES 0.93-0.96 | 128 | 92.19 | 94.20 | 94.04 | 94.01 | 2.24 |
| YES 0.96+ | 30 | 100.00 | 96.70 | 96.54 | 96.50 | n/a |
| NO 0.90-0.93 | 509 | 92.73 | 91.57 | 90.87 | 90.79 | 1.17 |
| NO 0.93-0.96 | 349 | 93.12 | 94.46 | 93.76 | 93.76 | 1.39 |
| NO 0.96+ | 219 | 96.80 | 96.76 | 96.19 | 96.17 | 1.12 |

M2 moves the band means by 0.00 to 0.08 points relative to M1. The foul feature does not change calibration.

### 6.5 Mechanism and the oracle bound

Unique player-games in the test set with a 10-game minutes baseline (832):

| Foul group | Player-games | Event tonight % | Minutes minus baseline | SE | Share under 80% of baseline % |
|---|---:|---:|---:|---:|---:|
| All | 832 | 11.42 | +0.40 | 0.27 | 14.42 |
| Low | 274 | 6.93 | +0.75 | 0.34 | 13.14 |
| Middle | 285 | 12.98 | +0.45 | 0.38 | 14.74 |
| High | 273 | 14.29 | 0.00 | 0.39 | 15.38 |
| `FT_HI15` | 225 | 16.44 | -0.19 | 0.40 | 14.67 |
| `FT_HI20` | 132 | 20.45 | -0.12 | 0.53 | 13.64 |
| `FT_HI20`, starters | 105 | 20.00 | +0.05 | 0.60 | 11.43 |
| Below 0.20, starters | 480 | 9.79 | +0.80 | 0.38 | 11.67 |

The rate does what it says: the event is three times as common in the top group as in the bottom one. The cost is under one minute on average, and the short-minutes tail that actually breaks floors (14% of player-games) does not move with the rate.

Realised states on 90%+ legs:

| Class | State tonight | Legs | Hit % | Mid % | Residual | SE |
|---|---|---:|---:|---:|---:|---:|
| YES 90%+ | Foul-trouble event | 41 | 90.24 | 92.51 | -2.27 | 4.64 |
| YES 90%+ | No event | 389 | 92.80 | 92.59 | +0.21 | 1.24 |
| YES 90%+ | Fouled out | 7 | 85.71 | 92.29 | -6.57 | 13.93 |
| NO 90%+ | Foul-trouble event | 126 | 95.24 | 93.51 | +1.73 | 1.77 |
| NO 90%+ | No event | 951 | 93.48 | 93.57 | -0.09 | 0.81 |
| NO 90%+ | Fouled out | 17 | 100.00 | 93.62 | +6.38 | 0.65 |

**Oracle bound.** A veto with perfect foresight of the event would drop 41 of 430 YES legs and raise the hit rate of the rest from 92.56% to 92.80%, a gain of 0.24 points. No pre-game feature can beat that.

The pre-game flag is far from an oracle:

| Class | P(event), `FT_HI20` | P(event), rest | Difference | Event effect on the leg | Largest possible flag effect |
|---|---:|---:|---:|---:|---:|
| YES 90%+ | 22.08% | 6.80% | 15.3 | -2.48 points | **-0.38 points** |
| NO 90%+ | 21.09% | 10.22% | 10.9 | +1.82 points | **+0.20 points** |

For `FT_HI15` the YES bound is 0.24 points. These bounds apply equally to any other pre-game predictor of foul trouble (opponent foul drawing, referee crew, matchup): even doubling the event rate for flagged players is worth about half a point.

### 6.6 Placed protected floors, Dec 21 to 26

657 placed NBA `*PROT` YES legs in `u794.jsonl`; 653 matched to a player; 650 with at least 5 games of history. 36 games, 175 players, 50 of them `FT_HI15`. The anchor `est` is the CLA-794 mid estimate (ask minus 1c on these legs), so the level of the residual carries the known protected haircut. The comparison of interest is between foul groups at the same price.

| Date | `FT_HI15` hits / legs | Mean est % | Rest hits / legs | Mean est % |
|---|---:|---:|---:|---:|
| Dec 21 | 73 / 76 (96.1%) | 86.6 | 148 / 194 (76.3%) | 85.7 |
| Dec 22 (new) | 2 / 2 | 85.0 | 14 / 16 | 85.8 |
| Dec 23 (new) | 28 / 34 (82.4%) | 90.7 | 93 / 104 (89.4%) | 90.9 |
| Dec 25 | 10 / 11 (90.9%) | 88.2 | 38 / 45 (84.4%) | 87.3 |
| Dec 26 (new) | 27 / 30 (90.0%) | 91.3 | 120 / 138 (87.0%) | 89.0 |
| **All** | 140 / 153 (91.5%) | | 413 / 497 (83.1%) | |
| **All except Dec 21** | 67 / 77 (87.0%) | | 265 / 303 (87.5%) | |

The apparent result that flagged protected floors hit more (first seen in CLA-236 and CLA-425) is one date. On the other four dates, three of them new to this topic, flagged and unflagged floors are level: 87.0% against 87.5%.

By price band:

| Band (est) | Foul group | Legs | Games | Hit % | Est % | Residual | SE |
|---|---|---:|---:|---:|---:|---:|---:|
| 0.96+ | Low / Middle / High | 18 / 17 / 22 | | 100 / 100 / 100 | 97.1 | | |
| Ask 0.96+ | Low / Middle / High | 25 / 21 / 32 | | 100 / 100 / 100 | 96.5 | | |
| 0.90-0.96 | Low | 91 | 28 | 89.01 | 91.90 | -2.89 | 2.78 |
| 0.90-0.96 | Middle | 70 | 26 | 82.86 | 92.23 | -9.37 | 5.09 |
| 0.90-0.96 | High | 80 | 28 | 87.50 | 92.10 | -4.60 | 3.38 |
| 0.90-0.96 | `FT_HI15` | 57 | 25 | 89.47 | 92.12 | -2.65 | 3.38 |
| 0.90-0.96 | Below 0.20 | 208 | 33 | 86.06 | 92.06 | -6.00 | 2.87 |
| Under 0.90 | Low | 125 | 29 | 76.00 | 83.62 | -7.62 | 4.88 |
| Under 0.90 | Middle | 124 | 30 | 83.06 | 83.90 | -0.83 | 3.02 |
| Under 0.90 | High | 103 | 29 | 86.41 | 83.71 | +2.70 | 4.39 |
| Under 0.90 | `FT_HI15` | 81 | 27 | 91.36 | 84.44 | +6.91 | 3.65 |
| Under 0.90 | Below 0.20 | 316 | 34 | 80.70 | 83.66 | -2.97 | 2.27 |

- Protected floors at an ask of 96c or more went 78 of 78, including 24 of 24 on `FT_HI15` players and 13 of 13 on `FT_HI20` players. The 96c rule needs no foul qualifier.
- Slope of the residual on `x1`: +2.10 points per SD (z 1.28), the wrong direction for a veto.
- Frozen-weight shift (the walk-forward YES coefficient known before each date: -0.1466 through Dec 21, -0.0943 after): Brier 0.1239 for the anchor, 0.1247 with the shift, t -1.88 by game. The shift makes protected floors worse.

### 6.7 NO ceilings and the one cell that stood out

Standing rule: no player NO ceiling traps on Kalshi tickets. This section is about calibration only.

The out-of-fold cell: NO 90%+ on `FT_HI20` players hit 143 of 147 (97.3% against a 93.7% mid). It is spread evenly: 44 of 45 assists, 63 of 65 points, 36 of 37 rebounds; no losing date among ten; 37 players.

Independent check on placed standard-series NO legs with est 90%+, on dates outside the walk-forward sample (Dec 1, 2, 22, 23, 26):

| Foul group | Legs | Games | Hit % | Est % | Residual | SE |
|---|---:|---:|---:|---:|---:|---:|
| Low | 93 | 23 | 94.62 | 93.52 | +1.10 | 2.76 |
| Middle | 79 | 23 | 88.61 | 93.71 | -5.10 | 3.76 |
| High | 77 | 24 | 96.10 | 93.95 | +2.16 | 2.14 |
| `FT_HI15` | 60 | 20 | 96.67 | 94.05 | +2.61 | 2.32 |
| `FT_HI20` | 31 | 14 | 96.77 | 94.04 | +2.73 | 3.33 |
| Below 0.20 | 218 | 28 | 92.66 | 93.66 | -1.00 | 1.87 |

The direction repeats (30 of 31), but 27 of those 31 legs are one date (Dec 23) and the gap to the rest is +3.7 with an SE of about 3.8.

Assessment:

- The cell is 1 of 217 cells examined in this pass, and its z of 2.25 is what the largest of 24 bucket cells looks like under no effect.
- The mechanism bound for this cell is +0.20 points (section 6.5). The observed +3.58 is 18 times that.
- Most likely noise. It is logged as shadow counter **L912-NOFT20** with one pre-registered forward test (section 9.3). No action.

### 6.8 Slate selection: Dabble accuracy and multiplier

Per test slate, pick up to 16 legs on distinct players from the 90%+ pool. Seven of ten slates had 16 eligible YES players.

**YES-only pool**

| Ranking rule | Picks | Hits | Hit % | Expected by mid % | Perfect slates | Mean ln posted multiple | `FT_HI15` picks |
|---|---:|---:|---:|---:|---:|---:|---:|
| Mid (baseline) | 139 | 131 | 94.24 | 94.46 | 3 | 0.68 | 38 |
| M2 probability | 139 | 133 | 95.68 | 94.42 | 4 | 0.68 | 30 |
| Pooled-fit probability | 139 | 133 | 95.68 | 94.41 | 4 | 0.69 | 26 |
| Mid, veto `FT_HI15` | 133 | 126 | 94.74 | 94.08 | 3 | 0.71 | 0 |
| Mid, veto `FT_HI20` | 135 | 127 | 94.07 | 94.12 | 3 | 0.71 | 12 |
| Highest foul rate first (mirror) | 139 | 128 | 92.09 | 92.79 | 2 | 0.93 | 87 |
| Lowest foul rate first | 139 | 128 | 92.09 | 92.49 | 1 | 0.98 | 6 |

**Both sides, top 16**

| Ranking rule | Picks | Hits | Hit % | Expected by mid % | Perfect slates |
|---|---:|---:|---:|---:|---:|
| Mid | 155 | 149 | 96.13 | 96.67 | 5 |
| M2 probability | 155 | 150 | 96.77 | 96.57 | 5 |
| Mid, veto YES `FT_HI15` | 155 | 149 | 96.13 | 96.65 | 5 |

**YES-only, top 8:** mid 74 of 78; M2 75 of 78; veto `FT_HI15` 73 of 77.

Ranking by the model gains two hits in 139 picks through two swapped legs. That is not evidence (an exact test on two discordant picks gives p 0.5). The mirror test is flat too: ranking foul-prone players first and last give the same 128 of 139. Posted multiple is unchanged. No rule here improves a 16-leg slip.

### 6.9 Tail totals and spreads

266 games where both teams have 5 or more earlier games. Residual = final total minus the DraftKings total carried in the summary. SD of the residual is 17.2 points. Tercile cuts of `GFT` (2.22 and 2.64 events per game) come from the train period.

| Period | `GFT` tercile | Games | Residual | SE | Over by 15+ | Under by 15+ | Over by 20+ | Under by 20+ |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Train, Oct 20 to Nov 17 | Low | 44 | -0.09 | 2.36 | 7 | 6 | 4 | 2 |
| Train | Middle | 44 | +0.95 | 2.35 | 9 | 6 | 4 | 3 |
| Train | High | 44 | +1.32 | 3.35 | 13 | 11 | 11 | 7 |
| Test, Dec 1 to 25 | Low | 63 | +0.26 | 2.09 | 15 | 13 | 10 | 7 |
| Test | Middle | 38 | +0.79 | 2.76 | 8 | 7 | 3 | 3 |
| Test | High | 33 | +1.02 | 2.86 | 6 | 5 | 2 | 2 |

| Regression | Train slope (t) | Test slope (t) |
|---|---|---|
| Total residual on `GFT` | -1.06 (-0.40) | -0.93 (-0.29) |
| Absolute total residual on `GFT` | +4.75 (2.97) | -0.58 (-0.31) |
| Total residual on team fouls per game | +0.05 (0.08) | -0.19 (-0.28) |
| Total residual on starters-only index | -1.74 (-0.47) | +2.28 (0.48) |
| Home margin vs spread on home-minus-away index | +1.56 (0.86) | +3.68 (1.49) |

In the train period, foul-prone matchups looked more dispersed (a synthetic "NO Over total + 20.5" booster would have hit 33 of 44 in the high tercile against 40 of 44 in the low). In the test period the order reversed: 31 of 33 against 53 of 63. Nothing carries forward to tail-total or spread boosters.

### 6.10 Pre-bet and post-mortem audit

| Class | Misses | With a realised event | Carrying `FT_HI15` pre-game | Flag share of all legs |
|---|---:|---:|---:|---:|
| YES 90%+ | 32 | 4 (12.5%) | 8 (25.0%) | 26.5% |
| NO 90%+ | 68 | 6 (8.8%) | 16 (23.5%) | 25.5% |

Flagged YES legs miss 7.0% of the time (8 of 114); unflagged miss 7.6% (24 of 316). The flag is not enriched among misses, so a pre-bet lint on it would only remove legs. The CLA-425 post-mortem tag stays as a description of what happened in a loss, with the reminder from that review that foul-state misses flipped none of 220 lost tickets.

## 7. Power

- Slope SE on ten dates: 0.97 points per SD (YES 90%+) and 0.71 (NO 90%+).
- The bound in 6.5 puts the true slope at no more than about 0.2 points per SD. A t of 3.0 needs an SE near 0.07, which is 1,000 to 1,900 slate dates at the current leg flow.
- In flagged legs: confirming a 0.38-point effect on `FT_HI20` YES floors at t 3.0 needs about 49,000 flagged legs (leg variance 0.069, design effect 1.14, target SE 0.127 points). The test set held 77.

More data of the same kind will not change the verdict in any useful time frame.

## 8. Multiple-testing ledger

File: `CLA-912_scripts/multiple_testing_ledger.jsonl`.

| Family | Cells | Promoted | Note |
|---|---:|---:|---|
| F1 walk-forward arm comparisons | 60 | 0 | largest abs t 1.89, a loss |
| F2 residual slopes | 20 | 0 | largest abs z 1.40 |
| F3 bucket cells | 24 | 0 | one cell z 2.25 (L912-NOFT20) |
| F4 calibration bands | 6 | 0 | descriptive |
| F5 selection rules | 14 | 0 | |
| F6 placed protected floors | 36 | 0 | |
| F7 placed standard NO and YES | 25 | 0 | |
| F8 totals and margins | 16 | 0 | one train-only t 2.97, reversed in test |
| F9 mechanism and realised states | 16 | 0 | descriptive |
| **Total** | **217** | **0** | |

## 9. Implementable output

### 9.1 Decision rule

```
foul_trouble_rate decision = NEUTRAL for every leg, every class.
Probability used downstream = production mid (unchanged).
Existing live safety vetoes T4 (4+ fouls by half) and P5 (5 fouls, over 6:00 left)
from CLA-610 are unchanged and were not retested here.
```

### 9.2 Pseudocode (shadow logger only)

```
for player in tonight's players:
    h    = player's games this season with minutes > 0 and slate < today
    n    = len(h); nft = count(g in h where q1_fouls >= 2 or half_fouls >= 3)
    p0   = (e25 + 20 * 0.0910) / (g25 + 20)          # prior season, else 0.0910
    ftr  = (nft + 10 * p0) / (n + 10)
    x1   = clip((ftr - 0.10) * 10, -1, 3)

for leg in tonight's tight NBA player legs (ask - bid < 0.05):
    e    = mid if side == YES else 1 - mid
    p_m1 = sigmoid(a + b * logit(e))                 # weights fit on legs before today
    p_m2 = sigmoid(a2 + b2 * logit(e) + c * x1)
    write shadow row (schema below) with decision = "NEUTRAL"
after grading: fill y, ev_f, min, b10 and update the L912-NOFT20 counter
```

Prototype: `CLA-912_scripts/cla912_foul_wf_shadow.py` (standard library only, never executed). The jq programs that produced every number are in `CLA-912_scripts/README.md`.

### 9.3 Shadow-output schema `cla912.nba09.wf.v1`

One JSON line per leg.

| Field | Type | Meaning |
|---|---|---|
| `schema` | string | `cla912.nba09.wf.v1` |
| `slate` | date | Slate date (UTC tip minus 10 h) |
| `asof_utc` | timestamp | Quote time; must be before tip |
| `ticker`, `side` | string | Kalshi contract and side |
| `player_id`, `player`, `market`, `rung` | | ESPN id, name, stat, threshold |
| `mid`, `ask`, `width` | number | Last pre-tip quote |
| `n_hist`, `nft`, `p0`, `ftr`, `x1` | number | As-of inputs |
| `flag` | string | `FT_HI20`, `FT_HI15` or `NONE` |
| `w_m1`, `w_m2` | arrays | Weights used, with `fit_through` date |
| `p_m0`, `p_m1`, `p_m2` | number | Leg-space probabilities |
| `decision` | string | Always `NEUTRAL` |
| `lead` | string or null | `L912-NOFT20` when side is NO, mid 0.90+ and `ftr` 0.20+ |
| `y`, `ev_f`, `pf`, `min`, `b10` | filled after grading | Outcome and realised foul state |

Example (real out-of-fold row, Dec 25):

```json
{"schema":"cla912.nba09.wf.v1","slate":"2026-12-25","ticker":null,"side":"yes","player_id":"3936299","player":"Jamal Murray","market":"player_points","rung":20,"mid":0.765,"ask":0.77,"width":0.01,"n_hist":20,"ftr":0.1131,"x1":0.1313,"flag":"NONE","p_m0":0.765,"p_m1":0.7635,"p_m2":0.7644,"decision":"NEUTRAL","lead":null,"y":1,"ev_f":false,"pf":1,"min":37,"b10":34.6}
```

### 9.4 Promotion criteria (pre-registered)

A foul-trouble input may be proposed to Blaine only if all hold on results dated after Dec 26, 2026:

1. Date-clustered Brier gain of M2 over M1 with t at or above 3.0 in a 90%+ class, on at least 40 fresh slate dates.
2. Same sign in both halves of the forward window.
3. The gain survives against the raw mid as well as against M1.
4. Paper test on single contracts first; every version counted in the ledger; one untouched holdout kept.
5. Blaine's sign-off before any live use.

Section 7 shows criterion 1 is out of reach for the main effect.

Single forward test for **L912-NOFT20** (shadow counter only): tight standard-series NO legs with mid 0.90+ on players with `ftr` 0.20+, first 260 such legs after Dec 26 (about 18 slates). Pass only if the residual against the mid is +3.0 points or more with game-clustered t at or above 3.0. Otherwise retire it without a retest. Even on a pass it could inform only non-Kalshi "less" legs, since player NO ceilings are barred from Kalshi tickets.

### 9.5 Reopening rule

Do not queue a pass 5. Reopen only if a new information source that is not a box-score rate appears (for example a pre-tip coach statement feed on foul management), and then first check it against the 0.24-point oracle ceiling in section 6.5.

## 10. Limits

- One season; 15 leg dates, 10 of them out of fold; protected floors on 5 dates.
- Three markets only in the walk-forward (points, rebounds, assists). Threes, PRA and blocks appear only in the placed protected sample.
- The placed-leg anchor is a mid estimate (ask minus 1c on protected legs), not a two-sided mid.
- Ticker-to-player matching used first initial plus surname plus last team; 26 of 3,051 legs were left unmatched and 21 more had under 5 games of history or no price.
- On box-gap dates the as-of rate is stale by up to three games. It is still strictly pre-game.
- The DraftKings total in the summary is treated as the closing line.
- M3's starter interaction uses the confirmed lineup (section 4).
- Program logic was checked by parity with the CLA-236 values (1,078 of 1,078), not by an independent implementation.

## 11. Files

`research/claude_architect/reports/CLA-912_scripts/`:

| File | Rows | Content |
|---|---:|---|
| `README.md` | | Programs, helpers, golden values, traps |
| `stage_a_pg.jsonl` | 7,578 | Rebuilt player-game foul states through Dec 25 (replaces the lost CLA-236 copy) |
| `games912.jsonl` | 344 | Game total, spread, scores, officials |
| `wf912.jsonl` | 20 + 5,944 | Fold weights, then out-of-fold legs with arm probabilities |
| `placed912.jsonl` | 1 + 3,051 | Parity line, then placed NBA player legs with as-of rate |
| `summary_dates.jsonl` | 346 | Game id, header date, completed flag only |
| `multiple_testing_ledger.jsonl` | 9 | Families and cell counts |
| `cla912_foul_wf_shadow.py` | | Unexecuted Python port |
