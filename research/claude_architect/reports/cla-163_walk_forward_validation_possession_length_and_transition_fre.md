# CLA-163 — Walk-forward validation: possession length and transition frequency

Worker 3, 2026-12-27. Research and spec only. Nothing here was wired, placed, committed or pushed. No SQLite file was opened.

## 0. Read this first

**Verdict: reject.** Possession length and transition frequency do not improve hit rate or calibration on any leg class we trade. Keep the measurement, log two zero-dollar shadow flags, change no rung, gate or stake.

**What was run.** A chronological walk-forward on the 2026-27 season in the two sports where the construct exists, basketball:

| Block | Legs | Source of the baseline probability |
|---|---|---|
| NBA player props, real Kalshi quotes | 12,154 narrow-quote legs, 17 slate dates (Dec 3–25) | last pre-game Kalshi mid |
| NBA protected YES props (`*PROT`) | 351 graded legs, 4 dates (Dec 21–25) | Kalshi ask |
| NCAAB totals, real Kalshi quotes | 6,122 legs (5,903 with a narrow quote), 648 games, 19 dates (Dec 3–23) | last pre-game Kalshi mid |
| NCAAB totals, placed tickets | 269 unique legs, 137 games, 7 dates | ask at placement |
| NCAAB tail totals and alt spreads, line-relative rungs | 25,936 legs, 30 test dates | CLA-085 out-of-sample distance model |
| NBA tail totals and alt spreads, line-relative rungs | 2,352 legs, 147 test games | CLA-085 out-of-sample distance model |
| NCAAB player floors and ceilings, synthetic rungs | 22,864 out-of-fold legs; 17,025 in the feature test, 24 test dates | walk-forward logistic on spread, total, implied team total |
| Dabble NBA legs | 295 graded legs, 21 dates | slip probability |

Every feature uses games on strictly earlier slate dates. The NBA possession table is new in this brief. The NCAAB possession table is CLA-069's, reused unchanged.

**What was not run, and why.**

| Not run | Reason |
|---|---|
| NFL, NHL, NCAAF, MLB | Possession length and transition frequency are basketball quantities (catalog row NCAAB-05). Football tempo and hockey rush chances are different catalog rows. Nothing in this report covers them |
| Seasons before 2026-27 | No play-by-play for earlier seasons is readable here. `data/nba_factors/summary_slim` (2025-26) has no real odds joined |
| True tracking or charted possession types | Not on disk. The transition measure is rebuilt from ESPN play-by-play and checked against official fast-break points |
| Python or DuckDB | Both refused in this runner. All numbers come from inline `jq`. The Python file in §10 was written and never executed |
| Dabble NCAAB legs | None exist in the graded Dabble tables |

**Labels.** [M] measured here; [C] computed from measured values; [V] read from another report.

## 1. Bottom line

1. **The NBA twin measures the right thing.** Reconstructed points equal the final score in all 688 team-games. Transition points per team-game correlate 0.76 with official fast-break points; team transition share correlates 0.85 with the team's fast-break share of points [M].
2. **It is reliable and it predicts the process.** Team offensive possession length has split-half reliability 0.88; transition share 0.60. As-of rates explain 22% of the variance in next-game possession length and 12% in next-game transition share [M].
3. **The market already holds it.** Expected possession length correlates −0.76 with the NBA closing total, and +0.07 with the total's residual (255 games, one standard error is 0.06) [M]. CLA-069 found the same on NCAAB team totals (all inside ±0.02) [V].
4. **No walk-forward Brier gain anywhere.** Across 114 feature-by-leg-class tests, 16 lowered the Brier score, none by two standard errors, and 18 raised it by two or more [M].
5. **90%+ legs do not get safer.** On real NBA legs the feature model's 90%+ selections hit 0.32 points less than the baseline's on average (22 cells up, 49 down), and sat 1.30 points under their stated probability against 0.95 for the baseline [M].
6. **Protected floors: no usable split.** 351 `*PROT` YES legs show a 12-point gap by opponent transition allowed in tercile form (92.7% against 81.1%). It falls to +1.8 points per SD (z = 1.1) once legs are clustered by game, and reverses sign on points legs [M].
7. **NO ceilings: null.** 2,284 real NO legs at 90¢+ hit 93.8% against a 93.4% mid; no feature moves that by more than 0.9 points per SD (largest z 1.5) [M].
8. **Tail-total boosters: one lead that fails its own stress tests.** Real Kalshi NCAAB NO Over legs at 90¢+ hit 89.8% in the lowest third of expected transition and 95.6% in the highest (z = 2.1). The gap shrinks to z = 1.6 after controlling for the closing total, to z = 1.1 with one leg per game, is absent against the DraftKings-distance baseline on 3,747 legs, and has the opposite sign on our 43 placed NO Over legs at 90¢+ [M].
9. **One NBA lead, below the multiplicity bar.** Points legs lean over when the opponent allows more transition: +1.4 points of hit rate per SD, z = 2.4, same sign in both date halves, null on rebounds, assists and threes. It is one of 28 signed tests and is not significant inside the 90%+ band [M].
10. **Dabble: underpowered and null.** 295 graded NBA legs; every signed slope is inside one standard error [M].
11. **Decision.** Reject for protected floors, NO ceilings, tail-total boosters, right-tail flags and Dabble. Log the two leads at $0 with criteria fixed now (§11). No stake changes.

## 2. Data

### 2.1 Sources read [M]

| Source | Use | Rows |
|---|---|---|
| `data/raw/nba_v2/summary/*.json` | NBA play-by-play, box score, official fast-break points | 344 games, Oct 20–Dec 25, 49 dates |
| `CLA-069_scripts/game_feats_2027.jsonl` | NCAAB as-of possession features per game side | 2,746 games; 1,730 lined with 3+ prior games per team |
| `CLA-147_scripts/legs147x.jsonl` | Real NBA Kalshi legs with ask, bid, result; `*PROT` legs | 13,591 legs |
| `CLA-119_scripts/kal_tot2.jsonl` | Real NCAAB Kalshi total legs with last pre-game ask and mid | 6,137 legs |
| `CLA-085_scripts/nba_wf_legs.jsonl`, `ncaab_wf_legs.jsonl` | Out-of-sample tail-leg probabilities | 2,352 and 26,080 legs |
| `CLA-085_scripts/nba_feat.jsonl` | NBA closing total and residual | 344 games |
| `CLA-069_scripts/legs_p_v3.jsonl` | NCAAB player legs on synthetic rungs | 32,868 rows; 25,485 after the More/Less family is dropped |
| `CLA-088_scripts/legs_u.jsonl` | Graded Dabble legs | 523 NBA legs, 476 graded with an event id |
| `research/loss_autopsy/legs_all.jsonl`, `CLA-090_scripts/legs_fl.jsonl` | Placed NCAAB total legs and the ticker-to-game map | 643 graded ticket-leg rows |

### 2.2 Join coverage [M]

| Join | In | Matched | Note |
|---|---|---|---|
| NBA legs to as-of features, by athlete id, opponent and slate date | 13,591 | 13,174 (12,818 plain, 356 protected) | Date join, so legs from games with no box score on disk still match |
| of which narrow quotes (ask − bid under 5¢) | 12,818 | 12,154 | CLA-125 width rule |
| Protected legs graded hit or miss | 356 | 351 | 5 void |
| NCAAB Kalshi total legs to game features | 6,137 | 6,122 | 5,903 with half-spread under 2.5¢ |
| NCAAB placed total legs to game features | 643 | 580 rows, 269 unique legs | 20 unique legs carry a live-state flag |
| NCAAB line-relative tail legs | 26,080 | 25,936 | |
| NBA line-relative tail legs | 2,352 | 2,352 | 147 test games |
| Dabble NBA legs | 476 | 295 | 132 on events missing from the summary folder; teams need 3+ prior games |

The NBA summary folder holds about 75% of games played (only 13 between Nov 16 and Nov 30) [V]. As-of rates therefore rest on fewer games than a complete feed would give. Shrinkage (§3.3) limits the damage; it does not remove it.

## 3. Feature definitions

### 3.1 NBA possession reconstruction (new)

Each ESPN play is classed from `type.text`, `shootingPlay` and `text`:

| Class | Rule |
|---|---|
| F | type contains `Free Throw` |
| S | `shootingPlay` true and not F |
| T | type contains `Turnover`, or type is `Traveling` |
| O | `Offensive Rebound` |
| D | `Defensive Rebound` by a player |
| d | `Defensive Rebound` whose text contains `team rebound` (dead ball) |
| ignored | fouls, substitutions, timeouts, reviews, jump balls, violations without a turnover |

Elapsed seconds: `(period − 1)·720 + 720 − clock` in regulation, `2880 + (period − 5)·300 + 300 − clock` in overtime.

A **possession** is a maximal run of consecutive classed plays by one team inside one period.

| Start type | Rule | Start time |
|---|---|---|
| P | first run of a period | period start |
| D | run opens with a player defensive rebound | the rebound |
| d | run opens with a team defensive rebound | the rebound |
| L | previous run ended on a turnover whose text contains `steals` | that turnover |
| M | previous run ended on a made shot or made free throw | that make |
| X | anything else | previous run's last play |

`first_action` = time from start to the run's first S, F or T. Possession length = time from start to the run's last play, kept when between 0 and 60 seconds.

**Transition possession:** start type D or L and `first_action ≤ 8` seconds. Six- and ten-second variants are stored. Player transition points and attempts are the shots and free throws taken inside a transition possession, credited to `participants[0]`.

The NCAAB reconstruction is CLA-069 §3.1 (20-minute halves, separate `Steal` plays, 10-second rule).

### 3.2 Measurement check, NBA [M]

| Check | Value |
|---|---|
| Team-games, games, dates | 688, 344, 49 |
| Reconstructed points equal final score | 100% of team-games |
| Mean possessions, reconstructed | 99.14 |
| Mean box formula `FGA − ORB + TOV + 0.44·FTA` | 101.69 |
| Gap: mean, SD; correlation | −2.56, 2.21; 0.903 |
| Transition share at 8 s (6 s, 10 s) | 15.9% (10.0%, 21.4%) |
| SD of the 8 s share across team-games | 4.5 pp |
| Team-game correlation, 8 s with 10 s; 8 s with 6 s | 0.880; 0.854 |
| Live-ball starts (D or L) | 40.1% of possessions |
| Early offence after a make (first action within 7 s) | 2.9% |
| Mean possession length; SD across team-games | 14.46 s; 1.02 s |
| Points per possession, transition and other | 1.252, 1.119 |
| Transition points per team-game; official fast-break points | 19.7; 13.9 |
| Team-game correlation, transition points with fast-break points | 0.758 |
| Team-game correlation, possession length with possessions | −0.546 |

The box formula counts a possession for every missed shot recovered as a team offensive rebound, which ESPN leaves out of `offensiveRebounds`. Checked on game 401909088: the 12 and 14 player offensive rebounds in the play-by-play equal the box figures, and the 2 and 6 team offensive rebounds are not in them [M]. That is consistent with the 2.6-possession gap.

Team level, 30 teams, 22.9 games each:

| Team rate | Split-half r (odd vs even games) | Spearman-Brown |
|---|---|---|
| Offensive possession length | 0.879 | 0.936 |
| Fast-break points per possession (official) | 0.687 | 0.814 |
| Transition share, offence | 0.605 | 0.754 |
| Live-ball start share | 0.577 | 0.732 |
| Transition share allowed | 0.538 | 0.699 |
| Defensive possession length | 0.512 | 0.677 |

| Cross-check across teams | r |
|---|---|
| Mean of offensive and defensive possession length vs possessions per game | −0.969 |
| Offensive possession length vs possessions per game | −0.779 |
| Transition share vs fast-break share of points | 0.847 |
| Transition share vs offensive possession length | −0.592 |
| Transition share vs possessions per game | 0.380 |

Team transition share runs from 13.0% to 19.7% (SD 1.7 pp). Offensive possession length runs from 13.1 s to 15.9 s (SD 0.55 s). The spread between teams is narrow.

Player level, 266 players with 10+ games and 100+ points: transition share of points has mean 17.6%, SD 6.4 pp, 10th and 90th percentiles 10.0% and 26.0%. Split-half r is 0.40 (Spearman-Brown 0.57); for transition share of attempts it is 0.50 (0.66) [M].

### 3.3 As-of rates

Sums run over games with slate date strictly before the prediction date, current season. `L.x` is the league rate over the same earlier games. `sh(num, den, k, L) = (num + k·L)/(den + k)`.

| Feature | NBA formula | NCAAB formula (CLA-069) |
|---|---|---|
| `tr_o` | `sh(Σ transition poss, Σ poss, 300, L.tr)` | same with k = 150 |
| `tr_d` | `sh(Σ opp transition poss, Σ opp poss, 300, L.tr)` | k = 150 |
| `apl_o` | `sh(Σ poss seconds, Σ timed poss, 300, L.apl)` | k = 150 |
| `apl_d` | `sh(Σ opp poss seconds, Σ opp timed poss, 300, L.apl)` | k = 150 |
| `ptr` (player) | `sh(Σ transition pts, Σ pts, 100, L.ptr)` | not built |
| `tfs` (player) | `sh(Σ transition FGA, Σ FGA, 80, L.tfs)` | not built |

A player's team is the team of his latest game before the date.

### 3.4 Matchup features (team S, opponent O)

| Feature | Formula | Used on |
|---|---|---|
| `tr_exp` | `tr_o(S)·tr_d(O)/L.tr` | player legs |
| `apl_exp` | `apl_o(S) + apl_d(O) − L.apl` | player legs |
| `opp_trd`, `opp_apld` | `tr_d(O)`, `apl_d(O)` | player legs |
| `ptr_x` | `ptr·tr_d(O)/L.tr` | player legs |
| `tr_g` (NCAAB: `tr_sum`) | `tr_exp(S) + tr_exp(O)` | game legs and player legs |
| `apl_g` | `(apl_exp(S) + apl_exp(O))/2` | game legs and player legs |
| `tr_gap`, `apl_gap` | `|tr_o(S) − tr_o(O)|`, `|apl_o(S) − apl_o(O)|` | game legs |
| `inter` (NCAAB) | `(tr_o(S) − L.tr)(apl_d(O) − L.apl)`, summed over sides for game legs | CLA-069's fast-offence-vs-suppressor term |

## 4. Does it predict the process, and does the market hold it?

### 4.1 NBA, 266 games where both teams have 5+ prior games (532 sides) [M]

| Realised quantity | r, own rate | r, opponent rate | r, additive | RMSE, league mean | RMSE, additive | Variance explained [C] |
|---|---|---|---|---|---|---|
| Transition share | 0.263 | 0.221 | 0.350 | 0.0473 | 0.0443 | 12% |
| Possession length (s) | 0.420 | 0.170 | 0.438 | 1.033 | 0.911 | 22% |

Game level: `apl_g` against realised possessions per team −0.409; `tr_g` against realised transition share 0.279.

NCAAB for comparison [V]: additive r 0.462 for transition share (23%) and 0.588 for possession length (37%).

### 4.2 Against the NBA closing total, 255 lined games without overtime [M]

| Pair | r |
|---|---|
| `apl_g` vs closing total | −0.764 |
| `tr_g` vs closing total | +0.449 |
| `apl_g` vs total residual (final − close) | +0.075 |
| `tr_g` vs total residual | +0.027 |
| `apl_g`, `tr_g` vs absolute residual | −0.045, +0.049 |
| `apl_gap`, `tr_gap` vs absolute residual | −0.032, −0.037 |
| Realised possessions vs residual | +0.336 |

One standard error of r at this sample is 0.063. The closing total carries the level of expected pace; nothing is left in the residual, and neither feature predicts the size of the miss (the quantity a tail leg needs). Realised pace does explain the residual, which is why a live pace signal can work where a pre-game one cannot.

## 5. Walk-forward design

**Baseline.** The leg's own price or out-of-sample model probability `p_b`, recalibrated on the training window with an intercept on its logit: `p0 = σ(logit p_b + a0)`.

**Feature model.** `p1 = σ(logit p_b + a + c·z)`, where `z` is the feature standardised on the training window and `c` carries a ridge penalty of 1. One feature at a time.

**Folds.** Dates in each leg class are cut at their quartiles. The first quarter trains only; the model is refit before each of the next three quarters and scored on it. NBA real legs: 13 test dates. NCAAB Kalshi totals: 15. NCAAB line-relative legs: 30. NCAAB player legs: 24.

**NCAAB player baseline.** Walk-forward logistic on `b` (rung score), `fav`, `imp_rel`, `abs_spread`, `ou`, all continuous, fit by Newton steps before each of five weekly folds from Nov 23. This is the continuous-control baseline CLA-069 §8 asked for, with a logistic link in place of its linear one.

**Metrics.** Brier change `p1` vs `p0`; its date-clustered standard error; the 90%+ band (legs with `p0 ≥ 0.90` and legs with `p1 ≥ 0.90`): count, hit rate, mean stated probability; tercile buckets of `z` inside the baseline 90%+ band (cuts at ±0.43); and the slope of `hit − p0` on `z` inside that band with clustered errors.

**Multiplicity.** 114 Brier tests, 28 signed NBA slope tests, 16 NBA tail slopes, and the descriptive tables of §7. A Bonferroni cut at 5% over the 114 is |z| ≥ 3.5.

## 6. Scoreboard

| Block | Tests | Lower Brier | Lower by ≥ 2 SE | Higher by ≥ 2 SE |
|---|---|---|---|---|
| NBA real Kalshi props (8 cells × 9 features) | 72 | 12 | 0 | 12 |
| NCAAB real Kalshi totals (2 sides × 5 features) | 10 | 0 | 0 | 4 |
| NCAAB line-relative tails (4 families × 5 features) | 20 | 4 | 0 | 2 |
| NCAAB player floors and ceilings (4 families × 3 features) | 12 | 0 | 0 | 0 |
| **Total** | **114** | **16** | **0** | **18** |

NBA block detail: one of 72 beats baseline by more than one SE. Median Brier change +0.00029, mean +0.00035 [M]. The NBA counts use unrounded z. The NCAAB counts use z rounded to one decimal as saved, so two NCAAB Kalshi cells shown as 2.0 could sit just under 2.

## 7. Results by leg class

### 7.1 NBA real legs: Brier change × 10⁴ (date-clustered z), positive = worse [M]

Test legs per cell: assists NO 1,325; assists YES 730; points NO 1,808; points YES 960; rebounds NO 1,749; rebounds YES 1,206; threes NO 1,877; threes YES 870.

| Feature | Ast NO | Ast YES | Pts NO | Pts YES | Reb NO | Reb YES | 3s NO | 3s YES |
|---|---|---|---|---|---|---|---|---|
| Baseline Brier | 0.1257 | 0.1285 | 0.1354 | 0.1655 | 0.1259 | 0.1407 | 0.1269 | 0.1450 |
| `tr_exp` | +2.4 (1.4) | +4.8 (1.4) | +2.3 (0.8) | −1.2 (−0.3) | +1.1 (0.6) | +0.9 (0.7) | +4.3 (2.5) | +1.2 (0.4) |
| `apl_exp` | +1.6 (1.0) | −4.2 (−0.4) | +1.1 (0.2) | −0.6 (−0.3) | +2.9 (0.7) | −0.1 (0.0) | +1.5 (1.0) | +20.8 (1.4) |
| `tr_g` | −0.8 (−0.5) | +17.1 (1.5) | +0.7 (0.2) | +5.9 (1.2) | +3.6 (1.7) | +1.9 (0.4) | +0.4 (0.5) | +1.1 (0.3) |
| `apl_g` | +0.9 (0.3) | +8.9 (0.7) | −0.2 (0.0) | +2.2 (0.6) | +2.2 (1.0) | +3.2 (0.6) | +4.1 (4.0) | +3.0 (1.2) |
| `opp_trd` | +4.6 (2.1) | −0.9 (−1.2) | +0.8 (0.3) | −1.9 (−0.4) | −2.5 (−0.4) | +3.3 (0.7) | +0.6 (0.9) | +1.0 (0.8) |
| `opp_apld` | +9.4 (2.6) | +3.1 (0.9) | +6.7 (1.6) | +4.0 (0.7) | +0.8 (0.4) | +5.5 (1.8) | −0.3 (−0.3) | +13.4 (2.0) |
| `ptr` | −0.4 (−0.1) | 0.0 (0.0) | +4.4 (1.5) | +11.5 (2.3) | +9.1 (3.8) | +8.2 (2.7) | +7.3 (1.2) | +2.6 (0.7) |
| `ptr_x` | +1.0 (0.2) | +1.0 (0.8) | +3.2 (1.7) | +10.0 (2.7) | +5.0 (2.3) | +6.0 (2.6) | +8.0 (1.2) | +3.3 (0.8) |
| `tfs` | +0.7 (0.1) | +3.7 (0.6) | +6.0 (2.3) | +8.7 (2.2) | +3.3 (1.8) | +4.8 (1.6) | +6.3 (1.3) | +1.2 (0.2) |

Fitted slopes change sign between the three folds in 35 of the 72 cells (for example points YES × `ptr`: −0.28, −0.11, +0.07), which is what noise looks like. The player transition-share features are the most harmful group.

### 7.2 NBA real legs at 90%+ [M]

Baseline band (recalibrated mid ≥ 0.90), test folds:

| Cell | Legs | Hit | Stated |
|---|---|---|---|
| Assists NO | 359 | 94.7% | 93.8% |
| Assists YES | 245 | 91.4% | 93.7% |
| Points NO | 507 | 93.3% | 93.1% |
| Points YES | 109 | 86.2% | 92.0% |
| Rebounds NO | 486 | 94.0% | 93.8% |
| Rebounds YES | 314 | 92.7% | 92.6% |
| Threes NO | 626 | 93.8% | 93.6% |
| Threes YES | 128 | 90.6% | 91.7% |

Effect of adding a feature on the 90%+ selection, over the 72 cells: hit rate of the selected set changes by −0.32 points on average (up in 22, down in 49). Selected sets realise 1.30 points under their stated probability with a feature and 0.95 under without.

Buckets inside the baseline band: legs, then hit minus stated in points, for the low, middle and high third of the feature.

| Cell | `opp_trd` | `tr_exp` | `apl_g` | `ptr_x` |
|---|---|---|---|---|
| Assists NO | 117 −0.6 / 115 +0.7 / 127 +2.5 | 125 −3.5 / 104 +3.3 / 130 +3.3 | 109 +1.4 / 112 +1.8 / 138 −0.2 | 138 −0.3 / 117 +0.9 / 104 +2.5 |
| Assists YES | 72 −4.5 / 87 −1.9 / 86 −0.8 | 91 −0.9 / 68 −7.0 / 86 0.0 | 64 −5.1 / 87 −3.9 / 94 +1.2 | 95 −4.0 / 70 −1.9 / 80 −0.5 |
| Points NO | 176 +3.1 / 149 −0.1 / 182 −2.5 | 179 +1.3 / 145 +0.1 / 183 −0.9 | 169 −0.2 / 145 −1.3 / 193 +1.5 | 185 +0.5 / 158 −1.4 / 164 +1.3 |
| Points YES | 38 −0.1 / 34 −12.7 / 37 −5.2 | 44 −3.4 / 33 −4.3 / 32 −10.5 | 29 −5.9 / 31 −8.1 / 49 −4.2 | 45 −0.8 / 35 −9.0 / 29 −9.4 |
| Rebounds NO | 161 +0.8 / 154 +0.8 / 171 −0.8 | 173 +1.1 / 144 −0.6 / 169 +0.1 | 163 −0.5 / 143 +2.2 / 180 −0.7 | 164 +0.8 / 153 −1.0 / 169 +0.8 |
| Rebounds YES | 88 −3.8 / 99 +2.1 / 127 +1.1 | 114 −2.0 / 92 −1.5 / 108 +3.4 | 82 −2.5 / 116 +2.2 / 116 −0.3 | 116 −2.1 / 112 +0.1 / 86 +2.8 |
| Threes NO | 197 −1.7 / 198 +2.8 / 231 −0.4 | 207 −2.3 / 189 +1.7 / 230 +1.2 | 188 +1.4 / 177 +0.9 / 261 −1.1 | 218 +0.1 / 189 −1.6 / 219 +1.8 |
| Threes YES | 38 −2.3 / 44 −0.8 / 46 −0.4 | 49 +0.1 / 38 +0.5 / 41 −4.0 | 27 −2.8 / 44 −0.7 / 57 −0.6 | 58 −0.4 / 51 −3.5 / 19 +3.2 |

Slope of `hit − p0` on the feature inside the band: 2 of 72 reach |z| ≥ 2, both on points NO (`opp_apld` +2.4 points per SD, z = 2.1; `opp_trd` −2.2, z = −2.1). About 3.6 are expected by chance.

### 7.3 Protected YES floors (`*PROT`) [M]

351 graded legs on Dec 21, 22, 23 and 25, priced at the ask.

| Market | Legs | Hit | Mean ask |
|---|---|---|---|
| Points | 91 | 75.8% | 86.6% |
| Rebounds | 179 | 88.8% | 89.9% |
| Assists | 81 | 87.7% | 89.4% |

Tercile buckets, all markets: legs, hit, mean ask.

| Feature | Low third | Middle third | High third |
|---|---|---|---|
| `tr_exp` | 111, 86.5%, 89.6 | 114, 84.2%, 87.9 | 126, 84.9%, 89.3 |
| `apl_exp` | 115, 90.4%, 88.7 | 115, 79.1%, 88.1 | 121, 86.0%, 89.9 |
| `apl_g` | 117, 84.6%, 88.4 | 115, 87.8%, 88.5 | 119, 83.2%, 89.9 |
| `opp_trd` | 114, 82.5%, 88.7 | 114, 79.8%, 88.9 | 123, 92.7%, 89.1 |
| `ptr` | 116, 88.8%, 89.5 | 118, 86.4%, 89.2 | 117, 80.3%, 88.1 |
| `ptr_x` | 117, 88.0%, 89.6 | 117, 84.6%, 88.7 | 117, 82.9%, 88.5 |

The `opp_trd` row looks like a finding: 92.7% against opponents who allow the most transition, about 81% otherwise. It is not one.

| Check on `opp_trd` | Result |
|---|---|
| Legs sit in 55 opponent-games; slope of `hit − ask` per SD, clustered by game | +1.8 points, z = 1.1 |
| Points legs only (the market that is failing) | −2.6 points per SD, z = −0.8 |
| Rebounds; assists | +3.6 (z = 1.5); +2.6 (z = 0.7) |
| By date, top third vs rest | Dec 21: 59/65 vs 95/122. Dec 22: 7/9 vs 8/8. Dec 23: 39/40 vs 59/72. Dec 25: 9/9 vs 23/26 |
| Same test on 1,677 plain YES legs at 85¢+ (218 opponent-games) | +1.0 points per SD, z = 1.3; thirds hit 89.9%, 90.8%, 93.1% against mids of 89.5–89.9 |

A team-level feature takes one value for every leg in a game, so a tercile table over legs counts each game about 6.4 times here (351 legs, 55 games). `opp_apld` reaches z = −2.1 on protected legs and −0.2 on the 1,677 plain YES floors, so it does not replicate either.

The 10.8-point shortfall on protected points legs is real and is not explained by anything in this report.

### 7.4 NO ceilings [M]

2,284 real NO legs with mid ≥ 0.90, 217 opponent-games: hit 93.8%, mean mid 93.4%.

| Feature | Points of hit rate per SD | Game-clustered z |
|---|---|---|
| `opp_trd` | −0.1 | −0.3 |
| `opp_apld` | +0.9 | 1.5 |
| `tr_exp` | +0.5 | 0.9 |
| `apl_g` | −0.4 | −0.7 |
| `ptr_x` | +0.6 | 1.2 |
| `opp_trd`, points NO only (558 legs) | −1.3 | −1.1 |
| `apl_g`, rebounds NO only (559 legs) | −0.2 | −0.1 |
| `apl_g`, assists NO only (505 legs) | −0.5 | −0.4 |

Points NO by `opp_trd` third: 185 legs 94.6% (mid 93.0); 185 legs 93.5% (93.4); 188 legs 91.0% (93.1). The direction matches §8.2 and the size is inside noise.

For right-tail breakout work this means a fast or transition-heavy matchup does not flag which ceilings will bust. The standing rule holds: when the safer ceiling rung is at its exposure cap, switch to a different player; nothing here identifies a tighter rung that is safe.

### 7.5 Tail-total boosters

**Real Kalshi NCAAB total legs, walk-forward** (NO Over 1,656 test legs, YES Over 2,529, 15 test dates) [M]:

| Side | Feature | Brier change × 10⁴ (z) | 90%+ baseline: legs, hit, stated | 90%+ with feature | Slope in band, pts per SD (z) |
|---|---|---|---|---|---|
| NO Over | `apl_g` | +9.3 (1.7) | 890, 90.6%, 93.8% | 907, 90.4%, 93.6% | −3.0 (−1.5) |
| NO Over | `tr_sum` | +4.7 (0.3) | same | 910, 90.7%, 93.8% | +3.6 (1.7) |
| NO Over | `apl_gap` | +1.6 (0.5) | same | 902, 90.5%, 93.7% | +2.5 (1.8) |
| NO Over | `tr_gap` | +14.6 (2.4) | same | 886, 89.4%, 94.4% | +1.3 (1.4) |
| NO Over | `inter` | +1.3 (1.2) | same | 909, 90.1%, 93.7% | +2.3 (1.1) |
| YES Over | `apl_g` | +10.9 (2.1) | 580, 93.1%, 92.6% | 548, 93.4%, 92.9% | −0.7 (−0.6) |
| YES Over | `tr_sum` | +15.7 (2.0) | same | 551, 92.4%, 92.8% | +0.3 (0.2) |
| YES Over | `apl_gap` | +9.3 (1.4) | same | 551, 92.7%, 92.8% | −0.1 (0.0) |
| YES Over | `tr_gap` | +5.1 (1.6) | same | 555, 93.0%, 92.8% | 0.0 (0.0) |
| YES Over | `inter` | +7.4 (2.0) | same | 581, 93.3%, 92.8% | +2.9 (1.2) |

No feature lowers the Brier score and none changes the 90%+ selection by more than 1.2 points. A separate fact from the same table: NO Over legs stated at 93.8% after recalibration on early-December dates realised 90.6% afterwards. The early over-performance of NO Over against the mid did not persist.

**NCAAB line-relative rungs** (4,996 test legs per family, 30 test dates) [M]:

| Family | 90%+ baseline: legs, hit, stated | Brier change × 10⁴ (z): `apl_g`, `tr_sum`, `apl_gap`, `tr_gap`, `inter` | Largest slope in band |
|---|---|---|---|
| NO Over | 3,747, 95.6%, 94.8% | +0.1 (0.1), +1.0 (0.8), −0.4 (−0.5), +1.2 (1.0), +2.1 (1.8) | +0.4 pts per SD (z = 1.0) |
| YES Over | 4,612, 95.1%, 95.6% | +1.7 (1.6), +0.7 (0.6), +0.7 (1.9), +0.2 (0.6), +0.4 (0.6) | −0.3 (z = −0.7) |
| NO favourite | 3,747, 97.3%, 97.3% | +1.4 (0.8), −0.2 (−0.1), +2.6 (2.2), +1.4 (1.3), +0.2 (0.5) | −0.6 (z = −2.0) |
| NO underdog | 3,567, 98.4%, 97.2% | +2.0 (1.1), −1.3 (−0.7), −0.8 (−1.0), +4.2 (2.5), +2.9 (1.3) | +0.3 (z = 1.1) |

Against a baseline keyed on distance from the DraftKings close, every slope is inside ±0.6 points of hit rate per SD. With `apl_g` added, the NO-favourite 90%+ set grows from 3,747 to 4,381 legs and its hit rate falls from 97.3% to 96.1%.

**NBA line-relative rungs** (147 test games, Nov 16–Dec 25; 588 legs per family) [M]:

| Family | 90%+ rungs: legs, hit, stated | Slope, pts per SD (game-clustered z): `tr_g`, `apl_g`, `tr_gap`, `apl_gap` |
|---|---|---|
| NO Over | 441, 96.8%, 95.0% | +1.7 (1.2), −0.5 (−0.5), +0.3 (0.2), +2.2 (2.3) |
| YES Over | 441, 96.6%, 95.1% | −1.3 (−0.8), +0.9 (0.5), −1.0 (−0.5), −0.2 (−0.1) |
| NO favourite | 441, 96.1%, 94.6% | −0.5 (−0.4), +2.4 (1.5), −1.2 (−0.8), −0.6 (−0.4) |
| NO underdog | 448, 96.2%, 96.3% | −1.1 (−0.7), −0.1 (−0.1), +0.1 (0.1), +1.3 (0.9) |

One of 16 reaches |z| ≥ 2 (NO Over × `apl_gap`). Its 90%+ buckets are 97.6%, 91.9%, 99.2% from low to high gap: not monotone, so it is read as noise.

### 7.6 NCAAB player floors and ceilings, logistic refit [M]

Baseline calibration over all 6,810 out-of-fold legs (2,434 for rebounds): points floor hit 91.0% stated 91.1%, Brier 0.0807; points ceiling 92.6% / 91.4%, 0.0681; minutes floor 91.8% / 91.9%, 0.0749; rebounds floor 90.6% / 90.5%, 0.0857.

| Family | Feature | Brier change × 10⁴ (z) | 90%+ baseline: legs, hit, stated | 90%+ with feature | 95%+ baseline → with feature: legs, hit |
|---|---|---|---|---|---|
| Points floor (0.4 × mean) | `tr_exp` | +0.2 (0.2) | 3,503, 92.9%, 92.0% | 3,252, 92.7%, 92.5% | 60, 91.7% → 226, 93.4% |
| Points floor | `apl_exp` | +1.4 (1.5) | same | 3,250, 92.8%, 92.5% | 60, 91.7% → 199, 93.5% |
| Points floor | `inter` | +0.2 (0.2) | same | 3,453, 92.8%, 92.1% | 60, 91.7% → 77, 92.2% |
| Points ceiling (mean + 1.5 SD) | `tr_exp` | +0.1 (1.3) | 4,852, 92.8%, 94.3% | 4,848, 92.8%, 94.3% | 1,777, 95.0% → 1,784, 95.0% |
| Points ceiling | `apl_exp` | +0.1 (0.7) | same | 4,849, 92.8%, 94.3% | 1,777 → 1,756, 95.0% |
| Minutes floor (mean − 8) | `tr_exp` | +0.5 (1.7) | 3,782, 93.1%, 92.3% | 3,736, 93.1%, 92.3% | 41, 97.6% → 50, 94.0% |
| Minutes floor | `apl_exp` | +0.5 (1.2) | same | 3,791, 92.9%, 92.3% | 41 → 57, 93.0% |
| Rebounds floor (0.5 × mean) | `tr_exp` | +1.2 (0.7) | 929, 91.2%, 91.4% | 872, 90.5%, 91.5% | none |
| Rebounds floor | `apl_exp` | +0.2 (0.2) | same | 893, 91.3%, 91.5% | none |

All 12 Brier changes are positive. The largest z inside the 90%+ band is 1.9 (`tr_exp` on the minutes floor, +0.9 points per SD). The points-floor slope on `tr_exp` is 0.0. The features again manufacture "95%" legs that hit 93%. CLA-069's conclusion stands under a logistic link.

### 7.7 Dabble 16-leg [M]

295 graded NBA legs, 21 dates (Oct 28–Dec 25), hit 59.3%. Less: 220 legs, 57.3%. More: 75 legs, 65.3%.

| Feature | More, by third: legs, hit | Less, by third: legs, hit | Signed slope vs slip probability, pts per SD (z), 274 legs |
|---|---|---|---|
| `tr_g` | 36, 69.4% / 23, 69.6% / 16, 50.0% | 62, 61.3% / 75, 56.0% / 83, 55.4% | −1.5 (−0.5) |
| `apl_g` | 16, 62.5% / 29, 75.9% / 30, 56.7% | 76, 53.9% / 72, 55.6% / 72, 62.5% | −1.7 (−0.5) |
| `tr_exp` | 26, 61.5% / 31, 64.5% / 18, 72.2% | 70, 55.7% / 69, 55.1% / 81, 60.5% | −3.1 (−1.1) |
| `apl_exp` | 21, 76.2% / 28, 64.3% / 26, 57.7% | 74, 62.2% / 73, 52.1% / 73, 57.5% | +0.7 (0.3) |

Nothing here supports changing which 16 legs go on a slip. The sample cannot detect an effect smaller than about 6 points per SD. Slips stay at exactly 16 legs either way.

## 8. The two leads, and why neither is promotable

### 8.1 NCAAB NO Over in low-transition games

Real Kalshi NO Over legs with mid ≥ 0.90 and a narrow quote: 942 legs, 466 games, hit 92.9%, mean mid 93.1% [M].

| `tr_sum` third | Legs | Games | Hit | Mean mid | Dec 3–12: legs, hit | Dec 13–23: legs, hit |
|---|---|---|---|---|---|---|
| Low | 314 | 146 | 89.8% | 93.2% | 207, 92.8% | 107, 84.1% |
| Middle | 313 | 143 | 93.3% | 93.4% | 199, 93.0% | 114, 93.9% |
| High | 315 | 177 | 95.6% | 92.7% | 197, 95.4% | 118, 95.8% |

Slope +3.3 points per SD, z = 2.1 clustered by game, 2.0 by date. Same sign in both halves. The direction is the reverse of the intuitive one: slow, low-transition games bust NO Over rungs more often than their price says.

| Stress test | Result |
|---|---|
| Closing total alone, same legs | +3.0 points per SD, z = 1.8. Low-total third (mean 133.5): 294 legs hit 90.8% against a 94.6% mid |
| `tr_sum` after removing closing total, rung distance and absolute spread | +2.4 points per SD, z = 1.6 |
| One leg per game (the 90¢+ rung nearest the money), 466 legs | +1.4 points per SD, z = 1.1; thirds hit 91.6%, 91.0%, 93.6% at a 91.4% mid |
| Walk-forward veto: cut at the lowest third of earlier dates, 12 test dates | Kept 402 legs 94.3% (mid 92.9); vetoed 222 legs 88.3% (mid 93.0). Kept beat vetoed on 7 dates, lost on 5 |
| Same feature against the distance baseline, 3,747 NO Over legs at 90%+ | +0.2 points per SD, z = 0.6 |
| Our placed NO Over legs at ask ≥ 0.90, 43 unique legs | Low third 13/14; rest 24/29. Opposite sign |
| Placed YES Over legs, 179 unique | Thirds hit 84.7%, 83.3%, 66.7% against asks of 82–85; slope −6.9 points per SD, z = −1.5 |

Reading: about a quarter of the raw effect is the level of the closing total (3.3 falls to 2.4), most of the rest comes from several rungs in the same few games, the date record is 7 to 5, and the placed NO Over legs point the other way. Against the DraftKings-distance baseline there is no effect, so whatever exists is a feature of Kalshi's price on those dates, not of how totals are distributed. `apl_gap` behaves the same way (raw z = 2.1, unchanged by controls, null against the distance baseline).

**Overlap with CLA-162.** That brief logged a shadow flag for high expected steal rate on YES Over legs, and steals start transition possessions [V]. On placed YES Over legs the two features see the same misses: the high-`tr_sum` third hit 66.7% against 84% in the other two. On the 1,036 tracked YES Over legs at 90¢+ they part ways: the high-`tr_sum` third hit 95.1% against a 93.0% mid [M]. So transition frequency is not what carries that flag, and the placed-leg pattern counts once, not twice. The forward test of CLA-162's flag should carry `tr_sum` as a column. No third flag is needed.

### 8.2 NBA points legs against opponents who allow transition

Signed test on all 3,185 narrow points legs: `(hit − mid)` with the sign flipped for NO legs, regressed on standardised `opp_trd`, date-clustered [M].

| Sample | Legs | Points per SD | z |
|---|---|---|---|
| All points legs | 3,185 | +1.4 | 2.4 |
| Before Dec 12 | 991 | +1.6 | 1.4 |
| Dec 12 onward | 2,194 | +1.3 | 1.9 |
| Mid ≥ 0.90 only | 663 | +1.3 | 1.3 |
| Placebo: rebounds, assists, threes | 3,404; 2,376; 3,189 | −0.7; +0.5; +0.1 | −0.8; 0.9; 0.2 |

Mechanism is plausible: a defence that gives up early offence gives up points. It holds in both halves and is absent in three placebo markets. But it is the only one of 28 signed tests above |z| = 2 where 1.4 are expected, it sits below the Bonferroni cut of 3.1, and it does not lower the walk-forward Brier score on either side (points YES −1.9 × 10⁻⁴ at z = −0.4; points NO +0.8 × 10⁻⁴). On protected points legs the sign is negative (§7.3).

## 9. Verdict by use

| Use | Verdict | Evidence |
|---|---|---|
| 90%+ legs, any market | **Reject** | 114 Brier tests, none better by 2 SE; 90%+ selections slightly worse |
| Protected star floors (`*PROT` YES) | **Reject** | z = 1.1 after game clustering; wrong sign on points; NCAAB points-floor slope 0.0 |
| NO ceilings and right-tail breakouts | **Reject** | 2,284 legs, largest z 1.5; the three player transition-share features raise Brier by 2 SE in 8 of their 24 cells and lower it by 1 SE in none |
| Tail-total and alt-spread boosters | **Reject**, shadow one flag | Null against the distance baseline in both sports; the Kalshi-only lead fails four of the seven checks in §8.1 |
| Dabble 16-leg | **Reject** | 295 legs, all slopes inside one SE |
| Pre-bet and post-mortem audit | **Log only** | Shadow fields in §10; no pass or fail decision reads them |
| Measurement (`apl_o`, `apl_d`, `tr_o`, `tr_d`) | **Keep** | Valid and reliable; the only as-of possession-length source on disk for either sport |

## 10. Shadow output

### 10.1 Files

Append-only JSON lines under `research/freebuff_runs/cla163/shadow/`. Nothing reads them for a decision. Dollars at risk: $0.

`possession_state_YYYYMMDD.jsonl`, one row per game side:

```json
{
  "schema": "possession_shadow/1",
  "built_at_utc": "2026-12-03T17:00:00Z",
  "sport": "nba",
  "game_id": "401910089",
  "slate_date": "2026-12-03",
  "team": "POR", "opp": "UTAH",
  "n_prior_games": 15, "n_prior_games_opp": 16,
  "league": {"tr": 0.1536, "apl": 14.46, "ptr": 0.1721},
  "team_rates": {"tr_o": 0.144, "tr_d": 0.160, "apl_o": 14.24, "apl_d": 14.52},
  "opp_rates": {"tr_o": 0.149, "tr_d": 0.172, "apl_o": 14.40, "apl_d": 14.05},
  "matchup": {"tr_exp": 0.161, "apl_exp": 13.83, "tr_g": 0.286, "apl_g": 14.30, "tr_gap": 0.005, "apl_gap": 0.16},
  "rank": {"opp_trd_rank_of_30": 4, "tr_sum_pct_trailing": null},
  "market": {"total": 229.5, "spread": -3.5, "line_ts_utc": "2026-12-03T16:55:00Z"},
  "flags": {"nba_pts_opp_transition_hi": true, "nba_pts_opp_transition_lo": false, "ncaab_no_over_low_transition": null, "thin_history": false},
  "leak_guard": {"max_input_slate_date": "2026-12-02", "strictly_before_slate": true, "summaries_seen": 180}
}
```

Real as-of values for Portland against Utah on 2026-12-03 [M]: `league`, the prior-game counts, `team_rates.tr_o`, `team_rates.apl_o`, `opp_rates.tr_d`, `opp_rates.apl_d`, and `tr_exp`, `apl_exp`, `tr_g`, `apl_g`. Illustrative: the other four rates, the two gaps, the rank, the market block, timestamps and `summaries_seen`.

`possession_legs_YYYYMMDD.jsonl`, one row per candidate leg:

| Field | Meaning |
|---|---|
| `leg_key` | Kalshi ticker plus side, or Dabble leg id |
| `engine` | `kalshi_protected`, `kalshi_booster` or `dabble16` |
| `market`, `side`, `rung` | as quoted |
| `ask`, `bid`, `mid`, `width_ok` | last pre-game quote; `width_ok` = ask − bid under 5¢ |
| `p_prod` | production probability at build time, copied, never altered |
| `z` | `{opp_trd, tr_exp, apl_g, ptr_x}` or `{tr_sum, apl_g, apl_gap}`, standardised on the trailing 30 slate dates |
| `flags` | copied from the side row |
| `protected` | true for every Kalshi YES player prop; the logger asserts the ticker contains `PROT` |
| `result`, `actual`, `graded_at_utc` | filled by the grader |

### 10.2 Flag rules, frozen on 2026-12-27

| Flag | Rule | Applies to |
|---|---|---|
| `nba_pts_opp_transition_hi` | opponent's as-of `tr_d` ranks 1–10 of 30 (most transition allowed) | NBA points legs |
| `nba_pts_opp_transition_lo` | opponent's as-of `tr_d` ranks 21–30 | NBA points legs |
| `ncaab_no_over_low_transition` | game `tr_sum` below the 33rd percentile of all lined D1 games on earlier dates this season | NCAAB NO Over legs with mid ≥ 0.90 |
| `thin_history` | either team under 5 prior games (NBA) or 6 (NCAAB) | all; flagged rows are excluded from scoring |

Thresholds are ranks and trailing percentiles, so they need no refit. They must not be re-tuned before §11 is scored.

### 10.3 Prototype

`research/claude_architect/reports/CLA-163_scripts/cla163_possession_shadow.py` holds the reconstruction, the as-of rates, the matchup terms and the two flags. It was written in this session and never executed (Python is refused in this runner). Before first use, run it on the 344 summaries and compare with the golden values below.

```
for each final game g with slate_date < D:           # strictly earlier
    ev  = classify(plays)                            # S F T O D d, §3.1
    pos = runs(ev)                                   # same team, same period
    for p in pos: start_type, first_action, length, points
    team[g.team] += {n, sec, timed, tr8, opp_n, opp_sec, opp_timed, opp_tr8}
    player[a]    += {pts, tr_pts, fga, tr_fga}
L = league rates over the same games
rate = sh(num, den, k, L)                            # k = 300 poss (NBA), 150 (NCAAB)
side row = rates(S), rates(O), matchup(S, O), flags
assert max(input slate_date) < D
```

Golden values for the port: 344 games; mean possessions 99.14; transition share 15.87% at 8 s; mean possession length 14.46 s; points equal final score in every team-game; game 401909088 gives Boston 99 possessions and 13 transition, Detroit 98 and 12.

### 10.4 Where it would hook, when someone decides to build it

A step after the nightly NBA and NCAAB summary pulls, default off, wrapped so a failure is logged and never fails the collector. It writes only under `research/freebuff_runs/cla163/shadow/`. No gate, rung, stake or `engine/` file reads the output. This report proposes no production diff.

## 11. Promotion and rejection criteria, fixed in advance

Scoring uses only legs graded after 2026-12-26.

**`nba_pts_opp_transition` (points legs).** Promote to an advisory input for points legs only if all hold:

| # | Criterion |
|---|---|
| A1 | 3,000+ new graded narrow-quote points legs on 30+ new slate dates |
| A2 | Signed slope ≥ +1.0 points per SD with game-clustered z ≥ 3.1 (Bonferroni over this report's 28 signed tests) |
| A3 | Same sign with z ≥ 2 inside the mid ≥ 0.90 band |
| A4 | Walk-forward Brier change ≤ −0.0005 on points YES and not worse on points NO |
| A5 | Rebounds, assists and threes stay inside |z| < 2 |
| A6 | Protected points legs: flagged-high legs hit at least their ask on 150+ legs |

**`ncaab_no_over_low_transition` (NO Over boosters).** Promote to a booster veto only if all hold:

| # | Criterion |
|---|---|
| B1 | 1,000+ new games with a NO Over leg at mid ≥ 0.90, on 30+ new dates |
| B2 | Kept-minus-vetoed hit rate ≥ +2.0 points at equal mean mid (within 0.5¢), game-clustered z ≥ 3 |
| B3 | One-leg-per-game slope z ≥ 2 |
| B4 | Effect keeps at least half its size with closing total, rung distance and absolute spread as continuous controls |
| B5 | Same sign on placed legs (100+ unique placed NO Over legs at ask ≥ 0.90) |
| B6 | Kept legs beat vetoed legs on at least 65% of test dates |

**Reject and stop logging** if, at the sample sizes in A1 or B1: the slope's sign flips; or |z| < 1.5; or the placebo markets (A5) light up; or the closing-total control (B4) removes more than half the effect.

Status today: A2 at z = 2.4, A3 at 1.3, A4 failed, A6 failed. B2 at z ≈ 2.1 on 466 games, B3 at 1.1, B4 at 1.6, B5 reversed, B6 at 58%.

Everything else tested here is rejected now and is not logged for scoring: `tr_exp`, `apl_exp`, `tr_g`, `apl_g` as leg inputs, `ptr`, `ptr_x`, `tfs`, `tr_gap`, `inter`, and `apl_gap` (logged as a field only, for the B4 control check).

## 12. What this means for building tickets

- **Leg hit probability.** No leg's probability changes. The fresh Kalshi mid on a narrow quote remains the calibrated number for NBA props at 90¢+ (NO legs 93.8% against 93.4%; six of eight cells within 1.1 points), and distance from the close remains the number for NCAAB tails.
- **Combo multiplier.** A veto does not change the price of the legs that remain, so any real gain would pass straight through to expected return. On the 12 walk-forward dates the kept NO Over set hit 94.3% against 92.1% for all legs at the same mean mid [M]. If that held, a $1.00 ticket containing one such leg would return 2.4% more in expectation (0.943 / 0.921) [C]. §8.1 gives the reasons not to count on it.
- **Protected Picks.** Stays enabled on every Kalshi parlay, and `*PROT` stays mandatory on every YES player prop. The logger asserts it; no flag routes a leg to a standard contract.
- **Capped ceiling rungs.** Switch to a different player. No possession feature identifies a tighter rung that is safe (§7.4).
- **Dabble.** Exactly 16 legs. A flagged leg is never a reason to shorten a slip.
- **Pre-bet audit.** Record the two flags and the three z-values on each candidate leg. They are context for a reviewer, not a pass or fail.
- **Post-mortem.** When a points leg or a NO Over booster misses, the flag value is one more column in the autopsy. With the base rates above, a single flagged miss carries no information.
- **Stakes.** $0 change.

## 13. Limits

1. One season, one month of real legs. NBA real legs span 17 dates; NCAAB Kalshi legs 19; protected legs 4. Date-clustered errors with 13 to 15 test clusters are themselves noisy.
2. The NBA possession table covers 344 of about 457 games played. As-of rates are shrunk but still miss a quarter of each team's history.
3. Transition is inferred from clock times at whole-second resolution (tenths in the last minute). A charted source would label some possessions differently. Full-sample reliability of 0.75 on team transition share (split-half 0.60) caps how much a perfect label could add: a standardised slope could grow by at most 1/√0.75 = 1.15 times [C].
4. Technical free throws split a possession in two; team rebounds are treated as dead-ball starts. Both are small.
5. Player transition share has split-half reliability 0.40. A null on `ptr` partly reflects noise in the measure.
6. Player legs condition on the player appearing. Scratches are outside the test.
7. The feature model is one feature at a time on top of the price. Interactions between features were not searched, by choice: 114 tests already produced zero wins.
8. The NCAAB player legs use synthetic rungs, so §7.6 measures hit rate and calibration, not edge against a prop price.
9. `legs_all.jsonl` grades cash-outs as wins at ticket level [V]; only leg-level results were used here. Twenty placed legs carry a live-state flag and were kept.
10. Two background fits and the harness were run one after another; nothing was tuned between runs. Fold cuts, shrinkage constants and the 8-second rule were fixed before any leg result was read.

## Appendix: files and reproduction

All under `research/claude_architect/reports/CLA-163_scripts/`.

| File | Rows | What it is |
|---|---|---|
| `nba_poss.jsonl` | 344 | Per game: per-team possession aggregates, per-player transition attempts and points, box fields |
| `nba_tg.jsonl` | 688 | Team-game table with slate date, own and opponent counts, official fast-break points |
| `nba_pg.jsonl` | 7,221 | Player-game table: FGA, points, transition FGA, transition points |
| `nba_gf163.jsonl` | 266 | Game rows with as-of game features, per-side rates, realised values, closing total and residual |
| `nba_legs163.jsonl` | 13,174 | Real NBA legs (plain and protected) joined to as-of features |
| `nba_wf163.jsonl` | 72 | Harness output for NBA real legs |
| `ncaab_kal163.jsonl` | 6,122 | Real NCAAB Kalshi total legs joined to game features |
| `ncaab_kal_wf163.jsonl` | 10 | Harness output for those legs |
| `ncaab_wf163_rows.jsonl`, `ncaab_wf163_res.jsonl` | 25,936; 20 | Line-relative NCAAB tail legs with features; harness output |
| `ncaab_pl163_rows.jsonl`, `ncaab_pl163_res.jsonl` | 22,864; 12 | NCAAB player legs with the walk-forward logistic baseline; harness output |
| `q01_nba_possessions.jq`, `q02_wf_harness.jq` | — | The two core programs |
| `cla163_possession_shadow.py` | — | Prototype logger, never executed |
| `README.md` | — | Field guide and the order the files were made in |

`jq -f` is refused in this runner, so each program was pasted inline as one line. The `.jq` files hold the same text. The tables in §7.3, §7.4, §7.7 and §8 came from one-off `jq -s` passes over the joined files; their definitions are in the section text and in the README.
