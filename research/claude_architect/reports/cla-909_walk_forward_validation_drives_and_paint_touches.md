# CLA-909 — Walk-forward validation: drives and paint touches (pass 4)

Claude Architect, Worker 7. Written December 30, 2026 (PT). Research only: nothing here changes a gate, a probability, a stake or an order. No bet was placed and $0 was staked.

## 1. Verdict

**REJECT for promotion, with more confidence than before.** This pass adds a full extra season of data (1,237 games of 2025-26 that no earlier drives report used) and a season-forward test in which everything fitted on 2025-26 is applied unchanged to 2026-27. Drive and paint features still do not improve hit rate or calibration for any leg class.

| Use | New test in this pass | Result | Verdict |
|---|---|---|---|
| 90%+ Protected YES floors (points, assists) | 9,826 out-of-sample floor rows in 2025-26; 1,928 season-forward rows in 2026-27 | The player's own drive features make the Brier score worse in 4 of 5 points-floor cells at t ≥ +2. No cell improves at t ≤ −2 once opponent strength is in the base | Reject |
| NO ceilings (points, assists) | 11,221 out-of-sample rows in 2025-26; 2,133 season-forward rows | Same inside 2025-26: 5 own-feature cells worsen at t ≥ +2 and none improve once opponent strength is in the base. Season-forward, one joint points-ceiling cell reaches t −2.0, short of the −3.0 bar and absent in 2025-26 | Reject |
| Right-tail breakouts | Mirror of the NO-ceiling rows (YES on the same rung) | Same Brier differences by construction; no stable bucket gap | Reject |
| Tail-total boosters | 1,107 games of 2025-26 against a box baseline; 220 games of 2026-27 against the closing total | A 2025-26 slope of t 4.1 turns out to be a baseline artefact. Against the closing line the slope has the opposite sign (t −1.1 to −1.5) | Reject |
| Dabble 16-leg accuracy | 90%+ band with and without the features | Band hit rate 90.3% either way; 16-leg all-hit chance 19.6% against 19.8% | No change |
| Combo multiplier efficiency | Follows from the rows above | No leg is re-priced, so no multiplier changes | No change |
| Pre-bet and post-mortem audit | Real Kalshi 85%+ legs, Dec 3–25, joined to the new features | 3 of 42 slopes reach \|t\| ≥ 2 (about 2 expected by chance); none holds in a forward split or in 2025-26 | Two log-only watch flags (§9) |

Four findings carry the verdict.

1. **The one feature that looked useful was opponent strength in disguise.** Opponent paint attempts allowed improved points floors, points ceilings and assist ceilings in the first run (t −1.0 to −2.6, same sign in every fold). After adding opponent points allowed and opponent shot volume allowed to the base model, its effect is zero in all four classes (t −0.01, +0.74, +0.70, −0.16). That control alone improved the base Brier by 0.0002 to 0.0005. For points floors its 0.0005 is more than all eight drive and paint terms together managed (0.0004).
2. **The player's own drive features add noise.** With 5,560 out-of-sample points-floor rows, drives per game, drive share, drive diet and free-throw trips each make the floor model worse at t +2.1 to +3.4. They are persistent traits (year-over-year r = 0.85 to 0.94), so the player's own scoring history already contains them.
3. **The twin's level is not stable across seasons.** Drives per team-game fell from 19.4 (November 2025) to 17.8 (November 2026), and the same players' drive share of shots fell from 22.2% to 20.3%. Any fixed threshold carried over from last season would mislabel most 2026-27 games. Flags must be standardised inside the current season.
4. **The tail-total "effect" was the baseline's fault.** A simple team-average baseline is under-dispersed, and the paint index correlates with it, so the index appears to predict totals. The closing line already moves with the index (+0.97 points per SD, t 3.2), and against the line nothing is left.

## 2. What this pass adds

Six earlier reports cover this topic: CLA-143 (walk-forward), CLA-233 (prototype), CLA-328 (leg rules), CLA-422 (post-mortem), CLA-514 (cross-sport) and CLA-607 (live and sharp markets). All of them used the 344 games of 2026-27 on disk and Kalshi legs from December 3–26. They ran about 180 looks and found nothing that held.

| | Earlier passes | This pass |
|---|---|---|
| Games | 344 (2026-27) | 1,581: 1,237 of 2025-26 plus the same 344 |
| Walk-forward | Folds inside December 2026 | Four monthly folds inside 2025-26, then a season-forward test with nothing refitted |
| Out-of-sample leg rows | 8,883 floor rows, 21,017 ladder rows (model-relative) | 21,047 in 2025-26 and 4,061 season-forward (rung-relative) |
| Opponent control | Matchup features tested directly | Opponent points and shot volume in the base, so the paint feature is tested net of opponent strength |
| Real legs | Fitted and tested in the same three weeks | Direction must agree with an independent season before a result counts |
| Tail totals | 2,352 line-relative legs in 2026-27 | 1,107 more games, plus a check of what the closing line already knows |
| Twin stability | Not tested | Monthly levels and year-over-year persistence |

## 3. Scope and standing rules

- Topic: catalog item NBA-06 (`research/discovery/niche_micro_stats_catalog.md:60`). NBA only. CLA-514 already tested the analogues in NHL, NFL, NCAAB and NCAAF and found them null; MLB has no drive concept. Nothing outside the six core sports was read.
- Protected Picks stay on for every Kalshi parlay, and `*PROT` stays mandatory on every YES player prop. Dabble slips stay at exactly 16 legs. When a safer ceiling rung is capped, switch player; do not tighten the rung. Nothing below suggests otherwise.
- Hit probability and calibration come first. Quote EV ranks nothing in this report.
- Holdout: no result for a game on or after December 27, 2026 was read. Two 2026-27 summary files on disk are dated December 28 (UTC). The extract drops any file whose header date is at or after `2026-12-27T08:00Z` before it reads plays or scores.
- Tools: `python3` was refused in this runner, so every number comes from inline `jq` programs. The prototype Python in the scripts folder was never executed. No SQLite database was opened. No heavy compute was needed (each pass took under two minutes locally), so nothing was sent to Runpod or Agent37.

## 4. Data and twin

### 4.1 Sources

| Source | Content | Use |
|---|---|---|
| `data/nba_factors/summary_slim/*.json` | 1,237 games, October 21, 2025 to April 13, 2026. Play type, play text, running score, team and athlete ids. No shot coordinates, no box score, no betting line | New season |
| `data/raw/nba_v2/summary/*.json` | 344 games, October 20 to December 25, 2026 (ET). Full ESPN summaries with box score and closing total | Season-forward test |
| `CLA-607_scripts/j607b.jsonl` | 9,466 graded Kalshi NBA points, assists and threes legs, December 3–25, with last pre-tip mid and width | Real-leg check |

True NBA tracking (drives, touches, paint touches) is still not on disk, so this remains a proxy test.

### 4.2 Twin rules

The 2025-26 files have no coordinates, so I used rules that read only the play type and text. They run identically on both seasons.

| Count | Definition |
|---|---|
| Drive attempt (`drv`) | A field-goal attempt whose play type contains "Driving" |
| Paint attempt (`pnt`) | A two-pointer whose text distance is 8 ft or less |
| Free-throw trip (`trip`) | A "Free Throw - 1 of N" play |
| Points | Change in the running score on the play, credited to the first athlete |
| Assist | Second athlete on a made shot whose text contains "assists" |

### 4.3 Extract check

| Check | 2025-26 | 2026-27 |
|---|---:|---:|
| Team-games where summed player points equal the final score | 2,305 of 2,474 (93.2%) | 634 of 688 (92.2%) |
| Player-games where points equal the box | no box on disk | 7,476 of 7,578 (98.7%) |
| Rebounds equal the box | | 99.2% |
| Assists equal the box | | 99.5% |
| Field-goal attempts equal the box | | 95.4% |

The score-change rule matches the box on 98.7% of player-games, against 89.6% for the text rule used in CLA-033.

### 4.4 The trait persists, and its level drifts

| Measure | Year over year (209 players) | Split half inside 2025-26 (296 players) |
|---|---:|---:|
| Drives per game | r = 0.86 | 0.96 |
| Drive share of own shots | 0.85 | 0.94 |
| Paint share of own shots | 0.94 | 0.98 |
| Free-throw trips per game | 0.86 | — |

A trait this stable is known from the player's history well before any game. That is why it has nothing new to tell a model that already uses the player's recent scoring.

| Per team-game | Nov 2025 | Dec 2025 | Nov 2026 | Dec 2026 |
|---|---:|---:|---:|---:|
| Drive attempts | 19.4 | 20.2 | 17.8 | 18.4 |
| Paint attempts | 36.0 | 35.9 | 33.1 | 33.4 |
| Field-goal attempts | 89.7 | 90.3 | 88.2 | 87.4 |

Drives are down 8 to 9% and paint attempts 7 to 8% while total shots are down 2 to 3%. I cannot tell from these files whether play changed or the scorers' labels did. Either way, a cut fixed on 2025-26 levels puts 155 of 220 games of 2026-27 in the bottom third (§7).

## 5. Design

### 5.1 Leg classes

For each player-game with at least 20 earlier games that season, the rungs come from the last 20 games.

| Class | Rung | Outcome | Rows must have |
|---|---|---|---|
| PF, points floor | Third-lowest points total of the last 20 (cleared in at least 18 of 20) | Points at or above the rung | Mean ≥ 10, rung ≥ 5 |
| PC, points NO ceiling | Third-highest of the last 20, plus 1 | Points below the rung | Mean ≥ 10 |
| AF, assists floor | Third-lowest assists of the last 20 | Assists at or above | Mean ≥ 3, rung ≥ 1 |
| AC, assists NO ceiling | Third-highest, plus 1 | Assists below | Mean ≥ 3 |

These are 90%+ legs in sample and 85 to 90% legs out of sample, which is the band this desk trades. A second variant uses a 12-game window (rung cleared in 11 of 12). It exists because only 326 rows of 2026-27 have 20 earlier games on disk; the 12-game window gives 2,408.

The right-tail breakout leg is YES on the PC or AC rung. Its Brier difference equals the NO side's, so it is not tabulated separately.

### 5.2 Models

- **Base M0:** logistic on the cushion (window mean minus rung, in window SDs), the player's season-to-date hit rate on that rung, and games played.
- **Base M1:** M0 plus opponent points allowed per game and opponent field-goal attempts allowed per game, both from the opponent's earlier games only. I added M1 after M0 showed an opponent-paint loading. It is a control, not a pre-registered test.
- **Features**, each added alone as an offset term on top of the base, standardised with the training fold's mean and SD:

| Name | Definition (earlier games of the same season only) |
|---|---|
| `d20` | Drive attempts per game over the window |
| `dsh` | Player's drives divided by his team's drives over the window |
| `ddiet` | Drives divided by own field-goal attempts |
| `pdiet` | Paint attempts divided by own field-goal attempts |
| `trip` | Free-throw trips per game |
| `od` | Opponent's drive attempts allowed per game (at least 8 earlier games) |
| `opn` | Opponent's paint attempts allowed per game |
| `JOINT` | All seven plus `ddiet × od` |

### 5.3 Folds and scoring

- Inside 2025-26: test months January, February, March and April 2026, each trained on every earlier row. Out-of-sample rows: 96 game dates.
- Season-forward: train on all of 2025-26, score 2026-27 with nothing refitted.
- Score: ΔBrier = Brier(base + feature) − Brier(base). Negative is better. Standard errors are clustered by game date. The standing promotion bar is t ≥ 3.0 in the helpful direction, so a cell needs ΔBrier t ≤ −3.0 and the same sign in the season-forward test.

## 6. Results by leg class

### 6.1 Inside 2025-26, base M0 (20-game window)

ΔBrier is in units of 0.00001. Bold marks |t| ≥ 2.

| Class | Rows | Hit | Base mean | Base Brier | `d20` | `dsh` | `ddiet` | `pdiet` | `trip` | `od` | `opn` | `JOINT` |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| PF | 5,560 | 85.9% | 86.9% | 0.1203 | **+11 (t +3.5)** | **+10 (+3.1)** | **+7 (+2.3)** | −2 (−0.9) | **+9 (+2.8)** | +2 (+0.6) | −21 (−1.0) | −44 (−1.9) |
| PC | 6,779 | 87.9% | 87.4% | 0.1049 | −2 (−0.3) | −1 (−0.2) | **+16 (+3.1)** | +6 (+1.9) | −6 (−1.2) | −1 (−0.6) | **−19 (−2.6)** | −30 (−1.7) |
| AF | 4,266 | 89.7% | 90.0% | 0.0920 | +4 (+1.4) | +2 (+1.6) | −1 (−0.4) | 0 (0.0) | +1 (+0.5) | +5 (+1.8) | −18 (−1.8) | −4 (−0.2) |
| AC | 4,442 | 89.6% | 89.3% | 0.0913 | **+23 (+2.7)** | **+19 (+2.2)** | **+43 (+3.5)** | **+34 (+3.1)** | +11 (+1.9) | +3 (+0.4) | −20 (−1.3) | +37 (+1.5) |

Of 32 cells, 1 improves at t ≤ −2 and 9 worsen at t ≥ +2. The only helpful column is `opn`, and its coefficient has the same sign in all five folds of PF (+0.14 to +0.22 per SD) and PC (−0.06 to −0.12). That consistency is what made it worth a control.

### 6.2 Inside 2025-26, base M1 (opponent strength in the base)

| Class | Base Brier (M0 → M1) | `d20` | `dsh` | `ddiet` | `pdiet` | `trip` | `od` | `opn` | `JOINT` |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| PF | 0.1203 → 0.1198 | **+12 (+3.4)** | **+9 (+2.9)** | **+7 (+2.1)** | −3 (−1.0) | **+8 (+2.7)** | +1 (+0.6) | 0 (0.0) | −14 (−1.0) |
| PC | 0.1049 → 0.1045 | −3 (−0.5) | −3 (−0.4) | **+14 (+2.9)** | **+7 (+2.1)** | −7 (−1.3) | 0 (+0.1) | +1 (+0.7) | −6 (−0.4) |
| AF | 0.0920 → 0.0916 | +3 (+1.3) | +2 (+1.7) | −2 (−0.6) | 0 (−0.1) | 0 (+0.2) | +4 (+0.7) | +2 (+0.7) | **+22 (+2.2)** |
| AC | 0.0913 → 0.0911 | **+18 (+2.1)** | +16 (+1.7) | **+32 (+2.7)** | **+33 (+3.0)** | +10 (+1.6) | +6 (+1.1) | −1 (−0.2) | **+54 (+3.3)** |

Of 32 cells, 0 improve and 11 worsen. The `opn` column is now zero in every class. In the PF base, opponent points allowed carries a coefficient of +0.19 to +0.24 per 5 points in every fold, and the `opn` coefficient falls from 0.14–0.22 to 0.04–0.11. Opponent paint permissiveness was a stand-in for a weak defence, which the production model and the market both already use.

### 6.3 Season-forward: 2025-26 fit applied to 2026-27 (12-game window, base M0)

Test rows are November 12 to December 25, 2026 (ET), 27 to 28 game dates.

| Class | Rows | Hit | Base mean | Base Brier | `d20` | `dsh` | `ddiet` | `pdiet` | `trip` | `od` | `opn` | `JOINT` |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| PF | 1,142 | 84.5% | 83.0% | 0.1311 | −18 (−1.6) | −5 (−1.1) | **+7 (+2.2)** | +2 (+1.1) | −9 (−0.7) | +14 (+0.9) | +63 (+1.1) | +2 (0.0) |
| PC | 1,314 | 85.7% | 88.4% | 0.1210 | −11 (−1.2) | −6 (−0.6) | 0 (+0.2) | −2 (−1.8) | −6 (−0.4) | +1 (+0.6) | +25 (+1.0) | −45 (−1.2) |
| AF | 786 | 89.4% | 88.5% | 0.0923 | −12 (−1.1) | −18 (−0.9) | −1 (−0.2) | −2 (−0.6) | −1 (−0.3) | 0 (−0.1) | −13 (−0.4) | −32 (−0.6) |
| AC | 819 | 89.4% | 89.8% | 0.0945 | +13 (+2.0) | **+17 (+2.8)** | +2 (+0.3) | +11 (+1.7) | **+7 (+2.6)** | −1 (−1.4) | **−66 (−2.4)** | −42 (−0.8) |

No cell reaches t ≤ −3.0. The `opn` column flips sign for PF and PC (it now hurts), and helps only AC.

The same 12-game design with the M1 base, for the two columns that mattered:

| Class | 2025-26 `opn` | 2025-26 `JOINT` | 2026-27 `opn` | 2026-27 `JOINT` |
|---|---:|---:|---:|---:|
| PF | −6 (−0.8) | −15 (−0.9) | +50 (+1.9) | −8 (−0.1) |
| PC | +1 (+0.7) | +1 (+0.1) | +1 (+1.9) | −61 (−2.0) |
| AF | +2 (+0.4) | +6 (+0.4) | −14 (−1.3) | −30 (−0.6) |
| AC | 0 (−0.1) | +8 (+0.6) | +4 (+1.0) | +40 (+2.1) |

Inside 2025-26, the M0 results for PF `JOINT` (−54, t −2.2) and AC `opn` (−14, t −2.2) do not survive the control. Neither does the season-forward AC `opn` result: −66 (t −2.4) with M0 becomes +4 (t +1.0) with M1. The one points cell near t −2 is PC `JOINT` in 2026-27 (t −2.0). No single feature is behind it (the largest is `pdiet` at t −1.7), the same cell is +1 (t +0.1) inside 2025-26, and it is 1 of 32 cells in its block.

One side observation: 2026-27 points NO ceilings hit 85.7% against a base of 88.4%. The base is 2.7 points over-confident on ceilings this season. That matches the CLA-422 finding that ceiling misses are long-minutes events, and it has nothing to do with drives (the gap is negative in 13 of the 14 bottom and top feature thirds).

### 6.4 The 90%+ band

Rows where the base model says 90% or more, and rows where the model with all features says so (2025-26 out of sample, 20-game window, base M0).

| Class | Base band: n | Hit | Mean p | With features: n | Hit | Mean p |
|---|---:|---:|---:|---:|---:|---:|
| PF | 1,827 | 90.3% | 92.5% | 1,913 | 90.4% | 92.7% |
| PC | 2,346 | 91.7% | 91.9% | 2,382 | 92.2% | 92.0% |
| AF | 2,537 | 92.0% | 93.8% | 2,459 | 92.0% | 93.9% |
| AC | 2,201 | 92.4% | 92.1% | 2,402 | 92.1% | 92.4% |

The band is the same size and hits at the same rate with or without the features. The largest move is PC, +0.5 points on about 2,350 rows, where one standard error is about 0.8 points. In 2026-27 the PF band holds 85 rows at 90.6% (base) against 106 rows at 89.6% (with features).

### 6.5 Bucket tables (2025-26 out of sample, base M0, 20-game window)

Each cell is hit rate minus base mean, in points, for the bottom, middle and top third of the feature (cuts at z = ±0.43 from the training fold). Row counts are 1,034 to 2,881 per cell.

| Class | Feature | Bottom third | Middle third | Top third |
|---|---|---:|---:|---:|
| PF | `d20` | −2.7 | +1.4 | −1.9 |
| PF | `dsh` | −2.8 | +1.1 | −1.4 |
| PF | `ddiet` | −2.7 | +0.1 | −0.3 |
| PF | `trip` | −1.2 | −0.8 | −0.8 |
| PF | `opn` | −2.2 | −0.9 | +0.5 |
| PC | `d20` | 0.0 | −0.2 | +2.3 |
| PC | `trip` | −0.2 | +0.1 | +2.3 |
| PC | `opn` | +1.8 | +0.3 | −0.8 |
| AF | `dsh` | −0.8 | +0.7 | −0.8 |
| AF | `opn` | −1.0 | −0.8 | +0.9 |
| AC | `opn` | +1.6 | +1.1 | −1.6 |

The player's own features are not monotone: the middle third beats both ends for PF. Only `opn` runs in one direction across thirds, and with M1 its bottom-to-top spread for PF shrinks from 2.7 points to 0.3.

## 7. Tail totals

The index for a game is both teams' as-of drive attempts for plus drive attempts allowed (drive index), or the same with paint attempts (paint index). The 2025-26 files have no betting line, so the baseline there is the average of each team's points for and the other team's points allowed.

| Test | Games | Drive index: points per SD | Paint index: points per SD |
|---|---:|---:|---:|
| 2025-26, total minus baseline, index alone | 1,107 | +1.23 (t 2.1) | +2.34 (t 4.1) |
| First half (before February 1) | 601 | +0.13 (t 0.2) | +1.54 (t 1.9) |
| Second half | 506 | +3.36 (t 3.1) | +4.02 (t 4.4) |
| 2025-26, baseline level added as a control | 1,107 | +0.74 (t 1.2) | +1.68 (t 2.5) |
| 2026-27, total minus baseline, with the control | 220 | −0.77 (t −0.6) | +0.86 (t 0.6) |
| **2026-27, total minus closing line** | 220 | **−1.98 (t −1.5)** | **−1.33 (t −1.1)** |
| 2026-27, closing line minus baseline, on the index | 220 | +0.65 (t 2.1) | +0.97 (t 3.2) |

How to read it:

- The baseline is under-dispersed. Its own level predicts its own miss: +0.59 points of residual per point of baseline (t 3.8). The paint index rises with the baseline (+1.8 points per SD, t 18.7), so it inherits that slope. With the baseline level in the regression, the drive index is null and the paint index falls to t 2.5.
- The closing line already sits above the baseline when the index is high (bottom row). Against the line the slope is negative and not significant.
- A t of 2.5 against a crude baseline, one of about 20 game-level looks, with the wrong sign against the line, is not a lead.

Tail legs in 2026-27 against the closing line, by thirds of the paint index standardised inside 2026-27:

| Leg | Bottom third (78) | Middle (69) | Top (73) | All (220) |
|---|---:|---:|---:|---:|
| NO Over line + 15.5 | 75.6% | 78.3% | 76.7% | 76.8% |
| NO Under line − 15.5 | 85.9% | 82.6% | 82.2% | 83.6% |
| NO Over line + 20.5 | 87.2% | 88.4% | 84.9% | 86.8% |
| NO Under line − 20.5 | 94.9% | 95.7% | 87.7% | 92.7% |

The one cell that stands out is NO Under at 20.5 in the top third (64 of 73 against 140 of 147 elsewhere, z about 1.8). It is 1 of 8 tail cells and points the opposite way to the 2025-26 slope. With 2025-26 cuts instead of season-relative ones, the thirds hold 157, 45 and 18 games, which is the drift problem from §4.4.

CLA-143 found 0 of 20 cells improved on 2,352 line-relative NBA legs. This pass agrees and explains the one thing that looked like a signal.

## 8. Real Kalshi legs, December 3–25

I joined the 6,961 graded legs that have a 12-game history to the new features and kept legs with a last pre-tip mid of 0.85 or more and a width of 5c or less. Gap is hit rate minus mid.

| Cell | Legs | Hit | Mid | Gap (date-clustered SE) |
|---|---:|---:|---:|---:|
| Points YES | 232 | 90.9% | 88.9% | +2.1 (2.1) |
| Points NO | 776 | 91.4% | 90.5% | +0.9 (0.7) |
| Assists YES | 311 | 92.0% | 90.9% | +1.1 (1.4) |
| Assists NO | 639 | 90.8% | 91.4% | −0.6 (0.7) |
| Threes YES (control) | 239 | 92.5% | 88.7% | +3.7 (1.6) |
| Threes NO (control) | 867 | 92.5% | 90.8% | +1.7 (1.3) |

Slope of the gap on each feature, 6 cells × 7 features = 42 looks. About 2 would reach |t| ≥ 2 by chance, and a Bonferroni bar for 42 looks is |t| ≥ 3.2.

| Cell × feature | Slope per SD | t | Bottom / middle / top third gap | Forward split ΔBrier (fit Dec 3–14, score Dec 15–25) |
|---|---:|---:|---|---:|
| Assists YES × `dsh` | +3.7 points | 2.9 | −2.7 / +0.5 / +5.8 (114 / 95 / 102 legs) | −0.0012 (t −1.0) |
| Assists YES × `d20` | +3.1 | 2.7 | −2.2 / +0.1 / +5.9 | −0.0008 (t −0.6) |
| Threes NO × `d20` | +1.1 | 2.1 | +1.4 / −0.1 / +4.0 | −0.0002 (t −1.4) |
| Points YES × `ddiet` | +1.7 | 1.1 | +1.2 / +0.3 / +5.3 | +0.0046 (t +3.8, worse) |
| Points NO × `trip` | −2.0 | −1.6 | +3.4 / −0.8 / −0.8 | −0.0005 (t −0.7) |

The best cell says assists YES floors on high-drive-share players beat the mid: 97.1% on 102 legs against a 91.2% mid. Drive-and-kick is a believable mechanism. Three things keep it a watch item and no more:

- It is 2 of 42 looks at t 2.7 to 2.9, under the 3.2 bar, and the two features are nearly the same measurement.
- The forward split does not confirm it (t −1.0).
- The independent season does not show it. In 2025-26 the `dsh` coefficient for assist floors is −0.02 to +0.01 across folds and the ΔBrier is +2 (t +1.6, slightly worse). Season-forward on 2026-27 box rows the top third runs +2.2 points over the base on 287 rows, which is the right sign and not significant.

It is logged as hypothesis H-909-2 (§9.3). CLA-607 logged a similar assists-YES watch flag (opponent big out); neither is confirmed.

For points YES, slopes fitted on the first half made the second half worse in three of seven features at t +3.6 to +9.1. That is what fitting noise looks like.

## 9. Implementable output

### 9.1 What changes now

Nothing in live code, gates, pricing or ticket construction. The drive and paint family stays a log-only shadow field.

### 9.2 Feature definitions and thresholds

Exact definitions are in §5.2 and in `CLA-909_scripts/PROGRAMS.md`. Rules for any future use:

- Use earlier games of the same season only. Window 20 games; fall back to 12 when fewer are on disk.
- Standardise each feature with the **current season's** running mean and SD across the rows logged so far. Never reuse last season's cuts (§4.4).
- A feature is "high" above z = +0.43 and "low" below −0.43.
- Opponent tables need at least 8 earlier games for that opponent.

### 9.3 Shadow-output schema

One row per candidate NBA player leg, appended to a JSONL file. No consumer may read `flags` to block, reorder or re-price a leg.

```json
{
  "schema": "cla909.drive_paint_shadow.v1",
  "logged_at_utc": "2027-01-05T22:10:00Z",
  "game_id": "401939001",
  "athlete_id": "4683678",
  "ticker": "KXNBAAST-...",
  "side": "yes",
  "mid": 0.91,
  "width": 0.02,
  "window_games": 20,
  "n_prior": 31,
  "z": {"d20": 0.81, "dsh": 0.92, "ddiet": 0.40, "pdiet": 0.12, "trip": 0.33, "od": -0.20, "opn": 0.55},
  "flags": {"HIGH_DRIVE_SHARE": true, "OPP_PAINT_SOFT": true},
  "twin_level_check": {"drv_per_team_game_season": 18.2, "drv_per_team_game_prev_season": 19.5},
  "p_shift": 0.0,
  "action": "LOG_ONLY"
}
```

`p_shift` is the constant 0.0. `twin_level_check` exists so a post-mortem can see scorer-label drift at a glance.

### 9.4 Pseudocode

```
for each candidate NBA player leg at build time:
    rows  = player's earlier games this season, oldest first
    if len(rows) < 12: log {"action": "LOG_ONLY", "flags": {}} and continue
    w     = last 20 rows (or last 12)
    feats = d20, dsh, ddiet, pdiet, trip from w; od, opn from opponent's earlier games (>= 8)
    z     = (feats - season_running_mean) / season_running_sd
    flags = {HIGH_DRIVE_SHARE: z.dsh > 0.43, OPP_PAINT_SOFT: z.opn > 0.43}
    append shadow row with p_shift = 0.0
    # the leg's probability, gate result and ticket position are untouched
```

A fuller prototype (parser for both file layouts, as-of builder, shadow row) is in `CLA-909_scripts/cla909_season_forward_shadow.py`. It has not been run.

### 9.5 Watch hypotheses and promotion criteria

| Id | Claim | Evidence now | Test |
|---|---|---|---|
| H-909-1 | With opponent points allowed in the model, opponent paint attempts allowed adds nothing | t between −0.2 and +0.7 in four classes | Closed. Re-open only with true tracking data |
| H-909-2 | Assists YES floors (mid ≥ 0.85, width ≤ 5c) on players with `dsh` z > 0.43 beat the mid | +5.8 points on 102 legs, t 2.9 of 42 looks; not seen in 2025-26 | One forward look, below |
| H-909-3 | Paint index adds to game totals beyond the closing line | t −1.1 on 220 games | One look on 2025-26 closing totals, below |

Promotion needs all of the following, on legs from unsealed dates only, counted once in the multiple-testing ledger:

1. At least 300 flagged legs over at least 20 slates, with the flag computed before tip from the shadow file.
2. Flagged minus unflagged gap to the mid of +3 points or more, date-clustered t ≥ 3.0.
3. Brier against the mid improves at t ≤ −3.0 for a fixed shift chosen before the look.
4. A paper test on single contracts first, then Blaine's sign-off. Until then the flag changes nothing.

Kill rule for H-909-2: after 300 flagged legs, drop it if t < 1.0 or the sign is negative.

For H-909-3 the test is one regression of total minus closing total on the paint index over the 1,107 games of 2025-26. The closing totals for that season sit in parquet files this runner cannot read, so it needs a job with a parquet reader. It is a single pre-registered look with a bar of |t| ≥ 3.0; given the 2026-27 result I expect null.

### 9.6 What would re-open the family

Only data the market may not have digested: daily as-of snapshots of NBA Stats `leaguedashptstats` (`PtMeasureType=Drives`) and `boxscoreplayertrackv3` touches, which count drives that end in a pass or a foul. The twins here see only drives that end in a shot. No further proxy test on play-by-play is worth queueing.

## 10. Impact on each parlay priority

| Priority | Finding | Action |
|---|---|---|
| Protected star floors | Own drive features worsen the floor model (t +2.1 to +3.4); `*PROT` class gaps are unrelated to drives (CLA-422) | None. Keep `*PROT` on every YES prop |
| Right-tail breakouts | Mirror of the ceiling rows; no stable gap | None |
| Independent tail-total and spread boosters | Null against the closing line; the box-baseline slope was an artefact | None |
| Dabble 16-leg accuracy | 90%+ band unchanged: 0.9031^16 = 19.6% against 0.9038^16 = 19.8% all-hit | None. Slips stay at 16 legs |
| Combo multiplier efficiency | No leg is re-priced | None |
| Pre-bet and post-mortem audit | Opponent points allowed is the opponent input that matters (base Brier −0.0002 to −0.0005) | Confirm the production NBA prop model carries an opponent-defence term. If a post-mortem attributes a miss to "paint matchup", record it as opponent strength |

The last row is the one practical item: a quick read-only check that opponent points allowed (or an equivalent defence rating) is an input to the production NBA floor model. I did not read production model code in this pass.

## 11. Multiple-testing ledger and limits

Looks added by this pass:

| Block of Brier cells | Cells | Better at t ≤ −2 | Worse at t ≥ +2 |
|---|---:|---:|---:|
| 2025-26 walk-forward, M0, 20-game window | 32 | 1 | 9 |
| 2025-26 walk-forward, M1, 20-game window | 32 | 0 | 11 |
| 2025-26 walk-forward, M0, 12-game window | 32 | 2 | 1 |
| 2025-26 walk-forward, M1, 12-game window | 32 | 0 | 1 |
| Season-forward 2026-27, M0, 12-game window | 32 | 1 | 3 |
| Season-forward 2026-27, M1, 12-game window | 32 | 1 | 5 |
| Season-forward 2026-27, 20-game window, M0 and M1 (116 to 210 rows per class; too small to read) | 64 | 0 | 6 |
| Real legs, forward splits | 42 | 1 | 6 |

Outside the Brier cells there are 42 real-leg slopes (3 at \|t\| ≥ 2, all positive, §8) and about 30 game-total slopes and tail cells (every \|t\| ≥ 2 is against the box baseline in 2025-26; none is against the closing line, §7).

That is about 370 looks here, on top of about 180 in the earlier six reports. No look reaches the promotion bar of t ≥ 3.0 with a season-forward repeat.

Limits:

- Proxy only. The twin counts drives that end in a shot. True tracking is not on disk.
- The 2025-26 test is against a box model, not against prices. No 2025-26 prop prices or totals are readable in this runner. The price question rests on December 2026 legs (§8) and the 220-game line test (§7).
- The base model has no minutes or injury input, so its absolute calibration is rough (the 90%+ band runs 2 points over-confident for floors). That does not bias ΔBrier comparisons, which add a feature to the same base.
- The 2026-27 summary folder is missing most games from November 16–30, so as-of windows skip that stretch.
- The M1 control was added after the M0 result was seen. Read §6.2 as a control that explains the `opn` column, not as a pre-registered test.
- 93% of team-games reconcile to the final score from play-by-play; the rest are off by a play or two.

## 12. Files

All under `research/claude_architect/reports/CLA-909_scripts/`.

| File | Content |
|---|---|
| `PROGRAMS.md` | Twin rules, program outlines, extract check, traps |
| `pgA.jsonl`, `pgB.jsonl` | Per-game player lines with drive, paint, rim and free-throw-trip counts (1,237 and 344 games) |
| `feat909.jsonl`, `feat909_w12.jsonl`, `feat909c.jsonl` | As-of features, rungs and game rows |
| `j909.jsonl` | 6,961 real Kalshi legs joined to the features |
| `res_wf_w20.jsonl`, `res_wf_w12.jsonl`, `res_wf_m1.jsonl` | Walk-forward results (fold coefficients, ΔBrier, bands, terciles) |
| `res_real_legs.jsonl` | Real-leg slopes, terciles, forward splits |
| `res_game_totals*.jsonl` | Game-total tests |
| `cla909_season_forward_shadow.py` | Prototype, not executed |
