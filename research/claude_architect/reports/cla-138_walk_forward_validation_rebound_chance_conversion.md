# CLA-138 — Walk-Forward Validation: Rebound-Chance Conversion %

**Author:** Claude Architect (Worker 8) · **Date:** 2026-12-26 (PT) · **Status:** research / shadow specification only
**Catalog item:** NBA-01 in `research/discovery/niche_micro_stats_catalog.md` (rebound-chance conversion %, pipelines "90%+ Protected YES floor; Blow-Up Veto; Dabble 16-leg prop edge")
**Helper files:** `research/claude_architect/reports/CLA-138_scripts/` (`README.md` holds every program)

Evidence tags: **[M]** measured in this session from files on disk; **[R]** read from a repo document or an earlier report; **[U]** not verified here.

---

## 0. Verdict

**Reject rebound-chance conversion % for promotion in every target use.** The version that can be built from files on disk (an exact on-floor twin from play-by-play) adds no out-of-fold accuracy to a rebound ladder and does not predict hit-minus-ask on real Kalshi legs. The true tracking stat (`reboundChancesTotal`) is not on disk and stays untested.

| Target use | Test | Result | Verdict |
|---|---|---|---|
| 90%+ Protected YES floors | 1,518 out-of-fold floor rows at model p 0.90+; 409 real YES legs at ask 0.90+; 181 placed *PROT legs | Brier change +0.00015 ± 0.00006 (worse) for the conversion arm, 0.00000 ± 0.00019 for all features; real-leg slope +0.4 points per SD, z = 0.35 | **Reject** |
| NO ceilings | 9,050 out-of-fold ceiling rows at bust p 0.10 or less; 648 real NO legs at ask 0.90+ | Brier change +0.00002 ± 0.00002; real-leg z = 0.80 | **Reject** |
| Right-tail breakouts | 290 ceiling busts decomposed | 71% of the excess rebounds are the conversion draw of that night, which is binomial noise (dispersion index 0.94); prior conversion says nothing the rebound rate does not | **Reject** |
| Tail-total and spread boosters | 2,352 NBA tail legs, 147 games | Totals families z = 0.19 and 0.62; one spread family at z = 2.17 out of eight tests, no mechanism | **Reject** |
| Dabble 16-leg accuracy | 59 graded rebounds legs, 29 joinable | Too few legs; binomial ladder Brier 0.240 vs model 0.234 vs constant 0.222 | **Not testable; no change** |
| Combo multiplier efficiency | follows from the rows above | No leg probability moves, so no multiplier changes | **No change** |
| Pre-bet audit | two flags scored against real asks | Both below the promotion bar (section 9) | **Shadow log only** |
| Post-mortem audit | exact three-way split of every rebound miss | Works as a label: minutes 24%, chance volume 9%, conversion 67% of deep-floor shortfalls | **Adopt as a reporting label** |

Three things explain the null:

1. **On the floor, every player sees the same number of rebound chances.** Chances per 36 minutes are 65.3 with a 5% spread across players and no game-to-game persistence (r = 0.04) [M]. So twin conversion % is rebounds per minute under another name: the log-log correlation with rebounds per 36 is 0.995 [M]. A ladder that already has the rebound rate learns nothing from it.
2. **The game-night conversion draw is noise.** Given chances, rebounds are binomial (dispersion index 0.94, where 1.00 is pure binomial) and a hot last five games does not carry over (r = -0.016) [M].
3. **The Kalshi ask already holds what the composite knows.** Against a box-score ladder the eight-feature arm points the right way out of fold (z = 1.5 to 2.9 across the four regions) at about half scale; against real asks its adjustment has z = 0.23 on 835 legs at 0.90+ [M].

Two side results are worth a forward shadow test and nothing more (section 9): legs at ask 0.90+ where a binomial-chance ladder says under 0.90 hit 87.5% against a 91.7% ask (112 legs, -4.2 ± 2.5 points), and YES floors on players whose last-five conversion runs above their 20-game level hit 94.8% against a 92.6% ask (155 legs, +2.2 ± 1.2) while the rest hit 90.6% (310 legs, -2.0 ± 1.1).

No production file, gate, daemon or database was touched. Nothing here proposes a change to Protected Picks, to *PROT on YES player props, to the 16-leg Dabble format or to BP-87.

---

## 1. Scope, data and constraints

**Sport scope.** NBA only. Rebound chances are an NBA tracking stat; the other five core sports have no analogue in this catalog row. No soccer, tennis, UFC or other sport appears anywhere in this report.

**What is on disk** [M]:

| Source | Content | Used for |
|---|---|---|
| `data/raw/nba_v2/summary/*.json` | 344 ESPN game summaries of 2026-27 with box score and play-by-play (substitutions, rebounds with rebounder and team) | on-floor twin |
| `CLA-067_scripts/pg.jsonl` | the same 344 games as a player box table | rebounds, minutes, dates |
| `CLA-082_scripts/pg82.jsonl` | 3,965 player-games with at least 8 earlier games on disk, 35 slate dates (Nov 4-17, Dec 1-25 without Dec 9 and Dec 22-24), 228 games, 389 players | walk-forward panel |
| `CLA-053_scripts/nba_panel_box.jsonl` | 3,744 tracked Kalshi rebound legs, Dec 3-25, 17 slate dates, with bid, ask, production probabilities and result | real-leg tests |
| `CLA-102_scripts/prot_yes_joined.jsonl` | 189 placed *PROT rebound YES legs (167 hit, 21 miss, 1 void), Dec 21-25 | Protected floors |
| `CLA-088_scripts/legs_u.jsonl` | 59 graded Dabble NBA rebounds legs | Dabble check |
| `CLA-085_scripts/nba_wf_legs.jsonl` | 2,352 walk-forward NBA tail-total and alt-spread legs | booster check |

**What is not on disk.** True NBA tracking data. `data/raw/nba_tracking/` holds only an archive notice, and neither paid basketball feed carries rebound chances or box-outs [R: CLA-067 finding 1, CLA-093]. Every number below is therefore about a **twin** of the catalog stat, not the stat itself (section 2.1 states the difference).

**Tools.** Python and DuckDB are refused in the parallel runner, so all computation is inline `jq` over JSON, JSONL and CSV. No SQLite file, parquet file or network source was opened. The Python prototype in the scripts folder was written but not executed.

**Leak control.** Every feature for a game uses only games dated before it. Position means are expanding sums over earlier dates. Models are fit on earlier date blocks and scored on the next block. The scored game's own on-floor counts are stored in a field named `act` and used only for the post-mortem split in section 8.

---

## 2. Feature definitions

### 2.1 The twin and how it differs from the catalog stat

The NBA defines a rebound chance by proximity: the player is within 3.5 feet of the ball when it is rebounded [R: catalog NBA-01, definition as commonly published; not re-verified here, U]. Without tracking data the closest object that can be built is an **on-floor rebound chance**:

- A **defensive chance** for a player is every player-credited defensive rebound by his team, or offensive rebound by the opponent, while he is on the floor.
- An **offensive chance** is the mirror: an offensive rebound by his team or a defensive rebound by the opponent while he is on the floor.
- Team rebounds (no rebounder named; 19.3 per game) are not chances.
- **Conversion %** = own rebounds / on-floor chances.

This is the route CLA-067 listed as open item J3 ("on-court rebound chances from play-by-play") and CLA-109 approximated pro rata (minutes share times team totals). The twin answers "what share of the rebounds available while he played did he take"; the tracking stat answers "what share of the rebounds he was near did he take". A player who is never near the ball has a low twin conversion and could have a high tracking conversion. That gap is the reason the true stat remains untested rather than rejected.

### 2.2 Lineup reconstruction and validation

Five-man units are rebuilt from starters and substitution plays; period-start units are inferred from each player's first appearance in the period (the CLA-117 method). Checks against the box score [M]:

| Check | Result |
|---|---:|
| Player-games built | 7,605 (344 games) |
| Reconstructed minutes within one minute of the box | 99.53% |
| Own defensive rebounds equal the box | 99.55% |
| Own offensive rebounds equal the box | 99.67% |
| Rebounds whose rebounder was outside the reconstructed five | 0.047% |
| Player-credited rebounds per game | 87.1 |
| On-floor chances per 36 minutes | 65.0 |
| Per-game correlation with the CLA-109 pro-rata twin (10+ minutes) | 0.942 |
| SD of exact / pro-rata chances, 20+ minute games | 8.4% |

### 2.3 Exact formulas

For a player before game *g*, with `H20` = his last 20 earlier games on disk and `H5` = his last 5:

| Name | Formula |
|---|---|
| `reb_conv_20` (c20s) | `(Σ_H20 REB + 60 · pos_conv) / (Σ_H20 chances + 60)`; `pos_conv` = conversion of all earlier player-games at his position (G / F / C) |
| `reb_conv_5` (c5s) | `(Σ_H5 REB + 30 · c20s) / (Σ_H5 chances + 30)` |
| `reb_ch36` | `Σ chances / Σ seconds · 2160`, on H20 and on H5 |
| f1 `conv_vs_pos` | `ln(c20s / pos_conv)` |
| f2 `conv_hot` | `ln(c5s / c20s)` |
| f4 `chance_trend` | `ln(reb_ch36_5 / reb_ch36_20)` |
| f5 `conv_disp` | mean over H20 games with 8+ chances of `(REB − c20·ch)² / (ch·c20·(1−c20))` |
| f6 `oreb_share` | `Σ_H20 OREB / Σ_H20 REB` |
| f7, f8 `opp_orb`, `opp_drb` | opponent's as-of offensive and defensive rebound rate (3+ earlier games) |
| `exp_chances` (N) | `round(pmin · pos_ch36 / 36)`, `pmin` = mean minutes of H20 |
| `bcl_p` (binomial-chance ladder) | `P(Binomial(N, c20s) ≥ rung)` |
| g1 `bcl_gap` | `logit(bcl_p) − logit(ask-implied event probability)` |

The shrink weights (60 and 30 chances) follow the CLA-067 specification for NBA-01 and were not tuned.

---

## 3. What the feature is, statistically

All rows below are strictly earlier-game features on the 3,965-row panel [M].

**Conversion separates positions; chance volume does not.**

| Position | Rows | Conversion % (SD across rows) | Chances per 36 (SD) | Offensive share of rebounds |
|---|---:|---:|---:|---:|
| C | 600 | 16.9% (4.0) | 65.7 (3.7) | 0.33 |
| F | 1,477 | 11.2% (3.8) | 65.2 (3.4) | 0.29 |
| G | 1,888 | 7.1% (2.4) | 65.3 (3.1) | 0.24 |

**Variance split of the 20-game rebound rate** (3,208 rows with 10+ earlier games): variance of log rebounds per 36 is 0.210; of log conversion 0.207 (98.6%); of log chance rate 0.0022 (1.0%). Correlation of log conversion with log rebounds per 36: **0.995** overall, 0.973 to 0.991 inside a position.

**Persistence into the next game** (3,013 player-games with 15+ chances and 10+ earlier games):

| Predictor (earlier games) | Target (scored game) | r |
|---|---|---:|
| `reb_conv_20` | game conversion | 0.642 |
| rebounds per 36, last 20 | game rebounds per 36 | 0.614 |
| `reb_ch36_20` | game chances per 36 | 0.044 |
| `conv_hot` | game conversion minus `reb_conv_20` | -0.016 |
| `chance_trend` | game chances per 36 minus `reb_ch36_20` | -0.030 |

**Dispersion.** The mean squared Pearson residual of game conversion is 0.94 (SD 0.39 across rows). A value of 1.00 is a pure binomial draw. Rebounds given chances are, to a close approximation, coin flips at the player's conversion rate.

Reading: the on-floor twin has one persistent dimension (conversion level) and it is the rebound rate the ladder already uses. Chance volume, chance trend and hot conversion have no carry-over. These facts predict the nulls in sections 5 and 6 before any model is fit.

---

## 4. Walk-forward design

**Rows.** For each panel player-game and each Kalshi rebound rung in {2, 4, 6, 8, 10, 12, 14, 16}:
- **floor** row if the rung is at or below the median of the prior window (the CLA-102 convention): 6,787 rows;
- **ceiling** row if the rung is between the prior mean + 2 and the prior mean + 9 (the CLA-109 convention): 13,803 rows.

**Folds.** The 35 slate dates are cut into five blocks: Nov 4-10 (train only), Nov 11-17, Dec 1-7, Dec 8-15, Dec 16-25. Fold B trains on all blocks before B and scores block B. Out-of-fold rows: 5,745 floor and 11,801 ceiling on 28 test dates, 184 games.

**Base ladder (`p0`).** Logistic, ridge 0.5, seven Newton steps, on `[1, z, z², ln(mean+1) − 1.8, window-frequency logit, ln((last-3 minutes + 1)/(mean minutes + 1)), centre flag, start share]`, with `z = (rung − 0.5 − mean) / √(mean + 1)`. The window-frequency logit is the smoothed share of prior-window games at or above the rung, so the base already holds an empirical ladder. This is deliberately a strong base: a feature that only beats a weak ladder is not a finding.

**Arms** (each adds to the base):

| Arm | Adds | Idea tested |
|---|---|---|
| `p1` | f1 conversion vs position | the catalog feature itself |
| `p2` | f2 hot conversion, f4 chance trend | recent form in conversion and opportunity |
| `p3` | f5 dispersion, f6 offensive share | fragile or streaky rebounders |
| `p4` | f7, f8 opponent rebounding | "pair with opponent" from the catalog row |
| `p5` | logit of the binomial-chance ladder | the chance × conversion structure as a ladder |
| `p6` | all eight | composite |
| `pb` | none (no fit) | the raw binomial-chance ladder on its own |

**Metrics.** Brier score, log loss, calibration buckets, paired Brier differences with slate-date-clustered standard errors, and a direction test: the one-step scale `b` and clustered z of each arm's log-odds adjustment against the base residual (`b` = 1 means the adjustment is right-sized, 0 means it carries nothing, negative means it points the wrong way).

---

## 5. Results on the box-score panel (out of fold)

### 5.1 Brier score and log loss

"90%+" means the base model puts the leg at 0.90 or better: floor rows with `p0 ≥ 0.90` (YES legs) and ceiling rows with `p0 ≤ 0.10` (NO legs). Differences are arm minus base; negative is better. [M]

| Region | Rows | Event rate | Base Brier | `p1` conv | `p2` form | `p3` fragility | `p4` opponent | `p5` binomial | `p6` all | `pb` raw |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Floor, all | 5,745 | 0.775 | 0.1504 | 0.1508 | 0.1507 | 0.1506 | 0.1502 | 0.1503 | 0.1508 | 0.1529 |
| **Floor, 90%+** | 1,518 | 0.955 | 0.0427 | 0.0428 | 0.0428 | 0.0426 | 0.0427 | 0.0426 | 0.0427 | 0.0435 |
| Ceiling, all | 11,801 | 0.068 | 0.0579 | 0.0580 | 0.0579 | 0.0579 | 0.0580 | 0.0579 | 0.0579 | 0.0596 |
| **Ceiling, 90%+** | 9,050 | 0.035 | 0.0325 | 0.0325 | 0.0325 | 0.0325 | 0.0325 | 0.0325 | 0.0325 | 0.0333 |

Paired Brier difference × 10,000 (± clustered SE):

| Region | `p1` | `p2` | `p3` | `p4` | `p5` | `p6` | `pb` |
|---|---:|---:|---:|---:|---:|---:|---:|
| Floor, all | +3.6 ± 1.8 | +3.2 ± 1.8 | +1.9 ± 3.0 | -1.7 ± 3.4 | -1.5 ± 3.3 | +3.6 ± 5.3 | +24.8 ± 11.4 |
| **Floor, 90%+** | +1.5 ± 0.6 | +1.0 ± 0.5 | -0.3 ± 0.7 | +0.2 ± 1.2 | -1.0 ± 1.6 | 0.0 ± 1.9 | +7.9 ± 5.1 |
| Ceiling, all | +0.4 ± 0.6 | +0.2 ± 1.0 | -0.3 ± 1.4 | +0.5 ± 0.7 | -0.3 ± 0.3 | +0.3 ± 1.7 | +16.4 ± 4.0 |
| **Ceiling, 90%+** | +0.2 ± 0.2 | 0.0 ± 0.4 | -0.2 ± 0.5 | +0.2 ± 0.3 | +0.1 ± 0.1 | +0.3 ± 0.6 | +7.9 ± 1.6 |

Log loss, base / `p1` / `p5` / `p6` / `pb`: floor 90%+ 0.1754 / 0.1766 / 0.1750 / 0.1756 / 0.1920; ceiling 90%+ 0.1361 / 0.1365 / 0.1362 / 0.1361 / 0.1567.

No arm improves the 90%+ rows. The conversion arm is slightly but measurably worse on floors (z = 2.5). The raw binomial ladder is clearly worse everywhere.

Per-fold Brier difference × 100 for the composite `p6` (test block in brackets): floors +0.231 ± 0.076 (Nov 11-17), +0.071 ± 0.102 (Dec 1-7), -0.091 ± 0.116 (Dec 8-15), -0.067 ± 0.093 (Dec 16-25); ceilings -0.002 ± 0.040, +0.003 ± 0.033, +0.025 ± 0.024, -0.010 ± 0.037. No fold shows a gain beyond its error.

### 5.2 Calibration buckets, 90%+ rows

Floors (YES), observed hit rate against the base, the composite and the raw binomial ladder:

| Base p bucket | Rows | Hit | Base `p0` | Composite `p6` | Raw `pb` | Hit − `p0` |
|---|---:|---:|---:|---:|---:|---:|
| 0.90-0.93 | 399 | 0.930 | 0.916 | 0.919 | 0.959 | +0.014 ± 0.014 |
| 0.93-0.96 | 496 | 0.938 | 0.945 | 0.953 | 0.984 | -0.007 ± 0.011 |
| 0.96+ | 623 | 0.984 | 0.979 | 0.980 | 0.996 | +0.005 ± 0.006 |

Ceilings (NO), observed bust rate:

| Base bust-p bucket | Rows | Bust | Base `p0` | Composite `p6` | Raw `pb` | Bust − `p0` |
|---|---:|---:|---:|---:|---:|---:|
| 0.07-0.10 | 1,092 | 0.094 | 0.084 | 0.086 | 0.051 | +0.010 ± 0.007 |
| 0.04-0.07 | 1,728 | 0.064 | 0.054 | 0.054 | 0.024 | +0.011 ± 0.007 |
| 0.04 or less | 6,230 | 0.016 | 0.017 | 0.017 | 0.004 | -0.001 ± 0.002 |

By rung at 90%+: floors 2+ hit 0.959 (1,088 rows, base 0.953), 4+ 0.955 (313, 0.950), 6+ 0.905 (105, 0.936), 8+ 12 of 12. Ceilings bust rate: 4+ 0.130 (123 rows, base 0.064), 6+ 0.071 (970, 0.053), 8+ 0.044 (2,137, 0.039), 10+ 0.022 (2,658, 0.025), 12+ 0.022 (1,930, 0.023), 14+ 0.027 (863, 0.029), 16+ 0.033 (369, 0.035).

The base ladder is calibrated to within about a point in the 90%+ zone; the composite does not improve it. The raw binomial ladder is overconfident by 3 to 5 points on both tails because it holds minutes fixed: where it says 0.96+ the floor hits 0.954 (1,428 rows), where it says a bust is 0.04 or less likely the bust rate is 0.030 (8,398 rows). **Do not use `bcl_p` as a probability.**

### 5.3 Feature terciles inside the 90%+ rows

Observed minus base probability, by tercile of each feature (low / middle / high), ± clustered SE [M]:

| Feature | Floors 90%+ (hit − `p0`), about 506 rows each | Ceilings 90%+ (bust − `p0`), about 3,017 rows each |
|---|---|---|
| f1 conversion vs position | -1.3 ± 1.4 / +0.9 ± 1.4 / +1.5 ± 0.8 | +0.6 ± 0.4 / +0.3 ± 0.4 / -0.1 ± 0.4 |
| f2 hot conversion | -0.6 ± 1.0 / -0.7 ± 1.4 / **+2.3 ± 0.7** | 0.0 ± 0.4 / +1.3 ± 0.4 / -0.5 ± 0.4 |
| f4 chance trend | +0.5 ± 1.1 / +0.7 ± 1.0 / -0.1 ± 0.9 | +0.5 ± 0.4 / +0.7 ± 0.4 / -0.5 ± 0.3 |
| f5 dispersion | -0.4 ± 1.4 / -0.2 ± 1.0 / +1.7 ± 0.8 | +0.2 ± 0.3 / +0.5 ± 0.5 / 0.0 ± 0.3 |
| f6 offensive share | 0.0 ± 1.0 / +0.4 ± 0.9 / +0.7 ± 1.1 | -0.2 ± 0.4 / 0.0 ± 0.4 / **+1.0 ± 0.5** |
| f7 opponent offensive rebounding | +0.4 ± 1.0 / +2.0 ± 1.0 / -1.4 ± 1.4 | +0.7 ± 0.4 / 0.0 ± 0.4 / 0.0 ± 0.4 |

(All values in points.) Thirty-six cells. Two sit beyond three standard errors, both in the hot-conversion row: the high tercile on floors, and the middle tercile on ceilings, which no monotone story explains. Four more sit near two (f5 and f7 on floors, f6 on ceilings, f1 high tercile on floors). The hot-conversion floor cell and the offensive-share ceiling cell are followed up against real asks in section 9. The catalog feature itself (f1) shows no usable gradient.

### 5.4 Does each arm point the right way?

One-step scale `b` and clustered z of the arm's log-odds adjustment [M]:

| Region | `p1` conv | `p2` form | `p3` fragility | `p4` opponent | `p5` binomial | `p6` all |
|---|---|---|---|---|---|---|
| Floor, all | -0.40 (z -1.0) | -0.48 (-1.2) | 0.41 (1.5) | 0.61 (2.9) | 0.63 (2.6) | 0.44 (2.9) |
| Floor, 90%+ | -3.50 (-2.1) | -3.41 (-1.7) | 0.76 (1.0) | 0.74 (1.3) | 0.60 (1.4) | 0.45 (1.5) |
| Ceiling, all | -0.19 (-0.3) | 0.45 (1.8) | 0.74 (2.3) | 0.26 (0.7) | 0.73 (1.0) | 0.52 (2.7) |
| Ceiling, 90%+ | -0.63 (-0.8) | 0.47 (1.4) | 0.86 (1.8) | 0.19 (0.4) | -0.17 (-0.2) | 0.49 (2.1) |

The conversion arm points the **wrong way** in all four regions. The composite points the right way at about half scale: it is twice as loud as it should be, which is why the Brier score does not move. The parts doing the work are opponent rebounding and the binomial shape on floors, and offensive share on ceilings; none is the catalog feature.

Fitted weights tell the same story. The conversion weight in `p1` across the five fits: floors -0.79, -0.15, -0.17, -0.28, -0.14; ceilings -0.54, -0.44, -0.72, -0.30, +0.03 (no stable sign once more data arrives). In the composite, hot conversion never leaves the range -0.06 to 0.00; offensive share is +0.17 to +0.25 on ceilings and +0.08 to +0.12 on floors in every fit; opponent offensive rebounding is -0.08 to -0.21 in every fit.

### 5.5 Selection swaps

What matters for a ticket is which legs clear the 0.90 line. Legs the composite moves across it, out of fold [M]:

| Swap | Rows | Observed | Base `p0` | Composite `p6` |
|---|---:|---:|---:|---:|
| Floor kept (both ≥ 0.90) | 1,442 | hit 0.958 | 0.953 | 0.959 |
| Floor demoted (`p0` ≥ 0.90, `p6` < 0.90) | 76 | hit 0.882 | 0.912 | 0.885 |
| Floor promoted (`p0` < 0.90, `p6` ≥ 0.90) | 182 | hit 0.940 | 0.877 | 0.915 |
| Ceiling kept (both ≤ 0.10) | 8,709 | bust 0.031 | 0.030 | 0.029 |
| Ceiling demoted (`p0` ≤ 0.10, `p6` > 0.10) | 341 | bust 0.120 | 0.084 | 0.123 |
| Ceiling promoted (`p0` > 0.10, `p6` ≤ 0.10) | 336 | bust 0.089 | 0.123 | 0.084 |

Promoted floors hit above the base value in all four folds (0.917, 0.949, 0.974, 0.932 against base 0.866 to 0.887); demoted ceilings bust above the base value in all four (0.116, 0.188, 0.100, 0.106 against 0.081 to 0.088). So against a box-score ladder the composite carries real marginal information. Section 6.3 shows the Kalshi ask already has it.

---

## 6. Results on real Kalshi legs

### 6.1 Sample

3,744 tracked rebound legs, Dec 3-25. Features were rebuilt for each leg from every on-disk game before the leg date, so dates without a box score still match: 3,632 legs match; 3,404 remain after the CLA-125 width rule (bid present, ask − bid < 5c) on 17 slate dates. A second table joined through the panel (exact windows, 2,759 legs, 15 dates) carries f5, f7 and f8 and gives the same picture.

Tests are in event space: `e` = rebounds reached the rung; `q` = the ask-implied event probability (the ask for YES, one minus the ask for NO). The score is the slope of `e − q` on the standardised feature, both centred inside the group so the vig cancels, with slate-date clusters. Positive = more rebounds than the price implies.

### 6.2 Features against the ask

| Group | Legs | Hit | Ask | Hit − ask | Brier ask | Brier `bcl_p` | f1 z | f2 z | f4 z | f6 z | g1 z |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **YES 0.90+** | 409 | 0.929 | 0.925 | +0.4 ± 0.9 | 0.066 | 0.066 | 0.35 | 1.22 | 0.65 | -0.37 | 0.47 |
| **NO 0.90+** | 648 | 0.940 | 0.939 | +0.1 ± 1.0 | 0.057 | 0.056 | 0.80 | 0.58 | 1.04 | 0.27 | 1.59 |
| YES 0.80-0.90 | 523 | 0.828 | 0.849 | -2.1 ± 1.5 | 0.141 | 0.145 | 0.02 | -1.53 | -1.89 | -0.30 | 1.13 |
| NO 0.80-0.90 | 692 | 0.832 | 0.849 | -1.6 ± 1.1 | 0.138 | 0.147 | 0.34 | -1.35 | -0.54 | 0.46 | -0.87 |
| YES under 0.80 | 457 | 0.718 | 0.735 | -1.7 ± 2.6 | 0.201 | 0.214 | -0.92 | 0.98 | 0.59 | -1.41 | 0.09 |
| NO under 0.80 | 675 | 0.757 | 0.722 | +3.5 ± 1.6 | 0.183 | 0.199 | 0.16 | -0.29 | -2.09 | 1.31 | -2.13 |
| **Pooled 0.90+** | 1,057 | | | | | | 0.88 | 1.34 | 1.25 | 0.08 | 1.33 |

Pooled 0.90+ slopes in points per feature SD: f1 +0.62, f2 +0.91, f4 +0.59, f6 +0.06, g1 +1.15. In the panel-joined table (839 legs at 0.90+): f5 z = 1.43, f7 z = -0.92, f8 z = -0.74. Thirty group-level tests in the table above; two are beyond |z| = 2, both in the under-0.80 NO group, which is about what chance alone produces.

Hit minus ask by feature tercile (low / middle / high, points):

| Group | f1 conversion vs position | f2 hot conversion | g1 ladder minus ask |
|---|---|---|---|
| YES 0.90+ (136 per cell; f2 from the panel-joined table, 108 per cell) | +0.9 ± 2.0 / -0.4 ± 2.3 / +0.8 ± 1.6 | -1.8 ± 2.3 / -0.6 ± 1.9 / +1.2 ± 1.5 | +2.6 ± 2.0 / -0.8 ± 1.8 / -0.5 ± 2.4 |
| NO 0.90+ (216 per cell) | +0.2 ± 1.6 / +0.7 ± 1.6 / -0.7 ± 1.5 | 0.0 ± 1.5 / -1.0 ± 1.9 / +1.2 ± 1.6 | +0.9 ± 1.7 / -0.1 ± 1.5 / -0.5 ± 1.1 |

Flat. The asks themselves are calibrated in the 0.90+ groups on this sample (+0.4 and +0.1 points), which agrees with CLA-103.

**Power.** The pooled 0.90+ slope for the catalog feature is +0.62 ± 0.70 points per SD, a 95% interval of -0.8 to +2.0. The sample can exclude a large edge; it cannot exclude one of a point.

### 6.3 Model arms against the ask

2,421 legs join to out-of-fold rows (15 dates) [M].

| Group | Legs | Brier ask | Brier base `p0` | Brier composite `p6` |
|---|---:|---:|---:|---:|
| YES 0.90+ | 323 | 0.074 | 0.075 | 0.074 |
| NO 0.90+ | 512 | 0.056 | 0.056 | 0.056 |
| YES 0.80-0.90 | 425 | 0.134 | 0.137 | 0.136 |
| NO 0.80-0.90 | 524 | 0.137 | 0.139 | 0.140 |
| YES under 0.80 | 357 | 0.196 | 0.206 | 0.205 |
| NO under 0.80 | 280 | 0.181 | 0.193 | 0.191 |

Does an arm's adjustment predict the residual against the ask? Pooled 0.90+ (835 legs): `p1` z = 0.01, `p3` z = 1.20, `p5` z = -0.02, `p6` z = 0.23. The gap between the box ladder and the ask does have a weak signal (z = 1.80 for the base, 1.79 for the composite), so the conversion features add nothing to it.

Veto test at ask 0.90+:

| Rule | Legs | Hit | Ask | Hit − ask |
|---|---:|---:|---:|---:|
| YES kept (`p6` ≥ 0.90) | 159 | 0.918 | 0.930 | -1.1 ± 2.2 |
| YES vetoed (`p6` < 0.90) | 164 | 0.921 | 0.918 | +0.2 ± 1.6 |
| NO kept (`p6` ≤ 0.10) | 353 | 0.952 | 0.946 | +0.6 ± 1.2 |
| NO vetoed (`p6` > 0.10) | 159 | 0.918 | 0.925 | -0.7 ± 2.3 |
| NO vetoed by the base alone (`p0` > 0.10) | 164 | 0.933 | 0.924 | +0.9 ± 1.7 |

Vetoed YES legs hit as often as kept ones. Vetoed NO legs hit less often, and the ask is lower by the same amount. A veto built on this composite would remove legs the market has already marked down.

### 6.4 Protected floors (placed *PROT legs)

188 non-void placed *PROT rebound legs; 181 match (Dec 21: 81, Dec 22: 8, Dec 23: 70, Dec 25: 22) [M].

| Measure | Value |
|---|---|
| Hit rate / mean ask | 0.890 / 0.899 (−1.0 ± 1.9 points) |
| By date, hit / ask | Dec 21 0.877 / 0.877; Dec 22 0.875 / 0.867; Dec 23 0.886 / 0.930; Dec 25 0.955 / 0.895 |
| Legs at ask 0.90+ | 109, hit 0.899 against ask 0.935 |
| Brier: ask / `bcl_p` / 50-50 blend | 0.098 / 0.103 / 0.099 |
| Score z: f1 / f2 / f4 / f6 / g1 | -0.58 / 1.39 / -1.68 / 1.29 / 0.65 |
| f1 terciles, hit − ask | +1.5 ± 4.6 / -1.3 ± 4.4 / -3.0 ± 4.1 |
| f2 terciles, hit − ask | -1.4 ± 2.7 / -2.5 ± 4.4 / +0.9 ± 3.4 |

Four slate dates is a thin base for clustered errors. A first pass on the 93 legs that joined through the panel showed the low-conversion tercile at -4.6 ± 2.7; adding the 88 legs from Dec 22-25 reversed it (+1.5 ± 4.6). That reversal is a fair picture of how much the Protected sample can say: nothing yet. *PROT stays mandatory on every YES player prop; no result here bears on that rule.

---

## 7. Dabble and tail-total boosters

### 7.1 Dabble 16-leg slips

59 graded NBA rebounds legs exist (44 Less, 15 More; lines 1.5 to 11.5). Only 29 fall on dates with enough earlier box scores (8 dates): Less 19 legs, 68.4% hit; More 10 legs, 70.0% [M]. On the 27 with a model probability: Brier 0.234 (slip model), 0.240 (binomial-chance ladder), 0.222 (constant). Less legs split by hot conversion: 8 of 11 (cold) and 5 of 8 (hot). Nothing can be concluded. Slips stay at exactly 16 legs; this brief proposes no change to leg choice.

### 7.2 Tail-total and spread boosters

Team-level version: as-of offensive and defensive rebound rates per team (5+ earlier games), combined into an expected offensive-rebound rate for the game (mean 0.545 summed over both sides, SD 0.022) and a rebounding-edge gap. Tested on the CLA-085 walk-forward tail legs (147 games, 23 dates, 588 legs per family), residual = outcome minus the CLA-085 closing-line model [M]:

| Family | Expected offensive-rebound rate: slope per SD, z | Rebounding edge: slope per SD, z |
|---|---|---|
| YES over (floor on the total) | +0.5 points, 0.62 | -1.2, -0.67 |
| NO over (ceiling on the total) | +0.3, 0.19 | -1.1, -1.24 |
| NO favourite margin | +1.4, 1.02 | +1.9, 1.25 |
| NO underdog margin | +4.5, 2.17 | 0.0, -0.05 |

The two total families, where a second-chance-points story would live, are null. One spread family reaches z = 2.17 among eight tests with no mechanism linking total offensive rebounding to an underdog's margin, and its tercile pattern in the other families is not monotone. Expected-rate spread is 4% of the mean; a closing total moves more than that on ordinary news. **Reject.**

---

## 8. Post-mortem split: why rebound legs miss

Because the twin gives seconds, chances and rebounds for the scored game, every gap between realised and expected rebounds splits exactly into three parts [M]:

- **minutes** = (seconds − expected seconds) × expected chance rate × expected conversion
- **chance volume** = seconds × (chance rate − expected chance rate) × expected conversion
- **conversion** = seconds × chance rate × (conversion − expected conversion)

| Case | Events | Mean gap (rebounds) | Minutes | Chance volume | Conversion | Lead cause: conversion / minutes |
|---|---:|---:|---:|---:|---:|---:|
| Deep floor miss (rung ≤ 0.65 × median) | 234 | -4.49 | -1.08 (24%) | -0.41 (9%) | -3.01 (67%) | 74% / 26% |
| Other floor miss (rung up to the median) | 1,303 | -2.64 | -0.54 (20%) | -0.27 (10%) | -1.83 (69%) | 68% / 26% |
| Ceiling bust (rung mean + 4 to + 9) | 290 | +6.50 | +1.59 (24%) | +0.33 (5%) | +4.59 (71%) | 86% / 14% |

Deep floors by rung: 2+ missed 151 of 2,010 (conversion led 73%), 4+ 62 of 627 (76%), 6+ 17 of 168 (82%), 8+ 4 of 42. Across all 2,651 player-games with 3+ expected rebounds the mean squared parts are 1.76 (minutes), 0.61 (chance volume) and 5.19 (conversion).

Reading. Two of three missed rebound floors are a cold conversion night with normal minutes, and section 3 shows that night is a binomial draw nobody can call. One in four is a minutes event, which is where pre-game work (injury status, blowout risk, rotation news) can still help. Chance volume, the thing an opponent-miss or pace feature would move, is a rounding error. CLA-109 read rebound tail games as minutes events; with the exact split, minutes are 24% of the excess and conversion 71%. Both agree that pool size does not matter.

This split is useful as a **post-mortem label** (section 10.4): it tells a reviewer whether a lost leg was a process failure (minutes) or variance (conversion), and keeps variance losses from being turned into new rules.

---

## 9. Two shadow candidates and one dead lead

These came out of the tests above. Each was looked at after seeing data, so each needs a forward test before it can affect a ticket.

### 9.1 Binomial-chance ladder disagreement (pre-bet audit flag)

Flag: the leg's ask is 0.90+ and `bcl_p` for the leg's side is under 0.90. The ladder is overconfident by construction (section 5.2), so when even it will not give 0.90 the leg is thin.

| Sample | Flagged legs | Hit | Ask | Hit − ask | Unflagged legs | Hit − ask |
|---|---:|---:|---:|---:|---:|---:|
| Tracked legs, ask 0.90+ (YES and NO), 17 dates | 112 | 0.875 | 0.917 | -4.2 ± 2.5 | 945 | +0.7 ± 0.8 |
| Placed *PROT legs, ask 0.90+, 3 dates | 16 | 0.750 | 0.917 | -16.7 ± 7.4 | 93 | -1.4 ± 0.6 |

Same sign in both samples; z about -1.7 on the larger one. A stricter form (ladder at least 5 points under the ask) gives 62 legs at -4.4 ± 4.2. Not enough to act on.

### 9.2 Hot conversion on YES floors (tilt candidate)

Flag: YES leg at ask 0.90+ and `conv_hot ≥ 0.061` (last-five conversion at least 6% above the 20-game value; the top-tercile cut of this sample).

| Sample (tracked + placed *PROT, one row per date-player-rung) | Legs | Hit | Ask | Hit − ask |
|---|---:|---:|---:|---:|
| Flagged | 155 | 0.948 | 0.926 | +2.2 ± 1.2 |
| Not flagged | 310 | 0.906 | 0.926 | -2.0 ± 1.1 |
| Flagged, through Dec 12 / after | 49 / 106 | 0.939 / 0.953 | 0.920 / 0.929 | +1.9 ± 2.0 / +2.4 ± 1.5 |
| Not flagged, through Dec 12 / after | 97 / 213 | 0.907 / 0.906 | 0.923 / 0.928 | -1.5 ± 2.6 / -2.1 ± 1.0 |

The box panel agrees in three of four folds (its own top tercile, cut 0.054: floors at model 0.90+ hit 0.994, 0.969, 0.943, 0.986 against a base near 0.953; the other two terciles 0.931, 0.921, 0.951, 0.965). Against that: the continuous score is only z = 1.16; the effect vanishes over all YES legs (1,443 legs, z = 0.10); the cut was chosen on this sample; and hot conversion does not predict the next game's conversion (r = -0.016), so there is no mechanism in the mean. It may be a tail effect (a cold stretch marking a reduced role) or one good cell among 36. Forward test only.

### 9.3 Offensive-rebound share on ceilings (dead)

In the box panel, ceiling rows in the top tercile of offensive share bust at 4.3% against a base 3.3% (+1.0 ± 0.5), mostly in the last two folds. On real NO legs at 0.90+ the same split is +0.1 ± 2.6 (107 legs) against +0.1 ± 0.9 (541). The ask prices it. Dropped.

### 9.4 What the shadow effects would be worth if real

Stated only to size the forward test; neither effect is established. A Kalshi ticket with three rebound floors all from the unflagged group carries those three legs at 0.906³ = 74.4% jointly; all from the flagged group, 0.948³ = 85.2%. That is a 1.15× change in the ticket's win probability from leg choice alone, so on a $5.00 ticket at a fixed payout the expected return scales by the same 1.15. Dropping one disagreement-flagged leg (87.5%) for an unflagged one (94.3%) is 1.08× per swap. For scale, ten legs at 93% win 48.4% of the time.

---

## 10. Implementation (shadow only)

### 10.1 Prototype

`CLA-138_scripts/cla138_reb_chance_shadow.py` (not executed; run `--selftest`, expect `PASS`). Core functions:

```python
def binom_tail(n, p, k):                      # P(Binomial(n, p) >= k)
    if k <= 0: return 1.0
    if k > n:  return 0.0
    term, below = (1.0 - p) ** n, 0.0
    for j in range(k):
        below += term
        term *= (n - j) / (j + 1) * p / (1.0 - p)
    return max(0.0, 1.0 - below)

def asof_features(history, pos_conv, pos_ch36):   # history: earlier games only, oldest first
    if len(history) < 8: return None
    h20, h5 = history[-20:], history[-5:]
    reb20, ch20 = sum(g["reb"] for g in h20), sum(g["ch"] for g in h20)
    reb5,  ch5  = sum(g["reb"] for g in h5),  sum(g["ch"] for g in h5)
    c20s = (reb20 + 60.0 * pos_conv) / (ch20 + 60.0)
    c5s  = (reb5 + 30.0 * c20s) / (ch5 + 30.0)
    pmin = sum(g["min"] for g in h20) / len(h20)
    return {"pmin": pmin, "reb_conv_20": c20s, "reb_conv_5": c5s,
            "reb_ch36_20": ch20 / sum(g["sec"] for g in h20) * 2160.0,
            "conv_vs_pos": math.log(c20s / pos_conv), "conv_hot": math.log(c5s / c20s),
            "oreb_share": sum(g["orb"] for g in h20) / (reb20 + 0.001),
            "exp_chances": int(round(pmin * pos_ch36 / 36.0)), "n_games": len(history)}

def miss_cause(f, sec, chances, reb):         # exact three-way split of realised - expected
    se, re, ce = f["pmin"] * 60.0, f["reb_ch36_20"] / 2160.0, f["reb_conv_20"]
    ra = chances / sec if sec > 0 else 0.0
    ca = reb / chances if chances > 0 else 0.0
    parts = {"minutes": (sec - se) * re * ce,
             "chance_volume": sec * (ra - re) * ce,
             "conversion": sec * ra * (ca - ce)}
    gap = reb - se * re * ce
    return {"gap": gap, **parts, "lead_cause": (min if gap < 0 else max)(parts, key=parts.get)}
```

The file also holds `count_on_floor_chances(events, team_of, starters)` (the lineup walk of section 2.2) and `shadow_row(leg, feats)`.

Daily pseudocode:

```
for each final NBA game summary not yet processed:
    rows = count_on_floor_chances(events, team_of, starters)
    check: |sec/60 − box minutes| ≤ 1 on ≥ 98% of players and own rebounds == box on ≥ 98%; else skip the game and log it
    append rows to the on-floor history (one row per player-game, keyed by game id + athlete id)
for each rebound leg in the pre-bet candidate list (YES *PROT floors; NO only where BP-87 allows):
    history = on-floor rows for the player with game date < slate date
    pos_conv, pos_ch36 = expanding position means over rows with game date < slate date
    feats = asof_features(history, pos_conv, pos_ch36)
    if feats is None: write {ticker, reason: "history_lt_8"} and continue
    write shadow_row(leg, feats)            # never read by the gate or the placer
after settlement:
    join result; for rebound legs add miss_cause(...) from the scored game's on-floor row
```

### 10.2 Shadow-output schema

One JSON line per leg per pre-bet snapshot, file `research/shadow/reb_chance/YYYY-MM-DD.jsonl` (path is a proposal; any location outside the production read path works).

| Field | Type | Meaning |
|---|---|---|
| `schema` | string | `cla138.reb_chance_shadow.v1` |
| `ts_utc` | string | time the row was built; must precede tip |
| `ticker`, `slate_date`, `side`, `rung` | string, string, string, int | leg identity |
| `ask`, `bid` | number | executable quote at `ts_utc`; rows with ask − bid ≥ 0.05 are kept but excluded from scoring |
| `athlete_id`, `n_games`, `last_game_date` | string, int, string | history used; `last_game_date` exposes stale histories |
| `reb_conv_20`, `reb_conv_5`, `reb_ch36_20`, `oreb_share` | number | section 2.3 |
| `conv_vs_pos`, `conv_hot` | number | f1, f2 |
| `exp_chances`, `bcl_p_side` | int, number | binomial-chance ladder for the leg's side; not a calibrated probability |
| `bcl_disagree` | bool | `ask ≥ 0.90 and bcl_p_side < 0.90` |
| `conv_hot_top` | bool | `side == "yes" and conv_hot ≥ 0.061` |
| `action` | string | always `none_shadow_only` |
| `result`, `actual_reb`, `miss_cause`, `gap_minutes`, `gap_chance`, `gap_conversion` | filled after settlement | section 8 |

### 10.3 Promotion criteria (fixed now, before any forward data)

| Item | Sample needed | Pass rule (all must hold) | Fail / retire rule |
|---|---|---|---|
| `bcl_disagree` as a pre-bet audit warning | 300 flagged legs at ask 0.90+ on 25+ new slate dates (the tracker produced about 6.6 flagged legs per date) | flagged hit − ask ≤ -3.0 points with date-clustered z ≤ -2.5; negative in both halves by date; unflagged legs no worse than 1.0 point under ask | flagged hit − ask above -1.5 points at the full sample |
| `conv_hot_top` as a tie-break between otherwise equal YES floors | 400 flagged YES legs at ask 0.90+ on 25+ new dates | flagged minus unflagged ≥ +3.0 points with clustered z ≥ 2.5; positive in both halves; flagged hit ≥ ask | difference under +1.5 points at the full sample |
| True tracking conversion (`reboundChancesTotal`) | acquisition first: 60+ game dates of per-game tracking rows with a pre-tip availability timestamp, reconciled to the box within 1% | paired Brier difference on 90%+ rows ≤ -2.5 clustered SE in at least 3 of 4 folds, and real-leg direction z ≥ 2.5 at ask 0.90+ | no gain on 90%+ rows at 3,000+ out-of-fold rows |
| Twin conversion % (f1), chance trend (f4), dispersion (f5), opponent rebounding (f7, f8), team rebounding for boosters | none | rejected by this report; reopen only with a new season of data | |

A promotion under these rules would still be a proposal to the owner. It would add an audit warning or a tie-break, never a new leg class, and it would not touch Protected Picks or *PROT.

### 10.4 Post-mortem label

For every settled rebound leg with an on-floor row for the scored game, record `miss_cause ∈ {minutes, chance_volume, conversion}` (the largest part in the direction of the miss) and the three parts in rebounds. Suggested reading in a ticket post-mortem: `minutes` → check injury, foul trouble, blowout and rotation notes for a process fix; `conversion` → variance, no rule change; `chance_volume` → rare, note pace and shooting of the game. On this season's panel the expected mix for floor misses is about 26% minutes and 70% conversion; a slate whose misses are mostly `minutes` is the one that deserves a review.

---

## 11. Standing-rule and gate compliance

- **Six core sports only.** NBA is the only sport analysed.
- **Protected Picks and *PROT.** Unchanged. All YES-side evidence here is on *PROT or *PROT-eligible rebound floors, and no recommendation removes protection.
- **Dabble slips are exactly 16 legs.** No leg-count or selection change is proposed (section 7.1).
- **Exposure cap: switch player, do not tighten the rung.** Nothing here ranks alternates. Conversion features show no ranking skill against the ask at 0.90+ (section 6.2), so the alternate should be chosen as today.
- **BP-87** (`research/live_snipe/preplacement_gate.py`, as read at 23:00 PT on Dec 26: `BP87_EXTREME_TAIL_NO_MIN_RUNG = {"KXNBAREB": 16.0, "KXNBAPTS": 35.0}`, side ask and model p both ≥ 0.92, one ticket per NO leg per slate). Rebounds NO legs below 16+ are refused by the gate regardless of this report. On the box panel 16+ ceilings bust 3.3% at model 0.90+ (369 rows); real tracked 16+ NO legs hit 0.846 against a mean ask of 0.843 (65 legs), and 63 of the 65 were quoted under the 0.92 ask floor. No NO-leg change is proposed.
- **Probability over quote EV.** Every test is hit rate and calibration against the executable ask; no EV figure is used as a decision criterion.
- **Research only.** One report, one README, one unexecuted prototype and five extract files were written under `research/claude_architect/reports/`. No bet, RFQ, commit, push, daemon restart or production edit.

---

## 12. Limitations

1. **Twin, not the stat.** Proximity-based rebound chances could vary across players where on-floor chances do not. This report rejects the twin and leaves the catalog stat untested.
2. **One partial season.** 35 slate dates in the panel (none Nov 18-30), 28 test dates, 17 real-leg dates, 4 Protected dates. Clustered errors on 4 dates are unreliable.
3. **Missing games.** 344 game summaries are on disk; a player's "last 20" skips games that are not. Features remain strictly earlier, but windows are older than they would be in production.
4. **The base ladder is this report's own**, not the production model. The real-leg tests compare against the ask, which is the stricter and more relevant benchmark.
5. **Tracked legs are quotes, not fills.** The width rule removes the worst of the stale asks; placed *PROT legs are real but few.
6. **Many looks.** 36 tercile cells, 24 direction tests, 30 real-leg scores. The two shadow candidates were selected from them, so their sample z-values overstate the evidence.
7. **Unexecuted Python.** The prototype mirrors the jq logic and has a self-test, but it has never run.

---

## 13. Reproduction

Every program, row count and field guide is in `research/claude_architect/reports/CLA-138_scripts/README.md`. Files: `onfloor.jsonl` (7,605 on-floor player-games), `feat138.jsonl` (3,965 feature rows), `oof138.jsonl` (10 weight rows + 17,546 out-of-fold rung rows), `legs138.jsonl` and `legs138x.jsonl` (3,932 real legs each, panel-joined and rebuilt-per-leg), `cla138_reb_chance_shadow.py`.
