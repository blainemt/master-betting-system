# CLA-148: Walk-forward validation of referee crew whistle rate

Worker 5, Claude Architect. Written 2026-12-26 (PT). Research only: no bets, no RFQs, no production edits, no database opened. Stakes proposed by this report: $0.

Scope: NBA, NFL, NHL, NCAAB, NCAAF, MLB only. Every Kalshi parlay discussed keeps Protected Picks on and *PROT on every YES player prop; Dabble slips are 16 legs; a ceiling rung at its exposure cap is replaced by a different player, never a tighter rung. Nothing below changes those rules.

---

## 1. Verdict

**Reject crew whistle rate as a probability adjustment or veto for 90%+ legs. Keep it as a logged shadow field with one pre-registered forward test.**

The tendency itself is real: an as-of crew index predicts the next game's whistle count in every sport where whistles could be measured (correlation 0.05 to 0.26). It does not carry through to leg outcomes. On 2,374 out-of-sample real Kalshi NBA legs priced at 90c or more, adding the crew term moved the Brier score from 0.06698 to 0.06715 (worse by 0.00017, standard error 0.00015).

| Leg family | Evidence | Verdict |
|---|---|---|
| Protected star floors (YES, 90%+) | 787 real NBA legs: slope +1.6 points of hit rate per index unit, standard error 1.5. Foul-prone players under high-whistle crews hit 94.4% (107 legs), 1.9 points above their ask | **Reject** as veto or adjustment |
| NO ceilings (90%+) | 2,127 real NBA legs: slope −1.5 per unit, standard error 1.0; walk-forward Brier 0.06371 to 0.06379 | **Reject** |
| Right-tail breakouts | 8,421 box-score points breakout rungs: slope +0.2 per unit, standard error 0.7. No real YES leg under 49c exists in the panel | **Reject** (box score); real legs not testable |
| NBA tail totals | 138 games of line-relative rungs: NO Over slope −2.5 (2.1), YES Over +5.2 (3.3). Right direction, not significant | **Shadow only** |
| NHL tail totals | 3,042 games: the crew veto already in the booster builder removes 17.6% of games; those games hit NO Over 9.5 at 93.3% against 92.7% for the rest | **Reject; demote the live veto to a log** |
| NCAAB tail totals | 741 games, 2,964 legs per family: slopes between −0.1 and +0.6 per unit, standard errors 0.4 to 0.5 | **Reject** |
| NFL tail totals | Referee identity only (no penalty counts on disk): index does not persist (correlation −0.02), slopes −0.1 to +0.4 with standard errors 0.3 to 0.5 on up to 16,840 legs per family | **Reject** |
| Dabble 16-leg slips | 326 graded NBA legs: signed slope −0.3 per unit, standard error 3.8 | **Reject** |
| NCAAF, MLB | No officials in the NCAAF summaries (0 of 314); MLB has no whistle analogue and no umpire history readable here | **Not testable** |

One result is worth watching, not acting on. Pooled over all 2,914 real NBA 90%+ legs, the signed slope (YES legs up, NO legs down under high-whistle crews) is +1.2 points per index unit with a game-clustered standard error of 0.8; real Kalshi NCAAB total legs show +1.1 (0.7) in the same direction. Three of 79 placebo crew reassignments matched or beat the NBA figure. That is the direction free throws would push, but it is at least six times what the free-throw arithmetic allows for a player prop (section 7) and it did not improve out-of-sample calibration. Section 9 sets the forward test that would settle it.

Two actions for the Bet Placer owner, both outside this brief's authority to change:

1. `research/live_snipe/tail_total_boosters.py` vetoes NHL tail totals on a high-penalty crew and fails closed when crew data is missing (lines 899–934 of the 1,281-line file as read during this run). Three seasons say the veto buys nothing (section 6.2). Recommend log-only and `strict_refs=False`.
2. The same file vetoes NBA tail totals when the crew "pace_z" is 1.0 or more (lines 1016–1022). Out of sample in 2025-26 the flagged crews produced fewer right-tail totals than the rest (8.3% against 9.9% at 25 points above the league mean). December has five flagged games. Keep it logged; the evidence does not support it as a veto yet.

---

## 2. What was tested, and on what

All numbers come from single-line `jq` programs run on files in the repo. Python and DuckDB are refused in this runner, so the Python in section 8 is an unexecuted prototype. Extracts and programs are in `research/claude_architect/reports/CLA-148_scripts/`.

| Sport | Whistle source | Games | Seasons | Leg outcomes joined |
|---|---|---|---|---|
| NBA | `research/context/ref_history/nba_games_refs.csv` (fouls, free throws, officials) plus 2026-27 ESPN summaries via `CLA-067_scripts/pg.jsonl` | 4,004 | 2023-24 to Dec 25, 2026 | 13,215 real Kalshi legs Dec 3–25 (10,685 joined, 84 games after filters); 306 rated games with a DraftKings closing total; 33,192 box-score rung rows; 326 Dabble legs |
| NHL | `nhl_games_refs_asof.csv` (referees, power-play chances, penalty minutes) | 4,354 | 2023-24 to Nov 28, 2026 | Exact final scores; 1,042 real Kalshi points legs through the pregame snapshots |
| NCAAB | `data/cbb/summaries/*.json` (`gameInfo.officials`, team fouls, free throws) | 2,696 rated | Nov 1 – Dec 24, 2026 | 741 December games with a DraftKings close; 4,841 real Kalshi total legs |
| NFL | `data/raw/nfl_games.csv` (`referee`, closing total) | 7,340 | 1999 – early 2026 | 68,865 walk-forward tail legs from CLA-086 |
| NCAAF | `data/raw/cfb/summary` | 0 with officials | — | — |
| MLB | none | — | — | — |

Gaps that limit the conclusions:

- **NFL has no readable penalty counts.** The play-by-play archives are gzip files this runner cannot open. The NFL test uses referee identity and an outcome index (total minus closing total), which is what a whistle effect would have to move. The 2026 `referee` column is filled for 65 of 272 games. There are 81 ESPN NFL summaries in `data/raw/grading/`; the one I opened lists a seven-person crew. That is about five games per referee, too few to rate anyone.
- **NHL referees for 2026-27 stop at game 419 (Nov 28)** in the right-rail cache; real Kalshi NHL legs start Dec 3. The only overlap is through the pregame snapshots (11 dates).
- **NCAAB is one season**, so each official has few prior games: a mean of 10.4 at game time. 1,347 games have all three officials at five or more prior games.
- **The NBA summary folder holds 13 games for Nov 16–30, 2026**, so 2026-27 ratings skip most of that fortnight.
- **Real-leg history is 23 days.** No real Kalshi leg predates Dec 3.
- Seasons 2024-25 and 2025-26 have been reused by at least nine earlier referee studies (CLA-022 §2). The 2026-27 rows and every real-leg result here are new; the two older seasons are confirmation of what was already known.

### Pregame availability

CLA-022 §3.6 said no pregame assignment snapshots exist. They do, from Dec 8. `research/context/2026-12-DD.json` carries an `officials` block per game with `fetched_at`:

| League | Dates | Games | Source named in the file | Earliest fetch per date (PT) | Earliest fetch before the first tip? |
|---|---|---|---|---|---|
| NBA | 12 (Dec 8–26) | 89 | official.nba.com referee assignments | 08:26 to 15:06 | Yes on all 12 |
| NHL | 11 (Dec 8–26) | 87 | scoutingtherefs.com | 08:26 to 15:06 | Yes on all 11 |

Lead time ran from 28 minutes (Christmas Day, 08:32 fetch for a 09:00 tip) to about seven hours. I compared the earliest fetch with the earliest tip on each date, not every game's own pair.

The pregame NBA crew equals the post-game ESPN crew in **59 of 60** games that have both (98.3%). Post-game crew lists are therefore a sound stand-in for assignments in the historical backtest, and the feature is knowable hours before tip.

---

## 3. Feature definition

For game *g* on date *d*, using only games dated strictly before *d* (games on the same date never inform each other):

```
y_g        = whistles per regulation length
             NBA:   (PF_home + PF_away) * 48 / minutes
             NCAAB: (PF_home + PF_away) * 40 / minutes
             NHL:   power-play opportunities, both teams
league_d   = season-to-date mean of y, blended with last season's final mean
             at a weight of 30 games (NCAAB: season-to-date only)
team_T     = sum over T's earlier games this season of (y - league) / (n_T + Kt)
             Kt = 8 (NBA, NHL), 4 (NCAAB)
resid_g    = y_g - league_d - team_home - team_away          # known only after g
rating_i   = sum over official i's earlier games of resid / (n_i + K)
             K = 100 (NBA, NHL), 40 (NCAAB)
             at each season change, n_i and the sum are multiplied by 0.6
crew_idx_g = sum of rating_i over the officials assigned to g
crew_n_min = smallest n_i in the crew
```

The same construction is run on free-throw attempts (`cf`) and total points (`ct`). Official names are lower-cased with non-letters removed, which merges the "J.D. Ralls" / "JD Ralls" split CLA-022 reported. A game is scored only when `crew_n_min >= 10` (NBA, NHL) or `>= 5` with both teams at three or more games (NCAAB).

Bucket cut points are the 33rd and 67th percentiles of the previous season's index (NBA 2026-27: −0.833 and −0.209; NCAAB: November's distribution, −0.539 and +0.399). Because of the 0.6 carry-over, the 2026-27 NBA index sits higher than last season's, so the buckets hold 57, 112 and 137 games.

The production context builder uses a different index: shrinkage constant 30, frozen through 2025-26. On 60 December games the two correlate 0.77.

---

## 4. Does the tendency persist?

Correlation between the as-of crew index and the game's realized residual. "Slope" is realized whistles per index unit; 1.0 means the shrinkage is right.

| Sport | Season | Games | Whistle r | Slope | Free throws / PIM r | Crew whistle index → total points or goals r |
|---|---|---|---|---|---|---|
| NBA | 2024-25 | 1,178 | 0.167 | 1.55 | 0.132 | 0.023 |
| NBA | 2025-26 | 1,172 | 0.052 | 0.49 | 0.012 | 0.043 |
| NBA | 2026-27 | 306 | 0.180 | 2.06 | 0.126 | 0.141 |
| NHL | 2024-25 | 1,271 | 0.095 | 1.08 | 0.046 | 0.002 |
| NHL | 2025-26 | 1,290 | 0.102 | 1.09 | 0.026 | 0.033 |
| NHL | 2026-27 | 409 | 0.195 | 2.33 | 0.000 | −0.002 |
| NCAAB | Nov 2026 | 473 | 0.255 | 1.70 | 0.189 | 0.056 |
| NCAAB | Dec 2026 | 753 | 0.180 | 0.82 | 0.107 | 0.082 |
| NFL (total minus close) | 2010–2017 | 2,026 | −0.015 | −0.27 | — | — |
| NFL (total minus close) | 2018–2026 | 2,184 | −0.030 | −0.56 | — | — |

A correlation's standard error is about 1/√n: 0.03 for an NBA or NHL season, 0.057 for NBA 2026-27. These are not date-clustered.

Reading:

- Whistle tendency persists in NBA, NHL and NCAAB. It explains 0.3% to 6.5% of game-to-game whistle variance.
- The index standard deviation is 0.58 to 0.70 fouls per 48 minutes in the NBA against a game residual of 6.4 to 6.6. One standard deviation of crew is worth roughly 0.3 to 1.2 extra fouls.
- The step from whistles to scoring is where it dies: NHL goals 0.00 to 0.03; NBA points 0.02 to 0.04 in the two full seasons. The 2026-27 NBA figure (0.141 on 306 games) is 2.5 standard errors and is the one number here that would matter if it held.
- NFL referee identity carries no persistent total-points tendency at all.
- A crew index built directly on points does not persist in the NBA (0.005, 0.018, 0.007).

NBA whistle residual and tail rates by crew bucket (cut points from the prior season; "tail" is total points per 48 at least 25 above or below the as-of league mean):

| Season | Bucket | Games | Mean whistle residual | Mean FTA residual | Mean points residual | High tail | Low tail |
|---|---|---|---|---|---|---|---|
| 2024-25 | low | 528 | −0.69 | −0.45 | +0.89 | 10.4% | 8.9% |
| 2024-25 | mid | 328 | +0.12 | +0.84 | −0.09 | 9.5% | 10.7% |
| 2024-25 | high | 322 | +1.75 | +2.19 | +1.88 | 12.7% | 7.1% |
| 2025-26 | low | 444 | −0.49 | −0.26 | −0.89 | 9.9% | 10.1% |
| 2025-26 | mid | 369 | −0.55 | −1.27 | −0.15 | 10.0% | 10.0% |
| 2025-26 | high | 359 | +0.24 | −0.02 | +0.52 | 8.9% | 8.1% |
| 2026-27 | low | 57 | −3.19 | −3.72 | −3.69 | 3.5% | 14.0% |
| 2026-27 | mid | 112 | −1.62 | −1.16 | +0.66 | 8.0% | 8.9% |
| 2026-27 | high | 137 | −0.51 | −0.17 | +1.61 | 8.0% | 9.5% |

Pooled over the three seasons the low-whistle bucket has a low-tail rate of 9.7% (1,029 games) against 8.0% for the high bucket (818 games): a 1.7-point gap with a standard error of 1.3. The high-tail rates are 9.8% and 10.3%.

---

## 5. Does it move real legs?

### 5.1 Real Kalshi NBA legs at 90c or more

Panel: `CLA-053_scripts/nba_panel_box.jsonl`, last pre-tip quote per leg, Dec 3–25. Filters: joined to a rated crew (`crew_n_min >= 10`), quote width under 5c (the CLA-125 width trap), ask 0.90 or higher. That leaves 2,914 legs in 84 games. "Hit − ask" is in percentage points with game-clustered standard errors. "Slope" is the change in hit − ask per index unit. "Placebo" counts how many of 79 cyclic reassignments of crews to other games gave a slope at least as large in absolute value.

| Class | Legs | Games | Hit | Ask | Low crew: n, hit, hit − ask | Mid crew | High crew | Slope (SE) | Placebo |
|---|---|---|---|---|---|---|---|---|---|
| Points YES | 128 | 69 | 87.5% | 91.6% | 21, 71.4%, −20.1 (8.4) | 52, 88.5%, −3.2 (4.1) | 55, 92.7%, +1.0 (4.0) | +9.2 (4.5) | 4 of 79 |
| Points NO | 530 | 84 | 92.1% | 93.3% | 107, 92.5%, −1.2 (2.3) | 227, 92.5%, −0.8 (1.5) | 196, 91.3%, −1.8 (2.1) | −1.6 (1.8) | 26 of 79 |
| Rebounds YES | 318 | 83 | 92.1% | 92.4% | 71, 95.8%, +3.2 (2.0) | 127, 89.0%, −3.1 (2.6) | 120, 93.3%, +0.8 (1.9) | −2.5 (1.7) | 28 of 79 |
| Rebounds NO | 500 | 84 | 94.2% | 93.9% | 108, 98.1%, +4.6 (1.3) | 210, 94.3%, +0.4 (1.4) | 182, 91.8%, −2.4 (2.2) | −3.8 (1.7) | 4 of 79 |
| Assists YES | 221 | 82 | 91.9% | 93.5% | 53, 84.9%, −8.3 (4.5) | 85, 95.3%, +1.6 (2.3) | 83, 92.8%, −0.9 (2.6) | +3.3 (2.9) | 20 of 79 |
| Assists NO | 472 | 84 | 92.2% | 94.2% | 100, 93.0%, −1.0 (2.0) | 189, 93.1%, −1.4 (1.6) | 183, 90.7%, −3.3 (1.9) | −1.7 (1.7) | 20 of 79 |
| Threes YES | 120 | 67 | 94.2% | 91.4% | 25, 92.0%, +0.6 (4.9) | 52, 94.2%, +2.9 (3.2) | 43, 95.3%, +4.0 (3.1) | +1.9 (2.3) | 43 of 79 |
| Threes NO | 625 | 84 | 93.8% | 93.6% | 131, 93.1%, −0.4 (2.2) | 248, 93.1%, −0.6 (1.6) | 246, 94.7%, +1.3 (1.3) | +0.5 (1.5) | 64 of 79 |
| **All YES** | 787 | 84 | 91.6% | 92.4% | 170, 88.8%, −3.6 (2.1) | 316, 91.5%, −0.9 (1.7) | 301, 93.4%, +0.8 (1.5) | +1.6 (1.5) | — |
| **All NO** | 2,127 | 84 | 93.1% | 93.7% | 446, 94.2%, +0.5 (1.0) | 874, 93.2%, −0.6 (0.9) | 807, 92.3%, −1.4 (1.1) | −1.5 (1.0) | — |

Two of eight classes reach two standard errors (points YES, rebounds NO), each at 4 of 79 on the placebo. Chance alone would give 0.4 such classes; two or more is roughly a 6% event if all eight were null and independent, and they are not independent because they share games. So the table by itself does not settle it. Three further checks say noise:

1. **Rebounds point both ways.** YES and NO rebound legs both have negative slopes. A crew that raised rebounds would help YES and hurt NO.
2. **The points YES result rests on 21 legs** in the low bucket (15 hits). In the first half of the window its slope is +15.7 (4.6); in the second, +4.2 (5.9).
3. **It disappears below 90c.** On all legs priced 50c or more: points YES +1.4 (2.3) on 882 legs, rebounds NO −1.0 (1.5) on 1,599.

Split by date (Dec 3–13 against Dec 14–25), slope and standard error:

| Class | First half (legs) | Second half (legs) |
|---|---|---|
| Points YES | +15.7 (4.6), 61 | +4.2 (5.9), 67 |
| Points NO | −2.2 (2.4), 280 | −1.0 (2.7), 250 |
| Rebounds YES | −4.7 (2.4), 159 | −0.6 (2.4), 159 |
| Rebounds NO | −2.3 (2.4), 274 | −5.3 (2.3), 226 |
| Assists YES | +9.7 (4.6), 115 | −1.8 (3.2), 106 |
| Assists NO | −3.1 (2.7), 242 | −0.6 (2.4), 230 |
| Threes YES | +1.3 (3.7), 61 | +2.9 (2.7), 59 |
| Threes NO | +0.3 (2.4), 348 | +0.8 (1.8), 277 |

### 5.2 Ask bucket by crew bucket

Hit rate (legs) for the same 2,914 legs.

| Side | Ask bucket | Low crew | Mid crew | High crew |
|---|---|---|---|---|
| NO | 0.90–0.92 | 89.0% (109) | 91.2% (217) | 89.0% (210) |
| NO | 0.92–0.94 | 95.7% (117) | 90.0% (200) | 90.7% (194) |
| NO | 0.94–0.96 | 95.0% (100) | 92.6% (188) | 96.0% (175) |
| NO | 0.96+ | 96.7% (120) | 97.8% (269) | 93.9% (228) |
| YES | 0.90–0.92 | 90.1% (71) | 93.0% (143) | 90.1% (121) |
| YES | 0.92–0.94 | 87.0% (46) | 87.7% (81) | 93.0% (86) |
| YES | 0.94–0.96 | 86.1% (36) | 92.3% (65) | 96.9% (65) |
| YES | 0.96+ | 94.1% (17) | 92.6% (27) | 100% (29) |

No row is monotone across crew buckets on the NO side. YES legs above 0.92 lean the way free throws would push, on cells of 17 to 86 legs.

### 5.3 Walk-forward calibration

Model: `p = sigmoid(logit(ask) + c × (crew_idx − training mean))`, `c` fitted by ridge-penalised Newton steps (penalty 2) on legs dated before the test window, then frozen for that window.

**Per-class coefficient**, two test windows (Dec 10–16, Dec 17–25):

| Class | c (fold 1, fold 2) | Test legs | Brier, ask | Brier, crew-adjusted | SE of difference |
|---|---|---|---|---|---|
| Points YES | +0.33, +0.91 | 107 | 0.10060 | 0.10086 | 0.00286 |
| Points NO | +0.03, −0.28 | 409 | 0.07105 | 0.07107 | 0.00025 |
| Rebounds YES | −0.25, −0.48 | 253 | 0.06909 | 0.06916 | 0.00038 |
| Rebounds NO | −0.38, −0.51 | 385 | 0.05382 | 0.05349 | 0.00038 |
| Assists YES | +0.38, +0.62 | 175 | 0.07231 | 0.07232 | 0.00121 |
| Assists NO | +0.13, −0.29 | 373 | 0.07372 | 0.07370 | 0.00018 |
| Threes YES | +0.18, +0.03 | 101 | 0.05827 | 0.05857 | 0.00027 |
| Threes NO | +0.39, −0.07 | 483 | 0.05763 | 0.05816 | 0.00033 |
| **All** | | 2,286 (66 games) | **0.06645** | **0.06654** | 0.00019 |

Log loss is 0.2547 with and without the crew term. The production calibrated probability scores 0.06637 on the same legs. By side: YES 0.07356 to 0.07368 (636 legs); NO 0.06371 to 0.06379 (1,650 legs).

Reliability on those 2,286 test legs:

| Bucket | Ask: legs, mean, hit | Crew-adjusted: legs, mean, hit |
|---|---|---|
| under 0.92 | 685, 0.905, 0.908 | 795, 0.900, 0.903 |
| 0.92–0.94 | 576, 0.925, 0.911 | 540, 0.930, 0.931 |
| 0.94–0.96 | 491, 0.944, 0.939 | 496, 0.950, 0.925 |
| 0.96+ | 534, 0.971, 0.961 | 455, 0.974, 0.969 |

The adjusted probabilities fix the 0.92–0.94 bucket and break the 0.94–0.96 one. Net: nothing.

**One pooled signed coefficient** (YES legs get +index, NO legs −index), four test windows. This is the most efficient form the hypothesis can take:

| Test window from | c | Training legs | Test legs | Brier, ask | Brier, crew-adjusted |
|---|---|---|---|---|---|
| Dec 8 | −0.114 | 540 | 542 | 0.07250 | 0.07287 |
| Dec 12 | +0.408 | 1,082 | 458 | 0.08157 | 0.08182 |
| Dec 16 | +0.339 | 1,540 | 954 | 0.06086 | 0.06077 |
| Dec 20 | +0.330 | 2,494 | 420 | 0.05787 | 0.05829 |
| **Pooled** | | | 2,374 (68 games) | **0.06698** | **0.06715** |

Difference +0.00017, game-clustered standard error 0.00015. The adjustment moved a probability by 0.9 points on average and 6.9 at most. Three of four windows got worse.

The in-sample pooled signed slope is +1.2 points per unit (0.8), placebo 3 of 79; +1.5 (1.2) in the first half and +0.9 (0.9) in the second; +0.9 (0.6) on all 9,684 legs at 50c or more. Restricted to points and assists it is +2.3 (1.1), placebo 1 of 79, but that subset was chosen after seeing the table.

### 5.4 Protected star floors: foul-prone players under whistle-heavy crews

The mechanism that would hurt a protected floor is a star in foul trouble. YES legs at 90c or more, joined to each player's as-of fouls per 36 minutes (`CLA-067_scripts/feat.jsonl`; "foul-prone" is 3.2 or more; the leg-weighted median is 3.04 and the 67th percentile 3.32):

| Crew bucket | Foul-prone | Legs | Hit | Hit − ask (SE) |
|---|---|---|---|---|
| Low | yes | 65 | 92.3% | −0.1 (3.5) |
| Low | no | 98 | 86.7% | −5.7 (3.4) |
| Mid | yes | 90 | 91.1% | −1.1 (2.8) |
| Mid | no | 214 | 91.6% | −0.8 (2.2) |
| High | yes | 107 | 94.4% | +1.9 (2.1) |
| High | no | 182 | 93.4% | +0.9 (1.9) |

The cell the hypothesis fears (high-whistle crew, foul-prone player) is the best in the table. Starters in that cell: 95 legs, +2.1 (2.1). The interaction slope, crew index × (fouls per 36 − 3), is −2.7 (2.0) on YES legs and +0.7 (1.0) on NO legs. No floor veto is supported.

### 5.5 Box-score floors and right-tail breakouts

The real-leg panel has no YES leg priced under 49c, so breakouts are tested on box scores. `CLA-082_scripts/oof_all.jsonl` holds out-of-fold probabilities for floor rungs and breakout rungs on 173 games of 2026-27. Slope of (outcome − baseline probability) per crew index unit, game-clustered:

| Stat | Region | Rows | Observed | Baseline | Slope (SE) | Low / mid / high crew: outcome − baseline |
|---|---|---|---|---|---|---|
| Points | floor | 3,033 | 89.9% | 88.3% | +0.8 (1.0) | +0.3 / +2.1 / +1.7 |
| Points | breakout | 8,421 | 8.4% | 8.2% | +0.2 (0.7) | +0.1 / +0.6 / −0.1 |
| Rebounds | floor | 2,337 | 91.7% | 89.9% | +0.1 (1.0) | +2.7 / −0.4 / +3.4 |
| Rebounds | breakout | 9,194 | 6.6% | 6.4% | +0.7 (0.5) | −0.2 / −0.1 / +0.8 |
| Assists | floor | 894 | 92.8% | 91.7% | +2.4 (1.6) | −1.8 / +0.9 / +3.1 |
| Assists | breakout | 9,313 | 4.2% | 4.2% | +0.8 (0.4) | −0.7 / −0.1 / +0.5 |

Points, the stat with a direct free-throw path, is flat at both ends on 24 times the sample of the real points YES cell. That is the strongest single reason to treat the +9.2 in section 5.1 as noise. Assist breakouts reach two standard errors with no mechanism behind them (free-throw points carry no assist); with six tests, one at that level is unremarkable.

### 5.6 Dabble 16-leg legs

Graded NBA legs from `CLA-088_scripts/legs_u.jsonl` joined on the ESPN event id: 326 legs in 97 games, 59.5% hit.

| Crew bucket | Legs | Hit |
|---|---|---|
| Low | 68 | 64.7% |
| Mid | 108 | 63.0% |
| High | 150 | 54.7% |

Signed slope (More legs +index, Less legs −index): −0.3 (3.8). Both sides fall with the index (Less −8.2 (5.2) on 251 legs; More −9.8 (9.3) on 75), which is not a direction a whistle effect can take. **Reject.**

### 5.7 The index as known before tip

Using the production index stored in the pregame snapshots (81 games with legs, 2,826 legs at 90c or more), slope of hit − ask per 1.0 of `whistle_z`:

| Class | Legs | Slope (SE) |
|---|---|---|
| Points YES | 126 | +5.7 (3.6) |
| Points NO | 514 | −2.7 (1.4) |
| Rebounds YES | 310 | −0.1 (1.3) |
| Rebounds NO | 498 | −1.1 (1.7) |
| Assists YES | 214 | +4.1 (2.3) |
| Assists NO | 444 | −2.2 (1.3) |
| Threes YES | 129 | +5.1 (3.3) |
| Threes NO | 591 | +0.2 (1.2) |

Same lean as section 5.1 with a different index build, on mostly the same games, so it is not independent evidence. On 60 games the production `whistle_z` correlates 0.093 with the realized whistle residual; the index in section 3 correlates 0.176.

NHL, pregame crew `pp_opp_z` against real Kalshi points legs (1,042 legs, 51 games, width under 5c):

| Set | Legs | Hit | Ask | Slope per z (SE) |
|---|---|---|---|---|
| NO legs | 1,015 | 84.8% | 83.0% | −1.0 (1.3) |
| NO legs, first power-play unit | 401 | — | — | −3.6 (2.1) |
| NO legs at 90c+ | 282 | 93.6% | 92.3% | 0.0 (1.4) |
| YES legs | 27 | 77.8% | 75.1% | +4.4 (4.7) |

The first-unit NO legs lean the expected way (more penalties, more power-play points) at 1.7 standard errors; in the 90c band the slope is zero.

---

## 6. Tail-total boosters

### 6.1 NBA

2026-27 games with a DraftKings close and a rated crew (306 games). Residual = final total − closing total.

| Crew bucket | Games | Mean residual | NO Over +10 / +15 / +20 / +25 | YES Over −10 / −15 / −20 / −25 |
|---|---|---|---|---|
| Low | 57 | −3.0 | 75.4 / 89.5 / 91.2 / 94.7 | 68.4 / 75.4 / 82.5 / 86.0 |
| Mid | 112 | +0.3 | 70.5 / 80.4 / 88.4 / 92.9 | 72.3 / 83.0 / 91.1 / 93.8 |
| High | 137 | +1.0 | 69.3 / 73.0 / 89.1 / 94.9 | 70.1 / 83.2 / 92.7 / 95.6 |

Correlation of the crew index with the residual: 0.099 (standard error 0.057), 2.9 points per unit. With the closing total itself: 0.066, so the market prices little of it. A standard error on the low bucket's mean residual is about 2.4 points.

Against CLA-085's walk-forward line-relative baseline (138 games, 552 legs per family, Nov 16 – Dec 25):

| Family | Hit | Baseline | Slope per unit (SE) | Low / mid / high: hit − baseline (SE) |
|---|---|---|---|---|
| NO Over (+20 to +35) | 94.6% | 93.2% | −2.5 (2.1) | +2.8 (3.1) / +1.1 (2.6) / +0.6 (2.3) |
| YES Over (−20 to −35) | 95.7% | 93.3% | +5.2 (3.3) | −5.1 (5.2) / +6.2 (0.5) / +3.1 (1.5) |
| NO favourite by 15–30 | 95.8% | 92.0% | −1.2 (1.4) | +5.5 (1.7) / +3.3 (2.5) / +3.2 (2.0) |
| NO underdog by 10–25 | 92.9% | 93.9% | +1.0 (2.3) | −0.9 (3.6) / −1.6 (3.0) / −0.6 (2.1) |

Both total families lean the way the mechanism predicts (whistle-heavy crew, higher total), at 1.2 and 1.6 standard errors. The low-whistle YES Over cell (88.3% on 128 legs from 32 games) is the only totals cell below its baseline, and its interval spans zero. Earlier repo work on 2023–2026 main lines found the same lean and no payable edge (`research/context/ref_history/nba_ref_lift.json`: lowest-whistle quintile over-rate 2.8 points under implied, highest 0.2 over, in the holdout).

**Verdict: shadow only.** Log a `crew_low_whistle` flag on NBA YES Over rungs and a `crew_high_whistle` flag on NO Over rungs; do not veto.

### 6.2 NHL

NO Over rates by crew bucket (as-of index, cuts from the prior season):

| Season | Bucket | Games | PP-chance residual | NO Over 8.5 | NO Over 9.5 | YES Over 3.5 | YES Over 4.5 |
|---|---|---|---|---|---|---|---|
| 2024-25 | low | 337 | −0.08 | 84.9% | 93.8% | 85.2% | 74.5% |
| 2024-25 | mid | 434 | −0.02 | 83.6% | 91.7% | 86.6% | 76.5% |
| 2024-25 | high | 500 | +0.32 | 82.8% | 92.6% | 84.4% | 75.2% |
| 2025-26 | low | 520 | −0.20 | 82.7% | 94.0% | 86.3% | 80.8% |
| 2025-26 | mid | 375 | −0.29 | 84.0% | 93.1% | 85.9% | 77.9% |
| 2025-26 | high | 395 | +0.34 | 79.7% | 91.1% | 89.6% | 83.3% |
| 2026-27 | low | 152 | −0.81 | 77.0% | 89.5% | 85.5% | 79.6% |
| 2026-27 | mid | 139 | −0.10 | 87.1% | 94.2% | 91.4% | 80.6% |
| 2026-27 | high | 118 | +0.12 | 81.4% | 96.6% | 90.7% | 83.1% |

The high bucket's NO Over 9.5 rate is 1.2 below the low bucket in 2024-25, 2.9 below in 2025-26 and 7.1 above in 2026-27. No stable ordering. This agrees with CLA-084 §4.4.

**The veto already in the booster builder.** `check_nhl_referees` rejects a leg when the crew's power-play index exceeds 0.15, its penalty-minute index exceeds 0.75, or either z-score is 1.0 or more. Applied to the as-of indices in the history file (z scaled on 2023-24):

| Season | Vetoed games | NO Over 8.5 / 9.5 / 10.5 | Kept games | NO Over 8.5 / 9.5 / 10.5 |
|---|---|---|---|---|
| 2024-25 | 189 | 83.6 / 92.1 / 95.8 | 1,123 | 83.3 / 92.7 / 96.1 |
| 2025-26 | 232 | 81.5 / 94.0 / 95.7 | 1,079 | 82.2 / 92.7 / 94.9 |
| 2026-27 (to Nov 28) | 113 | 78.8 / 93.8 / 94.7 | 306 | 82.7 / 92.8 / 94.8 |
| **Pooled** | **534** | **81.6 / 93.3 / 95.5** | **2,508** | **82.7 / 92.7 / 95.4** |

The veto fires on 17.6% of games. Vetoed games do draw more power plays (5.95 against 5.60) and score slightly more (6.26 goals against 6.18), but the 9.5 and 10.5 tails are untouched. The difference at 9.5 is +0.6 points in the veto's disfavour with a standard error near 1.2.

On the 68 December games with a pregame snapshot and a final score, 11 were vetoed: NO Over 9.5 hit 10 of 11 against 53 of 57 kept; NO Over 8.5 hit 7 of 11 against 50 of 57. Power-play time was 775 seconds against 545. Eleven games cannot overturn 534.

**Verdict: reject as a veto.** The rule also fails closed when crew data is absent, which blocks boosters on an input that carries no tail information.

### 6.3 NCAAB

December games with a DraftKings close (741), crew buckets from November's distribution:

| Crew bucket | Games | Mean residual | NO Over +10 / +15 / +20 | YES Over −10 / −15 / −20 |
|---|---|---|---|---|
| Low | 392 | −0.9 | 75.3 / 84.7 / 89.8 | 68.9 / 78.6 / 87.0 |
| Mid | 209 | −0.8 | 75.6 / 83.7 / 90.9 | 74.6 / 83.7 / 88.0 |
| High | 140 | +1.9 | 67.9 / 79.3 / 87.1 | 72.1 / 79.3 / 91.4 |

Correlation of index with residual: 0.060 (standard error 0.037); 0.68 points per unit.

Against CLA-085's walk-forward baseline (2,964 legs per family, 741 games):

| Family | Slope per unit (SE) | Low / mid / high: hit − baseline (SE) |
|---|---|---|
| NO Over | −0.1 (0.5) | +0.2 (1.0) / +2.3 (1.0) / −2.7 (2.1) |
| YES Over | +0.6 (0.4) | −0.3 (0.9) / −0.6 (1.3) / +1.2 (1.4) |
| NO favourite | +0.3 (0.5) | −1.2 (0.8) / −1.1 (1.2) / 0.0 (1.3) |
| NO underdog | −0.1 (0.4) | +1.8 (0.7) / +1.6 (1.0) / −0.1 (1.5) |

Real Kalshi NCAAB total legs (`CLA-119_scripts/kal_tot2.jsonl`, last pre-game ask):

| Set | Legs | Games | Hit | Ask | Signed slope per unit (SE) |
|---|---|---|---|---|---|
| All | 4,841 | 506 | 83.2% | 84.0% | +1.2 (0.7) |
| Ask 0.90+ | 1,963 | 489 | 92.4% | 93.6% | +1.1 (0.7) |
| Ask 0.90+, YES Over | 996 | — | 92.0% | — | +1.5 (1.0) |
| Ask 0.90+, NO Over | 967 | — | 92.8% | — | −0.8 (1.1) |

The index standard deviation is 1.46 fouls per 40 minutes, so +1.1 per unit is about 1.6 points per standard deviation: the same lean as the NBA, at 1.6 standard errors. The modelled rungs, on more games, put the slope at 0.6 or less.

**Verdict: reject as a filter; log the index.**

### 6.4 NFL

As-of referee index = shrunk mean of (total − closing total) over the referee's earlier games (K = 40, 0.6 season carry-over). It has no persistence (section 4). Slope of (outcome − pooled baseline) per index point, game-clustered, on CLA-086's walk-forward legs:

| Family | Legs | 2010–2017 | 2018–2026 | All |
|---|---|---|---|---|
| NO Over (+17 to +28) | 16,840 | +0.4 (0.7) | +0.5 (0.6) | +0.4 (0.5) |
| YES Over (−14 to −21) | 12,630 | +0.6 (0.7) | 0.0 (0.7) | +0.2 (0.5) |
| NO favourite margin | 16,840 | −0.5 (0.6) | +0.5 (0.5) | −0.1 (0.4) |
| NO underdog margin | 16,840 | −0.1 (0.4) | +0.6 (0.5) | +0.3 (0.3) |

**Verdict: reject.** This tests referee identity, not flags thrown; a true penalty-rate test needs a readable play-by-play source.

### 6.5 The NBA crew-pace veto in the booster builder

`NBA_FAST_PACE_Z = 1.0` rejects an NBA tail-total leg when the crew's pace z-score reaches 1.0. Using the history file's as-of crew pace index, z scaled on 2024-25:

| Season | Flagged games | Total ≥ league mean +20 / +25 / +30 | Other games | +20 / +25 / +30 |
|---|---|---|---|---|
| 2024-25 (scale fitted here) | 187 | 16.6 / 12.8 / 9.6 | 1,038 | 15.8 / 10.7 / 6.0 |
| 2025-26 (out of sample) | 218 | 12.4 / 8.3 / 5.5 | 1,007 | 15.2 / 9.9 / 5.7 |

In the pregame snapshots, 5 of 60 games with a close were flagged: mean residual +11.9, NO Over +25 hit 4 of 5 against 54 of 55. Five games is no sample. The out-of-sample season does not support the veto; December does not refute it. Keep logging.

---

## 7. Why the effect is small

Free-throw arithmetic for the NBA:

- One standard deviation of crew index is 0.58 to 0.70 fouls per 48 minutes. The realized free-throw response was 1.5, 0.3 and 2.5 attempts per index unit across the three seasons, so 0.2 to 1.4 attempts per standard deviation.
- At about 0.78 points per attempt [assumption: league free-throw percentage], that is 0.2 to 1.1 points per game, spread over roughly 20 rotation players: **0.01 to 0.06 points per player**.
- With a player points standard deviation near 7 [assumption, as in CLA-022], the shift is 0.001 to 0.008 standard deviations. At a 92% floor the normal density is 0.148, so the leg moves **0.02 to 0.12 percentage points per crew standard deviation**.

The class slopes in section 5.1 are 1.6 to 9.2 points per unit. Nothing in the mechanism can produce that; a same-game common shock on 84 games can.

For game totals the same 0.2 to 1.1 points sits against a residual standard deviation near 18 points [assumption, from CLA-085]. At a 93% tail rung that is 0.15 to 0.8 points of hit rate per crew standard deviation. If the 2026-27 market residual slope (2.9 points per unit, 1.7 per standard deviation) were real, it would be about 1.2. Either figure is below what 138 games can resolve.

**Ticket arithmetic.** A six-leg Kalshi parlay of 92% legs hits 60.6% of the time. If every leg sat in a +1 standard deviation crew game and every leg were aligned with the pooled point estimate (0.7 points per standard deviation), the ticket would move to 63.4%. Real tickets mix YES and NO legs across games with independent crews, so the net is a fraction of that. For a 16-leg Dabble slip at the observed 59.5% leg rate there is no measurable effect (section 5.6). Crew is a shared factor inside one game, but at under a point per leg it adds nothing detectable to same-game dependence, consistent with CLA-104 and FBQ-085.

---

## 8. Shadow specification

Nothing here gates a bet. It records what was known before tip so the forward test in section 9 can be scored.

### 8.1 Output schema

One JSON line per game per build, appended to `research/officiating/shadow/crew_shadow_YYYY-MM-DD.jsonl`:

| Field | Type | Meaning |
|---|---|---|
| `build_ts_utc` | string | When the row was written |
| `sport` | string | `nba`, `nhl`, `ncaab` |
| `event_id` | string | ESPN event id (NHL: league game id as well, in `alt_id`) |
| `matchup`, `tip_utc` | string | Away@Home, scheduled start |
| `crew_names` | array | Normalised names as fetched |
| `crew_source`, `crew_fetched_at` | string | URL host and fetch time |
| `crew_known_pretip` | bool | `crew_fetched_at < tip_utc` |
| `asof_through` | string | Last game date used in the ratings |
| `crew_n_min`, `crew_n_avg` | number | Effective prior games, smallest and mean |
| `cw_idx`, `cf_idx` | number | Whistle and free-throw (NHL: penalty-minute) crew index, section 3 units |
| `cw_z` | number | `cw_idx` ÷ prior-season index standard deviation (NBA 0.70, NHL 0.21, NCAAB 1.46) |
| `flag_high_whistle`, `flag_low_whistle` | bool | `cw_z >= 1`, `cw_z <= -1`; false when `crew_n_min` is below the floor |
| `league_base`, `team_adj` | number | Components of the expected whistle count |
| `idx_version` | string | `cla148_v1` |
| `prod_whistle_z`, `prod_pace_z`, `prod_pp_opp_z` | number | Production context values, for comparison |

One line per leg in `crew_shadow_legs_YYYY-MM-DD.jsonl`:

| Field | Meaning |
|---|---|
| `ticker`, `event_id`, `class`, `side`, `is_prot` | Leg identity; `is_prot` true on every YES player prop |
| `quote_ts_utc`, `ask`, `bid`, `width` | Last pre-tip quote |
| `p_base` | Probability the gate used |
| `s` | +1 for YES and Over legs, −1 for NO and Under |
| `cw_z`, `crew_known_pretip` | Copied from the game row |
| `p_shadow` | `sigmoid(logit(p_base) + c * s * cw_z)` with `c = 0` until promotion; `c_hat` (current walk-forward fit) logged beside it |
| `result`, `settled_ts_utc` | Filled by the grader |

### 8.2 Pseudocode

```
state = {league: {}, team: {}, ref: {}, season: None}

for date d in ascending order:
    if season(d) != state.season:
        for r in state.ref: r.n *= 0.6; r.sum *= 0.6
        state.prev_mean = final league mean of the season just ended
        state.season = season(d)

    rows = []
    for game g on d:                       # features first, for every game on d
        lg   = (league.sum + 30*prev_mean) / (league.n + 30)
        th   = team[g.home].sum / (team[g.home].n + Kt)
        ta   = team[g.away].sum / (team[g.away].n + Kt)
        idx  = sum(ref[i].sum / (ref[i].n + K) for i in g.crew)
        nmin = min(ref[i].n for i in g.crew)
        emit shadow row (idx, nmin, lg, th + ta)
        rows.append((g, lg, th, ta))

    for (g, lg, th, ta) in rows:           # updates only after d is final
        y = whistles_per_regulation(g)
        league.add(y)
        team[g.home].add(y - lg); team[g.away].add(y - lg)
        for i in g.crew: ref[i].add(y - lg - th - ta)
```

A Python version is saved as `CLA-148_scripts/cla148_crew_shadow.py`. It has not been executed (Python is refused in this runner); the `jq` program in the README is the one that produced every number above.

### 8.3 Audit hooks

- **Pre-bet audit:** print `crew_names`, `cw_z`, `crew_n_min` and `crew_known_pretip` beside each leg. No pass or fail.
- **Post-mortem:** on a busted leg, record `cw_z` and `s`. A bust counts as "crew-aligned" when `s * cw_z <= -1`. Report the aligned share of busts against the aligned share of all placed legs; do not attribute a loss to the crew on one game.
- **Fail-open:** a missing crew sets the flags to false and never blocks a leg.

---

## 9. Promotion criteria

Forward window: legs dated 2026-12-27 or later, pregame snapshot with `crew_known_pretip` true, `crew_n_min >= 10`, width under 5c, ask 0.90 or more.

**Primary test (one number):** pooled slope β of (hit − ask) on `s * cw_z`, game-clustered.

Promote `c` from 0 to its walk-forward fit only if all hold:

1. At least 250 games and 6,000 legs. At about 50 NBA games a week that is five weeks.
2. β at least +1.0 point per z, at three clustered standard errors or more.
3. Same sign in both chronological halves.
4. Shift-placebo: fewer than 1 in 100 crew reassignments reach the observed β.
5. Weekly-refit walk-forward Brier at least 0.0003 better than the ask, at two clustered standard errors.
6. The box-score points-floor slope (section 5.5 method) has the same sign at two standard errors.

**Retire:** if after 250 games the 95% interval for β lies inside ±0.8 points per z, stop computing indices and keep only crew names in the log.

**Tail-total flags:** `crew_low_whistle` on NBA YES Over becomes a veto only if, on at least 150 flagged games, the −20 and −25 rungs hit at least 4 points below unflagged games at 2.5 clustered standard errors in both halves. Today, using the prior-season lower-third cut (index under −0.833, about z ≤ −1.2): 32 flagged games with a baseline, 5.1 points below, standard error 5.2.

**Existing vetoes (NHL crew, NBA crew pace):** treat as logged flags. Restore either to a veto only if, on at least 300 flagged games, the booster rung hits at least 2.5 points below unflagged games at 2.5 standard errors. Today the NHL flag is 0.6 points above on 534 games.

Stakes while in shadow: $0.

---

## 10. Limits

- Game-level features on 84 to 138 games give wide intervals. Every "null" on NBA real legs is a failure to detect, bounded by standard errors of 1 to 2 points per index unit, not proof of zero.
- The shrinkage constants were set once from rough variance ratios and not tuned. Realized slopes of 1.55 and 2.06 (NBA 2024-25, 2026-27) say K = 100 over-shrinks; 0.49 (2025-26) says it under-shrinks. Bucket and correlation results do not depend on the scale; the bucket membership of low-sample officials does.
- 2026-27 NBA fouls come from player box lines in the ESPN summaries, not the team totals used for earlier seasons. The league mean is 43.0 per 48 minutes against 39.5 the season before. Ratings use a same-season baseline, so a level difference between sources cancels, but I did not reconcile the two sources game by game.
- NCAAB minutes use an overtime flag from CLA-119 where available and 40 otherwise.
- NBA crew chief, referee and umpire roles are not distinguished; nor are NHL linespersons.
- Clustered standard errors treat games as independent. Legs in different classes share games, so the eight class rows in section 5.1 are not eight independent tests, and their agreement in sign is weaker evidence than it looks.
- The placebo uses 79 cyclic shifts of crews across games sorted by event id, which is coarse: the smallest p it can show is about 0.013.
- I did not recompute the assumed player-points and game-total standard deviations in section 7.

## 11. Corrections to earlier reports

- **CLA-022 §3.6 item 6** ("no pregame assignment snapshots exist"): `research/context/` has held them since Dec 8 for the NBA and NHL (section 2).
- **CLA-022 §3.6 item 5** (post-game lists may be wrong when an alternate works): 59 of 60 matched.
- **CLA-084 §4.4** tested the power-play index alone; the full deployed rule (either index or either z-score) is tested in section 6.2 with the same conclusion.

## 12. Files

`research/claude_architect/reports/CLA-148_scripts/`:

| File | Rows | Content |
|---|---|---|
| `nba_hist.jsonl`, `nba_2026.jsonl` | 3,660 + 346 | Game table: officials, fouls, free throws, points, minutes |
| `nba_crew.jsonl` | 4,004 | As-of crew indices (`cw`, `cf`, `ct`), prior-game counts, residuals |
| `nba_legs_crew.jsonl` | 13,215 | Real Kalshi NBA legs with crew index and bucket |
| `wf_nba_legs.jsonl` | 2,286 | Walk-forward test rows: ask, crew-adjusted probability, outcome |
| `nhl_g.jsonl`, `nhl_crew.jsonl` | 4,354 | NHL game table and as-of crew indices, with the history file's own index |
| `ncaab_g.jsonl`, `ncaab_crew.jsonl` | 2,757 / 2,696 | NCAAB officials, fouls, free throws; as-of crew indices |
| `nfl_ref.jsonl` | 7,340 | NFL as-of referee total-residual index |
| `ctx_off.jsonl` | 176 | Pregame officials snapshots from `research/context/` |
| `cla148_crew_shadow.py` | — | Unexecuted prototype of section 8 |
| `README.md` | — | Field guide and the `jq` programs |
