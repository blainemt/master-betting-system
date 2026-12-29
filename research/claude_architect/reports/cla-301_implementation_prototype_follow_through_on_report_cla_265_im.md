# CLA-301 — Follow-through on CLA-265: RFQ multiplier shadow feed, executed and tested forward

Chief Quant & Pre-Live Auditor, 2026-12-27 (2:17–2:42 PM PT). Scope: NBA, NFL, NHL, NCAAB, NCAAF, MLB.
Research prototype only. Nothing here placed a bet, sent an RFQ, opened a database, edited production code or changed a file outside `CLA-301_scripts/` and this report.

## 1. Executive summary

1. **The CLA-265 Python port now runs.** Unmodified, it passes its selftest and all 23 of its unit tests. A Python re-run of its RFQ replay, quote-curve walk-forward and leg-calibration backtest matches the `jq` results (40 of 40 RFQ rows, all 16 daily curve fits, Brier values to four decimals).
2. **Version 2 of the prototype is saved beside this report and was executed end to end** (18 new tests pass). It reads prewarm-pool and receipt legs directly, looks up the standard twin of each `*PROT` leg, and writes leg and ticket shadow rows for today's 23 placed tickets.
3. **Forward test of the frozen price rules on today's 23 pre-game fills:** the product of asks misses by 1.17 log units, the CLA-265 curve by 0.31, and a one-parameter dollar floor (price = product + $0.00144) by 0.25. The floor rule is now the primary payout estimate in the shadow feed.
4. **YES-heavy tickets hit a price floor near $0.0019 per contract.** Six protected tickets posted between 3,001x and 38,301x all filled at 500–625x. `D27_PROT_A_1000X` (73 legs) paid exactly what `D27_PROT_A_500X` (68 legs) paid; `D27_PROT_B_1000X` paid less than `D27_PROT_B_500X`. Under that floor a 1,000x rung cannot be reached at any leg count (one all-YES NBA ticket placed 74 minutes before the first start did fill at 1,111x).
5. **Three of four all-NO tickets (posted 119x–538x) filled at or slightly better than the product of asks**; the fourth, posted 2,853x, filled at 2,000x. That contradicts 14 earlier all-NO fills and a walk-forward test on 198 earlier fills, so it is an unconfirmed lead, not a rule.
6. **Leg probability:** a third of the legs on today's "90c floor" tickets have a mid below 90%. Protected YES floors were priced within a cent of their standard twins (58 matched pairs, mean gap 0.2c).
7. **A sealed forecast for today's 450 placed legs and 23 tickets is on disk** (expected winning tickets: 0.09 at asks, 0.04 at mids, 0.02 with the protected haircut). No Dec 27 result was opened.
8. **Nothing here is ready to change a live ticket.** The dollar-floor payout estimate and the per-leg mid are proposed as read-only fields for the pre-bet audit; every ticket-construction idea stays shadow and needs Blaine's yes.

## 2. What CLA-265 left open, and where each item stands

| CLA-265 open item | Status after this brief |
|---|---|
| Python port and tests never executed | Executed. 23 of 23 tests pass unmodified; no defect in any tested path |
| Stage A port checked on three synthetic RFQs only | Run on the 40 saved RFQs: zero field mismatches against the `jq` output |
| Stage B existed in `jq` only | Ported in full; reproduces every summary number and all 16 daily fits |
| P0: placement records store asks but no bids | Met from Dec 27: all 23 receipts carry a bid on every leg (`research/live_snipe/fast_parlay_placer.py:332`). 25 of the 34 receipts dated Dec 26 have bids |
| P1: is the mid the right probability on placed legs? | First look on Dec 26 (136 legs): cannot separate ask from mid. Sealed Dec 27 forecast written |
| P3: curve + anchor for the dollar payout, needs 30 pre-game fills | 23 of 30 in. Curve + anchor 0.263 (bar is 0.25). The dollar floor does slightly better |
| Leg pool had no `*PROT` quotes and no game-level legs | Today's receipts supply both: 251 protected YES floors, 74 protected-series NO legs and 125 team legs (396 NBA, 49 NFL, 5 NHL; no NCAAB) |
| "Protected Picks" collection ambiguity | Still open. Receipts name the collection `KXMVESPORTSMULTIGAMEEXTENDED-R`; what the suffix means is not verified |

## 3. Data, method and leakage controls

| Source | Rows | Use |
|---|---|---|
| `CLA-265_scripts/` (port, tests, fixtures, `jq` outputs) | 13 leg + 3 ticket fixtures | Parity |
| `research/discovery/gb145_rfq_experiments/rfq_round{1,2}_results.json` | 40 RFQs | Stage A parity |
| `CLA-079_scripts/obs.jsonl` | 672 rows; stage B uses 409 on 21 days to Dec 26 | Stage B parity; history check on 198 pre-game fills at 50x+ |
| `CLA-182_scripts/panel.jsonl`, `CLA-174_scripts/panel_dec26.jsonl` | 32,365 graded tracked legs, 22 dates | Leg reliability in Python |
| `data/real_bets/2026-12-2{5,6,7}_*.json` | 59 placed tickets | Placement-time quotes, fill price, stake, contracts |
| `research/forward_tracker/log.jsonl`, 12:00 PM PT slot | 641 legs logged before any start | Standard-series twin quotes |
| `CLA-175_scripts/tl.jsonl` | Dec 26 leg outcomes | Dec 26 placed-leg check |

- **Dec 27 is used for prices only.** `extract_receipts.py` copies a whitelist of placement fields (leg quotes, fill price, contracts, fee). No settlement, grade or score for a Dec 27 game was read. A fill price is known the second the ticket is placed.
- **The price rules tested on Dec 27 were frozen through Dec 26** by CLA-265 (`stage_b_curve_wf.json`, key `final`). Three further variants were built after seeing the day; they are marked post hoc everywhere and logged in the ledger.
- **History checks are chronological walk-forward:** each test day uses earlier days only.
- **All 23 Dec 27 tickets were pre-game:** every leg's start was after placement (4 to 81 minutes to the first start).
- Python ran in this session (`python3 -B -I`). Nothing in `CLA-265_scripts/` was written to.

## 4. Results

### 4.1 The CLA-265 port, executed

| Check | Result |
|---|---|
| `rfq_multiplier_shadow.py selftest`, as written | 16 checked, 0 mismatches |
| `test_rfq_multiplier_shadow.py`, as written | 23 run, 0 failures, 0 errors |
| Stage A on the real RFQ files, Python against `stage_a_rfq_obs.jsonl` | 40 rows, 0 field mismatches at 1e-9 (the port omits `graded_y` by design) |
| Stage B walk-forward, Python against `stage_b_curve_wf.json` | 409 rows, 255 test rows on 16 days; errors 0.547 / 0.286 / 0.279 / 0.219 / 0.220; all daily and final fits equal |
| Leg reliability (CLA-265 section 4.4) | 32,365 rows; selected NBA + NHL n 3,969, mid 92.9%, hit 93.1%; walk-forward Brier at ask 90c+ 0.0652 (ask), 0.0635 (mid), 0.0656 (min), 0.0635 (mid + offset), n 9,796 |

Small differences from the CLA-265 text, none of which changes a conclusion:

- Its stage A table counted all 34 variants in the class rows. In scope there are 11 and 7 independent variants (not 13 and 9); the medians are unchanged (0.0022, 0.0020, 0.0639, 0.0547).
- The `L1_INEFF` shortfall at ask 90c+ is −4.5 pp with a date-clustered SE of 1.5 in my run (CLA-265 printed 1.1). z is −3.0.
- The 96%+ reliability band has 410 rows here against 416; the all-legs offset Brier is 0.1271 against 0.1273.

Defects and gaps found by reading and by new tests (none sits in a path the old tests covered):

| # | Where | Problem | Fix in v2 |
|---|---|---|---|
| D1 | `CLA-265_scripts/rfq_multiplier_shadow.py:94` | In-play test compares ISO strings. A leg logged 5:00 PM PT against a start of `00:30+00:00` (4:30 PM PT) is not flagged. The tracker pool hid this because both stamps were Pacific | Instants (`rfq_shadow_v2.py:66`); test `test_in_play_is_detected_across_utc_offsets_where_v1_misses_it` |
| D2 | same file, line 127 | `slate` is the first ten characters of the start, so a 7 PM PT game stamped in UTC lands on the next day | Pacific date of the start |
| D3 | same file, line 130 | Game-leg unit is series + event, so NO on each side of one spread is a same-unit pair and fails the ticket | Unit is series-event-team (`rfq_shadow_v2.py:107`) |
| D4 | port | No adapter for pool or receipt legs; no twin lookup; stage B only as two helpers | `leg_from_pool`, `build_twin_lookup`, `curve_walk_forward` |

### 4.2 Forward test: frozen price rules against today's 23 pre-game fills

Error is `|ln(predicted price) − ln(fill price)|` before the fee; 0.10 is about 10% of the multiple. Bias is positive when the ticket paid more than predicted.

| Ticket family | n | Posted range | Product | CLA-265 curve | Dollar floor $0.00144 | Curve + same-day anchor | Floor + same-day anchor |
|---|---|---|---|---|---|---|---|
| Protected mixed (`D27_PROT_A/B/C90`) | 15 | 68x – 38,301x | 1.485 | 0.251 | **0.145** | 0.163 | 0.109 |
| All-YES NBA (`D27_NBA_YES90`) | 4 | 177x – 6,167x | 0.987 | **0.166** | 0.243 | 0.308 | 0.293 |
| All-NO NBA (`D27_NBA_NO90`) | 4 | 119x – 2,853x | **0.146** | 0.645 | 0.647 | 0.591 | 0.692 |
| **All** | **23** | | 1.166 | 0.305 | **0.250** | 0.263 | 0.242 |
| Bias, all | | | −1.146 | +0.007 | +0.056 | +0.029 | +0.078 |

By posted region: 20–300x (9 tickets) 0.185 / 0.150 / 0.124; 300–3,000x (7) 0.682 / 0.318 / 0.401; above 3,000x (7) 2.909 / 0.491 / 0.259.

- The product rule is as wrong as it was in the fit sample (0.547 there).
- The curve holds below 3,000x and fails above: on the seven tickets posted past 3,000x it predicted 700–1,110x. The six protected ones filled at 500–625x; the all-YES NBA one filled at 1,111x.
- The dollar floor is the better frozen rule overall and by a wide margin above 3,000x. It has one parameter and no knots.
- Neither rule describes the all-NO tickets (section 4.4).
- CLA-265's P3 bar was 0.25 mean error with bias inside ±0.10 on 30 pre-game fills. With 23 in: curve + anchor 0.263, floor 0.250, floor + anchor 0.242.

Post hoc variants (built after seeing the day, shadow only): a same-day dollar floor learned from earlier fills that day 0.224; the same by side family 0.142; a switch that uses the product for NO-heavy tickets 0.162.

### 4.3 What the price floor did to today's ladder

Price minus product, dollars per contract: protected tickets median **$0.00187** (range 0.00127–0.00334); all-YES NBA median $0.00120 (0.00074–0.00187); all-NO NBA median −$0.00017. The frozen value was $0.00144. On Dec 26 the eight all-YES protected tickets posted above 100x paid $0.0003–0.0012 over the product (median $0.0007), so the level moves by day. Those receipts carry no start times, so their pre-game status is not verified. Fill prices sit on a $0.0001 grid: at a price of $0.0019 one step is about 5% of the multiple.

"Return per $1" is all-in payout multiple × the chance every leg hits, with that chance taken three ways. It is a forecast from placement quotes, not a result.

| Ticket | Legs | Posted | Filled (gross) | All-in | Return per $1 at asks | at mids | at `p_hit` |
|---|---|---|---|---|---|---|---|
| `PROT_A_50X` | 39 | 70x | 58.8x | 55.0x | $0.79 | $0.43 | $0.23 |
| `PROT_A_100X` | 45 | 144x | 107.5x | 100.6x | $0.70 | $0.32 | $0.16 |
| `PROT_A_250X` | 59 | 557x | 256.4x | 239.7x | $0.43 | $0.15 | $0.06 |
| `PROT_A_500X` | 68 | 5,007x | 526.3x | 491.9x | $0.10 | $0.03 | $0.01 |
| `PROT_A_1000X` | 73 | 38,301x | 526.3x | 491.9x | $0.01 | $0.00 | $0.00 |
| `PROT_B_50X` | 38 | 68x | 62.5x | 58.5x | $0.86 | $0.48 | $0.26 |
| `PROT_B_100X` | 45 | 158x | 125.0x | 116.9x | $0.74 | $0.37 | $0.16 |
| `PROT_B_250X` | 56 | 537x | 263.2x | 246.0x | $0.46 | $0.19 | $0.07 |
| `PROT_B_500X` | 76 | 3,001x | 625.0x | 584.2x | $0.20 | $0.04 | $0.01 |
| `PROT_B_1000X` | 88 | 33,979x | 526.3x | 491.9x | $0.01 | $0.00 | $0.00 |
| `PROT_C90_50X` | 46 | 68x | 55.6x | 52.0x | $0.76 | $0.39 | $0.19 |
| `PROT_C90_100X` | 57 | 154x | 109.9x | 102.8x | $0.67 | $0.29 | $0.11 |
| `PROT_C90_250X` | 77 | 651x | 285.7x | 267.1x | $0.41 | $0.12 | $0.03 |
| `PROT_C90_500X` | 116 | 7,385x | 500.0x | 467.3x | $0.06 | $0.01 | $0.00 |
| `PROT_C90_1000X` | 124 | 21,195x | 526.3x | 491.9x | $0.02 | $0.00 | $0.00 |
| `NBA_YES90_100X` | 77 | 177x | 142.9x | 133.6x | $0.75 | $0.23 | $0.06 |
| `NBA_YES90_250X` | 97 | 886x | 333.3x | 311.6x | $0.35 | $0.09 | $0.02 |
| `NBA_YES90_500X` | 110 | 1,787x | 625.0x | 584.2x | $0.33 | $0.07 | $0.01 |
| `NBA_YES90_1000X` | 129 | 6,167x | 1,111.1x | 1,038.5x | $0.17 | $0.02 | $0.00 |
| `NBA_NO90_100X` | 49 | 119x | 128.2x | 119.9x | $1.01 | $0.55 | $0.55 |
| `NBA_NO90_250X` | 59 | 295x | 312.5x | 292.1x | $0.99 | $0.49 | $0.49 |
| `NBA_NO90_500X` | 73 | 538x | 588.2x | 549.8x | $1.02 | $0.39 | $0.39 |
| `NBA_NO90_1000X` | 88 | 2,853x | 2,000.0x | 1,869.2x | $0.66 | $0.21 | $0.21 |

- **Legs past the floor bought nothing.** `PROT_A_1000X` has five more legs than `PROT_A_500X` and the same payout ($1,190.47 on $2.42); at asks its chance of cashing is 13% of the shorter ticket's. `PROT_B_1000X` (88 legs) filled at 526x while `PROT_B_500X` (76 legs) filled at 625x: more legs, lower payout.
- **No "1000X" protected ticket got past 526x.** At a floor of $0.0019 the ceiling is 1 / 0.0019 = 526x gross; that is the number all three hit.
- **By rung, across the 23 tickets ($68.73 staked, $27,769.54 maximum payout):**

| Rung | Tickets | Staked | Expected payout at asks | at mids | at `p_hit` |
|---|---|---|---|---|---|
| 50X | 3 | $8.47 | $6.75 | $3.62 | $1.89 |
| 100X | 5 | $15.42 | $12.04 | $5.43 | $3.30 |
| 250X | 5 | $15.24 | $8.20 | $3.23 | $2.15 |
| 500X | 5 | $14.88 | $5.43 | $1.74 | $1.39 |
| 1000X | 5 | $14.72 | $2.76 | $0.74 | $0.66 |
| **All** | **23** | **$68.73** | **$35.18** | **$14.75** | **$9.39** |

Even if every leg were exactly as likely as its ask, the 500X and 1000X rungs were priced to return 37 and 19 cents on the dollar: $8.19 on $29.60 staked. At mids the whole slate returns 21 cents per dollar.

**Leg budget under the floor rule** (legs at a 90c ask and an 89% mid; "return" is gross multiple × survival at the mid, before the fee):

| Target gross multiple | Floor $0.0007 (Dec 26 median) | Floor $0.00144 (frozen) | Floor $0.0019 (today, protected) |
|---|---|---|---|
| 50x | post 52x, 38 legs, return $0.60 | 54x, 38 legs, $0.60 | 55x, 39 legs, $0.53 |
| 100x | 108x, 45 legs, $0.53 | 117x, 46 legs, $0.47 | 123x, 46 legs, $0.47 |
| 250x | 303x, 55 legs, $0.41 | 391x, 57 legs, $0.33 | 476x, 59 legs, $0.26 |
| 500x | 769x, 64 legs, $0.29 | 1,801x, 72 legs, $0.11 | 10,000x, 88 legs, $0.02 |
| 1,000x | 3,333x, 77 legs, $0.13 | unreachable (ceiling 692x) | unreachable (ceiling 526x) |

The observed protected 250X tickets posted 537–651x for 256–286x, in line with the right-hand column.

**The marginal-leg test this gives the audit.** Under `price = A + f` the share of an added leg's ask that reaches the price is `credit = A / (A + f)`, and the leg pays for itself only if its true hit probability exceeds `ask ^ credit`. At 144x posted (credit 0.83) a 90c leg needs 91.6%; at 557x (0.55) it needs 94.3%; at 5,007x (0.12) it needs 98.7%. Protected YES floors have hit about 5 pp *below* their ask on placed tickets (CLA-265 section 4.5). This replaces CLA-265's fixed 300x knot with a continuous number; the flag `PRICE_FLOOR_BINDING` fires when credit falls below one half (posted above about 690x).

### 4.4 Side composition: the all-NO result, and why it is only a lead

The cleanest comparison of the day: `NBA_NO90` and `NBA_YES90` were placed five minutes apart on the same 11 NBA games, 74–81 minutes before the first start.

| | Legs | Price minus product | Filled ÷ posted |
|---|---|---|---|
| All-NO, 100X / 250X / 500X / 1000X | 49 / 59 / 73 / 88 | −$0.0006 / −$0.0002 / −$0.0002 / +$0.0001 | 1.08 / 1.06 / 1.09 / 0.70 |
| All-YES, 100X / 250X / 500X / 1000X | 77 / 97 / 110 / 129 | +$0.0014 / +$0.0019 / +$0.0010 / +$0.0007 | 0.81 / 0.38 / 0.35 / 0.18 |

Three all-NO tickets filled slightly *better* than the product of asks (between the ask product and the mid product).

History says not to trust this yet:

- 14 earlier pre-game all-NO fills at 50x+ (four days, Nov 29 – Dec 17) filled at 0.44–0.77 of posted. None reached the product.
- On 198 pre-game fills at 50x+ through Dec 26, the median price-minus-product at 300–3,000x was $0.00092 for YES-heavy tickets (n 40) and $0.00082 for NO-heavy ones (n 56).
- Walk-forward on those fills (162 test fills, 14 days): error 0.698 for the product, 0.321 for one pooled floor, **0.362 for a floor fitted by side** (day-level t −2.27 against the split). CLA-079 reached the same verdict on side composition.

What differs today, any of which could be the cause: the NO player legs are on `*PROT` series where earlier all-NO tickets used standard series; the receipts name the collection `KXMVESPORTSMULTIGAMEEXTENDED-R` (earlier receipts do not record a collection, so this cannot be compared); and the NO legs sit in a narrow ask band (10th–90th percentile 88–93c across the day's 151 NO legs). Four tickets from one afternoon cannot separate these.

This is a statement about price credit only. It is not a recommendation to add player NO ceilings; the standing order on NO ceiling traps is Blaine's to change.

A second untested candidate: all 15 protected tickets were placed 4–19 minutes before the first leg's start and paid the highest floor ($0.0019); the eight NBA tickets were placed 74–81 minutes out. That is confounded with composition (v2 flags it as `FIRST_START_WITHIN_30M`, information only).

### 4.5 Leg probability

**Reliability backtest, reproduced in Python** (tracked legs, last pre-start quote, Dec 3–26; SE clustered by date):

| Segment | n | Dates | Ask | Mid | Hit | Hit − mid (SE) | Brier ask | Brier mid | Brier min(model, mid) |
|---|---|---|---|---|---|---|---|---|---|
| All legs | 32,365 | 22 | 84.3% | 82.8% | 83.3% | +0.5 (0.2) | 0.1282 | 0.1270 | 0.1282 |
| Ask 90c+ | 12,579 | 22 | 94.4% | 92.5% | 92.9% | +0.4 (0.2) | 0.0663 | 0.0642 | 0.0663 |
| Tight, mid 90%+, NBA + NHL | 3,969 | 19 | 93.7% | 92.9% | 93.1% | +0.3 (0.4) | 0.0640 | 0.0639 | 0.0639 |
| Tight, mid 90%+, NCAAB | 4,181 | 20 | 94.5% | 93.4% | 93.5% | +0.2 (0.4) | 0.0599 | 0.0598 | 0.0641 |
| Walk-forward from Dec 8, ask 90c+ | 9,796 | 17 | 94.4% | 92.5% | 93.0% | +0.5 (0.2) | 0.0652 | 0.0635 | 0.0656 |
| `L1_INEFF`, ask 90c+ | 2,646 | 21 | 97.5% | 92.2% | 93.0% | +0.8 (0.7) | 0.0664 | 0.0566 | 0.0588 |

Reliability of the mid on tight NBA + NHL quotes: 80–85% band hit 82.1% against 82.5% (n 2,970); 85–90% 88.4 against 87.4 (3,622); 90–93% 92.1 against 91.5 (2,364); 93–96% 94.0 against 94.3 (1,195); 96%+ 96.3 against 96.5 (410). A learned offset on the mid adds nothing (0.0635 either way). CLA-265's reading stands: the mid is the leg probability, `min(model, mid)` is a gate value.

**Placed legs with stored bids, Dec 26** (first test of P1 on real tickets; SE clustered by game):

| Group | Legs | Games | Ask | Mid | Hit | Hit − ask (SE) | Hit − mid (SE) | Brier ask | Brier mid |
|---|---|---|---|---|---|---|---|---|---|
| Daytime tickets, all | 136 | 17 | 85.5% | 84.7% | 86.0% | +0.5 (2.9) | +1.3 (2.9) | 0.1158 | 0.1164 |
| …NO legs | 106 | 17 | 85.8% | 84.9% | 87.7% | +2.0 (2.6) | +2.8 (2.6) | 0.1035 | 0.1044 |
| …YES legs | 30 | 8 | 84.6% | 83.9% | 80.0% | −4.6 (8.7) | −3.9 (8.5) | 0.1596 | 0.1590 |
| Late tickets (in play) | 42 | 4 | 81.6% | 79.8% | 81.0% | −0.7 (4.1) | +1.2 (3.6) | 0.1342 | 0.1321 |

One day and 136 legs cannot separate two forecasts 0.8 pp apart. The daytime receipts carry no start time, so their pre-game status is taken from placement between 9:16 AM and 1:56 PM PT, not verified leg by leg.

**Today's 450 unique placed legs** (placement quotes; no outcome):

| Class | Legs | Mean ask | Mean mid | Mean `p_hit` | Mean width |
|---|---|---|---|---|---|
| Protected YES floors | 251 | 91.1% | 89.4% | 87.5% | 3.4c |
| Protected-series NO legs | 74 | 91.5% | 90.0% | 90.0% | 3.0c |
| Team NO (spreads, totals) | 77 | 90.2% | 89.5% | 89.5% | 1.4c |
| Team YES | 48 | 91.1% | 90.2% | 90.2% | 1.8c |
| **All** | **450** | **91.0%** | **89.6%** | **88.6%** | 2.8c |

- **A 90c ask is not a 90% leg.** On the 13 tickets built on a 90c floor there are 324 unique legs, all with ask 90c or higher; 215 (66%) have a mid of 90% or higher and 180 (56%) have `p_hit` of 90% or higher. Protected floors carry the widest quotes on the slate.
- **Protected and standard twins are priced alike.** 58 of the 251 protected YES floors had a standard-series quote for the same player and rung in the noon tracker slot (the slot covers NBA and NHL only, so none of the 41 NFL floors could match). Protected mid minus twin mid: mean +0.23c, median 0.0c, 10th–90th percentile −0.5c to +1.0c. So `min(mid, twin mid)` barely moves a leg, while the 193 legs without a twin take the 4c class haircut (about 2.3c below their mid). The two branches are not consistent with each other, and the sealed forecast below records both the mid and `p_hit` so the next brief can choose on results.
- If the twin gap is this small, the 5 pp shortfall of protected floors on placed tickets is more likely which legs get picked than the protected market itself. Hypothesis, not tested here.
- No YES player prop on any of the 23 tickets is on a standard series: zero `SWAP_TO_PROT` rows.

### 4.6 Sealed forecast for Dec 27

`CLA-301_scripts/sealed_forecast_2026-12-27.json`, sha256 `385afeca02a3cde662ee6143d1af92dabc510396e5dafb06fe08d9b06c588718`. Written from placement-time receipt quotes and the noon tracker slot. Some Dec 27 games had started by the time it was written; no result was read.

| | Legs | Expected hits at ask | at mid | at `p_hit` |
|---|---|---|---|---|
| Protected YES floors | 251 | 228.6 (91.1%) | 224.3 (89.4%) | 219.7 (87.5%) |
| Protected-series NO | 74 | 67.7 | 66.6 | 66.6 |
| Team NO | 77 | 69.5 | 68.9 | 68.9 |
| Team YES | 48 | 43.7 | 43.3 | 43.3 |
| All | 450 | 409.5 | 403.1 | 398.5 |
| Winning tickets of 23 | | 0.091 | 0.044 | 0.025 |

A fourth reference for the protected floors: the historical shortfall of 5.4 pp below ask implies about 215 hits. Scoring rule, for whichever brief is cleared to open Dec 27 results: hit rate and Brier of ask, mid and `p_hit` by class on unique legs, clustered by game; expected against realised misses per ticket.

## 5. Feature definitions and thresholds (v2)

Unchanged from CLA-265 unless listed. `A` = product of side asks; `f` = dollar floor.

| Feature | Definition | Threshold / source |
|---|---|---|
| `mins_to_start` | (start − quote time) in minutes, both parsed as instants | `IN_PLAY` at ≤ 0; `STARTS_WITHIN_30M` below 30 (information only); `START_UNKNOWN` when no start |
| `twin_ticker`, `twin_mid` | Series with the `PROT` suffix removed, same event, player and rung; YES mid of that market (1 − NO mid if only the NO side is quoted) | Quote must have a bid |
| `prot_premium` | Protected mid − twin mid | Descriptive |
| `p_hit` | Mid; protected YES floor: `min(mid, twin_mid)`, else `min(mid, ask − 0.04)`; no bid: ask − 0.01 | Haircut 4c inherited from CLA-265; under test in 4.6 |
| `leg_class` | `PROT_YES_FLOOR`, `PROT_NO`, `STD_YES_PROP`, `NO_CEILING`, `TEAM_YES`, `TEAM_NO` | |
| `unit` | Player code; for game legs series-event-team | One leg per unit; a second one sets `SAME_UNIT_PAIR` |
| Price, product rule | `A × 1.002` | Below 20x posted |
| Price, floor rule (primary) | `A × 1.002` if `A ≥ 0.05`, else `A + f` | `f` = $0.00144 frozen through Dec 26 |
| Price, curve (secondary) | CLA-265 regional line | Unchanged constants |
| `floor_credit` | `A / (A + f)`; 1 below 20x posted | `PRICE_FLOOR_BINDING` below 0.5 |
| `breakeven_p_floor` | `ask ^ floor_credit` per leg | A leg whose `p_hit` is lower costs more survival than it buys |
| `floor_anchor` | `(f_prior + Σ earlier same-day (price − product)) / (1 + n)` | Post hoc; shadow only |
| `yes_share`, `n_prot_yes`, `max_per_game`, `mins_to_first_start` | Ticket composition | `FIRST_START_WITHIN_30M` is information only |

Core of the pricing and marginal-leg logic (`rfq_shadow_v2.py:250-272`):

```python
FLOOR_F = 0.0014448845436420051        # dollars per contract, frozen through 2026-12-26
def price_floor(A, f=FLOOR_F):
    return min(A * 1.002, 0.999) if A >= 0.05 else min(A + max(f, 0.0), 0.999)
def floor_credit(A, f=FLOOR_F):
    return 1.0 if A >= 0.05 else A / (A + max(f, 0.0))
# per leg on a ticket: breakeven_p_floor = ask ** floor_credit(A)
```

Ticket verdict: `FAIL` on `SAME_UNIT_PAIR`, `HAS_EXCLUDED_LEG` or `NEEDS_PROT_SWAP`; `REVIEW` on `HAS_NEAR_CERTAIN_LEG`, `HAS_L1_LEG`, `STOP_ADDING_LEGS` or `PRICE_FLOOR_BINDING`; else `PASS`. No rule tightens a rung or drops `*PROT`; when a unit is capped the builder switches player.

## 6. Shadow-output schema

JSON Lines under `research/claude_architect/reports/CLA-301_scripts/`. Every row has `schema`, `feed` (`GB145-3`), `scope`, `shadow_only: true`, `as_of`.

**Leg rows, `cla301.rfq_leg.v2`, 41 keys:** the 36 keys of `cla265.rfq_leg.v1` with the same meaning (`sport, game_id, teams, tip, slate, ticker, side, leg, unit, ladder, player, market, thr, is_prot, ask, bid, mid, width, cal_p, p_hit, p_hit_src, p_gate, kappa_mid, leg_u, surv_cost, breakeven_p{r1..r4}, eff{r1..r4}, flags, label, kalshi_action, dabble_action` and the five header keys) plus `leg_class`, `twin_ticker`, `twin_mid`, `prot_premium`, `mins_to_start`. A v1 reader keeps working: on the 13 v1 fixtures every v1 key matches except `schema` and the game-leg `unit`.

**Ticket rows, `cla301.rfq_ticket.v2`, 40 keys:** the 29 v1 keys plus `price_primary`, `price_models {product, curve, floor: {price, gross_mult}}`, `floor_f_usd`, `floor_credit`, `n_yes`, `yes_share`, `n_prot_yes`, `max_per_game`, `mins_to_first_start`, `p_survive_at_ask`, `p_survive_at_mid`. Each `legs[]` entry adds `breakeven_p_floor`. Rows for placed tickets carry an `actual {fill_price, contracts, stake_usd, allin_mult}` block. Stakes and payouts are dollars.

| Consumer | Join key | Reads | Does |
|---|---|---|---|
| Kalshi parlay builder | `leg` (`ticker:side`) | `kalshi_action`, `p_hit`, `unit`, `label`, ticket `floor_credit`, `breakeven_p_floor` | Skip `EXCLUDE`; swap standard YES props to the `*PROT` twin; one leg per `unit` (capped unit → another player); rank by `p_hit`; stop extending a draft once the next leg's `p_hit` is below its `breakeven_p_floor` |
| Dabble 16-leg builder | `leg`, or `unit` + `market` + `thr` | `dabble_action`, `p_hit`, `unit`, `flags` | Use `p_hit` for the matching Dabble line; slip miss count = Σ(1 − `p_hit`) over exactly 16 legs; ignore every price field |
| Pre-bet audit | `ticket_id`, `leg` | ticket row | Show `payout_usd`, `p_survive`, `exp_misses`, `floor_credit`, `weakest_leg`; warn-only while shadow |
| Post-mortem | `leg`, ticket tag | leg row at placement + result; `actual` | Tag each miss with class, label, flags; update the same-day floor from `actual.fill_price − posted_product` |

**Run on today's 23 placed tickets** (`shadow_rfq_tickets_2026-12-27_placed.jsonl`): `PASS` 7, `REVIEW` 4, `FAIL` 12. The production audit recorded `BLOCK` on all 23 receipts (`fast_parlay_placer.py:862` writes the verdict), which carries no information when it never varies. Ticket flags: `FIRST_START_WITHIN_30M` 15, `STOP_ADDING_LEGS` 14, `HAS_L1_LEG` 11, `HAS_EXCLUDED_LEG` 10 (8 legs with a quote wider than 5c), `PRICE_FLOOR_BINDING` 10, `SAME_UNIT_PAIR` 5 (9–18 repeated units on the longest tickets), `HAS_NEAR_CERTAIN_LEG` 3. Leg actions on 450 unique legs: `OK` 437, `EXCLUDE` 8, `REQUOTE_CHECK` 5.

**Dabble 16-leg read of the same file** (arithmetic illustration on Kalshi quotes; the Dabble builder must match each leg to the Dabble line first): the 16 highest-`p_hit` legs labelled `L2_OK`, one per unit and at most three per game, span 8 games (9 protected YES floors, 4 protected-series NO, 3 team NO), lowest `p_hit` 92.5%, mean 93.3%. Chance all 16 hit: 32.7% at `p_hit`, 43.5% if asks were used; expected misses 1.08.

## 7. Unit tests

`test_rfq_shadow_v2.py`, 18 tests, all pass (`python3 -B -I`, 0.04 s).

| Group | Example assertions |
|---|---|
| v1 parity (2) | 13 leg fixtures equal the `jq` goldens on every v1 key; the three ticket fixtures equal the goldens with the curve as primary price |
| Time handling (4) | Leg logged 5:00 PM PT with start `00:30+00:00` → `IN_PLAY` in v2, not in v1; UTC start 03:00 → slate is the Pacific date, 240 minutes to start; 15 minutes to start → `STARTS_WITHIN_30M`, action still `OK`; no start → `START_UNKNOWN` |
| Protected twins (4) | `KXNBAASTPROT-…-2` → `KXNBAAST-…-2`; NO-side quote 12 / 10 → YES mid 0.89; receipt leg 85 / 82 with twin 0.81 → `p_hit` 0.81, premium 0.025, 349 minutes to start; without a twin → 0.81 by the class haircut and `PROT_NO_TWIN_MID`; protected-series NO leg takes no haircut |
| Units (1) | Opposite sides of one spread are different units; two rungs of one team's ladder are the same |
| Pricing (4) | Floor equals product at `A` = 0.10; `A` = 0.001 → 0.001 + f; credit is exactly 0.5 at `A` = f; 80 protected legs at 90c → posted 4,577x, `PRICE_FLOOR_BINDING`, predicted gross under 700x, `REVIEW`; costs 0.8102 and 0.0034 |
| Data goldens (3) | Stage B: 409 / 21 / 255 / 16 and 0.547 / 0.286 / 0.279 / 0.219 / 0.22; stage A: 40 rows, six base ratios; Dec 27 forward errors 1.166 / 0.305 / 0.25 |

## 8. Promotion criteria

| ID | Item | Status today | Promote when | Kill when |
|---|---|---|---|---|
| P0 | Bid stored at placement | Met from Dec 27 | Also store `start_utc` on every leg (missing on Dec 26 daytime receipts) | — |
| P1 | Mid as the audit's leg probability | Tracked legs replicate; placed legs: 136, inconclusive; 450 sealed | As CLA-265: 14 further dates, 1,500+ tight legs at mid 90%+ inside ±1.5 pp, Brier no worse than the ask | Hit − mid below −2.0 pp on 1,500+ legs |
| P1b | Protected YES haircut (4c without a twin) | Twin gap 0.2c on 58 pairs | Sealed forecast and two further slates: `p_hit` Brier beats the mid on 500+ protected floors | Mid beats `p_hit` on 500+ |
| P2 | `L1_INEFF` warning | −4.5 pp, SE 1.5, reproduced | Warn-only now | Flagged legs within 1 pp of ask on 1,000+ |
| P3 | Curve + anchor payout display | 23 of 30 fills: 0.263, bias +0.029 | CLA-265 bar unchanged: 0.25 on 30 pre-game fills | Above 0.40 on 30 |
| P3b | Dollar-floor payout display (new; registered today, so today's fills do not count) | Frozen floor 0.250 on today's 23 | 30 pre-game fills from Dec 28 on, mean error ≤ 0.25 and bias inside ±0.10, on tickets with YES share ≥ 0.5 | Above 0.40 |
| P4b | `floor_credit` / `breakeven_p_floor` as the stop rule (replaces the 300x knot) | Six protected tickets past 3,000x filled at 500–625x | 20 further pre-game fills with credit below 0.5 whose gross multiple stays within 30% of 1 / (A + same-day floor) | A fill above 1.5× that ceiling on 3 of 20 |
| P5, P6 | In-play surcharge; 99c re-quote | No new RFQ data | As CLA-265 | As CLA-265 |
| P7 | All-NO tickets filled at the product (new lead) | 4 tickets, one slate; history disagrees | 12 pre-game all-NO fills at 100x+ on three further slates with median filled ÷ posted ≥ 0.95, and YES-heavy fills on the same slates below 0.85 | Median below 0.85 |
| P8 | Floor against minutes to first start (new lead) | Confounded | Matched ladders placed 60+ and under 30 minutes out on two slates, floor lower by $0.0005+ when early | No difference on 12 pairs |

P7 and P8 need live tickets or RFQs, which only an order-authorised session acting on Blaine's request can produce. None of these is a betting edge by itself; any change to how tickets are built goes through the standing rule (Blaine sees it first, forward t ≥ 3.0, single-contract paper test).

## 9. Multiple-testing ledger

`CLA-301_scripts/multiple_testing_ledger.jsonl`, 12 rows: five price rules frozen before Dec 27, three post hoc price variants, one historical walk-forward (rejected, t −2.27), two leg-probability looks (one inconclusive, one descriptive) and the sealed forecast (pending). Candidates clearing forward t ≥ 3.0: none.

## 10. Standing rules as applied here

| Rule | How the prototype and this report treat it |
|---|---|
| Six core sports only | Stage A drops the four out-of-scope RFQ variants; today's legs are NBA, NFL and NHL. No NCAAB leg is on any of the 23 tickets |
| Protected Picks on; `*PROT` mandatory on YES player props | All 23 receipts record `protected_picks: true`. All 251 YES player props are on `*PROT` series; a standard-series YES prop gets `SWAP_TO_PROT` and fails the ticket |
| Capped player: switch player, never a tighter rung | One leg per `unit`; no rule in the feed proposes another rung of the same player |
| No player NO ceiling traps | The all-NO price lead (4.4) is a pricing observation. 74 protected-series NO player legs were on today's tickets; whether those belong on tickets is Blaine's call, and nothing here argues for more of them |
| Dabble always 16 legs | The Dabble reader takes `p_hit` only and builds exactly 16 |
| Dollars | Every stake, payout and floor is in dollars |
| Hit probability before quote value | Ranking is by `p_hit`; price fields only decide when to stop adding legs |
| Research only; holdout | No order, RFQ, database, production edit, commit or daemon action. No Dec 27 result opened |

One item for the pre-bet audit owner, outside this brief's remit to fix: the production audit verdict stored on the receipts is `BLOCK` on 23 of 23 placed tickets, so it currently does not separate one ticket from another.

## 11. Limits and items not verified

1. **One forward day.** 23 fills from one afternoon, three ticket families. Today's floor on protected tickets ($0.0019) differs from Dec 26 (median $0.0007 on eight all-YES tickets) and from the frozen value ($0.00144); the level is not stable.
2. **The all-NO result is four tickets** and conflicts with history (4.4).
3. **Returns per dollar are forecasts** built from quotes. They treat legs as independent; same-player and same-game legs are positively related, which raises the true chance of a clean sweep somewhat and does not rescue a ticket priced at one cent on the dollar.
4. **Twin quotes are from 12:14 PM PT**; tickets were placed 12:21–1:45 PM. Only 58 of 251 protected floors had a twin in that slot, all NBA.
5. **Dec 26 receipts have no start times** (apart from one late ticket), so the Dec 26 leg check and the Dec 26 floor level rest on placement time, not on a leg-by-leg pre-game test.
6. **Maker identity was not analysed.** The receipt extract keeps the chosen quote only, so stage A's same-second ratio was not computed on real placements. I did not check whether the raw receipts hold the full quote set.
7. **Collection naming.** Dec 27 receipts name the collection `KXMVESPORTSMULTIGAMEEXTENDED-R`; Dec 25–26 receipts record none. Fills on all three days are on `KXMVECROSSCATEGORY-…` market tickers. Whether the collection differs from the one behind the fit sample, and whether the suffix marks the protected variant, was not verified.
8. **Price grid.** Fills are in $0.0001 steps. Above 500x one step moves the multiple by 5% or more, which puts a floor of a few hundredths under any error measured in log units.
9. **The 4c protected haircut and every quote-quality threshold were set by earlier briefs** on overlapping dates. This brief re-ran them; it did not re-derive them.
10. **Line numbers** refer to `fast_parlay_placer.py` at 1,116 lines and the CLA-265 port as saved at 9:10 AM PT today.
11. **Blocked commands.** Three shell forms were refused by the runner during checking (a variable assignment, and compound `grep` chains). The same checks were run through `verify_report_facts.py` and the search tool instead; nothing in the report depends on a command that did not run.

## 12. Files

All under `research/claude_architect/reports/CLA-301_scripts/` (see its `README.md` for run commands and golden values).

| File | Content |
|---|---|
| `rfq_shadow_v2.py` | Prototype: stages A–D, adapter, twin lookup, three price rules, floor credit |
| `test_rfq_shadow_v2.py` | 18 unit tests |
| `run_cla265_port_asis.py` | Executes the CLA-265 port and tests unmodified |
| `extract_receipts.py`, `run_followthrough.py`, `leg_reliability.py`, `summary_tables.py`, `d27_composition.py` | Extract and analysis programs |
| `verify_report_facts.py` | Prints the placement-time facts quoted in this report (timing, side mix, sports, collection, price grid) |
| `shadow_rfq_legs_2026-12-27_placed.jsonl`, `shadow_rfq_tickets_2026-12-27_placed.jsonl` | Shadow output for today's 450 legs and 23 tickets |
| `sealed_forecast_2026-12-27.json` | Sealed forecast |
| `receipts_placement.jsonl`, `pool_2026-12-27_1200.jsonl`, `obs_fills_slim.jsonl` | Extracts |
| `res_parity_stage_a.json`, `res_parity_stage_b.json`, `res_forward_2026-12-27.json`, `res_hist_side_family.json`, `res_shadow_2026-12-27.json`, `res_d26_placed_legs.json`, `res_leg_reliability.json`, `res_summary_tables.json` | Results behind each table |
| `multiple_testing_ledger.jsonl` | Ledger |
