# CLA-313 — Leg-Selection Rules: Directional Overthrows vs Underthrows (catalog item NFL-02)

Claude Architect, Worker 6. Written December 27, 2026, 2:48–3:20 PM PT. Research, spec and prototype only: no production code, database, order, RFQ, daemon or git state was touched. Results for games on or after December 27 were not opened; today's tickets are used with their pre-bet fields only.

Reference input: `research/discovery/niche_micro_stats_catalog.md`, row NFL-02. Earlier briefs on the same topic: CLA-128 (walk-forward validation) and CLA-218 (implementation prototype).

---

## 1. Summary

1. **There is no direction rule to write.** No file on disk records whether a pass missed long or short (CLA-128, CLA-218; catalog label NEEDS SCRAPER). The play-by-play stand-in from CLA-218 fails again on the exact pools tickets draw from. YES floors with a 90%+ base rate: short-miss flag 799 legs, hit 92.7%; unflagged 6,290 legs, hit 93.9%; difference −1.2 points (95% interval −3.4 to +1.1). Long-miss flag: +1.0 points (−1.2 to +3.3). NO ceilings: +0.2 points either way. **Rule D0: miss direction never adds, removes, re-rungs or re-sizes a leg. Stake impact $0.**
2. **The flags do not predict blow-ups either.** Two or more floor misses in one quarterback's group of legs: short-miss 15.1% of 139 team-games, unflagged 15.9% of 1,088, long-miss 13.1% of 107.
3. **What the topic does support is a set of structure rules for a quarterback's passing legs**, because that is the route by which an erratic quarterback would sink a ticket. Measured on 65,467 walk-forward legs, 2022–2026:
   - Two markets on the same player fail together (correlation 0.55). A quarterback and his own receiver are mildly linked (0.14). Two receivers on the same team are not linked (0.01), nor are the two teams in a game (0.01).
   - Stacking floors inside one team does not cost hit probability: three floors on one team all hit 72.1% against 68.7% if they were independent; three floors from three games 69.6% against 69.4%.
   - A YES floor and a NO ceiling in the same passing game pull against each other (−0.06; −0.10 on the same player).
   - A NO Over tail total is not independent of that game's quarterback floors (−0.04 to −0.06 at every distance tested). Against receiver floors it is independent once the rung is 24+ points above the close.
4. **Quarterback uncertainty is the larger effect, but the part known before kickoff is small.** When an established starter turned out not to be the main passer, his receivers' receiving-yards floors hit 78.2% against 84.7% (−6.5 points, −11.9 to −1.1). Flags available before kickoff (thin history, a change in the previous game) show −0.8 to −1.3 points, none significant.
5. **Rule set `cla313.v1` (section 5) is shadow-only.** Fifteen rules: three on direction (all "tag, no action"), three on quarterback certainty, four on structure, two on boosters, three on exposure in dollars. Every output row carries `action = NONE`; leg and ticket rows also carry `stake_change_usd = 0`.
6. **Run on today's 28 placed tickets ($80.88 staked; pre-bet fields only):**
   - All 149 YES NFL player-prop legs are on *PROT series. No ticket breaks the per-ticket structure caps.
   - One team's passing legs (Jacksonville) sit on 18 tickets carrying $49.01, which is 60.6% of the slate's stake. One leg (P. Washington 25+ receiving yards) is on 14 tickets.
   - Nine tickets hold a floor on a quarterback with under 150 attempts in his 10-game window (F. Mendoza, 138); no walk-forward evidence exists for that kind of leg.
   - All 149 YES prop legs are priced 85–94 cents, the band earlier briefs found about 6 points weaker than its price.
   - On the five "C90" tickets, 8 of the 15 distinct NFL player legs have a stored model probability under 90% and 5 have none; all 15 have asks of 90 cents or more. I did not trace how the placer applies the 90% floor.
7. **Nothing here is promoted.** The two exposure caps are variance controls, not edge, and need Blaine's decision. Section 10 gives the test each rule must pass.

---

## 2. Scope, data and method

**Sport scope.** Miss direction is an NFL quarterback statistic. NCAAF has no charting on disk (ESPN recaps only). NBA, NHL, NCAAB and MLB have no counterpart to this catalog row, so this brief writes no rule for them. No soccer, tennis or UFC.

**Inputs (all read-only files; no SQLite database was opened).**

| File | Use |
|---|---|
| `reports/CLA-128_scripts/legs_all.jsonl`, `pg.jsonl` | Walk-forward leg panel (rungs from each player's previous 10 games), weekly player rows 2020–2026 through week 16 |
| `reports/CLA-218_scripts/features_team_game.jsonl` | Play-by-play stand-in for miss direction per team-game, 2023–2026 |
| `reports/CLA-218_scripts/shadow_nfl02_upcoming.jsonl` | Today's pre-game direction rows (20 teams, built 7:10 AM PT) |
| `reports/CLA-086_scripts/nfl_wf_legs.jsonl` | Out-of-sample tail-total legs per game |
| `research/loss_autopsy/legs_all.jsonl` | Graded placed tickets, December 14–25 (NFL passing legs: 268 ticket-legs on 34 tickets) |
| `data/real_bets/2026-12-27_D27_*.json` | Today's 28 ticket receipts: tickers, asks, model fields, stakes. No outcomes. |

**Tooling.** Python is refused in this runner, so every number below comes from single-line `jq` programs (saved in `CLA-313_scripts/`). A Python port of the rule tagger was written by a helper session and was not executed.

**Holdout.** History ends with games of December 26. The December 28–February 25 holdout is untouched.

---

## 3. Definitions

| Term | Definition |
|---|---|
| Passing leg | An NFL leg on a series containing `PASSYDS`, `PASSCOMP`, `PASSATT`, `PASSTDS`, `PASSINT` (quarterback legs) or `REC` (receptions and receiving yards), with or without the `PROT` suffix |
| Passing tree | All passing legs of one team in one game. Key: Kalshi game code plus team code, for example `26DEC27JACDAL\|JAC` |
| Unit | One player inside a tree. Two markets on the same player are one unit |
| Direction row | The CLA-218 shadow row for the team (`cla218.nfl02.v2`): listed starter, window attempts, status, flags |
| `dir_deep` | CLA-218 stand-in on throws of 20+ air yards: `ln(untouched-miss rate / league rate) − ln(reached-or-intercepted rate / league rate)`, last 10 games, shrunk. Positive reads as "misses long", negative as "misses short". It is not a measured direction |
| `DIR_SHORT` / `DIR_LONG` | `dir_deep` at or below the 10th / at or above the 90th percentile of all earlier team-games (needs 200 earlier rows) |
| `QB_NO_HISTORY` | The listed starter has under 150 attempts in his window; every direction field is null |
| `QB_LISTED_CHANGE` | The listed starter differs from the team's main passer in its previous game |
| YES floor | Player goes over a low rung. In the panel: the minimum of his previous 10 games ("floor"), or 60% of it ("second floor") |
| NO ceiling | Player stays under a high rung: the maximum of his previous 10 games, or 125% of it |
| Primary rungs | Floor and ceiling only. The pair and tree analyses use these, because second rungs are nested in the first |

**Walk-forward design.** Test seasons 2022 to 2026 (104 season-weeks). Each leg's predicted probability is its class hit rate in all earlier seasons, `(hits + 1) / (n + 2)`. Flag cut points use only earlier team-games. Because the stand-in needs play-by-play (2023 on) and 200 earlier rows, flag tests run from week 15 of 2023 to week 16 of 2026 (68 season-weeks). Intervals are 95%, clustered by season-week; pair correlations are clustered by game.

**What "predicted" is not.** These are rung legs scored against a class base rate, not quoted legs scored against a price. Section 11 says what that does to each result.

---

## 4. Evidence

### 4.1 Direction flags as a veto on the pools tickets use

Pool = leg classes whose base rate is at or above the threshold.

| Family | Pool | Group | Legs | Hit | Predicted | Brier | Flagged minus unflagged (95% interval) |
|---|---|---|---:|---:|---:|---:|---|
| YES floors | 85%+ | Short-miss | 1,028 | 91.5% | 92.8% | 0.0766 | −1.3 pts (−3.8 to +1.2) |
| | | Long-miss | 795 | 93.5% | 92.7% | 0.0602 | +0.7 pts (−1.8 to +3.2) |
| | | Unflagged | 8,097 | 92.8% | 92.8% | 0.0658 | |
| YES floors | 90%+ | Short-miss | 799 | 92.7% | 94.0% | 0.0668 | −1.2 pts (−3.4 to +1.1) |
| | | Long-miss | 611 | 94.9% | 93.9% | 0.0479 | +1.0 pts (−1.2 to +3.3) |
| | | Unflagged | 6,290 | 93.9% | 93.9% | 0.0566 | |
| NO ceilings | 90%+ | Short-miss | 2,432 | 95.6% | 95.2% | 0.0417 | +0.2 pts (−1.1 to +1.5) |
| | | Long-miss | 1,890 | 95.5% | 95.2% | 0.0421 | +0.2 pts (−1.0 to +1.3) |
| | | Unflagged | 18,986 | 95.4% | 95.2% | 0.0436 | |

Unflagged legs are calibrated to within 0.2 points. The short-miss point estimate is negative on floors in both pools, as in CLA-218 (−1.4 points on all floors), and again the interval spans zero. A veto on 799 legs that might be worth 1.2 points, or might be worth nothing, does not clear the promotion bar (t of 3.0); this one is about 1.0.

### 4.2 Do the flags predict several misses at once?

Team-games with three or more primary floor legs (mean 5.2 legs, both markets of a player included).

| Group | Team-games | Leg miss rate | 2+ misses | If independent | 3+ misses | Zero misses | If independent |
|---|---:|---:|---:|---:|---:|---:|---:|
| All, 2022–2026 | 2,066 | 11.0% | 16.5% | 10.4% | 5.6% | 67.2% | 56.3% |
| Short-miss | 139 | 12.7% | 15.1% (SE 3.0) | 9.8% | 7.9% | 63.3% | 57.1% |
| Long-miss | 107 | 8.9% | 13.1% (SE 3.3) | 10.7% | 2.8% | 71.0% | 55.5% |
| Unflagged | 1,088 | 10.8% | 15.9% (SE 1.1) | 10.5% | 5.2% | 67.0% | 56.1% |

Short-miss against unflagged on "2+ misses": −0.8 points with a standard error of 3.2 (plain binomial over team-games, not clustered by week). Nothing. The "All" row covers 2022–2026; the three flag rows exist only from week 15 of 2023. The table's real content is the first row: misses inside one team's passing legs cluster. Two or more misses happen 1.6 times as often as independence predicts, and a clean sheet happens more often too (67% against 56%).

### 4.3 Where the clustering comes from

Correlation of leg outcomes (after subtracting each leg's base rate) by pair type, primary rungs, same game.

| Pair | Pairs | Games | Correlation (SE) | Both miss: observed vs independent |
|---|---:|---:|---|---|
| Same player, two floors | 4,470 | 1,310 | +0.548 (0.030) | 7.4% vs 1.2% |
| Same player, two ceilings | 8,270 | 1,339 | +0.385 (0.026) | 3.1% vs 0.5% |
| Same player, floor and ceiling | 22,364 | 1,335 | −0.100 (0.005) | 0.0% vs 0.8% |
| Quarterback and own receiver, two floors | 11,730 | 1,197 | +0.138 (0.019) | 2.5% vs 1.2% |
| Quarterback and own receiver, two ceilings | 20,964 | 1,227 | +0.128 (0.016) | 1.4% vs 0.6% |
| Quarterback and own receiver, floor and ceiling | 31,936 | 1,227 | −0.064 (0.006) | 0.3% vs 0.8% |
| Two receivers, same team, two floors | 9,041 | 1,167 | +0.008 (0.015) | 1.4% vs 1.1% |
| Two receivers, same team, two ceilings | 25,904 | 1,303 | +0.000 (0.009) | 0.4% vs 0.5% |
| Two receivers, same team, floor and ceiling | 30,718 | 1,293 | +0.002 (0.009) | 0.8% vs 0.8% |
| Opposing teams, two floors | 22,911 | 1,001 | +0.008 (0.012) | 1.3% vs 1.2% |
| Opposing teams, floor and ceiling | 67,962 | 1,022 | −0.012 (0.006) | 0.7% vs 0.8% |
| Opposing teams, two ceilings | 50,412 | 1,022 | +0.008 (0.008) | 0.6% vs 0.6% |

Reading:

- The clustering is almost entirely **same player** (two markets on one man) and **quarterback to receiver**. Two receivers who share a quarterback are, on floors, as independent as legs from different teams.
- Opposite-direction pairs (a floor with a ceiling) are negatively related inside a tree. Negative dependence lowers the chance that both hit, which is the one kind of dependence that hurts a parlay. The same-player row includes a floor and a ceiling on the same market, which cannot both miss by construction; the quarterback-to-receiver row (−0.064) has no such mechanical part.
- The standing rule "no player NO ceiling traps" already keeps such pairs off live tickets. This table is a reason to keep it.

### 4.4 Chance that a whole tree is clean, by number of floor legs

| Floor legs in the tree | One leg per player: trees, clean, if independent | Both markets allowed: trees, clean, if independent |
|---:|---|---|
| 2 | 624, 80.6%, 78.3% | 186, 79.0%, 79.9% |
| 3 | 830, 73.9%, 68.3% | 331, 79.8%, 72.4% |
| 4 | 546, 64.1%, 60.9% | 455, 73.0%, 63.5% |
| 5 | 92, 53.3%, 54.8% | 414, 70.5%, 57.2% |
| 6 | 16, 50.0%, 47.7% | 450, 63.8%, 49.7% |
| 7 | — | 249, 53.8%, 45.1% |
| 8 | — | 126, 48.4%, 38.5% |

Up to four players, a tree is clean at least as often as independence predicts. Past four players the sample is 92 trees and the advantage is gone. A second market on a player already in the tree costs little extra risk: a six-leg tree with second markets allowed is clean 63.8% of the time, where six independent legs would give 49.7%.

### 4.5 Ticket simulations

Tickets built mechanically from primary floors each week; "expected" is the product of base rates.

| Design | Legs | Tickets | Weeks | All hit | Expected | SE |
|---|---:|---:|---:|---:|---:|---:|
| One team, different players | 3 | 1,485 | 104 | 72.1% | 68.7% | 1.2 |
| One leg from each of 3 games | 3 | 404 | 96 | 69.6% | 69.4% | 2.3 |
| One team, different players | 4 | 655 | 103 | 63.7% | 61.0% | 1.9 |
| One leg from each of 4 games | 4 | 301 | 96 | 60.1% | 61.4% | 2.8 |
| One team, different players | 5 | 109 | 64 | 55.0% | 54.8% | 4.8 |
| One leg from each of 5 games | 5 | 223 | 91 | 54.7% | 54.4% | 3.3 |
| One team: 2 floors + 2 ceilings, four players | 4 | 1,201 | 104 | 66.9% | 66.0% | 1.4 |
| Four games: 2 floors + 2 ceilings | 4 | 299 | 96 | 64.9% | 66.3% | 2.8 |

Stacking three floors on one team beats its independent expectation by 3.4 points (about 3 standard errors); the cross-game control sits on its expectation. At four legs the gap is 2.6 points (1.4 standard errors) and no longer clear of noise; at five it is zero. The mixed design gains less than the all-floor design, as the negative floor-and-ceiling correlation predicts.

Two all-ceiling designs were also run: four ceilings on one team hit 74.4% against 71.1% expected (1,223 tickets), and four ceilings from four games 75.8% against 71.2% (302 tickets). Both beat expectation by a similar amount, so for ceilings the gap is a base-rate level effect in these samples and not a stacking effect.

This agrees with CLA-268 on real NBA and NHL legs ("same-game stacking costs no accuracy": 132 clean of 213 against 121.7 expected). It does not say stacked tickets pay: CLA-282 found legs inside same-player stacks on real tickets hit 3.8 points under their ask, because the builder was stacking over-priced legs.

### 4.6 Tail-total boosters against same-game passing floors

Correlation between a team's primary floor and a tail-total leg in the same game (tail legs carry their own out-of-sample probability from CLA-086).

| Tail leg | Quarterback floors (3,518 pairs, 1,219 games) | Both hit vs independent | Receiver floors (7,664 pairs, 1,322 games) | Both hit vs independent |
|---|---|---|---|---|
| NO Over, close + 17 | −0.058 (0.018) | 77.7% vs 78.3% | −0.046 (0.011) | 78.5% vs 78.9% |
| NO Over, close + 21 | −0.039 (0.018) | 81.5% vs 81.8% | −0.023 (0.011) | 81.9% vs 82.1% |
| NO Over, close + 24 | −0.039 (0.018) | 83.2% vs 83.5% | −0.010 (0.011) | 83.8% vs 83.9% |
| NO Over, close + 28 | −0.050 (0.014) | 85.5% vs 85.8% | −0.002 (0.011) | 86.1% vs 86.1% |
| YES Over, close − 14 | +0.095 (0.026) | 79.3% vs 78.3% | +0.052 (0.017) | 79.2% vs 78.7% |
| YES Over, close − 17 | +0.088 (0.028) | 82.6% vs 81.8% | +0.047 (0.019) | 83.0% vs 82.6% |
| YES Over, close − 21 | +0.109 (0.034) | 85.9% vs 85.2% | +0.056 (0.023) | 86.3% vs 86.0% |

A NO Over booster in a game where the ticket also needs that game's quarterback to clear a passing floor costs 0.3 to 0.6 points on the pair at every distance. For receiver floors the cost disappears by 24 points above the close. The size is small; the point is that such a booster is not the "independent" leg the standing order asks for.

### 4.7 Quarterback certainty

**After the fact (upper bound).** Receiver floors when the expected starter (an established one, 150+ attempts) was or was not the team's main passer. This uses what happened in the game, including in-game injuries, so it cannot be a rule.

| Leg class | Starter did not play the game: legs, hit | Starter played: legs, hit | Difference (95% interval) |
|---|---|---|---|
| Receptions floor | 488, 91.0% | 4,341, 92.1% | −1.1 pts (−3.5 to +1.4) |
| Receiving-yards floor | 266, 78.2% | 2,569, 84.7% | −6.5 pts (−11.9 to −1.1) |
| Receptions second floor | 218, 96.3% | 2,002, 97.3% | −0.9 pts (−3.3 to +1.4) |
| Receiving-yards second floor | 142, 86.6% | 1,416, 91.0% | −4.4 pts (−9.1 to +0.2) |
| All receiver floors | 1,114, 88.4% | 10,328, 91.1% | −2.8 pts (−5.4 to −0.1) |

**Before kickoff (what a rule could use).** Legs rebuilt for every team-game, including quarterbacks with thin history. "Thin" = expected starter has under 150 attempts in his window. "Unsettled" = the team's main passer changed between its two previous games.

| Leg class | Group | Legs | Hit | Predicted | Brier | Expected starter played | Difference vs settled (95% interval) |
|---|---|---:|---:|---:|---:|---:|---|
| Receptions floor | Thin | 681 | 90.8% | 91.9% | 0.0841 | 69% | −1.3 pts (−3.7 to +1.1) |
| | Unsettled | 393 | 90.8% | 91.9% | 0.0834 | 80% | −1.2 pts (−4.3 to +2.0) |
| | Settled | 4,436 | 92.0% | 91.9% | 0.0733 | 91% | |
| Receiving-yards floor | Thin | 356 | 83.4% | 84.8% | 0.1385 | 70% | −0.8 pts (−5.5 to +4.0) |
| | Unsettled | 220 | 83.2% | 84.8% | 0.1401 | 80% | −1.0 pts (−6.6 to +4.7) |
| | Settled | 2,615 | 84.2% | 84.8% | 0.1334 | 91% | |

By season the thin group trails the settled group in four of five seasons on receptions floors (2025 is the exception) and three of five on receiving-yards floors. All four intervals include zero.

So the real damage comes from the starter not playing, and the two flags that can be computed today catch only a little of it. A listed-starter feed captured before kickoff is the missing piece (CLA-218 ticket T5); until it has history, this stays a tag.

**The quarterback's own legs** cannot be tested when he has no history: the panel needs 10 earlier starts to set a rung, so such legs do not exist in any backtest here or in CLA-128/218.

### 4.8 Real tickets, December 14–25

Graded placed tickets from the loss-autopsy ledger. Caveats: it includes legs placed after kickoff, and it counts cash-outs as wins. The dollar column counts a ticket once under every tree it holds, so it must not be added down the table.

| Slate | Tree | Tickets | Distinct legs: hit / miss | Most legs of this tree in one ticket | Tickets with a miss in the tree | Lost on those tickets' losers |
|---|---|---:|---|---:|---:|---:|
| Dec 21 | NE at KC, Kansas City | 16 | 25 / 11 | 17 | 12 | $24.55 |
| Dec 21 | NE at KC, New England | 11 | 22 / 5 | 11 | 6 | $17.18 |
| Dec 25 | LAR at SEA, Rams | 14 | 41 / 2 | 11 | 3 | $65.19 |
| Dec 25 | LAR at SEA, Seattle | 15 | 33 / 2 | 8 | 4 | $66.19 |
| Dec 25 | BUF at DEN, both teams | 3 and 4 | 12 / 0 | 3 | 0 | $4.40 and $5.86 |
| Dec 14, 17 | Four trees | 1 each | 9 / 2 | 5 | 2 | $2.34 and $0.96 |

Two things to take from eight team-games. First, one tree has carried up to 17 legs of a single ticket and sat on up to 16 tickets of a slate. Second, on December 21 the Kansas City tree put a miss on 12 of 16 tickets in one evening, though in no case was it the only miss on the ticket. This is too little to test any rule; it shows the exposure the caps in section 5 are about.

### 4.9 Ledger of looks in this brief

| Block | Looks | Intervals excluding zero | Of those, usable as a selection rule |
|---|---:|---:|---:|
| Direction flag veto (§4.1) | 6 | 0 | 0 |
| Direction flag and blow-ups (§4.2) | 4 | 0 | 0 |
| Pair correlations (§4.3) | 12 | 7 | Structure, not selection |
| Tree and ticket simulations (§4.4–4.5) | 22 | No formal intervals. Gaps beyond 2 standard errors: the three-floor stack, and trees of 3 to 8 legs with second markets allowed | Structure |
| Tail-total pairs (§4.6) | 14 | 12 | Booster independence |
| Starter played or not (§4.7, after the fact) | 5 | 2 | 0 (not knowable before kickoff) |
| Thin or unsettled quarterback (§4.7) | 4 | 0 | 0 |

Sixty-seven looks. No veto or flag on a leg's probability survived. What survived is how legs depend on each other, which does not depend on any flag.

---

## 5. Rule set `cla313.v1` (shadow only)

Every rule below is written so it can be coded; none is live. "Today" refers to the 28 tickets of December 27.

### 5.1 Direction (the topic)

| Rule | Statement | Evidence | Today |
|---|---|---|---|
| D0 | Miss direction, charted or stand-in, never adds, removes, re-rungs or re-sizes a leg. `leg_adjust_pp = 0`. Tag the leg `DIR_SHORT`, `DIR_LONG`, `DIR_NONE`, `QB_NO_HISTORY` or `DIR_NO_ROW`. | §4.1, §4.2; CLA-128 §4; CLA-218 §5 | 54 ticket-legs tagged short, 16 long, 39 none, 21 no history |
| D1 | Right-tail receiving or passing legs (not 90% legs): log the tag for the post-mortem. No selection. | CLA-218 §5.5: 20+ yard plays 5.0 points rarer behind a short-miss profile (−9.4 to −0.6), not significant on Brier | No right-tail NFL legs on tickets |
| D2 | A missing direction row or `QB_NO_HISTORY` is not an audit failure. The feed is optional. | CLA-218 §4.1 | — |

### 5.2 Quarterback certainty

| Rule | Statement | Threshold | Evidence | Today |
|---|---|---|---|---|
| Q1 | Receiver floor behind a thin-history quarterback: tag `QB_NO_HISTORY`. No veto. | Window under 150 attempts | −1.3 and −0.8 points, not significant (§4.7) | 12 receiver ticket-legs (Las Vegas) |
| Q2 | A quarterback's own YES floor when he has no history: tag `QB_OWN_LEG_NO_HISTORY`, shadow action `REVIEW`. | Same | No backtest of this leg type exists (§4.7). The leg's 85% or 90% claim rests on the price alone. | 9 tickets: Mendoza 1+ passing touchdown on 8, 150+ passing yards on 1 |
| Q3 | Listed starter differs from the previous game's main passer: tag `QB_LISTED_CHANGE`. No veto. | — | After-the-fact bound −6.5 points on receiving-yards floors; knowable proxies about −1 (§4.7) | 38 ticket-legs (Jacksonville: T. Lawrence listed, an established starter returning, which is the benign direction) |

### 5.3 Structure inside a ticket

| Rule | Statement | Threshold | Evidence | Today |
|---|---|---|---|---|
| T1 | Count units, not legs. Two markets on one player are one unit of risk. | — | Correlation 0.55; both miss 7.4% vs 1.2% (§4.3) | — |
| T2 | Per ticket and per tree: at most 3 units and at most 4 legs (so at most one player carries a second market). | 3 units, 4 legs | Trees are clean at or above independence through 4 players; beyond that 92 trees (§4.4). Real tickets have reached 17 legs in one tree (§4.8). | 0 of 20 tickets over (largest: 3 units, 4 legs) |
| T3 | Never hold a YES floor and a NO ceiling in the same tree. | — | −0.06 across players, −0.10 same player (§4.3). Already implied by "no player NO ceiling traps". | No NO ceilings on tickets |
| T4 | Do not spread floors across games for the sake of independence. Receivers on one team are independent of each other; a stack of up to three floors on one team hits more often than its product. | — | §4.3, §4.5 | — |

### 5.4 Boosters

| Rule | Statement | Threshold | Evidence | Today |
|---|---|---|---|---|
| B1 | A NO Over tail total counts as an independent booster only if the ticket holds no quarterback passing floor from that game, and, where it holds receiver floors from that game, the rung is 24+ points above the close. Otherwise take the booster from another game. | 0 quarterback floors; 24 points | §4.6 | 0 tickets pair it with a quarterback floor. 5 tickets (the PM ladder) pair NO Over 75 in Jacksonville at Dallas with two Jacksonville receiver floors; the receipt has no closing total, so the distance is unverified. A 75-point rung is very likely more than 24 points above any NFL close; I did not check the line. |
| B2 | A YES Over floor or YES team total in a game where the ticket holds passing floors is part of that game's exposure, not an independent leg. | — | +0.05 to +0.11 (§4.6) | 4 tickets hold Dallas team total YES with Jacksonville at Dallas props |

### 5.5 Exposure caps in dollars (variance controls, need Blaine's decision)

| Rule | Statement | Threshold | Evidence | Today |
|---|---|---|---|---|
| E1 | Slate share: tickets holding any leg of one tree carry at most one third of the slate's ticket dollars. | 33.3% | A tree with three units has a miss about 26% of the time (§4.4); misses inside a tree come together (§4.2). The threshold itself is a judgment, not an optimum. | 4 of 6 trees over: Jacksonville 60.6% ($49.01 of $80.88; 90.9% of the $53.91 on tickets with any NFL leg), Tennessee 48.5% ($39.26), Las Vegas 45.5% ($36.78), Dallas 42.5% ($34.40). San Francisco 30.7%, Kansas City 24.2%. The share is of all 28 tickets' stake, NBA-only tickets included. |
| E2 | Leg copies: one leg sits on at most one ladder per slate (5 tickets for a 50x–1000x ladder). | 5 copies | CLA-269: copy cap 1 gave no slate without a clean ticket; cap 4 gave 5 of 17 | Largest copy counts: 14 (Jacksonville), 8 (Dallas), 8 (Las Vegas), 6 (Kansas City) |
| E3 | When T2, E1 or E2 blocks a leg, take a different player in a different tree. Never a tighter rung on the same player. | — | Standing order; CLA-262 (swap beats tighter rung by 13 points) | See §6.3 |

E1 and E2 do not change any leg's chance of hitting. They change how often the whole slate dies on one event. With three NFL games on a Saturday, E1 can only be met by keeping NFL legs off some tickets, which costs breadth. That trade is Blaine's to make.

### 5.6 Standing rules restated (not changed by this brief)

Protected Picks on for every Kalshi parlay. Every YES player prop on a *PROT series. Six core sports only. Stakes in dollars. Dabble slips exactly 16 legs. Auto cash-out off. Nothing here places, changes or cashes out a bet.

### 5.7 By product

**Kalshi protected ladders.** The structure rules are the same at every rung, because dependence between legs does not change with the multiplier. What changes with the rung is the number of legs, and so the number of trees a ticket draws on. Ladders in column order: A, B, C90, PM.

| Rung | Legs on today's tickets | NFL legs on those tickets | T2 cap per tree | Largest tree on those tickets (units / legs) |
|---|---|---|---|---|
| 100x | 45, 45, 57, 58 | 7, 10, 10, 5 | 3 units, 4 legs | 2/2, 2/2, 3/3, 2/2 |
| 250x | 59, 56, 77, 72 | 9, 13, 12, 5 | same | 2/2, 3/3, 3/3, 2/2 |
| 500x | 68, 76, 116, 103 | 16, 9, 14, 5 | same | 2/2, 2/2, 3/3, 2/2 |
| 1000x | 73, 88, 124, 114 | 17, 18, 18, 5 | same | 3/3, 3/3, 3/4, 2/2 |

Arithmetic from §4.4 for the NFL block alone, on rung legs with an 89% average hit rate:

| NFL floor units | Concentrated, 3 per tree | Spread, one per tree |
|---:|---:|---:|
| 3 | 73.9% | 71.5% |
| 6 | 54.6% | 51.1% |
| 9 | 40.3% | 36.5% |
| 12 | 29.8% | 26.1% |
| 18 | 16.2% | 13.3% |

Concentration buys 2 to 4 points of survival at equal leg count. The larger lever is the leg count itself: a block of 18 NFL floor legs survives 13% to 16% of the time before any other sport's legs are counted. These are base-rate numbers, not ask-based ones.

**Dabble 16-leg slips.** The builder accepts only NBA and NHL legs (`DABBLE_SPORTS = ('nba', 'nhl')`, `build_dabble16_v2.py:65`, as read by CLA-218), so every rule here is dormant for Dabble. If NFL props return:

- Exactly 16 legs; refill from the builder's backups after any removal.
- One leg per player (T1 applied strictly), at most 2 units per tree, no NO ceiling beside a floor in the same tree.
- Direction tags logged only (D0).
- Illustration from §4.4: 16 independent floors at 88.4% give a clean slip 14.0% of the time; four trees of four players give 0.641⁴ = 16.9%. Whether Dabble allows or reprices same-team groups was not checked.

---

## 6. Worked examples (pre-bet information only)

### 6.1 Today's direction rows for the six trees on tickets

| Tree | Listed starter | Window attempts | `dir_deep` | Tag | Starter changed |
|---|---|---:|---:|---|---|
| Jacksonville (at Dallas) | T. Lawrence | 321 | −0.494 | `DIR_SHORT` | Yes (returning) |
| Dallas | D. Prescott | 347 | −0.452 | `DIR_SHORT` | No |
| San Francisco (at Kansas City) | B. Purdy | 300 | +0.386 | `DIR_LONG` | No |
| Kansas City | P. Mahomes | 340 | +0.108 | `DIR_NONE` | No |
| Tennessee (at Las Vegas) | C. Ward | 335 | +0.011 | `DIR_NONE` | No |
| Las Vegas | F. Mendoza | 138 | null | `QB_NO_HISTORY` | No |

### 6.2 One leg through the rules

`KXNFLRECYDSPROT-26DEC27JACDAL-JACPWASHINGTON11-25`, YES, ask 0.91, model 0.908.

1. Standing check: YES player prop on a *PROT series. Pass.
2. D0: tree is Jacksonville, tag `DIR_SHORT`. Effect on the leg: none. On 799 comparable flagged floors the hit rate was 92.7% against 93.9% unflagged, interval −3.4 to +1.1 points.
3. Q3: `QB_LISTED_CHANGE` (Lawrence listed; the previous game's main passer was another quarterback). Tag only.
4. T2 on each ticket: Jacksonville tree holds at most 3 legs on 3 players. Pass.
5. E2: the leg is on 14 tickets. Over the one-ladder cap of 5. Shadow tag `LEG_COPIES_OVER_ONE_LADDER`.
6. E1: tickets holding the Jacksonville tree carry $49.01 of $80.88. Over one third. Shadow tag `TREE_SHARE_OVER_ONE_THIRD`.
7. Result: `action = NONE`. If E1 and E2 were live, 9 of the 14 copies would have gone to a different player in a different tree.

What that concentration means in plain terms: if this one leg misses, 14 of the 28 tickets lose whatever their other 40 to 120 legs do. At its ask that is a 9% event; at the roughly 6-point shortfall earlier briefs measured for protected floors under 96 cents it is nearer 15%.

### 6.3 Rung choice on a capped player

Today's tickets hold the same player at two rungs in four places: C. Lamb 40+ receiving yards (8 tickets) and 50+ (2); P. Washington 25+ (14) and 30+ (1); C. Ward 150+ passing yards (5) and 175+ (3); G. Kittle 20+ (1) and 25+ (1). I did not trace why the tighter rungs were chosen. The standing order is written for ceiling rungs; E3 applies the same logic to floor rungs. Under E3, when the safer rung is at its copy cap the next ticket takes a different player from a different tree, for example a Kansas City or San Francisco receiver for a ticket that would otherwise take Lamb 50+. It does not move up the same player's ladder: the two rungs fail together (same-player correlation 0.55), so the tighter rung adds price and almost no diversification.

### 6.4 A booster through B1

PM ladder, five tickets: NO Over 75 in Jacksonville at Dallas beside J. Meyers 2+ receptions and P. Washington 25+ receiving yards.

- Quarterback floor from that game on the ticket: none. First condition met.
- Receiver floors from that game: two. Second condition needs the rung 24+ points above the close. The receipt carries no closing total, so the tagger writes `NO_OVER_WITH_SAME_GAME_REC_FLOOR_DISTANCE_UNVERIFIED`.
- Fix for the audit: carry the closing total into the receipt so the distance can be computed.

### 6.5 The tagger's output on all 28 tickets

| Item | Count |
|---|---|
| Tickets / with NFL legs | 28 / 20 ($80.88 / $53.91) |
| NFL ticket-legs / distinct legs | 197 / 50 |
| Quarterback passing legs | 38 ticket-legs, 10 distinct |
| Receiver legs | 92, 26 |
| Rushing legs | 19, 5 |
| Spread, total, team total | 37, 7, 4 |
| YES player props on *PROT series | 149 of 149 |
| YES props under 96 cents | 149 of 149 (asks 0.85 to 0.94, mean 0.893) |
| Stored model probability under 85% / missing | 45 / 36 ticket-legs (20 / 9 distinct) |
| Tickets over the T2 caps | 0 |
| Tickets with a no-history quarterback's own floor | 9 |
| Trees over the E1 share | 4 of 6 |
| Trees with a leg over the E2 copy cap | 4 of 6 |

Two observations outside the topic that a pre-bet audit should see:

- **Price band.** CLA-269 and CLA-296 found protected YES floors under 96 cents hitting about 6 points below their ask on December 21–26, and 96 cents and up hitting 77 of 77. Every NFL prop on today's tickets is in the weaker band. Those findings rest on six dates.
- **The 90% tickets.** On the five C90 tickets the 15 distinct NFL player legs have asks of 0.90 to 0.94. Their stored model probabilities: 5 missing, 8 below 0.90 (for example C. Lamb 4+ receptions: ask 0.92, model 0.814; K. Allen 15+ receiving yards: ask 0.90, model 0.814), 2 at or above. The receipt's blended `rank_p` is below 0.90 on 7 of the 10 legs that have a model value. The floor appears to have been applied to the ask. I did not read the placer to confirm, and earlier briefs found the price better calibrated than the model on most leg types, so this may be intended. It is flagged because the runbook says to check the requested floor against leg probabilities as well as the ask.

---

## 7. Prototype

Builder-side order of checks, if the rules were ever promoted (pseudocode):

```
for cand in candidates_ranked_by_true_probability:        # ranking is unchanged
    if cand.is_yes_player_prop and not cand.is_prot:      continue      # standing order
    tree, unit = tree_key(cand), unit_key(cand)
    tag(cand, direction_row(tree))                        # D0-D2, Q1-Q3: tags only
    if tree:
        if unit not in ticket.units[tree] and len(ticket.units[tree]) >= 3:   skip(cand, "T2"); continue
        if ticket.legs[tree] >= 4:                                            skip(cand, "T2"); continue
        if cand.is_no_ceiling and ticket.has_yes_floor(tree):                 skip(cand, "T3"); continue
        if slate.share_with(tree, ticket) > 1/3:                              skip(cand, "E1"); continue
    if slate.copies[cand.ticker] >= ladder_size:                              skip(cand, "E2"); continue
    if cand.is_no_over_total:
        if ticket.has_qb_floor(cand.game):                                    skip(cand, "B1"); continue
        if ticket.has_receiver_floor(cand.game) and cand.rung < close + 24:   skip(cand, "B1"); continue
    ticket.add(cand)
# skip() never proposes a tighter rung on the same player; the loop moves to the next candidate (E3).
# Dabble: unit cap 2 per tree, one leg per player, stop at exactly 16, refill from backups.
```

Core of the tagger (Python; the full file is `CLA-313_scripts/cla313_leg_rules.py`, not executed here):

```python
UNIT_CAP, LEG_CAP, TREE_SHARE_CAP, COPY_CAP = 3, 4, 0.3334, 5
PROT_FLOOR, MODEL_P_FLAG = 0.96, 0.85
QB_SERIES = ("PASSYDS", "PASSCOMP", "PASSTDS", "PASSINT", "PASSATT")

def team_of(ticker):
    """Kalshi player code starts with the team code; the game code is away+home.
    Known fault: a five-letter game code with the two-letter team first (LVTEN) and a
    player initial matching the next letter (LVTTUCKER1) returns LVT. Production use
    should resolve against the game's two known team codes (parse_team_from_rows in the port)."""
    parts = ticker.split("-")
    game, code = parts[1][7:], (parts[2] if len(parts) > 2 else "")
    if len(code) < 2:
        return None
    if len(game) >= 5 and (game.startswith(code[:3]) or game.endswith(code[:3])):
        return code[:3]
    if game.startswith(code[:2]) or game.endswith(code[:2]):
        return code[:2]
    return None

def leg_class(series):
    if any(s in series for s in QB_SERIES): return "pass_qb"
    if "REC" in series:                     return "pass_rec"
    if "RSH" in series:                     return "rush"
    return {"KXNFLTOTAL": "game_total", "KXNFLSPREAD": "game_spread",
            "KXNFLTEAMTOTAL": "team_total"}.get(series, "other")

def leg_tags(leg, cls, row):
    """row: direction row for the leg's tree, or None. Returns tags; never an action."""
    tags, passing = [], cls in ("pass_qb", "pass_rec")
    prop = passing or cls == "rush"
    if passing:
        if row is None:                                      tags.append("DIR_NO_ROW")
        elif row["status"] == "NO_HISTORY":                  tags.append("QB_NO_HISTORY")
        elif "TWIN_SHORT_MISS_PROFILE_DEEP" in row["flags"]: tags.append("DIR_SHORT")
        elif "TWIN_LONG_MISS_PROFILE_DEEP" in row["flags"]:  tags.append("DIR_LONG")
        else:                                                tags.append("DIR_NONE")
    if row and row.get("starter_changed") is True:           tags.append("QB_LISTED_CHANGE")
    if cls == "pass_qb" and row and row["status"] == "NO_HISTORY":
        tags.append("QB_OWN_LEG_NO_HISTORY")
    is_prot = leg["series"].endswith("PROT")
    if leg["side"] == "yes" and prop and not is_prot:        tags.append("YES_PROP_NOT_PROT")
    if leg["side"] == "yes" and is_prot and leg["ask"] < PROT_FLOOR:
        tags.append("PROT_BELOW_96C")
    if prop and leg.get("model_p") is None:                  tags.append("MODEL_P_MISSING")
    elif leg.get("model_p") is not None and leg["model_p"] < MODEL_P_FLAG:
        tags.append("MODEL_P_BELOW_85")
    return tags

def ticket_tags(legs):
    """legs: tagged leg rows of one ticket."""
    trees = {}
    for l in legs:
        if l["tree"]:
            t = trees.setdefault(l["tree"], {"legs": 0, "units": set()})
            t["legs"] += 1; t["units"].add(l["unit"])
    no_over_games = {l["game_key"] for l in legs if l["cls"] == "game_total" and l["side"] == "no"}
    tags = []
    if any(len(t["units"]) > UNIT_CAP for t in trees.values()): tags.append("TREE_UNITS_OVER_3")
    if any(t["legs"] > LEG_CAP for t in trees.values()):        tags.append("TREE_LEGS_OVER_4")
    if any(l["cls"] == "pass_qb" and l["game_key"] in no_over_games for l in legs):
        tags.append("NO_OVER_WITH_SAME_GAME_QB_FLOOR")
    if any(l["cls"] == "pass_rec" and l["game_key"] in no_over_games for l in legs):
        tags.append("NO_OVER_WITH_SAME_GAME_REC_FLOOR_DISTANCE_UNVERIFIED")
    return tags
```

The `jq` program that produced today's shadow files is `b2_d27_shadow_tagger.jq`; it is the specification if the two ever disagree.

---

## 8. Shadow-output schema

Three JSON-lines files per slate, written beside the receipts by a research job, read by nothing in production.

**`cla313.leg.v1`** — one row per ticket-leg.

| Field | Type | Meaning |
|---|---|---|
| `slate_date`, `ticket`, `ticker`, `side`, `series` | string | Identity |
| `cls` | string | `pass_qb`, `pass_rec`, `rush`, `game_total`, `game_spread`, `team_total`, `other` |
| `game_key`, `team`, `tree`, `unit` | string or null | Tree and unit keys; null for game-level legs |
| `ask`, `model_p` | number or null | Pre-bet quote and stored model probability |
| `is_prot` | bool | Series ends in `PROT` |
| `dir_status`, `qb`, `starter_changed`, `window_attempts` | from the direction row, or null | |
| `tags` | list | Section 5 tags; the first tag of a passing leg is always its direction tag |
| `action` | string | Always `NONE` |
| `leg_adjust_pp`, `stake_change_usd` | number | Always 0 |

**`cla313.ticket.v1`** — one row per ticket: `stake_usd`, `nfl_legs`, `trees` (list of `{tree, legs, units}`), `max_units_tree`, `max_legs_tree`, counts of tagged legs, `tags`, `action = NONE`, `stake_change_usd = 0`.

**`cla313.slate.v1`** — one row per tree per slate: `qb`, `dir_tag`, `starter_changed`, `tickets`, `slate_tickets`, `stake_usd`, `slate_stake_usd`, `share_of_slate_stake`, `uniq_legs`, `units`, `max_leg_copies`, `tags`, `action = NONE`.

Real rows from today's files:

```json
{"schema":"cla313.leg.v1","slate_date":"2026-12-27","ticket":"D27_PM_PROT_1000X","ticker":"KXNFLRECYDSPROT-26DEC27JACDAL-JACPWASHINGTON11-25","side":"yes","series":"KXNFLRECYDSPROT","cls":"pass_rec","game_key":"26DEC27JACDAL","team":"JAC","tree":"26DEC27JACDAL|JAC","unit":"JACPWASHINGTON11","ask":0.91,"model_p":0.9082,"is_prot":true,"dir_status":"OK_TWIN_ONLY","qb":"T.Lawrence","starter_changed":true,"window_attempts":321,"tags":["DIR_SHORT","QB_LISTED_CHANGE","PROT_BELOW_96C"],"action":"NONE","leg_adjust_pp":0,"stake_change_usd":0}
{"schema":"cla313.ticket.v1","slate_date":"2026-12-27","ticket":"D27_PM_PROT_1000X","stake_usd":2.3777,"nfl_legs":5,"trees":[{"tree":"26DEC27JACDAL|JAC","legs":2,"units":2}],"max_units_tree":2,"max_legs_tree":2,"n_prot_below_96c":2,"n_dir_short":2,"n_dir_long":0,"n_qb_no_history":0,"n_model_p_below_85":0,"n_model_p_missing":0,"tags":["NO_OVER_WITH_SAME_GAME_REC_FLOOR_DISTANCE_UNVERIFIED"],"action":"NONE","stake_change_usd":0}
{"schema":"cla313.slate.v1","slate_date":"2026-12-27","tree":"26DEC27JACDAL|JAC","qb":"T.Lawrence","dir_tag":"DIR_SHORT","starter_changed":true,"tickets":18,"slate_tickets":28,"stake_usd":49.01,"slate_stake_usd":80.88,"share_of_slate_stake":0.606,"uniq_legs":5,"units":3,"max_leg_copies":14,"tags":["TREE_SHARE_OVER_ONE_THIRD","LEG_COPIES_OVER_ONE_LADDER"],"action":"NONE"}
```

---

## 9. Pre-bet audit and post-mortem use

**Pre-bet (shadow).** Run the tagger on the candidate tickets of a slate before placement and print the slate table (§6.5 layout). Nothing blocks. The audit's status must not change because of these rows; a missing direction file is not `UNVERIFIED`.

**Post-mortem.** Once results for a slate are released for research:

1. Join leg rows to grades and tabulate hit rate against ask by direction tag and by quarterback tag.
2. For each tree, record legs, units, misses, and whether the misses came on one unit or several (tests T1).
3. For each slate, record the share of tickets and dollars that died on their largest tree (tests E1 and E2).
4. For every NO Over booster, record the same-game floors and both outcomes (tests B1).

**Registered before any December 27 result was opened.** 130 passing ticket-legs on 36 distinct legs: `DIR_SHORT` 11 distinct legs, `DIR_LONG` 7, `DIR_NONE` 12, `QB_NO_HISTORY` 6. Under D0 the expectation is no difference between groups in hit rate relative to ask. Eleven against twelve legs from three games cannot confirm or refute that; the rows are stored so they can be pooled with later slates.

---

## 10. Promotion criteria

Nothing changes a live ticket, a Dabble slip or model code until Blaine has seen it and said yes. The standing bar applies to anything that changes which legs are taken: a forward, out-of-sample, cluster-robust t of 3.0 or more, an entry in the multiple-testing ledger, a paper test on single contracts, and the December 28–February 25 holdout left untouched until the end.

| Rule | What it would need | Kill rule |
|---|---|---|
| D0–D2 (direction) | Stays "no action" unless a charted source appears and passes CLA-218 §8: two seasons of pre-kickoff labels, persistence of 0.35+, a Brier gain with the interval below zero in every test season, a 3.0-point flagged gap on 500+ legs, and a win against the fresh mid on 300+ real legs from 30+ games | Drop the stand-in tags at week 8 of 2027 if no label source exists (CLA-218) |
| Q1, Q3 (quarterback tags) | A listed-starter archive covering 200+ team-games; then receiver receiving-yards floors behind a flagged quarterback at least 3.0 points below unflagged, t ≤ −3.0 clustered by week, on 400+ flagged legs, same sign in both halves | If the gap is inside ±1.0 point after 400 flagged legs, drop the tag |
| Q2 (no-history quarterback's own floor) | 150+ graded real legs of this type from 25+ quarterbacks; hit rate against ask within 2 points and interval excluding −5 | If such legs hit 5+ points under ask with t ≤ −3.0, propose a veto to Blaine |
| T2, T4 (structure) | On real graded tickets, 150+ trees with 3+ legs: tree-clean rate at or above the product of fresh mids. T2 may then become an audit warning | If clean rate is below the product by 3+ points (t ≤ −3.0), stacking is costing accuracy and T4 is withdrawn |
| T3 | Already implied by a standing order; no promotion needed | — |
| B1 (booster independence) | 300+ real pairs of NO Over tail total with a same-game quarterback floor, both priced: both-hit rate below the product of mids with t ≤ −3.0 | If the both-hit rate is at or above the product after 300 pairs, drop B1 |
| E1, E2 (dollar caps) | A policy decision by Blaine, informed by 15+ NFL slates of shadow rows showing the share of slate dollars lost on the single largest tree with and without the cap. These are not edge claims and no t-statistic applies | Withdrawn on Blaine's say |

No rule in this brief is a candidate for live use today.

---

## 11. What was verified, what was not, and limits

**Verified in this session**

- Every number in sections 4 to 6, from the saved `jq` programs and the files listed in section 12.
- The tagger ran on all 28 receipts; all 197 NFL ticket-legs were classified, and the only legs without a team are the two game totals, as intended.
- A team-code parsing fault in my first pass (a San Francisco player whose name starts with K matched the letters of "SFKC") was found and fixed before the shadow files were written; the fixed parse is the one in section 7.
- A helper session re-ran the tagger program from its saved file and got byte-identical output, on the original receipts and on slimmed fixtures.

**Known faults in the tagger as written (found by the helper's read-through; none occurred today)**

- The team parse is still wrong for a five-letter game code with the two-letter team first, when the player's first initial matches the other team's first letter (`LVTEN` with `LVTTUCKER1` gives `LVT`). Such a leg would get `DIR_NO_ROW` and its own one-leg tree, understating tree counts and shares. Today's codes (`JACDAL`, `SFKC`, `TENLV`) are unaffected; all 130 passing legs resolved to the six expected teams. The older-parse programs behind §4.8 have no guard at all; their tree list was checked by eye.
- `YES_PROP_NOT_PROT` checks passing and rushing props only. A YES touchdown-scorer prop on a non-PROT series would pass untagged. The audit's own *PROT check remains the authority.
- `PROT_BELOW_96C` also fires when the ask is missing.
- The two NO Over tags count any quarterback leg in the game (passing touchdowns included) and do not test the leg's side. The evidence in §4.6 covers passing-yards and completions floors only.
- A series combining rushing and receiving would be classed as a receiver leg.
- Flag cut points in the panel are floor-index percentiles, not the interpolated percentiles CLA-218 used, so flag membership can differ slightly from CLA-218 §5.5. The flag describes the previous game's main passer, as in the CLA-218 backtest, not a listed starter.

**Not verified**

- Miss direction itself. No source exists on disk; I had no web access. Everything under "direction" is a test of a stand-in whose link to real direction is unmeasured (CLA-218 §5.6).
- How the placer applies a probability floor, why tighter rungs were chosen on four players, and the closing totals for today's games.
- Whether Dabble permits or reprices same-team groups.
- The Python port: written by a helper session, never executed here.
- Any December 27 outcome.

**Limits**

- **Rung legs, not prices.** Probabilities are class base rates. A correlation measured against a base rate includes anything a price would already know about the game (weather, a weak offense), so the pair correlations in §4.3 are upper bounds on what remains after pricing. The near-zero receiver-to-receiver figure suggests that shared, predictable game-level variation is small for floors, which limits this concern but does not remove it.
- **Standard errors for correlations** are game-clustered linear approximations that treat the denominators as fixed.
- **"Expected if independent"** uses base rates; in pair-weighted samples the realized hit rate differs from the base rate by up to a point, so read the correlation column rather than small gaps between observed and expected.
- **Simulated tickets** have 3 to 5 legs. Real tickets have 38 to 129. The structure results carry over leg by leg; the ticket-level percentages do not.
- **The quarterback tests** condition on the weekly file's main passer. The "thin" and "unsettled" groups are defined from the previous game, not from a listing, because no archive of listings exists.
- **Real-ticket table**: eight team-games, includes in-play legs and cash-outs counted as wins.
- **E1 and E2 thresholds** (one third, one ladder) are judgments at the edge of the evidence, not estimates.
- All arithmetic is `jq`; there was no independent re-implementation.

---

## 12. Files

All under `research/claude_architect/reports/CLA-313_scripts/`.

| File | Rows | Content |
|---|---:|---|
| `panel.jsonl` | 65,467 | Walk-forward legs 2022–2026 with base-rate probability, game, team, player, stand-in value and flag |
| `pair_corr.jsonl` | 12 | Pair-type correlations (§4.3) |
| `floor_tail_corr.jsonl` | 14 | Floors against tail-total legs (§4.6) |
| `qb_stability_eval.jsonl` | 4 | Thin and unsettled quarterback tests (§4.7) |
| `shadow_legs_2026-12-27.jsonl` | 197 | Leg rows for today's tickets (ungraded) |
| `shadow_tickets_2026-12-27.jsonl` | 20 | Ticket rows |
| `shadow_slate_2026-12-27.jsonl` | 6 | Tree rows |
| `shadow_d27_all.json` | 1 | The three row sets in one object |
| 14 `.jq` files, `README.md` | | The programs, command shapes, golden outputs and numbered notes on faults and behaviours |
| `cla313_leg_rules.py`, `test_cla313_leg_rules.py` | | Python port of the tagger and 50 tests; not executed |
| `fixtures/` | | Slim pre-bet receipts (28), slim direction rows (20) and the expected tagger output |
