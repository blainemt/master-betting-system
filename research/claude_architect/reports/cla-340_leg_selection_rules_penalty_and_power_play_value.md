# CLA-340 — Leg-selection rules: penalty and power-play value (catalog NHL-07)

Claude Architect, Worker 8. Written 2026-12-27, 4:41–5:25 PM PT. Research and shadow only: nothing here changes a live ticket, a Dabble slip or production code. Follows the walk-forward brief CLA-155 and the prototype CLA-245 on the same catalog row; their results are cited as **[P]** (prior, not re-run). Everything marked **[V]** was computed in this session from files on disk.

Result cutoff: outcomes are used through 2026-12-26 only. December 27 appears as pre-bet quotes and receipts; no December 27 result was opened.

## 1. Summary

**Penalty and power-play value does not pick legs. It tells you which legs move together and how a leg loses.** The rule set below therefore has no inclusion threshold or veto built on a penalty or power-play number. It has independence rules, dollar exposure caps, a ticket lint and a post-mortem tag.

What the evidence says:

1. **No selector.** Eight pre-game penalty and power-play features were tested as vetoes on real Kalshi NHL points NO legs at 85c+ and 90c+ asks, with cut points and offsets taken only from earlier dates (11 test dates, 830 and 487 legs). None of the 16 cells beats the mid on Brier score and none of the contrasts reaches z = 2. Largest: team power-play strength at 85c+, +5.4 ± 3.1 points, in the direction that would *add* legs, not veto them. This matches CLA-155 and CLA-245 **[P]**.
2. **The mid is the leg probability.** On all 15 dates, 85c+ NO legs hit 89.2% against a 90.3c ask and an 88.9c mid (1,219 legs); 90c+ legs hit 91.4% against 92.7c and 90.8c (712 legs).
3. **No 85% star floor exists on Kalshi for NHL.** Skaters above 1.2 points per game (as of the date) recorded a point in 83.0% ± 3.6 of games (141 skater-games, 11 players); above 1.4, 85.9% ± 4.7 (64 games, 3 players). Neither clears 85% with confidence, Kalshi lists no `*PROT` NHL series, and the opponent's penalty rate or penalty kill does not move these rates.
4. **Tail totals and puck lines ignore the forecast.** Games in the top third of expected power-play goals went over 9.5 in 6.2% of cases against 10.5% in the bottom third (−4.3 ± 3.7; 380 walk-forward games). Realised power-play goals drive totals (correlation 0.43) but the forecast explains almost none of them (0.11).
5. **Power-play unit mates move together.** Two skaters on the same team who both carry power-play exposure have a points correlation of 0.21 ± 0.03 on "2+ points" and 0.17 ± 0.03 on "1+ point", against 0.05 and 0.08 for teammates without that exposure (difference z = 5.5 and 3.0; 14,215 skater-games, 61 dates). Opponents are independent. On power-play points alone the unit correlation is 0.46.
6. **Power-play exposure tells how a NO leg loses.** At 85c+, 22 of 30 losses on exposed players came through power-play points, against 26 of 102 on other players. In games with three or more power-play goals, 85c+ NO legs hit 82.4%; with none, 93.2%.

What to do with it (all log-only until Blaine approves):

- Keep penalty and power-play numbers out of leg selection, on Kalshi ladders and on Dabble.
- Price same-unit legs jointly with the correlation table in section 5.4, and treat a leg as independent only if no other leg shares its game.
- Hold dollars per power-play unit and per game under the caps in section 5.5. On the December 27 receipts one leg (Islanders not to win by 3+) sits on 14 of 28 tickets carrying $39.30 of the $80.88 staked.
- Run the ticket lint (`cla340.rules.v1`) before a bet and the power-play loss tag after settlement.

Standing orders are untouched and come first: Protected Picks on every Kalshi parlay, `*PROT` on every YES player prop, no player NO ceiling traps, no NCAAB legs on live tickets, Dabble at exactly 16 legs, dollars not units.

## 2. Scope, data and method

**Scope.** The topic is an NHL one. It has no MLB, NFL or NCAAF counterpart on disk; the NBA and NCAAB analogues (foul trouble, referee whistle, free-throw drawing) belong to CLA-331 to CLA-333 and are not re-opened. No soccer, tennis or UFC.

**Tools.** `python3` was refused in this runner, as in earlier parallel runs. All analysis ran as inline `jq` programs. No Python port was written: the rule logic is given as pseudocode (section 7.2) and as the executed `jq` stages.

**Inputs** (all JSON or JSONL; no SQLite database, parquet file or network source was opened):

| File | Rows used | Content |
|---|---:|---|
| `CLA-245_scripts/stage_b_asof.jsonl` | 21,995 skater-games, 611 games | As-of penalty and power-play features (strictly earlier games) and realised lines, Sep 29 – Dec 26 2026 |
| `CLA-155_scripts/kl155.jsonl` | 2,135 | Real Kalshi `KXNHLPTS` legs at the last pre-game quote, Dec 3–21 (14 dates), graded |
| `CLA-245_scripts/fwd26_legs.jsonl` | 292 | The same for Dec 26 |
| `CLA-245_scripts/shadow_legs_nhl07_2026-12-27.jsonl` | 108 | Dec 27 pre-game quotes with features (no outcome) |
| `CLA-335_scripts/tickets335.jsonl` | 64 | Placed-ticket receipts, Dec 26–27, pre-bet leg fields |
| `CLA-335_scripts/games_tail.jsonl` | 442 | Final scores and margins |

**Extracts built here** (`CLA-340_scripts/`): `elig340.jsonl` (14,215 eligible skater-games), `g340.jsonl` (611 games), `legs340.jsonl` (2,427 graded real legs on 15 dates joined to features and game outcomes; 2,328 eligible NO legs, 1,219 at 85c+, 712 at 90c+).

**Eligibility.** A skater-game or leg counts only when the skater, his team and the opponent each have 10 earlier games.

**Walk-forward design.** Features use only games dated before the slate. For real legs the test dates are Dec 7–26 (11 dates); for each test date the tercile cut points and the per-label offset (mean of win − ask) come from all earlier dates. Game-level tests use an expanding window with a 60-game burn-in (380 test games, Nov 2 – Dec 26). Standard errors are clustered by date; dependence estimates use a leave-one-date-out jackknife.

**Looks.** 56 hypothesis-style looks, listed in section 4.10. No promotion. Add 56 to the multiple-testing ledger.

## 3. Definitions

All from CLA-245 section 4.2 **[P]**, unchanged, computed from games dated strictly before the slate.

| Name | Definition |
|---|---|
| `pp_rate` | (Σ power-play points + 8·position mean) / (games + 8) |
| `p_pp_point` | 1 − exp(−`pp_rate`): chance of at least one power-play point |
| **PP-exposed** | eligible and `p_pp_point` ≥ 0.20 (17% of eligible skater-games; about three skaters per team per game) |
| `pts_rate` (r) | shrunk points per game: (Σ points + 8·position mean) / (games + 8) |
| `opp_pen_rel` | opponent's shrunk power-play-creating penalties per game ÷ league mean over the trailing 30 days |
| `opp_pk_index` | opponent's shrunk power-play goals against per short-handed second ÷ league rate (above 1 = weak penalty kill) |
| `team_pp_index` | own team's shrunk power-play goals per power-play second ÷ league rate |
| `team_xppg` | expected power-play goals for the skater's team tonight |
| `pen_taken_rate`, `pen_drawn_rate` | skater's shrunk penalties taken and drawn per game |
| `pp_point_share` | share of the skater's points scored on the power play |
| **PP unit** | `date token | game | team`: the set of a team's skaters in one game. Two PP-exposed legs in one unit are "same-unit" |
| **PP-driven loss** | a lost NO leg whose skater would have stayed under the rung without his power-play points |
| Rung | NO 2+ points is rung 2, NO 3+ is rung 3; rung 1 is NO 1+ |

A power-play unit here is inferred from production, not from a line chart. Projected first-unit membership (catalog NHL-05) is a separate brief.

## 4. Evidence

### 4.1 Real NO legs against the ask and the mid [V]

Eligible `KXNHLPTS` NO legs at the last pre-game quote, 15 dates (Dec 3–21 and Dec 26).

| Band | Legs | Hit % | Ask % | Mid % | Hit − ask ± SE | Hit − mid ± SE | Brier ask / mid / cal_p |
|---|---:|---:|---:|---:|---|---|---|
| Ask 85c+ | 1,219 | 89.2 | 90.3 | 88.9 | −1.2 ± 0.9 | +0.3 ± 1.0 | 0.0966 / 0.0947 / 0.0952 |
| Ask 90c+ | 712 | 91.4 | 92.7 | 90.8 | −1.3 ± 1.0 | +0.6 ± 1.0 | 0.0794 / 0.0761 / 0.0770 |

The mid is calibrated; the ask runs about 1.2 points high. Any rule has to beat the mid, not the ask.

By rung at 90c+:

| Rung | Legs | Hit % | Ask % | Lost | PP-driven losses |
|---|---:|---:|---:|---:|---:|
| 1 (NO 1+) | 18 | 55.6 | 97.2 | 8 | 2 |
| 2 (NO 2+) | 505 | 93.1 | 92.4 | 35 | 6 |
| 3 (NO 3+) | 188 | 90.4 | 93.0 | 18 | 12 |

Rung-1 NO legs quoted at 90c+ are broken quotes (CLA-335 found them all on wide books **[P]**): 20 legs at 85c+ hit 55.0% against a 96.2c ask. A rung-3 NO leg is a star leg, and two thirds of its losses come through the power play. Its shortfall against rung 2 (−3.3 points in hit − ask, z about −1.4 unclustered) is not established.

### 4.2 Walk-forward veto test, eight features [V]

Test dates Dec 7–26. "High" and "low" are the top and bottom thirds by cut points from earlier dates. The contrast is high − low in (win − ask). "Adjusted" is the ask plus the label's mean (win − ask) on earlier dates.

Ask 85c+ (830 test legs; Brier ask 0.0893, mid 0.0869):

| Feature | High: legs, hit, ask | Low: legs, hit, ask | High − low ± SE | Brier adjusted |
|---|---|---|---|---:|
| `p_pp_point` | 273, 88.6, 90.0 | 279, 91.4, 91.6 | −1.2 ± 2.4 | 0.0905 |
| `opp_pen_rel` | 302, 90.1, 90.3 | 284, 89.4, 90.6 | +1.0 ± 5.1 | 0.0910 |
| `opp_pk_index` | 274, 90.9, 90.4 | 232, 90.9, 90.0 | −0.4 ± 2.1 | 0.0898 |
| `team_pp_index` | 325, 93.5, 90.4 | 254, 88.2, 90.5 | +5.4 ± 3.1 | 0.0892 |
| `team_xppg` | 281, 91.8, 90.5 | 276, 87.3, 90.6 | +4.6 ± 2.7 | 0.0896 |
| `pen_taken_rate` | 260, 90.4, 90.8 | 287, 88.5, 90.0 | +1.1 ± 1.4 | 0.0898 |
| `pen_drawn_rate` | 271, 88.6, 89.9 | 289, 91.3, 90.9 | −1.9 ± 1.9 | 0.0900 |
| `pp_point_share` | 274, 90.1, 89.9 | 278, 92.1, 91.4 | −0.5 ± 1.6 | 0.0899 |

Ask 90c+ (487 test legs; Brier ask 0.0734, mid 0.0693):

| Feature | High: legs, hit, ask | Low: legs, hit, ask | High − low ± SE | Brier adjusted |
|---|---|---|---|---:|
| `p_pp_point` | 171, 90.1, 92.9 | 146, 92.5, 93.1 | −2.2 ± 2.5 | 0.0735 |
| `opp_pen_rel` | 192, 90.1, 92.8 | 164, 92.1, 93.1 | −1.7 ± 4.5 | 0.0746 |
| `opp_pk_index` | 163, 93.9, 92.6 | 124, 91.9, 92.7 | +2.0 ± 3.1 | 0.0740 |
| `team_pp_index` | 198, 93.9, 92.6 | 147, 92.5, 93.0 | +1.9 ± 2.5 | 0.0738 |
| `team_xppg` | 169, 93.5, 92.8 | 154, 90.3, 93.1 | +3.6 ± 2.9 | 0.0740 |
| `pen_taken_rate` | 161, 93.8, 93.0 | 171, 90.1, 92.7 | +3.4 ± 2.0 | 0.0742 |
| `pen_drawn_rate` | 146, 90.4, 92.5 | 179, 96.1, 93.0 | −5.1 ± 3.1 | 0.0730 |
| `pp_point_share` | 173, 90.2, 92.7 | 152, 93.4, 92.9 | −3.1 ± 2.4 | 0.0740 |

Reading:

- The adjusted probability beats the mid in 0 of 16 cells and beats the ask in 2 of 16, by 0.0001 and 0.0004.
- Four contrasts sit at |z| 1.6–1.7 (team power-play index and expected power-play goals at 85c+; penalties taken and drawn at 90c+). Sixteen looks produce 1.6 of those by chance, and the four are two pairs of near-duplicate features. A Bonferroni bar for 16 looks is z = 2.96.
- The frozen PP-exposed flag (0.20) on all 15 dates: at 85c+ exposed legs hit 90.2% on a 90.2c ask (306) against 88.8% on 90.4c (913), contrast +1.6 ± 2.2; at 90c+, 90.6% on 92.9c (170) against 91.7% on 92.6c (542), −1.3 ± 2.7.
- CLA-155's opponent-penalty lead (S1) is flat here at both bands, after failing its first forward day in CLA-245 **[P]**.

Size of the gap to a decision: confirming a 5-point contrast at t = 3 needs about 1,060 legs per arm at 90c+ (roughly 67 slate dates at the current 47 legs per date); a 2-point contrast needs about 6,600 per arm, which one season does not supply.

### 4.3 YES point floors for power-play producers (model-only) [V]

Chance of at least one point, eligible skater-games through Dec 26, by as-of class. Round-number thresholds, not tuned.

| Class | Skater-games | Players | 1+ point % ± SE | 2+ % | 3+ % | 1+ PP point % | Poisson claim % |
|---|---:|---:|---|---:|---:|---:|---:|
| All eligible | 14,215 | 686 | 36.9 ± 0.5 | 9.7 | 2.2 | 9.8 | 36.9 |
| `pp_rate` ≥ 0.35 (CLA-155 S2) | 802 | 58 | 66.7 ± 1.5 | 25.9 | 8.1 | 33.4 | 63.2 |
| r ≥ 1.0 | 633 | 40 | 71.6 ± 2.1 | 31.0 | 8.2 | 34.0 | 67.8 |
| r ≥ 1.2 | 141 | 11 | 83.0 ± 3.6 | 42.6 | 13.5 | 43.3 | 75.7 |
| r ≥ 1.4 | 64 | 3 | 85.9 ± 4.7 | 50.0 | 20.3 | 43.8 | 80.4 |

By period for r ≥ 1.2: before Nov 1 86.7% (15), Nov 1–13 81.3% (32), Nov 14–25 81.5% (27), Nov 26–Dec 9 78.6% (28), Dec 10–22 88.9% (36), Dec 23–26 two of three. Players with 12+ qualifying games at r ≥ 1.0: McDavid 28 of 29, Q. Hughes 87.5% (16), Draisaitl 86.2% (29), Bouchard 86.2% (29), Panarin and Robertson 83.3% (12 each), Kaprizov 80.8% (26), Celebrini 79.2% (24).

- No class clears 85% with confidence: the one-sided 95% lower bounds are 77.1% (r ≥ 1.2) and 78.2% (r ≥ 1.4), and three of the top players share one team.
- A simple Poisson claim under-states the top classes by 5–7 points, the same direction as the production v3 shortfall on power-play producers in CLA-155 **[P]**.
- The opponent adds nothing. For the S2 class, 1+ point by opponent penalty third: high 67.2% (268), middle 66.1% (304), low 67.0% (230). By opponent penalty-kill third: weak 63.7% (317), middle 67.7% (251), strong 69.7% (234): the wrong way. Top producers against a high-penalty opponent with a weak penalty kill: 65.2% (115), below the class average.
- Right tail (2+ points) for S2: high-penalty opponents 28.0% against 21.3% (+6.7 ± 4.5, approximate SE), weak penalty kill 22.1% against 29.1% (−7.0 ± 4.1). Two leads of the same size with opposite signs, on two features that should agree. In the wider PP-exposed class (2,385 games) 2+ points is 23.1 / 22.7 / 23.2% across opponent penalty thirds: flat.

On Kalshi, the two priced examples on Dec 27 were McDavid YES 1+ at 82c ask (79c bid) and Draisaitl at 78c **[P]**; only 61 real YES NHL legs are on disk. Neither is a `*PROT` market, so the standing rule excludes them whatever the hit rate.

### 4.4 Dependence between legs [V]

Residual correlation of two skaters' outcomes in one game, centred on the hit rate of each skater's points-rate bin, scaled by the binomial standard deviations; jackknife over 61 dates.

| Pair | Pairs | "1+ point" | "2+ points" |
|---|---:|---|---|
| Teammates, both PP-exposed | 3,083 | 0.168 ± 0.026 | 0.207 ± 0.028 |
| Teammates, one exposed | 30,152 | 0.065 ± 0.009 | 0.065 ± 0.010 |
| Teammates, neither exposed | 74,966 | 0.084 ± 0.007 | 0.054 ± 0.005 |
| Opponents, both exposed | 3,222 | −0.018 ± 0.023 | −0.051 ± 0.026 |
| Opponents, all | 114,692 | 0.006 ± 0.006 | −0.008 ± 0.005 |

Both-exposed minus neither, with the jackknife on the difference:

| Event | Both | Neither | Difference ± SE | z | First half / second half (both) |
|---|---:|---:|---|---:|---|
| 1+ point | 0.168 | 0.084 | +0.084 ± 0.028 | 3.0 | 0.195 / 0.145 |
| 2+ points | 0.207 | 0.054 | +0.153 ± 0.028 | 5.5 | 0.258 / 0.166 |
| 1+ point not on the power play | 0.151 | 0.083 | +0.067 ± 0.022 | 3.0 | 0.151 / 0.150 |
| 1+ power-play point | 0.461 | 0.112 | +0.349 ± 0.026 | 13 | 0.483 / 0.442 |

- The extra dependence is real in this sample. CLA-245 could not establish it on 615 real pairs (0.225 against 0.117, z 1.8 **[P]**); the estimates agree in size.
- About half of it is not the power play: exposed teammates are also linemates at even strength (0.151 without power-play points). The power play adds the rest.
- The sign matters for a parlay. Two same-unit legs on the same side hit together *more* often than the product says: both exposed skaters under 2 points 61.9% observed against 59.6% independent; both with a point 42.3% against 35.6%. A same-unit pair on opposite sides hits together less often by the same amount.
- Opponents are independent, as are skaters in different games (CLA-335, 0.00 ± 0.01 **[P]**).

### 4.5 A points leg and the same game's total [V]

Eligible skater-games joined to the final total.

| Class | Leg | Overall % | Total 0–5 | 6–7 | 8–9 | 10+ |
|---|---|---:|---:|---:|---:|---:|
| PP-exposed (2,385) | YES 1+ | 61.6 | 50.0 | 64.1 | 74.4 | 78.4 |
| PP-exposed | NO 2+ | 77.0 | 87.4 | 74.9 | 66.0 | 59.8 |
| PP-exposed | NO 3+ | 93.4 | 98.3 | — | 90.0 | 81.9 |
| Not exposed (11,830) | NO 2+ | 92.9 | 97.1 | 92.8 | 88.7 | 83.3 |
| r ≥ 1.2 (141) | YES 1+ | 83.0 | 75.4 | 85.2 | 90.9 | 8 of 8 |

Joint with "total 9 or fewer" for exposed skaters: NO 2+ and under 72.0% against a product of 70.6%; NO 3+ and under 86.6% against 85.6%; YES 1+ and under 55.0% against 56.5%. A tail-total NO leg in the same game as a points leg is not an independent booster: it adds about a point of joint chance beside a NO leg and removes about 1.5 beside a YES leg. Real 85c+ NO legs show the same slope: 96.3% in games of 0–5 goals, 87.6% at 6–7, 84.7% at 8–9, 74.5% at 10+ (CLA-335 reported the same on its panel **[P]**).

### 4.6 How NO legs lose [V]

Real NO legs at 85c+ (1,219; 132 lost):

| Slice | Legs | Hit % | Ask % | Lost | PP-driven |
|---|---:|---:|---:|---:|---:|
| Game had 0 power-play goals | 410 | 93.2 | 90.4 | 28 | 0 |
| 1 | 383 | 91.4 | 90.2 | 33 | 13 |
| 2 | 273 | 83.9 | 90.3 | 44 | 17 |
| 3 or more | 153 | 82.4 | 90.4 | 27 | 18 |
| Skater PP-exposed | 306 | 90.2 | 90.2 | 30 | 22 |
| Skater not exposed | 913 | 88.8 | 90.4 | 102 | 26 |

At 90c+: 20 of 61 losses were PP-driven (13 of 16 on exposed skaters, 7 of 45 on the rest); hit rates by game power-play goals 94.3 / 93.4 / 88.3 / 84.9%.

The ask is flat across the game's power-play count because nobody knows that count before the game. The exposure flag does not predict a loss; it predicts the loss route (73% of exposed losses are PP-driven, 25% of the rest).

### 4.7 Tail totals by the pre-game forecast [V]

380 walk-forward games (Nov 2 – Dec 26). Base rates: over 6.5 47.9%, over 7.5 25.5%, over 8.5 17.9%, over 9.5 8.7%. Totals include overtime and the shootout goal.

| Third (cut points from earlier games) | Games | Over 7.5 % | Over 8.5 % | Over 9.5 % | PP goals | Penalties |
|---|---:|---:|---:|---:|---:|---:|
| Expected PP goals: high | 113 | 26.5 | 17.7 | 6.2 | 1.42 | 5.73 |
| middle | 124 | 22.6 | 16.1 | 8.9 | 1.05 | 5.41 |
| low | 143 | 27.3 | 19.6 | 10.5 | 1.20 | 5.37 |
| Expected penalties: high | 59 | 32.2 | 22.0 | 6.8 | 1.31 | 5.93 |
| middle | 108 | 18.5 | 13.0 | 8.3 | 1.29 | 5.66 |
| low | 213 | 27.2 | 19.2 | 9.4 | 1.15 | 5.28 |

High − low: expected power-play goals −0.7 ± 4.6 (over 7.5), −1.9 ± 4.8 (over 8.5), −4.3 ± 3.7 (over 9.5); expected penalties +5.0 ± 7.0, +2.8 ± 6.0, −2.6 ± 3.4. Both high (27 games): over 9.5 once. Nothing to act on. The penalty thirds are lopsided (59 / 108 / 213) because league penalties fell through the season, the drift CLA-245 flagged **[P]**.

Correlations over 442 eligible games: expected against realised power-play goals 0.108, expected against realised penalties 0.174, expected power-play goals against the total 0.015, realised power-play goals against the total 0.43.

NO-over hit rate by realised power-play goals (442 games):

| PP goals in the game | Games | NO over 6.5 | NO over 7.5 | NO over 8.5 | NO over 9.5 |
|---|---:|---:|---:|---:|---:|
| 0 | 124 | 67.7 | 86.3 | 91.9 | 96.8 |
| 1 | 168 | 55.4 | 75.6 | 83.9 | 94.0 |
| 2 | 88 | 42.0 | 71.6 | 78.4 | 89.8 |
| 3 or more | 62 | 16.1 | 40.3 | 50.0 | 74.2 |

A tail-total booster dies in the power-play-heavy 14% of games, and those games cannot be picked out beforehand.

### 4.8 Puck-line margins by the power-play gap [V]

380 walk-forward games; the gap is the absolute difference between the two teams' expected power-play goals.

| Gap third | Games | Decided by 3+ % | By 4+ % | Higher-PP side wins % | Higher-PP side by 3+ % | Other side by 3+ % |
|---|---:|---:|---:|---:|---:|---:|
| High | 124 | 34.7 | 16.9 | 58.1 | 21.8 | 12.9 |
| Middle | 126 | 42.1 | 15.9 | 48.4 | 21.4 | 20.6 |
| Low | 130 | 36.9 | 13.8 | 46.2 | 18.5 | 18.5 |

Blowout frequency does not depend on the gap. In top-gap games the side with the weaker power-play outlook won by three or more 12.9% of the time against 18.5% in low-gap games (−5.6 ± 4.5, z 1.2). The moneyline already knows which team is better, and no moneyline is in this table, so this is a logged lead only (L3 in section 10).

### 4.9 Real tickets through the rule stage [V]

64 receipts (pre-bet fields only for Dec 27).

| | Dec 26 | Dec 27 |
|---|---:|---:|
| Tickets, dollars staked | 36, $171.68 | 28, $80.88 |
| Protected Picks recorded on | 14 | 28 |
| Tickets with NHL legs / with NHL player legs | 17 / 12 | 18 / 0 |
| NHL legs by class | 21 player NO, 15 spread NO, 6 total NO, 5 total YES, 6 team-total NO, 3 team-total YES, 4 moneyline YES | 35 spread NO, 8 team-total YES |
| Player NO legs by tier | 21 CORE (asks 90–93c, quotes 1–4c wide) | — |
| PP-exposed player legs | 4, all rung 3 (Suzuki, Matthews, Panarin, Marner) | — |
| Same-unit stacks; most legs in one unit | 0; 1 | — |
| Tickets with a booster and a player leg in one game | 0 | 0 |
| Opposed pairs in one game | 4 tickets, game legs only, none on a PP unit | 0 |
| Stage verdict | 22 BLOCK (Protected Picks off), 4 REVIEW, 10 PASS | 28 PASS |

The 22 Dec 26 tickets with Protected Picks recorded off pre-date the Dec 27 standing order; the lint flags them on replay, not as a finding about current practice. Dec 26 outcome: all 21 placed points NO legs won, so no PP-driven loss to tag.

Concentration (the same pre-bet fields):

- Dec 26: Utah–Los Angeles legs on 10 tickets, $49.91 (29.1% of the slate stake), spread over 14 different legs; the Kings unit on 3 tickets, $14.99 (8.7%).
- Dec 27 receipts: one leg, `KXNHLSPREAD-26DEC27OTTNYI-NYI3` NO at a 90c ask, on 14 of 28 tickets, $39.30 of $80.88 (48.6%).
- Dec 27 games, counted by game date (this adds one Dec 26-dated ticket of $4.98 that holds Dec 27 legs; $85.86 in all): Ottawa–Islanders on 15 tickets, $44.28 (51.6%); Colorado–Anaheim on 10, $27.08 (31.5%); Boston–New Jersey on 10, $27.06 (31.5%); Edmonton–Columbus on 6, $17.28 (20.1%); Dallas–Montreal on 6, $14.71 (17.1%).

### 4.10 Ledger of looks in this brief

| Block | Looks | Outcome |
|---|---:|---|
| Walk-forward veto contrasts, 8 features × 2 bands, plus the frozen exposed flag × 2 | 18 | No cell beats the mid; no contrast at z 2 |
| Star-floor classes: opponent penalty and penalty-kill thirds on three classes, two rungs, plus one composite | 13 | Null; two offsetting leads |
| Pair dependence cells (10) and both-minus-neither differences (4) | 14 | Dependence established (a parameter, not an edge) |
| Tail totals by forecast thirds (6) and composites (2) | 8 | Null |
| Margins by power-play gap | 3 | Null; one logged lead |
| **Total** | **56** | **0 promotions** |

## 5. Rule set `cla340.v1`

Every rule is log-only. Standing orders come first and are not restated as rules. The standing order "no player NO ceiling traps" stands: the NO-leg rows below say how an NHL player NO leg is handled where the NO-leg gate (BP-87) admits one; they do not re-admit the class.

### 5.1 The topic itself

- **R0. No penalty or power-play number selects, vetoes, promotes or re-prices a leg.** Applies to `p_pp_point`, opponent penalty rate, penalty-kill index, team power-play index, expected power-play goals, penalties taken or drawn, the Evolving-Hockey value fields they mirror, and CLA-155's S1 and S2. Evidence: 4.2, 4.3, 4.7, 4.8.
- **R1. The leg probability is the mid** (`min(model, mid)` where a calibrated model exists; CLA-184 **[P]**). The ask is about 1.2 points high on 85c+ NHL NO legs.

### 5.2 Inclusion thresholds

| Leg | Rule | Basis |
|---|---|---|
| NHL YES player prop on Kalshi | Excluded: no `*PROT` NHL series exists. If one is listed, a "1+ point" floor needs r ≥ 1.4 and a tight quote, on paper first (L4) | Standing order; 4.3 |
| NHL player NO leg, rung 1 | Excluded at any ask | 20 legs at 85c+ hit 55.0% on a 96.2c ask (4.1) |
| NHL player NO leg, rung 2+ | Only where BP-87 admits. CORE: ask ≥ 0.90 and quote under 5c wide. WATCH: ask 0.85–0.90, same width (85%+ tickets only). HOLD: quote 5c or wider, or no two-sided quote. BELOW_BAR: ask under 0.85 | 4.1; quote width CLA-125 **[P]** |
| NHL game leg (moneyline, puck line, team total, total) | No rule from this topic. Existing gates apply | 4.7, 4.8 |
| Dabble NHL "more than 0.5 points" | Admissible when r ≥ 1.2 as of the slate (83.0% ± 3.6). Between 1.0 and 1.2 the class hits 68.3% (492), no better than Dabble points More legs in general (68.3%, 41 legs **[P]**) | 4.3 |
| Dabble NHL Less legs chosen by opponent penalty rate (S1) | Not admitted on that basis | 4.2; CLA-245 **[P]** |

### 5.3 Vetoes (lint flags)

| Flag | Level | Fires when |
|---|---|---|
| `PROTECTED_PICKS_OFF` | BLOCK | the ticket does not have Protected Picks on |
| `YES_PLAYER_NOT_PROT` | BLOCK | a YES NHL player leg is not a protected market |
| `RUNG1_NO` | BLOCK | a NO 1+ player leg |
| `OPPOSED_PAIR_PP_UNIT` | REVIEW | a NO leg on a PP-exposed or unknown skater shares a game with a leg that needs goals from the same team (teammate YES, team total YES) or from the game (total YES) |
| `OPPOSED_PAIR_SAME_GAME` | REVIEW | any two legs in one game that need opposite scoring (CLA-335's definition) |
| `PP_UNIT_STACK` | REVIEW | two or more same-side legs on PP-exposed or unknown skaters in one PP unit |
| `TEAM_GROUP_OVER_2` | REVIEW | more than two player legs on one team in one game |
| `BOOSTER_SHARES_GAME_WITH_PLAYER_LEG` | REVIEW | a total, team-total or puck-line leg in the same game as a player leg |
| `WIDE_QUOTE` / `HAS_HOLD_LEG` | REVIEW | a player leg quoted 5c or wider |
| `PLAYER_NO_GATE_REQUIRED` | note | every player NO leg (reminder of the standing order) |
| `PP_UNKNOWN_COUNTS_AS_EXPOSED` | note | the skater has no feature row or fewer than 10 games |
| `RUNG3_PP_LOSS_MODE` | note | NO 3+ leg: most of its losses are PP-driven |

REVIEW means the ticket's probability must be recomputed with section 5.4 before it is compared with a floor; it is not a refusal. Opposed pairs lose joint chance (about 1.5 points per pair in 4.5); same-side stacks gain it. No veto is built on a penalty or power-play level.

### 5.4 Independence requirements

A leg may be counted as independent — in the ticket's hit probability, in the expected-miss audit, or as a "booster" — only when no other leg of the ticket is in its game. Otherwise use:

| Pair (same game) | Correlation to use | Source |
|---|---:|---|
| Same team, both PP-exposed (or unknown) | 0.21 | 4.4 |
| Same team, one exposed | 0.065 | 4.4 |
| Same team, neither exposed | 0.054 model-relative; 0.13 on real 85c+ legs against the mid (CLA-335 **[P]**). Use 0.13 where the audit wants the cautious figure | 4.4 |
| Opposing teams | 0 | 4.4 |
| Different games | 0 | CLA-335 **[P]** |
| Opposite sides in one team | the same magnitude, negative | 4.4 |

Joint chance of two legs with probabilities p₁, p₂ and correlation ρ: `p₁·p₂ + ρ·sqrt(p₁(1−p₁)·p₂(1−p₂))`. For a group, `unit_p_dep = Π pᵢ · (1 + Σ_{i<j} ρᵢⱼ·oᵢ·oⱼ)` with `oᵢ = sqrt((1−pᵢ)/pᵢ)` (first order; accurate for legs at 85%+).

A tail-total or puck-line booster in a game that also holds a player leg is not independent (4.5). The standing order asks for independent boosters, so a booster's game must hold no other leg of the ticket.

### 5.5 Exposure caps, in dollars [POLICY: need Blaine's decision]

The caps follow from dependence, not from an edge: legs in one unit or one game fail together, across tickets as well as inside one.

| Cap | Proposed default | Dec 26 games ($171.68) | Dec 27 games ($85.86) |
|---|---|---|---|
| PP-exposed legs per unit per ticket | 1 | never exceeded | no player legs |
| Player legs per team per game per ticket | 2 | never exceeded | — |
| Dollars on tickets holding legs from one PP unit, per game date | the larger of $5.00 and 10% of the slate stake | cap $17.17; highest $14.99 | — |
| Dollars on tickets holding legs from one game, per game date | the larger of $10.00 and 25% of the slate stake | cap $42.92; Utah–Los Angeles $49.91 over | cap $21.46; three games over ($44.28, $27.08, $27.06) |
| Tickets holding one identical leg, per slate | no more than a quarter of the tickets | not exceeded (3 of 36) | one leg on 14 of 28 |

The slate stake for a game date is the dollars on every ticket dated that day or holding a leg in a game that day.

When a unit or game is at its cap, **switch to a different player in a different game**. Do not move to a tighter rung on the same player and do not take a second skater from the same unit.

### 5.6 Boosters and right-tail legs

- Tail-total NO boosters (for example NO over 9.5): no penalty or power-play gate. Keep the existing goalie, expected-goals and referee filters. One booster per game, in a game with no other leg of the ticket.
- Puck-line NO legs: no gate from the power-play gap (4.8).
- Right-tail YES legs (2+ or 3+ points): none admitted. The best class reaches 50% for 2+ (r ≥ 1.4, 64 games), the opponent's penalties do not lift it (4.3), and no `*PROT` market exists.

### 5.7 By product

**Kalshi protected ladders (100x, 250x, 500x, 1000x).** Protected Picks on. NHL supplies game legs only under the standing orders; this topic adds no gate to them. Where the NO-leg gate admits NHL player NO legs, apply 5.2 to 5.5. Between rungs of the ladder, vary games as well as players: the caps in 5.5 count dollars across all tickets of the slate.

**Dabble 16-leg slips.** Exactly 16 legs; Blaine places them.

- NHL "more than 0.5 points" only at r ≥ 1.2. That is about two skaters per slate league-wide (141 skater-games on 61 dates), so NHL supplies at most two or three legs of the 16.
- Two same-unit legs on the same side are allowed and raise the slip's all-hit chance (two 83% legs: 71.3% together against 68.9% if independent). Count them with 5.4.
- Never put More on one member of a unit and Less on another in one slip.
- Do not pick Less legs by the opponent's penalty rate.
- No penalty-minute or power-play-point market is on disk for either venue; none is proposed.

### 5.8 Combo multiplier efficiency

- A leg at ask a adds a factor 1/a to the multiple. At a 90c average ask a 100x ticket needs about 44 legs, 250x 52, 500x 59, 1000x 66.
- The 1.2-point gap between ask and hit rate on 85c+ NHL NO legs compounds: (0.892 / 0.903)^44 = 0.58 of fair value at 100x and 0.45 at 1000x, before the maker's haircut. This is the reason R1 uses the mid.
- A same-unit, same-side pair adds about 2 points of joint chance over the product (5.4). Whether the maker returns any of that is not measured here; CLA-335 found same-game legs cost multiple, not accuracy **[P]**.
- Penalty and power-play features cannot improve the multiple at a given hit chance: they move neither (4.2).

## 6. Worked examples

All Dec 27 examples use pre-game quotes only. Player NO legs appear because the quotes exist, not because the standing order admits them.

### 6.1 The December 27 tickets as placed

28 receipts, 43 NHL legs (35 puck-line NO, 8 team-total YES), no player legs: 28 PASS, no flag. The exposure ledger is where the finding is: `KXNHLSPREAD-26DEC27OTTNYI-NYI3` NO sits on 14 tickets ($39.30 of $80.88). With the one Dec 26-dated ticket that also holds an Ottawa–Islanders leg, the game carries $44.28 on 15 tickets against a proposed cap of $21.46, so about eight of those tickets would have taken a leg from another game. The topic gives no reason to prefer or avoid that leg; the cap is about one game deciding half the slate.

### 6.2 A same-unit stack (Anaheim, Dec 27 quotes)

Gauthier NO 3+ (ask 0.95, bid 0.92, mid 0.935, `p_pp_point` 0.366) and LaCombe NO 2+ (0.88 / 0.84, mid 0.86, 0.367). Both exposed, same unit, same side: `PP_UNIT_STACK`.

- Independent product: 0.935 × 0.86 = 0.804.
- Joint: 0.804 × (1 + 0.21 × 0.264 × 0.403) = 0.804 × 1.0223 = 0.822.
- The pair is 1.8 points likelier to survive than the product says, and it is one risk: with the default cap the builder keeps one and takes the second leg from another game.

### 6.3 Three legs on one team

Gauthier NO 3+ (mid 0.935, exposed), Poehling NO 2+ (0.95, not exposed), Solberg NO 2+ (0.93, not exposed): `TEAM_GROUP_OVER_2`. Product 0.826; pair terms 0.065 × 0.264 × 0.229, 0.065 × 0.264 × 0.274, 0.054 × 0.229 × 0.274 sum to 0.0120; joint 0.836. Drop one of the three.

### 6.4 A capped unit: switch player, not rung

Bouchard NO 3+ (Edmonton, 0.92 / 0.91, exposed) is on tickets worth the unit cap. Not allowed: Bouchard NO 2+ (a tighter rung on the same player), or Nugent-Hopkins NO 2+ (0.86 / 0.82, exposed: the same unit; joint with Bouchard 0.790 against a product of 0.769). Allowed: a different player in a different game at the same band, for example Snuggerud NO 3+ (St. Louis, 0.95 ask) or Schenn NO 2+ (Islanders, 0.94 ask).

### 6.5 An opposed pair on a power-play unit

A NO 2+ leg on an exposed Edmonton skater with "Edmonton team total over 3.5" YES, or with the game total YES: `OPPOSED_PAIR_PP_UNIT`. Exposed NO 2+ legs hit 59.8% in games of 10+ goals against 87.4% in games of 0–5 (4.5); the two legs want different games. Keep one.

### 6.6 A tail-total booster

NO over 9.5 at a 93c mid in a game with no other leg of the ticket: admitted by this rule set with no power-play adjustment (4.7), and counted as independent. The same leg in a game holding a player NO leg is flagged `BOOSTER_SHARES_GAME_WITH_PLAYER_LEG`: price the pair jointly or move the booster.

### 6.7 A star YES floor

McDavid YES 1+ point, 82c ask, 79c bid on Dec 27 **[P]**. His class (r ≥ 1.4) hit 85.9% ± 4.7 over 64 games and he hit 28 of 29. The lint returns BLOCK (`YES_PLAYER_NOT_PROT`). It is a paper-only lead (L4).

### 6.8 December 26 post-mortem

21 points NO legs on 12 tickets; all won; 4 were PP-exposed rung-3 legs. Nothing to tag. For scale, on the whole Dec 26 board 15 of 44 lost NO legs were PP-driven (CLA-245 **[P]**).

### 6.9 A Dabble slip

Two NHL legs are wanted. McDavid and Draisaitl "more than 0.5 points" (both r ≥ 1.2, one unit): about 0.83 each, 71.3% together. Two stars from different games at the same accuracy: 68.9%. McDavid More with a teammate's Less: opposed, not allowed. The other 14 legs come from other sports under their own rules.

## 7. Prototype

### 7.1 What ran

| Piece | Ran here? |
|---|---|
| Extract builds and analysis passes P2–P10 | Yes, inline `jq`; bodies saved as `CLA-340_scripts/pass_*.jq` (transcribed from the session, not re-run from the files, because `jq -f` is refused), results in `res_P*.json` |
| Rule stage R (`stage_r_rules.jq`) on 64 real receipts | Yes; output `shadow_cla340_tickets.jsonl`. The saved file matches the executed program by checksum after removing whitespace |
| Exposure stage X (`stage_x_exposure.jq`) | Yes; output `shadow_cla340_exposure.jsonl` (30 rows) |
| Fixtures (`tests/`) | 28 fixture tickets and 25 fixture legs; stage R gives 27 rows (`expected_stage_r.jsonl`), stage X 32 rows (`expected_stage_x.jsonl`). These are recorded outputs, read by eye, not an assertion suite |
| Python port | **Not written.** `python3` is refused in this runner; section 7.2 is the specification for one |

A packaging pass built the fixtures and read the stage against them. It fixed two defects before the final run (the sign of opposite-side pairs in `unit_p_dep`, and a team-total leg with a malformed ticker being dropped); neither changed any count on the real tickets. A third (the exposure ledger split a game when tickets from two slate dates held it) is fixed in the stage X that produced the numbers above. Behaviours left as they are, are listed in section 11.

### 7.2 Logic

```
inputs: shadow leg rows (cla245.nhl07.leg.v1: ticker, side, eligible, p_pp_point)
        ticket rows (tag, slate date, stake, target multiple, protected_picks, legs[ticker, series, side, ask, bid, protected])

for each NHL leg of a ticket:
    cls   = player (KXNHLPTS, KXNHLGOAL, KXNHLAST) | total | teamtotal | spread | moneyline | other
    game, team, rung parsed from the ticker;  width = round(ask - bid, 4);  mid = (ask + bid) / 2
    pp_class = "unknown" if no shadow row or not eligible
               "exposed" if p_pp_point >= 0.20 else "not_exposed"          (player legs only)
    tier  = GAME_LEG                                   if not a player leg
            BLOCK                                      if YES and not protected, or NO with rung 1
            HOLD                                       if width >= 0.05 or no ask
            CORE / WATCH / BELOW_BAR                   by ask >= 0.90 / >= 0.85 / lower
    pp_unit_key = date token | game | team

per PP unit:  k, capped_k (exposed or unknown; also per side), stack = two or more such legs on one side, over_2 = k > 2
              unit_p_indep = product of mids
              unit_p_dep   = unit_p_indep * (1 + sum over pairs of sign * rho * o_i * o_j)
                             rho = 0.21 both capped, 0.065 one, 0.054 neither; sign = -1 for opposite sides
per game:     player legs, boosters (total, teamtotal, spread), opposed pairs, opposed pairs on a PP unit
ticket flags: section 5.3;  verdict = BLOCK if Protected Picks off or any BLOCK leg, REVIEW if any other flag, else PASS

stage X (per game date): dollars and tickets per PP unit and per game, over every ticket holding a leg that day;
              shares of the slate stake; cap flags of section 5.5
```

The stage never reads a result field. It needs the CLA-245 daily feed (its steps 1–9) for `p_pp_point`; without a feed row a player leg counts as exposed.

## 8. Shadow-output schema

### 8.1 Ticket row — `schema: "cla340.rules.v1"`

| Field | Type | Meaning |
|---|---|---|
| `rule_set`, `action`, `acted_on` | string, string, bool | `cla340.v1`, `log_only`, `false` |
| `slate_date`, `ticket_tag` | string | from the receipt |
| `stake_usd`, `target_multiple`, `n_legs`, `protected_picks` | number, number, int, bool | from the receipt; stake in dollars |
| `nhl_legs`, `nhl_player_legs`, `pp_exposed_legs`, `pp_unknown_legs` | int | counts |
| `verdict` | string | `PASS`, `REVIEW`, `BLOCK` |
| `flags` | string[] | ticket flags of section 5.3 |
| `pp_units[]` | object | `pp_unit_key`, `k`, `capped_k`, `capped_k_no`, `capped_k_yes`, `same_dir_pairs`, `opp_dir_pairs`, `unit_p_indep`, `unit_p_dep`, `stack`, `over_2` |
| `games[]` | object | `game`, `date_token`, `legs`, `player`, `boosters`, `opposed_pairs`, `opposed_pp_pairs` |
| `legs[]` | object | `ticker`, `series`, `side`, `cls`, `dir`, `game`, `date_token`, `team`, `rung`, `ask`, `bid`, `mid`, `width`, `protected`, `pp_class`, `p_pp_point`, `pp_unit_key`, `tier`, `leg_flags` |

### 8.2 Exposure row — `schema: "cla340.exposure.v1"`

`kind` `unit` or `game`; `game_date`; `pp_unit_key` or `game` + `date_token`; `tickets`; `other_slate_tickets` (tickets dated another day); `exposed_tickets` (unit) or `tickets_with_player`, `tickets_with_booster` (game); `stake_usd`; `slate_stake_usd`; `share`; `cap_usd`; `flags` (`UNIT_STAKE_OVER_CAP`, `GAME_STAKE_OVER_CAP`); `action: "log_only"`.

Note: `pp_unit_key` here is `date token | game | team`; CLA-245's leg feed uses `event_id | team` under the same name. Join on ticker, not on this key.

### 8.3 Post-mortem row

CLA-245's stage E, unchanged: the settled leg plus `post_mortem_tag` (`PP_DRIVEN_LOSS` when points minus power-play points is under the rung). Proposed additions when it is productionised: `pp_class`, `pp_unit_key`, `game_pp_goals`.

## 9. Pre-bet audit and post-mortem use

Pre-bet, per ticket:

1. Check Protected Picks is on and every YES player prop is `*PROT`.
2. Run stage R. A BLOCK stops the ticket; a REVIEW replaces the product of leg probabilities with `unit_p_dep` for each flagged group before the ticket is compared with its probability floor.
3. Expected misses use the mid per leg (R1), not the ask and not a power-play-adjusted number.
4. Run stage X over all tickets of the slate, including earlier waves; a cap flag sends the builder to another player in another game.

Post-mortem, per slate:

1. Tag lost NO legs with `PP_DRIVEN_LOSS`.
2. Report losses by `pp_class`, by the game's power-play goals and by unit. Expect about a third of 85c+ NO losses to be PP-driven (36% here), three quarters on exposed skaters. A slate far from that is a prompt to check the feed, not a trading signal.
3. Report any game or unit that took more than its cap share of the slate's lost dollars.
4. Do not re-tune any threshold from a post-mortem; log it and wait for the forward tests in section 10.

## 10. Promotion criteria

**Selector and veto use: closed.** Re-open only for a lead pre-registered below that reaches a forward, date-clustered t ≥ 3.0 against the mid, on dates after Dec 27, counted in the multiple-testing ledger (this brief adds 56 looks), then paper-tested on single contracts, then shown to Blaine. Nothing here is near that bar.

Logged leads, frozen definitions, forward from Dec 28:

| Lead | Frozen definition | Seen so far | Sample needed |
|---|---|---|---|
| L1 | NO legs at 85c+ on skaters whose `team_pp_index` is in the top third (cut from earlier dates) minus bottom third, in win − mid | +5.4 ± 3.1 against the ask, 11 test dates | about 1,400 legs per arm for t = 3 at 5 points |
| L2 | NO legs at 90c+ on skaters in the top third of `pen_drawn_rate` minus bottom third | −5.1 ± 3.1 | about 1,060 per arm |
| L3 | Puck-line NO "team does not win by 3+" on the lower-`team_xppg` side in top-gap-third games, in win − mid | 12.9% of 124 games against 18.5% | needs graded `KXNHLSPREAD` quotes (placed legs exist from Dec 26) |
| L4 | YES 1+ point for r ≥ 1.4 at the last pre-game quote, in win − ask | 85.9% ± 4.7 on 64 games; asks 78–82c | paper only; needs a `*PROT` listing to matter |

**Dependence table (5.4).** Adopt into the expected-miss audit when Blaine approves; it changes how a ticket is described, not which legs are chosen. Re-estimate monthly. Promote from model-relative to price-relative values once the both-exposed minus neither gap on real legs against the mid reaches z ≥ 3 (it is z 1.8 on 615 pairs **[P]**).

**Lint and exposure ledger.** Adopt as annotations when: a Python port is written, run, and matches the `jq` expected outputs on every fixture; the open stage behaviours in section 11 are settled; two weeks of shadow replay produce no BLOCK that a person judges wrong; the caps in 5.5 have Blaine's numbers.

**Kill.** Drop a lead when its forward contrast has the opposite sign after 30 slate dates, or stays under |t| 1 after the sample in the table.

## 11. What was verified, what was not, and limits

Verified here **[V]**: every number in sections 4.1 to 4.9, by inline `jq` over the files in section 2; the rule stage on all 64 receipts.

Not verified:

- No Python port exists. The saved `pass_*.jq` files were transcribed from the session and not re-run from the files; only `stage_r_rules.jq` was checked against the executed text.
- Results cited **[P]** (CLA-155, CLA-245, CLA-335, CLA-125, CLA-184) were not re-run. The Dabble leg file those briefs read (`research/freebuff_runs/dabble_hedge_legs.csv`) is no longer at that path, so the Dabble hit rates in 5.2 are carried, not re-checked.
- The maker's charge for same-game legs was not measured.

Limits:

- One season; 15 dates of real legs, 11 of them test dates. The clustered errors on 11 dates understate uncertainty.
- The dependence table is centred on points-rate bins, not on prices, and its unit definition is production-based, not a line chart. Half of the "power-play unit" effect is even-strength linemates.
- `unit_p_dep` is a first-order pairwise formula; it is not exact for long groups or legs far from 90%.
- Star-floor classes are small (141 and 64 skater-games) and dominated by one team.
- Game totals include overtime and the shootout goal. The Dec 26 games come from the ESPN fallback in CLA-245.
- Receipts carry settlement fields; the stage selects pre-bet fields only, and no Dec 27 outcome was read.
- The exposure caps are policy proposals sized from two slates.

Stage behaviours found on the fixtures and left unchanged (each needs a decision before the lint is used):

- A ticket row with no slate date is dropped without a trace. Three of the 67 rows in the receipt extract have no tag, date or stake and are dropped; they look like non-ticket files.
- A missing Protected Picks field is treated as off (BLOCK).
- A leg with an ask and no bid has no width, so it can still be CORE. A leg with no ask is HOLD, and its unit probability uses 0.9.
- Two rungs on the same player in one ticket are priced as a same-unit stack (0.795 for NO 2+ at an 85c mid with NO 3+ at 91c). Nested rungs should give about 0.85; a same-player check is missing.
- WATCH and BELOW_BAR legs raise no ticket flag, because the stage does not know the ticket's probability floor.
- Opposed pairs include far-apart rungs (total NO over 9 with a team total YES 2+). All four Dec 26 flags are of that kind.
- Goal and assist legs have no feature row, so they always count as exposed, and `RUNG1_NO` blocks them on evidence that came from points legs.
- A player ticker whose token starts with neither team code is assigned to the second team with no flag. A ticker with a missing rung, a null series, a null leg list or a mid of exactly 0 stops the run. None occur in the real files.

## 12. Files

`research/claude_architect/reports/CLA-340_scripts/`:

| File | Content |
|---|---|
| `README.md` | Run order, what ran, row shapes, traps |
| `pass_*.jq` (17 files) | Extract builds, the Dec 26 adapter, passes P2–P10, the Dec 27 pool pass and two stage summaries |
| `elig340.jsonl`, `g340.jsonl`, `sbp_dec.jsonl`, `legs340.jsonl` | Extracts (section 2) |
| `shadow_in_2026-12-26.jsonl` | Dec 26 leg features in the CLA-245 leg layout |
| `res_P2_walkforward_vetoes.json` | Section 4.1, 4.2 |
| `res_P3_yes_floor_classes.json` | Section 4.3 |
| `res_P4_pair_dependence.json`, `res_P4b_dependence_attribution.json` | Section 4.4 |
| `res_P5_tail_totals.json` | Section 4.7 |
| `res_P6_loss_attribution.json` | Sections 4.1, 4.6 |
| `res_P9_leg_vs_total.json` | Section 4.5 |
| `res_P10_margin_by_pp_gap.json` | Section 4.8 |
| `stage_r_rules.jq`, `shadow_cla340_tickets.jsonl` | Rule stage and its output on 64 receipts |
| `stage_x_exposure.jq`, `shadow_cla340_exposure.jsonl` | Exposure stage and its output |
| `tests/` | `fixture_tickets.jsonl` (28), `fixture_shadow_legs.jsonl` (26 rows, 25 legs), `expected_stage_r.jsonl` (27), `expected_stage_x.jsonl` (32) |
