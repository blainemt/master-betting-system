# CLA-161 — Walk-forward validation: bench-depth minutes stability

Worker 8, 2026-12-27. Catalog row NCAAB-03 (`research/discovery/niche_micro_stats_catalog.md:88`), tested on NCAAB where it was defined and on an NBA twin, because the NBA is where our 90%+ player legs, protected floors and NO ceilings are placed.

Research only. Nothing here changes a live rung, gate, stake or daemon. No SQLite database was opened. Stake change proposed: $0.

---

## 1. Verdict

**Reject bench-depth minutes stability as a probability input, veto or booster filter, in both sports.** The three catalog features (rolling SD of bench minutes, count of 10+ minute players, game-to-game rotation overlap) and two additions (starter changes, per-player bench minutes SD) do not improve hit rate, calibration or Brier score on 90%+ legs, protected floors, NO ceilings, tail totals, tail spreads or Dabble legs.

| Question | Answer | Evidence |
|---|---|---|
| Is bench instability a stable team trait? | Barely. Prior SD of bench minutes predicts tonight's absolute deviation at r = 0.09 (NBA) and 0.12 (NCAAB) | §4 |
| Does it move real NCAAB legs? | No. 79 slope tests on 11,846 Kalshi legs: 3 reach \|z\| ≥ 2, none reach 3 | §5.1 |
| Does it move real NBA legs? | No. 160 slope tests on 12,154 Kalshi legs: 8 reach \|z\| ≥ 2 (8 expected by chance), none reach 3 | §6.1 |
| Does it lower walk-forward Brier? | No. 24 family × team-feature arms; none has a lower Brier than the raw Kalshi mid | §6.3 |
| Protected (\*PROT) floors? | No effect: deep-rotation teams 85.7% against an 88.4¢ ask, others 84.7% against 89.4¢ | §6.4 |
| Tail-total and spread boosters? | No, in NCAAB (1,557 games). One NBA cell stands out on 147 games and cannot be checked on real legs | §5.2, §6.5 |
| Dabble 16-leg accuracy? | No. 378 graded NBA legs, flat across terciles | §6.6 |
| CLA-069's open question (does bench depth protect starters' minutes floors)? | Mostly a reference artefact. The coefficient falls from +1.46 points per SD (z = 5.0) to +0.44 (z = 1.3) once the reference mean excludes blowouts | §5.3 |

Two flags surfaced during the search. The first is a cut on the catalog's own rotation-count feature; the second is a player-level measure and not a bench-depth feature at all. Neither is ready for money.

1. **Deep-rotation flag on YES floors (team averages 9.6+ players at 10+ minutes).** Flagged 90¢+ YES legs hit 87.8% against a 92.4¢ ask on later dates (296 legs, −4.5 ± 1.8 points). It does not appear in the 80–90¢ band, on \*PROT legs, or under a spread control (z = −1.5). **Reject; log only.** §7.
2. **Volatile-minutes starter flag on NO ceilings (starter whose last-10 minutes SD is 6.0+).** This is a player-level minutes-stability measure. On the tracked-quote panel, with the cut set from earlier dates only, flagged NO legs at 80¢+ hit 83.5% against an 89.1¢ ask (532 legs, −5.7 ± 1.6 points); unflagged legs hit 88.7% against 89.2¢. It holds in both price bands, in all four markets, in three of four weeks and under controls. **It does not replicate on our placed tickets:** 110 placed flagged NO legs hit 90.9% against an 87.7¢ ask. **Shadow log with fixed promotion criteria; no veto yet.** §8, §11.

---

## 2. What was tested, on what, and how

### 2.1 Sources (all JSON or JSONL; no parquet could be read)

Python, DuckDB and every gzip or zstd reader are refused in this runner, so the catalog's parquet sources (`data/cbb/participation.parquet`, `player_box_{season}.parquet`) were not read. The same ESPN box data is on disk as JSON, and every number below was computed from it with single-line `jq` programs (saved in `CLA-161_scripts/README.md`).

| Sport | Box source | Rows | Real-leg source | Legs |
|---|---|---|---|---|
| NCAAB | `CLA-069_scripts/pbp_game_2027.jsonl` (2,757 ESPN summaries, Nov 1–Dec 23) + `CLA-044_scripts/analysis_2027.jsonl` (dates, DraftKings close, score) | 5,514 team-games; 3,557 with 4+ earlier games | `CLA-090_scripts/legs_fl.jsonl` (Kalshi totals, spreads, moneylines, last pre-tip quote) | 11,846 legs, 689 games, 19 dates (Dec 3–23) |
| NCAAB | same | 34,208 player-games with 4+ earlier appearances | box-score floors (no Kalshi NCAAB player market on disk) | 12,483 starter rows |
| NCAAB | same | — | `CLA-085_scripts/ncaab_wf_legs.jsonl` (line-relative tail legs with an out-of-sample baseline) | 24,912 legs, 1,557 games |
| NBA | `CLA-147_scripts/g147.jsonl` (344 games of 2026-27) | 688 team-games; 538 with 5+ earlier games | `CLA-147_scripts/legs147x.jsonl`: 13,215 tracked Kalshi player legs (Dec 3–25, 17 slate dates) and 376 \*PROT YES legs | 13,174 joined (356 \*PROT) |
| NBA | same | — | `CLA-085_scripts/nba_wf_legs.jsonl` (line-relative totals and spreads) | 2,352 legs, 147 games |
| NBA | same | — | `CLA-088_scripts/legs_u.jsonl` (graded Dabble legs) | 476 NBA legs, 390 with a team state |
| NBA | same | — | `research/loss_autopsy/legs_all.jsonl` (placed tickets, Dec 1–25) | 2,369 unique NBA legs on 174 tickets, 1,484 matched |

Scope is the two basketball sports. Bench rotation has no counterpart in NFL, NCAAF, NHL or MLB box data on disk; none of those four was tested and nothing here should be carried over to them.

### 2.2 Point-in-time rule

Every feature for a game on slate date *d* uses only games with a slate date before *d* (slate date = tip time in UTC minus 10 hours). NBA legs are joined by date, not game id: the player's team is the last team he appeared for before *d*, and the team state is the state after that team's last game before *d*. This keeps the Dec 22–25 legs whose games have no box score on disk.

### 2.3 Tests

1. **Persistence.** Does the earlier-games value predict tonight's realised value?
2. **Slope tests.** Ordinary least squares of (hit − price) on the z-scored feature, one feature at a time, by market, side and price band, standard errors clustered by slate date. Price is the ask for NBA player legs and the last mid for NCAAB game legs. Panel legs are kept only when the quote is under 5¢ wide.
3. **Tercile buckets.** Hit rate, mean ask and Brier score by feature tercile.
4. **Walk-forward.** Dates in order; the first four slate dates are training only. For each later date, tercile cuts and a shrunk shift (weight 50) are fitted on earlier dates and applied to that date. Baseline arm: mid plus the training-window average miss. Feature arm: mid plus the tercile shift. Scored against the raw mid as well.
5. **As-of flags.** For the two leads, the cut is the 67th or 80th percentile of the training window, re-estimated for each test date.
6. **Controls and placebos.** Multi-regressor fits with closing spread, minutes level, ask and a trailing garbage-time rate; the same flag in adjacent price bands, on the other side, and on placed tickets.

Multiple testing: about 530 slope tests were run in total (160 + 96 on NBA player legs, 79 on NCAAB game legs, 96 + 96 on line-relative tails). A Bonferroni cut at 5% is \|z\| ≥ 3.9. "[IS]" marks a number that used the whole sample to choose a cut; "[WF]" marks one whose cut came only from earlier dates.

---

## 3. Feature definitions

Computed per team from its last *W* games on disk before the slate date (NBA *W* = 10, needs 5; NCAAB *W* = 8, needs 4). A player's row counts only when he played more than zero minutes.

| Field | Definition |
|---|---|
| `bm` (per game) | Sum of minutes of non-starters |
| `bsd` | Sample SD of `bm` over the window. Catalog "rolling SD of nonstarter minutes" |
| `bsdnb` | The same over window games with final margin under 15 (NBA) or 20 (NCAAB); needs 4. Catalog "separate blowouts" |
| `bmm` | Mean of `bm` |
| `n10m`, `n10sd` | Mean and SD of the count of players with 10+ minutes. Catalog "count of players with ≥ 10 minutes" |
| `jac` | Mean Jaccard overlap of the 10+ minute sets of consecutive window games. Catalog "game-to-game overlap of rotation players" |
| `stchg` | Mean number of starters not in the previous game's starting five |
| `bpl`, `nbp` | Mean, over bench players, of the SD of each one's minutes across the window (0 for a game missed). A bench player appeared in 3+ window games, started under half of them and averaged 5+ minutes. `nbp` is how many qualify |
| `inst` | Mean of four z-scores: `bsd`, `bpl`, `−jac`, `stchg` (NBA constants 13.86/4.43, 7.22/1.44, 0.79/0.07, 0.68/0.43; NCAAB 17.12/6.52, 6.08/1.50, 0.77/0.09, 0.50/0.46) |
| `pn`, `psr`, `pmm`, `pmsd` (player) | Games in the player's last 10 appearances, share started, mean minutes, sample SD of minutes |

Flags examined in §7 and §8:

- `flag_deep_rot` = `n10m ≥ 9.6`.
- `flag_vol_starter` = `pn ≥ 5` and `psr ≥ 0.5` and `pmsd ≥ 6.0`.

Game-level legs (totals, spreads, moneylines) use the average of the two teams' values and require both.

---

## 4. Persistence: bench instability is not much of a team trait

Rows are team-games with a full earlier window. "Deviation" is tonight's bench minutes minus the team's earlier mean.

| Measure | NBA (538) | NCAAB (3,557) |
|---|---|---|
| `bsd`: mean ± SD (minutes) | 13.9 ± 4.4 | 17.1 ± 6.5 |
| `n10m`: mean ± SD (players) | 9.37 ± 0.57 | 8.41 ± 0.74 |
| `jac`: mean ± SD | 0.79 ± 0.07 | 0.77 ± 0.09 |
| `stchg`: mean ± SD | 0.68 ± 0.43 | 0.50 ± 0.46 |
| `bpl`: mean ± SD (minutes) | 7.2 ± 1.4 | 6.1 ± 1.5 |
| Earlier `bsd` vs tonight's absolute deviation | r = 0.093 | r = 0.121 |
| … first half of dates, second half | 0.092, 0.094 | 0.133, 0.108 |
| … tonight's game not a blowout | 0.162 | 0.179 |
| Earlier `bsdnb` vs absolute deviation | 0.040 | 0.058 |
| Earlier `bpl` vs absolute deviation | −0.058 | 0.038 |
| Earlier `jac` vs tonight's overlap with the previous game | 0.201 (0.301, 0.092 by half) | 0.253 (0.259, 0.247) |
| Earlier `stchg` vs tonight's starter changes | not computed | 0.260 |
| Earlier `n10m` vs tonight's count | 0.411 | 0.290 |
| Earlier `n10sd` vs tonight's absolute count deviation | 0.065 | 0.148 |
| Earlier `bmm` vs tonight's bench minutes | 0.425 | 0.373 |
| Signed deviation vs tonight's absolute margin | 0.516 | 0.519 |
| Mean absolute deviation: non-blowout, blowout | 11.5, 14.0 min | 14.6, 17.7 min |
| Mean signed deviation: non-blowout, blowout | −5.5, +10.1 min | −9.3, +10.0 min |
| Share of team-games that were blowouts | 30% (margin 15+) | 34% (margin 20+) |
| `n10m` vs `bmm` | 0.837 | 0.844 |
| `bpl` vs `jac` | −0.429 | −0.404 |

Readings:

- **Levels persist, volatility does not.** How many players a team uses and how much its bench plays carry over (r about 0.3–0.4). How much those swing from night to night carries over at r about 0.1, which is 1% of the variance. This repeats CLA-069's 0.14 on bench share with the catalog's exact definition and adds the NBA.
- **The game script decides bench minutes.** The signed deviation tracks tonight's margin at r = 0.52 in both sports. A blowout adds about 10 bench minutes; a close game removes 5 to 9 from the raw earlier mean.
- **Removing blowouts from the history makes the volatility feature weaker** (0.04–0.06). What `bsd` measures is mostly how many blowouts the team has already played.
- `n10m` and `bmm` are nearly one variable (r = 0.84). `bpl` and `jac` share about 17% of variance.

---

## 5. NCAAB results

### 5.1 Real Kalshi game legs [IS slopes, date-clustered]

11,846 legs joined; 79 feature × market × side × band tests had 100+ legs. **3 reach \|z\| ≥ 2, none reach 3** (4 expected by chance).

Slopes at 90¢+ in points of hit rate per SD of the feature (z in brackets):

| Family | Legs | `inst` | `bsd` | `bpl` | `n10m` | `jac` | `stchg` |
|---|---|---|---|---|---|---|---|
| Total YES (floor) | 1,195 | −0.54 (−0.6) | −0.70 (−0.6) | −0.65 (−0.7) | +0.25 (0.2) | +0.23 (0.2) | +0.14 (0.2) |
| Total NO (ceiling) | 1,175 | −0.75 (−0.5) | +0.28 (0.2) | −0.42 (−0.3) | −0.63 (−0.6) | +0.24 (0.1) | −1.74 (−1.4) |
| Spread NO | 2,416 | +0.89 (1.4) | +0.06 (0.1) | +1.01 (2.2) | +0.07 (0.2) | −0.99 (−1.8) | +0.39 (0.7) |
| Spread YES | 330 | −0.38 (−0.4) | −0.37 (−0.5) | −0.84 (−1.1) | −1.98 (−1.9) | +0.32 (0.4) | +0.60 (0.6) |
| Moneyline YES | 124 | −0.37 (−0.2) | +1.34 (0.7) | −2.24 (−1.3) | −2.11 (−1.0) | −0.84 (−0.9) | −1.23 (−0.8) |

Tercile buckets at 90¢+ (low to high feature value), hit rate against the last mid:

| Family | Feature | Legs (games) | Hit % | Mid % | Hit − mid ± SE | Brier (mid) |
|---|---|---|---|---|---|---|
| Total YES | `inst` | 395 / 399 / 401 (185 / 202 / 208) | 90.9 / 92.7 / 91.8 | 92.4 / 92.2 / 92.3 | −1.5 ± 2.6 / +0.5 ± 2.1 / −0.5 ± 1.6 | 0.082 / 0.067 / 0.075 |
| Total YES | `n10m` | 364 / 403 / 428 | 90.9 / 92.3 / 92.1 | 92.4 / 92.1 / 92.3 | −1.5 ± 1.7 / +0.2 ± 1.4 / −0.3 ± 2.2 | 0.082 / 0.071 / 0.072 |
| Total NO | `inst` | 391 / 392 / 392 | 91.8 / 92.9 / 91.8 | 92.2 / 92.3 / 92.4 | −0.4 ± 2.3 / +0.6 ± 1.8 / −0.5 ± 2.7 | 0.075 / 0.066 / 0.075 |
| Total NO | `n10m` | 391 / 348 / 436 | 91.3 / 94.5 / 91.1 | 92.1 / 92.6 / 92.2 | −0.8 ± 2.1 / +1.9 ± 2.2 / −1.1 ± 1.6 | 0.079 / 0.052 / 0.082 |
| Spread NO | `inst` | 804 / 802 / 810 | 94.0 / 95.3 / 95.1 | 94.9 / 94.7 / 94.7 | −0.9 ± 1.1 / +0.6 ± 0.8 / +0.3 ± 0.7 | 0.056 / 0.044 / 0.046 |
| Spread NO | `n10m` | 729 / 854 / 833 | 95.2 / 93.4 / 95.8 | 94.8 / 94.8 / 94.7 | +0.4 ± 0.7 / −1.4 ± 0.9 / +1.1 ± 0.6 | 0.044 / 0.060 / 0.041 |
| Spread YES | `inst` | 110 / 108 / 112 | 97.3 / 99.1 / 96.4 | 94.4 / 95.1 / 94.6 | +2.8 ± 2.0 / +4.0 ± 0.9 / +1.8 ± 2.8 | 0.028 / 0.011 / 0.034 |
| Moneyline YES | `n10m` | 33 / 49 / 42 | 97.0 / 95.9 / 92.9 | 95.3 / 95.6 / 94.9 | +1.7 ± 2.8 / +0.4 ± 2.6 / −2.0 ± 4.7 | 0.029 / 0.035 / 0.063 |

No tercile is separated from its neighbours by two standard errors, no feature is monotone across terciles, and the Kalshi mid is within about 1.5 points of the realised rate in every cell.

### 5.2 Line-relative tail totals and spreads (1,557 games, 16 rungs)

Legs and out-of-sample baseline probabilities come from CLA-085. 96 tests of (hit − baseline) on a feature: **7 reach \|z\| ≥ 2, none reach 3** (5 expected).

| Rung | Base hit % | Feature | Points per SD | z |
|---|---|---|---|---|
| NO underdog covers by 10+ | 92.8 | `inst` / `bpl` / `stchg` | +1.75 / +1.80 / +1.46 | 2.8 / 2.8 / 2.6 |
| NO favourite covers by 15+ | 88.9 | `bsd` | +1.44 | 2.2 |
| NO over close + 35 | 97.5 | `inst` / `bsd` | −0.79 / −0.82 | −2.1 / −2.6 |
| YES over close − 20 | 89.9 | `bpl` | −1.51 | −2.3 |

The three underdog-rung entries are one finding counted three times (the features overlap), and it is absent at the neighbouring 15 and 20 rungs. Nothing here passes a multiplicity cut. **No booster filter.**

### 5.3 Starters' floors and the bench-depth question CLA-069 left open

CLA-069 found that the count of 10+ minute players raised a starter's minutes-floor hit rate by 1.6 points per SD (z = 4.8) and guessed that the cause was a biased reference mean: deep-bench teams' starters sat more in November blowouts, so "prior mean − 8" is an easier target for them. It proposed job F03 to test this. This section runs that test.

12,483 starter player-games (started half or more of 4+ earlier appearances, earlier mean 20+ minutes, 3+ earlier non-blowout games), 42 game days.

| Reference for the floor | Deep bench (`n10m` ≥ 8.5), 5,032 rows | Others, 7,451 rows |
|---|---|---|
| Raw earlier mean minutes | 25.7 | 28.2 |
| Earlier mean over non-blowout games only | 27.7 | 29.7 |
| Tonight minus raw mean | +0.40 | −0.40 |
| Tonight minus non-blowout mean | −1.59 | −1.95 |
| Minutes floor (raw mean − 8) hit rate | 89.6% | 86.9% |
| Minutes floor (non-blowout mean − 8) hit rate | 83.7% | 82.9% |
| Points floor (40% of raw mean) hit rate | 89.6% | 89.9% |
| Points floor (40% of non-blowout mean) hit rate | 89.1% | 89.4% |

| Regression of floor hit on z(`n10m`) | Points per SD | z (clustered by day) |
|---|---|---|
| Minutes floor, raw reference | +1.46 | 4.97 |
| Minutes floor, non-blowout reference | +0.44 | 1.31 |
| Minutes floor, raw reference, with spread and favourite controls (11,436 lined rows) | +1.41 | 4.71 |
| Minutes floor, non-blowout reference, same controls | +0.59 | 2.29 |
| Points floor, raw reference | −0.11 | −0.34 |
| Points floor, non-blowout reference | −0.21 | −0.68 |

The raw-reference result reproduces CLA-069 (+1.46 against its +1.64). CLA-160 reached the same conclusion by a different route the same night: its bench-share effect on minutes floors fell from 3.3 to 1.5 points once bench share was measured in competitive games. With a blowout-free reference the gap between deep and shallow teams shrinks from 2.7 points to 0.8, and the coefficient loses 70% of its size. CLA-069's pass condition ("falls below \|z\| = 2 once the adjusted mean replaces the raw one") is met without controls and narrowly missed with them (2.29, far below the multiplicity cut). Points floors never responded to depth at all.

**Conclusion for NCAAB.** Bench depth is a correction to a minutes projection that uses a raw mean. The fix is to build the reference from non-blowout games, which removes the need for the feature. It is not a leg-probability input, and CLA-069's shadow columns `n10` and `bsh` can retire once the projection uses the adjusted mean.

---

## 6. NBA results: team bench features

### 6.1 Slope tests on real Kalshi player legs [IS]

12,154 tracked legs after the width and history filters. 160 market × side × band × feature tests with 150+ legs. **8 reach \|z\| ≥ 2 (8 expected at 5%); none reach 3.** In the 90¢+ band: 4 of 80.

| Market | Side | Band | Feature | Legs | Points per SD | z |
|---|---|---|---|---|---|---|
| Rebounds | YES | 90¢+ | `jac` | 409 | +2.52 | 2.0 |
| Rebounds | NO | all | `bsdnb` | 2,015 | +2.26 | 2.3 |
| Rebounds | NO | 90¢+ | `bsdnb` | 648 | +1.60 | 2.7 |
| Rebounds | NO | all | `pmsd` | 2,015 | −2.39 | −2.1 |
| Assists | NO | all | `pmsd` | 1,530 | −2.11 | −2.3 |
| Threes | YES | 90¢+ | `bpl` | 167 | +3.89 | 2.1 |
| All four | YES | 90¢+ | `n10m` | 1,011 | −1.92 | −2.1 |
| All four | NO | all | `pmsd` | 7,811 | −1.19 | −2.7 |

Three of the eight are the player's own minutes SD on NO legs, always with the same sign. That is followed up in §8. The `n10m` entry is followed up in §7. The remaining four are scattered across markets with no common sign.

A second panel with a different price convention (`CLA-090_scripts/legs_fl.jsonl`, last mid, game-id join, 9,536 legs on 84 games) gives 10 of 96 at \|z\| ≥ 2 with mixed signs: `inst` is −4.6 (z = −2.6) on assists YES 90¢+ and +5.1 (z = 2.6) on threes YES 90¢+. That panel holds no NBA total or spread legs.

### 6.2 Tercile buckets at 90¢+ [IS]

Low / middle / high tercile. "Diff" is hit rate minus mean ask, date-clustered SE.

| Family | Feature | Legs | Hit % | Ask % | Diff ± SE | Brier (ask) |
|---|---|---|---|---|---|---|
| YES 90¢+ | `inst` | 332 / 337 / 342 | 92.8 / 92.3 / 90.1 | 92.8 / 92.4 / 92.4 | 0.0 ± 1.3 / −0.1 ± 1.7 / −2.4 ± 2.0 | 0.067 / 0.071 / 0.089 |
| YES 90¢+ | `n10m` | 298 / 300 / 413 | 94.0 / 93.3 / 88.9 | 92.7 / 92.6 / 92.3 | +1.3 ± 1.5 / +0.7 ± 1.0 / −3.5 ± 1.3 | 0.057 / 0.062 / 0.100 |
| NO 90¢+ | `inst` | 884 / 879 / 902 | 92.3 / 94.7 / 92.6 | 93.8 / 93.8 / 93.7 | −1.5 ± 0.9 / +0.8 ± 0.9 / −1.1 ± 1.2 | 0.070 / 0.051 / 0.069 |
| NO 90¢+ | `n10m` | 856 / 698 / 1,111 | 93.7 / 91.5 / 93.8 | 93.8 / 93.7 / 93.8 | −0.1 ± 1.1 / −2.2 ± 1.0 / 0.0 ± 1.0 | 0.059 / 0.078 / 0.058 |
| Star YES 90¢+ (starter, 30+ min) | `inst` | 210 / 217 / 214 | 92.9 / 90.3 / 89.3 | 93.0 / 92.3 / 92.3 | −0.1 ± 1.9 / −2.0 ± 2.6 / −3.1 ± 2.7 | 0.067 / 0.087 / 0.097 |
| Star YES 90¢+ | `n10m` | 164 / 263 / 214 | 94.5 / 92.0 / 86.4 | 92.7 / 92.6 / 92.4 | +1.9 ± 1.9 / −0.6 ± 1.3 / −6.0 ± 2.4 | 0.052 / 0.074 / 0.120 |
| Bench-player NO 90¢+ | `inst` | 262 / 271 / 268 | 92.0 / 94.8 / 94.8 | 93.6 / 94.0 / 94.0 | −1.6 ± 1.7 / +0.8 ± 1.8 / +0.8 ± 1.5 | 0.074 / 0.050 / 0.049 |
| Bench-player NO 90¢+ | `n10m` | 235 / 292 / 274 | 94.5 / 93.5 / 93.8 | 94.1 / 93.9 / 93.7 | +0.4 ± 1.4 / −0.4 ± 1.5 / +0.1 ± 2.0 | 0.051 / 0.060 / 0.060 |
| All YES | `inst` | 1,430 / 1,446 / 1,467 | 81.2 / 83.1 / 80.7 | 82.3 / 82.2 / 82.5 | −1.1 ± 1.4 / +1.0 ± 1.6 / −1.7 ± 1.6 | 0.146 / 0.135 / 0.148 |
| All NO | `inst` | 2,560 / 2,640 / 2,611 | 83.3 / 84.0 / 83.5 | 84.0 / 84.3 / 83.9 | −0.7 ± 0.8 / −0.3 ± 1.1 / −0.4 ± 1.0 | 0.132 / 0.125 / 0.130 |

The hypothesis that an unstable bench makes a bench player's NO ceiling riskier finds nothing: bench-player NO legs on the most unstable teams hit 94.8% against 94.0¢. The composite index shows no monotone pattern on any family. The one visible gradient is YES 90¢+ by `n10m` (§7).

### 6.3 Walk-forward Brier, 13 test dates (Dec 7–25) [WF]

Brier of the raw mid, of the mid plus the training-window average miss (baseline arm), and of the mid plus a training-window tercile shift (feature arm). Last column: feature arm minus baseline arm, date-clustered SE. Negative is better.

| Family | Test legs | Hit % | Brier mid | Brier baseline | `inst` | `n10m` | `jac` | `bpl` | `pmsd` (player) |
|---|---|---|---|---|---|---|---|---|---|
| YES 90¢+ | 899 | 91.2 | 0.07993 | 0.08030 | +0.00043 ± 0.00028 | −0.00026 ± 0.00039 | +0.00012 ± 0.00035 | +0.00010 ± 0.00018 | +0.00002 ± 0.00043 |
| NO 90¢+ | 2,311 | 93.1 | 0.06371 | 0.06378 | +0.00014 ± 0.00015 | −0.00001 ± 0.00012 | +0.00005 ± 0.00006 | +0.00014 ± 0.00008 | −0.00020 ± 0.00009 |
| Star YES 90¢+ | 567 | 89.9 | 0.09069 | 0.09138 | +0.00050 ± 0.00053 | +0.00015 ± 0.00068 | +0.00023 ± 0.00060 | +0.00051 ± 0.00082 | +0.00024 ± 0.00052 |
| Bench-player NO 90¢+ | 681 | 93.7 | 0.05930 | 0.05947 | +0.00016 ± 0.00019 | +0.00023 ± 0.00019 | +0.00027 ± 0.00013 | +0.00040 ± 0.00042 | +0.00014 ± 0.00011 |
| All YES | 3,766 | 81.3 | 0.14543 | 0.14567 | +0.00016 ± 0.00027 | +0.00028 ± 0.00019 | +0.00024 ± 0.00023 | +0.00008 ± 0.00009 | +0.00023 ± 0.00014 |
| All NO | 6,759 | 83.6 | 0.12861 | 0.12866 | +0.00005 ± 0.00005 | +0.00012 ± 0.00005 | +0.00004 ± 0.00007 | +0.00018 ± 0.00012 | −0.00004 ± 0.00009 |

- 24 team-feature arms: 22 raise Brier against the baseline arm, 2 lower it, neither by one standard error. \*PROT legs span too few dates (four) for a walk-forward arm; they are in §6.4.
- No team-feature arm has a lower Brier than the raw mid. Even the baseline shift makes the mid worse. This matches CLA-103 (mid calibrated, ask about a point high).
- The only arm that lowers Brier by two standard errors, and the only one below the raw mid (0.06358 against 0.06371), is the player's own minutes SD on NO 90¢+ (−0.00020 ± 0.00009), a gain of 0.3% of the score.

### 6.4 Protected (\*PROT) YES floors

351 settled \*PROT legs with a team state, Dec 21–25, 3 or 4 slate dates per cell.

| Split | Legs | Hit % | Ask % | Diff ± SE |
|---|---|---|---|---|
| `n10m` ≥ 9.6 (deep rotation) | 161 | 85.7 | 88.4 | −2.7 ± 2.1 |
| `n10m` < 9.6 | 190 | 84.7 | 89.4 | −4.6 ± 1.8 |
| `inst` low / middle / high tercile | 117 / 106 / 128 | 89.7 / 85.8 / 80.5 | 88.5 / 88.2 / 89.9 | +1.3 ± 1.5 / −2.3 ± 4.8 / −9.5 ± 6.5 |
| `pmsd` low / middle / high tercile | 117 / 117 / 117 | 85.5 / 87.2 / 82.9 | 89.6 / 89.0 / 88.2 | −4.1 ± 2.8 / −1.9 ± 2.4 / −5.3 ± 2.7 |
| Volatile-minutes starter | 43 | 81.4 | 88.4 | −7.0 ± 4.0 |
| Everyone else | 308 | 85.7 | 89.0 | −3.3 ± 1.0 |

By market, deep against shallow: assists 33/37 against 38/44, points 31/41 against 38/50, rebounds 74/83 against 85/96. Protected floors miss their ask by 3 to 5 points whatever the bench looks like (CLA-147 reported the same shortfall on points). The high-instability tercile is the worst cell, at z = −1.5 on four dates. **No bench feature separates safe protected floors from unsafe ones.** \*PROT stays mandatory on every YES player prop; nothing here argues otherwise.

### 6.5 Tail totals and spreads (147 games)

96 tests on CLA-085's line-relative NBA legs: 7 reach \|z\| ≥ 2, one reaches 3.

| Rung | Starter-change tercile (low / middle / high) | Baseline |
|---|---|---|
| YES over close − 20 | 40/49 (81.6%) / 43/48 (89.6%) / 50/50 (100%) | 88% |
| YES over close − 25 | 43/49 / 46/48 / 50/50 | 92% |
| NO over close + 20 | 44/49 / 43/48 / 43/50 | 88% |
| NO over close + 25 | 47/49 / 45/48 / 48/50 | 92% |
| NO favourite by 20+ | 46/49 / 46/48 / 45/50 | 91% |
| NO underdog by 20+ | 49/49 / 45/48 / 48/50 | 96% |

Games between two teams that have been changing starters (mean 0.89+ changes per game) never fell 20 under the close: 50 of 50, in both halves of the dates (18/18 and 32/32). The linear slope is +7.5 points per SD (z = 4.6). Against that:

- 0 misses in 50 against 9 in 49 has a one-sided chance of about 1 in 800; this family alone has 96 tests.
- The ceiling side does not mirror it, so it is not simply "the total runs high when lineups change".
- NCAAB, with ten times the games, shows nothing for starter changes on the same rung (it is not among that sport's seven; the real Kalshi total YES 90¢+ slope is +0.14, z = 0.2).
- No real NBA total leg with a quote is in any readable panel, so the price cannot be checked.

**Log only.** It is the one team-level cell worth a column in the shadow row.

### 6.6 Dabble NBA legs

476 graded legs (Oct 21–Dec 25, 31 slip dates); 378 have both team and player state. `pf` is the probability the slip builder used.

| Side | Feature | Legs (low / mid / high) | Hit % | Mean `pf` % |
|---|---|---|---|---|
| Less | `inst` | 94 / 96 / 95 | 64.9 / 61.5 / 68.4 | 67.4 / 66.3 / 65.4 |
| Less | `n10m` | 94 / 93 / 98 | 63.8 / 67.7 / 63.3 | 65.4 / 66.8 / 66.9 |
| Less | `pmsd` | 95 / 95 / 95 | 66.3 / 63.2 / 65.3 | 65.5 / 66.2 / 67.4 |
| More | `inst` | 31 / 31 / 31 | 71.0 / 58.1 / 64.5 | 56.9 / 57.8 / 57.1 |
| More | `n10m` | 28 / 32 / 33 | 64.3 / 62.5 / 66.7 | 56.0 / 56.3 / 59.3 |
| More | `pmsd` | 31 / 29 / 33 | 74.2 / 62.1 / 57.6 | 55.6 / 57.6 / 58.3 |
| Both | `inst` | 124 / 121 / 133 | 67.7 / 59.5 / 66.9 | 65.8 / 65.0 / 62.5 |

A binomial standard error on 95 legs is 5 points, so nothing here is distinguishable. **No change to Dabble leg selection.** Slips remain exactly 16 legs.

---

## 7. Lead A: deep-rotation teams and YES floors — reject, log only

Flag: the leg's team averaged 9.6 or more players at 10+ minutes over its last 10 games.

| Test on YES legs at 90¢+ | Flagged | Unflagged | Gap |
|---|---|---|---|
| Whole panel, fixed cut [IS] | 413 legs, 88.9% vs 92.3¢ | 598 legs, 93.6% vs 92.6¢ | −4.5; SE 1.6 by date, 1.8 by team, 1.8 by player |
| Cut from earlier dates only, 13 test dates [WF] | 296 legs, 87.8% vs 92.4¢ (−4.5 ± 1.8) | 603 legs, 92.9% vs 92.6¢ (+0.3 ± 0.7) | flagged worse on 8 of 12 dates |
| Stars (starter, 30+ min) [WF] | 146 legs, 84.2% vs 92.4¢ (−8.1 ± 3.6) | 421 legs, 91.9% vs 92.5¢ (−0.6 ± 0.8) | |
| First half of dates [IS] | 115 legs, 87.0% vs 91.9¢ | 168 legs, 94.6% vs 92.8¢ | −6.8 ± 4.8 |
| Second half [IS] | 298 legs, 89.6% vs 92.5¢ | 430 legs, 93.3% vs 92.6¢ | −3.6 ± 1.6 |

Dose response by `n10m` band [IS]: under 8.8, +2.3 ± 1.9 (161 legs); 8.8–9.2, +0.8 ± 1.6 (258); 9.2–9.6, +0.2 ± 1.1 (179); 9.6–10.0, −3.8 ± 2.0 (237); 10.0–10.4, −1.5 ± 3.7 (88); 10.4+, −4.4 ± 3.7 (88). Thirteen of 17 flagged teams are below their ask.

Why it is rejected anyway:

| Check | Result |
|---|---|
| Adjacent band, YES 80–90¢ | Flagged 680 legs +0.3 ± 1.5; unflagged 1,006 legs −0.7 ± 1.3. **No effect** |
| \*PROT YES legs | Deep −2.7 ± 2.1, shallow −4.6 ± 1.8. **Wrong direction** |
| By market | Points −13.9 ± 5.3 on 58 legs; rebounds −2.3; assists −2.6; threes +0.6. One market carries it |
| Second panel (last mid, 84 games), `n10m` slope on YES 90¢+ | Assists +2.1 (z = 2.0), points −2.8 (−0.8), rebounds −2.7 (−1.7), threes −1.9 (−1.0). Sign not stable |
| With closing spread, minutes level, ask, trailing garbage rate, minutes SD (804 legs with a line, 15 dates) | −3.3 points, z = −1.5 (flag alone on the same legs: −3.4, z = −1.9) |
| Mechanism | Flagged players played 1.3 minutes **more** than their trailing mean (unflagged +0.35). Misses came with a 3.8-minute shortfall in both groups. No minutes story |
| Walk-forward Brier | −0.00026 ± 0.00039 |
| Multiplicity | One of 8 chance-level hits among 160 tests; the tercile was chosen after seeing it |

A flag that shows only at 90¢+, in one market, and not on protected legs is not a rule. It is logged because the as-of gap on stars is large enough to deserve a forward count.

**Relation to CLA-160 (bench depth and continuity, finished the same night).** That brief reports a shadow lead on the same panel: YES points and rebounds floors at 90%+ for 30+ minute players on teams whose bench share is 0.38 or more hit 79.6% on 93 legs. Bench share and `n10m` correlate at 0.84 (§4), and both briefs read the same 17 slate dates, so this is one pattern found twice through two correlated features. It is not a replication. CLA-160 also saw the rebounds half fail a late-December holdout. The two flags should be logged in one forward table and judged on legs neither brief has seen.

---

## 8. Lead B: volatile-minutes starters and NO ceilings — shadow, not a veto

Flag: the player started at least half of his last 10 appearances and the sample SD of his minutes in those games is 6.0 or more. About 12% of tracked NO legs at 80¢+ carry it (665 of 5,455, on 161 player-dates; at 90¢+, 323 legs on 143 player-dates and 52 players).

This is minutes stability at the player level. It surfaced because the player's own minutes SD was carried as a comparison feature. It does not depend on the team's bench.

### 8.1 Hit rate and calibration on the tracked-quote panel

NO legs with an ask of 80¢ or more, quote under 5¢ wide.

| Test | Flagged | Unflagged |
|---|---|---|
| Cut = 80th percentile of earlier dates (5.9–6.2), 13 test dates [WF] | 532 legs, 83.5% vs 89.1¢ (**−5.7 ± 1.6**) | 4,186 legs, 88.7% vs 89.2¢ (−0.6 ± 0.8) |
| … 90¢+ only [WF] | 255 legs, 88.6% vs 93.6¢ (−5.0 ± 1.6) | 2,056 legs, 93.7% vs 93.8¢ (−0.1 ± 0.7) |
| … 80–90¢ only [WF] | 277 legs, 78.7% vs 85.0¢ (−6.3 ± 1.8) | 2,130 legs, 83.8% vs 84.9¢ (−1.0 ± 1.0) |
| Fixed cut 6.0, all 17 dates [IS] | 665 legs, 82.9% vs 89.2¢ (−6.3 ± 1.5) | 4,790 legs, 88.8% vs 89.2¢ (−0.5 ± 0.7) |
| … dates before Dec 12 | 213 legs, 81.7% vs 88.9¢ (−7.2 ± 1.8) | 1,537 legs, +0.1 ± 0.5 |
| … Dec 12 onward | 452 legs, 83.4% vs 89.3¢ (−5.9 ± 2.0) | 3,253 legs, −0.7 ± 1.0 |

Flagged legs did worse than unflagged legs on 10 of the 12 test dates that had flagged legs (one-sided sign test p = 0.019).

Calibration on the test dates [WF]. "Shifted" is the mid plus the flag-cell shift learned on earlier dates (−4.0 to −5.8 points for flagged legs after the first test date, between −0.4 and +0.8 for the rest).

| Ask band | Flagged: legs / ask / shifted / realised | Unflagged: legs / ask / shifted / realised |
|---|---|---|
| 80–85¢ | 123 / 82.3 / 77.4 / 73.2 | 950 / 82.1 / 81.5 / 79.8 |
| 85–90¢ | 154 / 87.1 / 81.7 / 83.1 | 1,180 / 87.1 / 86.5 / 87.0 |
| 90–95¢ | 162 / 91.8 / 86.6 / 87.0 | 1,269 / 92.1 / 91.5 / 92.8 |
| 95¢+ | 93 / 96.8 / 91.2 / 91.4 | 787 / 96.6 / 95.7 / 95.2 |

A flagged NO leg asked at 96.8¢ realised 91.4%. The shifted probability tracks the realised rate within 1.4 points in the top three bands.

Brier on the 4,718 test legs: mid 0.10159, baseline shift 0.10168, flag shift 0.10151. Flag arm minus baseline −0.00018 ± 0.00013; minus mid −0.00008 ± 0.00015. On flagged legs alone: 0.13574 to 0.13415 (−0.0016 ± 0.0014). **The hit-rate gap is clear; the Brier gain is not significant.** The production calibrated probability averages 88.7% on flagged legs that realised 83.5%, so the live model does not see it either.

### 8.2 Robustness [IS unless marked]

| Check | Result |
|---|---|
| Standard error by player (227 clusters), by player-date | −6.2 ± 2.0; −6.2 ± 2.1 (90¢+ legs) |
| Controls: closing spread, minutes level, ask, trailing garbage rate, team `n10m` (2,161 legs at 90¢+ with a line) | −5.4 points, z = −3.9 |
| Controls without the spread (2,665 legs) | −6.1 points, z = −4.5 |
| Markets at 90¢+ (flagged vs rest) | Points under 35: −5.0 ± 3.0 vs +0.6. Rebounds under 16: −4.3 ± 3.8 vs +0.8. Assists under 10: −7.5 ± 4.8 vs −1.0. Threes under 5: −8.2 ± 4.7 vs +1.5. Threes 5+: −5.4 ± 4.8 vs +0.3 |
| Ask bands at 90¢+ | −2.9 ± 1.7 (134 legs), −11.2 ± 3.7 (92), −5.4 ± 2.8 (97) |
| Weeks, 80¢+ | Dec 3–9 −6.8 ± 3.5; Dec 10–14 −9.7 ± 2.1; Dec 16–19 −0.9 ± 0.6; Dec 21–25 −8.3 ± 2.5 |
| Cut sensitivity (starter and SD ≥ c), 80¢+ | 5.0: −3.6 ± 1.1 (1,362 legs); 5.5: −5.3 ± 1.1; 6.0: −6.3 ± 1.5; 6.5: −6.2 ± 1.7; 7.0: −5.2 ± 2.2; 8.0: −7.7 ± 4.9 (150 legs) |
| Bench players with the same SD | 458 legs, −0.2 ± 2.7. Starters only |
| Unflagged starters | 1,541 legs at 90¢+, +0.3 ± 0.5 |
| Legs below 80¢ | Flagged +1.3 ± 2.3, unflagged +1.1 ± 0.8. A tail effect only |
| Legs the model also likes (calibrated p ≥ 0.92, ask ≥ 0.92) | Flagged 184 legs, 88.0% vs 95.6¢ (−7.6 ± 2.5); unflagged 1,530 legs, −0.1 ± 0.8 |
| YES 90¢+ on the same players | Flagged 133 legs, 94.7% vs 92.5¢ (+2.2 ± 2.2); unflagged starters −1.1 ± 1.0 |
| Concentration | Most-flagged player has 19 of 323 legs at 90¢+; the top 14 players hold 169 |

Mechanism, on legs whose game has a box score: flagged starters played 4+ minutes above their 10-game mean in 79 of 264 legs (30%) against 280 of 1,244 (22.5%) for other starters. Their missed NO legs came with +4.6 minutes on average, and none of 31 came in a game 4+ minutes below the mean. A wide recent minutes range on a starter usually means shortened games sit in the window (injury exits, a return, foul trouble, a role change), so the trailing average understates a normal night and the right tail is fatter than the price.

Caveat on selection: the 6.0 cut and the starter restriction were chosen after seeing a band table and a role split. The as-of percentile version (−5.7 ± 1.6, z = −3.6) is the honest headline, and it falls short of the 3.9 multiplicity cut.

### 8.3 Counter-evidence: placed tickets

The same flag applied to `research/loss_autopsy/legs_all.jsonl` (174 tickets with NBA legs, Dec 1–25; each unique leg counted once; leg `result` used, not ticket outcome).

| Placed NBA legs | Unique legs | Hits | Hit % | Mean ask % |
|---|---|---|---|---|
| NO, flagged | 110 | 100 | **90.9** | 87.7 |
| NO, unflagged | 797 | 712 | 89.3 | 88.1 |
| YES, flagged starter | 73 | 57 | 78.1 | 84.0 |
| YES, unflagged starter | 389 | 337 | 86.6 | 85.5 |
| YES, bench player | 115 | 87 | 75.7 | 80.7 |

Flagged placed NO legs by market: threes 21/22, assists 10/11, points 28/31, rebounds 28/32, steals 10/10, blocks 2/2, steals + blocks 1/2. 62 tickets carried a flagged NO leg; a flagged NO leg missed on 10 of them and was never the only miss.

On the legs we actually bought, the flag points the other way on both sides: flagged NO legs beat their ask and flagged YES legs fell short of it. If the panel's −6 gap applied, 110 legs would produce about 90 hits; 100 is 2.5 binomial standard errors above that. The placed set is small, is filtered by the live gates, includes markets the panel lacks (steals, blocks) and is priced at placement instead of at the last pre-tip quote. Any of those may explain the difference. None of them has been shown to.

### 8.4 What a veto would touch today

`research/live_snipe/preplacement_gate.py` (BP-87 rule 3) already refuses points NO below 35+ and rebounds NO below 16+, and BP-59 refuses threes NO at 80¢+. Within the panel, the flagged legs that those rules would still allow are almost all assists NO: 64 at 90¢+ (85.9% vs 94.2¢, −8.3 ± 4.6) and 162 at 80¢+ (80.2% vs 88.7¢), against 1,119 unflagged gate-eligible legs at 87.7% vs 89.3¢. So the practical surface is small: assists NO on starters with unsettled minutes, plus steals, blocks and combined-stat NO legs that the panel cannot score.

**Decision for Lead B.** Log the flag on every candidate leg at $0. Show it as an advisory line in the pre-bet audit for NO legs. No veto and no probability shift until §11 is met, and §11 makes the placed-ticket result a blocking condition.

---

## 9. What this means for each product

| Product | Finding | Action |
|---|---|---|
| Protected star floors (\*PROT YES) | Bench features do not separate safe from unsafe floors (§6.4). Protected floors run 3–5 points under ask regardless | None. \*PROT stays mandatory on every YES player prop; Protected Picks stays enabled on every Kalshi parlay |
| 90%+ YES legs | Deep-rotation flag fails its placebos (§7) | Log only |
| NO ceilings | Team bench instability: nothing, including for bench players (§6.2). Starter minutes volatility: panel says −5.7 points, placed tickets say no (§8) | Advisory line in the audit, $0. If it is ever promoted and a flagged rung is the one in play, switch to a different player; do not move to a tighter rung on the same player |
| Right-tail breakouts | Volatile-minutes starters miss NO ceilings through high-minute nights (§8.2), which is where breakouts come from. No YES tail leg under 30¢ exists in the panel, so the YES side is untested | Logged for the breakout study (CLA-082 panel) to test |
| Tail-total and spread boosters | NCAAB: nothing on 1,557 games and 6,125 real total legs. NBA: one unverifiable cell on 147 games (§6.5) | No filter. `stchg_game` logged |
| Dabble 16-leg | Flat (§6.6) | None. Slips stay at exactly 16 legs |
| Combo multiplier efficiency | A veto that swaps a flagged leg for an unflagged one at the same ask costs no multiplier. On panel rates that swap lifts one leg from 83.5% to 88.7%, which multiplies a ticket's win probability by 1.062: about $0.62 of expected return on a $10 six-leg ticket of 89¢ legs. On placed-ticket rates the same swap is worth nothing or slightly negative | Not claimed until the forward test resolves which is true |
| Pre-bet audit | One advisory line per flagged NO leg; no block | §10.3 |
| Post-mortem audit | Add `pmsd`, `psr`, `n10m`, `stchg` to the missed-leg record so a miss on a flagged leg is tagged as such | §10.3 |
| NCAAB minutes projection | Build the reference mean from non-blowout games (§5.3); then drop `n10` and `bsh` from CLA-069's shadow table | Projection fix, not a gate |

---

## 10. Shadow specification

### 10.1 Row schema (`cla161_bench_stability_shadow_v1`, one JSON line per candidate NBA player leg)

| Field | Type | Meaning |
|---|---|---|
| `schema` | string | `cla161_bench_stability_shadow_v1` |
| `logged_at` | ISO time | When the row was written; must precede tip |
| `leg_id`, `ticker` | string | Kalshi leg identity including the rung |
| `slate_date` | date | Tip (UTC) minus 10 hours |
| `player_id`, `team` | string | ESPN athlete id; last team he appeared for before the slate date |
| `side`, `market`, `rung` | string, string, number | As placed or considered |
| `ask`, `bid` | number | Side quote at log time |
| `placed` | bool | Whether the leg went on a ticket |
| `last_game_sd` | date | Player's most recent game used; staleness check |
| `pn`, `psr`, `pmm`, `pmsd` | number | §3 player fields |
| `team_games`, `n10m`, `n10sd`, `bsd`, `bsdnb`, `bpl`, `jac`, `stchg` | number | §3 team fields |
| `stchg_game` | number | Mean of both teams' `stchg` (totals and spreads only) |
| `flag_vol_starter`, `flag_deep_rot` | bool | §3 flags |
| `action` | string | Always `LOG_ONLY` in v1 |
| `result`, `actual`, `minutes` | filled by the grader | Leg outcome, stat line, minutes played |

### 10.2 Pseudocode

```
on candidate NBA player leg L (before placement):
    hist  = player's games with slate_date < L.slate_date          # box scores only
    if hist is empty: log row with nulls; stop
    team  = hist[-1].team
    h10   = hist[-10:]
    pn    = len(h10); psr = mean(started); pmm = mean(minutes); pmsd = sample_sd(minutes)
    W     = team's last 10 games with slate_date < L.slate_date    # null state if fewer than 5
    n10m  = mean(count of players with 10+ minutes)
    jac   = mean Jaccard overlap of consecutive 10+ minute sets
    stchg = mean new starters per game
    bsd   = sample_sd(sum of non-starter minutes)
    flag_vol_starter = pn >= 5 and psr >= 0.5 and pmsd >= 6.0
    flag_deep_rot    = n10m >= 9.6
    write shadow row with action = "LOG_ONLY"
    if L.side == "no" and flag_vol_starter:
        audit note: "starter with minutes SD {pmsd} over last {pn}; panel NO legs ran 5.7 pts under ask, placed legs did not"
never: change a probability, block a leg, change a stake
```

A Python port is in `CLA-161_scripts/cla161_bench_stability_shadow.py` (`bench_state`, `state_as_of`, `shadow_row`, `--selftest` against `nba_bench_state.jsonl`). **It has never been executed**; Python is refused in this runner. Run the self-test before using it.

### 10.3 Where it would attach (proposal for the owner, no code touched)

- Feature build: after the nightly ESPN summary pull that fills `data/raw/nba_v2/summary/`. The state table is small (30 teams, a few hundred players) and rebuilds in seconds.
- Log point: beside the existing pre-placement checks in `research/live_snipe/` (the folder holds `preplacement_gate.py`, `PREPLACEMENT_CHECK.md` and `SHADOW.md`), as a read-only lookup that writes one line and returns nothing.
- Grader: the existing results grader fills `result`, `actual` and `minutes`.
- Post-mortem: add the four numbers to the missed-leg record of the loss-autopsy pipeline.

Known input gap: the summary folder holds 344 of roughly 457 games played (13 between Nov 16 and Nov 30). "Last 10 games" means last 10 on disk. A forward build should use complete box scores.

---

## 11. Promotion criteria (fixed now, before any forward data)

### 11.1 Volatile-minutes starter flag on NO legs

Sample: forward shadow rows only, starting the first slate after this report; NO legs asked at 80¢ or more with a quote under 5¢ wide; flag as defined in §3 with the 6.0 cut frozen.

Promote to an advisory-with-teeth rule (switch to a different player when a flagged NO leg is selected) only if **all** hold:

1. At least 12 new slate dates and at least 300 flagged legs, of which at least 60 were placed.
2. Flagged hit rate minus mean ask ≤ −3.0 points, date-clustered z ≤ −2.0.
3. Flagged minus unflagged gap ≤ −3.0 points.
4. Flagged worse than unflagged on at least 60% of dates with 10+ flagged legs.
5. **Placed flagged NO legs hit at least 2.0 points below placed unflagged NO legs.** Today they are 1.6 points above (§8.3); this condition currently fails.
6. Walk-forward Brier of the shifted probability on flagged legs is no higher than the mid's.

Retire if, at 300 flagged legs, the gap is above −1.5 points, or if condition 5 still has the wrong sign at 100 placed flagged legs.

Power: the date-clustered SE was 1.6 on 532 legs and 1.6–1.9 on 255–296. With 300 legs a true −5 gap gives z near −2.6 to −3.0; a true zero passes condition 2 about 2% of the time.

No probability shift is proposed at any stage. The standing priority is true hit probability and calibration; the evidence supports, at most, choosing a different player.

### 11.2 Deep-rotation flag on YES floors

Log only. Revisit only if 300 forward flagged YES legs at 90¢+ show ≤ −3.0 points with z ≤ −2.5 **and** the 80–90¢ band shows the same sign at z ≤ −1.5 **and** \*PROT legs show the same sign. Otherwise retire at 300 legs.

### 11.3 Team bench instability (`bsd`, `bsdnb`, `bpl`, `jac`, `inst`)

Rejected. The columns stay in the row because they cost nothing and help post-mortems. No criteria; no revisit planned.

### 11.4 Starter-change rate on NBA total floors

Log `stchg_game` on every NBA total leg. Revisit when 150 real YES-over legs at 90¢+ with quotes are on disk: needs the top tercile at least 4 points above its mid with z ≥ 2.

### 11.5 NCAAB bench depth

Closed by §5.3. One follow-up for whoever owns the NCAAB minutes projection: switch the reference to non-blowout games and confirm the `n10m` coefficient stays under \|z\| = 2 on four seasons of the parquet data, which this runner cannot read.

---

## 12. Limits

- **One season, short windows.** NBA legs cover 17 slate dates (Dec 3–25); NCAAB legs cover 19 (Dec 3–23). Date-clustered errors rest on 12–19 clusters.
- **Incomplete NBA box scores.** 344 of about 457 games; windows are "last 10 on disk". Features for teams with missing games are noisier than a production build would be.
- **No parquet.** The catalog's stated sources were not read. The JSON summaries are the same ESPN feed but only the current season, so NCAAB has no multi-season test.
- **No Kalshi NCAAB player market and no quoted NBA total legs** in any readable panel. NCAAB player floors are box-score constructs without a price; the NBA total-floor cell has no price check.
- **Tracked quotes are not fills.** The panel uses the last pre-tip quote on every tracked leg. Placed tickets are a filtered subset priced at placement. §8.3 shows the two can disagree.
- **Search breadth.** About 530 slope tests plus tercile and band tables. Both leads were found by looking, then tested as-of. Neither clears \|z\| = 3.9.
- **Hand-set constants.** Window lengths, the 10-minute rotation line, blowout margins (15 and 20), the shrinkage weight (50) and the composite weights were set once before the leg tests and not tuned. The 9.6 and 6.0 cuts were read off the leg data.
- **Possible overlap with earlier briefs.** CLA-058 tested minutes-shock flags on YES legs and CLA-117 garbage-time features; neither tested minutes SD on NO ceilings. The trailing garbage rate from CLA-117 is one of the §8.2 controls. CLA-160 covers catalog row NCAAB-02 on the same NBA panel; its deep-bench lead and §7 here are the same legs (see the note at the end of §7).
- **Tools.** All numbers come from `jq`. The Python file was written but not run.

---

## 13. Files

All under `research/claude_architect/reports/CLA-161_scripts/`.

| File | Content |
|---|---|
| `README.md` | Field guides and the exact `jq` programs |
| `nba_bench_state.jsonl` | 688 NBA team-games: `pre` (state before the game), `post` (state after), tonight's bench minutes, 10+ count, player list |
| `ncaab_bench_state.jsonl` | 5,514 NCAAB team-games with `pre` state |
| `nba_legs161.jsonl` | 13,591 real Kalshi NBA legs (13,215 tracked, 376 \*PROT) with team state `b` and player fields |
| `ncaab_legs161.jsonl` | 11,846 real Kalshi NCAAB game legs with game-level features |
| `ncaab_player_ref.jsonl` | 34,208 NCAAB player-games with raw and non-blowout reference means |
| `dabble_nba161.jsonl` | 476 graded Dabble NBA legs with team and player state |
| `nba_slopes.jsonl`, `nba_buckets.jsonl`, `nba_wf.jsonl` | §6.1–6.3 outputs |
| `nba_robust.json`, `nba_controls.json`, `nba_asof_flags.json`, `nba_volstarter_wf.json` | §7 and §8 outputs |
| `ncaab_real_results.json`, `ncaab_f03.json` | §5.1 and §5.3 outputs |
| `cla161_bench_stability_shadow.py` | Shadow builder prototype, never executed |
