# MR-65: Shadow validation of FBQ-237 (CoS-053) and FBQ-251 (CoS-055)

Date: 2026-12-23 (PT). Paper only. No live code, daemons, live DBs or orders were touched. SQLite was opened read-only (`odds_hist.db?mode=ro`, tip times only).
Script: `shadow_validate.py` (seed 20261223, clustered bootstrap B=2000 by date and by game; the Sharpe bootstrap uses 1000 draws). Output: `results.json`. Forward tickets: `fbq237_forward_dec2026_tickets.csv.gz`.

## Bottom line

| Item | Source verdict | Shadow verdict | Confidence |
|---|---|---|---|
| FBQ-237 late-stage Kelly hedge (commit `3ecf77970`) | DEPLOYABLE FIX | **NOT VALIDATED** | High that it is not an edge; moderate on the execution mechanics |
| FBQ-251 epistemic-gated RR vs rollover (commit `7ce176bef`) | DEPLOYABLE FIX (EDGE: False) | **NO REAL-ASK EDGE** | High |

Neither item is promoted. Nothing goes live.

---

## FBQ-237 / CoS-053: late-stage partial hedge on 20x-1000x staggered tickets

### Counterarguments first
1. **The hedge does not add expected dollars. It costs them.** The hedge price in the source is the no-vig opposite probability plus the fee, so a hedge loses the fee (plus any spread) in expectation. Recomputed on the saved test tickets (bankroll <redacted> stake $10), the realized Kelly-minus-ride difference in final wealth is:
   - F1 maker: **-$4.72** (date CI [-6.61, -3.01]); F1 taker: **-$6.36** [-8.33, -4.71].
   - F2 maker: **-$1.37** [-4.35, +1.38]; F2 taker: **-$3.10** [-5.83, -0.45].
   - Under the market probability, the expected change is -fee x contracts: -$1.79 (maker) and -$3.50 (taker) per ticket.
   - The log-wealth gain is real (+0.268 F1 maker, reproduced exactly), but it comes from log utility valuing a variance cut. It is not edge.
2. **The sample only contains tickets whose early legs already won.** Conditional on reaching the last leg, mean ride wealth is about $1,993 (F1) and $2,008 (F2) from $100. The market-implied chance of reaching that state has a median of about **1.17%** (F1) and **1.15%** (F2). From entry, the market-implied expected payout per $10 stake is **$10.00**. So the "+1.47 mean log-growth per ticket" for ride describes a ticket that is already deep in the money. It says nothing about the EV of placing the ticket. The final leg itself shows no leak: hit minus p is +0.0140 (date CI [+0.0038, +0.0250]) in F1 and -0.0033 ([-0.0184, +0.0116]) in F2. Conditioning on winners shifts the early-leg pool only slightly: the mean q of winning sides is 0.508-0.510, and the mean log-odds is 0.681-0.684 versus 0.701 for a random side.
3. **The cash constraint binds on about 98% of tickets, not all.** The share of tickets where unconstrained Kelly exceeds the affordable cap: F1 maker 98.44%, F1 taker 97.98%, F2 maker 98.23%, F2 taker 97.75%. The source text says both "binds in every cell" and "binds in all cells: False". The saved CSV `s_kelly` matches the maker fee. So "Kelly partial hedge" is effectively "spend all remaining cash on the opposite side".
4. **The hedge price is not an executable quote.** The quote-time log has 436 snapshots (Dec 2 10:18 PM PT to Dec 22 9:41 PM PT), and **all 2,731,306 rows are pregame**. There is no in-game quote archive. On real Kalshi NBA props, the opposite-side ask is above the no-vig (mid) opposite price in 100% of 757,478 side-quotes. Within 60 minutes of tip (n=72,582), the premium has median **0.5c**, mean **0.97c** (date CI [0.87c, 1.07c]), q75 1.0c and q90 1.5c. 99.2% of NBA prop market snapshots are quoted on both sides, and the median opposite-side size within 60 minutes of tip is 92 contracts.
5. **Repricing the hedge at no-vig plus that premium keeps the log-wealth gain but makes the dollar loss bigger.** With taker fees and the mean near-tip premium of 0.97c:
   - F1: dlogw +0.2502 [+0.2424, +0.2576], dollars -$7.90 [-9.77, -6.26].
   - F2: dlogw +0.2657 [+0.2533, +0.2768], dollars -$4.70 [-7.59, -2.04].
   - Even at the q90 premium of 1.5c, dlogw stays positive (F1 taker +0.2454, F2 taker +0.2607). The spread does not overturn the log-utility result. It does confirm that the hedge is a paid variance reduction.
6. **Combo positions are not hedged by buying the opposite of one leg in any recorded case.** `data/real_kalshi_combos.jsonl` has **11 close rows with result "sold"**. Every one is a sale of the combo YES position on the combo market itself, for example Dec 15: 14 contracts sold at YES $0.876, proceeds $12.1575. No record shows a hedge placed by buying the opposite side of the remaining leg. The hedge fill assumed by FBQ-237 is therefore unverified. The real exit route is a combo sale or RFQ cash-out at the combo's own bid, which this study never prices.
7. **$1 stakes.** Real stakes in the ledger have median **$1.39** (q25 $1.03, q75 $2.50; 61.7% are at or below $1.50). The FBQ-237 setup assumes spare cash equal to 9x the stake. With a $1 stake and a $10 bankroll the ratios are unchanged. If the account holds no spare cash beyond the ticket, the affordable hedge is zero. On the Dec 2026 forward slice at $1 stakes, rounding the hedge down to whole contracts changes little: 0.58% of tickets round to zero contracts, and dlogw moves by less than 0.003.

### Forward slice (F3), Dec 2026, real Kalshi quotes
- Built the same way as FBQ-237: a late NBA game with an earlier same-date game tipping at least 2.5h before it, early legs drawn from sides that won, and multiples of 20x-1000x.
- Prices are the last pregame quote-log snapshot for each ticker (median 21.4 minutes before tip). Outcomes come from `forward_tracker/results.jsonl` plus combo leg grades.
- Coverage: 11,604 of 20,424 NBA prop tickers are graded yes/no. 8,545 are ungraded and 275 are scalar.
- 27 late games on 12 dates qualify. Only 8 of them have a snapshot between the estimated hedge time (latest early tip + 150 min) and the late tip. The close quote is therefore a proxy for the hedge-moment quote.
- Result: **31,159 tickets, 26 late games, 11 dates, 6,542 distinct final legs**. Final-leg hit rate 0.4974 versus mean mid 0.4996 (hit minus mid -0.0022, date CI [-0.0045, +0.0006]).

| Scale | Fee / hedge price | dlogw Kelly-ride, date CI | $ Kelly-ride, date CI | E[$] change at mid p |
|---|---|---|---|---|
| $10 stake / $100 | taker, no-vig+fee | +0.1599 [+0.1426, +0.1743] | -$3.04 [-7.90, +1.19] | -$4.11 |
| $10 stake / $100 | taker, real opp ask+fee | +0.1509 [+0.1341, +0.1643] | **-$5.53 [-10.09, -1.91]** | -$6.54 |
| $1 stake / $10 | taker, real opp ask+fee | +0.1509 [+0.1333, +0.1646] | **-$0.55 [-0.99, -0.18]** | -$0.65 |
| $1 stake / $10 | maker, real opp ask+fee | +0.1551 [+0.1378, +0.1693] | -$0.46 [-0.93, -0.09] | -$0.56 |

The cash constraint binds on 84.6%-85.4% of forward tickets. On the forward slice the hedge again raises log-wealth and lowers expected and realized dollars once it is priced at the real opposite ask.

### Verdict: NOT VALIDATED (confidence high)
The log-wealth and Sharpe arithmetic reproduces exactly. But it is conditional on survival, it assumes spare cash of 9x the stake, it prices the hedge at a non-executable no-vig price, and it assumes a single-leg hedge order that no recorded combo exit used. On both the historical and the Dec 2026 real-quote slices, the hedge reduces expected dollars. It is a variance-management choice for someone who already holds a live high-multiple ticket and has spare cash. It is not an edge and not deployable as a fix.

---

## FBQ-251 / CoS-055: epistemic-gated round robin vs 2-stage rollover

### Counterarguments first
1. The source labels the result **DEPLOYABLE FIX** while its own gate says **EDGE: False**. Its DEPLOYABLE flag is set whenever any break-even ask surcharge is above zero (`any(delta_star > 0)`). That only says a positive historical ROI can absorb some price increase. It is not evidence of an edge.
2. **The F3 Dec 2026 real-ask check is negative in every cell.** Across all surcharges, the JSON has 144 F3 cells, of which 87 have an ROI (the rest have no eligible units), **0 have ROI >= 0**, and 0 have a date-CI lower bound above 0.
3. **The historical F1/F2 "asks" are fair-price proxies.** All 6,934 F1 and 7,448 F2 portfolio legs have `price_source = translated_main_fair`, with ask equal to fair (mean difference 0.0). They are not executable Kalshi asks and carry no spread.
4. Holm: of 1,547 tests, BH q<=0.05 holds for 832 but **Holm p<=0.05 holds for 0** (minimum Holm p 0.3093). Under family-wise control, no FBQ-251 test is significant.

### Recompute
The gate cache `research/freebuff_runs/fbq258_work/gated_legs.parquet` was built by `fbq258_build_gate.py`, which reuses the FBQ-251 gate code unchanged. Its portfolio universe matches FBQ-251 exactly (6,934 / 7,448 / 115 legs). I rebuilt every delta=0 cell with FBQ-251's own `build_units`. **The maximum absolute ROI difference from the JSON is 0.0 across all 54 cells.**

| Fold | N>= | Architecture | Units | ROI | Date CI (B=2000) | Game CI (B=2000) |
|---|---|---|---|---|---|---|
| F1 | 2 | taker_singles | 161 | +0.0317 | [+0.0249, +0.0380] | [+0.0252, +0.0378] |
| F1 | 2 | rr_c2 | 161 | +0.0643 | [+0.0513, +0.0774] | [+0.0506, +0.0776] |
| F1 | 2 | rr_c3 | 161 | +0.0978 | [+0.0752, +0.1184] | [+0.0762, +0.1185] |
| F1 | 2 | rollover_2stage | 56 | +3.1099 | [-0.1624, +6.8309] | [-0.1978, +6.9117] |
| F2 | 2 | taker_singles | 159 | +0.0327 | [+0.0261, +0.0387] | [+0.0266, +0.0385] |
| F2 | 2 | rr_c2 | 159 | +0.0667 | [+0.0536, +0.0791] | [+0.0533, +0.0795] |
| F2 | 2 | rr_c3 | 159 | +0.1021 | [+0.0820, +0.1207] | [+0.0826, +0.1217] |
| F2 | 2 | rollover_2stage | 67 | +5.0903 | [+1.6208, +9.1883] | [+1.6508, +8.9236] |
| F3 | 2 | taker_singles | 12 | **-0.0249** | [-0.1130, +0.0463] | [-0.1166, +0.0462] |
| F3 | 2 | rr_c2 | 12 | **-0.0430** | [-0.2171, +0.0904] | [-0.2236, +0.0897] |
| F3 | 2 | rr_c3 | 11 | **-0.0802** | [-0.3218, +0.1179] | [-0.3191, +0.1225] |
| F3 | 3 | taker_singles | 11 | -0.0345 | [-0.1283, +0.0407] | [-0.1324, +0.0389] |
| F3 | 3 | rr_c2 | 11 | -0.0622 | [-0.2379, +0.0793] | [-0.2445, +0.0846] |
| F3 | 4 | taker_singles | 8 | -0.0782 | [-0.2036, +0.0082] | [-0.1980, +0.0090] |
| F3 | 4 | rr_c2 | 8 | -0.1494 | [-0.3564, +0.0164] | [-0.3634, +0.0042] |
| F3 | 4 | rr_c3 | 8 | -0.2101 | [-0.4710, +0.0094] | [-0.4782, +0.0150] |
| F3 | 4 | rollover_2stage | 1 | -1.0000 | [-1.0000, -1.0000] | [-1.0000, -1.0000] |

The N>=3 and N>=4 rows for F1/F2 equal the N>=2 rows, because every F1/F2 date already has at least 4 accepted legs. F3 rollover has no units at N>=2 or N>=3. The portfolio legs hit 95.57% (F1) and 95.54% (F2) against a mean proxy ask of about 0.916, but only **90.43%** against a mean real ask of 0.9146 in F3.

Game clustering note: each FBQ-251 unit is a whole slate with many games (about 16-17 legs per game in F1/F2), so the "game" cluster is keyed on the slate's first gid. It is effectively a date cluster. The date CI is the meaningful one.

### Combo haircut
- The FBQ-251 code prices RR tickets as `prod(ask_eff + fee)` and labels this "staggered per-leg execution; no RFQ combo haircut". On Kalshi, a 2- or 3-leg parlay is normally an RFQ combo. Legs bought as separate singles cannot pay a parlay unless the stake is manually rolled leg to leg, and the staggered timing needed for that is not modelled. So whether the haircut applies depends on execution, and I report both cases.
- The ~60% CoS-052 retention (mean 0.6014, median 0.5843, n=255) is dominated by long combos: 163 of the 255 fills have 26+ legs. The 2-3 leg bucket has **n=1** (0.9854), and 4-5 legs has n=3 (median 0.9524). Applying 60% to 2-3 leg RRs is not supported by the leg-count breakdown. It is shown only as a worst case.
- Break-even retention for the historical RR ROI: F1 rr_c2 0.9396, F1 rr_c3 0.9109, F2 rr_c2 0.9375, F2 rr_c3 0.9074. F3 break-even values are above 1, meaning F3 is already negative with no haircut.

| Retention applied | F1 rr_c2 | F1 rr_c3 | F2 rr_c2 | F2 rr_c3 | F3 N>=2 rr_c2 |
|---|---|---|---|---|---|
| none (staggered singles) | +0.0643 | +0.0978 | +0.0667 | +0.1021 | -0.0430 |
| 0.9854 (2-3 leg bucket, n=1) | +0.0488 [+0.0349, +0.0622] | +0.0818 | +0.0511 | +0.0860 | -0.0569 |
| 0.9524 (4-5 leg bucket, n=3) | +0.0136 [+0.0003, +0.0269] | +0.0455 | +0.0159 | +0.0496 | -0.0885 |
| FBQ-233 multiple buckets | +0.0147 | +0.0466 | +0.0170 | +0.0508 | -0.0876 |
| 0.5843 (overall median) | -0.3781 | -0.3586 | -0.3767 | -0.3560 | -0.4408 |

The historical RR results survive only small haircuts and only on proxy prices. F3 is negative under every scenario. Rollover stage tickets have a median of 18-23 legs, so if a rollover stage is placed as a combo RFQ, the 17-25 leg retention (median 0.5844) would apply. That was not simulated, because F3 rollover has only 1 unit.

### Verdict: NO REAL-ASK EDGE (confidence high)
The reported numbers reproduce exactly. Every real-ask F3 cell is negative, the historical positives rest on translated fair prices, Holm passes nothing, and the DEPLOYABLE FIX label contradicts the report's own EDGE: False.

---

## Data gaps that block a full real-quote test
- **No in-game Kalshi quote archive.** The quote-time log is 100% pregame, so opposite-side asks at a hedge moment after the late tip cannot be observed. The forward hedge uses the last pregame snapshot (about 21 minutes before tip) as a proxy.
- **Combo cash-out pricing is not logged over time.** The 11 recorded combo sales are fills only, with no bid history, so the real combo exit price at the hedge moment cannot be compared with a single-leg opposite hedge.
- 8,545 of 20,424 Dec 2026 NBA prop tickers have no grade, so forward ticket legs are limited to graded tickers.
- The 2-3 leg RFQ retention rests on n=1 fill, so the combo haircut for RR-sized tickets is essentially unmeasured.
- F3 rollover has 0-1 units, so it cannot be evaluated.
