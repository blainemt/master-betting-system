# CLA-929 — Walk-forward validation, pass 4: possession length and transition frequency

Worker 8, 2026-12-30, 5:37–6:10 AM PT. Research and spec only. Nothing here was wired, placed, committed or pushed. No SQLite file, `-wal`/`-shm` file or protected app was opened. No RFQ was created or accepted. Newest game outcome used: Dec 25, 2026. Every input is filtered to Pacific slate dates before Dec 27, 2026 inside the first stage, before anything is written.

## 0. Read this first

**Verdict: reject, for the fourth time, and now on two seasons.** Possession length and transition frequency do not improve hit rate or calibration on 90%+ legs, protected floors, NO ceilings or tail-total boosters. No leg probability, rung, gate or stake changes. No new shadow flag is opened. One data-quality guard is specified (§2.3, §12.2).

**What this pass adds to CLA-163, 253, 348, 442, 534 and 627.** Those six briefs used one season (2026-27, 344 games). This pass rebuilds the same possession table on a second, unseen NBA season and uses it four ways:

| New in this pass | Size |
|---|---|
| 2025-26 NBA possession table from `data/nba_factors/summary_slim` | 1,231 games, 2,462 team-games, 165 slate dates |
| Cross-season and within-season stability of the four team rates | 30 teams, two seasons |
| Raw and controlled test of the one open NBA lead (points vs opponent transition allowed) on synthetic 90% floors and ceilings | 21,754 player-games; 12,286 floor legs and 12,286 ceiling legs |
| Chronological walk-forward: five monthly expanding folds in 2025-26, plus a frozen cross-season fold on 2026-27 | 8,876 + 1,866 out-of-fold legs per leg class |
| Frozen-coefficient test against the Kalshi mid on real legs | 8,750 graded NBA legs, 17 slate dates (Dec 3–25) |
| Tail-total test on a second season | 1,104 non-overtime games (2025-26) beside the 255 lined games of pass 1 |
| A feed clock convention difference between the two seasons' files | §2.3 |

**What was not run, and why.**

| Not run | Reason |
|---|---|
| New real legs after Dec 26 | Sealed holdout. The pre-registered criteria in CLA-163 §11 can only be read on those legs, so they are not read here |
| NCAAB second season | Only 2026-27 play-by-play is on disk. The NCAAB lead (NO Over in low-transition games) gets an NBA mirror test (§8), no new NCAAB legs |
| 2025-26 against a market price | No 2025-26 odds file is readable here. The unseen season is scored against a form baseline, which makes it a necessary-condition test, not an edge test (§7.1) |
| NFL, NHL, NCAAF, MLB | The construct is basketball only. The other four sports' analogues were tested and closed for legs in CLA-534 [V] |
| New Dabble legs | No graded NBA Dabble legs exist beyond the 295 scored in CLA-163 that are outside the holdout |
| Real `*PROT` legs | The 351-leg protected panel pass 1 used is no longer on disk, and CLA-253 already scored the only later unsealed slate (Dec 26). Protected floors are tested here on synthetic star floors (§7.4) |
| Python, DuckDB, Runpod | `python3 -c` was refused in this runner. Every number comes from inline `jq`. Nothing here is heavy enough to offload: the longest stage ran about 90 seconds |

**Labels.** [M] measured here; [C] computed from measured values; [V] read from an earlier report.

## 1. Bottom line

1. **The pass-1 table reproduces exactly.** A text-only rebuild (no ESPN flags) gives 99.14 possessions per team-game, 15.87% transition share and 14.46 s mean possession length on the 344 games of 2026-27, and Boston 99 possessions with 13 in transition in game 401909088. All match CLA-163's golden values [M].
2. **The two seasons' files stamp rebounds differently, so raw rates are not comparable across them.** In the 2025-26 file a defensive rebound is stamped 2.6 s after the miss; in the 2026-27 file it carries the miss's clock in 99.8% of cases. The "8-second" transition share is 22.9% in one file and 15.9% in the other for that reason alone: re-timing 2025-26 from the miss gives 15.9% [M]. Everything below is standardised inside a season.
3. **The rates are real team traits.** Cross-season correlation across the 30 teams: offensive possession length 0.79, defensive possession length 0.65, transition share 0.63, transition share allowed 0.62 [M].
4. **They predict the process on the unseen season as well as on the first one.** 2,304 team sides: expected against realised possession length r = 0.60, transition share r = 0.35 [M].
5. **Tail totals: null on 1,104 more games.** Against a ratings baseline, expected pace and expected transition correlate with the size of the total miss at −0.02 and +0.02 (one standard error is 0.03). No third of games has a tail rate that differs in the same direction in both seasons [M].
6. **The open NBA lead replicates in raw form and then disappears under control.** On the unseen season, scorers beat their own form by +0.061 SD per SD of opponent transition allowed (z = 6.4, 13,143 player-games). With the opponent's defensive rating and pace in the regression the coefficient is +0.009 (z = 0.6); the defensive rating takes it all (+0.070, z = 5.6) [M]. The market prices defensive rating and pace through the total and the spread.
7. **Walk-forward: transition adds nothing to a defence-only model.** Out of fold on 8,876 floors, adding transition to the opponent's defensive rating changes Brier by −0.16 × 10⁻⁴ (z = −0.7); on 8,876 NO ceilings by −0.09 × 10⁻⁴ (z = −0.7) [M].
8. **Protected star floors: no out-of-fold gain even against the form baseline.** 2,786 star floors: Brier change +0.21 × 10⁻⁴ (z = 0.1). The top and bottom thirds by the feature model hit 89.8% and 89.3% where it predicted 90.9% and 88.0% [M].
9. **Against the Kalshi mid, the frozen coefficient is worth 0.04% of Brier.** The controlled 2025-26 coefficient moves points-leg Brier by −0.62 × 10⁻⁴ on a base of 1,441 × 10⁻⁴; the raw coefficient by −2.2 × 10⁻⁴ (z = −1.3). Pass 1's bar was −5 × 10⁻⁴ on points YES; the best any fixed offset reaches on the legs that produced the lead is −2.9 × 10⁻⁴ (z = −0.8) [M].
10. **What is still open, stated plainly.** On real points legs the signed residual against the mid still slopes +1.8 points per SD at game-side level (z = 1.95, 176 sides), and the market's own controls do not explain it (defensive rating z = 0.7, pace z = 1.1) [M]. The second season says the mechanism behind it is ordinary defence. The pooled two-season controlled estimate is +0.016 ± 0.012 SD per SD, about +0.3 points of hit rate per SD at a 90% rung [C]. At that size the pre-registered test would need about 114,000 new points legs [C].
11. **90%+ real legs do not get safer.** Flagged-high points legs at mid ≥ 0.90: 225 legs hit 90.7% against a 92.9% mid. The rest: 438 legs, 93.2% against 93.0% [M]. That is the lead's sign on the NO side and it is inside noise (z ≈ −1.1).
12. **Decision.** Reject for every leg class. Keep the two CLA-163 shadow flags running at $0 under their existing criteria, add a futility stop (§12.3), add the clock-mode guard to the logger spec (§12.2). About 310 statistical looks were taken in this pass; the family total is now about 560.

## 2. Data

### 2.1 Sources read [M]

| Source | Use | Rows |
|---|---|---|
| `data/nba_factors/summary_slim/*.json` | 2025-26 play-by-play (`p`, `c`, `t`, `x`, running score, team) | 1,237 files; 1,231 games kept |
| `data/raw/nba_v2/summary/*.json` | 2026-27 play-by-play and DraftKings close | 344 final games through Dec 25 |
| `CLA-911_scripts/s2c_feat.jsonl` | Player-game points with previous-20-game mean and SD, both seasons | 34,346 rows; 21,754 with 8+ prior games and 60+ attempts |
| `CLA-627_scripts/legs627.jsonl` | Real Kalshi NBA legs with last pre-game mid, result and CLA-163 features | 8,750 legs: 3,185 points, 2,376 assists, 3,189 threes; 2,181 at mid ≥ 0.90 |

Dropped from 2025-26: the four All-Star exhibition files (ESPN ids 401838140–401838143) and two Oct 20, 2026 games misfiled in that folder (they are kept once, in 2026-27). Season is assigned by slate date.

### 2.2 Parity with pass 1 [M]

The 2025-26 file has no `shootingPlay`, `scoringPlay` or `scoreValue` fields, so the reconstruction was rewritten to use text only and then run on both seasons.

| Check, 2026-27, 344 games | Pass 1 | This pass |
|---|---|---|
| Possessions per team-game | 99.14 | 99.14 |
| Transition share at 8 s | 15.87% | 15.87% |
| Mean possession length | 14.46 s | 14.46 s |
| Game 401909088: Boston, Detroit (possessions, transition) | 99, 13; 98, 12 | 99, 13; 98, 12 |
| Split-half r: `tr_o`, `tr_d`, `apl_o`, `apl_d` | 0.605, 0.538, 0.879, 0.512 | 0.605, 0.538, 0.879, 0.512 |
| `apl_g` and `tr_g` against the closing total | −0.764, +0.449 | −0.764, +0.449 |
| `apl_g` and `tr_g` against the total residual | +0.075, +0.027 | +0.075, +0.027 |

Points rebuilt from running-score changes equal the final score in 92.0% of 2026-27 team-games and 93.9% of 2025-26 team-games (pass 1 used `scoreValue` and got 100%). Every rate below uses the final score, so this does not enter any result.

### 2.3 The clock convention differs between the two files [M]

| Quantity | 2025-26 file | 2026-27 file |
|---|---|---|
| Possessions per team-game | 100.21 | 99.14 |
| Live-ball start share | 40.6% | 40.1% |
| Transition share at 8 s | 22.85% | 15.87% |
| Mean possession length | 13.49 s | 14.46 s |
| Clock gap, missed shot to the player defensive rebound that follows | mean 2.57 s; zero in 3.4% of 871 pairs (16 games) | mean 0.01 s; zero in 99.8% of 419 pairs (8 games) |
| 2025-26 with rebound starts re-timed from the miss | transition share 15.93%; possession length 14.39 s | (15.87%; 14.46 s) |

Possessions and live-ball starts agree, so the game is the same. What differs is the time base: the 2025-26 file gives the rebound its own clock, the 2026-27 file gives it the miss's clock. A rebound-started possession therefore looks about 2.6 s longer in 2026-27, and "first action within 8 s" there means about 5.4 s after the ball was actually secured. Pass 1's own 10-second variant on 2026-27 (21.4% [V]) sits next to the 2025-26 8-second figure for that reason.

The last row is the confirmation. Re-running all 1,231 games of 2025-26 with each rebound-started possession timed from the preceding miss brings the transition share to 15.93% and the mean possession length to 14.39 s, within 0.1 points and 0.1 s of 2026-27. The convention accounts for the whole gap; the league did not change. The harmonised table (`s1h_2526.jsonl`) is kept as a check only. The tests below use each season's native convention with within-season z-scores.

Consequences:

- Raw `tr_*` and `apl_*` values must never be compared, pooled or thresholded across the two conventions. This pass standardises every feature inside a season.
- The frozen CLA-163 flags are ranks (1–10 of 30) and trailing percentiles, so they survive a level shift. They do not survive a change of convention part-way through a season: as-of sums would mix two time bases. The guard in §12.2 detects that from one number per game.
- The cause is not established here. It may be the feed or the way the slim file was written.

## 3. Feature definitions

Unchanged from CLA-163 §3 except for the text-only classifier and the within-season standardisation.

**Play classes (text only).** F: type contains `Free Throw`. S: not F and text contains ` makes `, ` misses ` or ` blocks `. T: type contains `Turnover`, or type is `Traveling`. O: `Offensive Rebound`. D: `Defensive Rebound` by a player; d: the same with `team rebound` in the text. Everything else is ignored. A play scores the change in the running total since the previous play.

**Possession.** A maximal run of classed plays by one team inside one period. Start type P (first run of a period), D or d (run opens with a defensive rebound, start = the rebound's clock), L (previous run ended on a turnover whose text contains `steals`), M (previous run ended on a make), X (anything else). `first_action` = start to the run's first S, F or T. Length = start to the run's last play, kept when 0–60 s.

**Transition possession.** Start type D or L and `first_action ≤ 8` s.

**As-of team rates.** Sums over the team's games on strictly earlier slate dates of the same season, shrunk to the as-of league rate with 300 possessions: `sh(num, den, 300, L) = (num + 300·L)/(den + 300)`.

| Feature | Formula |
|---|---|
| `tr_o`, `tr_d` | transition possessions over possessions, own offence and opponents' offence |
| `apl_o`, `apl_d` | possession seconds over timed possessions, own and opponents' |
| `ortg`, `drtg` (controls, new) | points scored per own possession; points allowed per opponent possession |
| `pace` (control, new) | (own + opponent possessions) / (2 × games) |

**Matchup terms (team S, opponent O).** `tr_exp = tr_o(S)·tr_d(O)/L.tr`; `apl_exp = apl_o(S) + apl_d(O) − L.apl`; `tr_g = tr_exp(S) + tr_exp(O)`; `apl_g = mean of the two apl_exp`; `tr_gap`, `apl_gap` = absolute difference of the two teams' offensive rates; `opp_trd = tr_d(O)`.

**Ratings baseline for totals (new, 2025-26 has no market line).** `x_pts(S) = pace(S)·pace(O)/L.pace × ortg(S)·drtg(O)/L.ppp`; the game baseline is the sum of both sides.

**Standardisation.** `z_x = (x − mean)/SD` over game sides of the same season with 5+ prior games for both teams. The scale constants use the whole season; the feature values do not. For live logging the scale comes from the trailing 30 slate dates (CLA-163 §10.1).

**Synthetic 90% rungs for points.** For a player-game with previous-20-game mean `m20`: `u = 1.6·sqrt(m20 + 1)`; floor rung `kf = floor(m20 − 1.28u + 0.5)` (YES hits when points ≥ `kf`); ceiling rung `kc = ceil(m20 + 1.28u + 0.5)` (NO hits when points < `kc`). Eligible: `m20 ≥ 10` and `kf ≥ 3`. Stars: `m20 ≥ 18`. Realised hit rates are 89.7% and 90.0% in 2025-26, so the rungs sit where intended [M].

## 4. Stability of the team rates (new) [M]

| Rate | Cross-season r (2025-26 vs 2026-27 to Dec 25) | Split-half r, 2025-26 | First 41 games vs the rest, 2025-26 | First 23 games vs games 42+ |
|---|---|---|---|---|
| Offensive possession length | 0.791 | 0.973 | 0.800 | 0.747 |
| Defensive possession length | 0.645 | 0.519 | 0.532 | 0.443 |
| Transition share, offence | 0.632 | 0.850 | 0.674 | 0.535 |
| Transition share allowed | 0.622 | 0.521 | 0.616 | 0.546 |
| Possessions per game | 0.662 | 0.857 | 0.833 | 0.823 |

Between-team SD: transition share 1.6 points (offence) and 1.2 points (allowed) in 2025-26; possession length 0.64 s (offence) and 0.25 s (defence).

Reading: the offensive rates are strong, lasting traits. The two defensive rates are weaker (split-half near 0.52) and the one the open lead rests on, transition share allowed, carries only 0.55 from a 23-game start into the second half of a season. At r = 0.55 a team's rate over its first 23 games explains about 30% of the variance in its rate after game 41 [C], so a top-10 flag set in December is a weak description of the same defence in March.

## 5. Does it predict the process on the unseen season? [M]

Sides where both teams have 5+ prior games.

| Realised quantity | Season | Sides | r, own rate | r, opponent rate | r, matchup term |
|---|---|---|---|---|---|
| Transition share | 2025-26 | 2,304 | 0.302 | 0.181 | 0.349 |
| Transition share | 2026-27 | 532 | 0.263 | 0.221 | 0.355 |
| Possession length | 2025-26 | 2,304 | 0.574 | 0.163 | 0.596 |
| Possession length | 2026-27 | 532 | 0.420 | 0.170 | 0.469 |

`apl_g` against realised possessions per team: −0.504 (2025-26), −0.407 (2026-27). The construct is valid and repeatable. That was never the question; the question is whether the price already holds it.

## 6. Tail-total boosters on two seasons

### 6.1 Baselines [M]

| Baseline | Games | RMSE of the total | Bias |
|---|---|---|---|
| Ratings baseline, 2025-26 | 1,104 | 18.41 | −2.36 |
| Ratings baseline, 2026-27 | 255 | 18.13 | −2.22 |
| DraftKings close, 2026-27 | 255 | 16.89 | — |

The ratings baseline correlates 0.79 with the close where both exist. It is weaker than the market, so a feature that fails against it has no route to working against the close.

### 6.2 Correlation with the miss [M]

One standard error of r is 0.030 at 1,104 games and 0.063 at 255.

| Pair | 2025-26, ratings baseline | 2026-27, ratings baseline | 2026-27, close |
|---|---|---|---|
| `apl_g` vs residual | −0.053 | +0.154 | +0.075 |
| `tr_g` vs residual | +0.048 | −0.031 | +0.027 |
| `apl_g` vs absolute residual | −0.021 | −0.099 | −0.045 |
| `tr_g` vs absolute residual | +0.022 | +0.064 | +0.049 |
| `apl_gap` vs absolute residual | +0.032 | −0.005 | −0.032 |
| `tr_gap` vs absolute residual | +0.057 | −0.031 | −0.037 |

Nothing reaches two standard errors on the large season, and the mean-residual signs flip between seasons. A tail leg needs the absolute-residual rows; they are all inside ±0.06 on 1,104 games.

### 6.3 NO-side hit rate by third [M]

Thirds are cut inside each season. Read across a row: only a difference between thirds means anything, because the ratings baseline runs 2.4 points high.

| Leg (NO side) | Sample | Low `tr_g` | Middle | High `tr_g` | Fast `apl_g` | Middle | Slow `apl_g` |
|---|---|---|---|---|---|---|---|
| NO Over baseline+15 | 2025-26, 368 per third | 84.5% | 80.4% | 82.3% | 80.2% | 81.5% | 85.6% |
| NO Over baseline+20 | 2025-26 | 89.9% | 87.2% | 88.9% | 87.0% | 87.2% | 91.8% |
| NO Over baseline+24 | 2025-26 | 94.6% | 91.6% | 92.7% | 92.4% | 91.6% | 94.8% |
| NO Under baseline−15 | 2025-26 | 73.4% | 76.9% | 76.1% | 77.2% | 75.5% | 73.6% |
| NO Under baseline−24 | 2025-26 | 89.4% | 88.9% | 88.9% | 88.6% | 89.1% | 89.4% |
| NO Over close+15 | 2026-27, 85 per third | 85.9% | 72.9% | 76.5% | 80.0% | 76.5% | 78.8% |
| NO Over close+20 | 2026-27 | 91.8% | 88.2% | 83.5% | 89.4% | 88.2% | 85.9% |
| NO Over close+24 | 2026-27 | 95.3% | 92.9% | 89.4% | 92.9% | 90.6% | 94.1% |
| NO Under close−15 | 2026-27 | 74.1% | 88.2% | 81.2% | 80.0% | 84.7% | 78.8% |
| NO Under close−24 | 2026-27 | 91.8% | 97.6% | 90.6% | 95.3% | 91.8% | 92.9% |

- The largest contrast on the big season is slow against fast on NO Over +20: 91.8% against 87.0% (z ≈ 2.1) [C]. Against the close in 2026-27 the same contrast is 85.9% against 89.4%, the other way. That is the ratings baseline under-weighting pace, which the close does not do (r = −0.76 with `apl_g`).
- NO Over +24 in high-transition games: 92.7% against 94.6% for low (2025-26, z ≈ −1.1) and 89.4% against 95.3% (2026-27 against the close, z ≈ −1.5) [C]. Same sign twice, neither significant, one of 30 cells. It is recorded in the ledger as an observation and is not flagged.
- NO Under tails are flat.

**Verdict for boosters: reject.** Distance from the close remains the number for a tail-total leg. No possession feature filters a booster.

## 7. Points legs against opponents who allow transition (the open NBA lead)

CLA-163 §8.2 found points legs beating the mid by +1.4 points per SD of `opp_trd` (z = 2.4) and logged a rank flag. The mechanism offered was "a defence that gives up early offence gives up points". The unseen season tests the mechanism.

### 7.1 Raw replication [M]

Outcome: standardised points residual `(pts − m20)/u`. Standard errors are clustered by game side. This is a form baseline with no market information, so a positive result is necessary, not sufficient.

| Sample | Player-games | Game sides | Slope per SD of `opp_trd` | z |
|---|---|---|---|---|
| 2025-26, `m20 ≥ 8` | 13,143 | 2,222 | +0.061 | 6.4 |
| 2025-26, before Jan 15 | 5,537 | 966 | +0.024 | 1.9 |
| 2025-26, Jan 15 onward | 7,606 | 1,256 | +0.101 | 7.3 |
| 2025-26, stars (`m20 ≥ 18`) | 3,299 | 1,842 | +0.066 | 3.5 |
| 2026-27, `m20 ≥ 8` | 2,390 | 448 | +0.063 | 3.5 |
| 2026-27, stars | 589 | 401 | +0.151 | 4.1 |

Same sign and almost the same size in both seasons. The other opponent traits do the same thing on 2025-26: defensive rating +0.069 (z = 7.5), opponent pace +0.058 (z = 6.2), `apl_g` −0.055 (z = −5.8). `opp_trd` correlates 0.56 with defensive rating and 0.34 with pace (0.47 and 0.41 in 2026-27).

Synthetic 90% rungs by third of `opp_trd`:

| Leg class | Season | Low third | Middle | High third | Slope, points per SD (z) |
|---|---|---|---|---|---|
| Floors (YES), `m20 ≥ 10` | 2025-26 | 3,509 legs, 88.4% | 3,211, 89.5% | 3,700, 91.2% | +1.26 (4.3) |
| Floors | 2026-27 | 591, 91.4% | 611, 91.0% | 664, 93.1% | +0.87 (1.3) |
| Star floors, `m20 ≥ 18` | 2025-26 | 1,086, 89.1% | 1,040, 88.9% | 1,173, 91.3% | +1.05 (2.0) |
| Star floors | 2026-27 | 187, 91.4% | 193, 86.0% | 209, 94.7% | +1.90 (1.8) |
| Ceilings (NO), `m20 ≥ 10` | 2025-26 | 3,509, 91.0% | 3,211, 90.6% | 3,700, 88.4% | −1.12 (−3.6) |
| Ceilings | 2026-27 | 591, 92.1% | 611, 87.4% | 664, 88.3% | −1.26 (−2.1) |
| Star ceilings | 2025-26 | 1,086, 93.7% | 1,040, 92.1% | 1,173, 91.5% | −0.99 (−1.9) |
| Star ceilings | 2026-27 | 187, 93.6% | 193, 92.2% | 209, 89.0% | −1.78 (−1.6) |

### 7.2 Controlled decomposition [M]

One observation per game side (the mean over that side's eligible players), regressed on standardised `opp_trd`, opponent defensive rating, opponent pace and `apl_g`.

| Outcome | Season | Sides | `opp_trd` alone | `opp_trd` with controls | Defensive rating | Opponent pace | `apl_g` |
|---|---|---|---|---|---|---|---|
| Points residual (SD) | 2025-26 | 2,210 | +0.068 (6.6) | **+0.009 (0.6)** | +0.070 (5.6) | +0.030 (2.1) | −0.033 (−2.4) |
| Floor hit (points) | 2025-26 | 2,210 | +1.36 (4.6) | **+0.38 (1.0)** | +1.29 (3.5) | +0.65 (1.6) | −0.05 (−0.1) |
| Ceiling NO hit (points) | 2025-26 | 2,210 | −1.48 (−4.3) | **−0.36 (−0.8)** | −1.33 (−3.1) | −0.53 (−1.1) | +0.66 (1.4) |
| Points residual (SD) | 2026-27 | 448 | +0.074 (3.2) | +0.051 (1.8) | +0.005 (0.2) | +0.061 (1.8) | +0.022 (0.7) |
| Floor hit (points) | 2026-27 | 448 | +1.08 (1.6) | +0.04 (0.1) | +1.39 (1.8) | +0.85 (0.9) | +0.21 (0.2) |
| Ceiling NO hit (points) | 2026-27 | 448 | −1.42 (−1.7) | −2.30 (−2.2) | +1.87 (1.9) | −0.58 (−0.5) | −0.51 (−0.5) |

On the large season the transition coefficient loses 87% of its size and the defensive rating carries the effect. On the 448 sides of 2026-27 the split between the two correlated regressors is not resolved (the defensive rating takes the wrong sign on ceilings). Inverse-variance pooling of the two controlled estimates [C]:

| Outcome | Pooled `opp_trd` coefficient | z |
|---|---|---|
| Points residual | +0.016 ± 0.012 SD per SD | 1.3 |
| Floor hit | +0.31 ± 0.35 points per SD | 0.9 |
| Ceiling NO hit | −0.68 ± 0.42 points per SD | −1.6 |

One more cell from the same regressions, reported because it is large. Team points minus the ratings baseline, in units of 12 points: on 2025-26 `opp_trd` is +0.026 alone (z = 1.2) and +0.026 with controls (z = 0.9). On 2026-27 it is +0.009 alone (z = 0.2) and +0.186 with controls (z = 3.3), with the defensive rating at −0.270 (z = −5.0). The ratings baseline already contains the defensive rating, so on the short season this is the baseline's own defence term being pulled back, with the correlated transition term taking the other side. It does not appear on the long season, and against the close the game-level version is r = +0.027 (§6.2).

### 7.3 Chronological walk-forward [M]

Design. Baseline `p0` = hit rate of all earlier legs. Model U = `p0 + b·z_trd`. Model M = `p0 + c·z_drtg`. Model UM = both, fitted jointly. Coefficients come from earlier dates only; predictions are clipped to [0.50, 0.995]. Folds 1–5 test Dec, Jan, Feb, Mar and Apr of 2025-26 on everything before them. Fold 6 freezes the full-2025-26 fit and scores 2026-27 through Dec 25. Brier changes are × 10⁻⁴ with date-clustered z; negative is better.

**Floors (YES), `m20 ≥ 10`**

| Fold | Train legs | Test legs | Hit | `b`, points per SD | `b` after defence | U vs baseline | UM vs M |
|---|---|---|---|---|---|---|---|
| Dec 2025 | 1,544 | 1,932 | 89.8% | +1.14 | +0.43 | +1.03 (0.6) | +0.43 (0.8) |
| Jan 2026 | 3,476 | 2,222 | 90.2% | +0.61 | −0.02 | −1.10 (−1.3) | +0.05 (1.9) |
| Feb 2026 | 5,698 | 1,536 | 88.6% | +0.85 | +0.54 | −1.75 (−1.1) | −0.34 (−0.5) |
| Mar 2026 | 7,234 | 2,330 | 89.6% | +0.99 | +0.58 | −3.04 (−2.9) | −0.58 (−1.2) |
| Apr 2026 | 9,564 | 856 | 89.4% | +1.26 | +0.69 | −1.47 (−0.7) | −0.51 (−0.6) |
| **Pooled 2025-26** | — | **8,876 (125 dates)** | 89.6% | — | — | **−1.29 (−2.1)** | **−0.16 (−0.7)** |
| 2026-27, frozen | 10,420 | 1,866 | 91.9% | +1.26 | +0.71 | −0.73 (−0.4) | +0.03 (0.0) |

Baseline Brier 0.0932. Defence alone against the baseline: −1.25 (z = −1.4).

**Ceilings (NO), `m20 ≥ 10`**

| Fold | Test legs | Hit | `b` | `b` after defence | U vs baseline | UM vs M |
|---|---|---|---|---|---|---|
| Dec 2025 | 1,932 | 90.0% | −0.33 | −0.24 | +0.22 (0.4) | +0.18 (0.6) |
| Jan 2026 | 2,222 | 91.4% | −0.06 | +0.11 | −0.10 (−1.6) | +0.04 (0.4) |
| Feb 2026 | 1,536 | 90.1% | −0.32 | +0.04 | −1.44 (−4.7) | +0.09 (3.1) |
| Mar 2026 | 2,330 | 90.0% | −0.77 | −0.28 | −2.23 (−2.5) | −0.43 (−1.8) |
| Apr 2026 | 856 | 88.4% | −1.04 | −0.52 | −3.02 (−1.7) | −0.46 (−0.7) |
| **Pooled 2025-26** | **8,876** | 90.2% | — | — | **−1.10 (−3.2)** | **−0.09 (−0.7)** |
| 2026-27, frozen | 1,866 | 89.2% | −1.12 | −0.56 | −1.67 (−1.3) | −1.60 (−3.4) |

Baseline Brier 0.0884. Defence alone against the baseline: −1.73 (z = −4.0).

**Calibration buckets, pooled 2025-26, out of fold**

| Leg class | Bucket | Legs | Predicted | Hit |
|---|---|---|---|---|
| Floors | Top third by model U | 2,959 | 91.0% | 90.6% |
| Floors | Bottom third by model U | 2,958 | 88.9% | 88.3% |
| Floors | Transition raises the defence-only prediction by 0.3+ points | 1,200 | 90.2% (defence-only) | 89.3% |
| Floors | Transition lowers it by 0.3+ points | 1,761 | 89.9% (defence-only) | 88.4% |
| Ceilings | Top third by model U | 2,959 | 90.6% | 91.0% |
| Ceilings | Bottom third by model U | 2,958 | 88.8% | 89.6% |
| Ceilings | Transition raises the defence-only prediction | 741 | 89.8% | 90.2% |
| Ceilings | Transition lowers it | 347 | 89.5% | 85.6% |

Reading:

- Against a baseline that knows nothing about the opponent, the feature sorts legs (floors 90.6% against 88.3%). That is the opponent mattering, which is not news.
- Against a baseline that knows the opponent's defensive rating, the feature adds −0.16 and −0.09 × 10⁻⁴ of Brier on 8,876 legs each. It is redundant with the defensive rating on the season that has the power to tell them apart.
- The ceiling bucket where transition lowers the defence-only prediction is the one place the feature shows something of its own: 347 legs hit 85.6% against 89.5% predicted (about −2.3 standard errors at leg level [C]). It comes from the March and April folds (97 legs at 82.5%, 125 at 84.0%); December's 125 legs hit 89.6%. Across all 8,876 ceilings the same contrast is −0.09 × 10⁻⁴.
- Two UM-vs-M cells pass |z| = 3.1. The frozen cross-season fold on ceilings: UM beats M by 1.60 × 10⁻⁴ (z = −3.4). In that fold the defence-only model is itself mis-signed (§7.2, +1.87), so the contrast flatters the feature; the direct comparison, U against the baseline, is −1.67 at z = −1.3. And March star ceilings: −0.48 × 10⁻⁴ (z = −3.2), from a fold in which no leg's prediction moved by as much as 0.3 points. One fold (February ceilings) goes the other way at z = +3.06 with +0.09. None of the four pooled UM-vs-M contrasts passes |z| = 1.7. These are not treated as findings.

### 7.4 Protected star floors [M]

Synthetic star floors (`m20 ≥ 18`) stand in for `*PROT` YES points floors.

| Test | Legs | Result |
|---|---|---|
| Walk-forward U vs baseline, pooled 2025-26 | 2,786 | +0.21 × 10⁻⁴ (z = 0.1) |
| Walk-forward UM vs M, pooled 2025-26 | 2,786 | −0.15 × 10⁻⁴ (z = −0.3) |
| Frozen fold on 2026-27, U vs baseline | 589 | −2.95 × 10⁻⁴ (z = −1.3) |
| Frozen fold on 2026-27, UM vs M | 589 | −0.08 × 10⁻⁴ (z = −0.1) |
| Top third by model U | 929 | predicted 90.9%, hit 89.8% |
| Bottom third by model U | 928 | predicted 88.0%, hit 89.3% |

A 2.8-point predicted spread came back as 0.4 points. For stars the feature does not sort floors even against the form baseline. With CLA-163 (351 real protected legs, z = 1.1 after game clustering, wrong sign on points) and CLA-253 (forward day z = 0.3) [V], protected star floors are closed for this family. `*PROT` stays mandatory on every YES player prop; nothing here routes a leg to a standard contract.

### 7.5 NO ceilings and right-tail breakouts [M]

Star ceilings, pooled 2025-26: U vs baseline +0.04 × 10⁻⁴ (z = 0.1); UM vs M +1.72 × 10⁻⁴ (z = 1.7, worse). Top and bottom thirds by model U hit 93.8% and 93.4%. No feature here marks a tighter ceiling rung as safe, and none marks a breakout. The standing rule holds: no player NO ceiling traps; when the safer rung is at its exposure cap, switch to a different player.

### 7.6 Real Kalshi legs [M]

**Frozen offset.** The 2025-26 coefficient is applied unchanged to the last pre-game mid: `p′ = σ(logit(mid) + 1.702·s·β·z_trd)`, `s = +1` for YES and −1 for NO, `z_trd` standardised over the 218 game sides in the panel (mean 0.1539, SD 0.0138). Two values of β: 0.0087 (controlled) and 0.0609 (raw). Brier change × 10⁻⁴, date-clustered z over 17 dates.

| Market | Band | Legs | β = 0.0087 | β = 0.0609 |
|---|---|---|---|---|
| Points | all | 3,185 | −0.62 (−2.6) | −2.23 (−1.3) |
| Points | mid ≥ 0.90 | 663 | −0.27 (−1.3) | −1.51 (−1.1) |
| Points | YES | 1,102 | −0.75 (−1.5) | −2.86 (−0.8) |
| Points | NO | 2,083 | −0.55 (−2.0) | −1.89 (−1.0) |
| Points | NO, mid ≥ 0.90 | 558 | −0.26 (−1.1) | −1.45 (−0.9) |
| Points | YES, mid ≥ 0.90 | 105 | −0.33 (−0.6) | −1.80 (−0.4) |
| Assists (placebo) | all | 2,376 | −0.22 (−0.9) | +0.29 (0.2) |
| Assists | mid ≥ 0.90 | 740 | +0.13 (0.7) | +1.31 (1.0) |
| Threes (placebo) | all | 3,189 | −0.05 (−0.2) | +1.76 (1.2) |
| Threes | mid ≥ 0.90 | 778 | −0.08 (−0.5) | −0.10 (−0.1) |

The points-leg Brier at the mid is 1,440.7 × 10⁻⁴. These are the legs the lead was found on, so the sign is expected. The size is the point: the controlled coefficient buys 0.04% of Brier and the raw one 0.15%. A grid of fixed offsets (0.02, 0.04, 0.08) peaks at −2.0 on all points legs and −2.6 on points YES. CLA-163's criterion A4 asks for −5.0 on points YES.

**Hit rate at mid ≥ 0.90, by the frozen flag's side.**

| Market | Opponent in the high third of `opp_trd` | Rest |
|---|---|---|
| Points | 225 legs, hit 90.7%, mid 92.9% | 438 legs, hit 93.2%, mid 93.0% |
| Assists | 252 legs, hit 95.2%, mid 93.9% | 488 legs, hit 92.4%, mid 93.6% |
| Threes | 275 legs, hit 94.2%, mid 92.8% | 503 legs, hit 93.4%, mid 93.1% |

Of the 663 points legs at 90¢+, 558 are NO legs. The −2.2 points on the flagged side is the lead seen from the ceiling side (z ≈ −1.1 at leg level) [C].

**Is the real-leg slope just defence and pace?** Signed residual `s·(hit − mid)`, one observation per game side, on the 176 sides whose game has a summary on disk (7,077 of the 8,750 legs).

| Market | `opp_trd` alone | Defensive rating alone | Opponent pace alone | `opp_trd` with both controls |
|---|---|---|---|---|
| Points | +1.76 points per SD (z = 1.95) | +0.62 (0.7) | +0.98 (1.1) | +2.17 (1.7) |
| Assists | −0.02 (0.0) | +0.56 (0.6) | −1.16 (−1.2) | +0.32 (0.2) |
| Threes | +0.36 (0.4) | −0.22 (−0.2) | +0.48 (0.5) | +0.54 (0.4) |

Against the mid, defensive rating and pace have no slope. The market prices them, as expected. The transition slope on points is unchanged by them. So the Dec 3–25 observation is not a defence or pace effect leaking through the mid; it stands as it did in pass 1: one signed test of 28 at about two standard errors, with clean placebos.

What the second season changes is the prior. In 13,143 unseen player-games the mechanism that made the lead plausible turned out to be ordinary defensive quality, and in the current season's 448 sides the form-baseline estimate with controls is +0.051 ± 0.029. The pooled controlled estimate is +0.016 ± 0.012 SD per SD, about +0.3 points of hit rate per SD at a 90% rung [C]. Pass 1's standard error was 0.58 points per SD on 3,185 legs. Reaching z = 3.1 on a true +0.3 needs about 36 times as many legs, roughly 114,000, or about 610 slate dates at 187 points legs per date. Reaching it on a true +1.0 (criterion A2's floor) needs about 10,300 legs, 55 dates [C].

## 8. The NCAAB lead (NO Over in low-transition games)

No new unsealed NCAAB legs exist, so criteria B1–B6 of CLA-163 §11 cannot be read. Status from earlier briefs [V]: in-sample z = 2.1 by game, 1.1 at one leg per game; walk-forward form z = 0.05 (CLA-253); the close absorbs pace by tip-off (CLA-627).

**Mirror test in the NBA [M].** The NCAAB lead says low-transition games bust NO Over rungs more often than priced. In the NBA the low-`tr_g` third has the *best* NO Over record in both seasons: +24 rung 94.6% against 92.7% for the high third (2025-26, ratings baseline) and 95.3% against 89.4% (2026-27, close); +15 rung 84.5% against 82.3% and 85.9% against 76.5% (§6.3). The lead does not transfer; the sign is opposite. NCAAB legs stay off live tickets in any case.

## 9. Dabble, combo multiplier, audit

- **Dabble 16-leg.** Not re-scored: no new graded legs outside the holdout. CLA-163 had 295 NBA legs with every slope inside one standard error [V]. The controlled two-season estimate (+0.3 points per SD on a floor) would move a 16-leg slip built entirely from the flagged-high third from 18.5% to about 19.5% if every leg sat at 90% [C], and that estimate is itself 0.9 standard errors from zero. Slips stay at exactly 16 legs; a flag is never a reason to shorten one.
- **Combo multiplier efficiency.** The posted multiple is a function of the asks. A feature that does not move the true hit rate against the mid cannot change expected return per dollar. The frozen-offset Brier change of −0.6 to −2.2 × 10⁻⁴ is too small to change any selection.
- **Pre-bet audit.** Log the fields in §12.1. Nothing reads them for a pass or fail. The one check that does matter is the clock-mode guard, because a silent change of convention would corrupt the rank flags.
- **Post-mortem.** A missed points NO ceiling against a high-transition opponent is the lead's predicted failure. At 90.7% against a 92.9% mid on 225 legs, one such miss carries no information.

## 10. Scoreboard and multiple testing

| Block | Looks | Beyond \|z\| = 2 | Beyond \|z\| = 3.1 | Against a market price? |
|---|---|---|---|---|
| Totals: residual correlations and tail thirds (§6) | about 70 | about 4 | 0 | 2026-27 close columns only |
| Points slopes, form baseline (§7.1) | 36 | 21 | 15 | No |
| Game-side regressions, `opp_trd` coefficient (§7.2) | 16 | 6 | 5 | No |
| Walk-forward cells (§7.3–7.5) | 84 | 17 | 7 | No |
| Fixed offsets on real legs (§7.6): 36 frozen + 54 grid | 90 | 2 | 0 | Yes |
| Signed slopes and decomposition on real legs (§7.6) | 18 | 1 | 0 | Yes |
| **Total** | **about 310** | | | |

The last four blocks are tallied from the output files; the first is counted by hand from the tables in §6 and is approximate.

- Every cell beyond |z| = 3.1 is against a baseline with no market information. Of the 27, 19 are the raw opponent effect (§7.1 and the `opp_trd`-alone rows of §7.2) and 5 are `opp_trd` or the defensive rating against the know-nothing baseline in the walk-forward. One is the short-season team-points cell (§7.2). Two are the UM-vs-M cells discussed in §7.3.
- Against a market price, 108 looks produced nothing beyond |z| = 2.8. The three beyond 2 are the in-sample signed slope on points legs (2.8 with 17 date clusters; 1.95 at game-side level) and the two smallest offsets on the same legs.

Family total with CLA-163, 253, 348, 442, 534 and 627 (about 250 before this pass [V]): about 560 looks, no promotion.

## 11. Verdict by use

| Use | Verdict | Evidence added by this pass |
|---|---|---|
| 90%+ legs, any market | **Reject** | Real points legs at 90¢+: flagged side 90.7% vs 92.9% mid, rest 93.2% vs 93.0%; frozen offset −0.3 to −1.5 × 10⁻⁴ |
| Protected star floors (`*PROT` YES) | **Reject, closed** | 2,786 out-of-fold star floors: +0.21 × 10⁻⁴; predicted spread 2.8 points, realised 0.4 |
| NO ceilings and right-tail breakouts | **Reject** | Redundant with defensive rating on 8,876 legs (−0.09 × 10⁻⁴); star ceilings flat |
| Tail-total and alt-spread boosters | **Reject** | 1,104 more games: every absolute-residual correlation inside ±0.06; tail thirds flip sign between seasons |
| Dabble 16-leg | **Reject** | No new legs; controlled effect 0.9 standard errors from zero |
| Combo multiplier efficiency | **No effect** | No change in true hit rate against the mid |
| Pre-bet and post-mortem audit | **Log only**, plus clock guard | §12 |
| Measurement (`apl_o`, `apl_d`, `tr_o`, `tr_d`) | **Keep, with the clock-mode field** | Cross-season r 0.62–0.79; exact parity with pass 1 |
| NBA points flag (`nba_pts_opp_transition`) | **Shadow continues at $0**, futility stop added | Raw mechanism is defence; pooled controlled estimate +0.016 ± 0.012 |
| NCAAB flag (`ncaab_no_over_low_transition`) | **Shadow continues at $0**, unchanged | No new data; NBA mirror has the opposite sign |

EE² check, in one table:

| Axis | Where it was taken |
|---|---|
| Horizontal | NBA two seasons here; NCAAB in CLA-069/163; NFL, NHL, NCAAF, MLB analogues closed in CLA-534 [V]. Floors, ceilings, totals, Dabble all covered |
| Vertical | Feed clock (data), reconstruction parity, as-of rates, walk-forward calibration, real-leg price test, audit fields |
| Mirror | NO ceilings for every floor test; NBA mirror of the NCAAB NO Over lead; slow-game floors (slope −0.64 points per SD of `apl_g`, z = −2.1 on 2025-26: no support for a slow-game floor advantage against the form baseline) |
| Book reaction | The close holds pace at r = −0.76 and leaves +0.075 in the residual; defensive rating and pace have no slope against the Kalshi mid (§7.6) |
| Automation | Shadow logger spec below; no production diff |

## 12. Implementable output

### 12.1 Shadow schema, `possession_shadow/1.1` (adds to CLA-163 §10.1)

New fields on each `possession_state_YYYYMMDD.jsonl` side row:

| Field | Type | Meaning |
|---|---|---|
| `clock_mode` | `"rebound_at_miss"` \| `"rebound_own_clock"` \| `"mixed"` | Convention of the games feeding this row's as-of sums |
| `zero_gap_share` | float | Share of miss → player-defensive-rebound pairs with identical clocks, over the games in the as-of window |
| `n_games_by_mode` | object | Game counts per mode in the as-of window |
| `controls` | object | `{"opp_drtg": …, "opp_pace": …, "z_opp_drtg": …, "z_opp_pace": …}` so the forward test can be run with controls |
| `z_scale` | object | `{"mean_trd": …, "sd_trd": …, "window": "trailing_30_slates"}` |
| `p_shadow` | object, on leg rows | `{"b0087": …, "b0609": …}` = mid shifted by the two frozen offsets; never read by anything |

Example side row (illustrative values except the two scale constants, which are the Dec 3–25 panel's [M]):

```json
{
  "schema": "possession_shadow/1.1",
  "sport": "nba", "game_id": "401910089", "slate_date": "2026-12-03",
  "team": "POR", "opp": "UTAH",
  "team_rates": {"tr_o": 0.144, "tr_d": 0.160, "apl_o": 14.24, "apl_d": 14.52},
  "opp_rates": {"tr_o": 0.149, "tr_d": 0.172, "apl_o": 14.40, "apl_d": 14.05},
  "clock_mode": "rebound_at_miss", "zero_gap_share": 0.998,
  "n_games_by_mode": {"rebound_at_miss": 15, "rebound_own_clock": 0},
  "controls": {"opp_drtg": 1.152, "opp_pace": 100.4, "z_opp_drtg": 0.31, "z_opp_pace": 0.52},
  "z_scale": {"mean_trd": 0.1539, "sd_trd": 0.0138, "window": "trailing_30_slates"},
  "flags": {"nba_pts_opp_transition_hi": true, "nba_pts_opp_transition_lo": false, "thin_history": false, "clock_mode_mixed": false},
  "leak_guard": {"max_input_slate_date": "2026-12-02", "strictly_before_slate": true}
}
```

### 12.2 Clock-mode guard

Thresholds are set from the two measured populations (3.4% and 99.8%), with a wide dead band.

```
for each final game g:
    pairs = consecutive plays (miss by team A, player defensive rebound by team B), same period
    share0 = count(pairs with identical clock) / count(pairs)
    mode(g) = "rebound_at_miss"   if share0 >= 0.90
              "rebound_own_clock" if share0 <= 0.20
              "mixed"             otherwise            # log and exclude from as-of sums

for each side row on slate D:
    window = games of the same season with slate < D
    if more than one mode has games in the window:
        use only games of the mode of the most recent 10 games
        clock_mode_mixed = True                        # flagged rows are excluded from scoring
    standardise tr_* and apl_* only against rows of the same mode
never compare a raw tr_* or apl_* value across modes
```

Prototype (Python, written here and **not executed**; Python is refused in this runner):

```python
def clock_mode(plays):
    """plays: list of dicts with period, clock_s, kind in {'S','F','T','O','D','d'}, made (bool)."""
    same = total = 0
    for a, b in zip(plays, plays[1:]):
        if a["kind"] == "S" and not a["made"] and b["kind"] == "D" and a["period"] == b["period"]:
            total += 1
            same += (a["clock_s"] == b["clock_s"])
    if total < 20:
        return "mixed", None
    share = same / total
    if share >= 0.90:
        return "rebound_at_miss", share
    if share <= 0.20:
        return "rebound_own_clock", share
    return "mixed", share


def frozen_offset(mid, side, z_trd, beta):
    """Shadow only. side: 'yes' or 'no'. Returns the shifted probability."""
    import math
    mid = min(max(mid, 0.005), 0.995)
    s = 1.0 if side == "yes" else -1.0
    x = math.log(mid / (1.0 - mid)) + 1.702 * s * beta * z_trd
    return 1.0 / (1.0 + math.exp(-x))
```

Golden values for a port: 2026-27, 344 games: 99.14 possessions, 15.87% transition, 14.46 s; 2025-26, 1,231 games: 100.21 possessions, 22.85% transition, 13.49 s in the native convention and 15.93%, 14.39 s re-timed from the miss; sample zero-gap shares 0.998 and 0.034.

### 12.3 Promotion criteria

CLA-163 §11 stands unchanged: criteria A1–A6 for the NBA points flag and B1–B6 for the NCAAB flag, scored only on legs graded after Dec 26, 2026. They were fixed before those legs existed and must not be re-tuned. Two additions, fixed now:

| # | Addition | Rule |
|---|---|---|
| A7 | Controls | The A2 slope must also hold at z ≥ 2 with standardised opponent defensive rating and opponent pace in the regression (game-side level). Reason: §7.2 |
| F1 | Futility stop | At the first checkpoint of 1,500 new narrow-quote points legs on 8+ new slate dates: if the frozen-offset Brier change at β = 0.0609 on points legs is above −2.0 × 10⁻⁴, or the game-side signed slope is below +1.0 points per SD, reject the NBA flag and stop logging it. Reason: the pooled controlled estimate implies about 114,000 legs for a true +0.3 |
| C1 | Convention | Any row with `clock_mode_mixed` true is excluded from A and B scoring |

Status today, on unsealed data only: A2 at z = 2.4 game-clustered in pass 1 [V] and 1.95 at game-side level here; A3 at 1.3; A4 not met (best −2.9 × 10⁻⁴ against a bar of −5.0); A5 clean; A6 not testable here; A7 at z = 1.7. No criterion can be read on its intended sample until the holdout opens.

## 13. Limits

1. The unseen season has no market prices. Every 2025-26 result is against a form or ratings baseline and is a necessary-condition test. The only market-relative evidence is still the 17 slate dates of Dec 3–25, 2026, which are the dates the lead was found on.
2. The two seasons use different clock conventions (§2.3). Within-season z-scores remove the level, not any change in what the feature measures: "8 s from the rebound" and "about 5.4 s from the rebound" correlate 0.85–0.88 at team-game level in pass 1 [V], not 1.0.
3. Scale constants for the z-scores use the whole season. Feature values are strictly prior. A trailing window would change the third digit of the slopes.
4. Synthetic rungs are built from a previous-20-game mean, not from a book line. The realised hit rates (89.7% and 90.0%) show the rungs are placed correctly on average; they are not real quotes.
5. Player-game rows exist only for players who appear in the play-by-play, so every test is conditional on playing, as a voided-on-scratch prop is.
6. The game-side regressions use classical standard errors with one row per side; the two sides of a game share a pace shock, so the z-values in §7.2 are a little generous. The leg-level slopes in §7.1 are clustered by game side.
7. The real-leg decomposition covers 176 of 218 game sides; the rest have no summary on disk.
8. No protected-leg panel with features is on disk any more. Protected floors rest on synthetic star floors plus the earlier briefs.
9. The prototype in §12.2 was not executed. Port it against the golden values before any use.
10. The frozen-offset z-values use 17 date clusters, which is few; treat them as upper bounds on significance.

## Appendix: files and reproduction

Everything is in `research/claude_architect/reports/CLA-929_scripts/`. Programs are inline `jq`; the bodies are recorded in that folder's `README.md`.

| File | Rows | Content |
|---|---|---|
| `s1_2526.jsonl` | 2,466 (2,462 after the two misfiled games are assigned to 2026-27) | Team-game possessions, timed seconds, transition and live-ball counts, own and opponent, 2025-26 |
| `s1_2627.jsonl` | 688 | Same for 2026-27 through Dec 25, with DraftKings total and spread |
| `s1h_2526.jsonl` | 2,462 | 2025-26 with rebound starts re-timed from the miss (§2.3 check only) |
| `s2_asof.jsonl` | 3,150 | Strictly-prior team rates, controls, matchup terms and ratings baseline per team-game |
| `s3_pg.jsonl`, `s3b_legs.jsonl` | 21,754 each | Player-game points joined to the opponent's as-of features; z-scores and synthetic rungs |
| `t1_stability.json` | 5 | §4 |
| `t2_process_totals.jsonl`, `t2b_tails24.jsonl` | 2 each | §5, §6 |
| `t3_points_slopes.jsonl`, `t3_ols_gameside.jsonl` | 2 each | §7.1, §7.2 |
| `t4_walkforward.json` | 1 | §7.3–7.5: folds, coefficients, out-of-fold summaries |
| `t5_real_legs_offset.json`, `t5_real_legs_frozen.json` | 1 each | §7.6 grid and frozen offsets |
| `t6_real_legs_decomp.json` | 1 | §7.6 decomposition |
| `multiple_testing_ledger.jsonl` | 6 | §10 |

Inputs from other briefs that this pass depends on: `CLA-911_scripts/s2c_feat.jsonl` and `CLA-627_scripts/legs627.jsonl`. Sibling extracts have been deleted between sessions before; if either is gone, §7 cannot be re-run without rebuilding it from that brief's README.
