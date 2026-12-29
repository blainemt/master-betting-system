# CLA-706 — Implementation prototype: follow-through on CLA-670 (marginal effect of adding one leg, best quote, live/sharp), pass 2

Claude Architect. Written 2026-12-28, 07:42–08:10 AM PT. Research only: no bets, no RFQs or quotes sent or accepted, no production edits, no SQLite database opened, no daemon touched. No leg outcome dated Dec 27, 2026 or later was read. Dec 26 is used for **prices only**, and Dec 26 tickets that carry a 26DEC27+ leg are dropped. **Python ran in this session**, so unlike CLA-670 every number below comes from executed scripts, and the prototype is tested (29/29 pass). Everything is in `research/claude_architect/reports/CLA-706_scripts/` (see its `README.md`).

## Executive summary

1. **The marginal need for one more leg depends on the slope of the RFQ markup curve, not its level.** The slope is less stable than CLA-670 assumed. Weekly markup elasticity e ran 0.20–0.42 in December and 0.09–0.20 on Dec 26, so a 90c leg's break-even ranges from 0.909 to 0.940, not a point 0.910–0.920. G706 logs that band (`need_lo`/`need_hi`).
2. **The Dec 1–25 curve overstates Dec 26 markups.** The actual P/A sat below the curve on 26 of 36 Dec 26 fills (median −15%), and Dec 26's own slope was 0.19. A level shift cancels out of the marginal need, so the need meter survives. The per-ticket price forecast does not: median absolute error is 20% overall and 35% at 300x+ under every arm tested.
3. **First real-quote test of the marginal add (GB-145, Dec 26; same maker on base and base+1).** A cross-game add cost ask + 0.66c (se 0.38c, n 15), close to the curve's +0.1c. A same-game add cost ask + 6.1c (se 0.37c, n 8). This is a same-game surcharge the pooled curve cannot see; G706 logs it as `need_sg` (shadow).
4. **The best quote matters most on long tickets.** The second-best maker quote cost a median 15.5% more payout than the best on 23 real RFQs: 1.08 under 30x, 1.11 at 30–300x and 2.71 at 300x+. Maker count did not predict a better best price.
5. **The length tax replicates walk-forward with the curve refitted from earlier days only.** On 129 complete December tickets ($187.21 of stake), EV per $ was 0.41 as one ticket, 0.68 split in two, 0.79 in three and 0.84 in four. Realized returns were $7.15, $126.27, $125.87 and $144.44 (K3 vs K1 day-clustered z 2.98, 12 of 13 days positive). Every structure is still EV-negative at ask−1c, and rung structure is Blaine's call.
6. **Protected Picks one-miss payouts are still excluded from the split comparison.** No file on disk states the payout rule.
7. **CLA-670's maker-flight rule (credit < curve − 0.15) would have dropped 21% of December fills, and 31% at 300x+.** It becomes a display tag.
8. **13 defects in CLA-670's prototype; 7 are reproduced by tests against that file.** Examples: a float width test, a *PROT check keyed on a class label, caller-trusted flags and phase, a silent steam gate, and an empty-half EV bug. G706 fixes all 13.
9. **Promotions: 0.** Three shadow schemas, promotion criteria and the multiple-testing ledger (about 95 looks) are in §§10–12.

---

## 0. What pass 1 (CLA-670) left open, and what this pass did

| CLA-670 open item | This pass |
|---|---|
| Curve knots fitted on all of December (in-sample); G670-P promotion test never run | T1: walk-forward curve replay over 168 tickets; recency arms; slope stability by week; Dec 26 out of time (§2) |
| H670-1: does same-game share or leg count move the markup? | T2: walk-forward regression by week (§3) |
| "Best quote" never measured; maker-flight rule untested | T3: GB-145 base vs base+1 quotes, best vs same-maker (§4). T4: best-vs-second dispersion on 23 real RFQs (§5). T8: maker-flight replay (§7) |
| H670-2: K = 3, 4 and same-game-aware partitions | T5: K = 1..4 by ticker cut and same-game-kept, curve refitted from earlier days only, day-clustered (§6) |
| Prototype unexecuted | Executed. 13 defects found, 7 reproduced by tests (§8). G706 prototype with 29 passing tests (§9) |
| U85 and live shadows need forward legs | Dec 26 checked; the ledger grading is unusable for leg calibration (§2.4). U85 has no new forward data |

Personas: **Devon** built the scripts and G706. **Maya** red-teamed them (inline *Maya:* notes, collected in §13). **Sora**'s note is §14.

---

## 1. Data and method

| Input | Rows | Use |
|---|---:|---|
| `CLA-640_scripts/t640.jsonl` | 8,382 ticket-legs, 221 tickets, Dec 1–25 | Curve fit and test, regression, partition replay |
| `research/discovery/gb145_rfq_experiments/rfq_round{1,2}_results.json` | 40 RFQs, Dec 26 5:06–5:19 PM PT | Base vs base+1 marginal quotes; 4 EPL RFQs dropped (not core six) |
| `data/real_bets/2026-12-26_*.json` with `rfq_attempts` | 15 receipts | Full maker quote lists; out-of-time prices |
| `data/real_kalshi_combos.jsonl` | 8 Dec 23 tickets with `skipped_quotes`; 40 Dec 26 `combo_fill` rows | Quote lists; out-of-time prices |

**Definitions.**
- A = Π leg asks.
- P = all-in paid price per contract (`stake/contracts`). It equals the chosen maker quote × 1.069, Kalshi's taker fee at low prices (`check_fee_and_A.py`: median 1.0694 on 103 matched tickets).
- r(A) = P/A; posted = 1/A.
- Marginal need for adding a leg at ask a to base A_b: `need = a · r(A_b·a)/r(A_b)`. For a power-law curve r = posted^e, this is exactly `a^(1−e)`. **It depends only on e: a constant level shift in ln r cancels.** `test_need_is_level_invariant` checks this.

**Walk-forward.** Each test day is scored with a curve fitted only on fills from earlier days. Test days start at Dec 4, the first day with 30 or more earlier tickets. The z statistics are day-clustered (Σ/√Σ²).

**Ticket-structure EV** uses p̂ = ask − 1c and independent legs, as in CLA-670. Protected Picks one-miss payouts and cash-outs are excluded on every side.

---

## 2. Price curve: walk-forward, recency, slope, Dec 26 (closes the CLA-670 in-sample gap)

### 2.1 Per-ticket error by arm (`r1_curve_wf.json`; 168 test tickets, Dec 4–25)

Each cell is the median |r̂/r − 1| in %, with the median signed ln error in brackets.

| Posted band | n | Walk-forward curve | CLA-670 knots (in-sample) | Flat f = $0.0016 | No markup (r = 1) |
|---|---:|---|---|---|---|
| < 10x | 10 | 4.6 (+0.03) | 5.9 (+0.03) | **1.6** (−0.01) | 2.4 (−0.02) |
| 10–30x | 12 | **9.6** (+0.04) | 10.4 (+0.03) | 12.2 (−0.11) | 12.5 (−0.13) |
| 30–100x | 29 | **12.3** (+0.04) | 12.7 (+0.05) | 21.8 (−0.17) | 26.3 (−0.30) |
| 100–300x | 34 | 22.0 (+0.09) | **19.3** (+0.09) | 19.9 (−0.12) | 27.8 (−0.33) |
| ≥ 300x | 83 | **35.1** (−0.18) | 35.2 (−0.10) | 37.5 (+0.23) | 56.5 (−0.83) |
| All | 168 | **20.3** (−0.01) | 22.9 (+0.01) | 25.9 (−0.03) | 37.1 (−0.46) |

- The walk-forward curve is the best per-ticket forecast overall and from 10x to 100x.
- On summed per-day |ln error| it does not beat flat f (day z −0.87). The ≥ 300x tail dominates that sum, and every arm misses it by about 35%.
- **The G670-P criterion as written cannot pass:** "median error ≤ 10% in every band" fails for every model above 100x. That error is inherent ticket-to-ticket dispersion, not curve misfit. §11 replaces it with a bias test.

### 2.2 Recency (`r7_curve_recency.json`; 183 test tickets including Dec 26)

| Arm | Median abs error | Dec 15–26 median abs error | Dec 26 median signed ln error | vs expanding (day z; days better) |
|---|---:|---:|---:|---|
| Expanding | 21.2% | 19.9% | +0.196 | — |
| Last 7 days | 22.8% | 19.3% | +0.187 | −1.22; 5 of 14 |
| Last 10 days | 19.7% | 18.9% | +0.178 | +0.65; 4 of 14 |

No window fixes the Dec 26 level shift. Recency is not worth adding; refit the expanding curve weekly.

### 2.3 The slope is what matters (`r8_slope_stability.json`; OLS of ln(P/A) on ln posted, tickets ≥ 10x)

| Window | n | e (se) | Need for a 90c leg | Need for a 96c leg |
|---|---:|---|---:|---:|
| Dec 1–7 | 55 | 0.291 (0.042) | 0.928 | 0.972 |
| Dec 8–14 | 46 | 0.200 (0.046) | 0.919 | 0.968 |
| Dec 15–21 | 61 | 0.415 (0.044) | 0.940 | 0.976 |
| Dec 22–25 | 44 | 0.291 (0.034) | 0.928 | 0.972 |
| Dec 1–25 | 206 | 0.320 (0.022) | 0.931 | 0.973 |
| Dec 26 receipts | 15 | 0.200 (0.039) | 0.919 | 0.968 |
| Dec 26 receipts excluding the one 6,589x ticket | 14 | 0.089 (0.014) | 0.909 | 0.964 |
| Dec 26 ledger fills | 36 | 0.19 | 0.918 | 0.968 |

- The OLS slope (0.32) is steeper than CLA-670's piecewise median slopes (0.10–0.21), because the mean of ln r is pulled up by expensive long tickets.
- The Dec 8–14 and Dec 15–21 slopes differ by 3.4 se, so the slope moves week to week.
- **Implication for the leg meter:**
  - A 90c add needs 0.909–0.940 depending on the regime, i.e. 1–4 pp over the ask.
  - A `*PROT` 96c floor needs 0.964–0.976. The December allowed-class panel was 118/118 (CLA-670), and the standing 96c floor clears either end.
  - A 30c right-tail breakout needs 0.33–0.49. The upper end is far above CLA-670's 0.34–0.39.
- G706 logs `need_lo` (e = 0.09) and `need_hi` (e = 0.415) beside the curve need.

### 2.4 Dec 26 out of time (`r6_dec26_oot.json`, `r9_dec26_forward.json`; prices only)

- **15 receipts:** the actual all-in P/A was below the Dec 1–25 curve on 14 of 15 (median ln error +0.196). At 50–100x it paid 1.05–1.18× the ask product, against a curve of 1.34–1.45×.
- **36 ledger fills** (median 103x): the curve sat above the actual on 72% (median ln error +0.159).
- The `post + same-game` regression from §3 did worse (+0.336), because Dec 26 tickets were 89–100% same-game yet cheap.
- **Leg outcomes for Dec 26 are not usable from the ledger.** Grading rows list every miss by ticker (`missed_legs_detail`), but hits only as `"<title> <SIDE>"` labels and only in part. Only 230 of 1,673 legs can be graded, and 5 tickets are complete. A first draft that used them showed "realized − need −13 pp, z −3.9". That number is entirely this selection artefact and is not a finding. U85 and the live shadow therefore get no forward data here.

*Maya:* the Dec 26 level drop is one evening, mostly one placer's tickets. It may reflect RFQ timing, the leg mix (*PROT-heavy, high asks) or a maker change. It is a warning against hard-coding r level into any EV threshold. It is not evidence that markups have fallen for good.

---

## 3. H670-1: does same-game share or leg count move the markup? (`r2_regression.json`)

**Full-sample fit:** `ln r = −0.712 + 0.168·ln posted + 0.100·(same-game share × ln posted)`. In sample, the same-game share raises the elasticity, which agrees with H670-1.

**Walk-forward by week** (test weeks Dec 8–14, 15–21, 22–25; 161 tickets):

| Spec | MAE (ln r) | Gain vs posted-only (day z) |
|---|---:|---:|
| ln posted | 0.383 | — |
| + same-game share × ln posted | 0.374 | +0.54 |
| + ln n legs | 0.384 | −0.07 |
| + `*PROT` share and NO share | 0.424 | −1.13 |

**Verdict: null out of sample, and wrong out of time** (Dec 26 is all same-game and cheap, §2.4). Pooled ticket composition does not forecast the markup. The same-game effect is real at the **marginal leg** level (§4), but it is invisible in ticket-level fills, because nearly every real ticket is 90–100% same-game.

---

## 4. The marginal add on real quotes: GB-145 base vs base + 1 leg (`r3_rfq_pairs.json`)

**Design:** a 4-leg *PROT YES base at 1.31x, re-quoted 6 times over 13 minutes, with 34 base+1 or base+3 variants between the re-quotes.

**Metric:** the observed marginal need is `m = P_with / P_base`, the break-even probability for the added leg, with P_base the mean of the two nearest base quotes in time. "Same maker" uses maker `3bfc7aa4`'s quote on both. That maker was best on all 6 base quotes, which removes most best-maker switching noise.

**Base noise:** best base quote 0.741–0.780, sd 1.25c (1.6% of price). P/A on the base averaged 0.981.

| Added single leg (core six) | Best quote: m − ask (se, n) | Same maker: m − ask (se, n) |
|---|---|---|
| All | +4.04c (1.25, 28) | +2.55c (0.61, 23) |
| **Cross-game** (NHL NO 9.5, NBA total/spread NO, NCAAF spread NO, NHL YES) | +0.89c (0.54, 16) | **+0.66c (0.38, 15)** |
| **Same-game** (*PROT YES reb, team spread/total NO, points NO, 85–89c 3PT) | +8.23c (2.32, 12) | **+6.09c (0.37, 8)** |
| Curve need − ask at this base (CLA-670 knots) | +0.10c | |

Reading:
- **Cross-game adds price at about the ask:** +0.7c, within 1.5 se of the curve's +0.1c. Independent tail-total and spread boosters from other games are the cheapest adds a ticket can take, and the curve meter is right for them.
- **Same-game adds carry a 6c surcharge,** and the surcharge is tight. The same-maker values were +6.45, +3.7, +5.2, +6.25, +6.8, +7.3, +6.55 and +6.46c. At that price, a same-game 96c `*PROT` add needs about 1.02 (impossible) and a 90c same-game add needs about 0.96. This replicates GB-145's "same-game adds paid 92–96%" with a cleaner control. It agrees with CLA-268: same-game costs price, not accuracy, and realized same-game dependence near the mid is small (CLA-104, CLA-348).
- **Best-quote noise is large on a single RFQ.** The best-quote column has 2–6× the spread of the same-maker column, because a different maker wins some variants (6105863f, 91e827a3, 0cb887a8).
- **Several same-game variants here are banned on live tickets anyway:** `*PROT` YES under 96c and player points NO ceilings. The surcharge is a price fact. It is not a reason to relax any standing rule.

*Maya:*
1. This is one base, one 13-minute evening session and 8 same-maker same-game pairs.
2. The base is 1.3x, so this measures the surcharge at the short end only. At 100x+ the maker may already price the base's internal correlation, and the marginal same-game surcharge could be smaller or larger.
3. The base drifted 1.6% between re-quotes (CLA-265's "unstable control").
4. Keep `need_sg` as a shadow field until a forward RFQ experiment on a ≥ 50x base measures it (§11, G706-SG). Research workers may not send RFQs, so that experiment needs Blaine.

---

## 5. Best-quote dispersion on real tickets (`r4_best_quote.json`)

23 RFQs had full maker quote lists: 15 Dec 26 receipts with 5–11 quotes each, and 8 Dec 23 ledger tickets with 2–7.

| Posted | RFQs | Median second-best / best | Max |
|---|---:|---:|---:|
| < 30x | 5 | 1.076 | 1.155 |
| 30–300x | 11 | 1.105 | 5.73 |
| ≥ 300x | 7 | 2.714 | 6.92 |
| All | 23 | 1.155 | 6.92 |

- On long tickets, one maker effectively sets the price. The next quote typically pays less than half as much.
- **Maker count does not buy a better best price:** `ln(best/A) = −0.897 + 0.211·ln posted + 0.064·ln(n quotes)` (n 23; the sign is the wrong way, a confound).
- **Builder consequence:** always take the lowest quote (the placer already does, per `chosen_quote`). On a long ticket, a lapse to the second quote costs about 60% of payout. Log `n_quotes` and `second_over_best` on every RFQ so the audit can see when only one maker is competitive.

---

## 6. Length tax: K = 1..4 partitions, curve refitted from earlier days (`r5_partition_wf.json`; closes H670-2)

**Panel:** 129 complete December tickets with 4 or more legs, test days Dec 4–25, $187.21 of stake.

**Method:** each ticket's legs are split into K equal-stake tickets, by ticker sort (deterministic, outcome-blind) or same-game-kept (whole games assigned greedily to balance ln A). Each part is priced at `A·r_wf(A)` from a curve fitted on fills from earlier days only. If a split cannot give every part 2 or more legs, the ticket stays whole; `n_split` counts the real splits.

| Arm | Real splits | EV per $ | Realized $ | Mean P(at least one ticket wins) |
|---|---:|---:|---:|---:|
| As placed (actual P) | — | 0.396 | 6.66 | 0.024 |
| K1 (curve-priced) | 129 | 0.414 | 7.15 | 0.024 |
| K2 ticker | 129 | 0.676 | 126.27 | 0.169 |
| K2 game-kept | 129 | 0.676 | 89.33 | 0.170 |
| K3 ticker | 129 | 0.789 | 125.87 | 0.414 |
| K3 game-kept | 128 | 0.784 | 141.16 | 0.425 |
| K4 ticker | 128 | 0.841 | 144.44 | 0.651 |
| K4 game-kept | 104 | 0.762 | 128.88 | 0.533 |

By era (EV per $ / realized $):

| Era | Tickets / stake | As placed | K2 ticker | K3 ticker | K4 ticker |
|---|---|---|---|---|---|
| Dec 4–14 | 43 / $51.99 | 0.486 / $0 | 0.711 / $33.66 | 0.802 / $47.64 | 0.847 / $44.84 |
| Dec 15–25 | 86 / $135.21 | 0.361 / $6.66 | 0.662 / $92.61 | 0.784 / $78.24 | 0.839 / $99.60 |

**Day-clustered realized gain vs K1** (13 days):

| Arm | Days positive | z |
|---|---:|---:|
| K2 ticker | 10 | 2.15 |
| K2 game-kept | 8 | 2.14 |
| K3 ticker | 12 | **2.98** |
| K3 game-kept | 12 | 2.58 |
| K4 ticker | 12 | 2.87 |
| K4 game-kept | 10 | 2.71 |

EV gain vs K1 was positive on 13 of 13 days for K2 and K3.

**Closed form, for display.** With r = posted^e, splitting a ticket of posted multiple M into K equal parts multiplies EV per $ by M^(e(1−1/K)).

| e | 100x: K2 / K3 / K4 | 500x: K2 / K3 / K4 | 1,000x: K2 / K3 / K4 |
|---|---|---|---|
| 0.09 (flattest, Dec 26) | 1.23 / 1.32 / 1.36 | 1.32 / 1.45 / 1.52 | 1.36 / 1.51 / 1.59 |
| 0.19 (Dec 26 fills) | 1.55 / 1.79 / 1.93 | 1.80 / 2.20 / 2.42 | 1.93 / 2.40 / 2.68 |
| 0.32 (December OLS) | 2.09 / 2.67 / 3.02 | 2.70 / 3.77 / 4.44 | 3.02 / 4.37 / 5.25 |

Reading:
- **The length tax is the strongest result in this family, and it survives the curve refit and Dec 26's flatter slope.** Even at e = 0.09, two half tickets beat one 500x ticket by 32% EV per $.
- **It is a cost reduction, not an edge.** Every structure stays below 1.0 EV per $ at ask − 1c. Realized return was −23% for K4 vs −96% as placed.
- **Same-game-kept splits are no better than the ticker cut** on EV, and they fail to split more often. §4's surcharge argues the other way (cross-game composition is cheaper per add), but the pooled curve cannot price composition (§3). Ranking partitions by composition needs real quotes for each part.
- **Rung structure (50–1,000x ladders) is Blaine's call.** The display shows EV per $ and P(at least one ticket wins) for K = 1..4 beside the ticket he asked for. It never changes it.

*Maya:*
1. Parts are priced on a curve, not real quotes. Below 10x the curve rests on 15–22 tickets. The §4 same-game surcharge at short bases means small same-game parts may cost more than the curve says.
2. K3 z 2.98 is the best of 6 arms. Holm across the family (about 95 looks here plus about 240 in CLA-640/670) leaves it far from the forward t ≥ 3.0 bar. And it is a replay, not a forward test.
3. Protected Picks one-miss value is still uncounted. It favours long tickets, where one miss is likely. No file states the payout rule, so this stays unmeasured.

---

## 7. Maker-flight replay (`r10_maker_flight_replay.json`)

The G670 rule (`c_obs < c_curve − 0.15 → drop`, CLA-670 report line 315) was set from GB-145's short tickets, where credit is near 1. Replayed walk-forward on December fills:

| Posted | Fills | G670 absolute rule fires | Relative 0.70 | Relative 0.50 | Median credit: observed / curve |
|---|---:|---:|---:|---:|---|
| < 30x | 22 | 1 | 0% | 0% | 0.96 / 0.91 |
| 30–300x | 63 | 8 | 7.9% | 4.8% | 0.73 / 0.68 |
| ≥ 300x | 83 | 26 | 34.9% | 22.9% | 0.44 / 0.49 |
| All | 168 | 35 (20.8%, $51.25 of stake) | | | |

The 90th percentile of |ln(credit error)| is 0.886, a factor of 2.4. Long-ticket fills are so dispersed that any reject rule would refuse a third of the tickets Blaine asks for.

**G706 change:** the quote check is display-only.
- Action is always `TAKE_BEST`.
- Tag `QUOTE_POOR` when credit < 0.70 × curve credit.
- Field `payout_shortfall_vs_curve_pct`.
- Nothing is rejected automatically.

---

## 8. CLA-670 prototype (`CLA-670_scripts/cla670_gate.py`) defects

Its own `__main__` asserts pass when executed. Line numbers refer to the file as of 07:01 AM PT Dec 28. The **T** column marks defects reproduced by a passing test in `test_cla706.py::TestG670Defects`.

| # | Defect | Where | Effect | T | G706 fix |
|---|---|---|---|---|---|
| D1 | Width test on floats: `0.93 − 0.88 > 0.05` is true | l.131 | An exactly-5c quote is REQUOTEd | ✓ | Integer cents |
| D2 | `*PROT` < 96c check keyed on `cls == "PROT_YES"` | l.119 | A *PROT YES leg labelled anything else passes at 93c (the CLA-693 defect pattern) | ✓ | Class derived from ticker + side |
| D3 | YES-prop, *PROT and player-NO-ceiling are caller flags | l.117, 121 | An unflagged unprotected YES prop passes | ✓ | `classify()` from series stem |
| D4 | Steam gate silent when `book_p_open` is missing | l.145 | No NOT_EVALUATED tag; reads as PASS (the CLA-650 pattern) | ✓ | `steam_eval` field + `STEAM_NOT_EVALUATED` tag |
| D5 | `split_ev_per_dollar` empty half: Π of empty = 1 | l.62 | A 1-leg list scores 0.5·(1 + …), with a phantom riskless half | ✓ | `ev_per_dollar` refuses empty parts |
| D6 | Phase is a caller field | l.127 | A leg past tip labelled PRE passes the live block (CLA-651/673: recompute at submit) | ✓ | Phase from `tip_epoch` vs `t`; no clock = BLOCK |
| D7 | No quote selection, though the threshold table names maker flight | — | The "best quote" half of the topic is unimplemented | ✓ | `select_best_quote` |
| D8 | Sport from a caller string; t640 uses `cbb` | l.115 | NCAAB is blocked under the wrong tag (SPORT_BLOCK) | | Sport from ticker prefix; tag `NCAAB_LIVE_EXCLUDED` |
| D9 | Injury-edition check only for `cls == PROT_YES` | l.134–137 | Other player props skip the CLA-114 freshness check | | Every player prop inside T−90 |
| D10 | Live haircut applied to p̂, though documented as shadow | l.161 vs report §6.3 | Inconsistent documentation | | Kept (conservative, only when Blaine asked), documented |
| D11 | Knots hard-coded from all of December | l.20 | In-sample curve; no refit path | | `PriceCurve.fit` walk-forward |
| D12 | `quote_age_s=None` | l.131 | TypeError crash | | None = REQUOTE |
| D13 | Absolute maker-flight 0.15 | report l.315 | Would drop 21% of fills (§7) | | Relative display tag |

---

## 9. Prototype G706 (`CLA-706_scripts/cla706_marginal_add.py`)

### 9.1 Components

| Function | Purpose | Consumers |
|---|---|---|
| `PriceCurve.fit(fills, min_n=8)` | Band medians of ln(P/A) on ln posted, edges 10/30/100/300x. Sparse bands merge upward; pool-adjacent-violators keeps ln r monotone; tail uses the last-segment slope. Falls back to CLA-670 knots with fewer than 8 fills. Fit only on fills from earlier days, refit weekly. | Builder, audit |
| `need_curve(ask, A_base, curve)` | `ask · r(A_base·ask)/r(A_base)` | Builder (per add) |
| `classify(ticker, side)` | Sport, series, player-prop flag, *PROT flag, class (PROT_YES, UNPROT_YES_PROP, PLAYER_NO, TEAM_YES, TAIL_NO) | All |
| `decide(Leg, Ctx, t)` | Per-leg shadow row: BLOCK → REQUOTE → steam → p̂ → price | Builder, audit |
| `select_best_quote(quotes, A, curve)` | Lowest price; `c_obs`, `c_curve`, `second_over_best`, tags BEST_GAP, SINGLE_MAKER, QUOTE_POOR | Builder, audit |
| `partition` / `partition_report` | K = 1..4 by ticker cut or same-game-kept; EV per $ and P(any win) | Builder display (Blaine decides) |
| `ticket_row` | One row per finished candidate ticket | Builder, pre-bet snapshot |
| `dabble_pick` / `dabble_row` | Exactly 16 legs by p̂ (one per ticker), or ABSTAIN | Dabble builder |
| `validate_row` | Type and enum check of the leg schema | Audit |

### 9.2 Gate order and thresholds (pseudocode)

```
for each candidate leg L at time t, base ticket B (ask product A_B, games G_B):
  c = classify(L.ticker, L.side); phase = LIVE if t >= tip else PRE (no tip -> BLOCK)
  BLOCK if: sport not core six | NCAAB | UNPROT_YES_PROP | PROT_YES ask < 96c | PLAYER_NO |
            Protected Picks off | safer rung capped (switch player) | LIVE and not requested by Blaine
  REQUOTE if: quote age > 300 s or None | width > 5c (integer cents) | own status changed after quote |
              player prop inside T-90 with injury edition > 900 s or unknown | book snapshot > 600 s
  steam (only if book open and now exist; else tag STEAM_NOT_EVALUATED):
      ADV = (book_now - book_open <= -0.02) and (book_now - ask <= -0.04); u = move - (mid - kalshi_mid_open)
      ADV or u <= -0.04 -> REQUOTE + HOLD one poll (no p change); u >= +0.02 -> tag STEAM_FOR
  p = tight mid; shadow p_u85 = ask - 0.04 for 80-84c; LIVE (when asked): p = mid - 0.04
  need = need_curve(ask, A_B); need_lo/need_hi = ask^(1-0.09) / ask^(1-0.415)
  if L.game in G_B: need_sg = need + 0.06, tag SAME_GAME_ADD           # shadow only
  ADD if p >= need; ADD_COSTED if 1 - p/need <= 2%; else REJECT_COST
after the ticket is built: ticket_row(...) with partition_report and select_best_quote on the RFQ quotes (display)
Dabble: dabble_pick over ADD/ADD_COSTED rows -> exactly 16 or ABSTAIN (NHL slates after goalie reports ~2:30 PM PT)
```

| Constant | Value | Basis |
|---|---|---|
| `MAX_QUOTE_AGE_S` | 300 | CLA-607/629 |
| `MAX_WIDTH_C` | 5 | CLA-125 |
| `MAX_BOOK_AGE_S` | 600 | Two missed 5M polls |
| `MAX_INJ_EDITION_AGE_S` / window | 900 s / T−90 min | CLA-114 |
| `PROT_YES_MIN_ASK` | 0.96 | Standing rule; CLA-296/648/693 |
| `TAU` | 2% | CLA-640 |
| `ADV_MOVE`, `ADV_GAP`, `U_REQUOTE`, `U_TAG_FOR` | −0.02, −0.04, −0.04, +0.02 | CLA-640/670 (REQUOTE only) |
| `U85_HAIRCUT`, `LIVE_HAIRCUT` | 0.04, 0.04 | Shadows from CLA-670 and CLA-640 L1 |
| `SG_SURCHARGE` | 0.06 | §4, shadow |
| `E_LO`, `E_HI` | 0.09, 0.415 | §2.3 |
| `QUOTE_POOR_REL`, `BEST_GAP_WARN` | 0.70, 1.05 | §7, §5 |
| `DABBLE_LEGS` | 16 | Standing rule |

### 9.3 Tests (`test_cla706.py`, 29 pass; `run_log_test_cla706.txt`)

**Curve (5).**
- CLA-670 need values: 0.910 at 30x and 0.920 at 1,000x.
- The fit recovers a synthetic power law (e = 0.2 within 0.02).
- Need is level-invariant.
- PAV monotonicity and sparse-band merge.
- Fallback with fewer than 8 fills.

**Classify (1):** 10 tickers across all six core sports, plus EPL → sport None.

**Decide (8):**
- All 9 BLOCK reasons.
- *PROT at exactly 96c passes.
- Exactly 5c width passes and 6c does not.
- Freshness REQUOTEs, including None quote age and stale injury edition.
- ADV → REQUOTE.
- Missing book → NOT_EVALUATED.
- ADD / ADD_COSTED / REJECT_COST.
- U85 and need band.
- Live haircut when requested.
- Same-game shadow.
- Every row passes `validate_row`.

**Other (8):** best quote (1), partitions (5: cut sizes, game kept together, K2 > K1 under a convex curve, empty part refused, report rows), Dabble (1: exactly 16, ABSTAIN on 15, on duplicates and on BLOCKed rows), ticket row (1).

**G670 defects (7):** D1–D7.

`shadow_demo.jsonl` holds 6 leg rows covering every action, 3 real December tickets as ticket rows, and 1 Dabble row.

---

## 10. Shadow-output schemas

### 10.1 `cla706.marginal_add_live.v3`: one JSON line per candidate-leg decision (replaces v2)

| Field | Type | Meaning |
|---|---|---|
| `schema`, `ticker`, `side`, `sport`, `cls`, `ticket_label` | str (sport may be null) | Identity; `cls` derived from the ticker |
| `t`, `tip`, `phase` | int, int/null, str | Decision epoch, start epoch, `PRE`/`LIVE`/`UNKNOWN` (recomputed) |
| `ask`, `mid`, `width_c`, `quote_age_s` | float, float, int, int/null | Kalshi quote |
| `book_p_open`, `book_p_now`, `book_age_s` | float/null, float/null, int/null | Odds API 5M, power devig |
| `u`, `adv`, `steam_eval` | float/null, bool/null, str | `EVALUATED` / `NOT_EVALUATED` |
| `A_base`, `r_hat_base`, `r_hat_with` | float | Curve meter |
| `need_curve`, `need_lo`, `need_hi`, `need_sg` | float/null | Need and its slope band; same-game shadow |
| `p_hat`, `p_hat_u85`, `p_hat_live` | float/null | Used p̂ and shadow arms |
| `cost_pct`, `cost_dollars` | float/null | `1 − p̂/need` (%), stake × cost |
| `tags` | list | e.g. `ADV`, `STEAM_FOR`, `STEAM_NOT_EVALUATED`, `U85`, `LIVE_HAIRCUT`, `SAME_GAME_ADD`, plus block and requote reasons |
| `action` | str | `ADD`, `ADD_COSTED`, `REQUOTE`, `BLOCK`, `REJECT_COST` |

### 10.2 `cla706.ticket_length.v1`: one row per finished candidate ticket

Fields:
- `ticket_label`, `n_legs`, `A`, `posted`, `r_hat`, `credit_curve`, `ev_per_dollar`, `p_win`, `same_game_share`, `stake`, `curve_n_fit`.
- `alternatives`: a list of `{K, mode, stake_each, posted[], ev_per_dollar, p_any_win}`.
- `quote_check`: `{action: TAKE_BEST|NO_QUOTE, n_quotes, best_maker, best_price, c_obs, c_curve, second_over_best, payout_shortfall_vs_curve_pct, payout_per_dollar, tags}`.

### 10.3 `cla706.dabble16.v1`

`label`, `action` (`SLIP_16` / `ABSTAIN`), `legs[16]`, `p_all`, `exp_misses`, `n_eligible` (on ABSTAIN).

### 10.4 Who reads what

- **Parlay builder:** v3 actions per add. It shows `need_band` and `need_sg`, and `ticket_length.v1` alternatives beside Blaine's requested rung (display only).
- **Dabble builder:** `dabble16.v1`. It never pads below 16 or trims above 16.
- **Pre-bet audit:** writes v3 and ticket rows into the immutable snapshot, and checks `validate_row` = [] on every leg.
- **Post-mortem** (outside the sealed window only): joins `y`, then scores `y − need_curve`, realized split vs placed, and `c_obs` vs `c_curve`.

---

## 11. Promotion criteria (all shadow or display; nothing changes a live decision without Blaine's yes)

| Gate | Shadow minimum | Promote to Blaine if |
|---|---|---|
| **G706-P** (curve meter, display; replaces G670-P) | 10 forward slates of fills | (a) Median **signed** ln error within ±0.10 in each band with 10+ tickets. The old median-absolute ≤ 10% test is unpassable (§2.1). (b) The weekly slope stays inside [0.09, 0.42], or the band is widened. |
| **G706-SG** (same-game surcharge, shadow) | A forward quote-only RFQ experiment run by Blaine/Grok (research workers may not send RFQs; never accept). Needs ≥ 40 same-game and 40 cross-game same-maker base+1 pairs on at least 3 bases, one of them ≥ 50x. | Same-maker surcharge ≥ 3c with t ≥ 3.0 on bases ≥ 50x; then `need_sg` becomes the displayed need for same-game adds |
| **G706-T** (length display; extends G670-T to K ≤ 4) | 15 slates. On each real ticket, quote-only RFQs for the K = 2 parts. | Split EV per $ above single on real quotes in each of 3 weeks, and realized split − single return day-clustered t ≥ 3.0. Blaine decides rungs. |
| **G706-Q** (best-quote display) | 50 RFQs with full quote lists | Display only; review the `QUOTE_POOR_REL` = 0.70 tag rate by band. No accept or reject automation. |
| U85, L1 live haircut, ADV REQUOTE | Unchanged from CLA-670 | Unchanged. Dec 26 gave no usable leg grades (§2.4). |

**Holdout:** Dec 27+ stays sealed. On first unseal, score G706-P bias and the K = 2..4 replay once, as pre-registered here, before any refit.

### Multiple-testing ledger (this brief)

| Test | Looks |
|---|---:|
| T1 | 4 arms × 6 bands + 2 z |
| T1b | 3 arms × 3 metrics + 2 z |
| T1c | 8 fits |
| T2 | 4 specs |
| T3 | 8 cells |
| T4 | 3 bands + 1 regression |
| T5 | 8 arms × 3 eras + 6 z |
| T7 | 2 |
| T8 | 4 thresholds × 3 bands |

That is about 95 looks, on top of about 240 in CLA-640/670. The best z (K3 vs K1 realized, 2.98) does not survive Holm across the family, and it is a replay. **Promotions: 0.**

---

## 12. Impact on each leg family

| Family | Marginal-add cost (G706) | Gate / quote | Change from CLA-670 |
|---|---|---|---|
| **`*PROT` YES star floors (96c+)** | Need 0.964–0.976 across slope regimes; 118/118 allowed-class December hits | Same-game *PROT add +6c (shadow `need_sg`); class from ticker, so no label bypass (D2) | Need is a band; same-game surcharge measured |
| **Right-tail breakouts (20–50c)** | A 30c leg needs 0.33–0.49 | No live chase | Upper end much higher than CLA-670 said; needs a real edge estimate |
| **Independent extreme tail totals / spreads (other games)** | ≈ ask + 0.7c on real quotes (§4), the cheapest add available | ADV → REQUOTE + HOLD; NOT_EVALUATED when the book open is missing | Confirmed on real quotes |
| **Same-game team legs** | ≈ ask + 6c (shadow) | Tag `SAME_GAME_ADD` | New |
| **Sub-85c legs** | U85 shadow unchanged | — | No forward data |
| **Dabble 16** | No RFQ curve; top 16 by p̂ | Exactly 16 or ABSTAIN; NHL after goalie reports | Implemented, tested |
| **Combo multiplier efficiency** | `ticket_length.v1` with K = 1..4 EV per $ and P(any win) | Best quote always; `second_over_best` logged; `QUOTE_POOR` display | Maker-flight reject removed |
| **Pre-bet / post-mortem audit** | v3 + ticket rows in the snapshot; `validate_row` | `steam_eval` distinguishes PASS from NOT_EVALUATED | New |

---

## 13. Maya's red-team summary

1. **Per-ticket price error is 20–35% under every model.** Only the slope is usable for the leg meter, and even the slope moves 2× between weeks.
2. **The Dec 26 level drop is one evening.** It shifts EV-per-$ thresholds, not the marginal need.
3. **The GB-145 surcharge rests on one 1.3x base and 8 same-game same-maker pairs.** Its size at 100x+ is unknown.
4. **The partition replay prices parts on a curve,** assumes independent legs, and omits Protected Picks one-miss value (which favours long tickets) and cash-outs.
5. **The best-quote panel is 23 RFQs, 15 of them from one day.** The maker-count regression is confounded by ticket length and placer.
6. **Dec 26 ledger grading is a selection trap** (misses always recorded, hits partly). A naive read gives a false −13 pp "finding".
7. **The NHL real-leg steam join (CLA-670 Sora item) was not built this pass.** NHL tail NO legs still have no real-leg book-move test.

---

## 14. Sora: exploration note (for `research/alpha_scanner/EXPLORATION_LOG.md`; not written there, because this brief is report-only)

- **H706-1 (for Maya): one maker sets long-ticket prices.** Maker `3bfc7aa4` was best on 6/6 GB-145 base quotes and most cross-game adds, and the second quote at 300x+ is 2.7× worse. If one maker's model drives the long end, its credit vs posted curve should be smoother than the pooled fill curve. Test: per-maker ln(P/A) on ln posted from `chosen_quote.creator_id` in December fills, walk-forward by week.
- **H706-2: the Dec 26 level drop may be an RFQ-timing effect.** Test: regress ln(P/A) on minutes-to-first-tip at RFQ time and on hour of day, using UUIDv7 order-id timestamps (CLA-407 decode) on December fills.
- **H706-3: same-game surcharge × ticket length.** If makers price base correlation, the marginal same-game surcharge should fall as base length grows. That would make same-game adds relatively cheaper on long tickets, partly offsetting the length tax. This only needs the G706-SG experiment at two base sizes.
- **Dead end:** ticket composition (same-game share, leg count, *PROT share) as a markup forecaster. It is null walk-forward and wrong out of time (§3).

---

## 15. Files (`CLA-706_scripts/`)

| Files | What |
|---|---|
| `cla706_marginal_add.py` | Prototype |
| `test_cla706.py` | 29 tests |
| `run_all.py` | Runner |
| `README.md` | Inputs and traps |
| `cla706_analysis.py`, `cla706_t1b_recency.py`, `cla706_t1c_slope.py`, `cla706_t7_dec26_forward.py`, `cla706_shadow_demo.py`, `check_fee_and_A.py` | Stages |
| `r1_curve_wf.json` … `r10_maker_flight_replay.json` | Results |
| `shadow_demo.jsonl` | Sample shadow rows |
| `run_log_*.txt` | Stage logs |
