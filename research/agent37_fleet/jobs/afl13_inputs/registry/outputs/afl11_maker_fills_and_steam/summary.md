# AFL-11 — Passive maker fills, structural pockets, pregame steam, and Dabble payouts

Research/paper only. No live models, parlay builders, or trading scripts were changed; no protected databases were opened; no git push; no real bets.

**0 candidates cleared the full promotion bar.** 11,132 tests are logged (8,505 with computable p-values); 515 passed BH and 164 passed Bonferroni, including negative, diagnostic, and all-win results.

## Batch telemetry

| Batch | Succeeded | Wall time | Estimated cost | Deleted | Cleanup errors |
|---|---|---|---|---|---|
| e193d7abf83c4d219c0ecbc0c3ff3104 | 36/36 | 134.8 s | USD 0.01272 | 36/36 | [] |

Remaining Agent37 balance after the batch: **USD 55.558628**. Auto top-up: off. AFL-11 sandboxes remaining: 0.

Maximum date across all staged inputs: **2026-12-26**. Rows dated December 27 or later, including the final holdout: **0**. Walk-forward folds: 35; overlapping training/test games: **0**. NCAAB is shadow-only and excluded from pooled results. No settled multi-timestamp MLB sequence was available.

All dates through December 26 were available to earlier batches, so forward splits are internal chronological evaluations, not an untouched holdout.

Staged quote data: **2,257,142** pregame observations on **317,705** contract sides and **9,223** games, from 2025-11-03 to 2026-12-25. Both sides of a binary contract are included and clustered by game and date. The main candle exports do not contain trade lows; 13,000 side-specific trade observations were added from a small trade export. Sportsbook game snapshots are staged separately because they are not Kalshi order books.

## Track 1 — Passive maker fills and adverse selection

Orders are posted at the earliest valid quote in each entry window and remain active only before tipoff. Cross-through: a later ask is at or below the limit. Strict: cross-through or a later observed trade low at or below the limit. Touch: a later bid falls below the limit, or a later trade low or college last-trade price is at or below the limit. Touch is an optimistic diagnostic. Non-passive initial limits are excluded.

Adverse selection = [hit rate − initial midpoint] for filled orders minus the same residual for unfilled orders, in percentage points. Winner/loser fill ratio = fill rate among winners divided by fill rate among losers. ROI is per filled contract.

| Window | Limit | Fill rule | Posted | Fill rate | Filled residual pp | Unfilled residual pp | Adverse selection pp | Win/loss fill ratio | ROI maker fee | ROI zero fee | t game / date |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 180-60m | bid | cross | 103,360 | 6.9% | -2.47 | 0.18 | -2.66 | 0.83 | -4.4% | -3.8% | -3.47 / -3.51 |
| 180-60m | bid | strict | 103,360 | 6.9% | -2.46 | 0.18 | -2.64 | 0.83 | -4.3% | -3.8% | -3.45 / -3.49 |
| 180-60m | bid | touch | 103,360 | 15.6% | -1.33 | 0.24 | -1.57 | 0.85 | -1.7% | -1.2% | -2.38 / -2.00 |
| 180-60m | bid+0.01 | cross | 46,725 | 12.9% | -1.24 | 0.19 | -1.43 | 0.93 | -2.7% | -2.2% | -2.34 / -1.95 |
| 180-60m | bid+0.01 | strict | 46,725 | 12.9% | -1.24 | 0.19 | -1.43 | 0.93 | -2.7% | -2.2% | -2.34 / -1.95 |
| 180-60m | bid+0.01 | touch | 46,725 | 28.1% | -0.20 | 0.08 | -0.28 | 0.98 | -0.3% | +0.1% | -1.06 / -0.98 |
| 180-60m | mid | cross | 103,360 | 11.6% | -1.64 | 0.22 | -1.86 | 0.89 | -3.8% | -3.3% | -4.46 / -3.75 |
| 180-60m | mid | strict | 103,360 | 11.6% | -1.63 | 0.21 | -1.85 | 0.89 | -3.8% | -3.3% | -4.44 / -3.73 |
| 180-60m | mid | touch | 103,360 | 32.9% | -0.11 | 0.05 | -0.16 | 0.99 | -0.7% | -0.2% | -7.17 / -9.45 |
| 90-30m | bid | cross | 126,575 | 3.4% | -2.55 | 0.08 | -2.63 | 0.78 | -4.7% | -4.2% | -2.93 / -2.20 |
| 90-30m | bid | strict | 126,575 | 3.4% | -2.51 | 0.08 | -2.59 | 0.78 | -4.7% | -4.1% | -2.88 / -2.17 |
| 90-30m | bid | touch | 126,575 | 10.2% | -1.50 | 0.16 | -1.66 | 0.80 | -2.1% | -1.6% | -2.73 / -2.24 |
| 90-30m | bid+0.01 | cross | 50,728 | 7.9% | -0.97 | 0.08 | -1.06 | 0.86 | -2.3% | -1.8% | -1.57 / -1.65 |
| 90-30m | bid+0.01 | strict | 50,728 | 7.9% | -0.97 | 0.08 | -1.05 | 0.86 | -2.3% | -1.8% | -1.56 / -1.65 |
| 90-30m | bid+0.01 | touch | 50,728 | 23.9% | -0.50 | 0.16 | -0.65 | 0.95 | -1.0% | -0.5% | -2.78 / -3.02 |
| 90-30m | mid | cross | 126,575 | 6.1% | -1.71 | 0.10 | -1.81 | 0.82 | -4.2% | -3.6% | -3.98 / -3.38 |
| 90-30m | mid | strict | 126,575 | 6.1% | -1.68 | 0.10 | -1.79 | 0.82 | -4.1% | -3.6% | -3.93 / -3.36 |
| 90-30m | mid | touch | 126,575 | 26.1% | -0.20 | 0.06 | -0.26 | 0.98 | -0.9% | -0.4% | -6.41 / -6.92 |
| 60-15m | bid | cross | 129,026 | 1.9% | -2.95 | 0.06 | -3.02 | 0.77 | -5.6% | -5.0% | -2.65 / -2.77 |
| 60-15m | bid | strict | 129,026 | 1.9% | -2.91 | 0.06 | -2.97 | 0.77 | -5.5% | -4.9% | -2.60 / -2.77 |
| 60-15m | bid | touch | 129,026 | 7.6% | -1.36 | 0.12 | -1.48 | 0.81 | -1.8% | -1.3% | -1.98 / -2.18 |
| 60-15m | bid+0.01 | cross | 48,418 | 5.1% | -0.46 | 0.03 | -0.49 | 0.91 | -1.2% | -0.7% | -0.66 / -0.57 |
| 60-15m | bid+0.01 | strict | 48,418 | 5.1% | -0.43 | 0.02 | -0.46 | 0.92 | -1.2% | -0.6% | -0.63 / -0.54 |
| 60-15m | bid+0.01 | touch | 48,418 | 22.8% | 0.00 | 0.00 | 0.00 | 0.99 | +0.0% | +0.5% | 0.04 / 0.04 |
| 60-15m | mid | cross | 129,026 | 3.6% | -1.62 | 0.06 | -1.68 | 0.84 | -3.9% | -3.4% | -2.49 / -2.53 |
| 60-15m | mid | strict | 129,026 | 3.6% | -1.58 | 0.06 | -1.64 | 0.84 | -3.9% | -3.3% | -2.44 / -2.49 |
| 60-15m | mid | touch | 129,026 | 24.0% | -0.24 | 0.08 | -0.33 | 0.98 | -1.0% | -0.5% | -4.23 / -4.55 |

Quote coverage is sparse: 68,247 of 103,360 orders posted at the bid in the 180–60m window had no subsequent observation. Unfilled orders therefore include orders whose later price path was not recorded.

### Cancellation and replacement guards

If the same observation both crosses the limit and triggers a midpoint-drop guard, the simulation counts a fill first. Discrete snapshots cannot show whether a cancellation would have occurred before the price crossed.

| Window | Limit | Cancel at tipoff | Cancel −3c | Cancel −5c | Replace −3c | Replace −5c |
|---|---|---|---|---|---|---|
| 180-60m | bid | -4.4% (6.9%) | -4.4% (6.9%) | -4.3% (6.9%) | -4.4% (6.9%) | -4.3% (6.9%) |
| 180-60m | bid+0.01 | -2.7% (12.9%) | -2.7% (12.9%) | -2.7% (12.9%) | -2.7% (12.9%) | -2.6% (12.9%) |
| 180-60m | mid | -3.8% (11.6%) | -3.8% (11.6%) | -3.8% (11.6%) | -3.8% (11.6%) | -3.8% (11.6%) |
| 90-30m | bid | -4.7% (3.4%) | -4.7% (3.4%) | -4.7% (3.4%) | -4.7% (3.4%) | -4.7% (3.4%) |
| 90-30m | bid+0.01 | -2.3% (7.9%) | -2.3% (7.9%) | -2.3% (7.9%) | -2.3% (7.9%) | -2.3% (7.9%) |
| 90-30m | mid | -4.2% (6.1%) | -4.1% (6.1%) | -4.1% (6.1%) | -4.1% (6.1%) | -4.1% (6.1%) |
| 60-15m | bid | -5.6% (1.9%) | -5.6% (1.9%) | -5.6% (1.9%) | -5.6% (1.9%) | -5.6% (1.9%) |
| 60-15m | bid+0.01 | -1.2% (5.1%) | -1.2% (5.1%) | -1.2% (5.1%) | -1.2% (5.1%) | -1.2% (5.1%) |
| 60-15m | mid | -3.9% (3.6%) | -3.9% (3.6%) | -3.9% (3.6%) | -3.9% (3.6%) | -3.9% (3.6%) |

Cells show cross-through ROI after maker fees, with fill rate in parentheses.

### Spread tiers: 180–60m, rest at bid, cancel at tipoff

| Bucket | Posted | Cross fill | Adverse selection pp | Win/loss fill ratio | Cross ROI maker fee | Cross ROI zero fee | Touch fill | Touch ROI maker fee |
|---|---|---|---|---|---|---|---|---|
| 0.01-0.02 | 23,364 | 5.1% | -4.39 | 0.78 | -7.1% | -6.6% | 17.4% | -2.4% |
| 0.02-0.03 | 8,357 | 3.5% | -0.95 | 1.16 | +0.6% | +1.1% | 15.6% | +0.9% |
| 0.03-0.05 | 4,743 | 2.0% | 2.25 | 1.03 | +8.7% | +9.4% | 9.5% | +8.1% |
| <=0.01 | 56,635 | 9.7% | -2.42 | 0.83 | -4.1% | -3.6% | 18.0% | -2.2% |
| >0.05 | 10,261 | 0.2% | -20.11 | 0.32 | -41.1% | -40.7% | 1.3% | +6.1% |

### Ask bands: 180–60m, rest at bid, cancel at tipoff

| Bucket | Posted | Cross fill | Adverse selection pp | Win/loss fill ratio | Cross ROI maker fee | Cross ROI zero fee | Touch fill | Touch ROI maker fee |
|---|---|---|---|---|---|---|---|---|
| 0.05-0.20 | 21,036 | 7.7% | -2.56 | 0.92 | -18.0% | -16.8% | 22.5% | -7.8% |
| 0.20-0.50 | 29,191 | 7.2% | -4.90 | 0.69 | -15.9% | -14.8% | 13.2% | -9.7% |
| 0.50-0.80 | 25,099 | 6.6% | -0.15 | 1.22 | +0.2% | +0.7% | 11.5% | +0.3% |
| 0.80-0.90 | 14,093 | 7.9% | -2.77 | 0.88 | -2.2% | -2.0% | 18.2% | -0.5% |
| 0.90-0.95 | 8,200 | 5.7% | 0.02 | 1.11 | +1.0% | +1.2% | 17.4% | +1.4% |
| 0.95+ | 5,741 | 2.2% | -6.03 | 0.57 | -4.5% | -4.4% | 11.7% | -0.2% |

The full spread-by-ask grid, sport-specific results, and full-period results are in summary.json and the multiple-testing ledgers.

## Track 2 — Structural audit of the two AFL-10 pockets

The audit includes all 85 NFL Passing YES and all 180 NHL Spread NO contracts in the 0.85–0.90 band, with the exact AFL-10 primary subsets flagged. Every contract is listed in pocket_contracts_audit.csv.

| Pocket | Contracts | Games | Dates | Hit rate | Taker ROI | ROI excl. top payout | t game / date |
|---|---|---|---|---|---|---|---|
| NFL primary | 58 | 38 | 17 | 98.3% | +11.7% | +11.7% | 6.01 / 5.92 |
| NFL all contracts | 85 | 55 | 23 | 94.1% | +7.0% | +6.9% | 2.05 / 2.00 |
| NHL primary | 112 | 112 | 24 | 92.9% | +6.2% | +6.1% | 2.21 / 2.54 |
| NHL all contracts | 180 | 180 | 38 | 91.7% | +4.7% | +4.7% | 2.01 / 1.99 |

NFL primary: BH q = 0.00118, but Bonferroni p = 0.238 across all AFL-11 tests, so it was not promoted.

| Pocket | Threshold | Contracts | Wins | Hit rate | Taker ROI |
|---|---|---|---|---|---|
| NFL primary | 100+ passing yards | 3 | 3 | 100.0% | +13.5% |
| NFL primary | 125+ passing yards | 15 | 15 | 100.0% | +13.7% |
| NFL primary | 150+ passing yards | 16 | 16 | 100.0% | +13.4% |
| NFL primary | 175+ passing yards | 15 | 14 | 93.3% | +6.7% |
| NFL primary | 200+ passing yards | 8 | 8 | 100.0% | +13.1% |
| NFL primary | 225+ passing yards | 1 | 1 | 100.0% | +13.9% |
| NFL all contracts | 100+ passing yards | 4 | 3 | 75.0% | -15.0% |
| NFL all contracts | 125+ passing yards | 19 | 18 | 94.7% | +7.9% |
| NFL all contracts | 150+ passing yards | 31 | 29 | 93.5% | +6.0% |
| NFL all contracts | 175+ passing yards | 20 | 19 | 95.0% | +8.6% |
| NFL all contracts | 200+ passing yards | 10 | 10 | 100.0% | +13.4% |
| NFL all contracts | 225+ passing yards | 1 | 1 | 100.0% | +13.9% |
| NHL primary | opponent +1.5 | 16 | 16 | 100.0% | +14.4% |
| NHL primary | opponent +2.5 | 96 | 88 | 91.7% | +4.8% |
| NHL all contracts | opponent +1.5 | 26 | 26 | 100.0% | +14.4% |
| NHL all contracts | opponent +2.5 | 154 | 139 | 90.3% | +3.1% |

### Concentration in the primary pockets

| Sport | Dimension | Unique | Most frequent | Top-5 share | Worst ROI leaving one out |
|---|---|---|---|---|---|
| NFL | Quarterback | 30 | Kirk Cousins (4), Justin Herbert (4), Brock Purdy (4), Matthew Stafford (3) | 31.0% | +11.6% |
| NFL | team | 26 | LAR (4), LV (4), LAC (4), SF (4) | 32.8% | +11.6% |
| NFL | game_date | 17 | 2026-10-18 (9), 2026-10-25 (8), 2026-11-08 (8), 2026-11-15 (6) | 63.8% | +11.2% |
| NHL | Backed team and puck line | 40 | MIN +2.5 (8), DAL +2.5 (6), EDM +2.5 (5), NJ +2.5 (5) | 25.9% | +5.7% |
| NHL | Team whose win margin is opposed | 28 | CGY (12), CHI (9), VAN (8), TOR (7) | 38.4% | +5.5% |
| NHL | game_date | 24 | 2026-11-14 (9), 2026-11-25 (9), 2026-11-27 (8), 2026-12-03 (8) | 36.6% | +5.6% |

### Kalshi versus sportsbook consensus

| Pocket | Benchmark | Matched | Kalshi ask | Kalshi mid | Sportsbook fair | Sportsbook − ask pp | Sportsbook above Kalshi cost |
|---|---|---|---|---|---|---|---|
| NFL primary | sb_close | 0/58 | — | — | — | — | — |
| NFL primary | sb_available | 0/58 | — | — | — | — | — |
| NHL primary | sb_close | 111/112 | 86.6% | 86.1% | 83.0% | -3.59 | 0 |
| NHL primary | sb_available | 0/112 | — | — | — | — | — |
| NFL all contracts | sb_close | 0/85 | — | — | — | — | — |
| NFL all contracts | sb_available | 0/85 | — | — | — | — | — |
| NHL all contracts | sb_close | 174/180 | 86.7% | 86.1% | 83.2% | -3.50 | 0 |
| NHL all contracts | sb_available | 0/180 | — | — | — | — | — |

The available safe NFL passing sportsbook export covers only December 17–26, 2026, which does not overlap the NFL pocket. NHL comparisons use closing sportsbook prices and are diagnostic benchmarks.

### Multi-season historical base rates

NFL: pregame-defined primary quarterbacks with prior history in the same season. The conditional column selects, using only prior games, a threshold whose estimated probability is 0.85–0.90. These are outcome base rates, not historical sportsbook prices for the same passing thresholds.

| NFL season | QB games | 125+ | 150+ | 175+ | 200+ | Pocket-weighted | Conditional n | Conditional hit | Conditional ROI at 0.875 |
|---|---|---|---|---|---|---|---|---|---|
| 2020 | 376 | 92.0% | 88.8% | 81.4% | 72.3% | 85.3% | 223 | 83.4% | -5.5% |
| 2021 | 407 | 90.7% | 85.7% | 79.4% | 68.8% | 83.0% | 265 | 79.6% | -9.8% |
| 2022 | 389 | 91.5% | 84.8% | 75.1% | 65.0% | 81.3% | 222 | 82.0% | -7.1% |
| 2023 | 402 | 91.0% | 86.3% | 77.1% | 66.2% | 82.2% | 231 | 81.4% | -7.8% |
| 2024 | 418 | 91.9% | 84.0% | 75.8% | 67.0% | 81.6% | 237 | 84.4% | -4.4% |
| 2025 | 408 | 90.0% | 83.8% | 73.3% | 62.3% | 79.7% | 225 | 84.0% | -4.8% |
| 2026 | 311 | 92.3% | 86.2% | 77.2% | 67.2% | 82.8% | 176 | 81.2% | -7.9% |
| 2020-2025 | 2400 | 91.2% | 85.5% | 77.0% | 66.9% | 82.1% | 1403 | 82.4% | -6.7% |

| NHL season | Team-games | +1.5 hit | +2.5 hit | Conditional n | Mean implied p | Conditional hit | Conditional ROI at 0.875 |
|---|---|---|---|---|---|---|---|
| 2023 | 2624 | 69.1% | 79.2% | 0 | — | — | — |
| 2024 | 2624 | 69.1% | 80.1% | 682 | 87.0% | 87.0% | -1.5% |
| 2025 | 2622 | 71.6% | 80.4% | 475 | 86.9% | 89.5% | +1.4% |
| 2026 | 1200 | 71.2% | 80.2% | 69 | 86.8% | 87.0% | -1.5% |

NHL conditional probabilities map closing moneylines to puck-line outcomes using only earlier seasons. fs_legs has no NFL passing or NHL spread markets; related NFL and NHL sportsbook markets are retained as context in summary.json.

Neither pocket is confirmed as a structural mispricing. The NFL primary result has only one loss in 58 contracts, while historical conditional estimates lose money in every season. Historical conditional NHL outcomes are close to break-even, and sportsbook closing prices were below the Kalshi ask on every matched NHL contract.

## Track 3 — Pregame price drift and steam

Primary signal: earliest quote 360–60 minutes before tipoff to the earliest quote within the final 60 minutes. Entry occurs at the later quote. Taker fee is 0.07 × p × (1 − p). Because both sides of each contract are included, fading a downward move largely mirrors buying the upward move on the opposite side; these are not independent signals.

| Signal | Legs | Hit rate | Taker ROI | t game / date | Bid cross ROI (fills) | Mid cross ROI (fills) | Bid touch ROI (fills) |
|---|---|---|---|---|---|---|---|
| up>=0.02 | 2929 | 57.6% | -1.4% | -0.77 / -0.66 | -0.7% (319) | +1.1% (556) | -1.5% (953) |
| up>=0.03 | 1283 | 59.5% | +0.0% | 0.00 / 0.00 | -2.3% (151) | -2.9% (255) | -3.3% (411) |
| up>=0.05 | 405 | 65.7% | +4.8% | 1.02 / 0.86 | -12.8% (64) | -2.8% (95) | -5.4% (150) |
| down<=-0.02 fade_opposite | 2913 | 57.4% | -1.4% | -0.78 / -0.67 | -0.7% (317) | +1.1% (553) | -1.6% (942) |
| down<=-0.02 buy_same | 2913 | 42.6% | -7.4% | -3.25 / -2.97 | -10.9% (305) | -16.6% (472) | -5.9% (834) |
| down<=-0.03 fade_opposite | 1275 | 59.3% | -0.0% | -0.01 / -0.01 | -2.3% (151) | -2.9% (254) | -3.4% (406) |
| down<=-0.03 buy_same | 1275 | 40.7% | -9.9% | -3.21 / -3.41 | -19.7% (172) | -23.5% (250) | -12.3% (391) |
| down<=-0.05 fade_opposite | 402 | 65.4% | +4.8% | 1.01 / 0.85 | -12.8% (64) | -2.9% (94) | -5.6% (148) |
| down<=-0.05 buy_same | 402 | 34.6% | -18.3% | -2.81 / -2.45 | -49.5% (57) | -51.3% (82) | -32.6% (131) |
| baseline all | 34970 | 50.6% | -3.5% | -99.13 / -70.04 | -6.3% (2396) | -4.2% (4545) | -2.1% (9686) |
| walk_forward_selected | 923 | — | +1.6% | 0.38 / 0.55 | — (0) | — (0) | — (0) |

### Sport-specific and alternative-window results

| Scope | Timing | Signal | Legs | Taker ROI | t game / date | Bid cross ROI (fills) |
|---|---|---|---|---|---|---|
| NBA | early_to_late | up>=0.02 | 2733 | -1.1% | -0.59 / -0.51 | -0.3% (304) |
| NBA | early_to_late | up>=0.03 | 1226 | +0.5% | 0.19 / 0.18 | -1.4% (148) |
| NBA | early_to_late | up>=0.05 | 388 | +4.9% | 1.02 / 0.87 | -12.8% (64) |
| NFL | early_to_late | up>=0.02 | 0 | — | — / — | — (0) |
| NFL | early_to_late | up>=0.03 | 0 | — | — / — | — (0) |
| NFL | early_to_late | up>=0.05 | 0 | — | — / — | — (0) |
| NHL | early_to_late | up>=0.02 | 196 | -7.1% | -1.00 / -0.94 | -15.8% (15) |
| NHL | early_to_late | up>=0.03 | 57 | -15.0% | -1.15 / -1.34 | -100.0% (3) |
| NHL | early_to_late | up>=0.05 | 17 | +2.3% | 0.08 / 0.08 | — (0) |
| NCAAF | early_to_late | up>=0.02 | 0 | — | — / — | — (0) |
| NCAAF | early_to_late | up>=0.03 | 0 | — | — / — | — (0) |
| NCAAF | early_to_late | up>=0.05 | 0 | — | — / — | — (0) |
| NCAAB (shadow) | early_to_late | up>=0.02 | 1953 | -10.1% | -3.55 / -3.20 | -17.4% (160) |
| NCAAB (shadow) | early_to_late | up>=0.03 | 821 | -10.9% | -2.69 / -2.67 | -27.5% (85) |
| NCAAB (shadow) | early_to_late | up>=0.05 | 219 | -17.1% | -2.61 / -3.45 | -10.1% (24) |
| POOLED | 180_to_30 | up>=0.02 | 2927 | -2.0% | -1.16 / -1.04 | — (0) |
| POOLED | 180_to_30 | up>=0.03 | 1362 | -0.9% | -0.32 / -0.31 | — (0) |
| POOLED | 180_to_30 | up>=0.05 | 459 | +5.7% | 1.35 / 1.19 | — (0) |
| POOLED | 180_to_30 | walk_forward_selected | 714 | +0.7% | 0.14 / 0.14 | — (0) |
| POOLED | any_pregame | up>=0.02 | 36445 | -3.8% | -5.50 / -5.65 | +4.9% (1121) |
| POOLED | any_pregame | up>=0.03 | 30643 | -3.8% | -5.24 / -5.72 | +6.3% (736) |
| POOLED | any_pregame | up>=0.05 | 23506 | -4.2% | -5.54 / -7.14 | +6.8% (372) |
| POOLED | any_pregame | walk_forward_selected | 0 | — | — / — | — (0) |

## Track 4 — Dabble fixed multipliers versus Kalshi

Inventoried 316 safe Dabble data files. Matched **74** unique Dabble legs to exact pregame Kalshi contracts across 8 dates. Sportsbook closing matches: 2.

Thresholds assume equal independent per-leg probabilities. Kalshi is benchmarked as a combo whose legs are priced at the same fair probability, multiplied by the RFQ ratio: 0.977 for 1.1–5x, 0.442 for 250x+, and empirical median ratios for intermediate bands. p* is the probability at which Dabble clears both break-even and the Kalshi expected payout. The separate payout column compares Dabble’s perfect-ticket payout directly with Kalshi’s payout; for Hedge tickets this ignores Dabble’s partial payouts.

| Mode | Legs | Dabble all-hit payout | Break-even p | p beating Kalshi EV | p beating Kalshi all-hit payout | p* | Forward legs ≥ p* | Forward tickets clearing / built | Dabble realized ROI | Kalshi RFQ realized ROI |
|---|---|---|---|---|---|---|---|---|---|---|
| all_in | 2 | 3x | 57.7% | 57.1% | 57.1% | 57.7% | 34/55 | 6/6 | +50.0% | -10.3% |
| all_in | 3 | 6x | 55.0% | 52.0% | 52.0% | 55.0% | 36/55 | 3/3 | +300.0% | +94.6% |
| hedge | 3 | 2.5x | 57.4% | 52.3% | 73.1% | 57.4% | 35/55 | 3/3 | +66.7% | +94.6% |
| all_in | 4 | 10x | 56.2% | 55.4% | 55.4% | 56.2% | 35/55 | 2/2 | +400.0% | +132.0% |
| hedge | 4 | 5x | 56.9% | 55.7% | 64.1% | 56.9% | 35/55 | 2/2 | +150.0% | +132.0% |
| all_in | 5 | 20x | 54.9% | 51.8% | 51.8% | 54.9% | 36/55 | 2/2 | -100.0% | -100.0% |
| hedge | 5 | 10x | 55.8% | 51.4% | 62.3% | 55.8% | 35/55 | 2/2 | -25.0% | -100.0% |
| all_in | 6 | 40x | 54.1% | 51.2% | 51.2% | 54.1% | 36/55 | 1/1 | -100.0% | -100.0% |
| hedge | 6 | 25x | 54.9% | 51.5% | 55.7% | 54.9% | 36/55 | 1/1 | -100.0% | -100.0% |
| all_in | 7 | 80x | 53.5% | 50.3% | 50.3% | 53.5% | 37/55 | 1/1 | -100.0% | -100.0% |
| hedge | 7 | 35x | 55.4% | 51.1% | 57.7% | 55.4% | 36/55 | 1/1 | -100.0% | -100.0% |
| all_in | 8 | 150x | 53.5% | 48.3% | 48.3% | 53.5% | 37/55 | 1/1 | -100.0% | -100.0% |
| hedge | 8 | 50x | 55.7% | 48.8% | 58.9% | 55.7% | 35/55 | 1/1 | -100.0% | -100.0% |
| all_in | 9 | 275x | 53.6% | 48.9% | 48.9% | 53.6% | 36/55 | 0/0 | — | — |
| hedge | 9 | 50x | 56.2% | 49.4% | 62.5% | 56.2% | 35/55 | 0/0 | — | — |
| all_in | 10 | 500x | 53.7% | 49.5% | 49.5% | 53.7% | 36/55 | 0/0 | — | — |
| hedge | 10 | 75x | 56.1% | 50.0% | 62.2% | 56.1% | 35/55 | 0/0 | — | — |
| all_in | 11 | 1000x | 53.4% | 49.5% | 49.5% | 53.4% | 37/55 | 0/0 | — | — |
| hedge | 11 | 125x | 56.5% | 50.9% | 59.9% | 56.5% | 35/55 | 0/0 | — | — |
| all_in | 12 | 1500x | 54.4% | 50.8% | 50.8% | 54.4% | 36/55 | 0/0 | — | — |
| hedge | 12 | 250x | 56.1% | 51.3% | 59.0% | 56.1% | 35/55 | 0/0 | — | — |
| hedge | 13 | 500x | 52.8% | 48.3% | 58.2% | 52.8% | 37/55 | 0/0 | — | — |
| hedge | 14 | 1000x | 53.4% | 48.8% | 57.6% | 53.4% | 37/55 | 0/0 | — | — |
| hedge | 15 | 2500x | 53.1% | 49.2% | 56.2% | 53.1% | 37/55 | 0/0 | — | — |
| hedge | 16 | 10000x | 52.9% | 49.2% | 53.4% | 52.9% | 37/55 | 0/0 | — | — |
| hedge_7000_anchor | 16 | 7000x | 54.5% | 50.8% | 54.6% | 54.5% | 36/55 | 0/0 | — | — |

Dabble rules allow All-In only through 12 legs; 13–16 legs are Hedge only. The standard table can overstate payouts when Dabble reduces the multiplier for safer picks. Only 3 of the 74 matched legs had a recorded per-leg adjustment, so positive expected values under the standard table are not confirmed available payouts. No matched date had enough distinct games to build a 16-leg ticket. The 74 matched legs hit 56.8%, versus an average Kalshi midpoint of 59.8%.

Actual Dabble results ledger: 12 entries, USD 22.23 staked, USD 4.82 returned (-78.3%). The separate actual leg ledger contains 215 wins and 172 losses across 24 slips.

A separate Kalshi-only proxy simulation is stored in summary.json as diagnostic output. It selects high-probability Kalshi props without confirming Dabble availability or adjusted multipliers and should not be treated as an achievable Dabble return.

## Recommendation for AFL-12

Analyze synchronized pregame Kalshi order-book and trade data to measure queue-aware passive fills, restricting the primary analysis to contracts with repeated subsequent observations. Freeze the NFL passing and NHL spread pockets as paper-only watchlists. For Dabble, use only the actual app-displayed multiplier for each matched leg. Keep December 27 onward and the final holdout untouched.

AFL-12 was not launched.
