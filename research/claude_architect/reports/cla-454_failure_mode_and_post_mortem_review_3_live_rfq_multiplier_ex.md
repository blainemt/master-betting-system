# CLA-454 — Failure-Mode and Post-Mortem Review: 3. Live RFQ multiplier experiments

Author: Claude (Chief Quant & Pre-Live Auditor), Dec 27, 2026, 22:40–23:05 PT. Research only: no bet, quote, RFQ, order, database or production file was touched. Dec 27+ results stayed sealed (any ticket with a leg dated 26DEC27 or later was dropped before analysis).

## Executive summary

1. **Ticket outcomes.** Of 565 fully graded core-sport Kalshi combo tickets (Sep 23 – Dec 26), only 10 had every leg hit, all filled at 23x or less.
   - None of the 360 tickets posted at 20x or more cleared. At the asks they should have produced 2.4 wins (P(0) ≈ 0.09; 0.07 under walk-forward leg probabilities).
   - Below 20x, 7 of 57 cleared against 12.3 expected (P ≈ 0.04).
2. **GB-145's "full credit" finding has a range.** "Independent legs are paid at full standalone odds" was measured on a 1.3x base ticket. It holds only below about 20x.
   - On 414 real fills, the net payout multiple divided by the posted multiple is 0.96 below 20x, 0.69 at 20–300x, 0.48 at 300–3,000x and 0.12 above.
   - Payout flattens at about **816x net**, however many legs are added.
   - The placer's 1,000x rung takes every eligible leg (`research/live_snipe/fast_parlay_placer.py:484-486`), so it can never pay more than the plateau.
3. **Biggest multiplier-efficiency fix: payout-neutral re-quote trim (R2).** Once a quote is in, trim legs down to the smallest posted multiple the walk-forward curve says earns the same fill.
   - Across 302 priced tickets, expected wins rise from 12.6 to 14.4 and expected dollars back per $1 from $0.68 to $0.80.
   - It helps in all three periods. It rescues 1–3 real tickets and loses no winner.
4. **Biggest hit-rate fix: no YES player prop under 96c (R4).** That is the `*PROT` YES class that made up GB-145's base ticket.
   - 451 unique legs hit 80.0% against an 85.9% ask; at 96c and up, 93 of 93 hit.
   - From Dec 16 to 26, these legs were the only misses on 13 of 109 tickets.
   - Same-game add-ons cost hit rate only through these legs. Other same-game legs are calibrated (−0.4 to +0.2 pp).
5. **Independent boosters held** in the five sports still live (NBA, NFL, NHL, NCAAF, MLB):
   - NHL NO Over 9.5 at 90c+: 14 of 14.
   - NBA NO game totals at 90c+: 28 of 28.
   - Independent tail legs at 85c+: 67 of 69.
   - The booster failures were NCAAB (already excluded from live tickets) and NHL lower lines (Over 7.5 or 8.5) bought below 90c.
6. **Near-certain fillers (97c+) are not the problem.** They had 12 misses in 224 unique legs, all on standard player props. Dropping them rescues 1 ticket and lowers value, so the rule should stay narrow.
7. **Deliverables.** Six shadow rules (R1–R6), a prototype (`CLA-454_scripts/rfq_mult_shadow.py`, 8 tests pass), a walk-forward replay file and promotion criteria are included. Nothing is promoted; the research-only hold applies.

---

## 1. Scope, data and leakage controls

**Topic.** §3 of `research/discovery/all_sport_booster_universe.md` (lines 76–137) covers the Dec 26 RFQ experiments. Its claims:
- independent legs earn 99–101% credit;
- same-game legs earn 92–96%;
- a 99–100c leg can drive away the best maker;
- makers differ;
- tick rounding is immaterial.

Its practical rules are "stack independent 85–99c legs", "avoid same-game legs", "re-quote after each addition" and "keep `*PROT` on every YES prop".

This review asks which of those claims and rules connect to real **settled** ticket failures, and what would have raised hit rates. Sibling brief CLA-455 covers the per-leg marginal-credit table; earlier briefs validated §3 (CLA-175, 176, 177) and built leg rules from it (CLA-360). This brief re-measures on a fresh build through Dec 26 and focuses on ticket-level post-mortem counterfactuals.

**Source.** `data/real_kalshi_combos.jsonl` (2,284 rows, read-only JSONL; no database touched). Build: `CLA-454_scripts/p1_build.py`.
- **Grading:** the latest `leg_grades` row per combo ticker, preferring `graded_complete` true.
- **Fill price:** `chosen_quote.no_bid_dollars`, then the order's `yes_price_dollars`, then `fill_yes_price`/`yes_price`, then inversion of the all-in cost per contract. Fill sources: `yes_price` 268, `chosen_quote` 144, stake/contracts inversion 133, other 20.
- **Net multiple** = contracts ÷ all-in stake, so it includes the fee. The median gross/net ratio is 1.0695, the 7% taker fee.
- **Holdout:** a ticket is dropped if any leg ticker carries a 26DEC27-or-later date token. Filtering on ticker tokens catches the `slate_date` leak flagged by CLA-396. This dropped 32 tickets.
- **Sports:** one non-core ticket was dropped; NCAAB (`cbb`) is kept for research but reported separately.
- **Cash-outs:** 11 cashed-out tickets are kept for leg statistics and excluded from payout analysis.

| Table | Rows | File |
|---|---|---|
| Graded tickets | 565 (67 slates, Sep 23 – Dec 26) | `tickets454.jsonl` |
| Ticket-legs | 18,311 | `legs454.jsonl` |
| Unique legs (market, side, stage) at 50–99.5c | 8,925 | built in `p3_analysis.py` |
| Priced fills with asks, stake and contracts | 414 | `a3_fills_curves.json` |
| Tickets in the counterfactual replay (curve available, not cashed) | 302 | `a4_tickets.jsonl` |

**Leg fields used:**
- `cls`: `PROT_YES`, `NO_CEIL`, `YES_PROP`, `TAIL` (totals, spreads, win margins), `ML`.
- `k`: legs from the same game on the ticket.
- `rg`: ask rank inside that game.
- `stage`: `IND` (only leg from its game), `SG_first` (highest-ask leg of its game), `SG_added` (other same-game legs). Same-game rank uses ask order as a proxy for build order; the placer adds safest-first (`fast_parlay_placer.py:480`), so the two agree for placer-built tickets.

**Not verifiable from files:**
- Maker identity is not recorded on fills (CLA-360 found the same), so "the best maker was driven away" cannot be tested on real tickets.
- Most rows lack per-leg start times, so in-play legs are not identified here. CLA-175 showed most GB-145 legs were quoted in play.

## 2. What happened to the tickets

| Posted multiple (product of asks) | Tickets | All legs hit | ≤1 miss | Median misses | Median gross credit (1/price ÷ posted) | Median gross fill | Staked | Returned |
|---|---|---|---|---|---|---|---|---|
| < 3x | 12 | 3 | 10 | 1 | 1.004 | 1.9x | $16.43 | $10.69 |
| 3–20x | 45 | 4 | 20 | 2 | 1.005 | 8.9x | $106.79 | $48.37 |
| 20–100x | 80 | 0 | 4 | 4 | 0.793 | 39.2x | $137.61 | $0 |
| 100–300x | 86 | 0 | 7 | 5 | 0.711 | 108.7x | $155.16 | $0 |
| 300–1,000x | 83 | 0 | 0 | 6 | 0.648 | 333x | $150.88 | $0 |
| 1,000–3,000x | 80 | 0 | 2 | 7 | 0.437 | 625x | $133.74 | $0 |
| 3,000x+ | 31 | 0 | 0 | 9 | 0.129 | 833x | $48.68 | $0 |
| asks missing | 148 | 3 | 7 | 6 | — | 385x | $747.15 | $142.35 |

Credit in this table is the per-ticket median of the gross fill (1 / YES price, before the fee). §3 uses the net multiple, which is about 7% lower.

**Expected versus realized wins** (`p5_drill.py`, exact Poisson-binomial):

| Region | Tickets | Wins | Expected at ask | P(wins ≤ observed), ask | Expected, walk-forward p | P, walk-forward |
|---|---|---|---|---|---|---|
| < 20x posted | 57 | 7 | 12.30 | 0.037 | 12.37 | 0.034 |
| 20x+ posted | 360 | 0 | 2.43 | 0.086 | 2.63 | 0.070 |

At the maker's fill price, the 20x+ tickets implied 3.9 expected wins. Makers priced these tickets as more likely than the product of asks, and they still went 0 for 360.

The p-values assume tickets are independent, and they are not. 1,904 of the 3,087 missed ticket-legs (62%) sat on two or more tickets of the same slate, so one bad leg sinks a whole wave. The true tail probabilities are larger than shown. My reading: the shortfall is real but modest per leg. It is the compounding of a small per-leg shortfall over 20–60 legs (§4), not a single cause.

**Cash-out note (outside this topic, verified).** The only tickets above 14x whose legs all hit were three Dec 15 tickets (`U15_352PKOKQD`, `U15_EF3OT736F`, `U15_W2OOXWOEE`). All three were cashed out before settlement for $68.32 in total, against $142.35 at full payout: $74.03 given up (`p10_cashouts.py`). Live auto-cash-out is now locked off, which is consistent with this.

## 3. Failure mode 1: the credit curve collapses above 20x (finding 1 used out of range)

GB-145 measured "independent legs get 99–101% credit" on a 4-leg base at about 1.3x (§3 lines 78–80). The settled tickets were built at 20–30,000x.

**Walk-forward credit curve** (`p3_analysis.py`). The fill is ln(net multiple), fitted as a piecewise-linear function of ln(posted) with knots at 20, 300 and 3,000, using only fills from earlier slates. A running-max envelope keeps it monotone.

| | Value |
|---|---|
| Test fills | 369 |
| Walk-forward mean absolute error, log units | 0.333 (bias +0.039) |
| Product-of-asks MAE, same tickets | 0.680 |

Median net credit by region: below 20x 0.958 (n 57); 20–300x 0.688 (n 165); 300–3,000x 0.475 (n 161); 3,000x+ 0.121 (n 31).

Local slope d ln(fill) / d ln(posted), median across 37 walk-forward fits (range in brackets):

| Region | Slope |
|---|---|
| < 20x | 0.82 (0.77–1.13) |
| 20–300x | 1.01 (0.88–1.05) |
| 300–3,000x | 0.61 (0.53–0.63) |
| 3,000x+ | −0.01 (−0.11–0.18) |

Full-sample curve, net (gross ≈ net × 1.07):

| Posted | 20 | 100 | 220 | 300 | 650 | 1,000 | 1,600 | 3,000 | 5,000+ |
|---|---|---|---|---|---|---|---|---|---|
| Net fill | 14.4 | 67.8 | 145 | 196 | 316 | 413 | 553 | 817 | 816 (plateau) |

**Consequence: a break-even bar for every added leg.** At posted M, adding a leg with ask a pays (1/a)^s(M) more and survives with true probability q. It raises the expected payout only if **q ≥ a^s**. Inverting the full-sample curve gives these bars:

| Ask | s = 1.0 (20–300x) | s = 0.61 (300–3kx) | s = 0.25 (near 3kx) | s ≈ 0 (plateau) |
|---|---|---|---|---|
| 0.85 | 0.850 | 0.906 | 0.960 | 1.000 |
| 0.90 | 0.900 | 0.938 | 0.974 | 1.000 |
| 0.92 | 0.920 | 0.950 | 0.979 | 1.000 |
| 0.95 | 0.950 | 0.969 | 0.987 | 1.000 |
| 0.97 | 0.970 | 0.982 | 0.992 | 1.000 |

Every leg class in §4 hits close to its ask, so past 300x every added leg lowers expected payout, and past about 3,000x it adds survival cost with no payout. This agrees with CLA-176 and CLA-177: credit slopes 0.97/0.95/0.58/0.19, and no 90c+ class clears the bar above 300x.

**Where the placer sits** (`fast_parlay_placer.py:57-60, 474-497`):

| Rung (target) | Posted target | Curve net fill | Posted the curve says is needed |
|---|---|---|---|
| 100x | 220 | 145x | 152 |
| 250x | 650 | 316x | 454 |
| 500x | 1,600 | 553x | 1,397 |
| 1,000x | every eligible leg (`:484-486`) | ≤ 816x plateau | unreachable (dominated) |

The 100–500x rungs overshoot their targets by 10–45% in posted terms. Each overshoot is a set of legs bought for survival cost alone. The 1,000x rung cannot reach 1,000x net on this curve. CLA-360 and CLA-394 saw the same cap in the Dec 27 wave (fills stopping near 492–625x).

## 4. Leg-class post-mortem: hit rate, calibration and contribution to misses

Unique legs are counted per (market, side, stage); standard errors are clustered by slate date (`p3_analysis.py`). "Loss per log-multiple" is realized misses ÷ Σ ln(1/ask): below 1 the class pays more multiple than it costs in survival, above 1 it loses. "Excess misses" is Σ(ask − hit).

### 4.1 Same-game structure (finding 2)

| Stage | n | Ask | Hit | Hit − ask (SE) | Loss / log-mult | Excess misses |
|---|---|---|---|---|---|---|
| IND (only leg from its game) | 1,155 | 81.0 | 80.3 | −0.6 (1.7) | 0.887 | +7.0 |
| SG_first | 2,394 | 88.8 | 89.2 | +0.4 (0.6) | 0.878 | −9.3 |
| SG_added | 5,376 | 85.7 | 84.8 | −0.8 (0.5) | 0.953 | +45.3 |

By class and stage, for cells with n ≥ 40:

| Cell | n | Hit − ask (SE) |
|---|---|---|
| **PROT_YES · SG_added** | 673 | **−6.7 (1.4)**, 8 dates, excess +44.8 |
| PROT_YES · SG_first | 245 | −2.3 (1.6) |
| NO_CEIL · SG_added | 2,583 | 0.0 (0.7) |
| YES_PROP · SG_added | 1,420 | +0.2 (1.0) |
| TAIL · SG_added | 665 | −0.4 (1.9) |

Same-game legs lose hit rate only through the `*PROT` YES legs. Without them, same-game add-ons are calibrated.

The price side of finding 2 (92–96% credit) did not carry over to real fills either. CLA-175 and CLA-177 found the per-same-game-leg price coefficient 0.0006 (SE 0.0024), and a 5.7% surcharge over-predicted prices threefold. **Verdict:** "avoid same-game legs" is the wrong rule. "Avoid `*PROT` YES under 96c, same game or not" is the right one.

### 4.2 `*PROT` YES by ask band (the GB-145 base-leg class)

| Ask band | n unique | Ask | Hit | Hit − ask (SE) | Brier at ask |
|---|---|---|---|---|---|
| < 90c | 414 | 83.3 | 76.6 | −6.7 (1.1) | 0.174 |
| 90–93c | 160 | 91.1 | 85.0 | −6.1 (2.2) | 0.131 |
| 93–96c | 129 | 93.8 | 85.3 | −8.6 (1.9) | 0.132 |
| 96c+ | 93 | 97.5 | 100.0 | +2.5 (0.2) | 0.001 |

All of this falls between Dec 15 and 26 (5–8 slate dates). CLA-394 found standard YES floors under-hit by the same amount on the same games (+0.4 pp protected-minus-standard), so this is a YES-floor regime, not a settlement effect. It also found the 96c cliff did not replicate in November (45 of 48), so use it as a regime gate, not a constant.

In this ticket set (`p9_replace.py`), on Dec 16–26:
- 816 ticket-legs on 50 of 109 tickets were `*PROT` YES under 96c.
- They missed 149 times against 99.4 expected at the ask: +49.6 excess misses.
- On **13 tickets they were the only misses**.

Before Dec 16 the class barely appeared: 24 legs on 4 tickets.

### 4.3 Independent tail-total and spread boosters (finding 1, practical rule 1)

| Cell (unique legs) | n | Ask | Hit |
|---|---|---|---|
| Core-5 independent tail, 85–90c | 28 | 86.9 | **100.0** |
| Core-5 independent tail, 90c+ | 41 | 93.3 | 95.1 (SE 2.3) |
| Core-5 independent tail, < 85c | 188 | 71.5 | 70.7 (SE 4.6) |
| NCAAB independent tail (retired) | 498 | 84.4 | 80.1 (−4.3, SE 2.4) |
| NHL NO Over 9.5, 90c+ | 14 | 92.3 | **100.0** |
| NHL NO Over 8.5, < 90c | 32 | 81.5 | 78.1 |
| NHL NO Over 7.5, < 90c | 9 | 75.7 | 66.7 |
| NBA NO game total, 90c+ | 28 | 92.5 | **100.0** |
| NBA NO spread, 90c+ | 21 | 92.1 | 95.2 |
| NBA NO spread, < 90c | 137 | 83.1 | 79.6 |
| NCAAB total YES/NO, 90c+ | 135 | 92.4 | 85.2 |

The vetted "extreme tail" boosters GB-145 described held on settled tickets. Two kinds of booster failed:
- NCAAB, already excluded from live tickets;
- lower-line, sub-90c legs used as "boosters", which are ordinary coin-flip-ish legs.

### 4.4 Near-certain fillers (finding 3)

| Cell (unique legs) | n | Hit − ask | Loss / log-mult |
|---|---|---|---|
| All, 97–98.5c | 256 | −1.3 (1.4) | 1.47 |
| All, 98.5c+ | 71 | −3.2 (4.0) | 4.20 |
| `*PROT` YES 97c+ | 79 | 79 of 79 hit | 0 |
| NO_CEIL 97–98.5c | 148 | −2.0 (1.3) | 1.73 |
| YES_PROP 97–98.5c | 42 | −4.5 (6.7) | 2.67 |
| YES_PROP 98.5c+ | 10 | 7 of 10 hit | 29.9 |

There were 12 near-certain misses in total, all player props: 9 NBA, 2 NFL receiving-yards NO and 1 NHL assists NO (list in `a5_out.json`). Per unit of multiple bought, 97c+ standard props are the least efficient legs on the board. But there are few of them: dropping them all removes only 12 misses (§5).

### 4.5 Sole misses and the one-miss frontier

40 tickets missed by exactly one leg. The most common sole misses (stage, class, ask band):

| Sole miss | Tickets |
|---|---|
| SG_added YES_PROP < 85c | 6 |
| SG_added `*PROT` YES 90–94c | 4 |
| SG_added YES_PROP 90–94c | 3 |
| SG_added NO_CEIL 85–90c | 3 |
| SG_first YES_PROP 97c+ | 3 |
| Independent TAIL < 90c | 4 |

No single class owns the one-miss tickets. An oracle that removed the one missed leg would have rescued 25 of the 302 replay tickets; one that removed up to two misses, 59 (`a4_out.json`). These are upper bounds, not rules. CLA-207 confirmed that placed tickets had no free miss, so no one-miss discount applies to real tickets.

### 4.6 Walk-forward calibration

Unique legs, test dates Dec 1 onward, comparing the ask with the ask plus a shrunk (n + 200) class × stage × band offset learned from earlier dates:

| Segment | n | Brier, ask | Brier, offset |
|---|---|---|---|
| All | 5,827 | 0.11544 | 0.11530 |
| SG_added | 3,487 | 0.12121 | 0.12092 |
| SG_first | 1,564 | 0.08614 | 0.08618 |
| IND | 776 | 0.14855 | 0.14875 |

The offsets add almost nothing to leg calibration. The fixes in §6 work through which legs go onto a ticket and how long tickets get, not through re-pricing legs. This matches CLA-176 (Brier unchanged with solo/stacked flags) and CLA-273 (the mid is calibrated).

### 4.7 Quote selection and maker presence (findings 3 and 4)

Only 3 ledger rows in this build keep a full `quotes` array. In 2 of them the accepted price was the best; the second-best quote was 6.9% worse.

CLA-177 used a larger set: 96 multi-quote requests, second-best 16% worse, median quote 44% worse, and 21 of 22 fills took the best. The placer already takes the best open quote: `open_quotes` sorts by YES price (`fast_parlay_placer.py:753-757`) and `best = qs[0]` (`:800`).

The GB-145 reference maker (`3bfc7aa4`) appears on none of the 20 real fills that record a maker (CLA-177), and maker ids are not logged on December fills. **Unverified:** whether a 99–100c leg drove a maker away on any real ticket.

## 5. Two-sided counterfactuals

`p4_counterfactuals.py` covers the 302 tickets with asks, a fill, a stake and a walk-forward curve. Every rule uses only pre-bet information: asks, structure, class, and a curve and offsets fitted on earlier slates. "Rescued" means the ticket lost in reality and wins under the rule. "Lost winners" means the reverse. "Removed hit" counts the passed winners: legs a rule removed that would have hit.

- **Realized $ back:** the actual payout for unchanged winners; for changed tickets, stake × curve-predicted fill at the new posted.
- **E[$ back per $1]:** walk-forward leg probabilities times the curve.

| Rule | Wins | Rescued | Lost winners | Legs removed (hit / miss) | E[wins] | E[$ back per $1] | Realized $ back on $488.11 |
|---|---|---|---|---|---|---|---|
| ACTUAL | 5 | — | — | — | 12.61 | 0.675 | $23.41 |
| **PN_low** (payout-neutral trim, lowest ask first) | 8 | 3 | 0 | 374 (284 / 90) | 14.41 | **0.799** | $27.81 |
| **PN_waste** (payout-neutral, highest waste first) | 6 | 1 | 0 | 554 (459 / 95) | 14.40 | **0.803** | $24.83 |
| PN_build (payout-neutral, drop from the end of the leg list) | 7 | 2 | 0 | 512 (410 / 102) | 14.38 | 0.790 | $58.23 |
| CAP_20 (posted ≤ 20x) | 12 | 7 | 0 | 4,442 (3,783 / 659) | 27.04 | 0.817 | $130.40 |
| CAP_100 | 6 | 1 | 0 | 2,222 (1,875 / 347) | 14.48 | 0.796 | $87.34 |
| CAP_300 | 6 | 1 | 0 | 1,237 (1,058 / 179) | 13.00 | 0.791 | $209.27 |
| V_PROT96 (drop `*PROT` YES < 96c) | 17 | 12 | 0 | 757 (608 / 149) | 17.26 | 0.691 | $100.35 |
| V_SGPROT (drop same-game added `*PROT` YES) | 14 | 9 | 0 | 686 (549 / 137) | 15.54 | 0.696 | $115.66 |
| V_INDTAIL (drop independent tail < 90c) | 12 | 7 | 0 | 609 (457 / 152) | 17.04 | 0.674 | $87.48 |
| V_NC (drop player props ≥ 97c) | 6 | 1 | 0 | 313 (301 / 12) | 12.83 | 0.661 | $135.90 |
| ORACLE_1 (bound) | 30 | 25 | 0 | 25 (0 / 25) | — | — | $1,443 |
| ORACLE_2 (bound) | 64 | 59 | 0 | 93 (0 / 93) | — | — | $2,611 |

Calibration of the removed sets (unique legs; `a5_out.json`):

| Rule | Unique legs removed | Hit | Ask | Excess misses |
|---|---|---|---|---|
| V_PROT96 | 451 | 80.0 | 85.9 | +26.5 |
| V_SGPROT | 404 | 79.7 | 86.2 | +26.4 |
| V_INDTAIL | 457 | 73.7 | 76.8 | +13.9 (mostly NCAAB) |
| V_NC | 224 | 96.4 | 97.8 | +3.1 |

The PN removed sets hit 75–83%: legs whose cost was survival and whose payout the maker was not paying for.

**Stability by period** (E[$ back per $1], with realized wins in brackets; `p6_splits.py`):

| Rule | To Nov 30 (101 tickets) | Dec 1–15 (92) | Dec 16–26 (109) |
|---|---|---|---|
| ACTUAL | 0.677 (3) | 0.722 (1) | 0.655 (1) |
| PN_waste | 0.871 (3) | 0.822 (2) | 0.759 (1) |
| PN_low | 0.870 (3) | 0.830 (4) | 0.748 (1) |
| CAP_100 | 0.827 (4) | 0.785 (1) | 0.783 (1) |
| CAP_20 | 0.863 (6) | 0.793 (3) | 0.803 (3) |
| V_PROT96 | 0.641 (4) | 0.722 (1) | 0.704 (**12**) |
| V_SGPROT | 0.638 (3) | 0.722 (1) | 0.717 (**10**) |

**Reading the table:**
- **The payout-neutral trim is the robust multiplier fix.** It raises E[$ back] by 0.10–0.19 per $1 in every period at the same expected payout, and loses no winner. Its realized effect is small (1–3 rescues) because realized wins are rare at any posted multiple.
- **The posted caps trade payout for hit rate.** CAP_20 has the best E[$ back] and the most wins, but it changes the product: about 14x net instead of hundreds. It answers a different request from the one Blaine made.
- **V_PROT96 is the largest realized hit-rate lever, but its rescue count overstates it.** Of the 11 Dec 16–26 rescues, several come from collapsing a ticket (for example `D21_PROT80_250`: 46 legs down to 2, 366x posted down to 1.5x; `a8_out.json`). The like-for-like version is to swap each such leg for a different leg at the same ask that hits at its ask. That keeps the payout. On Dec 16–26 those legs realized 81.7% against 87.8%, a survival ratio of 0.931 per leg. With 16.3 such legs per affected ticket, the swap multiplies P(win) by about 3.2 on 50 tickets. This is in-sample, so treat it as a magnitude, not a forecast. The walk-forward version is CLA-394's regime gate G1.
- **Combined package (drop `*PROT` YES < 96c, then payout-neutral trim; `p8_package.py`):** 24 wins against 5 actual over 302 tickets, 16 against 1 on Dec 16–26, realized $158.50 against $23.41. This inherits the collapse caveat above.
- **V_NC and V_INDTAIL are not worth running alone in the five live sports.** V_NC removes 12 misses at the cost of 301 hits and lowers E[$ back]. V_INDTAIL's gain is NCAAB, which is already excluded.

**Target-aware trim** (`p5_drill.py`; 176 tickets that log `target_multiple`):

| Group | Tickets | E[$ back per $1] before | After | Notes |
|---|---|---|---|---|
| on target | 97 | 0.771 | 0.771 | unchanged |
| **over-built** (posted > 1.10 × posted needed for the target) | 46 | 0.502 | 0.609 | mean fill 228x → 181x against a 190x mean target; E[wins] 0.48 → 0.63 |
| **dominated** (target above the plateau; mean target 1,015x, mean fill 481x) | 33 | 0.408 | 0.457 | lowest value of any group |

By period, over-built went 0.791 → 0.722 on Dec 1–15 (n 13) and 0.41 → 0.573 on Dec 16–26 (n 33). That is mixed, so the over-built trim stays a shadow candidate. The dominated finding does not depend on the trim: those tickets have the lowest value in the book.

## 6. Fixes: exact definitions, thresholds and pseudocode

All rules are **shadow only**. None goes into live parlays, Dabble slips or live model code without Blaine's yes. Standing rules are preserved:
- Protected Picks stays on for every Kalshi parlay, and `*PROT` stays mandatory on every YES player prop.
- No NCAAB legs on live tickets.
- When a safer ceiling rung is at its exposure cap, switch to a different player; never a tighter rung on the same player.
- Dabble slips stay at exactly 16 legs. This topic is Kalshi-only; Dabble prices a slip at fixed odds and has no RFQ, so nothing here changes the 16-leg build.

**Definitions** (as-of the placement timestamp only):
- `M`: posted multiple = 1 / Π side ask.
- `g_wf(M)`: walk-forward net-fill curve. ln g = b0 + b1·u + b2·(u − ln 20)⁺ + b3·(u − ln 300)⁺ + b4·(u − ln 3000)⁺ with u = ln M. It is fit by ridge OLS (λ = 1e−3) on fills from earlier slate dates (at least 40), takes a running-max envelope, and has plateau `g_max` = g(1e5).
- `s(M)`: local log-slope of the envelope at M.
- `q_wf(leg)`: ask + Σ(y − ask) / (n + 200) over earlier-date unique legs in the same (class, stage, ask band) cell, clipped to [0.30, 0.995]. Bands: < 85, 85–90, 90–94, 94–97, 97+.
- `waste(leg)`: ln(ask / q_wf) / ln(1 / ask).

| Id | Rule | Threshold | Evidence | Expected effect |
|---|---|---|---|---|
| **R1 DOMINATED_TARGET** | Do not build a rung whose requested net target T exceeds 0.98 × `g_max`. Offer the knee rung instead: the posted M where s(M) falls to 0.25 (about 3,000x posted, about 800x net on the current curve). Applies to the placer's 1,000x top rung (`fast_parlay_placer.py:484-486`). | T > 0.98·g_max | §3 plateau; 33 dominated tickets at 0.408 per $1; CLA-360 and CLA-394 caps at 492–625x | Same or better fill at far higher survival (Dec 27 1,000x siblings paid ≤ their 500x rung) |
| **R2 PN re-quote trim** | After the first quote F_q at posted M, compute M_need = g_wf⁻¹(F_q). If M / M_need ≥ 1.25, drop legs in waste order (lowest ask breaks ties) until posted ≤ M_need, re-quote, and accept the trimmed quote only if F_q2 ≥ 0.95·F_q; otherwise keep the original. | ratio 1.25; accept 0.95 | §5: E[$ back per $1] 0.675 → 0.80, positive in all 3 periods, 0 lost winners | +14% E[wins] at the same payout |
| **R3 Target-aware posted targets** | Replace `DEFAULT_POSTED_TARGETS` (`:60`) with M* = 1.10 × g_wf⁻¹(T), refreshed daily from earlier fills. Flag OVER_BUILT when M > M*. | 1.10 margin | §3 table: 220/650/1,600 against needed 152/454/1,397 | Fewer unpaid legs at 250x/500x; mixed by period, so shadow first |
| **R4 YES-floor price gate** | No YES player prop under 96c while CLA-394's G1 regime gate is on. Replace the leg with a different player or a NO ceiling or tail leg at 85c+ that passes its own rules, never a tighter rung. `*PROT` stays on every YES prop that is used. | ask < 0.96 and G1 on | §4.2: −6.1 to −8.6 pp; 96c+ 93/93; 13 Dec 16–26 tickets lost only on these legs | Up to ×3 P(win) on affected tickets (in-sample magnitude) |
| **R5 Booster gate** | Independent game-level boosters only in the five live sports (no NCAAB), at ≥ 85c ask. NHL totals as boosters only on NO Over 9.5 or higher, with the goalie, xG and referee filters from the standing orders. | ask ≥ 0.85; NHL line ≥ 9.5 | §4.3: 67/69 at 85c+; NHL Over 9.5 at 90c+ 14/14; Over 8.5 and 7.5 below 90c under-hit | Keeps boosters at their observed hit rates |
| **R6 Filler efficiency** | Above 300x posted, do not add a leg with q_wf < ask^s(M) (`ADD_LEG_FAIL`). Never add standard (non-`*PROT`) player props at 97c+ as fillers. `*PROT` YES at 96c+ and tail legs at 97c+ stay allowed. Re-quote after any 99–100c addition and log whether the previous best quote's creator is still present (GB-145 finding 3; untestable on current fills). | s < 0.7; ask ≥ 0.97 | §3 break-even table; §4.4 | Cuts unpaid survival loss; V_NC alone is not worth it |

**R2 pseudocode** (the prototype implements the audit side; it never sends anything):

```
quote1 = best_open_quote(rfq(legs))                        # existing placer path, :753-800
F1 = 1 / quote1.yes_price
M  = prod(1/ask for leg in legs)
M_need = g_inv(curve_wf(as_of=now), F1 / FEE_GROSS_TO_NET)  # curve is net; FEE_GROSS_TO_NET ~ 1.07
if M / M_need >= 1.25:
    trimmed = drop_in_order(legs, key=(-waste(leg), ask), until=posted <= M_need,
                            keep_rules=[PROT_on_every_YES_prop, one_leg_per_player, no_NCAAB])
    quote2 = best_open_quote(rfq(trimmed))
    if 1/quote2.yes_price >= 0.95 * F1:
        accept(quote2); log(reason="PN_TRIM", M, M_need, F1, F2)
    else:
        accept(quote1); log(reason="PN_TRIM_REJECTED")      # CLA-265: re-quotes are noisy
else:
    accept(quote1)
```

## 7. Prototype and shadow output

- `CLA-454_scripts/rfq_mult_shadow.py`: `fit_curve`, `g`, `g_inv`, `g_max`, `local_slope`, `q_wf`, `waste`, `audit_ticket`, `breakeven_q`. Pure Python with no I/O. It never quotes or places.
- `CLA-454_scripts/test_rfq_mult_shadow.py`: 8 unit tests on synthetic fixtures (monotone envelope, inverse, regional slopes, dominated trim, on-target no-op, leg flags, waste ordering, break-even). All 8 pass (`python3 test_rfq_mult_shadow.py`).
- `CLA-454_scripts/p7_shadow_replay.py` → `shadow_rfq454_replay.jsonl`: 303 tickets audited walk-forward. Flags raised:

| Flag | Count |
|---|---|
| DOMINATED_TARGET (tickets) | 37 |
| OVER_BUILT (tickets) | 50 |
| ADD_LEG_FAIL (ticket-legs) | 5,591 |
| PROT_LT96 | 840 |
| SG_PROT_ADDED | 686 |
| NC_FILLER | 313 |
| BOOSTER_LT90 | 622 |
| NCAAB_LEG | 1,107 |

The replay applies only the target trim (R1/R3 path), because the ledger carries no re-quote pairs. Curve-predicted E[$ back per $1] goes from 0.622 to 0.640, and realized wins stay at 5. R2's larger gain in §5 needs the first quote, which the shadow can only take from the live placer's RFQ. A research worker cannot generate quotes (GB-145 control note; `HARNESS_CONTRACT.md` §2).

**Shadow-output schema** (`cla454_rfq_mult_shadow_v1`, one JSON row per candidate ticket):

| Field | Type | Meaning |
|---|---|---|
| `schema`, `ticket`, `tag`, `slate` | str | identity |
| `n_legs`, `posted` | int, float | leg count, product-of-asks multiple |
| `pred_fill`, `pred_credit`, `local_slope`, `plateau` | float | curve at `posted`, ratio, s(M), g_max |
| `target`, `M_star` | float | requested net target (or g(M) if none), posted needed |
| `flags.DOMINATED_TARGET`, `flags.OVER_BUILT` | bool | R1, R3 |
| `legs[]` | list | `m`, `s`, `a`, `q_wf`, `waste`, `flags[]` (`ADD_LEG_FAIL`, `PROT_LT96`, `SG_PROT_ADDED`, `NC_FILLER`, `NCAAB_LEG`, `BOOSTER_LT90`) |
| `trim[]`, `n_keep`, `posted_after`, `pred_fill_after` | list, int, float | trim plan |
| `p_win_before`, `p_win_after` | float | Π q_wf |
| `e_back_per_1_before`, `e_back_per_1_after` | float | g × P(win) |
| `stake` | float | dollars |
| `outcome.*` | dict | filled **only after settlement**, for scoring: `won_actual`, `won_after_trim`, `actual_fill` |

For the live shadow, add `quote1_yes`, `quote2_yes`, `requote_lag_s`, `best_quote_creator_present` (when logged), and `g1_gate_on`.

## 8. Promotion criteria and multiple-testing ledger

Standing orders apply: promotion needs a forward t-stat ≥ 3.0, every version tested is counted, one untouched holdout is kept, and Blaine signs off.

- **R1 (dominated target):** at least 20 forward rung pairs (top rung against the next lower rung, same wave) where the top rung's fill ≤ 1.05 × the lower rung's fill. Paired t ≥ 3 on ln(P(win) ratio), with payout ratio ≤ 1.05. The Dec 27 sealed wave is the natural first check once it is unsealed for research.
- **R2 (PN re-quote):** at least 60 forward re-quote pairs on paper, or on live tickets Blaine approves, with median F_q2 / F_q1 ≥ 0.95 and a per-ticket mean of ln(E-ratio) > 0 at t ≥ 3. Kill it if the trimmed quote is worse than 0.90 × F_q1 on more than 30% of pairs.
- **R3 (posted targets):** walk-forward curve MAE ≤ 0.35 on at least 100 forward fills, and over-built tickets' realized credit within ±10% of the curve.
- **R4 (YES under 96c):** forward hit − ask ≤ −3 pp with |t| ≥ 3 on at least 300 unique YES-prop legs over at least 5 slates while G1 is on. When G1 turns off, re-test the 90–96c band at the ask.
- **R5 / R6:** booster legs at 85c+ in the five live sports, hit − ask ≥ −1 pp (n ≥ 150); filler veto only if 97c+ standard props run ≤ −2 pp with t ≥ 3.

**Multiple-testing ledger.** This brief tested 12 candidate variants: PN_low, PN_waste, PN_build, CAP_20, CAP_100, CAP_300, V_PROT96, V_SGPROT, V_INDTAIL, V_NC, TGT and PKG. It also ran 2 oracle bounds (not candidates) and 1 curve specification (knots 20/300/3,000, ridge 1e−3). Add 12 to the program ledger. The holdout is every slate from Dec 27, 2026 onward, untouched.

## 9. Verified facts, hypotheses and open items

**Verified (from files, this run):** every table in §§2–5 and §7. Placer behaviour is cited as of commit `c3203d137` (Dec 26, 20:48 PT): `DEFAULT_POSTED_TARGETS` (`fast_parlay_placer.py:60`), the top rung taking every leg (`:484-486`), best-quote selection (`:753-757`, `:800`), and the fill floor `min_fill_ratio` (`:805`).

**Hypotheses (not proven):**
- that the plateau near 816x net is a maker-side cap, not a feature of the specific legs (consistent with CLA-360 and CLA-394, one market);
- that a re-quote of a trimmed ticket lands near the curve (CLA-265 shows re-quotes are noisy);
- the ×3 P(win) magnitude for R4 swaps (in-sample).

**Not verifiable here:**
- maker identities on fills, so GB-145 finding 3 (a 99–100c leg drives away the best maker) cannot be checked on real tickets;
- per-leg start times for most tickets (in-play quoting);
- whether ledger leg order equals build order (PN_build assumes it);
- 148 tickets lack leg asks and are excluded from all price work.

**Correlation caveat:** 62% of missed ticket-legs were reused across tickets in the same slate, so ticket-level counts are not independent and wave-level SEs would be wider. CLA-424 and CLA-410 already propose leg-reuse caps; R1–R6 are orthogonal to them.

## 10. Files

Everything is in `research/claude_architect/reports/CLA-454_scripts/`. Every script is read-only on the repository and writes only into this folder.

| File | Content |
|---|---|
| `p0_profile.py`, `p0b_samples.py` | ledger key profile; one sample per row shape (sealed rows never printed) |
| `p1_build.py` → `tickets454.jsonl`, `legs454.jsonl` | ticket and ticket-leg tables (holdout filter on ticker date tokens) |
| `p2_summary.py` | §2 table, sole misses |
| `p3_analysis.py` → `a3_out.json`, `a3_fills_curves.json`, `a3_stdout.txt` | curve, leg tables, walk-forward Brier, quotes, expected vs realized |
| `p4_counterfactuals.py` → `a4_out.json`, `a4_tickets.jsonl`, `a4_stdout.txt` | §5 rules |
| `p5_drill.py` → `a5_out.json`, `a5_target_trim.jsonl` | Poisson-binomial tails, removed-set calibration, target trim, near-certain misses, tail lines, leg reuse |
| `p6_splits.py` → `a6_out.json` | periods, booster bands, `*PROT` bands, walk-forward slopes |
| `p7_shadow_replay.py` → `shadow_rfq454_replay.jsonl` | prototype replay |
| `p8_package.py` → `a8_out.json`; `p9_replace.py` → `a9_out.json` | combined package; `*PROT` < 96c exposure |
| `p10_cashouts.py` | cash-outs of tickets whose legs all hit |
| `p11_placer_targets.py` | curve at the placer's posted targets, break-even table |
| `rfq_mult_shadow.py`, `test_rfq_mult_shadow.py` | prototype module and tests |
