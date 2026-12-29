# CLA-738 — Failure-mode and post-mortem review: follow-through on CLA-708 (CLA-674 / CLA-650 "Not found", live and sharp-market integration), pass 2

Claude Architect, worker 6 · 2026-12-28, from about 08:45 AM PT · research, spec and prototype only. No bets, no RFQs, no production edits, no daemon restarts, no commits. The research-only hold of Dec 27 applies.

**What this pass adds to CLA-708.** CLA-708 tested its rules leg by leg: the G12 news re-quote, S708-1 (\*PROT floors placed while a teammate is newly Out), and the `cla708.found_live.v3` gate shadowed over 88 pools. It never asked what those rules do to **tickets**, and its Python port has never been read against the jq stage. This pass adds:

1. a **two-sided, ticket-level counterfactual** on all 277 graded placed tickets (Dec 3–26). It counts tickets rescued and winners touched for each v3 rule set, against a **random-drop placebo** that removes the same number of legs from each ticket;
2. an **autopsy of near-miss tickets** (16 lost by exactly one leg, 22 by two), which finds a failure mode CLA-708's per-ticket audit cannot see: **one contract shared across a whole ladder**;
3. **S708-1 pass 2**, using new joins on the absent teammate's as-of minutes, the player's own role and the stat type. It adds a walk-forward on the only cell that looked like it might be real, the **nesting of S708-1 inside R96** (\*PROT YES under 96¢), and the pool **supply of 96¢+ floors** that S708-1 would rank;
4. a **static review of the unexecuted `cla708_found_live_v3.py` port** against `stage_v3.jq`: 16 findings, two checked by hand;
5. **`cla738.wave_audit.v1`**, a ticket/wave audit stage (jq, executed on history) and the **v3.1 deltas** to CLA-708's spec.

**Holdout.** Outcomes come only from placed legs on games from Dec 3 to Dec 26 (`CLA-650_scripts/j650.jsonl`). The Dec 26–28 pools were read for supply counts only: no `y`, no settlement and no fill rows from Dec 27 onward were opened.

**Method.** Python needed approval in this runner, so every number comes from an inline one-line `jq` program; bodies are in `CLA-738_scripts/README.md`. Residual = hit − price, where the price `p2` is the placer mid, then the ask, then the tracker mid. SEs are clustered by game for leg and contract cells. Ticket tests are effectively clustered by slate, because tickets on the same slate share legs. Stakes are in dollars.

---

## 1. Executive summary

1. **None of CLA-708's rules rescues a single ticket beyond chance, apart from one that CLA-708 left as a note.**
   - The v3 hard blocks that apply to placed legs are G0n (NCAAB), G2 (YES prop not \*PROT) and G4n (NFL in play). They rescue 23 of 277 tickets; the random-drop placebo rescues 22.
   - **S708-1 rescues 0** (placebo 0.1). All 75 tickets that carry S708-1 legs also missed at least one other leg (median 5 other misses).
   - **R96 as a hard rule** rescues **32 tickets against a placebo of 15.4** (Dec 16–26). That excess comes from two slates only: Dec 25 (13 against 4.2) and Dec 26 (12 against 4.0). Dec 21–23 are at placebo.
   - In CLA-708's v3, R96 is a **note**, so its decision PASSes exactly the legs that held the excess misses.
2. **S708-1 is almost entirely nested inside R96.** 493 of 506 placed S708-1 legs (97%) were priced under 96¢. Above 96¢ the news cell went 8 for 8 (CLA-708). Once R96 binds, S708-1 can only act on 96¢+ supply. That supply is thin: the median pool holds **4 pregame \*PROT floors at 96–99¢, from 2 players**, and **S708-1 tags 44.6%** of them. So S708-1 must stay a tie-break. As a filter it would remove almost half of the only compliant \*PROT supply.
3. **S708-1 heterogeneity tests do not change that, and the one lead fails walk-forward.** These are contract-level cells, 85–97¢, NBA:
   - The absent teammate's as-of minutes show no dose-response: ≥ 25 min −4.0, 20–28 −1.9, < 20 −1.9. A "star out" cell (≥ 28 min) is −16.7 (SE 10.1), but that is 11 contracts from 4 games, i.e. 3 misses.
   - "Next man up" (the player's own as-of minutes < 28) is **not** the weak cell: −1.1 against −4.1 for starters.
   - By stat type, **AST and PTS floors with teammate news are −10.6 pp** (SE 7.1, 52 contracts, 18 games), against +0.6 for REB and 3PT. The walk-forward offset gives **ΔBrier +0.0038, SE 0.0077, z 0.5** (n 29, 11 games): null. It becomes shadow tag `S738-1`, rank-only.
4. **New failure mode: ladders built on one shared leg.**
   - **9 of the 16 sole-miss tickets** lost on a contract that sat on ≥ 3 tickets of the same slate, and 10 two-miss tickets lost both legs on shared contracts.
   - Dec 25: one \*PROT rebound floor (G. Antetokounmpo 8+, mid 0.875, ask 0.90, 5–7¢ wide, under 96¢) was the **only miss on 4 of the 5 D25 ladder rungs** (D25_50/100/500/1000) and one of two misses on D25_250. Those four had a combined payout-if-won of **$30.81 on $6.00** staked.
   - Dec 26: a single \*PROT assist floor at 0.89 sat on **16 tickets** and missed.
   - Reuse is **not** a calibration signal. Contracts on 6+ tickets are −2.4 (SE 2.4) against +1.2 for single-use contracts, z ≈ −1.4, so a cap does not raise the **expected** ticket hit rate. What it changes is the variance: a ladder with one shared sub-96¢ leg is effectively one bet. The new audit rule **W1 (DIVERSIFY)** flags this.
5. **Two-sided cost of making R96 hard (swap counterfactual, Dec 16–26).** Suppose every sub-96¢ \*PROT leg were swapped for a 96¢+ floor hitting at q.
   - At q = 0.965, expected ticket wins rise from **1 (actual) to 11.65** of 185; at q = 0.98, to 15.38.
   - The price is that posted multipliers shrink by a **median 25.6×** (45.8× at q 0.98). The 250X–1000X \*PROT ladders become impossible, which agrees with CLA-707: compliant tickets top out near 24.7×.
   - The fix raises hit rate by changing what is built (shorter tickets, more 96¢+ floors plus calibrated NO ceilings and tail totals), not by repairing the long ladders.
6. **Port review: no parity break on today's pools; 16 findings.** I checked two by hand. Those with live effect:
   - **P4:** GSU measures its 3 h window on the *raw* start, so a Kalshi-occurrence leg 2.7 min before its corrected tip PASSes.
   - **P6:** `replacement_candidates` matches the rung number but not the series, so a PROT REB 4+ can be "replaced" by a PROT BLK 4+.
   - **P5:** there is no post-requote mode, so G5 can never become a BLOCK.
   - **P11:** upstream, the pool's `protected` flag is `"PROT" in series` (`research/live_snipe/prewarm_pool.py:267`), so G2p is not independent of G2.
7. **Promotion: none.** This brief ran 50 looks, 224 cumulative with CLA-650, CLA-674 and CLA-708. The Holm threshold is about 0.00022, and no slate-clustered result is near it. The v3.1 deltas in §8 are correctness or variance-control changes for shadow use; the R96 hard rule and W1 need 3 shadow slates and Blaine's yes.

---

## 2. Inputs

| Input | Rows | Use |
|---|---:|---|
| `CLA-650_scripts/j650.jsonl` | 10,953 placed legs, 277 tickets, Dec 3–26 | outcomes `y`, price `p2`, ask/bid, quote class `qc`, lead to tip |
| `CLA-708_scripts/j708n.jsonl` | 5,725 placed NBA prop legs | teammate news count `tmN`, age `tmA` (CLA-708 join) |
| `CLA-646_scripts/nba_out_events.jsonl` | 420 ESPN Out/Doubtful run starts | absent teammate identity |
| `CLA-058_scripts/pg2.jsonl` | 6,667 NBA player-games (2026-27) | as-of minutes: mean of the last ≤ 10 games ending ≥ 6 h before placement, minimum 3 games |
| `CLA-708_scripts/shadow_v3_pools.jsonl` | 73,731 shadow rows (88 pools) | 96¢+ \*PROT supply and S708-1 tag share (metadata only) |
| `data/real_kalshi_combos.jsonl` | grep of 6 D25 ticket ids | stake and payout-if-won, in dollars |

Derived files are in `CLA-738_scripts/`:
- `j738.jsonl`: all placed legs with the S708-1 fields;
- `prot738.jsonl`: 1,892 placed NBA \*PROT floor legs with `selfMin`, `outMax`, `outN` and stat type;
- `wave_audit_hist.jsonl`: 277 ticket audit rows;
- `stage_wave_v1.jq`, the ledger, and the README.

Sports: the ticket tests cover every placed sport (NBA 6,903 legs, NHL 2,018, NCAAB 1,162, NFL 857, NCAAF 13; no MLB was placed in the window). The S708-1 tests are NBA only, because the news extract is NBA only. NCAAB legs appear only as historical placements that rule G0n removes; no NCAAB leg is proposed for any live ticket.

**Ticket base rates.** 277 graded tickets, **4 winners** (1.4%), median 35 legs. 184 tickets had ≥ 5 misses, 16 had exactly one, and 22 had exactly two.

---

## 3. Two-sided ticket counterfactual for the v3 rule sets

### 3.1 Design

For a rule set F, each ticket drops every leg that F flags.
- **Rescued**: the ticket had ≥ 1 miss and every miss was flagged.
- **Winners touched**: a winning ticket that had flagged legs. Under the drop counterfactual it still wins, at a lower multiplier.
- **Placebo**: for a ticket with n legs, M misses and k flagged legs, the expected rescue if the k dropped legs were chosen at random is P = ∏_{i<M} (k−i)/(n−i). Rescued minus placebo is the rule's **selection value** at ticket level; the rest comes only from making tickets shorter.

### 3.2 Results (all 277 tickets)

| Rule set | Legs dropped (share) | Misses dropped (share) | Contract hit / price % | Rescued | Placebo | One-away after | Winners touched |
|---|---|---|---|---:|---:|---:|---:|
| G708 = G0n ∪ G2 ∪ G4n | 2,575 (23.5%) | 481 (29.2%) | 82.1 / 83.6 | 23 | 22.0 | 25 | 1 |
| R96 (\*PROT YES < 96¢, or no price) | 2,510 (22.9%) | 417 (25.3%) | 82.5 / **86.1** | **32** | **15.4** | 17 | 0 |
| Non-tight book (`qc` ≠ TIGHT) | 4,314 (39.4%) | 864 (52.4%) | 81.2 / 79.8 | 77 | 70.2 | 36 | 3 |
| In play (lead < 0) | 1,084 (9.9%) | 190 (11.5%) | 83.3 / 82.5 | 13 | 13.4 | 16 | 1 |
| **S708-1** | 506 (4.6%) | 94 (5.7%) | 83.1 / 86.3 | **0** | 0.1 | 16 | 0 |
| G708 ∪ R96 | 5,071 (46.3%) | 887 (53.8%) | 82.5 / 84.5 | 60 | 41.6 | 27 | 1 |
| G708 ∪ R96 ∪ width | 6,830 (62.4%) | 1,204 (73.1%) | 82.8 / 83.1 | 122 | 105.5 | 40 | 4 |

Contract columns count each contract once, at its first placement.

### 3.3 By half, and by slate for R96

| Rule set | Dec 3–15: rescued / placebo / excess misses removed | Dec 16–26: rescued / placebo / excess misses removed |
|---|---|---|
| G708 | 12 / 12.0 / +16.3 | 11 / 10.0 / +13.9 |
| R96 | — (no \*PROT before Dec 16) | **32 / 15.4 / +76.2** |
| Width | 18 / 16.8 / **−69.0** | 59 / 53.4 / +69.1 |
| In play | 1 / 1.0 / −37.4 | 12 / 12.4 / +29.1 |
| S708-1 | — | 0 / 0.1 / +31.4 |

Excess misses removed = Σ(miss − (1 − p2)) over dropped placements. It is placement-weighted, so copy inflation applies.

R96 by slate (tickets with any R96 leg):

| Slate | Tickets | Rescued | Placebo | Median share of legs dropped |
|---|---:|---:|---:|---:|
| Dec 20 | 3 | 2 | 2.0 | 100% |
| Dec 21 | 31 | 5 | 4.8 | 43% |
| Dec 22 | 7 | 0 | 0.2 | 29% |
| Dec 23 | 27 | 0 | 0.2 | 27% |
| Dec 25 | 16 | **13** | 4.2 | 46% |
| Dec 26 | 20 | **12** | 4.0 | 78% |

**Reading.**
- The CLA-708 hard blocks are compliance rules (no NCAAB, \*PROT mandatory, no NFL in play), and at ticket level they are placebo-equivalent. Keep them for compliance, not for accuracy.
- Width and in-play flip sign between halves when measured against the mid. That is consistent with CLA-664/688/700: a wide book's **ask** over-claims, but its mid is roughly calibrated. They are not stable ticket-level selectors when measured against the mid.
- R96 is the only rule whose rescues exceed placebo. The contract-level gap is −3.6 pp here, against −6.1 in CLA-702 and −6 pp in CLA-296. The slate-clustered evidence is two slates, so it supports the CLA-696/702 direction without adding an independent t ≥ 3.

---

## 4. Near-miss autopsy and the shared-leg failure mode

### 4.1 What killed the one-leg-away tickets

Of the 16 tickets that missed exactly one leg:

| Cause of the single miss | Tickets |
|---|---:|
| \*PROT floor under 96¢ (NBA) | **5**: D25_50/100/500/1000, all on one contract, plus D25A_50 |
| NHL NO ceiling (two player-points at 0.875–0.895 tight, one with no bid) | 3 |
| NBA NO ceiling (one at 0.86 tight, one with an empty book at mid 0.5) | 2 |
| STD (non-PROT) YES prop | 3 (now blocked by G2) |
| NCAAB alt-spread NO / NCAAB total floor | 2 (now blocked by G0n) |
| Moneyline with no fill row | 1 (unpriced) |

Total 16 (`wave_audit_hist.jsonl`, `misses == 1`). D25_250 missed two legs, both sub-96¢ \*PROT floors, so it counts among the two-miss tickets.

**9 of the 16** sole misses were on a contract that appeared on ≥ 3 tickets of the same slate. Among the 22 two-miss tickets, **10** lost both legs on shared contracts. Examples:
- Dec 3: two NHL points NO ceilings (Bourque 2+ at 0.875, V. Dunn 2+ at 0.87) were both on 5 tickets (SAa, MGa, MFa, JAa, MAa), and each ticket missed exactly those two.
- Dec 25: the one rebound floor described in §1, item 4.

### 4.2 Dec 25 ladder in dollars

| Ticket | Legs | Stake $ | Payout if won $ | Misses | Miss |
|---|---:|---:|---:|---:|---|
| D25_50 | 8 | 1.50 | 3.85 | 1 | `KXNBAREBPROT-26DEC25MIABOS-MIAGANTETOKOUNMPO7-8` (mid 0.875) |
| D25_100 | 10 | 1.50 | 4.87 | 1 | same |
| D25_250 | 13 | 1.50 | 6.86 | 2 | same + K. Thompson PRA 10+ \*PROT (0.87) |
| D25_500 | 15 | 1.50 | 9.49 | 1 | same |
| D25_1000 | 17 | 1.50 | 12.60 | 1 | same |
| D25A_50 | 19 | 1.50 | 107.91 | 1 | B. Stirtz PTS \*PROT (0.775) |

Payouts show these small tickets were priced far below their labels: "1000" posted about 8.4×, consistent with CLA-311's finding that small tickets lose. One sub-96¢ \*PROT leg on five rungs turned a five-ticket ladder into one bet at 0.875.

**Hindsight swap (upper bound, not an estimate).** Swap each R96 leg on these six tickets for a 96.5¢ floor and scale payouts down by q/p. Conditional on the other legs as they actually settled, the expected return is about **$36.8 on $9.00** staked. That conditions on the realised outcomes of the other legs, so it is a post-mortem bound only. The unconditional figure is §5.

### 4.3 Is reuse a calibration problem?

| Tickets per contract on the slate | Contracts | Placements | Hit % | Price % | Residual pp (SE) |
|---|---:|---:|---:|---:|---:|
| 1 | 2,847 | 2,847 | 86.4 | 85.2 | +1.2 (0.7) |
| 2 | 886 | 1,772 | 86.3 | 84.5 | +1.9 (1.4) |
| 3–5 | 882 | 3,113 | 85.4 | 85.0 | +0.4 (1.9) |
| 6+ | 258 | 2,032 | 85.3 | 87.6 | −2.4 (2.4) |

Within \*PROT < 96¢, reuse makes no difference: −2.2, −6.9, −3.0 and −3.8 by bucket. **Reuse is not a miss signal** (z ≈ −1.4 for 6+ against 1). It concentrates variance: 258 contracts carry 19% of all placements. A per-slate contract cap leaves the expected number of ticket wins unchanged and raises P(at least one ticket wins). It belongs in the pre-bet audit as a diversification rule, not in p.

---

## 5. Swap counterfactual for a hard R96 (Dec 16–26, 185 tickets)

| q for the replacement 96¢+ floor | Actual wins | Expected wins after swap | Eligible tickets (only R96 misses) | Median legs swapped | Median multiplier divisor |
|---|---:|---:|---:|---:|---:|
| 0.965 | 1 | **11.65** | 26 | 30 | **25.6×** |
| 0.98 | 1 | 15.38 | 26 | 30 | 45.8× |

The "multiplier divisor" is ∏ q/p over the swapped legs, i.e. how far the posted payout falls. For the \*PROT 250X–1000X tickets it is 100× to 7,600×, so those tickets cannot exist under R96 with their current leg counts.

The 96¢+ evidence: placed \*PROT 96¢+ floors are 60/60 with no news and 8/8 with news (CLA-708); CLA-702 found 130/130 and CLA-693 109/109.

**Two-sided reading.**
- **Missed legs.** R96 removes 417 misses, and contract-level its legs hit 3.6 pp under price.
- **Passed winners.** It also drops 2,093 winning placements (933 contracts at 82.5%). Their cost is multiplier, not accuracy.
- **Per leg.** Removing a sub-96¢ \*PROT leg (hit/price = 0.825/0.861 = 0.958) recovers about 4.4% of ticket EV, because EV ∝ ∏ hit/price.
- **Supply.** With a median of 2 compliant players per pool (§6.4), R96 tickets must take most legs from the calibrated classes: NO ceilings, tail-total NO, alt-spread NO.

---

## 6. S708-1, pass 2

### 6.1 Absent-teammate importance (contracts, 85–97¢, first placement per contract)

| Cell | Contracts | Games | Hit % | Price % | Residual pp (SE) |
|---|---:|---:|---:|---:|---:|
| No teammate news | 313 | 32 | 88.8 | 90.0 | −1.2 (1.6) |
| Any teammate news (replicates CLA-708) | 135 | 24 | 85.9 | 89.9 | **−3.9 (2.7)** |
| Absent teammate as-of ≥ 28 min | 11 | 4 | 72.7 | 89.5 | −16.7 (10.1) |
| Absent teammate as-of < 28 min | 93 | 17 | 88.2 | 90.0 | −1.9 (2.8) |
| Absent minutes unknown | 31 | 6 | 83.9 | 89.5 | −5.6 (10.0) |
| ≥ 25 min / 20–28 / < 20 | 42 / 65 / 28 | 9 / 10 / 8 | 85.7 / 87.7 / 89.3 | 89.8 / 89.6 / 91.1 | −4.0 / −1.9 / −1.9 |

The ≥ 28 cell comes from 4 games (Dec 21 DEN–LAC and POR–BKN, Dec 23 CHA–ORL and HOU–PHI) with 3 misses in total. There is no dose-response across thresholds.

### 6.2 Own role ("next man up")

| Own as-of minutes | No news: n / residual | News: n / residual (SE) |
|---|---|---|
| ≥ 28 (starter) | 154 / −0.3 | 55 / −4.1 (5.6) |
| < 28 (bench/role) | 131 / −0.5 | 62 / −1.1 (3.6) |

CLA-708 read S708-1 as next-man-up selection. Bench floors with news are no worse than starter floors with news, so that reading is **not supported**. The small negative is spread across roles.

### 6.3 Stat type

| Stat | No news: n / residual | News: n / residual |
|---|---|---|
| 3PT | 53 / +0.8 | 24 / +2.8 |
| AST | 56 / +1.5 | 31 / −11.9 |
| PTS | 65 / −4.6 | 27 / −12.0 |
| REB | 143 / −0.6 | 66 / +0.6 |
| PRA | 13 / −2.2 | 7 / −3.6 |
| **AST + PTS with news** | 112 / −2.8 (no news) | **52 / −10.6 (7.1), 18 games** |
| REB + 3PT with news | — | 76 / +0.6 (2.4) |

By date, AST+PTS with news against the other news floors:

| Date | AST+PTS: n / residual | Other: n / residual |
|---|---|---|
| Dec 21 | 23 / −15.5 | 26 / +3.2 |
| Dec 22 | 3 / +8.3 | 2 / +9.8 |
| Dec 23 | 19 / −10.2 | 40 / −3.0 |
| Dec 25 | 2 / +9.5 | 5 / +9.5 |
| Dec 26 | 5 / −9.4 | 10 / −1.2 |

**Walk-forward offset** for AST+PTS with news (prior dates only, shrinkage n/(n+50), as in CLA-708 §4.3): n 29, 11 games, Brier 0.1421 → 0.1383, **ΔBrier +0.0038, SE 0.0077, z 0.5**. The direction is plausible: a teammate's absence redistributes usage, which widens the points/assists distribution more than the rebounds/threes one. But it is not a probability signal.

It is logged as **S738-1 (shadow, rank-only)**: an AST or PTS \*PROT floor with teammate news ≤ 24 h. Re-test it at contract level only once the Backtest 05 sequence opens the Dec 27+ holdout.

### 6.4 Where S708-1 can act: 96¢+ supply in the 86 pools with pregame \*PROT rows

| Quantity (per pool, pregame, NBA/NFL, mid 0.96–0.99) | Value |
|---|---:|
| Median \*PROT YES rows in pool (any price) | 131 |
| Median rows at 96–99¢ | **4** |
| Median rows at 96–99¢ not BLOCK (v3) | 2 |
| Median distinct players at 96–99¢ not BLOCK | **2** (10th percentile 0) |
| Share of 96–99¢ rows tagged S708-1 | **44.6%** |
| Pools with fewer than 8 / fewer than 16 distinct 96¢+ players | 57 / 85 of 86 |
| Sport split of 96–99¢ rows | NBA 460, NFL 6 |

**Decision.** S708-1 stays a **tie-break only** (CLA-708 §4.3). It is now explicitly scoped to the 96¢+ supply, and it may never remove a leg. Used as a filter, it would cut the median compliant pool from 2 players to about 1. Placed news legs at 96¢+ went 8/8, so there is no evidence of harm there.

---

## 7. Static review of the CLA-708 port

A read-only review compared `cla708_found_live_v3.py` with `stage_v3.jq`. Python could not run here, so the parity test has still not been executed.
- **Fixture checks with jq:** the fixture row order follows pools × delays exactly; every fixture row's decision matches its own reason lists; and the shadow file's delay-0 counts match CLA-708 §5.1 (1,040 BLOCK / 1,500 REPLACE / 134 REQUOTE / 21,903 PASS; GSU 122; G4n 919).
- **No parity break on well-formed pool input.**
- I re-read P4, P6 and P11 at the cited lines myself.

| id | Where | Severity | Finding | Fix |
|---|---|---|---|---|
| **P4** | port:181; jq GSU | spec risk (both files) | GSU tests `raw_start − t_place < 3 h`, so for a Kalshi-occurrence leg it blocks only legs that have **already** started by the corrected clock. A fixture leg (`…MEMLAC-LACAGORDON32-2`) PASSes 2.7 min before its corrected tip. CLA-708 §10 found the −3 h shift over-shifts by 10–11 min, and CLA-641 found the first 20 in-play minutes the worst (−10 pp). | GSU window = 3 h **+ 20 min** on the raw start. Equivalently, block if the corrected start − t_place < 20 min. |
| **P6** | port:364–367 | spec gap | `replacement_candidates` matches class, sport and rung but not the series, so a PROT REB 4+ can be replaced by a PROT BLK 4+. | Also require the same `series`, and the same `delay_min`. |
| **P5** | port:199–200, 260, 269 | spec deviation (both) | There is no post-requote mode. `p_source:"mid_post_requote"` and `ask.source:"orderbook_get"` are never emitted, and G5's "still stale → BLOCK" can never fire. | Add a `post_requote=True` argument that relabels these fields and moves G5 to the hard list. |
| **P11** | `research/live_snipe/prewarm_pool.py:267` | upstream | `"protected": "PROT" in fp.series_of(t)`, so G2p (protected flag) only repeats G2 (series suffix). CLA-672 D2 meant them to be independent. | Fill `protected` from the market's rules text ("designated as protected"). Production edit: Blaine's yes. |
| P7 | port:382–383 | spec | `dabble16` accepts NHL PASS rows that carry the G6x note (goalie input missing). §7.5 requires goalie state on NHL slates. | Skip rows whose notes contain `G6x_goalie_input_missing`. |
| P8 | port:344–345 | robustness | `ticket_check([])` returns `ok_to_place: true`, `p_ticket_mid 1.0`. | Block when there are zero rows. |
| P3 | port:65–78; jq `tsu` | latent (both) | Fractional-second timestamps drop the UTC offset (`.` at index 19). `prewarm_pool.py` writes `isoformat()`. All 88 pools are clean today. | Find the sign after index 19, or strip the fraction first. |
| P1, P2 | port:117, 147; 86, 142 | parity edge | `or "none"` also replaces `""`, where jq `//` would not. A null `sport` crashes jq but not Python. | Use explicit None checks. |
| P9, P10, P16 | port:338, 315–317; README:87 | cosmetic | The audit label is read from `label` but the placer uses `ticket_id`; the port writes `60.0` where jq writes `60`; the README check counts predate GSU. | As described. |
| P12–P15 | test file | test gaps | The import depends on the current directory. The S708 tie test passes even if S708 is ignored (ticker "A" < "B"). "Never a tighter rung on the same player" is untested. The fixture lacks G0/G0n/G2/G2p/G6/G7/GA/GS/G12/G12o/GO rows and the `odds_api_commence_sharp` branch. | Add `sys.path.insert`, swap the tickers, add rows, and regenerate the expected rows from jq. |

Checks that passed: start precedence and the −3 h shift; phase recompute; rounding and timestamp parity; PROT detection by series suffix (immune to the Protas substring trap); hard-rule dominance (G0n, G2, G2p and G4n beat REPLACE); `dabble16` returns exactly 16 and raises when short; G1 is read from the request payload; S708-1 never changes `p_leg`.

---

## 8. Specification deltas: `cla708.found_live.v3.1` + `cla738.wave_audit.v1`

### 8.1 Leg-gate deltas (v3 → v3.1)

| Rule | v3 | v3.1 | Evidence |
|---|---|---|---|
| R96 | note | **REPLACE**: take another 96¢+ \*PROT floor (a different player, or a *safer*, lower floor rung on the same player with mid ≥ 0.96). If none, fill the slot from calibrated NO ceilings / tail-total NO / alt-spread NO at mid ≥ 0.85, and never re-admit the sub-96¢ leg. | §3: the only placebo-beating rule; §5 swap; CLA-296/696/702 |
| GSU | raw start − t_place < 3 h | raw start − t_place < **3 h 20 min** (non-Odds-API starts) | P4; CLA-641 |
| Replacement | same cls, sport, rung, other player | + same `series`, + same `delay_min`; NO ceilings: never a tighter ceiling rung on the same player (switch player) | P6; CLA-306 |
| G5 | REQUOTE only | REQUOTE, then on `post_requote` still stale → BLOCK | P5 |
| S708-1 | rank-last on ties | rank-last on ties, **applied only to legs that pass R96 (mid ≥ 0.96)**; never filters; logs `s708_in_96_supply` | §6.4 |
| S738-1 | — | rank note: AST/PTS \*PROT floor with teammate news ≤ 24 h; tie-break after S708-1; never filters | §6.3, WF null |
| Dabble | 16 PASS rows | 16 PASS rows, excluding NHL rows with G6x; exactly 16 or raise | P7 |
| ticket_check | — | block on zero rows; read the label from `label` or `ticket_id` | P8, P9 |

`p_leg` is still the mid in every case. No rule raises p, the rung or the stake.

### 8.2 Wave audit `cla738.wave_audit.v1` (new; runs over every ticket of one slate or wave before placement)

**Feature definitions** (per ticket t in slate S, with `pv = placer mid // mid // ask`):
- `reuse(c)`: the number of distinct tickets in S that contain contract c.
- `max_reuse(t) = max over legs c in t of reuse(c)`.
- `shared_sub96(t)`: legs c in t with reuse(c) ≥ 3 and (pv < 0.96, or pv null).
- `n_r96(t)`: \*PROT YES legs with pv < 0.96 or null.
- `n_s708(t)`, `n_s708_ge96(t)`: S708-1 legs, and those at pv ≥ 0.96.

**Rules**
- **W0 / REBUILD_R96**: n_r96 > 0. The ticket must go through the v3.1 R96 REPLACE before placement.
- **W1 / DIVERSIFY**: |S| ≥ 3 and max_reuse ≥ max(3, ⌈|S|/2⌉). Swap the shared leg on all but ⌈|S|/2⌉ − 1 tickets for the next equal-mid candidate from `replacement_candidates`, which uses the same series and a different player. If no candidate exists, keep the leg and log `w1_unresolved`.
- **W2 (log only)**: shared_sub96 > 0. Once W0 is applied this should be 0, so a non-zero value is a builder defect.

The order of precedence is W0, then W1, then OK. W1 never changes p and never blocks a ticket. It changes which equally priced leg fills a slot.

**Reference implementation:** `CLA-738_scripts/stage_wave_v1.jq`, a one-line program over `jq -s` input of leg rows with `ticket, d, tk, cls, p2|mid|a, y, tmN`. It was run on the 277 historical tickets, giving `wave_audit_hist.jsonl`:

| Decision | Tickets | Of which won | Slates | Sole-miss tickets |
|---|---:|---:|---:|---:|
| REBUILD_R96 | 104 | 0 | 6 | 5 |
| DIVERSIFY_W1 | 33 | 2 | 6 | 1 |
| OK | 140 | 2 | 20 | 10 |

W1 also fires on 14 tickets that W0 already caught (47 in all). The two W1-flagged winners are the Dec 15 U15 tickets, where max reuse was 3. W1 would have swapped a leg there, at equal mid, with no expected loss.

**Production hook pseudocode** (shadow first):

```
rows_by_ticket = {t: evaluate_pool(...) legs for t}            # cla708 v3.1 per leg
for t in tickets: apply R96 REPLACE (v3.1) and the BLOCK/REPLACE/REQUOTE precedence
audit = wave_audit(all legs of all tickets on the slate)       # stage_wave_v1
while any(a.decision == "DIVERSIFY_W1" for a in audit):
    c = most-reused contract;  keep it on the first ceil(|S|/2)-1 tickets by rung order
    on the others: replace c with replacement_candidates(rows, c)[0]  (same series, other player, PASS)
    recompute audit
write audit rows + leg rows to the immutable pre-bet snapshot; ticket_check(order_request, rows) per ticket (G1 from request)
```

### 8.3 Shadow output schema

The leg rows keep the `cla708.found_live.v3` schema (CLA-708 §7.4), with these added fields:

```
"v31": {"r96_action": "REPLACE"|null, "replaced_by": str|null, "gsu_margin_min": 20,
        "s708_in_96_supply": bool, "s738_1": bool, "post_requote": bool}
```

Ticket/wave rows:

```
{
  "schema": "cla738.wave_audit.v1",
  "slate": "YYYY-MM-DD", "wave_label": str|null, "ticket": str, "tag": str,
  "n_legs": int, "n_tickets_slate": int,
  "n_r96": int, "n_s708": int, "n_s708_ge96": int,
  "max_reuse": int, "shared_sub96": int,
  "w1": bool, "r96": bool,
  "decision": "REBUILD_R96"|"DIVERSIFY_W1"|"OK",
  "swaps": [{"from": str, "to": str, "mid_from": float, "mid_to": float}],
  "p_ticket_mid": float|null,
  "y_ticket": null, "misses": null, "miss_on_shared": null   // post-mortem fills these
}
```

---

## 9. Promotion criteria and multiple testing

**Ledger** (`CLA-738_scripts/multiple_testing_ledger.jsonl`): 50 looks in four families: 14 ticket rule-set looks, 26 S708-1 heterogeneity looks, 8 reuse-calibration looks and 2 swap looks. That makes **224 cumulative** with CLA-650 (69), CLA-674 (53) and CLA-708 (52). Holm at the cumulative count needs p < 0.05/224 ≈ 0.00022.
- The strongest ticket-level result (R96 rescue excess) rests on 2 of 6 slates.
- The strongest leg cell (AST/PTS news −10.6) has z ≈ −1.5, and its walk-forward z is 0.5.
- **0 promotions.**

**R96 → REPLACE (v3.1).** Run in shadow on 3 live slates, then report:
- (a) the fraction of \*PROT slots refilled at ≥ 96¢ versus by other classes;
- (b) the contract-level hit residual of the replacements against the mid; drop the rule if replacements are worse than the dropped legs by > 2 pp at n ≥ 300;
- (c) the posted-multiplier distribution of compliant tickets.

R96 is already a standing research finding (CLA-296/696/702). Making it a hard placer rule is a live-construction change and needs Blaine's explicit yes.

**W1 (DIVERSIFY).** This is a variance rule, so a hit-rate t-stat is the wrong bar. The criteria are:
- (a) the post-swap replacement legs' contract residual against the mid stays within ±2 pp (n ≥ 200 swaps);
- (b) the number of slates where ≥ 3 tickets die on one contract falls to ~0;
- (c) the share of slates with ≥ 1 winning ticket does not fall.

It changes ticket construction, so it needs Blaine's yes.

**S708-1 / S738-1 as probability offsets** are not proposed. If either is ever proposed, the standing bar applies: paper test on single contracts; a contract-level forward walk-forward after the Backtest 05 sequence opens Dec 27+, with ΔBrier > 0 and game-clustered z ≥ 3.0; ≥ 300 forward contracts and 40 games; Holm across the cumulative ledger; Blaine's sign-off.

**Port fixes (P4–P8, P12–P15)** are correctness fixes to a research prototype. Run the unittest suite in a runner where Python is approved, regenerate the fixture from jq with the added rule rows, and then shadow.

---

## 10. Impact on winning each parlay leg

| Lane | Effect |
|---|---|
| Protected star floors (\*PROT YES) | The main lever is still the 96¢ line. Sub-96¢ floors hit 3.6 pp under price at contract level and held every R96 rescue. S708-1 and S738-1 only break ties inside the thin 96¢+ supply (median 2 players per pool). GSU + 20 min closes the "2.7 min before tip" gap. |
| Right-tail breakouts | No change. Teammate absence stays priced on NO ceilings and STD YES (CLA-708). Blocked STD YES props (G2) are a compliance rule, at placebo at ticket level. |
| Tail-total / spread boosters | These become the refill class when R96 empties a \*PROT slot, at mid ≥ 0.85 (calibrated at mid, CLA-664/688). Reuse caps (W1) apply to boosters too: Dec 11's top contract was a tail-total NO on 10 tickets. |
| Dabble 16 | v3.1 excludes NHL rows with missing goalie input and keeps exactly 16 or raises. No new Dabble outcome test: graded Dabble legs end Dec 11, before most of the news panel. |
| Combo multiplier efficiency | The two-sided cost is explicit. A hard R96 lifts expected wins about 11× on Dec 16–26 but divides the multiplier by a median 25.6×, so 250X+ \*PROT ladders are not buildable (CLA-707). W1 keeps multipliers and spreads the risk. |
| Pre-bet / post-mortem audit | New `cla738.wave_audit.v1` row per ticket: R96 count, S708-1 counts, reuse, W1, decision, swaps. With it, a post-mortem can attribute "one leg killed the ladder" directly. |

---

## 11. Limitations

- **Placed tickets are long** (median 35 legs, 1.4% hit), so ticket-level rescues mostly measure ticket length. The placebo removes that part, but slate clustering leaves 2–6 effective slates per rule.
- **The swap counterfactual assumes** a 96¢+ floor was available for each swapped slot, at q = 0.965 or 0.98. §6.4 shows that supply is usually 2 players per pool, so the 11.65 expected wins is an upper bound under ample supply. Payout scaling by q/p ignores the RFQ markup, which is multiplicative (CLA-670).
- **The §4.2 dollar swap conditions on the realised other legs** (hindsight). It is not an estimate of value.
- **The S708-1 tests are NBA only**, Dec 21–26. The as-of minutes join covers 297 of 371 news legs (80%) and 1,216 of 1,426 floors.
- **The static port review was read-only.** Neither Python file has been executed. The P4 margin (20 min) is a design choice anchored on CLA-641, not fitted.
- **Reuse statistics are per slate date**, not per labelled wave. A production W1 should key on wave label + slate.
