# Round 059 report — forward held-out scoring of frozen rules (paper only)
Prereg 53f356e13 committed Dec 16 2026 7:30 AM PT (git time; the PREREG header's "~7:40" is wrong, git is authoritative), before any step ran. No bets, orders, RFQs or quotes. No protected DB opened; data/lineups.db read once with mode=ro (one MAX query). No process touched. No rule was changed; every script ran unchanged at its freeze commit (r001 heldout_r001.py, r003 8484d0687, r008 76332de6c).

## Counterargument first
- **Very few held-out dates.** The forward tracker has scoreable legs for Dec 10–13 (four fresh dates), a stale Dec 14 (logged ~21 h before tip) and only 5 legs on Dec 15 (2 in the r001 band). There are no NHL or NBA tracker rows after Dec 13. Date-level bootstraps over 3–5 clusters are unreliable.
- **Not unseen by the loop.** Dec 10–14 were already scored leg-level by score_day and r001 Q1 by round 013. The rules were frozen before those games and were applied exactly as frozen, so they count as held-out. But nobody should read this as a blind test.
- **Interim windows.** r003's frozen window is Dec 10–16 and r008's is Dec 11–17. Dec 16–17 have not been played yet.
- **Dec 15 adds nothing.** Dec 15 is settled, but the tracker only logged 5 NCAAB moneyline legs (all hit), so no rule gets a new eligible date from it.

## Exposed vs held-out counts
| rule | exposed (design) | held-out dates scored | held-out legs | frozen minimum |
|---|---|---|---|---|
| r001 Q1 K=12 (random 12 legs, one per game, ask .80–.95) | 7 dates Dec 3–9 | 5 (Dec 10–14; Dec 15 has 2 games, so skipped) | 1,991 rows, 1,989 in band | ≥ 5 dates |
| r001 Q1 K=16 | 7 | 4 (Dec 10–13) | same | — |
| r003 CBB overs (YES y − ask) | 7 dates Dec 3–9 | 4 (Dec 10–13; Dec 14 has only stale legs; Dec 15 none) | 1,025 primary (568 YES), 94 stale dropped | ≥ 5 dates and ≥ 100 YES legs |
| r008 model edge (EDGE p ≥ ask + .03) | 7 dates Dec 3–9 | 3 (Dec 11–13) | 3,057 primary, 434 EDGE, 494 stale dropped | ≥ 5 dates and ≥ 300 EDGE legs |
| NHL freezes R028 SEL, R036 PAIR, R037 PAIR 50/100 + rollover, R038 PAIR 500 | Oct–Dec 14 | **0** | 0 | ≥ 10 dates |
| R022 freeze (CM 1000x, F/FM 50–100x, no low rungs) | Oct 9–Dec 14 | **0** | 0 | ≥ 7 settled slates |

## 1. Round 001 held-out (heldout_2026-12-10_2026-12-15)
- K=12: realized all-hit 17.6% vs ask product 23.6%. Ratio **0.743, date-bootstrap CI [0.619, 0.852]** on 5 dates. That meets the frozen bar (CI below 1 on ≥ 5 dates), with the same numbers as round 013, because Dec 15 adds no eligible date. Per date: Dec 10 0.70, Dec 11 0.50, Dec 12 0.83, Dec 13 0.91, Dec 14 0.77 (stale, ~21 h lead). Without Dec 14 the 4 fresh dates also come out at about 0.74.
- K=16: 10.3% vs 15.2%, ratio 0.680 [0.522, 0.833] on 4 dates. That is below the 5-date minimum, so no call.
- Single legs hit close to the ask every date (Dec 10 89.3% vs 88.8%; Dec 12 87.9% vs 88.8%). So the joint shortfall comes from spread across games and dates, not from single legs being overpriced.
- Frozen single tickets, K=12, descriptive (5 tickets, no call). R_ask: misses 2, 0, 0, 2, 1 = 5 vs 3.19 expected from the asks; all legs hit on 2 of 5 tickets vs 2.60 expected. R_model: misses 2, 1, 1, 0, 0 (2 of 5 all-hit). R_gap: misses 1, 3, 5, 3, 1 = 13 vs 9.70 expected (0 of 5 all-hit).
- What this means: **asks overstate the joint chance that 12 high-ask legs all hit, by about a quarter.** That is a statement about price, not an edge, and it points against long tickets.

## 2. score_day Dec 15
daily/2026-12-15: 5 legs, 5 games, all NCAAB moneyline YES, all hit. Median lead 36 h, so these are stale. Not usable.

## 3a. Round 003 CBB overs, interim (r003_heldout_2026-12-10_2026-12-15.json)
- Q1 YES (overs): y − ask **−0.22 pp**. Game CI [−4.99, +4.05], 568 legs, 144 games, 4 dates. Supplementary date CI [−2.50, +5.99].
- Q1 NO (unders): −3.60 pp [−9.53, +1.77].
- D (YES − NO): +3.38 pp. Game CI [−4.15, +11.26], date CI [−1.62, +19.71].
- Frozen bar not met (4 dates < 5). The point estimate is near zero and the sign is opposite to what was claimed on exposed data (overs −4.8 pp). **INCONCLUSIVE, leaning FALSIFIED-direction:** the exposed overs shortfall does not show up forward so far.

## 3b. Round 008 model edge, interim (r008_heldout_2026-12-11_2026-12-15.json)
- EDGE legs: y − ask **−1.42 pp**. Game CI [−7.20, +3.85], date CI [−8.58, +3.32], 434 legs, 122 games, 3 dates. FLAT −1.43, NEG −1.64. Slope of (y − ask) on edge: −0.008 [−0.36, +0.36]. Brier of p minus Brier of ask: +0.0031 (model worse than ask). EDGE Brier +0.0123.
- Leaving one date out: −0.43, −0.60, −3.00. By date: Dec 11 −8.6 (53 legs), Dec 12 −1.9 (273), Dec 13 +3.3 (108).
- Frozen bar: PASS needs ≥ 5 dates; FAIL needs point ≥ 0. Neither holds, so **INCONCLUSIVE (interim, 3 dates).** The direction matches the exposed finding: model edge is not a selection signal and legs hit at or below the ask whatever the edge.

## 4. Readiness of the NHL and prop freezes
- R028/R036/R037/R038: score Dec 16+ only (Dec 15 excluded by freeze). Dec 16 games had not been played at run time. The freezes also need DFO captures before tip, and data/lineups.db dfo_lines still ends at **2026-12-12 03:44 UTC (Dec 11 7:44 PM PT)**. The forward tracker has no NHL rows after Dec 13. Result: **0 held-out dates now, and none will become scoreable unless DFO capture and a slate-wide NHL points + assists placement-ask capture resume.**
- R022 freeze (Dec 15–21): needs a complete KXNBAPTS/3PT/NHLPTS/AST pool with ask age ≤ 3 h. The tracker has no NBA or NHL rows after Dec 13, and round 057 found no near-tip prop asks in file sources after Dec 13. **0 slates.**
- Round 050 G2 50x proposal: not frozen. Unchanged.

## Does anything held-out support changing how tickets are built?
**No new support.** The only held-out result that meets its frozen bar is round 001 K=12 (ratio 0.743 [0.619, 0.852], 5 dates, already reported in round 013). It is a pricing fact: 12-leg all-high-ask tickets hit about 26% less often than the ask product says. It supports caution about leg count and the existing finding that parlays fall below the ask product. It does not identify a profitable build. r003 and r008 are interim and inconclusive. The NHL pair and SEL rules behind recent ticket ideas have 0 held-out dates.

## Next
Re-run r003 (window to Dec 16) and r008 (to Dec 17) once those dates settle. Both are only verdict-eligible if the tracker logs fresh (≤ 3 h) legs on enough dates; currently the Dec 14+ logging is stale or sparse. The NHL freezes stay unscoreable until DFO and an NHL props placement capture exist. Starting those is an operator decision; nothing was started here.

VERDICT_SUMMARY: Forward held-out of frozen rules — r001 K=12 ask-product overstatement holds, 0.743 [0.619, 0.852] on 5 held-out dates (Dec 15 adds none); r003 CBB overs interim −0.22 pp [−4.99, +4.05] on 4 dates and r008 model-edge interim −1.42 pp [−7.20, +3.85] on 3 dates, both INCONCLUSIVE (below date minimum); NHL freezes R028/R036/R037/R038 and R022 have 0 scoreable held-out dates (DFO ends Dec 11, no NHL/NBA prop placement capture after Dec 13); nothing held-out supports a ticket-building change; confidence: low-moderate (few dates; r001 result is pricing, not edge)
