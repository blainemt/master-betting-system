# CLA-344 — Leg-selection rules from foul drawing vs opponent foul rate (catalog item NCAAB-01)

Written 2026-12-27 (PT) by Claude Architect worker 7. **Research only.** Nothing here is live. No bets, RFQs, production edits, daemon restarts or commits were made.

**Evidence tags.** [M] measured in this run. [C] carried from an earlier brief (read, not re-run). [P] proposed design choice, not an empirical optimum. [H] hypothesis, untested.

**What ran and what did not.** Every [M] number comes from inline `jq` programs over extracts already on disk; programs, inputs and outputs are in `CLA-344_scripts/`. Python is refused in this runner, so nothing was computed in Python. The stage programs (`s1_legrules.jq`, `s2_ticketlint.jq`) are the executed prototype; no Python port was written (§7.4). A packaging subagent of this run saved the programs, re-ran eight passes with identical results and listed ten defects; those that touch a number are in §10. No file under `data/cbb/summaries` was opened in this run, because that folder already holds Dec 27 games; the newest outcome used is from December 23 for NCAAB and December 25 for NBA.

---

## 1. What to do

**The foul matchup predicts whistles and free throws, and the market already prices all of it. It should not gate, veto, boost or re-price any leg. One lead survives as a shadow ordering rule for NCAAB NO Over tail totals, and it does not carry to the NBA. NCAAB legs stay off live tickets, so nothing in this brief changes a live ticket today.**

The topic's claim is "team offensive free-throw rate × opponent defensive free-throw rate, plus opponent fouls per 100 possessions". Tested on 1,730 lined D1 games (Nov 9 to Dec 23), 11,571 tracked Kalshi NCAAB legs and 8,175 player-games:

- The feature is real: one SD of expected whistle adds 2.4 free-throw attempts and 1.6 fouls to a game (z = 4.0 and 4.1) [M]. It explains 11% of a team's realised foul-drawing rate; the other 89% is game noise [M].
- The close absorbs it: total minus close moves −0.5 points per SD (z = −1.1) [M].
- On real Kalshi legs no group beats its mid by two standard errors: NO Over at 90c+ hits 92.9% against a 93.1% mid and a 94.4% ask (942 legs, 466 games), and the foul slope against the mid is z = −0.2 [M].

### 1.1 Rules

| # | Rule | Threshold | Evidence | Status |
|---|---|---|---|---|
| R0 | **NCAAB legs stay off live Kalshi tickets.** Every rule below is shadow-only | lint `NCAAB_LIVE_EXCLUDED` = BLOCK on a live ticket | Standing order. Today's pool holds 0 NCAAB tickers [M] | In force |
| R1 | **Book every leg at its mid.** The foul class never changes a booked probability | `p_book = mid` | NO Over 90c+: 92.9% hit, 93.1% mid. YES Over 90c+: 92.2% hit, 92.8% mid. Spread 90c+: 95.4% hit, 95.1% mid [M]; mid rule from CLA-184 and CLA-274 [C] | [M] confirms |
| R2 | **No foul-matchup gate, veto or boost on any leg** | none | Totals mean z = −1.1; real legs \|z\| ≤ 1.8 in nine groups; player floors +1.2 points; right tail null [M] | [M] |
| R3 | **NO Over tail ordering (shadow tie-break).** Among NO Over tail legs that already pass price and distance, take high-whistle games first and low-whistle games last | high: `w ≥ 0.038` (upper third of earlier games); low: `w < −0.009` | Walk-forward, 5 folds, 31 dates: close + 20 hit 91.4% flagged (463 games) against 87.4% (820), z = 2.4 (2.7 after dropping 24 games touched by a source defect, §10); same sign in 15 of 15 fold-by-distance cells. Real legs: +0.8 ± 2.2 against the mid flagged, −1.5 ± 2.5 low class [M] | Shadow lead; under the 3.0 bar |
| R4 | **Distance floors for NCAAB total tails.** Never move to a closer rung to reach a preferred game or because the deeper rung is capped; switch game | NO Over: close + 25 for a 92%+ class, close + 20 for 87–91%. YES Over: close − 25 for 94%, close − 20 for 89% | Class rates on 1,730 games against the DraftKings close [M] | [M]; class rate is a gate, not a price |
| R5 | **YES Over tails in high-whistle games: log-only caution** | `w ≥ 0.038` | Close − 20: 87.3% flagged against 89.3% (z = −1.3). Real YES Over 90c+: −1.2 ± 1.8 flagged, +1.1 ± 0.8 low class [M] | Log only |
| R6 | **Winning-side tie-breaks, never a probability change.** For a heavy favourite's moneyline YES, prefer good free-throw teams; the foul-drawing gap is the second tie-break | favourite win probability ≥ 0.85; prefer as-of FT% in the upper third of earlier games (71.6% on November cuts), last in the lower third (under 70.3%); gap ≥ +0.015. Recompute the cuts each morning: on the November cuts half of December games are "high" | Box: 97.0% won against 94.6% priced at FT% ≥ 71.6 (267 games), 89.6% against 93.3% under 70.3 (115); slope z = 2.0. Real ML 85c+: 98.3% against a 94.3% mid (59 legs), z = 1.7. Gap: box z = 1.5, real ML 1.3, real spread 90c+ 1.8 [M] | Tie-break only |
| R7 | **Independence.** One total-tail leg per game per ticket. No NO Over tail with a points floor from the same game. A YES Over tail plus a points floor from the same game is one exposure | same `game_id` | Team floor and NO Over + 20: φ = −0.14, joint 75.9% against 77.3% if independent. Team floor and YES Over − 20: φ = +0.50. Both teams' floors: φ = +0.12 [M]. Different games multiply (CLA-087) [C] | [M] |
| R8 | **Exposure caps for shadow tickets** | total-tail legs per ticket: 1 on 100x, 2 on 250x, 3 on 500x and 1000x. One game on at most 25% of a wave's dollars ($15 of a $60 wave) | 0.914³ = 76.4% at the flagged class rate, 0.874³ = 66.8% unflagged; a 93c leg buys a 1.075x multiplier | [P] arithmetic on [M] rates |
| R9 | **Player floors: tags only.** No foul veto, no foul boost | tags `OPP_FOUL_HI` (opponent foul rate ≥ league + 0.010), `FOUL_TROUBLE_WATCH` (player 3.3+ fouls per 40 and opponent drawing rate ≥ league + 0.016) | Opponent foul rate: floor at half the mean 82.7% against 81.5% (z = 2.5 with the team-total control). Foul trouble: 4+ foul games rise 13.6% → 19.8% (z = 4.2) but minutes do not fall and the points effect vanishes with the control (z = −0.1) [M] | Log only |
| R10 | **Dabble: no NCAAB legs chosen on a foul class.** Slips stay at exactly 16 legs | none | 0 of 704 graded Dabble legs are NCAAB [M]. A floor at 40% of the mean hits 87.5%; 0.875¹⁶ = 11.8% [M] | [M] box only |
| R11 | **Do not port R3 to NBA tail totals** | none | NBA twin, 266 games: close + 20 hit 84.3% in the high-whistle third against 88.6% and 88.8% (z = −1.0, opposite sign) [M] | [M] |
| R12 | **Post-mortem tags** | `OT`; `FT_SHOCK_HI` = 58+ game free-throw attempts; `FT_SHOCK_LO` = 25 or fewer | 41% of NO Over + 20 misses had overtime or 58+ attempts (11% of hits). 22.5% of YES Over − 20 misses had 25 or fewer (9.1% of hits) [M] | Audit label |

### 1.2 Findings that matter

1. **The matchup is additive and mostly noise.** Expected fouls drawn per possession (team drawing rate plus opponent foul rate minus the league rate) correlates 0.33 with the realised rate; the team part alone gives 0.24 and the opponent part 0.22; the product term adds nothing (0.09) [M]. This matches CLA-069's verdict on the same season [C].
2. **High-whistle games land closer to the close, and the gain is all on the upper tail.** The SD of total minus close is 15.7 points in the high third against 17.5 in the low third; the absolute miss falls 0.46 points per SD (z = −2.3) [M]. NO Over hits more often (R3); YES Over does not.
3. **The NO Over lead is modest and unproven at a price.** Flagged real NO Over legs at 90c+ hit 94.1% against a 93.2% mid and a 94.5% ask (355 legs, 172 games): still under the ask [M]. As a class forecast the flag moved Brier from 0.0992 to 0.0990 at close + 20 (z = −1.3) [M].
4. **The lead does not appear in the NBA.** With per-game team foul rates, 266 NBA games show the opposite sign [M]. The tracked Kalshi table holds no NBA total legs (0 rows; NBA rows are player props), so there is no real-leg NBA test [M].
5. **A foul-prone opponent does not make a floor safe or a breakout likely.** It adds 0.5 free-throw attempts to a regular (z = 4.0), 1.2 points of hit rate to a half-mean floor, and nothing to the right tail: scoring 1.5× the mean happens 14.4%, 15.0%, 15.3% across opponent thirds (z = 0.9) [M].
6. **Free throws are not overs.** Realised free-throw attempts correlate 0.35 with total minus close, about 0.45 points per attempt, yet the pre-game expectation carries none of it past the close [M].
7. **Favourite free-throw accuracy is the best tie-break found, at z ≈ 2.** It is one of about 70 contrasts in this run; treat it as a tie-break until it passes a forward test.

### 1.3 What the data does not support

- A multiplicative "offence × defence" index. Additive and product forms are indistinguishable (CLA-069) [C]; the product term correlates 0.09 with the outcome here [M].
- A totals lean. Mean total minus close by whistle third: +1.2, +0.6, −0.9 (z = −1.1) [M].
- A veto on close-spread games for NO Over tails. Overtime happens in 8.3% of games with a spread under 5 and 0.8% at 17+, yet the share finishing 20+ over the close is 12.8% against 11.3% (z ≈ 0.7) [M].
- A foul-trouble veto on star floors. The event is real; the floor does not move once the market-implied team total is in the comparison [M]. CLA-331 reached the same verdict on its NCAAB twin [C].
- Any use of the class rate as a booked probability. Flagged real legs sit +0.8 ± 2.2 against the mid, not the +4 the box table suggests [M].

---

## 2. Scope, data and method

**Scope.** Catalog row NCAAB-01. Leg families: NCAAB tail totals (YES Over and NO Over), moneyline and alt-spread winning-side legs, team and player points floors, right-tail points. NBA is used once as a twin to see whether the one lead carries to a live-eligible sport. NFL, NHL, NCAAF and MLB have no foul-rate matchup of this kind; nothing here applies to them. No soccer, tennis or UFC.

**Live status.** NCAAB legs are excluded from live Kalshi tickets by standing order and both placer tools exclude them by default. `data/prewarm_pool/latest_pool.json` holds 0 NCAAB tickers [M]. Whether Kalshi lists NCAAB Protected player props was not checked (no market read from this runner); the tracked NCAAB table holds moneyline, spread and total legs only (383, 5,376 and 6,160 rows) [M]. If Blaine ever re-enables NCAAB, every Kalshi parlay still keeps Protected Picks on and every YES player prop must be a `*PROT` market.

**Inputs (all extracts from earlier briefs; no database, no raw summary file).**

| File | Content | Used for |
|---|---|---|
| `CLA-069_scripts/game_feats_2027.jsonl` | 2,746 NCAAB games with strictly as-of team rates and realised box sums | features, outcomes |
| `CLA-061_scripts/feat.jsonl` | 2,233 lined games: DraftKings close, favourite win probability, as-of FT% | market fields |
| `CLA-069_scripts/pbp_game_2027.jsonl` | per-game player lines (minutes, points, free-throw attempts, fouls) | player table |
| `CLA-090_scripts/legs_fl.jsonl` | 11,919 tracked Kalshi NCAAB legs with last pre-tip mid and ask, graded | real-leg tests |
| `CLA-164_scripts/game_ptype_feats.jsonl` | team names by game id | leg-to-team join |
| `CLA-067_scripts/pg.jsonl`, `CLA-078_scripts/nba_2027_ou.jsonl` | 344 NBA games: player box lines, closing totals | NBA twin |

**Derived tables (this run).** `g344.jsonl` (1,730 lined D1-vs-D1 games, both teams with 3+ earlier games, Nov 9 to Dec 23, 43 dates); `pl344.jsonl` (8,175 player-games of regulars: 5+ earlier games, 24+ mean minutes, 8+ mean points; 1,346 players, 40 dates); `kl344.jsonl` (real legs joined to features); `nba344.jsonl`; `team_state_asof_2026-12-23.jsonl` (376 teams).

**Method.** Features use only games on earlier dates. Splits are chronological: November against December for descriptive tables, and five expanding walk-forward folds for the one rule tested as a flag (§4.3). Standard errors and z-scores are clustered by date (score statistic `ΣS_d / sqrt(ΣS_d²)` with `S_d` the date sum). Real legs are compared with the last pre-tip Kalshi mid after a quote filter (ask minus mid under 2.5c, mid between 1c and 99c): 11,571 legs on 19 dates, Dec 3 to Dec 23. Box-score leg classes are measured against the DraftKings close, not a Kalshi price.

**Favourite probability.** `p` is CLA-061's close-implied win probability. Over all 1,601 games favourites won 1.8 points less often than it says; at 0.85+ it is calibrated (94.3% won, 94.1% priced) [M]. Compare cells with each other, not with zero.

---

## 3. Feature definitions

All sums run over a team's games on dates strictly before the game. `L` is the league rate over all earlier games.

| Name | Definition |
|---|---|
| `dfr` (drawing rate) | `(Σ opponent fouls + 150·L.pfr) / (Σ own possessions + 150)` |
| `pfr` (foul rate) | `(Σ own fouls + 150·L.pfr) / (Σ opponent possessions + 150)` |
| `ftr_o`, `ftr_d` | `(Σ FTA + 120·L.ftr) / (Σ FGA + 120)` for the offence and for opponents |
| `x_team` (expected fouls drawn per possession) | `dfr(team) + pfr(opponent) − L.pfr` |
| `w` (game whistle) | `x_home + x_away − 2·L.pfr`; SD 0.051 |
| `w_class` | `HI` if `w ≥ c2`, `LO` if `w < c1`, else `MID`; `c1`, `c2` are the lower and upper tercile cuts of `w` over all earlier lined games (−0.009 and 0.038 in November; `c2` ran 0.037 to 0.040 across folds) |
| `gap_fav` | `x_favourite − x_underdog`; SD 0.040 |
| `fav_ftp` | favourite's as-of free-throw percentage, shrunk to the league rate (CLA-061); SD 0.019, tercile cuts 0.7034 and 0.7162 |
| Player `opf`, `odr` | opponent `pfr − L.pfr` and opponent `dfr − L.pfr` |
| Player `fd`, `pf40` | earlier free-throw attempts per point; earlier fouls per 40 minutes |
| `imp_rel` | market-implied team total `(total ± spread)/2` minus the team's earlier scoring mean |

League values as of Dec 23: fouls per possession 0.2495, FTA/FGA 0.3397 [M]. Possessions come from CLA-069's play-by-play reconstruction (r = 0.932 with the box formula) [C].

---

## 4. Results

### 4.1 Fidelity: what the feature predicts [M]

Team-sides, 3,456 rows.

| Predictor → realised | r (all) | r (Nov) | r (Dec) | Slope |
|---|---:|---:|---:|---:|
| `x_team` → fouls drawn per possession | 0.326 | 0.265 | 0.381 | 0.61 |
| team `dfr` alone | 0.237 | 0.202 | 0.275 | |
| opponent `pfr` alone | 0.224 | 0.173 | 0.276 | |
| product of the two parts | 0.091 | 0.067 | 0.119 | |
| FT-rate form → FTA/FGA | 0.325 | 0.274 | 0.370 | 0.63 |
| `x_team` → free-throw attempts | 0.269 | 0.207 | 0.323 | 66 per unit |

One SD of `x_team` (0.033) is 2.2 attempts on a team mean of 20.4 (SD 8.2). The slope under 1 says the shrunk rates still overstate differences by about 40%.

### 4.2 Totals and tails by whistle class [M]

Cuts fixed on November games (−0.009, +0.038) and applied to both months. Tail rates are in percent.

| Class | Games | FTA | Fouls | Total − close | SD | NO Over +15 | +20 | +25 | YES Over −15 | −20 | −25 | OT |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| LO | 544 | 38.3 | 33.9 | +1.19 | 17.5 | 77.9 | 85.7 | 91.4 | 83.3 | 90.3 | 93.9 | 5.9 |
| MID | 576 | 40.6 | 35.3 | +0.56 | 17.3 | 82.6 | 88.9 | 93.8 | 81.8 | 88.5 | 93.8 | 5.7 |
| HI | 610 | 43.3 | 37.3 | −0.86 | 15.7 | 85.7 | 90.8 | 94.4 | 80.7 | 88.9 | 94.3 | 5.2 |

By month, NO Over + 20: November 83.5 / 88.0 / 89.5 (266, 267, 267 games); December 87.8 / 89.6 / 91.8 (278, 309, 343).

Continuous tests per SD of `w`, date-clustered:

| Outcome | Slope | z | z within spread × total bins |
|---|---:|---:|---:|
| Free-throw attempts | +2.39 | 4.0 | |
| Fouls | +1.62 | 4.1 | |
| Total − close | −0.48 | −1.1 | |
| Absolute miss | −0.46 | −2.3 | |
| Closing total | −0.29 | −1.5 | |
| NO Over +15 hit | +2.2 points | 2.1 | 2.0 |
| NO Over +20 hit | +1.6 points | 2.1 | 2.0 |
| NO Over +25 hit | +0.9 points | 1.5 | 1.3 |
| YES Over −20 hit | −0.1 points | −0.2 | −0.2 |

Which half drives it: the two defences' foul rates give z = 1.8 (+15) and 2.0 (+20); the two offences' drawing rates 1.3 and 1.2; the FT-rate form 1.5 and 1.8. No form beats the plain sum.

### 4.3 Walk-forward flag for NO Over tails [M]

Folds start Nov 23, Dec 1, Dec 8, Dec 15, Dec 22. In each fold the cut is the upper tercile of `w` over all earlier games; the class forecast is the earlier hit rate of the flagged or unflagged class.

| Fold | Cut | Flagged / rest | +15 flagged / rest | +20 flagged / rest | +25 flagged / rest |
|---|---:|---:|---:|---:|---:|
| Nov 23–30 | 0.037 | 124 / 229 | 87.1 / 78.2 | 90.3 / 83.8 | 94.4 / 88.6 |
| Dec 1–7 | 0.038 | 113 / 205 | 87.6 / 84.4 | 92.0 / 91.2 | 94.7 / 94.6 |
| Dec 8–14 | 0.039 | 87 / 152 | 86.2 / 83.6 | 89.7 / 87.5 | 95.4 / 93.4 |
| Dec 15–21 | 0.039 | 106 / 183 | 83.0 / 79.2 | 91.5 / 86.9 | 93.4 / 91.8 |
| Dec 22–23 | 0.040 | 33 / 51 | 93.9 / 82.4 | 97.0 / 90.2 | 100 / 94.1 |
| **Pooled** | | **463 / 820** | **86.6 / 81.2** | **91.4 / 87.4** | **94.8 / 92.1** |
| z (date-clustered, 31 dates) | | | 2.5 | 2.4 | 2.1 |

| Distance | Brier, one class rate | Brier, flag classes | Change (z) | Forecast flagged → actual | Forecast rest → actual |
|---|---:|---:|---:|---:|---:|
| +15 | 0.1406 | 0.1400 | −0.0006 (−1.4) | 84.6 → 86.6 | 79.2 → 81.2 |
| +20 | 0.0992 | 0.0990 | −0.0002 (−1.3) | 89.5 → 91.4 | 87.0 → 87.4 |
| +25 | 0.0647 | 0.0648 | +0.0001 (+1.0) | | |

YES Over − 20 on the same folds: 87.3% flagged against 89.3% (z = −1.3).

Robustness: two Nov 27 games in the source table have empty box scores, which biases four teams' later foul rates low (§10). Without those two games and the 22 later games of those teams (1,259 test games, 458 flagged): +15 hit 86.9% against 81.0% (z = 2.7), +20 91.7% against 87.0% (z = 2.7), +25 95.2% against 91.8% (z = 2.6); YES Over − 20 z = −1.4.

Reading: the sign is stable (15 of 15 cells), the size is 3 to 5 points, the Brier gain is not significant, and December hit rates run about 2 points above the forecast in both classes (the November base is low, as CLA-164 noted [C]).

### 4.4 Real Kalshi NCAAB legs against the mid [M]

19 dates, Dec 3 to Dec 23. "Diff" is hit minus mid in points, ± one date-clustered standard error.

| Group | Class | Legs (games) | Hit | Mid | Ask | Diff |
|---|---|---:|---:|---:|---:|---:|
| NO Over, mid 90c+ | all | 942 (466) | 92.9 | 93.1 | 94.4 | −0.2 ± 0.9 |
| | LO | 276 (134) | 91.7 | 93.2 | 94.5 | −1.5 ± 2.5 |
| | MID | 311 (160) | 92.6 | 93.0 | 94.3 | −0.4 ± 2.0 |
| | HI | 355 (172) | 94.1 | 93.2 | 94.5 | +0.8 ± 2.2 |
| NO Over, mid 80–90c | LO / MID / HI | 295 / 326 / 371 | 84.7 / 86.2 / 88.9 | 85.8 / 85.7 / 85.6 | | −1.1 ± 2.5 / +0.5 ± 2.3 / +3.4 ± 2.3 |
| YES Over, mid 90c+ | all | 1,036 (571) | 92.2 | 92.8 | 94.0 | −0.6 ± 1.0 |
| | LO / MID / HI | 279 / 362 / 395 | 93.9 / 91.4 / 91.6 | 92.8 / 92.7 / 92.8 | | +1.1 ± 0.8 / −1.3 ± 2.0 / −1.2 ± 1.8 |
| YES Over, all prices | LO / MID / HI | 949 / 1,209 / 1,289 | 84.1 / 78.8 / 78.3 | 80.5 / 79.9 / 80.5 | | +3.6 ± 1.8 / −1.0 ± 2.0 / −2.2 ± 1.9 |

Offset slope of the outcome on `w` per SD (z): NO Over 90c+ −0.04 (−0.2); NO Over 80–90c +0.06 (0.6); NO Over all −0.04 (−0.5); YES Over 90c+ −0.11 (−0.9); YES Over all −0.08 (−1.0).

Side legs, by the leg's signed foul-drawing gap (YES on the team: its gap; NO: minus its gap; cuts ±0.015):

| Group | Against / neutral / with the gap | Diff (points) | Slope per SD (z) |
|---|---|---|---:|
| Moneyline YES, 310 legs | 71 / 80 / 159 | −8.9 ± 5.4 / +2.4 ± 2.7 / +2.6 ± 2.0 | 0.21 (1.3) |
| Spread, mid 90c+, 2,105 legs (586 games) | 764 / 574 / 767 | −1.1 ± 0.9 / +1.2 ± 0.9 / +1.0 ± 0.7 | 0.22 (1.8) |
| Spread, all prices, 4,286 legs | 1,558 / 1,205 / 1,523 | −0.9 ± 2.1 / +2.6 ± 1.0 / +1.4 ± 1.3 | 0.10 (1.1) |
| Moneyline YES 85c+ by team FT% (under 70.3 / middle / 71.6+) | 43 / 23 / 59 | −4.6 ± 5.1 / +2.8 ± 4.0 / +4.0 ± 1.7 | 0.62 (1.7) |

Every sign agrees with the box tables; none reaches two standard errors on its own. Two caveats on the join. First, 1,079 of 5,717 spread and moneyline legs could not be matched to a side by team name, so the side tests cover 81% of those legs. Second, 400 legs are quoted exactly 2.5c wide and floating-point noise passes 132 of them; moving the width cut to 2.49c or 2.51c gives 886 or 979 NO Over 90c+ legs, a high-whistle cell of +0.6 or +0.8 and a slope z of −0.3 or −0.2, and the spread 90c+ z stays at 1.75 to 1.80. The real-leg games are a subset of the December box games, so these are not independent confirmations.

### 4.5 Winning side on box scores [M]

1,601 games with a market probability. "Diff" = favourite won minus `p`.

| Split | Low | Middle | High | Slope per SD (z) |
|---|---|---|---|---:|
| Foul-drawing gap, all games (506 / 572 / 523) | −3.4 ± 1.5 | −1.6 ± 1.9 | −0.5 ± 1.4 | 0.08 (1.5) |
| same, November / December | −2.6, −4.2 | −3.4, −0.1 | −2.2, +1.0 | 0.08 (1.0) / 0.07 (1.1) |
| Foul-drawing gap, `p ≥ 0.85` (99 / 174 / 234) | −0.9 ± 2.8 | −0.2 ± 1.7 | +1.0 ± 1.3 | 0.19 (0.9) |
| Favourite FT%, `p ≥ 0.85` (115 / 125 / 267) | 89.6 won, 93.3 priced: −3.7 ± 2.9 | −0.7 ± 1.9 | 97.0 won, 94.6 priced: +2.4 ± 0.9 | 0.35 (2.0) |
| same, December only (64 / 49 / 172) | −5.3 ± 4.3 | +0.6 ± 3.5 | +2.8 ± 1.1 | 0.40 (1.8) |
| Favourite FT%, all games | −3.7 ± 1.9 | +1.6 ± 1.6 | −2.7 ± 1.5 | 0.00 (0.1) |

Favourites cover the closing spread 44.3%, 47.9%, 51.2% across gap thirds (about z = 2.2, not date-clustered). An alt line 10 points inside the spread covers 76.9%, 79.4%, 82.2%.

Free-throw accuracy matters only for heavy favourites, which fits the mechanism (a leading team is fouled late), but the FT% thirds are 1.3 points wide after shrinkage and good shooting travels with team quality. It is a tie-break.

### 4.6 Player floors and right tail (box scores only) [M]

8,175 player-games of regulars. Floors are synthetic rungs at 40%, 50% and 60% of the player's earlier scoring mean; no price exists for these legs.

| Opponent foul rate third | n | FTA vs own mean | Floor 40% | Floor 50% | Floor 60% | 1.5× mean | 2× mean |
|---|---:|---:|---:|---:|---:|---:|---:|
| Low | 2,722 | −0.44 | 87.5 | 81.5 | 74.7 | 14.4 | 4.0 |
| Middle | 2,727 | −0.11 | 86.3 | 81.2 | 74.6 | 15.0 | 3.7 |
| High | 2,726 | +0.07 | 88.3 | 82.7 | 76.5 | 15.3 | 3.4 |
| z of the slope | | 4.0 | 2.5 (2.2 with `imp_rel`) | 2.7 (2.5) | | 0.9 | −1.5 |

- By half of the sample the 50% floor moves 83.0 → 82.9 (first half) and 80.2 → 82.6 (second half): the effect is not stable.
- Free-throw-dependent players (0.31+ attempts per point, 2,732 rows): 50% floor 81.0 / 81.7 / 83.4; 2× mean 4.2 / 4.1 / 2.3 (z = −2.0, the wrong sign for a breakout rule).

| Opponent drawing rate third | n | 4+ fouls | Minutes vs mean | Points vs mean | Floor 50% | `imp_rel` |
|---|---:|---:|---:|---:|---:|---:|
| Low | 2,722 | 13.6 | +0.6 | −0.33 | 82.7 | −2.3 |
| Middle | 2,726 | 17.8 | +0.7 | −0.52 | 81.8 | −3.6 |
| High | 2,727 | 19.8 | +1.0 | −0.75 | 80.9 | −5.9 |
| z of the slope | | 4.2 | 1.8 | −2.4 raw, −0.1 with `imp_rel` | −2.3 raw, −0.8 with `imp_rel` | |

Teams that draw fouls are also teams the market expects to hold the opponent down. With that in the comparison nothing is left. Among foul-prone players (3.3+ per 40) the 40% floor reads 88.1 / 88.5 / 84.7 across drawing thirds (−3.4 ± 1.6), with the same confound; it is logged as `FOUL_TROUBLE_WATCH`, not acted on.

### 4.7 Realised shocks, overtime and same-game dependence [M]

- Game free-throw attempts: mean 40.8, SD 13.0, 10th percentile 25, 90th percentile 58. Overtime: 5.6% of games.
- Realised attempts against total minus close: r = 0.35 (0.30 in regulation), 0.45 points per attempt; fouls r = 0.30.
- NO Over + 20 misses (198 games): 23.2% went to overtime (3.3% of hits), 29.3% had 58+ attempts (7.8% of hits), 41.4% had either.
- YES Over − 20 misses (187 games): 22.5% had 25 or fewer attempts (9.1% of hits). Two of those misses are the empty-box games of §10; without them the share is 40 of 185 (21.6%).

Six games with a negative listed spread fall outside the buckets below (the rows sum to 1,724).

| Closing spread | Games | SD of miss | 15+ over | 20+ over | 15+ under | 20+ under | OT |
|---|---:|---:|---:|---:|---:|---:|---:|
| under 5 | 624 | 17.3 | 19.2 | 12.8 | 17.9 | 10.7 | 8.3 |
| 5 to 10 | 420 | 16.9 | 15.2 | 10.0 | 18.6 | 10.5 | 8.6 |
| 10 to 17 | 280 | 16.6 | 18.9 | 11.1 | 20.0 | 12.5 | 2.1 |
| 17+ | 400 | 16.4 | 17.5 | 11.3 | 16.8 | 10.3 | 0.8 |

Same-game pairs, with team floors set 12 points under the market-implied team total (favourite 87.3%, underdog 88.2%):

| Pair | φ | Joint | If independent |
|---|---:|---:|---:|
| Favourite floor + underdog floor | +0.12 | 78.3% | 77.0% |
| Team floor + YES Over − 20 | +0.50 / +0.47 | 83.1% | 77.9% |
| Team floor + NO Over + 20 | −0.14 / −0.13 | 75.9% | 77.3% |

A points floor and a YES Over tail in one game are nearly the same bet. A points floor and a NO Over tail pull against each other.

### 4.8 NBA twin [M]

Per-game team foul rates (fouls committed and drawn, shrunk with 5 league-average games), both teams with 5+ earlier games: 266 games, Oct 30 to Dec 25, 39 dates. Terciles here are cut on the full sample.

| Third | Games | Fouls | FTA | Total − close | NO Over +15 | +20 | +25 | YES Over −20 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Low | 88 | 40.3 | 45.7 | +0.1 | 79.5 | 88.6 | 92.0 | 90.9 |
| Middle | 89 | 41.6 | 47.4 | +1.5 | 78.7 | 88.8 | 94.4 | 93.3 |
| High | 89 | 44.9 | 52.2 | +0.4 | 76.4 | 84.3 | 93.3 | 88.8 |
| z of the slope | | 3.6 | 2.9 | 0.2 | −1.2 | −1.0 | −0.1 | −0.1 |

The feature works (it predicts fouls); the tail lead does not show. CLA-332 found no totals lean from the free-throw index either (t = 0.44) [C]. NBA NO Over boosters stay under their existing rules (BP-88, CLA-085, CLA-298).

---

## 5. Rules by product

### 5.1 Kalshi protected combos (100x, 250x, 500x, 1000x)

**Live tickets.** No NCAAB leg (R0). Nothing in this brief adds, removes or re-prices a live leg. R11 says not to copy the whistle ordering onto NBA tail totals.

**Shadow NCAAB tickets** (the only place R3 to R8 act):

| Step | Rule |
|---|---|
| Inclusion | A total-tail leg enters on price and distance only: mid at or above the requested floor, quote width under 5c (CLA-125) [C], and the R4 distance for its class |
| Ordering | Among legs that pass, NO Over: `HI` first, `MID`, `LO` last. YES Over: no ordering; log `LOG_CAUTION` in `HI` |
| Rung discipline | If the deeper rung of the preferred game is capped or missing, take the next game. Never step toward the close |
| Winning side | Moneyline or alt-spread YES on the favourite at 85c+: FT% ≥ 71.6 before FT% < 70.3; then positive foul-drawing gap. The order never justifies a lower price class |
| Independence | One total-tail leg per game. No NO Over tail with a team-total or player points floor of that game. YES Over tail plus points floor of one game counts once against R8 |
| Budget | Total-tail legs: 1 on 100x, 2 on 250x, 3 on 500x and 1000x |
| Wave cap | One game on at most 25% of the wave's dollars: $15 of a $60 wave of 24 tickets at $2.50 |
| Booked probability | The mid for every leg. Ticket probability = product of mids, with same-game pairs handled as above |
| Protected Picks | On for every ticket. Any YES player prop must be `*PROT` |

Multiplier arithmetic [P on M rates]: a 93c NO Over leg multiplies a ticket by 1.075. Three unflagged legs at the box class rate of 87.4% keep 66.8% of ticket survival; three flagged at 91.4% keep 76.4%. On real legs at 90c+ the classes hit 94.1% (high) and 91.7 to 92.6% (low and middle), and every class sits under its mean ask of 94.3c to 94.5c.

### 5.2 Dabble 16-leg slips

- Slips are always exactly 16 legs and Blaine places them.
- No graded Dabble NCAAB leg exists (0 of 704; 362 NBA, 302 NHL, 40 NFL) [M], so there is no Dabble evidence for any NCAAB rule.
- On box scores a points floor at 40% of the mean hits 87.5%, 86.3%, 88.3% across opponent foul thirds. Sixteen such legs all hit 11.8% of the time; at the best class 13.7%; a 95% leg gives 44% [M arithmetic]. The foul class cannot lift an NCAAB leg into the range a 16-leg slip needs.
- Recommendation: no NCAAB legs on a slip on the strength of this feature; if NCAAB legs are ever used, log `opp_foul_class` and `foul_trouble_watch` per leg for the post-mortem.

### 5.3 Protected star floors and right-tail breakouts

- Floors: tags only (R9). Tie-break inside an already accepted class may prefer `OPP_FOUL_HI`; it never upgrades a class.
- Right tail: no rule. A foul-prone opponent does not raise the chance of a 1.5× or 2× game [M]. The standing order against player NO ceilings is unaffected.

---

## 6. Worked examples

All from graded slates, with features as of the morning of the game.

**A. High-whistle NO Over, hit with room.** Memphis v Little Rock, Dec 22 (`401918990`). Memphis fouls on 0.300 of opponent possessions and Little Rock on 0.280 (league 0.250); both draw slightly above average (0.258, 0.265). `x_home` 0.288, `x_away` 0.316, `w` = +0.105 → `HI`. Close 164.5, spread 15.5. R3 orders NO Over 184.5 ahead of other games' +20 legs; R4 says +20 is an 87–91% class, so it fits a 90% request only at a 90c+ mid. Booked at the mid. Result 169: hit. The game had 46 attempts and 37 fouls.

**B. High whistle, a flood of free throws, and an under.** UTEP v Kent State, Dec 21 (`401932059`). `w` = +0.109 → `HI`. Close 140.5. The game had 67 attempts and 53 fouls (`FT_SHOCK_HI`) and finished at 126, 14.5 under. NO Over 160.5 hit; YES Over 120.5 hit by 5.5. Free throws are not overs (finding 6).

**C. Why the distance floor matters.** Texas A&M-Corpus Christi v Stephen F. Austin, Dec 21 (`401925093`). `w` = +0.127, the highest of the three slates. Close 144.5, final 159 with 63 attempts. NO Over 159.5 (+15) survived by half a point; NO Over 164.5 (+20) by 5.5. A preferred class does not license the closer rung (R4).

**D. Low whistle.** Ohio State v Mississippi Valley State, Dec 22 (`401916323`): `w` = −0.092 → `LO`; close 152.5, spread 32.5, final 129, so YES Over 132.5 (−20) missed. Clemson v Colgate, Dec 22 (`401918082`): `w` = −0.101 → `LO`; close 138.5, final 133, so YES Over 118.5 hit. Across the sample the `LO` class is the best YES Over class (90.3% at −20); one miss inside a 90% class is not a pattern. The lowest `w` of these slates, California v Northeastern, is not used as an example because Northeastern is one of the four teams whose rates are biased by the empty box score of §10.

**E. Favourite tie-break.** USC v Western Michigan, Dec 22 (`401926775`). USC win probability 0.977, as-of FT% 73.7 (`TIEBREAK_PREFER`), foul-drawing gap +0.075 (`FAV_TIEBREAK`). USC won by 20 and did not cover 22.5. A 97c moneyline leg multiplies by 1.03; the tie-break orders it ahead of an equal-priced favourite shooting under 70.3%.

**F. Ticket lint.** (1) A live 250x ticket holding any NCAAB leg → `NCAAB_LIVE_EXCLUDED`, BLOCK. (2) A shadow 250x ticket with NO Over 184.5 in Memphis v Little Rock and a Memphis points floor → `NO_OVER_WITH_POINTS_FLOOR`, WARN (joint 75.9% against 77.3%). (3) A shadow 100x ticket with two total-tail legs → `TAIL_BUDGET`, WARN. (4) A shadow ticket with NO Over 159.5 in example C → `TAIL_DISTANCE_SHORT` is not raised at exactly +15; at 158.5 it is.

**Replay of the last three slates.** Dec 21 to 23, 132 games (inside walk-forward folds 4 and 5, so not new evidence): NO Over +15 / +20 / +25 hit 45, 48, 50 of 50 `HI` games; 39, 42, 43 of 45 `MID`; 28, 31, 32 of 37 `LO`. Favourites at 0.85+ with `TIEBREAK_PREFER` won 34 of 34; `TIEBREAK_LAST` 8 of 8; neutral 5 of 7 [M].

---

## 7. Prototype

### 7.1 Stages

| Stage | Input | Output | Ran |
|---|---|---|---|
| T. Team state | game table with box sums | `team_state_asof_<date>.jsonl`: `team_id`, `team`, `g`, `ftr_o`, `ftr_d`, `pfr`, `dfr`, league rates | yes (376 teams, as of Dec 23) |
| S1. Leg rules | slate games with close, spread, favourite probability, both teams' state | `shadow_cla344_legrules_*.jsonl` | yes, on Dec 21–23 as a replay |
| S2. Ticket lint | S1 rows plus tickets | `cla344.ticketlint.v1` rows and one wave row | yes, on 10 fixture tickets: 3 BLOCK, 4 WARN, 3 PASS; every code fired at least once |

### 7.2 Pseudocode

```python
def team_state(games_before_date, L):             # L: league rates over the same games
    for team in teams:
        s = sums(team, games_before_date)         # fouls, opp fouls, FTA, FGA, possessions
        yield team, dict(
            g=s.g,
            dfr=(s.opp_fouls + 150 * L.pfr) / (s.own_poss + 150),
            pfr=(s.fouls     + 150 * L.pfr) / (s.opp_poss + 150),
            ftr_o=(s.fta     + 120 * L.ftr) / (s.fga      + 120),
            ftr_d=(s.opp_fta + 120 * L.ftr) / (s.opp_fga  + 120))

def leg_rules(game, home, away, L, cuts):         # cuts = (c1, c2) from earlier games only
    if home.g < 3 or away.g < 3:
        return tags_all("NA")
    x_home = home.dfr + away.pfr - L.pfr
    x_away = away.dfr + home.pfr - L.pfr
    w = x_home + x_away - 2 * L.pfr
    w_class = "HI" if w >= cuts.c2 else "LO" if w < cuts.c1 else "MID"
    gap_fav = (x_home - x_away) if game.fav == "h" else (x_away - x_home)
    return dict(
        no_over_tail={"HI": "PREFER", "MID": "NEUTRAL", "LO": "LAST"}[w_class],
        yes_over_tail="LOG_CAUTION" if w_class == "HI" else "NEUTRAL",
        fav_ml=("NA" if game.p_fav is None or game.p_fav < 0.85
                else "TIEBREAK_PREFER" if game.fav_ftp >= 0.7162
                else "TIEBREAK_LAST" if game.fav_ftp < 0.7034 else "NEUTRAL"),
        side=("FAV_TIEBREAK" if gap_fav >= 0.015
              else "DOG_TIEBREAK" if gap_fav <= -0.015 else "NEUTRAL"),
        p_book="mid",                              # never the class rate
        live_eligible=False)                       # NCAAB standing order
```

The replay used the fixed November cuts (−0.0094, 0.0381). A forward writer must recompute `c1` and `c2` from all earlier lined games each morning and store them in the row.

### 7.3 Shadow-output schema

`cla344.legrules.v1`, one row per game:

| Field | Type | Meaning |
|---|---|---|
| `schema`, `sport`, `game_id`, `slate`, `home`, `away` | string | identity |
| `live_eligible`, `live_block` | bool, string | `false`, `NCAAB_EXCLUDED_BY_STANDING_ORDER` |
| `feat.w`, `feat.w_class`, `feat.x_home`, `feat.x_away` | number, enum | whistle and its class |
| `feat.gap_fav`, `feat.fav`, `feat.fav_ftp`, `feat.p_fav`, `feat.sp`, `feat.ou` | | winning-side inputs and market fields |
| `feat.g_home`, `feat.g_away` | int | earlier games per team |
| `tags.no_over_tail` | `PREFER` / `NEUTRAL` / `LAST` | R3 |
| `tags.yes_over_tail` | `LOG_CAUTION` / `NEUTRAL` | R5 |
| `tags.fav_ml` | `TIEBREAK_PREFER` / `NEUTRAL` / `TIEBREAK_LAST` / `NA` | R6 |
| `tags.side` | `FAV_TIEBREAK` / `DOG_TIEBREAK` / `NEUTRAL` | R6 |
| `class_rate_no_over` | `{k15, k20, k25}` | walk-forward class rates, for the audit line only |
| `p_book` | `"mid"` | R1 |
| `replay.*` | | outcome fields, present only in replay files; a forward writer must omit them |

`cla344.ticketlint.v1`, one row per ticket: `ticket_id`, `mode`, `rung`, `stake` (dollars), `verdict` (`BLOCK` over `WARN` over `PASS`), `findings[{code, severity, leg_idx, game_id}]`, `p_book_product`, `n_tail_legs`; plus one wave row with dollars per game.

| Code | Severity | Condition |
|---|---|---|
| `NCAAB_LIVE_EXCLUDED` | BLOCK | live ticket with an NCAAB leg |
| `PROT_REQUIRED` | BLOCK | YES player prop that is not a Protected market |
| `SAME_GAME_TAIL_PAIR` | BLOCK | two total-tail legs of one game |
| `TAIL_DISTANCE_SHORT` | WARN | NCAAB tail closer than 15 points to the close |
| `NO_OVER_WITH_POINTS_FLOOR` | WARN | NO Over tail plus a points floor of the same game |
| `TAIL_BUDGET` | WARN | more tail legs than R8 allows for the rung |
| `GAME_EXPOSURE_CAP` | WARN | one game on more than 25% of the wave's dollars |
| `YES_OVER_WITH_POINTS_FLOOR` | INFO | counted as one exposure |
| `WHISTLE_LO_NO_OVER` | INFO | NO Over tail in a `LO` game |
| `FAV_ML_FT_LAST` | INFO | 85c+ moneyline on a favourite tagged `TIEBREAK_LAST` |

### 7.4 What is and is not executed

Executed: the build programs, every analysis pass, stage T, stage S1 on the Dec 21–23 slates, and stage S2 on ten fixture tickets built from eight real replay games with the outcome fields removed. **No Python port was written**; the pseudocode above and the `.jq` files are the prototype. Nothing reads a database, a market, or a result after Dec 25.

Known gaps before any forward use (details in `fork_findings.md`):

- S1 reads the graded table, so it can only replay. A forward writer needs a pre-game adapter (slate plus team state); `team_state_asof_2026-12-23.jsonl` has no FT% column and includes 11 unnamed non-D1 teams.
- S1 uses the fixed November cuts. A forward writer must use expanding cuts for `w` and for FT%.
- A null `fav_ftp` falls through to `TIEBREAK_LAST` (in jq `null < 0.7034` is true). No row is affected today; add an explicit `NA` branch.
- `GAME_EXPOSURE_CAP` is attached as a WARN to every ticket holding the game, so it changes those tickets' verdicts.
- A player NO leg raises no code in S2. The standing order against player NO ceilings is enforced elsewhere; it was outside this brief's list.
- Team sums must skip games with an empty box score (§10).

---

## 8. Pre-bet audit and post-mortem

**Pre-bet audit line** (per NCAAB shadow leg; one line, no verdict power except R0):

`game_id | leg_type | thr − close | mid | ask | w | w_class | tags | class_rate (audit only) | same-game legs on ticket | wave dollars on game`

**Post-mortem labels** for a missed total-tail leg, in this order:

1. `OT` (overtime played).
2. `FT_SHOCK_HI` (58+ attempts) for a NO Over miss; `FT_SHOCK_LO` (25 or fewer) for a YES Over miss.
3. `WHISTLE_CLASS` at bet time, to grow the R3 forward sample.
4. `DISTANCE` (thr minus close) and whether a deeper rung existed.

Expected shares if nothing changes: 41% of NO Over + 20 misses carry label 1 or 2; 22.5% of YES Over − 20 misses carry `FT_SHOCK_LO` [M]. A month in which these shares double is a reason to re-fit; a single miss is not.

For a missed points floor: `ZERO_FTA_NIGHT`, `FOUL_OUT` (5 fouls), `FOUR_FOULS`, with the pre-game `OPP_FOUL_HI` and `FOUL_TROUBLE_WATCH` tags, so the tags can be scored later.

---

## 9. Promotion criteria and forward test

No rule here is proposed for promotion. R3 and R6 are the only candidates.

**Pre-registered test for R3 (counts as one primary and two secondary looks in the ledger).**

- Flag: `w ≥ c2`, with `c2` the upper tercile of `w` over all earlier lined D1 games, fixed each morning before tip.
- Primary outcome: NO Over at close + 20. Secondary: +15 and +25.
- Statistic: date-clustered score z of the flag (program `b2_walkforward.jq`), on slates from Dec 27 onward only, graded when Blaine opens those results. Team sums must skip empty box scores first (§10).
- Pass: z ≥ 3.0 on forward dates; same sign in at least 70% of weekly folds; flagged real Kalshi legs at 90c+ hit at or above their mean ask; no worse than unflagged legs against the mid.
- Kill: z under 1.0 after 30 forward dates, or flagged real legs more than 2 standard errors under the mid.
- Power: at the measured size, z grows as about `2.4·sqrt(N/31)`, so 3.0 needs about 48 forward dates (mid-February). On real legs alone the flagged-minus-low gap is 2.3 ± 3.3 points; reaching 3.0 there would need about 18 times the current 19 dates, which this season cannot supply. Promotion therefore rests on the box test plus a non-negative real-leg check, and on Blaine lifting the NCAAB exclusion.

**R6 (favourite FT% tie-break).** Forward test on moneyline YES legs at 85c+: offset slope on FT% with z ≥ 3.0 and at least 200 legs. Until then it only orders equal-priced legs.

**Any promotion** follows the standing order: Blaine sees it first, paper test on single contracts, every tested version counted, one untouched holdout, forward t ≥ 3.0.

---

## 10. Limitations and ledger

- **One partial season.** 43 dates of box data, 19 dates of real legs, 31 walk-forward dates.
- **Source defect: two empty box scores.** Games `401929289` (Mississippi State v Penn State) and `401920737` (Northwestern v Northeastern), both Nov 27, have zero attempts and fouls in the CLA-069 table. They still count as games in those four teams' sums, which biases the teams' later foul rates low by roughly 0.015 (the subagent's estimate, not re-run) and `w` by about 0.03 in 22 later games. The fidelity pass drops the two games; the totals and shock passes do not (attempt mean 40.83 against 40.88 without them; r 0.347 against 0.345). The walk-forward result without all 24 games is in §4.3 and is slightly stronger. The features themselves were not rebuilt.
- **Quote-width boundary and side join.** See §4.4; no conclusion changes, and the side tests cover 81% of spread and moneyline legs.
- **FT% thirds drift.** The November cuts put 50% of December games in the top class, so R6 is evidence for a slope (0.35 per SD at 0.85+, z = 2.0), not for the 71.6 threshold.
- **Multiple testing.** About 70 leg-outcome contrasts were run (tail rates at six distances raw and controlled, three feature forms, the walk-forward flag, ten winning-side cells, nine real-leg groups, about fifteen player cells, right-tail cells, seven NBA cells). Three to four nominal z ≥ 2 results are expected by chance. Observed clusters at z ≥ 2: NO Over tails (2.0 to 2.5), favourite FT% at 0.85+ (2.0), opponent foul rate on floors (2.2 to 2.7). None reaches 3.0.
- **Box classes are not prices.** Tail classes are measured against the DraftKings close. On Kalshi mids the same contrast is +0.8 against −1.5 points.
- **Overlap.** Real-leg games are a subset of the December box games; CLA-069 used the same season for its foul-matchup verdict.
- **November base.** Walk-forward class forecasts ran about 2 points under December hit rates in both classes.
- **NBA twin is small and in-sample** (266 games, terciles cut on the full sample, per-game rather than per-possession rates).
- **Player legs have no prices.** NCAAB player rungs are synthetic.
- **Not measured:** referee crews (CLA-333 covers the NBA), conference-play effects, late-clock intentional fouling by score state, any game after Dec 23.
- **Holdout.** No result on or after Dec 27 was read. The summaries folder was not opened. A search of the tracker log for a Dec 27 NCAAB total ticker returned nothing; the pool file was read only to count NCAAB tickers (0).

---

## 11. Files

All under `research/claude_architect/reports/CLA-344_scripts/`.

| File | Content |
|---|---|
| `g344.jsonl` | 1,730 game rows: as-of foul features, market fields, realised box sums |
| `pl344.jsonl` | 8,175 player-game rows: as-of player rates, opponent foul features, implied team total |
| `kl344.jsonl` | tracked Kalshi NCAAB legs joined to features |
| `kal_ncaab_src.jsonl` | the NCAAB rows of the tracked leg table |
| `nba344.jsonl` | NBA twin game table |
| `team_state_asof_2026-12-23.jsonl` | 376 team rows for a forward writer |
| `shadow_cla344_legrules_replay_2026-12-21_23.jsonl` | S1 output, 132 games, with replay outcomes |
| 16 `.jq` files | build, analysis and stage programs (`g_`, `a_`, `b_`, `b2_`, `c_`, `d1_`, `d2_`, `e1_`, `e2_`, `f_`, `t_`, `n1_` to `n3_`, `s1_`, `s2_`). Paste the body inline; `jq -f` is refused in this runner |
| 8 `out_*.json` files | stored outputs of the re-run passes; all matched the first run |
| `fixtures_tickets.json`, `fixtures_tickets_only.json`, `fixtures_expected.jsonl` | lint fixtures and expected rows |
| `README.md`, `fork_findings.md` | run commands, row formats, ten defects with their effect |
| `extra_passes.md` | the right-tail pass (§4.6) and the 24-game robustness pass (§4.3) |
| `kal_nba_total_src.jsonl` | empty: the tracked table has no NBA total legs |
