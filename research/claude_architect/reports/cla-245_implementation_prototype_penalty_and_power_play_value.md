# CLA-245: Implementation prototype — NHL penalty and power-play value (catalog row NHL-07)

Worker 8, Claude Architect. Run on 2026-12-27 (Pacific). Research and prototype only: no bet, RFQ, production edit, database read, commit or push. Every output row carries `acted_on: false` and `stake_usd: 0`.

## 1. Verdict

**The prototype is built and runs end to end on today's slate, and it should stay shadow-only.** Nothing in it should pick, veto, re-price or size a leg. It is worth keeping for three narrow jobs: a calibrated probability that a skater records a power-play point, a post-mortem tag that says how a lost leg lost, and a descriptor for same-power-play-unit stacking.

| Question | Answer | Evidence |
|---|---|---|
| Does it reproduce the CLA-155 twin? | Yes, exactly | Stage A output byte-identical on 600 games; 21,600 skater rows × 12 fields and 600 game rows × 3 fields with maximum difference 0 |
| Can it run past Dec 22, where play-by-play on disk ends? | Yes, through an ESPN summary + NHL box fallback | On 306 shared games: penalty weight equal on 610 of 612 team-games, skater power-play points equal on 10,770 of 10,792 |
| Is the skater power-play point probability calibrated? | Yes, to within about 0.4 points overall; it ran 1.9 points high in mid-December | 14,215 skater-games on 61 dates: 9.83% realised against 10.21% predicted; Brier 0.0785 against 0.0880 for the position base rate (z −11.6) |
| Does any field beat the ask on real legs? | No | 282 unseen Dec 26 NO legs: hit 84.4% against ask 83.3% (+1.1 ± 2.4); the frozen opponent-penalty contrast ran the wrong way (−16.5 ± 3.7) on that one slate |
| Do the game-level power-play goal probabilities have skill? | No | 431 games: P(3+ power-play goals) Brier 0.1203 against 0.1202 for the base rate; rows are stamped `skill_vs_base_rate: "none"` |
| Is the post-mortem tag ready? | Yes, as annotation only | Reproduces CLA-155's 128 power-play-driven losses of 361 exactly; Dec 26: 15 of 44 |
| Same-unit NO pairs | Descriptor only | Residual correlation 0.225 when both players are power-play exposed against 0.117 when neither is; difference +0.109 ± 0.059 (z 1.8) and fading |

**Not executed:** the Python port (`nhl_pp_value.py`) and its 27 unit tests. The runner refused every Python invocation. All numbers in this report come from the jq programs, which were executed; 65 of 65 fixture assertions pass on their outputs. Run the Python self-test before anyone imports the port.

Terms used throughout. *Ask*: the Kalshi price to buy the leg, in dollars per $1 payout, so an 83c ask implies 83%. *Hit − ask*: realised hit rate minus mean ask, in percentage points; positive means legs won more often than priced. *Brier*: mean squared error of a probability, lower is better. *PP-creating weight*: 1 for a 2- or 5-minute penalty, 2 for a double minor, 0 for fighting, misconducts and coincidental penalties. Standard errors are clustered by date, or by game on the one-slate tables.

## 2. What ran and what did not

| Item | Status |
|---|---|
| Seven jq stages (A, A2, A3, B, C, D, E) | Executed as inline single-line programs. The saved `.jq` files are those programs re-flowed over lines; `jq -f` is refused in this runner, so the saved files themselves were not run |
| Fixture assertions (`tests/assertions.jq`, 65 checks) | Executed inline: 65 of 65 pass |
| Leak canary on the fixture (state built with two games dated on or after the slate date appended) | Executed: output byte-identical to the run without them |
| `nhl_pp_value.py` (port of all stages, row validator, ticket helper) | **Written, never executed** |
| `test_nhl_pp_value.py` (27 unittest cases comparing the port with the jq goldens) | **Written, never executed** |
| Dabble forward test of S1 | Not possible: no Dabble NHL legs on disk after Dec 11 |
| YES-floor forward test of S2 | Not possible: 7 YES points legs on Dec 26 |

## 3. Data

| Source | Path | Coverage | Use |
|---|---|---|---|
| NHL play-by-play | `research/nhl/cos050_cos051_2026-12-22/phys/pbp/*.json` | 600 games, Sep 29 – Dec 22 2026 | Stage A |
| ESPN game summaries | `data/raw/grading/espn_nhl_*.json` | 317 finals, Oct 28 – Dec 26 | Stage A2 fallback; the only penalty source after Dec 22 |
| NHL box scores | `data/raw/nhl_box/2026020601…611.json` | 11 games, Dec 26 | Player ids, points, power-play goals for fallback games |
| Schedule and production predictions | `data/raw/nhl_v2/schedule/2026-12-27.json`, `data/predictions/nhl_2026-12-27.json` (generated 08:00:58 UTC) | 7 games, 323 skaters | Slate targets and the production points distribution |
| Forward tracker | `research/forward_tracker/log.jsonl` | 4,011 quote rows for Dec 26, 324 for Dec 27 (`KXNHLPTS`) | Real asks; last quote before puck drop per leg |
| CLA-155 extracts | `CLA-155_scripts/tg155.jsonl`, `pf155.jsonl`, `kl155.jsonl` | 600 games; 2,081 joined NO legs Dec 3–21 | Parity targets and the earlier leg panel |

The tracker's results file has no Dec 26 rows, so Dec 26 legs were graded from official box-score points. Catalog row NHL-07 names Evolving-Hockey GAR components; those are single vendor snapshots and cannot pass an as-of test, so nothing here reads them.

## 4. Pipeline and exact definitions

### 4.1 Stages

| Stage | Input → output | What it does |
|---|---|---|
| A | play-by-play → game row | Power-play seconds by interval from the situation code; penalties with PP-creating weight; power-play and short-handed goals; per-skater power-play points, penalties taken and drawn |
| A2 | ESPN summary → game row with ESPN ids | Same quantities from ESPN plays; power-play seconds = summed skater power-play ice time / 5; bench minors count for the team, not a player; shootout excluded |
| A3 | A2 row + NHL box → game row with NHL ids | Accent-folded `team | position | initial + surname` join with a stat-line tie-break; power-play seconds × 1.0776; box goals, assists and penalty minutes |
| B | all game rows + slate targets → as-of rows | Walks dates in order; features for date *d* use only games dated before *d*; emits history rows, slate rows and the end state |
| C | slate rows + end state → `cla245.nhl07.v1` | Game and player shadow rows |
| D | player rows + last pre-game quotes → `cla245.nhl07.leg.v1` | Leg rows with flags |
| E | settled leg rows → post-mortem rows | Tags each lost leg |

### 4.2 Features (stage B; all sums are over games dated strictly before the slate date)

League means as of the date: `lps` = power-play seconds per team-game (290 until 60 team-games), `lpc` = power-play goals per power-play second (0.0021 until 20,000 seconds), `lpen` = PP-creating weight per team-game (3.2 until 60 team-games). `lpen30` and `lps30` are the same means over the trailing 30 days, used when that window holds 60+ team-games.

Team, with `n` earlier games:

```
pps = (Σ PP seconds + 10·lps) / (n + 10)          pks = (Σ PK seconds + 10·lps) / (n + 10)
ppc = (Σ PP goals for + 3000·lpc) / (Σ PP seconds + 3000)
pkc = (Σ PP goals against + 3000·lpc) / (Σ PK seconds + 3000)
pen = (Σ weight taken + 10·lpen) / (n + 10)       drw = (Σ weight drawn + 10·lpen) / (n + 10)
```

Game (home H, away A):

```
sec_H = (H.pps + A.pks) / 2                        sec_A = (A.pps + H.pks) / 2
x_H   = sec_H · H.ppc · A.pkc / lpc                x_A   = sec_A · A.ppc · H.pkc / lpc
exp_penalties_cum = (H.pen + A.drw)/2 + (A.pen + H.drw)/2
exp_penalties     = exp_penalties_cum · lpen30 / lpen
exp_pp_seconds    = sec_H + sec_A                  exp_pp_goals = x = x_H + x_A
p_pp_goals_ge1    = 1 − e^(−x)                     p_pp_goals_ge3 = 1 − e^(−x)(1 + x + x²/2)
```

Skater, with `n` earlier games and position means `l1` (power-play points per skater-game: 0.11 forwards, 0.07 defence until 300 skater-games at the position), `l4`, `l5` (penalties taken, drawn: 0.17) and `l6` (points: 0.55, 0.30):

```
pp_rate         = (Σ PP points + 8·l1) / (n + 8)
pp_matchup_mult = sec_team / own.pps · opp.pkc / lpc
pp_exp_points   = pp_rate · pp_matchup_mult
p_pp_point      = 1 − e^(−pp_rate)                          (the field readers should use)
p_pp_point_drift_adj     = 1 − e^(−pp_rate · lpen30/lpen)
p_pp_point_position_base = 1 − e^(−l1)
pp_point_share  = (Σ PP points + 8·l1) / (Σ points + 8·l6)
pen_taken_rate  = (Σ weight taken + 10·l4) / (n + 10)       pen_drawn_rate = (Σ drawn + 10·l5) / (n + 10)
pen_net_rate    = pen_drawn_rate − pen_taken_rate
opp_pen_rate    = opp.pen                                   opp_pen_rel = opp.pen / lpen30
opp_pk_index    = opp.pkc / lpc                             team_pp_index = own.ppc / lpc
```

`p_pp_point` deliberately omits the matchup multiplier: adding it made the Brier score worse (section 6.1).

### 4.3 Thresholds and flags

| Name | Rule | Origin |
|---|---|---|
| `eligible` | skater, own team and opponent each have 10+ earlier games (game row: both teams) | CLA-155 |
| `PP_EXPOSED` | eligible and `p_pp_point` ≥ 0.20 | new here; descriptor |
| `S1_OPP_LOW_PEN` | eligible and `opp_pen_rate` < 2.92 | CLA-155 frozen rule for Dabble Less legs |
| `S2_PP_PRODUCER` | eligible and `pp_rate` ≥ 0.35 | CLA-155 frozen rule for YES 1+ point floors |
| `opp_pen_label` | `low` under 2.88, `high` at 3.12 or above, else `mid` | CLA-155 cut points, frozen |
| `opp_pen_rank`, `opp_pen_label_rank` | opponent's rank 1–32 by shrunk penalty rate, 1 = fewest; `low` = ranks 1–10, `high` = 23–32 | new here; replaces the fixed cuts for anything forward |
| `WIDE_QUOTE` | ask − bid, rounded to four places, ≥ 0.05 | CLA-125 |
| `QUOTE_AFTER_START` | no quote exists before puck drop | |
| `PROT_REQUIRED` | side is YES | standing rule |

Why a rank label: league penalties fell through the season (cumulative mean 2.878 per team-game against 2.667 over the trailing 30 days on Dec 27). Under the fixed cuts 41.4% of December skater-games are `low` and 23.7% `high`. Ranks hold thirds by construction.

## 5. Validation

### 5.1 Parity with CLA-155

- Stage A re-run over 600 play-by-play games: byte-identical to `tg155.jsonl`.
- Stage B against `pf155.jsonl`: 21,600 skater rows × 12 fields and 600 game rows × 3 fields, 0 rows missing, maximum absolute difference 0.

### 5.2 ESPN fallback against play-by-play (306 shared games, 612 team-games)

| Quantity | Equal | Sums (ESPN vs play-by-play) |
|---|---|---|
| PP-creating penalty weight, team | 610 of 612 (r 0.9991) | 1,678 vs 1,678 |
| Raw penalty count, team | | 2,161 vs 2,169 |
| Power-play goals, team | 604 of 612 | 391 vs 383 |
| Short-handed goals, team | 609 of 612 | |
| Power-play seconds, team | r 0.979, mean abs diff 28.0 s | 169,081 vs 182,195 → scale 1.0776 |
| Skaters matched by full name | 10,792 of 11,016 (98.0%) | |
| Skater points | 10,792 of 10,792 | |
| Skater power-play points | 10,770 of 10,792 | 1,116 vs 1,094 |
| Skater penalties taken / drawn | 10,790 / 10,790 | 1,565 vs 1,565; 1,480 vs 1,480 |

ESPN's power-play goal label is the official one and counts 8 more goals than the situation-code rule. The state therefore mixes two definitions for fallback games only; `fallback_games` on each row counts them.

### 5.3 Dec 26 through the fallback

11 games; 395 of 396 skaters resolved to NHL ids (two by the stat-line tie-break), no duplicate ids. One skater is unresolved: ESPN lists both Elias Petterssons on Vancouver under one short name. Totals: 13 power-play goals, 39 power-play points, 63 PP-creating penalties, 7,031 scaled power-play seconds. End state: through Dec 26, 834 skaters, 32 teams, 1,222 team-games.

### 5.4 Fixture tests

Seven hand-built fixtures cover each penalty type (minor, double minor, coincidental, fighting, misconduct, major, bench minor), each goal type (power-play, short-handed, empty-net, extra-attacker, shootout), cold start, a goalie, an unknown slate player, exact threshold boundaries (10 games, 0.35, 2.92, 0.20), an accented name, a 5-cent quote, a quote after the start, a leg from another slate and an unjoined leg. 65 of 65 assertions pass (`tests/assertions_result.json`).

Two bugs found by the fixtures and real data, both fixed and re-run: a hard-coded `26` year in the ticker token, and a float boundary where a 5-cent quote (0.85 − 0.80 = 0.04999…) was neither tight nor wide. The second moved 17 of today's legs into `WIDE_QUOTE`.

## 6. Calibration, chronological walk-forward

Every prediction uses games dated before the game being predicted. There is no fitted parameter beyond the shrinkage constants frozen in CLA-155, so each fold is out of sample.

### 6.1 Skater P(1+ power-play point), eligible skater-games

| Fold | n | Dates | Realised % | Mean p % | Brier base → model | Difference ± SE | Adding matchup multiplier |
|---|---:|---:|---:|---:|---|---|---|
| Through Oct 31 | 1,617 | 10 | 12.37 | 10.80 | 0.1079 → 0.0957 | −0.01215 ± 0.00172 | +0.00045 ± 0.00098 |
| Nov 1–13 | 2,637 | 13 | 11.30 | 10.86 | 0.0995 → 0.0884 | −0.01102 ± 0.00248 | +0.00052 ± 0.00081 |
| Nov 14–25 | 2,817 | 11 | 9.87 | 10.47 | 0.0882 → 0.0783 | −0.00992 ± 0.00152 | −0.00031 ± 0.00092 |
| Nov 26 – Dec 9 | 3,276 | 13 | 9.46 | 9.76 | 0.0853 → 0.0767 | −0.00859 ± 0.00168 | −0.00018 ± 0.00064 |
| Dec 10–22 | 3,487 | 13 | 7.83 | 9.74 | 0.0722 → 0.0649 | −0.00735 ± 0.00148 | +0.00113 ± 0.00060 |
| Dec 26 (fallback source) | 381 | 1 | 9.97 | 9.56 | 0.0894 → 0.0799 | −0.00945 | +0.00180 |
| **All** | **14,215** | **61** | **9.83** | **10.21** | **0.0880 → 0.0785** | **−0.00943 ± 0.00081** | **+0.00037 ± 0.00033** |

The model beats the position base rate in every fold. The matchup multiplier adds nothing, so `p_pp_point` leaves it out and the row carries the multiplier only as a descriptor.

### 6.2 Reliability (all folds)

| p bin | n | Mean p % | Realised % | Gap ± SE (points) |
|---|---:|---:|---:|---|
| under 0.04 | 4,911 | 2.34 | 0.96 | −1.38 ± 0.13 |
| 0.04–0.08 | 3,159 | 5.52 | 4.62 | −0.90 ± 0.48 |
| 0.08–0.12 | 1,620 | 9.83 | 10.19 | +0.35 ± 0.84 |
| 0.12–0.18 | 1,686 | 14.84 | 16.67 | +1.83 ± 1.17 |
| 0.18–0.25 | 1,393 | 21.33 | 22.25 | +0.92 ± 1.39 |
| 0.25–0.35 | 1,121 | 29.18 | 29.62 | +0.44 ± 1.82 |
| 0.35+ | 325 | 39.67 | 35.69 | −3.98 ± 3.07 |

The lowest bin is over-predicted by 1.4 points (skaters with no power-play role sit near 1%, and the shrinkage prior holds them at 2%). From 0.08 up, every gap is inside two standard errors.

### 6.3 League drift

The ratio of trailing-30-day to cumulative league penalties fell from 0.999 to 0.920 across the folds (0.923 on Dec 26). Scaling by it fixes the mean (10.21% → 9.84% against 9.83% realised) and does nothing for accuracy (Brier change −0.00003 ± 0.00007). In the Dec 10–22 fold the scaled mean is 9.04% against 7.83% realised; on Dec 26 it is 8.89% against 9.97%. Both versions are emitted; neither is a pricing input.

### 6.4 Game level (431 games with both teams eligible, through Dec 22)

| Quantity | Realised | Model | Brier model | Brier expanding base rate |
|---|---:|---:|---:|---:|
| Power-play goals per game | 1.255 | 1.352 | | |
| P(1+ power-play goal) | 72.2% | 73.0% | 0.2029 | 0.2017 |
| P(3+ power-play goals) | 13.9% | 16.0% | 0.1203 | 0.1202 (difference +0.0001 ± 0.0027) |

No skill over the base rate. By expected-power-play-goal third, realised goals are 1.17, 1.15 and 1.45; the top third had the *lowest* rate of games over 9.5 total goals (6.3% against 9.1% and 10.4%), so this is not a tail-total booster. Expected penalties ran high all season (realised 5.57 per game against 6.03 cumulative and 5.80 trailing-scaled); the trailing version is the one emitted as `exp_penalties`. On Dec 26 (11 games): 1.18 power-play goals against 1.31 expected; P(3+) Brier 0.171 against 0.151.

## 7. Real legs

### 7.1 Dec 26: the first slate the frozen rules had not seen

299 Kalshi points legs at their last pre-game quote; 292 joined to features (7 players unjoined). YES: 7 legs, 6 hit, mean ask 70.7c. Eligible NO legs:

| Slice | Legs | Hit % | Ask % | Hit − ask ± SE | Brier ask / mid / cal_p | Lost | PP-driven |
|---|---:|---:|---:|---|---|---:|---:|
| All eligible NO | 282 (11 games, 234 players) | 84.4 | 83.3 | +1.1 ± 2.4 | 0.1194 / 0.1206 / 0.1203 | 44 | 15 |
| Quote under 5c wide | 275 | 84.0 | 83.4 | +0.6 ± 2.5 | 0.1210 / 0.1213 / 0.1214 | 44 | 15 |
| Ask 90c+ | 99 | 97.0 | 93.1 | +3.9 ± 1.6 | 0.0300 / 0.0314 / 0.0303 | 3 | 0 |
| Ask 90c+, under 5c wide | 98 | 96.9 | 93.0 | +3.9 ± 1.6 | 0.0303 / 0.0310 / 0.0303 | | |
| NO 1+ | 68 | 69.1 | 72.3 | −3.2 ± 5.9 | | 21 | 4 |
| NO 2+ | 177 | 87.6 | 85.4 | +2.2 ± 2.9 | | 22 | 11 |
| NO 3+ | 37 | 97.3 | 93.2 | +4.1 ± 2.7 | | 1 | |

The ask is the best of the three probabilities on Brier. A loss is *PP-driven* when the skater's points without power-play points would have stayed under the rung.

### 7.2 Dec 26 contrasts (game-clustered)

| Contrast in hit − ask | Result | Read |
|---|---|---|
| Opponent penalty label low − high (frozen cuts; 148 vs 44 legs) | −16.5 ± 3.7 | **Opposite** to the S1 direction |
| Low − rest | −10.0 ± 4.4 | Opposite |
| Slate-third low − high | −14.3 ± 5.5 | Opposite |
| Ask 90c+: low − rest (49 vs 50 legs) | −2.0 ± 3.4 | Nothing |
| PP-exposed − not exposed | +8.8 ± 4.0 | Exposed NO legs did *better* than priced |

Two high-scoring games carried 16 of the 44 losses (Washington 6–4 Columbus, 8 of 28 legs; Carolina 8–2 Pittsburgh, 8 of 22). With 11 games the clustered errors understate the uncertainty; this slate gives S1 no support and cannot refute it. The sibling penalty-drawing prototype (CLA-244) scored the same legs, so its Dec 26 failure is the same evidence and not a second confirmation.

### 7.3 What the probability tells you about a NO leg (Dec 3–21, 2,046 eligible NO legs, 14 dates)

| `p_pp_point` | Legs | Had a PP point % | Ask % | Hit % | Hit − ask | PP-driven loss rate % | PP-driven share of losses |
|---|---:|---:|---:|---:|---:|---:|---:|
| under 0.05 | 357 | 4.2 | 82.3 | 80.1 | −2.2 | 1.7 | 8% |
| 0.05–0.10 | 383 | 7.3 | 85.4 | 86.7 | +1.3 | 2.6 | 20% |
| 0.10–0.20 | 617 | 17.3 | 84.5 | 84.1 | −0.4 | 5.8 | 37% |
| 0.20–0.30 | 425 | 31.5 | 82.2 | 80.5 | −1.8 | 11.3 | 58% |
| 0.30+ | 264 | 37.5 | 79.6 | 81.4 | +1.8 | 9.9 | 53% |

The field sorts *how* a NO leg loses (8% of losses are power-play driven in the bottom bin, over half in the top two) and says nothing about *whether* it loses more than priced: hit − ask has no trend. The ask already charges for power-play role. On NO 2+ legs alone the ask falls from 91.9c to 73.4c across the same bins while hit − ask stays between −1.2 and +3.8.

### 7.4 Same-team NO 2+ pairs

Residual correlation of (win − ask) between two different players on the same team in the same game:

| Pair type | Dec 3–21 pairs | Joint loss vs independent | Correlation | Dec 26 pairs | Correlation | All 15 dates |
|---|---:|---|---:|---:|---:|---:|
| Both PP-exposed | 553 (141 team-games) | 8.32% vs 5.42% | 0.235 | 62 | 0.138 | 0.225 (615 pairs) |
| One exposed | 2,179 | 4.68% vs 2.79% | 0.147 | 281 | 0.101 | 0.142 (2,460) |
| Neither | 2,730 | 3.08% vs 1.69% | 0.125 | 314 | 0.042 | 0.117 (3,044) |

Both − neither: +0.109, leave-one-date-out jackknife SE 0.059 (z 1.8), range +0.080 to +0.146. By half: Dec 3–10 0.316 vs 0.135, Dec 11–21 0.130 vs 0.107. Any same-team NO pair is positively correlated (0.12 to 0.23), which the existing same-game rules already assume; the extra for shared power-play exposure is not established. `pp_unit_key` is emitted so the audit can count it.

## 8. Today's slate (Dec 27), as written

- 7 games (PHI@CHI, EDM@CBJ, NYR@STL, DAL@MTL, BOS@NJD, OTT@NYI, COL@ANA). Expected penalties 5.13–5.48 per game, expected power-play goals 0.84–1.48.
- 323 skaters: 296 `ok`, 20 `thin_history`, 7 `unknown_player`. Flags: `PP_EXPOSED` 37, `S1_OPP_LOW_PEN` 129, `S2_PP_PRODUCER` 10 (Fox, Draisaitl, McDavid, Bouchard, Rantanen, Pastrnak, Carlsson, Gauthier, Sennecke, LaCombe). 90 skaters last played on Dec 26, through the fallback.
- 108 legs (105 NO, 3 YES), all joined. `PP_EXPOSED_NO` 39, `WIDE_QUOTE` 44 (64 tight), `PROT_REQUIRED` 3, `S2_YES_FLOOR_PP_PRODUCER` 2 (McDavid YES 1+ at 82c, Draisaitl at 78c). NO legs at 90c+: 34, of which 12 have a tight quote and 10 are PP-exposed. 7 team-games hold two or more PP-exposed NO players. Rank label: low 30, mid 32, high 46 legs.
- Example: Connor McDavid at Columbus. `pp_rate` 0.681 power-play points per game over 39 games, `p_pp_point` 0.494 (position base 0.117), opponent penalty rank 2 of 32 (`low`). His YES 1+ leg: ask 82c, bid 79c, production model 0.7005, calibrated 0.7782. The feed logs two flags and changes nothing; the leg costs 82c against a calibrated 78%, so the feed gives no reason to add it.

## 9. Shadow-output schema

All rows are JSON lines. Constants on every row: `sport: "NHL"`, `acted_on: false`, `stake_usd: 0`.

### 9.1 Game row — `schema: "cla245.nhl07.v1"`, `kind: "game"`

| Field | Type | Meaning |
|---|---|---|
| `slate_date`, `event_id`, `start_utc`, `home`, `away` | string, int, string, string, string | NHL game id and team codes |
| `state_through` | date | Last game date in the state; must be before `slate_date` |
| `home_prior_games`, `away_prior_games` | int | Earlier games in the state |
| `home_last_game`, `away_last_game` | date | Staleness check |
| `home_fallback_games`, `away_fallback_games` | int | Games taken from the ESPN fallback |
| `eligible`, `status` | bool, `ok` \| `thin_history` | Both teams 10+ games |
| `features.exp_penalties`, `.exp_penalties_cum` | float | Trailing-scaled and cumulative expected PP-creating penalties |
| `features.exp_pp_seconds`, `.exp_pp_goals` | float | Both teams combined |
| `features.home_pen_rank`, `.away_pen_rank` | int 1–32 | 1 = fewest penalties taken |
| `features.league_pen_30d`, `.league_pen_cum`, `.league_drift_pen`, `.league_drift_sec` | float | League level and drift ratios |
| `probs.p_pp_goals_ge1`, `.p_pp_goals_ge3` | float | Poisson on `exp_pp_goals` |
| `probs.skill_vs_base_rate` | `"none"` | Tells readers not to price from these |
| `flags` | array | Always empty |

### 9.2 Player row — `schema: "cla245.nhl07.v1"`, `kind: "player"`

| Field | Type | Meaning |
|---|---|---|
| `event_id`, `player_id`, `player`, `team`, `opp`, `home`, `position` | | NHL ids; position `F` or `D` |
| `prior_games`, `team_prior_games`, `opp_prior_games`, `player_last_game`, `state_through`, `fallback_games` | | Sample sizes and freshness |
| `eligible`, `status` | bool, `ok` \| `thin_history` \| `unknown_player` | Flags are set only when eligible |
| `features.*` | float / string / int | The 16 fields of section 4.2–4.3 (`pp_rate`, `pp_matchup_mult`, `pp_exp_points`, `pp_point_share`, `pen_taken_rate`, `pen_drawn_rate`, `pen_net_rate`, `opp_pen_rate`, `opp_pen_rel`, `opp_pen_label`, `opp_pen_rank`, `opp_pen_label_rank`, `team_pen_drawn_rate`, `opp_pk_index`, `team_pp_index`, `exp_pp_seconds_team`) |
| `probs.p_pp_point`, `.p_pp_point_drift_adj`, `.p_pp_point_position_base` | float | Section 4.2 |
| `prod.generated_utc`, `.points_mean`, `.p_points_ge1`, `.p_points_ge2`, `.p_points_ge3` | | Copied from the production prediction file for side-by-side audit |
| `audit.pp_exposed`, `.s1_opp_low_pen`, `.s2_pp_producer` | bool | Same as the flags |
| `audit.pp_unit_key` | string `"<event_id>|<team>"` | Group key for same-team stacking |
| `flags` | array of `PP_EXPOSED`, `S1_OPP_LOW_PEN`, `S2_PP_PRODUCER` | |

### 9.3 Leg row — `schema: "cla245.nhl07.leg.v1"`, `kind: "leg"`

| Field | Type | Meaning |
|---|---|---|
| `leg_id`, `ticker`, `book`, `market` | string | `book: "kalshi"`, `market: "player_points"` |
| `espn_event_id`, `event_id`, `player_id`, `player`, `team` | | `event_id` and `player_id` null when unjoined |
| `side`, `rung` | `yes` \| `no`, int | NO at rung 2 wins when points are under 2 |
| `ask`, `bid`, `quote_width`, `mid` | float | Width rounded to four places |
| `model_p`, `cal_p` | float | Production model and calibrated probability from the tracker |
| `quote_time`, `tip`, `quote_after_start` | | Last quote before puck drop when one exists |
| `joined`, `eligible` | bool | |
| `p_pp_point`, `pp_rate`, `pp_point_share`, `opp_pen_rate`, `opp_pen_label`, `opp_pen_rank`, `opp_pen_label_rank`, `pp_unit_key` | | Copied from the player row |
| `prot_required` | bool | True exactly when `side == "yes"` |
| `flags` | array of `PROT_REQUIRED`, `S2_YES_FLOOR_PP_PRODUCER`, `PP_EXPOSED_NO`, `WIDE_QUOTE`, `QUOTE_AFTER_START`, `NO_FEATURE_JOIN` | |
| `advice` | `"log_only"` | Constant |

### 9.4 Post-mortem row

The settled leg row plus `post_mortem_tag`: `null` (won), `PP_DRIVEN` (lost NO; points minus power-play points would have stayed under the rung), `EVEN_STRENGTH` (lost NO otherwise), `YES_MISS_NO_PP_POINT` (lost YES with no power-play point), `YES_MISS`. Known gap: `postmortem_2026-12-26.jsonl` carries the short field names of the graded-leg table (`leg`, `pl`, `tm`, `sd`, `th`, `ask`, `ypts` = points, `yppp` = power-play points, `w` = won, `p_ppp1`) and the leg schema tag. A production version should rename to the section 9.3 names and tag `cla245.nhl07.pm.v1`, as the sibling prototypes do.

## 10. Consumer contract

| Reader | May read | Must not do |
|---|---|---|
| Kalshi parlay builder | Leg rows, for logging beside each candidate | Select, drop, re-rank or re-price on any field. Protected Picks stays enabled; `prot_required` restates that `*PROT` is mandatory on every YES player prop |
| Dabble 16-leg builder | Player rows (`S1_OPP_LOW_PEN`, `opp_pen_label_rank`) | Change which 16 legs are chosen. The slip stays at exactly 16 legs; S1 is logged, not applied |
| Pre-bet audit | Leg rows; count of `PP_EXPOSED_NO` legs per `pp_unit_key`; `WIDE_QUOTE`; `QUOTE_AFTER_START`; `state_through` | Block a ticket on a power-play field. `WIDE_QUOTE` and `QUOTE_AFTER_START` restate existing rules |
| Post-mortem | Stage E tags | Feed tags back into selection |

Reader pseudocode:

```
rows = read_jsonl("shadow_legs_nhl07_<slate>.jsonl")
for leg in ticket.legs where leg.sport == "NHL" and leg.market == "player_points":
    r = rows.get(leg.leg_id)
    if r is None or not r.joined:                 log("NO_FEATURE_JOIN"); continue
    assert r.acted_on is False and r.stake_usd == 0 and r.advice == "log_only"
    assert r.prot_required == (r.side == "yes")   # *PROT on every YES prop
    if r.slate_date <= player_row(r).state_through: reject_feed("state is not strictly earlier")
    audit_log(leg, r.flags, r.p_pp_point, r.opp_pen_rank, r.pp_unit_key)
stacks = group(rows on ticket by pp_unit_key where "PP_EXPOSED_NO" in flags and rung == 2)
audit_log("pp_unit_stacks", {k: len(v) for k, v in stacks if len(v) >= 2})
# no branch above changes a leg, a price or a stake
```

Daily builder pseudocode (the jq stages and the Python port follow this):

```
games = stage_a(pbp files) + stage_a3(stage_a2(espn summaries), nhl box)   # fallback only where pbp is missing
state = empty
for date in sorted(dates of games before slate_date):
    L = league_means(state, date)                  # cumulative and trailing 30 days
    emit features for every game and skater on date using state    # nothing from date itself
    state = update(state, games on date)
emit slate rows from state; build ranks from state; write shadow rows; join last pre-game quotes
```

## 11. Promotion and kill criteria

Status against the criteria frozen in CLA-155 section 12 (legs dated after Dec 22, quotes under 5c wide, date-clustered errors):

| Item | Promote when | Kill when | Status after this run |
|---|---|---|---|
| S1 on Dabble Less legs | 150+ flagged and 150+ unflagged legs; flagged − unflagged hit rate ≥ +8 points, z ≥ 2.0, same sign in both halves; and on Kalshi NO legs low-third − high-third hit − ask ≥ +3 points over 4,000+ legs | difference under +4 points after 150 flagged legs | 0 new Dabble NHL legs. Kalshi: 282 of 4,000 legs, one date, wrong sign (−16.5 ± 3.7). Open; evaluate on `opp_pen_label_rank` from here |
| S2 on `*PROT` YES 1+ floors | 300+ real YES legs; flagged hit − ask ≥ +2.0, z ≥ 2.0; unflagged ≤ 0; Brier against the ask better with z ≥ 2.0 | flagged hit − ask ≤ 0 after 200 flagged legs | 7 YES legs on Dec 26, 3 today. Open |
| Any probability adjustment | Brier gain against the ask ≥ 0.0005, z ≥ 2.0, 5,000+ legs over 40+ dates, same sign in three of four blocks | not met by 10,000 legs | None proposed; 282 legs on one date |
| Post-mortem tags | reproduce 128 of 361 on the Dec 3–21 panel | counts differ by more than 2 | **Met** (128 of 361). Adopt as annotation |
| Vendor GAR fields | not eligible | | Unchanged |

Added by this prototype:

| Item | Promote when | Kill when | Status |
|---|---|---|---|
| Same-unit stack warning in the pre-bet audit (two or more `PP_EXPOSED_NO` NO 2+ legs sharing a `pp_unit_key`) | 1,500+ both-exposed pairs on 30+ dates after Dec 26; both − neither residual correlation ≥ +0.08 with jackknife z ≥ 2.0; same sign in both halves | difference under +0.04 after 1,500 pairs | 62 pairs on one date after the cut; all-date z 1.8 and fading |
| Feed health | Stage A parity holds on each new play-by-play batch; fallback PP-creating weight equal on 99%+ of shared team-games; `p_pp_point` within 1.5 points of realised over the trailing 30 days | two consecutive 30-day windows outside 1.5 points: readers switch to `p_pp_point_drift_adj` and the shrinkage is re-examined | Dec 10–22 gap 1.9 points; Dec 26 gap −0.4. One window outside |
| Python port | `--selftest` and all 27 unit tests pass against the jq goldens | | Not run |

## 12. What this means by ticket type

- **90%+ legs.** No change. On 99 Dec 26 NO legs at 90c+ the three losses were all even-strength; the low-penalty-opponent contrast is −2.0 ± 3.4.
- **Protected star floors (`*PROT` YES).** No change to selection. `*PROT` stays mandatory on every YES player prop and Protected Picks stays enabled on every Kalshi parlay; the leg row restates it. S2 is logged on two legs today and proves nothing yet.
- **NO ceilings.** No veto and no boost. `PP_EXPOSED_NO` describes the route by which a ceiling would break, and the ask already prices that route. If a safer ceiling rung is at its exposure cap, switch to a different player; a power-play label never justifies a tighter rung. When switching, `pp_unit_key` shows whether the replacement shares a power-play unit with a leg already on the ticket.
- **Right-tail breakouts.** No flag. Power-play producers reach 2+ and 3+ more often and are priced for it (NO 2+ asks run 92c to 73c across exposure bins).
- **Independent tail-total and spread boosters.** No filter. Game power-play goal probabilities have no skill over the base rate, and high expected power-play scoring did not raise the rate of 10+ goal games.
- **Dabble 16-leg slips.** Always exactly 16 legs. S1 stays a logged tie-break candidate with no forward sample.
- **Combo multiplier efficiency.** Unaffected. Same-team NO pairs are correlated at 0.12 to 0.23 with or without power-play exposure.
- **Stakes.** This feed moves $0 on every ticket; every row says `stake_usd: 0`.

## 13. Limits

- One forward slate (Dec 26, 11 games). Its contrasts are dominated by two games.
- Play-by-play on disk ends Dec 22. From then on the state depends on the ESPN fallback, which uses the official power-play goal label (2% more goals) and estimated power-play seconds (r 0.979).
- The Python port is unexecuted. The saved `.jq` files were transcribed from the executed one-line programs and could not themselves be run here.
- The 0.20 exposure cut was chosen in this study and examined on the Dec 3–21 legs, so section 7.3–7.4 results at that cut are in-sample descriptions; Dec 26 is the only unseen data.
- The lowest probability bin is biased high by 1.4 points; the feed is not a pricing model for fourth-line skaters.
- The tracker logs few YES points legs, so S2 cannot fill its sample without logging the YES side of every 1+ market.
- Unresolved names (one skater on Dec 26) are dropped from the state for that game.

## 14. Files

All under `research/claude_architect/reports/CLA-245_scripts/`; `README.md` there has the run order, row shapes, helper programs and traps.

- Programs: `stage_a_pp_events.jq`, `stage_a2_espn_adapter.jq`, `stage_a3_resolve_ids.jq`, `stage_b_asof_state.jq`, `stage_c_shadow.jq`, `stage_d_leg_flags.jq`, `stage_e_postmortem.jq`; `nhl_pp_value.py`, `test_nhl_pp_value.py` (unexecuted).
- Shadow outputs: `shadow_nhl07_2026-12-27.jsonl` (330 rows), `shadow_legs_nhl07_2026-12-27.jsonl` (108), `postmortem_2026-12-26.jsonl` (292).
- Intermediate: `stage_a_games.jsonl` (600), `stage_a2_espn.jsonl` (317), `box_2026-12-26.jsonl` (11), `stage_a_dec26.jsonl` (11), `targets_slate_2026-12-27.jsonl` (323), `stage_b_asof.jsonl` (22,937), `trk_pts_last.jsonl` (407), `fwd26_legs.jsonl` (299).
- Results: `res_V1_parity_cla155.json`, `res_V2_espn_vs_pbp.json`, `res_C1_pp_point_calibration.json`, `res_C1b_drift_scaling.json`, `res_C2_game_pp_goal_calibration.json`, `res_H1_dec26_legs.json`, `res_H2_dec26_contrasts.json`, `res_A1_pp_risk_on_real_legs.json`, `res_A2_pp_unit_pairs.json`, `res_A2b_pair_jackknife.json`.
- Tests: `tests/` (7 fixtures, 7 goldens, `assertions.jq`, `assertions_result.json`).
