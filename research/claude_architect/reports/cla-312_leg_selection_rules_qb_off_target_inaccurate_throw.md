# CLA-312 — Leg-selection rules: QB off-target / inaccurate throw %

Claude Architect, Worker 4. Written 2026-12-27 (PT). Research and specification only: no production code, database, order, RFQ, daemon or commit was touched, and no result for a game on or after December 27 was opened. Catalog item NFL-01 (`research/discovery/niche_micro_stats_catalog.md:39`). This is the third brief on the stat, after CLA-127 (walk-forward validation) and CLA-217 (shadow prototype).

**Decision.** The accuracy stat earns no selection rule. It does not move the hit rate of 80%+, 85%+ or 90%+ legs, so it stays a logged field with a probability shift of 0. The rules that do follow from studying it are about the thing that sinks passing-game legs, which is the quarterback's volume on the day, and about how legs behind one quarterback are counted, capped and kept apart from same-game NO-Over totals. All of them are proposals for Blaine. Nothing here is live.

**How the numbers were produced.** This runner refuses Python and DuckDB. Every number marked [M] was printed by a single-line `jq` program listed in `CLA-312_scripts/README.md`. The Python in §6 is a specification and was not executed.

Evidence labels: **[M]** measured in this run, **[C]** cited from an earlier report, **[P]** proposed, not tested.

---

## 1. Summary

1. **Accuracy buckets do not separate good legs from bad ones [M].** Receiver floors rated 85%+ hit 89.6% behind an accurate expected starter, 89.1% behind a middle one and 88.6% behind an inaccurate one, against a model 88.7% to 88.9% (4,733 legs, 2022–2026). None of 24 bucket cells across three probability floors reaches |z| 1.96.
2. **One soft lead, not usable [M].** The worst-tenth flag runs 1.3, 2.7 and 1.8 points short at the 80%, 85% and 90% floors (z −0.85, −1.60, −0.87; the three samples overlap). The sign is negative in all five seasons at the 85% floor, with 2022 supplying most of it. Confirming a 3-point gap at t 3.0 needs about 1,000 flagged legs. It is offered as a free tie-break only (rule T1).
3. **What sinks passing-game floors is volume [M].** When the listed starter throws for under 150 yards (15.8% of starts), his receivers' 85%+ floors hit 77.3%. At 250 or more they hit 94.3%. The accuracy bucket shifts how often the low state occurs (11.0% accurate, 19.3% inaccurate, 26.6% after a starter change), and the receiver probabilities already contain that shift.
4. **Dependence map [M].** Two receiver floors on one team are close to independent (pair correlation +0.008 ± 0.015 at 80%+). A receiver floor and his own quarterback's yardage floor are tied (+0.102 ± 0.036): the receiver floor misses 18.9% of the time when the quarterback floor misses and 6.2% when it hits. Different games are independent (+0.003 ± 0.003).
5. **New finding on boosters [M].** A NO-Over tail total is negatively tied to passing floors in the same game: −0.080 ± 0.016 against the quarterback floor and −0.048 ± 0.011 against a receiver floor (z −4.8 and −4.2). YES-Over tails are positively tied (+0.09). A NO-Over booster placed in the same game as a three-leg passing cluster costs about 1.2 points of ticket hit probability compared with the same booster from another game.
6. **Positive dependence does not lower a ticket's hit rate.** A quarterback floor plus his two best receiver floors all hit 83.1% of the time against a product of 79.2% (503 team-games). The reason to cap a quarterback cluster is concentration across the ladder, not accuracy inside one ticket.
7. **Real tickets were concentrated [M].** On Dec 25 one quarterback's passing game (Darnold) sat on 14 of 16 NFL-bearing tickets and another (Stafford) on 11. On Dec 21 the Mahomes cluster sat on 15 of 20. Nine of 48 tickets held three or more YES legs behind one quarterback; the largest held six. Eight tickets paired a game-total NO-Over with passing floors from the same game (ten counting team totals); none of the eight won.
8. **The accuracy flag would not have helped in December [C, M].** Mahomes, Darnold and Stafford were all `mid`. No placed leg had a worst-tenth or no-history starter.
9. **Rules proposed (§4):** no accuracy veto; a same-player floor-plus-ceiling ban; a NO-Over same-game separation; a three-leg cap per quarterback cluster per ticket; a half-of-the-ladder cap per cluster; a starter-confirmation check; switch players, never tighten a rung, when a cap binds. Protected Picks and `*PROT` on every YES player prop are unchanged. Dabble slips stay at exactly 16 legs.
10. **Promotion (§9).** The same-game NO-Over rule clears a Bonferroni bar in backtest and needs a forward check on real prices. The caps are risk controls and need Blaine's decision, not a t-statistic. The accuracy fields keep the CLA-217 stop rule.

---

## 2. Data, panels and timing guards

| Source | Use | Coverage |
|---|---|---|
| `CLA-081_scripts/preds.jsonl` | Walk-forward receiver rung probabilities (`p2`); each test season fitted on earlier seasons | WR/TE player-games, 2022–2026 |
| `CLA-127_scripts/tg.jsonl` | Team-games: listed starter, his passing line, last-8 window of the expected starter, closing total and spread, scores | 2020–2026 |
| `CLA-217_scripts/tgp.jsonl` | Expected-starter accuracy bucket, worst-tenth and no-history flags, with cuts from earlier seasons | 2021–2026 |
| `CLA-217_scripts/shadow_rows_placed_nfl.jsonl` | 266 placed Kalshi NFL legs with parsed family, team, in-game label | Nov 30–Dec 25 |
| `research/loss_autopsy/legs_all.jsonl` | 422 NFL ticket-leg rows on 48 tickets | Dec 6–Dec 25 slates |

Charted off-target data (PFR bad throws, FTN catchable) is still not on disk; PFF accuracy is one capture dated Dec 26 [C: CLA-217 §2]. The accuracy feature is the CLA-217 twin `qb_inacc8`: the expected starter's completion percentage over expected across his last 8 qualifying games, sign-flipped, shrunk with 150 pseudo-attempts.

**Leg panels built here [M].**

| Panel | Definition | Legs |
|---|---|---:|
| Receiver floor | One leg per WR/TE player-game: the tightest receiving-yards rung (15, 25, 40, 50) with `p2` ≥ T; if none, the tightest receptions rung (2, 3, 4, 5) with `p2` ≥ T | 5,441 at T 0.80; 4,733 at 0.85; 2,582 at 0.90 |
| Receiver ceiling (NO) | Tightest of 75, 100, 125 receiving yards with NO probability ≥ 0.90 | 9,084 |
| Quarterback floor | Regular season, expected starter = listed starter, window of 80+ attempts. Tightest of 125 to 250 yards (step 25) with probability ≥ 0.90. Probability = share of earlier-season starts whose yards / last-8 mean cleared (rung − 0.5) / mean | 1,560 |
| Game tails | NO Over (close + 14, 17, 21), YES Over (close − 14, 17, 21), favourite does not win by more than spread + 17. Probability = hit rate of that class in earlier seasons | per game |

Calibration of the panels: receiver floors hit 85.2%, 89.1% and 92.8% against mean probabilities of 84.6%, 88.7% and 92.6%. Quarterback floors hit 93.1% against 92.0% (Brier 0.0643; by season 95.5%, 90.2%, 94.9%, 92.7%, 92.0%). Ceilings hit 94.0% against 94.3%.

**Timing guards.** Every window, cut, ratio distribution and base rate uses seasons or games before the one scored. Folds are chronological by season, 2022 to 2026. The receiver model's two not-strictly-prior inputs are who dressed (known about 90 minutes before kickoff) and game-time wind [C: CLA-081 README]. Tables conditioned on the quarterback's realised yards are descriptive and are labelled as such; nothing in §4 uses them as an input.

**Dependence measure.** For two legs, the product of standardised residuals (y − p) / √(p(1 − p)), averaged over pairs. Zero means the legs miss together no more often than chance. Standard errors cluster on season-week (104 weeks). Different-game pairs serve as the placebo.

**Scope.** NFL only. The stat does not exist for NBA, NHL, NCAAB, NCAAF or MLB, and no other sport appears.

---

## 3. Results

### 3.1 Accuracy buckets at three probability floors [M]

Receiver floors, tightest qualifying rung, one leg per player-game, 2022–2026. Bucket = the expected starter's, which is what production can know. Gap = hit rate − mean probability, in points, with week-clustered standard error.

| Floor | Cell | Legs | Hit | Mean p | Gap (SE) | Brier |
|---|---|---:|---:|---:|---:|---:|
| 80%+ | All | 5,441 | 85.2% | 84.6% | +0.6 (0.5) | 0.1250 |
| | Accurate third | 1,683 | 85.4% | 84.7% | +0.6 (0.8) | 0.1238 |
| | Middle third | 1,751 | 85.8% | 84.7% | +1.1 (1.0) | 0.1211 |
| | Inaccurate third | 1,677 | 84.6% | 84.6% | 0.0 (0.9) | 0.1288 |
| | No history | 330 | 84.2% | 84.4% | −0.2 (2.1) | 0.1319 |
| | Worst tenth | 527 | 83.3% | 84.6% | −1.3 (1.6) | 0.1386 |
| | Starter changed | 576 | 83.7% | 84.4% | −0.8 (1.5) | 0.1358 |
| | Starter unchanged | 4,865 | 85.4% | 84.7% | +0.7 (0.5) | 0.1237 |
| 85%+ | All | 4,733 | 89.1% | 88.7% | +0.4 (0.5) | 0.0963 |
| | Accurate third | 1,489 | 89.6% | 88.9% | +0.7 (0.8) | 0.0920 |
| | Middle third | 1,538 | 89.1% | 88.7% | +0.4 (0.9) | 0.0966 |
| | Inaccurate third | 1,422 | 88.6% | 88.7% | −0.1 (0.8) | 0.1003 |
| | No history | 284 | 89.1% | 88.5% | +0.6 (1.9) | 0.0978 |
| | Worst tenth | 447 | 85.7% | 88.4% | −2.7 (1.7) | 0.1227 |
| | Starter changed | 495 | 88.7% | 88.7% | 0.0 (1.4) | 0.1004 |
| | Starter unchanged | 4,238 | 89.2% | 88.8% | +0.4 (0.5) | 0.0958 |
| 90%+ | All | 2,582 | 92.8% | 92.6% | +0.1 (0.5) | 0.0674 |
| | Accurate third | 860 | 93.5% | 92.8% | +0.7 (0.9) | 0.0613 |
| | Middle third | 869 | 91.5% | 92.6% | −1.1 (1.0) | 0.0782 |
| | Inaccurate third | 731 | 93.6% | 92.6% | +0.9 (0.8) | 0.0604 |
| | No history | 122 | 91.8% | 92.2% | −0.4 (2.2) | 0.0761 |
| | Worst tenth | 197 | 90.9% | 92.6% | −1.8 (2.0) | 0.0831 |
| | Starter changed | 246 | 91.1% | 92.6% | −1.6 (1.9) | 0.0824 |
| | Starter unchanged | 2,336 | 92.9% | 92.6% | +0.3 (0.5) | 0.0658 |

- No cell reaches |z| 1.96. The largest is the worst tenth at the 85% floor (z −1.60).
- The inaccurate third splits by period with opposite signs: 2022–2024 −0.9, −0.7, +0.6 at the three floors; 2025–2026 +1.6, +1.0, +1.6.
- Worst tenth by season at the 85% floor (hit against mean p): 2022 79.3% / 88.5% (92 legs); 2023 87.9% / 88.5% (124); 2024 86.7% / 88.7% (45); 2025 86.8% / 87.9% (114); 2026 85.2% / 88.4% (54). Five negative signs; without 2022 the shortfall is 1.4 points on 337 legs.
- This differs in sign from CLA-217 §5.3 (worst tenth 94.0% against 93.6% on 303 legs). That table pooled every rung rated 0.90+ and recalibrated the baseline; this one keeps only the tightest qualifying rung, the leg a builder looking for multiplier would take. The two readings together say the flag is not established either way.

### 3.2 The driver is volume [M]

**How often the listed starter has a low-yardage game** (2,571 regular-season starts with a passing row, 2022–2026):

| Group (expected-starter bucket) | Starts | Under 150 yds | Under 125 | Under 100 | Mean implied team total |
|---|---:|---:|---:|---:|---:|
| All | 2,571 | 15.8% | 9.2% | 5.4% | — |
| Accurate third | 734 | 11.0% | 5.9% | 3.3% | 24.0 |
| Middle third | 816 | 14.6% | 9.2% | 5.4% | 22.4 |
| Inaccurate third | 844 | 19.3% | 11.1% | 6.0% | 21.0 |
| Worst tenth | 283 | 21.6% | 14.1% | 8.1% | 19.9 |
| No history | 177 | 24.9% | 14.1% | 11.9% | 19.0 |
| Starter changed from previous game | 293 | 26.6% | 17.1% | 11.3% | — |
| Starter unchanged | 2,278 | 14.4% | 8.2% | 4.7% | — |

Measured against the quarterback's own last-8 mean, the buckets are nearly flat: a game under 60% of his mean happens in 9.6% (accurate), 10.2% (middle), 11.5% (inaccurate) and 12.3% (worst tenth) of starts (2,155 starts with a window). A rung chosen relative to the player's own level already absorbs the bucket.

**Receiver floors by the starter's realised yards** (descriptive; not knowable before kickoff):

| Starter's yards | 85%+ floors: legs | Hit | Mean p | Gap (SE) | 90%+ floors: legs | Hit | Mean p | Gap (SE) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Under 150 | 651 | 77.3% | 88.7% | −11.5 (1.6) | 325 | 80.6% | 92.6% | −12.0 (2.3) |
| 150–199 | 845 | 85.3% | 88.6% | −3.3 (1.1) | 470 | 91.3% | 92.6% | −1.3 (1.2) |
| 200–249 | 1,185 | 89.8% | 88.7% | +1.1 (0.9) | 646 | 93.0% | 92.6% | +0.4 (1.0) |
| 250+ | 1,970 | 94.3% | 88.8% | +5.5 (0.5) | 1,097 | 96.9% | 92.7% | +4.2 (0.5) |

When the starter finishes under 60% of his own mean, 85%+ receiver floors hit 72.5% (403 legs) against 91.1% otherwise (3,629 legs).

Reading: the inaccurate third reaches the low-volume state 8 points more often than the accurate third, which by itself would cost its receivers about 1.4 points. The measured difference between those thirds is 0.8 points at the 85% floor and has the opposite sign at 90%. The receiver model, built on each receiver's own history behind that same quarterback plus the closing spread and total, already carries it. That is why the stat is null as a selector and why the December misses (Mahomes 109 yards, a `mid` quarterback) were invisible to it.

### 3.3 Dependence map [M]

| Pair | Floor | Pairs | Correlation (SE) | z | Reading |
|---|---|---:|---:|---:|---|
| Receiver floor × receiver floor, same team | 80%+ | 3,861 | +0.008 (0.015) | 0.5 | Independent |
| Receiver floor × receiver floor, same team | 90%+ | 777 | +0.029 (0.043) | 0.7 | Independent |
| Quarterback floor × own receiver floor | 90%+ | 1,781 | +0.102 (0.036) | 2.9 | Tied, positive |
| — 2022–2023 | | 765 | +0.124 (0.056) | 2.2 | |
| — 2024–2026 | | 1,016 | +0.085 (0.046) | 1.8 | |
| — accurate / middle / inaccurate third | | 717 / 631 / 433 | +0.130 / +0.109 / +0.046 (0.053 / 0.062 / 0.059) | | No bucket difference (accurate − inaccurate 0.084, SE 0.079) |
| Receiver floor × a different receiver's NO ceiling, same team | 80%+ | 13,697 | +0.009 (0.009) | 1.0 | Independent |
| Receiver floor × the same player's NO ceiling | 80%+ | 4,745 | −0.103 (0.007) | −15.6 | Mechanical: both cannot miss, so the joint is below the product |
| Receiver floor × the same player's NO ceiling | 90%+ | 1,886 | −0.073 (0.008) | −8.8 | Same |
| Receiver floors on opposing teams, same game | 80%+ | 5,488 | +0.007 (0.013) | 0.5 | Independent |
| The two quarterbacks' floors, same game | 90%+ | 477 | +0.037 (0.045) | 0.8 | Independent |
| Receiver floors in different games, same week (placebo) | 80%+ | 147,966 | +0.003 (0.003) | 0.8 | Independent |

- When the quarterback floor misses (78 team-games), his receivers' 90%+ floors miss 18.9% of the time (111 legs); when it hits, 6.2% (1,670 legs). Three times the rate.
- Same-team receiver pairs: when one 90%+ floor misses, the other misses 9.5% of the time against 6.8% unconditionally; 5 double misses observed against 4.3 expected. At 80%+: 16.7% against 16.1%.
- The accuracy bucket does not change how tightly a quarterback and his receivers move together.
- Same-team receiver pairs by bucket at 90%+: accurate −0.041 (287 pairs), middle +0.161 ± 0.109 (279), inaccurate −0.028 (189), no history −0.249 (22), worst tenth −0.078 (35). All five double misses fall in the middle third. With zero double misses a cell reads slightly negative by construction, so these are counts, not effects.
- Cross-game independence agrees with the earlier cross-game exposure study [C: CLA-087].

### 3.4 Stack survival [M]

| Stack (same team) | Floor | Team-games | All legs hit | Product of probabilities |
|---|---|---:|---:|---:|
| Quarterback floor + best receiver floor | 90%+ | 1,224 | 87.3% | 85.8% |
| Quarterback floor + two best receiver floors | 90%+ | 503 | 83.1% | 79.2% |
| Exactly two receiver floors | 90%+ | 585 | 88.4% | 85.8% |
| Three or more receiver floors | 90%+ | 64 | 75.0% | 78.6% |
| Exactly two receiver floors | 80%+ | 1,103 | 75.5% | 72.0% |
| Three or more receiver floors | 80%+ | 809 | 57.1% | 59.0% |

- Part of the quarterback-stack excess is the quarterback baseline under-rating its own legs by 1.1 points. The dependence-only gain, from the measured correlation, is +0.7 points for quarterback plus one receiver (ratio 1.008) and about +1.5 points for quarterback plus two (ratio 1.019).
- A third or later receiver adds no joint gain: stacks of three or more fall 1.9 and 3.6 points under the product (z about −1.1 and −0.7). Two or more floors miss in 8.9% of the 809 team-games at the 80% floor.
- Stacks are common enough to matter: at the 80% floor, 29.6% of team-games offer three or more receiver floors and 40.4% exactly two.

### 3.5 Tail totals and spreads in the same game [M]

Correlation between a passing floor and a tail leg on the same game. Tail classes are relative to the closing line.

| Tail leg | × Quarterback floor (1,560 legs) | z | × Receiver floor 85%+ (4,733 legs) | z | Effect on the pair's joint hit probability |
|---|---:|---:|---:|---:|---|
| NO Over close + 14 | −0.086 (0.018) | −4.8 | −0.042 (0.013) | −3.3 | — |
| NO Over close + 17 | −0.080 (0.016) | −4.8 | −0.048 (0.011) | −4.2 | −0.7 pts with a quarterback floor; −0.5 with a receiver floor |
| NO Over close + 21 | −0.063 (0.019) | −3.4 | −0.040 (0.013) | −3.2 | −0.5; −0.4 |
| YES Over close − 14 | +0.088 (0.028) | 3.2 | +0.049 (0.017) | 2.9 | — |
| YES Over close − 17 | +0.090 (0.031) | 2.9 | +0.024 (0.017) | 1.4 | +0.6; +0.2 |
| YES Over close − 21 | +0.063 (0.030) | 2.1 | +0.019 (0.015) | 1.3 | — |
| Favourite does not win by more than spread + 17 | +0.068 (0.035) | 1.9 | +0.030 (0.017) | 1.8 | Not established |

A game that stays far under its total is a game in which passing floors miss; a game that clears a low total is one in which they hit. Three of the six NO-Over cells clear a Bonferroni correction for every cell looked at in this brief (§3.7), two more miss it by 0.05, and all six share a sign. Team-total NO-Over legs were not measured. CLA-127 found that quarterback accuracy does not improve tail legs [C]; this is a different statement: the tail leg and the passing floor are not independent of each other.

### 3.6 Real placed tickets [M]

48 tickets with at least one NFL leg, slates Dec 6 to Dec 25. A "cluster" is the set of YES quarterback-passing and receiving legs behind one quarterback in one game. The ledger's leg counts run from 5 to 150 per ticket.

| Slate | Tickets | Won | Dollars lost | With a cluster | Cluster of 2+ | Cluster of 3+ | Largest | Widest cluster (share of tickets) |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| Dec 6–7 | 2 | 0 | $1.97 | 0 | 0 | 0 | 0 | — |
| Dec 14 | 1 | 0 | $2.34 | 1 | 1 | 1 | 4 | Lawrence (1 of 1) |
| Dec 17 | 9 | 0 | $8.72 | 1 | 1 | 0 | 2 | Purdy (1 of 9) |
| Dec 21 | 20 | 0 | $30.50 | 16 | 8 | 2 | 5 | Mahomes 75% (15 of 20) |
| Dec 25 | 16 | 3 | $91.18 | 14 | 9 | 6 | 6 | Darnold 87.5% (14 of 16); Stafford 68.8% (11 of 16) |

- **Dec 21.** The Mahomes cluster held 27 legs on 15 tickets. Twelve of those tickets took at least one Kansas City miss; they account for $18.67 of the day's $30.50. None was lost to the cluster alone: every one of the 20 tickets had at least two misses and most had six or more.
- **Dec 25.** One 14-leg, single-game ticket (LA at Seattle; 13 Protected YES floors and a moneyline) lost $29.96 on exactly two legs, both quarterback legs: Stafford 1+ passing TD (0) and Darnold 175+ yards (173). It carried six YES legs behind Darnold and three behind Stafford. All seven receiver floors on it hit.
- **By largest cluster on the ticket:** none, 16 tickets, 1 won; one leg, 13 tickets, 2 won; two legs, 10 tickets, 0 won; three or more, 9 tickets, 0 won. Forty-eight tickets of very different sizes cannot test a rule; the table shows where the three wins sat.
- **Rule replay.** Nine tickets hold a cluster of three or more legs and four hold four or more, which is over the proposed cap of three. Two carry two YES passing legs on one quarterback. Eight pair a game-total NO-Over with YES passing floors from the same game (4 on Dec 21, 4 on Dec 25; none won); four pair a team-total NO-Over that way, and ten do one or the other. Three hold a game-total YES-Over in a game with passing floors. No ticket holds a floor and a ceiling on the same player and stat (0 of 35 tickets with props). One ticket (Dec 14) holds nested rungs on the same player, stat and side.
- **From CLA-217 [C]:** 42 of 266 unique placed NFL legs went in after kickoff and hit 66.7% against 87.9% for the rest; 31 YES player-prop legs were not on a `*PROT` series.

### 3.7 Multiple-testing count [M]

This brief looked at 73 cells: 24 accuracy-bucket gaps (§3.1), 11 period and season splits of them, 15 dependence cells (§3.3, one not shown: receiver floor × another receiver's ceiling at 90%+, +0.016 ± 0.013), 9 same-team receiver-pair cells by bucket, and 14 tail cells (§3.5). The Bonferroni bar for 73 two-sided tests at 5% is |z| ≥ 3.4.

| Result | z | Clears 3.4 |
|---|---:|---|
| Any accuracy-bucket cell | at most 1.60 | No |
| Same-player floor × ceiling | −15.6, −8.8 | Yes (and it is arithmetic) |
| NO Over close + 14 and + 17 × quarterback floor | −4.75, −4.85 | Yes |
| NO Over close + 17 × receiver floor | −4.18 | Yes |
| NO Over close + 21 × quarterback floor; close + 14 × receiver floor | −3.36, −3.35 | Just short |
| NO Over close + 21 × receiver floor | −3.18 | No |
| Quarterback floor × own receiver floor | 2.86 | No; same sign in both periods and all three buckets |
| YES Over rows | 1.3 to 3.2 | No |

All six NO-Over cells have the same sign and |z| above 3.1. These 73 cells belong in the multiple-testing ledger beside the 154 from CLA-127 and the 10 from CLA-217.

---

## 4. The rules

Status column: **Standing** = already Blaine's order, restated so the rule set is complete. **Proposed** = new, shadow-only until Blaine says yes. **Rejected** = tested and not adopted.

### 4.1 Inclusion thresholds

| ID | Rule | Status | Basis |
|---|---|---|---|
| S1 | Every Kalshi parlay has Protected Picks on. Every YES player prop is a `*PROT` market | Standing | Standing orders |
| S2 | A Dabble slip is exactly 16 legs | Standing | Standing orders |
| S3 | NFL legs only from this rule set; no soccer, tennis, UFC; no NCAAB legs on live tickets | Standing | Standing orders |
| I1 | A leg enters on its probability gate alone: Blaine's requested floor, checked against the leg probability the builder already uses. The accuracy fields (`qb_inacc8`, bucket, worst tenth, no history, PFF / PFR / FTN columns) carry `p_shift = 0.0` at every floor | Proposed (confirms CLA-217) | §3.1: 24 cells, none at \|z\| 1.96 |
| I2 | `*PROT` YES floors keep whatever price floor the class evidence sets (the earlier class studies put it at 96c). The quarterback's bucket does not relax or tighten it | Cited, not re-measured | [C: CLA-210, CLA-276, CLA-296] |
| I3 | Starter confirmation: a leg in a quarterback cluster needs the starter confirmed (announced, or the expected starter with no injury designation) at audit time. Unconfirmed → audit status `UNVERIFIED`. This is a status, not a probability change | Proposed | §3.2: the low-volume state is 26.6% after a starter change against 14.4%; the expected-starter rule is wrong in 11% to 16% of team-games [C: CLA-217 §5.2] |

### 4.2 Vetoes

| ID | Rule | Status | Basis and size |
|---|---|---|---|
| V1 | No veto, haircut or rung change from accuracy bucket, worst-tenth flag or no-history flag, on any leg family | Rejected as a rule | §3.1 |
| V2 | **Band ban.** Never a YES floor and a NO ceiling on the same player and stat in one ticket or slip. Applies to Dabble More / Less pairs too | Proposed | Arithmetic: joint = p_floor + p_ceiling − 1, which is below the product by (1 − p_floor)(1 − p_ceiling): 0.5 points at 92% / 94%, 1.2 at 88% / 90%, 1.5 at 85% / 90%. §3.3 measures it at −0.07 to −0.10. No placed ticket did this; the rule is preventive |
| V3 | **Pre-game only.** These rules describe legs placed before kickoff. A leg placed in game is flagged and excluded from every pre-game calibration table | Proposed (from CLA-217) | 42 in-game legs hit 66.7% against 87.9% [C] |
| V4 | **NO-Over separation.** A game-total NO-Over booster may not share a game with any YES passing-floor leg (quarterback or receiver) on the same ticket. Take the booster from another game, or drop the passing floors from that game. Team-total NO-Over legs in such a game are logged, not restricted, until measured | Proposed | §3.5: −0.080 and −0.048 per pair, z −4.85 and −4.18. Cost of ignoring it: about 0.5 to 0.7 points of joint probability per passing leg in that game |
| V5 | One leg per player and stat per ticket (no nested rungs) | Proposed | Keeps cluster counts honest; one placed ticket broke it |
| T1 | **Tie-break only.** Between two receiver floors at the same price, prefer the one whose expected starter is not in the worst tenth | Proposed, optional | §3.1: −1.3, −2.7, −1.8, none significant. A tie-break costs nothing if the flag is noise |

### 4.3 Exposure caps

| ID | Rule | Status | Basis |
|---|---|---|---|
| E1 | **Cluster size per ticket.** At most 3 YES legs behind one quarterback on one ticket: his own passing leg plus two receivers, or three receivers | Proposed | §3.4: a third or later receiver adds no joint gain; §3.6: 9 of 48 tickets held 3+, the largest 6 |
| E2 | **Cluster share of a ladder.** In one wave of 100x / 250x / 500x / 1000x tickets, a quarterback cluster may appear on at most 2 of the 4 rungs and on at most 50% of the wave's dollars. At $2.50 a rung that is $5.00 of $10.00 | Proposed | §3.6: observed shares 75%, 87.5%, 68.8%. Chance per slate that the exposed share dies together: 6.9% for a lone quarterback floor, 12.7% for quarterback + one receiver, 16.9% for quarterback + two |
| E3 | **Cluster share of a slate day.** Across all waves on one day, a cluster may sit on at most 50% of NFL-bearing tickets and 50% of their dollars | Proposed | Same |
| E4 | **Dabble.** At most 3 legs behind one quarterback on a slip; across slips built for the same day, a cluster on at most half of them | Proposed | Same reasoning; no graded Dabble passing leg exists to test it [C: CLA-217 §5.7] |

The caps do not raise any single ticket's hit probability. They cut the chance that one quarterback's bad day removes most of the ladder at once. The 50% figure is a risk preference and is Blaine's to set.

### 4.4 Independence requirements

| Pair on one ticket | Treat as | Use |
|---|---|---|
| Legs from different games | Independent (+0.003 ± 0.003) | No cross-game haircut |
| Receiver floors on opposing teams in one game; the two quarterbacks' floors | Independent (+0.007 ± 0.013; +0.037 ± 0.045) | Allowed |
| Two receiver floors on one team | Independent (+0.008 ± 0.015) | Allowed; counted as one cluster for E1–E4 |
| Quarterback floor + his receiver's floor | Positively tied (+0.102 ± 0.036) | Allowed; one cluster; joint is above the product |
| Passing floor + YES-Over tail, same game | Positively tied (+0.02 to +0.09) | Allowed |
| Passing floor + NO-Over tail, same game | Negatively tied (−0.04 to −0.09) | Not allowed (V4) |
| Floor + ceiling on one player | Mutually exclusive misses | Not allowed (V2) |
| Receiver floor + a different receiver's NO ceiling, same team | Independent (+0.009 ± 0.009) | No extra restriction from this brief; the standing order against player NO ceiling traps still governs |

"Independent booster" for an NFL ticket therefore means: a tail-total or spread leg from a game that carries no YES passing floor on that ticket, or a YES-Over tail in any game.

### 4.5 Replacement policy when a rule binds

1. Replace the leg with a **different player's** leg from a **different cluster**, same family, at an equal or higher leg probability.
2. Never move to a tighter rung on the same player. If the safer rung is at its exposure cap, switch players.
3. Never replace a `*PROT` YES prop with an unprotected one.
4. A Dabble slip is refilled to exactly 16 legs before it is shown to Blaine.
5. If no replacement clears the probability floor, the ticket is built with one leg fewer (Kalshi) or the slip is not issued (Dabble); the floor is not lowered.

### 4.6 Combo multiplier efficiency

- A same-quarterback YES stack is worth slightly more than the product of its legs: ratio 1.008 for two legs and 1.019 for three, from the measured dependence (§3.4).
- **M1 [P].** Log `quote_ratio` = quoted multiplier ÷ product-of-asks multiplier for every ticket holding a cluster. A cluster is price-efficient only when a two-leg stack is quoted at 0.992 or better of the product multiplier and a three-leg stack at 0.981 or better. Below that, swap one cluster leg for an independent leg.
- Earlier work found that small tickets fill at the product of asks and that same-game stacking costs price rather than accuracy [C: CLA-311, CLA-268]. These thresholds are the break-even that statement needs. They come from model-rated legs, not Kalshi asks.

### 4.7 What this means for each priority

| Priority | Reading |
|---|---|
| Protected star floors | No accuracy rule. A star's floor is exposed to his quarterback's volume; cap the cluster, confirm the starter, keep `*PROT` |
| Right-tail breakouts | Nothing. No accuracy cell helps a breakout rung [C: CLA-127], and the low-volume state argues against stacking breakouts behind one quarterback |
| Independent tail-total / spread boosters | V4 is the one new rule with strong backtest support: keep NO-Over boosters out of games that carry passing floors |
| Dabble 16-leg accuracy | V2 (no More + Less on one player-stat) and E4. A 16-leg slip at 88% a leg hits 12.9%; one band pair lowers it to 12.7% |
| Combo multiplier efficiency | M1: a cluster is worth 0.8% to 1.9% more than its product price; check the quote against that |
| Pre-bet and post-mortem audit | Cluster sizes, cluster share of the ladder, same-game NO-Over pairs, band pairs, starter confirmation and the in-game label are all countable before placement (§8) |

---

## 5. Worked examples

### Example 1: post-mortem of the Dec 25 single-game ticket (real) [M]

Ticket: 14 legs, all LA at Seattle, cost $29.96, lost.

| Check | Result |
|---|---|
| S1 `*PROT` on YES props | Pass: all 13 props are Protected |
| Accuracy fields | Stafford `mid`, Darnold `mid`. No flag. `p_shift` 0.0 |
| E1 cluster size | **Flag:** Darnold cluster 6 YES legs (1+ pass TD, 175+ yards, Smith-Njigba 6+ receptions and 70+ yards, Barner 10+ yards, Kupp 10+ yards); Stafford cluster 3 |
| E3 slate share | **Flag:** Darnold cluster on 14 of 16 tickets that day (87.5%), Stafford on 11 (68.8%) |
| V2, V4, V5 | Pass |
| Outcome | Two misses, both quarterback legs: Stafford 0 TDs, Darnold 173 yards. Every receiver floor hit |

Under E1 the Darnold cluster would have been cut from six legs to three and the freed slots filled from other games. Whether that saves the ticket depends on which quarterback legs stay; the rule does not claim it would have. What E3 changes is the day: the three winning tickets each held at most one leg per cluster, while 14 of 16 tickets were exposed to one quarterback.

### Example 2: post-mortem of Dec 21 (real) [M]

Mahomes threw for 109 yards. His cluster sat on 15 of 20 tickets with up to 5 legs on one ticket. Twelve tickets took a Kansas City miss. His bucket was `mid` (`qb_inacc8` −0.37), so an accuracy veto would have removed nothing. E2 / E3 would have held the cluster to 10 of 20 tickets. No ticket would have been saved, because all 20 had other misses. The honest reading of that day is that the accuracy stat was irrelevant, the cluster was over-used, and the tickets were lost elsewhere.

### Example 3: pre-bet check of a ladder (illustrative probabilities, not quotes)

A $10.00 wave, $2.50 on each of four rungs. No Dec 27 result or live quote was read; the probabilities are round numbers to show the arithmetic. Quarterback rows are from the CLA-217 state table [C].

Candidate 250x ticket includes: Quarterback A 150+ passing yards `*PROT` (0.93), Receiver A1 25+ yards `*PROT` (0.92), Receiver A2 15+ yards `*PROT` (0.92), and NO Over (close + 17) on the same game (0.90).

| Step | Result |
|---|---|
| I1 | Quarterback A's bucket is ignored. If he were in the worst tenth (as Brissett and Mendoza were on that slate), the legs enter on the same terms |
| I3 | Starter confirmed → `PASS`. A team whose expected starter has no history (Arizona on that slate) would read `UNVERIFIED` until the starter is announced |
| E1 | Cluster A has 3 legs: at the cap |
| V4 | **Flag:** the NO-Over booster shares the game with three passing floors |
| Joint probability, four legs | Product 70.8%. With the booster in the same game 70.9% (the cluster gain and the NO-Over penalty cancel). With the same booster from a different game 72.1% |
| Action | Move the NO-Over booster to another game: +1.2 points on this ticket |
| E2 | Cluster A may appear on one more rung of this wave. If the builder wants it on a third, it must switch to players behind a different quarterback, not tighten a rung on Receiver A1 |

### Example 4: Dabble 16-leg slip (illustrative)

The slip holds Receiver B More 14.5 receiving yards (0.88) and Receiver B Less 99.5 receiving yards (0.90) among its 16 legs.

- V2 flags the band. The pair's joint is 0.88 + 0.90 − 1 = 78.0% against a product of 79.2%.
- A slip of 16 legs at 88% each hits 12.9%; with the band pair 12.7%.
- Action: drop the Less leg, add a floor on a different player behind a different quarterback at 0.90 or better. The slip is 16 legs again before it is shown.
- E4: if the slip already has three legs behind one quarterback, the replacement comes from another team.

---

## 6. Implementation

### 6.1 Feature definitions (exact)

| Name | Definition |
|---|---|
| `qb_cluster_id` | `game_id + "|" + team` for an NFL leg with `side = yes` and `stat_group` in {`qb_passing`, `receiving`}; otherwise null |
| `cluster_role` | `qb_self` if the leg's player is the starter; `receiver` otherwise |
| `cluster_size` | YES legs sharing a `qb_cluster_id` on one ticket |
| `cluster_share_tickets`, `cluster_share_stake` | Tickets (dollars) in the wave or slate day holding the cluster ÷ all NFL-bearing tickets (dollars) |
| `band_pairs` | Player-stat keys with both a YES and a NO leg on the ticket |
| `nested_groups` | Player-stat-side keys with more than one leg |
| `no_over_same_game` | NO legs on the game-total series whose `game_id` equals that of any cluster leg on the ticket |
| `starter_confirmed` | True when the starter is announced, or equals the expected starter (previous game's primary passer) with no injury designation |
| `starter_changed` | Announced starter ≠ expected starter |
| `quote_ratio` | Quoted multiplier ÷ Π(1 / ask) |
| `joint_product`, `joint_dep_adjusted` | Π p and Π p × (1 + Σ pairs r·σᵢσⱼ / (pᵢpⱼ)), with r from the constants below. Reporting only |
| Accuracy fields | As in CLA-217 §3 (`qb_inacc8`, `qb_acc_bucket`, `qb_worst10`, `qb_nohist`); joined by `game_id` and `team`; never read by a rule except T1 |

Constants: `R_QB_RECV = 0.102`, `R_RECV_RECV = 0.008`, `R_NO_OVER = {qb_passing: −0.080, receiving: −0.048}`, `MAX_CLUSTER_LEGS = 3`, `MAX_CLUSTER_SHARE = 0.50`.

### 6.2 Prototype Python (specification; not executed in this runner)

```python
"""qb_cluster_rules.py -- CLA-312 shadow checks. Standard library only."""
from collections import defaultdict
from math import sqrt

QB_GROUPS = {"qb_passing", "receiving"}
R_QB_RECV, R_RECV_RECV = 0.102, 0.008
R_NO_OVER = {"qb_passing": -0.080, "receiving": -0.048}
MAX_CLUSTER_LEGS, MAX_CLUSTER_SHARE = 3, 0.50


def cluster_id(leg):
    if leg.get("sport") == "nfl" and leg.get("side") == "yes" and leg.get("stat_group") in QB_GROUPS:
        return "%s|%s" % (leg["game_id"], leg["team"])
    return None


def is_no_over(leg):
    return (leg.get("sport") == "nfl" and leg.get("series") == "KXNFLTOTAL"
            and leg.get("side") == "no")


def ticket_checks(legs, venue="kalshi"):
    """Returns (checks, clusters). Shadow mode: no status above FLAG is ever acted on."""
    out = []

    def add(rule, status, detail):
        out.append({"rule": rule, "status": status, "detail": detail})

    if venue == "kalshi":
        bad = [l["ticker"] for l in legs
               if l.get("is_player_prop") and l["side"] == "yes" and not l.get("is_prot")]
        add("S1_prot_yes_props", "FLAG" if bad else "PASS", bad)
    else:
        add("S2_dabble_16", "PASS" if len(legs) == 16 else "FLAG", len(legs))

    in_game = [l["ticker"] for l in legs if l.get("placed_in_game")]
    add("V3_pre_game_only", "FLAG" if in_game else "PASS", in_game)

    by_player_stat = defaultdict(list)
    for l in legs:
        if l.get("player_key"):
            by_player_stat[(l["player_key"], l["stat"])].append(l)
    band = [list(k) for k, v in by_player_stat.items() if {x["side"] for x in v} == {"yes", "no"}]
    nested = [list(k) for k, v in by_player_stat.items()
              if len(v) > len({x["side"] for x in v})]
    add("V2_band", "FLAG" if band else "PASS", band)
    add("V5_one_leg_per_player_stat", "FLAG" if nested else "PASS", nested)

    clusters = defaultdict(list)
    for l in legs:
        cid = cluster_id(l)
        if cid:
            clusters[cid].append(l)
    sizes = {k: len(v) for k, v in clusters.items()}
    over = {k: n for k, n in sizes.items() if n > MAX_CLUSTER_LEGS}
    add("E1_cluster_size", "FLAG" if over else "PASS", over)

    floor_games = {l["game_id"] for v in clusters.values() for l in v}
    clash = [l["ticker"] for l in legs if is_no_over(l) and l["game_id"] in floor_games]
    add("V4_no_over_same_game", "FLAG" if clash else "PASS", clash)

    unconfirmed = sorted(k for k, v in clusters.items()
                         if not all(l.get("starter_confirmed") for l in v))
    add("I3_starter_confirmed", "UNVERIFIED" if unconfirmed else "PASS", unconfirmed)

    add("I1_accuracy_no_action", "PASS", {"p_shift": 0.0})
    return out, sizes


def wave_checks(tickets):
    """tickets: [{"ticket_id", "rung", "stake_usd", "clusters": {cid: n}}] for one wave or slate day."""
    n = len(tickets)
    usd = sum(t["stake_usd"] for t in tickets)
    agg = defaultdict(lambda: {"tickets": 0, "stake_usd": 0.0})
    for t in tickets:
        for cid in t["clusters"]:
            agg[cid]["tickets"] += 1
            agg[cid]["stake_usd"] += t["stake_usd"]
    rows = []
    for cid, a in sorted(agg.items()):
        share_t = a["tickets"] / n
        share_d = a["stake_usd"] / usd if usd else 0.0
        rows.append({"cluster": cid, "tickets": a["tickets"], "share_tickets": round(share_t, 4),
                     "stake_usd": round(a["stake_usd"], 2), "share_stake": round(share_d, 4),
                     "status": "FLAG" if max(share_t, share_d) > MAX_CLUSTER_SHARE else "PASS"})
    return rows


def _sd(p):
    return sqrt(p * (1.0 - p))


def pair_r(a, b):
    ca, cb = cluster_id(a), cluster_id(b)
    if ca and ca == cb:
        if a.get("player_key") == b.get("player_key"):
            return 0.0
        return R_QB_RECV if "qb_passing" in (a["stat_group"], b["stat_group"]) else R_RECV_RECV
    for x, y in ((a, b), (b, a)):
        if is_no_over(x) and cluster_id(y) and y["game_id"] == x["game_id"]:
            return R_NO_OVER[y["stat_group"]]
    return 0.0


def joint(legs):
    """(product, first-order dependence-adjusted joint). Reporting only; never a price."""
    prod, adj = 1.0, 0.0
    for l in legs:
        prod *= l["p_leg"]
    for i in range(len(legs)):
        for j in range(i + 1, len(legs)):
            r = pair_r(legs[i], legs[j])
            if r:
                pi, pj = legs[i]["p_leg"], legs[j]["p_leg"]
                adj += r * _sd(pi) * _sd(pj) / (pi * pj)
    return prod, prod * (1.0 + adj)


def pick_replacement(dropped, pool, ticket):
    """Different player, different cluster, same family, probability >= the dropped leg's.
    Never a tighter rung on the same player; never unprotected for protected. None if nothing fits."""
    used_players = {l.get("player_key") for l in ticket}
    used_clusters = {cluster_id(l) for l in ticket} - {None}
    ok = [c for c in pool
          if c.get("player_key") not in used_players
          and cluster_id(c) not in used_clusters
          and c.get("leg_family") == dropped.get("leg_family")
          and c["p_leg"] >= dropped["p_leg"]
          and (c.get("is_prot") or not dropped.get("is_prot"))]
    return max(ok, key=lambda c: c["p_leg"]) if ok else None
```

The cluster, share, band, nested and same-game NO-Over logic was run in `jq` over the 48 placed tickets (§3.6); the outputs are `tix.jsonl` and the replay counts. `joint` was checked by hand for Example 3 (70.84%, 70.88%, 72.06%) with the same formula in `jq`. The Python file itself has not run.

---

## 7. Shadow-output schema (`qb_cluster_rules_v1`, `schema_version` 1)

Rows join to the CLA-217 leg rows (`qb_offtarget_v1`) on `ticker` + `side` (Kalshi) or `leg_key` (Dabble).

**Leg row**

| Field | Type | Meaning |
|---|---|---|
| `schema_version`, `rule_set`, `mode` | 1, `"qb_cluster_rules_v1"`, `"shadow"` | Header |
| `venue`, `ticket_id` / `slip_id`, `leg_index`, `ticker`, `side` | str, str, int, str, str | Keys |
| `game_id`, `team`, `player_key`, `stat`, `stat_group`, `leg_family`, `is_prot` | | Parsed as in CLA-217 |
| `qb_cluster_id`, `cluster_role` | str or null | §6.1 |
| `starter_name`, `starter_source`, `starter_confirmed`, `starter_changed` | str, str, bool, bool | I3 |
| `qb_acc_bucket`, `qb_worst10`, `qb_nohist` | str, 0/1, 0/1 | Copied; informational |
| `ask`, `bid`, `mid`, `p_leg` | float or null | As supplied by the builder |
| `placed_in_game`, `prot_rule_ok` | bool | V3, S1 |
| `flags` | list of rule IDs | Rules this leg triggers |
| `p_shift`, `action` | 0.0, `"none"` | Constants |

**Ticket row**

| Field | Meaning |
|---|---|
| `ticket_id`, `venue`, `wave_label`, `rung` (100, 250, 500, 1000), `slate_date`, `decision_ts`, `stake_usd` | Keys; stake in dollars |
| `n_legs`, `n_games`, `max_game_share` | Size and concentration by game |
| `clusters` | `{qb_cluster_id: size}` |
| `max_cluster_size`, `band_pairs`, `nested_groups`, `no_over_same_game`, `in_game_legs`, `nonprot_yes_props`, `unconfirmed_clusters` | Counts behind each rule |
| `quoted_multiplier`, `product_ask_multiplier`, `quote_ratio` | M1 |
| `joint_product`, `joint_dep_adjusted` | Reporting only |
| `checks` | `[{rule, status, detail}]`; status in `PASS`, `FLAG`, `UNVERIFIED` |
| `would_change` | True if any proposed rule would alter the ticket |
| `accepted`, `order_ready`, `action` | `false`, `false`, `"none"` |
| `result`, `n_missed`, `cluster_misses`, `lost_to_cluster_only` | Filled at grading |

**Wave / slate row**

`{wave_label, slate_date, n_tickets, total_stake_usd, clusters: [{cluster, tickets, share_tickets, stake_usd, share_stake, status}], max_share_tickets, max_share_stake}`.

Dabble slip rows add `slip_len` and `slip_len_ok` (true only at 16).

---

## 8. Pre-bet audit and post-mortem

**Pre-bet (appended to the existing audit receipt; pillar names as read in CLA-217 [C]).**

| Pillar | Check | Status values |
|---|---|---|
| `standing_rules` | S1 `*PROT` on YES props; S2 Dabble 16; V3 no in-game legs | `PASS` / `FLAG` |
| `availability_context` | I3 starter confirmed per cluster; accuracy context line (constant `PASS`) | `PASS` / `UNVERIFIED` |
| `microstructure_portfolio` | E1 cluster size; E2 / E3 cluster share; V2 band; V4 NO-Over same game; V5 nested; M1 quote ratio | `PASS` / `FLAG` |

In shadow no check may return `BLOCK`, and the receipt verdict must be identical with and without these lines.

**Post-mortem (weekly, on graded rows).**

1. For each lost ticket: `cluster_misses`, `lost_to_cluster_only`, and the starter's yards against his last-8 mean (the volume state).
2. For each slate: the widest cluster share against the cap, and dollars on tickets that took a cluster miss.
3. V4 pairs: hit-both rate against the product of mids, same-game against cross-game.
4. Accuracy fields: the CLA-217 `score` table by bucket; the stop rule there still applies.
5. Exclude in-game legs and date-only timestamps from every calibration table [C: CLA-217].

---

## 9. Promotion criteria [P]

Nothing moves into live parlays, Dabble slips or model code until Blaine has seen it and said yes. A statistical rule needs a forward t-statistic of 3.0 or more, every tested version counted, and one untouched holdout (results from Dec 27 onward are sealed).

| Rule | What kind of evidence it needs | Criterion |
|---|---|---|
| V2 band ban | Arithmetic identity | Blaine's approval only. No sample can change P(both) = p_floor + p_ceiling − 1 |
| V4 NO-Over separation | Forward, real prices | At least 400 same-game (NO-Over, passing-floor) pairs from at least 30 games and a cross-game comparison set of equal size, tight quotes (width under 5c), pre-game timing confirmed. Pass if (hit-both − product of mids) is lower for same-game pairs by 0.4 points or more with game-clustered t ≤ −3.0. Backtest status: z −4.85 (quarterback floor) and −4.18 (receiver floor) at close + 17, both over the 73-cell Bonferroni bar of 3.4 |
| E1–E4 caps | Risk preference | Blaine sets the cap. Monitoring metric: widest cluster share per slate; target at or under the cap on every slate for four weeks with no fall in average leg probability of replacement legs |
| I3 starter confirmation | Process check | Adopt as an audit status once a starter feed or manual confirmation step exists |
| M1 quote ratio | Forward, real quotes | 100 logged cluster tickets with both the quoted and the product multiplier; adopt the threshold only if quotes below it show lower realised value |
| T1 worst-tenth tie-break | Cannot be promoted statistically | Needs about 1,000 flagged legs for a 3-point gap at t 3.0 (2,250 for 2 points). Offer to Blaine as a free tie-break or drop it |
| V1 / I1 accuracy fields | CLA-217 §8 | Unchanged: dated charted source, walk-forward gain, continuous control, leak canary, real-price gap; stop after 300 flagged legs and 8 weeks under 2.0 points |

**Rollout order if approved:** V2 and V5 first (no cost), then V4 in shadow with the forward log, then E1 and E2 at the 50% setting, with every replacement following §4.5. Stake effect of the shadow phase: $0.00.

---

## 10. Verified, not verified, limitations

**Verified [M]**
- Every table in §3 was printed by a `jq` program saved in the README; extracts are in the scripts folder.
- Context joined for all 4,377 receiver-leg rows (no missing team-game).
- The placebo behaves: different-game pairs correlate +0.003 ± 0.003.
- All 422 NFL ledger rows mapped to a parsed leg (0 unmapped).

**Not verified**
- The Python in §6.2 has not been executed.
- Kalshi quotes for the walk-forward legs do not exist before December 2026, so every hit-rate table is against model probabilities, not asks.
- Stakes of winning tickets are not in the ledger; dollar shares in §3.6 use lost tickets only.
- Whether Kalshi's quote for a same-game stack is the product of asks at 100x and above (M1 needs it).
- Dependence between a quarterback's yardage floor and his own TD floor, and between passing floors and team-total tails, was not measured.

**Limitations**
- The receiver file omits dressed players with no stat row, so floor hit rates are upper bounds [C: CLA-118]. This affects levels, not the bucket contrasts or the pair correlations.
- The quarterback baseline is a simple ratio model that under-rates its floors by 1.1 points. Correlations use standardised residuals; a bias of that size moves them by under 0.002.
- Buckets describe the expected starter; yards are the listed starter's. In 11% to 16% of team-games they are different men.
- Tail probabilities are class base rates, not a model on the closing line. The classes are defined relative to the close, which removes most of the level effect.
- Real-ticket evidence is 48 tickets on five slate days, with 3 wins. It illustrates the rules and cannot test them.
- The 50% cap and the three-leg cluster size are choices, not estimates.
- The worst-tenth lead was found by looking at 24 cells; treat its z of −1.60 accordingly.

---

## 11. Files and reproduction

Folder: `research/claude_architect/reports/CLA-312_scripts/`.

| File | Content |
|---|---|
| `README.md` | The `jq` programs exactly as run, inputs, field guide |
| `ctx.json` | Team-game lookup: bucket, flags, implied total, starter change, starter yards, last-8 mean |
| `rl.jsonl` | 4,377 receiver floor legs at 0.90+ (one per player and market) with context |
| `fl_all.jsonl` | Receiver floor legs at 0.80, 0.85 and 0.90 with bucket, starter yards and week |
| `ql.jsonl` | 1,560 walk-forward quarterback yardage floor legs |
| `tgc.jsonl` | Team-game sums at 0.90+ with the quarterback leg attached |
| `tg2.jsonl` | Team-game sums at 0.80 and 0.90 for floors and ceilings |
| `led_nfl.jsonl` | The 422 NFL ticket-leg rows from the loss-autopsy ledger |
| `tix.jsonl` | 48 tickets with cluster sizes, cluster misses, in-game counts |

No file outside that folder and this report was written.
