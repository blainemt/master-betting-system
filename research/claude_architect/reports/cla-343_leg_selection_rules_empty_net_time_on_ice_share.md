# CLA-343 — Leg-Selection Rules: Empty-net time-on-ice share (NHL-10)

Worker 6, December 27, 2026 (4:51–5:20 PM PT). Research and specification only. No bets, no RFQs, no production edits, no database opened. Results for games from December 27 onward were not opened.

Tags: **[V]** measured in this brief, **[P]** taken from an earlier brief (cited), **[POLICY]** a number that is Blaine's to choose.

## 1. Summary

1. **The catalog feature stays log-only.** A skater's empty-net time-on-ice share and a game's expected pulled-goalie seconds are not an inclusion threshold, a veto or a probability shift. CLA-158 and CLA-248 found them unforecastable before the game (correlation 0.11–0.12 with pre-game context) and null on 90%+ legs, including one forward day [P]. Nothing here changes that.
2. **The empty net matters through a different door: the NHL game-line legs our tickets actually hold.** Today's 28 placed Kalshi tickets carry 43 NHL legs; 35 of them are one class, NO on "team wins by over 2.5 goals" [V]. That is the rung an empty-net goal reaches most often.
3. **Empty-net goals make 38% of all three-goal wins.** In 611 games this season, 243 ended with a margin of three or more; 92 of those needed an empty-net goal to get there. When the leader is up exactly two before any empty-net goal, an empty-net goal follows in 79 of 113 games (70%) [V].
4. **The pool's probability for these legs is a normal curve with no empty-net bump.** `prewarm_pool.py` prices NO-spread legs from the moneyline with a normal margin, SD 2.3 goals. It puts three-goal-or-more margins at 28–34% of games; the season shows 39.8% ± 2.0 (and 24.7% with empty-net goals removed) [V].
5. **That formula rates every pre-game NO "over 2.5" leg above the Kalshi mid: 15 of 15 legs today, by 4.6 points on average** [V]. The evidence does not support a blanket gap. On 317 games with a no-vig closing moneyline the formula is 4 points low on three-goal wins (z 3.0): 6 low for favourites, 2 low for underdogs. It is 6 points too generous to NO legs in near-pick'em games and about 2 points conservative for the underdog of a heavy favourite. Settled Kalshi NO-spread legs hit 76.1% against a mean ask of 81.7% (67 legs, −5.6 ± 5.2) [V].
6. **Rule K1: for NHL spread and team-total legs the leg probability is min(pool probability, Kalshi mid).** This is the existing price-anchor rule (CLA-184) applied to a class where the pool model is structurally generous. Under it, none of today's five NO "over 2.5" legs is a 90% leg; four are 85% legs and one (Montreal, a pick'em game) is neither.
7. **One leg carries 48.6% of today's stake.** NO "New York Islanders win by over 2.5" sits on 14 of 28 tickets, $39.30 of $80.88 [V]. A proposed cap (25% of slate stake, 10 tickets per unique leg) would have held it to $20.22 [POLICY].
8. **Independence.** Legs on the same side of one game's margin are one bet (correlation 0.39–0.58). NO-spread legs on both teams of one game are never to share a ticket (joint hit 60.2% against a product of 64.2%). A NO-spread leg and a NO-Over tail total in the same game are close to independent (0.05–0.11) [V].
9. **Nothing is promoted.** A class haircut improved Brier in three of three chronological folds but lost to a constant in two; a flat offset on the pool formula helped on one chronological split and hurt on the other [V]. All rules below ship as shadow flags with pre-registered forward tests (t ≥ 3.0).

## 2. Scope, data and method

Scope: NHL only (the topic is an NHL state). Kalshi protected combos at 100x, 250x, 500x, 1000x and Dabble 16-leg slips. Protected Picks stays on for every Kalshi ticket and `*PROT` stays mandatory for YES player props; no rule here touches that. No soccer, tennis or UFC.

| Source | Rows | Used for |
|---|---|---|
| `CLA-248_scripts/stage1b_box_states.jsonl` → `CLA-343_scripts/g343.jsonl` | 611 games, Sep 29–Dec 26 | final score, empty-net goals by side, pulled-goalie seconds, overtime |
| `CLA-073_scripts/nhl_espn_odds.jsonl` | 163 rows, all matched to a game; 150 carry a favourite price (Nov 27–Dec 26) | pre-game DraftKings favourite price |
| `CLA-057_scripts/dataset_a_dedup.jsonl` → `real057_nhl.jsonl` | 331 settled Kalshi NHL game-line contracts, Oct 13–Dec 22 (32 dates) | real-leg hit rates against the ask |
| `data/real_bets/2026-12-26_*.json`, `2026-12-27_*.json` → `tickets343.jsonl` | 65 receipts (34 + 28 placed, 3 unplaced) | pre-bet leg fields only: ticker, side, ask, bid, title, stake |
| `data/prewarm_pool/pool_20261227T*.json` → `pool27_nhl_spread_pregame.jsonl` | 37 snapshots, 446 pre-game rows, 16 unique NHL spread legs | pool probability against the Kalshi quote |
| `research/live_snipe/prewarm_pool.py` (read only; commit `c3203d137`, 1,290 lines, no uncommitted change) | lines 842–864, 900–904 | the margin formula |
| CLA-158 and CLA-248 reports and result files | | skater-level and Dabble findings [P] |

Method. Python and DuckDB are refused in this runner; every number marked [V] comes from inline `jq` over the files above. Programs and outputs are in `CLA-343_scripts/` (section 12).

Counterfactual. For each game, the score with empty-net goals removed is `(home − home_EN, away − away_EN)`. A leg is **EN-made** if its outcome differs between the real and the counterfactual score. This ignores goals the trailing team scores with its own goalie pulled (six-on-five); those are not in the box extract. All 216 empty-net goals were scored by the eventual winner, so no moneyline outcome is EN-made.

Grading check. My box grades agree with the ledger outcome on 331 of 331 settled contracts. That confirms the ticker reading (`-TEAM3` means "wins by over 2.5", `-9` means "over 8.5") and that the shootout goal counts in Kalshi totals.

Chronology. Structural rates are shown for two date blocks (before and from Nov 15). Fitted quantities (class haircut, formula offset) are fitted on earlier dates and scored on later ones. Standard errors on real legs are clustered by game.

Holdout. December 27 and later results stay sealed. Only pre-game quotes from December 27 are used, for worked examples and for the pre-registered forward test.

## 3. Definitions

- **W_k** for a team: it wins by k or more goals. Kalshi's "T wins by over 2.5 goals" is W3. A NO leg on it is "T does not win by three or more", which is the opponent +2.5.
- **TT_k**: team scores k or more ("over k − 0.5 goals scored"). **O_k**: game total is k or more.
- **Leg class**: `SPR<k>_<side>`, `TT<k>_<side>`, `TOT<k>_<side>`, `GAME_<side>`.
- **EN class**: `EN_MARGIN` (spread legs), `EN_TEAMTOTAL`, `EN_TOTAL`, `EN_NEUTRAL` (moneyline), `SKATER`.
- **EN-made share**: of the games where the YES outcome happened, the share where it would not have happened without empty-net goals. For a NO leg this is the share of its misses that an empty-net goal produced.
- **Beneficiary**: the team a leg needs to do well. NO spread on T → T's opponent. YES team total on T → T. NO team total on T → T's opponent. Moneyline YES on T → T; moneyline NO on T → T's opponent. Totals have none.
- **Margin family**: legs in one game with the same beneficiary.
- **Mid**: (side bid + side ask) / 2 before the game. Prior briefs established the mid as the leg probability (CLA-103, CLA-184, CLA-274) [P].

## 4. Evidence

### 4.1 What is on the tickets [V]

NHL legs on placed tickets, from pre-bet receipt fields:

| Slate | Placed tickets | With NHL legs | NHL leg rows | By class |
|---|---|---|---|---|
| Dec 26 | 34 | 17 | 60 | 21 points NO, 15 spread NO, 6 team-total NO, 3 team-total YES, 6 total NO, 5 total YES, 4 moneyline YES |
| Dec 27 | 28 | 18 | 43 | **35 spread NO, all "over 2.5"**; 8 team-total YES, all "over 1.5" |

December 27 in detail: five unique NO "over 2.5" legs and two unique team-total legs. No ticket holds two legs from one game.

| Leg (NO unless marked) | Tickets | Stake riding | Ask / bid at placement |
|---|---|---|---|
| NYI wins by over 2.5 (OTT at NYI) | 14 | $39.30 | 0.90 / 0.89 |
| MTL wins by over 2.5 (DAL at MTL) | 6 | $14.71 | 0.85 / 0.84 |
| BOS wins by over 2.5 (BOS at NJ) | 5 | $12.29 | 0.89 / 0.87 |
| ANA wins by over 2.5 (COL at ANA) | 5 | $12.31 | 0.87–0.88 / 0.86 |
| CBJ wins by over 2.5 (EDM at CBJ) | 5 | $12.31 | 0.89 / 0.88 |
| YES NJ over 1.5 goals | 4 | $9.79 | 0.90 / 0.89 |
| YES COL over 1.5 goals | 4 | $9.79 | 0.91 / 0.88 |

Slate stake is $80.88 across 28 tickets; $49.18 sits on the 18 tickets with an NHL leg.

### 4.2 Empty-net goals and the margin ladder [V]

611 games. An empty-net goal was scored in 198 (32.4%); 216 goals in all; 18 games had two or more. The losing side's goalie was off for 69 seconds per game on average; in the 302 games where it was off for 60 seconds or more, an empty-net goal came in 150 (49.7%).

Final margin, real and with empty-net goals removed:

| Margin | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 |
|---|---|---|---|---|---|---|---|---|
| Real | – | 258 | 110 | 139 | 66 | 18 | 13 | 7 |
| Without EN goals | 5 | 342 | 113 | 74 | 42 | 15 | 13 | 7 |

A three-goal final is more common than a two-goal final (139 against 110). Without empty-net goals the order is the ordinary one (113, then 74). The five "0" games are wins where the loser scored after the empty-net goal.

What an empty-net goal does to each lead:

| Lead before any EN goal | Games | Stayed | +1 | +2 or more | Share with an EN goal |
|---|---|---|---|---|---|
| 1 (all games) | 342 | 255 | 74 | 13 | 25.4% |
| 1 (regulation only) | 204 | 117 | – | – | 42.6% |
| 2 | 113 | 34 | 76 | 3 | **69.9%** |
| 3 | 74 | 50 | 24 | 0 | 32.4% |
| 4 | 42 | 39 | 3 | 0 | 7.1% |
| 5 or more | 35 | 35 | 0 | 0 | 0% |

The margin ladder by rung:

| YES outcome | Games | Rate | Without EN goals | EN-made | EN-made share | Share, before Nov 15 | Share, from Nov 15 |
|---|---|---|---|---|---|---|---|
| A team wins by 2+ | 353 | 57.8% | 43.2% | 89 | 25.2% | 23.4% | 27.3% |
| A team wins by 3+ | 243 | 39.8% | 24.7% | 92 | **37.9%** | 36.1% | 40.0% |
| A team wins by 4+ | 104 | 17.0% | 12.6% | 27 | 26.0% | 20.7% | 32.6% |
| A team wins by 5+ | 38 | 6.2% | 5.7% | 3 | 7.9% | 5.0% | 11.1% |
| A team wins by 6+ | 20 | 3.3% | 3.3% | 0 | 0% | – | – |

Per team (1,222 team-games) the NO side hits: NO W2 71.1%, NO W3 80.1%, NO W4 91.5%, NO W5 96.9%, NO W6 98.4%. Home teams win by three or more in 21.1% of games, road teams in 18.7%.

Reading: the "over 2.5" rung is the empty-net rung. Its EN-made share is the highest on the ladder in both date blocks, and it sits one goal above the lead (two) that draws an empty-net goal 70% of the time.

### 4.3 Totals and team totals [V]

| YES outcome | Rate | EN-made / hits | Share | NO side hits |
|---|---|---|---|---|
| Over 5.5 | 58.8% | 44 / 359 | 12.3% | 41.2% |
| Over 6.5 | 48.1% | 40 / 294 | 13.6% | 51.9% |
| Over 7.5 | 26.5% | 28 / 162 | 17.3% | 73.5% |
| Over 8.5 | 18.3% | 17 / 112 | 15.2% | 81.7% |
| Over 9.5 | 7.9% | 9 / 48 | 18.8% | **92.1%** |
| Over 10.5 | 5.7% | 5 / 35 | 14.3% | 94.3% |
| Team scores 2+ | 82.2% | 6 / 1,005 | 0.6% | – |
| Team scores 3+ | 61.2% | 30 / 748 | 4.0% | – |
| Team scores 4+ | 39.9% | 65 / 488 | 13.3% | 60.1% |
| Team scores 5+ | 22.6% | 72 / 276 | 26.1% | 77.4% |
| Team scores 6+ | 9.8% | 31 / 120 | 25.8% | 90.2% |

Reading: tail totals lose 12–19% of their misses to an empty-net goal, about half the exposure of the "over 2.5" spread rung. A team's "over 1.5 goals" YES leg is empty-net neutral (0.6%). CLA-158 found NO Over 9.5 hits 91.2% with an empty-net goal in the game and 91.0% without [P]; the 18.8% here is the stricter count of misses that needed the goal.

### 4.4 Can it be forecast, and for whom [V, P]

CLA-158 and CLA-248: tonight's pulled-goalie seconds correlate 0.11–0.12 with as-of context and 0.08 with the moneyline; empty-net goals correlate 0.18 with the moneyline [P]. The moneyline does sort who scores them. 150 games with a pre-game DraftKings favourite price:

| Favourite price | n | Fav wins | Fav W2 | Fav W3 | Fav W4 | Dog W2 | Dog W3 | Dog W4 | Fav EN goal | Dog EN goal | Fav scores 2+ | Dog scores 2+ |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Longer than −140 (pick'em to −139) | 49 | 49.0% | 28.6% | 18.4% | 4.1% | 22.4% | 14.3% | 8.2% | 18.4% | 14.3% | 71.4% | 87.8% |
| −140 to −179 | 45 | 55.6% | 28.9% | 17.8% | 11.1% | 22.2% | 11.1% | 4.4% | 13.3% | 13.3% | 82.2% | 88.9% |
| −180 or shorter | 56 | 78.6% | 58.9% | 41.1% | 21.4% | 7.1% | 3.6% | 1.8% | 28.6% | 7.1% | 94.6% | 67.9% |
| All | 150 | 62.0% | 40.0% | 26.7% | 12.7% | 16.7% | 9.3% | 4.7% | 20.7% | 11.3% | 83.3% | 80.7% |

EN-made: 12 of 40 favourite three-goal wins, 6 of 14 underdog three-goal wins.

Reading, with the sample in mind (14 underdog events): NO "underdog wins by over 2.5" hit 96.4% against a −180-or-shorter favourite (54 of 56), 88.9% in the middle bucket, 85.7% near pick'em. NO "favourite wins by over 2.5" hit 73.3% overall and 58.9% when the favourite was −180 or shorter. Each bucket is one cell of 45–56 games; treat the bucket edges as shadow thresholds, not settled ones. The price is the raw DraftKings favourite price, not de-vigged.

### 4.5 The pool's margin formula against results [V]

`prewarm_pool.py:900-904` (`normal_margin_cover`): P(team wins by more than L) = 1 − Φ((L − μ) / 2.3), with μ = 2.3 · Φ⁻¹(p_win). Line 858 uses it for a NO-spread leg when no exact book line matches (`sharp_source = odds_api_spreads:ml_margin_model`). It is a smooth curve: no step at whole goals and no extra mass at three.

Game level, where the moneyline barely matters (formula at three favourite probabilities, against all 611 games):

| Margin at least | Formula, p_fav 0.50 | 0.60 | 0.70 | Season | Season without EN goals |
|---|---|---|---|---|---|
| 2 | 51.4% | 52.8% | 56.9% | 57.8% | 43.2% |
| 3 | 27.7% | 29.2% | 34.0% | **39.8%** | 24.7% |
| 4 | 12.8% | 14.0% | 18.0% | 17.0% | 12.6% |
| 5 | 5.0% | 5.8% | 8.3% | 6.2% | 5.7% |
| 6 | 1.7% | 2.0% | 3.3% | 3.3% | 3.3% |

At three goals the season rate is above the formula for every favourite probability: z = 3.0 against the most generous column (0.70) and 5.7 against 0.60, the mean in the odds sample. At five and six the formula is fine. The shortfall sits where the empty net adds games.

Team level, 150 games with odds (favourite probability = raw price implied minus 0.022 as an approximate devig; the underdog gets the complement):

| Leg | n | Formula YES | Observed YES | NO: formula | NO: observed | z |
|---|---|---|---|---|---|---|
| Underdog W2 | 150 | 18.5% | 16.7% | 81.5% | 83.3% | −0.6 |
| Underdog W3 | 150 | 9.3% | 9.3% | 90.7% | 90.7% | 0.0 |
| Underdog W4 | 150 | 4.0% | 4.7% | 96.0% | 95.3% | 0.4 |
| Underdog W5 | 150 | 1.5% | 0.0% | 98.5% | 100% | −1.5 |
| Favourite W2 | 150 | 34.9% | 40.0% | 65.1% | 60.0% | 1.3 |
| Favourite W3 | 150 | 20.7% | 26.7% | 79.3% | 73.3% | 1.8 |
| Favourite W4 | 150 | 10.7% | 12.7% | 89.3% | 87.3% | 0.8 |
| Favourite W5 | 150 | 4.7% | 7.3% | 95.3% | 92.7% | 1.5 |

Reading: the missing mass is on the favourite's side, which is where empty-net goals land (20.7% of games against 11.3%). For underdog NO legs, the kind on today's tickets, the formula's average matches 150 games. No single cell reaches z 2.

**Larger sample.** A sibling brief (CLA-339) finished during this run and exposed DraftKings closing moneylines for 317 games (Oct 28–Dec 26) in `CLA-339_scripts/gm339.jsonl`, with both sides, so the no-vig probability is exact. Same test, 317 games. These are closing lines read from ESPN summaries; I did not check their capture time against puck drop.

| Leg | n | Formula YES | Observed YES | NO: formula | NO: observed | z |
|---|---|---|---|---|---|---|
| Underdog W2 | 317 | 19.2% | 18.6% | 80.8% | 81.4% | −0.2 |
| Underdog W3 | 317 | 9.7% | 11.7% | 90.3% | 88.3% | 1.2 |
| Underdog W4 | 317 | 4.2% | 4.1% | 95.8% | 95.9% | −0.1 |
| Favourite W2 | 317 | 34.0% | 39.1% | 66.0% | 60.9% | 2.0 |
| Favourite W3 | 317 | 20.0% | 26.2% | 80.0% | 73.8% | 2.8 |
| Favourite W4 | 317 | 10.2% | 12.0% | 89.8% | 88.0% | 1.0 |
| Either side W3 (634 team rows) | 634 | 14.8% | 18.9% | 85.2% | 81.1% | 3.0 |

By no-vig favourite probability:

| Favourite probability | Games | Underdog W3: observed | formula | NO hits | Favourite W3: observed | formula | Underdog W4 observed | Fav scores 2+ | Dog scores 2+ | 3+ margin: observed | formula |
|---|---|---|---|---|---|---|---|---|---|---|---|
| under 0.55 | 95 | 18.9% | 12.5% | 81.1% (77 of 95) | 17.9% | 15.3% | 7.4% | 81.1% | 84.2% | 36.8% | 27.8% |
| 0.55 to 0.62 | 129 | 11.6% | 9.9% | 88.4% (114 of 129) | 23.3% | 18.8% | 3.9% | 86.8% | 79.1% | 34.9% | 28.7% |
| 0.62 and up | 93 | 4.3% | 6.3% | 95.7% (89 of 93) | 38.7% | 26.5% | 1.1% | 93.5% | 69.9% | 43.0% | 32.8% |
| All | 317 | 11.7% | 9.7% | 88.3% | 26.2% | 20.0% | 4.1% | 87.1% | 77.9% | 37.9% | 29.7% |

Nineteen of the 37 underdog three-goal wins were EN-made.

Reading: on the larger sample the three-goal shortfall is established (z 3.0 pooled). It is not uniform. Real outcomes fall away from pick'em faster than a fixed-SD normal allows: in close games either side can carry a two-goal lead into the last minutes and add an empty-net goal, so NO "over 2.5" hits only 81% for the nominal underdog; against a heavy favourite the underdog rarely leads by two and the leg hits 95.7% (exact 95% interval roughly 89–99%). The pool formula is generous exactly where the leg is weakest.

### 4.6 Pool probability against the Kalshi mid, today [V]

Every pre-game NHL spread leg in the 37 pool snapshots of December 27, last snapshot per leg:

| Rung, source | Unique legs | Mean ask | Mean mid | Mean pool `sharp_p` | Pool minus mid | Legs with pool above ask |
|---|---|---|---|---|---|---|
| NO over 2.5, `ml_margin_model` | 15 | 0.863 | 0.858 | 0.904 | **+0.046** | 15 of 15 |
| NO over 3.5, `ml_margin_model` | 1 | 0.930 | 0.905 | 0.909 | +0.004 | 0 of 1 |

No leg had an exact book line; all 16 came from the formula. `rank_p` sits between the pool figure and the mid on every row.

Reading: the pool sees a 4.6-point edge on every NO "over 2.5" leg it can price. A leg class where the model beats the ask every time is how a class takes over a ticket (35 of 43 NHL legs today). Sections 4.5 and 4.7 do not support an across-the-board edge of that size. On 317 games the formula's underdog NO figure is 2 points high overall and 6 points high in close games; Kalshi's implied three-goal rate on today's five ticket legs (10.5–15.5%) is inside what the season shows for underdogs (11.7% ± 1.8 overall, 4–19% by bucket); and the settled record of the class runs under its asks. Only against a heavy favourite does the season rate (95.7%) clear the pool figure.

### 4.7 Settled Kalshi game-line legs [V]

331 contracts, October 13–December 22. "Ask rows" are the contracts with a recorded ask; SE is clustered by game.

| Class | Legs | Hit | Ask rows | Mean ask | Hit on ask rows | SE | Misses | EN-made misses | Misses with an EN goal in the game |
|---|---|---|---|---|---|---|---|---|---|
| NO over 1.5 (`SPR2_no`) | 62 | 69.4% | 16 | 0.779 | 68.8% | 0.103 | 19 | 6 | 15 |
| NO over 2.5 (`SPR3_no`) | 60 | 76.7% | 44 | 0.818 | 75.0% | 0.066 | 14 | 6 | 9 |
| NO over 3.5 and wider | 7 | 100% | 7 | 0.901 | 100% | – | 0 | 0 | 0 |
| **All NO spread** | 129 | 74.4% | 67 | 0.817 | 76.1% | 0.052 | 33 | 12 | 24 |
| NO Over 7.5 (`TOT8_no`) | 21 | 71.4% | 11 | 0.790 | 63.6% | 0.157 | 6 | 2 | 2 |
| NO Over 8.5 (`TOT9_no`) | 38 | 78.9% | 32 | 0.821 | 78.1% | 0.073 | 8 | 1 | 3 |
| NO Over 9.5 (`TOT10_no`) | 15 | 93.3% | 15 | 0.911 | 93.3% | 0.063 | 1 | 0 | 0 |
| All NO total | 81 | 80.2% | 64 | 0.843 | 79.7% | 0.056 | 16 | 3 | 5 |
| All YES total (over 3.5 to 6.5) | 54 | 87.0% | 53 | 0.844 | 88.7% | 0.051 | 7 | – | – |
| Moneyline YES | 63 | 61.9% | 17 | 0.720 | 64.7% | 0.122 | 24 | 0 | 6 |

NO spread by ask band (67 ask rows): under 0.80, 28 legs, ask 0.751, hit 75.0%; 0.80–0.85, 18 legs, 0.818, 66.7%; 0.85–0.90, 8 legs, 0.864, 75.0%; 0.90 and up, 13 legs, 0.929, 92.3%. By date block: 81 legs before Nov 15 hit 74.1%; 48 legs after hit 75.0%.

Reading: NO-spread legs run 5.6 ± 5.2 points under their asks (z −1.1). Twelve of 33 misses (36%) were EN-made, matching the structural share. Twenty-four of 33 came in games with an empty-net goal. The 0.90+ band is calibrated on 13 legs. Between 0.80 and 0.90, the band today's legs sit in, 26 legs hit 69.2% against a mean ask of 0.832.

### 4.8 Walk-forward tests [V]

Class haircut on NO-spread legs with asks. Haircut = mean(outcome − ask) on earlier dates, applied to later dates:

| Train before | Train n | Haircut | Test n | Test ask | Test hit | Brier, ask | Brier, ask + haircut | Brier, constant |
|---|---|---|---|---|---|---|---|---|
| Nov 15 | 21 | −0.047 | 46 | 0.821 | 76.1% | 0.1840 | 0.1805 | 0.1819 |
| Dec 1 | 33 | −0.047 | 34 | 0.829 | 76.5% | 0.1863 | 0.1824 | 0.1800 |
| Dec 17 | 44 | −0.024 | 23 | 0.814 | 69.6% | 0.2453 | 0.2404 | 0.2217 |

The haircut helps in three of three folds (0.004–0.005 Brier). The folds are nested, so this is one finding, not three. In four disjoint date blocks the mean of outcome minus ask is −4.7 points (21 legs, before Nov 15), −4.7 (12 legs, Nov 15–30), +4.7 (11 legs, Dec 1–16) and −11.8 (23 legs, from Dec 17): three negative, one positive, each on a handful of legs. A constant beats both in two folds: between 75c and 90c the ask does little sorting on this class. Not promoted.

Offset on the pool formula (150 games; train before Dec 12, 228 team rows; test from Dec 12, 72 team rows):

| Rung | Train offset | Test formula | Test observed | Brier, formula | Brier, formula + offset |
|---|---|---|---|---|---|
| W2 | +0.023 | 26.8% | 26.4% | 0.1835 | 0.1842 |
| W3 | +0.043 | 15.1% | 13.9% | 0.1210 | 0.1239 |
| W4 | +0.015 | 7.4% | 8.3% | 0.0750 | 0.0749 |
| W5 | +0.009 | 3.1% | 2.8% | 0.0248 | 0.0249 |

On the 317-game sample (train before Dec 1, 434 team rows; test from Dec 1, 200 team rows) the same offset is +0.035 at W3 and improves test Brier from 0.1509 to 0.1483; at W2 from 0.1823 to 0.1813; W4 and W5 are flat or slightly worse. So a flat offset fails on one split and helps a little on the other. The bucket table in 4.5 says why: the error changes sign with the moneyline. The right repair is a margin table with the empty-net step (section 5.8, S2), not a shift. Not promoted.

### 4.9 Independence [V]

Same-game pairs on 1,222 team-games (611 games; SE of a correlation about 0.04). "T+2.5" is the NO leg on T's opponent winning by over 2.5.

| Pair, same game | Hit A | Hit B | Joint | Product | Correlation | Correlation without EN goals | Double misses | Of those, EN goals behind at least one leg |
|---|---|---|---|---|---|---|---|---|
| T+1.5 and NO Over 7.5 | 71.1% | 73.5% | 54.0% | 52.3% | 0.09 | 0.09 | 115 | 38 |
| T+2.5 and NO Over 8.5 | 80.1% | 81.7% | 66.4% | 65.4% | 0.06 | 0.07 | 56 | 23 |
| T+2.5 and NO Over 9.5 | 80.1% | 92.1% | 74.4% | 73.8% | 0.05 | 0.09 | 26 | 8 |
| T+3.5 and NO Over 9.5 | 91.5% | 92.1% | 85.1% | 84.3% | 0.11 | 0.15 | 18 | 2 |
| T+2.5 and NO opponent over 4.5 goals | 80.1% | 77.4% | 71.8% | 62.0% | **0.58** | 0.51 | 174 | 72 |
| T+3.5 and NO opponent over 4.5 goals | 91.5% | 77.4% | 76.2% | 70.8% | 0.46 | 0.50 | 89 | 21 |
| T+2.5 and YES T over 1.5 goals | 80.1% | 82.2% | 71.8% | 65.9% | **0.39** | 0.35 | 115 | 33 |
| T+2.5 and opponent +2.5 (both sides) | 80.1% | 80.1% | 60.2% | 64.2% | **−0.25** | −0.14 | 0 | 0 |
| T+3.5 and opponent +3.5 (both sides) | 91.5% | 91.5% | 83.0% | 83.7% | −0.09 | −0.07 | 0 | 0 |
| NO Over 9.5 and NO opponent over 4.5 goals | 92.1% | 77.4% | 75.0% | 71.3% | 0.32 | 0.39 | 66 | 9 |
| NO Over 8.5 and YES T over 1.5 goals | 81.7% | 82.2% | 63.9% | 67.2% | −0.22 | −0.20 | 0 | 0 |

Readings:
- A spread NO, the opponent's team-total NO and the same side's team-total YES are one bet told three ways (0.39–0.58). They raise joint hit chance against the product, so stacking is not a pricing error, but it is one game's script counted three times.
- Both sides' NO "over 2.5" legs cannot both miss, yet their joint hit rate (60.2%, the share of games decided by two or fewer) is 4 points under the product. Empty-net goals nearly double that negative link (−0.25 against −0.14 without them): they move games out of the "both hit" zone.
- A NO spread and a NO-Over tail total are close to independent. Empty-net goals are behind at least one leg in 23 of 56 double misses of T+2.5 with NO Over 8.5; in 16 of the 56, both legs would have hit with empty-net goals removed (some of those games had two such goals).
- Cross-game: empty-net events in different games share no mechanism, and CLA-087 measured cross-game leg correlation at zero [P].
- Skaters: an empty-net goal credits up to three skaters of one unit. CLA-335 measured teammates' points NO legs at 0.13 [P].

### 4.10 December 26, the unseen day [V]

The NHL game-line legs on December 26 tickets, graded from box scores. Six rows on December 27 games were skipped as sealed. 33 rows, 20 unique legs:

| Class | Unique | Mean ask | Hit | Misses | EN-made |
|---|---|---|---|---|---|
| NO spread (three at over 1.5, two at over 2.5, one at over 3.5) | 6 | 0.78 | 4 | 2 | 0 |
| NO team total (over 3.5, 4.5, 5.5) | 4 | 0.83 | 3 | 1 | 1 |
| YES team total over 1.5 | 2 | 0.87 | 2 | 0 | – |
| NO total | 4 | 0.78 | 4 | 0 | – |
| YES total | 2 | 0.82 | 2 | 0 | – |
| Moneyline YES | 2 | 0.84 | 1 | 1 | 0 |

Both spread misses were Los Angeles 4, Utah 0: NO "LA over 1.5" at 0.61 and NO "LA over 2.5" at 0.76, two rungs of one team on the slate, and a four-goal margin with no empty-net goal. One of the four misses on the day was EN-made. Twenty legs decide nothing; the day is recorded, not counted as support.

### 4.11 Skater legs and Dabble [P]

From CLA-158 and CLA-248, unchanged here:
- Pulled-goalie states hold 4.5% (empty net) + 3.4% (six-on-five) of skater points and 0.6% + 2.6% of shots.
- Placed Kalshi skater NO legs, Dec 1–22: 1,535 rows, 622 unique. Of 199 missed rows, 44 were flipped by a pulled-goalie point; 9 unique flipped legs reached 36 of 106 tickets through reuse.
- Graded Dabble NHL legs (380 joined: 138 assists, 101 points, 35 goals, 106 shots on goal): "Less" 288 legs hit 71.9% with 2.4% flipped by a pulled-goalie stat; "More" 92 legs hit 66.3% with 3.3% flipped.
- Favourites' skaters' NO points legs ran 4.7 ± 2.1 under the ask pooled, but by date block −9.5, −5.4, +8.5, +2.5. Not a veto.
- No tight-quoted NHL YES player floor at 85c or better exists on Kalshi (1 leg in 15 dates, CLA-335). Kalshi lists no shots-on-goal series (CLA-336).

### 4.12 Ledger of looks in this brief

Nine looks, all counted, none promoted: (1) margin ladder by rung, two blocks; (2) totals and team totals; (3) moneyline buckets, 150 games; (4) formula against results, eight cells, 150 games; (5) pool against mid; (6) settled legs by class; (7) class haircut, three nested folds, and formula offset, four rungs, on two samples; (8) pair table, eleven pairs; (9) formula and buckets again on 317 games. December 26 is a tenth, descriptive look. The pair gaps and the exposure count were measured independently by CLA-339 on the same games and agree (+5.9 and −4.0 points; 14 of 28 tickets, $39.30).

## 5. Rule set `cla343.v1`

All rules are proposals for shadow use. Nothing here goes into a live ticket, a Dabble slip or the pool code until Blaine has seen it and said yes.

### 5.1 The topic: empty-net time-on-ice share

- **R0.** The per-skater share and the game-level expected pulled-goalie seconds are logged only. No inclusion threshold, no veto, no shift of any probability [P: CLA-158, CLA-248].
- **R0b.** Every NHL leg is tagged with its EN class and structural EN-made share, so the pre-bet audit shows how much of a ticket rides on the last two minutes.

### 5.2 Kalshi protected combos (100x, 250x, 500x, 1000x)

Protected Picks on; `*PROT` mandatory for any YES player prop; Blaine's stake, count, multipliers and probability floor govern. Within that:

- **K1. Probability anchor.** For `EN_MARGIN` and `EN_TEAMTOTAL` legs, `p_used = min(pool sharp_p, pre-game mid)`. A pool figure from `ml_margin_model` never qualifies a leg for a floor on its own. Basis: 4.5–4.7. This is the conservative choice, not a proven one: for the underdog of a heavy favourite the season rate (95.7%) sits above both the mid and the pool figure, and test T1 is what decides.
- **K2. Rung thresholds for NO "T wins by over L".**

| Tier | Admitted | Basis |
|---|---|---|
| 90%+ | L ≥ 3.5 on an underdog with `p_used` ≥ 0.90. L = 2.5 only when T's no-vig win probability is 0.38 or less (favourite 0.62 or more), and `p_used` ≥ 0.90. | underdog NO W4 95.9% (317 games); NO W3 95.7% in the heavy bucket (89 of 93) |
| 85%+ | L = 2.5 when T's no-vig win probability is 0.45 or less and `p_used` ≥ 0.85 | NO W3 88.4% at 0.38–0.45 (114 of 129) |
| Never at 85%+ | L = 1.5 on any team; L = 2.5 when T's no-vig win probability is above 0.45 (pick'em or favourite) | NO W2 69.4% on 62 real legs; NO W3 81.1% for the pick'em underdog (77 of 95), 73.8% for favourites |

- **K3. Rung switch.** If the safer rung (over 3.5) of a game is at its cap, missing or wide, do not step down to over 2.5 on the same team. Switch to another game. Over 2.5 is not "a little tighter": it is the rung the empty net reaches (70% of two-goal leads take an empty-net goal against 32% of three-goal leads).
- **K4. Team totals.** YES "team over 1.5 goals" is empty-net neutral. It is a 90%+ leg only for a −180-or-shorter favourite (94.6%, 53 of 56); for other teams it ran 68–89% by bucket. NO "team over 4.5" and "over 5.5" carry a 26% EN-made share and belong to the opponent's margin family (I1).
- **K5. Tail-total boosters.** NO Over 9.5 (92.1%) and NO Over 10.5 (94.3%) stay eligible as independent boosters under the existing goalie, expected-goal and referee vets. The empty net adds no filter: 9 of 48 Over 9.5 games needed the goal, and it cannot be forecast. NO Over 8.5 is an 81.7% leg league-wide and is not an 85%+ booster without the vets clearing it.
- **K6. Moneyline YES** is never flipped by an empty-net goal. It remains the preferred "winning side" anchor; its misses are whole-game misses.

### 5.3 Vetoes

| Id | Veto | Basis |
|---|---|---|
| V1 | NO "over 1.5" at any 85%+ floor | 4.7 |
| V2 | Any YES spread leg at an 85%+ floor (favourite −1.5 hits 58.9% even at −180 or shorter) | 4.4 |
| V3 | NO "over 2.5" on a favourite or in a pick'em game (T's no-vig win probability above 0.45) at an 85%+ floor | 4.5, 317 games |
| V4 | Quote wider than 5c (ask − bid) | CLA-125 [P] |
| V5 | NO-spread legs on both teams of one game on one ticket | 4.9 |
| V6 | Live: do not add NO "over k + 0.5" on a team leading by k in the third period, for k = 1, 2, 3 (an empty-net goal follows in 43%, 70%, 32%). Same for a NO Over that needs zero further goals in a one- or two-goal game. | 4.2 |

No veto comes from the empty-net share itself.

### 5.4 Exposure caps in dollars [POLICY]

| Id | Cap | Today |
|---|---|---|
| C1 | One unique `EN_MARGIN` or `EN_TEAMTOTAL` leg: at most 25% of the slate's Kalshi stake and at most 10 tickets | NYI over 2.5 NO: $39.30 of $80.88 (48.6%), 14 tickets. Cap $20.22. Over by $19.08. |
| C2 | All NHL legs of one game: at most 25% of slate stake | OTT at NYI $39.30 (48.6%); BOS at NJ $22.09 and COL at ANA $22.10 (27.3% each, over by $1.87 and $1.88) |
| C3 | "Over 2.5" NO legs per ticket: at most 2 on tickets up to 250x, at most 3 above | `D27_PROT_A_500X` holds 5 |

The percentages are proposals. The mechanism is not: one empty-net sequence in one game currently reaches half of the slate's stake.

### 5.5 Independence requirements

- **I1.** At most one leg per margin family per game per ticket. Two such legs are priced as one bet.
- **I2.** Never both teams' NO-spread legs of one game (V5).
- **I3.** A NO spread and a NO-Over tail total of the same game may share a ticket (0.05–0.11). At most two legs per NHL game per ticket.
- **I4.** NO Over and YES team total over 1.5 in the same game work against each other (−0.22). Not on one ticket.
- **I5.** Different games are independent for this mechanism.
- **I6.** The same leg on several ladder tickets is fully dependent. Count it once at slate level (C1).

### 5.6 Dabble 16-leg slips

Always exactly 16 legs; Blaine places them; on NHL slates wait for goalie and injury reports (about 2:30 PM PT).

- **D1.** No pick is added or removed because of empty-net share. The pulled-goalie tail is 2.4–3.3% of graded Dabble NHL legs [P].
- **D2.** At most two points, assists or goals legs from one team per slip. One empty-net goal can credit three skaters of one unit [POLICY; mechanism from 4.9].
- **D3.** Shots-on-goal legs are empty-net neutral (0.6% + 2.6% of shots). Their caps stay with CLA-334 and CLA-336.
- **D4.** Shadow flag only: "Less 0.5 points" on a top-unit skater of a −180-or-shorter favourite. That team scores an empty-net goal in 28.6% of games against 7.1% for its opponent, but the leg-level effect faded by date block [P].

### 5.7 Combo multiplier efficiency

A NO "over 2.5" leg at an ask of 0.89 (mid 0.88) multiplies gross payout by 1.124 and carries about 12 points of miss probability at the mid. On a tight quote the multiplier simply pays for the risk. The pool figure makes the rung look half again as efficient (8 points of risk for the same 1.124), which is why it dominates. The one "over 3.5" quote in today's pool was 0.93 / 0.88, 5c wide: 1.075 for about 9.5 points of risk, a worse trade and a V4 veto as quoted. Rank NHL margin legs by mid, not by pool-minus-ask (CLA-204) [P].

On a ladder ticket with dozens of legs, each "over 2.5" leg is an above-average risk: a 58-leg 100x ticket averages an ask of 0.923 per leg; these legs sit at 0.85–0.90.

### 5.8 Shadow flags (log only, pre-registered)

| Flag | Definition | Test |
|---|---|---|
| S1 | NO-spread class haircut of 5 points on the ask | section 10, T2 |
| S2 | EN-aware margin table: P(W_k) = P(lead ≥ k without EN) + P(lead = k − 1 without EN) × conversion(k − 1), conversions 0.43, 0.70, 0.32, 0.07 for leads 1 (regulation), 2, 3, 4 | T1, against the normal formula |
| S3 | Underdog-of-heavy-favourite threshold for the 90% tier (K2) | T3 |
| S4 | Live empty-net veto (V6) | T4 |
| S5 | Per-skater empty-net share, CLA-248 feed | logged; no test planned |

## 6. Worked examples (pre-game information only; no December 27 outcome is known here)

Quotes are from receipts and from the last pre-game pool snapshot.

### 6.1 NO "New York Islanders win by over 2.5", Ottawa at NYI

Ask 0.90, bid 0.89, mid 0.895. Pool `sharp_p` 0.928 from `ml_margin_model`, which implies an Islanders win probability near 0.35: they are the underdog. Class `SPR3_no`, `EN_MARGIN`, EN-made share 0.379.
- K1: `p_used = min(0.928, 0.895) = 0.895`.
- K2: passes the 85% tier (underdog, 0.895 ≥ 0.85). For the 90% tier the side condition is met (inverting the formula puts the Islanders at 0.35, inside the 0.38 bound; that bucket's NO legs hit 95.7% this season), but the price condition is not: 0.895 < 0.90. This is the case where K1 may prove too strict.
- It sits on all five `D27_PROT_C90` tickets at an ask of exactly 0.90. An ask filter at 0.90 admits it; a probability floor at 0.90 on `p_used` does not.
- C1: 14 tickets, $39.30, 48.6% of slate stake. Over the proposed cap by $19.08.

### 6.2 NO "Montreal wins by over 2.5", Dallas at Montreal

Ask 0.85, bid 0.84, mid 0.845; pool 0.873, implying Montreal at 0.48 to win. This is a pick'em game, so Montreal is not an underdog: V3 applies at an 85%+ floor, and `p_used` 0.845 is under 0.85 anyway. In games this close the nominal underdog's NO "over 2.5" hit 81.1% this season (77 of 95), under both the mid and the pool figure.

The same game shows the formula's gap in one line. The pool also lists NO "Dallas wins by over 2.5" (ask 0.81, bid 0.80, pool 0.849). Chance that either team wins by three or more: pool 12.7% + 15.1% = 27.8%; Kalshi mids 15.5% + 19.5% = 35.0%; this season 39.8% ± 2.0. The market is closer to the season than the pool is.

### 6.3 A capped or missing safer rung

A 90% wave wants an NHL margin leg in Ottawa at NYI. The eligible rung is NO "NYI over 3.5". If it is at its cap, unquoted or wider than 5c, K3 says take a 90% leg from another game. Dropping to "over 2.5" in the same game is the tighter-rung move the standing order forbids for players, with a sharper reason: that rung is one empty-net goal from a two-goal lead.

### 6.4 Five "over 2.5" legs on one ticket

`D27_PROT_A_500X` ($2.42, 68 legs) holds NO "over 2.5" on MTL, ANA, BOS, CBJ and NYI: five games, so independent. Chance all five hit: 0.845 × 0.87 × 0.88 × 0.885 × 0.895 = 0.512 on the mids, against 0.630 on the pool figures. The ticket's NHL block alone is a coin flip at market prices; the pool reads it as five to three on. C3 would hold this ticket to three such legs.

### 6.5 Both sides of one game (fixture)

A ticket with NO "MTL over 2.5" and NO "DAL over 2.5". Product of mids 0.845 × 0.805 = 0.680. Both hit only if the game is decided by two or fewer: 60.2% this season, 65.0% on the mids' own arithmetic (1 − 0.155 − 0.195). The product overstates either way. V5: veto.

### 6.6 Same family (fixture built from today's pool)

NO "BOS over 2.5" (0.89 / 0.87) and YES "NJ over 1.5 goals" (0.90 / 0.89) both need New Jersey to keep the game respectable. Correlation 0.39. Today they sit on different tickets (no placed ticket has two legs in one game), which is correct. On one ticket I1 flags `SAME_FAMILY`: one bet, one slot.

### 6.7 Post-mortem of a missed leg

December 26, Los Angeles 4, Utah 0. NO "LA over 1.5" (0.61) and NO "LA over 2.5" (0.76) both lost, on three ticket rows. No empty-net goal; the counterfactual margin is still four. Tag `MISS_NOT_EN`: a script miss, and two rungs of one team on one slate. The same night one NO "team over 3.5 goals" leg lost only because of an empty-net goal. Tag `MISS_EN_MADE`: variance of the class, expected in about 13% of that rung's misses.

### 6.8 Live veto (fixture)

Third period, 12 minutes left, the road favourite leads 3–1. A live ticket wants NO "favourite wins by over 2.5" at 0.80. V6: with a two-goal lead, an empty-net goal follows in 70% of games; the leg's real chance is far under the quote unless the trailing team scores first. Veto. The live tape also carries the stale-score trap (CLA-124) [P].

### 6.9 Dabble slip

A 16-leg slip holds four Edmonton legs: McDavid More 1.5 points, Draisaitl More 0.5 assists, Hyman More 0.5 goals, Bouchard Less 0.5 points. D2 flags three points-family legs on one unit (limit two). Replace one with a leg from another game. The slip stays at exactly 16. No leg is chosen or dropped for its empty-net share (D1).

## 7. Prototype

### 7.1 What ran

Inline `jq` only. Analysis passes A–G and the pool pass produced every [V] number. A rule stage (`stage_rules343.jq`) tags each NHL ticket leg and lints tickets and slate exposure from receipt fields. A packaging fork wrote and ran it; I re-counted its output file independently. `cla343_rules.py` is a Python port that was never executed (Python is refused in this runner).

Stage output on the 28 placed December 27 tickets (`shadow_cla343_20261227.jsonl`, 83 rows):

| Rows | Count | Result |
|---|---|---|
| Leg rows | 43 | all `WARN`; `EN_RUNG_W3` on 35, `MID_UNDER_90` on 43; no veto |
| Ticket rows | 28 | 18 `WARN` (the tickets with NHL legs), 10 `PASS`; no ticket-level flag |
| Exposure rows | 12 (7 legs, 5 games) | over cap: the NYI leg (14 tickets, $39.30, 48.6%) and three games (OTT at NYI 48.6%, BOS at NJ 27.3%, COL at ANA 27.3%) |

Fixtures (`tests/`, four hand-made tickets, 19 expected rows): clean ticket `PASS`; a NO "over 1.5" ticket `VETO`; both sides of one game `VETO`; same family with a wide quote `VETO`.

Three behaviours of the stage as run:
- `MID_UNDER_90` fired on every real leg, YES team totals included, because every mid today is 0.895 or lower. As a flag it separates nothing on this slate; it is the 90% floor restated.
- `en_made_share` is null on the two "over 1.5 goals" team-total legs; the measured value is 0.006 (section 4.3).
- The cap test is strictly greater than 0.25, for leg rows and game rows alike.

### 7.2 Logic

```
parse(ticker) -> series, game_key, team, rung
cls        = SPR<rung>_<side> | TT<rung>_<side> | TOT<rung>_<side> | GAME_<side>
en_class   = EN_MARGIN | EN_TEAMTOTAL | EN_TOTAL | EN_NEUTRAL | SKATER
en_share   = table from section 4.2 / 4.3 (SPR3 0.3786, SPR2 0.2521, SPR4 0.2596, ...)
mid        = (side_ask + side_bid) / 2
p_used     = min(sharp_p, mid)                      # K1; mid alone if no sharp_p
beneficiary= other team (SPREAD no, TEAMTOTAL no) | team (SPREAD yes, TEAMTOTAL yes, GAME yes) | none

leg flags:
  W2_NO_ANCHOR   cls == SPR2_no                      -> VETO  (V1)
  YES_SPREAD     series == SPREAD and side == yes    -> VETO  (V2)
  WIDE_QUOTE     side_ask - side_bid > 0.05          -> VETO  (V4)
  FAV_W3         cls == SPR3_no and team_ml_p >= 0.45-> VETO  (V3; needs a moneyline input)
  EN_RUNG_W3     cls == SPR3_no                      -> WARN
  MID_UNDER_90   EN_MARGIN/EN_TEAMTOTAL and mid < 0.90 -> WARN
  NO_BID         side_bid missing                    -> WARN

ticket flags (per game):
  OPPOSED_SPREAD two SPREAD no legs, different beneficiaries -> VETO (V5)
  SAME_FAMILY    2+ legs with one beneficiary               -> WARN (I1)
  TOTAL_VS_TEAMTOTAL  TOTAL no with TEAMTOTAL yes           -> WARN (I4)
  GAME_LEG_CAP   more than 2 legs in a game                 -> WARN (I3)
  W3_COUNT       SPR3_no legs > 2 (to 250x) or > 3          -> WARN (C3)

slate exposure (per unique leg, per game):
  share = stake riding / slate stake;  over_cap = share > 0.25 or tickets > 10   (C1 for legs, C2 for games)

post-mortem (after settlement, never for sealed dates):
  cf score = score minus empty-net goals
  MISS_EN_MADE  leg lost and wins on cf score
  MISS_NOT_EN   leg lost and loses on cf score
  HIT_EN_MADE   leg won and loses on cf score
```

The stage as run implements the leg flags that need only receipt fields; `FAV_W3` and `W3_COUNT` are specified here and need a moneyline input and the target multiple respectively.

## 8. Shadow-output schema

`cla343.leg.v1`, one row per ticket leg:

| Field | Type | Note |
|---|---|---|
| `schema`, `slate_date`, `ticket_tag`, `stake` | string, string, string, number | stake in dollars |
| `ticker`, `side`, `series`, `game_key`, `team`, `rung` | | parsed from the ticker |
| `cls`, `en_class`, `en_made_share` | string, string, number or null | section 3 |
| `side_ask`, `side_bid`, `mid`, `quote_width` | number | pre-bet |
| `sharp_p`, `sharp_source`, `p_used` | number or null, string, number | K1; absent in receipt-only runs |
| `beneficiary` | string or null | |
| `flags`, `verdict` | array, `PASS` / `WARN` / `VETO` | |

`cla343.ticket.v1`, one row per ticket: `schema`, `slate_date`, `ticket_tag`, `stake`, `target_multiple`, `n_legs`, `nhl_legs`, `en_margin_legs`, `games[]` (`game_key`, `legs`, `same_family`, `opposed_spread`, `total_with_teamtotal_yes`), `flags`, `verdict`.

`cla343.exposure.v1`, one row per unique leg and per game: `schema`, `slate_date`, `kind`, `key`, `tickets`, `stake`, `slate_stake`, `share`, `over_cap`.

`cla343.pm.v1`, post-mortem, one row per settled leg: leg keys plus `final`, `en_goals`, `win`, `win_cf`, `tag` (`MISS_EN_MADE`, `MISS_NOT_EN`, `HIT_EN_MADE`, `HIT`). Rows for December 26 and for the 331 settled contracts exist as `d26_graded.jsonl` and `real057_graded.jsonl`.

## 9. Pre-bet audit and post-mortem use

Pre-bet, per slate:
1. Run the leg and ticket stage on the candidate tickets. Any `VETO` leg or ticket is reported to Blaine before placement; the stage never blocks by itself while in shadow.
2. Print the exposure rows. Show the top leg's dollars and share.
3. For each `EN_MARGIN` leg show `sharp_p`, mid and `p_used` side by side, and which of them clears the requested floor.
4. Keep the immutable pre-bet snapshot as now; this adds rows, it replaces nothing.

Post-mortem, per settled slate:
1. Grade game-line legs from the box score and its empty-net goals; tag each miss.
2. Track the EN-made share of misses by class against the structural value (over 2.5: 38%; over 1.5: 25%; team total 5+: 26%; Over 9.5: 19%). A share far above it over 100 misses would mean the class is being picked in games with long pulled-goalie time, which would reopen R0.
3. Track hit rate against `sharp_p`, mid and `p_used` for the forward tests below.
4. A `MISS_EN_MADE` is variance of the class, not a model fault. A `MISS_NOT_EN` on a NO-spread leg is a script miss: check moneyline side (V3) and rung (V1).

## 10. Promotion criteria

Standing rule: forward t-stat ≥ 3.0, paper-tested on single contracts first, every tested version in the multiple-testing ledger, one untouched holdout, Blaine's yes before anything goes live.

| Test | Hypothesis | Metric | Sample needed | Promote if |
|---|---|---|---|---|
| T1 (K1) | On pre-game NHL NO-spread legs, min(pool, mid) is better calibrated than the pool figure | Brier difference, clustered by game; legs from `pool_*` snapshots, last pre-game row | about 450 unique legs (a 4.6-point gap at 88% hit needs that many for t = 3); about 30 slates at 15 legs a day | t ≥ 3.0 and the sign holds in both halves |
| T2 (S1) | NO-spread legs settle 5 points under the ask | mean(outcome − ask), clustered by game | 300 legs at 0.80–0.90 | t ≤ −3.0 |
| T3 (K2) | NO "over 2.5" on a team with no-vig win probability 0.38 or less hits 90%+ | hit rate with exact binomial bound, pre-game lines only | 150 such legs | lower 95% bound ≥ 0.90 |
| T4 (V6) | Live NO "over k + 0.5" on a team leading by k late hits under its ask | paper legs from the live tape | 100 paper legs | t ≤ −3.0 |
| T5 (S2) | The EN-aware margin table beats the normal formula | Brier difference on all rungs | 400 games with a pre-game moneyline | t ≥ 3.0 |

First forward rows are already frozen: `pool27_nhl_spread_pregame.jsonl` holds 16 unique pre-game legs for December 27–28 with ask, bid and pool figure. They are to be graded only after Blaine opens those dates.

Ledger entry for this brief: 9 looks, 0 promotions, 5 pre-registered tests.

## 11. What was verified, what was not, and limits

Verified [V]: every table in section 4 except 4.11; box grades against 331 ledger outcomes (331 agree); the formula's code path and constants as of commit `c3203d137`.

Not verified:
- The devig. ESPN gives one side's DraftKings price; I subtracted a flat 0.022. A different hold moves the favourite and underdog cells in 4.5 by about a point in opposite directions.
- Whether live tickets today used `sharp_p`, `rank_p` or the ask to clear their floors. I read the pool and the receipts, not the placer's decision log.
- Kalshi's "over 3.5" quotes for today's five games (one such leg appeared in the pool).
- The Python port. The jq stage ran on real and fixture input; the port did not run at all.
- "Both legs would have hit without empty-net goals" in 4.9 does not mean one goal did it; 18 games had two or more.

Limits:
- One season, 611 games; 150 with a pre-game moneyline and 317 with a closing one (the samples overlap); 37 underdog three-goal wins. The bucket thresholds in K2 rest on cells of 93–129 games, and on closing lines whose capture time I did not check.
- The counterfactual removes empty-net goals only. Six-on-five goals by the trailing team, which pull margins the other way and force overtime, are not removed.
- Settled NO-spread legs with asks number 67. The 5.6-point shortfall is z −1.1.
- No shift charts on disk, so the per-skater share remains the CLA-158 proxy.
- The 4.6-point pool-over-mid gap is one day of quotes (15 legs).
- No real YES spread legs exist to test V2 against prices; it rests on outcome rates alone.

One thing to raise with the pool's owner, as a question and not a change: `MARGIN_SD["nhl"] = 2.3` with a smooth normal gives a three-goal-margin rate 6–12 points under this season's. If the NO "over 2.5" class keeps clearing floors on that figure, the tickets will keep filling with it.

## 12. Files

All under `research/claude_architect/reports/CLA-343_scripts/`.

| File | Content |
|---|---|
| `g343.jsonl` | 611 games: score, empty-net goals by side, pulled seconds, overtime and shootout flags |
| `res_A_structural.json` | section 4.2 and 4.3 |
| `real057_nhl.jsonl`, `real057_graded.jsonl`, `res_B_real_legs.json` | section 4.7 |
| `res_C_pairs.json` | section 4.9 |
| `res_D_moneyline.json` | section 4.4 and the lead-transition table |
| `res_E_walkforward_haircut.json` | section 4.8, first table |
| `res_G_margin_model.json` | section 4.5 and 4.8, second table (150 games) |
| `res_G2_margin_model_317.json` | section 4.5, larger sample (317 games, input `CLA-339_scripts/gm339.jsonl`) |
| `tickets343.jsonl` | pre-bet NHL leg fields from Dec 26–27 receipts |
| `d26_graded.jsonl` | section 4.10 |
| `pool27_nhl_spread_pregame.jsonl` | section 4.6; frozen forward rows |
| `stage_rules343.jq`, `shadow_cla343_20261227.jsonl` | rule stage and its real output for December 27 (pre-bet fields only) |
| `tests/fixture_tickets.jsonl`, `tests/expected_fixture.jsonl` | four fixture tickets and the 19 expected rows |
| `build_g343.jq`, `an_A` … `an_G`, `an_P`, `an_T` `.jq` | the programs, verbatim; `README.md` gives each command line |
| `cla343_rules.py` | Python port of the stage, never executed |
