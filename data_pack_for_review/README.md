# Raw data pack for independent review

Sports-prediction model and real-money parlay record. Built 2026-12-28T21:11:36-08:00 (Pacific time). Every recorded loss is included.

## Summary

- **Real money (Kalshi), 2026-09-23 to 2026-12-28:** 633 closed tickets, $1,814.79 staked, net P&L **-$437.06 (-24.1%)**. Another 7 tickets ($34.68) had lost a leg but were not formally settled; counting them gives about -$471.74.
- **8 of 615 tickets held to settlement won.** The largest winning multiple was 5.0x; the median multiple across all tickets was 165x. The large gains came from early cash-outs.
- The three best tickets made +$880.68. Without them P&L is -$1,317.75. 6 of 69 betting days were profitable.
- **Execution cost:** the median fill paid 0.59 times the payout implied by multiplying the individual leg asks (n=487).
- **Model accuracy:** raw model probabilities had a worse Brier score than the market price in 14 of 15 dataset/sport cells (12 with t < −1.96, 0 with t > +1.96).
- **Kalshi extremes:** pregame favorites priced at 95% or more (mid) won about as often as their price implied. December 2026: 96.8% against a 96.6% mid (n=6,470, 914 games), **-1.1%** return after buying at the ask and paying fees. Historical college data: 96.1% against 96.4% (n=4,359), **-1.9%**. The idea that these contracts win 99–100% of the time is not supported here.

## Files

| File | Contents |
|---|---|
| `bets.csv` | One row per real ticket |
| `bet_legs.csv` | One row per leg of every Kalshi ticket |
| `pnl_summary.csv` | Daily and cumulative trading P&L in dollars, by venue |
| `model_calibration.csv`, `.png` | Predicted vs. realized hit rate for real and paper predictions |
| `kalshi_extremes_calibration.csv`, `.png` | Kalshi pregame price vs. settlement, with net returns |
| `kalshi_contracts.csv` | Row-level data behind the extremes analysis and the quote-log calibration, excluded rows included |
| `paper_forecasts.csv`, `paper_forward_tracker.csv` | Row-level paper predictions |
| `fetched_settlements.csv` | Public Kalshi results fetched to fill gaps |
| `build_pack.py`, `make_readme.py`, `scan_secrets.py`, `build_meta.json` | Code and build counts |

## Real-money record

| Outcome | Tickets | Staked | P&L |
|---|---|---|---|
| cashed_out | 18 | $109.94 | +$1,206.27 |
| lost | 606 | $1,685.76 | -$1,685.76 |
| partial_payout_scalar | 1 | $1.39 | +$3.02 |
| won | 8 | $17.70 | +$39.41 |
| Total Kalshi | 633 | $1,814.79 | -$437.06 |
| Dabble (partial coverage) | 12 | $22.23 | -$17.41 |

| Month | Tickets | Staked | P&L |
|---|---|---|---|
| 2026-09 | 4 | $27.79 | -$27.79 |
| 2026-10 | 93 | $446.02 | -$385.80 |
| 2026-11 | 175 | $363.76 | -$216.78 |
| 2026-12 | 361 | $977.21 | +$193.30 |

| Origin (heuristic) | Tickets | Staked | P&L |
|---|---|---|---|
| logged_at_placement | 401 | $886.37 | -$112.98 |
| reconstructed_or_manual | 232 | $928.42 | -$324.09 |

Largest gains:
- 2026-12-25: NFL:24, NBA:21 legs; staked $11.45, P&L +$364.27
- 2026-12-27: NBA:97 legs; staked $3.40, P&L +$259.09
- 2026-12-27: NBA:77 legs; staked $3.49, P&L +$257.32

12 of the 18 cashed-out tickets later missed at least one leg and would have lost if held. Their cash-out P&L was +$623.26.

| Ticket probability | Tickets held to settlement | Expected wins | Actual wins |
|---|---|---|---|
| fair_prob (price-implied) | 473 | 15.1 | 6 |
| model_prob (logged) | 147 | 9.6 | 4 |
| product of leg model_p | 304 | 18.6 | 5 |
| cal_prob (logged) | 188 | 6.2 | 1 |

These comparisons omit cash-outs, which tends to remove strong outcomes, and same-day tickets overlap heavily, so read them descriptively. The median ticket had 31 legs. 22% of priced fills reached the project's 0.85 fill/fair target.

### Definitions (`bets.csv`)
- Source: `data/real_kalshi_combos.jsonl` (2,392 append-only rows), joined to receipts in `data/real_bets/`, `research/execution_audit/*.json`, `data/real_kalshi_combos_backfill.jsonl` and `research/live_tracker/latest.json`. Unfilled resting orders excluded: 1.
- `ticket_id` is the public Kalshi market ticker. Multiple fills of one combo form one ticket (`n_fills`).
- `stake_usd` includes entry fees and `received_usd` is net of exit fees. `pnl_usd = received_usd − stake_usd`. For cash-outs the close record is authoritative.
- `filled_multiple = contracts / stake_usd`. A winning contract pays $1, so `filled_payout_usd = contracts`.
- `quoted_multiple` is the posted multiple, `1 / product of leg asks`, from the first available of: execution audit, logged value, logged ask product, backfill, or the leg prices when all are known (`quoted_basis`). `quoted_payout_usd` applies it to the stake.
- `fair_prob = 1 / quoted_multiple`. Asks include half the spread, so this tends to overstate the win probability. `fill_fair = filled_multiple / quoted_multiple`; values over 1.5 that fail a credibility screen have `fill_fair_credible = 0`.
- `model_prob` and `cal_prob` are ticket win probabilities logged at placement, with the source field named. Only 147 and 191 of 640 tickets have them. A bare ticket-level `model_p` on multi-leg rows looked like a per-leg figure and is not used. `leg_model_p_product` multiplies leg probabilities when all exist and ignores correlation.
- `origin = reconstructed_or_manual` marks tickets backfilled from account history or placed outside the placement scripts.
- `placed_in_game` uses logged flags only and likely undercounts. `prebet_verdict` is recent and sparsely recorded: BLOCK (63).
- `pnl_summary.csv` groups closed tickets by `bet_date_pt` (slate date, else placement date in Pacific time, else last game date). Deposits, withdrawals, credits and balances are excluded.
- **Dabble** coverage is partial. Only the 12 December entries in `research/dabble_tracking/results_ledger.csv` have recorded dollars; some of their payouts are estimates and their legs are omitted. Three October entries ($12.30 total stake) were logged as losses without payouts, and other October–November slips lack a reliable dollar record. None of those are in the totals.

## Leg data (`bet_legs.csv`)

22,614 legs. Outcomes follow official Kalshi settlement: `hit` when it matches the chosen side, `void` for scalar settlements, `unfinalized` when unsettled or ungraded at build time (0 on games through 2026-12-26).

`kalshi_price` is the ask for the chosen side logged around placement; combos have no separate per-leg fill price. 3,586 legs lack a price and 9,386 lack a model probability. `model_p` is the first of `model_p`, `model`, `p`, `hit_prob`, `raw_p`. 259 values marked as market stand-ins carry `market_fallback = 1` and are left out of calibration. `cal_p` is blank where it only copied the ask. `line` is the logged value or is inferred from the ticker (the YES side needs more than `line`).

## Model calibration

![Model calibration](model_calibration.png)

| Dataset | Kind | Definition |
|---|---|---|
| `real_bet_legs` | REAL_MONEY | Decided legs, flagged in-game tickets dropped, each (market, side) counted once at its earliest recorded value. All dates. |
| `real_bet_legs_le_2026-12-26` | REAL_MONEY | The same, ending before the research holdout. |
| `quote_time_log_favored_side` | PAPER | Model probability captured with each pregame quote, about an hour before start, scored on the side the model favored. |
| `master_forecasts_over` | PAPER | Player-prop "over" forecasts locked before start (`master.db.forecasts`), latest model per forecast. |
| `forward_tracker` | PAPER | Latest pre-start row per leg in `research/forward_tracker/log.jsonl` (legs at 70%+). `data/leg_prob_sidecar.jsonl` copies part of this log and is not scored twice. |

The market benchmark is the leg ask for real legs, the no-vig sportsbook probability for `master_forecasts_over`, and the bid/ask midpoint otherwise. A negative `brier_gain_t` means the model did worse. Overall rows with n ≥ 40:

| Dataset | Predictor | Sport | n | Games | Mean pred | Hit rate | Diff pp [cluster CI] | Brier model / market | Brier gain t |
|---|---|---|---|---|---|---|---|---|---|
| real_bet_legs | model_p | NBA | 4,128 | 244 | 85.2% | 87.5% | +2.26 [+0.4, +4.2] | 0.1065 / 0.1024 | -3.2 |
| real_bet_legs | model_p | NCAAB | 475 | 159 | 87.1% | 82.3% | -4.81 [-9.8, +0.2] | 0.1438 / 0.1390 | -1.5 |
| real_bet_legs | model_p | NCAAF | 50 | 22 | 87.4% | 84.0% | -3.41 n/a | 0.1289 / 0.1308 | +0.8 |
| real_bet_legs | model_p | NFL | 529 | 69 | 78.4% | 80.2% | +1.74 [-4.5, +8.0] | 0.1500 / 0.1392 | -2.0 |
| real_bet_legs | model_p | NHL | 923 | 157 | 85.1% | 84.6% | -0.50 [-3.4, +2.4] | 0.1207 / 0.1188 | -0.9 |
| real_bet_legs_le_2026-12-26 | model_p | NBA | 3,812 | 228 | 85.1% | 87.0% | +1.93 [-0.0, +3.9] | 0.1102 / 0.1060 | -3.0 |
| real_bet_legs_le_2026-12-26 | model_p | NCAAB | 475 | 159 | 87.1% | 82.3% | -4.81 [-9.8, +0.2] | 0.1438 / 0.1390 | -1.5 |
| real_bet_legs_le_2026-12-26 | model_p | NCAAF | 50 | 22 | 87.4% | 84.0% | -3.41 n/a | 0.1289 / 0.1308 | +0.8 |
| real_bet_legs_le_2026-12-26 | model_p | NFL | 494 | 65 | 78.0% | 80.0% | +1.96 [-4.7, +8.6] | 0.1494 / 0.1387 | -1.8 |
| real_bet_legs_le_2026-12-26 | model_p | NHL | 923 | 157 | 85.1% | 84.6% | -0.50 [-3.4, +2.4] | 0.1207 / 0.1188 | -0.9 |
| real_bet_legs | cal_p | NBA | 1,990 | 99 | 86.5% | 86.2% | -0.31 [-2.1, +1.5] | 0.1154 / 0.1140 | -1.2 |
| real_bet_legs | cal_p | NCAAB | 373 | 121 | 82.9% | 82.0% | -0.86 [-6.4, +4.7] | 0.1436 / 0.1401 | -1.4 |
| real_bet_legs | cal_p | NHL | 368 | 53 | 80.0% | 82.9% | +2.91 [-2.1, +7.9] | 0.1318 / 0.1310 | -0.5 |
| real_bet_legs | kalshi_price | NBA | 5,494 | 270 | 87.1% | 87.2% | +0.07 [-1.0, +1.2] |  |  |
| real_bet_legs | kalshi_price | NCAAB | 626 | 225 | 85.1% | 81.8% | -3.30 [-7.3, +0.7] |  |  |
| real_bet_legs | kalshi_price | NCAAF | 68 | 29 | 84.7% | 80.9% | -3.81 [-16.0, +8.4] |  |  |
| real_bet_legs | kalshi_price | NFL | 994 | 88 | 82.0% | 79.6% | -2.39 [-6.1, +1.3] |  |  |
| real_bet_legs | kalshi_price | NHL | 1,330 | 196 | 84.4% | 85.0% | +0.68 [-1.6, +2.9] |  |  |
| quote_time_log_favored_side | model_p | NBA | 23,401 | 117 | 76.9% | 77.8% | +0.90 [+0.2, +1.6] | 0.1558 / 0.1517 | -6.4 |
| quote_time_log_favored_side | model_p | NCAAB | 17,057 | 588 | 77.8% | 76.7% | -1.15 [-2.2, -0.1] | 0.1662 / 0.1539 | -6.0 |
| quote_time_log_favored_side | model_p | NFL | 1,680 | 36 | 54.9% | 69.8% | +14.96 [+9.5, +20.4] | 0.2321 / 0.1642 | -7.9 |
| quote_time_log_favored_side | model_p | NHL | 4,785 | 108 | 77.9% | 76.0% | -1.90 [-3.7, -0.1] | 0.1579 / 0.1546 | -2.8 |
| master_forecasts_over | model_p | NBA | 15,603 | 161 | 40.8% | 38.0% | -2.83 [-4.2, -1.5] | 0.2510 / 0.2442 | -3.9 |
| master_forecasts_over | model_p | NFL | 1,934 | 87 | 34.1% | 41.5% | +7.37 [+3.1, +11.6] | 0.2675 / 0.2472 | -2.2 |
| master_forecasts_over | model_p | NHL | 12,248 | 141 | 33.7% | 35.1% | +1.37 [-0.3, +3.0] | 0.2470 / 0.2426 | -2.0 |
| forward_tracker | model_p | NBA | 15,313 | 117 | 80.4% | 82.5% | +2.05 [+1.3, +2.8] | 0.1372 / 0.1338 | -4.8 |
| forward_tracker | model_p | NCAAB | 14,626 | 735 | 86.5% | 84.3% | -2.14 [-3.2, -1.1] | 0.1270 / 0.1171 | -6.5 |
| forward_tracker | model_p | NHL | 2,429 | 110 | 84.9% | 82.6% | -2.29 [-4.4, -0.1] | 0.1344 / 0.1318 | -2.0 |
| forward_tracker | cal_p | NBA | 15,313 | 117 | 83.1% | 82.5% | -0.60 [-1.4, +0.2] | 0.1337 / 0.1338 | +1.0 |
| forward_tracker | cal_p | NCAAB | 14,626 | 735 | 85.7% | 84.3% | -1.36 [-2.4, -0.3] | 0.1268 / 0.1171 | -6.7 |
| forward_tracker | cal_p | NHL | 2,429 | 110 | 83.7% | 82.6% | -1.08 [-3.2, +1.0] | 0.1320 / 0.1318 | -0.4 |

Real-money legs with model probability of 85% or more (n ≥ 10):

| Sport | Bucket | n | Mean pred | Hit rate | Wilson 95% |
|---|---|---|---|---|---|
| NBA | 85-90 | 1148 | 87.5% | 89.4% | [87.5, 91.0] |
| NBA | 90-95 | 961 | 92.2% | 91.7% | [89.8, 93.3] |
| NBA | 95-97 | 210 | 96.0% | 94.3% | [90.3, 96.7] |
| NBA | 97-99 | 101 | 97.9% | 97.0% | [91.6, 99.0] |
| NBA | 99-100 | 17 | 99.5% | 94.1% | [73.0, 99.0] |
| NCAAB | 85-90 | 126 | 87.5% | 81.7% | [74.1, 87.5] |
| NCAAB | 90-95 | 147 | 92.2% | 87.8% | [81.5, 92.1] |
| NCAAB | 95-97 | 34 | 95.9% | 88.2% | [73.4, 95.3] |
| NCAAB | 97-99 | 17 | 97.7% | 88.2% | [65.7, 96.7] |
| NCAAF | 85-90 | 25 | 88.8% | 92.0% | [75.0, 97.8] |
| NCAAF | 90-95 | 17 | 92.4% | 82.4% | [59.0, 93.8] |
| NFL | 85-90 | 72 | 87.3% | 81.9% | [71.5, 89.1] |
| NFL | 90-95 | 54 | 92.2% | 85.2% | [73.4, 92.3] |
| NFL | 95-97 | 11 | 95.8% | 100.0% | [74.1, 100.0] |
| NHL | 85-90 | 262 | 87.7% | 88.2% | [83.7, 91.5] |
| NHL | 90-95 | 255 | 92.4% | 94.1% | [90.5, 96.4] |
| NHL | 95-97 | 25 | 95.8% | 92.0% | [75.0, 97.8] |
| NHL | 97-99 | 12 | 97.6% | 91.7% | [64.6, 98.5] |

## Are extreme Kalshi prices miscalibrated?

Hypothesis tested: pregame contracts priced at 95% or more win about 99–100% of the time.

![Kalshi extremes](kalshi_extremes_calibration.png)

**Favorite side, mid ≥ 95%.** Each contract once, on whichever of YES or NO is favored; one moneyline per game.

| Data | Sport | n | Games | Mean mid | Hit rate | Wilson 95% | Hit − mid, pp [cluster CI] | Mean ask | Net return [cluster CI] |
|---|---|---|---|---|---|---|---|---|---|
| Dec 2026 live quotes | NBA | 3,328 | 117 | 96.6% | 96.5% | [95.8, 97.1] | -0.10 [-1.2, +1.0] | 97.6% | -1.3% [-2.4, -0.1] |
| Dec 2026 live quotes | NCAAB | 2,414 | 633 | 96.7% | 97.3% | [96.5, 97.8] | +0.61 [-0.3, +1.5] | 97.9% | -0.8% [-1.7, +0.1] |
| Dec 2026 live quotes | NFL | 93 | 35 | 96.3% | 96.8% | [90.9, 98.9] | +0.50 n/a | 96.8% | -0.3% n/a |
| Dec 2026 live quotes | NHL | 635 | 129 | 96.5% | 96.4% | [94.6, 97.6] | -0.14 [-1.9, +1.6] | 97.5% | -1.3% [-3.1, +0.4] |
| Dec 2026 live quotes | POOLED | 6,470 | 914 | 96.6% | 96.8% | [96.3, 97.2] | +0.17 [-0.4, +0.8] | 97.7% | -1.1% [-1.7, -0.4] |
| College candles | NCAAB | 3,598 | 1,509 | 96.4% | 96.2% | [95.5, 96.7] | -0.28 [-1.1, +0.6] | 98.0% | -2.0% [-2.8, -1.2] |
| College candles | NCAAF | 761 | 455 | 96.1% | 95.7% | [94.0, 96.9] | -0.47 [-2.6, +1.6] | 97.1% | -1.7% [-3.8, +0.5] |
| College candles | POOLED | 4,359 | 1,964 | 96.4% | 96.1% | [95.5, 96.6] | -0.32 [-1.1, +0.4] | 97.8% | -1.9% [-2.7, -1.2] |

**Favorite side, ask ≥ 95%** (a buyer paying 95¢ or more):

| Data | Sport | n | Games | Mean mid | Hit rate | Wilson 95% | Hit − mid, pp [cluster CI] | Mean ask | Net return [cluster CI] |
|---|---|---|---|---|---|---|---|---|---|
| Dec 2026 live quotes | NBA | 4,408 | 117 | 96.0% | 95.8% | [95.2, 96.4] | -0.14 [-1.3, +1.1] | 97.0% | -1.4% [-2.6, -0.1] |
| Dec 2026 live quotes | NCAAB | 3,327 | 662 | 95.9% | 96.3% | [95.6, 96.9] | +0.38 [-0.6, +1.3] | 97.2% | -1.2% [-2.2, -0.2] |
| Dec 2026 live quotes | NFL | 146 | 36 | 95.6% | 95.2% | [90.4, 97.7] | -0.41 n/a | 96.2% | -1.3% n/a |
| Dec 2026 live quotes | NHL | 961 | 129 | 95.7% | 95.6% | [94.1, 96.8] | -0.09 [-1.5, +1.3] | 96.7% | -1.4% [-2.8, +0.1] |
| Dec 2026 live quotes | POOLED | 8,842 | 944 | 95.9% | 96.0% | [95.5, 96.4] | +0.06 [-0.5, +0.6] | 97.0% | -1.3% [-1.9, -0.7] |
| College candles | NCAAB | 6,367 | 1,730 | 95.2% | 95.1% | [94.6, 95.6] | -0.04 [-0.8, +0.7] | 97.2% | -2.3% [-3.0, -1.6] |
| College candles | NCAAF | 1,633 | 763 | 94.8% | 95.4% | [94.3, 96.3] | +0.57 [-0.8, +1.9] | 96.3% | -1.2% [-2.6, +0.2] |
| College candles | POOLED | 8,000 | 2,493 | 95.1% | 95.2% | [94.7, 95.6] | +0.08 [-0.6, +0.8] | 97.0% | -2.1% [-2.7, -1.5] |

**Favorite side, ask = 99¢:**

| Data | Sport | n | Games | Mean mid | Hit rate | Wilson 95% | Hit − mid, pp [cluster CI] | Mean ask | Net return [cluster CI] |
|---|---|---|---|---|---|---|---|---|---|
| Dec 2026 live quotes | NBA | 801 | 116 | 97.8% | 98.0% | [96.8, 98.8] | +0.24 [-0.7, +1.2] | 99.0% | -1.1% [-2.0, -0.1] |
| Dec 2026 live quotes | NCAAB | 827 | 468 | 97.6% | 97.7% | [96.4, 98.5] | +0.11 [-1.5, +1.8] | 99.0% | -1.4% [-3.1, +0.3] |
| Dec 2026 live quotes | NFL | 4 | 3 | 98.5% | 100.0% | [51.0, 100.0] | +1.50 n/a | 99.0% | +0.9% n/a |
| Dec 2026 live quotes | NHL | 162 | 123 | 98.0% | 96.9% | [93.0, 98.7] | -1.12 n/a | 99.0% | -2.2% n/a |
| Dec 2026 live quotes | POOLED | 1,794 | 710 | 97.7% | 97.8% | [97.0, 98.4] | +0.06 [-0.8, +0.9] | 99.0% | -1.3% [-2.1, -0.5] |
| College candles | NCAAB | 1,486 | 907 | 96.9% | 97.2% | [96.3, 98.0] | +0.38 [-0.6, +1.3] | 99.0% | -1.8% [-2.8, -0.9] |
| College candles | NCAAF | 97 | 78 | 97.3% | 97.9% | [92.8, 99.4] | +0.64 n/a | 99.0% | -1.1% n/a |
| College candles | POOLED | 1,583 | 985 | 96.9% | 97.3% | [96.4, 98.0] | +0.40 [-0.5, +1.3] | 99.0% | -1.8% [-2.7, -0.9] |

**YES side only, mid ≥ 95%:**

| Data | Sport | n | Games | Mean mid | Hit rate | Wilson 95% | Hit − mid, pp [cluster CI] | Mean ask | Net return [cluster CI] |
|---|---|---|---|---|---|---|---|---|---|
| Dec 2026 live quotes | NBA | 355 | 113 | 96.2% | 96.1% | [93.5, 97.6] | -0.10 [-2.7, +2.5] | 97.1% | -1.3% [-3.9, +1.4] |
| Dec 2026 live quotes | NCAAB | 542 | 287 | 96.5% | 97.4% | [95.7, 98.5] | +0.87 [-0.5, +2.2] | 97.7% | -0.4% [-1.8, +0.9] |
| Dec 2026 live quotes | NFL | 33 | 27 | 96.3% | 97.0% | [84.7, 99.5] | +0.67 n/a | 96.9% | -0.2% n/a |
| Dec 2026 live quotes | NHL | 232 | 129 | 97.8% | 97.4% | [94.5, 98.8] | -0.38 n/a | 98.4% | -1.1% n/a |
| Dec 2026 live quotes | POOLED | 1,162 | 556 | 96.7% | 97.0% | [95.8, 97.8] | +0.32 [-0.8, +1.4] | 97.6% | -0.8% [-2.0, +0.3] |
| College candles | NCAAB | 1,178 | 883 | 96.7% | 97.0% | [95.9, 97.9] | +0.34 [-0.9, +1.6] | 97.8% | -1.0% [-2.2, +0.3] |
| College candles | NCAAF | 145 | 126 | 96.4% | 95.9% | [91.3, 98.1] | -0.50 n/a | 97.2% | -1.5% n/a |
| College candles | POOLED | 1,323 | 1,009 | 96.7% | 96.9% | [95.8, 97.7] | +0.25 [-1.0, +1.5] | 97.8% | -1.0% [-2.3, +0.2] |

**YES side only, mid < 5%:**

| Data | Sport | n | Games | Mean mid | Hit rate | Wilson 95% | Hit − mid, pp [cluster CI] | Mean ask | Net return [cluster CI] |
|---|---|---|---|---|---|---|---|---|---|
| Dec 2026 live quotes | NBA | 2,688 | 117 | 3.2% | 3.5% | [2.9, 4.3] | +0.35 [-0.9, +1.6] | 4.1% | -20.0% [-47.7, +7.7] |
| Dec 2026 live quotes | NCAAB | 1,761 | 604 | 3.1% | 2.6% | [2.0, 3.5] | -0.46 [-1.5, +0.6] | 4.3% | -42.7% [-66.0, -19.4] |
| Dec 2026 live quotes | NFL | 59 | 23 | 3.7% | 3.4% | [0.9, 11.5] | -0.33 n/a | 4.3% | -25.3% n/a |
| Dec 2026 live quotes | NHL | 300 | 106 | 4.0% | 5.3% | [3.3, 8.5] | +1.38 [-1.5, +4.3] | 5.2% | -3.6% [-56.9, +49.6] |
| Dec 2026 live quotes | POOLED | 4,808 | 850 | 3.2% | 3.3% | [2.8, 3.9] | +0.10 [-0.6, +0.8] | 4.3% | -27.2% [-43.3, -11.0] |
| College candles | NCAAB | 2,634 | 1,363 | 3.3% | 3.3% | [2.7, 4.1] | +0.01 [-1.0, +1.0] | 4.7% | -33.5% [-53.7, -13.4] |
| College candles | NCAAF | 547 | 319 | 3.7% | 3.7% | [2.4, 5.6] | -0.04 [-2.5, +2.4] | 4.6% | -24.7% [-74.8, +25.3] |
| College candles | POOLED | 3,181 | 1,682 | 3.4% | 3.4% | [2.8, 4.0] | +0.00 [-0.8, +0.8] | 4.6% | -32.1% [-49.5, -14.6] |

Findings:
- By sport, favorites at 95%+ won between -0.47 and +0.61 pp relative to their mid. Even the tops of the pooled intervals (+0.78 and +0.45 pp) fall short of the 2.4+ pp needed to reach 99%.
- 0 of 32 testable sport × price-bucket gaps pass a Benjamini–Hochberg 5% false-discovery correction (`diff_bh_q`).
- Buying 95%+ favorites at the ask lost money in 6 of 6 sport samples. Positive point estimates appeared in 1 of 24 finer buckets at 85%+ (NFL 97-99, n=24) and 2 of 19 distinct subgroups with n ≥ 100 (NCAAB first_half_of_dates +0.3%; NHL first_half_of_dates +0.6%). Number of those cells whose interval lies wholly above zero: 0.
- The CSV holds every bucket and subgroup (props vs. game lines, spreads ≤ 2¢, earlier vs. later dates).

### Method

| Data | Sport | Contracts | Games | Dates | From | To | Median min before start |
|---|---|---|---|---|---|---|---|
| Dec 2026 live quotes | NBA | 31,099 | 117 | 18 | 2026-12-03 | 2026-12-26 | 51 |
| Dec 2026 live quotes | NCAAB | 20,137 | 676 | 17 | 2026-12-03 | 2026-12-23 | 52 |
| Dec 2026 live quotes | NFL | 1,679 | 36 | 10 | 2026-12-03 | 2026-12-26 | 55 |
| Dec 2026 live quotes | NHL | 7,690 | 129 | 17 | 2026-12-03 | 2026-12-26 | 53 |
| College candles | NCAAB | 44,933 | 6,004 | 171 | 2025-11-03 | 2026-11-28 | 60 |
| College candles | NCAAF | 34,203 | 1,489 | 61 | 2026-08-27 | 2026-11-28 | 60 |

- **Holdout.** This analysis and all paper sets use only games dated 2026-12-26 or earlier (Eastern date). The project's research rules reserve games from 2026-12-27 onward. Later real bets remain in the betting record and are flagged `in_research_holdout`.
- **Timing.** Prices are anchored to scheduled game start, not Kalshi's close time. Close usually comes after the game, so using it would leak the outcome.
  - `live_quotes_dec2026` (`research/model_continuous/quote_time_log/log/`): the snapshot nearest 60 minutes before start, within 15–180 minutes; 63,052 of 68,225 contracts qualified. Markets are moneylines, spreads and totals for four leagues, plus NBA points, rebounds, assists and threes and NHL points.
  - `college_candles_hist` (`research/college_pregame_2026-11-28/kalshi_pregame_prices.parquet`): the last completed hourly candle at or before the scheduled ESPN start, for NCAAB and NCAAF moneylines, spreads and totals.
- **Filters.** Yes/no settlements only (543 scalar results dropped in December); two-sided quotes (1,391 December and 2,642 college dropped); spread at most 10¢ (513 and 6,234 dropped). Buckets are [low, high) on the midpoint. On 1¢ ticks with bids of 1¢ or more and asks of 99¢ or less, midpoints stay inside 1–99¢, so the extreme 99¢ case is reported in the ask-based `ASK_99` rows.
- **Returns.** Buy one contract at the ask and hold to settlement (NO ask = 1 − YES bid). Taker fee = 0.07 × P × (1 − P) without rounding; `net_ret_cent_rounded_100lot` rounds up to the cent per 100 contracts. `net_ret = sum(payout − cost) / sum(cost)`. Available depth is ignored.
- `POOLED` rows are descriptive totals. Judge each sport on its own.
- **Sources not used.** `pm.db`: some candles are stored at 1/100 scale and most start times are missing. `snapshots.db` and `master.db.quotes`: costly scans on live databases (an earlier project study of October–December NBA/NHL game lines from `master.db.quotes`, `research/market_scout/sweep24_H32_findings_2026-12-24.md`, likewise found no actionable taker edge). `odds_hist.db` holds sportsbook lines. A longer export limited to 85–95¢ asks was skipped because it stops at 95¢ and its construction was not verified.

## Uncertainty and caveats

- **Dependence.** Ladder rungs, props in the same game and overlapping tickets move together. Wilson intervals assume independence and are too narrow. `cluster` intervals take the wider of game- and date-clustered 95% intervals. They are blank with fewer than 5 clusters or fewer than 10 instances of the rarer outcome. `n_games` and `n_days` say more about effective sample size than `n`.
- **Sample size.** The December market data covers roughly three weeks, with very few NFL games. Long-shot parlay P&L hinges on a few outcomes, so one good or bad month proves little.
- **Multiple testing.** These tables hold hundreds of cells, the same dates have been used in thousands of earlier project experiments, and this pack was not preregistered. An isolated attractive cell should be treated as noise until it holds up on new games.
- **Selection and survivorship.** Real legs are those the system chose. Models, rules and stakes changed throughout, so the record does not describe one fixed strategy. Older legs often lack model values. On unfinished days only early-resolving legs are counted. Some bets, particularly older and Dabble ones, may be missing. The college data leaves out games not matched to a schedule and sampled rather than collected all older spread and total rungs. The December quote log has gaps on some days.
- **Mixed fields.** `model_p` combines several model versions. 314 leg values equal the price exactly, and a few unmarked market stand-ins may remain.
- **Scope.** The extremes test covers buying every qualifying pregame contract at the ask. It says nothing direct about in-game trading, passive maker orders or selective strategies.

## Reproduce

`python3 build_pack.py` rebuilds all data files and charts from the project's source tree. It is read-only toward the sources and needs pandas, numpy, pyarrow, duckdb and matplotlib. The script is split into labeled sections for each output. The ledgers are live, so rerunning adds newer bets. `python3 make_readme.py` regenerates this page. Without the source tree, the calibration tables can be recomputed from the row-level CSVs included here.

Order, fill, RFQ and account identifiers, balances and free-text notes were omitted. The folder was scanned with gitleaks and `scan_secrets.py`.
