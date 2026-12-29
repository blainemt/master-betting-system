# CLA-297 — Follow-through on CLA-271: gap-context prototype on the builder's own pool, protected-floor haircut, first forward RFQ date

Chief Quant and Pre-Live Auditor run, 2026-12-27 (2:01–2:17 PM PT). Research and prototype only. No bets, RFQs, database reads, production edits, commits or pushes. No result for any game dated Dec 27 or later was opened.

## Executive summary

1. **The prototype now reads the files the parlay builder actually uses.** CLA-271 worked from the forward tracker, which logs no `*PROT` quotes. `CLA-297_scripts/cla297_gap_context_v2.py` reads `data/prewarm_pool/*.json` and the legs stored on ledger fills, both of which carry `*PROT` bid and ask. It was executed; 16 unit tests pass.
2. **Protected YES floors under 96c need a class haircut, and it holds walk-forward.** With the haircut refit before each date, 404 placed floors on 5 dates hit 82.4% against an 88.2c ask. The haircut moves the gap from −5.7 pp to +2.0 pp and the Brier score from 0.1464 to 0.1435 (change −0.0029, date-clustered z −2.1). That is short of the standing t ≥ 3.0 bar, so it stays a shadow field.
3. **Read that way, almost none of today's protected floors are 90% legs.** In the 1:52 PM PT pool, 179 of 333 pre-game protected floors ask 90c or more. 142 remain at the mid-based estimate, and 40 (those at 96c+) after the haircut. Floors at 96c+ are 93 of 93 in the placed ledger.
4. **The RFQ price predictor got its first unseen date and is not ready.** Constant frozen at $0.00104 from fills through Dec 26; scored on 23 fills ($68.73) of Dec 27. Mean absolute log error 0.31 against 0.47 for the $0.0006 rule, but the bar is 0.25, and the error depends on ticket type.
5. **Pre-live audit finding: the pre-bet audit returned BLOCK on all 27 live receipts today, and 23 of those tickets were placed.** 2,089 of 3,166 leg-level blocks are one check: pool legs carry a raw model value and no calibrated probability. A verdict that is always BLOCK tells the person placing nothing.
6. **The quote-width estimate is not confirmed on placed legs.** On the first 405 placed legs with a bid (Dec 25–26) reading wide quotes at the mid changes the Brier score by −0.0001 (SE 0.0005). The sample is too small to confirm or reject CLA-271's tracker result.
7. **Drift monitor: a 14-day window removes both false NCAAB alerts and makes NHL readable on 6 of 13 dates**, but the NHL alert predicted nothing. It stays a display.
8. **A sealed forecast for today's 23 tickets is on disk** (expected misses per ticket: 6.4 by ask, 7.3 by mid-based estimate, 9.4 with the haircut). It can be graded once Blaine opens Dec 27 results.

## 1. What this run adds to CLA-271

| Open item in CLA-271 (section 9) | Status after this run |
|---|---|
| Protected floors cannot be priced from the tracker | Closed. The pool and ledger legs carry `side_ask` and `side_bid` for `*PROT` series; `pool_leg_row()` reads them |
| Placed ledger has no bids, so `audit_est` equals the ask | Partly closed. 405 unique placed legs with bids and grades exist for Dec 25–26; result is null (5.3) |
| Consumer wiring not confirmed | Confirmed for the Kalshi path: `fast_parlay_placer.py` reads `side_ask`, `side_bid`, `model_p` from the pool and calls `research/preflight/prebet_audit.py` (section 6.5) |
| RFQ constant and the three-sport split were tested on one sample | One new date scored with the constant frozen (5.4) |
| NHL drift needs a longer window | Tested at 14 and 21 days (5.5) |
| No new NCAAB dates | Still open. The tracker has no NCAAB row with a Dec 27 or Dec 28 tip, and the pool has no NCAAB leg |
| Dec 27 forward seed | Sealed. Standing orders bar opening results from Dec 27 on; forecasts are saved ungraded (5.6) |

Terms:

- **Protected YES floor**: a YES leg on a `*PROT` series ("player records N or more").
- **Ask, bid, mid, width**: own-side Kalshi quote; the mid is their average; width is ask minus bid.
- **`audit_est`** (from CLA-271): the ask when width is 2c or less, otherwise the mid.
- **Gap**: hit rate minus the stated probability, in percentage points (pp). Negative means the stated number was too high.
- **Fair multiple**: 1 divided by the product of a ticket's leg asks.
- **Sealed**: forecast written, result not read.

## 2. Files

All in `research/claude_architect/reports/CLA-297_scripts/`. Everything listed as executed ran in this session with Python 3.13, standard library only.

| File | Content | Executed |
|---|---|---|
| `cla297_gap_context_v2.py` | Imports the CLA-271 module by path and adds `pool_leg_row`, `ledger_ticket_row`, `rfq_forward`, `graded_panel`, `cell`, `width_table`, `band_table`, and the `pool`, `ledger`, `graded` commands | Yes |
| `prot_haircut_wf.py` | Walk-forward class haircut for protected YES floors | Yes |
| `drift_windows.py` | Drift monitor replay at 7, 14 and 21 days | Yes |
| `test_cla297_gap_context_v2.py` | 16 unit tests | Yes, all pass |
| `shadow_pool_legs_latest_1352.jsonl` (471 rows), `res_pool_latest_1352.json` | Leg rows for the pool generated 1:52 PM PT | Output |
| `shadow_tickets_2026-12-27.jsonl` (23), `shadow_ticket_legs_2026-12-27.jsonl` (1,689), `res_ledger_2026-12-27.json` | Sealed ticket and leg forecasts for today's fills; RFQ scores | Output |
| `graded_bidask_legs.jsonl` (405), `res_graded.json` | Placed legs with bid, ask and grade, Dec 25–26 | Output |
| `res_prot_haircut.json`, `res_drift_windows.json` | Result tables behind 5.2 and 5.5 | Output |

## 3. Data, split and method

| Source | Rows used | Dates | Supplies |
|---|---:|---|---|
| `data/prewarm_pool/latest_pool.json` | 471 legs | Generated Dec 27, 1:52 PM PT | The builder's candidate legs: bid, ask, raw `model_p`, `sharp_p`, start time |
| `data/real_kalshi_combos.jsonl`, `combo_fill` rows | 23 fills, 1,689 ticket-legs | Dec 27 | Leg quotes at fill, fill multiple, stake, audit verdict. No results read |
| Same file, `combo_fill` joined to `leg_grades` rows | 79 fills, 72 graded, 405 unique legs with a bid | Dec 25–26 | Bid, ask, result |
| `CLA-175_scripts/tl.jsonl` | 796 unique placed protected YES floors | Nov 10–Dec 26 | Placed ask, result |
| `CLA-181_scripts/fills_sp.jsonl` | 223 December fills | Dec 1–26 | Fits the RFQ constant |
| `CLA-185_scripts/panel.jsonl` | 8,816 tracked legs with `cal_p` ≥ 0.90 | Dec 3–26 | Drift replay |
| `research/preflight/receipts/2026-12-27/*.json` | 27 receipts | Dec 27 | Audit verdicts and block reasons |

Method:

- **Sealed dates.** `graded_panel()` and `prot_haircut_wf.py` refuse any slate dated Dec 27 or later; two unit tests cover this. Today's fills are used only for quantities known at placement: quotes, fill price, flags.
- **Walk-forward haircut.** For slate date D the haircut is the mean of (ask − result) over qualifying legs dated before D. Dates with fewer than 100 prior legs are not scored.
- **Frozen RFQ constant.** `fit_k100()` from CLA-271 on the 223 December fills dated Dec 26 or earlier; an assertion checks that no prior fill is dated Dec 27.
- **Standard errors.** Date-clustered where there are several dates (haircut). Game-clustered for the two-date graded panel. Per-fill only for the RFQ date, which overstates precision (5.4).
- **Raw model values are never treated as calibrated.** The pool's `model_p` is a raw pmf value (`model_method: "pmf"`). `pool_leg_row()` passes a model probability to the CLA-271 cap only when the leg carries `p_cal`, `cal_p` or `model_p_cal`.
- **Six core sports only.** No pool leg and no placed leg today is out of scope.

## 4. Unit tests

`python3 CLA-297_scripts/test_cla297_gap_context_v2.py` runs 16 tests in under 0.01 s; all pass.

| Group | Tests | Examples |
|---|---:|---|
| Pool leg | 9 | A protected floor at ask 0.93, bid 0.89 gives `audit_est` 0.91, band `90to96c`, flag `prot_yes_under_96c`; with a 6.45c haircut `p_shadow` is 0.8655 and the leg fails the 0.90 screen; a raw `model_p` of 0.99 is logged and not used; a floor at 0.97 takes no haircut; a NO leg on a `*PROT` series is a ceiling, not a floor; an NCAAB leg with `p_cal` 0.96 and ask 0.91 is capped at 0.91; a quote taken after the start is flagged `in_play_quote`; a soccer leg is blocked |
| Ticket and RFQ | 2 | 50 legs at 0.90 with a fill at 125x give product 0.9^50, prediction product + constant, 5.0 expected misses |
| Graded panel | 3 | Fills dated Dec 27 and Dec 28 are never joined to grades; cell statistics match hand values; database paths are refused |
| Haircut | 2 | The haircut on each date uses earlier dates only (0.10 after one date at 80%, 0.05 after 80% and 90%); a Dec 27 row is dropped |

## 5. Results

### 5.1 The builder's pool through the adapter

Pool generated 1:52 PM PT: 471 legs, 428 pre-game and 43 already in play. Pre-game legs:

| Sport, class | Legs | Ask ≥ 0.90 | `audit_est` ≥ 0.90 | `p_shadow` ≥ 0.90 | Wider than 2c | 8c or wider |
|---|---:|---:|---:|---:|---:|---:|
| NBA protected YES floor | 303 | 164 | 133 | 39 | 249 | 0 |
| NFL protected YES floor | 30 | 15 | 9 | 1 | 22 | 5 |
| NBA spread or total | 41 | 41 | 41 | 41 | 0 | 0 |
| NHL spread or total | 38 | 18 | 14 | 14 | 19 | 4 |
| NFL spread or total | 8 | 8 | 8 | 8 | 1 | 0 |
| NCAAF spread or total | 6 | 5 | 5 | 5 | 0 | 0 |
| NBA moneyline | 2 | 0 | 0 | 0 | 0 | 0 |

- **Protected floors are quoted wide.** 271 of 333 (81%) are wider than 2c: 246 at 3–5c, 20 at 6–7c, 5 at 8c or more. Mean width is 3.5c. Placed protected floors with a stored bid on Dec 25–26 were similar: 54 of 72 (75%) wider than 2c. So for this class the ask is rarely a tight quote, and `audit_est` reads the mid for four floors in five.
- **Bands.** 40 floors ask 96c or more, 139 ask 90c to under 96c, 154 ask under 90c.
- **The pool's own raw model sits below the ask.** On 320 floors with a `model_p`, the mean is 0.845 against a mean ask of 0.895. It is more than 5 pp below the ask on 169 and more than 5 pp above on 6. That direction matches the realised shortfall in 5.2. I could not test it leg by leg: only 51 graded floors carry a raw model value.
- **No leg carries a calibrated probability.** All 471 rows are flagged `no_calibrated_p` (342 with a raw model value, 109 with a sportsbook-derived value, 20 with neither).
- **In-play rows.** 43 legs have a live price beside pre-game model and sportsbook values. The pool labels them (`prob_stale_pregame`); the adapter flags them `in_play_quote`.
- **NCAAB.** None in the pool, so the NCAAB price cap has no leg to act on today.

### 5.2 Walk-forward haircut for protected YES floors under 96c

Unique placed floors from `CLA-175_scripts/tl.jsonl`, counted once at the first placed ask.

| Date | Legs | Prior legs | Haircut | Hit | Mean ask | Gap, ask | Gap, after haircut | Brier, ask | Brier, haircut |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Dec 21 | 283 | 16 | not scored | 78.8% | 86.3c | −7.5 | | 0.1666 | |
| Dec 22 | 18 | 299 | 8.4c | 88.9% | 86.4c | +2.5 | +10.9 | 0.1032 | 0.1144 |
| Dec 23 | 141 | 317 | 7.8c | 81.6% | 89.2c | −7.6 | +0.2 | 0.1525 | 0.1468 |
| Dec 24 | 2 | 458 | 7.7c | 50.0% | 81.5c | −31.5 | −23.8 | 0.3345 | 0.2918 |
| Dec 25 | 73 | 460 | 7.8c | 82.2% | 87.3c | −5.1 | +2.7 | 0.1463 | 0.1445 |
| Dec 26 | 170 | 533 | 7.5c | 82.9% | 87.9c | −5.0 | +2.5 | 0.1436 | 0.1417 |
| **Scored, pooled** | **404** | | | **82.4%** | **88.2c** | **−5.7** | **+2.0** | **0.1464** | **0.1435** |

Brier change −0.0029 (date-clustered SE 0.0014, z −2.1), better on 4 of 5 scored dates. The one worse date has 18 legs.

By band, scored dates only:

| Band | Legs | Dates | Hit | Mean ask | Gap, ask | Gap, after haircut | Brier change (SE) | Dates better |
|---|---:|---:|---:|---:|---:|---:|---|---|
| 90c to under 96c | 183 | 4 | 85.8% | 92.4c | −6.6 | +1.1 | −0.0042 (0.0020) | 4 of 4 |
| Under 90c | 221 | 5 | 79.6% | 84.7c | −5.0 | +2.7 | −0.0016 (0.0020) | 4 of 5 |
| 96c or more (all dates) | 93 | 5 | 100% | 97.5c | +2.5 | no haircut | | |

Reading:

- **The shortfall is present on every date with 70 or more legs** (−7.5, −7.6, −5.1, −5.0 pp). It is not confined to Dec 21–22.
- **The haircut over-corrects by 2 to 3 pp on the last three sizeable dates**, because the shortfall narrowed from about 7.5 to about 5 pp while the haircut still carried Dec 21. The early haircut values also include 16 November legs with very large gaps.
- **Value as of today:** 6.45c from the 687 December legs (6.9c with the 16 November legs). The module uses 6.45c. A value near 5c would fit the last two dates better; I did not tune it.
- **The mid explains about 2c of it.** On the 72 graded floors with a bid (5.3), the mid sat 2.0c under the ask. The rest is a class effect the quote does not show.
- **The jump at 96c is unexplained.** 93 of 93 at 96c+ against 85.8% at 90–96c is a sharper break than a price difference of 5c should produce. Placed legs are chosen by the builder, so selection may play a part. The 96c line was drawn on this same data by CLA-178, CLA-184 and CLA-210.
- CLA-271 counted 89 floors at 96c+ in December; this count is 91 because a leg placed at several asks is assigned to its first.

### 5.3 The quote-width estimate on placed legs with a bid

Placed legs whose fill row stored a bid, joined to leg grades. Pre-game at fill, Dec 25 (227 legs) and Dec 26 (178). Standard errors are clustered by game (23 games).

| Set | Legs | Hit | Mean ask | Mean mid | Hit − ask (SE) | Hit − `audit_est` (SE) | Brier, ask | Brier, `audit_est` | Change (SE) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| All | 405 | 87.2% | 85.4c | 84.3c | +1.8 (1.9) | +2.4 (1.9) | 0.1081 | 0.1079 | −0.0001 (0.0005) |
| Ask 90c+ | 135 | 93.3% | 92.4c | 91.3c | +0.9 (2.4) | +1.5 (2.3) | 0.0633 | 0.0636 | +0.0003 (0.0005) |
| Width ≤ 2c | 310 | 86.5% | 84.9c | 84.3c | +1.5 (1.9) | +1.5 (1.9) | 0.1144 | 0.1144 | 0 |
| Width 3–5c | 77 | 92.2% | 87.0c | 85.1c | +5.2 (3.7) | +7.1 (3.7) | 0.0715 | 0.0735 | +0.0020 (0.0015) |
| Width 6–7c | 11 | 81.8% | 87.0c | 83.9c | −5.2 (10.8) | −2.1 | 0.1300 | 0.1274 | −0.0026 (0.0070) |
| Width 8c+ | 7 | 71.4% | 83.7c | 77.4c | −12.3 (18.1) | −6.0 | 0.1928 | 0.1682 | −0.0246 (0.0264) |

By class:

| Class | Legs | Games | Hit | Mean ask | Hit − ask (SE) | Hit − `audit_est` |
|---|---:|---:|---:|---:|---:|---:|
| Protected YES floor | 72 | 5 | 84.7% | 86.9c | −2.2 (5.5) | −0.4 |
| Protected YES floor, 90c to under 96c | 22 | 5 | 86.4% | 92.5c | −6.1 (10.0) | −4.3 |
| Protected YES floor, 96c+ | 6 | 4 | 100% | 96.7c | +3.3 | +5.2 |
| NO ceiling | 205 | 22 | 90.7% | 86.1c | +4.6 (2.1) | +4.8 |
| Spread or total | 41 | 9 | 90.2% | 84.1c | +6.2 (5.3) | +7.2 |
| YES prop on an unprotected series | 85 | 13 | 80.0% | 83.1c | −3.1 (6.9) | −3.0 |

- **Null.** The mid-based estimate neither helps nor hurts on placed legs. In the 3–5c bucket the placed legs out-hit even the ask, the opposite of the tracker result, on 77 legs.
- **Why this does not overturn CLA-271.** That result rests on 10,639 tracked legs with a 2 pp shortfall; this sample's standard error is 1.9 pp. Placed legs are also the builder's safest picks, not a random draw of quotes.
- **NO ceilings beat their ask by 4.6 pp** (z 2.2) on these two dates. CLA-271 found them level with the ask on 1,132 legs at 90c+. Treat this as two good dates.
- Only 72 protected floors have a stored bid, because several placers did not record one before Dec 27.

### 5.4 RFQ price predictor on its first unseen date

The constant was fitted on fills through Dec 26 ($0.001036 per contract) and applied unchanged to the 23 fills of Dec 27, 12:21–1:45 PM PT. Every leg was pre-game at fill. Error is the absolute log of fill price over predicted price; bias is the signed mean (positive means the fill cost more than predicted).

| Set | Fills | Staked | Product of asks | $0.0006 rule | Fitted constant | Constant, bias | Constant minus $0.0006 rule (SE) |
|---|---:|---:|---:|---:|---:|---:|---:|
| All | 23 | $68.73 | 1.167 | 0.466 | 0.311 | +0.106 | −0.155 (0.051) |
| Fair multiple 100x+ | 20 | $60.26 | 1.319 | 0.512 | 0.345 | +0.109 | −0.167 (0.058) |
| Three sports | 14 | $39.38 | 1.481 | 0.546 | 0.305 | +0.305 | −0.241 (0.054) |
| One or two sports | 9 | $29.34 | 0.678 | 0.341 | 0.321 | −0.203 | −0.020 (0.083) |

By ticket family (mean signed log error):

| Family | Fills | Staked | Sports | Content | Against product | Against $0.0006 rule | Against constant | Median fill minus product |
|---|---:|---:|---|---|---:|---:|---:|---:|
| `D27_NBA_NO90` | 4 | $13.37 | NBA | 180 NO-ceiling ticket-legs plus team legs | +0.03 | −0.34 | −0.52 | −$0.00016 |
| `D27_NBA_YES90` | 4 | $13.60 | NBA | 296 protected-floor ticket-legs | +0.99 | +0.29 | +0.02 | +$0.00136 |
| `D27_PROT_A` | 5 | $12.31 | NBA, NFL, NHL | 215 protected floors | +1.56 | +0.57 | +0.32 | +$0.00211 |
| `D27_PROT_B` | 5 | $12.25 | NBA, NFL, NHL (one ticket NBA and NFL only) | 261 protected floors | +1.35 | +0.46 | +0.22 | +$0.00167 |
| `D27_PROT_C90` | 5 | $17.20 | NBA, NFL, NHL | 341 protected floors | +1.55 | +0.60 | +0.35 | +$0.00196 |

Findings:

- **Against CLA-271's bar (error ≤ 0.25, bias within ±0.10, paired gain with z ≤ −2), the constant fails two of three after 23 of the 60 fills required.** Error 0.311; bias +0.106; paired gain −0.155.
- **The three-sport result repeats.** Three-sport tickets filled 0.31 log units above the prediction (about 1.36 times the predicted price); CLA-271 found +0.22 on 52 fills. Among protected-floor tickets, the NBA-only family is at +0.02 and the three-sport families at +0.22 to +0.35. The split-sport rule stays in force.
- **New lead: NO-ceiling tickets on one sport filled at the bare product of asks**, with no additive cost even at 119x to 2,853x fair. Any constant over-predicts their price. Four tickets, one hour, one date.
- **High rungs on three-sport tickets hit a price floor.** The three 1000X protected tickets had fair multiples of 21,195x to 38,301x and each filled at 526x. So did the `A_500X` ticket. The ledger marks 7 fills `under_target` and 12 with fill-to-fair below its 0.60 floor.
- **The product of mids is not a usable predictor.** Fills cost 2.3 log units more than the product of leg mids on average.
- **Precision.** The 23 fills are five nested ticket families placed within 85 minutes; rungs of one family share most legs. The per-fill standard errors above are too small. Count this as one date.

### 5.5 Drift monitor at longer windows

Same thresholds as CLA-271 (ready at 300 legs on 3 dates; model alert at a gap of −2.0 pp or worse with z ≤ −2; capped alert at −2.5 pp). The window was the only thing changed.

| Sport | Window | Build dates | Ready | Model alert on | Realised model gap when on (legs) | When off (legs) | Capped alert dates |
|---|---|---:|---:|---:|---:|---:|---|
| NBA | 7 d | 16 | 11 | 0 | | −0.5 pp (2,075) | none |
| NBA | 14 d | 16 | 12 | 0 | | −0.5 pp (2,152) | none |
| NCAAB | 7 d | 20 | 17 | 15 | −3.4 pp (4,242) | −2.2 pp (385) | Dec 21, Dec 22 |
| NCAAB | 14 d | 20 | 17 | 15 | −3.4 pp (4,242) | −2.2 pp (385) | none |
| NHL | 7 d | 13 | 1 | 1 | −1.8 pp (75) | | Dec 10 |
| NHL | 14 d | 13 | 6 | 5 | +0.5 pp (231) | −0.1 pp (13) | Dec 10, 11, 12, 16, 17 |

Results at 21 days equal those at 14 days in every cell.

- **NCAAB:** the two capped alerts CLA-271 showed to be false (Dec 21 and Dec 22) do not fire at 14 days. The model alert is unchanged.
- **NHL:** a 14-day window makes the monitor ready on 6 dates, but on the 5 dates the alert fired the realised gap was +0.5 pp. The alert has no value yet.
- The choice of 14 days was made after seeing this table.

### 5.6 Sealed forecast for today's placed tickets

`ledger_ticket_row()` over the 23 fills of Dec 27 ($68.73 staked, 1,689 ticket-legs, 450 unique legs: NBA 396, NFL 49, NHL 5).

| Quantity | Value |
|---|---|
| Unique legs by class | Protected YES floor 251; spread or total 114; NO ceiling 84; moneyline 1 |
| Unprotected YES props | 0 |
| Out-of-scope sports | 0 |
| Legs in play at fill | 0 |
| Protected floors under 96c | 219 of 251 unique (970 of 1,113 ticket-legs) |
| Protected floors under 90c | 89 unique (249 ticket-legs) |
| Legs quoted wider than 2c | 286 of 450 unique; none at 8c or more |
| Expected misses, all tickets: by ask | 148.2 (6.4 per ticket) |
| By `audit_est` | 167.8 (7.3 per ticket) |
| By `p_shadow` (with the 6.45c protected haircut) | 215.9 (9.4 per ticket) |

These three numbers are the forward test: whichever is nearest the realised miss count on Dec 27 is the better reading of these tickets. Tickets hold 38 to 129 legs, so any of the three implies almost no chance that all legs hit. The rows are in `shadow_tickets_2026-12-27.jsonl` with `result` left null. I did not read any Dec 27 grade.

## 6. Specification

### 6.1 New fields (as implemented in `pool_leg_row()`)

Every CLA-271 leg field is kept unchanged. Added:

| Field | Definition |
|---|---|
| `ask`, `bid` | The pool's `side_ask`, `side_bid` (own side, dollars) |
| `cal_p` | First of `p_cal`, `cal_p`, `model_p_cal` on the leg; null otherwise. Never the raw `model_p` |
| `raw_model_p`, `sharp_p` | The pool's `model_p` and `sharp_p`, logged only |
| `raw_model_minus_ask`, `sharp_minus_ask` | Differences, logged only |
| `game` | `game_key`, or the second part of the ticker |
| `minutes_to_start`, `pregame`, `phase` | From `start_utc` and the pool's build time (or the fill time) |
| `prot_band` | For protected YES floors: `ge96c` (ask ≥ 0.96), `90to96c`, `lt90c`; null for other legs |
| `prot_floor_est` | `ask − haircut` for bands `90to96c` and `lt90c`; null otherwise |
| `prot_haircut` | The haircut used (6.45c today), refit from dates strictly before the slate |
| `p_shadow` | `min(p_used, prot_floor_est)` when a haircut applies; otherwise CLA-271's `p_used` |
| `p_shadow_rule` | `prot_class_haircut`, or CLA-271's `min_calp_ask`, `no_quote_cap_0945`, `model`, `price_only` |
| `counts_as_90_shadow` | `p_shadow ≥ 0.90` |

New flags: `no_calibrated_p`, `in_play_quote`, `prot_series_not_marked_protected`. `prot_yes_under_96c` is carried over from CLA-271.

Ticket row additions: `n_prot_yes_under_96c`, `n_prot_yes_under_90c`, `n_no_ceiling`, `n_yes_prop_unprotected`, `n_no_calibrated_p`, `n_in_play`, `n_width_gt2c`, `expected_misses_ask`, `expected_misses_audit`, `expected_misses_shadow`, `product_of_mids`, `prebet_audit_verdict`, `fill_price`, `log_error`, `log_error_0006`, `log_error_product`, `fill_minus_product`.

### 6.2 Thresholds

| Name | Value | Source |
|---|---|---|
| Tight quote | width ≤ 0.02 | CLA-208, CLA-271 |
| Wide quote flag | width ≥ 0.08 | CLA-181 |
| Protected safe band | ask ≥ 0.96 | CLA-178, CLA-184, CLA-210 |
| Protected haircut | mean (ask − result) on earlier dates; minimum 100 prior legs; 6.45c as of Dec 27 | This run |
| Leg screen | 0.90 | Standing priority |
| RFQ floor start, fit range | 25x, 100x | CLA-208 |
| Sealed date | 2026-12-27 | Standing order |

### 6.3 Pseudocode

```
haircut = mean(ask - result) over placed protected YES floors under 96c, dates < slate   # refit daily
for each leg in data/prewarm_pool/latest_pool.json:
    row = pool_leg_row(leg, as_of=pool.generated_pt, slate_date, prot_haircut=haircut)
    builder screen (shadow):  row.counts_as_90_shadow
    joint math (shadow):      row.p_shadow
    if row.prot_band in (90to96c, lt90c) and the ticket wants 90%+ legs:
        replace with a different player whose floor asks 96c or more
        (never a tighter rung of the same player; exposure caps stay with the builder)
    if "in_play_quote" in row.flags: drop from pre-game tickets

for each ticket before placement:
    t = ledger_ticket_row(ticket, k100, as_of, haircut)
    show t.expected_misses_ask / _audit / _shadow, t.n_prot_yes_under_96c,
         t.price_hat, t.three_sport_flag

Dabble slip (unchanged from CLA-271): g.dabble_slip(slip_id, legs)   # raises unless exactly 16 legs
```

### 6.4 Shadow output schema

JSON lines. Join key for Kalshi legs: `ticker` formatted `<market ticker>:<side>`.

**Leg row, `cla297_gap_context.leg.v2`** — every field of `cla271_gap_context.leg.v1`, plus:

| Field | Type | Reader |
|---|---|---|
| `p_shadow`, `p_shadow_rule`, `counts_as_90_shadow` | number, string, bool | **Parlay builder**: screen and joint math in shadow |
| `prot_band`, `prot_floor_est`, `prot_haircut` | string, number, number | **Parlay builder** and **pre-bet audit**: protected floors |
| `audit_est` | number | **Pre-bet audit**: displayed hit rate for non-protected legs |
| `raw_model_p`, `sharp_p`, `raw_model_minus_ask`, `sharp_minus_ask` | number or null | Post-mortem |
| `phase`, `pregame`, `minutes_to_start` | string, bool, number | Builder: drop in-play quotes |
| `game`, `player`, `leg_type`, `threshold`, `protected` | | Builder, audit |
| `flags` | array | Audit |
| `result` | 0, 1 or null | Grader; null on sealed dates |

**Ticket row, `cla297_gap_context.ticket.v2`** — fields in 6.1, plus `ticket_id`, `slate_date`, `ts_pt`, `stake_usd` (dollars), `n_legs`, `n_games`, `sports`, `protected_picks`, `product_of_asks`, `fair_multiple`, `k100`, `price_hat`, `price_hat_0006`, `three_sport_flag`, `joint_p_audit`.

**Dabble, drift and RFQ rows** are unchanged from CLA-271 (`.dabble.v1`, `.drift.v1`, `.rfq.v1`). The Dabble function still refuses any slip that is not exactly 16 legs. The price cap and the protected haircut do not apply to Dabble legs.

`p_shadow` is deliberately not named `p_cal`. The pre-bet audit accepts `p_cal`, `cal_p`, `model_p_cal`, `alt_ladder_cal_p` or `calibrated_p` as a calibrated probability (`research/preflight/prebet_audit.py:296`). Writing a price-derived number under one of those names would make the audit's calibration check pass without any calibration.

### 6.5 Consumers, as found in the code

| Consumer | File and lines | Reads today | Would read from the shadow feed |
|---|---|---|---|
| Parlay builder | `research/live_snipe/fast_parlay_placer.py:377–379` (price filter on `side_ask`), `:480` and `:557` (safest-first order by `side_ask`), `:504–509` (`model_p − side_ask`) | `side_ask`, `side_bid`, `model_p` | `counts_as_90_shadow`, `p_shadow`, `prot_band`, `pregame` |
| Pool builder | `research/live_snipe/prewarm_pool.py` writes `data/prewarm_pool/latest_pool.json` | | Its output is the adapter's input |
| Pre-bet audit | `research/preflight/prebet_audit.py:293–318` (`calibrated_p`), `:1120–1134` (price-proxy and calibration checks) | `p_cal` aliases, else raw `model_p` | Ticket row; leg `audit_est`, `prot_floor_est`, `flags` |
| Dabble 16-leg builder | Audit reads `p_est` or `cal_blend_v1_uncapped` for Dabble legs (`prebet_audit.py:297–298`) | | `dabble_slip()` output from CLA-271 |

File states these line numbers refer to: `fast_parlay_placer.py` 1,116 lines, modified Dec 26 8:45 PM PT; `prebet_audit.py` 1,567 lines, Dec 26 5:47 PM PT; `preplacement_gate.py` 4,060 lines, Dec 26 5:50 PM PT. I changed none of them.

## 7. Pre-live audit notes

1. **Every live pre-bet receipt today is BLOCK, and the tickets were placed.** `research/preflight/receipts/2026-12-27/` holds 27 receipts, all live, all `verdict: BLOCK`. The ledger has 23 `combo_fill` rows for Dec 27, each with `prebet_audit_verdict: "BLOCK"` and `decision: "PLACED"`; five fills on Dec 26 show the same. The placer refuses a rung on the full verdict only when `--enforce-audit-pass` is passed (`fast_parlay_placer.py:1000–1003`, default off at `:1080–1081`). Without it, only the audit's `standing_rules` field stops a rung (`:988`).
2. **What the blocks are.** Leg-level blocks across the 27 receipts: `calibrated_model_p` 2,089 (on 27 receipts), `unscreened_price_proxy` 597 (25), `no_duplicate_no_legs_across_tickets` 340 (18), `no_cross_ticket_contradictions` 140 (8). The first is structural: pool legs carry a raw pmf `model_p` and nothing the audit accepts as calibrated, so the check fails on every model-backed leg of every ticket.
3. **Consequence.** A verdict that is BLOCK on every ticket cannot separate a sound ticket from a poor one, and the 480 cross-ticket blocks sit under 2,686 blocks about how a leg's probability is recorded. I did not review whether the 597 price-proxy blocks are as structural as the calibration ones. **Recommendation for Blaine and Bet Placer:** either have the pool write a real calibrated probability for model-backed legs, or have the audit report a price-only leg as its own status and keep BLOCK for failures that vary by ticket. Do not rename a price-based number to `p_cal`.
4. **Mandatory `*PROT` on YES props held today.** No Dec 27 ticket-leg is a YES prop on an unprotected series (CLA-271 found 89 such legs on Dec 25–26). The audit has a `prot_mandatory_yes_player_prop` check (`prebet_audit.py:1100`, `:1108–1109`). I did not trace how the placer's `standing_rules` field is derived from it. The older `preplacement_gate.validate_pregame_ticket` default is unchanged (`mandatory_prot_yes_player_props = None` at `:2068`).
5. **Player NO ceilings were placed today.** 84 unique NO legs on `*PROT` series (180 ticket-legs, four `D27_NBA_NO90` tickets, $13.37). The standing orders say no player NO ceilings. The ledger marks these tickets `owner_requested: true` and the legs `owner_requested_high_ceiling_no`. I cannot verify the request from the files; I record it so Blaine can confirm it was intended.
6. **Eight fills are stamped after the research-only override.** `CLAUDE.md` carries a hard override dated 12:36 PM PT today: no live Kalshi bets until Blaine says otherwise. The four `D27_NBA_NO90` and four `D27_NBA_YES90` fills are stamped 1:39–1:45 PM PT ($26.97). All are marked `owner_requested: true`. I cannot tell from the files who asked for them or when. Flagged for Blaine.
7. **Fills far below target were accepted.** Twelve fills carry `receipt_fill_to_fair_below_absolute_floor` (fill-to-fair 0.01 to 0.46 against a 0.60 floor) and seven are `under_target`. Three tickets built for 1000x filled at 526x.

## 8. Promotion criteria

Nothing here changes a live ticket. Every item needs Blaine's yes, and the standing orders require a forward t-statistic of 3.0 or more.

| Item | Status | Promote when | Roll back or drop when |
|---|---|---|---|
| Pool adapter as a shadow feed | Ready as shadow | Not a model change; needs only a scheduled run beside the pool | |
| Protected haircut (`prot_floor_est`) | Shadow. Forward z −2.1 on 5 dates | Refit before each date, on 6 further dates and 500 further floors under 96c: Brier change ≤ −0.0015 with date-clustered t ≤ −3.0; gap after haircut within ±2.5 pp; improvement on at least 75% of dates with 50 or more legs | Brier change positive over those dates, or the raw gap to the ask inside ±2 pp (the shortfall has gone) |
| Protected 96c screen (`counts_as_90_shadow`) | Shadow. 93 of 93 at 96c+, same data as earlier briefs | 300 further floors at 96c+ hitting at least 95%, and floors at 90–96c still at least 4 pp under their ask | Floors at 96c+ under 93% on 300 legs |
| `audit_est` on placed legs | Display only (CLA-208). Null on 405 placed legs | Re-test at 1,500 placed legs with a bid: Brier change ≤ −0.001, game-clustered t ≤ −3.0 | Brier change positive at that sample |
| RFQ constant | Shadow. 23 of 60 fills; fails error and bias | CLA-271's bar on 60 fills across at least 4 dates | Paired gain over the $0.0006 rule not below zero at 60 fills |
| RFQ ticket-type terms (three sports; NO-only) | Leads | Each must repeat on 3 further dates with 10 or more fills of its type, same sign, mean beyond ±0.15 log units | Sign flips on two dates |
| Drift window of 14 days | Display | No gate; display change | |
| NCAAB price cap | As CLA-271 section 8 | No new NCAAB dates; unchanged | |

Until the haircut is promoted, the practical reading for a 90%+ ticket is the one earlier briefs reached: a protected floor asked under 96c is not a 90% leg, and its replacement is a different player at 96c or more, not a tighter rung.

## 9. What this run could not verify

- **No Dec 27 result was read.** The forecast in 5.6 and the leg rows for the pool are ungraded.
- **The haircut is measured on placed legs only** (builder-selected), on 6 December dates, with unequal date sizes. Date-clustered errors on 5 dates are rough. The 6.45c value is an all-December mean and looks about 1.5c too large for the last two dates.
- **The placed ask in `tl.jsonl` has no bid**, so the haircut is against the ask, not the mid.
- **Raw `model_p` against the ask for protected floors** could not be tested (51 graded legs).
- **The RFQ date is one cluster.** Family splits were chosen after seeing the table.
- **The graded bid/ask panel covers two dates** and only placers that stored a bid.
- **NFL, NCAAF and MLB** still have no tracked calibrated model with a two-sided quote; they take the price-only path. MLB has no legs in season.
- **Dabble** was not re-run; no new graded slips were looked for.
- **Audit internals.** I read the calibration and price-proxy checks, not the whole audit, and did not trace `standing_rules`.
- **Authorisation of today's fills** (section 7, items 5 and 6) cannot be established from files.
- **One command form was refused by the session's permission layer** (three Python commands chained after a directory change). I ran each command on its own from the repository root. No result depends on it.

## 10. Reproduction

From the repository root:

```
python3 research/claude_architect/reports/CLA-297_scripts/test_cla297_gap_context_v2.py
python3 -I research/claude_architect/reports/CLA-297_scripts/cla297_gap_context_v2.py pool data/prewarm_pool/latest_pool.json research/claude_architect/reports/CLA-297_scripts latest_1352
python3 -I research/claude_architect/reports/CLA-297_scripts/cla297_gap_context_v2.py ledger data/real_kalshi_combos.jsonl research/claude_architect/reports/CLA-181_scripts/fills_sp.jsonl research/claude_architect/reports/CLA-297_scripts
python3 -I research/claude_architect/reports/CLA-297_scripts/cla297_gap_context_v2.py graded data/real_kalshi_combos.jsonl research/claude_architect/reports/CLA-297_scripts
python3 -I research/claude_architect/reports/CLA-297_scripts/prot_haircut_wf.py research/claude_architect/reports/CLA-175_scripts/tl.jsonl research/claude_architect/reports/CLA-297_scripts/res_prot_haircut.json
python3 -I research/claude_architect/reports/CLA-297_scripts/drift_windows.py research/claude_architect/reports/CLA-185_scripts/panel.jsonl research/claude_architect/reports/CLA-297_scripts/res_drift_windows.json
```

`latest_pool.json` is rewritten by the pool builder, so the `pool` command reproduces 5.1 only against the 1:52 PM PT file; the saved rows are in `shadow_pool_legs_latest_1352.jsonl`. The `ledger` command reads Dec 27 fill rows and no grade. No SQLite database, parquet file, network endpoint, RFQ or order was touched.
