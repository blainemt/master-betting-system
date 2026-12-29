# CLA-100: Live in-game leg selection for protected combos: cushion, pace-to-bust and safe live boosters

## Executive summary

1. **Research, spec and prototype only.** Nothing was placed, quoted or requested. No database was opened, no production file edited, no daemon touched, nothing committed or pushed. The selector specified here ("LLS-1") writes shadow rows and nothing else.
2. **Live legs on real tickets have under-delivered in the NBA.** On December's placed tickets, 243 unique NBA legs bought after tip at 85¢ or more hit 85.6% against a mean ask of 90.3¢. The 1,984 NBA legs bought before tip in the same price range hit 90.9% against 90.6¢. NHL post-tip legs did better (58 of 62, 93.5% against 91.6¢), on few games (§2.1).
3. **The safe live player class is the NO ceiling, and rebounds are the cleanest stat.** With the CLA-033 radar frozen on 2025-26 and scored on 2026-27, rebound NO ceilings with a raw model probability of 99%+ hit 99.3%, 99.6% and 99.4% at the end of Q1, half and Q3 (7,968 legs, 201 games). Points NO ceilings hit 99.1% and 99.6% at Q1 and half. Assist NO ceilings hit 98.6% to 99.2% (§2.2).
4. **The radar is overconfident near the top, so "97%" must be read as "raw 99%".** Legs the model put at 97–99% hit 93.2% to 97.9% for NO ceilings and 94.4% to 94.7% for points YES floors in the test season. LLS-1 therefore requires a raw probability of 0.99 before it calls a leg 97%+ (§2.2, §3.2).
5. **A YES floor that still needs production is not a 97% leg at any checkpoint.** After three quarters, points floors the model rated 90%+ hit 77% in both seasons. With a margin of 20+ they hit 45% (fit) and 42% (test): the starters had sat. LLS-1 adds no live YES floor; YES player props stay pre-game `*PROT` floors (§2.3, §5).
6. **Blowouts help star ceilings and hurt bench ceilings.** After Q3 with a 20+ margin, NO ceilings on high-usage players hit 98.4% to 100%. Points NO ceilings on everyone else hit about 95% to 96%, because bench players inherit the minutes. In games within 9 points, star points ceilings hit only 92.0% to 94.7% against a model 97.7% (§2.3).
7. **Pace does not carry.** Across 329 NBA games, each point of scoring above the pre-game pace through three quarters added 0.05 points to the fourth quarter. In 2,108 NCAAB games the first-half surprise carried 0.11 into the second half. Live totals should be anchored on the pre-game total, not on the game's own rate (§2.5).
8. **NHL minimum room for NO Over, by time left:** 6 goals at the end of P2, 4 with 10:00 left, 3 with 5:00 and 3:00 left, 2 with 2:00 left, never 1. From 5:00 left an empty-net-situation goal came in 69% of two-goal games and 55% of one-goal games. With 2:00 left and a one-goal lead, another goal came 55.5% of the time and two more 25.4% (§2.7).
9. **MLB rules from 7,288 games, fit on 2023–24 and tested on 2025:** NO Over needs room for 8 runs after seven innings (98.8% fit, 98.7% test) and 6 after eight (98.6%, 98.5%); 4 is enough after eight when the home team leads by 2+ (98.7%, 98.5%). Tied games are excluded. A leader by 5+ after six or seven innings, or 4+ after eight, won 98.9% to 99.8% (§2.8).
10. **NCAAB room depends on the margin.** With 2:00 left the fit-season 98th percentile of remaining points was 51 in a game within 3 and 15 in a game led by 20+. Rooms set that way hit 98.1% (5:00) and 98.6% (2:00) on 930 later games. A leader by 13+ with 10:00 or 5:00 left, or 8+ with 2:00 left, lost 5 times in 3,406 game-marks (§2.9).
11. **Protection has a clock.** A `*PROT` leg pays its pre-tip fair price only if the player appears in the first half and never after it. Of 1,108 starter-games in CLA-033, 5 (0.45%) ended that way; 22 (2.0%) ended with a third-quarter exit that protection does not cover. Once the player checks in after halftime a `*PROT` leg is an ordinary prop (§5.1).
12. **Nothing here beats the Kalshi ask yet.** No in-game prop quote is readable, so every player result is calibration against outcomes, not against price. Every LLS-1 class stays UNMODELED under the Live-Game lane's rule until it passes that gate (§8).

**Decisions for the owner** (§10): confirm that live additions are limited to NO ceilings and game-state legs; approve the logger's player block (CLA-033 ticket R2) and the in-game quote export (CLA-075 ticket L1), without which LLS-1 cannot be scored against price; confirm the dollar caps.

---

- **Author:** Claude Architect (Worker 2), 2026-12-26 (PT).
- **Labels:** **[V]** read in a repo file this session; **[C]** computed this session; **[H]** design proposal; **[P]** carried from another report, not re-verified.
- **Builds on:** CLA-075 (game-line cushion scanner LCB-1), CLA-033 (player radar PTB-1), CLA-038 (`*PROT` mechanics), `research/live_game/` (state tape, lane policy).

## 0. Scope, method and limits

**Scope.** The six core sports only: NBA, NFL, NHL, NCAAB, NCAAF, MLB. No other sport appears in any rule, table or output.

**Terms.** *Need*: events a YES leg still requires. *Room*: for a NO player ceiling with rung L and banked count x, L − x; the leg loses when the player records that many more. For NO Over, ⌊line⌋ − current total; the leg loses when remaining scoring exceeds it. *Raw p*: the model's probability before recalibration. *p_lo*: the probability used for gating, after recalibration, modifiers and a shock test.

**What was run [C].** Python and DuckDB are refused in this runner. Every number comes from single-line `jq` programs over JSON and CSV files. Outputs and programs are in `research/claude_architect/reports/CLA-100_scripts/` (Appendix A). The prototype Python in §6 was written, not executed.

| Source [V] | Content | Used for |
|---|---|---|
| `reports/CLA-033_scripts/rows.jsonl` | 24,550 NBA player-games with per-quarter rebounds, assists, points, fouls and same-season priors: 21,297 in 2025-26 ("fit"), 3,253 in 2026-27 through Dec 25 ("test") | Player floors and ceilings |
| `reports/CLA-033_scripts/ls_2025_26.jsonl`, `reports/CLA-075_scripts/nba_ls_2026_27.jsonl` | Quarter scores, 1,233 + 344 NBA games | Margins, game rules |
| `reports/CLA-099_scripts/nba_live_base.jsonl`, `ncaab_live_base.jsonl` | Checkpoint scores with pre-game spread and total: 344 NBA, 2,225 NCAAB games | Pace, NCAAB rules |
| `reports/CLA-075_scripts/nhl_goals.jsonl` | 600 NHL games, every goal with clock and empty-net flags | NHL rules |
| `research/freebuff_runs/fbq530_work/raw/sched_2023..2025.json` | MLB schedules with inning line scores; 7,288 completed regular-season games | MLB rules |
| `reports/CLA-062_scripts/gx.jsonl` | 311 NCAAF games with quarter scores | NCAAF rules |
| `research/live_game/capture/2026-12-*.jsonl` | Live state tape, 45-second cadence | NFL (21 games) |
| `research/loss_autopsy/legs_all.jsonl` | 8,440 ticket-leg rows from placed tickets, Dec 1–25 | Real post-tip legs |

**Limits.**

- No in-game prop quote is readable. Player results are scored against outcomes only.
- The 2026-27 NBA season was already inspected in CLA-033 on different legs. The parameters here are CLA-033's, frozen on 2025-26. The 0.99 threshold in §3.2 was chosen from the fit season's buckets with the test season's buckets visible. Treat all of it as development evidence; confirmatory scoring starts with the Dec 27 2026 slate.
- Points per quarter are parsed from play text and match the box score on 89.6% of player-games [P: CLA-033 §0]. Points results are indicative. Rebounds and assists match on 99%+.
- Player rungs are a fixed grid (points 10 to 40 by 5; rebounds 4 to 16 by 2; assists 2 to 14 by 2), not archived Kalshi ladders.
- Legs within a game are correlated. Game counts are given beside leg counts. Intervals are Wilson 95% on counts.
- NHL player props, MLB player props and NFL anything have no local in-game data. Their rows in §3 are design only.
- Web access is withheld in this runner.

## 1. What "safe to add" means

A live leg is safe to add to a protected combo when four things hold:

1. **Its true hit probability is at least 97%,** shown on out-of-sample outcomes for its class, at the lower confidence bound.
2. **Its failure is not tied to a leg already on the ticket.** A live leg shares nothing with the pre-game `*PROT` floors: not the game, not the player.
3. **The state it was judged on is still the state.** The feed is about a minute old (median 56 s NBA, 79 s NHL [P: CLA-075 §2.8]). The leg must still qualify after one unseen event against it.
4. **It does not weaken the ticket's protection.** A live YES player prop is `*PROT` like any other, and the selector knows whether that protection can still trigger (§5.1).

Quote value is a floor only. A leg is never added because its price looks generous; CLA-075 found that live legs the model rated far above their price hit at the price.

**Why the bar is 97%.** A $10 combo of eight pre-game `*PROT` floors at 93% each hits 55.96% of the time. Paying 1.60x, it returns $16.00 and is worth $8.95. Add one live leg priced 97¢ at full credit and the payout becomes $16.49.

| True probability of the live leg | Ticket hit chance | Expected return on $10 | Change |
|---|---:|---:|---:|
| 98.5% | 55.12% | $9.09 | +$0.14 |
| 97.0% | 54.28% | $8.95 | $0.00 |
| 94.3% (NBA points NO after Q3, test season, §2.2) | 52.77% | $8.70 | −$0.25 |
| 85.6% (December's real NBA post-tip legs, §2.1) | 47.90% | $7.90 | −$1.05 |

## 2. Evidence

### 2.1 Post-tip legs on real tickets [C]

`legs_all.jsonl` records each placed leg with `lead_h`, the hours from placement to tip (`build_legs.py:272-279` [V]). A negative value means the game had started. Rows were reduced to unique legs (ticker, side, placement date), ask 85¢ or more, graded hit or miss.

| Sport | Phase | Legs | Hit | Hit rate (95% interval) | Mean ask |
|---|---|---:|---:|---|---:|
| NBA | Before tip | 1,984 | 1,804 | 90.9% | 90.6¢ |
| NBA | After tip | 243 | 208 | **85.6% (80.6–89.5)** | 90.3¢ |
| NHL | Before tip | 427 | 381 | 89.2% | 90.0¢ |
| NHL | After tip | 62 | 58 | 93.5% (84.6–97.5) | 91.6¢ |
| NCAAB | After tip | 38 | 35 | 92.1% | 90.2¢ |
| NFL | After tip | 26 | 20 | 76.9% | 89.1¢ |

NBA post-tip legs by type: game-line NO 63 of 70, game-line YES 84 of 101, player NO 42 of 52, player YES 19 of 20. By price: 92–95¢ legs hit 69 of 79 (87.3% against 93.3¢); 96–99¢ legs hit 14 of 16.

Readings:

- The NBA shortfall is 4.7 points against the price, on at most 14 games per cell. It is the one piece of evidence with real money behind it, and it points the same way as CLA-075's replay: cushion-selected NBA legs did not beat their ask.
- These legs were chosen by the existing heuristic (`live_state.py`, "a heuristic, not new calibration" [P: CLA-033 §1.2]). They are the baseline LLS-1 must beat.
- NHL post-tip legs are consistent with their price. The sample is too small to say more.

### 2.2 NBA player legs: frozen radar on a rung grid [C]

**Model.** CLA-033's PTB-1, unchanged. At a checkpoint with banked count x and production share s:

```
mu_rem = (1 − s) · (8·mu0 + x) / (8 + s)
P(final ≥ L) = P(NB(mean mu_rem, size k) ≥ L − x)
```

Shares s and sizes k were fitted on 2025-26: rebounds 0.273 / 0.527 / 0.781 with k = 20 / 10 / 5; assists 0.288 / 0.535 / 0.805, Poisson; points 0.266 / 0.515 / 0.781 with k = 8 / 4 / 4. The prior mean mu0 is the player's mean over earlier games of the same season (10+ games).

**Legs.** Every grid rung not yet reached at the checkpoint, both sides, for players with a prior mean of 3+ rebounds, 2+ assists or 8+ points. 341,719 leg-sides had a raw probability from 0.85 to 0.9995.

**Reliability at the top, test season 2026-27 (202 games).** Hit rate, with Brier score in brackets.

| Class | Checkpoint | Raw 97–99%: legs | Hit [Brier] | Raw 99–99.95%: legs | Hit [Brier] |
|---|---|---:|---|---:|---|
| Rebounds NO | Q1 | 1,272 | 97.3% [.0260] | 2,835 | 99.3% [.0066] |
| Rebounds NO | Half | 1,246 | 97.7% [.0227] | 2,746 | 99.6% [.0043] |
| Rebounds NO | Q3 | 977 | 97.4% [.0249] | 2,387 | 99.4% [.0062] |
| Assists NO | Q1 | 755 | 96.7% [.0322] | 1,799 | 99.1% [.0094] |
| Assists NO | Half | 767 | 96.5% [.0341] | 1,542 | 99.2% [.0077] |
| Assists NO | Q3 | 502 | 96.6% [.0328] | 1,271 | 98.6% [.0140] |
| Points NO | Q1 | 1,202 | 96.0% [.0387] | 2,425 | 99.1% [.0086] |
| Points NO | Half | 1,166 | 97.9% [.0202] | 2,524 | 99.6% [.0036] |
| Points NO | Q3 | 730 | **93.2%** [.0662] | 1,779 | **97.8%** [.0217] |
| Rebounds YES | Q1 | 173 | 98.3% [.0168] | 140 | 98.6% [.0142] |
| Rebounds YES | Half | 65 | 98.5% [.0152] | 19 | 94.7% [.0518] |
| Assists YES | Q1 | 162 | 97.5% [.0241] | 93 | 100% |
| Points YES | Q1 | 208 | 94.7% [.0511] | 222 | 98.6% [.0135] |
| Points YES | Half | 177 | 94.4% [.0544] | 88 | 98.9% [.0112] |
| Points YES | Q3 | 23 | 91.3% [.0832] | 0 | |

The mean raw probability is 98.0% to 98.2% in the first band and 99.4% to 99.7% in the second.

**Same buckets, fit season 2025-26 (1,090 games).**

| Class | Raw 97–99% hit, Q1 / half / Q3 | Raw 99%+ hit, Q1 / half / Q3 |
|---|---|---|
| Rebounds NO | 97.0 / 97.4 / 96.8 | 99.3 / 99.4 / 99.2 |
| Assists NO | 95.6 / 95.9 / 96.0 | 98.8 / 99.0 / 98.5 |
| Points NO | 96.5 / 97.5 / 94.3 | 99.0 / 99.4 / 98.0 |
| Rebounds YES | 95.7 / 95.5 / none | 97.7 / 100 (19 legs) / none |
| Assists YES | 94.6 / 95.0 / none | 97.7 / 96.9 (32 legs) / none |
| Points YES | 94.6 / 93.9 / 79.6 | 96.5 / 97.7 / none |

**What a scanner would emit.** One leg per player, stat, side and checkpoint: the tightest rung whose raw probability is from 0.97 to 0.995 (the range a 92.5–98¢ price implies).

| Class | Checkpoint | Fit: legs | Fit: hit | Test: legs | Test: hit (95% interval) | Model said | Mean room or need |
|---|---|---:|---:|---:|---|---:|---:|
| Rebounds NO | Q1 | 11,624 | 97.5% | 1,932 | 97.7% (97.0–98.3) | 98.5% | 9.5 |
| Rebounds NO | Half | 11,354 | 97.9% | 1,895 | 98.2% (97.4–98.7) | 98.5% | 7.6 |
| Rebounds NO | Q3 | 9,565 | 97.4% | 1,564 | 98.0% (97.2–98.6) | 98.6% | 5.2 |
| Assists NO | Q1 | 7,750 | 96.5% | 1,236 | 97.1% | 98.6% | 7.7 |
| Assists NO | Half | 6,941 | 96.8% | 1,104 | 97.1% (95.9–97.9) | 98.5% | 5.9 |
| Assists NO | Q3 | 5,099 | 96.8% | 836 | 96.8% | 98.6% | 3.8 |
| Points NO | Q1 | 10,285 | 96.9% | 1,717 | 96.7% | 98.5% | 23.2 |
| Points NO | Half | 10,277 | 97.9% | 1,691 | 98.3% (97.6–98.9) | 98.5% | 19.4 |
| Points NO | Q3 | 7,242 | 95.1% | 1,169 | **94.3% (92.8–95.5)** | 98.6% | 11.2 |
| Rebounds YES | Q1 | 1,522 | 96.1% | 236 | 98.3% (95.7–99.3) | 98.4% | 1.7 |
| Rebounds YES | Half | 444 | 95.7% | 84 | 97.6% | 98.3% | 1.0 |
| Assists YES | Q1 | 1,292 | 95.4% | 201 | 98.0% | 98.3% | 1.2 |
| Points YES | Q1 | 1,842 | 94.6% | 280 | 95.7% | 98.4% | 4.5 |
| Points YES | Half | 1,424 | 95.0% | 226 | 95.1% (91.5–97.3) | 98.3% | 1.5 |
| Points YES | Q3 | 147 | 79.6% | 23 | 91.3% | 97.6% | 1.0 |

Every test-season cell holds 198 to 202 games, except the YES cells (23 to 159 games).

Readings:

1. **The radar overstates by 0.5 to 2 points at 97–99% for NO ceilings and by 3 to 4 for points YES floors.** It was built to price busts near 10% to 50%, where CLA-033 found it within 2.3 points. The top of the scale was never fitted.
2. **Raw 99%+ is where 97% lives.** For NO ceilings it delivered 98.5% to 99.4% in the fit season and 98.6% to 99.6% in the test season, apart from points after Q3 (98.0%, 97.8%).
3. **Points NO after Q3 is a broken cell.** 94.3% at a model 98.6%. §2.3 shows why: close games.
4. **YES floors fail the fit season at every level.** Even raw 99%+ floors hit 96.5% to 97.7% in 2025-26. The better test-season numbers rest on 19 to 222 legs per cell.
5. **No rebound or assist YES floor qualifies after Q3.** One more rebound in the fourth quarter is never a 97% event: with k = 5 it would need an expected 5.1 rebounds in the quarter.

### 2.3 Blowout benching, garbage time and close games [C]

Legs open after three quarters with a raw probability of 90%+, by absolute margin at the end of Q3.

**YES points floors** (the need is small: 1.0 point on average for the legs rated 97%+; model says 93.3% to 94.3% in every row):

| Margin after Q3 | Fit: legs | Fit: hit | Test: legs | Test: hit | Stars only (prior 18+ points): fit / test |
|---|---:|---:|---:|---:|---|
| 0–9 | 514 | 88.7% | 101 | 87.1% | 91.7% (325) / 93.4% (61) |
| 10–14 | 205 | 78.0% | 36 | 77.8% | 79.2% (149) / 87.0% (23) |
| 15–19 | 149 | 73.8% | 18 | 72.2% | 74.7% (83) / 60.0% (10) |
| 20+ | 197 | **45.2%** | 24 | **41.7%** | 45.6% (114) / 30.0% (10) |

A star who needs two more points with a 20-point margin after three quarters gets them less than half the time. The fourth quarter is not a scaled-down copy of the first three: playing time is all-or-nothing. Even in close games these floors hit 87% to 89% against a model 94%.

**NO ceilings**, stars only (prior 18+ points, 7+ rebounds or 5+ assists; model says 97.4% to 97.9% in every row):

| Margin after Q3 | Points NO: fit / test | Rebounds NO: fit / test | Assists NO: fit / test |
|---|---|---|---|
| 0–9 | 94.7% (3,124) / **92.0%** (524) | 96.5% (2,438) / 96.6% (501) | 95.7% (2,113) / 93.1% (391) |
| 10–14 | 96.6% (1,147) / 94.6% (184) | 97.3% (838) / 98.1% (157) | 95.5% (758) / 94.4% (124) |
| 15–19 | 97.1% (931) / 100% (114) | 97.5% (789) / 97.0% (100) | 97.3% (629) / 97.9% (95) |
| 20+ | **99.0%** (1,105) / 100% (159) | 98.4% (963) / 99.4% (158) | 98.5% (778) / 100% (108) |

**NO points ceilings, everyone else** (derived by subtracting the star rows from the all-player rows): with a 20+ margin they hit 95.7% in the fit season (2,647 legs) and 95.0% in the test season (361 legs). Bench players take the garbage-time minutes and shots.

Readings:

- **A blowout is a reason to hold a star's ceiling and a reason to avoid a bench player's.** This is the "switch to a different player" rule in practice: when the margin is 20+, ceilings move to starters.
- **A close game is the real hazard for star ceilings.** Stars play the whole fourth quarter, the trailing team fouls, and overtime adds five minutes. Points ceilings in games within 9 run 3 to 6 points under the model.
- CLA-075 found the same on game lines: blowouts remove overtime and shrink the upper tail of fourth-quarter scoring.

### 2.4 Foul trouble [C]

YES floors with a raw probability of 90%+, by the player's fouls at the checkpoint. "At threshold" is 2 fouls at the end of Q1, 3 at half, 4 after Q3.

| Stat, checkpoint | Fit: no trouble, hit (model) | Fit: at threshold, hit (model), legs | Test: no trouble | Test: at threshold, legs |
|---|---|---|---|---|
| Points, Q1 | 93.1% (96.4%) | 91.7% (96.4%), 312 | 94.4% | 91.3%, 46 |
| Points, half | 93.0% (95.9%) | 92.0% (95.7%), 188 | 94.6% | 94.1%, 34 |
| Points, Q3 | 77.0% (94.0%) | 73.1% (94.0%), 52 | 77.0% | 84.6%, 13 |
| Rebounds, Q1 | 93.2% (95.8%) | 91.3% (95.8%), 287 | 94.1% | 89.8%, 59 |
| Rebounds, half | 92.7% (94.3%) | 90.8% (94.3%), 142 | 92.8% | 91.7%, 36 |
| Assists, Q1 | 92.0% (95.4%) | 93.5% (95.6%), 215 | 94.4% | 97.4%, 38 |

- Threshold foul trouble costs a points or rebounds floor 1 to 2 points of hit rate in the fit season. The test season agrees in direction on 34 to 59 legs per cell. Assists show nothing.
- One foul past the threshold is too rare to score: 1 to 12 legs per cell. In the fit season those floors went 6 of 6, 8 of 9 and 0 of 4 (points) and 12 of 12 and 1 of 3 (rebounds).
- This matches CLA-033 §2.8: foul trouble mostly re-times production. It is a haircut and a flag, not a veto, for floors; and it is no comfort for a NO ceiling.

### 2.5 Pace [C]

**Players.** CLA-033 settled this: tonight's rate gets 3% to 9% weight; the banked count carries the signal. Nothing here changes that.

**Game totals.** For each game the "surprise" is points so far minus the pre-game total's share for that span. The question is how much of it repeats.

| League | Span | Games | Slope of later-span surprise on earlier-span surprise | Correlation | SD of later-span points around the pre-game share |
|---|---|---:|---:|---:|---:|
| NBA 2026-27 | Q4 on Q1–Q3 | 329 | 0.051 | 0.083 | 8.6 |
| NBA 2026-27 | Second half on first half | 329 | 0.026 | 0.022 | 12.8 |
| NCAAB 2026-27 | Second half on first half (no overtime) | 2,108 | 0.108 | 0.100 | 11.1 |

The NBA fourth quarter averaged 55.0 points, 24.3% of the pre-game total. NCAAB first halves held 47.4% of regulation points.

Readings:

- A game running 20 points over its pace after three quarters is expected to add about 1 point to the fourth. The remaining-points mean should be the pre-game total's share for the time left, plus 5% (NBA) or 11% (NCAAB) of the surprise.
- CLA-075's v0 totals model put 30% weight on the game's own rate. That is about six times too much for the NBA.
- The lane's frozen clock model loses to the ask on totals by +0.0787 Brier on 150 games [V: `NOTES_2026-12-26.md`]. Whether it uses the pre-game total was not checked here; any totals model should be tested with that anchor first (ticket S6).

### 2.6 NBA game-state rules by season [C]

CLA-075 pooled both seasons. Split here: rules read on 2025-26 (1,233 games), then counted on 2026-27 (344 games). All at the end of Q3, overtime included.

| Leg | Condition | 2025-26 | 2026-27 (95% interval) |
|---|---|---|---|
| NO Over | Fourth-quarter points must stay under 83 (room 82.5) | 98.4% | 341 / 344 = 99.1% (97.5–99.7) |
| NO Over | Under 91 (room 90.5) | 99.2% | 343 / 344 |
| YES Over | Needs 36 or fewer | 98.8% | 342 / 344 = 99.4% (97.9–99.8) |
| NO spread, either direction | Needs an 18-point swing | 98.5% | 339 / 344 = 98.5% (96.6–99.4) |
| YES leader wins | Lead 21+ | 210 / 210 | 61 / 61 (94.1–100) |
| YES leader wins | Lead 16–20 | 162 / 166 | 39 / 40 |

At halftime: second-half points reached 150 in 18 and 3 games (1.5%, 0.9%) and 160 in 8 and 0; a 28-point swing against the halftime leader happened in 5 and 2; halftime leaders by 25+ won all 56 and all 16.

The rules held out of season. They are still subject to CLA-075's replay result: NBA spread legs chosen by cushion hit 94.3% at a 97¢ price, so the spread class stays excluded.

### 2.7 NHL: goalie pull and empty net [C]

600 games, split at Nov 15 2026 (325 before, 275 after). Totals include overtime and the shootout goal.

**Remaining goals from each point, by lead.** Both folds pooled; fold counts in the rule table below.

| Time left | Lead | Games | At least 1 more | At least 2 | At least 3 | At least 4 | Games with an empty-net-situation goal |
|---|---|---:|---:|---:|---:|---:|---:|
| 5:00 | Tied | 114 | 100% | 14.9% | 6.1% | 0 | 14.9% |
| 5:00 | 1 | 203 | 66.0% | 38.9% | 2.5% | 0.5% | 54.7% |
| 5:00 | 2 | 121 | 83.5% | 21.5% | 7.4% | 0 | **69.4%** |
| 5:00 | 3+ | 162 | 49.4% | 18.5% | 3.7% | 1.2% | 27.2% |
| 3:00 | Tied | 113 | 100% | 8.0% | 2.7% | 0 | 8.0% |
| 3:00 | 1 | 213 | 59.2% | 29.6% | 1.9% | 0.5% | 57.3% |
| 3:00 | 2 | 110 | 76.4% | 10.9% | 3.6% | 0 | 74.5% |
| 3:00 | 3+ | 164 | 27.4% | 7.3% | 1.2% | 0.6% | 15.9% |
| 2:00 | Tied | 108 | 100% | 3.7% | 1.9% | 0 | 3.7% |
| 2:00 | 1 | 209 | **55.5%** | **25.4%** | 1.0% | 0 | 55.0% |
| 2:00 | 2 | 88 | 63.6% | 5.7% | 2.3% | 0 | 63.6% |
| 2:00 | 3+ | 195 | 15.4% | 3.6% | 1.5% | 0.5% | 5.6% |

An "empty-net-situation goal" is one scored into an empty net or by the side with the extra attacker, in regulation.

Readings:

- **With a one- or two-goal lead, the last five minutes are an empty-net game.** A goal of that kind came in 55% of one-goal games and 69% of two-goal games. From 2:00 left in a one-goal game there were 130 such goals in 209 games: 88 into the empty net and 42 by the trailing side.
- **A tied game always produces another goal,** in overtime or the shootout. A YES Over one goal away is therefore certain in a tied game. It is also priced at $1.00 (CLA-075 §2.7), so it is not a booster.
- **Two more goals from 2:00 left in a one-goal game: 25.4%.** Either the leader scores into the empty net and again, or the trailing side ties it and overtime adds the winner.
- **A three-goal lead is quiet.** The trailing coach rarely pulls the goalie; only 15.4% of those games saw another goal in the last 2:00.

**Minimum room for NO Over.** The leg loses when remaining goals exceed the room.

| Time left | Room | Before Nov 15 (325) | After Nov 15 (275) | Pooled (95% interval) | One goal less room |
|---|---:|---|---|---|---|
| 20:00 (end P2) | 6 | | | 597 / 600 = 99.5% (98.5–99.8) [P: CLA-075] | Room 5: 98.8% fit, **97.5% test (94.8–98.8)** |
| 10:00 | 4 | 323 / 325 | 272 / 275 | 99.2% (98.1–99.6) | Room 3: 96.7% |
| 5:00 | 3 | 324 / 325 | 273 / 275 | 99.5% (98.5–99.8) | Room 2: 95.5% |
| 3:00 | 3 | 324 / 325 | 274 / 275 | 99.7% | Room 2: 97.8% (96.3–98.7), fails the bound |
| 2:00 | 2 | 321 / 325 | 270 / 275 | 98.5% (97.2–99.2) | Room 1: 74.6% to 96.4% by lead |

CLA-075 allowed room 5 at the end of P2 on the pooled sample (98.2%). The later fold alone gives 97.5% with a lower bound of 94.8%, so LLS-1 uses 6.

**No lead state permits room 1.** Even with a three-goal lead at 2:00 left, a second goal came in 7 of 195 games (96.4%, lower bound 92.8%).

**Spread legs** [P: CLA-075 §2.3]: "NO leader wins by (lead + 3) or more" with 10:00 or less left hit 481 of 485. "NO leader by (lead + 2)" fails (91.1% with a one-goal lead at 5:00). A leader by 3+ with 5:00 left lost 1 of 162.

### 2.8 MLB: remaining runs by inning [C]

7,288 completed nine-inning-scheduled regular-season games: 4,859 in 2023–24 (fit) and 2,429 in 2025 (test). Extra innings are included in the final total.

**Remaining runs R after each full inning** (share of games with R at or above k):

| After inning | Fold | Mean R | R ≥ 5 | R ≥ 6 | R ≥ 7 | R ≥ 8 | R ≥ 9 | R ≥ 10 |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| 5 | Fit | 3.93 | 35.7% | 25.8% | 18.0% | 11.9% | 7.5% | 4.5% |
| 6 | Fit | 2.89 | 22.7% | 15.0% | 9.8% | 5.7% | 3.5% | 2.3% |
| 6 | Test | 2.88 | 21.9% | 14.7% | 10.0% | 6.6% | 4.2% | 2.7% |
| 7 | Fit | 1.91 | 11.6% | 7.0% | 4.0% | 2.2% | 1.2% | 0.7% |
| 7 | Test | 1.90 | 11.7% | 7.1% | 4.4% | 2.6% | 1.3% | 0.8% |
| 8 | Fit | 0.94 | 4.2% | 2.4% | 1.4% | 0.7% | 0.4% | 0.2% |
| 8 | Test | 0.93 | 4.1% | 2.5% | 1.5% | 0.7% | 0.2% | 0.1% |

**After eight innings the state matters more than the inning.** Fit season:

| State after 8 | Games | Mean R | R ≥ 3 | R ≥ 5 | R ≥ 7 |
|---|---:|---:|---:|---:|---:|
| Home leads by 2+ (only the top of the ninth is certain) | 1,829 | 0.46 | 5.7% | 1.3% | 0.4% |
| Home leads by 1 | 480 | 0.82 | 14.4% | 5.0% | 1.0% |
| Away leads by 3+ | 1,215 | 1.03 | 13.9% | 4.6% | 1.3% |
| Away leads by 1–2 | 864 | 1.12 | 16.1% | 4.2% | 2.1% |
| Tied | 471 | 2.39 | 38.9% | 14.0% | **5.1%** |

A tied game after eight always scores again, and with the automatic runner in extras it scores in bunches: 5.1% (fit) and 4.0% (test) of tied games added 7 or more runs.

**Rules and out-of-sample hit rates.**

| Leg | Condition | Fit 2023–24 | Test 2025 (95% interval) |
|---|---|---|---|
| NO Over | After 7 innings, room for 8 runs | 4,801 / 4,859 = 98.8% | 2,397 / 2,429 = 98.7% (98.1–99.1) |
| NO Over | After 7, room for 7 | 97.8% | 97.4%: fails the bound |
| NO Over | After 8, room for 6 | All states: 4,789 / 4,859 = 98.6%. Ties removed: 4,342 / 4,388 = 99.0% | All states: 2,392 / 2,429 = 98.5% (97.9–98.9). Ties removed: 2,152 / 2,179 = 98.8% |
| NO Over | After 8, home leads by 2+, room for 4 | 1,805 / 1,829 = 98.7% | 902 / 916 = 98.5% (97.5–99.1) |
| NO Over | After 8, home leads by 2+, room for 3 | 96.9% | 96.8%: fails |
| NO Over | After 6, room for 9 | 97.7% | 97.3%: fails. Nothing qualifies before the end of the seventh |
| NO Over | Tied after 8, any room up to 7 | 97.7% at room 7 | 97.2%: **excluded** |
| YES leader wins | Lead 5+ after 6 | 972 / 983 = 98.9% | 487 / 492 = 99.0% (97.6–99.6) |
| YES leader wins | Lead 5+ after 7 | 1,179 / 1,189 = 99.2% | 597 / 600 = 99.5% (98.5–99.8) |
| YES leader wins | Lead 4+ after 8 | 1,925 / 1,934 = 99.5% | 952 / 954 = 99.8% (99.2–99.9) |
| YES leader wins | Lead exactly 3 after 8 | 650 / 660 = 98.5% | 320 / 326 = 98.2% (96.0–99.2): borderline |
| YES leader wins | Lead 4 after 7 | 97.8% | 97.1%: fails |

The MLB season is closed, so these rules cannot be shadowed until spring. They are the only class in this report with a full-season out-of-sample test, and every rule held within 0.3 points.

### 2.9 NCAAB: margin-dependent room [C]

2,225 games with a DraftKings pre-game line: 1,295 before Dec 1 2026 (fit) and 930 from Dec 1 (test). For each time mark and margin band, the room is the fit fold's 98th percentile of remaining points (overtime included). The test column counts later games that stayed inside it.

| Time left | Margin 0–3 | 4–7 | 8–12 | 13–19 | 20+ | Test games inside the room (95% interval) |
|---|---:|---:|---:|---:|---:|---|
| Half: room (mean remaining 79–80) | 117 | 111 | 110 | 108 | 105 | 914 / 930 = 98.3% |
| 10:00: room (mean 41–45) | 74 | 80 | 64 | 59 | 58 | 907 / 930 = 97.5% (96.3–98.3): fails the bound |
| 5:00: room (mean 20–26) | 63 | 50 | 43 | 34 | 30 | 912 / 930 = 98.1% (97.0–98.8) |
| 2:00: room (mean 8–16) | **51** | 38 | 29 | 19 | **15** | 917 / 930 = 98.6% (97.6–99.2) |

Individual cells ranged from 96.0% to 100% on 110 to 271 test games each.

Readings:

- **Late in a close college game, the total is a different bet.** With 2:00 left a one-possession game needs 51 points of room for 98%: fouling, free throws and overtime. A 20-point game needs 15.
- **The 10:00 mark is unstable.** Its fit quantiles are not monotone across margin bands (80 in the 4–7 band) and the test fold slipped to 97.5%. LLS-1 starts NCAAB totals at 5:00.

**YES Over.** Using the fit fold's 3rd percentile of remaining points, later games cleared it 96.2% at half, 96.3% at 10:00 and 97.8% at 5:00 and 2:00. YES Over is excluded before 5:00 and is shadow-only after.

**Leader wins** (lost / games, fit + test):

| Time left | Lead 8–12 | Lead 13–19 | Lead 20+ |
|---|---|---|---|
| Half | | 15 / 425 lost (3.5%) | 0 / 288 |
| 10:00 | 49 / 463 (10.6%) | 3 / 413 (99.3% won, 97.9–99.8) | 0 / 528 |
| 5:00 | 9 / 390 (2.3%): fails | 0 / 406 | 0 / 633 |
| 2:00 | 2 / 373 (99.5% won, 98.1–99.9) | 0 / 398 | 0 / 655 |

**Swing against the leader.** Fit-fold 98th percentiles: 18 points from half (13 with a 20+ lead), 12 to 16 from 10:00, 8 to 11 from 5:00, 6 to 10 from 2:00. Later games stayed inside them 96.9%, 98.5%, 97.8% and 98.3% of the time. Only the 10:00 and 2:00 marks clear the bound.

CLA-099 found that the NCAAB model's calibrated probability loses to the ask in every cell [P]. These tables give cushion sizes; they do not claim an edge.

### 2.10 NCAAF and NFL [C, small]

**NCAAF**, 311 games, split by date at Nov 21 2026 (151 before, 160 after):

| Leg | Condition | Before | After |
|---|---|---|---|
| NO Over after Q3 | Room 34.5 (fails at 35 fourth-quarter points) | 150 / 151 | 158 / 160 |
| NO Over after Q3 | Room 27.5 | 140 / 151 | 144 / 160: fails |
| NO Over at half | Room 55.5 | 148 / 151 | 160 / 160 |
| YES leader wins after Q3 | Lead 17+ | 46 / 46 | 55 / 57 (pooled 98.1%, 93.2–99.5): fails the bound |
| YES leader wins at half | Lead 24+ | 14 / 14 | 19 / 19: too few |
| Swing of 17+ against the Q3 leader | | 2 / 151 | 2 / 160 |

Only "NO Over with 35 points of room after Q3" is supported (308 of 311, 99.0%, lower bound 97.2%), as CLA-075 found.

**NFL.** The state tape holds 21 completed games with a fourth-quarter row. Fourth-quarter points ranged from 3 to 28 (median 13); second-half points from 10 to 41. All 8 leaders by 14+ after Q3 won, one after a 21-point lead fell to 7. Twenty-one games support no rule. NFL game-state legs stay design-only until quarter data is restored (CLA-075 ticket L8).

## 3. LLS-1 rulebook [H]

### 3.1 Classes

"Shadow" means emitted to the shadow file and scored; never placed until §8's gates pass for that cell.

| Sport | Class | Minimum cushion (first pass) | Evidence | Status |
|---|---|---|---|---|
| NBA | Rebounds NO ceiling | Raw p ≥ 0.99 at any checkpoint (room table §3.3); rung ≥ 16 under the production gate | §2.2: 99.2–99.6% | Shadow, first in line |
| NBA | Points NO ceiling, judged at the Q1 or half checkpoint | Raw p ≥ 0.99; rung ≥ 35 under the production gate | 99.1%, 99.6% | Shadow |
| NBA | Points NO ceiling, after Q3 | Raw p ≥ 0.99 **and** margin ≥ 15 **and** player is a starter | §2.3: 97.1–100% | Shadow |
| NBA | Points NO ceiling, after Q3, margin under 15 | none | 92.0–96.6% | **Excluded** |
| NBA | Assists NO ceiling | Raw p ≥ 0.99; after Q3 only with margin ≥ 15 | 98.5–99.2% | Shadow, second tier |
| NBA | Any NO ceiling on a non-starter with margin 20+ after Q3 | none | 95.0–95.7% | **Excluded** |
| NBA | YES floor still needing production, any stat | none | §2.2–2.3: 77% to 96.5% | **Excluded** as a live add; scored in shadow before halftime only |
| NBA | Cleared floor (need ≤ 0) | none | Priced $1.00; no lift (CLA-075 §2.7) | **Excluded** |
| NBA | NO Over | After Q3: room 82.5; room 78.5 if margin ≥ 11; add 35 if margin ≤ 6 inside 5:00 | §2.6; CLA-075 | Shadow |
| NBA | YES Over | After Q3: need ≤ 36 | §2.6 | Shadow |
| NBA | YES leader wins | Lead ≥ 21 after Q3, or ≥ 25 at half | 271 / 271; 72 / 72 | Shadow |
| NBA | NO spread | none | Replay 94.3% at 97¢ (CLA-075) | **Excluded** |
| NHL | NO Over | Room 6 / 4 / 3 / 3 / 2 at 20:00 / 10:00 / 5:00 / 3:00 / 2:00 left; no net empty at evaluation | §2.7 | Shadow |
| NHL | NO leader wins by (lead + 3)+ | 10:00 or less left | 481 / 485 | Shadow |
| NHL | YES leader wins | Lead 3+ with 5:00 or less left | 161 / 162 | Shadow |
| NHL | YES Over; NO leader by (lead + 2); any leg with room 1 | none | §2.7 | **Excluded** |
| NHL | Player NO ceilings (shots, points) | Same NB form; period shares not yet fitted | No data | Design only |
| NHL | YES player props | none: no `*PROT` series for the NHL [P: CLA-075 §3.7] | Standing rule | **Excluded** |
| MLB | NO Over | After 7: room 8. After 8: room 6, or room 4 if the home team leads by 2+. Never when tied | §2.8 | Shadow from Opening Day |
| MLB | YES leader wins | Lead 5+ after 6 or 7; 4+ after 8 | §2.8 | Shadow from Opening Day |
| MLB | Player props (strikeouts, hits) | none | No in-game data | Design only |
| NCAAB | NO Over | From 5:00: room by margin band (§2.9 table) | 98.1%, 98.6% | Shadow |
| NCAAB | YES leader wins | Lead 13+ at 10:00 or 5:00; 8+ at 2:00; 20+ at half | 5 lost in 3,406 game-marks at the first three; 0 of 288 at half | Shadow |
| NCAAB | NO spread | Swing needed ≥ 17 at 10:00 or ≥ 11 at 2:00 | 98.5%, 98.3% | Shadow |
| NCAAB | YES Over; any total before 5:00 | none | 96.2–97.8% | **Excluded** |
| NCAAF | NO Over | After Q3: room 34.5 | 308 / 311 | Shadow |
| NCAAF | Anything else | none | Fails the bound | **Excluded** |
| NFL | Any game-state leg | none | 21 games | Design only |
| NFL | YES player floor | `*PROT` series; no in-game stat feed is stored | No data | Design only |

### 3.2 Probability estimate

```
p_raw    = class model (player NB of §2.2; NHL Poisson of CLA-075 §3.3; table lookup elsewhere)
p_recal  = recal[class][checkpoint](p_raw)          # v0 map below, refit walk-forward
p_mod    = p_recal + modifier points                # §3.4
p_shock  = same pipeline after one unseen event against the leg
p_lo     = min(p_mod, p_shock)
qualify  = p_lo ≥ 0.97  and  first-pass cushion of §3.1
```

**v0 recalibration map** (fit season hit rates; test season in brackets):

| Class | Raw 0.97–0.99 maps to | Raw ≥ 0.99 maps to |
|---|---|---|
| Rebounds NO | 0.970 [0.975] | 0.993 [0.994] |
| Assists NO | 0.958 [0.966] | 0.988 [0.990] |
| Points NO, Q1 and half | 0.970 [0.970] | 0.992 [0.994] |
| Points NO, after Q3 | 0.943 [0.932] | 0.980 [0.978] |
| YES floors, any | 0.950 [0.913–1.0 by cell] | 0.970 [0.947–1.0 by cell]; not used for adds |

For table-lookup classes, p_recal is the lower Wilson bound of the cell's pooled hit rate, never the point estimate.

**Shock events:** one more rebound or assist, three more points, for player ceilings; +1 goal (NHL); +6 points (NBA total), +5 (NCAAB total), +8 (football); +2 runs (MLB, a two-run homer).

### 3.3 Minimum room for a raw 99% player ceiling

Smallest distance from the banked count to the rung, by expected remaining production mu_rem [C, from the model]:

| Rebounds: mu_rem | 1 | 1.5 | 2 | 2.5 | 3 | 4 | 5 | 6 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Q1 (k = 20) | 5 | 6 | 7 | 8 | 9 | 11 | 13 | 15 |
| Half (k = 10) | 5 | 6 | 8 | 9 | 10 | 12 | 14 | 16 |
| After Q3 (k = 5) | 5 | 7 | 8 | 9 | 11 | 13 | 15 | 18 |

| Assists: mu_rem | 0.5 | 1 | 1.5 | 2 | 3 | 4 | 5 | 6 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Any checkpoint (Poisson) | 4 | 5 | 6 | 7 | 9 | 10 | 12 | 13 |

| Points: mu_rem | 3 | 4 | 6 | 8 | 10 | 12 | 15 | 20 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Q1 (k = 8) | 10 | 12 | 16 | 20 | 24 | 29 | 35 | 45 |
| Half and after Q3 (k = 4) | 11 | 14 | 19 | 24 | 29 | 34 | 42 | 54 |

Worked example: a 10-rebound-a-night player has 8 after three quarters. mu_rem = 0.219 × (80 + 8) ÷ 8.781 = 2.19. A raw 99% needs a rung at least 9 above the banked count: NO 18+, or NO 16+ only at a raw probability below 0.99. With 5 banked, mu_rem = 2.12 and NO 14+ qualifies on the model, but the production gate refuses rebound NO rungs under 16 (`preplacement_gate.py:3561` [V]), so the selector moves to another player (§5.3).

### 3.4 Modifiers

| Modifier | Trigger | Effect | Evidence |
|---|---|---|---|
| Close game, star ceiling | After Q3, margin ≤ 9, player prior ≥ 18 points / 7 rebounds / 5 assists | Points −3.0 points of probability; assists −2.0; rebounds −1.2 | §2.3 |
| Blowout, star ceiling | After Q3, margin ≥ 20, starter | +0.8, capped at the recalibrated value | §2.3 |
| Garbage time, bench ceiling | After Q3, margin ≥ 20, non-starter | Exclude | §2.3 |
| Blowout, any floor | After Q3, margin ≥ 10 | Exclude | §2.3: 78% or worse |
| Foul trouble, floor | At threshold (2 / 3 / 4 fouls at Q1 / half / Q3) | −1.5; flag | §2.4 |
| Foul trouble, floor | One past threshold | Exclude | Too rare to price |
| Foul trouble, ceiling | Any | No credit | CLA-033 §2.8 |
| Absence | Starter off the floor 10+ game minutes, margin under 15 | Floors: exclude. Ceilings: no credit | CLA-033 §2.9: 31% never return |
| Overtime risk, ceiling | Margin ≤ 5 inside the last 5:00 | Shock becomes two events (points: +6) | 8–9% overtime when within 5 after Q3 [P: CLA-033 §2.10] |
| NHL empty net | Net empty at evaluation | Skip the cycle for every leg: at the empty-net rate a goal lands inside the feed's 79-second age about half the time [P: CLA-075 §2.8] | §2.7 |
| NHL late one- or two-goal lead | Lead 1–2 with under 3:00 left | Blackout for spread and leader-margin legs. Totals keep the §3.1 room, which was measured with pulls included | §2.7 |
| NHL power play | Power play in progress and room exactly at the minimum | Skip one cycle | CLA-075 §4 |
| MLB tie | Tied after 7 or later | Exclude totals | §2.8 |
| NCAAB close and late | Margin ≤ 7 inside 5:00 | Use the 0–3 band's room | §2.9 |
| Pace | Any total | Remaining mean = pre-game share + 0.05 × surprise (NBA), 0.11 × surprise (NCAAB) | §2.5 |

## 4. Feature definitions [H]

All features are computed from plays and state rows stamped at or before the decision time t.

| Feature | Definition | Source today |
|---|---|---|
| `elapsed_s` | Regulation seconds elapsed. NBA: (period − 1) × 720 + 720 − clock. NHL: (period − 1) × 1200 + clock elapsed. NCAAB: (half − 1) × 1200 + 1200 − clock | State tape |
| `share_s` | Production share at `elapsed_s`, linear inside quarters through the fitted quarter-end values of §2.2 | Parameters |
| `x_banked` | Player stat from plays stamped ≤ t | **Not stored** (CLA-033 ticket R2) |
| `mu0` | Pre-game expected final stat: served model mean frozen at tip, else same-season prior mean (10+ games) | `data/predictions/nba_<date>.json` |
| `mu_rem` | (1 − s)(8·mu0 + x) ÷ (8 + s) | Derived |
| `need`, `room` | L − x for YES and NO player legs; ⌊line⌋ − total for NO Over | Derived |
| `p_raw` | NB or Poisson tail at `need` | Derived |
| `margin_abs`, `margin_side` | Score margin, absolute and from the player's team | State tape |
| `is_starter` | Started tonight | Box block (R2) |
| `star` | mu0 ≥ 18 points, 7 rebounds or 5 assists | Derived |
| `pf`, `foul_tier` | Personal fouls; tier 1 at period + 1, tier 2 at period + 2 | Box block (R2) |
| `absent_game_s` | Consecutive game seconds off the floor | Substitution plays (R2) |
| `entered_1h`, `entered_2h` | Player has any play or substitution-in during the first half; after halftime | Substitution plays (R2) |
| `pregame_total`, `pregame_spread` | Last pre-tip market total and spread | Pre-game recorder |
| `surprise` | Points so far − pre-game total × expected share of elapsed time | Derived |
| `net_empty`, `power_play` | NHL `situationCode` goalie and skater digits | **Not stored** (CLA-075 ticket L5) |
| `lead`, `time_left_s` | NHL and NCAAB lead and regulation seconds left | State tape |
| `inning_done`, `home_leads_by`, `tied` | MLB completed innings and state | No tape (off-season) |
| `state_age_s`, `sources_agree` | Age of the newest play; scoreboard equals play-by-play score | State tape |
| `ask`, `bid`, `book_age_s` | Kalshi side quote read after the state | **No readable in-game export** (CLA-075 ticket L1) |

## 5. Combining live legs with pre-game `*PROT` floors [H]

### 5.1 The protection clock [V: CLA-038 §2]

The protected rule: if the player enters during the first half and does not enter after it, the contract resolves to the fair price before the opening tip, unless he has already recorded the stat. If he enters after the first half, it settles on statistics.

| When the `*PROT` YES leg is bought | Player state | Can protection still trigger? |
|---|---|---|
| Before tip | Not yet played | Yes, for a first-half-only appearance |
| First half, live | Has entered | Yes, until he checks in after halftime |
| Halftime | Played the first half | Yes, only for "does not come out for the second half" |
| Second half, live | Has entered after halftime | **No.** The leg is an ordinary prop at a `*PROT` price |

Three consequences:

1. **The covered event is small.** In CLA-033's cohort of 1,108 starter-games in close games, 27 ended with an exit and no return before the fourth quarter: 2 in Q1, 3 in Q2, 22 in Q3. Protection covers the first five (0.45%). The 22 third-quarter exits (2.0%) and every blowout benching, foul-out and minutes cap are uncovered.
2. **A live-bought `*PROT` leg is refunded at the pre-tip price, not the live price.** A floor bought at 97¢ after a hot start, on a player whose pre-tip fair price was 80¢, resolves at 80¢ if protection triggers. How a fair-price leg scales a combo's payout is a working assumption (payout × F), not verified from a settled combo [P: CLA-038 §2.1].
3. **Protection does nothing for the risk that sinks live floors.** §2.3's failures are second-half benchings.

**Rule P1.** `*PROT` stays mandatory on every YES player prop, live or not. LLS-1 never emits a YES player prop on a standard series.

**Rule P2.** LLS-1 adds no live YES player floor in v1. Evidence: no floor cell cleared 97% in the fit season (§2.2). Live YES floors are written to the shadow file only while `entered_2h` is false, so the protection window and the calibration can both be scored.

**Rule P3.** Pre-game `*PROT` floors already on a ticket are tracked through the game with the CLA-033 radar. That is monitoring; LLS-1 does not alter a placed ticket.

### 5.2 Ticket construction

A "live ticket" is a new protected combo built while some games are in progress. It holds pre-game legs for games not yet started and at most a few live legs.

| Rule | Requirement | Basis |
|---|---|---|
| T1 Protected Picks | Enabled on every Kalshi parlay | Standing rule |
| T2 composition | At least 6 pre-game legs; live legs ≤ 2; total legs ≤ 10 | Production gate: a ticket with any live leg may hold 10 legs unless the fill is at least 75% of fair (`preplacement_gate.py:117-118` [V]) |
| T3 live miss budget | Sum of (1 − p_lo) over live legs ≤ 0.03 | CLA-075 C3 |
| T4 no shared game | No live leg from a game that has any other leg on the ticket | Same-game credit median 94%; payout fell in 7 of 12 additions [P: CLA-075 §2.9] |
| T5 no shared player | No live leg on a player who appears anywhere else on the ticket or on another open ticket's `*PROT` floor in the same game | A pre-game floor and a live ceiling on one player are the same random variable |
| T6 one live leg per game | Ladder rungs and total-versus-spread pairs count as one | Nested events |
| T7 class spread | At most one live leg per class per ticket | A shared model error is common to the class |
| T8 floor preserved | The ticket's product of calibrated probabilities with the live legs must be ≥ 0.97 × the product without them | Restates T3 at ticket level |
| T9 price band | Live leg ask 92.5¢ to 98.0¢, spread ≤ 3¢, both sides quoted, book read after the state | CLA-075 Q2 |
| T10 too-good veto | Reject if p_lo exceeds the ask by more than 5 points | CLA-075 §2.2: such legs hit at the price |
| T11 production gates | BP-87 NO-leg rungs (rebounds ≥ 16, points ≥ 35, ask ≥ 0.92, model ≥ 0.92 at `:3561-3563` [V]) and every other gate apply unchanged | LLS-1 asks for no relaxation |

**How the probabilities combine.** With independent legs the ticket's hit chance is the product. T4 to T7 exist to keep that true. For the $10 example in §1, two live legs at p_lo 0.985 each take the hit chance from 55.96% to 54.29% and, at 97¢ asks with full credit, the payout from $16.00 to $17.00: expected return $9.23 against $8.95. If either leg is really a 94% leg the ticket loses money on the addition.

### 5.3 Exposure caps: switch players, never tighten

When the qualifying rung for a NO ceiling cannot be used (exposure cap reached on that player and rung, BP-87 minimum rung not met, ask above 98¢, or a one-sided book):

1. Do **not** move to a lower rung on the same player.
2. Move to the next player in the game-independent candidate list whose qualifying rung is available.
3. If none is available, emit no player leg this cycle.

The candidate list is ordered by p_lo, then by starter status when the margin is 15+ (§2.3), then by lower state age.

### 5.4 Dabble

Dabble slips are exactly 16 legs. LLS-1 is Kalshi-only: it never adds a live leg to a slip, removes one, or resizes a slip. If live selection is ever applied to Dabble it must be as a complete 16-leg slip built under the same class rules, with its own evidence.

### 5.5 Dollar caps (first live phase)

| Cap | Value |
|---|---|
| Stake per live ticket | $5 |
| Total stake riding on any one live game, across tickets | $10 |
| Total live-ticket stake per night | $25 |
| Live-leg miss on any ticket | Ends live adds for the night |
| Two misses in the last 50 emitted legs of a class | Class returns to shadow |

These match CLA-075 §4 so the two specs can share one ledger.

## 6. Prototype [H, not executed]

Python is refused in this runner. The module below was written from the rules above and has not been run. Parameters marked `FIT` come from §2.

```python
# lls1_proto.py  --  shadow-only selector. No network, no orders.
from math import floor

SHARES = {"reb": (0.273, 0.527, 0.781), "ast": (0.288, 0.535, 0.805), "pts": (0.266, 0.515, 0.781)}  # FIT 2025-26
NB_K   = {"reb": (20, 10, 5), "ast": (None, None, None), "pts": (8, 4, 4)}                              # None = Poisson
STAR   = {"pts": 18.0, "reb": 7.0, "ast": 5.0}
RECAL_HI = {("reb", "no"): (0.970, 0.993), ("ast", "no"): (0.958, 0.988),
            ("pts", "no", "early"): (0.970, 0.992), ("pts", "no", "q3"): (0.943, 0.980)}                 # FIT
SHOCK  = {"reb": 1, "ast": 1, "pts": 3}
BP87_MIN_RUNG = {"reb": 16, "pts": 35}        # mirror of preplacement_gate.py:3561, re-read before use
NHL_ROOM = [(1200, 6), (600, 4), (300, 3), (180, 3), (120, 2)]   # (seconds left at most, room) FIT
MLB_ROOM = {7: 8, 8: 6}; MLB_ROOM_HOME_LEAD2_AFTER8 = 4
NCAAB_ROOM = {300: (63, 50, 43, 34, 30), 120: (51, 38, 29, 19, 15)}   # margin bands 0-3,4-7,8-12,13-19,20+

def nb_tail(mu, k, r):
    """P(R >= r) for negative binomial (mean mu, size k) or Poisson when k is None."""
    if r <= 0: return 1.0
    if k is None:
        from math import exp
        term, s = exp(-mu), 0.0
        for j in range(r): s += term; term *= mu / (j + 1)
        return max(0.0, 1.0 - s)
    term, s = (k / (k + mu)) ** k, 0.0
    for j in range(r): s += term; term *= (j + k) / (j + 1) * mu / (k + mu)
    return max(0.0, 1.0 - s)

def share(stat, elapsed_s):
    q = min(int(elapsed_s // 720), 3); frac = (elapsed_s - q * 720) / 720.0
    pts = (0.0,) + SHARES[stat] + (1.0,)
    return pts[q] + (pts[q + 1] - pts[q]) * min(frac, 1.0)

def checkpoint_idx(elapsed_s):          # which dispersion to use
    return 0 if elapsed_s < 1080 else (1 if elapsed_s < 1790 else 2)   # share 0.40 and 0.65 for rebounds (CLA-033 §3.4)

def p_player_no(stat, line, x, mu0, elapsed_s):
    s = share(stat, elapsed_s); mu_rem = (1 - s) * (8 * mu0 + x) / (8 + s)
    return 1.0 - nb_tail(mu_rem, NB_K[stat][checkpoint_idx(elapsed_s)], line - x), mu_rem

def recal_no(stat, p_raw, after_q3):
    key = (stat, "no") if stat != "pts" else (stat, "no", "q3" if after_q3 else "early")
    lo, hi = RECAL_HI[key]
    return hi if p_raw >= 0.99 else (lo if p_raw >= 0.97 else min(p_raw, lo))

def nba_ceiling(leg, st):
    """leg: stat, line, mu0, is_starter. st: x, elapsed_s, margin_abs. Returns (p_lo, reasons)."""
    reasons = []; after_q3 = st["elapsed_s"] >= 2160
    if leg["line"] - st["x"] <= 0: return 0.0, ["already_bust"]
    star = leg["mu0"] >= STAR[leg["stat"]]
    if after_q3 and st["margin_abs"] >= 20 and not leg["is_starter"]: return 0.0, ["garbage_time_bench"]
    if after_q3 and leg["stat"] in ("pts", "ast") and st["margin_abs"] < 15: return 0.0, ["close_game_after_q3"]
    p_raw, mu_rem = p_player_no(leg["stat"], leg["line"], st["x"], leg["mu0"], st["elapsed_s"])
    if p_raw < 0.99: return 0.0, ["raw_below_0.99"]
    p = recal_no(leg["stat"], p_raw, after_q3)
    if after_q3 and star and st["margin_abs"] <= 9: p -= {"pts": 0.030, "ast": 0.020, "reb": 0.012}[leg["stat"]]
    n_shock = 2 if (st["margin_abs"] <= 5 and st["elapsed_s"] >= 2580) else 1
    p_s_raw, _ = p_player_no(leg["stat"], leg["line"], st["x"] + n_shock * SHOCK[leg["stat"]], leg["mu0"], st["elapsed_s"])
    p_lo = min(p, recal_no(leg["stat"], p_s_raw, after_q3))
    if leg["stat"] in BP87_MIN_RUNG and leg["line"] < BP87_MIN_RUNG[leg["stat"]]: reasons.append("bp87_blocked")
    return p_lo, reasons

def nhl_no_over(line, goals, sec_left, net_empty):
    if net_empty: return False, "net_empty"
    room = floor(line) - goals
    need = next((r for t, r in sorted(NHL_ROOM) if sec_left <= t), None)
    if need is None: return False, "too_early"
    return (room - 1 >= need, "ok")          # shock: one unseen goal

def mlb_no_over(line, runs, innings_done, home_lead):
    if innings_done < 7 or home_lead == 0: return False, "too_early_or_tied"
    need = MLB_ROOM[min(innings_done, 8)]
    if innings_done >= 8 and home_lead >= 2: need = MLB_ROOM_HOME_LEAD2_AFTER8
    return (floor(line) - runs - 2 >= need, "ok")   # shock: two runs

def ncaab_no_over(line, total, sec_left, margin_abs):
    mark = 120 if sec_left <= 120 else (300 if sec_left <= 300 else None)
    if mark is None: return False, "too_early"
    band = 0 if margin_abs <= 3 else 1 if margin_abs <= 7 else 2 if margin_abs <= 12 else 3 if margin_abs <= 19 else 4
    if margin_abs <= 7: band = 0
    return (line - total - 5 >= NCAAB_ROOM[mark][band], "ok")

def pick_ceiling(candidates, capped, ticket):
    """candidates sorted by p_lo desc. Never drop to a tighter rung on a capped player: next player."""
    for c in candidates:
        if c["player_id"] in ticket["player_ids"] or c["game_key"] in ticket["game_keys"]: continue
        if (c["player_id"], c["line"]) in capped or "bp87_blocked" in c["reasons"]: continue
        if not (0.925 <= c["ask"] <= 0.98) or c["p_lo"] - c["ask"] > 0.05: continue
        return c
    return None

def ticket_ok(pregame_ps, live_legs):
    if len(live_legs) > 2 or len(pregame_ps) < 6 or len(pregame_ps) + len(live_legs) > 10: return False
    if len({l["klass"] for l in live_legs}) < len(live_legs): return False
    return sum(1 - l["p_lo"] for l in live_legs) <= 0.03
```

Checks to run before trusting it: `nb_tail` against the §3.3 table; `nba_ceiling` against the 2026-27 legs in `CLA-100_scripts` (rebuild instructions in Appendix A); `mlb_no_over` and `nhl_no_over` against the §2.7 and §2.8 counts with the shock removed.

## 7. Shadow output schema [H]

One JSON line per candidate per cycle, written whether or not it qualifies. File: `research/live_game/lls1_shadow/YYYY-MM-DD.jsonl`. Outcomes live in a separate file joined only at scoring.

```
ts_utc, cycle_id, selector_version, params_hash
game     {league, event_id, game_key, period, sec_remaining, home_score, away_score,
          margin_abs, pregame_total, pregame_spread, surprise,
          state_age_s, sources_agree, flags[net_empty, power_play, tied, bonus]}
leg      {ticker, series, side, klass, line, player_id (null for game legs), is_prot_series}
player   {x_banked, mu0, mu0_source, mu_rem, need_or_room, is_starter, star, pf, foul_tier,
          absent_game_s, entered_1h, entered_2h}
prob     {p_raw, p_recal, modifiers[{name, delta}], p_shock, p_lo, recal_version}
cushion  {first_pass_rule, required, observed, pass}
book     {yes_bid, yes_ask, no_bid, no_ask, size_at_ask, read_ts, book_age_s}     # null until an in-game export exists
prot     {mandatory (YES player prop), window: "alive" | "void" | "n/a", pretip_fair (if known)}
gates    {qualify, fail_reasons[], bp87_blocked, exposure_capped, switched_from_player_id,
          too_good_gap, price_band_ok}
ticket   {candidate_ticket_id, pregame_legs, live_legs, miss_budget_used, floor_ratio,
          stake_usd, protected_picks_enabled: true}
outcome  {result, final_stat_or_score}            # separate file
```

## 8. Backtest protocol and promotion criteria [H]

### 8.1 Protocol

1. **Prefix only.** A row at time t reads plays, state rows and quotes stamped ≤ t. Priors use games that ended before the slate's first tip.
2. **Chronological folds.** Parameters for slate D come from slates that ended before D. Folds used here: NBA 2025-26 → 2026-27; NHL before / after Nov 15 2026; MLB 2023–24 → 2025; NCAAB before / after Dec 1 2026; NCAAF before / after Nov 21 2026.
3. **Confirmatory window.** Everything through Dec 26 2026 is development data. `params_hash` is frozen before the Dec 27 slate; confirmatory scoring starts there and is read once per gate.
4. **Unit.** One leg per game per class (the first emitted) for hit-rate gates. All legs are reported beside it with game counts. Intervals are game-clustered.
5. **Reported for every cell:** legs, games, hit rate with Wilson interval, mean p_lo, reliability by bucket (97–98%, 98–99%, 99%+), Brier score, Brier of the ask on the same legs, and the paired difference.
6. **Ablations scored separately:** recalibration, each modifier, the shock test, the too-good veto, the switch-player rule against "tighten the rung".
7. **Canary.** A future-dated row is injected into each scoring run; any change in output fails the run.

### 8.2 Gates, per class and league

| Gate | Requirement |
|---|---|
| G0 data | The cell has a stored player block (R2) or strength flags (L5) where its features need them, and an in-game quote export (L1) |
| G1 lane rule | The cell's p_lo beats the Kalshi ask on a game-clustered Brier interval entirely below zero (90% upper bound < 0, and the same for log loss), on ≥ 30 games and ≥ 150 first-observation legs [V: `LIVE_LEG_STATUS.md`] |
| G2 hit rate | One leg per game: Wilson 95% lower bound ≥ 97%. That is 125 games with no miss, 190 with one, 250 with two, 300 with three [P: CLA-075 §5.2] |
| G3 calibration | Mean p_lo minus hit rate within ±1.0 point in every bucket with ≥ 100 legs; no bucket under 97% observed |
| G4 price reality | Emitted legs' mean ask ≤ 98¢ and hit rate above the mean ask |
| G5 protection | For any YES player class: `*PROT` series only, `prot.window` logged on every row, and the realised first-half-exit rate reported |
| G6 lift | CLA-075's G4: on ≥ 40 paired quotes the median payout ratio is at least 1 + half the posted lift. Needs an owner decision on quote probes |

**Promotion order.** A cell moves shadow → capped live ($5 tickets, §5.5) only when G0 to G5 pass, and G6 when probes are allowed. Demotion is automatic on the §5.5 stop rules. A pooled result never promotes a cell.

**Expected time.** Rebounds NO emits in nearly every NBA game (201 of 202 test-season games had a qualifying leg). At about eight NBA games a night, G2's 125 games take roughly three weeks after G0. NHL NO Over needs about five to six weeks (CLA-075's estimate).

### 8.3 Benchmarks to reproduce

| Benchmark | Development value |
|---|---|
| Rebounds NO, raw ≥ 0.99, test season: hit at Q1 / half / Q3 | 99.3% / 99.6% / 99.4%; Brier .0066 / .0043 / .0062 |
| Points NO, raw ≥ 0.99, after Q3 | 97.8%: the cell to fix |
| Points YES floors, raw ≥ 0.90, after Q3, margin 20+ | 45.2% fit, 41.7% test |
| NHL NO Over, room 3 at 5:00 | 597 / 600 |
| MLB NO Over, room 8 after 7, test season | 2,397 / 2,429 |
| NCAAB NO Over, 2:00 rooms, test fold | 917 / 930 |
| Real NBA post-tip legs, 85¢+ | 208 / 243 at a 90.3¢ mean ask: the baseline to beat |

## 9. Tickets [H]

| ID | Priority | Work | Depends on | Done when |
|---|---|---|---|---|
| S1 | P0 | Persist the player block in the capture logger (CLA-033 R2). No new requests | Owner approval | A slate with `x_banked`, fouls, substitutions per cycle |
| S2 | P0 | Read-only export of in-game Kalshi quotes, props included (CLA-075 L1) | Owner approval | A day of in-game prop quotes readable without a database |
| S3 | P0 | Port §6 to a tested module; reproduce §8.3 from files on disk | Python access | All benchmarks match |
| S4 | P1 | Fit the top-of-scale recalibration walk-forward (monotone, per class and checkpoint) | S3 | G3 holds on the Dec 27+ slates |
| S5 | P1 | Replace the clock share with expected remaining minutes by margin (fixes points after Q3 and all floors) | S1, CLA-021 stint tables | Points NO after Q3 ≥ 98.5% at raw 0.99 |
| S6 | P1 | NBA totals v1: pre-game-total anchor with 0.05 surprise weight; rerun CLA-075's replay | S3 | Totals Brier no worse than the ask on the archive |
| S7 | P1 | NHL strength flags in the logger (CLA-075 L5); score the empty-net blackout as an ablation | Owner approval | Flags on a full slate |
| S8 | P2 | NHL player NO ceilings: fit period shares from the 600-game play-by-play | S3 | Tables equivalent to §2.2 |
| S9 | P2 | MLB live state logger before Opening Day; inning rules in shadow | S3 | First week of shadow rows |
| S10 | P2 | Shadow emitter writing §7 rows under `research/live_game/lls1_shadow/` | S1, S2, S3 | A slate of rows with all gates populated |

## 10. Decisions for the owner

1. **Confirm the scope of live adds:** NO ceilings and game-state legs only; YES player props stay pre-game `*PROT` floors until a minutes-aware model clears 97%.
2. **Approve S1 and S2.** Without the player block LLS-1 cannot see a banked count in real time; without the quote export it cannot be scored against price.
3. **Confirm the 0.99 raw threshold** as the working definition of a 97% player leg until S4 replaces it.
4. **Confirm the dollar caps** of §5.5 ($5 per ticket, $10 per live game, $25 per night) and the two-live-leg maximum.
5. **Note the conflict with BP-87:** the production gate allows rebound NO legs only at 16+ and points NO only at 35+. LLS-1 respects it and switches players. Whether live states justify lower rungs is a separate decision this report does not request.

## 11. Risks and what was not verified

1. **No price comparison for player legs.** A 99.4% rebound ceiling is useless if it costs 99¢ or $1.00. The lift available on these legs is unknown.
2. **Rung grid, not real ladders.** Kalshi's live rungs may not exist at the distances §3.3 requires.
3. **Nested legs.** The reliability tables count several rungs per player-game. The "tightest rung" table counts one per player, stat and checkpoint, but still about nine per game. G2 counts one per game.
4. **Points data quality.** The per-quarter points parser disagrees with the box on 10.4% of player-games. The blowout gradient (89% → 45%) is far larger than that noise; the levels are indicative.
5. **Threshold chosen with the test season visible** (§0). The Dec 27+ slates are the first clean test.
6. **Real-ticket sample.** 243 NBA post-tip legs come from at most 14 games per cell and from tickets that shared legs. "After tip" is measured from the scheduled start.
7. **`*PROT` in-game availability, NFL rule text and combo settlement at fair price** are unverified [P: CLA-038].
8. **NHL 2026-27 is a high-scoring sample** [P: CLA-075 risk 5]. The rooms may be conservative in a lower-scoring stretch.
9. **MLB rules ignore the pre-game total, park and bullpen state.** They held across three seasons without them; a total-scaled version should be tested before use.
10. **NCAAB quantiles are per-cell on 178 to 384 fit games.** Individual cells ranged from 96.0% to 100% out of sample.
11. **Line references** to `preplacement_gate.py` are to the working tree at 8:24 PM PT Dec 26 2026. Other agents edit that file during sessions.
12. **Nothing was run against live systems.**

## Appendix A: files and reproduction

Folder: `research/claude_architect/reports/CLA-100_scripts/`.

| File | Content |
|---|---|
| `README.md` | The jq programs for every pass, in order |
| `nba_margin.json` | Per-game margin at half and after Q3, both seasons |
| `nba_agg.txt` | NBA reliability, blowout and foul aggregates (key, legs, hit, mean p, Brier) |
| `nba_best.txt` | "Tightest qualifying rung" aggregates (key, legs, games, hits, games with a miss, hit, mean p, mean room) |
| `mlb_innings.jsonl` | 7,288 MLB games: runs by inning for each side, final score |

The 59 MB leg table (`nba_live_legs.jsonl`, 341,719 rows) was deleted after aggregation; the README gives the one-line program that rebuilds it from `CLA-033_scripts/rows.jsonl` in under two minutes.

## Appendix B: formulas

- Player remainder: mu_rem = (1 − s)(8·mu0 + x) ÷ (8 + s).
- Negative binomial tail: pmf(0) = (k ÷ (k + mu))^k; pmf(j + 1) = pmf(j) × (j + k) ÷ (j + 1) × mu ÷ (k + mu); P(R ≥ r) = 1 − Σ_{j<r} pmf(j).
- NO ceiling hit: 1 − P(R ≥ L − x). YES floor hit: P(R ≥ L − x).
- NO Over (totals): room c = ⌊line⌋ − current total; loses when remaining scoring ≥ c + 1.
- Pace-adjusted remaining mean: pre-game total × remaining share + β × surprise, β = 0.05 (NBA), 0.11 (NCAAB).
- Live miss budget: Σ (1 − p_lo) ≤ 0.03 over a ticket's live legs.
- Ticket value: stake × payout × Π p_i. Adding a leg with ask a, credit c and true probability p multiplies value by p × c ÷ a.
- Wilson interval for h hits in n: centre (p̂ + z² ÷ 2n) ÷ (1 + z² ÷ n), half-width z √(p̂(1 − p̂) ÷ n + z² ÷ 4n²) ÷ (1 + z² ÷ n), z = 1.96.
