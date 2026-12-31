# Daily CLV, Calibration & Settled Results Summary

**Generated:** 2026-12-30 07:06 AM PT (Claude Bridge daily automated refresh)  
**Sources:** Read-only `export_summary.json`, `real_tickets_export.csv`, and `real_ticket_legs_export.csv` built by `export_tickets_for_claude.py` from append-only logs/receipts (no live DBs opened).  
**Date range:** 2026-09-26 15:25:33 PT → 2026-12-30 04:44:21 PT (`2026-12-30T12:44:21Z`)  
**Standing rules enforced:** Core 6 sports ONLY (NFL, NBA, NHL, MLB, NCAAF, NCAAB) · `*PROT` always on Kalshi · 16-leg Dabble · plain dollars (never units) · auto cash-out locked OFF · `t-stat >= 3` forward promotion bar.

**Holdout:** Leg hit-rate and calibration tables exclude games dated Dec 27, 2026 or later (game date parsed from the Kalshi ticker), per Claude's Dec 27 request. Ticket P&L is reported in full. The line that previously showed calibration with Dec 27+ games included is omitted, per Action Inbox row 11. Clustered figures keep the first occurrence of each market+side and use a placement-date (UTC) cluster-robust t-stat with the G/(G-1) correction.

The previous local and Drive export was the Dec 28 7:07 AM PT build. No newer daily export was on Drive before this refresh.

---

## 1. Export Totals & Settled Results (Plain Dollars)

- **Total exported tickets:** **719** (681 Kalshi, 38 Dabble) | **Total legs:** **24,798** (24,253 Kalshi, 545 Dabble)
- **Excluded Kalshi orders:** 1 unfilled resting order (`KXNFLRECYDS-26NOV26CHIDET-CHICLOVELAND84-25`)

| Platform / Status | Tickets | Stake ($) | Net P&L ($) | Stake Known | P&L Known |
| --- | ---: | ---: | ---: | ---: | ---: |
| Kalshi — settled | 657 | $1,889.4860 | -$1,827.9660 | 657 / 657 | 657 / 657 |
| Kalshi — cashed out | 19 | $114.9173 | +$1,207.2297 | 19 / 19 | 19 / 19 |
| Kalshi — open | 5 | $12.4906 | *missing (open)* | 5 / 5 | 0 / 5 |
| **Kalshi — realized total** | **676** | **$2,004.4033** | **-$620.7363** | **676 / 676** | **676 / 676** |
| Dabble — settled | 34 | $36.03 | -$17.41 | 16 / 34 | 12 / 34 |
| Dabble — unknown | 4 | $4.90 | *missing* | 3 / 4 | 0 / 4 |

- **Kalshi results breakdown:** 648 lost, 9 won, 19 cashed out, 5 open.
- **Kalshi ticket types:** 675 combos, 6 singles.
- **Kalshi fees summed (642 / 681 known):** **$122.8892**. Fees are missing on 39 Kalshi tickets.
- **Kalshi ticket `protected_picks` flag:** yes **202**, no **39**, unknown **440**.
- **Dabble:** unchanged. 22 lost (graded from box scores without verified payout receipts), 8 partial_payout (hedge tier), 3 lost, 1 push, 4 blank. Legs: 327 hit, 214 miss, 4 void (545 total). Stake missing on 19 / 38 tickets; P&L missing on 26 / 38 tickets.

### Kalshi open tickets (5), stake $12.4906, P&L missing

| Placed (PT) | Label | Legs | protected_picks | Stake ($) | Fees ($) | Mult |
| --- | --- | ---: | --- | ---: | ---: | ---: |
| 2026-12-30 04:41:31 | `D30_AM_50X` | 17 | yes | $2.4988 | $0.1327 | 4.7583x |
| 2026-12-30 04:41:53 | `D30_AM_100X` | 17 | yes | $2.4978 | $0.1285 | 4.2157x |
| 2026-12-30 04:42:15 | `D30_AM_250X` | 17 | yes | $2.4971 | $0.1288 | 4.2529x |
| 2026-12-30 04:44:10 | `D30_AM_500X` | 4 | yes | $2.4985 | $0.0566 | 1.4609x |
| 2026-12-30 04:44:21 | `D30_AM_1000X` | 5 | yes | $2.4984 | $0.0686 | 1.6290x |

All five have ticket-level `protected_picks = yes`. On the legs, each ticket has only 1 leg marked `is_protected = yes`; the rest are `no`.

---

## 2. Diff vs Previous Export (Dec 28 7:07 AM PT — 620 Kalshi / 38 Dabble / 21,871 legs)

- **Added Kalshi tickets: +61 tickets, +2,927 legs. Removed: 0. Dabble changes: 0.**
- Of the 61 added: 55 settled lost, 1 cashed out, 5 still open.
- Added settled lost: 55 tickets, stake **$249.4792**, net P&L **-$249.4792**.
- Added cashed out: 1 ticket, `D29_RINSER_NBA`, stake **$4.9765**, proceeds **$5.9378**, net P&L **+$0.9613**. The row notes `later settlement result=no`. Who sold it is not in the CSV.
- Added open: 5 tickets, stake **$12.4906**.
- The 11 tickets that were open on Dec 28 have settled:
  - `untracked_20261227_36ZKWPHWD` is now **settled / won (+$0.9633)**.
  - The other 10 (`D28_OPEN_*` and `D28_CONV_*`) are now **settled / lost**, combined **-$49.5704**.
- Check: -$323.6113 (Dec 28 realized) + $0.9633 - $49.5704 - $249.4792 + $0.9613 = **-$620.7363**.
- Added tickets by placement date (PT): Dec 28 **20** tickets, stake $99.5219, all settled lost; Dec 29 **36** tickets, stake $154.9338 (35 lost, 1 cashed out); Dec 30 **5** tickets, stake $12.4906, all open.
- Added legs by sport: NBA 1,463, NCAAB 719, NHL 527, NFL 194, NCAAF 24. Protected legs among the added tickets: 1,092 yes, 1,835 no.
- Added ticket-level `protected_picks`: yes 53, no 7, blank 1. The 8 that are not yes are `D29_RINSER_CBB`, `D29_RINSER_CBB_ML`, `D29_RINSER_CBB_ALT80`, `D29_RINSER_CBB_ALT90`, `D29_RINSER_CBB_90FLOOR`, `D29_RINSER_LOCKS75`, `D29_NIGHT_2` (all `no`), and `untracked_20261229_5UBI6HWBR` (blank; untracked fill, placer not recorded). Those 8 lost, stake **$53.1356**, net P&L **-$53.1356**.

### Previously open tickets, now settled

| Label | Result | Stake ($) | Net P&L ($) |
| --- | --- | ---: | ---: |
| `untracked_20261227_36ZKWPHWD` | won | $0.9967 | +0.9633 |
| `D28_OPEN_100X` | lost | $4.9974 | -4.9974 |
| `D28_OPEN_250X` | lost | $4.9529 | -4.9529 |
| `D28_OPEN_1000X` | lost | $4.8634 | -4.8634 |
| `D28_OPEN_50X` | lost | $4.9934 | -4.9934 |
| `D28_OPEN_500X` | lost | $4.9546 | -4.9546 |
| `D28_CONV_250X` | lost | $4.9974 | -4.9974 |
| `D28_CONV_100X` | lost | $4.9688 | -4.9688 |
| `D28_CONV_500X` | lost | $4.9035 | -4.9035 |
| `D28_CONV_50X` | lost | $4.9715 | -4.9715 |
| `D28_CONV_1000X` | lost | $4.9675 | -4.9675 |

On the ten `D28_OPEN_*` / `D28_CONV_*` tickets, the graded leg list has the same market+side set as the Dec 28 placement-row legs, in a different order. `BOWL20_ML` and `BOWL20_SPREAD80` only changed previously unfinalized leg results.

### Export revisions on older tickets (not P&L changes)

- 35 older tickets lost a previously recorded `fees_usd` (those fees summed to $3.4094 on Dec 28). The note `entry totals from Kalshi settlement snapshot (...)` is gone from all 67 tickets that had it on Dec 28. Stake and net P&L on those tickets did not change.
- 11 older tickets changed `fill_price_or_mult`. The large changes are `15` (6.6667x → 60.6061x) and the six `D18_80P_*` tickets, whose multipliers roughly halved. Smaller changes: `D25W4_35`, `D25W4_45`, `D25W4_50`, `D25W5_90PLUS`. Stake and net P&L on these tickets did not change.
- 15 older tickets changed `fees_usd` without going blank, including the `D18_80P_*` fee reductions.

### Added tickets

| Placed (PT) | Label | Legs | protected_picks | Stake ($) | Mult | Status / result | Net P&L ($) |
| --- | --- | ---: | --- | ---: | ---: | --- | ---: |
| 2026-12-28 15:33:29 | `D28_PM_100X` | 63 | yes | $4.9728 | 77.9420x | settled / lost | -4.9728 |
| 2026-12-28 15:33:29 | `D28_PM_250X` | 70 | yes | $4.9487 | 150.7992x | settled / lost | -4.9487 |
| 2026-12-28 15:33:29 | `D28_PM_500X` | 77 | yes | $4.9373 | 259.6662x | settled / lost | -4.9373 |
| 2026-12-28 15:33:30 | `D28_PM_1000X` | 82 | yes | $4.9377 | 389.4668x | settled / lost | -4.9377 |
| 2026-12-28 15:33:30 | `D28_PM_50X` | 33 | yes | $4.9801 | 42.5413x | settled / lost | -4.9801 |
| 2026-12-28 17:31:34 | `D28_EVE_85_100X` | 43 | yes | $4.9984 | 23.4255x | settled / lost | -4.9984 |
| 2026-12-28 17:31:35 | `D28_EVE_85_50X` | 36 | yes | $4.9966 | 16.4572x | settled / lost | -4.9966 |
| 2026-12-28 17:31:35 | `D28_EVE_90A_1000X` | 91 | yes | $4.9934 | 94.4627x | settled / lost | -4.9934 |
| 2026-12-28 17:31:35 | `D28_EVE_90A_100X` | 65 | yes | $4.9945 | 40.6948x | settled / lost | -4.9945 |
| 2026-12-28 17:31:35 | `D28_EVE_90A_250X` | 78 | yes | $4.9715 | 58.4713x | settled / lost | -4.9715 |
| 2026-12-28 17:31:35 | `D28_EVE_90A_500X` | 83 | yes | $4.9916 | 55.0365x | settled / lost | -4.9916 |
| 2026-12-28 17:31:35 | `D28_EVE_90A_50X` | 62 | yes | $4.9992 | 25.3201x | settled / lost | -4.9992 |
| 2026-12-28 17:31:35 | `D28_EVE_90B_1000X` | 91 | yes | $4.9761 | 99.4835x | settled / lost | -4.9761 |
| 2026-12-28 17:31:35 | `D28_EVE_90B_100X` | 72 | yes | $4.9944 | 22.8556x | settled / lost | -4.9944 |
| 2026-12-28 17:31:35 | `D28_EVE_90B_250X` | 79 | yes | $4.9765 | 49.2495x | settled / lost | -4.9765 |
| 2026-12-28 17:31:35 | `D28_EVE_90B_500X` | 80 | yes | $4.9765 | 49.2495x | settled / lost | -4.9765 |
| 2026-12-28 17:31:35 | `D28_EVE_90B_50X` | 60 | yes | $4.9943 | 17.0534x | settled / lost | -4.9943 |
| 2026-12-28 17:32:21 | `D28_EVE_85_1000X` | 47 | yes | $4.8904 | 292.1172x | settled / lost | -4.8904 |
| 2026-12-28 17:32:22 | `D28_EVE_85_250X` | 36 | yes | $4.9945 | 110.0110x | settled / lost | -4.9945 |
| 2026-12-28 17:32:22 | `D28_EVE_85_500X` | 40 | yes | $4.9974 | 164.0193x | settled / lost | -4.9974 |
| 2026-12-29 07:28:12 | `D29_OPEN_50X` | 53 | yes | $4.9901 | 31.2138x | settled / lost | -4.9901 |
| 2026-12-29 07:28:19 | `D29_OPEN_100X` | 35 | yes | $4.9837 | 51.9815x | settled / lost | -4.9837 |
| 2026-12-29 07:28:26 | `D29_OPEN_250X` | 44 | yes | $4.9698 | 118.3609x | settled / lost | -4.9698 |
| 2026-12-29 07:28:33 | `D29_OPEN_500X` | 57 | yes | $4.9152 | 274.9329x | settled / lost | -4.9152 |
| 2026-12-29 07:29:59 | `D29_OPEN_1000X` | 58 | yes | $4.9863 | 135.5053x | settled / lost | -4.9863 |
| 2026-12-29 09:13:04 | `D29_RINSER_CBB` | 53 | no | $2.9961 | 4672.7379x | settled / lost | -2.9961 |
| 2026-12-29 09:25:10 | `D29_RINSER_CBB_ML` | 40 | no | $3.0094 | 3115.2389x | settled / lost | -3.0094 |
| 2026-12-29 09:32:08 | `D29_RINSER_CBB_ALT80` | 53 | no | $4.9951 | 2559.1740x | settled / lost | -4.9951 |
| 2026-12-29 09:32:08 | `D29_RINSER_NBA` | 9 | yes | $4.9765 | 49.2495x | cashed out | +0.9613 |
| 2026-12-29 09:38:16 | `D29_RINSER_CBB_ALT90` | 53 | no | $9.9889 | 254.4484x | settled / lost | -9.9889 |
| 2026-12-29 09:43:41 | `D29_RINSER_CBB_90FLOOR` | 53 | no | $21.9377 | 46.2496x | settled / lost | -21.9377 |
| 2026-12-29 09:58:28 | `D29_RETRY_1000X` | 78 | yes | $4.9755 | 1362.2269x | settled / lost | -4.9755 |
| 2026-12-29 09:58:28 | `D29_RETRY_500X` | 81 | yes | $5.0385 | 934.6194x | settled / lost | -5.0385 |
| 2026-12-29 10:07:24 | `D29_RINSER_LOCKS75` | 35 | no | $4.9994 | 71.9506x | settled / lost | -4.9994 |
| 2026-12-29 12:35:28 | `untracked_20261229_5UBI6HWBR` | 29 | *missing* | $3.2099 | 1557.6809x | settled / lost | -3.2099 |
| 2026-12-29 15:30:17 | `D29_PM_50X` | 42 | yes | $4.9715 | 58.4713x | settled / lost | -4.9715 |
| 2026-12-29 15:31:03 | `D29_PM_100X` | 48 | yes | $4.9844 | 126.1977x | settled / lost | -4.9844 |
| 2026-12-29 15:33:16 | `D29_PM_250X` | 62 | yes | $4.8904 | 292.1172x | settled / lost | -4.8904 |
| 2026-12-29 15:34:17 | `D29_PM_500X` | 70 | yes | $4.8145 | 519.2647x | settled / lost | -4.8145 |
| 2026-12-29 15:35:02 | `D29_PM_1000X` | 81 | yes | $4.9786 | 1038.4445x | settled / lost | -4.9786 |
| 2026-12-29 15:59:23 | `D29_NBANHL_50X` | 54 | yes | $2.9970 | 36.0060x | settled / lost | -2.9970 |
| 2026-12-29 16:01:41 | `D29_NBANHL_100X` | 71 | yes | $2.9792 | 119.8778x | settled / lost | -2.9792 |
| 2026-12-29 16:03:05 | `D29_NBANHL_250X` | 81 | yes | $2.9491 | 274.9347x | settled / lost | -2.9491 |
| 2026-12-29 16:03:42 | `D29_NBANHL_500X` | 95 | yes | $2.9860 | 551.1052x | settled / lost | -2.9860 |
| 2026-12-29 16:05:18 | `D29_NBANHL_1000X` | 88 | yes | $2.9343 | 292.1106x | settled / lost | -2.9343 |
| 2026-12-29 19:55:14 | `D29_LIVE_50X` | 26 | yes | $2.4987 | 4.0221x | settled / lost | -2.4987 |
| 2026-12-29 19:56:57 | `D29_LIVE_100X` | 14 | yes | $2.4968 | 1.9665x | settled / lost | -2.4968 |
| 2026-12-29 19:57:26 | `D29_LIVE_250X` | 14 | yes | $2.4949 | 1.7876x | settled / lost | -2.4949 |
| 2026-12-29 20:03:01 | `D29_LIVE80_50X` | 14 | yes | $1.9986 | 9.5017x | settled / lost | -1.9986 |
| 2026-12-29 20:16:37 | `D29_LIVE80_100X` | 8 | yes | $1.9981 | 4.0388x | settled / lost | -1.9981 |
| 2026-12-29 20:17:43 | `D29_LIVE_500X` | 18 | yes | $2.4967 | 2.7636x | settled / lost | -2.4967 |
| 2026-12-29 20:18:12 | `D29_LIVE_1000X` | 16 | yes | $2.4988 | 2.1490x | settled / lost | -2.4988 |
| 2026-12-29 20:22:26 | `D29_LIVE80_250X` | 14 | yes | $1.9987 | 7.9151x | settled / lost | -1.9987 |
| 2026-12-29 20:22:58 | `D29_LIVE80_500X` | 15 | yes | $1.9982 | 5.7952x | settled / lost | -1.9982 |
| 2026-12-29 20:24:52 | `D29_LIVE80_1000X` | 15 | yes | $1.9981 | 4.8546x | settled / lost | -1.9981 |
| 2026-12-29 21:28:51 | `D29_NIGHT_2` | 2 | no | $1.9991 | 2.3761x | settled / lost | -1.9991 |
| 2026-12-30 04:41:31 | `D30_AM_50X` | 17 | yes | $2.4988 | 4.7583x | open | *missing* |
| 2026-12-30 04:41:53 | `D30_AM_100X` | 17 | yes | $2.4978 | 4.2157x | open | *missing* |
| 2026-12-30 04:42:15 | `D30_AM_250X` | 17 | yes | $2.4971 | 4.2529x | open | *missing* |
| 2026-12-30 04:44:10 | `D30_AM_500X` | 4 | yes | $2.4985 | 1.4609x | open | *missing* |
| 2026-12-30 04:44:21 | `D30_AM_1000X` | 5 | yes | $2.4984 | 1.6290x | open | *missing* |

---

## 3. Fills & CLV Snapshot (Kalshi Legs)

- **Coverage (all 24,798 legs, from `export_summary.json`):** fill price **20,623**, model probability **12,591**, result **24,023**.
- **Closing price coverage:** Kalshi **9,161 / 24,253** (`clv_ledger` 8,621; `postmortem kalshi close mid` 336; `same market+side close` 204). Unchanged from Dec 28, so the newer legs have no closing prices yet. Dabble **0 / 545** (*missing*).
- **`PROT` legs closing price coverage:** **0 / 5,880** (`is_protected == "yes"`).

### Unfiltered CLV (`closing_market_price - fill_price`, Kalshi legs with both)

> **Caveat:** Mixes ask/fill-to-close and potentially live + pregame legs because entry bid/ask and game-start/live flags are not yet exported. Claude Audit 1's clearly-pregame ask-to-close baseline was **-1.05 pts**. Closing prices did not change since Dec 28, so these leg-level figures match the Dec 28 summary.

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
- PROT legs with a settled hit/miss and a fill, games before Dec 27: unique-market hit rate is **5.81 pts below** the fill. Nine placement dates is a small sample.

---

## 4. Calibration Snapshot (Kalshi settled hit/miss legs, games before Dec 27, 2026)

Games dated Dec 27 or later are excluded. Game date is the date encoded in the market ticker, because game start time is not exported.

- **Model probability vs actual hit (`n=9,216`):** mean pred **85.68%**, actual hit **85.53%** (gap **-0.15 pts**), Brier **0.1199**, log-loss **0.3988**.
- **Fill price vs actual hit (`n=14,700`):** mean fill **86.19%**, actual hit **84.93%** (gap **-1.27 pts**), Brier **0.1206**.
- **Common subset (`n=6,610`, model + close + result):** model Brier **0.1197** vs closing-market Brier **0.1167** (model worse by **+0.0029**).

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

---

## 5. Missing Fields & Hygiene Flags

- **Still missing from the CSV export:** game start time, live/pregame flag, bid & ask at entry, model-probability timestamp, PROT closing prices (0 / 5,880), Dabble closing prices (0 / 545), Dabble P&L on 26 / 38 tickets, Kalshi fees on 39 / 681 tickets.
- **Historical non-core sport legs:** 4 `ncaawb` legs on 1 older ticket (`KXMVECROSSCATEGORY-S2026EVPMM7CPNNTAVGTO-CXV4QOBL2`, placed 2026-11-28 PT). No non-core sport on the 61 newly added tickets.
- **Standing-rule flag:** 7 added Kalshi tickets have `protected_picks = no`, and 1 untracked added ticket has the flag blank. `*PROT` is supposed to be on for Kalshi tickets.
- **No promotion candidates.** Closing value remains negative after clustering. The model-vs-close clustered t-stats are about +0.5. Nothing here clears the forward `t-stat >= 3` promotion bar as a positive edge.
