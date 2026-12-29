# AFL-21 — Multi-season sharp steam, schedule effects, and paper risk-gate replay

Research/paper only. 36/36 shards succeeded. 397 logged tests, including 8 preregistered primary hypotheses. **0 promoted.**
Maximum game date: 2026-12-26; rows dated 2026-12-27 or later: 0. New Odds API credits: 0.
Estimated Agent37 cost: $0.0125. Remaining balance: <redacted>. Cleanup errors: [].

## Findings

- **Track 1:** Following early-to-mid sharp steam did not show persistent forward value. With probability movement >=2 pp, forward totals returned -3.4% (436 bets; CLV -0.48 pp) and forward spreads returned +4.5% (188 bets; CLV +0.02 pp).
- **Track 2:** Early NBA/NHL lines moved toward rested teams, but the movement generally did not overcome the margin. The combined fatigue fade returned -0.1% on 2,423 forward games, despite +0.66 pp CLV.
- **Track 3:** All 34 AFL-20 policies reproduced exactly across 574 tickets (19,516 decisions, zero discrepancies).
- **Promotion:** None of the 8 primary hypotheses and none of the 397 total tests cleared the full bar.

## Data and method

| Sport | Games by starting-year season | Total |
|---|---|---:|
| NBA | 2021: 802, 2022: 865, 2023: 844, 2024: 1183, 2025: 1212, 2026: 251 | 5157 |
| NHL | 2021: 807, 2022: 852, 2023: 906, 2024: 1312, 2025: 1312, 2026: 611 | 5800 |
| MLB | 2022: 1149, 2023: 1173, 2024: 1165, 2025: 1146, 2026: 1176 | 5809 |
| NFL | 2020: 269, 2021: 285, 2022: 284, 2023: 282, 2024: 277, 2025: 278, 2026: 230 | 1905 |

- Training uses seasons starting in 2023 or earlier; forward evaluation uses seasons starting in 2024–2026. These archives were used in earlier batches, so the forward split is retrospective.
- AFL-18 supplies explicit early, delayed, and closing snapshots. For AFL-14, early is the first multi-book snapshot at least six hours before start (or the first early snapshot), delayed is the first archived snapshot at least 60 minutes later, and close is the last recorded pregame snapshot.
- Sharp movement compares Pinnacle at both times when available; otherwise it compares the same available sharp books. Probability movement adjusts for line changes.
- Best execution selects the actual soft-book quote with the highest expected value under the contemporaneous sharp probability. Median execution uses an actual middle-ranked soft-book quote. Non-DraftKings excludes DraftKings.
- CLV is the change in sharp fair probability from entry to close, evaluated at the entry line. Close EV is closing fair probability divided by entry price, minus one.
- Schedule features use only prior calendar dates. Rest is measured as calendar days between games. MLB bullpen depletion is represented by a schedule proxy; no actual bullpen usage data were used.
- All bets are flat $1 paper bets at recorded two-sided prices, with pushes refunded.

## Primary hypotheses

| Test | Bets | Games | Dates | Net ROI | P&L ($1 bets) | t game / date | CLV (pp) | Close EV | ROI ex-top | Primary BH q / Bonf. | Full BH q / Bonf. |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| P01 forward / ALL / Total / prob2 / best | 436 | 436 | 245 | -3.4% | -$14.77 | -0.75 / -0.73 | -0.48 | -2.2% | -3.7% | 0.9766 / 1 | 0.9122 / 1 |
| P02 forward / ALL / Spread / prob2 / best | 188 | 188 | 133 | +4.5% | $8.39 | +0.63 / +0.65 | +0.02 | -1.5% | +3.2% | 0.9766 / 1 | 0.9533 / 1 |
| P03 forward / ALL / Total+Spread / line10 / best | 340 | 267 | 143 | -0.6% | -$2.21 | -0.12 / -0.12 | -0.10 | -2.1% | -1.4% | 0.9766 / 1 | 1 / 1 |
| P04 forward / ALL / Total+Spread / prob3 / non_draftkings | 343 | 297 | 188 | +0.9% | $3.05 | +0.17 / +0.18 | -0.21 | -1.7% | +0.2% | 0.9766 / 1 | 1 / 1 |
| P05 forward / ALL / nba_nhl_fatigue / fade_spread / early / best | 2423 | 2423 | 420 | -0.1% | -$1.46 | -0.03 / -0.03 | +0.66 | -1.9% | -0.2% | 0.9766 / 1 | 1 / 1 |
| P06 forward / ALL / rest_diff_2 / fade_spread / early / best | 585 | 585 | 290 | +2.6% | $15.27 | +0.60 / +0.62 | +0.72 | -1.7% | +2.2% | 0.9766 / 1 | 0.9595 / 1 |
| P07 forward / ALL / mlb_short_rest / fade_spread / early / best | 861 | 861 | 229 | -6.9% | -$59.66 | -1.97 / -1.98 | +0.03 | -2.7% | -7.2% | 0.3948 / 0.3948 | 0.531 / 1 |
| P08 forward / ALL / nfl_schedule / fade_spread / early / best | 137 | 137 | 78 | +3.6% | $4.86 | +0.43 / +0.47 | +1.04 | -0.3% | +2.8% | 0.9766 / 1 | 0.9875 / 1 |

## Track 1 — Early-to-mid sharp steam

### Pooled thresholds and execution

| Test | Bets | Games | Dates | Net ROI | P&L ($1 bets) | t game / date | CLV (pp) | Close EV | ROI ex-top | Primary BH q / Bonf. | Full BH q / Bonf. |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| P01 forward / ALL / Total / prob2 / best | 436 | 436 | 245 | -3.4% | -$14.77 | -0.75 / -0.73 | -0.48 | -2.2% | -3.7% | 0.9766 / 1 | 0.9122 / 1 |
| P02 forward / ALL / Spread / prob2 / best | 188 | 188 | 133 | +4.5% | $8.39 | +0.63 / +0.65 | +0.02 | -1.5% | +3.2% | 0.9766 / 1 | 0.9533 / 1 |
| P04 forward / ALL / Total+Spread / prob3 / non_draftkings | 343 | 297 | 188 | +0.9% | $3.05 | +0.17 / +0.18 | -0.21 | -1.7% | +0.2% | 0.9766 / 1 | 1 / 1 |
| P03 forward / ALL / Total+Spread / line10 / best | 340 | 267 | 143 | -0.6% | -$2.21 | -0.12 / -0.12 | -0.10 | -2.1% | -1.4% | 0.9766 / 1 | 1 / 1 |
| forward / ALL / Total / expanding_selected / best | 229 | 229 | 132 | -7.7% | -$17.69 | -1.22 / -1.14 | -0.50 | -2.8% | -8.3% | — / — | 0.8573 / 1 |
| forward / ALL / Spread / expanding_selected / best | 242 | 242 | 142 | +3.3% | $7.98 | +0.54 / +0.56 | +0.48 | -1.4% | +2.3% | — / — | 0.961 / 1 |
| train / ALL / Total / prob2 / best | 682 | 682 | 368 | -0.1% | -$0.81 | -0.03 / -0.03 | +0.04 | -0.9% | -0.3% | — / — | 1 / 1 |
| train / ALL / Spread / prob3 / best | 207 | 207 | 149 | -18.6% | -$38.54 | -2.83 / -2.85 | -0.54 | -2.7% | -19.3% | — / — | 0.1178 / 1 |
| forward / ALL / Spread / prob4 / best | 66 | 66 | 52 | +9.4% | $6.19 | +0.77 / +0.79 | +1.09 | -0.0% | +5.8% | — / — | 0.9122 / 1 |
| forward / ALL / Spread / line05 / best | 242 | 242 | 142 | +3.3% | $7.98 | +0.54 / +0.56 | +0.48 | -1.4% | +2.3% | — / — | 0.961 / 1 |
| forward / ALL / Spread / line10 / best | 119 | 119 | 86 | +12.1% | $14.44 | +1.37 / +1.49 | +0.86 | -0.1% | +10.2% | — / — | 0.8365 / 1 |
| forward / ALL / Total / prob2 / best / fresh10m | 435 | 435 | 244 | -3.6% | -$15.72 | -0.80 / -0.77 | -0.48 | -2.2% | -3.9% | — / — | 0.9122 / 1 |
| train / ALL / Spread / prob2 / best | 433 | 433 | 250 | -12.9% | -$55.96 | -2.80 / -2.68 | -0.45 | -2.5% | -13.4% | — / — | 0.1404 / 1 |
| forward / ALL / Spread / prob3 / best | 110 | 110 | 81 | +10.7% | $11.82 | +1.16 / +1.21 | +0.34 | -0.9% | +8.6% | — / — | 0.8573 / 1 |
| forward / ALL / Total+Spread / prob4 / best | 202 | 173 | 122 | +2.8% | $5.73 | +0.40 / +0.41 | +0.18 | -0.9% | +1.7% | — / — | 0.9875 / 1 |
| forward / ALL / Total+Spread / line05 / best | 828 | 685 | 339 | -0.2% | -$1.52 | -0.06 / -0.05 | +0.03 | -2.0% | -0.5% | — / — | 1 / 1 |
| train / ALL / Total / line10 / median | 511 | 511 | 259 | +0.8% | $3.96 | +0.19 / +0.19 | +0.24 | -3.6% | +0.6% | — / — | 1 / 1 |
| forward / ALL / Spread / prob2 / best / fresh10m | 188 | 188 | 133 | +4.5% | $8.39 | +0.63 / +0.65 | +0.02 | -1.5% | +3.2% | — / — | 0.9533 / 1 |
| forward / ALL / Total+Spread / prob2 / best | 624 | 537 | 286 | -1.0% | -$6.38 | -0.27 / -0.26 | -0.33 | -2.0% | -1.4% | — / — | 1 / 1 |
| forward / ALL / Total+Spread / prob3 / best | 343 | 297 | 188 | +1.2% | $4.13 | +0.23 / +0.24 | -0.21 | -1.5% | +0.5% | — / — | 1 / 1 |
| train / ALL / Total / prob4 / median | 186 | 186 | 124 | -5.1% | -$9.58 | -0.74 / -0.73 | -0.16 | -3.3% | -5.7% | — / — | 0.9122 / 1 |
| train / ALL / Total / line05 / median | 1103 | 1103 | 484 | -5.4% | -$60.04 | -1.92 / -2.03 | +0.03 | -3.8% | -5.5% | — / — | 0.531 / 1 |
| forward / ALL / Total / line10 / median | 221 | 221 | 120 | -9.2% | -$20.33 | -1.43 / -1.35 | -0.61 | -5.2% | -9.8% | — / — | 0.8365 / 1 |
| forward / ALL / Total / prob2 / best / pinnacle | 189 | 189 | 129 | -0.6% | -$1.21 | -0.10 / -0.09 | -0.30 | -1.9% | -1.2% | — / — | 1 / 1 |
| train / ALL / Total / prob2 / median | 682 | 682 | 368 | -2.3% | -$15.91 | -0.65 / -0.66 | +0.04 | -3.2% | -2.5% | — / — | 0.9533 / 1 |
| train / ALL / Total / prob3 / median | 357 | 357 | 227 | +0.7% | $2.35 | +0.13 / +0.14 | -0.18 | -3.5% | +0.4% | — / — | 1 / 1 |
| forward / ALL / Total / prob4 / median | 136 | 136 | 101 | -4.0% | -$5.45 | -0.49 / -0.47 | -0.26 | -3.8% | -4.9% | — / — | 0.9868 / 1 |
| forward / ALL / Total / line05 / median | 586 | 586 | 314 | -4.1% | -$23.77 | -1.04 / -0.97 | -0.15 | -4.2% | -4.3% | — / — | 0.8573 / 1 |
| train / ALL / Spread / line10 / median | 223 | 223 | 152 | -24.4% | -$54.41 | -3.88 / -3.91 | -0.25 | -4.6% | -25.3% | — / — | 0.009273 / 0.05564 |
| forward / ALL / Spread / prob2 / best / pinnacle | 53 | 53 | 40 | -5.5% | -$2.92 | -0.40 / -0.40 | -0.29 | -2.3% | -10.2% | — / — | 0.9875 / 1 |
| forward / ALL / Total / prob2 / median | 436 | 436 | 245 | -6.2% | -$27.17 | -1.38 / -1.34 | -0.48 | -4.5% | -6.5% | — / — | 0.8365 / 1 |
| forward / ALL / Total / prob3 / median | 233 | 233 | 156 | -6.1% | -$14.21 | -0.99 / -0.98 | -0.46 | -4.2% | -6.6% | — / — | 0.8573 / 1 |
| train / ALL / Spread / prob4 / median | 119 | 119 | 98 | -15.8% | -$18.76 | -1.81 / -1.73 | -0.77 | -5.1% | -16.7% | — / — | 0.6787 / 1 |
| train / ALL / Spread / line05 / median | 696 | 696 | 317 | -5.5% | -$37.96 | -1.51 / -1.46 | -0.00 | -4.2% | -5.7% | — / — | 0.8365 / 1 |
| forward / ALL / Spread / line10 / median | 119 | 119 | 86 | +10.8% | $12.86 | +1.23 / +1.34 | +0.87 | -2.3% | +9.0% | — / — | 0.8573 / 1 |
| forward / ALL / Total / prob2 / best / sharp_fallback | 247 | 247 | 128 | -5.5% | -$13.55 | -0.90 / -0.91 | -0.62 | -2.4% | -6.0% | — / — | 0.8777 / 1 |
| train / ALL / Spread / prob2 / median | 433 | 433 | 250 | -15.1% | -$65.19 | -3.27 / -3.16 | -0.44 | -4.3% | -15.5% | — / — | 0.05774 / 0.6964 |
| train / ALL / Spread / prob3 / median | 207 | 207 | 149 | -21.5% | -$44.45 | -3.30 / -3.36 | -0.54 | -4.7% | -22.2% | — / — | 0.04166 / 0.4583 |
| forward / ALL / Spread / prob4 / median | 66 | 66 | 52 | +8.3% | $5.50 | +0.69 / +0.72 | +1.10 | -2.3% | +5.1% | — / — | 0.935 / 1 |
| forward / ALL / Spread / line05 / median | 242 | 242 | 142 | +1.1% | $2.54 | +0.17 / +0.18 | +0.49 | -3.4% | +0.1% | — / — | 1 / 1 |
| forward / ALL / Total+Spread / line10 / median | 340 | 267 | 143 | -2.2% | -$7.47 | -0.42 / -0.40 | -0.09 | -4.2% | -2.9% | — / — | 0.9875 / 1 |
| forward / ALL / Spread / prob2 / best / sharp_fallback | 135 | 135 | 100 | +8.4% | $11.31 | +1.01 / +1.04 | +0.15 | -1.2% | +7.4% | — / — | 0.8573 / 1 |
| forward / ALL / Spread / prob2 / median | 188 | 188 | 133 | +2.6% | $4.94 | +0.38 / +0.39 | +0.03 | -3.8% | +1.5% | — / — | 0.9885 / 1 |
| forward / ALL / Spread / prob3 / median | 110 | 110 | 81 | +9.1% | $10.00 | +0.99 / +1.04 | +0.35 | -3.1% | +7.2% | — / — | 0.8573 / 1 |
| forward / ALL / Total+Spread / prob4 / median | 202 | 173 | 122 | +0.0% | $0.05 | +0.00 / +0.00 | +0.19 | -3.3% | -1.1% | — / — | 1 / 1 |
| forward / ALL / Total+Spread / line05 / median | 828 | 685 | 339 | -2.6% | -$21.23 | -0.77 / -0.76 | +0.04 | -4.0% | -2.8% | — / — | 0.9122 / 1 |
| train / ALL / Total / line10 / non_draftkings | 511 | 511 | 259 | +3.5% | $17.98 | +0.84 / +0.84 | +0.23 | -2.0% | +3.3% | — / — | 0.8992 / 1 |
| forward / ALL / Total+Spread / prob2 / median | 624 | 537 | 286 | -3.6% | -$22.23 | -0.93 / -0.91 | -0.32 | -4.3% | -3.9% | — / — | 0.8777 / 1 |
| forward / ALL / Total+Spread / prob3 / median | 343 | 297 | 188 | -1.2% | -$4.20 | -0.24 / -0.25 | -0.20 | -3.9% | -1.9% | — / — | 1 / 1 |
| train / ALL / Total / prob4 / non_draftkings | 186 | 186 | 124 | -3.7% | -$6.84 | -0.53 / -0.52 | -0.17 | -1.3% | -4.2% | — / — | 0.9722 / 1 |
| train / ALL / Total / line05 / non_draftkings | 1103 | 1103 | 484 | -3.4% | -$37.41 | -1.19 / -1.23 | +0.03 | -1.9% | -3.5% | — / — | 0.8573 / 1 |
| forward / ALL / Total / line10 / non_draftkings | 221 | 221 | 120 | -7.6% | -$16.72 | -1.18 / -1.09 | -0.61 | -3.4% | -8.0% | — / — | 0.8573 / 1 |
| train / ALL / Total / prob2 / non_draftkings | 682 | 682 | 368 | -0.2% | -$1.11 | -0.05 / -0.05 | +0.04 | -1.1% | -0.3% | — / — | 1 / 1 |
| train / ALL / Total / prob3 / non_draftkings | 357 | 357 | 227 | +3.3% | $11.60 | +0.65 / +0.68 | -0.18 | -1.3% | +3.0% | — / — | 0.9533 / 1 |
| forward / ALL / Total / prob4 / non_draftkings | 136 | 136 | 101 | -0.9% | -$1.26 | -0.12 / -0.11 | -0.26 | -1.5% | -1.7% | — / — | 1 / 1 |
| forward / ALL / Total / line05 / non_draftkings | 586 | 586 | 314 | -1.8% | -$10.56 | -0.46 / -0.44 | -0.15 | -2.4% | -2.0% | — / — | 0.9875 / 1 |
| train / ALL / Spread / line10 / non_draftkings | 223 | 223 | 152 | -21.6% | -$48.09 | -3.41 / -3.45 | -0.25 | -2.8% | -22.5% | — / — | 0.03175 / 0.3059 |
| forward / ALL / Total / prob2 / non_draftkings | 436 | 436 | 245 | -3.9% | -$16.97 | -0.86 / -0.83 | -0.48 | -2.3% | -4.2% | — / — | 0.9011 / 1 |
| forward / ALL / Total / prob3 / non_draftkings | 233 | 233 | 156 | -3.7% | -$8.58 | -0.60 / -0.59 | -0.46 | -2.0% | -4.2% | — / — | 0.9595 / 1 |
| train / ALL / Spread / prob4 / non_draftkings | 119 | 119 | 98 | -11.4% | -$13.61 | -1.31 / -1.24 | -0.78 | -3.0% | -12.4% | — / — | 0.8573 / 1 |
| train / ALL / Spread / line05 / non_draftkings | 696 | 696 | 317 | -4.0% | -$28.05 | -1.11 / -1.07 | -0.01 | -2.6% | -4.3% | — / — | 0.8573 / 1 |
| forward / ALL / Spread / line10 / non_draftkings | 119 | 119 | 86 | +12.0% | $14.31 | +1.36 / +1.48 | +0.85 | -0.4% | +10.1% | — / — | 0.8365 / 1 |
| train / ALL / Spread / prob2 / non_draftkings | 433 | 433 | 250 | -13.0% | -$56.26 | -2.81 / -2.70 | -0.45 | -2.6% | -13.5% | — / — | 0.1404 / 1 |
| train / ALL / Spread / prob3 / non_draftkings | 207 | 207 | 149 | -18.6% | -$38.57 | -2.84 / -2.86 | -0.54 | -2.7% | -19.3% | — / — | 0.1178 / 1 |
| forward / ALL / Spread / prob4 / non_draftkings | 66 | 66 | 52 | +8.9% | $5.88 | +0.73 / +0.76 | +1.09 | -0.1% | +5.3% | — / — | 0.9122 / 1 |
| forward / ALL / Spread / line05 / non_draftkings | 242 | 242 | 142 | +2.5% | $6.13 | +0.41 / +0.43 | +0.48 | -1.6% | +1.5% | — / — | 0.9875 / 1 |
| forward / ALL / Total+Spread / line10 / non_draftkings | 340 | 267 | 143 | -0.7% | -$2.41 | -0.14 / -0.13 | -0.10 | -2.3% | -1.4% | — / — | 1 / 1 |
| forward / ALL / Spread / prob2 / non_draftkings | 188 | 188 | 133 | +3.4% | $6.41 | +0.48 / +0.49 | +0.02 | -1.7% | +2.1% | — / — | 0.984 / 1 |
| forward / ALL / Spread / prob3 / non_draftkings | 110 | 110 | 81 | +10.6% | $11.63 | +1.14 / +1.20 | +0.34 | -1.1% | +8.5% | — / — | 0.8573 / 1 |
| forward / ALL / Total+Spread / prob4 / non_draftkings | 202 | 173 | 122 | +2.3% | $4.61 | +0.32 / +0.33 | +0.18 | -1.1% | +1.1% | — / — | 1 / 1 |
| forward / ALL / Total+Spread / line05 / non_draftkings | 828 | 685 | 339 | -0.5% | -$4.43 | -0.16 / -0.16 | +0.03 | -2.2% | -0.8% | — / — | 1 / 1 |
| forward / ALL / Total+Spread / prob2 / non_draftkings | 624 | 537 | 286 | -1.7% | -$10.56 | -0.44 / -0.43 | -0.33 | -2.2% | -2.1% | — / — | 0.9875 / 1 |
| train / ALL / Total / prob4 / best | 186 | 186 | 124 | -3.4% | -$6.37 | -0.49 / -0.48 | -0.17 | -1.2% | -4.0% | — / — | 0.984 / 1 |
| train / ALL / Total / line05 / best | 1103 | 1103 | 484 | -3.2% | -$35.33 | -1.12 / -1.16 | +0.03 | -1.8% | -3.3% | — / — | 0.8573 / 1 |
| train / ALL / Total / line10 / best | 511 | 511 | 259 | +3.7% | $19.12 | +0.89 / +0.90 | +0.23 | -1.9% | +3.6% | — / — | 0.8777 / 1 |
| train / ALL / Total / prob3 / best | 357 | 357 | 227 | +3.5% | $12.32 | +0.69 / +0.72 | -0.18 | -1.2% | +3.2% | — / — | 0.9332 / 1 |
| forward / ALL / Total / prob4 / best | 136 | 136 | 101 | -0.3% | -$0.46 | -0.04 / -0.04 | -0.26 | -1.4% | -1.1% | — / — | 1 / 1 |
| forward / ALL / Total / line05 / best | 586 | 586 | 314 | -1.6% | -$9.50 | -0.41 / -0.39 | -0.15 | -2.2% | -1.8% | — / — | 0.9875 / 1 |
| forward / ALL / Total / line10 / best | 221 | 221 | 120 | -7.5% | -$16.65 | -1.17 / -1.09 | -0.61 | -3.2% | -8.0% | — / — | 0.8573 / 1 |
| forward / ALL / Total / prob3 / best | 233 | 233 | 156 | -3.3% | -$7.70 | -0.54 / -0.54 | -0.47 | -1.9% | -3.8% | — / — | 0.961 / 1 |
| train / ALL / Spread / prob4 / best | 119 | 119 | 98 | -11.4% | -$13.58 | -1.31 / -1.24 | -0.78 | -2.9% | -12.4% | — / — | 0.8573 / 1 |
| train / ALL / Spread / line05 / best | 696 | 696 | 317 | -4.0% | -$27.61 | -1.10 / -1.06 | -0.01 | -2.5% | -4.2% | — / — | 0.8573 / 1 |
| train / ALL / Spread / line10 / best | 223 | 223 | 152 | -21.5% | -$47.97 | -3.40 / -3.44 | -0.25 | -2.7% | -22.4% | — / — | 0.03175 / 0.3175 |

### Forward results by sport

| Test | Bets | Games | Dates | Net ROI | P&L ($1 bets) | t game / date | CLV (pp) | Close EV | ROI ex-top | Primary BH q / Bonf. | Full BH q / Bonf. |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| forward / NBA / Total / line05 / median | 255 | 255 | 126 | -7.1% | -$18.06 | -1.18 / -1.11 | -0.31 | -4.8% | -7.6% | — / — | 0.8573 / 1 |
| forward / NFL / Total / line05 / non_draftkings | 25 | 25 | 20 | -38.1% | -$9.53 | -2.07 / -2.26 | -0.53 | -3.4% | -43.7% | — / — | 0.531 / 1 |
| train / NHL / Total / prob3 / best | 89 | 89 | 77 | -11.0% | -$9.80 | -1.11 / -1.06 | -0.84 | +0.9% | -12.4% | — / — | 0.8573 / 1 |
| forward / MLB / Spread / prob2 / best | 27 | 27 | 19 | -17.0% | -$4.60 | -0.92 / -0.94 | -0.05 | -1.4% | -23.1% | — / — | 0.8777 / 1 |
| forward / NBA / Total / line05 / non_draftkings | 255 | 255 | 126 | -5.0% | -$12.65 | -0.83 / -0.78 | -0.32 | -2.9% | -5.4% | — / — | 0.9122 / 1 |
| train / NFL / Total / prob3 / best | 118 | 118 | 64 | +7.6% | $8.96 | +0.88 / +0.89 | -0.16 | -2.3% | +6.8% | — / — | 0.8892 / 1 |
| forward / NHL / Spread / prob2 / best | 4 | 4 | 4 | -15.0% | -$0.60 | -0.18 / -0.18 | +0.54 | -0.4% | -100.0% | — / — | 1 / 1 |
| forward / MLB / Spread / prob2 / median | 27 | 27 | 19 | -19.2% | -$5.19 | -1.06 / -1.10 | -0.05 | -4.0% | -25.0% | — / — | 0.8573 / 1 |
| train / NBA / Total / prob3 / best | 118 | 118 | 82 | +10.0% | $11.78 | +1.14 / +1.32 | +0.39 | -1.2% | +9.3% | — / — | 0.8573 / 1 |
| forward / NFL / Spread / prob2 / best | 19 | 19 | 18 | +32.1% | $6.11 | +1.52 / +1.48 | -1.03 | -2.1% | +28.1% | — / — | 0.8365 / 1 |
| forward / NHL / Spread / prob2 / median | 4 | 4 | 4 | -20.0% | -$0.80 | -0.25 / -0.25 | +0.54 | -2.9% | -100.0% | — / — | 1 / 1 |
| forward / MLB / Spread / prob2 / non_draftkings | 27 | 27 | 19 | -17.1% | -$4.62 | -0.92 / -0.95 | -0.05 | -1.5% | -23.2% | — / — | 0.8777 / 1 |
| forward / NBA / Spread / prob2 / best | 138 | 138 | 94 | +5.4% | $7.48 | +0.67 / +0.70 | +0.17 | -1.5% | +4.7% | — / — | 0.9533 / 1 |
| forward / NFL / Spread / prob2 / median | 19 | 19 | 18 | +31.0% | $5.90 | +1.48 / +1.44 | -1.03 | -4.6% | +27.3% | — / — | 0.8365 / 1 |
| forward / NHL / Spread / prob2 / non_draftkings | 4 | 4 | 4 | -15.0% | -$0.60 | -0.18 / -0.18 | +0.54 | -0.4% | -100.0% | — / — | 1 / 1 |
| forward / MLB / Spread / line05 / best | 3 | 3 | 3 | -100.0% | -$3.00 | — / — | -0.24 | -5.6% | -100.0% | — / — | 1 / 1 |
| forward / NBA / Spread / prob2 / median | 138 | 138 | 94 | +3.6% | $5.03 | +0.45 / +0.47 | +0.18 | -3.7% | +3.0% | — / — | 0.9875 / 1 |
| forward / NFL / Spread / prob2 / non_draftkings | 19 | 19 | 18 | +32.9% | $6.24 | +1.54 / +1.50 | -1.03 | -2.8% | +28.8% | — / — | 0.8365 / 1 |
| forward / NHL / Spread / line05 / best | 3 | 3 | 3 | +13.3% | $0.40 | +0.12 / +0.12 | +1.73 | +1.3% | -100.0% | — / — | 1 / 1 |
| forward / MLB / Spread / line05 / median | 3 | 3 | 3 | -100.0% | -$3.00 | — / — | -0.24 | -6.1% | -100.0% | — / — | 1 / 1 |
| forward / NBA / Spread / prob2 / non_draftkings | 138 | 138 | 94 | +3.9% | $5.39 | +0.48 / +0.50 | +0.17 | -1.7% | +3.2% | — / — | 0.984 / 1 |
| forward / NFL / Spread / line05 / best | 25 | 25 | 21 | -16.1% | -$4.02 | -0.87 / -1.02 | +1.66 | +1.1% | -20.7% | — / — | 0.8967 / 1 |
| forward / NHL / Spread / line05 / median | 3 | 3 | 3 | +6.7% | $0.20 | +0.06 / +0.06 | +1.73 | -0.7% | -100.0% | — / — | 1 / 1 |
| forward / MLB / Spread / line05 / non_draftkings | 3 | 3 | 3 | -100.0% | -$3.00 | — / — | -0.24 | -5.6% | -100.0% | — / — | 1 / 1 |
| forward / NBA / Spread / line05 / best | 211 | 211 | 120 | +6.9% | $14.60 | +1.06 / +1.11 | +0.33 | -1.7% | +6.5% | — / — | 0.8573 / 1 |
| forward / NFL / Spread / line05 / median | 25 | 25 | 21 | -20.0% | -$4.99 | -1.06 / -1.24 | +1.66 | -1.3% | -24.8% | — / — | 0.8573 / 1 |
| forward / NHL / Spread / line05 / non_draftkings | 3 | 3 | 3 | +13.3% | $0.40 | +0.12 / +0.12 | +1.73 | +1.3% | -100.0% | — / — | 1 / 1 |
| train / MLB / Spread / prob3 / best | 4 | 4 | 4 | -11.8% | -$0.47 | -0.23 / -0.23 | -1.27 | -4.0% | -47.3% | — / — | 1 / 1 |
| forward / NBA / Spread / line05 / median | 211 | 211 | 120 | +4.9% | $10.33 | +0.76 / +0.78 | +0.34 | -3.7% | +4.5% | — / — | 0.9122 / 1 |
| forward / NFL / Spread / line05 / non_draftkings | 25 | 25 | 21 | -15.2% | -$3.79 | -0.81 / -0.95 | +1.66 | +0.3% | -19.8% | — / — | 0.9122 / 1 |
| train / NHL / Spread / prob3 / best | 10 | 10 | 10 | -1.2% | -$0.12 | -0.04 / -0.04 | +0.79 | +0.2% | -15.3% | — / — | 1 / 1 |
| forward / NBA / Spread / line05 / non_draftkings | 211 | 211 | 120 | +5.9% | $12.52 | +0.91 / +0.95 | +0.33 | -1.9% | +5.5% | — / — | 0.8777 / 1 |
| train / NFL / Spread / prob3 / best | 103 | 103 | 57 | -19.8% | -$20.41 | -2.14 / -2.12 | -1.76 | -4.7% | -21.0% | — / — | 0.5118 / 1 |
| forward / MLB / Total / prob2 / best | 142 | 142 | 95 | +5.3% | $7.54 | +0.69 / +0.67 | -0.26 | -1.9% | +4.6% | — / — | 0.9533 / 1 |
| train / NBA / Spread / prob3 / best | 90 | 90 | 78 | -19.5% | -$17.54 | -1.95 / -2.00 | +0.73 | -0.6% | -20.8% | — / — | 0.531 / 1 |
| forward / NHL / Total / prob2 / best | 83 | 83 | 52 | -2.7% | -$2.28 | -0.27 / -0.24 | -0.56 | -0.3% | -4.3% | — / — | 1 / 1 |
| forward / MLB / Total / prob2 / median | 142 | 142 | 95 | +2.6% | $3.75 | +0.34 / +0.34 | -0.26 | -3.8% | +2.0% | — / — | 1 / 1 |
| forward / NFL / Total / prob2 / best | 18 | 18 | 15 | -25.0% | -$4.50 | -1.10 / -1.26 | +0.51 | -0.8% | -32.1% | — / — | 0.8573 / 1 |
| forward / NHL / Total / prob2 / median | 83 | 83 | 52 | -8.9% | -$7.37 | -0.84 / -0.76 | -0.55 | -4.3% | -10.4% | — / — | 0.9122 / 1 |
| forward / MLB / Total / prob2 / non_draftkings | 142 | 142 | 95 | +4.4% | $6.26 | +0.57 / +0.55 | -0.26 | -2.0% | +3.7% | — / — | 0.961 / 1 |
| forward / NBA / Total / prob2 / best | 193 | 193 | 101 | -8.0% | -$15.53 | -1.17 / -1.10 | -0.70 | -3.3% | -8.6% | — / — | 0.8573 / 1 |
| forward / NFL / Total / prob2 / median | 18 | 18 | 15 | -25.6% | -$4.62 | -1.13 / -1.31 | +0.51 | -2.7% | -32.8% | — / — | 0.8573 / 1 |
| forward / NHL / Total / prob2 / non_draftkings | 83 | 83 | 52 | -3.8% | -$3.18 | -0.37 / -0.33 | -0.56 | -0.5% | -5.4% | — / — | 1 / 1 |
| forward / MLB / Total / line05 / best | 267 | 267 | 151 | +2.6% | $7.05 | +0.46 / +0.45 | +0.19 | -2.0% | +2.3% | — / — | 0.9875 / 1 |
| forward / NBA / Total / prob2 / median | 193 | 193 | 101 | -9.8% | -$18.93 | -1.42 / -1.35 | -0.69 | -5.4% | -10.4% | — / — | 0.8365 / 1 |
| forward / NFL / Total / prob2 / non_draftkings | 18 | 18 | 15 | -24.7% | -$4.45 | -1.08 / -1.25 | +0.51 | -1.2% | -31.8% | — / — | 0.8573 / 1 |
| forward / NHL / Total / line05 / best | 39 | 39 | 31 | +14.7% | $5.74 | +1.02 / +1.03 | -1.13 | +0.1% | +12.3% | — / — | 0.8573 / 1 |
| forward / MLB / Total / line05 / median | 267 | 267 | 151 | +0.8% | $2.04 | +0.13 / +0.13 | +0.19 | -3.8% | +0.4% | — / — | 1 / 1 |
| forward / NBA / Total / prob2 / non_draftkings | 193 | 193 | 101 | -8.1% | -$15.60 | -1.17 / -1.11 | -0.70 | -3.5% | -8.6% | — / — | 0.8573 / 1 |
| forward / NFL / Total / line05 / best | 25 | 25 | 20 | -38.3% | -$9.57 | -2.08 / -2.28 | -0.53 | -3.1% | -43.9% | — / — | 0.531 / 1 |
| forward / NHL / Total / line05 / median | 39 | 39 | 31 | +4.9% | $1.91 | +0.32 / +0.32 | -1.13 | -3.6% | +2.3% | — / — | 1 / 1 |
| forward / MLB / Total / line05 / non_draftkings | 267 | 267 | 151 | +2.2% | $5.93 | +0.38 / +0.38 | +0.19 | -2.1% | +1.8% | — / — | 0.9875 / 1 |
| forward / NBA / Total / line05 / best | 255 | 255 | 126 | -5.0% | -$12.72 | -0.83 / -0.78 | -0.32 | -2.7% | -5.4% | — / — | 0.9122 / 1 |
| forward / NFL / Total / line05 / median | 25 | 25 | 20 | -38.7% | -$9.66 | -2.12 / -2.30 | -0.53 | -4.8% | -44.2% | — / — | 0.531 / 1 |
| forward / NHL / Total / line05 / non_draftkings | 39 | 39 | 31 | +14.6% | $5.69 | +1.01 / +1.03 | -1.13 | -0.0% | +12.2% | — / — | 0.8573 / 1 |
| train / MLB / Total / prob3 / best | 32 | 32 | 26 | +4.3% | $1.38 | +0.26 / +0.25 | -0.56 | -2.4% | +1.4% | — / — | 1 / 1 |

### Seasons

| Test | Bets | Games | Dates | Net ROI | P&L ($1 bets) | t game / date | CLV (pp) | Close EV | ROI ex-top | Primary BH q / Bonf. | Full BH q / Bonf. |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| all / ALL / Total+Spread / prob2 / best / season=2024 | 135 | 124 | 78 | -10.4% | -$14.10 | -1.30 / -1.17 | -0.41 | -1.6% | -11.5% | — / — | 0.8573 / 1 |
| all / NFL / Total+Spread / prob2 / best / season=2023 | 47 | 38 | 21 | -3.7% | -$1.74 | -0.26 / -0.28 | -0.72 | -3.1% | -6.0% | — / — | 1 / 1 |
| all / ALL / Total+Spread / line05 / best / season=2024 | 184 | 173 | 97 | -4.4% | -$8.11 | -0.63 / -0.61 | +0.01 | -1.7% | -5.0% | — / — | 0.9595 / 1 |
| all / NFL / Total+Spread / prob2 / best / season=2024 | 12 | 9 | 8 | -19.4% | -$2.33 | -0.61 / -0.59 | +0.37 | -0.4% | -29.9% | — / — | 0.961 / 1 |
| all / ALL / Total+Spread / prob2 / best / season=2025 | 349 | 285 | 138 | -0.2% | -$0.80 | -0.04 / -0.04 | -0.10 | -1.8% | -0.6% | — / — | 1 / 1 |
| all / NFL / Total+Spread / prob2 / best / season=2025 | 13 | 12 | 9 | -10.6% | -$1.38 | -0.41 / -0.40 | +0.89 | +0.1% | -20.3% | — / — | 0.9875 / 1 |
| all / ALL / Total+Spread / line05 / best / season=2025 | 486 | 374 | 164 | +0.4% | $1.76 | +0.08 / +0.08 | +0.24 | -1.7% | +0.1% | — / — | 1 / 1 |
| all / NFL / Total+Spread / prob2 / best / season=2026 | 12 | 10 | 10 | +44.4% | $5.32 | +1.40 / +1.40 | -2.20 | -4.3% | +39.3% | — / — | 0.8559 / 1 |
| all / ALL / Total+Spread / prob2 / best / season=2026 | 140 | 128 | 73 | +6.1% | $8.52 | +0.75 / +0.74 | -0.82 | -2.8% | +4.4% | — / — | 0.9122 / 1 |
| all / NHL / Total+Spread / prob2 / best / season=2021 | 70 | 64 | 44 | +18.1% | $12.70 | +1.46 / +1.59 | -0.42 | -0.1% | +15.5% | — / — | 0.8365 / 1 |
| all / ALL / Total+Spread / line05 / best / season=2026 | 158 | 138 | 82 | +3.1% | $4.83 | +0.40 / +0.43 | -0.57 | -3.0% | +1.5% | — / — | 0.9875 / 1 |
| all / NHL / Total+Spread / prob2 / best / season=2022 | 61 | 61 | 47 | -13.7% | -$8.34 | -1.08 / -1.06 | -0.39 | +0.6% | -16.8% | — / — | 0.8573 / 1 |
| all / NBA / Total+Spread / prob2 / best / season=2021 | 136 | 119 | 63 | +4.6% | $6.28 | +0.58 / +0.56 | +0.34 | -1.0% | +3.9% | — / — | 0.961 / 1 |
| all / NHL / Total+Spread / prob2 / best / season=2023 | 51 | 51 | 41 | -15.1% | -$7.72 | -1.13 / -1.08 | -0.89 | -0.3% | -17.9% | — / — | 0.8573 / 1 |
| all / ALL / Total+Spread / prob2 / best / season=2020 | 116 | 96 | 34 | -6.1% | -$7.11 | -0.76 / -0.86 | +0.40 | -1.2% | -7.1% | — / — | 0.9122 / 1 |
| all / NBA / Total+Spread / prob2 / best / season=2022 | 140 | 115 | 64 | -16.2% | -$22.65 | -2.02 / -1.88 | +0.30 | -1.9% | -17.0% | — / — | 0.5666 / 1 |
| all / NHL / Total+Spread / prob2 / best / season=2024 | 33 | 33 | 25 | -30.0% | -$9.92 | -1.90 / -1.89 | -0.55 | -0.0% | -34.2% | — / — | 0.587 / 1 |
| all / ALL / Total+Spread / line05 / best / season=2020 | 174 | 132 | 41 | +3.4% | $5.94 | +0.48 / +0.53 | +0.58 | -1.5% | +2.8% | — / — | 0.984 / 1 |
| all / NBA / Total+Spread / prob2 / best / season=2023 | 161 | 137 | 72 | -7.7% | -$12.40 | -1.08 / -1.11 | +0.38 | -1.0% | -8.3% | — / — | 0.8573 / 1 |
| all / NHL / Total+Spread / prob2 / best / season=2025 | 15 | 15 | 11 | +58.3% | $8.74 | +3.29 / +3.41 | +0.07 | +2.7% | +55.3% | — / — | 0.1404 / 1 |
| all / ALL / Total+Spread / prob2 / best / season=2021 | 383 | 319 | 117 | +2.9% | $11.28 | +0.59 / +0.55 | -0.29 | -1.6% | +2.4% | — / — | 0.961 / 1 |
| all / NBA / Total+Spread / prob2 / best / season=2024 | 15 | 11 | 6 | +14.8% | $2.23 | +0.61 / +0.49 | -1.02 | -3.7% | +9.1% | — / — | 0.9875 / 1 |
| all / NHL / Total+Spread / prob2 / best / season=2026 | 39 | 39 | 20 | -4.4% | -$1.71 | -0.26 / -0.23 | -0.69 | -1.6% | -10.8% | — / — | 1 / 1 |
| all / ALL / Total+Spread / line05 / best / season=2021 | 573 | 450 | 136 | +0.7% | $3.96 | +0.17 / +0.16 | -0.25 | -2.4% | +0.5% | — / — | 1 / 1 |
| all / NBA / Total+Spread / prob2 / best / season=2025 | 269 | 207 | 98 | -5.5% | -$14.93 | -0.94 / -0.89 | -0.17 | -2.2% | -5.9% | — / — | 0.8777 / 1 |
| all / MLB / Total+Spread / prob2 / best / season=2022 | 57 | 56 | 34 | -0.9% | -$0.51 | -0.07 / -0.07 | -0.62 | -1.9% | -4.0% | — / — | 1 / 1 |
| all / ALL / Total+Spread / prob2 / best / season=2022 | 306 | 268 | 138 | -10.1% | -$30.91 | -1.85 / -1.65 | -0.23 | -1.8% | -10.7% | — / — | 0.7242 / 1 |
| all / NBA / Total+Spread / prob2 / best / season=2026 | 47 | 37 | 17 | +9.9% | $4.66 | +0.75 / +0.83 | -1.06 | -4.1% | +8.0% | — / — | 0.9122 / 1 |
| all / MLB / Total+Spread / prob2 / best / season=2023 | 51 | 51 | 34 | -16.0% | -$8.17 | -1.24 / -1.37 | -0.33 | -1.8% | -18.3% | — / — | 0.8573 / 1 |
| all / ALL / Total+Spread / line05 / best / season=2022 | 518 | 437 | 172 | -6.8% | -$34.99 | -1.59 / -1.61 | -0.12 | -2.4% | -7.1% | — / — | 0.7455 / 1 |
| all / NFL / Total+Spread / prob2 / best / season=2020 | 116 | 96 | 34 | -6.1% | -$7.11 | -0.76 / -0.86 | +0.40 | -1.2% | -7.1% | — / — | 0.9122 / 1 |
| all / MLB / Total+Spread / prob2 / best / season=2024 | 75 | 71 | 40 | -5.4% | -$4.08 | -0.52 / -0.49 | -0.35 | -2.0% | -7.3% | — / — | 0.984 / 1 |
| all / ALL / Total+Spread / prob2 / best / season=2023 | 310 | 277 | 145 | -9.7% | -$30.03 | -1.84 / -1.93 | -0.11 | -1.4% | -10.1% | — / — | 0.5666 / 1 |
| all / NFL / Total+Spread / prob2 / best / season=2021 | 177 | 136 | 37 | -4.4% | -$7.70 | -0.60 / -0.50 | -0.72 | -2.6% | -5.0% | — / — | 0.984 / 1 |
| all / MLB / Total+Spread / prob2 / best / season=2025 | 52 | 51 | 29 | +13.0% | $6.77 | +0.98 / +1.07 | -0.01 | -1.4% | +10.5% | — / — | 0.8573 / 1 |
| all / ALL / Total+Spread / line05 / best / season=2023 | 534 | 450 | 183 | -7.1% | -$37.86 | -1.74 / -1.82 | +0.25 | -1.6% | -7.3% | — / — | 0.658 / 1 |
| all / NFL / Total+Spread / prob2 / best / season=2022 | 48 | 36 | 19 | +1.2% | $0.59 | +0.09 / +0.07 | -1.09 | -4.4% | -0.8% | — / — | 1 / 1 |
| all / MLB / Total+Spread / prob2 / best / season=2026 | 42 | 42 | 32 | +0.6% | $0.25 | +0.04 / +0.04 | -0.27 | -1.9% | -1.8% | — / — | 1 / 1 |

## Track 2 — Schedule, rest, and fatigue

### Forward early-price results

| Test | Bets | Games | Dates | Net ROI | P&L ($1 bets) | t game / date | CLV (pp) | Close EV | ROI ex-top | Primary BH q / Bonf. | Full BH q / Bonf. |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| P06 forward / ALL / rest_diff_2 / fade_spread / early / best | 585 | 585 | 290 | +2.6% | $15.27 | +0.60 / +0.62 | +0.72 | -1.7% | +2.2% | 0.9766 / 1 | 0.9595 / 1 |
| P05 forward / ALL / nba_nhl_fatigue / fade_spread / early / best | 2423 | 2423 | 420 | -0.1% | -$1.46 | -0.03 / -0.03 | +0.66 | -1.9% | -0.2% | 0.9766 / 1 | 1 / 1 |
| P07 forward / ALL / mlb_short_rest / fade_spread / early / best | 861 | 861 | 229 | -6.9% | -$59.66 | -1.97 / -1.98 | +0.03 | -2.7% | -7.2% | 0.3948 / 0.3948 | 0.531 / 1 |
| P08 forward / ALL / nfl_schedule / fade_spread / early / best | 137 | 137 | 78 | +3.6% | $4.86 | +0.43 / +0.47 | +1.04 | -0.3% | +2.8% | 0.9766 / 1 | 0.9875 / 1 |
| forward / ALL / rest_diff_3 / over / early / best | 126 | 126 | 93 | -1.0% | -$1.25 | -0.12 / -0.12 | +0.54 | -1.2% | -1.9% | — / — | 1 / 1 |
| forward / ALL / road_trip_day / over / early / best | 490 | 490 | 191 | -1.6% | -$7.92 | -0.38 / -0.40 | -0.34 | -3.6% | -1.8% | — / — | 0.9875 / 1 |
| forward / NBA / rest_diff_2 / fade_spread / early / best | 186 | 186 | 129 | +8.3% | $15.38 | +1.20 / +1.25 | +0.78 | -1.5% | +7.8% | — / — | 0.8573 / 1 |
| forward / ALL / NBA_NHL / expanding_selected / early / best | 126 | 126 | 93 | +13.6% | $17.20 | +1.40 / +1.37 | +0.74 | -1.3% | +11.8% | — / — | 0.8365 / 1 |
| forward / ALL / road_b2b / fade_spread / early / best | 537 | 537 | 297 | +2.9% | $15.67 | +0.64 / +0.64 | +1.14 | -0.6% | +2.5% | — / — | 0.9533 / 1 |
| forward / ALL / series_game_3_or_4 / over / early / best | 1192 | 1192 | 151 | -5.1% | -$61.24 | -1.89 / -1.92 | -0.32 | -3.6% | -5.2% | — / — | 0.5371 / 1 |
| forward / ALL / bye_week_rest_advantage / under / early / best | 85 | 85 | 34 | +1.5% | $1.27 | +0.14 / +0.18 | +0.85 | -1.2% | +0.3% | — / — | 1 / 1 |
| forward / ALL / mlb_short_rest / over / early / best | 1085 | 1085 | 232 | -4.2% | -$45.24 | -1.46 / -1.41 | -0.33 | -3.7% | -4.3% | — / — | 0.8365 / 1 |
| forward / NBA / rest_diff_3 / fade_spread / early / best | 31 | 31 | 23 | +2.0% | $0.61 | +0.11 / +0.13 | -0.10 | -3.4% | -1.1% | — / — | 1 / 1 |
| forward / ALL / MLB / expanding_selected / early / best | 604 | 604 | 181 | -5.6% | -$34.11 | -1.49 / -1.71 | +0.32 | -2.3% | -5.8% | — / — | 0.8365 / 1 |
| forward / ALL / three_in_four / over / early / best | 2008 | 2008 | 396 | -5.6% | -$112.48 | -2.67 / -2.70 | +0.20 | -2.2% | -5.7% | — / — | 0.1404 / 1 |
| forward / ALL / rest_diff_2 / under / early / best | 585 | 585 | 290 | -6.2% | -$36.52 | -1.61 / -1.62 | -0.16 | -2.6% | -6.5% | — / — | 0.7455 / 1 |
| forward / ALL / day_after_night_calendar / under / early / best | 840 | 840 | 163 | -1.4% | -$12.17 | -0.45 / -0.44 | +0.45 | -2.0% | -1.6% | — / — | 0.9875 / 1 |
| forward / ALL / nba_nhl_fatigue / fade_spread / early / median | 2423 | 2423 | 420 | -1.8% | -$43.86 | -0.89 / -0.90 | +0.67 | -3.7% | -1.9% | — / — | 0.8777 / 1 |
| forward / ALL / mlb_short_rest / over / early / median | 1085 | 1085 | 232 | -5.6% | -$60.39 | -1.97 / -1.92 | -0.33 | -5.4% | -5.7% | — / — | 0.531 / 1 |
| forward / NBA / altitude_fatigue / fade_spread / early / best | 17 | 17 | 17 | -37.4% | -$6.35 | -1.71 / -1.71 | +0.33 | -3.7% | -45.8% | — / — | 0.7455 / 1 |
| forward / ALL / NFL / expanding_selected / early / best | 85 | 85 | 34 | +1.5% | $1.27 | +0.14 / +0.18 | +0.85 | -1.2% | +0.3% | — / — | 1 / 1 |
| forward / ALL / altitude_fatigue / fade_spread / early / best | 46 | 46 | 45 | +4.8% | $2.19 | +0.29 / +0.30 | +1.46 | +0.1% | +0.6% | — / — | 1 / 1 |
| forward / ALL / doubleheader_or_no_offday_10plus / fade_spread / early / best | 547 | 547 | 199 | -2.6% | -$14.45 | -0.62 / -0.60 | -0.07 | -2.9% | -3.0% | — / — | 0.9595 / 1 |
| forward / NBA / nba_nhl_fatigue / under / early / best | 1356 | 1356 | 299 | -3.0% | -$40.70 | -1.16 / -1.11 | -0.06 | -3.8% | -3.1% | — / — | 0.8573 / 1 |
| forward / ALL / road_b2b / under / early / best | 537 | 537 | 297 | -1.1% | -$6.07 | -0.28 / -0.27 | -0.43 | -3.6% | -1.4% | — / — | 1 / 1 |
| forward / ALL / day_game_after_night_game / fade_spread / early / best | 0 | 0 | 0 | — | — | — / — | — | — | — | — / — | 1 / 1 |
| forward / ALL / bye_week_rest_advantage / over / early / best | 85 | 85 | 34 | -10.0% | -$8.49 | -0.96 / -1.19 | -0.85 | -4.6% | -11.3% | — / — | 0.8715 / 1 |
| forward / ALL / nba_nhl_fatigue / under / early / best | 2809 | 2809 | 422 | -1.1% | -$31.84 | -0.63 / -0.60 | -0.29 | -3.5% | -1.2% | — / — | 0.9595 / 1 |
| forward / ALL / nfl_schedule / fade_spread / early / median | 137 | 137 | 78 | +0.9% | $1.18 | +0.11 / +0.12 | +1.04 | -2.4% | +0.1% | — / — | 1 / 1 |
| forward / NBA / nba_nhl_fatigue / over / early / best | 1356 | 1356 | 299 | -4.2% | -$56.62 | -1.61 / -1.57 | +0.04 | -3.3% | -4.3% | — / — | 0.7717 / 1 |
| forward / ALL / four_in_six / fade_spread / early / best | 1688 | 1688 | 378 | +0.9% | $15.79 | +0.38 / +0.38 | +0.53 | -2.2% | +0.8% | — / — | 0.9875 / 1 |
| forward / ALL / rest_diff_2 / over / early / best | 585 | 585 | 290 | -0.6% | -$3.54 | -0.16 / -0.16 | +0.14 | -2.1% | -0.8% | — / — | 1 / 1 |
| forward / ALL / day_after_night_calendar / over / early / best | 840 | 840 | 163 | -3.0% | -$25.61 | -0.94 / -0.91 | -0.46 | -3.8% | -3.2% | — / — | 0.8777 / 1 |
| forward / ALL / nba_nhl_fatigue / under / early / median | 2809 | 2809 | 422 | -2.5% | -$69.83 | -1.38 / -1.32 | -0.28 | -5.7% | -2.5% | — / — | 0.8406 / 1 |
| forward / NHL / road_b2b / fade_spread / early / best | 355 | 355 | 229 | +2.5% | $9.03 | +0.43 / +0.42 | +0.77 | -1.2% | +1.9% | — / — | 0.9875 / 1 |
| forward / ALL / altitude_fatigue / under / early / best | 46 | 46 | 45 | -28.3% | -$13.04 | -2.03 / -2.00 | -0.64 | -4.7% | -31.5% | — / — | 0.531 / 1 |
| forward / ALL / doubleheader_or_no_offday_10plus / under / early / best | 747 | 747 | 212 | -1.3% | -$9.52 | -0.37 / -0.34 | +0.34 | -2.3% | -1.4% | — / — | 1 / 1 |
| forward / ALL / nfl_schedule / under / early / best | 137 | 137 | 78 | +0.6% | $0.86 | +0.08 / +0.09 | +1.22 | -0.3% | -0.1% | — / — | 1 / 1 |
| forward / NHL / three_in_four / fade_spread / early / best | 810 | 810 | 304 | -0.3% | -$2.43 | -0.08 / -0.08 | +0.51 | -2.1% | -0.6% | — / — | 1 / 1 |
| forward / ALL / road_b2b / over / early / best | 537 | 537 | 297 | -5.1% | -$27.28 | -1.27 / -1.26 | +0.40 | -1.6% | -5.3% | — / — | 0.8573 / 1 |
| forward / ALL / day_game_after_night_game / under / early / best | 0 | 0 | 0 | — | — | — / — | — | — | — | — / — | 1 / 1 |
| forward / ALL / short_week_thursday_road / fade_spread / early / best | 52 | 52 | 44 | +9.5% | $4.94 | +0.72 / +0.73 | -0.59 | -3.6% | +7.7% | — / — | 0.9187 / 1 |
| forward / ALL / nba_nhl_fatigue / over / early / best | 2809 | 2809 | 422 | -5.5% | -$155.35 | -3.13 / -2.97 | +0.27 | -2.1% | -5.6% | — / — | 0.08334 / 1 |
| forward / ALL / nfl_schedule / under / early / median | 137 | 137 | 78 | +0.0% | $0.07 | +0.01 / +0.01 | +1.23 | -2.8% | -0.7% | — / — | 1 / 1 |
| forward / NHL / four_in_six / fade_spread / early / best | 851 | 851 | 296 | +0.9% | $7.50 | +0.24 / +0.24 | +0.30 | -2.6% | +0.6% | — / — | 1 / 1 |
| forward / ALL / four_in_six / under / early / best | 2157 | 2157 | 381 | -1.3% | -$28.16 | -0.64 / -0.62 | -0.30 | -3.4% | -1.4% | — / — | 0.9587 / 1 |
| forward / ALL / rest_diff_3 / fade_spread / early / best | 126 | 126 | 93 | +13.6% | $17.20 | +1.40 / +1.37 | +0.74 | -1.3% | +11.8% | — / — | 0.8365 / 1 |
| forward / ALL / road_trip_day / fade_spread / early / best | 481 | 481 | 191 | -9.6% | -$46.09 | -1.94 / -2.12 | +0.14 | -2.4% | -10.0% | — / — | 0.531 / 1 |
| forward / ALL / nba_nhl_fatigue / over / early / median | 2809 | 2809 | 422 | -7.1% | -$199.90 | -3.97 / -3.78 | +0.29 | -4.3% | -7.2% | — / — | 0.009883 / 0.07261 |
| forward / NHL / rest_diff_2 / fade_spread / early / best | 399 | 399 | 232 | -0.0% | -$0.11 | -0.01 / -0.01 | +0.70 | -1.8% | -0.6% | — / — | 1 / 1 |
| forward / ALL / altitude_fatigue / over / early / best | 46 | 46 | 45 | +18.2% | $8.38 | +1.35 / +1.33 | +0.61 | -1.1% | +16.4% | — / — | 0.8439 / 1 |
| forward / ALL / doubleheader_or_no_offday_10plus / over / early / best | 747 | 747 | 212 | -5.2% | -$38.53 | -1.51 / -1.39 | -0.34 | -3.7% | -5.3% | — / — | 0.8365 / 1 |
| forward / ALL / nfl_schedule / over / early / best | 137 | 137 | 78 | -7.3% | -$10.05 | -0.90 / -1.06 | -1.24 | -4.8% | -8.1% | — / — | 0.8777 / 1 |
| forward / NHL / rest_diff_3 / fade_spread / early / best | 95 | 95 | 71 | +17.5% | $16.59 | +1.49 / +1.43 | +0.91 | -0.9% | +15.1% | — / — | 0.8365 / 1 |
| forward / ALL / three_in_four / fade_spread / early / best | 1598 | 1598 | 394 | +0.5% | $8.32 | +0.21 / +0.21 | +0.76 | -1.7% | +0.4% | — / — | 1 / 1 |
| forward / ALL / day_game_after_night_game / over / early / best | 0 | 0 | 0 | — | — | — / — | — | — | — | — / — | 1 / 1 |
| forward / ALL / short_week_thursday_road / under / early / best | 52 | 52 | 44 | -0.8% | -$0.41 | -0.06 / -0.06 | +1.57 | +0.7% | -2.7% | — / — | 1 / 1 |
| forward / ALL / mlb_short_rest / fade_spread / early / median | 861 | 861 | 229 | -8.3% | -$71.66 | -2.41 / -2.43 | +0.03 | -4.5% | -8.6% | — / — | 0.2645 / 1 |
| forward / ALL / nfl_schedule / over / early / median | 137 | 137 | 78 | -8.7% | -$11.97 | -1.07 / -1.26 | -1.22 | -7.4% | -9.5% | — / — | 0.8573 / 1 |
| forward / NHL / altitude_fatigue / fade_spread / early / best | 29 | 29 | 29 | +29.5% | $8.54 | +1.39 / +1.39 | +2.11 | +2.3% | +23.6% | — / — | 0.8365 / 1 |
| forward / ALL / four_in_six / over / early / best | 2157 | 2157 | 381 | -5.0% | -$108.08 | -2.48 / -2.40 | +0.28 | -2.1% | -5.1% | — / — | 0.2679 / 1 |
| forward / ALL / rest_diff_3 / under / early / best | 126 | 126 | 93 | -4.7% | -$5.98 | -0.57 / -0.57 | -0.56 | -2.6% | -5.7% | — / — | 0.961 / 1 |
| forward / ALL / road_trip_day / under / early / best | 490 | 490 | 191 | -3.9% | -$19.25 | -0.92 / -0.97 | +0.34 | -2.2% | -4.2% | — / — | 0.8777 / 1 |
| forward / NBA / road_b2b / fade_spread / early / best | 182 | 182 | 142 | +3.6% | $6.64 | +0.52 / +0.49 | +2.05 | +1.0% | +3.1% | — / — | 0.984 / 1 |
| forward / NHL / nba_nhl_fatigue / under / early / best | 1453 | 1453 | 370 | +0.6% | $8.86 | +0.25 / +0.23 | -0.46 | -3.2% | +0.5% | — / — | 1 / 1 |
| forward / ALL / series_game_3_or_4 / under / early / best | 1192 | 1192 | 151 | +0.2% | $2.37 | +0.07 / +0.07 | +0.31 | -2.2% | +0.1% | — / — | 1 / 1 |
| forward / ALL / bye_week_rest_advantage / fade_spread / early / best | 85 | 85 | 34 | -0.1% | -$0.08 | -0.01 / -0.01 | +2.75 | +3.1% | -1.3% | — / — | 1 / 1 |
| forward / ALL / mlb_short_rest / under / early / best | 1085 | 1085 | 232 | -1.8% | -$20.02 | -0.65 / -0.63 | +0.33 | -2.3% | -2.0% | — / — | 0.9533 / 1 |
| forward / NBA / three_in_four / fade_spread / early / best | 788 | 788 | 267 | +1.4% | $10.74 | +0.40 / +0.40 | +1.10 | -1.2% | +1.2% | — / — | 0.9875 / 1 |
| forward / NHL / nba_nhl_fatigue / over / early / best | 1453 | 1453 | 370 | -6.8% | -$98.73 | -2.82 / -2.69 | +0.44 | -1.2% | -6.9% | — / — | 0.1404 / 1 |
| forward / ALL / three_in_four / under / early / best | 2008 | 2008 | 396 | -1.2% | -$23.84 | -0.56 / -0.57 | -0.22 | -3.5% | -1.2% | — / — | 0.961 / 1 |
| forward / ALL / day_after_night_calendar / fade_spread / early / best | 12 | 12 | 8 | -4.0% | -$0.48 | -0.13 / -0.11 | -0.09 | -2.2% | -18.5% | — / — | 1 / 1 |
| forward / ALL / short_week_thursday_road / over / early / best | 52 | 52 | 44 | -3.0% | -$1.56 | -0.23 / -0.25 | -1.61 | -5.1% | -4.9% | — / — | 1 / 1 |
| forward / ALL / mlb_short_rest / under / early / median | 1085 | 1085 | 232 | -3.3% | -$35.77 | -1.17 / -1.13 | +0.33 | -4.0% | -3.4% | — / — | 0.8573 / 1 |
| forward / NBA / four_in_six / fade_spread / early / best | 837 | 837 | 261 | +1.0% | $8.29 | +0.30 / +0.30 | +0.83 | -1.7% | +0.9% | — / — | 1 / 1 |

### Training results

| Test | Bets | Games | Dates | Net ROI | P&L ($1 bets) | t game / date | CLV (pp) | Close EV | ROI ex-top | Primary BH q / Bonf. | Full BH q / Bonf. |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| train / ALL / road_b2b / fade_spread / early / best | 529 | 529 | 284 | +0.5% | $2.69 | +0.11 / +0.10 | +0.35 | -1.7% | +0.1% | — / — | 1 / 1 |
| train / ALL / series_game_3_or_4 / over / early / best | 765 | 765 | 105 | -3.6% | -$27.31 | -1.05 / -1.12 | -0.25 | -3.1% | -3.7% | — / — | 0.8573 / 1 |
| train / ALL / bye_week_rest_advantage / under / early / best | 101 | 101 | 49 | +1.2% | $1.21 | +0.13 / +0.12 | +1.52 | -0.8% | +0.3% | — / — | 1 / 1 |
| train / ALL / mlb_short_rest / over / early / best | 852 | 852 | 159 | -4.2% | -$36.00 | -1.31 / -1.35 | -0.06 | -2.9% | -4.4% | — / — | 0.8439 / 1 |
| train / ALL / three_in_four / over / early / best | 1782 | 1782 | 384 | -4.3% | -$76.71 | -1.93 / -1.90 | -0.12 | -2.8% | -4.4% | — / — | 0.5371 / 1 |
| train / ALL / rest_diff_2 / under / early / best | 687 | 687 | 321 | -8.4% | -$57.62 | -2.33 / -2.27 | +0.07 | -2.4% | -8.6% | — / — | 0.3424 / 1 |
| train / ALL / day_after_night_calendar / under / early / best | 542 | 542 | 107 | -1.3% | -$6.83 | -0.31 / -0.30 | +0.19 | -2.4% | -1.5% | — / — | 1 / 1 |
| train / ALL / nba_nhl_fatigue / fade_spread / early / best | 2191 | 2191 | 414 | +0.0% | $1.09 | +0.02 / +0.02 | +0.10 | -2.5% | -0.1% | — / — | 1 / 1 |
| train / ALL / altitude_fatigue / fade_spread / early / best | 23 | 23 | 23 | +26.3% | $6.04 | +1.31 / +1.31 | +0.48 | -1.3% | +19.7% | — / — | 0.8573 / 1 |
| train / ALL / doubleheader_or_no_offday_10plus / fade_spread / early / best | 455 | 455 | 140 | -5.6% | -$25.28 | -1.19 / -1.11 | -0.00 | -2.6% | -6.0% | — / — | 0.8573 / 1 |
| train / ALL / road_b2b / under / early / best | 528 | 528 | 283 | -0.4% | -$2.10 | -0.10 / -0.10 | +0.00 | -2.5% | -0.6% | — / — | 1 / 1 |
| train / ALL / day_game_after_night_game / fade_spread / early / best | 0 | 0 | 0 | — | — | — / — | — | — | — | — / — | 1 / 1 |
| train / ALL / bye_week_rest_advantage / over / early / best | 101 | 101 | 49 | -9.1% | -$9.23 | -0.97 / -0.92 | -1.53 | -6.4% | -10.2% | — / — | 0.8777 / 1 |
| train / ALL / nba_nhl_fatigue / under / early / best | 2518 | 2518 | 415 | -1.7% | -$43.37 | -0.91 / -0.85 | +0.12 | -2.4% | -1.8% | — / — | 0.8967 / 1 |
| train / ALL / nfl_schedule / fade_spread / early / best | 165 | 165 | 105 | -7.2% | -$11.83 | -0.97 / -1.04 | +0.59 | -2.0% | -7.9% | — / — | 0.8573 / 1 |
| train / ALL / four_in_six / fade_spread / early / best | 1568 | 1568 | 381 | +1.4% | $22.52 | +0.56 / +0.55 | +0.08 | -2.6% | +1.3% | — / — | 0.961 / 1 |
| train / ALL / rest_diff_2 / over / early / best | 687 | 687 | 321 | +3.1% | $20.99 | +0.86 / +0.84 | -0.07 | -2.3% | +2.9% | — / — | 0.8992 / 1 |
| train / ALL / day_after_night_calendar / over / early / best | 542 | 542 | 107 | -4.9% | -$26.50 | -1.21 / -1.17 | -0.19 | -2.9% | -5.1% | — / — | 0.8573 / 1 |
| train / ALL / altitude_fatigue / under / early / best | 23 | 23 | 23 | +17.1% | $3.93 | +0.85 / +0.85 | +0.54 | -2.0% | +13.2% | — / — | 0.8992 / 1 |
| train / ALL / doubleheader_or_no_offday_10plus / under / early / best | 624 | 624 | 144 | -1.3% | -$8.40 | -0.35 / -0.36 | +0.15 | -2.5% | -1.5% | — / — | 1 / 1 |
| train / ALL / nfl_schedule / under / early / best | 164 | 164 | 105 | +0.1% | $0.23 | +0.02 / +0.02 | +1.60 | -0.4% | -0.4% | — / — | 1 / 1 |
| train / ALL / road_b2b / over / early / best | 528 | 528 | 283 | -5.4% | -$28.70 | -1.33 / -1.36 | -0.01 | -2.5% | -5.7% | — / — | 0.8369 / 1 |
| train / ALL / day_game_after_night_game / under / early / best | 0 | 0 | 0 | — | — | — / — | — | — | — | — / — | 1 / 1 |
| train / ALL / short_week_thursday_road / fade_spread / early / best | 63 | 63 | 56 | -18.7% | -$11.81 | -1.56 / -1.50 | -1.16 | -4.9% | -20.7% | — / — | 0.8365 / 1 |
| train / ALL / nba_nhl_fatigue / over / early / best | 2518 | 2518 | 415 | -4.4% | -$109.66 | -2.32 / -2.17 | -0.12 | -2.9% | -4.4% | — / — | 0.4185 / 1 |
| train / ALL / four_in_six / under / early / best | 1964 | 1964 | 385 | -2.0% | -$39.13 | -0.93 / -0.86 | +0.14 | -2.4% | -2.1% | — / — | 0.8967 / 1 |
| train / ALL / rest_diff_3 / fade_spread / early / best | 188 | 188 | 117 | +12.5% | $23.43 | +1.59 / +1.69 | -0.14 | -2.8% | +11.3% | — / — | 0.7455 / 1 |
| train / ALL / road_trip_day / fade_spread / early / best | 354 | 354 | 131 | -3.0% | -$10.54 | -0.53 / -0.55 | +0.04 | -2.4% | -3.5% | — / — | 0.961 / 1 |
| train / ALL / altitude_fatigue / over / early / best | 23 | 23 | 23 | -20.5% | -$4.71 | -1.04 / -1.04 | -0.55 | -3.7% | -25.8% | — / — | 0.8573 / 1 |
| train / ALL / doubleheader_or_no_offday_10plus / over / early / best | 624 | 624 | 144 | -4.2% | -$26.51 | -1.13 / -1.15 | -0.15 | -3.0% | -4.4% | — / — | 0.8573 / 1 |
| train / ALL / nfl_schedule / over / early / best | 164 | 164 | 105 | -6.2% | -$10.09 | -0.84 / -0.78 | -1.61 | -6.5% | -6.8% | — / — | 0.9122 / 1 |
| train / ALL / three_in_four / fade_spread / early / best | 1441 | 1441 | 378 | +2.5% | $36.63 | +0.96 / +0.91 | +0.11 | -2.5% | +2.4% | — / — | 0.8777 / 1 |
| train / ALL / day_game_after_night_game / over / early / best | 0 | 0 | 0 | — | — | — / — | — | — | — | — / — | 1 / 1 |
| train / ALL / short_week_thursday_road / under / early / best | 63 | 63 | 56 | -1.6% | -$0.99 | -0.13 / -0.13 | +1.72 | +0.3% | -3.1% | — / — | 1 / 1 |
| train / ALL / mlb_short_rest / fade_spread / early / best | 663 | 663 | 157 | -4.2% | -$27.91 | -1.06 / -1.02 | +0.04 | -2.4% | -4.5% | — / — | 0.8573 / 1 |
| train / ALL / four_in_six / over / early / best | 1964 | 1964 | 385 | -4.3% | -$83.54 | -2.00 / -1.84 | -0.15 | -3.0% | -4.3% | — / — | 0.5666 / 1 |
| train / ALL / rest_diff_3 / under / early / best | 188 | 188 | 117 | -13.4% | -$25.15 | -1.94 / -1.99 | -0.15 | -2.7% | -14.1% | — / — | 0.531 / 1 |
| train / ALL / road_trip_day / under / early / best | 358 | 358 | 132 | +1.1% | $4.04 | +0.23 / +0.24 | -0.11 | -3.0% | +0.8% | — / — | 1 / 1 |
| train / ALL / series_game_3_or_4 / under / early / best | 765 | 765 | 105 | -2.6% | -$19.73 | -0.75 / -0.82 | +0.25 | -2.4% | -2.7% | — / — | 0.9122 / 1 |
| train / ALL / bye_week_rest_advantage / fade_spread / early / best | 102 | 102 | 49 | -0.0% | -$0.02 | -0.00 / -0.00 | +1.72 | -0.1% | -1.1% | — / — | 1 / 1 |
| train / ALL / mlb_short_rest / under / early / best | 852 | 852 | 159 | -1.1% | -$9.03 | -0.33 / -0.34 | +0.06 | -2.6% | -1.2% | — / — | 1 / 1 |
| train / ALL / three_in_four / under / early / best | 1782 | 1782 | 384 | -1.3% | -$23.83 | -0.60 / -0.59 | +0.11 | -2.4% | -1.4% | — / — | 0.9595 / 1 |
| train / ALL / day_after_night_calendar / fade_spread / early / best | 4 | 4 | 4 | +26.8% | $1.07 | +0.61 / +0.61 | +1.24 | -0.3% | +2.3% | — / — | 0.961 / 1 |
| train / ALL / short_week_thursday_road / over / early / best | 63 | 63 | 56 | -1.4% | -$0.86 | -0.12 / -0.11 | -1.74 | -6.7% | -2.9% | — / — | 1 / 1 |
| train / ALL / rest_diff_2 / fade_spread / early / best | 684 | 684 | 320 | +10.5% | $71.87 | +2.59 / +2.76 | +0.11 | -2.3% | +10.2% | — / — | 0.1673 / 1 |
| train / ALL / rest_diff_3 / over / early / best | 188 | 188 | 117 | +7.7% | $14.41 | +1.13 / +1.16 | +0.15 | -2.0% | +7.1% | — / — | 0.8573 / 1 |
| train / ALL / road_trip_day / over / early / best | 358 | 358 | 132 | -5.5% | -$19.82 | -1.12 / -1.17 | +0.10 | -2.5% | -5.8% | — / — | 0.8573 / 1 |

### Closing-price benchmark

| Test | Bets | Games | Dates | Net ROI | P&L ($1 bets) | t game / date | CLV (pp) | Close EV | ROI ex-top | Primary BH q / Bonf. | Full BH q / Bonf. |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| forward / ALL / three_in_four / under / close / best | 1236 | 1236 | 333 | -2.6% | -$32.64 | -0.98 / -0.98 | — | — | -2.8% | — / — | 0.8573 / 1 |
| forward / ALL / rest_diff_2 / fade_spread / close / best | 386 | 386 | 217 | +5.5% | $21.10 | +1.01 / +1.02 | — | — | +4.9% | — / — | 0.8573 / 1 |
| forward / ALL / day_after_night_calendar / fade_spread / close / best | 6 | 6 | 4 | +16.2% | $0.97 | +0.30 / +0.21 | — | — | -17.6% | — / — | 1 / 1 |
| forward / ALL / short_week_thursday_road / over / close / best | 44 | 44 | 39 | -8.3% | -$3.66 | -0.57 / -0.58 | — | — | -10.8% | — / — | 0.961 / 1 |
| forward / ALL / rest_diff_3 / over / close / best | 89 | 89 | 68 | +3.4% | $3.06 | +0.35 / +0.34 | — | — | +2.2% | — / — | 1 / 1 |
| forward / ALL / road_trip_day / over / close / best | 436 | 436 | 186 | -1.8% | -$7.65 | -0.39 / -0.41 | — | — | -2.0% | — / — | 0.9875 / 1 |
| forward / ALL / road_b2b / fade_spread / close / best | 349 | 349 | 225 | +5.1% | $17.86 | +0.88 / +0.87 | — | — | +4.5% | — / — | 0.8908 / 1 |
| forward / ALL / series_game_3_or_4 / over / close / best | 1045 | 1045 | 144 | -3.5% | -$36.72 | -1.21 / -1.22 | — | — | -3.6% | — / — | 0.8573 / 1 |
| forward / ALL / bye_week_rest_advantage / under / close / best | 42 | 42 | 29 | -10.8% | -$4.54 | -0.73 / -0.71 | — | — | -13.4% | — / — | 0.9233 / 1 |
| forward / ALL / three_in_four / over / close / best | 1236 | 1236 | 333 | -3.6% | -$44.89 | -1.36 / -1.38 | — | — | -3.7% | — / — | 0.8365 / 1 |
| forward / ALL / rest_diff_2 / under / close / best | 388 | 388 | 218 | -2.7% | -$10.58 | -0.57 / -0.57 | — | — | -3.0% | — / — | 0.961 / 1 |
| forward / ALL / day_after_night_calendar / under / close / best | 659 | 659 | 136 | -4.3% | -$28.60 | -1.19 / -1.20 | — | — | -4.5% | — / — | 0.8573 / 1 |
| forward / ALL / altitude_fatigue / fade_spread / close / best | 33 | 33 | 32 | -13.5% | -$4.46 | -0.75 / -0.77 | — | — | -19.1% | — / — | 0.9122 / 1 |
| forward / ALL / doubleheader_or_no_offday_10plus / fade_spread / close / best | 485 | 485 | 192 | -3.7% | -$17.79 | -0.80 / -0.79 | — | — | -4.0% | — / — | 0.9122 / 1 |
| forward / ALL / road_b2b / under / close / best | 351 | 351 | 226 | -4.0% | -$13.87 | -0.79 / -0.77 | — | — | -4.3% | — / — | 0.9122 / 1 |
| forward / ALL / day_game_after_night_game / fade_spread / close / best | 0 | 0 | 0 | — | — | — / — | — | — | — | — / — | 1 / 1 |
| forward / ALL / bye_week_rest_advantage / over / close / best | 42 | 42 | 29 | +7.8% | $3.26 | +0.53 / +0.53 | — | — | +5.6% | — / — | 0.9699 / 1 |
| forward / ALL / four_in_six / fade_spread / close / best | 1001 | 1001 | 312 | +2.7% | $26.80 | +0.84 / +0.80 | — | — | +2.4% | — / — | 0.9122 / 1 |
| forward / ALL / rest_diff_2 / over / close / best | 388 | 388 | 218 | -3.5% | -$13.68 | -0.74 / -0.75 | — | — | -3.8% | — / — | 0.9122 / 1 |
| forward / ALL / day_after_night_calendar / over / close / best | 659 | 659 | 136 | -0.5% | -$3.04 | -0.13 / -0.13 | — | — | -0.6% | — / — | 1 / 1 |
| forward / ALL / altitude_fatigue / under / close / best | 33 | 33 | 32 | -23.9% | -$7.87 | -1.43 / -1.40 | — | — | -28.0% | — / — | 0.8365 / 1 |
| forward / ALL / doubleheader_or_no_offday_10plus / under / close / best | 640 | 640 | 208 | -4.0% | -$25.30 | -1.06 / -1.01 | — | — | -4.1% | — / — | 0.8573 / 1 |
| forward / ALL / road_b2b / over / close / best | 351 | 351 | 226 | -2.7% | -$9.58 | -0.55 / -0.55 | — | — | -3.1% | — / — | 0.961 / 1 |
| forward / ALL / day_game_after_night_game / under / close / best | 0 | 0 | 0 | — | — | — / — | — | — | — | — / — | 1 / 1 |
| forward / ALL / short_week_thursday_road / fade_spread / close / best | 44 | 44 | 39 | +18.1% | $7.98 | +1.25 / +1.28 | — | — | +16.2% | — / — | 0.8573 / 1 |
| forward / ALL / four_in_six / under / close / best | 1282 | 1282 | 319 | +0.0% | $0.11 | +0.00 / +0.00 | — | — | -0.1% | — / — | 1 / 1 |
| forward / ALL / rest_diff_3 / fade_spread / close / best | 89 | 89 | 68 | +21.1% | $18.76 | +1.83 / +1.76 | — | — | +18.9% | — / — | 0.658 / 1 |
| forward / ALL / road_trip_day / fade_spread / close / best | 422 | 422 | 186 | -8.9% | -$37.76 | -1.70 / -1.87 | — | — | -9.4% | — / — | 0.6787 / 1 |
| forward / ALL / altitude_fatigue / over / close / best | 33 | 33 | 32 | +15.8% | $5.23 | +0.96 / +0.94 | — | — | +13.1% | — / — | 0.8777 / 1 |
| forward / ALL / doubleheader_or_no_offday_10plus / over / close / best | 640 | 640 | 208 | -1.1% | -$6.85 | -0.29 / -0.27 | — | — | -1.2% | — / — | 1 / 1 |
| forward / ALL / three_in_four / fade_spread / close / best | 988 | 988 | 322 | +3.6% | $35.23 | +1.10 / +1.10 | — | — | +3.3% | — / — | 0.8573 / 1 |
| forward / ALL / day_game_after_night_game / over / close / best | 0 | 0 | 0 | — | — | — / — | — | — | — | — / — | 1 / 1 |
| forward / ALL / short_week_thursday_road / under / close / best | 44 | 44 | 39 | +0.7% | $0.30 | +0.05 / +0.05 | — | — | -1.6% | — / — | 1 / 1 |
| forward / ALL / four_in_six / over / close / best | 1282 | 1282 | 319 | -6.2% | -$79.72 | -2.37 / -2.44 | — | — | -6.3% | — / — | 0.2706 / 1 |
| forward / ALL / rest_diff_3 / under / close / best | 89 | 89 | 68 | -7.9% | -$7.04 | -0.79 / -0.77 | — | — | -9.4% | — / — | 0.9122 / 1 |
| forward / ALL / road_trip_day / under / close / best | 436 | 436 | 186 | -3.3% | -$14.32 | -0.73 / -0.76 | — | — | -3.5% | — / — | 0.9122 / 1 |
| forward / ALL / series_game_3_or_4 / under / close / best | 1045 | 1045 | 144 | -1.8% | -$19.02 | -0.62 / -0.63 | — | — | -1.9% | — / — | 0.9533 / 1 |
| forward / ALL / bye_week_rest_advantage / fade_spread / close / best | 42 | 42 | 29 | +1.0% | $0.42 | +0.07 / +0.08 | — | — | -1.4% | — / — | 1 / 1 |

### Seasons

| Test | Bets | Games | Dates | Net ROI | P&L ($1 bets) | t game / date | CLV (pp) | Close EV | ROI ex-top | Primary BH q / Bonf. | Full BH q / Bonf. |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| all / ALL / NBA_NHL_union / fade_spread / early / best / season=2021 | 819 | 819 | 148 | +0.9% | $7.56 | +0.26 / +0.25 | +0.24 | -1.9% | +0.6% | — / — | 1 / 1 |
| all / ALL / NBA_NHL_union / under / early / best / season=2021 | 925 | 925 | 148 | -4.8% | -$44.52 | -1.54 / -1.46 | -0.09 | -2.5% | -4.9% | — / — | 0.8365 / 1 |
| all / ALL / NBA_NHL_union / over / early / best / season=2021 | 925 | 925 | 148 | -1.0% | -$9.12 | -0.32 / -0.30 | +0.09 | -2.4% | -1.1% | — / — | 1 / 1 |
| all / ALL / NBA_NHL_union / fade_spread / early / best / season=2022 | 888 | 888 | 147 | -0.6% | -$5.69 | -0.19 / -0.20 | +0.09 | -2.7% | -0.9% | — / — | 1 / 1 |
| all / ALL / NBA_NHL_union / under / early / best / season=2022 | 995 | 995 | 148 | -4.8% | -$47.53 | -1.59 / -1.65 | +0.35 | -2.3% | -4.9% | — / — | 0.7455 / 1 |
| all / ALL / NBA_NHL_union / over / early / best / season=2022 | 995 | 995 | 148 | -1.3% | -$13.29 | -0.45 / -0.45 | -0.35 | -3.2% | -1.5% | — / — | 0.9875 / 1 |
| all / ALL / NBA_NHL_union / fade_spread / early / best / season=2023 | 782 | 782 | 138 | +3.3% | $25.54 | +0.90 / +0.82 | -0.06 | -2.9% | +3.0% | — / — | 0.9122 / 1 |
| all / ALL / NBA_NHL_union / under / early / best / season=2023 | 898 | 898 | 138 | -0.4% | -$3.66 | -0.13 / -0.11 | +0.02 | -2.5% | -0.6% | — / — | 1 / 1 |
| all / ALL / NBA_NHL_union / over / early / best / season=2023 | 898 | 898 | 138 | -6.2% | -$55.83 | -2.00 / -1.71 | -0.03 | -2.6% | -6.4% | — / — | 0.6787 / 1 |
| all / ALL / NBA_NHL_union / fade_spread / early / best / season=2024 | 1144 | 1144 | 174 | -0.6% | -$6.52 | -0.19 / -0.21 | +0.71 | -1.7% | -0.8% | — / — | 1 / 1 |
| all / ALL / NBA_NHL_union / under / early / best / season=2024 | 1306 | 1306 | 175 | -1.1% | -$14.15 | -0.41 / -0.39 | -0.05 | -2.7% | -1.2% | — / — | 0.9875 / 1 |
| all / ALL / NBA_NHL_union / over / early / best / season=2024 | 1306 | 1306 | 175 | -5.3% | -$69.77 | -2.06 / -1.93 | +0.03 | -1.9% | -5.4% | — / — | 0.531 / 1 |
| all / ALL / NBA_NHL_union / fade_spread / early / best / season=2025 | 1185 | 1185 | 175 | +0.9% | $10.76 | +0.31 / +0.30 | +0.73 | -1.7% | +0.7% | — / — | 1 / 1 |
| all / ALL / NBA_NHL_union / under / early / best / season=2025 | 1379 | 1379 | 175 | -0.2% | -$3.11 | -0.09 / -0.08 | -0.65 | -4.4% | -0.3% | — / — | 1 / 1 |
| all / ALL / NBA_NHL_union / over / early / best / season=2025 | 1379 | 1379 | 175 | -6.1% | -$83.93 | -2.43 / -2.33 | +0.63 | -1.6% | -6.2% | — / — | 0.309 / 1 |
| all / ALL / NBA_NHL_union / fade_spread / early / best / season=2026 | 331 | 331 | 79 | -0.1% | -$0.26 | -0.01 / -0.01 | +0.21 | -2.7% | -0.8% | — / — | 1 / 1 |
| all / ALL / NBA_NHL_union / under / early / best / season=2026 | 360 | 360 | 80 | -8.5% | -$30.72 | -1.71 / -1.49 | +0.24 | -1.6% | -8.9% | — / — | 0.8365 / 1 |
| all / ALL / NBA_NHL_union / over / early / best / season=2026 | 360 | 360 | 80 | -0.4% | -$1.58 | -0.09 / -0.08 | -0.26 | -3.3% | -0.8% | — / — | 1 / 1 |
| all / ALL / MLB_union / fade_spread / early / best / season=2022 | 361 | 361 | 78 | -5.6% | -$20.26 | -1.04 / -1.00 | +0.22 | -1.9% | -6.1% | — / — | 0.8573 / 1 |
| all / ALL / MLB_union / under / early / best / season=2022 | 667 | 667 | 84 | -4.5% | -$29.81 | -1.22 / -1.22 | +0.34 | -2.2% | -4.6% | — / — | 0.8573 / 1 |
| all / ALL / MLB_union / over / early / best / season=2022 | 667 | 667 | 84 | -1.0% | -$6.35 | -0.26 / -0.26 | -0.34 | -3.4% | -1.1% | — / — | 1 / 1 |
| all / ALL / MLB_union / fade_spread / early / best / season=2023 | 304 | 304 | 79 | -2.7% | -$8.06 | -0.45 / -0.43 | -0.16 | -3.0% | -3.3% | — / — | 0.9875 / 1 |
| all / ALL / MLB_union / under / early / best / season=2023 | 647 | 647 | 81 | -4.3% | -$27.50 | -1.15 / -1.25 | -0.08 | -2.9% | -4.4% | — / — | 0.8573 / 1 |
| all / ALL / MLB_union / over / early / best / season=2023 | 647 | 647 | 81 | -1.5% | -$9.72 | -0.41 / -0.45 | +0.07 | -2.6% | -1.7% | — / — | 0.9875 / 1 |
| all / ALL / MLB_union / fade_spread / early / best / season=2024 | 308 | 308 | 76 | -3.2% | -$9.83 | -0.54 / -0.55 | +0.09 | -2.3% | -3.8% | — / — | 0.961 / 1 |
| all / ALL / MLB_union / under / early / best / season=2024 | 659 | 659 | 81 | -0.6% | -$4.21 | -0.18 / -0.18 | +0.62 | -1.7% | -0.8% | — / — | 1 / 1 |
| all / ALL / MLB_union / over / early / best / season=2024 | 659 | 659 | 81 | -4.6% | -$30.05 | -1.25 / -1.27 | -0.62 | -4.0% | -4.7% | — / — | 0.8573 / 1 |
| all / ALL / MLB_union / fade_spread / early / best / season=2025 | 279 | 279 | 76 | -17.6% | -$49.09 | -2.99 / -3.39 | -0.11 | -3.0% | -18.3% | — / — | 0.08334 / 1 |
| all / ALL / MLB_union / under / early / best / season=2025 | 624 | 624 | 81 | +6.6% | $40.88 | +1.74 / +1.68 | +0.07 | -2.8% | +6.4% | — / — | 0.7126 / 1 |
| all / ALL / MLB_union / over / early / best / season=2025 | 624 | 624 | 81 | -12.6% | -$78.35 | -3.34 / -3.21 | -0.07 | -3.3% | -12.8% | — / — | 0.05774 / 0.7506 |
| all / ALL / MLB_union / fade_spread / early / best / season=2026 | 285 | 285 | 78 | -0.1% | -$0.22 | -0.01 / -0.01 | +0.11 | -2.7% | -0.8% | — / — | 1 / 1 |
| all / ALL / MLB_union / under / early / best / season=2026 | 643 | 643 | 82 | -7.2% | -$46.43 | -1.95 / -2.07 | +0.20 | -2.6% | -7.4% | — / — | 0.531 / 1 |
| all / ALL / MLB_union / over / early / best / season=2026 | 643 | 643 | 82 | +2.3% | $14.91 | +0.62 / +0.68 | -0.20 | -3.5% | +2.2% | — / — | 0.9533 / 1 |
| all / ALL / NFL_union / fade_spread / early / best / season=2020 | 42 | 42 | 24 | -20.4% | -$8.56 | -1.40 / -1.56 | -0.50 | -4.4% | -23.4% | — / — | 0.8365 / 1 |
| all / ALL / NFL_union / under / early / best / season=2020 | 41 | 41 | 24 | -9.5% | -$3.89 | -0.64 / -0.67 | +2.04 | +0.0% | -12.1% | — / — | 0.9533 / 1 |
| all / ALL / NFL_union / over / early / best / season=2020 | 41 | 41 | 24 | +4.6% | $1.89 | +0.32 / +0.31 | -2.06 | -8.2% | +2.3% | — / — | 1 / 1 |
| all / ALL / NFL_union / fade_spread / early / best / season=2021 | 41 | 41 | 27 | -20.6% | -$8.46 | -1.38 / -1.43 | +0.03 | -2.8% | -23.5% | — / — | 0.8365 / 1 |
| all / ALL / NFL_union / under / early / best / season=2021 | 41 | 41 | 27 | +16.6% | $6.80 | +1.12 / +1.03 | +1.93 | +1.1% | +14.6% | — / — | 0.8573 / 1 |
| all / ALL / NFL_union / over / early / best / season=2021 | 41 | 41 | 27 | -25.3% | -$10.35 | -1.71 / -1.57 | -1.94 | -7.3% | -28.3% | — / — | 0.8218 / 1 |
| all / ALL / NFL_union / fade_spread / early / best / season=2022 | 42 | 42 | 26 | +5.0% | $2.12 | +0.35 / +0.38 | +1.63 | -0.4% | +2.7% | — / — | 1 / 1 |
| all / ALL / NFL_union / under / early / best / season=2022 | 42 | 42 | 26 | +7.0% | $2.92 | +0.48 / +0.45 | +1.09 | -2.1% | +4.9% | — / — | 0.9875 / 1 |
| all / ALL / NFL_union / over / early / best / season=2022 | 42 | 42 | 26 | -15.7% | -$6.59 | -1.07 / -1.01 | -1.10 | -5.0% | -18.3% | — / — | 0.8573 / 1 |
| all / ALL / NFL_union / fade_spread / early / best / season=2023 | 40 | 40 | 28 | +7.7% | $3.08 | +0.51 / +0.53 | +1.20 | -0.2% | +5.4% | — / — | 0.9782 / 1 |
| all / ALL / NFL_union / under / early / best / season=2023 | 40 | 40 | 28 | -14.0% | -$5.61 | -0.92 / -0.86 | +1.36 | -0.4% | -16.8% | — / — | 0.8967 / 1 |
| all / ALL / NFL_union / over / early / best / season=2023 | 40 | 40 | 28 | +12.4% | $4.97 | +0.84 / +0.73 | -1.37 | -5.8% | +10.3% | — / — | 0.9163 / 1 |
| all / ALL / NFL_union / fade_spread / early / best / season=2024 | 46 | 46 | 25 | -3.8% | -$1.76 | -0.27 / -0.35 | +1.58 | +0.6% | -6.1% | — / — | 1 / 1 |
| all / ALL / NFL_union / under / early / best / season=2024 | 46 | 46 | 25 | -0.2% | -$0.10 | -0.02 / -0.02 | -0.13 | -3.3% | -2.3% | — / — | 1 / 1 |
| all / ALL / NFL_union / over / early / best / season=2024 | 46 | 46 | 25 | -6.4% | -$2.96 | -0.46 / -0.74 | +0.12 | -2.4% | -8.7% | — / — | 0.9875 / 1 |
| all / ALL / NFL_union / fade_spread / early / best / season=2025 | 46 | 46 | 30 | +5.5% | $2.51 | +0.38 / +0.37 | -0.16 | -2.5% | +3.3% | — / — | 0.9962 / 1 |
| all / ALL / NFL_union / under / early / best / season=2025 | 46 | 46 | 30 | -0.1% | -$0.04 | -0.01 / -0.01 | +1.21 | +0.0% | -2.3% | — / — | 1 / 1 |
| all / ALL / NFL_union / over / early / best / season=2025 | 46 | 46 | 30 | -9.1% | -$4.17 | -0.64 / -0.70 | -1.24 | -4.3% | -11.4% | — / — | 0.9533 / 1 |
| all / ALL / NFL_union / fade_spread / early / best / season=2026 | 45 | 45 | 23 | +9.1% | $4.11 | +0.64 / +0.66 | +1.53 | +0.6% | +7.1% | — / — | 0.9533 / 1 |
| all / ALL / NFL_union / under / early / best / season=2026 | 45 | 45 | 23 | +2.2% | $1.00 | +0.15 / +0.16 | +2.57 | +2.6% | -0.0% | — / — | 1 / 1 |
| all / ALL / NFL_union / over / early / best / season=2026 | 45 | 45 | 23 | -6.5% | -$2.92 | -0.45 / -0.46 | -2.60 | -7.6% | -8.9% | — / — | 0.9875 / 1 |

## Track 3 — Paper risk-gate replay

Replayed all 574 tickets. Compared 34 AFL-20 policies (19,516 ticket decisions): **0 discrepancies**.

| Policy | Cohort | Retained | Skipped | Retained P&L | Retained ROI | Net savings | Discrepancies |
|---|---|---:|---:|---:|---:|---:|---:|
| baseline | all574 | 574 | 0 | -$1,290.64 | -84.4% | $0.00 | 0 |
| baseline | forward265 | 265 | 0 | -$497.64 | -66.2% | $0.00 | 0 |
| baseline | dec26 | 40 | 0 | -$205.50 | -100.0% | $0.00 | 0 |
| gate | all574 | 327 | 247 | -$724.58 | -75.9% | $566.06 | 0 |
| gate | forward265 | 142 | 123 | -$227.06 | -51.0% | $270.58 | 0 |
| gate | dec26 | 15 | 25 | -$66.59 | -100.1% | $138.91 | 0 |
| gate+game2 | all574 | 138 | 436 | -$247.30 | -58.7% | $1,043.34 | 0 |
| gate+game2 | forward265 | 74 | 191 | -$79.87 | -33.8% | $417.77 | 0 |
| gate+game2 | dec26 | 4 | 36 | -$11.77 | -100.5% | $193.73 | 0 |
| gate+mult10 | all574 | 28 | 546 | $11.92 | +27.5% | $1,302.56 | 0 |
| gate+mult10 | forward265 | 14 | 251 | $20.11 | +73.2% | $517.75 | 0 |
| gate+mult10 | dec26 | 3 | 37 | -$6.85 | -100.8% | $198.65 | 0 |
| gate+mult25 | all574 | 42 | 532 | -$27.24 | -33.0% | $1,263.40 | 0 |
| gate+mult25 | forward265 | 21 | 244 | -$9.96 | -17.3% | $487.67 | 0 |
| gate+mult25 | dec26 | 6 | 34 | -$21.83 | -100.3% | $183.67 | 0 |
| combined_10x | all574 | 11 | 563 | -$2.41 | -12.6% | $1,288.23 | new combined policy |
| combined_10x | forward265 | 7 | 258 | $3.93 | +30.7% | $501.57 | new combined policy |
| combined_10x | dec26 | 1 | 39 | -$5.00 | -100.0% | $200.50 | new combined policy |
| combined_25x | all574 | 15 | 559 | -$8.35 | -33.3% | $1,282.29 | new combined policy |
| combined_25x | forward265 | 9 | 256 | $0.54 | +3.3% | $498.17 | new combined policy |
| combined_25x | dec26 | 1 | 39 | -$5.00 | -100.0% | $200.50 | new combined policy |
| combined_25x_strict_liquidity | all574 | 5 | 569 | -$8.85 | -80.5% | $1,281.79 | new combined policy |
| combined_25x_strict_liquidity | forward265 | 3 | 262 | -$6.75 | -75.9% | $490.89 | new combined policy |
| combined_25x_strict_liquidity | dec26 | 1 | 39 | -$5.00 | -100.0% | $200.50 | new combined policy |

### Trigger counts across all 574 tickets

Triggers overlap; exclusive counts assign each skipped ticket to its first trigger.

| Rule | Frozen AFL-19 tickets | Combined 10x tickets | Combined 25x tickets | Combined 25x exclusive |
|---|---:|---:|---:|---:|
| adverse_sharp_steam | 16 | 16 | 16 | 16 |
| back_to_back | 65 | 65 | 65 | 8 |
| bench | 25 | 25 | 25 | 11 |
| blowout | 81 | 81 | 81 | 43 |
| daily:floor_below_threshold | 61 | 61 | 61 | 28 |
| daily:foul_trouble | 30 | 30 | 30 | 0 |
| daily:four_in_six | 23 | 23 | 23 | 6 |
| daily:injury_return | 18 | 18 | 18 | 0 |
| daily:low_minutes_floor | 7 | 7 | 7 | 0 |
| daily:repeated_low_minutes | 44 | 44 | 44 | 12 |
| daily:volatile_minutes | 70 | 70 | 70 | 11 |
| max_multiplier | 0 | 394 | 366 | 100 |
| missing_exposure_time_or_legs | 0 | 14 | 14 | 0 |
| missing_multiplier | 0 | 137 | 137 | 59 |
| not_pregame | 0 | 170 | 170 | 112 |
| same_player | 122 | 122 | 122 | 112 |
| volatile_minutes | 0 | 134 | 134 | 3 |
| wide_bid_ask | 0 | 128 | 128 | 38 |

Bid-ask spread was recorded for 9,650 of 18,342 ticket legs. The default combined policy rejects known spreads above $0.03 on high-probability legs and reports unknown spreads separately; strict liquidity mode also rejects unknown spreads.
The frozen AFL-19 gate did not universally reject in-game tickets or apply liquidity, fixed volatility, game-count, or multiplier limits. Those controls are additional in the combined paper policies.

## Expanding walk-forward folds

{"walk_forward_Total": [{"season": 2024, "signal": "line10", "train_max": "2024-04-27", "test_n": 17, "game_overlap": 0}, {"season": 2025, "signal": "line10", "train_max": "2025-01-18", "test_n": 166, "game_overlap": 0}, {"season": 2026, "signal": "prob3", "train_max": "2026-04-12", "test_n": 46, "game_overlap": 0}], "walk_forward_Spread": [{"season": 2024, "signal": "line05", "train_max": "2024-04-30", "test_n": 19, "game_overlap": 0}, {"season": 2025, "signal": "line05", "train_max": "2025-04-06", "test_n": 188, "game_overlap": 0}, {"season": 2026, "signal": "line05", "train_max": "2026-04-12", "test_n": 35, "game_overlap": 0}], "walk_forward_NBA_NHL": [{"season": 2024, "feature": "rest_diff_3", "action": "fade_spread", "train_roi": 0.12462765957446804, "deployed": true, "train_max": "2024-04-21", "test_n": 63, "game_overlap": 0}, {"season": 2025, "feature": "rest_diff_3", "action": "fade_spread", "train_roi": 0.18346830657093469, "deployed": true, "train_max": "2025-04-09", "test_n": 40, "game_overlap": 0}, {"season": 2026, "feature": "rest_diff_3", "action": "fade_spread", "train_roi": 0.14466745860792035, "deployed": true, "train_max": "2026-04-09", "test_n": 23, "game_overlap": 0}], "walk_forward_MLB": [{"season": 2024, "feature": "road_trip_day", "action": "under", "train_roi": 0.011284916201117327, "deployed": true, "train_max": "2023-10-04", "test_n": 170, "game_overlap": 0}, {"season": 2025, "feature": "road_trip_day", "action": "under", "train_roi": 0.03553030303030303, "deployed": true, "train_max": "2024-10-02", "test_n": 151, "game_overlap": 0}, {"season": 2026, "feature": "day_after_night_calendar", "action": "under", "train_roi": 0.013284804367606914, "deployed": true, "train_max": "2025-09-27", "test_n": 283, "game_overlap": 0}], "walk_forward_NFL": [{"season": 2024, "feature": "bye_week_rest_advantage", "action": "under", "train_roi": 0.012004605003062383, "deployed": true, "train_max": "2024-01-15", "test_n": 29, "game_overlap": 0}, {"season": 2025, "feature": "bye_week_rest_advantage", "action": "under", "train_roi": 0.006795482918502444, "deployed": true, "train_max": "2025-01-18", "test_n": 27, "game_overlap": 0}, {"season": 2026, "feature": "bye_week_rest_advantage", "action": "under", "train_roi": 0.01699291596358532, "deployed": true, "train_max": "2026-01-17", "test_n": 29, "game_overlap": 0}]}

## Limitations

- The literal MLB turnaround definition (<16 hours between starts) produced no games when using only prior calendar dates; a supplemental calendar-based day-after-night definition was logged as exploratory.
- Closing-price benchmarks contain fewer games than early-price tests because some closing soft-book quotes were unavailable.
- NFL and 2024 NBA coverage of all three snapshots is limited in the existing archive.
- Staging excluded 43,994 quotes that were not pregame or lacked valid timing.

## Recommendation for AFL-22

AFL-22 should prospectively paper-test the NBA/NHL early-price rest and fatigue signal, especially backing teams with at least 3 days of rest advantage, using immutable pre-placement snapshots and seeking better prices. Early lines did move toward rested teams, but the movement was generally smaller than the sportsbook margin. Close the early-to-mid sharp-steam persistence branch. Keep the risk gate paper-only.

AFL-22 was not launched.
