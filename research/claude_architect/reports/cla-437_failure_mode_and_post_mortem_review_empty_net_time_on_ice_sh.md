# CLA-437 — Failure-Mode and Post-Mortem Review: Empty-Net Time-on-Ice Share (NHL-10)

**Author:** Claude Architect, worker 7 (Devon builds, Maya audits in §9)  
**Written:** December 27, 2026, 10:16–10:45 PM PT  
**Status:** Research and shadow only. No bets, RFQs, production edits, daemon restarts, database opens or commits.  
**Holdout:** Every ticket with any leg dated December 27, 2026 or later was dropped before any outcome field was read. No December 27+ result is used.  
**Scope:** NHL only (one of the six core sports). Every empty-net mechanism studied here is NHL-specific.  
**Scripts and extracts:** `research/claude_architect/reports/CLA-437_scripts/` (README has every program, the golden values and the traps).

This is the fourth brief on catalog row NHL-10, after CLA-158 (walk-forward: pre-game feature rejected), CLA-248 (prototype: shadow feed, forward day null) and CLA-343 (leg rules: empty-net share log-only, NO over-1.5 spread veto, exposure caps). This brief asks a narrower question. Looking back over settled tickets, which misses were caused by empty-net or six-on-five goals? Which wins depended on them? And would any rule we can apply before the bet have raised ticket hit rates?

---

## 1. Summary

1. **The settled sample.** 259 graded Kalshi tickets from October 13 to December 26 carry at least one NHL leg: $518.36 staked, 4 winners. They hold 9,191 legs, 3,754 of them NHL. Re-grading from the box score matches the ledger on 3,677 of 3,685 graded NHL legs.
2. **How much empty-net goals cost us.** Of 564 missed NHL leg instances, 68 (12.1%) lose only because of an empty-net goal. Adding six-on-five goals (the leg's own team had pulled its goalie) raises that to 93 (16.5%). On unique legs it is 32 and 39 of 314 misses (10.2% and 12.4%). Only 12 hit instances (16 with six-on-five) needed a pulled-goalie goal to win. All of those were YES totals, YES team totals or YES points floors.
3. **Even removing every empty-net goal saves almost nothing.** Under that oracle, only 2 of 255 losing tickets become winners: `…XTUJK3VX7` ($0.99 stake, $58.13 max payout) and `…I3VUA7QYZ` ($2.50 stake, $26.39). Removing six-on-five goals as well adds one more (`…NT3KPVT2E`). No winning ticket depended on an empty-net goal. The tickets lose to their size: 158 of 259 had 5 or more misses.
4. **70% of the cost sat on legs that are now banned.** Player NO ceilings carry 65 of the 93 pulled-goalie miss instances (points 36, assists 18, goals 11). The December 27 standing orders already ban player NO ceilings.
5. **The remaining live exposure is NO spreads at over 1.5 and over 2.5.** Pulled-goalie goals caused 12 of their 35 unique misses (34%) and 20 of 53 instances (38%). Of the 17 misses where the margin landed exactly on the rung, 12 needed an empty-net goal. On the 64 legs with an ask they hit 71.9% against an 80.7c ask (−8.9 ± 5.6 pp, game-clustered z −1.6). A walk-forward haircut barely changes Brier (0.2082 → 0.2066, t 0.31). The same class made up 35 of the 43 NHL legs on the December 27 tickets (CLA-343, pre-bet fields only).
6. **Moving to the looser rung helps in this sample.** If we take the same placed games and step each NO spread up one rung, over-2.5 legs go from 76.6% to 92.2% (over 3.5) and over-1.5 legs from 69.2% to 80.0%. The 10 placed NO legs at over 3.5 or higher went 10 of 10 against a 0.90 mean ask. At ticket level the step-up cuts misses on the 77 touched tickets from 486 to 457 and flips one ticket. Dropping NO spreads instead flips none.
7. **No rule built on empty-net exposure raises ticket hit rates.** We tested ten removal rules and two rung changes. The only flips come from removing hundreds of legs. A placebo that removes the same kind of legs on the other teams flips about as many, and the removed legs hit at their ask either way. NO ceilings on favourites' skaters show no empty-net penalty against the ask: +1.3 ± 3.2 pp on 301 legs (§4.3).
8. **On the winning side, empty-net goals help floors and should not be penalised.** Among skaters with 15+ minutes, pulled-goalie points made 4.8–7.8% of 1+ point games and 12–19% of 2+ point games. Any "empty-net volatility" haircut on `*PROT` YES floors or low YES totals would cut winners.
9. **Shipped (shadow only):** a post-mortem tagger (`cla437.pm.v1`: each miss tagged `EN_FOR`, `SIX_ON_FIVE` or `NONE`) and a pre-bet tagger (`cla437.leg.v1`, `cla437.ticket.v1`). The pre-bet tagger warns on NO over-2.5 spreads and prints an estimated over-3.5 price, vetoes NO over-1.5 spreads (CLA-343's veto), flags empty-net clusters and caps reuse. Prototype: `cla437_en_postmortem.py` (written, not run). Nothing is promoted. 34 looks go to the multiple-testing ledger (§8).

---

## 2. Data and joins

| Source | Use | Coverage |
|---|---|---|
| `data/real_kalshi_combos.jsonl` `leg_grades` rows | Settled tickets, leg outcomes, side asks | 259 NHL-touching tickets, Oct 13–Dec 26 |
| Same file, placement rows | Ticket cost and max payout | Cost on 259 of 259; max payout on 142 (estimated for the other 117 as cost ÷ product of asks) |
| `CLA-343_scripts/g343.jsonl` | Final score, empty-net goals by side, pulled-goalie seconds | 611 games, Sep 29–Dec 26 |
| `CLA-089_scripts/nhl_pg.jsonl` | Per-skater empty-net-for and six-on-five goals and assists from NHL play-by-play | 21,600 skater-games, to Dec 22 |
| `CLA-248_scripts/stage1b_box_states.jsonl` + `stage1c_espn_goals.jsonl` | Box names and stats; ESPN goal list for Dec 26 (empty-net label; six-on-five by clock rule) | 611 games; 11 of 11 Dec 26 games |
| `CLA-339_scripts/gm339.jsonl` | No-vig closing moneyline `ph` (favourite tag) | 317 games |

**Join.** Kalshi player tokens look like `COLCMAKAR8`: team code, first initial, surname, then the jersey number. We matched them to box names ("C. Makar") on game key + team + initial + surname letters. Kalshi team codes differ from NHL codes in four cases: NJ, TB, LA, SJ. Results: 66 legs did not join and 1 was ambiguous. Of the rest, 3,677 of 3,685 graded legs re-grade from the box exactly as the ledger, and the 8 that disagree are excluded from attribution. Game-line legs use the realised margin or score. Empty-net goals are always scored by the leading team, so removing them never changes the winner.

**Definitions.**
- `en`: the part of the leg's stat that came with the opposing goalie pulled. For game lines, the empty-net goals that moved the margin or total.
- `x6`: the part that came with the leg's own goalie pulled (six-on-five). For game lines it is always 0; the six-on-five goal is a normal goal against an occupied net.
- A miss is **EN-caused** if the leg would hit with the empty-net part removed. It is **PG-caused** if it would hit with both pulled-goalie parts removed.
- A hit is **EN-made** or **PG-made** in the mirror sense.
- **Ticket flip (removal rule):** the ticket lost, every kept leg hit, at least 2 legs remain and the rule removed at least one leg. A flip pays max payout × product of the removed legs' asks.

---

## 3. Where empty-net goals hurt: attribution by leg class

### 3.1 Ticket-leg instances (what the tickets actually carried)

| Class | Legs | Misses | EN-caused | PG-caused | EN-made hits | PG-made hits | Mean ask |
|---|---:|---:|---:|---:|---:|---:|---:|
| Points NO (ceiling) | 1,687 | 249 | 30 | 36 | 0 | 0 | 0.841 |
| Goals NO | 999 | 106 | 4 | 11 | 0 | 0 | 0.896 |
| Assists NO | 256 | 38 | 6 | 18 | 0 | 0 | 0.915 |
| Points YES (floor) | 114 | 37 | 0 | 0 | 0 | 4 | 0.613 |
| Spread NO | 231 | 53 | **20** | **20** | 0 | 0 | 0.831 |
| Total NO | 162 | 26 | 7 | 7 | 0 | 0 | 0.852 |
| Total YES | 100 | 11 | 0 | 0 | 9 | 9 | 0.851 |
| Team total NO / YES | 12 / 17 | 1 / 3 | 1 / 0 | 1 / 0 | 0 / 3 | 0 / 3 | 0.82 / 0.86 |
| Moneyline YES / NO | 92 / 5 | 38 / 0 | 0 | 0 | 0 | 0 | 0.72 / 0.83 |
| Goals YES | 2 | 2 | 0 | 0 | 0 | 0 | 0.035 |
| **All NHL** | **3,677** | **564** | **68** | **93** | **12** | **16** | 0.853 |

### 3.2 Unique legs (ticker + side)

| Class | Legs | Misses | PG-caused | Share of misses |
|---|---:|---:|---:|---:|
| Spread NO | 139 | 35 | 12 | **34%** |
| Assists NO | 99 | 13 | 4 | 31% |
| Total NO | 91 | 17 | 4 | 24% |
| Points NO | 861 | 126 | 13 | 10% |
| Goals NO | 487 | 61 | 5 | 8% |
| Team total NO | 7 | 1 | 1 | — |
| **All** | **1,890** | **314** | **39** (EN only: 32) | 12.4% |

Empty-net goals do the most damage on NO margin legs, which is what CLA-343 predicted structurally (it found that 38% of 3+ goal margins needed an empty-net goal). Assists NO legs take the most six-on-five damage: 12 of their 18 PG-caused instances come from six-on-five. The extra attacker turns the trailing team's defencemen and first power-play unit into assist sources. One game shows it: on December 11 (NYR at DET), Faulk (NO goal), Raymond (NO 2+ assists) and Seider (NO 2+ assists) all lost at six-on-five, costing 19 ticket-leg instances on 11 tickets.

### 3.3 Reuse multiplies the cost

The 39 unique PG-caused misses appear 93 times on tickets. The worst cases:

| Leg | Ask | Tickets | Stat | EN / x6 part |
|---|---:|---:|---|---|
| `KXNHLPTS-26DEC03WSHEDM-EDMCMCDAVID97-3` NO | 0.76 | 13 | 3 pts | 1 / 0 |
| `KXNHLGOAL-26DEC11NYRDET-DETJFAULK72-1` NO | 0.90 | 7 | 1 g | 0 / 1 |
| `KXNHLSPREAD-26DEC21CARVGK-VGK3` NO | 0.88 | 7 | margin 3 | 1 / 0 |
| `KXNHLAST-26DEC11NYRDET-DETLRAYMOND23-2` NO | 0.88 | 6 | 2 a | 0 / 1 |
| `KXNHLAST-26DEC11NYRDET-DETMSEIDER53-2` NO | 0.91 | 6 | 2 a | 0 / 1 |

Eight tickets lost two or three legs to pulled-goalie goals in the same game. A single empty-net goal by team T can beat a NO spread on T, NO ceilings on T's skaters and a NO game total all at once. That correlation is invisible to a per-leg price check.

---

## 4. Calibration of the exposed classes against the ask

All numbers use unique legs with an ask. Errors are game-clustered. Date blocks: B1 to Nov 15, B2 Nov 21–Dec 2, B3 Dec 3–15, B4 Dec 16–26.

### 4.1 NO spreads

| Cell | n (all) | Hit (all) | n (ask) | Hit | Ask | Gap ± SE | z | Blocks (n: gap) | PG-caused misses |
|---|---:|---:|---:|---:|---:|---:|---:|---|---:|
| NO over 1.5 (k=2) | 65 | 69.2% | 18 | 66.7% | 0.775 | −10.8 ± 8.8 | −1.24 | B1 1: +19, B3 2: +9, B4 15: −15.5 | 6 of 20 |
| NO over 2.5 (k=3) | 64 | 76.6% | 46 | 73.9% | 0.820 | −8.1 ± 6.5 | −1.24 | 22: −12.1, 7: +5.0, 3: +10.3, 14: −12.3 | 6 of 15 |
| **k ≤ 3 pooled** | 129 | 72.9% | 64 | 71.9% | 0.807 | **−8.9 ± 5.6** | −1.59 | | 12 of 35 |
| NO over 3.5 or looser (k ≥ 4) | 10 | 100% | 9 | 100% | 0.900 | +10.0 ± 2.4 | (4.22, n 9) | B3 2, B4 7 | 0 of 0 |
| k=3, team is favourite (pf ≥ 0.55) | 24 | 70.8% | 19 | 73.7% | 0.777 | −4.0 ± 10.2 | −0.39 | | 5 of 7 |
| k=3, team not favourite | 24 | 79.2% | 19 | 78.9% | 0.847 | −5.7 ± 9.0 | −0.64 | | 0 of 5 |

Read across the rows:
- When the NO over 2.5 is on a favourite, empty-net goals cause almost every miss (5 of 7). When it is on a non-favourite, they cause none. The ask already charges favourites more (0.777 against 0.847), so the empty-net cost is largely priced. Both cells trail the ask by similar amounts.
- The pooled shortfall (−8.9 pp) agrees with CLA-343's independent sample of 67 settled NO-spread contracts (−5.6 ± 5.2). It flips sign across date blocks, and neither sample reaches |z| 2.

**Walk-forward haircut (A6).** We sorted the 46 legs by date. Each date with at least 15 earlier legs got the shrunk mean residual of those earlier legs as a shift. Brier moved from 0.2082 (ask) to 0.2066: a gain of 0.0016, game-clustered t 0.31. The learned shift grew from −0.041 to −0.065. The direction is stable but the sample is far too small, so this is not promotable.

### 4.2 Same legs, looser rung (two-sided, A5)

The realised margins of the 129 placed NO-spread games let us grade the same leg at a looser rung:

| Placed rung | Legs | Hit at placed rung | Hit one rung looser | Hit two rungs looser |
|---|---:|---:|---:|---:|
| NO over 1.5 | 65 | 45 (69.2%) | 52 (80.0%) | 59 (90.8%) |
| NO over 2.5 | 64 | 49 (76.6%) | 59 (92.2%) | 62 (96.9%) |

League base rates over 611 games: a team wins by 2+ in 28.9% of team-games, by 3+ in 19.9% and by 4+ in 8.5%. So NO over 2.5 is an 80% leg on average and NO over 3.5 a 91.5% leg. The over-3.5 rung sits in the 85–90%+ band the research priority asks for, and the over-2.5 rung does not. Of the 35 missed legs, 17 missed by exactly the rung, and 12 of those 17 needed an empty-net goal. The empty-net goal is the "one more goal" that beats the narrow rung. The looser rung absorbs it in 9 of 10 cases in this sample.

What we cannot yet answer: the over-3.5 ask at placement time. The settled sample holds only 9 such asks (mean 0.90, 9 of 9 hit). At ticket level (A5) we priced the looser rung by scaling the NO-side complement by the league exceedance ratio (0.688 for 2→3, 0.428 for 3→4). On that basis:

| Mode | Tickets touched | Misses on touched tickets | Winners | New winner (est. payout) | Payout change on existing winners |
|---|---:|---:|---:|---|---:|
| Actual | 77 | 486 | 4 | — | — |
| One rung looser | 77 | 457 | 5 | `…I3VUA7QYZ` ($14.80, against $26.39 at the placed rungs) | −$0.28 |
| All to over 3.5 | 77 | 450 | 5 | `…I3VUA7QYZ` ($8.34) | −$0.28 |

### 4.3 Player ceilings (banned since December 27; for the record)

| Cell | n (ask) | Hit | Ask | Gap ± SE | z | PG-caused misses |
|---|---:|---:|---:|---:|---:|---:|
| Points NO, all | 808 | 86.4% | 0.848 | +1.6 ± 1.5 | 1.07 | 13 of 126 |
| Points NO, favourite skaters (pf ≥ 0.55) | 301 | 84.4% | 0.830 | +1.3 ± 3.2 | 0.42 | 2 of 47 |
| Points NO, pick'em (0.45–0.55) | 217 | 85.3% | 0.852 | +0.1 ± 2.1 | 0.04 | 6 of 32 |
| Points NO, underdog skaters (< 0.45) | 238 | 89.9% | 0.853 | +4.6 ± 1.9 | 2.39 | 1 of 24 |
| Goals NO, favourite / other | 62 / 55 | 91.9% / 87.3% | 0.875 / 0.885 | +4.5 / −1.2 | 1.21 / −0.29 | 2 / 0 |
| Assists NO | 68 | 85.3% | 0.913 | −6.0 ± 3.6 | −1.68 | 4 of 13 |

The catalog hypothesis predicted that favourites' skaters would lose NO ceilings to empty-net points. They did not underperform the ask, so the market prices the empty-net upside. The underdog cell (+4.6, z 2.4) matches the team-strength pattern that CLA-120, CLA-150, CLA-158 and CLA-248 saw fade by date block. It is not an empty-net effect: only 1 of its 24 misses is PG-caused. Assists NO legs (−6.0) are the one ceiling class where six-on-five plausibly matters. That is moot under the ban.

### 4.4 Totals, team totals and floors

| Cell | n (ask) | Hit | Ask | Gap | z | Note |
|---|---:|---:|---:|---:|---:|---|
| Total NO, over 7.5–8.5 (k 8–9) | 47 | 78.7% | 0.811 | −2.4 | −0.37 | 3 of 14 misses PG-caused |
| Total NO, over 9.5+ (k ≥ 10, tail booster) | 21 | 90.5% | 0.901 | +0.3 | 0.05 | 1 of 3 misses PG-caused; CLA-158 found empty-net goals null for Over 9.5 |
| Total YES, over 3.5–4.5 (k 4–5) | 48 | 91.7% | 0.856 | +6.0 ± 4.0 | 1.51 | Passed winners: 4 of 49 YES-total hits were EN-made |
| Team totals (all) | 10 | 80.0% | 0.848 | −4.8 | −0.42 | Too few |
| Points YES (floors; none were `*PROT` NHL markets) | 49 | 61.2% | 0.605 | +0.7 | 0.12 | 4 of 48 hits PG-made |

**Floors in the box population (A7, descriptive).** We counted skater-games with 15+ minutes of realised TOI. This is a population filter for description only; it is not a pre-bet feature.

| Team (no-vig win prob) | Games | 1+ pts | 1+ made by EN / x6 | 2+ pts | 2+ PG-made | 3+ pts | 3+ PG-made |
|---|---:|---:|---:|---:|---:|---:|---:|
| ≥ 0.60 | 1,253 | 618 (49.3%) | 23 / 11 (5.5%) | 213 | 27 (12.7%) | 54 | 14 |
| 0.50–0.60 | 2,202 | 956 (43.4%) | 35 / 18 (5.5%) | 309 | 37 (12.0%) | 86 | 25 |
| 0.40–0.50 | 2,159 | 854 (39.6%) | 14 / 27 (4.8%) | 234 | 28 (12.0%) | 54 | 21 |
| < 0.40 | 1,252 | 446 (35.6%) | 17 / 18 (7.8%) | 106 | 20 (18.9%) | 14 | 4 |

Pulled-goalie points push YES floors over the line about 5% of the time at 1+. Underdogs get theirs mostly at six-on-five, favourites mostly into an empty net. This is the "passed winner" side of the ledger. A rule that discounts floors for empty-net volatility would remove real hits. CLA-158 found that tilting the production pmf by empty-net exposure was Brier-neutral (−0.000003 ± 0.000006 on 90%+ legs). Leave floors alone.

### 4.5 Dabble 16-leg slips

There are no new graded Dabble NHL legs after CLA-158's pass. On 380 graded Dabble NHL legs, pulled-goalie points flipped 2.4% of "less" legs and 3.3% of "more" legs, with no tercile gradient by empty-net exposure (`CLA-158_scripts/res_T9_dabble.json`). On a 16-leg slip with about 4 NHL "less" legs, that is roughly 0.1 expected empty-net-flipped legs per slip. No change to the 16-leg build.

---

## 5. Ticket counterfactuals: leg-removal rules (A4)

These are pre-bet rules: each uses only the ticker, side, rung and the closing-moneyline favourite tag. "Removed hit/miss" counts ticket-leg instances.

| Rule | Tickets touched | Removed hit / miss | of which PG-caused | Removed-leg hit vs ask | Flips | Flip payout | Winners touched (payout lost) |
|---|---:|---:|---:|---|---:|---:|---|
| R1 NO spread over 2.5 | 56 | 92 / 30 | 13 | 74.5% vs 82.5c | 0 | $0 | 1 ($0.45) |
| R2 NO spread over 1.5 and 2.5 | 77 | 153 / 53 | 20 | 73.4% vs 82.0c | 0 | $0 | 1 ($0.45) |
| R3 R2 on favourites only | 28 | 34 / 15 | 8 | 71.1% vs 76.8c | 0 | $0 | 1 ($0.45) |
| R5 all player NO ceilings (now a standing order) | 170 | 2,571 / 407 | 73 | 86.6% vs 86.2c | 16 | $72.91 | 2 ($26.66) |
| R6 player NO ceilings on favourites | 131 | 775 / 131 | 25 | 85.9% vs 85.0c | 5 | $140.08 | 0 |
| R6b placebo: player NO ceilings on non-favourites | 136 | 1,014 / 164 | 33 | 85.5% vs 85.6c | 4 | $10.46 | 1 ($0.67) |
| R7 NO game total over 8.5 or tighter | 42 | 75 / 23 | 6 | 75.3% vs 80.4c | 0 | $0 | 1 ($0.45) |
| R8a one EN-harmed NO leg per (game, team) | 140 | 1,392 / 239 | 51 | 85.4% vs 86.8c | 4 | $43.33 | 1 ($22.90) |
| R8b one EN-harmed NO leg per game | 169 | 1,917 / 322 | 69 | 85.8% vs 86.4c | 7 | $39.47 | 3 ($25.73) |
| R9 player NO on a team whose NO spread is on the ticket | 29 | 110 / 18 | 5 | 85.4% vs 89.3c | 0 | $0 | 0 |

Reading:
- **Game-line rules (R1–R3, R7) flip no tickets.** The removed legs are genuinely worse than their asks (−5 to −9 pp). But every ticket that carries them has other misses. The removal moves 3–4 tickets to one miss and wins nothing.
- **Player-ceiling rules flip tickets only by deleting hundreds of legs.** The removed legs hit at their ask (86.6 against 86.2; 85.9 against 85.0), so the flips are a mechanical effect of shrinking the ticket, not selection.
- **R6's $140.08 rests on one ticket.** `…XTUJK3VX7` contributes most of it: Lehkonen NO 2+ points on the favourite, lost to an empty-net point. Its placebo R6b flips four tickets for $10.46. The difference is one ticket, not a rule.
- **R5 is already in force.** It shows the December 27 ban costs about $27 of winner payout in this sample and would have flipped 16 small tickets. Those tickets would have needed replacement legs that we cannot simulate.
- **R9 removes legs that underperformed** (85.4 against 89.3c). When a NO spread on team T and NO ceilings on T's skaters share a ticket, the same empty-net goal can beat all of them. The sample is 18 misses; log it only.

---

## 6. Failure modes

We grouped the 39 unique PG-caused misses (93 instances) by mechanism, first match wins:

| Code | Mechanism | Unique | Instances | Status after the Dec 27 orders |
|---|---|---:|---:|---|
| FM-EN1 | Leader's empty-net goal turns a 1–2 goal win into a 2–3 goal win (NO spread at over 1.5 / 2.5) | 12 | 20 | **Live.** Shadow warn and rung switch (§7) |
| FM-EN2 | Leader's empty-net point pushes a skater's points, goals or assists ceiling over | 15 | 40 | Banned leg type |
| FM-X6 | Trailing team at six-on-five: a defenceman or PP1 skater gets the extra assist or goal | 7 | 25 | Banned leg type |
| FM-EN3 | Empty-net goal pushes a game total or team total NO over | 5 | 8 | Live; rare (4 of 17 unique total-NO misses); tail rungs (over 9.5) calibrated |
| FM-REUSE | One leg or game state on 6–13 tickets (McDavid NO 3+ on 13; DET six-on-five on 7) | — | (overlaps) | Live: exposure cap (CLA-343 C1/C2) |

There is no mode where a YES leg missed because of pulled-goalie play. Pulled-goalie states only add goals.

---

## 7. Fixes: specification (shadow only)

### 7.1 Pre-bet tagger `cla437.leg.v1` / `cla437.ticket.v1`

**Feature definitions** (all available before placement):
- `fam`, `team`, `rung` from the ticker (§2 reading). For spreads, `rung` = k means "team wins by k or more".
- `en_harm_team`: the team whose empty-net goal makes the leg lose.
  - NO spread on T → T. NO team total on T → T. NO player leg on a T skater → T. NO game total → `ANY`.
  - YES legs and moneylines → null.
- `pf`: no-vig pre-game win probability of `team`, captured before placement. Use the pool's sharp moneyline at the placement snapshot, not the close.
- `safer_rung_est`: estimated NO price at rung 4, `1 − (1 − ask) × P(margin ≥ 4) / P(margin ≥ k)`, with the frozen league table `P(≥2) 0.2889, P(≥3) 0.1989, P(≥4) 0.0851`. This is a placeholder. Replace it with the real over-3.5 ask from the book whenever the pool has it.

**Flags and verdicts:**

| Flag | Condition | Verdict |
|---|---|---|
| `EN_SPREAD_NARROW` | NO spread, rung ≤ 3 | k = 2: **VETO** (CLA-343 `W2_NO_ANCHOR`); k = 3: **WARN** + print `safer_rung_est` + "prefer rung 4 or a different game" |
| `PLAYER_NO_CEILING_BANNED` | NO points/goals/assists | VETO (standing order) |
| `YES_SPREAD` | YES spread | VETO (CLA-343) |
| `EN_REUSE_CAP` | Leg on > 10 tickets or > 25% of slate stake | WARN |
| `EN_CLUSTER` (ticket) | ≥ 2 legs on one ticket with the same (game, `en_harm_team`) | WARN |

The over-3.5 rung is the *safer* rung, so the switch never conflicts with the "never step to a tighter rung" order. If the over-3.5 leg is at its exposure cap, switch to a different game rather than dropping back to over 2.5.

**Pseudocode:**

```
for leg in slate_legs:
    fam, gk, team, k = parse_ticker(leg.ticker)
    flags = []
    if fam == SPREAD and leg.side == "no" and k <= 3:
        flags += ["EN_SPREAD_NARROW", f"SAFER_RUNG_EST_{1 - (1 - leg.ask) * P[4] / P[k]:.3f}"]
    if fam in {PTS, GOAL, AST} and leg.side == "no": flags += ["PLAYER_NO_CEILING_BANNED"]
    if fam == SPREAD and leg.side == "yes":         flags += ["YES_SPREAD"]
    reuse = tickets_holding(leg); share = stake(reuse) / slate_stake
    if len(reuse) > 10 or share > 0.25:             flags += ["EN_REUSE_CAP"]
    verdict = VETO if banned or (SPREAD, no, k == 2) else WARN if flags else PASS
for ticket: if any (gk, en_harm_team) group has >= 2 legs: ticket flag EN_CLUSTER
```

### 7.2 Post-mortem tagger `cla437.pm.v1` (daily, after settlement)

For every graded NHL leg, emit:
- `stat, en_part, x6_part, box_hit, ledger_agrees`
- `cf_no_en_hit`, `cf_no_pulled_goalie_hit`
- `miss_cause ∈ {EN_FOR, SIX_ON_FIVE, NONE}` and `hit_made_by ∈ {EN_FOR, SIX_ON_FIVE, NONE}`

For every ticket, emit `killed_by_en, killed_by_pulled_goalie, made_by_en, en_caused_misses`.

Where the parts come from:
- Empty-net goals come from ESPN `strength.text == "Empty Net"`, which agrees with play-by-play on 609 of 612 team-games (CLA-248).
- Six-on-five needs NHL play-by-play `situationCode`. Without it, use the clock rule (period 3, last 3 minutes, scoring team trailing by 1–2): precision 88%, recall 66%.

The purpose is auditing. When a NO spread over 2.5 loses 3–1 with an empty-net goal, CLV and Brier reviews should log it as the known structural mode, not as a selection error.

### 7.3 Prototype

`CLA-437_scripts/cla437_en_postmortem.py` (standard library; `--selftest` holds 10 assertions covering Lehkonen-type, Raymond-type, EN-made YES total, the all-NO-spread ticket, ticker parsing, the safer-rung price, verdicts and the cluster flag). It was **not executed**: `python3` is refused in this runner. The jq programs in the README are the reference implementation and were run.

---

## 8. Promotion criteria and multiple-testing ledger

**Nothing is promoted.** No look reaches forward t ≥ 3.0. The single |z| > 3 cell (NO spread over 3.5+, 10 of 10, z 4.2) rests on 9 asks and favours the looser rung, so it is a hypothesis, not evidence.

**Forward tests (start December 28; December 27 stays sealed):**

| Test | Pre-registered statistic | Sample needed | Promote if |
|---|---|---|---|
| T1 NO over 2.5 calibration | Unique NO spread k=3 legs on placed tickets and in the pool, hit minus mid, game-clustered | ≥ 150 legs, ≥ 20 slate dates | t ≤ −3.0 → `EN_SPREAD_NARROW` k=3 becomes VETO |
| T2 Rung switch | For each pool NO k=3 leg, also log the k=4 ask and bid at the same snapshot; grade both rungs on the same game | ≥ 150 pairs | k=4 calibration holds (\|hit − mid\| < 2 pp) and the paired hit-rate lift k=4 minus k=3 is ≥ 10 pp with t ≥ 3.0; report the multiplier cost (mean ask_k3 / ask_k4) beside it |
| T3 Cluster lint | Tickets with `EN_CLUSTER` against those without: leg-instance hit minus mid on the clustered legs | ≥ 100 clustered legs | t ≤ −3.0 |

Each test must stay inside Backtest 05 order, keep one untouched holdout and go to Blaine before anything reaches a live ticket.

**Looks counted here (add to the ledger):** 20 calibration cells (A3), 10 removal rules (A4), 2 rung-switch modes (A5), 1 walk-forward haircut (A6), 1 ticket oracle (A2). **Total 34.** The A7 floor table is descriptive and was not tested.

---

## 9. Red-team (Maya)

- **Proxy price for the looser rung.** The A5 payouts use a league exceedance ratio, not real over-3.5 asks. If the book prices the over-3.5 NO at 0.95 or above, the switch barely moves the multiplier, and the ticket question becomes whether the extra 15 pp of hit rate is worth a smaller payout. T2 fixes this by logging the real ask.
- **The favourite tag uses the closing moneyline** (`gm339`, capture time unchecked), not the placement snapshot. It is used only to split cells, and no promoted quantity depends on it.
- **Sample size.** Only 64 NO-spread legs have an ask. CLA-343's 67 settled contracts overlap this set in time but not in construction (ledger contracts against ticket legs). Both show −5 to −9 pp, both fail |z| 2, and both flip sign across date blocks.
- **Ticket flips are lottery arithmetic.** Removing 800–2,500 legs from 130–170 tickets will flip a few by chance. The R6b placebo produced 4 flips against R6's 5. Count flips only alongside the removed legs' hit-versus-ask.
- **Six-on-five on December 26 comes from a clock rule.** It affects at most 3 Dec 26 skater points and none of the three tickets in item 3 of §1 (dated Oct 15, Nov 28 and Dec 11).
- **Name-join errors.** 8 graded legs disagree with the box, and 67 player legs did not join. The disagreements are excluded from attribution. The ticket oracle keeps the ledger outcome for every leg it could not re-grade.
- **No `*PROT` NHL legs are in the settled set.** The claim that empty-net points help floors (§4.4) comes from the box population, not from placed `*PROT` legs.

---

## 10. Reproduction

Every program and file is listed in `CLA-437_scripts/README.md`. The main golden values are listed there too:
- 259 tickets, 3,677 of 3,685 grades agreeing
- 564 / 68 / 93 miss instances
- 2 EN-killed tickets
- Walk-forward n 46, Brier 0.2082 → 0.2066, t 0.31

To re-run, paste each body inline from `research/claude_architect/reports`.
