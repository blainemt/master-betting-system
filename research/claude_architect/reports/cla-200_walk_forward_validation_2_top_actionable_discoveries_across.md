# CLA-200 — Walk-forward validation: "2. Top actionable discoveries across the harvest"

Written 2026-12-27 by Claude Architect (Worker 4). Reference input: `research/discovery/reddit_alpha/catalog.md:56-96` (section 2 of the Reddit alpha catalog). Research and shadow specification only: no bets, no RFQs, no production edits, $0 at risk.

## 1. Verdict

**Reject the table as a source of leg selectors, vetoes or probability adjustments. Keep three method rules it supports.**

The topic is a section heading, not a hypothesis. Section 2 of the catalog is a 35-row index of Reddit threads. I scored every row against files on disk. No row improves the realized hit rate or calibration of 90%+ legs, protected floors, NO ceilings or tail-total boosters in a chronological test.

Where the 35 rows land:

| Group | Rows | Count |
|---|---|---|
| Core-sport signal claims, tested and rejected (two keep a $0 shadow field) | 1, 3, 9, 23, 26, 29, 30 | 7 |
| Pricing and execution claims, measured | 15, 16, 33, 34 | 4 |
| Method claim with a new test here | 4 | 1 |
| General negative results that support the market baseline | 10, 11, 12, 13, 14 | 5 |
| Not testable with files on disk (MLB pitch-level data, or no pre-game leg mapping) | 2, 18, 19, 20, 21, 22, 25, 27, 28 | 9 |
| Out of scope (soccer, tennis, Bitcoin) | 5, 6, 7, 8, 17, 32 | 6 |
| Data tooling only | 24, 31, 35 | 3 |

Most rows were already tested by CLA-096 (the same catalog, executed Python scripts) and by later single-topic briefs. This report adds six tests that those left open:

1. **NBA crew chiefs (row 3), now on four seasons.** Over 4,004 games the spread of crew-chief season means is 3.49 points, below the 3.58 that noise alone produces. Year-over-year correlation is −0.24 on 70 chief-season pairs, negative in all three season pairs. The largest and smallest season means are +10.3 and −9.5, which is the Reddit headline (+10.9 / −10.0) reproduced by chance. Rejected.
2. **NBA Cup scrub (row 9).** CLA-096 could not test this because it found no Cup schedule. The schedule is on disk in the scoreboard files. Starters in Cup group games decided by 15+ points played 0.72 minutes *fewer* than in other blowouts (SE 0.96), against a pre-set bar of +2.0. Points against own average were the same in Cup and other games (+0.67 against +0.73). Rejected.
3. **Defence by position and starter/bench unit (row 9).** An as-of opponent index by position group and unit passes through to player points at −0.20 of its face value (SE 0.22), worsens out-of-sample error in five of six fits, and does not move real Kalshi legs at 90c+ (slope +0.26 points per 10% of index, SE 0.93, 2,115 legs). Rejected.
4. **Kalshi favourite and longshot pricing (row 15).** On 10,869 tight single-leg quotes asked at 90c+, buying the favourite at the ask returned −1.3% after the taker fee, buying at the bid would have returned +1.4% if always filled, and buying the longshot side returned −22%. The thread's "takers about break even" is not true for our legs. Its "makers +1.9% per dollar" matches the displayed bid but not real fills: a sibling brief's fill replay (CLA-194, finished during this session) found that resting bids which fill at 90c+ hit 1.8 points less often than those that do not, which cancels the 1.7c saved. This is a pricing fact, not a selector: the mid is the calibrated probability (+0.2 points, SE 0.2).
5. **Hindsight bin selection (row 4).** Picking the three best series-side-price cells on all earlier dates gave cells that had beaten their ask by 4.4 points. On the next date they ran −0.8 (SE 1.9), the same as every leg (−0.8). The three worst cells (−5.5 before) ran +0.9 after (SE 0.8). A five-cell variant gives −1.8 for the best and −0.3 for the worst. Cell picking from our own back-test has no forward value. Keep as an audit rule.
6. **Forward checks.** The NCAAB model is still over-confident in the later window (95.1% claimed, 92.7% hit, Dec 17–25) while the mid stays within 0.6 points. The NBA points-and-assists YES-floor cell flagged by CLA-096 has 28 new legs on Dec 26 (+0.4, SE 4.3), which decides nothing.

The three rules to keep, all already measured in earlier briefs and confirmed here:

- Price legs for parlay math at `min(model, mid)`; rank candidates by the mid.
- Never promote a cell, class or flag from a back-test table alone. Require the walk-forward selection audit in section 6.2.
- Treat the ask as about 0.8 points above the true probability at 90c+. A leg bought at the ask is worth 99.14% of its price, so an 8-leg ticket at the product of asks is worth about 93.3% of that product before any RFQ markup.

## 2. Scope, data and method

**What was tested.** Each of the 35 rows was mapped to (a) one of our six sports or a method that carries over, (b) an existing walk-forward result, or (c) a new test. Soccer, tennis and Bitcoin rows were not tested as signals. Where a soccer thread describes a method (market-residual models, isotonic calibration), the scorecard cites our own test of that method on core-sport legs.

**Evidence labels.** "New" means run in this session. "Prior" means quoted from an earlier report in `research/claude_architect/reports/` and not re-run. "Claim" means stated by the Reddit thread and not verified.

**Leg panels.**

| Panel | Rows | Dates | Contents |
|---|---|---|---|
| `CLA-188_scripts/dv_rows.jsonl` | 22,573 graded Kalshi legs asked at 80c+ | Dec 3–26, 22 dates | NBA points, rebounds, assists, threes; NCAAB moneyline, spread, total; NHL points. Last pre-game ask, bid, mid, production `cal_p`, result |
| `CLA-053_scripts/nba_panel_box.jsonl` | 13,215 Kalshi NBA legs | Dec 3–25 | Same legs with ESPN game id and player name, used for joins |
| `CLA-058_scripts/pg2.jsonl` | 6,667 NBA player-games, 272 games | Oct 29–Dec 25 | Box line plus as-of minutes baseline and own rolling means |
| `CLA-148_scripts/nba_hist.jsonl` + `nba_2026.jsonl` | 4,004 NBA games | 2023-24 to Dec 25 2026 | Officials in listed order, total points |
| `data/raw/nba_v2/scoreboard/*.json` | 549 events | Oct–Dec 2026 | ESPN notes naming NBA Cup games |

**Rules applied.** Every feature uses only games dated before the game it predicts. Standard errors are clustered by slate date, or by game where a test covers few dates; where both were computed the larger is quoted. "Tight" means a quote less than 5c wide (CLA-125 showed wide quotes overstate hit rates). "Hit − ask" is the realized hit rate minus the mean ask, in percentage points.

**Tooling limit.** Python and DuckDB are refused in this runner, so every number in section 4 comes from single-line `jq` programs, saved in `CLA-200_scripts/README.md`. The Python in section 6 is a prototype and was not executed. The zstd parquet odds files stay unreadable here, so no multi-season NBA closing totals were available (see 4.1).

## 3. Row-by-row scorecard

Verdict codes: **REJECT** tested, no gain. **SHADOW** tested, too small or too thin to act on; log at $0. **KEEP** method rule supported by our own data. **OPEN** cannot be tested with files on disk. **OUT** outside the six sports. **TOOL** data tooling.

| # | Catalog row | Test and source | Result | Verdict |
|---|---|---|---|---|
| 1 | MLB plate-umpire skill (BUM, CALL, SELL) | Prior: CLA-096 §2.9 and CLA-170, outcome-level index, 6,878 games 2024–2026, shuffled-umpire control. Sibling: CLA-199 (this session) on BUM itself | Predicts walks (z 4.1). Strikeout slope 0.00 in 2026. Real strikeout floors hit within 0.4 points of the mid in every umpire third. About 1 point on floors between extreme thirds, not significant. CLA-199: BUM grades accuracy, which has no direction; 0.13–0.50 points on a 2+ floor between extreme thirds | SHADOW |
| 2 | MLB challenge-decision model, per-umpire miss zones | Needs pitch locations by umpire; one day is on disk | No pre-game leg mapping beyond row 1 | OPEN |
| 3 | NBA crew-chief over/under tendency | Prior: CLA-096 §2.2 (344 games). New: section 4.1 (4,004 games) | No excess variance, year-over-year r −0.24 | REJECT |
| 4 | NFL 50-model totals ensemble; leak found by a commenter | Prior: CLA-096 §2.4, closing-total error by week. New: section 4.5, selection audit on our own cells | Close is equally accurate early and late in the season (MAE 10.45 / 10.30 / 10.54). Picked cells regress fully | KEEP (audit rule) |
| 5 | Soccer market-residual framework | Method only. Prior: CLA-183, learned weight on model against the mid | Weight is 0 in 13 of 14 NCAAB folds and all 9 NHL folds | OUT; method KEEP |
| 6 | Soccer dropping odds | Method only. Prior: CLA-113, six-sport open-to-close moves | Line moves pass through to tail legs one for one; a refreshed line needs no extra term | OUT |
| 7 | Soccer live-logged picks with hidden exclusions | Method only | Grade only legs logged before the game; our ledger traps are listed in CLA-098 and CLA-112 | OUT; method KEEP |
| 8 | Soccer isotonic calibration | Method only. Prior: CLA-103, CLA-186 | Isotonic recovers 11–15% of the NCAAB Brier gap to the mid; Venn-Abers rejected | OUT |
| 9 | NBA deterministic props model: 10–20 game windows, position × unit defence, drop rest, scrub Cup games | Prior: CLA-096 §2.5, §2.7. New: sections 4.2, 4.3 | Plain 10-game window is worse than season-to-date; rest has no leg effect; Cup scrub and positional defence fail | REJECT |
| 10 | Optimise log-loss, date-cut replay | Nothing to test | Already our rule | KEEP |
| 11 | About 1,000 network configurations failed out of sample | Section 4.6 | Model does not beat the mid in any sport-period cell by more than 0.0003 Brier | KEEP |
| 12 | 15 million odds comparisons, no edge | Section 4.6 | Same | KEEP |
| 13 | Ten ways to beat Polymarket, all failed | Not sports-specific | Same direction | KEEP |
| 14 | Twelve language models, none beat the market | Not sports-specific | Same direction | KEEP |
| 15 | Kalshi longshots: takers break even, makers +1.9% | New: section 4.4. Sibling: CLA-194 fill replay | Takers −1.3% after fee; longshot buyers −22%; makers +1.4% at the displayed bid, about zero once fills are selected (filled legs hit 1.8 points less) | KEEP (pricing fact); no maker rule |
| 16 | 13,540 lines across exchanges against sportsbook fair prices | Prior: CLA-188. Sibling: CLA-195 book-to-Kalshi join | Kalshi mid is calibrated at 90c+ (hit minus mid +0.28). A proportional devig of DraftKings NCAAB favourites at 0.90+ understates them by 2.9 points; a power devig by 0.5. CLA-195: legs where the book sits 3+ points above the Kalshi ask (402 of 11,868 NCAAB legs) hit 2.8 to 4.2 points *under* the ask; the Kalshi mid beats the DraftKings close on moneyline and spread legs (Brier 0.1418 against 0.1468, 0.1096 against 0.1118) | REJECT as an edge screen; mid KEEP |
| 17 | Kalshi Bitcoin contract as an option | — | — | OUT |
| 18 | MLB pitcher suppression ranking | Repository not on disk; no 2027 legs yet. Prior: CLA-095 | On 2026 Kalshi strikeout 2+ legs the mid was within 0.3 points; walk-forward models ran 1.6–2.1 high | OPEN |
| 19 | MLB player Elo | Not on disk. Prior analogue: CLA-189 per-stat half-lives lose to the mid (NBA) | — | OPEN |
| 20 | MLB next-pitch prediction | No pre-game leg mapping | — | OPEN |
| 21 | MLB pitcher deception score | Needs pitch-level data | Depends on row 1 passing | OPEN |
| 22 | MLB pitcher fatigue index | In-game. Prior analogues: CLA-169 velocity decline rejected, CLA-168 quick-hook null | — | OPEN |
| 23 | MLB bullpen innings | Prior: CLA-121 | Bullpen features add nothing to tail totals once the close is known (Brier 0.06126 against 0.06124) | REJECT |
| 24 | NineLens | — | — | TOOL |
| 25 | MLB pitch-level simulator | Prior analogues: CLA-192 simulation layer rejected; CLA-188 a walk-forward negative-binomial tail is within 0.3 points on MLB totals | A simulator is not needed for tail totals | OPEN |
| 26 | NBA per-touch creation metric | Prior: CLA-145 self-created share, CLA-143 drives and paint touches | Both null against asks | REJECT |
| 27 | NBA impact model | No leg mapping | — | OPEN |
| 28 | NCAAB player impact | Prior analogue: CLA-160 bench depth and continuity null | — | OPEN |
| 29 | NFL: one game tells little; streaks | Prior: CLA-096 §2.4 | No early-season weakness in the close | REJECT |
| 30 | NFL overtime under the new rule | Prior: CLA-096 §2.4 | Overtime share 5.8% in 2025–26 against 5.5% before; P(final > close + 10.5) in overtime games 34% on 29 games, unchanged | REJECT |
| 31 | NFL data pipelines | nflverse files already on disk | — | TOOL |
| 32 | Tennis | — | — | OUT |
| 33 | Power devig of a sharp book | Prior: CLA-188 | Of the devig methods, power is closest on 90%+ favourites (0.5 points low against 2.9 for proportional). The live path uses proportional (`prewarm_pool.py:622` as read by CLA-188) | KEEP |
| 34 | Closing-line value discussions | Prior: CLA-098, CLA-113 | The post-mortem pipeline's closing-line number is biased; use the refreshed mid | KEEP |
| 35 | NBA data libraries | — | — | TOOL |

## 4. New tests

### 4.1 Row 3: NBA crew-chief scoring tendency over four seasons

**Claim.** One crew chief's games averaged +10.9 points against the posted total and another's −10.0, minimum 10 games, one season.

**Test.** 4,004 games (1,210 / 1,225 / 1,225 / 344 by season, 2023-24 to Dec 25 2026). The crew chief is the first listed official. Multi-season closing totals are not readable here, so the residual is total points minus (home team's season mean total + away team's season mean total − league season mean). That removes team scoring level and leaves a residual SD of 17.9 points, against 17.4 for the residual to the posted total in CLA-096's one-season file (`CLA-096_scripts/out_nba_ref.json`), so the proxy costs little power. Team means use the full season, which is acceptable for a persistence test and would not be for a trading signal.

| Measure | Value |
|---|---|
| Chief-seasons with 12+ games | 111 |
| SD of chief-season mean residuals, observed | 3.49 points |
| SD expected from noise alone (17.9 / √n, averaged) | 3.58 points |
| Largest and smallest chief-season mean | +10.3 / −9.5 |
| Split-half correlation within a season | 0.06 |
| Year-over-year correlation (70 pairs) | −0.24 |
| By season pair: 2023→24 (31), 2024→25 (28), 2025→26 (11) | −0.21 / −0.21 / −0.35 |
| Chiefs at +4 or more (7, mean +5.0): next season | −1.8 |
| Chiefs at −4 or less (5, mean −6.3): next season | +2.2 |

Walk-forward index (sum of the chief's earlier residuals over earlier games + 30), on 3,060 games where the chief had 20+ earlier games:

| Index third | Mean index | Mean residual | P(residual ≥ +20) | P(residual ≤ −20) |
|---|---|---|---|---|
| Low | −1.34 | +0.54 | 12.5% | 11.8% |
| Middle | +0.02 | −0.94 | 12.0% | 14.4% |
| High | +1.60 | −0.71 | 13.7% | 14.0% |

Correlation of index with the game residual: −0.02.

**Reading.** There is no crew-chief effect to find. The observed spread is smaller than chance, extremes reverse the next season, and the right-tail rate that matters for NO Over boosters is flat across thirds (12.5%, 12.0%, 13.7%; each has a binomial SE of about 1.0). CLA-096 reached the same answer on one season with posted totals (observed extremes +8.2 / −11.4 against shuffled +9.8 / −10.0); its split-half correlation of 0.44 on 22 chiefs was the one loose end, and four seasons give 0.06.

**Consequence for live code.** `research/live_snipe/tail_total_boosters.py:52` (`NBA_FAST_PACE_Z = 1.0`, applied at `:1021`) vetoes NBA tail-total legs on crew pace. This test, CLA-096 and CLA-148 give it no support. It blocks legs without improving the ones that remain. Recommendation for the owner: log the veto but stop acting on it, after the forward check in section 7. I did not edit the file.

### 4.2 Row 9: scrub NBA Cup games

**Claim.** Cup games distort minutes and should be removed from rolling windows. The mechanism CLA-096 proposed is that point differential is a group tiebreaker, so starters stay in during blowouts. CLA-096 set the bar in advance: starters' minutes in games decided by 15+, Cup against other games, +2.0 minutes with z ≥ 2.

**Data.** ESPN scoreboard notes flag 57 Cup games (50 group games Nov 7–28, 4 quarterfinals, 2 semifinals, 1 final). 33 of them have player rows in `pg2.jsonl` (26 group, 7 knockout). Sample: players with 5+ earlier games, no missed game just before, same team. Minutes are measured against the player's own previous-10 mean, points against the player's own mean of earlier games. SE clustered by game.

| Starters | Cup group | Cup knockout | Other games |
|---|---|---|---|
| Minutes vs baseline, games decided by 15+ | −1.76 (0.89), 83 player-games, 11 games | one game | −1.04 (0.36), 644, 70 games |
| Minutes vs baseline, all games | +1.00 (0.70), 212, 26 games | +2.52 (0.43), 65, 7 games | +1.35 (0.20), 2,171, 239 games |
| Points vs own mean | +0.67 (0.64) | +0.35 (1.12) | +0.73 (0.15) |
| Rebounds vs own mean | +0.06 (0.22) | +0.51 (0.16) | +0.17 (0.06) |
| Assists vs own mean | +0.04 (0.19) | +0.14 (0.26) | +0.24 (0.04) |

The positive baseline in every column is a selection effect: tonight's starters include players whose earlier games came off the bench. Only differences between columns carry information.

- **The pre-set test fails.** Cup group blowouts minus other blowouts: −0.72 minutes (SE 0.96). The sign is opposite to the mechanism.
- **Group games are ordinary games.** Points, rebounds and assists against own mean match other games within one SE. Removing 50 group games from a rolling window cannot change a baseline that they do not distort.
- **Knockout games run longer for starters**: +1.17 minutes against other games (SE 0.47, z 2.5) and +0.34 rebounds (z 2.0), on seven games. That is a playoff-intensity effect, it is seven games a year, and the dates are known in advance.

Real Kalshi legs in the seven knockout games (tight quotes, asked at 90c+): 275 legs, 91.6% hit against a 93.5% ask (−1.9). Other games: 3,507 legs in 102 games, −0.6 (SE 0.5). YES floors in knockout games ran −4.2 on 70 legs (SE 4.3 by game); NO ceilings −1.1 on 205 (SE 1.8). Seven games cannot support a rule, and the longer starter minutes would predict the opposite for YES floors.

**Verdict.** Reject the scrub. Log a `cup_stage` field so the knockout rows accumulate.

### 4.3 Row 9: defence by position group and starter/bench unit

**Feature.** For opponent O and a cell (position G, F or C × started tonight or not), over every earlier game of O this season:

```
allowed_ratio(O, cell) = Σ actual stat by opposing players in the cell / Σ those players' own mean of earlier games
index(O, cell)         = (allowed_ratio − 1) × k / (k + 30)        # k = player-games in the cell
```

The same construction with position only uses k + 40, and with the whole opposing team k + 80. The shrink constants were fixed before any result and not tuned. Rows: 3,206 player-games on 31 dates with cell k ≥ 10 and team k ≥ 40.

**Player level.** Slope of (stat − own mean) on (index × own mean). A slope of 1.0 means the opponent's history carries over in full; 0 means it is noise.

| Stat | Team-level index | Position | Position × unit | Position × unit beyond team |
|---|---|---|---|---|
| Points | 0.19 (0.24) | −0.06 (0.26) | −0.20 (0.22) | −0.45 (0.23) |
| Rebounds | 0.38 (0.33) | 0.52 (0.22) | 0.19 (0.19) | −0.01 (0.17) |
| Assists | 0.49 (0.27) | 0.30 (0.19) | 0.39 (0.18) | 0.18 (0.22) |

Walk-forward: slope fitted on games before Dec 1 (757 rows), applied to Dec 1–25 (2,449 rows).

| Stat | Test MSE, no index | With team index | With position × unit index |
|---|---|---|---|
| Points | 36.164 | 36.301 | 36.637 |
| Rebounds | 5.677 | 5.681 | 5.676 |
| Assists | 3.468 | 3.529 | 3.470 |

Five of six fits are worse out of sample; the sixth improves by 0.02%. Splitting by position and unit adds nothing to a team-level index, and for points it subtracts. The index is also small: one SD of the position × unit term is 0.62 points, 0.24 rebounds or 0.22 assists even at full pass-through.

**Real legs.** 6,837 Kalshi points, rebounds and assists legs joined by game and player (tight quotes, Dec 3–25). The index is signed so that positive favours our side (YES with a generous opponent, NO with a stingy one). At 90c+, 2,115 legs in 88 games:

| Set | Unfavourable third | Middle | Favourable third | Slope, points per 10% of index |
|---|---|---|---|---|
| All 90c+ legs (705 each) | −1.8 (1.0) | −0.4 (1.0) | −0.6 (1.1) | +0.26 (0.93) |
| YES floors (218 each) | +0.2 (1.9) | −4.2 (2.2) | 0.0 (1.7) | +0.24 (1.82) |
| NO ceilings (487 each) | −1.4 (1.2) | −0.5 (1.1) | −0.3 (1.1) | +0.43 (1.00) |

Cells are hit − ask with game-clustered SE. The team-level index slope is −1.13 (1.29), and at 80c+ the position × unit slope is −0.41 (1.01) on 4,577 legs.

**Price-free floors.** For the protected-floor question I also scored each player's own floor rung (10th percentile of the previous 20 games; players at 20+ baseline minutes with 10+ earlier games) by matchup third, tough to easy:

| Floor rung | Tough | Middle | Easy |
|---|---|---|---|
| Points, 10th percentile (430 each) | 88.6% (1.5) | 87.7% (1.5) | 85.8% (1.6) |
| Rebounds (343 each) | 88.6% (2.4) | 87.8% (1.9) | 87.5% (1.3) |
| Assists (197 each) | 87.8% (2.4) | 90.4% (2.0) | 89.8% (2.1) |
| Points, 25th percentile (550 each) | 76.5% (2.0) | 76.2% (1.9) | 74.0% (1.6) |

Points floors hit slightly *more* often against the opponents with the stingiest history. Nothing here supports a matchup veto on a protected floor, or a matchup confirmation on a NO ceiling.

**Verdict.** Reject. This agrees with the earlier nulls on opponent free-throw allowance (CLA-147), rebound context (CLA-139) and three-point zone allowance (CLA-142).

### 4.4 Row 15: favourite and longshot pricing on Kalshi

**Claim.** Selling 1–10c longshots: takers about break even after fees, makers +1.9% per dollar.

**Mapping.** Selling a longshot is buying the 90–99c side. A taker pays the ask; a maker rests at the bid. Buying the longshot costs one minus the favourite's bid. Fee used: 0.07 × P × (1 − P) per contract, the taker formula quoted in the catalog threads; it is not verified against Kalshi's schedule and RFQ combinations may be charged differently.

10,869 tight single-leg quotes asked at 90c+, Dec 3–26, date-clustered SE:

| Ask band | Legs | Hit | Ask | Bid | Hit − ask | After fee | Hit − bid | Hit − mid | Taker return | Maker return (if filled) | Longshot buyer return |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 90–91c | 2,432 | 90.6% | 90.5 | 88.6 | +0.1 (0.5) | −0.5 | +2.0 (0.5) | +1.0 | −0.5% | +2.2% | −23.6% |
| 92–93c | 2,522 | 91.0% | 92.5 | 90.5 | −1.6 (0.6) | −2.0 | +0.4 (0.6) | −0.6 | −2.2% | +0.5% | −10.7% |
| 94–95c | 2,200 | 93.4% | 94.5 | 92.4 | −1.1 (0.4) | −1.5 | +1.0 (0.4) | 0.0 | −1.5% | +1.1% | −19.4% |
| 96–97c | 1,785 | 96.0% | 96.5 | 94.3 | −0.5 (0.4) | −0.8 | +1.6 (0.4) | +0.5 | −0.8% | +1.7% | −35.5% |
| 98–99c | 1,930 | 97.6% | 98.5 | 96.1 | −0.9 (0.4) | −1.0 | +1.5 (0.4) | +0.3 | −1.1% | +1.5% | −44.1% |
| **All** | **10,869** | **93.4%** | **94.2** | **92.1** | **−0.8 (0.2)** | **−1.2** | **+1.3 (0.2)** | **+0.2 (0.2)** | **−1.3%** | **+1.4%** | **−22.4%** |

| Split | Legs | Hit − ask | Taker return after fee | Maker return |
|---|---|---|---|---|
| NBA | 4,362 | −0.6 (0.4) | −1.1% | +1.3% |
| NCAAB | 5,819 | −1.0 (0.4) | −1.4% | +1.4% |
| NHL | 688 | −0.1 (1.1) | −0.6% | +1.9% |
| Dec 3–16 | 6,704 | −0.9 (0.3) | −1.4% | +1.4% |
| Dec 17–26 | 4,165 | −0.6 (0.4) | −1.0% | +1.4% |

- **The maker half of the claim holds at the displayed bid and not after fills.** A resting bid would have returned +1.4% (+1.9% in NHL) if every bid filled. Fills are not random. CLA-194 replayed resting bids on 5,623 legs first asked at 90c+: 29% filled, saving 1.7c, and the filled legs hit 91.4% against 93.2% for the unfilled (−1.84 points, SE 0.76). The saving and the selection cancel. I did not re-run that replay.
- **The taker half does not hold for us.** Takers lose 1.3% after the fee, stable across the two halves of the month (−1.4%, −1.0%).
- **There is no favourite-longshot premium to harvest at the ask.** The whole gap is the spread: the mid is calibrated in every band within about one point.
- **The longshot side is the expensive one.** Its buyer lost 10% to 44%. A leg whose complement is a 2–10c longshot is never cheap on the other side either.

**In dollars.** $100 of single 90c+ legs bought at the ask returned about $98.70 after fee. The same legs at the bid would have returned $101.40 only if every bid filled; with fill selection the figure is close to $100. A leg at the ask is worth 99.14% of its price (hits divided by the sum of asks), so the product of asks overstates a parlay's fair value by 6.7% at 8 legs (ratio 0.933) and 12.9% at 16 legs (0.871), before RFQ markup. On a $2 ticket that is $0.13 and $0.26. The mean ask is 94.18c and the mean mid 93.14c, so pricing each leg at the mid removes the overstatement.

**Use.** This is a pricing input for multiplier efficiency, not a reason to pick or drop a leg. It restates CLA-103 and CLA-188 (ask −0.83, mid +0.28) on a rebuilt panel with the fee and the maker side added.

### 4.5 Row 4: hindsight bin selection, tested on our own cells

**Claim.** A commenter showed the NFL ensemble's edge came from ranking leakage and from choosing the winning confidence bins after the fact.

**Test.** The same failure mode in our process is promoting a "cell" (series × side × price band) because its back-test hit rate beat its ask. Cells: 8 series × 2 sides × 4 ask bands (80–84, 85–89, 90–94, 95–99c), tight quotes. For each of the 15 test dates from Dec 10 to Dec 26, rank every cell with 100+ earlier legs (17 to 47 cells) by hit − ask on all earlier dates, take the best three and worst three, and score them on the test date.

| Group | Hit − ask before selection | Hit − ask on the next date | Legs |
|---|---|---|---|
| Best three cells | +4.4 | −0.8 (SE 1.9) | 669 |
| Worst three cells | −5.5 | +0.9 (SE 0.8) | 788 |
| All legs | — | −0.8 (SE 0.2) | 14,299 |

Best minus worst was positive on 6 of 12 dates where both groups had legs, with a mean of −2.8.

A stricter variant (best and worst five cells, 200+ earlier legs, 9 to 39 eligible cells) gives the same answer with more legs:

| Group | Hit − ask before selection | Hit − ask on the next date | Legs |
|---|---|---|---|
| Best five cells | +1.9 | −1.8 (SE 0.7) | 1,757 |
| Worst five cells | −3.1 | −0.3 (SE 0.7) | 1,802 |

- A cell that looks 2 to 4 points good is worth nothing extra the next day, and a cell that looks 3 to 5 points bad is not bad the next day. In both variants the "best" cells did worse forward than the "worst" ones.
- The size of the illusion matches arithmetic: the median eligible cell has an SE of 1.6 to 1.9 points on its own history (more for the 100-leg cells of the first variant), so the best few of 17–47 cells sit 2 to 4 points up by chance.
- On the last fold the three worst cells included NBA points YES at 90–94c, which is the core of CLA-096's S3 demotion (section 4.6). The record of "worst three" cells is the reason S3 stays a shadow field.

This agrees with CLA-173 (a cell veto blocks good legs) and CLA-179 (a class list is null).

### 4.6 Rows 11–14 and the open forward checks

**Market baseline by period.** Legs the production model rates 90%+ (tight quotes, asked at 80c+):

| Sport, period | Legs | Hit | Model | Mid | Brier: model | Brier: mid | Brier: min(model, mid) |
|---|---|---|---|---|---|---|---|
| NBA, Dec 3–16 | 1,974 | 92.9% | 93.5 | 93.0 | 0.06603 | 0.06616 | 0.06612 |
| NBA, Dec 17–25 | 1,536 | 93.8% | 93.5 | 93.0 | 0.05797 | 0.05793 | 0.05796 |
| NBA, Dec 26 | 261 | 93.9% | 93.4 | 92.9 | 0.05771 | 0.05799 | 0.05801 |
| NCAAB, Dec 3–16 | 3,217 | 93.0% | 94.7 | 92.9 | 0.06503 | 0.06211 | 0.06256 |
| NCAAB, Dec 17–25 | 1,607 | 92.7% | 95.1 | 93.3 | 0.06725 | 0.06544 | 0.06559 |
| NHL, Dec 3–16 | 524 | 90.5% | 92.4 | 91.2 | 0.08674 | 0.08638 | 0.08636 |
| NHL, Dec 17–25 | 92 | 93.5% | 93.0 | 91.8 | 0.05957 | 0.05935 | 0.05937 |
| NHL, Dec 26 | 94 | 98.9% | 93.1 | 92.3 | 0.01407 | 0.01531 | 0.01537 |

- NCAAB: the model's over-statement grew from 1.7 to 2.4 points while the mid stayed within 0.6. Where the model sits more than 5 points above the mid (1,034 legs) it claims 95.5% and hits 86.5%; the mid says 87.3%.
- NBA and NHL: model and mid are level (differences of 0.0003 Brier or less, apart from one NHL date where 93 of 94 legs hit).
- Four independent negative results in the table (rows 11–14) and two more in the catalog say models do not beat the price. Our own legs say the same, forward.

**S3, the NBA points-and-assists YES floor asked at 0.90–0.96** (CLA-096's shadow demotion, fixed in its section 7 with a 600-leg forward requirement):

| Window | Legs | Games | Hit | Ask | Hit − ask (SE by date / by game) |
|---|---|---|---|---|---|
| Dec 3–25, this panel | 403 | 109 | 89.1% | 92.2 | −3.1 (1.1 / 1.8) |
| Thirds: to Dec 10, Dec 11–18, Dec 19–25 | 108 / 174 / 121 | | | | −3.3 / −2.5 / −3.8 |
| Dec 26 | 28 | 8 | 92.9% | 92.4 | +0.4 (— / 4.3) |
| Contrast: rebounds and threes YES, Dec 3–25 | 592 | 109 | 92.6% | 91.9 | +0.7 (0.9 / 1.1) |
| Contrast: points and assists NO, Dec 3–25 | 993 | 109 | 91.1% | 92.4 | −1.3 (0.7 / 0.9) |

On this rebuilt panel the cell is −3.1 rather than CLA-096's −4.0 (403 legs against 336), z −1.7 by game. Dec 26 adds 28 legs and is uninformative. CLA-096's rule counts only legs dated Dec 27 or later, so the forward count stands at 0 of 600. Given section 4.5, it stays a shadow field. The panel has no `*PROT` flag, so the split by protection is still owed.

## 5. What this means for each priority

| Priority | What the table offered | Result | Action |
|---|---|---|---|
| Protected star floors (`*PROT` YES) | Positional matchup, rest, Cup scrub, rolling windows | All null. Floors hit no less often in tough positional matchups (88.6% against 85.8%) | No veto. Qualify a floor on `min(model, mid)`. `*PROT` stays on every YES player prop |
| Right-tail breakouts (NO ceilings) | Positional matchup as a confirmation, crew whistle | Slope +0.43 points per 10% of index (SE 1.00) on 1,461 ceilings | No confirmation term. If the safer rung is at its exposure cap, switch to a different player |
| Tail-total and alt-spread boosters | NBA crew chief, NFL overtime, MLB umpire and bullpen | Crew chief null on four seasons; overtime unchanged; umpire about 1.8 points between thirds, not significant; bullpen null | No selector. Review the live NBA crew-pace veto and NHL crew veto (section 4.1; CLA-148) |
| Dabble 16-leg accuracy | NBA props-model recipe (row 9) | Null on player-game outcomes, which are the same outcomes Dabble legs settle on | No change. The selector already ranks on the market anchor (`build_dabble16_v2.py:575`). Slips stay at exactly 16 legs |
| Combo multiplier efficiency | Longshot and fee facts (row 15) | Ask is 0.8 points over true probability at 90c+; 8 legs at asks are worth 93.3% of the product | Use the mid, not the ask, as the fair-value base when judging an RFQ price |
| Pre-bet and post-mortem auditing | Leak and bin-selection lessons (rows 4, 7, 10) | Picked cells regress fully | Add the selection audit (6.2) to any promotion decision |

## 6. Specifications

### 6.1 Feature definitions

All are computed from games dated before the leg's game and written at pre-bet time.

```
mid                 = (best_bid + best_ask) / 2 on the leg side, last pre-game quote, width < 0.05
p_price             = min(cal_p, mid)                       # pricing and floor qualification
p_rank              = mid                                    # ranking (CLA-184)
ask_haircut_pp      = ask − mid                              # measured mean 1.04 at 90c+ (ask 94.18, mid 93.14)
ticket_fair_ratio   = Π over legs (p_price / ask)            # measured 0.9914 per leg at 90c+ when p_price = realized rate

chief_idx           = Σ earlier (total − expected total) over the chief's earlier games / (games + 30)
                      # expected total = closing total when present, else team-season proxy of 4.1
cup_stage           = "group" | "knockout" | null            # ESPN scoreboard competitions[0].notes[].headline
pos_unit_idx(stat)  = (Σ actual / Σ own-mean − 1) × k / (k + 30) for opponent × (G|F|C) × (starter|bench), k ≥ 10
matchup_signed      = +pos_unit_idx for YES legs, −pos_unit_idx for NO legs
s3_cell             = NBA and series in {points, assists} and YES and 0.90 ≤ ask < 0.96 and width < 0.05
```

Thresholds: none of `chief_idx`, `cup_stage`, `pos_unit_idx` or `s3_cell` changes a leg, a probability or a stake. They are logged.

### 6.2 Selection audit (the one new procedure)

Run before any cell, class, flag or threshold is promoted on the strength of a back-test table.

```
for each test date t from the 8th tracked date onward:
    stats  = hit − ask per candidate cell on dates < t, cells with ≥ 100 legs
    top    = the cells the proposal would have promoted on that evidence
    record = hit − ask of legs in `top` on date t, and of all legs on date t
report pooled(top) − pooled(all) with date-clustered SE
PASS only if the difference is ≥ +1.5 points with z ≥ 2 and positive on ≥ 60% of dates
```

Golden values from section 4.5 for a three-cell rule: top −0.8, all −0.8, difference 0.0. For a five-cell rule with a 200-leg minimum: top −1.8.

### 6.3 Prototype (Python, not executed in this runner)

```python
import json
from collections import defaultdict

def p_price(cal_p, bid, ask):
    """Probability for parlay math; None when the quote is 5c wide or more."""
    if ask - bid >= 0.05:
        return None
    mid = (bid + ask) / 2.0
    return min(cal_p, mid) if cal_p is not None else mid

def ticket_fair_ratio(legs):
    """legs: iterable of (p_price, ask). Fair value of the ticket per $1 at the product of asks."""
    r = 1.0
    for p, ask in legs:
        r *= p / ask
    return r

def asof_ratio_index(rows, key, actual, expected, shrink):
    """rows sorted by date; returns {row_id: index} using only earlier rows.
    key(row) -> cell, actual(row) -> stat, expected(row) -> own prior mean."""
    state, out, day, buf = defaultdict(lambda: [0.0, 0.0, 0]), {}, None, []
    def flush():
        for r in buf:
            s = state[key(r)]
            s[0] += actual(r); s[1] += expected(r); s[2] += 1
    for r in rows:
        if r["date"] != day:
            flush(); buf, day = [], r["date"]
        a, e, k = state[key(r)]
        out[r["id"]] = None if k < 10 or e <= 0 else (a / e - 1.0) * k / (k + shrink)
        buf.append(r)
    return out

def selection_audit(legs, cell, min_n=100, top_k=3, burn_in=7):
    """legs: dicts with date, y, ask. Returns pooled hit-ask of picked cells and of all legs, forward."""
    dates = sorted({l["date"] for l in legs})
    top_s = top_n = all_s = all_n = 0.0
    for t in dates[burn_in:]:
        agg = defaultdict(lambda: [0.0, 0])
        for l in legs:
            if l["date"] < t:
                a = agg[cell(l)]; a[0] += l["y"] - l["ask"]; a[1] += 1
        ranked = sorted((s / n, c) for c, (s, n) in agg.items() if n >= min_n)
        picked = {c for _, c in ranked[-top_k:]}
        for l in legs:
            if l["date"] == t:
                r = l["y"] - l["ask"]; all_s += r; all_n += 1
                if cell(l) in picked:
                    top_s += r; top_n += 1
    return {"top": top_s / max(top_n, 1), "all": all_s / max(all_n, 1), "top_n": top_n, "all_n": all_n}

def shadow_row(leg, feats):
    return json.dumps({**leg, **feats, "stake_usd": 0.0, "acted_on": False})
```

### 6.4 Shadow-output schema

One JSON line per candidate leg per pre-bet pass, appended to `research/claude_architect/reports/CLA-200_scripts/shadow/cla200_shadow_YYYY-MM-DD.jsonl` (path is a proposal; nothing writes it today).

| Field | Type | Meaning |
|---|---|---|
| `ts_utc`, `slate_date` | string | Time of the pass; slate date |
| `sport`, `series`, `ticker`, `side`, `game_id`, `player` | string | Leg identity |
| `prot` | bool | `*PROT` leg. Must be true for every YES player prop |
| `leg_class` | string | `prot_floor`, `no_ceiling`, `tail_total`, `alt_spread`, `other` |
| `ask`, `bid`, `mid`, `width` | number | Last pre-game quote |
| `quote_age_s` | number | Seconds since the quote |
| `cal_p`, `p_price`, `p_rank` | number | Model probability; `min(cal_p, mid)`; mid |
| `ask_haircut_pp` | number | `ask − mid` in points |
| `chief_idx`, `chief_prior_games` | number | Section 6.1; null outside NBA or under 20 games |
| `cup_stage` | string or null | Section 6.1 |
| `pos_unit_idx`, `pos_unit_k`, `matchup_signed` | number | Section 6.1; null when k < 10 |
| `s3_cell` | bool | Section 6.1 |
| `live_crew_veto_fired` | bool | Whether the existing booster crew veto fired on this leg |
| `ticket_id`, `ticket_fair_ratio` | string, number | Filled when the leg is on a built ticket |
| `stake_usd` | number | Always 0.0 for the shadow |
| `acted_on` | bool | Always false |
| `result`, `settled_ts_utc` | 0/1, string | Filled by the post-mortem pass |

### 6.5 Promotion and demotion criteria

Fixed now, before any shadow outcome is read. SE is the larger of date-clustered and game-clustered. Wide quotes are excluded.

| Item | Evidence required | Pass | Otherwise |
|---|---|---|---|
| `matchup_signed` as a veto or confirmation | 600 flagged 90c+ legs (bottom or top fifth) on 25+ dates | Flagged minus unflagged hit − mid differs by 1.5+ points, z ≥ 2, same sign in both halves, and a paired Brier gain against the mid with a 95% interval above zero | Drop the field after 1,200 legs without a pass |
| `chief_idx` | No further test. Four seasons already fail | — | Remove from any selector; keep the log only to audit the live veto |
| Live NBA crew-pace veto | 300 vetoed tail-total legs shadow-graded | Vetoed legs hit 2+ points lower than kept legs at the same rung, z ≥ 2 | Recommend the owner disable the veto |
| `cup_stage == "knockout"` | Two more seasons of knockout games (about 20 games) | Starter minutes +1.0 or more with z ≥ 2 pooled, and YES-floor hit − mid not negative | Leave as a label |
| `s3_cell` demotion | CLA-096 §7 rule unchanged: 600 new legs from Dec 27 on 25+ dates, hit − ask ≤ −1.5 with z ≤ −2, both `prot` halves same sign | Demote by pricing at `ask − 0.03` | Remove the flag |
| Any new cell, class or threshold from a back-test | Selection audit of 6.2 | Difference ≥ +1.5 points, z ≥ 2, positive on 60%+ of dates | Not promoted |

A promoted item starts at a $0 shadow for two weeks, then at most $1 per ticket of exposure for two more, and is demoted if its 14-day hit − mid falls below −2 points with z ≤ −2.

## 7. Standing rules

- **Six sports only.** Soccer, tennis and Bitcoin rows are listed for completeness and carry no signal here.
- **Protected Picks and `*PROT`.** Nothing in this report removes protection. Every YES player prop keeps `*PROT`; the schema records it and treats a missing flag on a YES prop as an error.
- **Dabble.** Slips stay at exactly 16 legs. No tested item changes the selector.
- **Exposure caps.** When a safer ceiling rung is at its cap, the replacement is a different player, not a tighter rung on the same player. No tested item gives a reason to prefer one replacement over another beyond `p_rank`.
- **Hit probability first.** Every verdict is on realized hit rate, calibration and Brier. The pricing table in 4.4 is reported because it converts an ask into a true probability, not as an expected-value screen.
- **Stakes.** All shadow items are at $0.

## 8. Limits and items not verified

- **No multi-season closing totals.** The crew-chief test uses a team-season proxy for the expected total. The proxy leaves a residual SD of 17.9 against 17.4 for the posted-total residual, and CLA-096's one-season test against posted totals agrees. A test against closes needs the zstd parquet, which this runner cannot read.
- **Crew chief = first listed official.** Taken from the ESPN order. CLA-096 used the same convention.
- **Cup coverage.** 33 of 57 flagged Cup games have player rows; the player-game file holds 272 games. The blowout comparison rests on 11 group games.
- **Positional index.** One season, 31 dates, ESPN's three coarse positions. A finer position split was not tested. Shrink constants were not tuned, so a tuned version could look better in sample; section 4.5 says how much that would be worth.
- **Maker returns** assume a fill at the displayed bid with no adverse selection. They are an upper bound.
- **Fee formula** is taken from the catalog threads, without contract rounding. Not checked against Kalshi's schedule, and not known to apply to RFQ combinations.
- **Panels.** Real-leg tests cover NBA, NCAAB and NHL for Dec 3–26. There are almost no priced settled 90c+ legs for NFL, NCAAF or MLB (228, 30 and 0 in CLA-103), so those sports rest on the prior research-table results cited in section 3.
- **"Model 90%+" here requires an ask of 80c+**, because the panel starts at 80c. CLA-103's set included lower asks and showed a larger NCAAB gap (83% hit against 95% claimed).
- **Dec 26 is one date.** It is shown, not interpreted.
- **Prior results** in section 3 are quoted from the named reports and were not re-run. Three of them (CLA-194, CLA-195, CLA-199) were written by sibling workers during this session; I read their summaries, not their programs.
- **Live code** line numbers were read at 02:29 PT on Dec 27 (`tail_total_boosters.py` 1,281 lines). Other agents edit these files.
- **The promotion criteria in 6.5 were written after seeing section 4.** They are fixed for future data; they are not a pre-registration of the tests already run. The Cup test alone used a bar set earlier, by CLA-096.

## 9. Files and reproduction

| File | Contents |
|---|---|
| `research/claude_architect/reports/CLA-200_scripts/README.md` | The `jq` programs for sections 4.1–4.6 with their golden values |
| `research/claude_architect/reports/CLA-200_scripts/nba_sb_games.jsonl` | 549 NBA scoreboard events, Oct–Dec 2026, with the ESPN note (Cup stage) and season type |
| `research/claude_architect/reports/CLA-200_scripts/nba_dvp.jsonl` | 5,158 NBA player-games with as-of opponent-allowed sums by position × unit (`G`), position (`P`) and team (`A`) |

Inputs reused: `CLA-188_scripts/dv_rows.jsonl`, `CLA-053_scripts/nba_panel_box.jsonl`, `CLA-058_scripts/pg2.jsonl`, `CLA-148_scripts/nba_hist.jsonl`, `CLA-148_scripts/nba_2026.jsonl`, `CLA-096_scripts/out_*.json`.
