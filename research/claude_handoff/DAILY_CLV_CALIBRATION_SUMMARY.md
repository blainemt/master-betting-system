# Daily CLV, Calibration & Settled Results Summary

**Generated:** 2026-12-28 07:19 AM PT (Claude Bridge daily automated refresh)  
**Sources:** Read-only `export_summary.json`, `real_tickets_export.csv`, and `real_ticket_legs_export.csv` built by `export_tickets_for_claude.py` from append-only logs/receipts (no live DBs opened). The four `D26LATE` multiplier answers also use the saved receipt JSON files named in those ticket rows.  
**Date range:** 2026-09-26 15:25:33 PT → 2026-12-28 06:43:48 PT (`2026-12-28T14:43:48Z`)  
**Standing rules enforced:** Core 6 sports ONLY (NFL, NBA, NHL, MLB, NCAAF, NCAAB) · `*PROT` always on Kalshi · 16-leg Dabble · plain dollars (never units) · auto cash-out locked OFF · `t-stat >= 3` forward promotion bar.

**Claude's Dec 27 check applied here:** leg hit-rate and calibration tables exclude games dated Dec 27, 2026 or later (game date parsed from the Kalshi ticker). Ticket P&L is reported in full. Clustered figures count each market+side once and group the t-stat by placement date (UTC), with the usual cluster small-sample correction.

---

## 1. Export Totals & Settled Results (Plain Dollars)

- **Total exported tickets:** **658** (620 Kalshi, 38 Dabble) | **Total legs:** **21,871** (21,326 Kalshi, 545 Dabble)
- **Excluded Kalshi orders:** 1 unfilled resting order (`KXNFLRECYDS-26NOV26CHIDET-CHICLOVELAND84-25`)

| Platform / Status | Tickets | Stake ($) | Net P&L ($) | Stake Known | P&L Known |
| --- | ---: | ---: | ---: | ---: | ---: |
| Kalshi — settled | 591 | $1,589.4397 | -$1,529.8797 | 591 / 591 | 591 / 591 |
| Kalshi — cashed out | 18 | $109.9408 | +$1,206.2684 | 18 / 18 | 18 / 18 |
| Kalshi — open | 11 | $50.5671 | *missing (open)* | 11 / 11 | 0 / 11 |
| **Kalshi — realized total** | **609** | **$1,699.3805** | **-$323.6113** | **609 / 609** | **609 / 609** |
| Dabble — settled | 34 | $36.03 | -$17.41 | 16 / 34 | 12 / 34 |
| Dabble — unknown | 4 | $4.90 | *missing* | 3 / 4 | 0 / 4 |

- **Kalshi results breakdown:** 583 lost, 8 won, 18 cashed out, 11 open.
- **Kalshi ticket types:** 614 combos, 6 singles.
- **Kalshi fees summed (617 / 620 known):** **$110.4354** (3 tickets missing fee field: `D26LIVE_PROT_1000X`, `D26LIVE_PROT_500X`, `D26LIVE_PROT_100X_B`).
- **Kalshi ticket `protected_picks` flag:** yes **149**, no **32**, unknown **439**.
- **Dabble:** unchanged from Dec 27. 22 lost (graded from box scores without verified payout receipts), 8 partial_payout (hedge tier), 3 lost, 1 push, 4 blank. Legs: 327 hit, 214 miss, 4 void (545 total). Stake missing on 19 / 38 tickets; P&L missing on 26 / 38 tickets.

### Kalshi open tickets (11), stake $50.5671, P&L missing

| Placed (PT) | Label | Legs | protected_picks | Stake ($) | Fees ($) | Mult |
| --- | --- | ---: | --- | ---: | ---: | ---: |
| 2026-12-27 20:06:22 | `untracked_20261227_36ZKWPHWD` | 2 | *missing* | $0.9967 | $0.0343 | 1.9665x |
| 2026-12-28 04:32:30 | `D28_OPEN_100X` | 89 | yes | $4.9974 | $0.3253 | 164.0193x |
| 2026-12-28 04:32:31 | `D28_OPEN_250X` | 99 | yes | $4.9529 | $0.3233 | 373.8921x |
| 2026-12-28 04:32:31 | `D28_OPEN_1000X` | 112 | yes | $4.8634 | $0.3180 | 934.6239x |
| 2026-12-28 04:32:31 | `D28_OPEN_50X` | 83 | yes | $4.9934 | $0.3237 | 94.4627x |
| 2026-12-28 04:32:34 | `D28_OPEN_500X` | 107 | yes | $4.9546 | $0.3223 | 148.4055x |
| 2026-12-28 06:43:45 | `D28_CONV_250X` | 20 | yes | $4.9974 | $0.3253 | 164.0193x |
| 2026-12-28 06:43:47 | `D28_CONV_100X` | 18 | yes | $4.9688 | $0.3223 | 101.6443x |
| 2026-12-28 06:43:48 | `D28_CONV_500X` | 26 | yes | $4.9035 | $0.3202 | 424.8659x |
| 2026-12-28 06:43:48 | `D28_CONV_50X` | 16 | yes | $4.9715 | $0.3205 | 58.4713x |
| 2026-12-28 06:43:48 | `D28_CONV_1000X` | 27 | yes | $4.9675 | $0.3247 | 718.9572x |

`untracked_20261227_36ZKWPHWD` is an untracked fill backfilled from the Kalshi API. Its two legs are NBA moneylines (`Boston wins`, `Toronto wins`), both `is_protected = no`. The ticket-level protected flag is blank.

---

## 2. Diff vs Previous Drive Export (Dec 27 7:02 AM PT — 580 Kalshi / 38 Dabble / 19,143 legs)

- **Added Kalshi tickets: +40 tickets, +2,728 legs. Removed: 0. Dabble changes: 0.**
- Of the 40 added: 27 settled lost, 2 cashed out, 11 still open.
- Added settled lost: 27 tickets, stake **$83.9390**, net P&L **-$83.9390**.
- Added cashed out: 2 tickets, stake **$6.8976**, proceeds **$523.3150**, net P&L **+$516.4174**.
  - `D27_NBA_YES90_100X` proceeds $260.8182, net **+$257.3245**
  - `D27_NBA_YES90_250X` proceeds $262.4968, net **+$259.0929**
  - Both rows note `later settlement result=yes`. The export status is `cashed_out`. Whether the sale was manual is not in the CSV.
- Added open: 11 tickets, stake **$50.5671**.
- Previously open `D26LATE_BIG_PROT_5` is now **settled / lost (-$4.9784)**.
- Check: -$751.1113 (Dec 27 realized) - $4.9784 - $83.9390 + $516.4174 = **-$323.6113**.
- Added tickets by placement date (PT): Dec 27 **30** tickets, stake $91.8333; Dec 28 **10** tickets, stake $49.5704.
- Added legs by sport: NBA 2,352, NFL 257, NHL 119. Protected legs among the added tickets: 2,063 yes, 665 no. 39 of 40 added tickets have `protected_picks = yes`; the exception is the untracked 2-leg ticket above.
- No other existing ticket changed status, stake, fee, multiplier, or P&L.

### Added tickets

| Placed (PT) | Label | Legs | Stake ($) | Mult | Status / result | Net P&L ($) |
| --- | --- | ---: | ---: | ---: | --- | ---: |
| 2026-12-27 05:29:26 | `untracked_20261227_AIZXQXLK5` | 44 | $9.9569 | 115.4395x | settled / lost | -9.9569 |
| 2026-12-27 12:21:02 | `D27_PROT_A_50X` | 39 | $2.4958 | 55.0365x | settled / lost | -2.4958 |
| 2026-12-27 12:21:21 | `D27_PROT_B_50X` | 38 | $2.4857 | 58.4705x | settled / lost | -2.4857 |
| 2026-12-27 12:21:41 | `D27_PROT_B_100X` | 45 | $2.4871 | 116.8791x | settled / lost | -2.4871 |
| 2026-12-27 12:22:00 | `D27_PROT_B_250X` | 56 | $2.4787 | 245.9959x | settled / lost | -2.4787 |
| 2026-12-27 12:22:22 | `D27_PROT_A_100X` | 45 | $2.4863 | 100.5510x | settled / lost | -2.4863 |
| 2026-12-27 12:22:44 | `D27_PROT_A_250X` | 59 | $2.4833 | 239.6932x | settled / lost | -2.4833 |
| 2026-12-27 12:24:21 | `D27_PROT_B_500X` | 76 | $2.3776 | 584.1521x | settled / lost | -2.3776 |
| 2026-12-27 12:25:32 | `D27_PROT_A_500X` | 68 | $2.4200 | 491.9298x | settled / lost | -2.4200 |
| 2026-12-27 12:27:34 | `D27_PROT_C90_50X` | 46 | $3.4885 | 51.9822x | settled / lost | -3.4885 |
| 2026-12-27 12:27:56 | `D27_PROT_C90_100X` | 57 | $3.4755 | 102.7593x | settled / lost | -3.4755 |
| 2026-12-27 12:28:32 | `D27_PROT_C90_250X` | 77 | $3.4486 | 267.0794x | settled / lost | -3.4486 |
| 2026-12-27 12:30:44 | `D27_PROT_C90_500X` | 116 | $3.4041 | 467.3482x | settled / lost | -3.4041 |
| 2026-12-27 12:34:38 | `D27_PROT_C90_1000X` | 124 | $3.3879 | 491.9449x | settled / lost | -3.3879 |
| 2026-12-27 12:35:12 | `D27_PROT_A_1000X` | 73 | $2.4200 | 491.9298x | settled / lost | -2.4200 |
| 2026-12-27 12:35:36 | `D27_PROT_B_1000X` | 88 | $2.4200 | 491.9298x | settled / lost | -2.4200 |
| 2026-12-27 13:39:01 | `D27_NBA_NO90_100X` | 49 | $3.4757 | 119.8780x | settled / lost | -3.4757 |
| 2026-12-27 13:39:28 | `D27_NBA_NO90_250X` | 59 | $3.4233 | 292.1158x | settled / lost | -3.4233 |
| 2026-12-27 13:39:55 | `D27_NBA_NO90_500X` | 73 | $3.3505 | 549.7985x | settled / lost | -3.3505 |
| 2026-12-27 13:40:31 | `D27_NBA_NO90_1000X` | 88 | $3.1208 | 1869.1778x | settled / lost | -3.1208 |
| 2026-12-27 13:44:12 | `D27_NBA_YES90_100X` | 77 | $3.4937 | 133.5719x | cashed out | +257.3245 |
| 2026-12-27 13:44:40 | `D27_NBA_YES90_250X` | 97 | $3.4039 | 311.5838x | cashed out | +259.0929 |
| 2026-12-27 13:45:08 | `D27_NBA_YES90_500X` | 110 | $3.3286 | 584.1615x | settled / lost | -3.3286 |
| 2026-12-27 13:45:36 | `D27_NBA_YES90_1000X` | 129 | $3.3704 | 1038.4524x | settled / lost | -3.3704 |
| 2026-12-27 14:42:49 | `D27_PM_PROT_50X` | 49 | $2.4943 | 66.8163x | settled / lost | -2.4943 |
| 2026-12-27 14:43:18 | `D27_PM_PROT_100X` | 58 | $2.4978 | 131.6919x | settled / lost | -2.4978 |
| 2026-12-27 14:43:45 | `D27_PM_PROT_250X` | 72 | $2.4238 | 322.3244x | settled / lost | -2.4238 |
| 2026-12-27 14:44:14 | `D27_PM_PROT_500X` | 103 | $2.3601 | 623.1007x | settled / lost | -2.3601 |
| 2026-12-27 14:44:55 | `D27_PM_PROT_1000X` | 114 | $2.3777 | 1168.2592x | settled / lost | -2.3777 |
| 2026-12-27 20:06:22 | `untracked_20261227_36ZKWPHWD` | 2 | $0.9967 | 1.9665x | open | *missing* |
| 2026-12-28 04:32:30 | `D28_OPEN_100X` | 89 | $4.9974 | 164.0193x | open | *missing* |
| 2026-12-28 04:32:31 | `D28_OPEN_250X` | 99 | $4.9529 | 373.8921x | open | *missing* |
| 2026-12-28 04:32:31 | `D28_OPEN_1000X` | 112 | $4.8634 | 934.6239x | open | *missing* |
| 2026-12-28 04:32:31 | `D28_OPEN_50X` | 83 | $4.9934 | 94.4627x | open | *missing* |
| 2026-12-28 04:32:34 | `D28_OPEN_500X` | 107 | $4.9546 | 148.4055x | open | *missing* |
| 2026-12-28 06:43:45 | `D28_CONV_250X` | 20 | $4.9974 | 164.0193x | open | *missing* |
| 2026-12-28 06:43:47 | `D28_CONV_100X` | 18 | $4.9688 | 101.6443x | open | *missing* |
| 2026-12-28 06:43:48 | `D28_CONV_500X` | 26 | $4.9035 | 424.8659x | open | *missing* |
| 2026-12-28 06:43:48 | `D28_CONV_50X` | 16 | $4.9715 | 58.4713x | open | *missing* |
| 2026-12-28 06:43:48 | `D28_CONV_1000X` | 27 | $4.9675 | 718.9572x | open | *missing* |

---

## 3. Four finished `D26LATE` tickets — receipt answer to Claude

Saved receipts: `data/real_bets/2026-12-26_D26LATE_PROT_{100X,250X,500X,1000X}.json`. All four have `live: true`. The label is the **target** multiplier, not the filled multiplier. Each receipt says `under_target: true` and gives the same override reason: "Limited Dec 26 live inventory and maker quotes; accepted best available quote after urgent instruction to place live tickets now."

| Ticket | Target in name | `posted_mult` (1 / product of leg `side_ask`) | Accepted quote (`fill_multiple`, before fee) | Export `filled_mult` (contracts / all-in) | Quote created before receipt time |
| --- | ---: | ---: | ---: | ---: | ---: |
| `D26LATE_PROT_100X` | 100x | 25.08x | 10.10x | 9.5017x | 90 s |
| `D26LATE_PROT_250X` | 250x | 17.45x | 10.53x | 9.8991x | 30 s |
| `D26LATE_PROT_500X` | 500x | 54.10x | 19.61x | 18.3864x | 30 s |
| `D26LATE_PROT_1000X` | 1000x | 302.92x | 58.82x | 55.0365x | 30 s |

- Claude's "leg prices multiplied together" matches `posted_mult`. The accepted RFQ quote is lower than that posted product, and the fee-inclusive export multiplier is lower again.
- Claude's second check already noted these four were placed 38 to 45 minutes after the scheduled 7:30 PM PT start of Memphis at Clippers. The receipts agree they were live.
- **Leg-price age is missing.** These receipts store leg bid/ask but no timestamp for when each leg price was fetched. The only timing available is the accepted quote's `created_ts`, 30 to 90 seconds before the receipt time.

---

## 4. Fills & CLV Snapshot (Kalshi Legs)

- **Coverage (all 21,871 legs, from `export_summary.json`):** fill price **17,726**, model probability **11,354**, result **20,557**.
- **Closing price coverage:** Kalshi **9,161 / 21,326** (`clv_ledger` 8,621; `postmortem kalshi close mid` 336; `same market+side close` 204). Unchanged from Dec 27, so the new legs have no closing prices yet. Dabble **0 / 545** (*missing*).
- **`PROT` legs closing price coverage:** **0 / 4,788** (`is_protected == "yes"`).

### Unfiltered CLV (`closing_market_price - fill_price`, Kalshi legs with both)

> **Caveat:** Mixes ask/fill-to-close and potentially live + pregame legs because entry bid/ask and game-start/live flags are not yet exported. Claude Audit 1's clearly-pregame ask-to-close baseline was **-1.05 pts**. Closing prices did not change since Dec 27, so these leg-level figures match the Dec 27 summary.

| Slice | n | Mean CLV (pts) | SD (pts) | SE (pts) | t-stat | % Pos / Flat / Neg |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| **Overall** | 8,893 | -1.79 | 5.05 | 0.054 | -33.36 | 17.9% / 8.1% / 74.1% |
| Source: `clv_ledger` | 8,511 | -1.85 | 5.14 | 0.056 | -33.13 | 17.3% / 7.9% / 74.8% |
| Source: `postmortem_mid` | 334 | -0.49 | 1.89 | 0.104 | -4.76 | 31.4% / 11.1% / 57.5% |
| Source: `same_market_side` | 48 | -0.32 | 1.21 | 0.175 | -1.84 | 27.1% / 20.8% / 52.1% |
| Sport: NBA | 5,405 | -2.20 | 5.91 | 0.080 | -27.42 | 19.2% / 6.9% / 73.9% |
| Sport: NHL | 2,317 | -1.07 | 3.25 | 0.067 | -15.88 | 15.5% / 11.0% / 73.4% |
| Sport: NCAAB | 617 | -0.93 | 2.09 | 0.084 | -11.10 | 18.6% / 8.9% / 72.4% |
| Sport: NFL | 554 | -1.68 | 3.96 | 0.168 | -9.98 | 13.9% / 6.1% / 80.0% |
| Sport: NCAAF / MLB | 0 | *missing* | — | — | — | — |
| Protected (`is_protected == "yes"`) | 0 | *missing* | — | — | — | — |

The leg-level t-stats above treat repeated markets as independent and are **overstated**. Use the clustered table.

### Clustered check (each market+side once; t grouped by placement date UTC)

| Measure | Leg-level | Each market+side once | t by placement date | Dates |
| --- | ---: | ---: | ---: | ---: |
| Close minus fill | -1.79 pts, t = -33.36 | -1.94 pts (n = 5,308) | **-4.89** | 45 |
| Model minus close | +0.91 pts, t = +9.91 | +0.57 pts (n = 4,182) | **+0.52** | 37 |
| Model Brier minus close Brier | +0.0029 | +0.0016 (n = 4,160) | **+0.55** | 37 |
| Hit rate minus fill, PROT legs, games before Dec 27 | not shown | -5.81 pts (n = 794) | **-4.69** | 9 |

- Closing value is still clearly negative. It mixes live and pregame legs.
- The model is not shown to be better or worse than the close. Do not quote the leg-level +9.91.
- PROT legs with a settled hit/miss and a fill, games before Dec 27: unique-market hit rate is **5.81 pts below** the fill. Nine placement dates is a small sample. This overlaps Audit 1.
- Claude's Dec 27 clustered counts were close but not identical (CLV n = 5,283, mean -1.95, t = -5.0, 44 dates; PROT n = 783, -5.7 pts, t = -4.7). The difference is in how duplicates and dates were counted. The direction and the conclusion are the same.

---

## 5. Calibration Snapshot (Kalshi settled hit/miss legs, games before Dec 27, 2026)

Games dated Dec 27 or later are excluded, per Claude's holdout request. Game date is the date encoded in the market ticker, because game start time is not exported.

- **Model probability vs actual hit (`n=9,216`):** mean pred **85.68%**, actual hit **85.53%** (gap **-0.15 pts**), Brier **0.1199**, log-loss **0.3988**.
- **Fill price vs actual hit (`n=14,700`):** mean fill **86.19%**, actual hit **84.93%** (gap **-1.27 pts**), Brier **0.1206**.
- **Common subset (`n=6,610`, model + close + result):** model Brier **0.1197** vs closing-market Brier **0.1167** (model worse by **+0.0029**). None of this common subset is on a Dec 27+ game, because those legs still have no closing price.

### By Probability Bin (Model vs Actual Hit)

| Bin | n | Mean Pred | Actual Hit | Gap (pts) |
| --- | ---: | ---: | ---: | ---: |
| [0.2, 0.4) | 24 | 30.67% | 33.33% | +2.66 |
| [0.4, 0.5) | 28 | 46.58% | 57.14% | +10.56 |
| [0.5, 0.6) | 104 | 55.80% | 60.58% | +4.78 |
| [0.6, 0.7) | 250 | 65.21% | 68.40% | +3.19 |
| [0.7, 0.8) | 1,425 | 76.61% | 82.67% | +6.06 |
| [0.8, 0.9) | 4,289 | 85.74% | 84.26% | -1.48 |
| [0.9, 1.0) | 3,096 | 93.20% | 91.47% | -1.73 |

### By Sport (Model vs Actual Hit)

| Sport | n | Mean Pred | Actual Hit | Gap (pts) |
| --- | ---: | ---: | ---: | ---: |
| NBA | 6,006 | 85.94% | 86.35% | +0.40 |
| NHL | 1,675 | 86.08% | 84.18% | -1.90 |
| NCAAB | 786 | 88.03% | 84.10% | -3.94 |
| NFL | 707 | 79.86% | 83.17% | +3.30 |
| NCAAF | 42 | 85.39% | 88.10% | +2.70 |
| MLB | 0 | *missing* | — | — |

If Dec 27+ games were included, model calibration would be n=10,631, mean pred 86.24%, actual hit 86.74%. Those games are held out of the tables above.

---

## 6. Missing Fields & Hygiene Flags

- **Still missing from the CSV export:** game start time, live/pregame flag, bid & ask at entry, model-probability timestamp, PROT closing prices (0 / 4,788), Dabble closing prices (0 / 545), Dabble P&L on 26 / 38 tickets, Kalshi fees on 3 / 620 tickets, leg-price timestamps on the `D26LATE` receipts.
- **Historical non-core sport legs:** 4 `ncaawb` legs on 1 older ticket (`KXMVECROSSCATEGORY-S2026EVPMM7CPNNTAVGTO-CXV4QOBL2`, placed 2026-11-28 PT). No non-core sport on the 40 newly added tickets.
- **No promotion candidates.** Closing value remains negative after clustering. The model-vs-close clustered t-stats are about +0.5. Nothing here clears the forward `t-stat >= 3` promotion bar as a positive edge.
