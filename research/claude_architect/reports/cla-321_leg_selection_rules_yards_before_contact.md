# CLA-321 — Leg-selection rules: yards before contact (NFL-10)

Claude Architect, Worker 3. Written December 27, 2026 (PT). Research and shadow specification only: no bet, RFQ, production edit, daemon restart, commit or database access. Results for games from December 27, 2026 onward were not opened.

Tags used below: **[M]** measured in this run, **[C]** carried from an earlier brief and not re-tested, **[P]** my proposal.

## 1. Summary

**Nothing live should change today.** Every rule that comes from yards before contact is a shadow rule with a $0 stake effect. Three checks in section 4.1 are not research: they restate standing orders, and the placed tickets of December 21 and 25 would fail them.

What the brief asked for, and what the data supports:

1. **The exact stat is still not on disk.** No file in the repo has a yards-before-contact column [C, CLA-136 and CLA-226]. Everything here uses two stand-ins: yards per non-explosive carry over a back's last eight games (`nx8`, 2022–2026) and his season stuff rate (share of carries for zero or less, 2026 only). The two agree (correlation −0.57 on 518 player-games) [M].
2. **Low efficiency before contact costs rushing floors about 7 points of hit rate.** At an 85% model floor, backs in the bottom third of `nx8` hit 87.0% (353 legs) and the top third hit 93.9% (361 legs), both rated about 90%. The gap is 6.8 ± 2.3 points, and 6.0 ± 2.3 after controlling for the point spread [M].
3. **The spread matters as much, and the two effects add.** Backs on underdogs of 3.5 or more hit 85.6% against a 90.0% rating; backs on favourites of 3.5 or more hit 92.9% [M].
4. **The usable rule is a two-way cell.** Backs that are neither low-efficiency nor underdogs hit 94.3% against a 90.0% rating (476 legs, above the rating in all four test seasons). Low-efficiency underdogs hit 83.1% against 89.9% (160 legs, below the rating in all four seasons) [M].
5. **It improves probabilities walk-forward at 80% and 85% floors, not clearly at 90%.** Brier change −0.0016 ± 0.0005 at 80%, −0.0011 ± 0.0004 at 85%, −0.0003 ± 0.0003 at 90% [M].
6. **A rushing floor is a game-script leg.** It hits 95.0% when the back's team wins and 85.2% when it loses, at the same 90% rating. The tie to the result is strong for low-efficiency backs (correlation +0.27) and close to zero for high-efficiency backs (+0.04). This is the basis of the independence rules [M].
7. **Rushing floors in different games are independent** (−0.008 ± 0.008), and they are close to independent of the same team's passing floors [M].
8. **Placed tickets:** 17 tickets carried a rushing leg. Nine had a rushing miss and all nine lost. Seven of those misses came from 25 player NO-ceiling legs (28% missed); 13 of the 17 tickets would fail today's standing orders [M].
9. **Dec 27–28 slate:** 43 backs tagged before kickoff. No rushing floor passes both an 85¢ price and the cell rule, and the ladder snapshot holds no Protected rushing ticker. Rushing floors stay out of the 85%+ and 90%+ pools this weekend [M].

10. **Real Kalshi rushing legs, Oct 4 – Dec 26:** 174 graded leg-sides exist in the fills ledger. YES legs with an ask hit in line with it (79.5% against 79.2¢, 39 legs), and the cell did not separate them. Player NO ceilings hit 77.8% against a mean ask of 85.8¢ (72 legs; gap −8.1 ± 5.3) [M].

**The main limit:** every gap in points 2–6 is measured against a model, not against Kalshi prices. Only 13 real YES rushing legs were priced at 85¢ or more, and the real legs were mostly mid-ladder rungs, so nothing here shows the market misprices rushing floors. That is why the verdict is shadow and why section 9 asks for a paper test on quotes.

---

## 2. Data, panels and timing guards

| Item | Source | Notes |
|---|---|---|
| Rushing leg probabilities | `CLA-081_scripts/preds.jsonl`, model M2 | Walk-forward by season (each season scored by a model fit on earlier seasons). Rungs 25, 40, 50, 60, 75, 100, 125 yards. No market price is in this panel. |
| Efficiency stand-in `nx8` | `CLA-226_scripts/wk_rb_2020_2026.jsonl` | Built from the back's earlier games in the same season only (section 6.1). |
| 2026 stuff rate | `CLA-226_scripts/ref_pl_pbp26.jsonl` | Season to date before the game, 30+ carries. One season. |
| Game context | `CLA-127_scripts/tg.jsonl` | Closing spread and total, final score. |
| Passing legs for pair tests | `CLA-312_scripts/ql.jsonl`, `fl_all.jsonl` | Quarterback and receiver floors. |
| Placed tickets | `CLA-312_scripts/led_nfl.jsonl`, `CLA-217_scripts/shadow_rows_placed_nfl.jsonl` | 48 NFL-bearing tickets, Dec 6–25. |
| Week 16 pre-game feed | `CLA-226_scripts/shadow_nfl10_2026w16.jsonl` | Built 5:59 AM PT Dec 27 from Weeks 1–15; ladder snapshot Dec 26 18:20 UTC. |
| Graded Kalshi rushing legs | `data/real_kalshi_combos.jsonl`, grading rows only | 391 rows, 174 unique leg-sides, Oct 4 – Dec 26. Legs are filtered on the ticker's game date (Dec 26 or earlier) before any outcome is read. Whether a leg was placed before kickoff is unknown for most. |

Panel built here: `CLA-321_scripts/rpg.jsonl`, 5,182 running-back games, 2022–2026 (Week 16 of 2026 includes only games played before Dec 27).

Conventions:

- **One leg per player-game.** For a floor of 80%, 85% or 90%, the leg is the highest rung whose model probability is at or above the floor. This avoids counting several rungs of one game as separate evidence.
- **"Rated"** is the model's probability for that leg. **Gap** is hit rate minus rated.
- **Efficiency thirds** use cut points taken only from earlier seasons, so 2022 is training only and the test seasons are 2023–2026.
- **Standard errors** are clustered by season-week. A "z" is the estimate divided by that error.
- **Spread** is from the back's team side: positive means his team is favoured.
- Python and DuckDB were refused in this runner. All numbers come from single-line `jq` programs (saved in `CLA-321_scripts/README.md`). The Python in section 6.3 was not executed.

---

## 3. Results

### 3.1 Efficiency before contact and rushing floors [M]

Hit rate by `nx8` third (2023–2026, cut points from earlier seasons). "Thin" means fewer than 30 carries in the window.

| Model floor | Third | Legs | Hit | Rated | Gap ± SE |
|---|---|---:|---:|---:|---:|
| 80% | low | 531 | 83.4% | 86.1% | −2.7 ± 1.8 |
| 80% | mid | 403 | 88.3% | 86.2% | +2.2 ± 1.4 |
| 80% | high | 478 | 90.0% | 85.9% | +4.1 ± 1.3 |
| 80% | thin | 206 | 85.4% | 85.7% | −0.2 ± 1.5 |
| 85% | low | 353 | 87.0% | 89.7% | −2.7 ± 1.9 |
| 85% | mid | 298 | 90.9% | 90.5% | +0.5 ± 1.6 |
| 85% | high | 361 | 93.9% | 89.8% | +4.1 ± 1.3 |
| 85% | thin | 128 | 94.5% | 89.9% | +4.7 ± 2.1 |
| 90% | low | 192 | 88.0% | 92.4% | −4.4 ± 2.4 |
| 90% | mid | 177 | 93.8% | 92.8% | +1.0 ± 1.8 |
| 90% | high | 213 | 96.2% | 93.3% | +2.9 ± 1.3 |
| 90% | thin | 65 | 93.8% | 92.6% | +1.3 ± 2.2 |

High third minus low third, week-clustered:

| Model floor | Raw gap (z) | With spread control (z) |
|---|---:|---:|
| 80% | +6.8 ± 2.1 (3.3) | +6.0 ± 2.1 (2.9) |
| 85% | +6.8 ± 2.3 (3.0) | +6.0 ± 2.3 (2.6) |
| 90% | +7.3 ± 2.9 (2.5) | +7.1 ± 2.9 (2.5) |

- By season at the 85% floor: the low third ran 0.0, −6.5, −2.8, −3.0 points against its rating; the high third ran +2.3, +6.7, +4.3, +1.4.
- Brier at the 85% floor: low 0.115, mid 0.083, high 0.059.
- **A caution on shape.** A straight-line slope on `nx8` with the spread controlled is weak (+0.7 ± 1.1 points per half yard, z 0.7 at 85%). With `nx8` clipped to 2.5–4.5 yards the slope is +2.0 ± 0.9 (z 2.2). The signal lives in the thirds, and a few extreme values on small carry counts blur the line. Treat it as a bucket rule, not a continuous adjustment.
- **It does not appear at a median line.** Backs went over their own last-eight median yards 45.1% (low), 45.9% (mid) and 43.3% (high) of the time (576, 458 and 360 games of backs averaging 12+ carries, 2023–2026, fixed cut points). Low efficiency before contact fattens the bad-game tail; it does not move the middle. That fits the mechanism (more carries stopped at or behind the line) and it limits the rule to floors.

### 3.2 The spread [M]

All five seasons, one leg per player-game.

| Model floor | Spread band | Legs | Hit | Rated | Gap ± SE |
|---|---|---:|---:|---:|---:|
| 80% | underdog by 3.5+ | 497 | 81.1% | 85.8% | −4.8 ± 1.6 |
| 80% | within 3 | 776 | 87.0% | 85.8% | +1.2 ± 1.2 |
| 80% | favourite by 3.5+ | 716 | 88.8% | 85.8% | +3.0 ± 1.2 |
| 85% | underdog by 3.5+ | 347 | 85.6% | 90.0% | −4.4 ± 1.8 |
| 85% | within 3 | 555 | 91.2% | 90.0% | +1.2 ± 1.1 |
| 85% | favourite by 3.5+ | 560 | 92.9% | 90.1% | +2.7 ± 1.1 |
| 90% | underdog by 3.5+ | 188 | 88.8% | 92.9% | −4.1 ± 2.1 |
| 90% | within 3 | 302 | 92.1% | 93.2% | −1.2 ± 1.5 |
| 90% | favourite by 3.5+ | 338 | 95.0% | 93.2% | +1.8 ± 1.1 |

Slope per 6 points of spread: +3.0 ± 0.7 (z 4.1) at 80%, +2.4 ± 0.7 (z 3.3) at 85%, +1.8 ± 1.0 (z 1.8) at 90%. The model includes the spread and still under-uses it, as CLA-135 found. A market price will already contain most of this, so read it as a fault of the model, not as an edge.

### 3.3 The two-way cell [M]

Cells: low efficiency (bottom third) or not, underdog (spread below zero) or not. Thin-sample backs count as not low. Test seasons 2023–2026.

| Model floor | Cell | Legs | Hit | Rated | Gap ± SE | Brier |
|---|---|---:|---:|---:|---:|---:|
| 80% | low, underdog | 261 | 80.1% | 85.9% | −5.8 ± 2.3 | 0.163 |
| 80% | low, not underdog | 270 | 86.7% | 86.4% | +0.3 ± 2.3 | 0.114 |
| 80% | not low, underdog | 450 | 84.4% | 86.2% | −1.7 ± 1.5 | 0.130 |
| 80% | not low, not underdog | 637 | 91.4% | 85.8% | +5.5 ± 1.1 | 0.082 |
| 85% | low, underdog | 160 | 83.1% | 89.9% | −6.8 ± 3.0 | 0.146 |
| 85% | low, not underdog | 193 | 90.2% | 89.5% | +0.7 ± 2.1 | 0.090 |
| 85% | not low, underdog | 311 | 90.7% | 90.0% | +0.6 ± 1.7 | 0.086 |
| 85% | not low, not underdog | 476 | 94.3% | 90.0% | +4.3 ± 1.1 | 0.056 |
| 90% | low, underdog | 95 | 86.3% | 92.2% | −5.9 ± 3.4 | 0.121 |
| 90% | low, not underdog | 97 | 89.7% | 92.5% | −2.8 ± 3.4 | 0.093 |
| 90% | not low, underdog | 161 | 93.8% | 92.8% | +1.0 ± 1.8 | 0.059 |
| 90% | not low, not underdog | 294 | 95.6% | 93.1% | +2.4 ± 1.1 | 0.042 |

- **Season signs at 85%.** Low-efficiency underdogs: −4.4, −8.8, −13.8, −2.8 (62, 39, 28, 31 legs). Neither flag: +3.8, +2.1, +4.4, +7.3 (97, 138, 136, 105 legs).
- **No special interaction.** In a regression with both flags, the interaction term is −3.8 ± 4.1 at 85% (z −0.9). The bad cell is bad because two ordinary effects stack.
- **Neither flag against everything else** at 85%: 94.3% against 88.7%, a gap of 5.6 ± 1.6.
- **Star backs** (16+ carries a game over the last four): neither flag 94.4% against 90.3% rated (266 legs) at 85% and 96.8% against 93.5% (221 legs) at 90%; low-efficiency underdogs 86.5% against 90.6% (104 legs) and 87.9% against 92.2% (66 legs).
- **Stability.** Dropping any one season leaves the neither-flag gap between +3.5 and +5.0 and the low-underdog gap between −3.0 and −8.9 (85% floor, fixed cut points). The low-underdog shortfall is weaker late in the season: −9.4 ± 4.6 in Weeks 1–9 (73 legs) against −2.1 ± 3.7 from Week 10 (82 legs).
- **Things that did nothing:** carry volume (under 12, 12–16, 16+ a game: gaps +0.4, +1.5, −0.2 at 85%) and rung.
- **Rung fact worth knowing.** A model-rated 85% rushing floor is the 25+ rung in 1,299 of 1,462 cases, and a 90% floor is the 25+ rung in 812 of 828. Rungs of 40+ are rarely 85% legs for anyone.

### 3.4 Does the cell improve probabilities walk-forward? [M]

For each test season from 2024, the mean gap of each cell in earlier seasons was added to the model probability (shrunk by 50 pseudo-legs), and compared with adding one overall shift.

| Model floor | Test legs | Brier, model | Brier, with cell shift | Change ± SE (z) | Seasons improved |
|---|---:|---:|---:|---:|---:|
| 80% | 1,183 | 0.1172 | 0.1158 | −0.0016 ± 0.0005 (−3.1) | 3 of 3 |
| 85% | 858 | 0.0822 | 0.0811 | −0.0011 ± 0.0004 (−2.5) | 3 of 3 |
| 90% | 534 | 0.0638 | 0.0635 | −0.0003 ± 0.0003 (−0.9) | 2 of 3 |

Calibration of the adjusted probability at the 85% floor (2024–2026):

| Adjusted probability | Legs | Mean | Hit |
|---|---:|---:|---:|
| 80–85% | 43 | 83.2% | 83.7% |
| 85–90% | 269 | 88.2% | 87.7% |
| 90–95% | 428 | 92.3% | 92.5% |
| 95%+ | 118 | 95.9% | 95.8% |

The unadjusted model on the same legs: 87.9% rated hit 90.4% (449 legs) and 92.4% rated hit 91.7% (409 legs). The shifts that would apply to 2026 at the 85% floor are −5.6 points (low, underdog), +1.0, +0.1 and +3.0 (neither).

### 3.5 The 2026 stuff rate [M]

One leg per player-game, 2026 only, player-clustered errors.

| Model floor | Stuff rate | Legs | Backs | Hit | Rated | Gap ± SE |
|---|---|---:|---:|---:|---:|---:|
| 85% | 20% or more | 33 | 14 | 81.8% | 89.6% | −7.7 ± 7.4 |
| 85% | 15–20% | 81 | 24 | 90.1% | 89.8% | +0.3 ± 3.0 |
| 85% | under 15% | 96 | 22 | 97.9% | 89.7% | +8.3 ± 1.3 |
| 90% | 20% or more | 20 | 9 | 90.0% | 92.7% | −2.7 ± 7.5 |
| 90% | under 15% | 67 | 18 | 98.5% | 93.3% | +5.3 ± 1.5 |

- The high-stuff shortfall sits entirely with underdogs: 14 legs at 71.4% against 19 legs at 89.5% for non-underdogs (85% floor). That matches section 3.3.
- 104 of 129 high-stuff player-games are also in the low `nx8` third, so this is one signal seen twice, not two.
- The model under-rated all 2026 floors by 3.2 points at the 85% floor, which inflates the low-stuff number. One season, 14 flagged backs: this stays a secondary tag.

### 3.6 Right tail [M]

Starters (14+ carries a game over the last four), 2023–2026.

| Rung | Group | Games | Hit | Rated | Gap ± SE |
|---|---|---:|---:|---:|---:|
| 100+ | low third | 425 | 13.2% | 16.5% | −3.3 ± 1.7 |
| 100+ | high third | 320 | 28.4% | 25.4% | +3.1 ± 2.3 |
| 100+ | underdog by 3.5+ | 338 | 13.9% | 17.2% | −3.3 ± 1.6 |
| 100+ | high third and favourite by 3.5+ | 139 | 35.3% | 28.5% | +6.7 ± 3.9 |
| 75+ | low third | 425 | 28.0% | 33.8% | −5.8 ± 2.2 |
| 75+ | high third | 320 | 49.7% | 45.1% | +4.6 ± 2.5 |
| 75+ | underdog by 3.5+ | 338 | 27.5% | 34.8% | −7.3 ± 2.3 |

Same two variables, same direction. These are 13–50% events, so they are never 85%+ legs. No YES breakout rule is proposed, and the standing order against player NO ceilings stays (section 3.8 shows what those legs did on real tickets).

### 3.7 Dependence map [M]

Correlations are between standardised leg residuals, so a model that is wrong on average does not create a false tie. 85% floor unless stated.

| Pair | Pairs | Correlation ± SE |
|---|---:|---:|
| Rushing floor with own team winning | 1,462 | +0.144 ± 0.027 |
| — back on a favourite | 857 | +0.091 ± 0.036 |
| — back on an underdog | 605 | +0.219 ± 0.040 |
| — low-efficiency back | 353 | +0.268 ± 0.059 |
| — mid | 298 | +0.113 ± 0.058 |
| — high-efficiency back | 361 | +0.042 ± 0.037 |
| Rushing floor with own quarterback's floor | 885 | +0.048 ± 0.038 |
| Rushing floor with own receivers' floors | 2,618 | −0.025 ± 0.016 |
| Rushing floor with opposing quarterback's floor | 779 | −0.022 ± 0.029 |
| Rushing floor with opposing receivers' floors | 2,495 | +0.012 ± 0.020 |
| Two opposing backs, same game | 372 | +0.027 ± 0.061 |
| Two backs, same team | 19 | not measurable |
| Rushing floors in different games, same week | 10,769 | −0.008 ± 0.008 |
| With NO Over at close + 17 (all backs) | 1,462 | −0.039 ± 0.021 |
| With NO Over at close + 17 (underdog backs, 90% floor) | 332 | −0.109 ± 0.045 |
| With NO Over at close + 17 (favourite backs, 90% floor) | 496 | −0.008 ± 0.039 |
| With YES Over at close − 17 (all backs) | 1,462 | +0.052 ± 0.030 |

Hit rate of an 85% rushing floor by final margin of the back's team (rated 90.0% in every row):

| Team result | Legs | Hit |
|---|---:|---:|
| Lost by 14+ | 215 | 79.1% |
| Lost by 1–13 | 448 | 88.0% |
| Won by 1–13 | 509 | 94.9% |
| Won by 14+ | 286 | 95.1% |

- Backs with an 85% floor averaged 81 yards when their team won and 59 when it lost.
- The low-minus-high difference in the tie to the result is 0.23 ± 0.07 (z 3.2). **This is the cleanest thing yards before contact adds:** an efficient back reaches his floor whatever the script, an inefficient one needs the lead.
- With a favourite of 7 or more: the back's floor and his team's win both came in 71.5% of the time against a product of 68.7% (270 games).
- Rushing-efficiency stand-ins carry no information about extreme totals or spreads themselves [C, CLA-136: 64 slopes on 23,775 tail legs, one past 2 standard errors]. So this topic supplies no booster picks, only pairing rules.

### 3.8 Real placed tickets [M]

48 NFL-bearing tickets in the ledger; 17 carried a rushing leg (6 on Dec 21, 11 on Dec 25). 36 rushing rows: 11 YES and 25 NO.

| Check | Tickets | Detail |
|---|---:|---|
| Any rushing miss | 9 | all 9 lost |
| Player NO ceiling on rushing yards | 11 | 25 rows at asks of 74–94¢, 7 missed (28%) |
| YES rushing leg on the standard series, not Protected | 3 | Cook 50+ at 94¢, Corum 40+ at 86¢, Allen 30+ at 84¢ (missed) |
| Would fail today's standing orders | 13 | either of the two rows above |
| YES floor on a low-efficiency underdog | 0 | cells were neither-flag (Walker, Cook, Wilson) or underdog only (Stevenson, Corum) |
| Back's floor with the opponent's moneyline YES | 1 | ticket ending `Y7QVJPQEZ` |
| Two backs' floors in one game | 1 | same ticket |
| Rushing legs placed in-game | 2 | 3 NO rows |

- YES rows: 9 of 11 hit. The misses were Cook 60+ Protected (56 yards) and Allen 30+ (25 yards).
- NO misses: Emanuel Wilson NO 90 and NO 100 on two tickets each (he ran for 113), Mahomes NO 15 twice, Stevenson NO 70 once. Wilson's NO legs sat on 4 of the 16 NFL-bearing tickets of Dec 25 and all four lost; two of those four missed only two legs in total.
- Three of the 25 NO rows were placed in-game (one missed). The 22 pre-game NO rows missed 6 times (27%).
- **No Protected rushing YES row in this ticket ledger shows an ask of 91¢ or more.** Recorded asks on the eight Protected rows: 72¢ twice, 88¢, 90¢, and four with no ask stored. The only YES row at 91¢+ was Cook 50+ at 94¢, on the standard series. (The wider grading rows in section 3.9 hold two Protected asks at 98¢.)
- The three winning tickets all carried NO ceilings that hit. The sample is too small to say NO ceilings lose money; it is large enough to show they were the main rushing risk taken.
- **Rungs were above the model's floor.** Model probability of the placed YES rungs: Stevenson 25+ 82% (ask 90¢), Corum 40+ 86% (86–88¢), Cook 50+ 80% (94¢), Corum 50+ 78%, Wilson 40+ 76%, Cook 60+ 71%, Walker 70+ under 64% (72¢). Of the eight running-back YES leg-sides, two were 85% legs by the model, and both were Corum 40+ (one Protected, one standard). The ninth YES leg was a quarterback's and has no model row.
- The standing orders in the runbook are dated Dec 27. These tickets predate that text, so "would fail" describes today's rules, not a breach at the time.

### 3.9 All graded Kalshi rushing legs, Oct 4 – Dec 26 [M]

The grading rows of the fills ledger hold more rushing legs than the ticket ledger of section 3.8: 174 unique leg-sides (`CLA-321_scripts/kx_rush_graded_legs.jsonl`; the YES legs span 52 games, the NO legs 28). 151 join to a running back in the panel; the rest are quarterbacks, backs from the two Dec 26 games, and two backs whose ticker code did not match the panel name. Seven Protected legs from Dec 25–26 were not yet final. Errors below are clustered by game.

| Leg type | Graded legs | Hit | Legs with an ask | Hit | Mean ask | Hit − ask ± SE |
|---|---:|---:|---:|---:|---:|---:|
| YES, both series | 95 | 71.6% | 39 | 79.5% | 79.2¢ | +0.3 ± 6.7 |
| YES at 85¢ or more | 13 | 92.3% | 13 | 92.3% | 92.8¢ | −0.5 ± 7.1 |
| YES, Protected series | 12 | 91.7% | 5 | 100% | 86.8¢ | — |
| NO (player ceilings) | 72 | 77.8% | 72 | 77.8% | 85.8¢ | −8.1 ± 5.3 |
| NO at 85¢ or more | 38 | 86.8% | 38 | 86.8% | 92.4¢ | −5.6 ± 4.6 |

YES legs by cell (running backs only):

| Cell | Graded legs | Hit | With an ask | Hit | Mean ask |
|---|---:|---:|---:|---:|---:|
| low, underdog | 9 | 77.8% | 4 | 100% | 79¢ |
| low, not underdog | 12 | 66.7% | 7 | 85.7% | 80¢ |
| not low, underdog | 26 | 80.8% | 13 | 76.9% | 82¢ |
| not low, not underdog | 38 | 65.8% | 10 | 80.0% | 72¢ |

- **The cell does not separate these real legs.** If anything the flagged cell did better, on nine legs. This is not a test of the floor rule: the 46 YES legs with a model probability average 65% and only one is an 85% leg by the model. It does mean the rule has no support on real prices yet.
- **YES legs were priced about right.** 39 legs hit within half a point of their ask.
- **Player NO ceilings fell 8 points short of their ask** (z −1.5 with 28 game clusters), and short in every cell (by 4 to 10 points) and every rung band. The sample cannot prove NO ceilings lose, but it points the same way as the standing order.
- No script effect shows on these mid-ladder YES legs (72.0% when the team won, 71.4% when it lost; 50 and 35 legs).
- Nine Protected asks are recorded: 72, 76, 78, 80, 86, 88, 90, 98 and 98¢. Two of nine clear the 91¢ threshold of rule I2.

### 3.10 Multiple-testing count [M]

This brief made about 310 cell-level looks. Nine were set in advance from CLA-135 and CLA-226: the low-efficiency gap, the underdog gap and the cell-shift Brier test, each at three floors.

| Bar | z needed | What clears it |
|---|---:|---|
| 9 primary tests | 2.8 | spread slope at 80% and 85% (4.1, 3.3); high-minus-low at 80% and 85% raw (3.3, 3.0) and at 80% with spread control (2.9); Brier at 80% (−3.1) |
| All 310 looks | 3.8 | spread slope at 80% (4.1); neither-flag cell gap at 80% and 85% (5.2, 4.0) |
| Promotion (standing order) | forward t ≥ 3.0 | nothing: there is no forward sample, and the real-leg panel of section 3.9 shows no separation |

For the ledger keeper: add 310 looks under CLA-321, on top of the counts already logged for CLA-136 and CLA-226.

---

## 4. The rules

Rule set `rush_rules_v1`. Sections 4.2 to 4.7 are shadow: they tag, rank and warn, and they change no stake.

### 4.1 Standing-order checks (already binding; the audit should report them as hard findings)

| ID | Check | Source |
|---|---|---|
| S1 | A YES rushing-yards leg must be on `KXNFLRSHYDSPROT`. A YES on `KXNFLRSHYDS` fails. | Runbook: Protected Picks always on |
| S2 | No player NO leg on a rushing-yards rung, for backs and quarterbacks alike. | Runbook: no player NO ceiling traps |
| S3 | One rung per player per ticket, one side only. If the safest rung is at its cap, switch player. | Runbook: never move to a tighter rung on the same player |
| S4 | No leg placed after kickoff. | Runbook: pregame tickets |

### 4.2 Inclusion thresholds

A Protected YES rushing floor enters a pool only if all of these hold:

| ID | Threshold | Basis |
|---|---|---|
| I1 | Quote width 5¢ or less | [C] CLA-125 |
| I2 | 85%+ pool: Protected ask 91¢ or more. 90%+ pool: 96¢ or more. | [C] Protected YES under 96¢ has hit about 85% (CLA-205, CLA-210, CLA-276); haircut about 6¢ (CLA-269) |
| I3 | If a model probability exists, it must also clear the pool floor at that rung | [C] min(model, mid) rule, CLA-184; [M] six of the eight placed running-back YES rungs did not |
| I4 | Efficiency known: 30+ carries in the last eight games this season, or tagged `THIN_SAMPLE` | [M] thin-sample backs were not worse |
| I5 | Cell is "not low efficiency, not underdog" → `ELIGIBLE` | [M] 94.3% against 90.0% rated, 476 legs |
| I6 | Cell is "low, not underdog" or "not low, underdog" → `RANK_DOWN`: use only when no eligible back exists in the same price band on the slate, and at most one per ticket | [M] 90.2% and 90.7%, in line with rating; [P] the one-per-ticket limit |
| I7 | Fewer than 10 carries a game over the last four → `RANK_DOWN` with `ROLE_LIGHT` | [P] no leg-level evidence; such backs rarely have an 85% rung |

Cut points, frozen for the 2026 shadow run: `nx8` below 3.31 is low; 3.83 or more is high. They are the thirds of 2022–2025 floor legs.

### 4.3 Vetoes (shadow action in brackets)

| ID | Veto | Basis |
|---|---|---|
| V1 | Low-efficiency back on an underdog [`SWITCH_PLAYER`] | [M] 83.1% against 89.9% rated, 160 legs, four of four seasons |
| V2 | Stuff rate 20%+ on an underdog, when the play-level table is current [`SWITCH_PLAYER`] | [M] 14 legs at 71.4%; same signal as V1 |
| V3 | Rushing floor with the opponent's moneyline or spread YES on the same ticket [`DROP_ONE`] | [M] correlation −0.14 on average, −0.22 for underdog backs, −0.27 for low-efficiency backs |
| V4 | Underdog back's floor with a NO Over total in the same game [`MOVE_BOOSTER`] | [M] −0.11 ± 0.045 at the 90% floor |
| V5 | Two backs from the same team on one ticket [`DROP_ONE`] | [P] carries are shared by construction; only 19 historical pairs |
| V6 | Any YES rushing rung above the lowest rung that clears I2 and I3 [`USE_SAFEST_RUNG`] | [M] section 3.8 rung table; [C] CLA-305 safest rung +14.6 points on real tickets |

A veto never moves a leg to a tighter rung on the same player. The replacement is a different player or a different stat family (section 4.6).

### 4.4 Exposure caps [P]

Dollar figures assume $2.50 a ticket and a 16-ticket NFL slate ($40.00); scale them with the stake Blaine sets.

| ID | Cap | Value | Basis |
|---|---|---|---|
| E1 | Rushing floors per game per ticket | 1 | [M] the floor is a script leg; a second one doubles the script bet |
| E2 | Rushing floors per ticket | 2 on 100x and 250x; 3 on 500x and 1000x; all in different games | [M] supply: 3.6 eligible 90% floors and 5.8 eligible 85% floors per week in history |
| E3 | Rank-down backs per ticket | 1 | [P] |
| E4 | Tickets per back per slate, any rung | 25% of the slate's tickets ($10.00 of $40.00) | [M] one back's legs sat on 4 of 16 tickets on Dec 25 and took all four down; [C] CLA-269 copy cap |
| E5 | Rungs per back per slate | 1 (the safest qualifying rung) | [C] CLA-305, CLA-306 |
| E6 | Script cluster per game per ticket: the back's floor plus own-team winning-side legs | 2 legs | [M] section 3.7 |

When a cap binds, switch to a different back. Do not move up a rung on the same back.

### 4.5 Independence requirements

| ID | Requirement | Basis |
|---|---|---|
| D1 | Treat every rushing floor as part of its team's script cluster. Give it the cluster id `game|team|SCRIPT`. | [M] +0.14 overall |
| D2 | A low-efficiency back's floor always counts against the script cluster cap. A high-efficiency back's floor may be treated as independent of the result. | [M] +0.27 against +0.04 |
| D3 | Rushing floors in different games may be multiplied as independent. | [M] −0.008 ± 0.008 |
| D4 | A rushing floor may sit beside the same team's passing floors; it does not add to the quarterback cluster of CLA-312. It still counts toward the per-game leg cap. | [M] +0.05 ± 0.04 and −0.03 ± 0.02 |
| D5 | Opposing backs' floors in one game are allowed by correlation (+0.03 ± 0.06) but breach E1 unless on different tickets. | [M] |
| D6 | An aligned pair (the back's floor with his own team's winning-side leg) is allowed once per game. | [M] joint 71.5% against a product of 68.7% for favourites of 7+ |
| D7 | Tail-total and spread boosters are chosen without any rushing-efficiency input. Only V4 applies. | [C] CLA-136 |

### 4.6 Replacement policy when a rule binds

1. Same game, different stat family with no script tie: the same team's receiver or quarterback floor (D4).
2. Different game, an eligible back at the same price band.
3. A non-NFL leg from the pool.
4. Never: a higher rung on the same back, a NO ceiling, or a standard-series YES.

### 4.7 Combo multiplier efficiency

- Under about 25x, combos have filled at the product of asks [C, CLA-311]. An aligned pair then gives more true probability than its price implies; an anti-script pair gives less. At a 90% floor and a 76% moneyline: aligned with a favourite's back 0.696 against a product of 0.684 (+1.7%); with a low-efficiency back 0.718 (+5.0%); anti-script with an underdog back 0.656 (−4.1%); anti-script with a low-efficiency back 0.650 (−5.0%); anti-script with a high-efficiency back 0.679 (−0.8%) [M inputs, arithmetic].
- On larger RFQ tickets the maker may charge for a same-game pair [C, CLA-175, CLA-268]. Take the aligned pair only if the re-quote costs less than the gain above; otherwise put the two legs on different tickets.
- Swapping a vetoed back for an eligible one keeps leg count and price band. At the historical rates, two floors at the same 90% rating multiply to 0.890 (eligible), 0.829 (all backs) or 0.691 (vetoed cell).

### 4.8 Dabble 16-leg slips

- Slips stay at exactly 16 legs.
- The ledger has no graded Dabble rushing-yards "more" leg (40 graded NFL legs: two rushing-yards "less", six rushing-touchdown "less") [M]. No Dabble test is possible.
- At a median-style line the efficiency flag does nothing (section 3.1). The spread does: underdogs of 3.5+ went over their own last-eight median 36.9% of the time, favourites of 3.5+ 49.9% (463 and 525 games) [M]. A Dabble line already reflects the spread, so this is an ordering hint only.
- [P] Ordering rules for a slip: at most two rushing-yards "more" legs, in different games, eligible cell only; none on an underdog of 3.5+; never a back's "more" with a leg that needs his opponent to win big.
- Illustration at the 80% floor rates: fourteen legs at 86% with two eligible backs (91.4%) make 10.1%; with two vetoed-cell backs (80.1%) they make 7.8%. The ratio is 1.30 [M inputs, arithmetic].

### 4.9 What this means for each priority

| Priority | Outcome |
|---|---|
| Protected star floors | Shadow tag. Star backs in the eligible cell hit 96.8% at a 93.5% rating; low-efficiency underdog stars 87.9% at 92.2%. |
| Right-tail breakouts | No rule. Direction is the same but the legs are 13–50% events. |
| Tail-total and spread boosters | No selection input. One pairing veto (V4). |
| Dabble 16-leg accuracy | Ordering hint only; not testable. |
| Combo multiplier efficiency | Pairing rules V3 and D6, worth −5% to +5% of joint probability per pair. |
| Pre-bet and post-mortem auditing | Adopt the audit rows now (section 8); they cost nothing and S1–S4 are standing orders. |

---

## 5. Worked examples

### Example 1: post-mortem of a Dec 25 ticket (real) [M]

Ticket ending `Y7QVJPQEZ`, 14 legs, lost with two misses (neither a rushing leg).

| Leg | Cell | Result | Audit note |
|---|---|---|---|
| Blake Corum 50+ Protected (LA, underdog by 3.5, `nx8` 4.82) | not low, underdog | hit with 56 | model 78% at this rung; the 40+ rung was the 86% leg (V6) |
| Emanuel Wilson 40+ Protected (SEA, favourite by 3.5, `nx8` 3.59) | neither | hit with 113 | model 76% |
| Seattle moneyline YES | — | hit | aligned with Wilson, anti-script for Corum (V3) |

Flags: two backs' floors in one game (E1), one anti-script pair (V3), one aligned pair (D6). Audit status `WARN_SHADOW`. Corum is high-efficiency, so the anti-script cost is small (about −1% of joint probability); the larger issue is that both rungs sat above the model's 85% rung, and Corum's cleared by six yards.

### Example 2: one back's NO ceilings across a slate (real) [M]

Emanuel Wilson NO 90 and NO 100 sat on four of the 16 NFL-bearing tickets of Dec 25 at asks of 87¢ and 91¢. He ran for 113 yards; all four tickets lost, and two of them had only one other miss. Under S2 these legs are not allowed. Under E4 no single back would be on more than 4 tickets, and under E5 he would appear at one rung, not two. The right-tail table in section 3.6 says a 100+ game for a starter on a 3.5-point favourite happens about one time in four.

### Example 3: pre-bet check of the Dec 27–28 slate (real inputs, results sealed) [M]

`CLA-321_scripts/shadow_rush_rules_2026w16.jsonl` tags 43 backs in the 10 games not kicked off at 5:59 AM PT Dec 27.

| Cell | Backs | Shadow action |
|---|---:|---|
| not low, not underdog | 12 | `ELIGIBLE` 5, `RANK_DOWN` 7 (light role) |
| low, not underdog | 10 | `RANK_DOWN` |
| not low, underdog | 10 | `RANK_DOWN` |
| low, underdog | 11 | `SWITCH_PLAYER` |

Standard-series lowest rungs with a mid of 85¢ or more in the Dec 26 18:20 UTC snapshot:

| Back | Rung, mid | Cell | Action |
|---|---|---|---|
| Mike Washington Jr. (LV) | 15+, 88¢ | low, not underdog | rank down |
| Ashton Jeanty (LV) | 20+, 86.5¢ | low, not underdog; stuff rate 27% | rank down |
| Javonte Williams (DAL) | 30+, 86¢ | not low, underdog | rank down |
| Rico Dowdle (PIT) | 15+, 85.5¢ | low, underdog | switch player |
| Sean Tucker (TB) | 40+, 85¢ | neither, but 8 carries a game | rank down; the ladder looks mis-joined in the source feed |

Eligible backs with a ladder top out below 85¢: McCaffrey 30+ at 83.5¢, Braelon Allen 30+ at 83¢, Hubbard 50+ at 80.5¢, Gibbs 70+ at 79.5¢. The snapshot has no Protected rushing ticker. **Conclusion: no rushing floor belongs in an 85%+ or 90%+ ticket this weekend.** The fifth eligible row is Isiah Pacheco, who has only 15 carries and no ladder; treat him as rank-down (section 6.4). If a Protected rushing rung appears at 91¢ or more on one of the four eligible backs above, it qualifies for the 85%+ pool as a shadow-tagged leg; the tag does not block or resize anything.

### Example 4: building the ladders (illustrative probabilities, not quotes)

Suppose Sunday offers Protected rushing floors on three backs at 93¢: A (favourite by 6, `nx8` 4.0), B (underdog by 4, `nx8` 3.0) and C (favourite by 3, `nx8` 3.1), plus A's team moneyline at 76¢ and a NO Over in B's game.

| Ladder | Rushing legs used | Why |
|---|---|---|
| 100x | A only | I2 fails for the 90%+ pool (under 96¢); A enters as an 85%+ leg. E2 allows two, but only A is eligible. |
| 250x | A, plus A's moneyline on the same ticket if the re-quote allows | D6 aligned pair: about +1.7% joint probability. |
| 500x | A and C | C is rank-down (I6), one allowed (E3), different game (D3). |
| 1000x | A and C; B stays out | V1. The NO Over in B's game is unaffected once B is gone (V4 no longer applies). |

Across a 16-ticket, $40.00 slate, A may appear on at most four tickets ($10.00, E4) at one rung (E5). When A is at cap, the next ticket takes a different player, not A at a higher rung.

### Example 5: Dabble slip (illustrative)

A 16-leg slip draft holds three rushing-yards "more" legs: two on backs from underdogs of 4 and 6 points, one on a favourite's high-efficiency back. Keep the favourite's back, replace the two underdog backs with legs from other sports already in the pool, and the slip stays at 16 legs. No probability claim is attached; Dabble rushing legs are untested.

---

## 6. Implementation

### 6.1 Feature definitions (exact)

For a back `b` and a game in season `s`, week `w`. All inputs are from games of season `s` with week below `w`.

| Field | Definition |
|---|---|
| window | the back's last 8 games in season `s` before week `w` (fewer if he has played fewer) |
| `carries8` | carries in the window; the feature is defined only if `carries8 >= 30` |
| `nx8` | `(yards − 10·(runs of 10–19) − 20·(runs of 20+)) / max(carries8 − runs of 10+, 1)` over the window. In the weekly files `rushing_10` counts runs of 10+ (it includes 20+) and `rushing_20` counts runs of 20+, so runs of 10–19 = `rushing_10 − rushing_20`. |
| `eff_bucket` | `thin` if undefined; `low` if `nx8 < 3.31`; `high` if `nx8 >= 3.83`; else `mid` |
| `stuff_rate` | 2026 play-level only: carries for zero or fewer yards ÷ carries, season to date, 30+ carries |
| `team_spread_fav` | point spread from the back's team side at decision time; positive = favoured |
| `script` | `dog` if `team_spread_fav < 0`; `notdog` if `>= 0`; `unknown` if missing |
| `cell` | first letter `L` if `eff_bucket == low` else `N`; second letter `D` if `script == dog` else `N` |
| `carries_l4` | mean carries over the last four games |
| `ybc_att8` | exact tier, when the PFR weekly file is mirrored: yards before contact ÷ carries over the window. Null today. Cut points to be set from thirds of earlier seasons, as for `nx8`. |

A missing spread is treated as not an underdog and flagged; the pre-bet audit should refuse to tag a leg `ELIGIBLE` without a spread (see section 10).

### 6.2 Decision logic (pseudocode)

```
tag_leg(back, game, quote):
    if side == YES and series != KXNFLRSHYDSPROT   -> hard S1
    if side == NO                                  -> hard S2
    eff  = eff_bucket(nx8, carries8)
    cell = cell(eff, spread)
    action = SWITCH_PLAYER              if cell == LD
             RANK_DOWN                  if cell in (LN, ND) or carries_l4 < 10
             ELIGIBLE                   otherwise
    cluster = game_id | team | SCRIPT
    return shadow row (section 7), promoted = false, stake change $0

audit_ticket(legs):
    for each ticket:
        S1  count YES rushing legs not on the Protected series
        S2  count NO rushing legs
        S3  count players with more than one rung, or both sides
        S4  count legs placed after kickoff
        V1  count YES floors in cell LD
        V3  count (floor, opponent moneyline or spread YES) pairs in one game
        V4  count (underdog floor, KXNFLTOTAL NO) pairs in one game
        E1  count games with two or more backs' floors
        D6  count aligned pairs (informational)
    status = FAIL_STANDING_RULE if S1 + S2 + S3 > 0
             WARN_SHADOW         if V1 + V3 + V4 + E1 > 0
             PASS                otherwise
```

### 6.3 Prototype Python (specification; not executed in this runner)

```python
NX_LOW, NX_HIGH, MIN_CARRIES, LIGHT_ROLE = 3.31, 3.83, 30, 10
CELL_REF = {  # 85% model floor, 2023-2026: (hit, rated, legs)
    "LD": (0.8313, 0.8992, 160), "LN": (0.9016, 0.8947, 193),
    "ND": (0.9068, 0.9004, 311), "NN": (0.9433, 0.9004, 476),
}
SCRIPT_R = {"low": 0.27, "mid": 0.11, "high": 0.04, "thin": 0.12}

def nx8(window):
    car = sum(g["car"] for g in window)
    if car < MIN_CARRIES:
        return None
    r10 = sum(g["r10"] for g in window)
    r20 = sum(g["r20"] for g in window)
    yds = sum(g["ry"] for g in window)
    return (yds - 10 * (r10 - r20) - 20 * r20) / max(car - r10, 1)

def eff_bucket(nx, carries):
    if nx is None or carries < MIN_CARRIES:
        return "thin"
    return "low" if nx < NX_LOW else "high" if nx >= NX_HIGH else "mid"

def cell(eff, spread_fav):
    dog = spread_fav is not None and spread_fav < 0
    return ("L" if eff == "low" else "N") + ("D" if dog else "N")

def tag_leg(row):
    eff = eff_bucket(row["nx8"], row["carries_std"])
    c = cell(eff, row["team_spread_fav"])
    if c == "LD":
        action = "SWITCH_PLAYER"
    elif c == "NN" and row["carries_l4"] >= LIGHT_ROLE:
        action = "ELIGIBLE"
    else:
        action = "RANK_DOWN"
    return {"eff_bucket": eff, "cell": c, "shadow_action": action,
            "script_r": SCRIPT_R[eff], "promoted": False,
            "stake_change_usd": 0,
            "script_cluster_id": f'{row["game_id"]}|{row["team"]}|SCRIPT'}
```

The two stages that produced the shipped files ran as `jq`: `s1_leg_tagger.jq` (leg rows) and `s2_ticket_audit.jq` (ticket rows). A fuller port, `rush_leg_rules.py` (392 lines) with `test_rush_leg_rules.py` (17 tests), sits beside them. Its tests assert equality with `jq` outputs on 14 synthetic feed rows and 16 synthetic tickets in `tests/`. **None of the Python has been executed**; run `python3 -m unittest test_rush_leg_rules -v` once before relying on it, and treat any failure as a port bug.

### 6.4 Known gaps in the two stages (version 1)

Found by reading the stages against constructed fixtures. None changes a row of the two shipped outputs.

| Gap | Effect | Fix for version 1.1 |
|---|---|---|
| The audit does not check the price thresholds I1–I3 | A Protected YES at 72¢ passes; `PASS` means "no standing-order or pairing finding" only | Add `PRICE_BELOW_POOL_FLOOR` and `MODEL_BELOW_POOL_FLOOR` flags |
| Backs are matched to the panel by name prefix | A prefix collision can pick the wrong back; a suffix on the panel side gives no match | Match on the ticker's player code |
| The player key is a display string when no panel row matches (quarterbacks) | Two rungs on an unmatched player can escape the nested-rung count | Same fix |
| A matched back with a missing spread reads as an underdog in the audit, and as not an underdog in the leg tagger | Inconsistent; neither occurs in the shipped rows | Use `unknown` in both and never tag `ELIGIBLE` without a spread |
| `KXNFLTEAMTOTAL` legs and an own-team moneyline NO are not evaluated | Two placed tickets paired Corum's floor with a NO on his own team's total; both won | Count own-team total NO and own-team moneyline NO as anti-script |
| A game leg with no team gives a false anti-script pair | None in the real rows | Require a team on both legs |
| A thin-sample back can be `ELIGIBLE` | Isiah Pacheco (15 carries, no ladder) is one of the five eligible rows this week | Hold thin-sample backs at `RANK_DOWN` until 30 carries |
| In-game legs are counted in flags and misses | 3 of 25 NO rows | Report them under S4 and exclude them from hit-rate tables |

---

## 7. Shadow-output schema

### 7.1 Leg rows: `cla321.rush_rules.v1` (one JSON line per back per game per run)

| Field | Type | Meaning |
|---|---|---|
| `schema_version`, `generated_at_utc`, `mode`, `promoted`, `stake_change_usd` | string, string, `"shadow"`, `false`, `0` | run header |
| `sport`, `catalog_id`, `game_id`, `team`, `opponent`, `kickoff_utc` | strings | game identity |
| `player_id`, `player_name` | strings | back |
| `features` | object | `nx8`, `nx_low_cut`, `nx_high_cut`, `stuff_rate`, `carries_std`, `carries_l4`, `team_spread_fav`, `ybc_att8` (null), `eff_src` |
| `eff_bucket` | `low` / `mid` / `high` / `thin` | section 6.1 |
| `script` | `dog` / `notdog` / `unknown` | section 6.1 |
| `cell` | `LD` / `LN` / `ND` / `NN` | section 6.1 |
| `flags` | array | `EFF_LOW`, `EFF_HIGH`, `THIN_SAMPLE`, `UNDERDOG`, `STUFF_VETO`, `STUFF_CLEAN`, `ROLE_LIGHT`, `SCRIPT_LEG`, `NO_EXACT_YBC` |
| `shadow_action` | `ELIGIBLE` / `RANK_DOWN` / `SWITCH_PLAYER` | section 4 |
| `script_cluster_id`, `script_r` | string, number | cluster key and the measured tie to the team result |
| `cell_ref` | object | historical `hit`, `rated`, `n` for the cell at the 85% floor |
| `caps` | object | `max_rush_floors_per_game`, `max_rungs_per_back_per_ticket`, `max_ticket_share_per_back` |
| `forbidden_partners` | array | `OPP_ML_YES`, `OPP_SPREAD_YES`, `SAME_TEAM_RB_FLOOR`, and `SAME_GAME_NO_OVER` for underdogs |
| `market` | object | Protected series name, lowest standard rung and its mid, `prot_listed` |
| `source_feed` | string | upstream feed version |

To add once a graded forward sample exists: `leg_ticker`, `quote_bid`, `quote_ask`, `quote_width`, `quote_ts_utc`, `p_model`, `p_leg`, `result`, `actual_yards`, `graded_at_utc`.

### 7.2 Ticket rows: `cla321.ticket_audit.v1` (one JSON line per ticket with a rushing leg)

`combo`, `date`, `ticket_won`, `n_legs`, `n_missed`, `rush_yes`, `rush_no`, `yes_legs[]` (player, team, rung, Protected flag, ask, cell, efficiency bucket, spread, result), `no_legs[]`, `flags{}` (`RUSH_YES_NOT_PROT`, `RUSH_NO_CEILING`, `NESTED_RUNG`, `BAND`, `MULTI_RUSH_FLOOR_GAME`, `ANTI_SCRIPT_PAIR`, `ALIGNED_PAIR`, `DOG_RB_NO_OVER`, `LD_CELL`, `IN_GAME`, `RUSH_FLOOR_PLAYERS`), `rush_misses`, `audit_status` (`FAIL_STANDING_RULE` / `WARN_SHADOW` / `PASS`).

---

## 8. Pre-bet audit and post-mortem

**Pre-bet (each NFL slate, after injury checks, before any ticket is built):**

1. Refresh the leg rows (section 7.1) from the weekly file and the current spread.
2. Run the ticket audit on every candidate ticket. Report S1–S4 counts as hard findings and V1, V3, V4, E1 as shadow warnings. Attach each back's ticket share across the slate (E4) and rung count (E5).
3. Write the audit rows into the immutable pre-bet snapshot. No ticket is blocked or resized by a shadow warning.

**Post-mortem (after grading):**

1. Join results to the leg rows. For each rushing miss record the cell, the team's final margin, and whether the miss sat in an anti-script pair.
2. Keep three running tables: hit minus ask by cell; hit rate by team result; tickets lost to a rushing leg alone.
3. Report the forward test statistic of section 9 each week, with the leg count.

Run on the placed tickets, the audit gives 13 `FAIL_STANDING_RULE`, 1 `WARN_SHADOW`, 3 `PASS` out of 17 (`CLA-321_scripts/ticket_audit_placed.jsonl`). `PASS` here covers the standing-order and pairing checks only. Version 1 does not test the price thresholds, and none of the three passing tickets would clear them: their Protected rushing legs were Walker 70+ at 72¢, Stevenson 25+ at 90¢, and Cook 60+ with Corum 50+ (no ask stored; model 71% and 78%).

---

## 9. Promotion criteria [P]

Nothing here goes into live parlays, Dabble slips or model code until Blaine has seen it and said yes.

| Step | Requirement |
|---|---|
| 0. Data | Mirror the free PFR weekly advanced-rushing files (2018–2026). Report the correlation of true yards before contact per carry with `nx8` and with the stuff rate. If it is weaker than 0.4 in size, the stand-in results say little about the catalog item and sections 3.1–3.4 must be re-run on the exact column before anything else. |
| 1. Paper test on single contracts | Each week tag every listed Protected rushing rung with a pre-game quote 5¢ wide or less and a mid of 80–97¢. One rung per player-game (the one nearest 88¢). Grade against the mid. |
| 2. Primary test, fixed now | (hit − mid) for the eligible cell minus (hit − mid) for the low-efficiency underdog cell, clustered by week. Promote V1 only at forward t ≥ 3.0 with the same sign in both halves of the sample. |
| 3. Secondary tests, each needing forward t ≥ 3.0 on its own | (a) eligible cell hits above its mid; (b) rushing floors hit more often when the team wins, by efficiency bucket, on real quotes. |
| 4. Holdout | Results from Dec 27, 2026 onward stay sealed until the paper sample is complete. The Week 16 file written today is the first sealed forecast. |
| 5. Ledger | Log this brief's 310 looks. Forward tests count one each. |
| 6. Stop rule | Close the item if, after 150 graded legs in each of the two cells, the primary difference is under 2 points or has the wrong sign. |

Power, my estimate: a true 6-point gap at an 88% hit rate needs about 530 legs in each cell for t = 3. The Week 16 feed puts about a quarter of backs in each cell, so with roughly 30 quoted backs a week that is about two regular seasons. The single-cell test 3(a) needs about 340 legs for a 4-point gap, a little over one season. History cannot shorten this much: the fills ledger holds 13 graded YES rushing legs at 85¢ or more (section 3.9). Extending `kx_rush_graded_legs.jsonl` each week, with its game-date guard, is the cheapest way to build the sample.

The standing-order checks S1–S4 need no promotion. They can be reported by the audit as soon as someone with authority over the audit code chooses to add them.

---

## 10. Verified, not verified, limitations

**Verified in this run**

- Panel row counts (5,182 player-games; 1,989 / 1,462 / 828 legs at the three floors) and that the spread in the panel equals the game file's spread on every row.
- Every table in section 3, from saved single-line `jq` programs.
- The two stage outputs: 43 leg rows and 17 ticket rows.
- Graded Kalshi rushing legs exist only in the fills ledger's grading rows (391 rows, 174 leg-sides, section 3.9), read with a game-date filter so that no Dec 27 outcome was opened.
- The forward tracker results file and the ladder folder hold no graded Kalshi rushing quotes (zero `KXNFLRSHYDS` rows in `research/forward_tracker/results.jsonl` and in the CLA-054 pre-kickoff extract; one ladder snapshot). The full 158 MB tracker log was not scanned.

**Not verified**

- The exact yards-before-contact column. It is not on disk.
- The floor rule against market prices. Thirteen real YES legs at 85¢ or more are too few, and the real legs do not show the cell effect (section 3.9).
- Whether the graded legs of section 3.9 were placed before kickoff. Placement times exist for only a minority of them.
- The Python in section 6.3 and the packaged port. Neither has been executed.
- Whether the production pre-bet gate already enforces S1–S4. I did not read production code for this brief.
- The Sean Tucker ladder row in the source feed (a 40+ rung at 85¢ for a back averaging 8 carries).
- Dollar losses on the tickets in section 3.8. The ledger stores profit on winners and loss on losers, so stakes are not recoverable per ticket.

**Limitations**

- The model's own spread fault produces part of the cell effect. A market price will already hold most of the spread, so the forward gap against quotes is likely smaller than the 5.6 points measured against the model.
- The frozen cut points (3.31, 3.83) come from 2022–2025, so the fixed-cut tables carry slight look-ahead for 2023–2025. The headline cell table uses cut points from earlier seasons only.
- `nx8` is a box-score stand-in. It mixes blocking with the back's own style and it needs 30 carries, so it says nothing about a back in a new role.
- Legs are one per player-game, but a back appears in many weeks. Week clustering does not remove player-level dependence; the player-clustered errors in section 3.5 are wider than the week-clustered ones.
- A missing spread is treated as "not an underdog". That is the permissive direction; the audit should hold such a leg at `RANK_DOWN` until the spread is present.
- The low-efficiency underdog shortfall was weaker in the second half of seasons (section 3.3), which is where the remaining 2026 slates fall.

---

## 11. Files and reproduction

All under `research/claude_architect/reports/CLA-321_scripts/`.

| File | Rows | Content |
|---|---:|---|
| `rpg.jsonl` | 5,182 | Running-back game panel: model rung probabilities and outcomes, `nx8`, 2026 stuff rate, spread, total, final score |
| `dep.jsonl` | 2 | Dependence map at the 85% and 90% floors |
| `ols.jsonl` | 3 | Spread-controlled regressions, cell-by-season table, walk-forward Brier test |
| `rule_eval.jsonl` | 3 | Keep and veto cells, fixed cut points, reliability tables |
| `shadow_rush_rules_2026w16.jsonl` | 43 | Leg rows for the Dec 27–28 games, schema `cla321.rush_rules.v1` |
| `ticket_audit_placed.jsonl` | 17 | Ticket audit of placed tickets with a rushing leg, schema `cla321.ticket_audit.v1` |
| `kx_rush_graded_rows.jsonl`, `kx_rush_graded_legs.jsonl` | 391, 174 | Graded Kalshi rushing rows through Dec 26 and the unique leg-sides joined to the panel (cell, model probability, team result). Programs in `README_real_legs.md` |
| `s1_leg_tagger.jq`, `s2_ticket_audit.jq` | 1 line each | The two stage programs as run (paste inline; `jq -f` is refused in this runner) |
| `README.md` | 229 lines | Inputs, outputs, every analysis program, golden values, traps |
| `rush_leg_rules.py`, `test_rush_leg_rules.py` | 392 lines, 17 tests | Python port and tests. Never executed |
| `tests/fixture_feed.jsonl`, `tests/expected_tagger.jsonl` | 14, 14 | Synthetic feed rows and the tagger's output on them |
| `tests/fixture_tickets.jsonl`, `tests/expected_audit.jsonl` | 57, 16 | Synthetic ticket inputs and the audit's output on them |

Reproduction check: the dependence map, the regressions, the rule evaluation and the ticket audit were re-run from the saved programs and are byte-identical to the stored outputs; the leg tagger is identical once the run timestamp is removed. The remaining README programs (threshold tables, right tail, robustness, cross-tab, arithmetic) were transcribed from the session and not re-run a second time.

Inputs read: `CLA-081_scripts/preds.jsonl`, `CLA-226_scripts/wk_rb_2020_2026.jsonl`, `CLA-226_scripts/ref_pl_pbp26.jsonl`, `CLA-226_scripts/shadow_nfl10_2026w16.jsonl`, `CLA-127_scripts/tg.jsonl`, `CLA-312_scripts/ql.jsonl`, `fl_all.jsonl`, `led_nfl.jsonl`, `CLA-217_scripts/shadow_rows_placed_nfl.jsonl`, `CLA-055_scripts/legs_graded.jsonl`, `CLA-108_scripts/kx16.jsonl`. No database, no gzip or parquet file, no web source.
