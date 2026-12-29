# AFL-8 — Full-board versus selected-ticket 3-leg rollover audit

Research/paper only. No live models, parlay builders, or trading scripts were changed; no protected databases were opened; no git push; no real bets.

## Verdict

**0 candidates promoted.** The +6% to +9% 3-leg rollover result does not survive on the broader full board. AFL-7's original +9.1% is exactly reproduced with its original tie order, but the result changes substantially with different tie breaks. One secondary combo numerically met the promotion bar and was withheld after review because all 14 of its tickets won.

## Batch telemetry

| Batch ID | Shards | Wall time | Estimated cost | Deleted | cleanup_errors | Remaining balance |
|---|---|---|---|---|---|---|
| e5155219057e4406ba32b4225f144103 | 36/36 | 75.7 s | 0.00841 USD | 36/36 | [] | $55.60 |

Each sandbox used 2 vCPU / 4 GB. Other batches’ sandboxes were left untouched. Auto top-up remains off.

## Data and cutoff

All 36 shards verified staged data. Maximum game date: **2026-12-26**. Rows dated ≥ 2026-12-27: **0**. Final-holdout rows: **0**.

Selected pool: 7,396 AFL-7 legs not flagged as in-game. Independent full board: 338,333 real Kalshi legs, including 4,486 overlapping real-ticket legs. Sources: timestamp-verified pregame quote logs, earlier game lines, NFL and college pregame candles, and fs_forward.parquet. fs_forward has no per-row timing and is lower priority; confirmed-pregame sensitivities are included.

All 949,971 rows in fs_legs.parquet are sportsbook or translated proxy prices and were excluded from strategy tests; proxy_inventory.csv tags them separately. No independent full-board MLB export with real Kalshi asks was found. The full board ends December 25.

| Sport | Selected legs | Selected dates | Full-board legs | Full-board dates | Full-board games |
|---|---|---|---|---|---|
| NBA | 4643 | 35 | 64358 | 52 | 376 |
| NFL | 830 | 20 | 36495 | 30 | 82 |
| NHL | 1235 | 26 | 12644 | 49 | 350 |
| NCAAF | 63 | 5 | 75790 | 61 | 1490 |
| MLB | 0 | 0 | 0 | 0 | 0 |
| NCAAB (shadow) | 625 | 16 | 149046 | 50 | 3571 |

## Track 1 — Selection-bias audit

One ticket per date, highest ask, maximum one leg per game and player, excluding NCAAB. AFL-8 breaks equal-ask ties lexically by leg identifier. Returns use AFL-7 empirical actual-fill RFQ curves fitted only on earlier dates. Full includes all dates with enough earlier RFQ history; forward also removes the first eight dates of each pool.

| Pool | Selection | K | Period | Dates / tickets | Games | Hit | ROI | Date 95% CI | Isotonic | First half | Second half | LODO range | Excl. top |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| selected | baseline | 3 | full | 36 | 108 | 88.9% | +1.2% | -12.0% to +12.2% | +1.3% | +0.3% | +2.0% | -0.5% to +4.0% | -0.5% |
| selected | baseline | 3 | forward | 30 | 90 | 90.0% | +2.5% | -11.4% to +14.0% | +2.7% | -3.0% | +8.1% | +0.6% to +6.1% | +0.6% |
| selected | baseline | 3 | matched | 35 | 105 | 88.6% | +1.1% | -12.6% to +12.4% | +1.3% | +0.1% | +2.1% | -0.5% to +4.1% | -0.5% |
| selected | baseline | 2 | forward | 30 | 60 | 93.3% | -0.2% | -11.2% to +7.9% | -0.1% | -2.2% | +1.8% | -1.4% to +3.2% | -1.4% |
| selected | baseline | 4 | forward | 27 | 108 | 85.2% | +4.3% | -14.5% to +20.4% | +4.5% | +1.9% | +6.6% | +1.1% to +8.3% | +1.1% |
| selected | filtered | 3 | full | 35 | 105 | 88.6% | +0.2% | -13.1% to +10.9% | +0.4% | +0.2% | +0.3% | -0.6% to +3.2% | -0.6% |
| selected | filtered | 3 | forward | 29 | 87 | 89.7% | +1.5% | -12.6% to +13.0% | +1.6% | -2.8% | +5.4% | +0.5% to +5.1% | +0.5% |
| selected | filtered | 3 | matched | 34 | 102 | 88.2% | -0.1% | -13.6% to +11.3% | +0.0% | +0.2% | -0.4% | -1.0% to +2.9% | -1.0% |
| selected | filtered | 2 | forward | 30 | 60 | 93.3% | +0.2% | -10.7% to +8.4% | +0.4% | -1.7% | +2.2% | -0.9% to +3.7% | -0.9% |
| selected | filtered | 4 | forward | 26 | 104 | 84.6% | +2.4% | -16.4% to +17.7% | +2.6% | +2.9% | +1.9% | +0.8% to +6.5% | +0.8% |
| fullboard | baseline | 3 | full | 53 | 159 | 86.8% | -13.2% | -22.8% to -5.2% | -13.0% | -9.2% | -17.0% | -13.7% to -11.5% | -13.7% |
| fullboard | baseline | 3 | forward | 53 | 159 | 86.8% | -13.2% | -22.8% to -5.2% | -13.0% | -9.2% | -17.0% | -13.7% to -11.5% | -13.7% |
| fullboard | baseline | 3 | matched | 39 | 117 | 87.2% | -12.9% | -23.7% to -3.0% | -12.7% | -12.1% | -13.7% | -13.6% to -10.6% | -13.6% |
| fullboard | baseline | 2 | forward | 53 | 106 | 90.6% | -10.6% | -19.4% to -3.4% | -10.4% | -6.4% | -14.6% | -10.9% to -8.9% | -10.9% |
| fullboard | baseline | 4 | forward | 50 | 200 | 86.0% | -13.0% | -23.3% to -3.9% | -12.9% | -12.6% | -13.4% | -13.7% to -11.2% | -13.7% |
| fullboard | filtered | 3 | full | 53 | 159 | 86.8% | -13.2% | -22.8% to -5.2% | -13.0% | -9.2% | -17.0% | -13.7% to -11.5% | -13.7% |
| fullboard | filtered | 3 | forward | 53 | 159 | 86.8% | -13.2% | -22.8% to -5.2% | -13.0% | -9.2% | -17.0% | -13.7% to -11.5% | -13.7% |
| fullboard | filtered | 3 | matched | 39 | 117 | 87.2% | -12.9% | -23.7% to -3.0% | -12.7% | -12.1% | -13.7% | -13.6% to -10.6% | -13.6% |
| fullboard | filtered | 2 | forward | 53 | 106 | 90.6% | -10.6% | -19.4% to -3.4% | -10.4% | -6.4% | -14.6% | -10.9% to -8.9% | -10.9% |
| fullboard | filtered | 4 | forward | 50 | 200 | 86.0% | -13.0% | -23.3% to -3.9% | -12.9% | -12.6% | -13.4% | -13.7% to -11.2% | -13.7% |

Exact date lists and daily 3-leg tickets are in summary.json.

### Tie-break audit

AFL-7 broke equal-ask ties using the original order of ticket records. This supplemental local audit randomizes only ties.

| Pool, baseline K=3 | Original-order ROI | Random-tie mean | Random-tie 5–95% | Positive random draws |
|---|---|---|---|---|
| selected_afl7_reproduction | +9.1% | +2.9% | -2.4% to +9.1% | 79.0% |
| selected | +9.3% | +5.8% | -1.5% to +10.8% | 92.5% |
| fullboard | -13.2% | -10.2% | -15.1% to -5.8% | 0.0% |

### Additional sensitivities, forward K=3

| Variant | Selection | Dates | Games | Hit | ROI | 95% CI |
|---|---|---|---|---|---|---|
| selected | ask<=0.97 sensitivity | baseline | 30 | 90 | 90.0% | +3.6% | -10.3% to +15.3% |
| selected | ask<=0.97 sensitivity | filtered | 29 | 87 | 89.7% | +2.2% | -12.2% to +13.7% |
| fullboard | ask<=0.97 sensitivity | baseline | 53 | 159 | 84.9% | -10.1% | -20.6% to -0.2% |
| fullboard | ask<=0.97 sensitivity | filtered | 53 | 159 | 84.9% | -10.1% | -20.6% to -0.2% |
| fullboard_unselected | baseline | 53 | 159 | 86.8% | -13.2% | -22.8% to -5.2% |
| fullboard_unselected | filtered | 53 | 159 | 86.8% | -13.2% | -22.8% to -5.2% |
| fullboard_confirmed | baseline | 53 | 159 | 86.8% | -13.2% | -22.8% to -5.2% |
| fullboard_confirmed | filtered | 53 | 159 | 86.8% | -13.2% | -22.8% to -5.2% |
| fullboard_liquid | baseline | 53 | 159 | 88.7% | -11.3% | -20.6% to -3.7% |
| fullboard_liquid | filtered | 53 | 159 | 88.7% | -11.3% | -20.6% to -3.7% |
| selected_confirmed | baseline | 2 | 6 | 100.0% | +3.0% | +1.4% to +4.5% |
| selected_confirmed | filtered | 2 | 6 | 100.0% | +3.0% | +1.4% to +4.5% |
| fullboard_props | baseline | 30 | 90 | 86.7% | -8.8% | -23.3% to +2.9% |
| fullboard_props | filtered | 30 | 90 | 86.7% | -8.8% | -23.3% to +2.9% |
| selected_afl7_reproduction | baseline | 31 | 93 | 90.3% | +2.6% | -10.9% to +13.7% |
| selected_afl7_reproduction | filtered | 30 | 90 | 90.0% | +1.5% | -12.2% to +12.5% |

The full board often offers 0.99 legs. Forward baseline full-board tickets averaged 0.987 per leg, with median posted multiplier 1.031x. ROI at posted prices was -10.1%.

## Track 2 — Sides and sport × stat families

Walk-forward evaluation begins 2026-09-10. Calibration uses only earlier dates. Edge = hit rate − ask; edge t statistics test whether edge exceeds +0.52 pp. Direct ROI deducts the taker fee; combo ROI uses all-in RFQ pricing.

| Group | Legs | Games | Dates | Edge (pp) | Edge t game / date | Direct ROI | 3-leg combo ROI | Combos |
|---|---|---|---|---|---|---|---|---|
| ALL | no | >=0.85 | 29795 | 1931 | 89 | -1.24 | -5.95 / -5.88 | -1.9% | -18.9% | 53 |
| ALL | no | 0.85-0.90 | 9452 | 1712 | 88 | -0.80 | -3.13 / -2.81 | -1.8% | -17.9% | 53 |
| ALL | no | 0.90-0.95 | 11170 | 1781 | 88 | -1.27 | -4.92 / -4.98 | -1.9% | -23.4% | 53 |
| ALL | no | 0.95+ | 9173 | 1341 | 85 | -1.65 | -6.83 / -6.98 | -1.9% | -16.3% | 50 |
| ALL | yes | >=0.85 | 8598 | 1816 | 90 | -2.39 | -5.26 / -4.25 | -3.2% | -3.2% | 51 |
| ALL | yes | 0.85-0.90 | 3454 | 1504 | 87 | -1.61 | -2.95 / -2.27 | -2.7% | -3.3% | 51 |
| ALL | yes | 0.90-0.95 | 3229 | 1335 | 87 | -2.45 | -4.19 / -4.37 | -3.2% | +3.1% | 51 |
| ALL | yes | 0.95+ | 1915 | 1031 | 74 | -3.72 | -5.93 / -5.08 | -4.0% | -3.8% | 50 |
| ALL | mixed | >=0.85 | 38393 | 2012 | 91 | -1.50 | -7.78 / -6.71 | -2.2% | -8.0% | 51 |
| ALL | mixed | 0.85-0.90 | 12906 | 1818 | 89 | -1.02 | -4.26 / -3.57 | -2.0% | -13.3% | 52 |
| ALL | mixed | 0.90-0.95 | 14399 | 1870 | 90 | -1.54 | -6.36 / -6.51 | -2.2% | -20.6% | 51 |
| ALL | mixed | 0.95+ | 11088 | 1655 | 88 | -2.01 | -8.61 / -7.89 | -2.3% | -8.2% | 50 |
| adaptive prior-date families | mixed | >=0.85 | 3595 | 375 | 50 | -0.93 | -2.27 / -2.20 | -1.6% | -7.2% | 28 |
| adaptive prior-date families | no | >=0.85 | 2781 | 375 | 50 | -1.02 | -2.17 / -2.24 | -1.7% | -2.2% | 39 |
| adaptive prior-date families | yes | >=0.85 | 814 | 219 | 40 | -0.62 | -0.78 / -0.80 | -1.2% | +4.2% | 25 |
| NBA | 3PM | mixed | >=0.85 | 1856 | 117 | 19 | +0.31 | -0.29 / -0.25 | -0.2% | -1.8% | 14 |
| NBA | Spread | mixed | >=0.85 | 4145 | 287 | 41 | -2.23 | -3.02 / -2.82 | -2.8% | -15.7% | 34 |
| NCAAF | ML | mixed | >=0.85 | 484 | 307 | 23 | -0.95 | -0.82 / -1.04 | -1.6% | -4.0% | 7 |
| NHL | AST | mixed | >=0.85 | 38 | 5 | 2 | -10.66 | -2.02 / -14.59 | -12.0% | -100.0% | 1 |
| NBA | AST | mixed | >=0.85 | 1562 | 120 | 19 | -0.66 | -1.65 / -2.21 | -1.3% | -10.7% | 14 |
| NBA | Steals | mixed | >=0.85 | 47 | 13 | 1 | +4.89 | 1.37 / — | +4.8% | -100.0% | 1 |
| NCAAF | Spread | mixed | >=0.85 | 7442 | 1092 | 50 | -1.93 | -3.67 / -5.61 | -2.7% | -26.2% | 17 |
| NHL | Goals | mixed | >=0.85 | 99 | 8 | 3 | -0.19 | -0.22 / -0.45 | -0.8% | +11.5% | 2 |
| NBA | Blocks | mixed | >=0.85 | 15 | 9 | 1 | +9.40 | 21.56 / — | +9.7% | +22.3% | 1 |
| NBA | Total | mixed | >=0.85 | 3460 | 287 | 41 | -1.44 | -1.89 / -1.90 | -2.1% | -6.3% | 34 |
| NCAAF | Total | mixed | >=0.85 | 4825 | 1073 | 51 | -4.27 | -7.44 / -7.72 | -5.3% | -5.4% | 17 |
| NHL | ML | mixed | >=0.85 | 1 | 1 | 1 | +5.00 | — / — | +4.9% | — | 0 |
| NBA | Other | mixed | >=0.85 | 8 | 5 | 1 | -16.12 | -0.82 / — | -18.8% | +23.7% | 1 |
| NFL | Passing | mixed | >=0.85 | 476 | 68 | 29 | +0.70 | 0.11 / 0.10 | +0.2% | -16.4% | 5 |
| NHL | NHL Points | mixed | >=0.85 | 1349 | 148 | 20 | +0.06 | -0.46 / -0.47 | -0.6% | -11.7% | 18 |
| NBA | PTS | mixed | >=0.85 | 1726 | 118 | 19 | -1.36 | -2.92 / -3.66 | -2.2% | -15.8% | 14 |
| NFL | Receiving | mixed | >=0.85 | 5773 | 73 | 29 | -0.72 | -1.93 / -2.23 | -1.3% | -1.2% | 5 |
| NHL | Spread | mixed | >=0.85 | 268 | 223 | 41 | +3.33 | 1.59 / 1.55 | +3.0% | +1.2% | 31 |
| NBA | REB | mixed | >=0.85 | 2078 | 123 | 19 | -0.61 | -1.98 / -2.14 | -1.3% | -22.7% | 15 |
| NFL | Rushing | mixed | >=0.85 | 1462 | 72 | 29 | +0.18 | -0.36 / -0.38 | -0.3% | -18.5% | 5 |
| NHL | Total | mixed | >=0.85 | 1279 | 302 | 42 | -0.84 | -1.65 / -1.67 | -1.3% | -3.1% | 36 |

Non-shadow groups reliably clearing +0.52 pp/leg: **0**. NO legs lost less than YES legs, but both lost money. NCAAB shadow results and side-specific families are in summary.json.

## Track 3 — Bankroll simulations

Each simulation uses 5,000 resamples of complete dates. Every strategy starts with $1. Stop-target and ratchet strategies contribute a new $1 after a completed cycle; the ratchet also restarts after a bust. Pure compounding stops after its first bust. Net profit subtracts all contributions. Flat betting continues staking $1 even if cumulative wealth is negative, as in AFL-7. Fractional Kelly is capped at 25% of bankroll. Ruin means contribution-adjusted equity reached zero or below. Drawdown can exceed 100% when new contributions are made. Sharpe and Sortino are unannualized, based on per-slate dollar profit.

### selected | baseline — 30 forward slates

| Strategy | Median ending wealth | Median contributions | Median net profit | P(profit) | P(ruin) | Median max DD | Sharpe | Sortino | Net at RFQ 0.960 / 0.977 / 0.984 |
|---|---|---|---|---|---|---|---|---|---|
| flat | $1.86 | $1.00 | $0.86 | 66.9% | 41.0% | 84.4% | 0.08 | 0.08 | $0.61 / $1.00 / $1.16 |
| kelly_10 | $1.00 | $1.00 | $0.00 | 0.0% | 0.0% | 0.0% | — | — | $0.00 / $0.00 / $0.00 |
| kelly_25 | $1.00 | $1.00 | $0.00 | 0.0% | 0.0% | 0.0% | — | — | $0.00 / $0.00 / $0.00 |
| kelly_50 | $1.00 | $1.00 | $0.00 | 0.0% | 0.0% | 0.0% | — | — | $0.00 / $0.00 / $0.00 |
| stop_2 | $7.90 | $7.00 | $1.10 | 65.4% | 57.4% | 100.0% | 0.08 | 0.07 | $0.76 / $1.29 / $1.51 |
| stop_3 | $6.39 | $5.00 | $1.29 | 63.2% | 67.1% | 100.0% | 0.07 | 0.07 | $0.81 / $1.54 / $1.75 |
| stop_5 | $6.53 | $4.00 | $1.58 | 63.4% | 75.1% | 145.1% | 0.07 | 0.07 | $1.25 / $1.82 / $2.03 |
| stop_10 | $3.32 | $4.00 | -$0.59 | 46.6% | 85.5% | 152.7% | -0.02 | -0.03 | -$1.05 / -$0.22 / $0.26 |
| ratchet_50 | $4.29 | $4.00 | $0.52 | 56.6% | 56.0% | 107.5% | 0.03 | 0.02 | $0.23 / $0.70 / $0.91 |
| compound | $0.00 | $1.00 | -$1.00 | 3.9% | 96.1% | 100.0% | -0.08 | -0.09 | -$1.00 / -$1.00 / -$1.00 |

### selected | filtered — 29 forward slates

| Strategy | Median ending wealth | Median contributions | Median net profit | P(profit) | P(ruin) | Median max DD | Sharpe | Sortino | Net at RFQ 0.960 / 0.977 / 0.984 |
|---|---|---|---|---|---|---|---|---|---|
| flat | $1.54 | $1.00 | $0.54 | 62.3% | 45.8% | 91.9% | 0.05 | 0.05 | $0.31 / $0.70 / $0.87 |
| kelly_10 | $1.00 | $1.00 | $0.00 | 0.0% | 0.0% | 0.0% | — | — | $0.00 / $0.00 / $0.00 |
| kelly_25 | $1.00 | $1.00 | $0.00 | 0.0% | 0.0% | 0.0% | — | — | $0.00 / $0.00 / $0.00 |
| kelly_50 | $1.00 | $1.00 | $0.00 | 0.0% | 0.0% | 0.0% | — | — | $0.00 / $0.00 / $0.00 |
| stop_2 | $7.53 | $6.00 | $0.68 | 60.0% | 60.6% | 100.0% | 0.05 | 0.05 | $0.42 / $0.88 / $1.11 |
| stop_3 | $5.70 | $5.00 | $0.78 | 58.4% | 69.1% | 100.0% | 0.05 | 0.04 | $0.36 / $1.11 / $1.41 |
| stop_5 | $6.13 | $4.00 | $1.23 | 59.3% | 77.9% | 151.2% | 0.06 | 0.05 | $0.66 / $1.48 / $1.66 |
| stop_10 | $2.84 | $4.00 | -$1.07 | 42.9% | 87.3% | 157.2% | -0.03 | -0.04 | -$1.42 / -$0.74 / -$0.33 |
| ratchet_50 | $3.97 | $4.00 | $0.17 | 52.0% | 58.5% | 114.9% | 0.01 | -0.00 | -$0.12 / $0.36 / $0.55 |
| compound | $0.00 | $1.00 | -$1.00 | 4.3% | 95.7% | 100.0% | -0.09 | -0.10 | -$1.00 / -$1.00 / -$1.00 |

### fullboard | baseline — 53 forward slates

| Strategy | Median ending wealth | Median contributions | Median net profit | P(profit) | P(ruin) | Median max DD | Sharpe | Sortino | Net at RFQ 0.960 / 0.977 / 0.984 |
|---|---|---|---|---|---|---|---|---|---|
| flat | -$5.96 | $1.00 | -$6.96 | 0.0% | 99.8% | 685.7% | -0.38 | -0.36 | -$6.99 / -$6.97 / -$6.96 |
| kelly_10 | $1.00 | $1.00 | $0.00 | 0.0% | 0.0% | 0.0% | — | — | $0.00 / $0.00 / $0.00 |
| kelly_25 | $1.00 | $1.00 | $0.00 | 0.0% | 0.0% | 0.0% | — | — | $0.00 / $0.00 / $0.00 |
| kelly_50 | $1.00 | $1.00 | $0.00 | 0.0% | 0.0% | 0.0% | — | — | $0.00 / $0.00 / $0.00 |
| stop_2 | $0.99 | $8.00 | -$7.00 | 0.0% | 99.9% | 693.6% | -0.38 | -0.36 | -$7.00 / -$7.00 / -$7.00 |
| stop_3 | $0.99 | $8.00 | -$7.00 | 0.0% | 99.9% | 693.6% | -0.38 | -0.36 | -$7.00 / -$7.00 / -$7.00 |
| stop_5 | $0.99 | $8.00 | -$7.00 | 0.0% | 99.9% | 693.6% | -0.38 | -0.36 | -$7.00 / -$7.00 / -$7.00 |
| stop_10 | $0.99 | $8.00 | -$7.00 | 0.0% | 99.9% | 693.6% | -0.38 | -0.36 | -$7.00 / -$7.00 / -$7.00 |
| ratchet_50 | $1.16 | $8.00 | -$6.79 | 0.0% | 99.7% | 672.4% | -0.38 | -0.36 | -$6.81 / -$6.79 / -$6.79 |
| compound | $0.00 | $1.00 | -$1.00 | 0.0% | 99.9% | 100.0% | -0.14 | -0.14 | -$1.00 / -$1.00 / -$1.00 |

### fullboard | filtered — 53 forward slates

| Strategy | Median ending wealth | Median contributions | Median net profit | P(profit) | P(ruin) | Median max DD | Sharpe | Sortino | Net at RFQ 0.960 / 0.977 / 0.984 |
|---|---|---|---|---|---|---|---|---|---|
| flat | -$5.93 | $1.00 | -$6.93 | 0.0% | 99.9% | 680.0% | -0.38 | -0.36 | -$6.96 / -$6.94 / -$6.93 |
| kelly_10 | $1.00 | $1.00 | $0.00 | 0.0% | 0.0% | 0.0% | — | — | $0.00 / $0.00 / $0.00 |
| kelly_25 | $1.00 | $1.00 | $0.00 | 0.0% | 0.0% | 0.0% | — | — | $0.00 / $0.00 / $0.00 |
| kelly_50 | $1.00 | $1.00 | $0.00 | 0.0% | 0.0% | 0.0% | — | — | $0.00 / $0.00 / $0.00 |
| stop_2 | $0.99 | $8.00 | -$7.00 | 0.0% | 99.9% | 689.3% | -0.38 | -0.36 | -$7.00 / -$7.00 / -$7.00 |
| stop_3 | $0.99 | $8.00 | -$7.00 | 0.0% | 99.9% | 689.3% | -0.38 | -0.36 | -$7.00 / -$7.00 / -$7.00 |
| stop_5 | $0.99 | $8.00 | -$7.00 | 0.0% | 99.9% | 689.3% | -0.38 | -0.36 | -$7.00 / -$7.00 / -$7.00 |
| stop_10 | $0.99 | $8.00 | -$7.00 | 0.0% | 99.9% | 689.3% | -0.38 | -0.36 | -$7.00 / -$7.00 / -$7.00 |
| ratchet_50 | $1.16 | $8.00 | -$6.77 | 0.0% | 99.7% | 669.1% | -0.38 | -0.36 | -$6.79 / -$6.78 / -$6.77 |
| compound | $0.00 | $1.00 | -$1.00 | 0.0% | 99.9% | 100.0% | -0.14 | -0.14 | -$1.00 / -$1.00 / -$1.00 |

Kelly uses earlier outcomes shrunk toward implied probability. Unchanged Kelly balances mean the estimated edge was not positive and the strategy stayed in cash. Fixed RFQ sensitivities apply to tickets from 1.1x to 5x; other tickets retain walk-forward ratios.

## Track 4 — RFQ fill-slippage drivers

Inputs: 431 actual fills and 265 quote-only RFQs. Removing overlapping quotes leaves 646 observations. Primary short combos are posted at 1.1x to below 5x. Out-of-sample set: 84 observations on 16 dates (23 fills, 61 quotes), trained only on earlier dates.

| Model | OOS R² | OOS MAE | AUC high vs low | Predicted high: count / precision | Predicted low: count / precision |
|---|---|---|---|---|---|
| empirical | -0.24 | 0.0722 | 0.54 | 65 / 55.4% | 3 / 0.0% |
| isotonic | -0.19 | 0.0697 | 0.52 | 71 / 56.3% | 2 / 0.0% |
| ridge_multiplier | -0.59 | 0.1021 | 0.59 | 76 / 56.6% | 0 / — |
| ridge_structural | -2.09 | 0.1559 | 0.70 | 70 / 57.1% | 6 / 16.7% |
| ridge_full | -0.84 | 0.1101 | 0.78 | 49 / 75.5% | 15 / 6.7% |
| tree_full | -0.52 | 0.0966 | 0.29 | 8 / 100.0% | 10 / 10.0% |
| boost_full | -0.76 | 0.1181 | 0.32 | 10 / 80.0% | 52 / 5.8% |
| short_trained_ridge_full | 0.12 | 0.0776 | 0.84 | 50 / 72.0% | 13 / 61.5% |

High fill ≥ 0.97; high haircut < 0.90.

| Added to multiplier-only ridge | OOS R² | OOS MAE | MAE improvement | t game / date |
|---|---|---|---|---|
| leg_count | -1.48 | 0.1299 | -0.0279 | -4.12 / -1.84 |
| sport_mix | -1.28 | 0.1147 | -0.0127 | -1.45 / -0.63 |
| ask_dispersion | -0.72 | 0.1038 | -0.0017 | -0.52 / -0.25 |
| same_game | -1.70 | 0.1525 | -0.0505 | -4.85 / -1.83 |
| quote_count | -0.01 | 0.0776 | +0.0245 | 5.12 / 2.10 |
| day_and_volume | -1.08 | 0.1107 | -0.0086 | -0.79 / -0.35 |

Descriptive short-combo results, not out-of-sample:

| Dimension | Group | N | Dates | Median ratio | High-fill share | High-haircut share |
|---|---|---|---|---|---|---|
| leg_group | 11+ | 11 | 7 | 0.977 | 72.7% | 9.1% |
| leg_group | 2 | 14 | 3 | 0.640 | 7.1% | 64.3% |
| leg_group | 3 | 8 | 3 | 0.971 | 50.0% | 37.5% |
| leg_group | 4-5 | 36 | 3 | 0.978 | 61.1% | 8.3% |
| leg_group | 6-10 | 17 | 9 | 0.986 | 88.2% | 0.0% |
| sport_mix | NBA | 26 | 8 | 0.975 | 61.5% | 19.2% |
| sport_mix | NCAAB | 2 | 2 | 1.011 | 100.0% | 0.0% |
| sport_mix | NFL | 12 | 3 | 0.635 | 25.0% | 66.7% |
| sport_mix | NHL | 2 | 1 | 0.962 | 0.0% | 0.0% |
| sport_mix | cross-sport | 44 | 6 | 0.980 | 65.9% | 6.8% |
| game_structure | cross-game | 31 | 6 | 0.983 | 93.5% | 0.0% |
| game_structure | same-game | 52 | 14 | 0.946 | 34.6% | 30.8% |
| game_structure | unknown | 3 | 1 | 1.012 | 100.0% | 0.0% |
| quote_group | 0-2 | 1 | 1 | 0.746 | 0.0% | 100.0% |
| quote_group | 11+ | 8 | 3 | 0.925 | 50.0% | 50.0% |
| quote_group | 3-5 | 28 | 3 | 0.980 | 60.7% | 3.6% |
| quote_group | 6-10 | 31 | 5 | 0.976 | 58.1% | 25.8% |
| weekend | weekday | 39 | 13 | 0.960 | 46.2% | 35.9% |
| weekend | weekend | 47 | 5 | 0.980 | 68.1% | 4.3% |

Feature coverage: ask dispersion 530/646 (short combos 41/86); game structure 643/646; quote count 258/646. Quote count becomes known after requesting quotes and before accepting one. Daily slate volume may include games recorded later that day.

No slippage rule is reliable enough to use before accepting a quote. Ridge trained only on earlier short combos showed some ranking ability, but its MAE did not beat the simple empirical curve.

## Promotion and multiple testing

The ledger contains **1119** tests, including three supplemental tie-break diagnostics. 321 pass global BH and 46 pass global Bonferroni; most significant tests identify negative returns.

NBA assists YES 3-leg combos won 14/14 tickets across 42 games, returning +8.0%, and numerically passed the stated bar. **Withheld:** no ticket lost, median posted multiplier was 1.096x, and all underlying NBA assists YES legs returned -1.1% directly. If legs were independent with probabilities equal to their asks, the probability of winning all 14 tickets would be 27.0%.

All dates through December 26 were examined in earlier research, so internal forward splits are not an untouched holdout.

## Recommendation for AFL-9

For AFL-9, return to predicting high-probability full-board busts before placement using minutes, injuries, and role changes, with data through December 26 only. Test one prespecified cross-game 3-leg paper rule requiring a posted multiplier of at least 1.1x and averaging results over tied asks. Keep NHL spreads, NFL passing, and NBA 3PM as paper watchlists only, and collect contemporaneous paper RFQ quotes for exact full-board tickets. Leave December 27 onward and the final holdout untouched.

AFL-9 was not launched.
