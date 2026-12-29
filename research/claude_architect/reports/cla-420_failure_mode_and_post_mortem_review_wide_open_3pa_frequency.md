# CLA-420 — Failure-mode and post-mortem review: wide-open 3PA frequency, 6+ ft (catalog item NBA-04)

Claude Architect Worker 7, 2026-12-27 (Pacific). Research only: $0 at risk, no production file edited, no order or
RFQ, no database opened. Scope is NBA threes legs (Kalshi `KXNBA3PT`, `KXNBA3PTPROT`; Dabble threes), one of the six core
sports. Outcomes are used through games of 2026-12-26 only; nothing from 2026-12-27 onward was opened.

Tags: **[M]** measured here (program in appendix A or `CLA-420_scripts/README.md`); **[C: id]** carried from an
earlier brief, not re-run; **[J]** my judgement.

This is the fourth brief on NBA-04. CLA-141 validated it (rejected), CLA-231 prototyped a shadow feed (zero weight),
and CLA-326 wrote leg-selection rules (zero weight for the openness part). This brief asks a different question: when
our threes legs and tickets lost, did the wide-open/volume mechanism cause it, and would any rule built on it have saved a
ticket? It also checks the other side: did we pass winners the mechanism would have picked?

---

## 1. Executive summary

1. **Threes legs rarely decided a ticket.** 144 placed tickets (Dec 1–25) held 1,041 threes ticket-legs (688 unique
   leg-sides). Those tickets had 832 missed legs in all, 121 of them threes. In only **4 of 144 tickets** were the threes
   legs the only misses. One ticket of the 144 came clean. The threes block came clean on 70 of 143 fully priced tickets,
   against 72.8 expected from the asks [M]. **No threes-leg rule can raise ticket hit rate by more than 4 tickets in 144
   (2.8%).** Two of those four were the all-threes-NO mega tickets of Dec 16 (56 and 66 legs, clean probability at
   their asks 0.22% and 0.10%). Each missed 6 legs, against 5.8 and 6.5 expected. They lost because of how they were
   built, not because the threes model failed.
2. **Placed threes legs ran at or above their price.** On 662 unique priced placed legs the hit rate was 89.3% against an
   average ask of 88.1% (+1.2 ± 1.2 pp, date-clustered; Brier against ask 0.0926) [M]. Protected YES floors went 86.9%
   against 87.1% (99 legs, 4 dates). On the Dec 21 protected slate they missed 8 against 8.6 expected. Selection added
   value: at 80c+ with tight quotes, placed legs beat the mid by +3.5 ± 1.9 pp (YES, 187) and +3.1 ± 1.0 pp (NO, 259).
   Passed legs were at the mid: +1.3 ± 1.5 (YES, 404) and −0.5 ± 1.1 (NO, 1,325) [M]. The post-mortem ledger lists 1,856
   NBA threes "passed winners", but the passed pool as a whole carried no missed value.
3. **How the threes legs failed** [M], from the 49 unique misses that joined to box scores:
   - YES floor misses (25) were mostly cold shooting on normal volume. In 13 of the 25 the player took at least 67% of his
     expected attempts. Across all 25 misses, 2.5% of attempts went in. Five were attempt shortfalls and five were minutes collapses. Wide-open
     frequency is an opportunity measure, so at most the 5 attempt shortfalls are in its reach.
   - NO ceiling misses (24) were volume surges: 17 of the 24 came with attempts at least 1.33× expected (mean 1.51×), plus
     61.7% shooting. But the surge rate does not depend on set-jumper share: 15.3% in the top tercile and 17.5% in the
     bottom (1,351 NO legs at 80c+).
4. **Openness rules lose the two-sided count.** Across 7 features × 2 sides, no universe tercile beats the mid by
   3 SE [M]. The best-motivated rule, refusing NO ceilings for high set-jumper-share shooters, walk-forward: −2.1 ± 1.6 pp
   against the rest (1,155 test legs). A shifted mid scores Brier 0.07932 against 0.07930 for the plain mid, so the rule
   is slightly worse. Applied to the placed tickets it removes 15 missed ticket-legs and 99 winning ones (114 ticket-legs on
   45 tickets). It rescues **zero** tickets and cuts the average posted multiplier on touched tickets by a factor of 0.78.
5. **The one failure mode that clears a significance check is not about openness: quote width.** Placed threes legs
   whose last pre-tip quote spread was 5c or more hit 9 of 14 against an 86.7% mid (−22.4 pp; one-sided binomial
   P = 0.029). Legs under 3c hit +3.3 pp above the mid (391 legs). Two caveats:
   - The width was measured at the last pre-tip quote. At bet time (receipts) only 5 unique legs were 5c or wider. Two of
     them missed, and both were one player in one game (Trey Lyles 3+ and 4+ NO, Dec 16, 7–8c wide).
   - CLA-125 already found this trap ([C: CLA-125] filter quotes under 5c). The gate has a 4c cap in
     `_oos_hard_leg_checks` (`preplacement_gate.py:107`, `:1136–1160`), but the placer's default is `--max-spread 0.08`
     (`fast_parlay_placer.py:1065`).

   This is a replication and an alignment question, not a new rule.
6. **Dabble threes are the weakest Dabble legs measured, but openness does not fix them.** 182 graded Dabble threes
   legs (177 in 16-leg slips) hit 59.3% against a rated 63.8%, with Brier 0.2436, close to a coin's 0.25 [M]. Unders at
   2.5 and 3.5 did worst: 51.1% (45 legs) and 33.3% (9) against about 63–66% rated. Walk-forward, unders on
   low-set-share shooters ran −10.7 ± 7.7 pp, and unders on high-volume shooters −9.1 ± 7.0. These are forward-test
   candidates under 1.5 SE. The low-set-share direction also contradicts the Kalshi NO-ceiling direction, so I treat it as
   noise until it shows up forward.
7. **Two audit defects in the post-mortem inputs** [M]:
   - 201 of 231 protected threes ticket-legs in `legs_all.jsonl` have no `actual`, threshold or minutes, so the pipeline
     cannot classify protected misses at all.
   - `actual` disagrees with the ESPN box makes on 8 of 594 joined plain rows (for example, Kris Dunn: `actual` 4, box 1).
     The graded `result` was right on every row, but margins and "missed by one" tags built from `actual` are not.

   Separately, the counterfactual file records passed winners but not passed losers, so a reader sees only one side.

**Verdict.** NBA-04 stays at zero weight, consistent with CLA-141, CLA-231 and CLA-326. For ticket hit rate, the useful
lessons from the threes post-mortem concern construction, not openness:
- Do not build all-threes-NO blocks of 50+ legs.
- Line up the placer's quote-width default with the gate's 4c.
- Re-check width before late waves.
- Fill the protected-leg outcome gap so protected misses can be audited.

All are proposals for Blaine; nothing here is promoted. Section 8 lists them, section 10 has the forward tests and
promotion criteria.

---

## 2. Data, panels and timing guards

### 2.1 Sources [M]

| Source | Use | Rows / span |
|---|---|---|
| `research/loss_autopsy/legs_all.jsonl` | placed ticket-legs with ask, result, ticket miss count | 1,041 NBA threes ticket-legs, 144 tickets, 15 dates Dec 1–25 |
| `research/loss_autopsy/counterfactuals_all.jsonl` | the pipeline's missed-leg / passed-winner records | 216 Kalshi threes missed ticket-legs, 1,856 NBA 3PM passed winners, 152 Dabble threes misses |
| `CLA-231_scripts/feat231.jsonl` [C: CLA-231] | as-of shot-class features (strictly prior games) plus realized makes, attempts, set attempts, minutes | 7,079 player-games, 2026-27 |
| `CLA-141_scripts/legs141.jsonl` [C: CLA-141] | every Kalshi NBA threes leg with last pre-tip bid/ask, production `cp`, result, as-of features | 3,420 `KXNBA3PT` legs, 17 dates Dec 3–25 |
| `CLA-141_scripts/dab141.jsonl` [C: CLA-141] | graded Dabble threes legs with rated probability `pf` and features | 182 threes legs (non-null `pf`), Oct 21–Dec 25 |
| `CLA-326_scripts/p4_fwd26_threes.jsonl` [C: CLA-326] | Dec 26 YES threes legs with volume flags built from games through Dec 25 | 35 unique legs |
| `data/real_bets/dec16_*, dec18_*, dec21_*, dec23_*` | bid/ask at bet time for the wide-quote check | pre-bet fields only |

**Measure quality.** No closest-defender data is on disk [C: CLA-141 §2]. "Wide-open" is the set-jumper twin built
from ESPN shot labels: `wosh` (set-jumper share of 3PA) and `wo36` (set-jumper 3PA per 36). Earlier briefs reported its
correlation with plain attempts per 36 as 0.989 [C: CLA-231 §7.4] or 0.80 [C: CLA-326]. The catalog metric as defined
(NBA Stats `CloseDefDistRange = 6+ Feet - Wide Open`) is still untested. The twin is the best proxy available here.

### 2.2 Panels

- **Placed panel (P):** the 1,041 ticket-legs. They collapse to 688 unique leg-sides, of which 662 are priced and not void.
- **Joined placed panel (PJ):** 736 ticket-legs joined to a feature row on date plus player code, with codes shared by two
  players dropped (50). The box outcome agrees with `result` on all 736. Joins are missing for Dec 22–23 and part of
  Dec 25 because `data/raw/nba_v2/summary/` has no files for those games [C: CLA-231 coverage hole].
- **Universe (U):** the 3,420 legs of `legs141.jsonl`; 485 are matched to a placed leg and 2,778 have a box outcome.
  This is the two-sided panel. Passed winners and passed losers both live here.

### 2.3 Timing guards

- Every feature (`wosh`, `wo36`, `t36`, `fg3`, `push`, `das`, `dat`, `pm`, `mu3`) uses only games before the leg's date
  [C: CLA-231 §4.2, history mode].
- Tercile cut-offs are **expanding**: for each test date they come from universe legs of the same side on earlier
  dates, with at least 60 prior legs (40 for Dabble). The walk-forward shift for U2 is estimated on earlier dates only and
  shrunk by `n/(n+200)`.
- The universe quote is the **last pre-tip** quote, which comes after most placements. It is a fair price reference for
  calibration. As a pre-bet filter it carries look-ahead, and §5.3 checks the width finding against bet-time receipts
  for that reason.
- Dec 27 and later: no results opened. Dec 26 results come only from the CLA-326 extract.

---

## 3. Failure inventory: what actually lost

### 3.1 Placed unique legs against their ask (P1) [M]

Unique priced non-void leg-sides; `d` = hit − ask in pp, ± date-clustered SE.

| Cell | n | dates | hit | ask | d (pp) | Brier vs ask |
|---|---|---|---|---|---|---|
| All | 662 | 14 | 89.3% | 88.1% | +1.2 ± 1.2 | 0.0926 |
| YES protected (`KXNBA3PTPROT`) | 99 | 4 | 86.9% | 87.1% | −0.2 ± 1.1 | 0.1077 |
| YES plain | 174 | 12 | 87.9% | 84.8% | +3.1 ± 1.7 | 0.1034 |
| YES rung 1 | 164 | 12 | 88.4% | 86.3% | +2.1 ± 1.7 | 0.0962 |
| YES rung 2 | 22 | 8 | 81.8% | 74.7% | +7.1 ± 6.9 | 0.1722 |
| YES ask < 85c | 90 | 11 | 80.0% | 77.2% | +2.8 ± 2.9 | 0.1567 |
| YES ask 85–90c | 90 | 11 | 88.9% | 87.5% | +1.4 ± 3.0 | 0.0988 |
| YES ask 90c+ | 93 | 12 | 93.5% | 92.0% | +1.5 ± 2.6 | 0.0608 |
| NO all | 389 | 11 | 90.5% | 89.8% | +0.7 ± 1.2 | 0.0839 |
| NO ask < 90c | 166 | 10 | 89.2% | 85.1% | +4.1 ± 2.0 | 0.0927 |
| NO ask 90c+ | 223 | 10 | 91.5% | 93.3% | −1.8 ± 1.1 | 0.0774 |

The one soft cell is placed NO ceilings at 90c+ (−1.8 ± 1.1). CLA-141 saw no shortfall on the full plain-series panel
(661 legs, 94.1% against 94.2%) [C: CLA-141]. BP-59 already refuses plain `KXNBA3PT` NO at 80c+
(`preplacement_gate.py:160`, `:336–350`), so this cell no longer reaches live tickets on the plain series.
`KXNBA3PTPROT` NO legs pass BP-59 [C: CLA-326].

### 3.2 Ticket attribution (P2) [M]

| Measure | Value |
|---|---|
| Tickets holding at least one threes leg | 144 |
| Tickets with zero misses (`ticket_n_missed == 0`) | 1 |
| Missed legs on those tickets, all markets / threes only | 832 / 121 |
| Threes block clean (all threes legs hit), priced tickets | 70 of 143, expected 72.8 from the asks |
| Tickets with any threes miss | 73 |
| **Tickets whose only misses were threes legs** | **4** (3 NO-only, 1 YES-only) |

Threes block clean, by block size: 1–2 legs 33 of 40 (32.5 expected); 3–4 legs 14 of 27 (15.0); 5–9 legs 18 of 44 (18.4);
10+ legs 5 of 32 (6.9). The block is at its price at every size. (`ticket_won` counts cash-outs as wins
[C: loss-autopsy traps], so all of the above uses `ticket_n_missed` and leg `result`.)

**The four tickets threes alone killed** [M]:

| Ticket tag | Date | Legs | Threes misses | What happened |
|---|---|---|---|---|
| `D16_NO3PT500` | Dec 16 | 56, all threes NO, 13 games | 6 (5.8 expected) | clean probability at asks 0.22%; attempts at or above expectation on all six misses (1.05–2.4×; four of six past 1.33×) |
| `D16_NO3PT1000` | Dec 16 | 66, all threes NO, 13 games | 6 (6.5 expected; P(≥ 6) = 0.63) | clean probability 0.10%; the same six misses |
| `DEC10B` | Dec 10 | 15, 7 threes | 1 | Anfernee Simons 1+ YES at 0.83: 5 attempts against 4.7 expected, 0 made. Cold shooting on normal volume |
| `GB50` | Dec 10 | 47, 16 threes | 2 | Cissoko 4+ NO (7 attempts against 4.2) and G. Santos 3+ NO (6 against 2.4): two surges |

Five of the six Dec 16 misses came from shooters with set-jumper share ≥ 0.67 (Toppin 0.83, Lyles 0.88, Oubre 0.83,
Mobley 0.81, Merrill 0.67; Reaves 0.42). That is what prompted the tests in §4.3. They found no effect in the universe.

### 3.3 Unique missed legs (P3) [M]

71 unique missed leg-sides: 37 NO and 34 YES.
- **Missed by one:** 27 of the 37 NO misses finished exactly on the threshold. Among YES misses, 22 of 34 were one short
  and 20 of 34 made zero threes.
- **Minutes:** six YES misses had under 20 minutes; Josh Green played 3 minutes, Dillon Brooks 8 and Pelle Larsson 17,
  against 25–32 minutes recent.
- **DNPs:** none.

### 3.4 Slate clusters [M]

| Slate | Cell | Legs | Misses | Expected | Note |
|---|---|---|---|---|---|
| Dec 21 | protected YES threes (`D21_PROT80_*` and others) | 62 | 8 | 8.6 | at price; 4 of 8 were attempt shortfalls (1 attempt against 3.6–5.7 expected) |
| Dec 22 | DAL–GSW single-game tickets (`D22_TODAY_*`) | 10 | 3 NO | 0.9 | P(≥ 3) = 0.063; no box file on disk, so mechanism unknown |
| Dec 26 | YES threes, all placed | 35 | 8 | 4.2 | P(≥ 8) = 0.064; 6 of 8 in two games (DET–CHI 3, MEM–LAC 3); protected 17 of 21 against 19.2 |

§5.4 checks whether these clusters show real same-game dependence. It finds none.

---

## 4. The topic: did the wide-open / volume mechanism cause the failures?

### 4.1 Miss decomposition on joined placed legs (P3, unique leg-sides) [M]

`xa = pm · t36 / 36` (expected attempts from projected minutes and as-of 3PA per 36). Mode, checked in this order:
`minutes` if `ymin < pm − 8`; `attempts` if `ytpa < 0.67·xa`; `attempts_up` if `ytpa > 1.33·xa`; else `normal_volume`.

| Group | n | minutes | attempts short | attempts up | normal volume | mean `ytpa/xa` | 3P% on the night | prior `fg3` |
|---|---|---|---|---|---|---|---|---|
| YES misses | 25 | 5 | 5 | 2 | **13** | 0.77 | **2.5%** | 0.380 |
| YES hits | 188 | 10 | 13 | 55 | 110 | 1.14 | 41.4% | 0.378 |
| NO misses | 24 | 0 | 1 | **17** | 6 | **1.51** | 61.7% | 0.348 |
| NO hits | 228 | 18 | 57 | 48 | 105 | 0.96 | 32.4% | 0.345 |

Reading [J]:
- A YES floor miss is mostly a shooting outcome. Prior 3P% does not separate misses from hits (0.380 vs 0.378). An
  opportunity metric can address at most the 5 attempt shortfalls, and they are noisy: hits had 13 such nights too.
- A NO ceiling miss needs a volume surge plus hot shooting. Surges occur on 21% of NO hits as well (48 of 228), so a
  surge alone is not a miss.

### 4.2 Expanding-tercile screen against the mid (U1, tight quotes, ask 80–99c) [M]

`d` = hit − mid (pp) ± date-clustered SE. "Placed" columns restrict to `placed = true`.

| Feature | Side | low tercile | mid tercile | high tercile | placed low | placed high |
|---|---|---|---|---|---|---|
| `wosh` set share | YES | 167: +0.8 ± 2.8 | 172: +0.9 ± 1.3 | 172: +3.3 ± 2.7 | 79: +1.5 ± 3.9 | 41: +8.3 ± 2.5 |
| `wosh` | NO | 497: +0.6 ± 1.5 | 538: +1.2 ± 1.6 | 458: −2.6 ± 1.6 | 82: +9.8 ± 1.2 | 68: −4.7 ± 3.8 |
| `wo36` set 3PA/36 | YES | 171: +0.3 ± 2.3 | 163: +2.7 ± 2.2 | 177: +2.1 ± 2.9 | 70: −0.5 ± 4.7 | 52: +9.3 ± 3.2 |
| `wo36` | NO | 475: −1.5 ± 1.6 | 542: +0.3 ± 1.8 | 476: +0.6 ± 1.8 | 90: +3.5 ± 1.5 | 67: +2.1 ± 3.2 |
| `t36` 3PA/36 | YES | 171: −0.6 ± 2.1 | 164: +3.4 ± 1.6 | 176: +2.3 ± 2.6 | 47: −4.3 ± 4.6 | 62: +5.3 ± 3.3 |
| `t36` | NO | 501: −0.6 ± 1.4 | 474: −1.2 ± 1.4 | 518: +1.2 ± 1.2 | 95: −1.3 ± 2.7 | 67: +5.5 ± 2.5 |
| `push` pull-up share | YES | 172: +1.5 ± 3.5 | 169: +3.3 ± 2.8 | 170: +0.3 ± 2.4 | 44: +6.2 ± 3.7 | 76: +0.9 ± 4.0 |
| `push` | NO | 491: −1.6 ± 2.0 | 482: +1.6 ± 1.5 | 520: −0.5 ± 1.5 | 80: −1.3 ± 3.8 | 80: +8.7 ± 1.3 |
| `fg3` shrunk 3P% | YES | 183: +2.6 ± 1.7 | 167: −3.3 ± 3.0 | 161: +5.8 ± 2.0 | 45: +3.9 ± 3.6 | 70: +4.4 ± 2.9 |
| `fg3` | NO | 441: +0.2 ± 1.4 | 528: +1.5 ± 0.9 | 524: −2.2 ± 2.0 | 88: +2.2 ± 2.5 | 62: +4.2 ± 2.4 |
| `das` opp set 3PA allowed | YES | 176: +5.3 ± 2.9 | 170: +1.8 ± 2.8 | 165: −2.2 ± 2.3 | 60: +8.3 ± 3.3 | 53: −5.9 ± 5.7 |
| `das` | NO | 519: −1.3 ± 1.6 | 528: +1.1 ± 1.1 | 446: −0.4 ± 1.8 | 60: +2.4 ± 3.6 | 82: +2.0 ± 3.1 |
| `dat` opp 3PA allowed | YES | 164: +4.8 ± 3.2 | 144: +2.2 ± 2.4 | 203: −1.2 ± 2.2 | 61: +5.7 ± 3.8 | 72: −2.3 ± 3.5 |
| `dat` | NO | 504: −1.1 ± 1.7 | 408: +2.1 ± 1.4 | 581: −0.9 ± 1.9 | 59: +1.9 ± 3.1 | 97: +2.1 ± 2.7 |

Reading [J]:
- No universe high-minus-low contrast reaches 2 SE. The largest is `fg3` YES high +5.8 ± 2.0, and its middle tercile is
  −3.3, so it is not monotone.
- The opponent-allowance terciles on YES have the wrong sign for a mechanism (floors against teams that allow fewer
  threes did *better*). That is consistent with CLA-141's finding that the mid already holds the allowance.
- The placed-subset columns have only 41–97 legs on about 8 dates, and their clustered SEs are too small; binomial SEs are
  about ±3.6–4.5 pp. The biggest placed contrast is NO `wosh` low +9.8 against high −4.7 (14.5 pp, about 2.7 SE under
  binomial errors). It is an interaction between our selection and the feature that the universe does not show. Over the
  64 looks in §10.1 it is not significant. I log it as forward test F3 at zero weight.

### 4.3 High set-share NO ceilings, walk-forward (U2, ask 85–99c, tight) [M]

Rule tested: flag a NO ceiling when `wosh` is above the expanding 66.7th percentile. The cut-off ran 0.753–0.777. Each
date's mid is shifted by the effect estimated on earlier dates, shrunk by `n/(n+200)`.

| Arm | n | dates | hit | mid | d (pp) |
|---|---|---|---|---|---|
| flagged (high `wosh`) | 354 | 15 | 90.1% | 90.7% | −0.6 ± 1.7 |
| rest | 801 | 15 | 91.6% | 90.1% | +1.5 ± 1.3 |
| low tercile | 371 | 15 | 91.4% | 89.5% | +1.9 ± 1.7 |
| **flagged − rest** | | | | | **−2.1 ± 1.6** |
| placed flagged | 61 | 8 | 86.9% | 89.3% | −2.4 ± 3.7 |
| placed rest | 162 | 8 | 95.1% | 89.3% | +5.7 ± 0.8 |

Brier on the 1,155 test legs: plain mid 0.07930, walk-forward shifted mid 0.07932. **The shift does not improve
calibration.** On Dec 16, the date that motivated the rule, flagged NO legs at 85c+ with tight quotes missed 1 against 3.8
expected. The Dec 16 ticket misses were legs below 85c or with wide quotes (§5.3).

### 4.4 Is the surge itself predictable from openness? (U3, NO legs 80c+, box-joined, n = 1,351) [M]

| `wosh` tercile | n | surge rate (`ytpa ≥ 1.5·xa`) | mean `ytpa/xa` | SD | miss rate | 1 − mid | miss given surge | mean `t36` | mean `push` |
|---|---|---|---|---|---|---|---|---|---|
| high | 450 | 15.3% | 0.97 | 0.58 | 11.8% | 11.8% | 38% | 5.40 | 0.12 |
| middle | 450 | 16.2% | 1.00 | 0.55 | 10.0% | 10.8% | 37% | 6.07 | 0.22 |
| low | 451 | 17.5% | 1.05 | 0.47 | 13.7% | 12.9% | 37% | 6.89 | 0.43 |

The surge rate falls slightly as set share rises, and the miss rate in every tercile sits within 1 pp of the mid.
High-set-share shooters have more variable volume relative to their mean (SD 0.58 against 0.47). That is what lower-volume
role players show anyway (mean `t36` 5.4 against 6.9), and the price already holds it.

### 4.5 Dabble threes (D1) [M]

182 graded legs with a rated probability `pf`, over 24 dates (Oct 21–Dec 25); 177 were in 16-leg slips. Hit 59.3% against
63.8% rated; Brier 0.2436. The 32 Dabble points legs in the same file have Brier 0.2478. The post-mortem ledger records
152 Dabble threes misses (Oct 21–Dec 26; 128 unders, of which 71 missed by one or less; 127 tagged `variance`).

| Side / line | n | hit | rated |
|---|---|---|---|
| Under 1.5 | 95 | 66.3% | 64.1% |
| Under 2.5 | 45 | 51.1% | 63.3% |
| Under 3.5 | 9 | 33.3% | 65.5% |
| Over 0.5 | 16 | 56.3% | 65.4% |
| Over 1.5 | 16 | 62.5% | 61.1% |

Walk-forward cells (expanding cut-offs, at least 40 prior legs; 124 test legs, 20 dates; `d` = hit − rated):

| Cell | n | d (pp) |
|---|---|---|
| all test legs | 124 | −0.5 ± 4.4 |
| Under, low `wosh` | 34 | −10.7 ± 7.7 |
| Under, high `wosh` | 43 | +7.5 ± 6.3 |
| Under, line 2.5+ | 36 | −8.2 ± 6.1 |
| Under 1.5 | 59 | +6.6 ± 6.0 |
| Under, high volume (`t36` top third) | 33 | −9.1 ± 7.0 |
| Under, lower volume | 62 | +6.3 ± 7.2 |
| Over, all | 29 | −5.3 ± 8.7 |

Reading [J]: the full-sample miss is front-loaded. The walk-forward sample, which starts later, is at its rating overall
(−0.5 pp). The cells point to one story: Dabble threes Unders at 2.5+ on high-volume shooters are overrated. But no cell
reaches 1.5 SE. The set-share direction (low set share fails) is the opposite of the Kalshi NO direction in §4.2. That is
forward test D-F1, not a rule. Under the 16-leg constraint, the action it would imply is a **swap**: replace such an
Under with the same player's Under 1.5 or with another player. It never means a 15-leg slip.

---

## 5. Two-sided counterfactuals

### 5.1 Placed against passed (U4, tight quotes, ask 80–99c) [M]

| Side | Arm | n | wins | losses | hit | mid | d (pp) | Brier vs mid | Brier vs `cp` |
|---|---|---|---|---|---|---|---|---|---|
| YES | placed | 187 | 169 | 18 | 90.4% | 86.9% | +3.5 ± 1.9 | 0.0863 | 0.0861 |
| YES | passed | 404 | 348 | 56 | 86.1% | 84.9% | +1.3 ± 1.5 | 0.1180 | 0.1178 |
| NO | placed | 259 | 238 | 21 | 91.9% | 88.8% | +3.1 ± 1.0 | 0.0750 | 0.0747 |
| NO | passed | 1,325 | 1,161 | 164 | 87.6% | 88.1% | −0.5 ± 1.1 | 0.1039 | 0.1041 |

By band, the one passed cell that looks better than placed is YES 85–90c: 122 passed legs at +5.7 ± 2.2 against 74 placed
at +2.8 ± 3.1. Its neighbours, YES 90–95c, run the other way (passed −0.8, placed +3.9). **There is no consistent
pool of passed winners to recover.** The 1,856 "passed winners" in `counterfactuals_all.jsonl` are matched by about 220
passed losers at 80c+ that the file does not list.

### 5.2 Veto rules applied to the placed tickets (T1) [M]

A vetoed leg is removed; the ticket keeps its other legs. "Rescued" = every miss on the ticket was a vetoed leg. The
multiplier factor is the product of the vetoed legs' asks: the posted multiple shrinks by that factor.

| Rule | Tickets touched | Ticket-legs vetoed | of which misses | Rescued | Mean multiplier factor on touched tickets |
|---|---|---|---|---|---|
| Quote ≥ 5c at last pre-tip | 22 | 27 | 9 | **0** | 0.863 |
| NO ceiling with `wosh > 0.765` | 45 | 114 | 15 | **0** | 0.779 |

Neither rule rescues a ticket. Every touched ticket had misses elsewhere. The open-share rule gives up 22% of the posted
multiple on 45 tickets for nothing. In combo-efficiency terms, **both are negative.**

### 5.3 Quote width (W1) [M]

Placed legs, 80c+, by last pre-tip spread:

| Spread | n | hit | ask | mid | hit − mid (pp) |
|---|---|---|---|---|---|
| < 3c | 391 | 91.3% | 88.7% | 88.0% | +3.3 |
| 3–5c | 55 | 90.9% | 89.7% | 88.0% | +2.9 |
| ≥ 5c | 14 | 64.3% | 89.9% | 86.7% | **−22.4** (P = 0.029, one-sided binomial) |

At bet time (receipts, `side_ask − side_bid`), only five unique threes leg-sides were 5c or wider:
- Trey Lyles 3+ and 4+ NO on Dec 16, at 7–8c: both missed.
- Jalen Suggs 4+ NO on Dec 18, at 6c: hit.
- Andrew Nembhard protected 1+ YES on Dec 21, at 5c: hit.
- Suggs 4+ NO on Dec 16, 5c on one copy and 2c on the others: hit.

The other wide pre-tip legs were 1–4c when we bet and widened later. Reading [J]:
- A quote that widens after placement is a warning sign about the leg. Since cash-out stays locked OFF, it can only
  steer later waves.
- At bet time the evidence is two misses on one player-game, which is far too thin.
- The gate's 4c cap already covers the bet-time version wherever `_oos_hard_leg_checks` runs. The placer's 8c default is
  the gap. This repeats [C: CLA-125].

### 5.4 Same-game dependence (C1, distinct players, tight quotes, 80c+) [M]

Residual correlation against the mid, with SE clustered by game (by date for cross-game pairs).

| Pair class | games | pairs | rho | both missed / expected |
|---|---|---|---|---|
| NO ceiling × NO ceiling, same game | 109 | 5,105 | −0.025 ± 0.010 | 87 / 102.9 |
| NO × NO, different games, same date | 16 dates | 43,040 | +0.002 ± 0.004 | 907 / 867.1 |
| YES floor × YES floor, same game | 109 | 1,375 | +0.005 ± 0.020 | 23 / 28.3 |
| NO ceiling × YES floor, same game | 109 | 5,374 | +0.008 ± 0.012 | 105 / 109.6 |

Same-game threes ceilings are not positively dependent. If anything, they hedge each other slightly: a shooter who surges
takes attempts from teammates. So the Dec 22 (3 of 10) and Dec 26 (two games with 3 misses each) clusters are the
roughly 6%-likely nights that happen. **A per-game cap on threes legs is not supported as a hit-rate rule.** CLA-326's
proposed per-player exposure cap is a variance policy and stays one [C: CLA-326].

---

## 6. Walk-forward, calibration and Brier: summary

| Panel | n | Reference | Hit | Reference mean | Brier (reference) | Brier (alternative) |
|---|---|---|---|---|---|---|
| Placed unique legs, all | 662 | ask | 89.3% | 88.1% | 0.0926 | — |
| Universe YES 80c+, placed | 187 | mid | 90.4% | 86.9% | 0.0863 | `cp` 0.0861 |
| Universe NO 80c+, passed | 1,325 | mid | 87.6% | 88.1% | 0.1039 | `cp` 0.1041 |
| U2 NO 85c+, walk-forward | 1,155 | mid | 91.1% | 90.3% | 0.07930 | shifted 0.07932 |
| Dabble threes, all | 182 | rated `pf` | 59.3% | 63.8% | 0.2436 | — |
| Dabble threes, walk-forward cells | 124 | rated `pf` | 63.7% | 64.2% | — | — |
| Dec 26 forward, YES threes | 35 | ask | 77.1% | 88.1% | — | — |

Production `cp` and the mid are within 0.0003 Brier of each other everywhere. Nothing built on openness improves either.

---

## 7. Exact feature definitions (as used here)

| Field | Definition | Source |
|---|---|---|
| `wosh` | `(S3 + 10·L.s3/L.t3) / (T3 + 10)`: set-jumper share of the player's prior 3PA, shrunk to the league share | [C: CLA-231 §4.2] |
| `wo36` | `36·(S3 + 100·L.s3/L.min) / (MIN + 100)`: set-jumper 3PA per 36, shrunk | [C: CLA-231] |
| `t36` | the same with all 3PA | [C: CLA-231] |
| `push` | pull-up share of prior 3PA, shrunk like `wosh` | [C: CLA-231] |
| `fg3` | `(M3 + 30·L.m3/L.t3) / (A3 + 30)` | [C: CLA-231] |
| `das`, `dat` | opponent set-jumper 3PA allowed and all 3PA allowed, relative to league, shrunk with 5 pseudo-games | [C: CLA-231] |
| `pm` | mean minutes over the player's last five games on disk | [C: CLA-231] |
| `xa` | `pm · t36 / 36`: expected attempts tonight | [M] new here |
| `vol_ratio` | `ytpa / xa` (post-game only; never a pre-bet input) | [M] new here |
| `surge` | `ytpa ≥ 1.5·xa` (U3) or `ytpa > 1.33·xa` (decomposition mode) | [M] new here |
| `miss_mode` | first match of: `minutes` (`ymin < pm − 8`), `attempts` (`ytpa < 0.67·xa`), `attempts_up` (`ytpa > 1.33·xa`), `normal_volume` | [M] new here |
| `q_width_bet` | `side_ask − side_bid` on the receipt at placement | receipts |
| `q_width_pretip` | `ask − bid` on the last pre-tip forward-tracker quote | `legs141.jsonl` |
| `wosh_hi` | `wosh` above the expanding 66.7th percentile of same-side universe legs on earlier dates (at least 60 legs) | [M] |
| `block_p_clean` | product of the asks of a ticket's threes legs | [M] |

---

## 8. Fixes that would have raised ticket hit rates (proposals for Blaine; none promoted)

Ranked by how much ticket hit rate they could plausibly have changed on the Dec 1–26 record.

| # | Fix | Evidence | Expected effect | Type |
|---|---|---|---|---|
| X1 | **No all-threes-NO mega blocks.** Refuse a ticket whose threes block has `block_p_clean < 0.05` (a 25+ leg threes block at about 89c) unless Blaine asked for that exact structure. | Dec 16 `D16_NO3PT500/1000`: 0.22% and 0.10% clean; 6 misses each, as priced (§3.2) | Removes tickets that were about 99.8% certain to lose. Hit rate per ticket placed rises; expected value is unchanged at fair prices. | construction policy (Blaine) |
| X2 | **Align the placer's width default with the gate's 4c** (`fast_parlay_placer.py:1065` `--max-spread 0.08` against `preplacement_gate.py:107` `OOS_MAX_SPREAD = 0.04`). | §5.3; [C: CLA-125] | Would have refused the two Lyles legs (both missed); 0 tickets rescued on the record | production change; needs Blaine's yes |
| X3 | **Late-wave width re-check.** Before each later wave, re-quote legs already used by earlier waves. If a leg has widened to 5c or more, do not reuse it in the new wave. | §5.3: 14 placed legs that widened went 9 of 14 against an 86.7% mid | Small; affects copies only. Cash-out stays OFF; nothing about held tickets changes. | wave-builder rule (shadow first) |
| X4 | **Fill protected-leg outcomes in the post-mortem** (`thr`, `actual`, `minutes` from the underlying `KXNBA3PT` market), and reconcile `actual` with the ESPN box. | 201 of 231 protected rows empty; 8 of 594 `actual` disagreements (§1.7) | No direct hit-rate effect; makes protected misses auditable | audit fix in `research/loss_autopsy` (owner's decision) |
| X5 | **Record passed losers beside passed winners** in `counterfactuals_*.jsonl`. Same schema, `type: "passed_loser"`. | §5.1: the passed pool is at its mid | Stops one-sided "we passed winners" readings | audit fix |
| X6 | **Keep NBA-04 at zero weight.** No veto or boost from `wosh`/`wo36`. | §4.2–4.4, §5.2: 0 rescued, multiplier factor 0.78 | Avoids a negative-efficiency rule | standing |

By priority area:
- **Protected star floors:** at price (99 legs −0.2 ± 1.1; Dec 21 8 against 8.6; Dec 26 17 of 21 against 19.2). No
  protected-specific fix. `*PROT` stays mandatory on every YES player prop and Protected Picks stays on every ticket.
- **Right-tail breakouts:** NO-ceiling misses are surges (17 of 24), but openness does not predict surges (§4.4). Threes
  NO 80c+ on the plain series is already refused by BP-59. For `KXNBA3PTPROT` NO legs, which pass BP-59, the evidence here
  gives no reason either way.
- **Independent tail-total / spread boosters:** not in scope for a player-threes metric. The game-level twin was null
  ([C: CLA-141], r ≈ −0.1 against total residual).
- **Dabble 16-leg accuracy:** threes are the weakest Dabble class measured (Brier 0.2436). Forward test D-F1 targets
  Unders at 2.5+ on high-volume shooters. The action is always a swap, keeping 16 legs.
- **Combo multiplier efficiency:** every openness veto costs posted multiple without rescuing a ticket (§5.2). X1 is the
  efficiency fix, because a 0.1%-clean ticket is a stake with no realistic path to a payout.
- **Pre-bet / post-mortem auditing:** X2–X5.
- **Exposure caps:** if Blaine adopts them, a capped safer rung means switching player, never moving to a tighter rung on
  the same player.

---

## 9. Implementation spec

### 9.1 Pseudocode / prototype Python (not executed: this runner refuses Python; the jq passes in appendix A are what ran)

```python
# cla420_threes_postmortem.py — shadow tagger for settled tickets and pre-bet tickets. Research only.
from dataclasses import dataclass
from math import prod

WIDTH_BET_MAX = 0.04          # X2, matches preplacement_gate.OOS_MAX_SPREAD
WIDTH_REQUOTE_FLAG = 0.05     # X3
BLOCK_P_CLEAN_MIN = 0.05      # X1
SURGE = 1.5                   # post-game only
MINUTES_DROP = 8.0

@dataclass
class Leg:
    ticker: str; side: str; ask: float; bid: float | None; result: str | None
    pm: float | None = None; t36: float | None = None; wosh: float | None = None
    ytpa: int | None = None; y3: int | None = None; ymin: float | None = None
    bid_pretip: float | None = None; ask_pretip: float | None = None

def is_threes(leg): return leg.ticker.startswith("KXNBA3PT")

def miss_mode(leg):                       # post-mortem only, never pre-bet
    if None in (leg.pm, leg.t36, leg.ytpa, leg.ymin): return "unjoined"
    xa = leg.pm * leg.t36 / 36.0
    if leg.ymin < leg.pm - MINUTES_DROP: return "minutes"
    if leg.ytpa < 0.67 * xa: return "attempts"
    if leg.ytpa > 1.33 * xa: return "attempts_up"
    return "normal_volume"

def prebet_flags(ticket_legs):
    t3 = [l for l in ticket_legs if is_threes(l)]
    flags = []
    p_clean = prod(l.ask for l in t3) if t3 else 1.0
    if t3 and p_clean < BLOCK_P_CLEAN_MIN: flags.append("THREES_BLOCK_P_CLEAN_LOW")       # X1
    for l in t3:
        if l.bid is not None and l.ask - l.bid > WIDTH_BET_MAX + 1e-9:
            flags.append(f"WIDE_AT_BET:{l.ticker}:{l.side}")                                  # X2
        if l.side == "yes" and "3PTPROT" not in l.ticker:
            flags.append(f"YES_NOT_PROT:{l.ticker}")                                         # standing order
    return {"block_p_clean": p_clean, "flags": flags, "action": "NONE"}                     # shadow only

def requote_flags(prior_wave_legs):                                                          # X3
    return [l.ticker for l in prior_wave_legs
            if l.bid_pretip is not None and l.ask_pretip - l.bid_pretip >= WIDTH_REQUOTE_FLAG]

def ticket_postmortem(ticket_legs):
    misses = [l for l in ticket_legs if l.result == "miss"]
    m3 = [l for l in misses if is_threes(l)]
    return {"n_miss": len(misses), "n_miss_threes": len(m3),
            "threes_sole_killer": bool(m3) and len(m3) == len(misses),
            "miss_modes": [miss_mode(l) for l in m3],
            "block_clean_expected": prod(l.ask for l in ticket_legs if is_threes(l))}
```

Selftest cases to write wherever Python runs:
1. A 56-leg NO block at 0.896 average gives `block_p_clean` ≈ 0.002 and the X1 flag.
2. A leg at 0.94/0.87 gives `WIDE_AT_BET`.
3. Six misses, all threes, give `threes_sole_killer = True`.
4. `ymin = 3, pm = 25` gives `minutes`.
5. `ytpa = 12, xa = 5` gives `attempts_up`.

### 9.2 Shadow-output schema `cla420.nba04.postmortem.v1` (one JSON object per row)

| Key | Type | Notes |
|---|---|---|
| `schema` | string | `"cla420.nba04.postmortem.v1"` |
| `row_type` | string | `"leg"`, `"ticket"` or `"slate"` |
| `slate_date`, `captured_at` | string | Pacific ISO; `captured_at` before tip for pre-bet rows |
| `ticket_tag`, `ticket_id` | string | receipt tag, combo ticker |
| `ticker`, `side`, `series`, `rung` | string, string, string, int | leg rows |
| `ask_bet`, `bid_bet`, `width_bet` | float | from the receipt |
| `ask_pretip`, `bid_pretip`, `width_pretip` | float or null | last pre-tip quote; post-bet information, audit only |
| `pm`, `t36`, `wosh`, `wo36`, `xa` | float or null | as-of features; `null` if the player's box history is stale |
| `result`, `ytpa`, `y3`, `ymin`, `vol_ratio`, `miss_mode` | post-game | filled only after settlement |
| `block_p_clean`, `n3`, `n_miss`, `n_miss_threes`, `threes_sole_killer` | ticket rows | |
| `flags` | list of strings | `THREES_BLOCK_P_CLEAN_LOW`, `WIDE_AT_BET`, `WIDENED_PRETIP`, `YES_NOT_PROT`, `PROT_OUTCOME_MISSING`, `ACTUAL_BOX_MISMATCH` |
| `promoted`, `action`, `p_shift`, `stake_delta_usd` | bool, string, float, float | always `false`, `"NONE"`, `0`, `0` |

Shadow file: `research/claude_architect/reports/CLA-420_scripts/shadow_cla420_<date>.jsonl` (not created by this run;
the first run belongs to the forward window).

---

## 10. Multiple-testing ledger and promotion criteria

### 10.1 Looks counted in this brief

| Block | Looks |
|---|---|
| P1 placed cells (descriptive) | 13 |
| U1 tercile screen (7 features × 2 sides × universe / placed contrast) | 28 |
| U2 NO `wosh` walk-forward | 1 |
| U3 surge by tercile | 1 |
| U4 placed against passed | 2 |
| W1 width (pre-tip, bet-time) | 2 |
| C1 pair correlation | 4 |
| T1 ticket rescue | 2 |
| D1 Dabble cells | 10 |
| F26 Dec 26 volume flag (second look at CLA-231 F1 on Dec 26, after CLA-326's preview) | 1 |
| **Total** | **64** |

At 64 looks, a two-sided family-wise 5% threshold is about |z| ≥ 3.4. Nothing in this brief reaches it on the universe.
The pre-tip width cell (P = 0.029) replicates CLA-125's earlier finding and is not counted as a new discovery. These 64
looks add to the NBA-04 lineage: CLA-141, CLA-231 and CLA-326 carry their own counts.

### 10.2 Forward tests (pre-registered here; games from 2026-12-28 onward; zero weight until read)

| Id | Hypothesis | Arm / control | Read-out | Promotion bar |
|---|---|---|---|---|
| F3 | Among *placed* threes NO ceilings at 85c+, high-`wosh` legs underperform the rest | flagged vs rest, hit − mid | after 150 flagged placed legs or 21 slates | forward t ≥ 3.0 on the difference, plus a Brier gain over the mid on the same legs |
| D-F1 | Dabble threes Unders at line 2.5+ on top-third `t36` shooters are overrated | cell vs other threes Unders, hit − rated | after 60 cell legs | t ≥ 3.0; the action is only a swap inside 16 legs |
| W-F1 | Legs that widen to 5c+ between placement and tip underperform the mid | widened vs not, hit − mid | after 60 widened legs | t ≥ 3.0, then a paper test on single contracts |
| X1-check | Threes blocks with `block_p_clean < 0.05` come clean at their ask product | count vs expected | rolling | none: X1 is a construction policy, not an accuracy claim |

Rules for every test:
- Paper-test on single contracts first.
- Keep one untouched holdout: odd-numbered slates of January 2027, not read until the read-out.
- Count every version tried in the multiple-testing ledger.
- Blaine sees the result and says yes before anything touches a live ticket, a Dabble slip or model code.

---

## 11. Limitations

- **No defender-distance data.** The catalog metric is untested as defined. Every openness statement here is about the
  ESPN set-jumper twin.
- **Box coverage hole.** Dec 22–23 and most of Dec 25 placed legs have no box join (no summary files on disk), so the
  decomposition covers 49 of 71 unique misses.
- **Small samples.** 14 dates of placed legs and 4 protected dates, so clustered SEs on sub-cells are optimistic. I quote
  binomial errors where it matters.
- **Last pre-tip quotes postdate most placements.** The width result is an audit signal, not a pre-bet rule, until W-F1
  reads out.
- `legs_all.jsonl` ends Dec 25. Dec 26 comes from a 35-leg extract with as-of features; Dec 27+ is sealed.
- **Name-code joins.** 50 ticket-legs dropped on collisions (for example, Jalen Smith and Jabari Smith Jr. both code to
  `JSMITH`) and a few diacritic names may be missed. The outcome check (0 disagreements on 736) bounds the damage.
- Production line numbers refer to `preplacement_gate.py` and `fast_parlay_placer.py` as read at 2026-12-27 about
  21:55 PT. Other agents edit these files.

---

## 12. Files

- Report: this file.
- `research/claude_architect/reports/CLA-420_scripts/README.md`: field guide, join keys, extract programs, check values.
- Extracts: `pl_legs.jsonl`, `pl_joined.jsonl`, `univ.jsonl`, `u1_tercile_screen.jsonl`, `u2_no_wosh_wf.json`,
  `t1_ticket_rescue.json`.

---

## Appendix A. Analysis programs (one line each, as run; `R = research/claude_architect/reports/CLA-420_scripts`)

**P1 placed cells**
```
jq -s -c '[.[] | select(.r != "void" and .a != null)] as $R | ($R | group_by(.m + .s) | map(.[0] + {copies: length, a: ((map(.a) | add) / length)})) as $U | def cl: length as $n | if $n == 0 then {n: 0} else ((map((if .r == "hit" then 1 else 0 end) - .a) | add) / $n) as $m | (map(.d) | unique | length) as $G | (group_by(.d) | map((map((if .r == "hit" then 1 else 0 end) - .a) | add) - $m * length) | map(. * .) | add) as $ss | {n: $n, dates: $G, hit: ((map(select(.r == "hit")) | length) / $n), ask: ((map(.a) | add) / $n), d: $m, se: (if $G > 1 then (($ss * $G / ($G - 1)) | sqrt) / $n else null end), brier_ask: ((map(((if .r == "hit" then 1 else 0 end) - .a) | . * .) | add) / $n)} end; {all: ($U | cl), yes_prot: ($U | map(select(.s == "yes" and .prot)) | cl), ...}' R/pl_legs.jsonl
```
(The remaining cells use the same `cl` with the `select` shown in the §3.1 row label.)

**P2 ticket attribution**
```
jq -s -c '[.[] | select(.r != "void")] as $R | ($R | group_by(.tk) | map({tk: .[0].tk, d: .[0].d, nm: .[0].nm, nl: .[0].nl, n3: length, m3: (map(select(.r == "miss")) | length), m3y: (map(select(.r == "miss" and .s == "yes")) | length), m3n: (map(select(.r == "miss" and .s == "no")) | length)})) as $T | {tickets_with_threes: ($T | length), clean_all: ($T | map(select(.nm == 0)) | length), threes_block_clean: ($T | map(select(.m3 == 0)) | length), sole_killer_threes: ($T | map(select(.m3 > 0 and .nm == .m3)) | length)}' R/pl_legs.jsonl
```

**P3 decomposition**
```
jq -s -c '[.[] | select(.j and .r != "void" and .a != null)] | group_by(.m + .s) | map(.[0] + {copies: length}) | map(. + {xa: (.pm * .t36 / 36), y: (if .r == "hit" then 1 else 0 end)}) | map(. + {mode: (if .ymin < .pm - 8 then "minutes" elif .ytpa < .xa * 0.67 then "attempts" elif .ytpa > .xa * 1.33 then "attempts_up" else "normal_volume" end)}) as $U | def summ: {n: length, hit: ((map(.y) | add) / length), ask: ((map(.a) | add) / length), modes: (group_by(.mode) | map({m: .[0].mode, n: length})), mean_ytpa_over_xa: ((map(.ytpa / .xa) | add) / length), mean_fg: ((map(select(.ytpa > 0) | .y3 / .ytpa) | add) / (map(select(.ytpa > 0)) | length)), mean_fg3_prior: ((map(.fg3) | add) / length)}; {yes_miss: ($U | map(select(.s == "yes" and .y == 0)) | summ), yes_hit: ($U | map(select(.s == "yes" and .y == 1)) | summ), no_miss: ($U | map(select(.s == "no" and .y == 0)) | summ), no_hit: ($U | map(select(.s == "no" and .y == 1)) | summ)}' R/pl_joined.jsonl
```

**U1 tercile screen**
```
jq -s -c '[.[] | select(.bid != null and .ask >= 0.8 and .ask < 0.99 and (.ask - .bid) < 0.05 and .wosh != null)] as $R | ($R | map(.dt) | unique) as $D | def q(f; p): (map(f) | sort) as $s | $s[(($s | length) * p) | floor]; def cl: length as $n | if $n < 5 then {n: $n} else ((map(.hit - .mid) | add) / $n) as $m | (map(.dt) | unique | length) as $G | (group_by(.dt) | map((map(.hit - .mid) | add) - $m * length) | map(. * .) | add) as $ss | {n: $n, hit: ((map(.hit) | add) / $n | . * 1000 | round / 1000), mid: ((map(.mid) | add) / $n | . * 1000 | round / 1000), d: ($m * 1000 | round / 10), se: (if $G > 1 then (($ss * $G / ($G - 1)) | sqrt) / $n * 1000 | round / 10 else null end)} end; [ $D[] as $d | ["yes", "no"][] as $sd | ($R | map(select(.dt < $d and .side == $sd))) as $pr | select(($pr | length) >= 60) | ["wosh", "wo36", "t36", "push", "fg3", "das", "dat"] as $FS | ($FS | map(. as $f | {key: $f, value: [($pr | q(.[$f]; 1/3)), ($pr | q(.[$f]; 2/3))]}) | from_entries) as $C | $R[] | select(.dt == $d and .side == $sd) | . as $x | . + {terc: ($FS | map(. as $f | {key: $f, value: (if $x[$f] == null then null elif $x[$f] <= $C[$f][0] then "lo" elif $x[$f] > $C[$f][1] then "hi" else "mid" end)}) | from_entries)} ] as $T | ["wosh", "wo36", "t36", "push", "fg3", "das", "dat"][] as $f | ["yes", "no"][] as $sd | ($T | map(select(.side == $sd))) as $S | {f: $f, side: $sd, lo: ($S | map(select(.terc[$f] == "lo")) | cl), mid: ($S | map(select(.terc[$f] == "mid")) | cl), hi: ($S | map(select(.terc[$f] == "hi")) | cl), placed_lo: ($S | map(select(.placed and .terc[$f] == "lo")) | cl), placed_hi: ($S | map(select(.placed and .terc[$f] == "hi")) | cl)} | tostring' R/univ.jsonl > R/u1_tercile_screen.jsonl
```

**U2 NO `wosh` walk-forward** (output `R/u2_no_wosh_wf.json`)
```
jq -s -c '[.[] | select(.side == "no" and .bid != null and (.ask - .bid) < 0.05 and .ask >= 0.85 and .ask < 0.99 and .wosh != null)] as $R | ($R | map(.dt) | unique) as $D | def q(f; p): (map(f) | sort) as $s | $s[(($s | length) * p) | floor]; [$D[] as $d | ($R | map(select(.dt < $d))) as $pr | select(($pr | length) >= 60) | ($pr | q(.wosh; 2/3)) as $c2 | ($pr | q(.wosh; 1/3)) as $c1 | ($pr | map(select(.wosh > $c2))) as $ph | ($pr | map(select(.wosh <= $c2))) as $pn | (if ($ph | length) > 0 then (($ph | map(.hit - .mid) | add) / ($ph | length)) - (($pn | map(.hit - .mid) | add) / ($pn | length)) else 0 end) as $eff | (($ph | length) / (($ph | length) + 200)) as $w | $R[] | select(.dt == $d) | . + {hi: (.wosh > $c2), lo: (.wosh <= $c1), c2: $c2, shift: (if .wosh > $c2 then $eff * $w else 0 end)}] as $T | ... brier_mid: (($T | map((.hit - .mid) | . * .) | add) / ($T | length)), brier_shift: (($T | map((.hit - ([[.mid + .shift, 0.01] | max, 0.99] | min)) | . * .) | add) / ($T | length)) ...' R/univ.jsonl
```
(`...` = the `cl` summaries and the date-clustered linearised difference, as in CLA-326 P3b.)

**U3 surge by tercile**
```
jq -s -c '[.[] | select(.side == "no" and .fj and .ytpa != null and .pm != null and .pm > 0 and .ask >= 0.8)] | map(. + {xa: (.pm * .t36 / 36)}) | map(. + {surge: (.ytpa >= 1.5 * .xa), r: (.ytpa / .xa)}) | (map(.wosh) | sort) as $s | ($s[(length / 3) | floor]) as $c1 | ($s[(2 * length / 3) | floor]) as $c2 | map(. + {tc: (if .wosh <= $c1 then "lo" elif .wosh > $c2 then "hi" else "mid" end)}) | group_by(.tc) | map({tc: .[0].tc, n: length, surge_rate: ((map(select(.surge)) | length) / length), miss: ((map(select(.hit == 0)) | length) / length), mid: ((map(.mid // .ask) | add) / length)})' R/univ.jsonl
```
(This tercile cut is pooled, not expanding; it is a descriptive check of mechanism, not a rule test.)

**U4 placed against passed**: the U1 `cl` with Brier columns, on `side × placed`, tight quotes, ask 80–99c.

**C1 pair correlation**: the CLA-326 `pst` estimator (README there) on `univ.jsonl`, one leg per player-game (lowest ask
for NO, highest for YES), distinct players.

**T1 ticket rescue** (output `R/t1_ticket_rescue.json`): `univ.jsonl` rows give `w = ask − bid` keyed by
`dt|code|thr|side`. They are joined onto `pl_joined.jsonl`, grouped by ticket, and each rule's vetoed set is
counted for misses, rescue (`vetoed misses == ticket misses`) and the product of vetoed asks.

**D1 Dabble**: `dab141.jsonl`, `stat == "threes"`, `pf != null`, expanding `wosh` and `t36` cut-offs from earlier dates
(at least 40 legs), the `cl` summary against `pf`, clustered by date.

**W1 bet-time width**: `cat data/real_bets/dec16_D16_*.json … dec23_D23_*.json | jq -c '.. | objects | select(has("ticker")
and …) | {ticker, side, a: (.side_ask // .ask), b: (.side_bid // .bid)}'`. Only pre-bet fields were read.
