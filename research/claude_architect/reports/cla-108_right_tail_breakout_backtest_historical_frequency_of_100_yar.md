# CLA-108 — Right-Tail Breakout Backtest: 100+ and 125+ Yard NFL Rushing Games and Their Pre-Game Predictors

Claude Architect, Worker 4 · written 2026-12-26, 8:36–9:07 PM PT · research and specification only · **$0.00 at stake**

Evidence tags: **[V]** read from a file this session, **[C]** computed here from those files, **[H]** design or hypothesis, **[U]** not verifiable from disk.

## 1. Summary

**A 100-yard rushing game is a volume event that a pre-game model can rank and calibrate, but nothing on disk shows the market underpricing it.** The backtest supports two uses now, both defensive: choosing the rung for a protected rushing floor, and refusing NO-ceiling legs on backs who inherit vacated carries. It does not support buying 100+ YES legs.

- **Frequency.** In 2020–2026, 682 of 9,060 running-back games with a carry reached 100 yards (7.5%) and 274 reached 125 (3.0%). A team has a 100-yard back in 17.5% of its games. 87% of 100-yard games came on 15 or more carries.
- **Model.** A walk-forward logistic model (each season scored by a fit on earlier seasons only; 5,182 test games, 104 season-weeks, 480 hits) is calibrated at 100+: predicted 9.5%, realised 9.3%, expected calibration error 0.7 points, Brier 0.0757 against 0.0841 for the base rate. The top 5% of games by model probability reached 100 yards 35.7% of the time; the bottom 31% did 0.9% of the time.
- **Signals that hold in both halves of the test window:** vacated carries (2.7 times the hits a trailing-stats model expects), opponent rush defence (0.71 times against stout defences, 1.21 times against soft ones), and the spread (0.73–0.82 times as an underdog of 3 or more).
- **Signals that do not stand alone:** implied team total works only through the spread; the game total adds nothing. A rising snap share helps modestly (1.26 times); a falling one was a penalty only in 2022–2023.
- **125+ is not predictable beyond the player's own history.** Context features add nothing to the Brier score there, and the model is overconfident above 20%.
- **Market.** The odds store holds rushing alternates for 20 games, none readable in this runner. On the evidence that is readable (one game of sportsbook ladders, 24 Kalshi 100+ quotes for Week 16, about 30 legs from real tickets), prices sit at or above the model. The average Kalshi 100+ mid for Week 16 is 16.0¢ against a model mean of 15.8%. The one visible gap is a back inheriting freshly vacated carries (Samaje Perine on Dec 26, Emanuel Wilson on Dec 25); that is two cases.
- **Floors.** The rung that actually hits 90% is 30+ yards for the top tier of backs, 25+ for the next, 20+ for the third. Seven real rushing floor legs placed on Dec 21 and Dec 25 sat at 40+ to 70+ and averaged 75% on the calibrated ladder; six hit, two of them by six yards.

Recommendation: run the model as a shadow output (§9) with $0.00 at stake, apply the floor and NO-ceiling tables in §7 as selection rules in shadow, and buy the historical alternate-line pull in §11 before any YES-side promotion.

## 2. Data and method

| Source | Use | Status |
|---|---|---|
| `research/claude_architect/reports/CLA-066_scripts/pg.jsonl` (from `data/raw/nfl_week_2020..2025.csv` and the 2026 backfill) | every player-game with rushing stats | [V] 2026 runs through Week 15 plus the four Dec 24–25 games |
| `research/claude_architect/reports/CLA-081_scripts/feat.jsonl` | 6,997 running-back games with as-of features | [V] reused; builder in that folder's README |
| `data/raw/nfl_games.csv` (via `CLA-081_scripts/gm.jsonl`) | closing spread and total, Week 16 lines | [V] |
| `data/odds_api_historical/event_odds/sport=nfl/kind=close` and `kind=open` | rushing alternates | [V] 20 closing and 24 opening files exist; compressed parquet, unreadable here |
| `data/odds_api_historical/_probes/probes/nfl_event.json` | one readable snapshot: Atlanta at Washington, 15 minutes before kickoff on Dec 20, eight books | [V] |
| `data/odds_api_historical/manifest.json` | what was harvested and at what credit cost | [V] |
| `data/raw/weekend_football/20261226T1820/*.json` | Kalshi rushing ladders, 10:25 AM PT Dec 26 (580 rungs) | [V] |
| `research/freebuff_runs/fs_nfl_forward_legs.csv`, `research/loss_autopsy/legs_all.jsonl` | real Kalshi rushing legs with asks and results (Nov 29, Dec 21, Dec 25) | [V] |
| `research/nfl_specialist/week16_dec27_28_pregame_audit_2026-12-26.md` | production model against market for Week 16 | [V] |
| `research/discovery/niche_micro_stats_catalog.md` | NFL-09 (stacked boxes), NFL-10 (yards before contact) | [V] sources named there are not on disk; see §11 |

Method:

- **Population.** A running back is eligible with at least four prior games in this or the previous season and at least 3 carries a game over his last four. This set holds 634 of the 682 hundred-yard games (93%).
- **Walk-forward.** Test seasons 2022, 2023, 2024, 2025, 2026. Each is scored by a model fitted on all earlier seasons (1,815 training games for 2022, 6,142 for 2026).
- **Point in time.** Player windows end before the game. Team and opponent windows use earlier games of the same season. Two inputs are later than a morning snapshot: the spread and total are closing numbers, and vacated carries use who actually dressed, which is known about 90 minutes before kickoff.
- **Errors.** Every standard error treats the season-week as the cluster.
- **Tooling.** `python3` and DuckDB were refused in this runner. Every number comes from single-line `jq` programs; files and programs are in `research/claude_architect/reports/CLA-108_scripts/` (`README.md`). No database was opened.

## 3. How often a back reaches 100 and 125 yards [C]

### 3.1 All games with a carry, 2020–2026

| Group | Games | 100+ | Rate | 125+ | Rate |
|---|---|---|---|---|---|
| Running backs | 9,060 | 682 | 7.5% | 274 | 3.0% |
| Quarterbacks | 4,030 | 24 | 0.6% | 6 | 0.15% |
| Team-games with a 100-yard running back | 3,842 | 674 | 17.5% | 271 | 7.1% |
| Team-games with any 100-yard rusher | 3,842 | 697 | 18.1% | 277 | 7.2% |

A 16-game week produces about 5.8 hundred-yard rushers. Four in ten 100-yard games also reach 125 (274 of 682).

| Season | Running-back games | 100+ | Rate | 125+ | Rate |
|---|---|---|---|---|---|
| 2020 | 1,294 | 85 | 6.6% | 35 | 2.7% |
| 2021 | 1,341 | 99 | 7.4% | 40 | 3.0% |
| 2022 | 1,357 | 108 | 8.0% | 45 | 3.3% |
| 2023 | 1,338 | 82 | 6.1% | 28 | 2.1% |
| 2024 | 1,352 | 121 | 8.9% | 44 | 3.3% |
| 2025 | 1,332 | 100 | 7.5% | 47 | 3.5% |
| 2026 (to Dec 25) | 1,046 | 87 | 8.3% | 35 | 3.3% |

The season rate moves between 6.1% and 8.9%. A model edge smaller than about two points is inside that year-to-year swing.

### 3.2 It is a volume event

| Carries in the game | Games | 100+ | 125+ |
|---|---|---|---|
| under 10 | 5,190 | 0.2% | 0.1% |
| 10–14 | 1,880 | 4.1% | 1.3% |
| 15–19 | 1,199 | 15.8% | 5.0% |
| 20–24 | 560 | 40.7% | 14.6% |
| 25 or more | 231 | 76.6% | 45.5% |

595 of the 682 hundred-yard games (87%) came on 15 or more carries and 405 (59%) on 20 or more. Predicting a breakout is mostly predicting carries.

### 3.3 By what is known before the game (eligible set, 6,997 games; 9.1% at 100+, 3.7% at 125+)

| Carries a game, last 4 | Games | 100+ | 125+ | 100+ in 2020–23 / 2024–26 |
|---|---|---|---|---|
| under 8 | 2,625 | 2.0% | 0.5% | 2.0% / 1.9% |
| 8–12 | 1,621 | 6.4% | 2.6% | 6.9% / 5.6% |
| 12–16 | 1,572 | 12.9% | 4.4% | 11.5% / 14.7% |
| 16–20 | 845 | 20.5% | 8.4% | 19.7% / 21.3% |
| 20 or more | 334 | 30.8% | 18.6% | 26.6% / 35.2% |

| Mean rush yards, last 8 | Games | 75+ | 100+ | 125+ | 150+ |
|---|---|---|---|---|---|
| under 30 | 2,277 | 5.2% | 2.1% | 0.7% | 0.2% |
| 30–45 | 1,514 | 11.2% | 4.6% | 1.5% | 0.4% |
| 45–60 | 1,320 | 22.8% | 10.8% | 3.9% | 1.5% |
| 60–70 | 787 | 31.9% | 14.5% | 5.3% | 2.0% |
| 70–80 | 527 | 34.5% | 15.6% | 6.3% | 1.7% |
| 80–90 | 258 | 44.6% | 22.5% | 8.1% | 4.7% |
| 90 or more | 314 | 56.7% | 38.9% | 23.2% | 13.1% |

These two tables are the fair-price reference when no model run is available: a back averaging 60–80 yards is a 15% leg at 100+, not a 30% leg.

## 4. Which pre-game signals raise the probability

### 4.1 Feature definitions

All windows end before the game being predicted.

| Feature | Definition | Imputed when missing |
|---|---|---|
| `vol4` | carries per game over the player's last 4 games | n/a (eligibility) |
| `m8`, `mx8` | mean and maximum rush yards over his last 8 games | n/a |
| `sh4` | his carries ÷ team running-back carries over the team's last 4 games this season | 0 |
| `snt` (snap share trend) | offensive snap share last game minus the mean of the three before | 0 |
| `dopp` (opponent rush defence) | running-back rush yards the opponent allowed per game, its last 6 games this season (needs 3) | 92 |
| `fav` (spread) | closing spread from the team's side, positive when favoured | 0 |
| `itt` (implied team total) | `(game total + fav) / 2` | 22 |
| `vac` (vacated carries) | summed `sh4` of teammates who are absent today, counting only shares of 10% or more | 0 |
| `vacf` | the same, restricted to teammates who played the previous game ("fresh") | 0 |
| `vb` (inherited share) | `sh4 × vac / max(0.2, 1 − vac)` | 0 |
| `vbf` | `sh4 × vacf / max(0.2, 1 − vac)` | 0 |
| Vacancy cell | `vac ≥ 0.30` and `sh4 ≥ 0.25` | — |

### 4.2 Lift over the player's own history, out of sample [C]

"Expected" is the sum of walk-forward probabilities from a model that sees only `vol4`, `m8`, `mx8` and `sh4`. A ratio above 1 means the signal carries information that trailing stats miss. Test seasons 2022–2026, 100+ yards.

| Signal | Bucket | Games | Hits | Expected | Ratio | Gap in points (SE) | Ratio 2022–23 | Ratio 2024–26 |
|---|---|---|---|---|---|---|---|---|
| Vacated carries | cell, fresh | 155 | 30 | 11.1 | 2.70 | +12.2 (3.0) | 2.71 | 2.70 |
| | cell, not fresh | 124 | 20 | 7.5 | 2.67 | +10.1 (3.0) | 2.63 | 2.70 |
| | some vacancy, outside the cell | 1,200 | 112 | 92.0 | 1.22 | +1.7 (0.8) | 1.20 | 1.23 |
| | none | 3,703 | 318 | 365.3 | 0.87 | −1.3 (0.4) | 0.78 | 0.93 |
| Opponent rush defence | allows under 80 | 1,323 | 89 | 124.6 | 0.71 | −2.7 (0.7) | 0.63 | 0.78 |
| | 80–105 | 1,763 | 181 | 160.7 | 1.13 | +1.2 (0.7) | 1.06 | 1.17 |
| | 105 or more | 1,264 | 142 | 117.7 | 1.21 | +1.9 (0.7) | 1.17 | 1.23 |
| Spread | underdog by 7+ | 625 | 38 | 52.1 | 0.73 | −2.3 (1.0) | 0.68 | 0.76 |
| | underdog by 3–6.5 | 1,271 | 94 | 114.1 | 0.82 | −1.6 (0.7) | 0.83 | 0.82 |
| | within 2.5 | 1,277 | 114 | 116.4 | 0.98 | −0.2 (0.8) | 1.05 | 0.92 |
| | favoured by 3–6.5 | 1,312 | 153 | 122.8 | 1.25 | +2.3 (0.9) | 1.05 | 1.36 |
| | favoured by 7+ | 697 | 81 | 70.5 | 1.15 | +1.5 (1.2) | 1.04 | 1.21 |
| Implied team total | under 19 | 999 | 67 | 82.5 | 0.81 | −1.6 (0.7) | 0.89 | 0.74 |
| | 19–22 | 1,391 | 111 | 121.2 | 0.92 | −0.7 (0.7) | 0.93 | 0.90 |
| | 22–25 | 1,474 | 138 | 137.1 | 1.01 | +0.1 (0.9) | 0.91 | 1.07 |
| | 25 or more | 1,318 | 164 | 135.1 | 1.21 | +2.2 (0.8) | 1.10 | 1.27 |
| Game total | under 41 | 1,095 | 88 | 88.4 | 1.00 | −0.0 (0.8) | 0.86 | 1.14 |
| | 49 or more | 775 | 84 | 78.2 | 1.07 | +0.7 (1.0) | 0.76 | 1.20 |
| Snap share trend | down 10 points or more | 1,213 | 80 | 99.7 | 0.80 | −1.6 (0.7) | 0.47 | 1.02 |
| | within 10 | 2,554 | 250 | 253.4 | 0.99 | −0.1 (0.6) | 0.92 | 1.03 |
| | up 10 points or more | 1,249 | 145 | 114.9 | 1.26 | +2.4 (0.8) | 1.46 | 1.14 |

About 25 cells were examined, so a single cell at two standard errors is not a finding. What matters is stability across the two halves.

### 4.3 Joint model coefficients [C]

Logistic fit on all 6,997 games, sandwich standard errors with 143 season-week clusters. Each unit is the scaling used in the prototype (§8).

| Feature | Unit | 100+ weight (SE) | Odds × | 125+ weight (SE) | Odds × |
|---|---|---|---|---|---|
| `vol4` | +5 carries | 0.331 (0.105) | 1.39 | 0.403 (0.125) | 1.50 |
| `m8` | +25 yards | 0.433 (0.126) | 1.54 | 0.388 (0.189) | 1.47 |
| `mx8` | +35 yards | 0.109 (0.063) | 1.12 | 0.176 (0.105) | 1.19 |
| `sh4` | +25 share points | 0.245 (0.065) | 1.28 | 0.150 (0.094) | 1.16 |
| `snt` | +15 snap points | 0.115 (0.045) | 1.12 | 0.088 (0.069) | 1.09 |
| `dopp` | +25 yards allowed | 0.260 (0.053) | 1.30 | 0.227 (0.075) | 1.25 |
| `itt` | +4 points | −0.034 (0.088) | 0.97 | 0.089 (0.124) | 1.09 |
| `fav` | +6 points | 0.161 (0.078) | 1.17 | 0.029 (0.106) | 1.03 |
| `vb` | +0.15 inherited share | 0.459 (0.081) | 1.58 | 0.303 (0.136) | 1.35 |
| `vbf` | +0.15, fresh only | −0.118 (0.092) | 0.89 | −0.027 (0.175) | 0.97 |

Intercepts: −2.940 (100+) and −4.000 (125+). Across the five walk-forward folds the `dopp` weight stayed between 0.20 and 0.28 and the `vb` weight between 0.35 and 0.47. The `itt` weight moved from −0.38 to −0.03 and the `fav` weight from 0.41 to 0.16. The two are collinear, so read them together: the net effect of one point of spread is positive in every fold (0.011 to 0.023 log-odds), and the net effect of one point of game total is negative in the small early folds (−0.047) and close to zero with all data (−0.004).

Worked example: a back with 35% of the carries whose teammate with 45% is out has `vb = 0.35 × 0.45 / 0.55 = 0.29`, which multiplies his odds of 100 yards by about 2.4.

### 4.4 Verdict by signal

| Signal in the brief | Verdict | Basis |
|---|---|---|
| Vacated carries | **Strongest. Use.** | 2.7 times expected in both halves; weight 5.7 standard errors; the only block that lowers the Brier score significantly out of sample (§5.1). Freshness adds nothing: a vacancy in its second week is as strong as a new one. |
| Opponent rush defence | **Use.** | 0.71 times against defences allowing under 80, 1.21 times against 105+, stable in both halves; weight 4.9 standard errors. |
| Spread | **Use, mainly as an underdog penalty.** | Underdogs of 3+ run 0.73–0.82 times expected in both halves. The favourite boost is mostly 2024–2026. |
| Implied team total | **Do not use separately.** | Its lift (1.21 times at 25+) disappears once the spread is in the model; the game total alone shows no lift. |
| Snap share trend | **Weak positive only.** | Up 10 points: 1.26 times, positive in both halves. Down 10 points: a penalty in 2022–2023 (0.47), none in 2024–2026 (1.02). Do not veto on a falling snap share. |

## 5. Walk-forward performance [C]

Three nested arms, all logistic:

- **History**: `vol4`, `m8`, `mx8`, `sh4`.
- **Context**: adds `snt`, `dopp`, `itt`, `fav`. Servable from the morning of the game.
- **Full**: adds `vb`, `vbf`. Servable once the inactive list is out, or earlier when the absence is already certain.

The CLA-081 ladder model (least-squares mean plus an empirical shape) is scored on the same games for comparison.

### 5.1 Scores (5,182 games, 104 season-weeks)

| | Hit rate | Base rate | History | Context | Full | CLA-081 ladder |
|---|---|---|---|---|---|---|
| **100+** mean probability | 9.26% | 8.72% | 9.18% | 9.65% | 9.54% | 9.24% |
| 100+ Brier | | 0.0841 | 0.0770 | 0.0765 | 0.0757 | 0.0756 |
| 100+ calibration error | | | 1.43 pts | 1.73 pts | 0.67 pts | |
| **125+** mean probability | 3.67% | 3.63% | 3.81% | 4.02% | 3.99% | 4.16% |
| 125+ Brier | | 0.0353 | 0.0339 | 0.0340 | 0.0340 | 0.0336 |
| 125+ calibration error | | | 0.67 pts | 0.76 pts | 0.64 pts | |

| Brier difference (SE) | 100+ | 125+ |
|---|---|---|
| History − base rate | −0.00715 (0.00115) | −0.00141 (0.00054) |
| Context − History | −0.00051 (0.00033) | +0.00011 (0.00016) |
| Full − Context | −0.00077 (0.00023) | +0.00001 (0.00008) |
| Full − History | −0.00128 (0.00040) | +0.00012 (0.00016) |
| Full − CLA-081 ladder | +0.00013 (0.00030) | +0.00042 (0.00020) |

Calibration error is the games-weighted absolute gap between predicted and realised rates over the eight probability bins of §5.2.

Reading:

- At 100+ the player's own history does most of the work (6.2 standard errors). Vacated carries add a further significant gain (3.3). The other context features together are worth 1.5 standard errors, although three of them show stable bucket lifts in §4.2.
- At 125+ nothing beyond history helps, and the CLA-081 ladder model is slightly better than a direct logistic fit. Use the ladder model for 125+ and for Kalshi's 120+ and 130+ rungs (Kalshi lists no 125+ rung).
- The Full arm ranks well: area under the curve 0.790 against 0.767 for History.

### 5.2 Calibration of the Full arm at 100+

| Predicted | Games | Mean predicted | Hit rate | Hit rate 2022–23 (n) | Hit rate 2024–26 (n) |
|---|---|---|---|---|---|
| under 2% | 896 | 1.5% | 0.6% | 0.7% (299) | 0.5% (597) |
| 2–5% | 1,478 | 3.2% | 3.0% | 2.1% (630) | 3.7% (848) |
| 5–10% | 1,048 | 7.3% | 8.0% | 7.8% (485) | 8.2% (563) |
| 10–15% | 680 | 12.3% | 12.4% | 12.1% (321) | 12.5% (359) |
| 15–20% | 429 | 17.3% | 17.2% | 13.0% (184) | 20.4% (245) |
| 20–30% | 393 | 24.1% | 24.7% | 23.7% (177) | 25.5% (216) |
| 30–45% | 193 | 35.8% | 33.7% | 24.3% (70) | 39.0% (123) |
| 45% or more | 65 | 54.6% | 41.5% | 35.3% (17) | 43.8% (48) |

The model is calibrated to within a point up to 30%. Above 30% it is overconfident: 258 games predicted at 40.6% hit 35.7%. Shrinking those values with `p' = 0.30 + 0.6 × (p − 0.30)` brings the mean to 36.3% and lowers the Brier score in that group from 0.2336 to 0.2284. The 0.6 was chosen on these same games, so it needs forward confirmation (§10).

By season, hits against the Full arm's expectation: 2022 106 vs 110.4; 2023 75 vs 98.0; 2024 118 vs 102.2; 2025 96 vs 100.8; 2026 85 vs 82.8.

### 5.3 Calibration at 125+

| Predicted | Games | Mean predicted | Hit rate |
|---|---|---|---|
| under 2% | 2,586 | 0.9% | 1.0% |
| 2–5% | 1,324 | 3.3% | 3.5% |
| 5–10% | 805 | 7.0% | 6.0% |
| 10–15% | 245 | 12.0% | 9.8% |
| 15–20% | 103 | 17.1% | 19.4% |
| 20% or more | 119 | 29.8% | 20.2% |

Never serve a 125+ probability above 20% from this model.

### 5.4 Breakout tiers

Tiers are cut on the Full arm's 100+ probability.

| Tier | Probability | Games | Share of games | Mean predicted | 100+ | 100+ in 2022–23 / 2024–26 | 120+ | 125+ | 130+ | 150+ |
|---|---|---|---|---|---|---|---|---|---|---|
| T0 | under 3% | 1,592 | 30.7% | 1.9% | 0.9% | 1.0% / 0.9% | 0.6% | 0.6% | 0.5% | 0.2% |
| T1 | 3–6% | 1,044 | 20.1% | 4.3% | 5.0% | 3.7% / 5.9% | 2.1% | 1.6% | 1.1% | 0.4% |
| T2 | 6–12% | 1,095 | 21.1% | 8.8% | 8.6% | 8.2% / 8.9% | 4.6% | 3.5% | 2.6% | 1.1% |
| T3 | 12–20% | 800 | 15.4% | 15.5% | 16.3% | 14.2% / 17.9% | 6.9% | 5.5% | 5.0% | 2.6% |
| T4 | 20–30% | 393 | 7.6% | 24.1% | 24.7% | 23.7% / 25.5% | 10.9% | 8.9% | 8.1% | 4.6% |
| T5 | 30% or more | 258 | 5.0% | 40.6% | 35.7% | 26.4% / 40.4% | 19.8% | 18.2% | 15.9% | 9.3% |

Tiers T3–T5 are 28% of games and hold two thirds of all 100-yard games.

### 5.5 The vacancy cell is still under-predicted

In the 279 test games inside the vacancy cell, 50 backs reached 100 yards (17.9%). The Context arm expected 21.4 and the Full arm 35.3 (12.6%). The shortfall appears in both halves (23 hits against 15.3 expected; 27 against 19.9) and a binomial test of 50 or more hits at 12.6% gives p = 0.007.

A direct fix failed its test: replacing the probability with the larger of the model value and the cell's hit rate in earlier seasons (9.2% to 14.7%) did not lower the Brier score (+0.00006, SE 0.00007). So the cell is used asymmetrically in §7: it caps what a NO leg may be credited with, and it does not raise a YES probability.

## 6. Does the market underprice breakout legs?

### 6.1 What price history exists [V]

- The harvester's manifest shows player-prop markets were pulled at the close for 20 NFL events (2,400 credits, 120 per event) and at the open for 22 (24 opening files are on disk). The footer of the Dec 20 closing file lists `player_rush_yds_alternate` among its market keys.
- The 801 files under `kind=close_alts` cost about 19 credits each, which is the price of two game markets. CLA-081 inspected one footer there and found game alternates only; that was not re-checked here.
- The 20 closing files are compressed parquet. Only the probe copy of one event is readable.
- So a backtest of the model against historical rushing alternates is not possible from this disk with any tool. It needs the pull in §11.

### 6.2 Sportsbook alternates, Atlanta at Washington, Dec 20 [V, C]

Prices are for the Over at 99.5 and 124.5, 15 minutes before kickoff. Alternates are quoted one-sided, so the implied probability includes the book's margin.

| Back (main line) | 99.5: range of 8 books | Median implied | Best price | Context / Full model | 124.5: 4 books, implied | Full model | Result |
|---|---|---|---|---|---|---|---|
| Bijan Robinson (74.5–78.5) | +158 to +225 | 32.0% | +225 (30.8%) | 17.4% / 16.5% | 14.7–19.0% | 6.5% | 68 yards on 23 carries |
| Jacory Croskey-Merritt (60.5–65.5) | +325 to +451 | 20.7% | +451 (18.1%) | 19.3% / 16.7% | 8.3–12.5% | 6.1% | 34 on 12 |
| Brian Robinson (15.5–17.5) | +2000, +4000 | — | +4000 (2.4%) | 1.9% / 1.6% | — | 0.7% | 36 on 11 |

- No rung at any of the eight books was priced below the Full arm. The closest case is Croskey-Merritt at 99.5, where the three best prices (18.1–19.0%) sat about a point under the Context arm's 19.3%.
- For Robinson the gap is too large to be margin alone. His main line of about 76 sat well above what his previous three games (151, 18 and 31 yards) implied, and he was given 23 carries. A trailing-stats model under-rates a star after low-volume weeks; the market line holds volume information the model lacks.
- Long-shot rungs on low-volume players carry heavy margin: Rachaad White, with a main line of 9.5, was offered at +2000 (4.8%) for 100 yards.

### 6.3 Kalshi 100+ quotes for Week 16 [V, C]

Snapshot 10:25 AM PT Dec 26. Model weights are the fit on all data through Dec 25. Features assume every back who played in Weeks 13–15 is active except Bucky Irving, Bijan Robinson and Chase Brown. Results are not on disk; this table is the first forward sample to grade.

| Back | Team–opp | Carries/g last 4 | Mean yds last 8 | Share | Vacated | Context | Full | Tier | Kalshi bid/ask | Model vs quote |
|---|---|---|---|---|---|---|---|---|---|---|
| Jahmyr Gibbs | DET–NYG | 21.8 | 121 | 62% | 0 | 53.2% | 49.9% | T5 | 52/55 | 2.1 below bid |
| Tony Pollard | TEN–LV | 25.0 | 97 | 98% | 0 | 39.9% | 39.1% | T5 | 41/42 | 1.9 below bid |
| Chuba Hubbard | CAR–PIT | 21.5 | 112 | 79% | 0 | 37.2% | 37.4% | T5 | 31/33 | 4.4 above ask |
| Kenneth Walker III | KC–SF | 20.5 | 93 | 74% | 0 | 29.2% | 26.5% | T4 | 28/33 | 1.5 below bid |
| Sean Tucker | TB–ATL | 8.0 | 25 | 28% | 70% | 7.0% | 25.5% | T4 | 24/30 | inside |
| Omarion Hampton | LAC–MIA | 16.5 | 65 | 87% | 0 | 24.6% | 21.7% | T4 | 21/24 | inside |
| Braelon Allen | NYJ–NE | 17.3 | 75 | 56% | 0 | 24.3% | 21.3% | T4 | 10/15 | 6.3 above ask |
| Javonte Williams | DAL–JAX | 19.0 | 80 | 80% | 0 | 20.7% | 17.6% | T3 | 10/16 | 1.6 above ask |
| Bhayshul Tuten | JAX–DAL | 19.3 | 64 | 38% | 0 | 17.0% | 15.6% | T3 | 18/22 | 2.4 below bid |
| Jonathan Taylor | IND–CIN | 18.5 | 66 | 86% | 0 | 16.6% | 14.9% | T3 | 11/14 | 0.9 above ask |
| Travis Etienne | NO–ARI | 13.8 | 51 | 59% | 0 | 14.3% | 12.6% | T3 | 4/11 | 1.6 above ask |
| Jaylen Warren | PIT–CAR | 16.0 | 57 | 66% | 0 | 12.4% | 11.2% | T2 | 8/13 | inside |
| Christian McCaffrey | SF–KC | 14.8 | 60 | 67% | 0 | 10.7% | 10.2% | T2 | 9/15 | inside |
| Samaje Perine | CIN–IND | 7.5 | 24 | 36% | 55% | 4.5% | 9.6% | T2 | 1/8 | 1.6 above ask |
| Derrick Henry | BAL–CLE | 14.5 | 51 | 70% | 0 | 10.1% | 9.0% | T2 | 12/17 | 3.0 below bid |
| Brian Robinson | ATL–TB | 8.5 | 31 | 13% | 83% | 3.2% | 8.0% | T2 | 13/18 | 5.0 below bid |
| Jacory Croskey-Merritt | WAS–MIN | 13.8 | 51 | 67% | 0 | 8.5% | 7.6% | T2 | 7/9 | inside |
| Breece Hall | NYJ–NE | 13.8 | 44 | 44% | 0 | 8.4% | 7.4% | T2 | 2/7 | 0.4 above ask |
| Cam Skattebo | NYG–DET | 14.0 | 71 | 48% | 0 | 8.1% | 7.1% | T2 | 4/13 | inside |
| Ollie Gordon II | MIA–LAC | 13.5 | 70 | 32% | 0 | 6.0% | 6.3% | T2 | 5/17 | inside |
| Ashton Jeanty | LV–TEN | 14.0 | 35 | 59% | 0 | 6.9% | 5.8% | T1 | 3/9 | inside |
| Quinshon Judkins | CLE–BAL | 12.3 | 50 | 27% | 0 | 7.4% | 5.6% | T1 | 2/8 | inside |
| Jordan Mason | MIN–WAS | 11.5 | 41 | 55% | 0 | 5.4% | 5.1% | T1 | 6/8 | 0.9 below bid |
| Mike Washington Jr. | LV–TEN | 9.5 | 39 | 40% | 0 | 5.0% | 4.1% | T1 | 2/8 | inside |

- **In aggregate the market is at the model.** Mean Full probability 15.8%; mean Kalshi bid 13.5¢, ask 18.5¢, mid 16.0¢. The model is inside the spread for 10 backs, above the ask for 7 and below the bid for 7.
- **Only two backs are 3 points or more above the ask, and neither is a clean signal.** Hubbard is in the tier where the model is overconfident; after the §5.2 shrink he is 34.4% against a 33¢ ask. Allen shares the Jets backfield with Breece Hall (both carried in Weeks 12, 14 and 15; Allen had 24 carries in Week 15). The market is 6 points below the model and nothing on disk says which is right. It is the one open disagreement to grade.
- **Known absences are already priced.** Tucker, with Irving out for a second week, is 25.5% on the model and 24/30 on Kalshi. For Brian Robinson (Bijan Robinson out) the market is above the model.
- **At 120+ and 130+** (model values interpolated between the 100+ and 125+ fits) no back is 3 points above the ask: 19 backs average 9.8% against a 7.5/12.9 quote at 120+, and 14 average 8.5% against 6.5/11.9 at 130+.
- The production NFL model disagrees with all of this where carries are vacated. The Week 16 audit lists Sean Tucker NO 109.5 at 99.5% against a Kalshi ask of 84¢, with a projection of 26.7 yards. The audit already dropped those legs; the vacancy term here explains why the market was right.

### 6.4 Real placed legs [V, C]

**Nov 29, NO legs at 80+ to 110+ from that day's ticket files** (asks as recorded there). Seventeen legs on 13 backs at asks of 73–85¢ (mean 80.5¢); 11 won (64.7%). At the 100+ and 110+ rungs, 3 of 7 won at a mean ask of 82¢. For the two 100+ legs the ask implied a YES price near 18–22% where the Full arm had 11.9% (Hampton, final 100) and 13.3% (Taylor, final 133). Both lost. The market was again above the model, and on that day the market was closer.

**Dec 21 and Dec 25, ledger legs at 90+ and higher.**

| Leg | Ask | Full model for the NO side | Result |
|---|---|---|---|
| Rhamondre Stevenson NO 100+ | 91¢ | 92.5% | won (81 yards) |
| Kenneth Walker III NO 150+ | 93¢ | about 95% (tier T4) | won (113) |
| Blake Corum NO 120+ | 88¢ | about 82% | won (56) |
| Emanuel Wilson NO 100+ | 91¢ | 82.6% (Context arm 91.8%) | **lost** (113 on 24 carries) |
| Emanuel Wilson NO 90+ | 87¢ | below 82.6% | **lost** |

Wilson is the vacancy cell: 29% of Seattle's carries, with 62% of the backfield's carries newly absent. Without the absence the model agreed with the ask; with it, the NO side was priced 8 points above the model. When the market learned of the absence relative to that ask is not on disk. Together with Perine on Dec 26 (Kalshi 8¢ ask; 9.6% here and 12.3% on the CLA-081 ladder; about 104 yards on the sampled tape per CLA-081) that makes two fresh-vacancy cases in two days where the breakout was priced too low.

### 6.5 Verdict

- **Not supported:** a general claim that 100+ or 125+ rushing legs are underpriced. Every readable sportsbook price is above the model, and Kalshi's average quote equals it.
- **Supported as a hypothesis, on two cases:** when carries are freshly vacated, the promoted back's 100+ price can lag. For Perine the teammate was Questionable until the inactive list. CLA-081 found that about 11% of lead-back absences resolve only then, so the late version of this is a handful of games a season. Absences known days ahead (Tucker, Brian Robinson) were fully priced.
- **What it changes today:** nothing on the YES side. On the NO side, a ceiling leg on a vacancy-cell back is an 82% leg whatever the model or the ask says (§7.3).

## 7. Protected floor selection and NO ceilings

### 7.1 Floor table [C]

Hit rate of each YES rung by breakout tier, walk-forward 2022–2026.

| Tier | Games | 10+ | 15+ | 20+ | 25+ | 30+ | 35+ | 40+ | 50+ | 60+ |
|---|---|---|---|---|---|---|---|---|---|---|
| T0 | 1,592 | 60.0% | 49.7% | 39.4% | 31.5% | 25.3% | 20.2% | 17.0% | 10.5% | 6.7% |
| T1 | 1,044 | 82.8% | 74.1% | 64.5% | 55.7% | 49.4% | 42.5% | 37.0% | 26.0% | 18.5% |
| T2 | 1,095 | **93.7%** | 89.7% | 84.7% | 78.1% | 72.8% | 64.7% | 58.3% | 46.6% | 35.0% |
| T3 | 800 | 98.1% | 96.0% | **92.6%** | 89.1% | 84.6% | 80.3% | 74.0% | 61.4% | 50.4% |
| T4 | 393 | 97.7% | 96.7% | 94.9% | **92.4%** | 89.1% | 85.5% | 81.7% | 73.0% | 63.6% |
| T5 | 258 | 98.4% | 98.1% | 96.1% | 94.6% | **91.9%** | 89.5% | 86.8% | 77.5% | 69.0% |

Bold marks the highest rung at 90% or better. Stability of the bold cells across halves: T3 25+ 89.4% / 88.9%; T4 25+ 90.4% / 94.0%; T5 25+ 90.8% / 96.5%; T5 30+ 87.4% / 94.2%.

**No running back in any tier has a 90% floor at 40 yards or higher.** The best backs in the league clear 40 in 86.8% of games and 50 in 77.5%.

### 7.2 What was actually placed [V, C]

Unique rushing floor legs in the ledger, with the CLA-081 ladder probability for the same game:

| Leg | Ask | Ladder probability | Result |
|---|---|---|---|
| Stevenson 25+ YES, protected (Dec 21) | 90¢ | 81.9% | hit (81) |
| Walker 70+ YES, protected (Dec 21) | 72¢ | about 53% | hit (113) |
| James Cook 50+ YES (Dec 25) | 94¢ | 79.7% | hit (56) |
| Cook 60+ YES, protected (Dec 25) | not logged | 71.1% | **miss** (56) |
| Corum 40+ YES, protected (Dec 25) | 88¢ | 86.0% | hit (56) |
| Corum 50+ YES, protected (Dec 25) | not logged | 77.7% | hit (56) |
| Wilson 40+ YES, protected (Dec 25) | not logged | 75.8% | hit (113) |

Six of seven hit against 5.25 expected, so the sample does not contradict the ladder. None of the seven was a 90% leg on a ladder that is calibrated over 1,411 such legs (CLA-081 §8.1), and two cleared by six yards. A 94¢ ask on Cook 50+ bought a leg that the ladder and the tier table both put near 78–80%.

The market may know more than the ladder in a given game: CLA-102 found that on real NBA legs the Kalshi ask out-predicted a box-score floor model. What this backtest establishes is the base rate. Rushing floors at 40+ and above do not reach 90% for any class of back, so an ask of 88–94¢ at those rungs leaves no margin.

CLA-102 keys floors on rung ÷ prior median (`CLA-102_scripts/cla102_nfl_floor_lookup.json`); this table keys them on the breakout tier. They answer the same question from two sides and a floor should pass both.

### 7.3 NO-ceiling table [C]

Share of games finishing below each rung.

| Tier | under 80 | under 90 | under 100 | under 110 | under 120 | under 130 | under 150 |
|---|---|---|---|---|---|---|---|
| T0 | **97.6%** | 98.4% | 99.1% | 99.3% | 99.4% | 99.5% | 99.8% |
| T1 | 91.3% | 93.7% | 95.0% | **97.3%** | 97.9% | 98.9% | 99.6% |
| T2 | 82.6% | 87.3% | 91.4% | 94.0% | 95.4% | **97.4%** | 98.9% |
| T3 | 69.0% | 78.0% | 83.8% | 89.0% | 93.1% | 95.0% | **97.4%** |
| T4 | 58.3% | 67.7% | 75.3% | 82.2% | 89.1% | 91.9% | 95.4% |
| T5 | 48.4% | 57.4% | 64.3% | 74.8% | 80.2% | 84.1% | 90.7% |

Bold marks the lowest rung at 97% or better: the "safer ceiling rung" for that tier. T4 and T5 backs have none on the listed ladder.

### 7.4 Selection rules [H, built on §5 and §7.1–7.3]

Standing rules that apply to every line below: scope is the six core sports (this brief is NFL only); every Kalshi parlay keeps Protected Picks enabled; `*PROT` is mandatory on every YES player prop; stakes are in dollars; nothing here places a bet.

1. **Floor rung.** A YES rushing floor may be credited as a 90% leg only at or below the bold rung for the back's tier: T2 10+, T3 20+, T4 25+, T5 30+. T0 and T1 backs have no 90% rushing floor. The leg carries `*PROT`. This table picks the rung; it does not replace the protection.
2. **Floor price check.** Take the leg only when the ask is at least 2¢ under the table rate (for example a T4 back at 25+ at 90¢ or less). An ask more than 5¢ under the table rate is a warning, not a bargain: check the injury report and the depth chart before trusting the table over the market.
3. **Ceiling rung.** A NO rushing ceiling may be credited at the table rate only at or above the bold rung for the tier: T0 80+, T1 110+, T2 130+, T3 150+. No NO ceiling on T4 or T5 backs.
4. **Vacancy cap.** If the back is in the vacancy cell (`vac ≥ 0.30` and `sh4 ≥ 0.25`), or would be if a Questionable teammate sat, credit a NO 100+ leg with at most 82% and do not place it at an ask above 80¢. This is the Wilson rule.
5. **Exposure cap.** If the safer ceiling rung for a back is at its exposure cap, switch to a different back whose own safer rung is open. Do not drop to a tighter rung on the same back: each step down costs about 1.5 to 5 points of hit rate in the table (T2: 97.4% at 130+, 95.4% at 120+, 94.0% at 110+, 91.4% at 100+).
6. **YES breakout legs.** None. A 100+ YES leg is a 5–40% event and has no place among protected 90% legs. It stays a shadow column until the price test in §10 passes.
7. **Top-tier shrink.** Serve `0.30 + 0.6 × (p − 0.30)` above 30%.
8. **Dabble.** Slips are always exactly 16 legs. Do not use a 100+ or 125+ leg on a Dabble slip. Use the tier only two ways: never take a rushing Under on a vacancy-cell back, and prefer rushing Overs whose line is at or below the back's bold floor rung.

Applied to this week's snapshot: the lowest standard rungs Kalshi listed for the top backs were Gibbs 70+ (77/82), Pollard 50+ (83/85), Hubbard 50+ (80/81), Walker 50+ (77/81), Hampton 40+ (81/84) and Tucker 40+ (84/86). None is a 90% rung under rule 1. Etienne 25+ at 83/85 is a T3 back one rung above his bold rung (89.1% in the table), which is the closest thing to value on the floor side and still fails rule 1. No protected-series rushing tickers were in the snapshot files.

## 8. Prototype

```python
# Port of the executed jq logic. NOT RUN in this session (python3 was refused).
# Weights are the fit on all 6,997 eligible running-back games, 2020 through Dec 25, 2026.
import math

W100_CONTEXT = [-2.760, 0.324, 0.382, 0.127, 0.221, 0.186, 0.259, -0.032, 0.154]
W100_FULL    = [-2.940, 0.331, 0.433, 0.109, 0.245, 0.115, 0.260, -0.034, 0.161, 0.459, -0.118]
TIERS = [(0.30, "T5"), (0.20, "T4"), (0.12, "T3"), (0.06, "T2"), (0.03, "T1"), (0.0, "T0")]
FLOOR_RUNG   = {"T2": 10, "T3": 20, "T4": 25, "T5": 30}          # highest rung >= 90% (sec. 7.1)
FLOOR_RATE   = {"T2": 0.937, "T3": 0.926, "T4": 0.924, "T5": 0.919}
CEILING_RUNG = {"T0": 80, "T1": 110, "T2": 130, "T3": 150}       # lowest NO rung >= 97% (sec. 7.3)
CEILING_RATE = {"T0": 0.976, "T1": 0.973, "T2": 0.974, "T3": 0.974}

def features(r: dict) -> list:
    """r holds as-of values: vol4, m8, mx8, sh4, snt, dopp, tot, fav, vac, vacf (None allowed)."""
    nz = lambda v, d: d if v is None else v
    itt = None if r["tot"] is None or r["fav"] is None else (r["tot"] + r["fav"]) / 2
    den = max(0.2, 1 - r["vac"])
    return [1.0,
            (r["vol4"] - 10) / 5, (r["m8"] - 45) / 25, (r["mx8"] - 90) / 35, (r["sh4"] - 0.45) / 0.25,
            nz(r["snt"], 0.0) / 0.15, (nz(r["dopp"], 92.0) - 92) / 25,
            (nz(itt, 22.0) - 22) / 4, nz(r["fav"], 0.0) / 6,
            r["sh4"] * r["vac"] / den / 0.15, r["sh4"] * r["vacf"] / den / 0.15]

def sigmoid(z: float) -> float:
    return 1 / (1 + math.exp(-z))

def score(r: dict, inactives_known: bool, q_teammate_out: float = 0.0, r_if_out: dict = None) -> dict:
    v = features(r)
    p_ctx = sigmoid(sum(w * x for w, x in zip(W100_CONTEXT, v[:9])))
    p_full = sigmoid(sum(w * x for w, x in zip(W100_FULL, v)))
    if inactives_known or r_if_out is None:
        p = p_full
    else:                                   # blend over the Questionable teammate sitting
        p_out = sigmoid(sum(w * x for w, x in zip(W100_FULL, features(r_if_out))))
        p = (1 - q_teammate_out) * p_full + q_teammate_out * p_out
    served = p if p <= 0.30 else 0.30 + 0.6 * (p - 0.30)
    tier = next(name for cut, name in TIERS if p >= cut)
    cell = r["vac"] >= 0.30 and r["sh4"] >= 0.25
    cell_possible = cell or (r_if_out is not None and r_if_out["vac"] >= 0.30 and r_if_out["sh4"] >= 0.25)
    p_no_100 = min(1 - served, 0.82) if cell_possible else 1 - served
    return {"p100_context": p_ctx, "p100_full": p_full, "p100_served": served, "tier": tier,
            "vacancy_cell": cell, "vacancy_cell_possible": cell_possible, "p_no_100_served": p_no_100,
            "floor_rung_90": FLOOR_RUNG.get(tier), "floor_rate": FLOOR_RATE.get(tier),
            "no_ceiling_rung_97": CEILING_RUNG.get(tier), "no_ceiling_rate": CEILING_RATE.get(tier)}

def floor_ok(out: dict, rung: int, yes_ask: float) -> bool:
    return out["floor_rung_90"] is not None and rung <= out["floor_rung_90"] and yes_ask <= out["floor_rate"] - 0.02

def ceiling_ok(out: dict, rung: int, no_ask: float, at_exposure_cap: bool) -> bool:
    if at_exposure_cap or out["no_ceiling_rung_97"] is None or rung < out["no_ceiling_rung_97"]:
        return False                        # caller moves to a different back, never a tighter rung
    if out["vacancy_cell_possible"] and rung <= 110:
        return no_ask <= 0.80
    return no_ask <= out["no_ceiling_rate"] - 0.02
```

Hand check against the executed run: Gibbs in Week 16 (`vol4` 21.75, `m8` 120.75, `mx8` 205, `sh4` 0.615, `snt` 0.167, `dopp` 100.8, total 50.5, spread +6, no vacancy). The Full-arm terms sum to −0.002, a probability of 0.499, which is the value the `jq` run printed.

For 120+, 125+ and 130+ use the CLA-081 ladder model (`research/claude_architect/reports/CLA-081_scripts/README.md`, step P5), capped at 20%.

## 9. Shadow output schema

One JSON line per eligible back per scoring pass, appended to `research/nfl_specialist/shadow_logs/rush_breakout_shadow.jsonl` (proposed path; nothing was written there).

| Field | Type | Meaning |
|---|---|---|
| `run_ts_pt` | string | when the row was scored, Pacific time |
| `state` | string | `pre_inactives` or `post_inactives` |
| `season`, `week`, `game_id`, `kickoff_ts_pt` | | game key |
| `player_id`, `player`, `team`, `opp` | | player key |
| `vol4`, `m8`, `mx8`, `sh4`, `snt`, `dopp`, `fav`, `tot`, `itt`, `vac`, `vacf`, `vb`, `vbf` | number or null | inputs as served, before imputation |
| `teammate_questionable` | list | names and `sh4` of teammates listed Questionable |
| `teammate_returning` | bool | a back with `sh4 ≥ 0.10` over an earlier window is back today (not yet a model input) |
| `p100_history`, `p100_context`, `p100_full`, `p100_served` | number | §5 arms and the shrunk value |
| `p120_ladder`, `p125_ladder`, `p130_ladder` | number | CLA-081 ladder, capped at 0.20 |
| `tier` | string | T0–T5 |
| `vacancy_cell`, `vacancy_cell_possible` | bool | §4.1 and rule 4 |
| `floor_rung_90`, `floor_rate`, `no_ceiling_rung_97`, `no_ceiling_rate`, `p_no_100_served` | | §7 tables |
| `kalshi` | list | per rung: `rung`, `yes_bid`, `yes_ask`, `quote_ts_pt`, `series` (standard or protected) |
| `book_alts` | list | per book and rung: `book`, `point`, `price`, `quote_ts_pt` |
| `yes_gap_100`, `no_gap_100` | number | `p100_served − yes_ask` and `yes_bid − p100_served` |
| `action` | string | `none`, `floor_candidate`, `ceiling_candidate`, `ceiling_veto_vacancy`, `yes_watch` |
| `stake_usd` | number | always `0.00` in shadow |
| `result_yards`, `result_carries`, `graded_ts_pt` | | filled after the game |

The 24 rows in §6.3 are the first batch; their inputs are in `CLA-108_scripts/feat16.jsonl` and their quotes in `kx16.jsonl`.

## 10. Promotion criteria

Shadow stays at $0.00. Each gate names its sample and its pass mark; pass probabilities are exact binomial values computed here.

| Gate | What must be true | Sample | Pass mark | Why this mark |
|---|---|---|---|---|
| G1. Forward calibration | Full arm holds out of sample | 300 scored back-games after Dec 26 | hits within 20–35 (27.8 expected at the test-window rate); tier hit rates rise T2 < T3 < T4 | 89% chance of passing if calibrated |
| G2. Floor table | bold rungs hit 90% on real quoted legs | 150 graded floor legs chosen by rules 1–2 | at least 132 hits (88%) | passes 83% of the time if the true rate is 90%, 18% if it is 85% |
| G3. Vacancy cell | cell backs keep breaking out | next 60 cell games | at least 10 reach 100 yards | passes 65% of the time at the measured 17.9%, 5% at the 9.3% base rate |
| G4. Shrink | `0.6` shrink beats the raw value above 30% | next 100 games with `p ≥ 0.30` | lower Brier than unshrunk | chosen in sample; needs one clean look |
| G5. Price test for YES | model-selected 100+ YES legs beat their ask | 150 legs with a timestamped pre-kickoff ask near 10¢ and `p100_served ≥ ask + 0.04` | at least 22 hits | 4.4% false-pass at a true 10%; 88% power at a true 18% |

What each gate unlocks:

- **G1** unlocks rules 3–5 (ceiling rung, vacancy cap, exposure switch) as live selection filters. They only remove or re-route legs, so they need no stake step.
- **G1 + G2** unlock rule 1–2 floor legs at **$1.00 per combo**, at most one rushing floor per back and two per game, for the first 30 combos; then the normal contract-sizing rule.
- **G3** keeps or retires the vacancy cap.
- **G5** is the only route to a YES breakout leg, and then only outside protected 90% combos: **$1.00 per ticket, at most $5.00 per slate**, for the first 40 tickets. At two or three qualifying backs a week G5 cannot be met from live quotes within a season; it has to come from the historical pull in §11.

Demotion: any gate sample that fails its mark returns the rule to shadow.

## 11. Data pulls

1. **Historical rushing alternates (needed for G5).** `player_rush_yds` and `player_rush_yds_alternate` for 2023–2026 regular-season games, two snapshots a game (about 24 hours and 10 minutes before kickoff). The manifest implies 10 credits per market per event snapshot, so about 1,088 games × 2 snapshots × 2 markets × 10 = 43,520 credits, against 4,184,498 remaining and a harvest floor of 1,500,000 [V manifest; per-market cost inferred from it; how far back the provider's prop history goes is unverified here]. Store one JSONL row per book, player and rung so it is readable without parquet tooling.
2. **Export the 20 closing and 24 opening files already on disk** to JSONL on the compute plane (CoS-108 routes heavy Python there). They cover Week 15 and give an immediate 20-game check of §6.2.
3. **Kalshi ladder archive.** Save the `weekend_football` snapshot twice per slate (morning, and after inactives) with settlement values. One week gives about 24 quoted backs.
4. **Inactive-list timestamps and 2020–2025 injury reports** (CLA-081 pull 2), to turn `vac` into a pre-inactives probability with a measured chance that a Questionable back sits.
5. **Micro-stats from the catalogue.** NFL-09 (share of carries against eight or more defenders) and NFL-10 (yards before contact) come from Next Gen Stats and Pro Football Reference weekly files that are not in the repo. They are the natural next features for opponent rush defence and are untested here.

## 12. Limits

- **The market conclusion rests on thin evidence**: one game of sportsbook ladders, 24 ungraded Kalshi quotes and about 30 ticket legs from three dates. It says "no evidence of underpricing", not "proven fairly priced".
- **Inputs later than a morning snapshot**: closing spread and total, and actual inactives. The Context arm is the honest morning model; its gain over History is 1.5 standard errors.
- **Trailing stats lag role changes in both directions.** A star after quiet weeks is under-rated (Bijan Robinson, Dec 20). A back whose recent workload came while a teammate was out is likely over-rated when that teammate returns, and no feature captures it. The market sees both.
- **In-sample choices**: tier cut points, the 0.6 shrink, the 82% vacancy cap and the bucket edges in §4.2 were set after seeing the walk-forward predictions. G1, G3 and G4 exist to test them.
- **Excluded**: quarterbacks (24 hundred-yard games in 4,030), and backs with fewer than four prior games or under 3 carries a game, who produced 48 of the 682 hundred-yard games.
- **Week 16 rows assume who is active.** `vac` for Tucker, Perine and Brian Robinson reflects absences named in the Week 16 audit and the Dec 26 tape; every other back who played in Weeks 13–15 is treated as active.
- **125+ rests on 190 test hits.** The top bins there hold 119 games.
- **Weather is not used**: `nfl_games.csv` has no temperature or wind for 2026.
- **Not run**: the Python in §8 is a port. Its weights and feature scaling were checked by hand against one row; the code itself was not executed.

## Appendix: files written

`research/claude_architect/reports/CLA-108_scripts/`: `README.md` (programs and field guide), `rb.jsonl`, `wf100.jsonl`, `wf125.jsonl`, `stub16.jsonl`, `feat16.jsonl`, `kx16.jsonl`. No production file, database or log was modified.
