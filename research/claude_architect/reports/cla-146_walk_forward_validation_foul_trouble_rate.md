# CLA-146 — Walk-forward validation: foul-trouble rate (catalog NBA-09)

Worker 8, 2026-12-26. Research only. Nothing in production was read beyond three `grep` lines, and nothing was edited, placed, committed or pushed. No SQLite file was opened.

## 1. Verdict

**Reject foul-trouble rate as a pre-game input for every leg type in the brief. Keep one thing: a post-mortem tag.**

| Use in the brief | Verdict | Evidence in one line |
|---|---|---|
| 90%+ YES floors (veto or haircut on foul-prone players) | **Reject** | 772 real Kalshi legs: flagged legs hit 93.0% at a 92.5¢ ask, unflagged 91.1% at 92.4¢. The flag points the wrong way (+1.8 points, SE 2.5). Walk-forward Brier gets worse by 0.0006 (SE 0.0003) |
| Protected (*PROT) star floors | **Reject** | 1,516 star player-games: floor-miss and minutes-shortfall rates are flat across foul-rate terciles. Placed *PROT legs join on one usable slate only, so they add no test |
| NO ceilings (tilt toward foul-prone players) | **Reject** | 2,109 real legs: flagged minus unflagged −0.7 points (SE 1.2). Walk-forward Brier worse by 0.0010 (SE 0.0003) |
| Right-tail breakouts | **Reject; one shadow note** | Foul-prone starters break out slightly *more* often (+2.9 to +3.4 points, z 1.5 to 1.9), the opposite of a ceiling helper. Not confirmed on real NO points legs |
| Tail-total and spread boosters | **Reject** | 588 + 588 walk-forward tail legs: team whistle index moves hit-minus-model by +0.8 (SE 2.9) and −0.8 (SE 4.0) points |
| Dabble 16-leg accuracy | **Reject** | 260 matched legs; 46 flagged unders hit 54.3% against a 64.1% model. z about −1.3, wrong direction for an under tilt |
| Combo multiplier efficiency | **No gain, some cost** | A veto would remove 26% of 90%+ YES candidates for no accuracy gain |
| Pre-bet audit | **Do not add a check** | Nothing above survives |
| Post-mortem audit | **Keep as a descriptive tag** | A foul-trouble event accompanies 9 of 65 missed 90%+ YES legs; about 2 of the 65 are in excess of what the no-event miss rate predicts |

The feature does what its name says and no more. A player's earlier foul-trouble rate predicts tonight's foul trouble out of sample (Brier −0.0019, SE 0.0005, 32 test dates). The event itself costs a regular starter 1.8 minutes and moves 10th-percentile floor misses by −1.4 (points), +2.8 (rebounds) and +0.3 (assists) points. A ten-point pre-game swing in the chance of an event that moves a leg by two or three points is a quarter of a point on the leg, which is below the 1¢ price tick and far below what this sample can detect.

This agrees with the three earlier looks (CLA-021 §11 item 6, CLA-067 §4–5, Freebuff FBQ-164). What is new here: the catalog's exact event definition with a benching-response term, a prior-season shrinkage target, NO ceilings, tail totals, Dabble legs, placed *PROT legs, and a real-leg panel that runs through Dec 25.

## 2. What was run, and what was not

- **Run:** every number below comes from single-line `jq` programs executed this session on files inside the repo. Programs and field guides are in `research/claude_architect/reports/CLA-146_scripts/README.md`.
- **Not run:** Python and DuckDB are refused in this runner. The Python prototype beside this report (`CLA-146_scripts/cla146_foul_trouble_shadow.py`) was written but never executed.
- **One job stopped:** the first walk-forward logistic ablation on player-games (14 weights, 8 targets) hit the 10-minute background cap and produced nothing. A lighter version (9 weights, 5 targets) was relaunched and finished; it is §6.4. §6.3 answers the same question for all 8 targets with a cheaper walk-forward test.
- **Scope by sport:** foul trouble exists only in basketball. NBA is tested here. NCAAB is covered by reference (§11). NFL, NCAAF, NHL and MLB have no analogue of a personal-foul disqualification count and are out of the feature's reach, not skipped.

## 3. Data

| Source | Rows used | Dates | Role |
|---|---:|---|---|
| `CLA-058_scripts/pg2.jsonl` + `box_full.jsonl` (ESPN box, 344 games, about 75% of games played) | 6,667 player-team-games, 5,221 played | slate dates 2026-10-29 to 2026-12-25 (40) | outcomes, minutes baseline, floor rungs, complete foul history |
| `CLA-033_scripts/pq_2026_27.jsonl` (play-by-play fouls by period, with foul and substitution times) | 7,631 | same | foul-trouble events and benching response |
| `CLA-033_scripts/pq_2025_26.jsonl` | 26,821 player-games | 2025-26 | prior-season shrinkage target only |
| `CLA-085_scripts/nba_teambox_raw.jsonl` | 344 games | same | team fouls committed, drawn, free-throw attempts |
| `CLA-053_scripts/nba_panel_box.jsonl` (real Kalshi NBA player legs, last pre-tip quote, production calibrated probability) | 13,215 legs; 10,532 joined to a box row | Dec 3 to Dec 25 (17) | real-leg test |
| `CLA-102_scripts/prot_yes_joined.jsonl` (placed *PROT YES legs) | 376; 205 graded and joined | Dec 21, 22, 23, 25 | protected-floor check |
| `CLA-085_scripts/nba_wf_legs.jsonl` (walk-forward tail-total legs) | 588 NO-over, 588 YES-over | 23 test dates | tail-total test |
| `CLA-088_scripts/legs_u.jsonl` (graded Dabble legs) | 476 graded NBA; 260 joined | 20 dates | Dabble check |

Checks that passed:

- The as-of history count equals the source's own "earlier games played" on all 6,667 rows. (A first build accumulated history from `pg2.jsonl`, which starts at each player's sixth game, and failed this check on every row. It was rebuilt from the complete box file before any analysis.)
- Play-by-play fouls by period sum to the box total on 5,083 of 5,221 played rows (97.4%).
- 551 foul-trouble events among 5,221 played player-games (10.6%). A substitution out follows within 120 seconds on 428 of 551 (77.7%), in line with the 72–79% Freebuff reported.

Limits to keep in mind: one season, 40 slate dates of box data with a hole from Nov 18 to Nov 30 and no games for Dec 9 or Dec 22 to 24 (one walk-forward block spans the November hole), real legs on 15 to 17 dates in one month, and a name-based join that drops 20% of legs.

## 4. Feature definitions

All features use only games that tipped before the game being predicted, in the same season, except the prior-season shrinkage target.

**Event (realised, per player-game).** `FT = (fouls in Q1 ≥ 2) or (fouls in Q1 + Q2 ≥ 3)`. This is the catalog's "2 fouls in Q1 or 3 by halftime". Technicals and the duplicate offensive-foul turnover play are excluded.

**Features (per player, as of tip).**

| Name | Definition |
|---|---|
| `pf36` | `36 × (Σ fouls + 100 × L) / (Σ minutes + 100)`; `L` = league fouls per minute over all earlier slate dates |
| `ftr` | `(earlier FT games + 10 × p0) / (earlier games + 10)` |
| `p0` | `(2025-26 FT games + 20 × 0.0910) / (2025-26 games + 20)`; 0.0910 is the 2025-26 league FT rate |
| `ftrl` | `ftr` with the as-of current-season league rate in place of `p0` |
| `bc` (benching cost) | (mean of minutes minus 10-game baseline in earlier FT games) minus (the same in earlier non-FT games), times `k / (k + 4)` for `k` earlier FT games |
| `p5r` | shrunk share of earlier games with 5+ fouls |
| `O.fd` | opponent's fouls drawn per game in its earlier games |
| `W` (game) | expected total fouls: mean of both teams' earlier (committed + drawn) per game |
| `FT_idx` (game) | sum of both teams' earlier free-throw attempts per game |

**Flags tested.** `ftr ≥ 0.15` (top tercile), `pf36 ≥ 3.6`, `ftr ≥ 0.15 and O.fd ≥ 21`, `bc ≤ −2 with 2+ earlier FT games`. The tercile cuts for `ftr` (0.08 and 0.15) and `pf36` (2.7 and 3.5) were fixed from the feature distribution before any leg outcome was tabulated. The whistle-index terciles in §9 use full-sample cut points (a look-ahead on the thresholds only, not on the features).

## 5. Does the rate predict tonight's foul trouble? Yes

Rotation regulars (10-game minutes baseline ≥ 20, no missed game just before, not a new team): 3,067 player-games, 40 dates, base rate 11.9%.

| `ftr` bucket | n | Mean forecast | Realised FT rate |
|---|---:|---:|---:|
| below 0.05 | 603 | 3.2% | 5.8% |
| 0.05 to 0.08 | 496 | 6.5% | 9.9% |
| 0.08 to 0.11 | 546 | 9.5% | 10.1% |
| 0.11 to 0.15 | 522 | 12.9% | 11.9% |
| 0.15 to 0.20 | 419 | 17.2% | 14.6% |
| 0.20 and above | 481 | 25.4% | 21.4% |

| `pf36` bucket | n | Realised FT rate |
|---|---:|---:|
| below 2.0 | 65 | 4.6% |
| 2.0 to 2.5 | 399 | 5.3% |
| 2.5 to 3.0 | 788 | 10.2% |
| 3.0 to 3.5 | 885 | 11.5% |
| 3.5 to 4.2 | 675 | 15.0% |
| 4.2 and above | 255 | 22.8% |

- The ordering is monotone and spans a factor of 3.7 between the end buckets. The raw `ftr` is too spread out: realised rates follow roughly `0.036 + 0.70 × ftr` (a line through the end buckets, in sample, descriptive only).
- Prior-season rate carries over: players under 4% last season realised 7.5% (361 player-games); players at 18%+ realised 21.0% (396).
- Position: centres 13.4%, forwards 13.2%, guards 10.6%.
- Opponent foul-drawing does not help. Against opponents drawing 21+ fouls a game the FT rate is 12.8% against 11.6% otherwise (+1.2 points, SE 1.7).
- Brier, whole panel: as-of league constant 0.1050, `ftr` 0.1037, `ftrl` 0.1040. Paired difference `ftr` minus constant −0.0012 (SE 0.0010, clustered on 40 slate dates).
- Walk-forward (§6.3 design, 2,444 test player-games, 32 test dates): expanding tercile rates of `ftr` beat the expanding constant by **−0.0019 (SE 0.0005)**; `pf36` terciles by −0.0014 (SE 0.0005).

So the feature is a valid forecast of the event. The rest of the report asks whether the event matters to a leg.

## 6. Does it move minutes, floors or breakouts?

### 6.1 What a realised foul-trouble game does (perfect foresight)

Regular starters (baseline ≥ 24 minutes, started tonight): 1,996 player-games. States are assigned in the order shown, first match wins. Floor rungs are each player's rolling 10th and 25th percentile from his previous 20 games.

| Foul state | n | Minutes vs baseline | Minutes < 80% of baseline | Out within 120 s | First-half bench after trigger | Points < 10th pct rung | Rebounds < 10th | Assists < 10th | Points ≥ 1.5 × earlier mean |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| none of the below | 1,603 | +0.52 | 9.7% | | | 11.7% | 8.4% | 6.7% | 14.3% |
| 2+ in Q1 | 129 | −1.17 | 14.0% | 76.7% | 6.6 min | 11.6% | 10.9% | 5.4% | 8.3% |
| 3+ by half (not 2 in Q1) | 100 | −0.90 | 12.0% | 84.0% | 2.8 min | 9.0% | 12.0% | 9.0% | 11.5% |
| 4+ through Q3 only | 68 | +0.24 | 14.7% | | | 16.2% | 10.3% | 4.4% | 15.9% |
| 5 at the final only | 60 | +1.87 | 6.7% | | | 5.0% | 6.7% | 11.7% | 14.3% |
| fouled out (any path) | 36 | −0.68 | 16.7% | | | 2.8% | 16.7% | 13.9% | 5.9% |

| Catalog event | n | Minutes vs baseline | Minutes < 80% | Points < 10th | Rebounds < 10th | Assists < 10th | Points ≥ 1.5 × mean |
|---|---:|---:|---:|---:|---:|---:|---:|
| FT game | 237 | −1.20 | 14.3% | 10.1% | 11.4% | 7.2% | 9.8% |
| not an FT game | 1,759 | +0.56 | 9.8% | 11.5% | 8.6% | 6.9% | 14.2% |
| difference | | **−1.76 min** | +4.5 pts | −1.4 pts | +2.8 pts | +0.3 pts | −4.4 pts |

Reading:

- Coaches react fast (three in four starters sit within two minutes) but the sit is short, and most of the minutes come back. Net cost: 1.8 minutes.
- The points floor is not hurt at all. Rebound floors lose about 3 points of hit rate. Foul-outs are 1.8% of starter games.
- Even with perfect foresight of the event, a 90% floor would move by about three points at most. The pre-game feature only shifts the *chance* of the event by ten points (§6.2), so the expected pre-game effect is about 0.3 points on rebound floors and nothing on points.

The breakout column uses players averaging 8+ points. Later sections use a stricter breakout proxy, points ≥ 1.5 × earlier mean + 2.

### 6.2 Star floors by as-of foul-trouble rate

Players who started 70%+ of their last 10, no gap, not a new team. 40 slate dates.

**Stars, baseline ≥ 28 minutes (1,516 player-games):**

| `ftr` tercile | n | Mean `ftr` | Realised FT | Minutes vs baseline | Minutes < 80% | Points < 10th | Rebounds < 10th | Assists < 10th | Any stat < 25th | Points breakout | Rebound breakout |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| low (< 0.08) | 538 | 0.049 | 6.9% | −0.08 | 8.7% | 12.5% | 10.6% | 6.5% | 50.0% | 6.3% | 2.6% |
| mid | 527 | 0.111 | 11.6% | −0.35 | 12.5% | 11.6% | 9.1% | 7.6% | 52.0% | 7.0% | 3.4% |
| high (≥ 0.15) | 451 | 0.216 | 16.9% | +0.16 | 9.8% | 11.8% | 8.9% | 8.4% | 49.4% | 9.5% | 2.9% |

Flag `ftr ≥ 0.15` against the rest, difference in rate (slate-date-clustered SE):

| Outcome | Flagged | Not flagged | Difference (SE) |
|---|---:|---:|---:|
| Minutes < 80% of baseline | 9.8% | 10.6% | −0.9 (1.8) |
| Points < 10th pct rung | 11.8% | 12.0% | −0.3 (2.0) |
| Rebounds < 10th pct rung | 8.9% | 9.9% | −1.0 (1.6) |
| Assists < 10th pct rung | 8.4% | 7.0% | +1.4 (1.7) |
| Any of the three < 25th pct rung | 49.4% | 51.0% | −1.5 (3.0) |
| Points breakout | 9.5% | 6.7% | +2.9 (1.9) |
| Rebound breakout | 2.9% | 3.0% | −0.1 (0.8) |

**All regular starters, baseline ≥ 20 (2,054 player-games):** minutes shortfall +0.3 (SE 1.6), rebound floor miss −1.3 (1.2), any 25th-percentile miss −1.7 (2.3), points breakout +3.4 (1.8). By `pf36` tercile the points-breakout rate runs 7.7%, 8.6%, 15.9%.

No floor outcome moves with the flag. The only consistent pattern is the opposite of a ceiling helper: foul-prone starters reach their points right tail a little more often. That fits who they are (physical, high-usage players) rather than anything about whistles. It stays a shadow note because it is z 1.5 to 1.9 on two overlapping samples and is not seen on real NO points legs (§7.2).

### 6.3 Walk-forward test on player-games

Design: regulars (baseline ≥ 20), slate dates cut into five chronological blocks. Block 0 (Oct 29 to Nov 6, 623 rows) trains only. For each later block, every rate is estimated on all earlier blocks and scored on that block. Baseline: the expanding overall rate. Challenger: the expanding rate inside each tercile of the as-of feature, shrunk to the overall rate with 50 pseudo-observations. Test blocks: Nov 7–14 (651), Nov 15–Dec 5 (546), Dec 6–14 (611), Dec 15–25 (636).

| Target | Test n | Rate | Brier, constant | Brier, `ftr` terciles | Δ (SE) | Brier, `pf36` terciles | Δ (SE) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Foul-trouble event tonight | 2,444 | 11.4% | 0.1012 | 0.0993 | **−0.0019 (0.0005)** | 0.0998 | −0.0014 (0.0005) |
| Minutes < 80% of baseline | 2,444 | 15.7% | 0.1325 | 0.1326 | +0.0001 (0.0002) | 0.1323 | −0.0002 (0.0002) |
| Points < 10th pct rung | 2,444 | 10.9% | 0.0975 | 0.0975 | 0.0000 (0.0002) | 0.0977 | +0.0001 (0.0001) |
| Rebounds < 10th pct rung | 2,444 | 9.0% | 0.0823 | 0.0826 | +0.0003 (0.0002) | 0.0825 | +0.0001 (0.0001) |
| Assists < 10th pct rung | 2,444 | 6.2% | 0.0585 | 0.0586 | +0.0001 (0.0001) | 0.0587 | +0.0002 (0.0001) |
| Any stat < 25th pct rung | 2,444 | 46.5% | 0.2498 | 0.2504 | +0.0005 (0.0003) | 0.2512 | +0.0014 (0.0007) |
| Points breakout | 2,444 | 11.4% | 0.1009 | 0.1009 | +0.0001 (0.0002) | 0.1005 | −0.0003 (0.0002) |
| Rebound breakout | 2,444 | 4.2% | 0.0404 | 0.0405 | +0.0001 (0.0001) | 0.0405 | +0.0001 (0.0001) |

Standard errors are clustered on 32 test slate dates. The feature forecasts its own event and nothing downstream of it.

### 6.4 Walk-forward logistic ablation on player-games

Same rows and blocks as §6.3. Base model: logistic on six weights (intercept, minutes baseline, minutes SD, baseline minus last-three mean, regular starter, centre). Challenger: the same plus `ftr`, `pf36` and opponent fouls drawn (standardised and clipped). Ridge 1, five Newton steps, weights fitted on earlier blocks only.

| Target | Test n | Brier, constant | Brier, base | Brier, + foul | Δ foul vs base (SE) | Last-fold weights (`ftr`, `pf36`, opp. drawn) |
|---|---:|---:|---:|---:|---:|---|
| Foul-trouble event tonight | 2,444 | 0.1012 | 0.1011 | 0.0990 | **−0.0021 (0.0007)** | +0.20, +0.26, +0.16 |
| Minutes < 80% of baseline | 2,444 | 0.1325 | 0.1241 | 0.1246 | +0.0005 (0.0003) | −0.13, +0.12, +0.02 |
| Rebounds < 10th pct rung | 2,444 | 0.0823 | 0.0825 | 0.0828 | +0.0003 (0.0001) | −0.06, 0.00, +0.07 |
| Any stat < 25th pct rung | 2,444 | 0.2498 | 0.2488 | 0.2492 | +0.0005 (0.0004) | −0.03, −0.03, +0.03 |
| Points breakout | 2,444 | 0.1009 | 0.0997 | 0.1002 | +0.0005 (0.0003) | +0.10, −0.02, −0.12 |

Same answer as §6.3 with a real minutes baseline underneath. The foul features improve the forecast of the event (z about −3) and make every downstream forecast slightly worse. The base model itself is doing work on minutes shortfalls (0.1325 to 0.1241), so the null is not a dead test.

Run note: the first version of this ablation (14 weights, 8 targets) was stopped at the 10-minute background cap with no output. The table above is the lighter relaunch, which finished. Points and assists floor targets were dropped from it to fit the cap; §6.3 covers them.

## 7. Real Kalshi legs at 90¢ and above

Panel: last pre-tip quote per leg, Dec 3 to Dec 25. Filters: joined to a played box row, quote width under 5¢ (wider quotes overstate hit rates, per the CLA-125 finding), ask ≥ 0.90, player did not miss the previous team game. 772 YES legs (15 dates, 518 player-games, 65 misses) and 2,109 NO legs.

### 7.1 Bucket tables

| Class | `ftr` tercile | n | Mean ask | Production cal. p | Hit rate | Hit − ask | Brier (ask) | Brier (cal. p) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| YES ≥ 90¢ | low | 283 | 92.4 | 91.9 | 91.2% | −1.2 | 0.081 | 0.081 |
| | mid | 289 | 92.4 | 91.9 | 91.0% | −1.4 | 0.081 | 0.081 |
| | high | 200 | 92.5 | 92.1 | 93.0% | +0.5 | 0.065 | 0.065 |
| | all | 772 | 92.4 | 92.0 | 91.6% | −0.8 | 0.077 | 0.077 |
| NO ≥ 90¢ | low | 815 | 93.8 | 93.3 | 93.6% | −0.2 | 0.059 | 0.059 |
| | mid | 741 | 93.7 | 93.2 | 93.1% | −0.5 | 0.063 | 0.063 |
| | high | 553 | 93.8 | 93.3 | 92.8% | −1.0 | 0.067 | 0.066 |
| | all | 2,109 | 93.7 | 93.3 | 93.2% | −0.5 | 0.063 | 0.062 |

By market, hit rate against mean ask, by `ftr` tercile (n in brackets):

| Market | Side | Low | Mid | High |
|---|---|---|---|---|
| Points | YES | 93.2% vs 91.6 (44) | 85.2% vs 91.5 (54) | 89.3% vs 91.9 (28) |
| Rebounds | YES | 92.0% vs 92.5 (112) | 90.7% vs 92.1 (107) | 94.9% vs 92.5 (98) |
| Assists | YES | 89.3% vs 93.5 (84) | 95.1% vs 93.8 (82) | 86.4% vs 93.6 (44) |
| Threes | YES | 90.7% vs 91.0 (43) | 91.3% vs 91.5 (46) | 100% vs 91.6 (30) |
| Points | NO | 93.3% vs 93.2 (193) | 90.4% vs 93.3 (177) | 93.6% vs 93.6 (156) |
| Rebounds | NO | 93.1% vs 94.1 (202) | 96.8% vs 93.8 (185) | 91.5% vs 93.8 (118) |
| Assists | NO | 90.6% vs 94.0 (170) | 92.6% vs 94.1 (163) | 93.8% vs 94.7 (130) |
| Threes | NO | 96.4% vs 93.9 (250) | 92.6% vs 93.5 (216) | 91.9% vs 93.1 (149) |

No market shows a monotone pattern across terciles on either side.

### 7.2 Flag contrasts

Difference in (hit − ask), flagged minus unflagged, in points, with SE clustered on leg date. Flagged n in brackets.

| Class | `ftr ≥ 0.15` | `pf36 ≥ 3.6` | `ftr ≥ 0.15` and opponent draws 21+ | Benching cost ≤ −2 | Realised FT game | Realised 5+ fouls |
|---|---|---|---|---|---|---|
| YES, all (772) | +1.8, SE 2.5 (200) | +3.9, SE 2.3 (114) | −0.3, SE 2.6 (127) | +1.8, SE 3.6 (56) | −2.4, SE 2.0 (83) | −4.9, SE 4.3 (61) |
| YES, points (126) | +0.2, SE 7.1 (28) | 9 legs | +0.6, SE 6.2 (19) | 9 legs | −4.6, SE 8.7 (13) | −9.7, SE 12.8 (10) |
| YES, rebounds (317) | +3.4, SE 3.2 (98) | +1.9, SE 2.6 (80) | −0.3, SE 3.6 (65) | +4.6, SE 3.3 (27) | −6.8, SE 4.1 (43) | −2.8, SE 5.2 (30) |
| YES, assists (210) | −5.8, SE 4.8 (44) | +5.3, SE 5.7 (20) | −6.6, SE 5.7 (26) | +3.3, SE 7.3 (14) | +2.1, SE 7.8 (15) | −11.0, SE 12.2 (15) |
| YES, threes (119) | +8.6, SE 2.6 (30) | 5 legs | +7.2, SE 2.2 (17) | 6 legs | +7.5, SE 2.3 (12) | 6 legs |
| NO, all (2,109) | −0.7, SE 1.2 (553) | −1.5, SE 1.2 (535) | −0.8, SE 0.8 (367) | +1.7, SE 1.5 (156) | +1.2, SE 1.6 (237) | −0.2, SE 2.0 (183) |
| NO, points (526) | +1.4, SE 2.3 (156) | −0.4, SE 1.6 (166) | −0.5, SE 2.8 (103) | −0.4, SE 4.4 (40) | +2.2, SE 2.5 (70) | −0.2, SE 3.8 (52) |
| NO, rebounds (505) | −3.2, SE 2.7 (118) | +0.2, SE 2.9 (97) | −2.0, SE 2.6 (78) | −0.3, SE 4.3 (33) | +0.7, SE 3.5 (48) | +1.6, SE 3.8 (38) |
| NO, assists (463) | +1.6, SE 1.5 (130) | −0.2, SE 2.5 (122) | +0.6, SE 2.4 (87) | +5.7, SE 3.1 (38) | +4.4, SE 2.5 (54) | +0.6, SE 2.5 (41) |
| NO, threes (615) | −2.1, SE 2.3 (149) | −4.5, SE 2.7 (150) | −1.1, SE 2.1 (99) | +1.9, SE 3.3 (45) | −1.9, SE 4.0 (65) | −1.8, SE 3.7 (52) |

Reading:

- **YES floors.** The pre-game flags lean positive, not negative: foul-prone players' floors hit at least as often as their asks. A veto would have removed 200 legs that hit 93.0% and kept 572 that hit 91.1%.
- **NO ceilings.** No flag helps. The largest cell, `pf36 ≥ 3.6` on threes, is −4.5 points against the tilt (z −1.7).
- **Realised events** (the last two columns) are what perfect foresight would be worth: −2.4 points on YES floors, −6.8 on rebound floors, +1.2 on NO ceilings. All within two SE of zero on 43 to 237 legs.
- **The threes row** (30 of 30 flagged YES legs hit, from 30 different player-games) is the one cell beyond three SE. Its SE is understated because a 100% cell has no within-cell variance: thirty straight hits at a 91.6¢ ask happen 7% of the time with no effect at all (0.916^30). It is also one of 40 pre-game contrasts in this table. It is not a finding.
- **Sign by date.** The flagged-minus-unflagged gap on YES legs is positive on 8 of the 14 dates that have flagged legs and negative on 6; on NO legs positive on 8, negative on 6, level on 1. The four dates with the most flagged YES legs (21 to 38 each) are all slightly negative. There is no stable sign to build on. Flagged YES legs come from 48 players and 142 player-games; flagged NO legs from 68 players and 249 player-games.

### 7.3 Walk-forward on real legs

Design: leg dates cut into four chronological blocks; block 0 trains only. Base model: logistic on the logit of the ask. Challenger: the same plus `ftr`, `pf36`, benching cost and opponent fouls drawn (standardised and clipped; ridge 1). Each test block is scored with weights fitted on earlier blocks only. 11 test dates.

| Class | First train n | Test n | Hit | Mean ask | Brier, raw ask | Brier, production cal. p | Brier, recalibrated ask | Brier, + foul features | Δ foul vs recalibrated (SE) | Δ foul vs raw ask (SE) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| YES ≥ 90¢ | 107 | 665 | 91.3% | 92.4 | 0.0795 | 0.0794 | 0.0798 | 0.0804 | +0.0006 (0.0003) | +0.0009 (0.0006) |
| NO ≥ 90¢ | 350 | 1,759 | 93.2% | 93.8 | 0.0631 | 0.0629 | 0.0631 | 0.0641 | +0.0010 (0.0003) | +0.0011 (0.0003) |
| YES, ask ≥ 50¢ | 556 | 2,840 | 81.6% | 82.4 | 0.1436 | 0.1436 | 0.1440 | 0.1459 | +0.0019 (0.0011) | +0.0023 (0.0011) |
| NO, ask ≥ 50¢ | 1,032 | 5,123 | 84.1% | 84.2 | 0.1257 | 0.1256 | 0.1258 | 0.1271 | +0.0013 (0.0004) | +0.0013 (0.0003) |
| YES ≥ 90¢, rebounds | 46 | 271 | 92.3% | 92.4 | 0.0712 | 0.0711 | 0.0715 | 0.0721 | +0.0006 (0.0006) | +0.0008 (0.0006) |
| NO ≥ 90¢, rebounds | 85 | 420 | 93.8% | 94.0 | 0.0583 | 0.0582 | 0.0587 | 0.0607 | +0.0020 (0.0007) | +0.0024 (0.0010) |
| YES ≥ 90¢, assists | 33 | 177 | 91.0% | 93.5 | 0.0813 | 0.0810 | 0.0815 | 0.0844 | +0.0029 (0.0014) | +0.0030 (0.0020) |
| NO ≥ 90¢, threes | 104 | 511 | 93.7% | 93.5 | 0.0579 | 0.0576 | 0.0590 | 0.0617 | +0.0027 (0.0016) | +0.0039 (0.0012) |

Positive Δ means worse. Adding the foul features makes the forecast worse in all eight classes, and by more than two SE in five. In the small classes part of that is estimation noise from a first training block of 33 to 107 legs. In the large ones (NO at 50¢+, 1,032 training legs before the first test block) it is still +0.0013 (SE 0.0004), so the features carry no information the ask lacks. Neither the raw ask nor production's calibrated probability is beaten anywhere.

## 8. Placed protected (*PROT) YES legs

376 placed *PROT legs (312 hit, 59 missed, 5 void). Only 208 join to a box row, and 189 of those are from one slate, Dec 21 (the Dec 22 and Dec 23 games are not in the summary folder).

| `ftr` tercile | n | Mean ask | Hit rate |
|---|---:|---:|---:|
| low | 76 | 87.4 | 76.3% |
| mid | 79 | 86.8 | 78.5% |
| high | 50 | 87.6 | 96.0% |

| Realised FT game | n | Mean ask | Hit rate |
|---|---:|---:|---:|
| no | 186 | 87.1 | 82.3% |
| yes | 19 | 88.4 | 78.9% |

This is one bad slate (CLA-140 found the *PROT assists misses cluster on Dec 21), so the tercile gap is a slate effect and not evidence for anything. What it does show: on the slate where protected legs failed most, foul-prone players were not the ones failing, and only 19 of 205 legs sat on a player who had a foul-trouble game. The protected-floor verdict rests on §6.2 (1,516 star player-games) and §7 (772 real YES legs).

## 9. Tail-total boosters

Game whistle index `W` (expected total fouls from both teams' earlier games) and free-throw index, for 266 games where both teams had 5+ earlier games. Mean `W` 44.2 fouls; mean free-throw index 49.9 attempts.

| `W` tercile | Games | Mean `W` | Mean closing total | Mean (final − close) | Final ≥ close + 20 | Final ≤ close − 20 |
|---|---:|---:|---:|---:|---:|---:|
| low | 88 | 42.1 | 223.0 | +0.6 | 13.6% | 9.1% |
| mid | 89 | 43.9 | 225.6 | +1.4 | 9.0% | 7.9% |
| high | 89 | 46.4 | 225.6 | 0.0 | 15.7% | 10.1% |

Against CLA-085's walk-forward tail-leg probabilities (offsets of 20, 25, 30, 35 points from the close; 147 test games, 23 test dates):

| Leg family | n | Hit | Model | High `W` (SE) | Low `W` (SE) | High free-throw index (SE) |
|---|---:|---:|---:|---:|---:|---:|
| NO on over a line far above the close (`no_over`) | 588 | 94.7% | 93.3% | +0.8 (2.9) | −0.5 (2.6) | +3.7 (2.5) |
| YES on over a line far below the close (`yes_over`) | 588 | 95.1% | 93.0% | −0.8 (4.0) | −0.6 (2.9) | −1.2 (3.4) |

Family meanings are read from the names in the CLA-085 README; the leg file was not re-derived here. Entries are the difference in (hit − model), flagged minus unflagged, in points. The closing total already carries whatever the whistle rate adds to scoring. High-whistle matchups do not push finals into either tail. The one cell above one SE (+3.7) says high free-throw matchups went *over* the far line less often, the opposite of the mechanism. Spread legs were not tested: there is no reason for a foul rate to move a margin tail, and CLA-022 already rejected referee-crew effects three times.

## 10. Dabble 16-leg slips

476 graded NBA legs; 260 join to a played box row (20 dates). `p` is the leg probability the slip was built on.

| Side | `ftr` tercile | n | Mean `p` | Hit rate |
|---|---|---:|---:|---:|
| Less | low | 77 | 62.7% | 63.6% |
| Less | mid | 64 | 61.7% | 57.8% |
| Less | high | 46 | 64.1% | 54.3% |
| More | low | 30 | 58.7% | 63.3% |
| More | mid | 30 | 57.1% | 66.7% |
| More | high | 13 | 54.9% | 61.5% |

| Side | Realised FT game | n | Mean `p` | Hit rate |
|---|---|---:|---:|---:|
| Less | no | 168 | 62.6% | 58.3% |
| Less | yes | 19 | 63.7% | 68.4% |
| More | no | 66 | 57.0% | 68.2% |
| More | yes | 7 | 63.2% | 28.6% |

- A foul-prone player's "less" legs did not hit more often. The high tercile is 9.8 points under its model on 46 legs (binomial SE 7.3, z about −1.3).
- The realised rows have the expected signs (an event helps unders and hurts overs), on 19 and 7 legs.
- 202 of the 523 Dabble NBA legs are threes and 79 are double-doubles, markets where foul trouble has the least to say.

Nothing here supports using the feature to pick or drop any of the 16 legs. Slips stay at exactly 16 legs; this feature does not enter leg selection.

## 11. Other core sports

- **NCAAB.** Not re-run. CLA-069 built foul rates per possession for 2026-27 and rejected the catalog's foul matchup (NCAAB-01) as a probability input: offence and opponent free-throw rates explain about 7% of the realised rate, with no leg effect except a team-total floor lead at z 2.3 that it kept as a shadow flag. A college player-level foul-trouble study (five fouls, 40 minutes, a harsher bench rule) would need real NCAAB player-prop legs, and none of the leg panels on disk hold them in number. Not tested, so no verdict beyond CLA-069's.
- **NFL, NCAAF, NHL, MLB.** No personal-foul count that removes a player's minutes. Not applicable.

## 12. How big could the effect be? An upper bound

Take the most favourable reading of every number above.

1. Between the high and low `ftr` terciles, a star's chance of a foul-trouble game differs by 16.9% − 6.9% = 10.0 points.
2. A realised foul-trouble game moved real 90%+ YES legs by −2.4 points (rebounds −6.8).
3. Expected pre-game shift on a leg: 0.100 × 2.4 = **0.24 points** (rebounds: 0.68 points).

That is a quarter of one 1¢ price tick. To confirm a 0.24-point difference at a 92% hit rate with z = 2 needs about 102,000 legs in each arm (rebounds at 0.68 points: about 12,700). The panel has 772.

In dollar terms: an eight-leg combo of 92% legs wins 51.3% of the time. If every one of the eight legs could be swapped from a high-tercile player to a low-tercile one at the same price, and the bound held, the win chance would rise to 52.4%. On a $25 ticket with a fair payout of $48.71 that is worth at most $0.53 per ticket, before the cost of the swaps. The measured effect on real legs has the opposite sign, so the realistic value is $0.00.

**Multiplier efficiency.** The flag covers 26% of 90%+ YES candidates (200 of 772) and 26% of NO candidates (553 of 2,109). Vetoing them shrinks the pool by a quarter for no hit-rate gain and would force more same-price substitutions. Under the standing exposure rule (when a safer ceiling rung is at its cap, switch to a different player and never drop to a tighter rung), foul rate must not be used to choose the replacement player; it does not rank them.

## 13. Auditing: what to keep

**Pre-bet.** No new check. A foul-rate warning would fire on a quarter of all candidate legs and those legs hit slightly more often than the rest.

**Post-mortem.** Add a descriptive tag. Among the 772 real 90%+ YES legs:

| | Legs | Misses | Miss rate |
|---|---:|---:|---:|
| Foul-trouble game (catalog event) | 83 | 9 | 10.8% |
| No event | 689 | 56 | 8.1% |
| 4+ fouls through Q3 | 59 | 8 | 13.6% |
| Fouled out | 14 | 1 | 7.1% |
| Any of the three | 110 | 12 | 10.9% |
| None of the three | 662 | 53 | 8.0% |

- 9 of 65 misses came with a foul-trouble game. At the no-event miss rate those 83 legs would have produced 6.7 misses, so about 2.3 misses (3.5% of all misses) are attributable. With the wider "any of the three" definition it is 3.2 misses (4.9%).
- Missed legs averaged 4.0 minutes under baseline and hit legs 1.2 over. 21 of the 65 misses had minutes under 80% of baseline, and only 3 of those 21 had a foul-trouble event. Minutes losses on missed floors are mostly something else (CLA-021 put blowouts at about 56% of large shortfalls and fouls under 1%).
- The tag's use is to stop foul trouble being blamed for misses it did not cause, and to keep a running count that would reveal a change.

**Live rules already in the code** (seen by `grep` only; the surrounding code was not read): `engine/parlay_rules.py:230-231` rejects any live prop once the player has four fouls, and `research/live_snipe/live_state.py:157-158` raises a `foul_trouble` flag at four. The mechanism table gives the first local read on that state for starters: with four fouls through Q3 (and no first-half trigger) minutes end 0.2 above baseline, the points-floor miss rate is 16.2% against 11.7% (68 games, SE about 4.5) and the rebound-floor miss rate 10.3% against 8.4%. That is weak support for excluding YES legs and none for excluding NO legs, as CLA-021 (A4) argued. There are no live prop quotes on disk to price it against, so no change is proposed.

## 14. Shadow output, prototype and promotion criteria

Nothing is promoted. If the tag in §13 is wanted, this is the smallest useful build.

### 14.1 Shadow schema (one JSON line per leg, written at decision time, never read by the gate)

| Field | Type | Meaning |
|---|---|---|
| `schema` | string | `cla146.foul_trouble.v1` |
| `decision_ts` | ISO-8601 UTC | when the features were frozen |
| `source_max_game_ts` | ISO-8601 UTC | tip time of the latest game used; must be earlier than this game's tip |
| `slate_date`, `game_id`, `player_id`, `player`, `team`, `opp` | string | identity |
| `leg_ticker`, `side`, `stat`, `rung`, `ask`, `cal_p`, `is_prot` | mixed | the leg as quoted; `is_prot` must be true on every YES player prop |
| `n_prior` | int | earlier games played this season |
| `pf36_asof`, `ftr_asof`, `ftr_prior_season`, `bench_cost_asof` | float | §4 definitions |
| `p_ft_tonight` | float | `0.036 + 0.70 × ftr_asof`, clipped to 0.02–0.35 (in-sample line; refit before any use) |
| `flag_ft_hi` | bool | `ftr_asof ≥ 0.15` |
| `opp_fouls_drawn_asof` | float | opponent's earlier fouls drawn per game |

Post-mortem appends, after grading:

| Field | Type | Meaning |
|---|---|---|
| `pf_q1`, `pf_h1`, `pf_q3`, `pf_final` | int | realised fouls through each checkpoint |
| `ev_ft`, `ev_q3_4`, `fouled_out` | bool | §4 event, 4+ through Q3, six fouls |
| `min`, `b10`, `min_short` | float, float, bool | minutes, baseline, minutes < 0.8 × baseline |
| `hit` | 0/1 | graded result |
| `pm_tag` | string | `foul_trouble` if the leg missed, `ev_ft or ev_q3_4 or fouled_out`, and `min_short`; `foul_event_no_minutes_loss` if the leg missed with an event but full minutes; else empty |

### 14.2 Pseudocode

```
for each player-game G to be predicted:
    H = this season's games for the player with tip < tip(G) and minutes > 0
    L = league fouls per minute over all slate dates before G
    pf36 = 36 * (sum(H.pf) + 100 * L) / (sum(H.min) + 100)
    ev(h) = (h.pf_q1 >= 2) or (h.pf_q1 + h.pf_q2 >= 3)
    p0 = (prev_season_events + 20 * 0.0910) / (prev_season_games + 20)
    ftr = (count(ev(h) for h in H) + 10 * p0) / (len(H) + 10)
    A = [h.min - h.b10 for h in H if ev(h) and h.b10 known]
    B = [h.min - h.b10 for h in H if not ev(h) and h.b10 known]
    bench_cost = (mean(A) - mean(B)) * len(A) / (len(A) + 4)   if A and B else 0
    emit shadow row; never alter a probability, a gate decision or a stake
after grading:
    append realised checkpoints and pm_tag
```

A Python port is in `CLA-146_scripts/cla146_foul_trouble_shadow.py`. It has never been executed. Its `--selftest` recomputes `ftr`, `pf36` and the event from `fg.jsonl` rows and must reproduce them before the file is trusted.

### 14.3 Promotion criteria (for any future re-test; none are met today)

A foul-based veto, haircut or tilt may be proposed only if all of these hold on forward data collected after 2026-12-26:

1. At least 30 new slate dates and at least 1,500 real legs in the class (90%+ YES or 90%+ NO), quote width under 5¢.
2. Walk-forward Brier change against the recalibrated ask is negative with a date-clustered z of −2 or lower, and is also negative against production's calibrated probability.
3. The flagged group's (hit − ask) differs from the unflagged group's by at least 2 points in the proposed direction with z of 2 or more, and the sign matches in at least two of three consecutive ten-date blocks.
4. The effect survives a continuous control for the ask and the player's minutes baseline (CLA-069 saw a z = 5 tercile contrast fall to 1.5 under a continuous control).
5. Calibration slope of the adjusted probability between 0.9 and 1.1 in the 90–99% band.
6. For Dabble, at least 300 flagged legs and the same sign in both halves of the sample.

Given §12, criterion 1 would need to be about 100,000 legs to detect the effect the mechanism implies. Treat the topic as closed unless the live four-foul state gets its own priced test.

## 15. Limitations

- One season and 40 slate dates of box data; real legs from 15 to 17 dates in December. Standard errors are clustered on slate date, but 11 test dates is a small number of clusters and the SEs are likely somewhat understated.
- About 25% of games are missing from the summary folder, including all of Nov 18 to Nov 30, Dec 9 and Dec 22 to 24. As-of histories skip those games, which blurs every feature a little. That weakens a true effect but cannot create or reverse one.
- 20% of real legs did not join to a box row (mostly legs on dates with no box file) and are excluded. They look like the joined ones: at 90¢+ and width under 5¢, unjoined YES legs hit 91.2% at a 92.8¢ ask (216 legs) against 91.6% at 92.4¢ joined (819); unjoined NO legs 92.6% at 93.8¢ (540) against 93.2% at 93.7¢ (2,207).
- Floor "rungs" in §6 are each player's own rolling percentiles, a proxy for market rungs. §7 uses real quotes.
- About 80 flag contrasts and 29 walk-forward cells were examined. One or two cells beyond three SE is what chance alone would produce, and the one found (threes, YES) has an understated SE.
- Pre-game only. Live in-game value of the four-foul state was not testable: there are no live prop quotes on disk.
- The first logistic ablation on player-games was stopped at the background cap; the reported one is a lighter relaunch (§6.4).
- The Python file was not executed.

## 16. Reproduction

`research/claude_architect/reports/CLA-146_scripts/README.md` lists the inputs, the row-type tests, every filter and the helper functions. Extracts: `fg.jsonl` (features and realised foul states per player-game), `legs146.jsonl` (real legs joined to them), `wf_pg_logit.jsonl` (the §6.4 output, one line per target).
