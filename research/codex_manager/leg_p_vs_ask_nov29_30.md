# Nov 29–30 per-leg stored p vs ask + fee (read-only reconstruction)

**Date:** 2026-12-01, America/Los_Angeles (Pacific Time)
**By:** Codex Manager, covering the Nov 29–30 tickets that Bet Placer's receipt backfill skipped.
**Scope:** reconstruct, from stored fields only, each ticket's per-leg model p, ask, exact taker fee, whether `p < ask + fee`, model joint p vs the fill price, and expected net EV in dollars. Do not recompute p with the refit calibrator. Do not guess missing values.
**Method:** same fee formula and comparison rule as `research/live_snipe/preplacement_check.py` (commit `6a55b8f61`). Field names are normalized as documented below, because these files are not `*receipt*.json` and do not all use `model_p` / `market_ask`.
**Not in this file:** no bets, orders, or RFQs; no writes to live DBs; no running process or placement code was touched.

## 1. Headline

Bet Placer's earlier backfill, reproduced this turn on the same 44 `data/real_bets/*receipt*.json` files from Nov 20–28 (p5 receipts excluded), is exactly **587 of 1,578 legs** with stored `p < ask + fee` (44 tickets, 40 of which would be refused; 0 legs missing p or ask). Those 44 files end on Nov 28. No Nov 29–30 ticket uses a `*receipt*.json` filename.

This reconstruction found **19 placed tickets** on Nov 29–30 2026 (Pacific Time) in `data/real_bets/` and `data/real_kalshi_combos.jsonl`:

| cut | tickets | legs | scored (stored p and ask) | `p < ask + fee` | missing stored p | missing stored ask |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Nov 29–30 placed tickets | 19 | 641 | 554 | **369 (66.6% of scored)** | 87 | 22 (all also missing p) |
| Fully reconstructable tickets only (every leg has p and ask) | 13 | 476 | 476 | 348 (73.1%) | 0 | 0 |
| Not fully reconstructable | 6 | 165 | 78 | 21 (of the 78 scored) | 87 | 22 |

Every one of the 19 tickets would have been refused by the pre-placement gate: 17 have at least one scored leg with `p < ask + fee`, and the other 2 (Blaine's own tickets) have no stored p or ask on any leg.

**Combined with Bet Placer's 587 / 1,578, on the same rule, no overlapping files:** 956 failing legs out of 2,132 scored legs (44.8%) across 63 tickets. Plus 87 Nov 29–30 legs that still cannot be scored. See section 6 for why this combined number is only partly comparable.

A 7-leg game-line ticket whose *filename* says Nov 29 was actually filled on **Nov 28, 10:05:12 PM PT**. It is reported in section 7 and is not in the 19-ticket headline.

## 2. Field-name mapping

The gate reads a calibrated (or otherwise stored) probability of the *selected side* and a fill ask in dollars per contract (0–1). `raw_p` is never used. Ticket-level `fee` / `fees` is the combo RFQ fee in dollars, not a per-leg fee; per-leg fee is always computed from the ask at `C=1`.

| Family (files) | Stored p used | Stored ask used | Other related fields, not used as p or ask |
| --- | --- | --- | --- |
| NFL1000x T1–T4 (`*_legs.json` with `receipt`/`quote`/`order`) | `paper_model_p` | `live_ask` | No `model_p` / `p` / `calibrated_p`. Anytime-TD (`KXNFLTD`) legs store `paper_model_p: null`. File flags every leg `UNCALIBRATED / NOT 90/90`. |
| NBA750x T1–T5 (non-receipt `.json` with a nested `receipt`) | `model_p` | `live_ask` | Same uncalibrated / not-90/90 flag. |
| live500x, live40plus (non-receipt placement files) | `model_p` | `live_ask` | live40plus also has `model_p_pre` (pregame). The live `model_p` is the one used at placement; it is often higher (`model_p − model_p_pre` mean +0.084, max +0.46). Using `model_p_pre` would fail 26 of 45 legs instead of 18. |
| today500_250 A_1800 / B_600, today250x_two B1 / B2, nov30_tonight A14 / BIG44 | `model_p` | `live_ask` | Also `pool_ask`. Of 302 legs with both, 86 differ (live usually a few cents higher). Fail count would be 226 on `pool_ask` vs 235 on `live_ask`. `live_ask` matches the preplacement helper's ask field order (`fill_ask`, `market_ask`, `ask`, `ask_now`, `live_ask`, `price`). |
| Blaine outside-script tickets (`blaine_*_legs.json`, root list) | *none* | *none* | Only `market_ticker`, `event_ticker`, `side`, `title`, `yes_sub_title`, `result`, `status`. Combo ledger and `research/risk/typed_tickets.json` also have `model_joint = null`. |
| Boundary: `kalshi_nov29_GL_7leg_HAK3LIMOW_legs.json` | `model_p` | `ask` | `cons_p` present (equal to `model_p` on these 7 legs) and not used. |

Bet Placer's 44 receipt files used `model_p` + `market_ask` (1,500 + 10 + 68 = 1,578 legs). That pair is in the helper's default field lists, which is why those files scored cleanly and these did not.

**Fee (July 7, 2026 general taker schedule), dollars, `C=1` per leg:**

```
fee = ceil_to_centicent(C × P + 0.07 × C × P × (1 − P)) − C × P
```

`ceil_to_centicent` rounds the total debit up to 0.0001. This is the per-contract fee in the same units as ask and p. It is not the combo-level RFQ fee.

**Ticket fill price and EV (dollars):**

- Gross fill price = `cost / contracts` (dollars actually paid per contract, before the taker fee). Used even when `order.yes_price_dollars` is a 4-decimal tick that disagrees slightly (B1: $0.0032 on the order vs $0.0028 actual; A_1800: $0.0018 vs $0.0017).
- All-in fill price = `stake / contracts` (or `stake_allin / contracts`), which includes the taker fee.
- Model joint = product of stored per-leg p, only when every leg on the ticket has a usable stored p. Independence is assumed; this is the same convention as the preplacement helper.
- Expected net EV in dollars = `model_joint × payout − stake`. This is after fees. Where a file already stored `model_EV` (A14 and BIG44), that number is the expected all-in multiple (`model_joint × payout / stake`), not net dollars. Recomputed multiples match those stored values (1.234 and 0.833). Recomputed joints match stored `model_joint` on every ticket that had one.

## 3. Per-ticket results (Nov 29–30, Pacific Time)

Stake, payout, and EV are in dollars. Fill prices are dollars per contract. "Fail" means scored legs with `p < ask + fee`. Times are America/Los_Angeles.

| Ticket | Placed (PT) | Legs | Scored | Fail | Miss p | Model joint | Gross fill | All-in fill | Stake | Payout | Expected net EV |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| NFL1000x T1 | Nov 29, 1:09:39 AM | 43 | 23 | 4 | 20 | *not reconstructable* | $0.0010 | $0.00107 | $1.0311 | $963.63 | *not reconstructable* |
| NFL1000x T2 | Nov 29, 1:10:40 AM | 29 | 21 | 2 | 8 | *not reconstructable* | $0.0008 | $0.00086 | $1.0082 | $1,177.77 | *not reconstructable* |
| NFL1000x T3 | Nov 29, 1:11:40 AM | 37 | 25 | 9 | 12 | *not reconstructable* | $0.0010 | $0.00107 | $1.0311 | $963.63 | *not reconstructable* |
| NFL1000x T4 | Nov 29, 1:14:29 AM | 34 | 9 | 6 | 25 | *not reconstructable* | $0.0010 | $0.00107 | $1.0311 | $963.63 | *not reconstructable* |
| NBA750x T1 | Nov 29, 12:04:17 PM | 27 | 27 | 23 | 0 | 0.000251 | $0.00210 | $0.00225 | $1.0208 | $454.34 | −$0.91 |
| NBA750x T2 | Nov 29, 12:04:27 PM | 24 | 24 | 17 | 0 | 0.000560 | $0.00220 | $0.00235 | $1.0249 | $435.41 | −$0.78 |
| NBA750x T3 | Nov 29, 12:04:37 PM | 14 | 14 | 12 | 0 | 0.000262 | $0.00200 | $0.00214 | $1.0164 | $475.00 | −$0.89 |
| NBA750x T4 | Nov 29, 12:08:37 PM | 25 | 25 | 21 | 0 | 0.000241 | $0.00240 | $0.00257 | $1.0320 | $401.92 | −$0.94 |
| NBA750x T5 | Nov 29, 12:08:47 PM | 26 | 26 | 20 | 0 | 0.000283 | $0.00230 | $0.00246 | $1.0286 | $418.00 | −$0.91 |
| live500x F_ne_trim | Nov 29, 1:41:21 PM | 13 | 13 | 2 | 0 | 0.008847 | $0.00130 | $0.00139 | $1.0432 | $750.00 | +$5.59 |
| live40plus E2_p80hit | Nov 29, 1:49:22 PM | 45 | 45 | 18 | 0 | 0.003450 | $0.00070 | $0.00075 | $1.0767 | $1,437.50 | +$3.88 |
| today500_250 A_1800 | Nov 29, 3:04:14 PM (fill; combo `ts_pt` 3:05:21 PM; file `ts_rfq` 3:03:35 PM) | 80 | 80 | 69 | 0 | 0.000164 | $0.00170 | $0.00182 | $0.9504 | $522.50 | −$0.86 |
| today500_250 B_600 | Nov 29, 3:02:59 PM | 73 | 73 | 62 | 0 | 0.000601 | $0.00370 | $0.00396 | $1.0341 | $261.25 | −$0.88 |
| blaine_nov29_nfl_10leg | Nov 29, 1:27:51 PM | 10 | 0 | 0 | 10 | *not reconstructable* | $0.0230 | $0.02457 | $2.4972 | $101.62 | *not reconstructable* |
| today250x_two B1 | Nov 29, 5:51:34 PM | 49 | 49 | 41 | 0 | 0.0000917 | $0.00280 | $0.00300 | $0.9415 | $314.28 | −$0.91 |
| today250x_two B2 | Nov 29, 6:05:05 PM | 42 | 42 | 36 | 0 | 0.000207 | $0.00580 | $0.00620 | $1.2801 | $206.34 | −$1.24 |
| nov30_tonight A14 | Nov 30, 2:12:36 PM | 14 | 14 | 2 | 0 | 0.441451 | $0.3420 | $0.3578 | $2.4972 | $6.98 | +$0.58 |
| nov30_tonight BIG44 | Nov 30, 2:13:02 PM | 44 | 44 | 25 | 0 | 0.004811 | $0.00540 | $0.00578 | $1.2448 | $215.51 | −$0.21 |
| blaine_nov30_nfl_spreads_12leg | Nov 30, 7:46:44 PM | 12 | 0 | 0 | 12 | *not reconstructable* | $0.0020 | $0.00214 | $0.9726 | $454.54 | *not reconstructable* |

The filename `kalshi_nov29_today250x_73leg_ME6K2CDXL.json` is the 73-leg today500_250 **B_600** ticket (matches the earlier placer-legs table). A_1800 is `kalshi_nov29_today500x_80leg_VP3U2JXDK.json`.

### Family roll-up (Nov 29–30)

| Family | Tickets | Legs | Scored | Fail | Miss p | Sum of expected net EV (where reconstructable) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| NFL1000x | 4 | 143 | 78 | 21 | 65 | not reconstructable (any-TD legs have no p) |
| NBA750x | 5 | 116 | 116 | 93 | 0 | −$4.43 |
| today500_250 | 2 | 153 | 153 | 131 | 0 | −$1.74 |
| today250x_two | 2 | 91 | 91 | 77 | 0 | −$2.15 |
| nov30_tonight | 2 | 58 | 58 | 27 | 0 | +$0.38 |
| live500x | 1 | 13 | 13 | 2 | 0 | +$5.59 |
| live40plus | 1 | 45 | 45 | 18 | 0 | +$3.88 |
| blaine_outside | 2 | 22 | 0 | 0 | 22 | not reconstructable |
| **Nov 29–30 total** | **19** | **641** | **554** | **369** | **87** | **+$1.53 on 13 tickets ($15.19 staked)** |

The +$1.53 model EV is almost entirely the two live-game tickets (+$5.59 and +$3.88). Those joints use live-updated `model_p` and assume independence across same-game legs. On the other 11 fully reconstructable tickets, expected net EV sums to **−$7.94** on $13.07 staked. These are model-expected dollars at placement, not realized ledger P&L.

A14 is the only fully reconstructable ticket with a model joint above both the gross and all-in fill prices **and** a positive expected net EV (+$0.58, expected all-in multiple 1.234). The gate would still have refused it: 2 of 14 legs fail `p < ask + fee`.

## 4. Tickets and legs that cannot be reconstructed

Nothing below was filled in from a later calibrator, the recorder, or another ticket's p.

### 4a. NFL1000x anytime-TD legs: ask is stored, p is not (65 legs)

All 143 NFL1000x legs have `live_ask`. `paper_model_p` is present only on yardage markets (pass / rush / receiving yards): 23 + 21 + 25 + 9 = 78 legs. The other 65 are `KXNFLTD` (anytime TD) NO sides with `paper_model_p: null`. The receipts already record this split (`n_yard_legs_with_paper_p` and `n_atd_legs`). The receipts also store `paper_model_joint_yard_legs_only`; that is a yard-legs-only product, not the ticket joint, and is not used as ticket EV here.

Counts: T1 20/43 missing p, T2 8/29, T3 12/37, T4 25/34. On the 78 yard legs that can be scored, 21 fail `p < ask + fee`. Because any missing p refuses the ticket and blocks the joint, ticket-level joint p and EV are not reconstructable for T1–T4.

The stored p that *is* present is named `paper_model_p` and flagged uncalibrated / not 90/90. It is used as stored p, not as a stand-in for a later `cal_blend` refit.

### 4b. Blaine tickets placed outside local scripts: no p and no ask (22 legs)

Both are in the combo ledger as `source=outside_local_scripts`, `mode=mve_taker_limit_buy`. The legs files have identifiers and settlement `result`/`status` only.

- **blaine_nov29_nfl_10leg** (`JWY7KIOGN`), Nov 29, 1:27:51 PM PT, stake $2.4972, gross fill $0.023, all-in $0.02457, 10 legs (SF ML; Mendoza / Jones / Daniels 1+ pass TDs; Jones 200+ pass yards; McCaffrey 30+ rec yards; Kittle 40+ rec yards; Stevenson 70+ rush+rec; McCaffrey 90+ rush+rec and 1+ TD). Ticket-level fill is known; per-leg p and ask are not.
- **blaine_nov30_nfl_spreads_12leg** (`Q5COT2EIU`), Nov 30, 7:46:44 PM PT, stake $0.9726, gross fill $0.002, all-in $0.00214, 12 legs (Dec 6–7 NFL spread favorites). Same gap: no per-leg p or ask in the legs file, the combo row, or `typed_tickets.json`.

No other stored per-leg p or ask for these two tickets was found. Other appearances of a ticker (for example SF ML on a different live500x ticket) were not used.

## 5. Sources searched

- `data/real_bets/` files whose names contain `nov29` / `nov30` / `20261129` / `20261130`
- `data/real_kalshi_combos.jsonl` rows with a Nov 29–30 `placed_at` / `ts_pt`, or a legs/receipt path containing nov29/nov30
- `research/live_snipe/nov29_*` and `nov30_tonight/` `placed_*.json` files (same tickets as the `data/real_bets/` copies; used only to confirm identity, not as a second p)
- `research/risk/typed_tickets.json` for the two Blaine tickets (no model joint)

Candidate / unplaced pool files (`pool.json`, `sets.json`, RFQ dumps) were not treated as placed tickets. ESPN and `mkts.json` snapshots were not used to invent a p or ask.

## 6. Combined number with Bet Placer's 587 / 1,578

The 44 receipt files (Nov 20–28, excluding p5) and the 19 Nov 29–30 ticket files do not overlap. Re-running `check_ticket` on the 44 receipts this turn reproduced **587 / 1,578** exactly.

| Set | Tickets | Scored legs | `p < ask + fee` | Unscored legs |
| --- | ---: | ---: | ---: | ---: |
| Bet Placer receipts, Nov 20–28 | 44 | 1,578 | 587 (37.2%) | 0 |
| This study, Nov 29–30 placed | 19 | 554 | 369 (66.6%) | 87 |
| **Union, same rule** | **63** | **2,132** | **956 (44.8%)** | **87** |

Comparability caveats:

- Same comparison (`p < ask + fee` at `C=1` with the exact centicent fee) and the same "use stored p, do not refit" rule.
- Not the same p field everywhere. The 1,578 receipt legs use `model_p`. Of the 554 newly scored legs, 476 use `model_p` and 78 use `paper_model_p` (NFL yard legs). The 21 NFL fails among those 78 should be read as paper-model fails, not calibrated-p fails.
- Not the same ask field everywhere. Receipts use `market_ask`; Nov 29–30 scored legs use `live_ask` (or `ask` on the Nov 28 GL ticket). These are stored market asks at build / placement, not a per-leg allocation of the RFQ fill. Ticket fill prices are much higher than the product of per-leg asks on the long-shot parlays (the RFQ haircut), which is why a ticket can have a terrible model joint-vs-fill EV even when some legs beat ask + fee, and why A14 can have a good joint-vs-fill EV while still having two failing legs.
- Fail rate is higher on this Nov 29–30 scored set (66.6%) than on the Nov 20–28 receipts (37.2%). The densest fail clusters here are today500_250 (131 / 153), today250x_two (77 / 91), and NBA750x (93 / 116).

## 7. Boundary ticket: nov29_GL_7leg, placed Nov 28, 10:05:12 PM PT

`data/real_bets/kalshi_nov29_GL_7leg_HAK3LIMOW_legs.json` was skipped by the receipt-only backfill (it is a `_legs.json`, not `*receipt*.json`). It is a 7-leg game-line ticket for Nov 29 markets, filled Nov 28, 10:05:12 PM PT (`source=nov28_scan_2210_auto_9090`). All 7 legs have `model_p` and `ask`. **0 fail** `p < ask + fee`. Model joint 0.77613 (file stores 0.7761), gross fill $0.531, all-in $0.5485, stake $0.9982, payout $1.82, expected net EV **+$0.41**.

It is not in the 19-ticket or 956 / 2,132 figures. If it is folded into a Nov 20–30 "everything the receipt backfill missed in this window" cut, the union becomes 64 tickets, 2,139 scored legs, still 956 fails, plus the same 87 unscored legs.

## 8. Caveats

- **Stored p only.** Several files label legs `UNCALIBRATED / NOT 90/90`. That flag means the ticket was not on the 90/90 bar; it is not a reason to drop `model_p`. `paper_model_p` is a different, weaker stored series and is labeled as such.
- **Independence.** Model joint is a product of per-leg p. Same-game stacking is common on these tickets, especially the live ones.
- **Live p.** live40plus and live500x (and some "today" legs with in-game stats) store a live `model_p`. Positive EV on those two tickets should not be read as a pregame edge.
- **Ask is not the RFQ fill.** Per-leg `live_ask` / `ask` is the stored market ask. The ticket fill is the accepted RFQ yes price (plus fee on the all-in price).
- **Dollars, not realized P&L.** Expected net EV uses the model's own stored p. It is not a grade and not a bankroll figure. Lifetime ledger understatement of historical-tier Kalshi loss is a separate issue and is not used here.
- **No process or code changes.** Read-only. Scratch used for the reconstruction script: `/workspace/scratch/codex_manager_nov29_30_legs/`.

## 9. Reproduction

The 44-receipt reproduction and this reconstruction both import `kalshi_taker_fee_per_contract` from `research/live_snipe/preplacement_check.py`. The Nov 29–30 run additionally accepts `paper_model_p` as a stored-p alias and refuses to invent p when that field is null. Working numbers: `/workspace/scratch/codex_manager_nov29_30_legs/summary.json` and `full.json`.
