# AFL-14 — Opening lines and closing line value

Research and paper trading only.

- Main batch: 06cd67fb05cb42c19f28d89333f8657e; successful shards: 36/36.
- Estimated Agent37 cost including staging and retries: USD 0.0455; remaining balance: USD 55.4919.
- Cleanup errors: []; AFL-14 sandboxes remaining: [].
- Odds API: 12,420 credits used across 621 requests; 3,908,818 remaining.
- Maximum game date: 2026-12-26; rows on or after 2026-12-27: 0; protected databases staged: 0.
- Chronological folds: 182; game overlap: 0.
- Logged tests: 1185; BH passes: 22; Bonferroni passes: 7; **promoted: 0**.

## Data and definitions

Inventoried 20,924 existing safe files in the historical Odds API archive. Protected database files were not opened.
For NFL, the primary opening line is the earliest two-sided snapshot within 192 hours and at least six hours before kickoff; unrestricted earliest snapshots are logged as sensitivity tests. For other sports, an opening line is the earliest observed two-sided snapshot at least six hours before the scheduled start. A closing line is the latest pregame snapshot within six hours of start. These are sampled early snapshots, not guaranteed first-ever market openings.
All sportsbook bets use recorded two-sided prices and flat $1 stakes; pushes return the stake. Consensus prices are the actual quotes nearest the median at the modal line. Best-price tests select the highest model edge across books.
Probability CLV compares de-vigged closing and opening fair probabilities at the same bet line. When lines differ, probabilities are translated with fixed sport-specific normal approximations. Positive directional line CLV means the market moved toward the selected side.
NFL models use the AFL-13 no-observed-weather features and ridge penalty, trained only on earlier seasons. Test features use opening markets and team history available before the opening snapshot. No observed weather or actual starting-quarterback fields are used.

| Sport | Matched odds events | Odds events | Opening games | Games with opening and closing |
|---|---:|---:|---:|---:|
| NFL | 2175 | 2268 | 1904 | 1904 |
| NBA | 2688 | 3125 | 2545 | 2518 |
| NHL | 3235 | 3413 | 3235 | 3129 |
| MLB | 0 | 0 | 0 | 0 |
| NCAAF | 23 | 26 | 305 | 287 |
| NCAAB | 4028 | 6181 | 3950 | 3933 |

NCAAF supplemental recorded DraftKings opening/closing data: 282 games. These rows have no exact quote timestamps and are excluded from Track 4.

## Track 1 — NFL opening totals and spreads

### 2022-2026 — preregistered modern block

| Test | Bets | ROI | t game / date | ROI excl. top payout | Directional line CLV (pts) | De-vigged CLV (pp; t game / date) | EV at closing fair |
|---|---:|---:|---:|---:|---:|---:|---:|
| Total best edge>0.02 | 349 | -0.6% | -0.12 / -0.12 | -1.1% | +0.27 | +0.74 (+2.35 / +2.39) | +1.8% |
| Total best edge>0.04 | 91 | +7.8% | +0.77 / +0.73 | +6.7% | +0.48 | +1.33 (+2.08 / +1.97) | +5.5% |
| Total best edge>0.06 | 28 | -4.0% | -0.22 / -0.21 | -7.7% | +0.66 | +1.77 (+1.48 / +1.60) | +9.6% |
| Total consensus edge>0.02 | 90 | +13.5% | +1.37 / +1.38 | +12.6% | +0.65 | +1.92 (+3.10 / +3.26) | -0.9% |
| Total consensus edge>0.04 | 15 | +1.8% | +0.07 / +0.07 | -4.5% | +1.63 | +4.78 (+2.69 / +2.84) | +4.7% |
| Total consensus edge>0.06 | 2 | -4.5% | — / — | -100.0% | +0.50 | +1.70 (— / —) | -0.9% |
| Total pinnacle edge>0.02 | 33 | +18.7% | +1.10 / +1.12 | +16.0% | -0.06 | -0.13 (-0.18 / -0.19) | -1.6% |
| Total pinnacle edge>0.04 | 2 | +105.0% | — / — | +105.0% | +1.00 | +2.93 (— / —) | +8.5% |
| Total pinnacle edge>0.06 | 0 | — | — | — | — | — | — |
| Total soft edge>0.02 | 107 | +7.8% | +0.86 / +0.88 | +7.0% | +0.50 | +1.40 (+2.59 / +2.52) | -0.3% |
| Total soft edge>0.04 | 19 | -9.6% | -0.42 / -0.43 | -15.4% | +0.71 | +2.10 (+1.62 / +1.71) | +3.4% |
| Total soft edge>0.06 | 2 | +90.9% | — / — | +90.9% | +1.00 | +2.92 (— / —) | +9.5% |
| Total sharp edge>0.02 | 103 | +13.3% | +1.44 / +1.46 | +12.4% | +0.07 | +0.19 (+0.33 / +0.35) | -1.8% |
| Total sharp edge>0.04 | 20 | +15.8% | +0.73 / +0.68 | +11.1% | +0.65 | +1.86 (+1.23 / +1.26) | +2.1% |
| Total sharp edge>0.06 | 2 | -100.0% | — / — | -100.0% | -1.00 | -2.65 (— / —) | -8.1% |
| Total all model directions | 1349 | -2.0% | -0.76 / -0.77 | -2.0% | +0.30 | +0.86 (+5.00 / +4.84) | -3.0% |
| Spread best edge>0.02 | 529 | +3.6% | +0.84 / +0.83 | +3.0% | +0.00 | -0.13 (-0.46 / -0.43) | +1.1% |
| Spread best edge>0.04 | 214 | +1.4% | +0.20 / +0.19 | +0.2% | -0.04 | -0.32 (-0.72 / -0.80) | +4.1% |
| Spread best edge>0.06 | 78 | +5.5% | +0.50 / +0.45 | +3.7% | -0.25 | -0.85 (-1.08 / -0.93) | +10.9% |
| Spread consensus edge>0.02 | 229 | -5.6% | -0.89 / -0.92 | -6.1% | +0.17 | +0.45 (+0.99 / +1.03) | -3.6% |
| Spread consensus edge>0.04 | 58 | +0.7% | +0.05 / +0.05 | -1.0% | +0.21 | +0.51 (+0.55 / +0.53) | -3.5% |
| Spread consensus edge>0.06 | 10 | -4.2% | -0.13 / -0.13 | -15.2% | -0.20 | -0.76 (-0.45 / -0.45) | -5.7% |
| Spread pinnacle edge>0.02 | 69 | -19.5% | -1.67 / -1.55 | -21.5% | -0.13 | -0.72 (-0.92 / -0.90) | -2.3% |
| Spread pinnacle edge>0.04 | 19 | -47.9% | -2.33 / -2.47 | -56.5% | -0.39 | -2.06 (-1.47 / -1.41) | -3.8% |
| Spread pinnacle edge>0.06 | 3 | -100.0% | — / — | -100.0% | -2.00 | -6.81 (-1.01 / -1.01) | -13.0% |
| Spread soft edge>0.02 | 240 | +0.6% | +0.09 / +0.09 | +0.1% | +0.14 | +0.34 (+0.77 / +0.83) | -3.4% |
| Spread soft edge>0.04 | 58 | -10.4% | -0.83 / -0.70 | -12.3% | +0.28 | +0.68 (+0.76 / +0.81) | -2.0% |
| Spread soft edge>0.06 | 18 | -13.9% | -0.60 / -0.54 | -20.6% | +0.11 | +0.25 (+0.17 / +0.17) | -1.8% |
| Spread sharp edge>0.02 | 189 | -21.4% | -3.10 / -2.97 | -22.2% | -0.23 | -0.82 (-1.73 / -1.61) | -3.6% |
| Spread sharp edge>0.04 | 65 | -17.6% | -1.47 / -1.38 | -19.5% | -0.31 | -1.16 (-1.26 / -1.13) | -3.7% |
| Spread sharp edge>0.06 | 13 | -10.2% | -0.36 / -0.32 | -19.4% | -0.73 | -2.07 (-0.73 / -0.62) | -4.8% |
| Spread all model directions | 1349 | -0.6% | -0.25 / -0.27 | -0.7% | +0.08 | +0.15 (+0.91 / +0.85) | -4.3% |

### 2020-2026

| Test | Bets | ROI | t game / date | ROI excl. top payout | Directional line CLV (pts) | De-vigged CLV (pp; t game / date) | EV at closing fair |
|---|---:|---:|---:|---:|---:|---:|---:|
| Total best edge>0.02 | 547 | -0.2% | -0.05 / -0.06 | -0.5% | +0.23 | +0.63 (+2.39 / +2.08) | +1.1% |
| Total best edge>0.04 | 143 | +3.3% | +0.41 / +0.41 | +2.6% | +0.30 | +0.78 (+1.52 / +1.36) | +3.3% |
| Total best edge>0.06 | 37 | +3.8% | +0.24 / +0.23 | +1.2% | +0.27 | +0.63 (+0.62 / +0.67) | +6.7% |
| Total consensus edge>0.02 | 184 | +8.5% | +1.23 / +1.19 | +8.0% | +0.55 | +1.61 (+3.68 / +3.23) | -1.4% |
| Total consensus edge>0.04 | 30 | +2.3% | +0.13 / +0.14 | -0.9% | +1.30 | +3.76 (+2.86 / +2.61) | +3.0% |
| Total consensus edge>0.06 | 2 | -4.5% | — / — | -100.0% | +0.50 | +1.70 (— / —) | -0.9% |
| Total pinnacle edge>0.02 | 135 | +11.8% | +1.43 / +1.61 | +11.1% | +0.12 | +0.36 (+0.77 / +0.76) | -1.1% |
| Total pinnacle edge>0.04 | 31 | -1.2% | -0.07 / -0.07 | -4.7% | +0.18 | +0.51 (+0.62 / +0.55) | -0.4% |
| Total pinnacle edge>0.06 | 2 | -1.0% | — / — | -100.0% | -1.00 | -2.73 (— / —) | -6.1% |
| Total soft edge>0.02 | 201 | +3.0% | +0.46 / +0.45 | +2.6% | +0.38 | +1.06 (+2.60 / +2.35) | -1.4% |
| Total soft edge>0.04 | 35 | -4.4% | -0.27 / -0.30 | -7.3% | +0.73 | +2.05 (+1.84 / +1.74) | +2.6% |
| Total soft edge>0.06 | 3 | +90.9% | — / — | +90.9% | +0.67 | +1.95 (+1.00 / +1.00) | +9.5% |
| Total sharp edge>0.02 | 222 | +8.1% | +1.26 / +1.35 | +7.6% | +0.19 | +0.53 (+1.33 / +1.19) | -1.3% |
| Total sharp edge>0.04 | 53 | +4.5% | +0.34 / +0.35 | +2.6% | +0.49 | +1.40 (+1.65 / +1.55) | +0.9% |
| Total sharp edge>0.06 | 4 | -50.5% | -1.02 / -1.02 | -100.0% | -1.00 | -2.69 (-0.94 / -0.94) | -7.1% |
| Total all model directions | 1901 | -3.2% | -1.45 / -1.49 | -3.2% | +0.23 | +0.67 (+4.74 / +4.23) | -3.3% |
| Spread best edge>0.02 | 733 | +0.1% | +0.03 / +0.03 | -0.3% | -0.03 | -0.19 (-0.80 / -0.77) | +0.4% |
| Spread best edge>0.04 | 319 | +0.4% | +0.07 / +0.07 | -0.4% | -0.05 | -0.24 (-0.66 / -0.74) | +2.6% |
| Spread best edge>0.06 | 116 | +1.1% | +0.13 / +0.11 | -0.1% | -0.35 | -0.97 (-1.49 / -1.36) | +6.7% |
| Spread consensus edge>0.02 | 349 | -5.9% | -1.15 / -1.20 | -6.2% | +0.10 | +0.27 (+0.75 / +0.80) | -3.9% |
| Spread consensus edge>0.04 | 103 | -6.2% | -0.66 / -0.61 | -7.2% | -0.05 | -0.14 (-0.21 / -0.20) | -4.7% |
| Spread consensus edge>0.06 | 20 | -23.1% | -1.07 / -1.10 | -29.5% | -0.45 | -1.29 (-0.97 / -1.05) | -6.8% |
| Spread pinnacle edge>0.02 | 180 | -9.4% | -1.30 / -1.37 | -10.1% | -0.13 | -0.41 (-0.91 / -0.93) | -2.2% |
| Spread pinnacle edge>0.04 | 88 | -9.7% | -0.93 / -1.17 | -11.1% | -0.15 | -0.43 (-0.65 / -0.81) | -2.0% |
| Spread pinnacle edge>0.06 | 24 | -10.0% | -0.49 / -0.45 | -15.2% | -0.71 | -1.85 (-1.19 / -1.26) | -4.9% |
| Spread soft edge>0.02 | 363 | -2.2% | -0.45 / -0.45 | -2.5% | +0.09 | +0.22 (+0.63 / +0.69) | -3.6% |
| Spread soft edge>0.04 | 104 | -9.5% | -1.01 / -0.89 | -10.5% | +0.09 | +0.21 (+0.31 / +0.31) | -3.2% |
| Spread soft edge>0.06 | 29 | -13.7% | -0.76 / -0.71 | -17.8% | -0.19 | -0.43 (-0.38 / -0.39) | -3.5% |
| Spread sharp edge>0.02 | 326 | -13.3% | -2.50 / -2.46 | -13.7% | -0.17 | -0.55 (-1.59 / -1.55) | -3.2% |
| Spread sharp edge>0.04 | 145 | -8.5% | -1.05 / -1.20 | -9.3% | -0.20 | -0.57 (-1.00 / -1.00) | -2.9% |
| Spread sharp edge>0.06 | 35 | -5.0% | -0.30 / -0.26 | -8.3% | -0.63 | -1.55 (-1.13 / -1.05) | -4.4% |
| Spread all model directions | 1902 | -1.7% | -0.81 / -0.86 | -1.8% | +0.06 | +0.15 (+1.11 / +1.03) | -4.2% |

### NFL coverage by season

| Season | Total games | Totals with close | Spread games | Spreads with close | Median opening lead (hours) |
|---|---:|---:|---:|---:|---:|
| 2020 | 267 | 267 | 268 | 268 | 144.2 |
| 2021 | 285 | 285 | 285 | 285 | 160.8 |
| 2022 | 284 | 284 | 284 | 284 | 168.2 |
| 2023 | 282 | 282 | 282 | 282 | 168.2 |
| 2024 | 277 | 277 | 277 | 277 | 170.0 |
| 2025 | 278 | 278 | 278 | 278 | 172.1 |
| 2026 | 228 | 228 | 228 | 228 | 172.6 |

### NFL per-season results at edge > 0.02

| Test | Bets | ROI | t game / date | ROI excl. top payout | Directional line CLV (pts) | De-vigged CLV (pp; t game / date) | EV at closing fair |
|---|---:|---:|---:|---:|---:|---:|---:|
| Total best 2020 | 78 | +6.1% | +0.57 / +0.70 | +4.9% | +0.93 | +2.58 (+3.14 / +2.26) | +3.4% |
| Total best 2021 | 120 | -3.2% | -0.36 / -0.40 | -4.1% | -0.34 | -0.98 (-1.94 / -1.86) | -2.6% |
| Total best 2022 | 59 | +0.7% | +0.06 / +0.05 | -0.9% | +0.25 | +0.66 (+0.93 / +0.99) | +4.5% |
| Total best 2023 | 62 | +8.3% | +0.68 / +0.72 | +6.8% | +1.08 | +3.13 (+4.57 / +5.64) | +4.9% |
| Total best 2024 | 109 | -14.1% | -1.53 / -1.62 | -15.2% | +0.14 | +0.39 (+0.69 / +0.71) | +0.3% |
| Total best 2025 | 80 | +8.6% | +0.79 / +0.75 | +6.5% | +0.07 | +0.13 (+0.23 / +0.21) | +0.7% |
| Total best 2026 | 39 | +1.8% | +0.12 / +0.12 | -0.8% | -0.21 | -0.68 (-0.54 / -0.60) | -1.0% |
| Total consensus 2020 | 40 | +9.7% | +0.64 / +0.73 | +7.6% | +1.60 | +4.55 (+4.55 / +3.58) | +4.2% |
| Total consensus 2021 | 54 | -0.7% | -0.05 / -0.04 | -2.5% | -0.38 | -1.08 (-1.74 / -1.41) | -6.5% |
| Total consensus 2022 | 9 | +6.1% | +0.18 / +0.18 | -4.5% | +0.17 | +0.49 (+0.40 / +0.40) | -3.6% |
| Total consensus 2023 | 30 | +30.5% | +1.89 / +2.11 | +28.3% | +1.17 | +3.40 (+3.11 / +3.45) | +1.9% |
| Total consensus 2024 | 41 | -6.9% | -0.46 / -0.48 | -9.4% | +0.39 | +1.17 (+1.18 / +1.22) | -2.2% |
| Total consensus 2025 | 10 | +53.0% | +2.08 / +1.95 | +48.6% | +0.60 | +1.84 (+1.30 / +1.46) | -1.0% |
| Total consensus 2026 | 0 | — | — | — | — | — | — |
| Spread best 2020 | 54 | -15.5% | -1.18 / -1.14 | -17.7% | +0.26 | +0.63 (+0.79 / +0.85) | +1.3% |
| Spread best 2021 | 150 | -6.4% | -0.81 / -0.93 | -7.2% | -0.25 | -0.69 (-1.42 / -1.56) | -2.5% |
| Spread best 2022 | 96 | +8.5% | +0.87 / +0.93 | +7.4% | -0.12 | -0.46 (-0.74 / -0.90) | -2.1% |
| Spread best 2023 | 101 | +5.0% | +0.52 / +0.51 | +3.9% | -0.02 | -0.13 (-0.21 / -0.17) | -1.5% |
| Spread best 2024 | 139 | +1.8% | +0.22 / +0.26 | +1.0% | +0.06 | +0.01 (+0.02 / +0.03) | +6.0% |
| Spread best 2025 | 112 | +1.0% | +0.10 / +0.09 | -1.5% | -0.12 | -0.55 (-0.74 / -0.74) | -0.4% |
| Spread best 2026 | 81 | +2.5% | +0.23 / +0.20 | +1.2% | +0.23 | +0.60 (+0.93 / +0.65) | +1.9% |
| Spread consensus 2020 | 20 | +4.8% | +0.22 / +0.23 | +0.0% | +0.68 | +1.57 (+1.08 / +1.38) | -1.1% |
| Spread consensus 2021 | 100 | -8.5% | -0.88 / -0.94 | -9.6% | -0.18 | -0.40 (-0.62 / -0.71) | -5.2% |
| Spread consensus 2022 | 44 | +26.2% | +1.94 / +2.05 | +24.6% | +0.06 | +0.25 (+0.24 / +0.30) | -4.0% |
| Spread consensus 2023 | 55 | -2.7% | -0.21 / -0.29 | -4.5% | +0.39 | +0.99 (+1.17 / +1.30) | -2.5% |
| Spread consensus 2024 | 74 | -22.6% | -2.06 / -1.83 | -24.2% | +0.32 | +0.86 (+1.04 / +1.19) | -2.9% |
| Spread consensus 2025 | 29 | -20.7% | -1.16 / -1.33 | -24.9% | -0.84 | -2.44 (-1.80 / -2.31) | -9.4% |
| Spread consensus 2026 | 27 | -0.6% | -0.03 / -0.03 | -4.5% | +0.54 | +1.66 (+1.22 / +0.96) | -1.3% |

### NFL sensitivity — earliest observed snapshot, including lookahead lines

| Test | Bets | ROI | t game / date | ROI excl. top payout | Directional line CLV (pts) | De-vigged CLV (pp; t game / date) | EV at closing fair |
|---|---:|---:|---:|---:|---:|---:|---:|
| NFL / Total / best / earliest_lookahead / edge>0.02 / 2020-2026 | 459 | +9.2% | +2.09 / +2.02 | +8.9% | +0.35 | +0.93 (+2.60 / +2.35) | +1.7% |
| NFL / Total / best / earliest_lookahead / edge>0.02 / 2022-2026 | 276 | +14.5% | +2.57 / +2.20 | +13.9% | +0.48 | +1.28 (+2.55 / +2.64) | +3.2% |
| NFL / Total / best / earliest_lookahead / edge>0.04 / 2020-2026 | 116 | +5.6% | +0.64 / +0.65 | +4.8% | +0.31 | +0.77 (+1.15 / +1.07) | +3.7% |
| NFL / Total / best / earliest_lookahead / edge>0.04 / 2022-2026 | 68 | +13.0% | +1.12 / +1.10 | +11.6% | +0.48 | +1.26 (+1.36 / +1.38) | +6.6% |
| NFL / Total / best / earliest_lookahead / edge>0.06 / 2020-2026 | 18 | +17.0% | +0.75 / +0.85 | +12.4% | -0.25 | -0.82 (-0.61 / -0.67) | +6.5% |
| NFL / Total / best / earliest_lookahead / edge>0.06 / 2022-2026 | 12 | +27.7% | +1.02 / +1.30 | +21.6% | +0.33 | +0.95 (+0.58 / +0.65) | +12.8% |
| NFL / Total / consensus / earliest_lookahead / edge>0.02 / 2020-2026 | 152 | +11.4% | +1.51 / +1.44 | +10.8% | +0.68 | +1.90 (+3.47 / +2.93) | -0.8% |
| NFL / Total / consensus / earliest_lookahead / edge>0.02 / 2022-2026 | 61 | +23.9% | +2.08 / +2.07 | +22.7% | +0.97 | +2.68 (+2.77 / +2.57) | +0.6% |
| NFL / Total / consensus / earliest_lookahead / edge>0.04 / 2020-2026 | 18 | +17.6% | +0.83 / +0.85 | +13.0% | +1.28 | +3.63 (+2.01 / +1.72) | +3.0% |
| NFL / Total / consensus / earliest_lookahead / edge>0.04 / 2022-2026 | 4 | +91.8% | +107.00 / +107.00 | +90.9% | +2.12 | +6.39 (+1.77 / +1.77) | +7.6% |
| NFL / Spread / best / earliest_lookahead / edge>0.02 / 2020-2026 | 430 | -4.7% | -1.01 / -0.99 | -5.0% | +0.06 | +0.12 (+0.28 / +0.30) | +0.6% |
| NFL / Spread / best / earliest_lookahead / edge>0.02 / 2022-2026 | 242 | -1.0% | -0.16 / -0.15 | -1.5% | +0.26 | +0.63 (+0.99 / +1.06) | +2.7% |
| NFL / Spread / best / earliest_lookahead / edge>0.04 / 2020-2026 | 159 | -3.8% | -0.49 / -0.56 | -4.6% | +0.00 | -0.05 (-0.09 / -0.10) | +2.5% |
| NFL / Spread / best / earliest_lookahead / edge>0.04 / 2022-2026 | 63 | +3.3% | +0.27 / +0.26 | +1.2% | +0.33 | +0.75 (+0.74 / +0.77) | +9.4% |
| NFL / Spread / best / earliest_lookahead / edge>0.06 / 2020-2026 | 58 | +7.2% | +0.56 / +0.51 | +5.4% | -0.18 | -0.47 (-0.42 / -0.44) | +7.1% |
| NFL / Spread / best / earliest_lookahead / edge>0.06 / 2022-2026 | 22 | +39.8% | +2.13 / +2.51 | +37.0% | +0.82 | +2.07 (+1.10 / +1.10) | +25.6% |
| NFL / Spread / consensus / earliest_lookahead / edge>0.02 / 2020-2026 | 209 | +0.0% | +0.00 / +0.00 | -0.5% | +0.22 | +0.71 (+1.11 / +1.05) | -3.0% |
| NFL / Spread / consensus / earliest_lookahead / edge>0.02 / 2022-2026 | 94 | +8.8% | +0.92 / +0.92 | +7.9% | +0.60 | +1.77 (+1.44 / +1.32) | -1.0% |
| NFL / Spread / consensus / earliest_lookahead / edge>0.04 / 2020-2026 | 53 | -8.0% | -0.61 / -0.59 | -10.1% | +0.01 | +0.25 (+0.26 / +0.25) | -3.9% |
| NFL / Spread / consensus / earliest_lookahead / edge>0.04 / 2022-2026 | 9 | +38.4% | +1.37 / +1.37 | +31.8% | +1.94 | +5.77 (+2.57 / +2.57) | +6.8% |
| NFL / Spread / consensus / earliest_lookahead / edge>0.06 / 2020-2026 | 11 | -30.0% | -1.03 / -1.09 | -42.7% | -0.23 | -0.42 (-0.18 / -0.19) | -5.2% |
| NFL / Spread / consensus / earliest_lookahead / edge>0.06 / 2022-2026 | 1 | +90.9% | — / — | — | +4.00 | +11.65 (— / —) | +17.7% |

### NFL probability accuracy

Positive values mean the model has a lower Brier score than the market.

| Test | Games | Brier improvement | t game / date |
|---|---:|---:|---:|
| NFL / Total / direction / brier_improvement_vs_open / 2020-2026 | 1879 | +0.00028 | +0.45 / +0.44 |
| NFL / Total / direction / brier_improvement_vs_close / 2020-2026 | 1879 | -0.00720 | -5.09 / -5.06 |
| NFL / Total / direction / brier_improvement_vs_open / 2022-2026 | 1337 | +0.00040 | +0.60 / +0.55 |
| NFL / Total / direction / brier_improvement_vs_close / 2022-2026 | 1337 | -0.00699 | -4.13 / -4.07 |
| NFL / Total / direction / brier_improvement_vs_open / 2020 | 260 | +0.00103 | +0.57 / +0.70 |
| NFL / Total / direction / brier_improvement_vs_close / 2020 | 260 | -0.00715 | -2.00 / -1.99 |
| NFL / Total / direction / brier_improvement_vs_open / 2021 | 282 | -0.00102 | -0.55 / -0.53 |
| NFL / Total / direction / brier_improvement_vs_close / 2021 | 282 | -0.00821 | -2.21 / -2.29 |
| NFL / Total / direction / brier_improvement_vs_open / 2022 | 278 | +0.00269 | +2.10 / +2.02 |
| NFL / Total / direction / brier_improvement_vs_close / 2022 | 278 | -0.00671 | -1.84 / -2.39 |
| NFL / Total / direction / brier_improvement_vs_open / 2023 | 278 | +0.00140 | +0.86 / +0.73 |
| NFL / Total / direction / brier_improvement_vs_close / 2023 | 278 | -0.00932 | -2.65 / -2.34 |
| NFL / Total / direction / brier_improvement_vs_open / 2024 | 275 | -0.00357 | -1.95 / -1.90 |
| NFL / Total / direction / brier_improvement_vs_close / 2024 | 275 | -0.00410 | -1.07 / -1.32 |
| NFL / Total / direction / brier_improvement_vs_open / 2025 | 278 | +0.00026 | +0.20 / +0.20 |
| NFL / Total / direction / brier_improvement_vs_close / 2025 | 278 | -0.00063 | -0.18 / -0.13 |
| NFL / Total / direction / brier_improvement_vs_open / 2026 | 228 | +0.00135 | +1.05 / +1.09 |
| NFL / Total / direction / brier_improvement_vs_close / 2026 | 228 | -0.01576 | -3.49 / -4.45 |
| NFL / Spread / direction / brier_improvement_vs_open / 2020-2026 | 1863 | -0.00082 | -1.08 / -1.11 |
| NFL / Spread / direction / brier_improvement_vs_close / 2020-2026 | 1863 | -0.00601 | -3.98 / -4.00 |
| NFL / Spread / direction / brier_improvement_vs_open / 2022-2026 | 1321 | -0.00031 | -0.36 / -0.36 |
| NFL / Spread / direction / brier_improvement_vs_close / 2022-2026 | 1321 | -0.00634 | -3.53 / -3.48 |
| NFL / Spread / direction / brier_improvement_vs_open / 2020 | 260 | -0.00110 | -0.72 / -0.79 |
| NFL / Spread / direction / brier_improvement_vs_close / 2020 | 260 | -0.00512 | -1.46 / -1.84 |
| NFL / Spread / direction / brier_improvement_vs_open / 2021 | 282 | -0.00293 | -1.12 / -1.23 |
| NFL / Spread / direction / brier_improvement_vs_close / 2021 | 282 | -0.00527 | -1.23 / -1.20 |
| NFL / Spread / direction / brier_improvement_vs_open / 2022 | 277 | +0.00099 | +0.55 / +0.52 |
| NFL / Spread / direction / brier_improvement_vs_close / 2022 | 277 | -0.00962 | -2.48 / -2.32 |
| NFL / Spread / direction / brier_improvement_vs_open / 2023 | 279 | +0.00139 | +0.74 / +0.75 |
| NFL / Spread / direction / brier_improvement_vs_close / 2023 | 279 | -0.00506 | -1.32 / -1.35 |
| NFL / Spread / direction / brier_improvement_vs_open / 2024 | 271 | -0.00426 | -1.86 / -1.95 |
| NFL / Spread / direction / brier_improvement_vs_close / 2024 | 271 | -0.00990 | -2.49 / -2.93 |
| NFL / Spread / direction / brier_improvement_vs_open / 2025 | 271 | +0.00035 | +0.20 / +0.21 |
| NFL / Spread / direction / brier_improvement_vs_close / 2025 | 271 | -0.00498 | -1.16 / -1.12 |
| NFL / Spread / direction / brier_improvement_vs_open / 2026 | 223 | -0.00006 | -0.03 / -0.03 |
| NFL / Spread / direction / brier_improvement_vs_close / 2026 | 223 | -0.00121 | -0.30 / -0.27 |

## Track 2 — Multi-sport opening-line efficiency

| Test | Bets | ROI | t game / date | ROI excl. top payout | Directional line CLV (pts) | De-vigged CLV (pp; t game / date) | EV at closing fair |
|---|---:|---:|---:|---:|---:|---:|---:|
| NBA / Total / outcome_model / best / edge>0.020 | 670 | +0.7% | +0.20 / +0.19 | +0.6% | +0.13 | +0.23 (+0.75 / +0.71) | +0.4% |
| NBA / Total / outcome_model / best / edge>0.040 | 362 | +1.9% | +0.37 / +0.34 | +1.6% | +0.20 | +0.35 (+0.83 / +0.80) | +1.6% |
| NBA / Total / outcome_model / best / edge>0.060 | 164 | -0.6% | -0.08 / -0.08 | -1.3% | +0.04 | -0.07 (-0.10 / -0.10) | +2.4% |
| NBA / Total / outcome_model / consensus / edge>0.020 | 355 | -3.7% | -0.74 / -0.72 | -4.0% | +0.59 | +1.21 (+2.80 / +2.79) | -2.4% |
| NBA / Total / outcome_model / consensus / edge>0.040 | 152 | -5.5% | -0.71 / -0.67 | -6.2% | +0.62 | +1.18 (+1.78 / +1.67) | -2.4% |
| NBA / Total / outcome_model / consensus / edge>0.060 | 64 | -2.9% | -0.25 / -0.25 | -4.5% | +0.83 | +1.57 (+1.36 / +1.29) | -1.4% |
| NBA / Spread / outcome_model / best / edge>0.020 | 782 | +5.2% | +1.50 / +1.38 | +5.0% | +0.11 | +0.39 (+1.64 / +1.64) | +0.8% |
| NBA / Spread / outcome_model / best / edge>0.040 | 464 | +6.5% | +1.46 / +1.38 | +6.2% | +0.06 | +0.23 (+0.73 / +0.72) | +0.9% |
| NBA / Spread / outcome_model / best / edge>0.060 | 261 | +9.8% | +1.64 / +1.66 | +9.3% | +0.05 | +0.24 (+0.57 / +0.57) | +1.5% |
| NBA / Spread / outcome_model / consensus / edge>0.020 | 465 | +3.2% | +0.73 / +0.69 | +3.0% | +0.21 | +0.71 (+2.29 / +2.36) | -3.1% |
| NBA / Spread / outcome_model / consensus / edge>0.040 | 272 | +6.5% | +1.13 / +1.15 | +6.1% | +0.15 | +0.53 (+1.36 / +1.36) | -3.4% |
| NBA / Spread / outcome_model / consensus / edge>0.060 | 132 | +3.6% | +0.43 / +0.46 | +2.8% | +0.20 | +0.77 (+1.24 / +1.21) | -3.0% |
| NBA / ML / outcome_model / best / edge>0.020 | 505 | +6.3% | +0.97 / +0.97 | +4.3% | — | +0.57 (+2.49 / +2.53) | +4.8% |
| NBA / ML / outcome_model / best / edge>0.040 | 194 | +12.7% | +1.20 / +1.15 | +9.8% | — | +0.30 (+0.76 / +0.68) | +4.1% |
| NBA / ML / outcome_model / best / edge>0.060 | 71 | +2.9% | +0.20 / +0.20 | -4.2% | — | +0.76 (+0.94 / +0.89) | +4.9% |
| NBA / ML / outcome_model / consensus / edge>0.020 | 157 | +3.7% | +0.43 / +0.42 | +0.2% | — | +0.65 (+1.40 / +1.39) | -3.4% |
| NBA / ML / outcome_model / consensus / edge>0.040 | 51 | +19.0% | +1.31 / +1.23 | +14.6% | — | +1.11 (+1.50 / +1.48) | -2.2% |
| NBA / ML / outcome_model / consensus / edge>0.060 | 19 | +14.6% | +0.60 / +0.56 | +6.9% | — | +1.11 (+0.91 / +0.94) | -1.3% |
| NHL / Total / outcome_model / best / edge>0.020 | 1569 | -5.1% | -2.17 / -2.21 | -5.2% | +0.01 | -0.33 (-3.09 / -2.83) | +1.2% |
| NHL / Total / outcome_model / best / edge>0.040 | 972 | -6.2% | -2.10 / -2.32 | -6.4% | +0.02 | -0.42 (-3.04 / -2.68) | +1.1% |
| NHL / Total / outcome_model / best / edge>0.060 | 532 | -9.7% | -2.44 / -2.44 | -10.0% | +0.00 | -0.94 (-4.93 / -4.57) | +0.0% |
| NHL / Total / outcome_model / consensus / edge>0.020 | 841 | -8.4% | -2.65 / -2.72 | -8.6% | +0.10 | +0.07 (+0.51 / +0.44) | -4.2% |
| NHL / Total / outcome_model / consensus / edge>0.040 | 487 | -10.3% | -2.47 / -2.44 | -10.6% | +0.09 | -0.13 (-0.69 / -0.61) | -4.6% |
| NHL / Total / outcome_model / consensus / edge>0.060 | 276 | -15.3% | -2.77 / -2.68 | -15.8% | +0.09 | -0.32 (-1.21 / -1.11) | -4.9% |
| NHL / Spread / outcome_model / best / edge>0.020 | 1241 | -4.1% | -1.62 / -1.53 | -4.2% | -0.23 | -1.25 (-11.30 / -10.76) | +2.2% |
| NHL / Spread / outcome_model / best / edge>0.040 | 684 | -6.4% | -1.86 / -1.70 | -6.7% | -0.32 | -1.71 (-10.89 / -10.51) | +3.0% |
| NHL / Spread / outcome_model / best / edge>0.060 | 341 | -0.7% | -0.14 / -0.12 | -1.3% | -0.41 | -2.18 (-8.71 / -8.65) | +3.5% |
| NHL / Spread / outcome_model / consensus / edge>0.020 | 386 | -17.0% | -3.08 / -2.97 | -17.7% | -0.23 | -1.60 (-7.96 / -7.35) | -8.2% |
| NHL / Spread / outcome_model / consensus / edge>0.040 | 138 | -29.0% | -3.27 / -3.31 | -30.9% | -0.39 | -2.41 (-6.66 / -6.66) | -9.7% |
| NHL / Spread / outcome_model / consensus / edge>0.060 | 37 | -22.7% | -1.39 / -1.31 | -29.1% | -0.57 | -3.26 (-4.63 / -4.85) | -11.7% |
| NHL / ML / outcome_model / best / edge>0.020 | 395 | +3.0% | +0.66 / +0.71 | +2.1% | — | -0.16 (-1.14 / -1.15) | -1.3% |
| NHL / ML / outcome_model / best / edge>0.040 | 49 | -3.0% | -0.23 / -0.25 | -7.4% | — | -0.40 (-0.86 / -0.90) | +0.1% |
| NHL / ML / outcome_model / best / edge>0.060 | 4 | -19.6% | -0.41 / -0.32 | -55.3% | — | -1.76 (-0.91 / -0.89) | -0.2% |
| NHL / ML / outcome_model / consensus / edge>0.020 | 79 | +8.4% | +0.86 / +0.90 | +6.5% | — | +0.21 (+0.49 / +0.49) | -3.7% |
| NHL / ML / outcome_model / consensus / edge>0.040 | 6 | +10.1% | +0.27 / +0.27 | -6.7% | — | -0.13 (-0.06 / -0.06) | -2.9% |
| NHL / ML / outcome_model / consensus / edge>0.060 | 1 | +87.7% | — / — | — | — | -6.74 (— / —) | -11.1% |
| NCAAF / Total / outcome_model / best / edge>0.020 | 195 | -1.9% | -0.28 / -0.38 | -2.4% | +0.17 | +0.35 (+0.51 / +0.26) | -3.6% |
| NCAAF / Total / outcome_model / best / edge>0.040 | 173 | -3.8% | -0.52 / -0.84 | -4.4% | +0.26 | +0.58 (+0.82 / +0.52) | -3.2% |
| NCAAF / Total / outcome_model / best / edge>0.060 | 155 | -6.2% | -0.80 / -1.25 | -6.9% | +0.27 | +0.61 (+0.82 / +0.57) | -3.2% |
| NCAAF / Total / outcome_model / consensus / edge>0.020 | 195 | -2.0% | -0.29 / -0.39 | -2.5% | +0.17 | +0.35 (+0.51 / +0.26) | -3.8% |
| NCAAF / Total / outcome_model / consensus / edge>0.040 | 170 | -3.3% | -0.44 / -0.75 | -3.9% | +0.23 | +0.52 (+0.72 / +0.46) | -3.5% |
| NCAAF / Total / outcome_model / consensus / edge>0.060 | 153 | -5.0% | -0.65 / -1.08 | -5.7% | +0.24 | +0.54 (+0.71 / +0.50) | -3.5% |
| NCAAF / Spread / outcome_model / best / edge>0.020 | 177 | -11.1% | -1.53 / -2.40 | -11.7% | -0.24 | -0.63 (-0.97 / -0.55) | -5.2% |
| NCAAF / Spread / outcome_model / best / edge>0.040 | 151 | -9.8% | -1.25 / -1.45 | -10.5% | -0.28 | -0.77 (-1.06 / -0.60) | -5.4% |
| NCAAF / Spread / outcome_model / best / edge>0.060 | 135 | -6.2% | -0.75 / -0.98 | -7.0% | -0.26 | -0.74 (-0.97 / -0.58) | -5.4% |
| NCAAF / Spread / outcome_model / consensus / edge>0.020 | 176 | -12.0% | -1.66 / -2.60 | -12.6% | -0.23 | -0.61 (-0.93 / -0.53) | -5.7% |
| NCAAF / Spread / outcome_model / consensus / edge>0.040 | 149 | -10.1% | -1.29 / -1.50 | -10.9% | -0.30 | -0.80 (-1.08 / -0.62) | -6.0% |
| NCAAF / Spread / outcome_model / consensus / edge>0.060 | 133 | -5.1% | -0.61 / -0.74 | -5.8% | -0.28 | -0.77 (-0.99 / -0.60) | -6.0% |
| NCAAF / ML / outcome_model / best / edge>0.020 | 179 | -5.9% | -0.64 / -0.65 | -9.4% | — | -0.23 (-0.36 / -0.46) | -4.5% |
| NCAAF / ML / outcome_model / best / edge>0.040 | 158 | -2.9% | -0.28 / -0.36 | -6.7% | — | -0.04 (-0.05 / -0.07) | -4.1% |
| NCAAF / ML / outcome_model / best / edge>0.060 | 136 | -4.9% | -0.45 / -0.55 | -9.4% | — | +0.26 (+0.38 / +0.44) | -4.5% |
| NCAAF / ML / outcome_model / consensus / edge>0.020 | 178 | -5.9% | -0.63 / -0.65 | -9.3% | — | -0.27 (-0.42 / -0.57) | -5.3% |
| NCAAF / ML / outcome_model / consensus / edge>0.040 | 157 | -4.5% | -0.44 / -0.54 | -8.3% | — | -0.04 (-0.06 / -0.08) | -4.8% |
| NCAAF / ML / outcome_model / consensus / edge>0.060 | 135 | -4.7% | -0.44 / -0.53 | -9.2% | — | +0.28 (+0.42 / +0.48) | -5.2% |
| NCAAB / Total / outcome_model / best / edge>0.020 | 643 | -4.2% | -1.10 / -1.13 | -4.3% | +0.37 | +0.82 (+4.01 / +3.11) | -0.3% |
| NCAAB / Total / outcome_model / best / edge>0.040 | 255 | -5.6% | -0.93 / -1.01 | -6.0% | +0.55 | +1.20 (+3.43 / +2.63) | +1.4% |
| NCAAB / Total / outcome_model / best / edge>0.060 | 87 | -14.0% | -1.36 / -1.24 | -15.4% | +0.72 | +1.54 (+2.11 / +1.59) | +3.8% |
| NCAAB / Total / outcome_model / consensus / edge>0.020 | 432 | -4.1% | -0.89 / -0.95 | -4.3% | +0.68 | +1.61 (+6.82 / +5.67) | -1.5% |
| NCAAB / Total / outcome_model / consensus / edge>0.040 | 152 | -15.5% | -2.03 / -2.04 | -16.3% | +0.95 | +2.26 (+5.21 / +4.89) | -0.3% |
| NCAAB / Total / outcome_model / consensus / edge>0.060 | 50 | -16.3% | -1.21 / -1.23 | -18.6% | +0.65 | +1.58 (+1.92 / +1.45) | -1.5% |
| NCAAB / Spread / outcome_model / best / edge>0.020 | 861 | -3.6% | -1.09 / -1.23 | -3.7% | +0.04 | +0.16 (+0.97 / +0.93) | -1.4% |
| NCAAB / Spread / outcome_model / best / edge>0.040 | 414 | -3.5% | -0.75 / -0.74 | -3.8% | +0.06 | +0.23 (+0.96 / +1.16) | -0.7% |
| NCAAB / Spread / outcome_model / best / edge>0.060 | 176 | +4.5% | +0.63 / +0.67 | +3.9% | +0.23 | +0.85 (+2.21 / +2.41) | +1.4% |
| NCAAB / Spread / outcome_model / consensus / edge>0.020 | 583 | -5.6% | -1.44 / -1.60 | -5.8% | +0.09 | +0.30 (+1.43 / +1.41) | -3.9% |
| NCAAB / Spread / outcome_model / consensus / edge>0.040 | 257 | -13.3% | -2.26 / -2.07 | -13.7% | +0.12 | +0.44 (+1.42 / +1.96) | -3.7% |
| NCAAB / Spread / outcome_model / consensus / edge>0.060 | 114 | -0.2% | -0.03 / -0.03 | -1.1% | +0.33 | +1.17 (+2.33 / +2.39) | -2.2% |
| NCAAB / ML / outcome_model / best / edge>0.020 | 539 | -6.6% | -1.56 / -1.80 | -8.7% | — | +0.93 (+5.40 / +4.89) | -1.3% |
| NCAAB / ML / outcome_model / best / edge>0.040 | 211 | -2.4% | -0.30 / -0.36 | -7.6% | — | +1.46 (+4.79 / +5.48) | +0.8% |
| NCAAB / ML / outcome_model / best / edge>0.060 | 88 | -1.5% | -0.16 / -0.17 | -4.3% | — | +1.59 (+4.00 / +4.03) | -0.3% |
| NCAAB / ML / outcome_model / consensus / edge>0.020 | 431 | -10.8% | -2.26 / -2.43 | -13.4% | — | +1.02 (+5.15 / +4.93) | -2.2% |
| NCAAB / ML / outcome_model / consensus / edge>0.040 | 154 | +3.3% | +0.33 / +0.41 | -3.9% | — | +2.03 (+5.59 / +6.28) | +1.0% |
| NCAAB / ML / outcome_model / consensus / edge>0.060 | 66 | +5.3% | +0.47 / +0.49 | +1.9% | — | +1.79 (+3.74 / +4.06) | -2.0% |
| MLB / Total / untimestamped_archive / edge>0.020 | 296 | +3.8% | +0.70 / +0.64 | +3.4% | — | — (— / —) | — |
| MLB / Total / untimestamped_archive / edge>0.040 | 81 | +1.3% | +0.13 / +0.12 | +0.1% | — | — (— / —) | — |
| MLB / Total / untimestamped_archive / edge>0.060 | 22 | -8.6% | -0.45 / -0.41 | -13.8% | — | — (— / —) | — |
| NBA / Total / clv_model / best / edge>0.005 | 759 | -3.5% | -0.98 / -0.95 | -3.6% | +0.17 | +0.31 (+1.17 / +1.14) | +1.3% |
| NBA / Total / clv_model / best / edge>0.010 | 615 | +1.3% | +0.34 / +0.32 | +1.2% | +0.23 | +0.44 (+1.42 / +1.37) | +1.9% |
| NBA / Total / clv_model / best / edge>0.020 | 336 | +1.8% | +0.34 / +0.30 | +1.5% | +0.15 | +0.24 (+0.53 / +0.55) | +3.0% |
| NBA / Total / clv_model / consensus / edge>0.005 | 212 | +1.6% | +0.24 / +0.24 | +1.1% | +1.29 | +2.71 (+4.84 / +4.42) | +0.6% |
| NBA / Total / clv_model / consensus / edge>0.010 | 138 | -3.2% | -0.40 / -0.37 | -4.0% | +1.44 | +3.01 (+4.16 / +3.91) | +1.2% |
| NBA / Total / clv_model / consensus / edge>0.020 | 47 | +9.9% | +0.71 / +0.66 | +8.0% | +2.51 | +5.29 (+4.00 / +3.92) | +5.6% |
| NBA / Spread / clv_model / best / edge>0.005 | 535 | -2.0% | -0.49 / -0.54 | -2.2% | -0.09 | -0.22 (-0.74 / -0.64) | +2.3% |
| NBA / Spread / clv_model / best / edge>0.010 | 394 | +4.4% | +0.91 / +1.07 | +4.1% | -0.21 | -0.60 (-1.67 / -1.50) | +2.7% |
| NBA / Spread / clv_model / best / edge>0.020 | 214 | +3.1% | +0.48 / +0.50 | +2.6% | -0.32 | -0.96 (-1.93 / -1.84) | +4.5% |
| NBA / Spread / clv_model / consensus / edge>0.005 | 32 | +14.5% | +0.85 / +0.92 | +11.4% | +1.28 | +4.10 (+2.61 / +2.67) | +4.3% |
| NBA / Spread / clv_model / consensus / edge>0.010 | 13 | +49.1% | +2.08 / +2.27 | +44.0% | +2.46 | +7.97 (+2.62 / +2.64) | +11.9% |
| NBA / Spread / clv_model / consensus / edge>0.020 | 2 | -3.3% | — / — | -100.0% | +0.50 | +1.60 (— / —) | +0.1% |
| NHL / Total / clv_model / best / edge>0.005 | 1699 | +1.1% | +0.47 / +0.47 | +1.0% | -0.05 | +0.05 (+0.53 / +0.46) | +6.2% |
| NHL / Total / clv_model / best / edge>0.010 | 1577 | +2.3% | +0.96 / +0.95 | +2.2% | -0.05 | +0.01 (+0.14 / +0.13) | +6.7% |
| NHL / Total / clv_model / best / edge>0.020 | 1299 | +1.4% | +0.55 / +0.54 | +1.3% | -0.07 | -0.10 (-0.89 / -0.82) | +7.5% |
| NHL / Total / clv_model / consensus / edge>0.005 | 223 | -6.0% | -0.98 / -0.92 | -6.5% | +0.36 | +4.06 (+14.37 / +14.94) | +3.3% |
| NHL / Total / clv_model / consensus / edge>0.010 | 127 | +5.1% | +0.64 / +0.62 | +4.2% | +0.41 | +4.83 (+12.55 / +12.45) | +4.8% |
| NHL / Total / clv_model / consensus / edge>0.020 | 25 | +2.7% | +0.15 / +0.14 | -1.9% | +0.46 | +6.29 (+6.79 / +6.91) | +7.5% |
| NHL / Spread / clv_model / best / edge>0.005 | 1539 | -0.0% | -0.01 / -0.01 | -0.2% | -0.23 | -0.84 (-8.11 / -7.93) | +4.4% |
| NHL / Spread / clv_model / best / edge>0.010 | 1367 | +1.7% | +0.69 / +0.67 | +1.5% | -0.26 | -0.92 (-8.19 / -8.16) | +4.9% |
| NHL / Spread / clv_model / best / edge>0.020 | 990 | +3.7% | +1.30 / +1.26 | +3.5% | -0.33 | -1.11 (-8.02 / -7.84) | +5.8% |
| NHL / Spread / clv_model / consensus / edge>0.005 | 22 | +30.2% | +1.26 / +1.26 | +21.6% | +0.41 | +3.83 (+3.94 / +4.89) | +4.2% |
| NHL / Spread / clv_model / consensus / edge>0.010 | 8 | +38.6% | +1.23 / +1.23 | +27.0% | +0.75 | +5.47 (+3.85 / +3.85) | +7.1% |
| NHL / Spread / clv_model / consensus / edge>0.020 | 0 | — | — | — | — | — | — |

MLB had no usable timestamped opening-and-closing archive. Its recorded multi-book prices are reported only as an untimestamped diagnostic and cannot establish opening-to-closing CLV. NCAAB is shadow-only.

## Track 3 — Cross-book opener dispersion

Sharp reference is Pinnacle when present, otherwise the median of Circa, Bookmaker, BetOnline, and lowvig. Soft books are compared at the exact same opening timestamp.

| Sport / market | Multi-book games | Games with sharp reference | Pinnacle games | Mean line range | Mean same-line fair range (pp) |
|---|---:|---:|---:|---:|---:|
| NFL / Total | 1902 | 1311 | 596 | +1.01 | +0.70 |
| NFL / Spread | 1904 | 1300 | 549 | +1.05 | +1.12 |
| NFL / ML | 785 | 167 | 163 | +0.00 | +3.15 |
| NBA / Total | 2539 | 1268 | 150 | +1.23 | +0.50 |
| NBA / Spread | 2543 | 1246 | 157 | +0.99 | +0.72 |
| NBA / ML | 2540 | 159 | 153 | +0.00 | +3.35 |
| NHL / Total | 3235 | 1934 | 1137 | +0.55 | +3.22 |
| NHL / Spread | 3235 | 1163 | 1136 | +1.19 | +2.36 |
| NHL / ML | 3235 | 1915 | 1139 | +0.00 | +2.43 |
| NCAAF / Total | 23 | 23 | 23 | +0.78 | +1.07 |
| NCAAF / Spread | 23 | 23 | 23 | +1.17 | +1.36 |
| NCAAF / ML | 23 | 23 | 23 | +0.00 | +2.72 |
| NCAAB / Total | 3923 | 3520 | 550 | +0.58 | +0.24 |
| NCAAB / Spread | 3926 | 3369 | 548 | +0.42 | +0.34 |
| NCAAB / ML | 3732 | 215 | 193 | +0.00 | +2.73 |

| Test | Bets | ROI | t game / date | ROI excl. top payout | Directional line CLV (pts) | De-vigged CLV (pp; t game / date) | EV at closing fair |
|---|---:|---:|---:|---:|---:|---:|---:|
| NFL / Total / sharp_vs_soft / price>=0.02 | 61 | +13.0% | +1.07 / +1.04 | +11.6% | +1.44 | +4.29 (+5.01 / +4.86) | +3.7% |
| NFL / Total / sharp_vs_soft / price>=0.03 | 26 | +17.8% | +0.95 / +1.05 | +14.7% | +1.52 | +4.42 (+3.09 / +2.76) | +3.9% |
| NFL / Total / sharp_vs_soft / price>=0.04 | 8 | +19.9% | +0.57 / +0.71 | +9.1% | +2.62 | +7.75 (+4.68 / +5.40) | +10.3% |
| NFL / Total / sharp_vs_soft / line>=1.00 | 412 | +1.7% | +0.37 / +0.37 | +1.5% | +1.80 | +2.70 (+9.39 / +8.28) | +0.5% |
| NFL / Total / sharp_vs_soft / line>=1.50 | 108 | +2.7% | +0.33 / +0.31 | +1.9% | +4.25 | +3.17 (+5.78 / +5.69) | +1.1% |
| NFL / Total / sharp_vs_soft / walk_forward_selected | 166 | +9.3% | +1.26 / +1.26 | +8.7% | +1.35 | +3.88 (+8.83 / +8.69) | +2.8% |
| NFL / Spread / sharp_vs_soft / price>=0.02 | 52 | -9.7% | -0.73 / -0.75 | -11.9% | +1.44 | +4.22 (+4.29 / +4.49) | +3.5% |
| NFL / Spread / sharp_vs_soft / price>=0.03 | 31 | -7.4% | -0.42 / -0.40 | -11.2% | +1.65 | +4.70 (+3.10 / +3.08) | +4.4% |
| NFL / Spread / sharp_vs_soft / price>=0.04 | 10 | +13.7% | +0.44 / +0.39 | +4.8% | +3.15 | +8.55 (+3.68 / +3.77) | +11.6% |
| NFL / Spread / sharp_vs_soft / line>=1.00 | 308 | -2.8% | -0.53 / -0.54 | -3.1% | +0.94 | +1.38 (+3.76 / +3.81) | -2.0% |
| NFL / Spread / sharp_vs_soft / line>=1.50 | 101 | -2.8% | -0.30 / -0.29 | -3.7% | +2.24 | +2.96 (+4.28 / +4.84) | +1.1% |
| NFL / Spread / sharp_vs_soft / walk_forward_selected | 154 | -3.0% | -0.39 / -0.45 | -3.6% | +0.89 | +2.11 (+3.86 / +4.22) | -0.6% |
| NFL / ML / sharp_vs_soft / price>=0.02 | 3 | -100.0% | — / — | -100.0% | — | -4.90 (-1.75 / -1.75) | -23.4% |
| NFL / ML / sharp_vs_soft / price>=0.03 | 0 | — | — | — | — | — | — |
| NFL / ML / sharp_vs_soft / price>=0.04 | 0 | — | — | — | — | — | — |
| NFL / ML / sharp_vs_soft / walk_forward_selected | 0 | — | — | — | — | — | — |
| NBA / Total / sharp_vs_soft / price>=0.02 | 119 | +9.1% | +1.05 / +1.06 | +8.4% | +1.87 | +4.01 (+5.35 / +5.41) | +3.1% |
| NBA / Total / sharp_vs_soft / price>=0.03 | 53 | +26.2% | +2.09 / +2.25 | +24.9% | +1.95 | +4.20 (+3.51 / +3.32) | +3.4% |
| NBA / Total / sharp_vs_soft / price>=0.04 | 21 | +0.2% | +0.01 / +0.01 | -4.5% | +2.38 | +5.19 (+3.50 / +3.42) | +5.3% |
| NBA / Total / sharp_vs_soft / line>=1.00 | 637 | +0.6% | +0.16 / +0.16 | +0.4% | +1.16 | +2.42 (+9.05 / +9.64) | +0.0% |
| NBA / Total / sharp_vs_soft / line>=1.50 | 310 | +4.6% | +0.86 / +0.85 | +4.3% | +1.56 | +3.23 (+7.93 / +8.33) | +1.6% |
| NBA / Total / sharp_vs_soft / walk_forward_selected | 57 | +24.0% | +1.97 / +2.02 | +22.7% | +2.39 | +5.05 (+4.50 / +4.85) | +5.0% |
| NBA / Spread / sharp_vs_soft / price>=0.02 | 72 | +18.9% | +1.73 / +1.78 | +17.7% | +1.26 | +3.94 (+5.12 / +4.95) | +2.9% |
| NBA / Spread / sharp_vs_soft / price>=0.03 | 42 | +22.3% | +1.56 / +1.66 | +20.3% | +1.62 | +5.09 (+4.98 / +4.90) | +5.1% |
| NBA / Spread / sharp_vs_soft / price>=0.04 | 25 | -0.8% | -0.04 / -0.05 | -5.1% | +1.40 | +4.39 (+2.94 / +2.92) | +3.8% |
| NBA / Spread / sharp_vs_soft / line>=1.00 | 321 | +9.8% | +1.87 / +1.82 | +9.5% | +0.82 | +2.51 (+7.56 / +7.91) | +0.2% |
| NBA / Spread / sharp_vs_soft / line>=1.50 | 79 | +15.0% | +1.43 / +1.45 | +13.9% | +1.15 | +3.31 (+4.66 / +4.84) | +1.7% |
| NBA / Spread / sharp_vs_soft / walk_forward_selected | 193 | +7.8% | +1.15 / +1.13 | +7.3% | +0.92 | +2.82 (+6.24 / +6.73) | +0.8% |
| NBA / ML / sharp_vs_soft / price>=0.02 | 3 | +13.3% | +0.12 / +0.12 | -100.0% | — | +4.73 (+7.34 / +7.34) | +8.7% |
| NBA / ML / sharp_vs_soft / price>=0.03 | 2 | +70.0% | — / — | -100.0% | — | +4.81 (— / —) | +9.4% |
| NBA / ML / sharp_vs_soft / price>=0.04 | 2 | +70.0% | — / — | -100.0% | — | +4.81 (— / —) | +9.4% |
| NBA / ML / sharp_vs_soft / walk_forward_selected | 0 | — | — | — | — | — | — |
| NHL / Total / sharp_vs_soft / price>=0.02 | 359 | +10.7% | +2.35 / +2.35 | +10.5% | +0.46 | +5.02 (+24.16 / +24.04) | +4.4% |
| NHL / Total / sharp_vs_soft / price>=0.03 | 116 | +14.2% | +1.78 / +1.92 | +13.5% | +0.50 | +5.92 (+14.93 / +15.75) | +6.1% |
| NHL / Total / sharp_vs_soft / price>=0.04 | 46 | +16.9% | +1.33 / +1.56 | +15.2% | +0.52 | +5.86 (+10.28 / +11.82) | +6.0% |
| NHL / Total / sharp_vs_soft / line>=1.00 | 22 | +41.9% | +2.86 / +2.62 | +39.9% | +0.61 | +4.80 (+6.77 / +6.34) | +3.7% |
| NHL / Total / sharp_vs_soft / line>=1.50 | 0 | — | — | — | — | — | — |
| NHL / Total / sharp_vs_soft / walk_forward_selected | 78 | +10.6% | +1.08 / +1.18 | +9.5% | +0.50 | +5.65 (+11.23 / +12.21) | +5.5% |
| NHL / Spread / sharp_vs_soft / price>=0.02 | 98 | -8.1% | -1.21 / -1.24 | -8.9% | +1.81 | +6.00 (+11.05 / +11.14) | +3.8% |
| NHL / Spread / sharp_vs_soft / price>=0.03 | 95 | -8.0% | -1.18 / -1.23 | -8.9% | +1.88 | +6.17 (+11.16 / +11.08) | +4.0% |
| NHL / Spread / sharp_vs_soft / price>=0.04 | 81 | -9.6% | -1.31 / -1.37 | -10.7% | +1.95 | +6.61 (+11.27 / +11.13) | +4.6% |
| NHL / Spread / sharp_vs_soft / line>=1.00 | 104 | -5.3% | -0.81 / -0.84 | -6.1% | +1.71 | +5.71 (+10.88 / +10.90) | +3.4% |
| NHL / Spread / sharp_vs_soft / line>=1.50 | 92 | -7.7% | -1.14 / -1.18 | -8.2% | +1.88 | +6.07 (+10.75 / +10.79) | +3.7% |
| NHL / Spread / sharp_vs_soft / walk_forward_selected | 71 | -12.3% | -1.54 / -1.60 | -13.5% | +1.88 | +5.71 (+9.57 / +9.96) | +3.4% |
| NHL / ML / sharp_vs_soft / price>=0.02 | 3 | +75.0% | +0.80 / +0.80 | +2.5% | — | +2.64 (+3.02 / +3.02) | +3.0% |
| NHL / ML / sharp_vs_soft / price>=0.03 | 0 | — | — | — | — | — | — |
| NHL / ML / sharp_vs_soft / price>=0.04 | 0 | — | — | — | — | — | — |
| NHL / ML / sharp_vs_soft / walk_forward_selected | 0 | — | — | — | — | — | — |
| NCAAF / Total / sharp_vs_soft / price>=0.02 | 0 | — | — | — | — | — | — |
| NCAAF / Total / sharp_vs_soft / price>=0.03 | 0 | — | — | — | — | — | — |
| NCAAF / Total / sharp_vs_soft / price>=0.04 | 0 | — | — | — | — | — | — |
| NCAAF / Total / sharp_vs_soft / line>=1.00 | 6 | -5.8% | -0.14 / -0.14 | -25.3% | +0.17 | -0.20 (-0.07 / -0.07) | -5.3% |
| NCAAF / Total / sharp_vs_soft / line>=1.50 | 0 | — | — | — | — | — | — |
| NCAAF / Total / sharp_vs_soft / walk_forward_selected | 0 | — | — | — | — | — | — |
| NCAAF / Spread / sharp_vs_soft / price>=0.02 | 0 | — | — | — | — | — | — |
| NCAAF / Spread / sharp_vs_soft / price>=0.03 | 0 | — | — | — | — | — | — |
| NCAAF / Spread / sharp_vs_soft / price>=0.04 | 0 | — | — | — | — | — | — |
| NCAAF / Spread / sharp_vs_soft / line>=1.00 | 8 | -8.1% | -0.23 / -0.23 | -22.0% | +4.56 | +9.91 (+3.56 / +3.23) | +13.5% |
| NCAAF / Spread / sharp_vs_soft / line>=1.50 | 4 | -10.4% | -0.20 / -0.20 | -41.4% | +6.25 | +13.24 (+3.52 / +3.52) | +19.6% |
| NCAAF / Spread / sharp_vs_soft / walk_forward_selected | 0 | — | — | — | — | — | — |
| NCAAF / ML / sharp_vs_soft / price>=0.02 | 0 | — | — | — | — | — | — |
| NCAAF / ML / sharp_vs_soft / price>=0.03 | 0 | — | — | — | — | — | — |
| NCAAF / ML / sharp_vs_soft / price>=0.04 | 0 | — | — | — | — | — | — |
| NCAAF / ML / sharp_vs_soft / walk_forward_selected | 0 | — | — | — | — | — | — |
| NCAAB / Total / sharp_vs_soft / price>=0.02 | 166 | -4.6% | -0.62 / -0.57 | -5.2% | +1.97 | +4.88 (+11.31 / +11.00) | +4.8% |
| NCAAB / Total / sharp_vs_soft / price>=0.03 | 71 | -0.8% | -0.07 / -0.07 | -2.2% | +2.77 | +6.73 (+9.30 / +9.48) | +8.3% |
| NCAAB / Total / sharp_vs_soft / price>=0.04 | 45 | +5.6% | +0.40 / +0.33 | +3.6% | +3.59 | +8.71 (+9.53 / +10.06) | +12.0% |
| NCAAB / Total / sharp_vs_soft / line>=1.00 | 848 | -3.1% | -0.95 / -0.90 | -3.2% | +0.97 | +2.15 (+12.18 / +9.55) | -0.5% |
| NCAAB / Total / sharp_vs_soft / line>=1.50 | 396 | -9.2% | -1.92 / -1.79 | -9.4% | +1.35 | +3.09 (+11.22 / +10.22) | +1.3% |
| NCAAB / Total / sharp_vs_soft / walk_forward_selected | 58 | -8.1% | -0.64 / -0.71 | -9.9% | +2.18 | +5.37 (+7.59 / +7.48) | +5.7% |
| NCAAB / Spread / sharp_vs_soft / price>=0.02 | 117 | +1.7% | +0.19 / +0.19 | +0.8% | +1.55 | +4.27 (+5.52 / +6.33) | +3.5% |
| NCAAB / Spread / sharp_vs_soft / price>=0.03 | 80 | +13.6% | +1.30 / +1.44 | +12.5% | +1.88 | +5.06 (+5.01 / +5.47) | +4.9% |
| NCAAB / Spread / sharp_vs_soft / price>=0.04 | 50 | +12.9% | +0.98 / +1.04 | +11.1% | +2.73 | +7.06 (+5.07 / +5.38) | +8.7% |
| NCAAB / Spread / sharp_vs_soft / line>=1.00 | 455 | -2.4% | -0.54 / -0.56 | -2.6% | +0.98 | +2.54 (+8.70 / +8.07) | +0.1% |
| NCAAB / Spread / sharp_vs_soft / line>=1.50 | 137 | +2.3% | +0.29 / +0.28 | +1.6% | +1.58 | +3.89 (+5.66 / +5.91) | +2.7% |
| NCAAB / Spread / sharp_vs_soft / walk_forward_selected | 34 | -0.7% | -0.05 / -0.06 | -3.6% | +2.99 | +7.23 (+4.72 / +4.75) | +9.0% |
| NCAAB / ML / sharp_vs_soft / price>=0.02 | 15 | -68.6% | -2.89 / -2.01 | -90.6% | — | +2.21 (+6.43 / +3.70) | +16.9% |
| NCAAB / ML / sharp_vs_soft / price>=0.03 | 2 | -100.0% | — / — | -100.0% | — | +2.17 (— / —) | +37.6% |
| NCAAB / ML / sharp_vs_soft / price>=0.04 | 0 | — | — | — | — | — | — |
| NCAAB / ML / sharp_vs_soft / walk_forward_selected | 0 | — | — | — | — | — | — |
| MLB / Total / sharp_vs_soft / price>=0.02 | 0 | — | — | — | — | — | — |
| MLB / Total / sharp_vs_soft / price>=0.03 | 0 | — | — | — | — | — | — |
| MLB / Total / sharp_vs_soft / price>=0.04 | 0 | — | — | — | — | — | — |
| MLB / Total / sharp_vs_soft / line>=1.00 | 0 | — | — | — | — | — | — |
| MLB / Total / sharp_vs_soft / line>=1.50 | 0 | — | — | — | — | — | — |
| MLB / Spread / sharp_vs_soft / price>=0.02 | 0 | — | — | — | — | — | — |
| MLB / Spread / sharp_vs_soft / price>=0.03 | 0 | — | — | — | — | — | — |
| MLB / Spread / sharp_vs_soft / price>=0.04 | 0 | — | — | — | — | — | — |
| MLB / Spread / sharp_vs_soft / line>=1.00 | 0 | — | — | — | — | — | — |
| MLB / Spread / sharp_vs_soft / line>=1.50 | 0 | — | — | — | — | — | — |
| MLB / ML / sharp_vs_soft / price>=0.02 | 0 | — | — | — | — | — | — |
| MLB / ML / sharp_vs_soft / price>=0.03 | 0 | — | — | — | — | — | — |
| MLB / ML / sharp_vs_soft / price>=0.04 | 0 | — | — | — | — | — | — |
| CORE5 / Total / sharp_vs_soft / price>=0.02 | 539 | +10.6% | +2.76 / +2.72 | +10.5% | +0.89 | +4.71 (+19.73 / +19.82) | +4.0% |
| CORE5 / Total / sharp_vs_soft / price>=0.03 | 195 | +17.9% | +2.84 / +2.94 | +17.5% | +1.04 | +5.24 (+11.61 / +11.16) | +5.1% |
| CORE5 / Total / sharp_vs_soft / price>=0.04 | 75 | +12.6% | +1.21 / +1.36 | +11.5% | +1.25 | +5.88 (+10.50 / +10.58) | +6.3% |
| CORE5 / Total / sharp_vs_soft / line>=1.00 | 1077 | +1.8% | +0.64 / +0.63 | +1.7% | +1.39 | +2.56 (+13.21 / +12.82) | +0.2% |
| CORE5 / Total / sharp_vs_soft / line>=1.50 | 418 | +4.1% | +0.91 / +0.88 | +3.9% | +2.26 | +3.22 (+9.65 / +9.89) | +1.4% |
| CORE5 / Spread / sharp_vs_soft / price>=0.02 | 222 | +0.3% | +0.05 / +0.05 | -0.2% | +1.54 | +4.88 (+11.55 / +11.42) | +3.4% |
| CORE5 / Spread / sharp_vs_soft / price>=0.03 | 168 | -0.3% | -0.05 / -0.05 | -1.0% | +1.76 | +5.60 (+11.29 / +11.16) | +4.3% |
| CORE5 / Spread / sharp_vs_soft / price>=0.04 | 116 | -5.7% | -0.81 / -0.82 | -6.6% | +1.93 | +6.29 (+11.04 / +11.01) | +5.1% |
| CORE5 / Spread / sharp_vs_soft / line>=1.00 | 741 | +2.2% | +0.67 / +0.67 | +2.1% | +1.03 | +2.54 (+10.95 / +11.09) | -0.2% |
| CORE5 / Spread / sharp_vs_soft / line>=1.50 | 276 | +0.6% | +0.12 / +0.11 | +0.2% | +1.87 | +4.21 (+10.67 / +11.19) | +2.4% |
| CORE5 / ML / sharp_vs_soft / price>=0.02 | 9 | -3.9% | -0.08 / -0.08 | -34.4% | — | +0.82 (+0.48 / +0.48) | -3.9% |
| CORE5 / ML / sharp_vs_soft / price>=0.03 | 2 | +70.0% | — / — | -100.0% | — | +4.81 (— / —) | +9.4% |
| CORE5 / ML / sharp_vs_soft / price>=0.04 | 2 | +70.0% | — / — | -100.0% | — | +4.81 (— / —) | +9.4% |

Pinnacle-only, Bovada-only, and individual soft-book results are included in the full ledger.

## Track 4 — Early Kalshi versus sportsbook openers

Each test requires sportsbook opening time ≤ Kalshi quote time < AFL-13 canonical tipoff. Edges are measured after the Kalshi taker fee of 0.07 × p × (1 − p). One bet is taken per game and market, at the first time the rule triggers.

| Sport | Reference | Joined quote rows | Games | Exact-line rows | Timing violations |
|---|---|---:|---:|---:|---:|
| NBA | sharp | 70114 | 117 | 1282 | 0 |
| NBA | consensus | 131160 | 178 | 4540 | 0 |
| NFL | sharp | 0 | 0 | 0 | 0 |
| NFL | consensus | 0 | 0 | 0 | 0 |
| NHL | sharp | 34746 | 277 | 3818 | 0 |
| NHL | consensus | 54856 | 323 | 9298 | 0 |
| NCAAF | sharp | 0 | 0 | 0 | 0 |
| NCAAF | consensus | 0 | 0 | 0 | 0 |
| MLB | sharp | 0 | 0 | 0 | 0 |
| MLB | consensus | 0 | 0 | 0 | 0 |
| NCAAB | sharp | 74486 | 104 | 830 | 0 |
| NCAAB | consensus | 83058 | 108 | 3464 | 0 |

| Test | Bets | ROI | t game / date | ROI excl. top payout | Directional line CLV (pts) | De-vigged CLV (pp; t game / date) | EV at closing fair |
|---|---:|---:|---:|---:|---:|---:|---:|
| NBA / Total / kalshi_vs_sharp / all_translated / net_edge>=0.02 | 76 | -7.8% | -0.46 / -0.45 | -18.0% | -2.42 | -4.98 (-12.96 / -11.76) | -2.1% |
| NBA / Total / kalshi_vs_sharp / all_translated / net_edge>=0.03 | 53 | +1.9% | +0.09 / +0.09 | -12.6% | -2.78 | -5.89 (-12.60 / -12.65) | -2.2% |
| NBA / Total / kalshi_vs_sharp / exact_line / net_edge>=0.02 | 17 | +5.5% | +0.19 / +0.22 | -5.0% | -3.03 | -6.64 (-7.94 / -7.84) | -5.6% |
| NBA / Total / kalshi_vs_sharp / exact_line / net_edge>=0.03 | 12 | +0.1% | +0.00 / +0.00 | -15.7% | -3.54 | -7.71 (-8.41 / -8.75) | -4.9% |
| NBA / Spread / kalshi_vs_sharp / all_translated / net_edge>=0.02 | 103 | -6.8% | -0.99 / -0.94 | -8.3% | -0.63 | -1.75 (-5.88 / -5.41) | +2.2% |
| NBA / Spread / kalshi_vs_sharp / all_translated / net_edge>=0.03 | 77 | -12.9% | -1.44 / -1.48 | -14.9% | -0.82 | -2.48 (-5.95 / -6.76) | +2.6% |
| NBA / Spread / kalshi_vs_sharp / exact_line / net_edge>=0.02 | 26 | -17.5% | -0.84 / -0.90 | -23.1% | -1.50 | -4.82 (-5.36 / -6.49) | -2.9% |
| NBA / Spread / kalshi_vs_sharp / exact_line / net_edge>=0.03 | 18 | -15.7% | -0.61 / -0.58 | -23.9% | -1.77 | -5.55 (-5.81 / -6.05) | -3.1% |
| NBA / ML / kalshi_vs_sharp / all_translated / net_edge>=0.02 | 2 | -100.0% | — / — | -100.0% | — | -0.89 (— / —) | +3.5% |
| NBA / ML / kalshi_vs_sharp / all_translated / net_edge>=0.03 | 1 | -100.0% | — / — | — | — | — (— / —) | — |
| NBA / ML / kalshi_vs_sharp / exact_line / net_edge>=0.02 | 2 | -100.0% | — / — | -100.0% | — | -0.89 (— / —) | +3.5% |
| NBA / ML / kalshi_vs_sharp / exact_line / net_edge>=0.03 | 1 | -100.0% | — / — | — | — | — (— / —) | — |
| NHL / Total / kalshi_vs_sharp / all_translated / net_edge>=0.02 | 259 | -8.4% | -0.76 / -0.68 | -17.1% | -0.05 | -1.00 (-6.06 / -8.48) | +18.0% |
| NHL / Total / kalshi_vs_sharp / all_translated / net_edge>=0.03 | 164 | +3.2% | +0.16 / +0.15 | -15.3% | -0.08 | -1.45 (-6.44 / -8.43) | +17.5% |
| NHL / Total / kalshi_vs_sharp / exact_line / net_edge>=0.02 | 12 | -26.2% | -0.83 / -0.75 | -40.3% | -0.29 | -5.86 (-6.91 / -7.07) | -6.2% |
| NHL / Total / kalshi_vs_sharp / exact_line / net_edge>=0.03 | 3 | -30.2% | -0.43 / -0.43 | -100.0% | -0.17 | -5.51 (-6.58 / -6.58) | -3.7% |
| NHL / Spread / kalshi_vs_sharp / all_translated / net_edge>=0.02 | 118 | -1.5% | -0.34 / -0.34 | -2.0% | -0.04 | -0.07 (-0.48 / -0.44) | +5.3% |
| NHL / Spread / kalshi_vs_sharp / all_translated / net_edge>=0.03 | 109 | -0.7% | -0.16 / -0.16 | -1.3% | -0.04 | -0.12 (-0.73 / -0.79) | +5.4% |
| NHL / Spread / kalshi_vs_sharp / exact_line / net_edge>=0.02 | 5 | +8.9% | +0.20 / +0.20 | -16.2% | +0.00 | -4.75 (— / —) | -3.9% |
| NHL / ML / kalshi_vs_sharp / all_translated / net_edge>=0.02 | 9 | -72.7% | -2.66 / -2.51 | -100.0% | — | -4.65 (-4.63 / -4.63) | -4.3% |
| NHL / ML / kalshi_vs_sharp / all_translated / net_edge>=0.03 | 3 | -100.0% | — / — | -100.0% | — | -7.55 (— / —) | -9.5% |
| NHL / ML / kalshi_vs_sharp / exact_line / net_edge>=0.02 | 9 | -72.7% | -2.66 / -2.51 | -100.0% | — | -4.65 (-4.63 / -4.63) | -4.3% |
| NHL / ML / kalshi_vs_sharp / exact_line / net_edge>=0.03 | 3 | -100.0% | — / — | -100.0% | — | -7.55 (— / —) | -9.5% |
| NCAAB / Total / kalshi_vs_sharp / all_translated / net_edge>=0.02 | 53 | +3.4% | +0.20 / +0.43 | -4.2% | -2.41 | -5.09 (-9.64 / -19.07) | -4.6% |
| NCAAB / Total / kalshi_vs_sharp / all_translated / net_edge>=0.03 | 41 | -5.8% | -0.31 / -0.91 | -16.6% | -2.78 | -6.17 (-10.13 / -18.82) | -3.3% |
| NCAAB / Total / kalshi_vs_sharp / exact_line / net_edge>=0.02 | 2 | -100.0% | — / — | -100.0% | -3.50 | -9.20 (— / —) | -11.5% |
| NCAAB / Total / kalshi_vs_sharp / exact_line / net_edge>=0.03 | 2 | -100.0% | — / — | -100.0% | -3.50 | -9.20 (— / —) | -9.6% |
| NCAAB / Spread / kalshi_vs_sharp / all_translated / net_edge>=0.02 | 61 | +7.4% | +0.97 / +0.79 | +4.1% | -0.75 | -2.16 (-5.55 / -4.65) | +1.1% |
| NCAAB / Spread / kalshi_vs_sharp / all_translated / net_edge>=0.03 | 43 | +2.1% | +0.22 / +0.28 | -0.6% | -0.98 | -3.01 (-5.57 / -5.65) | +1.0% |
| NCAAB / Spread / kalshi_vs_sharp / exact_line / net_edge>=0.02 | 7 | +19.7% | +0.47 / +0.56 | +4.0% | -0.86 | -3.20 (-2.33 / -2.53) | -1.3% |
| NCAAB / Spread / kalshi_vs_sharp / exact_line / net_edge>=0.03 | 3 | -28.7% | -0.40 / -0.40 | -100.0% | -1.50 | -6.06 (-4.70 / -4.70) | -4.4% |
| CORE5 / Total / kalshi_vs_sharp / all_translated / net_edge>=0.02 | 335 | -8.3% | -0.88 / -0.78 | -15.0% | -0.63 | -1.98 (-10.45 / -8.67) | +13.1% |
| CORE5 / Total / kalshi_vs_sharp / all_translated / net_edge>=0.03 | 217 | +2.9% | +0.18 / +0.16 | -11.1% | -0.81 | -2.64 (-10.30 / -9.08) | +12.2% |
| CORE5 / Total / kalshi_vs_sharp / exact_line / net_edge>=0.02 | 29 | -7.6% | -0.37 / -0.30 | -14.1% | -2.20 | -6.41 (-10.16 / -9.23) | -5.8% |
| CORE5 / Total / kalshi_vs_sharp / exact_line / net_edge>=0.03 | 15 | -6.0% | -0.19 / -0.21 | -18.8% | -2.87 | -7.27 (-9.36 / -9.09) | -4.7% |
| CORE5 / Total / kalshi_vs_sharp / liquid / net_edge>=0.02 | 335 | -7.8% | -0.82 / -0.72 | -14.5% | -0.63 | -1.98 (-10.45 / -8.67) | +13.1% |
| CORE5 / Total / kalshi_vs_sharp / liquid / net_edge>=0.03 | 217 | +2.9% | +0.18 / +0.16 | -11.1% | -0.81 | -2.64 (-10.30 / -9.08) | +12.2% |
| CORE5 / Total / kalshi_vs_sharp / early_6h / net_edge>=0.02 | 69 | -23.0% | -1.47 / -1.45 | -34.5% | -0.55 | -1.92 (-4.10 / -3.98) | +16.8% |
| CORE5 / Total / kalshi_vs_sharp / early_6h / net_edge>=0.03 | 57 | -18.1% | -0.99 / -1.07 | -32.0% | -0.61 | -2.20 (-4.00 / -4.13) | +29.6% |
| CORE5 / Spread / kalshi_vs_sharp / all_translated / net_edge>=0.02 | 221 | -3.9% | -1.00 / -0.98 | -4.6% | -0.36 | -0.98 (-5.24 / -4.12) | +3.6% |
| CORE5 / Spread / kalshi_vs_sharp / all_translated / net_edge>=0.03 | 186 | -5.7% | -1.27 / -1.25 | -6.6% | -0.40 | -1.20 (-5.15 / -4.14) | +4.1% |
| CORE5 / Spread / kalshi_vs_sharp / exact_line / net_edge>=0.02 | 31 | -13.2% | -0.70 / -0.78 | -17.8% | -1.36 | -4.81 (-5.92 / -7.19) | -3.0% |
| CORE5 / Spread / kalshi_vs_sharp / exact_line / net_edge>=0.03 | 18 | -15.7% | -0.61 / -0.58 | -23.9% | -1.77 | -5.55 (-5.81 / -6.05) | -3.1% |
| CORE5 / Spread / kalshi_vs_sharp / liquid / net_edge>=0.02 | 221 | -4.3% | -1.08 / -1.07 | -5.0% | -0.39 | -1.01 (-5.40 / -4.23) | +3.6% |
| CORE5 / Spread / kalshi_vs_sharp / liquid / net_edge>=0.03 | 186 | -5.6% | -1.23 / -1.22 | -6.4% | -0.40 | -1.20 (-5.16 / -4.14) | +4.1% |
| CORE5 / Spread / kalshi_vs_sharp / early_6h / net_edge>=0.02 | 34 | -9.4% | -1.05 / -0.93 | -10.9% | -0.26 | -0.41 (-1.34 / -1.14) | +3.5% |
| CORE5 / Spread / kalshi_vs_sharp / early_6h / net_edge>=0.03 | 22 | -7.9% | -0.72 / -0.58 | -10.0% | -0.15 | -0.27 (-0.72 / -0.70) | +4.8% |
| CORE5 / ML / kalshi_vs_sharp / all_translated / net_edge>=0.02 | 11 | -77.6% | -3.47 / -3.29 | -100.0% | — | -3.90 (-3.60 / -3.60) | -2.7% |
| CORE5 / ML / kalshi_vs_sharp / all_translated / net_edge>=0.03 | 4 | -100.0% | — / — | -100.0% | — | -7.55 (— / —) | -9.5% |
| CORE5 / ML / kalshi_vs_sharp / exact_line / net_edge>=0.02 | 11 | -77.6% | -3.47 / -3.29 | -100.0% | — | -3.90 (-3.60 / -3.60) | -2.7% |
| CORE5 / ML / kalshi_vs_sharp / exact_line / net_edge>=0.03 | 4 | -100.0% | — / — | -100.0% | — | -7.55 (— / —) | -9.5% |
| CORE5 / ML / kalshi_vs_sharp / liquid / net_edge>=0.02 | 11 | -77.6% | -3.47 / -3.29 | -100.0% | — | -3.90 (-3.60 / -3.60) | -2.7% |
| CORE5 / ML / kalshi_vs_sharp / liquid / net_edge>=0.03 | 4 | -100.0% | — / — | -100.0% | — | -7.55 (— / —) | -9.5% |
| CORE5 / ML / kalshi_vs_sharp / early_6h / net_edge>=0.02 | 0 | — | — | — | — | — | — |
| CORE5 / ML / kalshi_vs_sharp / early_6h / net_edge>=0.03 | 0 | — | — | — | — | — | — |

## Promotion

**0 candidate(s) cleared the full promotion bar.** No live changes were made. AFL-15 was not launched.


Highest-ranked positive but unpromoted strategies:

| Test | Bets | ROI | t game / date | ROI excl. top payout | Directional line CLV (pts) | De-vigged CLV (pp; t game / date) | EV at closing fair |
|---|---:|---:|---:|---:|---:|---:|---:|
| T3 CORE5 / Total / sharp_vs_soft / price>=0.03 | 195 | +17.9% | +2.84 / +2.94 | +17.5% | +1.04 | +5.24 (+11.61 / +11.16) | +5.1% |
| T3 CORE5 / Total / sharp_vs_soft / price>=0.02 | 539 | +10.6% | +2.76 / +2.72 | +10.5% | +0.89 | +4.71 (+19.73 / +19.82) | +4.0% |
| T1 NFL / Total / soft / edge>0.02 / 2023 | 31 | +38.5% | +2.54 / +2.87 | +36.7% | +1.18 | +3.39 (+3.51 / +4.00) | +2.8% |
| T3 NHL / Total / sharp_vs_soft / price>=0.02 | 359 | +10.7% | +2.35 / +2.35 | +10.5% | +0.46 | +5.02 (+24.16 / +24.04) | +4.4% |
| T3 NHL / Total / sharp_vs_draftkings / price>=0.02 | 112 | +18.0% | +2.24 / +2.34 | +17.3% | +0.49 | +5.19 (+11.98 / +12.19) | +5.2% |
| T1 NFL / Total / best / earliest_lookahead / edge>0.02 / 2022-2026 | 276 | +14.5% | +2.57 / +2.20 | +13.9% | +0.48 | +1.28 (+2.55 / +2.64) | +3.2% |
| T3 NBA / Total / sharp_vs_soft / price>=0.03 | 53 | +26.2% | +2.09 / +2.25 | +24.9% | +1.95 | +4.20 (+3.51 / +3.32) | +3.4% |
| T1 NFL / Total / consensus / earliest_lookahead / edge>0.02 / 2022-2026 | 61 | +23.9% | +2.08 / +2.07 | +22.7% | +0.97 | +2.68 (+2.77 / +2.57) | +0.6% |
| T1 NFL / Total / best / earliest_lookahead / edge>0.02 / 2020-2026 | 459 | +9.2% | +2.09 / +2.02 | +8.9% | +0.35 | +0.93 (+2.60 / +2.35) | +1.7% |
| T1 NFL / Spread / soft / edge>0.02 / 2022 | 47 | +26.3% | +2.02 / +2.03 | +24.7% | +0.12 | +0.34 (+0.35 / +0.44) | -3.7% |

## Recommendation for AFL-15

AFL-15: freeze the pooled non-NCAAB sharp-versus-soft totals rule CORE5|Total|sharp_vs_soft|price>=0.03 for a single preregistered prospective paper test. First audit, using only data through 2026-12-26, whether the soft-book quotes were executable after a short delay and whether the CLV result persists on exact unchanged lines. Do not touch the final holdout.

