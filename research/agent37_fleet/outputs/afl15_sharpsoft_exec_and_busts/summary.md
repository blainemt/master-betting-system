# AFL-15 — Sharp-versus-soft execution and Kalshi bust audit

Research and paper trading only.

- Main batch: a005b791f95142579603a60f922a855c; successful shards: 36/36.
- Estimated Agent37 cost including staging and retries: USD 0.042544; remaining balance: USD 55.444536.
- Cleanup errors: []; AFL-15 sandboxes remaining: [].
- Maximum game date: 2026-12-26; rows on or after 2026-12-27: 0. No Odds API credits used.
- Tests: 2971 (12 primary, 2959 exploratory). Promoted: 0.

## Definitions

Sportsbook bets are flat USD 1 paper bets at recorded prices; pushes return the stake. CLV follows AFL-14: closing consensus de-vigged probability minus the soft book’s de-vigged probability at entry, translated to the entry line. Closing fair minus fill price also accounts for the price paid.
Strict freshness uses the market update time, falling back to the bookmaker update time. Both the difference between sharp and soft updates and the age of each update must be within the stated window. AFL-14 compared shared snapshot times, which can conceal stale underlying quotes.
Delayed fills use the same soft book and side at a later pregame snapshot. Main delayed tests exclude the closing snapshot. Conditional fills require the original edge threshold to remain; unconditional fills take the later price regardless.
Kalshi leg returns deduct a taker fee of 0.07 × ask × (1 − ask). Ticket results use actual recorded stakes and profit or loss. NCAAB is shadow-only.
All results are retrospective. Primary rules were frozen before this batch, but AFL-14 discovered the underlying lead on the same historical period.

## Track 1 — Sharp-versus-soft executability

### Total: pooled freshness

| Test | Bets | ROI | t game / date | ROI excl. top | CLV (pp) | Close fair - price (pp) | EV at close |
|---|---|---|---|---|---|---|---|
| T1 / CORE5 / Total / baseline / edge>=0.02 | 539 | +10.6% | +2.76 / +2.72 | +10.5% | +4.71 | +2.20 | +4.0% |
| T1 / CORE5 / Total / baseline / edge>=0.03 | 195 | +17.9% | +2.84 / +2.94 | +17.5% | +5.24 | +2.75 | +5.1% |
| T1 / CORE5 / Total / baseline / edge>=0.04 | 75 | +12.6% | +1.21 / +1.36 | +11.5% | +5.88 | +3.38 | +6.3% |
| T1 / CORE5 / Total / strict_fresh_2m / edge>=0.02 | 499 | +9.0% | +2.24 / +2.24 | +8.8% | +4.69 | +2.18 | +4.0% |
| T1 / CORE5 / Total / strict_fresh_2m_clean / edge>=0.02 | 465 | +7.4% | +1.77 / +1.78 | +7.2% | +4.58 | +2.08 | +3.8% |
| T1 / CORE5 / Total / strict_fresh_5m / edge>=0.02 | 525 | +9.9% | +2.53 / +2.49 | +9.7% | +4.73 | +2.21 | +4.1% |
| T1 / CORE5 / Total / strict_fresh_5m_clean / edge>=0.02 | 486 | +8.5% | +2.09 / +2.06 | +8.3% | +4.63 | +2.13 | +3.9% |
| T1 / CORE5 / Total / strict_fresh_10m / edge>=0.02 | 537 | +10.4% | +2.69 / +2.65 | +10.2% | +4.71 | +2.20 | +4.0% |
| T1 / CORE5 / Total / strict_fresh_10m_clean / edge>=0.02 | 497 | +9.2% | +2.28 / +2.26 | +9.0% | +4.56 | +2.07 | +3.8% |
| T1 / CORE5 / Total / strict_fresh_30m / edge>=0.02 | 539 | +10.6% | +2.76 / +2.72 | +10.5% | +4.71 | +2.20 | +4.0% |
| T1 / CORE5 / Total / strict_fresh_30m_clean / edge>=0.02 | 499 | +9.5% | +2.37 / +2.34 | +9.4% | +4.57 | +2.07 | +3.8% |
| T1 / CORE5 / Total / strict_fresh_2m / edge>=0.03 | 173 | +14.0% | +2.06 / +2.14 | +13.5% | +5.45 | +2.95 | +5.5% |
| T1 / CORE5 / Total / strict_fresh_2m_clean / edge>=0.03 | 144 | +9.4% | +1.24 / +1.29 | +8.8% | +5.26 | +2.79 | +5.2% |
| T1 / CORE5 / Total / strict_fresh_5m / edge>=0.03 | 184 | +15.8% | +2.42 / +2.51 | +15.4% | +5.31 | +2.81 | +5.2% |
| T1 / CORE5 / Total / strict_fresh_5m_clean / edge>=0.03 | 150 | +12.1% | +1.63 / +1.68 | +11.5% | +5.15 | +2.68 | +5.0% |
| T1 / CORE5 / Total / strict_fresh_10m / edge>=0.03 | 194 | +17.7% | +2.79 / +2.90 | +17.3% | +5.24 | +2.74 | +5.1% |
| T1 / CORE5 / Total / strict_fresh_10m_clean / edge>=0.03 | 159 | +14.1% | +1.97 / +2.05 | +13.6% | +4.94 | +2.47 | +4.6% |
| T1 / CORE5 / Total / strict_fresh_30m / edge>=0.03 | 195 | +17.9% | +2.84 / +2.94 | +17.5% | +5.24 | +2.75 | +5.1% |
| T1 / CORE5 / Total / strict_fresh_30m_clean / edge>=0.03 | 160 | +14.6% | +2.05 / +2.11 | +14.1% | +4.97 | +2.51 | +4.7% |
| T1 / CORE5 / Total / strict_fresh_2m / edge>=0.04 | 68 | +4.8% | +0.44 / +0.51 | +3.5% | +5.83 | +3.32 | +6.1% |
| T1 / CORE5 / Total / strict_fresh_2m_clean / edge>=0.04 | 43 | -8.4% | -0.58 / -0.64 | -10.9% | +5.75 | +3.29 | +6.1% |
| T1 / CORE5 / Total / strict_fresh_5m / edge>=0.04 | 71 | +8.2% | +0.76 / +0.88 | +6.9% | +5.78 | +3.27 | +6.0% |
| T1 / CORE5 / Total / strict_fresh_5m_clean / edge>=0.04 | 44 | -1.9% | -0.13 / -0.15 | -4.2% | +5.76 | +3.31 | +6.2% |
| T1 / CORE5 / Total / strict_fresh_10m / edge>=0.04 | 75 | +12.6% | +1.21 / +1.36 | +11.5% | +5.88 | +3.38 | +6.3% |
| T1 / CORE5 / Total / strict_fresh_10m_clean / edge>=0.04 | 47 | +4.0% | +0.29 / +0.32 | +2.0% | +5.52 | +3.07 | +5.7% |
| T1 / CORE5 / Total / strict_fresh_30m / edge>=0.04 | 75 | +12.6% | +1.21 / +1.36 | +11.5% | +5.88 | +3.38 | +6.3% |
| T1 / CORE5 / Total / strict_fresh_30m_clean / edge>=0.04 | 48 | +5.9% | +0.43 / +0.48 | +4.0% | +5.61 | +3.17 | +5.9% |
| T1 / CORE5 / Total / stale_or_missing / edge>=0.02 | 2 | +76.7% | — / — | +62.5% | +4.32 | +1.92 | +3.2% |
| T1 / CORE5 / Total / stale_or_missing / edge>=0.03 | 1 | +62.5% | — / — | — | +5.69 | +3.27 | +5.3% |
| T1 / CORE5 / Total / stale_or_missing / edge>=0.04 | 0 | — | — / — | — | — | — | — |
| T1 / CORE5 / Total / anomalous / edge>=0.02 | 45 | +29.0% | +2.47 / +2.48 | +27.6% | +6.20 | +3.55 | +6.4% |
| T1 / CORE5 / Total / anomalous / edge>=0.03 | 36 | +32.2% | +2.49 / +2.52 | +30.5% | +6.44 | +3.82 | +6.9% |
| T1 / CORE5 / Total / anomalous / edge>=0.04 | 27 | +24.4% | +1.54 / +1.66 | +21.9% | +6.35 | +3.75 | +6.9% |

### Total: delayed execution

| Test | Bets | ROI | t game / date | ROI excl. top | CLV (pp) | Close fair - price (pp) | EV at close | Signals | Fill rate | Median delay (min) |
|---|---|---|---|---|---|---|---|---|---|---|
| T1 / CORE5 / Total / delayed / next / remaining_edge / edge>=0.02 | 311 | +8.6% | +1.71 / +1.70 | +8.3% | +4.78 | +2.25 | +4.1% | 497 | +62.6% | +30.0 |
| T1 / CORE5 / Total / delayed / next / unconditional / edge>=0.02 | 491 | +7.8% | +1.91 / +1.91 | +7.6% | +3.43 | +0.95 | +1.7% | 497 | +98.8% | +30.0 |
| T1 / CORE5 / Total / delayed / 15m / remaining_edge / edge>=0.02 | 302 | +9.4% | +1.85 / +1.86 | +9.2% | +4.90 | +2.37 | +4.3% | 497 | +60.8% | +30.0 |
| T1 / CORE5 / Total / delayed / 15m / unconditional / edge>=0.02 | 490 | +8.1% | +1.97 / +1.96 | +7.8% | +3.44 | +0.96 | +1.7% | 497 | +98.6% | +40.0 |
| T1 / CORE5 / Total / delayed / 30m / remaining_edge / edge>=0.02 | 300 | +9.6% | +1.87 / +1.87 | +9.3% | +4.94 | +2.40 | +4.4% | 497 | +60.4% | +30.0 |
| T1 / CORE5 / Total / delayed / 30m / unconditional / edge>=0.02 | 489 | +8.4% | +2.04 / +2.03 | +8.1% | +3.43 | +0.95 | +1.7% | 497 | +98.4% | +50.0 |
| T1 / CORE5 / Total / delayed / 60m / remaining_edge / edge>=0.02 | 270 | +12.0% | +2.24 / +2.28 | +11.7% | +5.04 | +2.50 | +4.6% | 497 | +54.3% | +60.0 |
| T1 / CORE5 / Total / delayed / 60m / unconditional / edge>=0.02 | 488 | +8.5% | +2.06 / +2.06 | +8.2% | +3.30 | +0.82 | +1.4% | 497 | +98.2% | +70.0 |
| T1 / CORE5 / Total / delayed / next_including_close / remaining_edge / edge>=0.02 | 311 | +8.6% | +1.71 / +1.70 | +8.3% | +4.78 | +2.25 | +4.1% | 497 | +62.6% | +30.0 |
| T1 / CORE5 / Total / delayed / next_including_close / unconditional / edge>=0.02 | 491 | +7.8% | +1.91 / +1.91 | +7.6% | +3.43 | +0.95 | +1.7% | 497 | +98.8% | +30.0 |
| T1 / CORE5 / Total / delayed / next / remaining_edge / edge>=0.03 | 68 | +14.0% | +1.29 / +1.26 | +12.8% | +5.85 | +3.33 | +6.2% | 159 | +42.8% | +30.0 |
| T1 / CORE5 / Total / delayed / next / unconditional / edge>=0.03 | 158 | +11.8% | +1.63 / +1.68 | +11.1% | +3.18 | +0.74 | +1.3% | 159 | +99.4% | +60.0 |
| T1 / CORE5 / Total / delayed / 15m / remaining_edge / edge>=0.03 | 68 | +16.8% | +1.56 / +1.56 | +15.6% | +5.90 | +3.38 | +6.3% | 159 | +42.8% | +30.0 |
| T1 / CORE5 / Total / delayed / 15m / unconditional / edge>=0.03 | 158 | +11.8% | +1.63 / +1.68 | +11.1% | +3.13 | +0.70 | +1.2% | 159 | +99.4% | +60.0 |
| T1 / CORE5 / Total / delayed / 30m / remaining_edge / edge>=0.03 | 66 | +17.6% | +1.61 / +1.65 | +16.4% | +6.23 | +3.72 | +7.0% | 159 | +41.5% | +40.0 |
| T1 / CORE5 / Total / delayed / 30m / unconditional / edge>=0.03 | 157 | +12.7% | +1.75 / +1.80 | +12.1% | +3.11 | +0.68 | +1.1% | 159 | +98.7% | +60.0 |
| T1 / CORE5 / Total / delayed / 60m / remaining_edge / edge>=0.03 | 61 | +17.8% | +1.58 / +1.64 | +16.6% | +6.17 | +3.66 | +6.8% | 159 | +38.4% | +60.0 |
| T1 / CORE5 / Total / delayed / 60m / unconditional / edge>=0.03 | 157 | +12.5% | +1.73 / +1.78 | +11.9% | +2.96 | +0.53 | +0.9% | 159 | +98.7% | +75.0 |
| T1 / CORE5 / Total / delayed / next_including_close / remaining_edge / edge>=0.03 | 68 | +14.0% | +1.29 / +1.26 | +12.8% | +5.85 | +3.33 | +6.2% | 159 | +42.8% | +30.0 |
| T1 / CORE5 / Total / delayed / next_including_close / unconditional / edge>=0.03 | 158 | +11.8% | +1.63 / +1.68 | +11.1% | +3.18 | +0.74 | +1.3% | 159 | +99.4% | +60.0 |
| T1 / CORE5 / Total / delayed / next / remaining_edge / edge>=0.04 | 11 | +39.1% | +1.45 / +1.45 | +33.5% | +5.88 | +3.43 | +6.5% | 47 | +23.4% | +30.0 |
| T1 / CORE5 / Total / delayed / next / unconditional / edge>=0.04 | 46 | +1.3% | +0.09 / +0.10 | -1.0% | +2.58 | +0.17 | +0.2% | 47 | +97.9% | +60.0 |
| T1 / CORE5 / Total / delayed / 15m / remaining_edge / edge>=0.04 | 11 | +56.5% | +2.42 / +2.42 | +52.6% | +7.18 | +4.73 | +9.0% | 47 | +23.4% | +30.0 |
| T1 / CORE5 / Total / delayed / 15m / unconditional / edge>=0.04 | 46 | +1.3% | +0.09 / +0.10 | -1.0% | +2.63 | +0.22 | +0.3% | 47 | +97.9% | +60.0 |
| T1 / CORE5 / Total / delayed / 30m / remaining_edge / edge>=0.04 | 11 | +56.5% | +2.42 / +2.42 | +52.6% | +7.18 | +4.73 | +9.0% | 47 | +23.4% | +30.0 |
| T1 / CORE5 / Total / delayed / 30m / unconditional / edge>=0.04 | 46 | +1.3% | +0.09 / +0.10 | -1.0% | +2.62 | +0.20 | +0.2% | 47 | +97.9% | +60.0 |
| T1 / CORE5 / Total / delayed / 60m / remaining_edge / edge>=0.04 | 9 | +49.1% | +1.74 / +1.74 | +43.4% | +7.23 | +4.80 | +9.1% | 47 | +19.1% | +60.0 |
| T1 / CORE5 / Total / delayed / 60m / unconditional / edge>=0.04 | 46 | +0.9% | +0.06 / +0.07 | -1.4% | +2.35 | -0.08 | -0.3% | 47 | +97.9% | +105.0 |
| T1 / CORE5 / Total / delayed / next_including_close / remaining_edge / edge>=0.04 | 11 | +39.1% | +1.45 / +1.45 | +33.5% | +5.88 | +3.43 | +6.5% | 47 | +23.4% | +30.0 |
| T1 / CORE5 / Total / delayed / next_including_close / unconditional / edge>=0.04 | 46 | +1.3% | +0.09 / +0.10 | -1.0% | +2.58 | +0.17 | +0.2% | 47 | +97.9% | +60.0 |
| T1 / CORE5 / Total / baseline_delayed / next / unconditional / edge>=0.03 | 194 | +15.6% | +2.43 / +2.50 | +15.1% | +3.47 | +1.01 | +1.7% | 195 | +99.5% | +60.0 |
| T1 / CORE5 / Total / baseline_delayed / next_including_close / unconditional / edge>=0.03 | 194 | +15.6% | +2.43 / +2.50 | +15.1% | +3.47 | +1.01 | +1.7% | 195 | +99.5% | +60.0 |

### Total: line-lag decomposition

| Test | Bets | ROI | t game / date | ROI excl. top | CLV (pp) | Close fair - price (pp) | EV at close |
|---|---|---|---|---|---|---|---|
| T1 / CORE5 / Total / baseline_line_lag / same_point / edge>=0.02 | 1 | -100.0% | — / — | — | +6.75 | +4.57 | +9.1% |
| T1 / CORE5 / Total / baseline_line_lag / half_point / edge>=0.02 | 336 | +9.0% | +1.89 / +1.92 | +8.8% | +5.03 | +2.47 | +4.5% |
| T1 / CORE5 / Total / baseline_line_lag / full_point_or_more / edge>=0.02 | 202 | +13.9% | +2.13 / +2.08 | +13.4% | +4.18 | +1.76 | +3.3% |
| T1 / CORE5 / Total / baseline_line_lag / same_point / edge>=0.03 | 0 | — | — / — | — | — | — | — |
| T1 / CORE5 / Total / baseline_line_lag / half_point / edge>=0.03 | 94 | +7.7% | +0.85 / +0.93 | +6.8% | +6.20 | +3.68 | +6.8% |
| T1 / CORE5 / Total / baseline_line_lag / full_point_or_more / edge>=0.03 | 101 | +27.4% | +3.15 / +3.31 | +26.8% | +4.39 | +1.93 | +3.6% |
| T1 / CORE5 / Total / strict_line_lag / same_point / edge>=0.02 | 1 | -100.0% | — / — | — | +6.75 | +4.57 | +9.1% |
| T1 / CORE5 / Total / strict_line_lag / half_point / edge>=0.02 | 325 | +8.8% | +1.81 / +1.81 | +8.5% | +4.96 | +2.41 | +4.4% |
| T1 / CORE5 / Total / strict_line_lag / full_point_or_more / edge>=0.02 | 171 | +10.6% | +1.47 / +1.46 | +10.1% | +3.81 | +1.42 | +2.7% |
| T1 / CORE5 / Total / strict_line_lag / same_point / edge>=0.03 | 0 | — | — / — | — | — | — | — |
| T1 / CORE5 / Total / strict_line_lag / half_point / edge>=0.03 | 88 | +4.1% | +0.43 / +0.48 | +3.1% | +6.06 | +3.54 | +6.5% |
| T1 / CORE5 / Total / strict_line_lag / full_point_or_more / edge>=0.03 | 71 | +26.5% | +2.45 / +2.60 | +25.5% | +3.58 | +1.18 | +2.3% |

### Total: soft books and leave-one-book-out

| Test | Bets | ROI | t game / date | ROI excl. top | CLV (pp) | Close fair - price (pp) | EV at close |
|---|---|---|---|---|---|---|---|
| T1 / CORE5 / Total / baseline_soft_book / draftkings / edge>=0.03 | 66 | +29.0% | +2.74 / +3.02 | +28.0% | +5.06 | +2.71 | +5.0% |
| T1 / CORE5 / Total / baseline_soft_book / fanduel / edge>=0.03 | 69 | +5.0% | +0.44 / +0.47 | +3.6% | +4.19 | +1.70 | +3.2% |
| T1 / CORE5 / Total / baseline_soft_book / betmgm / edge>=0.03 | 11 | +3.5% | +0.12 / +0.12 | -5.7% | +3.12 | +0.74 | +1.3% |
| T1 / CORE5 / Total / baseline_soft_book / williamhill_us / edge>=0.03 | 18 | +22.9% | +1.17 / +1.04 | +18.9% | +5.65 | +3.30 | +6.0% |
| T1 / CORE5 / Total / baseline_soft_book / caesars / edge>=0.03 | 0 | — | — / — | — | — | — | — |
| T1 / CORE5 / Total / baseline_soft_book / fanatics / edge>=0.03 | 28 | +17.3% | +1.02 / +1.26 | +14.5% | +5.08 | +2.64 | +4.9% |
| T1 / CORE5 / Total / baseline_soft_book / betrivers / edge>=0.03 | 62 | +10.0% | +0.88 / +0.95 | +8.6% | +6.11 | +3.41 | +6.3% |
| T1 / CORE5 / Total / baseline_soft_book / espnbet / edge>=0.03 | 0 | — | — / — | — | — | — | — |
| T1 / CORE5 / Total / baseline_soft_book / bovada / edge>=0.03 | 7 | +57.6% | +2.18 / +2.18 | +52.0% | +10.49 | +8.15 | +15.5% |
| T1 / CORE5 / Total / baseline_leave_one_soft_out / without_draftkings / edge>=0.03 | 159 | +12.0% | +1.68 / +1.74 | +11.4% | +5.32 | +2.78 | +5.2% |
| T1 / CORE5 / Total / baseline_leave_one_soft_out / without_fanduel / edge>=0.03 | 143 | +23.9% | +3.34 / +3.51 | +23.4% | +5.61 | +3.12 | +5.8% |
| T1 / CORE5 / Total / baseline_leave_one_soft_out / without_betmgm / edge>=0.03 | 191 | +18.4% | +2.89 / +2.98 | +18.0% | +5.31 | +2.81 | +5.2% |
| T1 / CORE5 / Total / baseline_leave_one_soft_out / without_williamhill_us / edge>=0.03 | 187 | +16.1% | +2.47 / +2.60 | +15.7% | +5.19 | +2.69 | +5.0% |
| T1 / CORE5 / Total / baseline_leave_one_soft_out / without_caesars / edge>=0.03 | 195 | +17.9% | +2.84 / +2.94 | +17.5% | +5.24 | +2.75 | +5.1% |
| T1 / CORE5 / Total / baseline_leave_one_soft_out / without_fanatics / edge>=0.03 | 187 | +19.2% | +2.99 / +3.11 | +18.8% | +5.22 | +2.73 | +5.1% |
| T1 / CORE5 / Total / baseline_leave_one_soft_out / without_betrivers / edge>=0.03 | 149 | +19.1% | +2.65 / +2.80 | +18.6% | +4.80 | +2.38 | +4.4% |
| T1 / CORE5 / Total / baseline_leave_one_soft_out / without_espnbet / edge>=0.03 | 195 | +17.9% | +2.84 / +2.94 | +17.5% | +5.24 | +2.75 | +5.1% |
| T1 / CORE5 / Total / baseline_including_bovada / edge>=0.03 | 201 | +19.0% | +3.07 / +3.16 | +18.7% | +5.43 | +2.95 | +5.5% |
| T1 / CORE5 / Total / strict_soft_book / draftkings / edge>=0.03 | 57 | +24.4% | +2.07 / +2.32 | +23.1% | +4.59 | +2.23 | +4.1% |
| T1 / CORE5 / Total / strict_soft_book / fanduel / edge>=0.03 | 52 | +1.5% | +0.11 / +0.12 | -0.4% | +3.85 | +1.40 | +2.6% |
| T1 / CORE5 / Total / strict_soft_book / betmgm / edge>=0.03 | 10 | -4.9% | -0.15 / -0.15 | -16.0% | +2.44 | +0.07 | +0.1% |
| T1 / CORE5 / Total / strict_soft_book / williamhill_us / edge>=0.03 | 16 | +17.3% | +0.80 / +0.72 | +12.4% | +5.47 | +3.15 | +5.8% |
| T1 / CORE5 / Total / strict_soft_book / caesars / edge>=0.03 | 0 | — | — / — | — | — | — | — |
| T1 / CORE5 / Total / strict_soft_book / fanatics / edge>=0.03 | 23 | +5.2% | +0.26 / +0.31 | +1.3% | +5.47 | +3.12 | +5.8% |
| T1 / CORE5 / Total / strict_soft_book / betrivers / edge>=0.03 | 53 | +5.4% | +0.43 / +0.45 | +3.7% | +6.02 | +3.35 | +6.3% |
| T1 / CORE5 / Total / strict_soft_book / espnbet / edge>=0.03 | 0 | — | — / — | — | — | — | — |
| T1 / CORE5 / Total / strict_soft_book / bovada / edge>=0.03 | 6 | +54.8% | +1.77 / +1.77 | +47.6% | +11.51 | +9.15 | +17.4% |
| T1 / CORE5 / Total / strict_leave_one_soft_out / without_draftkings / edge>=0.03 | 128 | +6.9% | +0.85 / +0.87 | +6.2% | +5.23 | +2.73 | +5.1% |
| T1 / CORE5 / Total / strict_leave_one_soft_out / without_fanduel / edge>=0.03 | 120 | +18.3% | +2.26 / +2.38 | +17.6% | +5.40 | +2.93 | +5.4% |
| T1 / CORE5 / Total / strict_leave_one_soft_out / without_betmgm / edge>=0.03 | 155 | +14.6% | +2.02 / +2.08 | +14.1% | +5.02 | +2.55 | +4.7% |
| T1 / CORE5 / Total / strict_leave_one_soft_out / without_williamhill_us / edge>=0.03 | 152 | +12.0% | +1.62 / +1.69 | +11.5% | +4.87 | +2.40 | +4.5% |
| T1 / CORE5 / Total / strict_leave_one_soft_out / without_caesars / edge>=0.03 | 159 | +14.1% | +1.97 / +2.05 | +13.6% | +4.94 | +2.47 | +4.6% |
| T1 / CORE5 / Total / strict_leave_one_soft_out / without_fanatics / edge>=0.03 | 154 | +16.6% | +2.30 / +2.39 | +16.1% | +4.90 | +2.43 | +4.5% |
| T1 / CORE5 / Total / strict_leave_one_soft_out / without_betrivers / edge>=0.03 | 120 | +15.5% | +1.87 / +2.00 | +14.8% | +4.42 | +2.03 | +3.7% |
| T1 / CORE5 / Total / strict_leave_one_soft_out / without_espnbet / edge>=0.03 | 159 | +14.1% | +1.97 / +2.05 | +13.6% | +4.94 | +2.47 | +4.6% |
| T1 / CORE5 / Total / strict_including_bovada / edge>=0.03 | 165 | +15.6% | +2.23 / +2.28 | +15.1% | +5.18 | +2.72 | +5.1% |

### Total: sharp anchors

| Test | Bets | ROI | t game / date | ROI excl. top | CLV (pp) | Close fair - price (pp) | EV at close |
|---|---|---|---|---|---|---|---|
| T1 / CORE5 / Total / anchor_default / edge>=0.03 | 159 | +14.1% | +1.97 / +2.05 | +13.6% | +4.94 | +2.47 | +4.6% |
| T1 / CORE5 / Total / anchor_pinnacle / edge>=0.03 | 43 | +5.1% | +0.38 / +0.36 | +3.1% | +5.79 | +3.25 | +6.0% |
| T1 / CORE5 / Total / anchor_circa / edge>=0.03 | 1 | -100.0% | — / — | — | -1.43 | -4.10 | -7.9% |
| T1 / CORE5 / Total / anchor_bookmaker / edge>=0.03 | 0 | — | — / — | — | — | — | — |
| T1 / CORE5 / Total / anchor_lowvig / edge>=0.03 | 161 | +23.0% | +3.34 / +3.60 | +22.6% | +4.90 | +2.44 | +4.5% |
| T1 / CORE5 / Total / anchor_betonline / edge>=0.03 | 160 | +22.6% | +3.26 / +3.52 | +22.1% | +4.70 | +2.24 | +4.2% |
| T1 / CORE5 / Total / anchor_sharp_median / edge>=0.03 | 162 | +22.3% | +3.23 / +3.48 | +21.8% | +4.68 | +2.22 | +4.1% |

### Total: sports

| Test | Bets | ROI | t game / date | ROI excl. top | CLV (pp) | Close fair - price (pp) | EV at close |
|---|---|---|---|---|---|---|---|
| T1 / NBA / Total / baseline / edge>=0.03 | 53 | +26.2% | +2.09 / +2.25 | +24.9% | +4.20 | +1.80 | +3.4% |
| T1 / NBA / Total / strict_fresh_10m / edge>=0.03 | 53 | +26.2% | +2.09 / +2.25 | +24.9% | +4.20 | +1.80 | +3.4% |
| T1 / NBA / Total / strict_fresh_10m_clean / edge>=0.03 | 49 | +28.6% | +2.21 / +2.39 | +27.3% | +3.58 | +1.18 | +2.2% |
| T1 / NFL / Total / baseline / edge>=0.03 | 26 | +17.8% | +0.95 / +1.05 | +14.7% | +4.42 | +2.04 | +3.9% |
| T1 / NFL / Total / strict_fresh_10m / edge>=0.03 | 26 | +17.8% | +0.95 / +1.05 | +14.7% | +4.42 | +2.04 | +3.9% |
| T1 / NFL / Total / strict_fresh_10m_clean / edge>=0.03 | 22 | +21.8% | +1.09 / +1.11 | +18.3% | +3.57 | +1.18 | +2.3% |
| T1 / NHL / Total / baseline / edge>=0.03 | 116 | +14.2% | +1.78 / +1.92 | +13.5% | +5.92 | +3.37 | +6.1% |
| T1 / NHL / Total / strict_fresh_10m / edge>=0.03 | 115 | +13.8% | +1.72 / +1.86 | +13.1% | +5.92 | +3.37 | +6.1% |
| T1 / NHL / Total / strict_fresh_10m_clean / edge>=0.03 | 88 | +4.1% | +0.43 / +0.48 | +3.1% | +6.06 | +3.54 | +6.5% |
| T1 / NCAAF / Total / baseline / edge>=0.03 | 0 | — | — / — | — | — | — | — |
| T1 / NCAAF / Total / strict_fresh_10m / edge>=0.03 | 0 | — | — / — | — | — | — | — |
| T1 / NCAAF / Total / strict_fresh_10m_clean / edge>=0.03 | 0 | — | — / — | — | — | — | — |
| T1 / NCAAB / Total / baseline / edge>=0.03 | 71 | -0.8% | -0.07 / -0.07 | -2.2% | +6.73 | +4.34 | +8.3% |
| T1 / NCAAB / Total / strict_fresh_10m / edge>=0.03 | 71 | -0.8% | -0.07 / -0.07 | -2.2% | +6.73 | +4.34 | +8.3% |
| T1 / NCAAB / Total / strict_fresh_10m_clean / edge>=0.03 | 66 | +1.0% | +0.08 / +0.09 | -0.5% | +6.00 | +3.61 | +6.9% |

### Total: seasons

| Test | Bets | ROI | t game / date | ROI excl. top | CLV (pp) | Close fair - price (pp) | EV at close |
|---|---|---|---|---|---|---|---|
| T1 / CORE5 / Total / baseline_season / 2020 / edge>=0.03 | 2 | -4.5% | — / — | -100.0% | -5.24 | -7.63 | -14.3% |
| T1 / CORE5 / Total / baseline_season / 2021 / edge>=0.03 | 7 | +35.8% | +1.02 / +1.34 | +26.6% | +2.61 | +0.23 | +0.4% |
| T1 / CORE5 / Total / baseline_season / 2022 / edge>=0.03 | 7 | -18.2% | -0.47 / -0.51 | -36.4% | +7.51 | +5.12 | +9.8% |
| T1 / CORE5 / Total / baseline_season / 2023 / edge>=0.03 | 4 | -4.5% | -0.08 / -0.08 | -36.4% | +5.56 | +3.17 | +6.0% |
| T1 / CORE5 / Total / baseline_season / 2024 / edge>=0.03 | 64 | +20.1% | +1.82 / +1.85 | +18.9% | +4.70 | +2.28 | +4.2% |
| T1 / CORE5 / Total / baseline_season / 2025 / edge>=0.03 | 57 | +22.7% | +2.00 / +1.88 | +21.5% | +4.69 | +2.15 | +4.0% |
| T1 / CORE5 / Total / baseline_season / 2026 / edge>=0.03 | 54 | +15.1% | +1.25 / +1.42 | +13.6% | +7.00 | +4.43 | +8.2% |
| T1 / CORE5 / Total / strict_season / 2020 / edge>=0.03 | 2 | -4.5% | — / — | -100.0% | -5.24 | -7.63 | -14.3% |
| T1 / CORE5 / Total / strict_season / 2021 / edge>=0.03 | 7 | +35.8% | +1.02 / +1.34 | +26.6% | +2.61 | +0.23 | +0.4% |
| T1 / CORE5 / Total / strict_season / 2022 / edge>=0.03 | 3 | -36.4% | -0.57 / -0.43 | -100.0% | +5.39 | +3.01 | +5.7% |
| T1 / CORE5 / Total / strict_season / 2023 / edge>=0.03 | 4 | -4.5% | -0.08 / -0.08 | -36.4% | +5.56 | +3.17 | +6.0% |
| T1 / CORE5 / Total / strict_season / 2024 / edge>=0.03 | 62 | +17.1% | +1.52 / +1.56 | +15.9% | +4.30 | +1.89 | +3.4% |
| T1 / CORE5 / Total / strict_season / 2025 / edge>=0.03 | 44 | +19.3% | +1.44 / +1.36 | +17.6% | +5.07 | +2.58 | +4.8% |
| T1 / CORE5 / Total / strict_season / 2026 / edge>=0.03 | 37 | +5.9% | +0.38 / +0.45 | +3.4% | +6.80 | +4.25 | +8.0% |

### Spread: pooled freshness

| Test | Bets | ROI | t game / date | ROI excl. top | CLV (pp) | Close fair - price (pp) | EV at close |
|---|---|---|---|---|---|---|---|
| T1 / CORE5 / Spread / baseline / edge>=0.02 | 222 | +0.3% | +0.05 / +0.05 | -0.2% | +4.88 | +2.10 | +3.4% |
| T1 / CORE5 / Spread / baseline / edge>=0.03 | 168 | -0.3% | -0.05 / -0.05 | -1.0% | +5.60 | +2.71 | +4.3% |
| T1 / CORE5 / Spread / baseline / edge>=0.04 | 116 | -5.7% | -0.81 / -0.82 | -6.6% | +6.29 | +3.28 | +5.1% |
| T1 / CORE5 / Spread / strict_fresh_2m / edge>=0.02 | 203 | +2.4% | +0.41 / +0.42 | +1.9% | +4.71 | +1.90 | +3.0% |
| T1 / CORE5 / Spread / strict_fresh_2m_clean / edge>=0.02 | 106 | +12.4% | +1.36 / +1.41 | +11.5% | +3.49 | +1.09 | +2.1% |
| T1 / CORE5 / Spread / strict_fresh_5m / edge>=0.02 | 216 | -0.5% | -0.09 / -0.09 | -1.0% | +4.77 | +1.98 | +3.2% |
| T1 / CORE5 / Spread / strict_fresh_5m_clean / edge>=0.02 | 118 | +5.8% | +0.67 / +0.67 | +5.0% | +3.75 | +1.36 | +2.6% |
| T1 / CORE5 / Spread / strict_fresh_10m / edge>=0.02 | 221 | -0.1% | -0.02 / -0.02 | -0.6% | +4.78 | +2.00 | +3.2% |
| T1 / CORE5 / Spread / strict_fresh_10m_clean / edge>=0.02 | 123 | +6.2% | +0.73 / +0.74 | +5.4% | +3.82 | +1.43 | +2.7% |
| T1 / CORE5 / Spread / strict_fresh_30m / edge>=0.02 | 222 | +0.3% | +0.05 / +0.05 | -0.2% | +4.88 | +2.10 | +3.4% |
| T1 / CORE5 / Spread / strict_fresh_30m_clean / edge>=0.02 | 123 | +6.2% | +0.73 / +0.74 | +5.4% | +3.82 | +1.43 | +2.7% |
| T1 / CORE5 / Spread / strict_fresh_2m / edge>=0.03 | 156 | +1.5% | +0.24 / +0.24 | +0.8% | +5.63 | +2.70 | +4.3% |
| T1 / CORE5 / Spread / strict_fresh_2m_clean / edge>=0.03 | 60 | +20.6% | +1.72 / +1.75 | +19.1% | +4.70 | +2.30 | +4.4% |
| T1 / CORE5 / Spread / strict_fresh_5m / edge>=0.03 | 165 | -2.0% | -0.32 / -0.32 | -2.7% | +5.49 | +2.58 | +4.1% |
| T1 / CORE5 / Spread / strict_fresh_5m_clean / edge>=0.03 | 68 | +9.2% | +0.80 / +0.79 | +7.8% | +4.56 | +2.17 | +4.1% |
| T1 / CORE5 / Spread / strict_fresh_10m / edge>=0.03 | 167 | -0.9% | -0.14 / -0.14 | -1.5% | +5.47 | +2.58 | +4.1% |
| T1 / CORE5 / Spread / strict_fresh_10m_clean / edge>=0.03 | 70 | +11.7% | +1.03 / +1.02 | +10.3% | +4.56 | +2.17 | +4.1% |
| T1 / CORE5 / Spread / strict_fresh_30m / edge>=0.03 | 168 | -0.3% | -0.05 / -0.05 | -1.0% | +5.60 | +2.71 | +4.3% |
| T1 / CORE5 / Spread / strict_fresh_30m_clean / edge>=0.03 | 70 | +11.7% | +1.03 / +1.02 | +10.3% | +4.56 | +2.17 | +4.1% |
| T1 / CORE5 / Spread / strict_fresh_2m / edge>=0.04 | 108 | -7.1% | -0.99 / -1.03 | -8.1% | +6.32 | +3.29 | +5.0% |
| T1 / CORE5 / Spread / strict_fresh_2m_clean / edge>=0.04 | 26 | +9.4% | +0.50 / +0.55 | +6.1% | +5.19 | +2.81 | +5.3% |
| T1 / CORE5 / Spread / strict_fresh_5m / edge>=0.04 | 113 | -8.3% | -1.17 / -1.19 | -9.2% | +6.14 | +3.12 | +4.7% |
| T1 / CORE5 / Spread / strict_fresh_5m_clean / edge>=0.04 | 30 | +1.3% | +0.07 / +0.08 | -1.9% | +4.87 | +2.49 | +4.7% |
| T1 / CORE5 / Spread / strict_fresh_10m / edge>=0.04 | 115 | -6.5% | -0.92 / -0.94 | -7.5% | +6.10 | +3.10 | +4.7% |
| T1 / CORE5 / Spread / strict_fresh_10m_clean / edge>=0.04 | 32 | +7.1% | +0.42 / +0.43 | +4.1% | +4.84 | +2.47 | +4.7% |
| T1 / CORE5 / Spread / strict_fresh_30m / edge>=0.04 | 116 | -5.7% | -0.81 / -0.82 | -6.6% | +6.29 | +3.28 | +5.1% |
| T1 / CORE5 / Spread / strict_fresh_30m_clean / edge>=0.04 | 32 | +7.1% | +0.42 / +0.43 | +4.1% | +4.84 | +2.47 | +4.7% |
| T1 / CORE5 / Spread / stale_or_missing / edge>=0.02 | 1 | +88.5% | — / — | — | +26.29 | +23.35 | +44.0% |
| T1 / CORE5 / Spread / stale_or_missing / edge>=0.03 | 1 | +88.5% | — / — | — | +26.29 | +23.35 | +44.0% |
| T1 / CORE5 / Spread / stale_or_missing / edge>=0.04 | 1 | +88.5% | — / — | — | +26.29 | +23.35 | +44.0% |
| T1 / CORE5 / Spread / anomalous / edge>=0.02 | 100 | -8.0% | -1.20 / -1.24 | -9.0% | +6.27 | +2.97 | +4.3% |
| T1 / CORE5 / Spread / anomalous / edge>=0.03 | 98 | -8.9% | -1.31 / -1.36 | -9.9% | +6.41 | +3.12 | +4.5% |
| T1 / CORE5 / Spread / anomalous / edge>=0.04 | 84 | -10.6% | -1.44 / -1.50 | -11.8% | +6.88 | +3.62 | +5.2% |

### Spread: delayed execution

| Test | Bets | ROI | t game / date | ROI excl. top | CLV (pp) | Close fair - price (pp) | EV at close | Signals | Fill rate | Median delay (min) |
|---|---|---|---|---|---|---|---|---|---|---|
| T1 / CORE5 / Spread / delayed / next / remaining_edge / edge>=0.02 | 49 | +24.8% | +1.89 / +1.83 | +23.1% | +3.47 | +1.08 | +2.1% | 123 | +39.8% | +30.0 |
| T1 / CORE5 / Spread / delayed / next / unconditional / edge>=0.02 | 121 | +4.1% | +0.48 / +0.48 | +3.3% | +1.99 | -0.40 | -0.8% | 123 | +98.4% | +60.0 |
| T1 / CORE5 / Spread / delayed / 15m / remaining_edge / edge>=0.02 | 46 | +20.6% | +1.49 / +1.44 | +18.7% | +3.50 | +1.10 | +2.1% | 123 | +37.4% | +60.0 |
| T1 / CORE5 / Spread / delayed / 15m / unconditional / edge>=0.02 | 121 | +4.3% | +0.49 / +0.50 | +3.4% | +1.92 | -0.47 | -0.9% | 123 | +98.4% | +60.0 |
| T1 / CORE5 / Spread / delayed / 30m / remaining_edge / edge>=0.02 | 44 | +21.7% | +1.54 / +1.48 | +19.7% | +3.68 | +1.28 | +2.4% | 123 | +35.8% | +60.0 |
| T1 / CORE5 / Spread / delayed / 30m / unconditional / edge>=0.02 | 120 | +5.1% | +0.59 / +0.59 | +4.2% | +1.87 | -0.52 | -1.0% | 123 | +97.6% | +75.0 |
| T1 / CORE5 / Spread / delayed / 60m / remaining_edge / edge>=0.02 | 39 | +17.7% | +1.17 / +1.14 | +15.4% | +3.68 | +1.28 | +2.4% | 123 | +31.7% | +60.0 |
| T1 / CORE5 / Spread / delayed / 60m / unconditional / edge>=0.02 | 119 | +2.7% | +0.32 / +0.32 | +1.9% | +1.65 | -0.74 | -1.4% | 123 | +96.7% | +90.0 |
| T1 / CORE5 / Spread / delayed / next_including_close / remaining_edge / edge>=0.02 | 49 | +24.8% | +1.89 / +1.83 | +23.1% | +3.47 | +1.08 | +2.1% | 123 | +39.8% | +30.0 |
| T1 / CORE5 / Spread / delayed / next_including_close / unconditional / edge>=0.02 | 121 | +4.1% | +0.48 / +0.48 | +3.3% | +1.99 | -0.40 | -0.8% | 123 | +98.4% | +60.0 |
| T1 / CORE5 / Spread / delayed / next / remaining_edge / edge>=0.03 | 24 | +26.7% | +1.43 / +1.39 | +23.7% | +5.37 | +2.94 | +5.6% | 70 | +34.3% | +30.0 |
| T1 / CORE5 / Spread / delayed / next / unconditional / edge>=0.03 | 68 | +12.1% | +1.06 / +1.04 | +10.8% | +2.52 | +0.14 | +0.3% | 70 | +97.1% | +60.0 |
| T1 / CORE5 / Spread / delayed / 15m / remaining_edge / edge>=0.03 | 22 | +29.7% | +1.53 / +1.50 | +26.5% | +5.58 | +3.15 | +6.0% | 70 | +31.4% | +47.5 |
| T1 / CORE5 / Spread / delayed / 15m / unconditional / edge>=0.03 | 68 | +12.3% | +1.07 / +1.05 | +11.0% | +2.45 | +0.06 | +0.1% | 70 | +97.1% | +60.0 |
| T1 / CORE5 / Spread / delayed / 30m / remaining_edge / edge>=0.03 | 21 | +26.6% | +1.33 / +1.29 | +23.2% | +6.04 | +3.60 | +6.9% | 70 | +30.0% | +60.0 |
| T1 / CORE5 / Spread / delayed / 30m / unconditional / edge>=0.03 | 68 | +12.2% | +1.07 / +1.04 | +10.9% | +2.45 | +0.06 | +0.1% | 70 | +97.1% | +89.9 |
| T1 / CORE5 / Spread / delayed / 60m / remaining_edge / edge>=0.03 | 20 | +32.9% | +1.65 / +1.61 | +29.7% | +5.66 | +3.22 | +6.1% | 70 | +28.6% | +60.0 |
| T1 / CORE5 / Spread / delayed / 60m / unconditional / edge>=0.03 | 67 | +9.7% | +0.84 / +0.83 | +8.3% | +2.23 | -0.16 | -0.3% | 70 | +95.7% | +120.0 |
| T1 / CORE5 / Spread / delayed / next_including_close / remaining_edge / edge>=0.03 | 24 | +26.7% | +1.43 / +1.39 | +23.7% | +5.37 | +2.94 | +5.6% | 70 | +34.3% | +30.0 |
| T1 / CORE5 / Spread / delayed / next_including_close / unconditional / edge>=0.03 | 68 | +12.1% | +1.06 / +1.04 | +10.8% | +2.52 | +0.14 | +0.3% | 70 | +97.1% | +60.0 |
| T1 / CORE5 / Spread / delayed / next / remaining_edge / edge>=0.04 | 7 | +35.3% | +1.01 / +1.01 | +26.0% | +6.67 | +4.27 | +8.1% | 32 | +21.9% | +30.0 |
| T1 / CORE5 / Spread / delayed / next / unconditional / edge>=0.04 | 31 | +4.5% | +0.26 / +0.26 | +1.5% | +1.91 | -0.46 | -0.9% | 32 | +96.9% | +60.0 |
| T1 / CORE5 / Spread / delayed / 15m / remaining_edge / edge>=0.04 | 7 | +35.3% | +1.01 / +1.01 | +26.0% | +6.67 | +4.27 | +8.1% | 32 | +21.9% | +30.0 |
| T1 / CORE5 / Spread / delayed / 15m / unconditional / edge>=0.04 | 31 | +4.5% | +0.26 / +0.26 | +1.5% | +1.91 | -0.46 | -0.9% | 32 | +96.9% | +60.0 |
| T1 / CORE5 / Spread / delayed / 30m / remaining_edge / edge>=0.04 | 6 | +25.5% | +0.64 / +0.64 | +12.4% | +8.47 | +6.06 | +11.4% | 32 | +18.8% | +50.0 |
| T1 / CORE5 / Spread / delayed / 30m / unconditional / edge>=0.04 | 31 | +4.3% | +0.25 / +0.25 | +1.3% | +1.91 | -0.46 | -0.9% | 32 | +96.9% | +60.0 |
| T1 / CORE5 / Spread / delayed / 60m / remaining_edge / edge>=0.04 | 6 | +25.5% | +0.64 / +0.64 | +12.4% | +8.47 | +6.06 | +11.4% | 32 | +18.8% | +60.0 |
| T1 / CORE5 / Spread / delayed / 60m / unconditional / edge>=0.04 | 31 | +4.2% | +0.24 / +0.24 | +1.1% | +1.94 | -0.44 | -0.9% | 32 | +96.9% | +80.0 |
| T1 / CORE5 / Spread / delayed / next_including_close / remaining_edge / edge>=0.04 | 7 | +35.3% | +1.01 / +1.01 | +26.0% | +6.67 | +4.27 | +8.1% | 32 | +21.9% | +30.0 |
| T1 / CORE5 / Spread / delayed / next_including_close / unconditional / edge>=0.04 | 31 | +4.5% | +0.26 / +0.26 | +1.5% | +1.91 | -0.46 | -0.9% | 32 | +96.9% | +60.0 |
| T1 / CORE5 / Spread / baseline_delayed / next / unconditional / edge>=0.03 | 165 | -2.5% | -0.40 / -0.40 | -3.2% | +4.38 | +1.50 | +2.0% | 168 | +98.2% | +30.0 |
| T1 / CORE5 / Spread / baseline_delayed / next_including_close / unconditional / edge>=0.03 | 165 | -2.5% | -0.40 / -0.40 | -3.2% | +4.38 | +1.50 | +2.0% | 168 | +98.2% | +30.0 |

### Spread: line-lag decomposition

| Test | Bets | ROI | t game / date | ROI excl. top | CLV (pp) | Close fair - price (pp) | EV at close |
|---|---|---|---|---|---|---|---|
| T1 / CORE5 / Spread / baseline_line_lag / same_point / edge>=0.02 | 1 | -100.0% | — / — | — | +3.96 | +1.93 | +4.1% |
| T1 / CORE5 / Spread / baseline_line_lag / half_point / edge>=0.02 | 0 | — | — / — | — | — | — | — |
| T1 / CORE5 / Spread / baseline_line_lag / full_point_or_more / edge>=0.02 | 214 | -0.2% | -0.03 / -0.03 | -0.7% | +4.92 | +2.12 | +3.4% |
| T1 / CORE5 / Spread / baseline_line_lag / unfavorable_half_point / edge>=0.02 | 7 | +28.6% | +0.80 / +0.80 | +15.9% | +3.78 | +1.62 | +3.2% |
| T1 / CORE5 / Spread / baseline_line_lag / same_point / edge>=0.03 | 0 | — | — / — | — | — | — | — |
| T1 / CORE5 / Spread / baseline_line_lag / half_point / edge>=0.03 | 0 | — | — / — | — | — | — | — |
| T1 / CORE5 / Spread / baseline_line_lag / full_point_or_more / edge>=0.03 | 166 | -1.6% | -0.25 / -0.25 | -2.2% | +5.59 | +2.68 | +4.3% |
| T1 / CORE5 / Spread / baseline_line_lag / unfavorable_half_point / edge>=0.03 | 2 | +102.5% | — / — | +100.0% | +6.70 | +4.60 | +9.2% |
| T1 / CORE5 / Spread / strict_line_lag / same_point / edge>=0.02 | 1 | -100.0% | — / — | — | +3.96 | +1.93 | +4.1% |
| T1 / CORE5 / Spread / strict_line_lag / half_point / edge>=0.02 | 0 | — | — / — | — | — | — | — |
| T1 / CORE5 / Spread / strict_line_lag / full_point_or_more / edge>=0.02 | 115 | +5.8% | +0.65 / +0.67 | +4.9% | +3.82 | +1.42 | +2.7% |
| T1 / CORE5 / Spread / strict_line_lag / unfavorable_half_point / edge>=0.02 | 7 | +28.6% | +0.80 / +0.80 | +15.9% | +3.78 | +1.62 | +3.2% |
| T1 / CORE5 / Spread / strict_line_lag / same_point / edge>=0.03 | 0 | — | — / — | — | — | — | — |
| T1 / CORE5 / Spread / strict_line_lag / half_point / edge>=0.03 | 0 | — | — / — | — | — | — | — |
| T1 / CORE5 / Spread / strict_line_lag / full_point_or_more / edge>=0.03 | 68 | +9.0% | +0.78 / +0.78 | +7.6% | +4.49 | +2.10 | +4.0% |
| T1 / CORE5 / Spread / strict_line_lag / unfavorable_half_point / edge>=0.03 | 2 | +102.5% | — / — | +100.0% | +6.70 | +4.60 | +9.2% |

### Spread: soft books and leave-one-book-out

| Test | Bets | ROI | t game / date | ROI excl. top | CLV (pp) | Close fair - price (pp) | EV at close |
|---|---|---|---|---|---|---|---|
| T1 / CORE5 / Spread / baseline_soft_book / draftkings / edge>=0.03 | 33 | -6.7% | -0.44 / -0.41 | -9.8% | +4.42 | +1.87 | +3.6% |
| T1 / CORE5 / Spread / baseline_soft_book / fanduel / edge>=0.03 | 58 | +7.9% | +0.71 / +0.72 | +6.4% | +4.51 | +1.79 | +3.1% |
| T1 / CORE5 / Spread / baseline_soft_book / betmgm / edge>=0.03 | 77 | -15.1% | -1.86 / -1.93 | -16.6% | +6.13 | +3.00 | +4.3% |
| T1 / CORE5 / Spread / baseline_soft_book / williamhill_us / edge>=0.03 | 29 | -5.9% | -0.38 / -0.39 | -9.9% | +3.72 | +1.02 | +1.9% |
| T1 / CORE5 / Spread / baseline_soft_book / caesars / edge>=0.03 | 0 | — | — / — | — | — | — | — |
| T1 / CORE5 / Spread / baseline_soft_book / fanatics / edge>=0.03 | 28 | +13.5% | +0.94 / +1.03 | +10.5% | +5.39 | +2.33 | +3.5% |
| T1 / CORE5 / Spread / baseline_soft_book / betrivers / edge>=0.03 | 47 | +0.0% | +0.00 / +0.00 | -2.0% | +6.12 | +2.83 | +4.3% |
| T1 / CORE5 / Spread / baseline_soft_book / espnbet / edge>=0.03 | 0 | — | — / — | — | — | — | — |
| T1 / CORE5 / Spread / baseline_soft_book / bovada / edge>=0.03 | 9 | -48.4% | -1.85 / -1.85 | -65.3% | +3.65 | +1.02 | +1.2% |
| T1 / CORE5 / Spread / baseline_leave_one_soft_out / without_draftkings / edge>=0.03 | 157 | +1.8% | +0.29 / +0.28 | +1.1% | +5.64 | +2.70 | +4.3% |
| T1 / CORE5 / Spread / baseline_leave_one_soft_out / without_fanduel / edge>=0.03 | 140 | -3.7% | -0.56 / -0.56 | -4.5% | +5.86 | +2.89 | +4.5% |
| T1 / CORE5 / Spread / baseline_leave_one_soft_out / without_betmgm / edge>=0.03 | 129 | +6.6% | +0.92 / +0.92 | +5.8% | +5.29 | +2.42 | +4.1% |
| T1 / CORE5 / Spread / baseline_leave_one_soft_out / without_williamhill_us / edge>=0.03 | 163 | -1.8% | -0.29 / -0.29 | -2.5% | +5.66 | +2.74 | +4.4% |
| T1 / CORE5 / Spread / baseline_leave_one_soft_out / without_caesars / edge>=0.03 | 168 | -0.3% | -0.05 / -0.05 | -1.0% | +5.60 | +2.71 | +4.3% |
| T1 / CORE5 / Spread / baseline_leave_one_soft_out / without_fanatics / edge>=0.03 | 158 | -4.2% | -0.66 / -0.64 | -4.9% | +5.44 | +2.57 | +4.1% |
| T1 / CORE5 / Spread / baseline_leave_one_soft_out / without_betrivers / edge>=0.03 | 154 | -0.4% | -0.06 / -0.06 | -1.1% | +5.41 | +2.54 | +4.1% |
| T1 / CORE5 / Spread / baseline_leave_one_soft_out / without_espnbet / edge>=0.03 | 168 | -0.3% | -0.05 / -0.05 | -1.0% | +5.60 | +2.71 | +4.3% |
| T1 / CORE5 / Spread / baseline_including_bovada / edge>=0.03 | 172 | -1.5% | -0.25 / -0.25 | -2.2% | +5.64 | +2.76 | +4.4% |
| T1 / CORE5 / Spread / strict_soft_book / draftkings / edge>=0.03 | 24 | -5.8% | -0.30 / -0.28 | -10.0% | +5.08 | +2.69 | +5.1% |
| T1 / CORE5 / Spread / strict_soft_book / fanduel / edge>=0.03 | 37 | +17.5% | +1.14 / +1.16 | +15.4% | +4.11 | +1.71 | +3.2% |
| T1 / CORE5 / Spread / strict_soft_book / betmgm / edge>=0.03 | 7 | -16.9% | -0.43 / -0.43 | -36.4% | +3.63 | +1.30 | +2.6% |
| T1 / CORE5 / Spread / strict_soft_book / williamhill_us / edge>=0.03 | 13 | +4.5% | +0.16 / +0.16 | -3.9% | +4.12 | +1.81 | +3.5% |
| T1 / CORE5 / Spread / strict_soft_book / caesars / edge>=0.03 | 0 | — | — / — | — | — | — | — |
| T1 / CORE5 / Spread / strict_soft_book / fanatics / edge>=0.03 | 12 | +10.8% | +0.38 / +0.42 | +3.1% | +3.70 | +1.33 | +2.5% |
| T1 / CORE5 / Spread / strict_soft_book / betrivers / edge>=0.03 | 14 | +8.2% | +0.32 / +0.30 | +1.7% | +3.51 | +0.92 | +1.8% |
| T1 / CORE5 / Spread / strict_soft_book / espnbet / edge>=0.03 | 0 | — | — / — | — | — | — | — |
| T1 / CORE5 / Spread / strict_soft_book / bovada / edge>=0.03 | 2 | -100.0% | — / — | -100.0% | -6.87 | -8.93 | -18.1% |
| T1 / CORE5 / Spread / strict_leave_one_soft_out / without_draftkings / edge>=0.03 | 59 | +19.6% | +1.62 / +1.62 | +18.1% | +4.47 | +2.08 | +4.0% |
| T1 / CORE5 / Spread / strict_leave_one_soft_out / without_fanduel / edge>=0.03 | 47 | +5.8% | +0.41 / +0.40 | +3.6% | +4.59 | +2.19 | +4.2% |
| T1 / CORE5 / Spread / strict_leave_one_soft_out / without_betmgm / edge>=0.03 | 68 | +12.0% | +1.04 / +1.05 | +10.6% | +4.41 | +2.02 | +3.8% |
| T1 / CORE5 / Spread / strict_leave_one_soft_out / without_williamhill_us / edge>=0.03 | 66 | +9.3% | +0.80 / +0.79 | +7.9% | +4.53 | +2.12 | +4.0% |
| T1 / CORE5 / Spread / strict_leave_one_soft_out / without_caesars / edge>=0.03 | 70 | +11.7% | +1.03 / +1.02 | +10.3% | +4.56 | +2.17 | +4.1% |
| T1 / CORE5 / Spread / strict_leave_one_soft_out / without_fanatics / edge>=0.03 | 66 | +7.0% | +0.60 / +0.58 | +5.5% | +4.31 | +1.92 | +3.7% |
| T1 / CORE5 / Spread / strict_leave_one_soft_out / without_betrivers / edge>=0.03 | 65 | +14.2% | +1.22 / +1.22 | +12.8% | +4.64 | +2.26 | +4.3% |
| T1 / CORE5 / Spread / strict_leave_one_soft_out / without_espnbet / edge>=0.03 | 70 | +11.7% | +1.03 / +1.02 | +10.3% | +4.56 | +2.17 | +4.1% |
| T1 / CORE5 / Spread / strict_including_bovada / edge>=0.03 | 71 | +10.1% | +0.90 / +0.89 | +8.7% | +4.42 | +2.04 | +3.9% |

### Spread: sharp anchors

| Test | Bets | ROI | t game / date | ROI excl. top | CLV (pp) | Close fair - price (pp) | EV at close |
|---|---|---|---|---|---|---|---|
| T1 / CORE5 / Spread / anchor_default / edge>=0.03 | 70 | +11.7% | +1.03 / +1.02 | +10.3% | +4.56 | +2.17 | +4.1% |
| T1 / CORE5 / Spread / anchor_pinnacle / edge>=0.03 | 9 | -32.6% | -0.97 / -0.97 | -49.8% | +3.93 | +1.66 | +3.3% |
| T1 / CORE5 / Spread / anchor_circa / edge>=0.03 | 0 | — | — / — | — | — | — | — |
| T1 / CORE5 / Spread / anchor_bookmaker / edge>=0.03 | 0 | — | — / — | — | — | — | — |
| T1 / CORE5 / Spread / anchor_lowvig / edge>=0.03 | 63 | +20.4% | +1.76 / +1.81 | +19.2% | +4.46 | +2.06 | +3.9% |
| T1 / CORE5 / Spread / anchor_betonline / edge>=0.03 | 70 | +13.7% | +1.23 / +1.25 | +12.6% | +4.76 | +2.36 | +4.5% |
| T1 / CORE5 / Spread / anchor_sharp_median / edge>=0.03 | 67 | +13.2% | +1.15 / +1.15 | +11.9% | +4.45 | +2.04 | +3.9% |

### Spread: sports

| Test | Bets | ROI | t game / date | ROI excl. top | CLV (pp) | Close fair - price (pp) | EV at close |
|---|---|---|---|---|---|---|---|
| T1 / NBA / Spread / baseline / edge>=0.03 | 42 | +22.3% | +1.56 / +1.66 | +20.3% | +5.09 | +2.69 | +5.1% |
| T1 / NBA / Spread / strict_fresh_10m / edge>=0.03 | 41 | +20.6% | +1.42 / +1.52 | +18.6% | +4.57 | +2.18 | +4.2% |
| T1 / NBA / Spread / strict_fresh_10m_clean / edge>=0.03 | 39 | +26.8% | +1.84 / +1.97 | +24.9% | +4.44 | +2.05 | +3.9% |
| T1 / NFL / Spread / baseline / edge>=0.03 | 31 | -7.4% | -0.42 / -0.40 | -11.2% | +4.70 | +2.31 | +4.4% |
| T1 / NFL / Spread / strict_fresh_10m / edge>=0.03 | 31 | -7.4% | -0.42 / -0.40 | -11.2% | +4.70 | +2.31 | +4.4% |
| T1 / NFL / Spread / strict_fresh_10m_clean / edge>=0.03 | 31 | -7.4% | -0.42 / -0.40 | -11.2% | +4.70 | +2.31 | +4.4% |
| T1 / NHL / Spread / baseline / edge>=0.03 | 95 | -8.0% | -1.18 / -1.23 | -8.9% | +6.17 | +2.85 | +4.0% |
| T1 / NHL / Spread / strict_fresh_10m / edge>=0.03 | 95 | -8.0% | -1.18 / -1.23 | -8.9% | +6.17 | +2.85 | +4.0% |
| T1 / NHL / Spread / strict_fresh_10m_clean / edge>=0.03 | 0 | — | — / — | — | — | — | — |
| T1 / NCAAF / Spread / baseline / edge>=0.03 | 0 | — | — / — | — | — | — | — |
| T1 / NCAAF / Spread / strict_fresh_10m / edge>=0.03 | 0 | — | — / — | — | — | — | — |
| T1 / NCAAF / Spread / strict_fresh_10m_clean / edge>=0.03 | 0 | — | — / — | — | — | — | — |
| T1 / NCAAB / Spread / baseline / edge>=0.03 | 80 | +13.6% | +1.30 / +1.44 | +12.5% | +5.06 | +2.62 | +4.9% |
| T1 / NCAAB / Spread / strict_fresh_10m / edge>=0.03 | 80 | +13.6% | +1.30 / +1.44 | +12.5% | +5.06 | +2.62 | +4.9% |
| T1 / NCAAB / Spread / strict_fresh_10m_clean / edge>=0.03 | 78 | +11.7% | +1.10 / +1.22 | +10.5% | +4.07 | +1.63 | +3.0% |

### Spread: seasons

| Test | Bets | ROI | t game / date | ROI excl. top | CLV (pp) | Close fair - price (pp) | EV at close |
|---|---|---|---|---|---|---|---|
| T1 / CORE5 / Spread / baseline_season / 2020 / edge>=0.03 | 3 | -35.2% | -0.54 / -0.54 | -100.0% | +4.18 | +1.82 | +3.5% |
| T1 / CORE5 / Spread / baseline_season / 2021 / edge>=0.03 | 5 | -100.0% | — / — | -100.0% | +3.16 | +0.75 | +1.5% |
| T1 / CORE5 / Spread / baseline_season / 2022 / edge>=0.03 | 5 | -59.0% | -1.44 / -1.44 | -100.0% | -4.68 | -6.99 | -13.5% |
| T1 / CORE5 / Spread / baseline_season / 2023 / edge>=0.03 | 7 | +35.8% | +1.02 / +1.02 | +26.6% | +5.67 | +3.26 | +6.2% |
| T1 / CORE5 / Spread / baseline_season / 2024 / edge>=0.03 | 35 | +13.4% | +1.13 / +1.10 | +11.1% | +6.94 | +3.81 | +6.0% |
| T1 / CORE5 / Spread / baseline_season / 2025 / edge>=0.03 | 80 | +1.3% | +0.14 / +0.14 | +0.0% | +5.70 | +2.79 | +4.6% |
| T1 / CORE5 / Spread / baseline_season / 2026 / edge>=0.03 | 33 | +0.7% | +0.05 / +0.05 | -2.5% | +6.13 | +3.18 | +4.9% |
| T1 / CORE5 / Spread / strict_season / 2020 / edge>=0.03 | 3 | -35.2% | -0.54 / -0.54 | -100.0% | +4.18 | +1.82 | +3.5% |
| T1 / CORE5 / Spread / strict_season / 2021 / edge>=0.03 | 5 | -100.0% | — / — | -100.0% | +3.16 | +0.75 | +1.5% |
| T1 / CORE5 / Spread / strict_season / 2022 / edge>=0.03 | 5 | -59.0% | -1.44 / -1.44 | -100.0% | -4.68 | -6.99 | -13.5% |
| T1 / CORE5 / Spread / strict_season / 2023 / edge>=0.03 | 7 | +35.8% | +1.02 / +1.02 | +26.6% | +5.67 | +3.26 | +6.2% |
| T1 / CORE5 / Spread / strict_season / 2024 / edge>=0.03 | 10 | +32.2% | +1.12 / +1.06 | +25.4% | +6.52 | +4.11 | +7.9% |
| T1 / CORE5 / Spread / strict_season / 2025 / edge>=0.03 | 33 | +26.8% | +1.69 / +1.80 | +24.6% | +5.25 | +2.87 | +5.5% |
| T1 / CORE5 / Spread / strict_season / 2026 / edge>=0.03 | 7 | +36.9% | +1.04 / +1.04 | +26.1% | +5.15 | +2.72 | +5.2% |

### ML: pooled freshness

| Test | Bets | ROI | t game / date | ROI excl. top | CLV (pp) | Close fair - price (pp) | EV at close |
|---|---|---|---|---|---|---|---|
| T1 / CORE5 / ML / baseline / edge>=0.02 | 9 | -3.9% | -0.08 / -0.08 | -34.4% | +0.82 | -0.57 | -3.9% |
| T1 / CORE5 / ML / baseline / edge>=0.03 | 2 | +70.0% | — / — | -100.0% | +4.81 | +3.39 | +9.4% |
| T1 / CORE5 / ML / baseline / edge>=0.04 | 2 | +70.0% | — / — | -100.0% | +4.81 | +3.39 | +9.4% |
| T1 / CORE5 / ML / strict_fresh_2m / edge>=0.02 | 7 | -54.3% | -1.19 / -1.19 | -100.0% | +0.25 | -1.08 | -6.2% |
| T1 / CORE5 / ML / strict_fresh_2m_clean / edge>=0.02 | 6 | -46.7% | -0.87 / -0.87 | -100.0% | -0.70 | -1.98 | -9.0% |
| T1 / CORE5 / ML / strict_fresh_5m / edge>=0.02 | 8 | -34.4% | -0.78 / -0.78 | -70.7% | +0.46 | -0.95 | -5.4% |
| T1 / CORE5 / ML / strict_fresh_5m_clean / edge>=0.02 | 7 | -25.0% | -0.50 / -0.50 | -65.8% | -0.31 | -1.70 | -7.7% |
| T1 / CORE5 / ML / strict_fresh_10m / edge>=0.02 | 9 | -3.9% | -0.08 / -0.08 | -34.4% | +0.82 | -0.57 | -3.9% |
| T1 / CORE5 / ML / strict_fresh_10m_clean / edge>=0.02 | 8 | +8.1% | +0.15 / +0.15 | -25.0% | +0.19 | -1.18 | -5.7% |
| T1 / CORE5 / ML / strict_fresh_30m / edge>=0.02 | 9 | -3.9% | -0.08 / -0.08 | -34.4% | +0.82 | -0.57 | -3.9% |
| T1 / CORE5 / ML / strict_fresh_30m_clean / edge>=0.02 | 8 | +8.1% | +0.15 / +0.15 | -25.0% | +0.19 | -1.18 | -5.7% |
| T1 / CORE5 / ML / strict_fresh_2m / edge>=0.03 | 1 | -100.0% | — / — | — | +5.92 | +4.32 | +10.5% |
| T1 / CORE5 / ML / strict_fresh_2m_clean / edge>=0.03 | 0 | — | — / — | — | — | — | — |
| T1 / CORE5 / ML / strict_fresh_5m / edge>=0.03 | 1 | -100.0% | — / — | — | +5.92 | +4.32 | +10.5% |
| T1 / CORE5 / ML / strict_fresh_5m_clean / edge>=0.03 | 0 | — | — / — | — | — | — | — |
| T1 / CORE5 / ML / strict_fresh_10m / edge>=0.03 | 2 | +70.0% | — / — | -100.0% | +4.81 | +3.39 | +9.4% |
| T1 / CORE5 / ML / strict_fresh_10m_clean / edge>=0.03 | 1 | +240.0% | — / — | — | +3.70 | +2.46 | +8.4% |
| T1 / CORE5 / ML / strict_fresh_30m / edge>=0.03 | 2 | +70.0% | — / — | -100.0% | +4.81 | +3.39 | +9.4% |
| T1 / CORE5 / ML / strict_fresh_30m_clean / edge>=0.03 | 1 | +240.0% | — / — | — | +3.70 | +2.46 | +8.4% |
| T1 / CORE5 / ML / strict_fresh_2m / edge>=0.04 | 1 | -100.0% | — / — | — | +5.92 | +4.32 | +10.5% |
| T1 / CORE5 / ML / strict_fresh_2m_clean / edge>=0.04 | 0 | — | — / — | — | — | — | — |
| T1 / CORE5 / ML / strict_fresh_5m / edge>=0.04 | 1 | -100.0% | — / — | — | +5.92 | +4.32 | +10.5% |
| T1 / CORE5 / ML / strict_fresh_5m_clean / edge>=0.04 | 0 | — | — / — | — | — | — | — |
| T1 / CORE5 / ML / strict_fresh_10m / edge>=0.04 | 2 | +70.0% | — / — | -100.0% | +4.81 | +3.39 | +9.4% |
| T1 / CORE5 / ML / strict_fresh_10m_clean / edge>=0.04 | 1 | +240.0% | — / — | — | +3.70 | +2.46 | +8.4% |
| T1 / CORE5 / ML / strict_fresh_30m / edge>=0.04 | 2 | +70.0% | — / — | -100.0% | +4.81 | +3.39 | +9.4% |
| T1 / CORE5 / ML / strict_fresh_30m_clean / edge>=0.04 | 1 | +240.0% | — / — | — | +3.70 | +2.46 | +8.4% |
| T1 / CORE5 / ML / stale_or_missing / edge>=0.02 | 0 | — | — / — | — | — | — | — |
| T1 / CORE5 / ML / stale_or_missing / edge>=0.03 | 0 | — | — / — | — | — | — | — |
| T1 / CORE5 / ML / stale_or_missing / edge>=0.04 | 0 | — | — / — | — | — | — | — |
| T1 / CORE5 / ML / anomalous / edge>=0.02 | 1 | -100.0% | — / — | — | +5.92 | +4.32 | +10.5% |
| T1 / CORE5 / ML / anomalous / edge>=0.03 | 1 | -100.0% | — / — | — | +5.92 | +4.32 | +10.5% |
| T1 / CORE5 / ML / anomalous / edge>=0.04 | 1 | -100.0% | — / — | — | +5.92 | +4.32 | +10.5% |

### ML: delayed execution

| Test | Bets | ROI | t game / date | ROI excl. top | CLV (pp) | Close fair - price (pp) | EV at close | Signals | Fill rate | Median delay (min) |
|---|---|---|---|---|---|---|---|---|---|---|
| T1 / CORE5 / ML / delayed / next / remaining_edge / edge>=0.02 | 2 | -100.0% | — / — | -100.0% | -2.11 | -3.04 | -14.2% | 8 | +25.0% | +32.5 |
| T1 / CORE5 / ML / delayed / next / unconditional / edge>=0.02 | 8 | +3.8% | +0.07 / +0.07 | -27.1% | -1.18 | -2.67 | -9.4% | 8 | +100.0% | +105.0 |
| T1 / CORE5 / ML / delayed / 15m / remaining_edge / edge>=0.02 | 2 | -100.0% | — / — | -100.0% | -2.11 | -3.04 | -14.2% | 8 | +25.0% | +60.0 |
| T1 / CORE5 / ML / delayed / 15m / unconditional / edge>=0.02 | 8 | +3.8% | +0.07 / +0.07 | -27.1% | -1.18 | -2.67 | -9.4% | 8 | +100.0% | +105.0 |
| T1 / CORE5 / ML / delayed / 30m / remaining_edge / edge>=0.02 | 2 | -100.0% | — / — | -100.0% | -2.11 | -3.04 | -14.2% | 8 | +25.0% | +60.0 |
| T1 / CORE5 / ML / delayed / 30m / unconditional / edge>=0.02 | 8 | +3.8% | +0.07 / +0.07 | -27.1% | -1.18 | -2.67 | -9.4% | 8 | +100.0% | +105.0 |
| T1 / CORE5 / ML / delayed / 60m / remaining_edge / edge>=0.02 | 2 | -100.0% | — / — | -100.0% | -2.11 | -3.04 | -14.2% | 8 | +25.0% | +60.0 |
| T1 / CORE5 / ML / delayed / 60m / unconditional / edge>=0.02 | 8 | +3.8% | +0.07 / +0.07 | -27.1% | -1.18 | -2.67 | -9.4% | 8 | +100.0% | +105.0 |
| T1 / CORE5 / ML / delayed / next_including_close / remaining_edge / edge>=0.02 | 2 | -100.0% | — / — | -100.0% | -2.11 | -3.04 | -14.2% | 8 | +25.0% | +32.5 |
| T1 / CORE5 / ML / delayed / next_including_close / unconditional / edge>=0.02 | 8 | +3.8% | +0.07 / +0.07 | -27.1% | -1.18 | -2.67 | -9.4% | 8 | +100.0% | +105.0 |
| T1 / CORE5 / ML / delayed / next / remaining_edge / edge>=0.03 | 0 | — | — / — | — | — | — | — | 1 | +0.0% | — |
| T1 / CORE5 / ML / delayed / next / unconditional / edge>=0.03 | 1 | +220.0% | — / — | — | +1.99 | +0.62 | +2.0% | 1 | +100.0% | +30.0 |
| T1 / CORE5 / ML / delayed / 15m / remaining_edge / edge>=0.03 | 0 | — | — / — | — | — | — | — | 1 | +0.0% | — |
| T1 / CORE5 / ML / delayed / 15m / unconditional / edge>=0.03 | 1 | +220.0% | — / — | — | +1.99 | +0.62 | +2.0% | 1 | +100.0% | +30.0 |
| T1 / CORE5 / ML / delayed / 30m / remaining_edge / edge>=0.03 | 0 | — | — / — | — | — | — | — | 1 | +0.0% | — |
| T1 / CORE5 / ML / delayed / 30m / unconditional / edge>=0.03 | 1 | +220.0% | — / — | — | +1.99 | +0.62 | +2.0% | 1 | +100.0% | +30.0 |
| T1 / CORE5 / ML / delayed / 60m / remaining_edge / edge>=0.03 | 0 | — | — / — | — | — | — | — | 1 | +0.0% | — |
| T1 / CORE5 / ML / delayed / 60m / unconditional / edge>=0.03 | 1 | +220.0% | — / — | — | +1.99 | +0.62 | +2.0% | 1 | +100.0% | +60.0 |
| T1 / CORE5 / ML / delayed / next_including_close / remaining_edge / edge>=0.03 | 0 | — | — / — | — | — | — | — | 1 | +0.0% | — |
| T1 / CORE5 / ML / delayed / next_including_close / unconditional / edge>=0.03 | 1 | +220.0% | — / — | — | +1.99 | +0.62 | +2.0% | 1 | +100.0% | +30.0 |
| T1 / CORE5 / ML / delayed / next / remaining_edge / edge>=0.04 | 0 | — | — / — | — | — | — | — | 1 | +0.0% | — |
| T1 / CORE5 / ML / delayed / next / unconditional / edge>=0.04 | 1 | +220.0% | — / — | — | +1.99 | +0.62 | +2.0% | 1 | +100.0% | +30.0 |
| T1 / CORE5 / ML / delayed / 15m / remaining_edge / edge>=0.04 | 0 | — | — / — | — | — | — | — | 1 | +0.0% | — |
| T1 / CORE5 / ML / delayed / 15m / unconditional / edge>=0.04 | 1 | +220.0% | — / — | — | +1.99 | +0.62 | +2.0% | 1 | +100.0% | +30.0 |
| T1 / CORE5 / ML / delayed / 30m / remaining_edge / edge>=0.04 | 0 | — | — / — | — | — | — | — | 1 | +0.0% | — |
| T1 / CORE5 / ML / delayed / 30m / unconditional / edge>=0.04 | 1 | +220.0% | — / — | — | +1.99 | +0.62 | +2.0% | 1 | +100.0% | +30.0 |
| T1 / CORE5 / ML / delayed / 60m / remaining_edge / edge>=0.04 | 0 | — | — / — | — | — | — | — | 1 | +0.0% | — |
| T1 / CORE5 / ML / delayed / 60m / unconditional / edge>=0.04 | 1 | +220.0% | — / — | — | +1.99 | +0.62 | +2.0% | 1 | +100.0% | +60.0 |
| T1 / CORE5 / ML / delayed / next_including_close / remaining_edge / edge>=0.04 | 0 | — | — / — | — | — | — | — | 1 | +0.0% | — |
| T1 / CORE5 / ML / delayed / next_including_close / unconditional / edge>=0.04 | 1 | +220.0% | — / — | — | +1.99 | +0.62 | +2.0% | 1 | +100.0% | +30.0 |
| T1 / CORE5 / ML / baseline_delayed / next / unconditional / edge>=0.03 | 2 | +60.0% | — / — | -100.0% | +1.73 | +0.20 | +0.7% | 2 | +100.0% | +55.0 |
| T1 / CORE5 / ML / baseline_delayed / next_including_close / unconditional / edge>=0.03 | 2 | +60.0% | — / — | -100.0% | +1.73 | +0.20 | +0.7% | 2 | +100.0% | +55.0 |

### ML: line-lag decomposition

| Test | Bets | ROI | t game / date | ROI excl. top | CLV (pp) | Close fair - price (pp) | EV at close |
|---|---|---|---|---|---|---|---|
| T1 / CORE5 / ML / baseline_line_lag / same_point / edge>=0.02 | 9 | -3.9% | -0.08 / -0.08 | -34.4% | +0.82 | -0.57 | -3.9% |
| T1 / CORE5 / ML / baseline_line_lag / half_point / edge>=0.02 | 0 | — | — / — | — | — | — | — |
| T1 / CORE5 / ML / baseline_line_lag / full_point_or_more / edge>=0.02 | 0 | — | — / — | — | — | — | — |
| T1 / CORE5 / ML / baseline_line_lag / same_point / edge>=0.03 | 2 | +70.0% | — / — | -100.0% | +4.81 | +3.39 | +9.4% |
| T1 / CORE5 / ML / baseline_line_lag / half_point / edge>=0.03 | 0 | — | — / — | — | — | — | — |
| T1 / CORE5 / ML / baseline_line_lag / full_point_or_more / edge>=0.03 | 0 | — | — / — | — | — | — | — |
| T1 / CORE5 / ML / strict_line_lag / same_point / edge>=0.02 | 8 | +8.1% | +0.15 / +0.15 | -25.0% | +0.19 | -1.18 | -5.7% |
| T1 / CORE5 / ML / strict_line_lag / half_point / edge>=0.02 | 0 | — | — / — | — | — | — | — |
| T1 / CORE5 / ML / strict_line_lag / full_point_or_more / edge>=0.02 | 0 | — | — / — | — | — | — | — |
| T1 / CORE5 / ML / strict_line_lag / same_point / edge>=0.03 | 1 | +240.0% | — / — | — | +3.70 | +2.46 | +8.4% |
| T1 / CORE5 / ML / strict_line_lag / half_point / edge>=0.03 | 0 | — | — / — | — | — | — | — |
| T1 / CORE5 / ML / strict_line_lag / full_point_or_more / edge>=0.03 | 0 | — | — / — | — | — | — | — |

### ML: soft books and leave-one-book-out

| Test | Bets | ROI | t game / date | ROI excl. top | CLV (pp) | Close fair - price (pp) | EV at close |
|---|---|---|---|---|---|---|---|
| T1 / CORE5 / ML / baseline_soft_book / draftkings / edge>=0.03 | 1 | +229.0% | — / — | — | +2.67 | +1.47 | +4.8% |
| T1 / CORE5 / ML / baseline_soft_book / fanduel / edge>=0.03 | 2 | +70.0% | — / — | -100.0% | +4.77 | +3.39 | +9.4% |
| T1 / CORE5 / ML / baseline_soft_book / betmgm / edge>=0.03 | 1 | +230.0% | — / — | — | +2.63 | +1.57 | +5.2% |
| T1 / CORE5 / ML / baseline_soft_book / williamhill_us / edge>=0.03 | 1 | +225.0% | — / — | — | +2.41 | +1.10 | +3.6% |
| T1 / CORE5 / ML / baseline_soft_book / caesars / edge>=0.03 | 0 | — | — / — | — | — | — | — |
| T1 / CORE5 / ML / baseline_soft_book / fanatics / edge>=0.03 | 1 | +240.0% | — / — | — | +3.70 | +2.46 | +8.4% |
| T1 / CORE5 / ML / baseline_soft_book / betrivers / edge>=0.03 | 1 | +235.0% | — / — | — | +3.31 | +2.02 | +6.8% |
| T1 / CORE5 / ML / baseline_soft_book / espnbet / edge>=0.03 | 0 | — | — / — | — | — | — | — |
| T1 / CORE5 / ML / baseline_soft_book / bovada / edge>=0.03 | 1 | -100.0% | — / — | — | +3.12 | +0.82 | +1.6% |
| T1 / CORE5 / ML / baseline_leave_one_soft_out / without_draftkings / edge>=0.03 | 2 | +70.0% | — / — | -100.0% | +4.81 | +3.39 | +9.4% |
| T1 / CORE5 / ML / baseline_leave_one_soft_out / without_fanduel / edge>=0.03 | 1 | +240.0% | — / — | — | +3.70 | +2.46 | +8.4% |
| T1 / CORE5 / ML / baseline_leave_one_soft_out / without_betmgm / edge>=0.03 | 2 | +70.0% | — / — | -100.0% | +4.81 | +3.39 | +9.4% |
| T1 / CORE5 / ML / baseline_leave_one_soft_out / without_williamhill_us / edge>=0.03 | 2 | +70.0% | — / — | -100.0% | +4.81 | +3.39 | +9.4% |
| T1 / CORE5 / ML / baseline_leave_one_soft_out / without_caesars / edge>=0.03 | 2 | +70.0% | — / — | -100.0% | +4.81 | +3.39 | +9.4% |
| T1 / CORE5 / ML / baseline_leave_one_soft_out / without_fanatics / edge>=0.03 | 2 | +70.0% | — / — | -100.0% | +4.77 | +3.39 | +9.4% |
| T1 / CORE5 / ML / baseline_leave_one_soft_out / without_betrivers / edge>=0.03 | 2 | +70.0% | — / — | -100.0% | +4.81 | +3.39 | +9.4% |
| T1 / CORE5 / ML / baseline_leave_one_soft_out / without_espnbet / edge>=0.03 | 2 | +70.0% | — / — | -100.0% | +4.81 | +3.39 | +9.4% |
| T1 / CORE5 / ML / baseline_including_bovada / edge>=0.03 | 3 | +13.3% | +0.12 / +0.12 | -100.0% | +4.25 | +2.53 | +6.8% |
| T1 / CORE5 / ML / strict_soft_book / draftkings / edge>=0.03 | 1 | +229.0% | — / — | — | +2.67 | +1.47 | +4.8% |
| T1 / CORE5 / ML / strict_soft_book / fanduel / edge>=0.03 | 1 | +240.0% | — / — | — | +3.61 | +2.46 | +8.4% |
| T1 / CORE5 / ML / strict_soft_book / betmgm / edge>=0.03 | 1 | +230.0% | — / — | — | +2.63 | +1.57 | +5.2% |
| T1 / CORE5 / ML / strict_soft_book / williamhill_us / edge>=0.03 | 1 | +225.0% | — / — | — | +2.41 | +1.10 | +3.6% |
| T1 / CORE5 / ML / strict_soft_book / caesars / edge>=0.03 | 0 | — | — / — | — | — | — | — |
| T1 / CORE5 / ML / strict_soft_book / fanatics / edge>=0.03 | 1 | +240.0% | — / — | — | +3.70 | +2.46 | +8.4% |
| T1 / CORE5 / ML / strict_soft_book / betrivers / edge>=0.03 | 1 | +235.0% | — / — | — | +3.31 | +2.02 | +6.8% |
| T1 / CORE5 / ML / strict_soft_book / espnbet / edge>=0.03 | 0 | — | — / — | — | — | — | — |
| T1 / CORE5 / ML / strict_soft_book / bovada / edge>=0.03 | 0 | — | — / — | — | — | — | — |
| T1 / CORE5 / ML / strict_leave_one_soft_out / without_draftkings / edge>=0.03 | 1 | +240.0% | — / — | — | +3.70 | +2.46 | +8.4% |
| T1 / CORE5 / ML / strict_leave_one_soft_out / without_fanduel / edge>=0.03 | 1 | +240.0% | — / — | — | +3.70 | +2.46 | +8.4% |
| T1 / CORE5 / ML / strict_leave_one_soft_out / without_betmgm / edge>=0.03 | 1 | +240.0% | — / — | — | +3.70 | +2.46 | +8.4% |
| T1 / CORE5 / ML / strict_leave_one_soft_out / without_williamhill_us / edge>=0.03 | 1 | +240.0% | — / — | — | +3.70 | +2.46 | +8.4% |
| T1 / CORE5 / ML / strict_leave_one_soft_out / without_caesars / edge>=0.03 | 1 | +240.0% | — / — | — | +3.70 | +2.46 | +8.4% |
| T1 / CORE5 / ML / strict_leave_one_soft_out / without_fanatics / edge>=0.03 | 1 | +240.0% | — / — | — | +3.61 | +2.46 | +8.4% |
| T1 / CORE5 / ML / strict_leave_one_soft_out / without_betrivers / edge>=0.03 | 1 | +240.0% | — / — | — | +3.70 | +2.46 | +8.4% |
| T1 / CORE5 / ML / strict_leave_one_soft_out / without_espnbet / edge>=0.03 | 1 | +240.0% | — / — | — | +3.70 | +2.46 | +8.4% |
| T1 / CORE5 / ML / strict_including_bovada / edge>=0.03 | 1 | +240.0% | — / — | — | +3.70 | +2.46 | +8.4% |

### ML: sharp anchors

| Test | Bets | ROI | t game / date | ROI excl. top | CLV (pp) | Close fair - price (pp) | EV at close |
|---|---|---|---|---|---|---|---|
| T1 / CORE5 / ML / anchor_default / edge>=0.03 | 1 | +240.0% | — / — | — | +3.70 | +2.46 | +8.4% |
| T1 / CORE5 / ML / anchor_pinnacle / edge>=0.03 | 1 | +240.0% | — / — | — | +3.70 | +2.46 | +8.4% |
| T1 / CORE5 / ML / anchor_circa / edge>=0.03 | 0 | — | — / — | — | — | — | — |
| T1 / CORE5 / ML / anchor_bookmaker / edge>=0.03 | 0 | — | — / — | — | — | — | — |
| T1 / CORE5 / ML / anchor_lowvig / edge>=0.03 | 0 | — | — / — | — | — | — | — |
| T1 / CORE5 / ML / anchor_betonline / edge>=0.03 | 0 | — | — / — | — | — | — | — |
| T1 / CORE5 / ML / anchor_sharp_median / edge>=0.03 | 0 | — | — / — | — | — | — | — |

### ML: sports

| Test | Bets | ROI | t game / date | ROI excl. top | CLV (pp) | Close fair - price (pp) | EV at close |
|---|---|---|---|---|---|---|---|
| T1 / NBA / ML / baseline / edge>=0.03 | 2 | +70.0% | — / — | -100.0% | +4.81 | +3.39 | +9.4% |
| T1 / NBA / ML / strict_fresh_10m / edge>=0.03 | 2 | +70.0% | — / — | -100.0% | +4.81 | +3.39 | +9.4% |
| T1 / NBA / ML / strict_fresh_10m_clean / edge>=0.03 | 1 | +240.0% | — / — | — | +3.70 | +2.46 | +8.4% |
| T1 / NFL / ML / baseline / edge>=0.03 | 0 | — | — / — | — | — | — | — |
| T1 / NFL / ML / strict_fresh_10m / edge>=0.03 | 0 | — | — / — | — | — | — | — |
| T1 / NFL / ML / strict_fresh_10m_clean / edge>=0.03 | 0 | — | — / — | — | — | — | — |
| T1 / NHL / ML / baseline / edge>=0.03 | 0 | — | — / — | — | — | — | — |
| T1 / NHL / ML / strict_fresh_10m / edge>=0.03 | 0 | — | — / — | — | — | — | — |
| T1 / NHL / ML / strict_fresh_10m_clean / edge>=0.03 | 0 | — | — / — | — | — | — | — |
| T1 / NCAAF / ML / baseline / edge>=0.03 | 0 | — | — / — | — | — | — | — |
| T1 / NCAAF / ML / strict_fresh_10m / edge>=0.03 | 0 | — | — / — | — | — | — | — |
| T1 / NCAAF / ML / strict_fresh_10m_clean / edge>=0.03 | 0 | — | — / — | — | — | — | — |
| T1 / NCAAB / ML / baseline / edge>=0.03 | 2 | -100.0% | — / — | -100.0% | +2.17 | +1.91 | +37.6% |
| T1 / NCAAB / ML / strict_fresh_10m / edge>=0.03 | 2 | -100.0% | — / — | -100.0% | +2.17 | +1.91 | +37.6% |
| T1 / NCAAB / ML / strict_fresh_10m_clean / edge>=0.03 | 2 | -100.0% | — / — | -100.0% | +2.17 | +1.91 | +37.6% |

### ML: seasons

| Test | Bets | ROI | t game / date | ROI excl. top | CLV (pp) | Close fair - price (pp) | EV at close |
|---|---|---|---|---|---|---|---|
| T1 / CORE5 / ML / baseline_season / 2020 / edge>=0.03 | 0 | — | — / — | — | — | — | — |
| T1 / CORE5 / ML / baseline_season / 2021 / edge>=0.03 | 0 | — | — / — | — | — | — | — |
| T1 / CORE5 / ML / baseline_season / 2022 / edge>=0.03 | 0 | — | — / — | — | — | — | — |
| T1 / CORE5 / ML / baseline_season / 2023 / edge>=0.03 | 0 | — | — / — | — | — | — | — |
| T1 / CORE5 / ML / baseline_season / 2024 / edge>=0.03 | 0 | — | — / — | — | — | — | — |
| T1 / CORE5 / ML / baseline_season / 2025 / edge>=0.03 | 1 | -100.0% | — / — | — | +5.92 | +4.32 | +10.5% |
| T1 / CORE5 / ML / baseline_season / 2026 / edge>=0.03 | 1 | +240.0% | — / — | — | +3.70 | +2.46 | +8.4% |
| T1 / CORE5 / ML / strict_season / 2020 / edge>=0.03 | 0 | — | — / — | — | — | — | — |
| T1 / CORE5 / ML / strict_season / 2021 / edge>=0.03 | 0 | — | — / — | — | — | — | — |
| T1 / CORE5 / ML / strict_season / 2022 / edge>=0.03 | 0 | — | — / — | — | — | — | — |
| T1 / CORE5 / ML / strict_season / 2023 / edge>=0.03 | 0 | — | — / — | — | — | — | — |
| T1 / CORE5 / ML / strict_season / 2024 / edge>=0.03 | 0 | — | — / — | — | — | — | — |
| T1 / CORE5 / ML / strict_season / 2025 / edge>=0.03 | 0 | — | — / — | — | — | — | — |
| T1 / CORE5 / ML / strict_season / 2026 / edge>=0.03 | 1 | +240.0% | — / — | — | +3.70 | +2.46 | +8.4% |

## Track 2 — Primary preregistered hypotheses

### Primary results

| Hypothesis | Bets | Games | Dates | ROI | t game / date | LODO min | ROI excl. top | CLV (pp) | BH primary | Bonferroni primary | BH full | Bonferroni full | Promoted |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| PRIMARY / P01 / Total / edge>=0.02 / contemporaneous | 497 | 497 | 280 | +9.2% | +2.28 / +2.26 | +8.6% | +9.0% | +4.56 | 0.2702 | 0.2972 | 0.3329 | 1 | no |
| PRIMARY / P02 / Total / edge>=0.02 / next_snapshot | 311 | 311 | 186 | +8.6% | +1.71 / +1.70 | +7.6% | +8.3% | +4.78 | 0.2702 | 1 | 0.6869 | 1 | no |
| PRIMARY / P03 / Total / edge>=0.03 / contemporaneous | 159 | 159 | 127 | +14.1% | +1.97 / +2.05 | +13.1% | +13.6% | +4.94 | 0.2702 | 0.6044 | 0.5055 | 1 | no |
| PRIMARY / P04 / Total / edge>=0.03 / next_snapshot | 68 | 68 | 57 | +14.0% | +1.29 / +1.26 | +11.7% | +12.8% | +5.85 | 0.3648 | 1 | 0.9782 | 1 | no |
| PRIMARY / P05 / Total / edge>=0.04 / contemporaneous | 47 | 47 | 41 | +4.0% | +0.29 / +0.32 | +2.0% | +2.0% | +5.52 | 0.7729 | 1 | 1 | 1 | no |
| PRIMARY / P06 / Total / edge>=0.04 / next_snapshot | 11 | 11 | 11 | +39.1% | +1.45 / +1.45 | +33.5% | +33.5% | +5.88 | 0.3543 | 1 | 0.9064 | 1 | no |
| PRIMARY / P07 / Spread / edge>=0.02 / contemporaneous | 123 | 123 | 106 | +6.2% | +0.73 / +0.74 | +4.8% | +5.4% | +3.82 | 0.5606 | 1 | 1 | 1 | no |
| PRIMARY / P08 / Spread / edge>=0.02 / next_snapshot | 49 | 49 | 46 | +24.8% | +1.89 / +1.83 | +21.9% | +23.1% | +3.47 | 0.2702 | 0.8937 | 0.6376 | 1 | no |
| PRIMARY / P09 / Spread / edge>=0.03 / contemporaneous | 70 | 70 | 63 | +11.7% | +1.03 / +1.02 | +9.2% | +10.3% | +4.56 | 0.4665 | 1 | 1 | 1 | no |
| PRIMARY / P10 / Spread / edge>=0.03 / next_snapshot | 24 | 24 | 23 | +26.7% | +1.43 / +1.39 | +20.7% | +23.7% | +5.37 | 0.3543 | 1 | 0.9064 | 1 | no |
| PRIMARY / P11 / Spread / edge>=0.04 / contemporaneous | 32 | 32 | 29 | +7.1% | +0.42 / +0.43 | +4.1% | +4.1% | +4.84 | 0.7387 | 1 | 1 | 1 | no |
| PRIMARY / P12 / Spread / edge>=0.04 / next_snapshot | 7 | 7 | 7 | +35.3% | +1.01 / +1.01 | +26.0% | +26.0% | +6.67 | 0.4689 | 1 | 1 | 1 | no |

## Track 3 — High-probability Kalshi leg busts

Main board analysis uses the latest valid real Kalshi ask before canonical tipoff for each contract side, then retains asks of at least 0.80. Predecision sportsbook features precede that Kalshi quote. Closing diagnostics may include later information and are labeled separately.

Board audit: {"quote_rows": 2257142, "not_pregame_or_unmapped": 662, "selected_highprob_legs": 82145, "mapped_sportsbook_legs": 33804, "causal_steam_legs": 8343}.

### Blowout risk by predecision spread

| Test | Legs | Games | Bust rate | Mean ask | Excess bust (pp) | Net ROI | Veto gain / original leg |
|---|---|---|---|---|---|---|---|
| T3 / CORE5 / blowout / predecision / player_yes / ask>=0.80 / spread<7.5 | 2976 | 131 | +12.9% | +0.868 | -0.33 | -0.5% | — |
| T3 / CORE5 / blowout / predecision / player_yes / ask>=0.80 / spread>=7.5 | 1144 | 47 | +13.5% | +0.871 | +0.68 | -1.6% | — |
| T3 / CORE5 / blowout / predecision / player_yes / ask>=0.80 / spread>=10 | 552 | 23 | +14.3% | +0.874 | +1.67 | -2.9% | — |
| T3 / CORE5 / blowout / predecision / player_yes / ask>=0.80 / spread>=12.5 | 140 | 6 | +14.3% | +0.873 | +1.57 | -3.0% | — |
| T3 / CORE5 / blowout / predecision / player_yes / ask>=0.80 / spread>=15 | 72 | 3 | +13.9% | +0.877 | +1.60 | -2.9% | — |
| T3 / CORE5 / blowout / predecision / game_team / ask>=0.80 / spread<7.5 | 2298 | 451 | +10.7% | +0.895 | +0.16 | -0.8% | — |
| T3 / CORE5 / blowout / predecision / game_team / ask>=0.80 / spread>=7.5 | 950 | 65 | +8.7% | +0.904 | -0.85 | +0.2% | — |
| T3 / CORE5 / blowout / predecision / game_team / ask>=0.80 / spread>=10 | 529 | 36 | +6.2% | +0.902 | -3.56 | +3.2% | — |
| T3 / CORE5 / blowout / predecision / game_team / ask>=0.80 / spread>=12.5 | 232 | 16 | +6.9% | +0.906 | -2.46 | +2.0% | — |
| T3 / CORE5 / blowout / predecision / game_team / ask>=0.80 / spread>=15 | 81 | 5 | +0.0% | +0.902 | -9.84 | +10.5% | — |

### Opening and closing spread sensitivity

| Test | Legs | Games | Bust rate | Mean ask | Excess bust (pp) | Net ROI | Veto gain / original leg |
|---|---|---|---|---|---|---|---|
| T3 / CORE5 / blowout / opening / player_yes / ask>=0.80 / spread<7.5 | 2964 | 132 | +13.1% | +0.868 | -0.12 | -0.8% | — |
| T3 / CORE5 / blowout / opening / player_yes / ask>=0.80 / spread>=7.5 | 1156 | 46 | +12.9% | +0.872 | +0.13 | -1.0% | — |
| T3 / CORE5 / blowout / opening / player_yes / ask>=0.80 / spread>=10 | 477 | 19 | +13.4% | +0.874 | +0.79 | -1.9% | — |
| T3 / CORE5 / blowout / opening / player_yes / ask>=0.80 / spread>=12.5 | 133 | 5 | +14.3% | +0.880 | +2.33 | -3.5% | — |
| T3 / CORE5 / blowout / opening / player_yes / ask>=0.80 / spread>=15 | 28 | 1 | +21.4% | +0.868 | +8.25 | -10.8% | — |
| T3 / CORE5 / blowout / opening / game_team / ask>=0.80 / spread<7.5 | 2298 | 450 | +10.7% | +0.895 | +0.26 | -1.0% | — |
| T3 / CORE5 / blowout / opening / game_team / ask>=0.80 / spread>=7.5 | 950 | 64 | +8.5% | +0.904 | -1.09 | +0.5% | — |
| T3 / CORE5 / blowout / opening / game_team / ask>=0.80 / spread>=10 | 507 | 32 | +5.9% | +0.904 | -3.69 | +3.4% | — |
| T3 / CORE5 / blowout / opening / game_team / ask>=0.80 / spread>=12.5 | 244 | 15 | +4.5% | +0.904 | -5.07 | +4.9% | — |
| T3 / CORE5 / blowout / opening / game_team / ask>=0.80 / spread>=15 | 48 | 3 | +0.0% | +0.905 | -9.54 | +10.2% | — |
| T3 / CORE5 / blowout / closing_diagnostic / player_yes / ask>=0.80 / spread<7.5 | 3007 | 131 | +12.8% | +0.868 | -0.37 | -0.5% | — |
| T3 / CORE5 / blowout / closing_diagnostic / player_yes / ask>=0.80 / spread>=7.5 | 1259 | 51 | +14.0% | +0.873 | +1.24 | -2.3% | — |
| T3 / CORE5 / blowout / closing_diagnostic / player_yes / ask>=0.80 / spread>=10 | 640 | 26 | +14.8% | +0.875 | +2.34 | -3.6% | — |
| T3 / CORE5 / blowout / closing_diagnostic / player_yes / ask>=0.80 / spread>=12.5 | 171 | 7 | +14.0% | +0.875 | +1.56 | -2.9% | — |
| T3 / CORE5 / blowout / closing_diagnostic / player_yes / ask>=0.80 / spread>=15 | 72 | 3 | +13.9% | +0.877 | +1.60 | -2.9% | — |
| T3 / CORE5 / blowout / closing_diagnostic / game_team / ask>=0.80 / spread<7.5 | 2501 | 466 | +10.6% | +0.897 | +0.26 | -1.0% | — |
| T3 / CORE5 / blowout / closing_diagnostic / game_team / ask>=0.80 / spread>=7.5 | 1141 | 76 | +9.7% | +0.904 | +0.09 | -0.8% | — |
| T3 / CORE5 / blowout / closing_diagnostic / game_team / ask>=0.80 / spread>=10 | 643 | 41 | +9.3% | +0.901 | -0.60 | -0.0% | — |
| T3 / CORE5 / blowout / closing_diagnostic / game_team / ask>=0.80 / spread>=12.5 | 245 | 15 | +8.6% | +0.904 | -1.04 | +0.5% | — |
| T3 / CORE5 / blowout / closing_diagnostic / game_team / ask>=0.80 / spread>=15 | 97 | 6 | +0.0% | +0.903 | -9.67 | +10.3% | — |

### Higher ask thresholds

| Test | Legs | Games | Bust rate | Mean ask | Excess bust (pp) | Net ROI | Veto gain / original leg |
|---|---|---|---|---|---|---|---|
| T3 / CORE5 / blowout / predecision / player_yes / ask>=0.85 / spread<7.5 | 1881 | 128 | +10.0% | +0.896 | -0.41 | -0.2% | — |
| T3 / CORE5 / blowout / predecision / player_yes / ask>=0.85 / spread>=10 | 381 | 23 | +10.5% | +0.897 | +0.21 | -0.9% | — |
| T3 / CORE5 / blowout / predecision / game_team / ask>=0.85 / spread<7.5 | 1746 | 369 | +8.6% | +0.919 | +0.50 | -1.1% | — |
| T3 / CORE5 / blowout / predecision / game_team / ask>=0.85 / spread>=10 | 417 | 36 | +3.8% | +0.924 | -3.77 | +3.5% | — |
| T3 / CORE5 / blowout / predecision / player_yes / ask>=0.90 / spread<7.5 | 911 | 122 | +8.2% | +0.924 | +0.61 | -1.2% | — |
| T3 / CORE5 / blowout / predecision / player_yes / ask>=0.90 / spread>=10 | 189 | 21 | +8.5% | +0.924 | +0.88 | -1.5% | — |
| T3 / CORE5 / blowout / predecision / game_team / ask>=0.90 / spread<7.5 | 1169 | 203 | +7.0% | +0.942 | +1.25 | -1.7% | — |
| T3 / CORE5 / blowout / predecision / game_team / ask>=0.90 / spread>=10 | 303 | 36 | +1.7% | +0.944 | -3.96 | +3.8% | — |

### Pace and total environment

| Test | Legs | Games | Bust rate | Mean ask | Excess bust (pp) | Net ROI | Veto gain / original leg |
|---|---|---|---|---|---|---|---|
| T3 / CORE5 / pace / predecision / player_yes / ask>=0.80 / low_total | 1265 | 53 | +12.3% | +0.871 | -0.68 | -0.0% | — |
| T3 / CORE5 / pace / predecision / player_yes / ask>=0.80 / higher_total | 2855 | 124 | +13.4% | +0.868 | +0.23 | -1.2% | — |
| T3 / CORE5 / pace / predecision / player_no / ask>=0.80 / low_total | 4329 | 65 | +10.5% | +0.902 | +0.64 | -1.4% | — |
| T3 / CORE5 / pace / predecision / player_no / ask>=0.80 / higher_total | 11409 | 214 | +10.7% | +0.902 | +0.91 | -1.7% | — |
| T3 / CORE5 / pace / predecision / game_team / ask>=0.80 / low_total | 872 | 81 | +9.9% | +0.903 | +0.19 | -0.9% | — |
| T3 / CORE5 / pace / predecision / game_team / ask>=0.80 / higher_total | 2376 | 434 | +10.2% | +0.896 | -0.26 | -0.4% | — |
| T3 / CORE5 / pace / predecision / game_total / ask>=0.80 / low_total | 983 | 82 | +13.0% | +0.894 | +2.39 | -3.5% | — |
| T3 / CORE5 / pace / predecision / game_total / ask>=0.80 / higher_total | 3166 | 431 | +11.9% | +0.890 | +0.90 | -1.8% | — |
| T3 / CORE5 / pace / historical_team_pace / slow | 1436 | 73 | +12.7% | +0.876 | +0.30 | -1.2% | — |
| T3 / CORE5 / pace / historical_team_pace / fast | 1023 | 60 | +13.9% | +0.880 | +1.87 | -3.0% | — |

### Sharp steam before the Kalshi decision

| Test | Legs | Games | Bust rate | Mean ask | Excess bust (pp) | Net ROI | Veto gain / original leg |
|---|---|---|---|---|---|---|---|
| T3 / CORE5 / steam / causal / ask>=0.80 / all_with_steam | 6854 | 492 | +11.4% | +0.894 | +0.75 | -1.6% | — |
| T3 / CORE5 / steam / causal / ask>=0.80 / no_adverse_steam_2pp | 6281 | 492 | +10.3% | +0.897 | -0.07 | -0.6% | — |
| T3 / CORE5 / steam / causal / ask>=0.80 / favorable_steam>=0.02 | 751 | 172 | +11.9% | +0.874 | -0.79 | +0.1% | — |
| T3 / CORE5 / steam / causal / ask>=0.80 / against>=0.02 / flagged | 573 | 163 | +23.9% | +0.859 | +9.83 | -12.3% | — |
| T3 / CORE5 / steam / causal / ask>=0.80 / against>=0.02 / retained | 6281 | 492 | +10.3% | +0.897 | -0.07 | -0.6% | — |
| T3 / CORE5 / steam / causal / ask>=0.80 / against>=0.02 / veto_gain | 6854 | 492 | — | — | — | — | +0.0103 |
| T3 / CORE5 / steam / causal / ask>=0.80 / against>=0.03 / flagged | 270 | 92 | +24.1% | +0.851 | +9.21 | -11.9% | — |
| T3 / CORE5 / steam / causal / ask>=0.80 / against>=0.03 / retained | 6584 | 492 | +10.9% | +0.895 | +0.41 | -1.1% | — |
| T3 / CORE5 / steam / causal / ask>=0.80 / against>=0.03 / veto_gain | 6854 | 492 | — | — | — | — | +0.0047 |
| T3 / CORE5 / steam / causal / ask>=0.80 / against>=0.05 / flagged | 63 | 35 | +22.2% | +0.833 | +5.48 | -7.7% | — |
| T3 / CORE5 / steam / causal / ask>=0.80 / against>=0.05 / retained | 6791 | 492 | +11.3% | +0.894 | +0.71 | -1.5% | — |
| T3 / CORE5 / steam / causal / ask>=0.80 / against>=0.05 / veto_gain | 6854 | 492 | — | — | — | — | +0.0007 |

### Sharp steam through closing — diagnostic

| Test | Legs | Games | Bust rate | Mean ask | Excess bust (pp) | Net ROI | Veto gain / original leg |
|---|---|---|---|---|---|---|---|
| T3 / CORE5 / steam / closing_diagnostic / ask>=0.80 / all_with_steam | 7048 | 503 | +11.4% | +0.894 | +0.76 | -1.6% | — |
| T3 / CORE5 / steam / closing_diagnostic / ask>=0.80 / no_adverse_steam_2pp | 6352 | 503 | +10.2% | +0.898 | -0.00 | -0.7% | — |
| T3 / CORE5 / steam / closing_diagnostic / ask>=0.80 / favorable_steam>=0.02 | 916 | 207 | +11.1% | +0.875 | -1.35 | +0.8% | — |
| T3 / CORE5 / steam / closing_diagnostic / ask>=0.80 / against>=0.02 / flagged | 696 | 201 | +21.6% | +0.862 | +7.72 | -10.0% | — |
| T3 / CORE5 / steam / closing_diagnostic / ask>=0.80 / against>=0.02 / retained | 6352 | 503 | +10.2% | +0.898 | -0.00 | -0.7% | — |
| T3 / CORE5 / steam / closing_diagnostic / ask>=0.80 / against>=0.02 / veto_gain | 7048 | 503 | — | — | — | — | +0.0099 |
| T3 / CORE5 / steam / closing_diagnostic / ask>=0.80 / against>=0.03 / flagged | 335 | 110 | +23.6% | +0.854 | +8.96 | -11.6% | — |
| T3 / CORE5 / steam / closing_diagnostic / ask>=0.80 / against>=0.03 / retained | 6713 | 503 | +10.7% | +0.896 | +0.35 | -1.1% | — |
| T3 / CORE5 / steam / closing_diagnostic / ask>=0.80 / against>=0.03 / veto_gain | 7048 | 503 | — | — | — | — | +0.0055 |
| T3 / CORE5 / steam / closing_diagnostic / ask>=0.80 / against>=0.05 / flagged | 83 | 42 | +21.7% | +0.835 | +5.19 | -7.5% | — |
| T3 / CORE5 / steam / closing_diagnostic / ask>=0.80 / against>=0.05 / retained | 6965 | 503 | +11.2% | +0.895 | +0.71 | -1.5% | — |
| T3 / CORE5 / steam / closing_diagnostic / ask>=0.80 / against>=0.05 / veto_gain | 7048 | 503 | — | — | — | — | +0.0009 |

### Player context and retrospective final margins

| Test | Legs | Games | Bust rate | Mean ask | Excess bust (pp) | Net ROI | Veto gain / original leg |
|---|---|---|---|---|---|---|---|
| T3 / CORE5 / player_context / player_yes / injury_questionable_or_day_to_day | 84 | 24 | +10.7% | +0.888 | -0.49 | +0.0% | — |
| T3 / CORE5 / player_context / player_yes / injury_not_listed | 2935 | 109 | +13.0% | +0.877 | +0.73 | -1.7% | — |
| T3 / CORE5 / player_context / player_yes / minutes_trend_down_3plus | 398 | 111 | +12.1% | +0.867 | -1.21 | +0.4% | — |
| T3 / CORE5 / player_context / player_yes / minutes_trend_stable_or_up | 3717 | 182 | +13.3% | +0.870 | +0.30 | -1.2% | — |
| T3 / CORE5 / player_context / player_yes / bench_or_rotation | 618 | 156 | +16.0% | +0.862 | +2.22 | -3.5% | — |
| T3 / CORE5 / player_context / player_yes / regular_starter | 3492 | 178 | +12.7% | +0.872 | -0.19 | -0.7% | — |
| T3 / CORE5 / player_context / player_yes / recent_dnp | 1488 | 162 | +13.6% | +0.875 | +1.06 | -2.1% | — |
| T3 / CORE5 / player_context / player_yes / back_to_back | 276 | 19 | +14.5% | +0.878 | +2.29 | -3.6% | — |
| T3 / CORE5 / retrospective_final_margin / player_yes / actual_nonblowout | 3004 | 129 | +11.8% | +0.869 | -1.29 | +0.6% | — |
| T3 / CORE5 / retrospective_final_margin / player_yes / actual_blowout | 1262 | 53 | +16.4% | +0.870 | +3.42 | -4.7% | — |
| T3 / CORE5 / retrospective_final_margin / player_no / actual_nonblowout | 11123 | 193 | +11.0% | +0.902 | +1.16 | -2.0% | — |
| T3 / CORE5 / retrospective_final_margin / player_no / actual_blowout | 4898 | 90 | +10.0% | +0.901 | +0.04 | -0.7% | — |
| T3 / CORE5 / retrospective_final_margin / game_team / actual_nonblowout | 4155 | 478 | +6.5% | +0.892 | -4.25 | +4.2% | — |
| T3 / CORE5 / retrospective_final_margin / game_team / actual_blowout | 1946 | 252 | +24.2% | +0.889 | +13.14 | -15.7% | — |
| T3 / CORE5 / retrospective_final_margin / game_total / actual_nonblowout | 4014 | 478 | +13.0% | +0.890 | +1.96 | -3.0% | — |
| T3 / CORE5 / retrospective_final_margin / game_total / actual_blowout | 1867 | 252 | +11.2% | +0.888 | -0.01 | -0.8% | — |

### Correlated busts on real tickets

| Pair type | Pairs / tickets | Observed co-bust | Independent expectation | Excess (pp) |
|---|---|---|---|---|
| different_dates / all | 7629 / 33 | +4.1% | +2.6% | +1.47 |
| different_dates / both_ask>=0.80 | 5724 / 29 | +3.6% | +1.9% | +1.71 |
| different_games_same_slate / all | 243454 / 386 | +1.8% | +1.6% | +0.22 |
| different_games_same_slate / both_ask>=0.80 | 210877 / 345 | +1.2% | +1.1% | +0.17 |
| same_game_other / all | 38758 / 364 | +1.8% | +1.5% | +0.28 |
| same_game_other / both_ask>=0.80 | 34510 / 317 | +1.3% | +1.1% | +0.20 |
| same_player_multi_stat / all | 1378 / 106 | +6.2% | +1.3% | +4.90 |
| same_player_multi_stat / both_ask>=0.80 | 1235 / 101 | +5.4% | +0.9% | +4.54 |
| same_game_spread>=7.5 / all | 9096 / 193 | +2.1% | +1.5% | +0.60 |
| same_game_spread>=7.5 / both_ask>=0.80 | 8131 / 166 | +1.7% | +1.1% | +0.56 |
| same_game_player_yes_spread>=7.5 / all | 4505 / 135 | +3.1% | +1.5% | +1.52 |
| same_game_player_yes_spread>=7.5 / both_ask>=0.80 | 3945 / 116 | +2.6% | +1.1% | +1.50 |
| same_game_spread>=10 / all | 3394 / 125 | +2.3% | +1.6% | +0.68 |
| same_game_spread>=10 / both_ask>=0.80 | 2799 / 103 | +1.4% | +1.0% | +0.41 |
| same_game_player_yes_spread>=10 / all | 1068 / 76 | +4.2% | +2.3% | +1.93 |
| same_game_player_yes_spread>=10 / both_ask>=0.80 | 699 / 61 | +2.9% | +1.3% | +1.57 |
| same_game_spread>=12.5 / all | 496 / 47 | +2.0% | +1.3% | +0.72 |
| same_game_spread>=12.5 / both_ask>=0.80 | 461 / 35 | +0.7% | +0.9% | -0.21 |
| same_game_player_yes_spread>=12.5 / all | 109 / 21 | +6.4% | +2.5% | +3.96 |
| same_game_player_yes_spread>=12.5 / both_ask>=0.80 | 86 / 14 | +1.2% | +1.3% | -0.14 |
| same_game_spread>=15 / all | 304 / 15 | +0.3% | +0.8% | -0.45 |
| same_game_spread>=15 / both_ask>=0.80 | 293 / 15 | +0.0% | +0.7% | -0.68 |
| same_game_player_yes_spread>=15 / all | 27 / 4 | +3.7% | +2.2% | +1.48 |
| same_game_player_yes_spread>=15 / both_ask>=0.80 | 16 / 4 | +0.0% | +1.4% | -1.40 |
| same_game_spread<7.5 / all | 21158 / 309 | +1.8% | +1.5% | +0.28 |
| same_game_spread<7.5 / both_ask>=0.80 | 19023 / 256 | +1.4% | +1.1% | +0.32 |
| same_slate_unique_legs | 45 dates | +5.7% | +4.8% | +0.90 |

Expected co-bust probability is the product of the two legs’ ask-implied bust probabilities.

### Real tickets and walk-forward veto

| Sample | Tickets | Staked | Profit / loss | ROI |
|---|---|---|---|---|
| All reconstructed real tickets | 574 | USD 1528.96 | USD -1290.64 | -84.4% |
| All-pregame tickets | 405 | USD 966.77 | USD -840.25 | -86.9% |
| December 26 tickets | 40 | USD 205.45 | USD -205.50 | -100.0% |
| December 26: contained a high-probability bust | 36 | USD 179.78 | USD -179.78 | -100.0% |
| December 26: no high-probability bust | 4 | USD 25.67 | USD -25.73 | -100.2% |
| Walk-forward baseline | 305 | USD 845.69 | USD -719.18 | -85.0% |
| Walk-forward retained | 202 | USD 684.32 | USD -547.78 | -80.0% |
| Walk-forward vetoed | 103 | USD 161.38 | USD -171.40 | -106.2% |
| Fixed steam_0.02: retained | 287 | USD 820.59 | USD -671.34 | -81.8% |
| Fixed steam_0.02: vetoed | 18 | USD 25.10 | USD -47.84 | -190.6% |
| Fixed steam_0.03: retained | 290 | USD 824.95 | USD -675.70 | -81.9% |
| Fixed steam_0.03: vetoed | 15 | USD 20.74 | USD -43.49 | -209.6% |
| Fixed steam_0.05: retained | 294 | USD 829.52 | USD -684.98 | -82.6% |
| Fixed steam_0.05: vetoed | 11 | USD 16.17 | USD -34.20 | -211.4% |
| Fixed player_blowout_10: retained | 256 | USD 771.13 | USD -644.62 | -83.6% |
| Fixed player_blowout_10: vetoed | 49 | USD 74.56 | USD -74.56 | -100.0% |

Walk-forward folds: 54; game overlap: 0. Each fold trains only on earlier dates. A veto skips the entire ticket.

December 26 coverage: {"leg_occurrences": 1737, "unique_settled_legs": 465, "pregame_occurrences": 1326, "unique_busted": 69, "unique_highprob": 351, "unique_highprob_busted": 46, "sportsbook_mapped": 463, "steam_available": 38, "closing_steam_available": 51, "tipoff_sources": {"sportsbook_start_fallback": 463, "missing": 2}}

### December 26 legs

| Leg type | Pregame | Unique legs | Busts | High-probability legs | High-probability busts |
|---|---|---|---|---|---|
| game_team | False | 41 | 8 | 25 | 4 |
| game_team | True | 15 | 3 | 3 | 1 |
| game_total | False | 14 | 0 | 8 | 0 |
| game_total | True | 5 | 1 | 3 | 0 |
| player_no | True | 126 | 14 | 85 | 9 |
| player_yes | False | 76 | 14 | 58 | 8 |
| player_yes | True | 188 | 29 | 169 | 24 |

The AFL-13 canonical tipoff file ends on December 25. For ticket games without a canonical tipoff, AFL-15 uses the earliest staged sportsbook start time. The following December 26 breakdown includes all recorded high-probability legs, including live and unknown-timing legs; closing values are retrospective diagnostics.

### December 26 high-probability legs: all timing, diagnostic

| Leg type | Group | Unique legs | Busts | Bust rate | Ask-implied bust rate |
|---|---|---|---|---|---|
| player_yes | all | 227 | 32 | +14.1% | +9.7% |
| player_yes | close_spread>=10 | 62 | 14 | +22.6% | +11.3% |
| player_yes | close_spread<10 | 165 | 18 | +10.9% | +9.1% |
| player_no | all | 85 | 9 | +10.6% | +11.9% |
| player_no | close_spread>=10 | 9 | 1 | +11.1% | +13.2% |
| player_no | close_spread<10 | 76 | 8 | +10.5% | +11.8% |
| game_team | all | 28 | 5 | +17.9% | +12.7% |
| game_team | close_spread>=10 | 3 | 0 | +0.0% | +7.7% |
| game_team | close_spread<10 | 24 | 5 | +20.8% | +13.0% |
| game_team | closing_steam_available | 13 | 3 | +23.1% | +13.5% |
| game_total | all | 11 | 0 | +0.0% | +10.2% |
| game_total | close_spread>=10 | 1 | 0 | +0.0% | +8.0% |
| game_total | close_spread<10 | 10 | 0 | +0.0% | +10.4% |
| game_total | closing_steam_against>=0.02 | 1 | 0 | +0.0% | +6.0% |
| game_total | closing_steam_available | 11 | 0 | +0.0% | +10.2% |

### Real-ticket high-probability legs

| Test | Legs | Games | Bust rate | Mean ask | Excess bust (pp) | Net ROI | Veto gain / original leg |
|---|---|---|---|---|---|---|---|
| T3 / real_ticket_legs / CORE5 / player_yes | 1801 | 218 | +13.2% | +0.889 | +2.01 | -3.1% | — |
| T3 / real_ticket_legs / CORE5 / player_no | 2968 | 292 | +9.8% | +0.894 | -0.80 | +0.1% | — |
| T3 / real_ticket_legs / CORE5 / game_team | 299 | 135 | +15.1% | +0.860 | +1.07 | -2.2% | — |
| T3 / real_ticket_legs / CORE5 / game_total | 217 | 147 | +10.6% | +0.862 | -3.22 | +2.6% | — |
| T3 / real_ticket_legs / CORE5 / steam / against>=0.02 / flagged | 20 | 15 | +20.0% | +0.847 | +4.70 | -6.9% | — |
| T3 / real_ticket_legs / CORE5 / steam / against>=0.02 / retained | 212 | 109 | +15.1% | +0.854 | +0.45 | -1.9% | — |
| T3 / real_ticket_legs / CORE5 / steam / against>=0.02 / veto_gain | 232 | 109 | — | — | — | — | +0.0060 |
| T3 / real_ticket_legs / CORE5 / steam / against>=0.03 / flagged | 12 | 9 | +16.7% | +0.847 | +1.33 | -2.9% | — |
| T3 / real_ticket_legs / CORE5 / steam / against>=0.03 / retained | 220 | 109 | +15.5% | +0.853 | +0.79 | -2.3% | — |
| T3 / real_ticket_legs / CORE5 / steam / against>=0.03 / veto_gain | 232 | 109 | — | — | — | — | +0.0015 |
| T3 / real_ticket_legs / CORE5 / steam / against>=0.05 / flagged | 6 | 4 | +16.7% | +0.828 | -0.50 | -1.1% | — |
| T3 / real_ticket_legs / CORE5 / steam / against>=0.05 / retained | 226 | 109 | +15.5% | +0.854 | +0.85 | -2.3% | — |
| T3 / real_ticket_legs / CORE5 / steam / against>=0.05 / veto_gain | 232 | 109 | — | — | — | — | +0.0003 |
| T3 / real_ticket_legs / CORE5 / player_yes / superseded_v4_shard_32 | 1573 | 196 | +12.4% | +0.889 | +1.28 | -2.2% | — |
| T3 / real_ticket_legs / CORE5 / player_no / superseded_v4_shard_32 | 2732 | 255 | +9.5% | +0.895 | -0.96 | +0.3% | — |
| T3 / real_ticket_legs / CORE5 / game_team / superseded_v4_shard_32 | 290 | 127 | +15.2% | +0.861 | +1.24 | -2.4% | — |
| T3 / real_ticket_legs / CORE5 / game_total / superseded_v4_shard_32 | 212 | 142 | +10.8% | +0.862 | -2.97 | +2.3% | — |
| T3 / real_ticket_legs / CORE5 / steam / against>=0.02 / flagged / superseded_v4_shard_32 | 11 | 8 | +27.3% | +0.859 | +13.18 | -16.9% | — |
| T3 / real_ticket_legs / CORE5 / steam / against>=0.02 / retained / superseded_v4_shard_32 | 152 | 79 | +13.8% | +0.856 | -0.62 | -0.8% | — |
| T3 / real_ticket_legs / CORE5 / steam / against>=0.02 / veto_gain / superseded_v4_shard_32 | 163 | 79 | — | — | — | — | +0.0114 |
| T3 / real_ticket_legs / CORE5 / steam / against>=0.03 / flagged / superseded_v4_shard_32 | 5 | 4 | +20.0% | +0.876 | +7.60 | -10.0% | — |
| T3 / real_ticket_legs / CORE5 / steam / against>=0.03 / retained / superseded_v4_shard_32 | 158 | 79 | +14.6% | +0.855 | +0.08 | -1.6% | — |
| T3 / real_ticket_legs / CORE5 / steam / against>=0.03 / veto_gain / superseded_v4_shard_32 | 163 | 79 | — | — | — | — | +0.0031 |
| T3 / real_ticket_legs / CORE5 / steam / against>=0.05 / retained / superseded_v4_shard_32 | 163 | 79 | +14.7% | +0.856 | +0.31 | -1.9% | — |
| T3 / real_ticket_legs / CORE5 / steam / against>=0.05 / veto_gain / superseded_v4_shard_32 | 163 | 79 | — | — | — | — | +0.0000 |

## Limitations

- NCAAF shard 23 produced no tests: its 17,044 selected Kalshi legs had no matched sportsbook spread. Canonical NCAAF Kalshi games in the recent data end in September 2026, while recent staged NCAAF sportsbook events begin October 27, 2026.
- Circa and Bookmaker had too few matching quotes for a meaningful anchor comparison. Caesars is represented by William Hill US; no separate Caesars or ESPN Bet totals bets qualified at the 3% threshold.
- Ten reconstructed tickets record losses greater than their recorded stakes, totaling USD 45.92 beyond those stakes. Reported ticket dollars retain the source values.
- The ledger retains 239 superseded exploratory tests from the earlier ticket run; the four ticket shards were rerun to recover December 26 timing using staged sportsbook start times.

## Promotion

**0 candidate(s) cleared the full promotion bar.**
Primary-family passes: 0. Full-ledger passes: 0.

## Recommendation for AFL-16

AFL-16: run a narrowly frozen paper study of a pre-placement veto when sharp sportsbook fair probability has moved at least 2 percentage points against a high-probability Kalshi leg, combined with a limit on same-player multi-stat legs, using only existing data through 2026-12-26. Expand timestamped player-prop sportsbook coverage and evaluate whole-ticket vetoes walk-forward by date with no game overlap.

AFL-16 was not launched.
