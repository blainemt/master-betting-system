# AFL-16 — Kalshi bust vetoes, intraday sharp-to-soft lag, and with-steam trades

Research and paper trading only.

- Main batch: ddb3fa48e6ca4710966f1c184dc65eb7; successful shards: 36/36.
- Estimated Agent37 cost including staging and retries: USD 0.02; remaining balance: USD 55.426944.
- Cleanup errors: []; AFL-16 sandboxes remaining: [].
- Maximum game date: 2026-12-26; rows on or after 2026-12-27: 0. No Odds API credits used.
- Tests: 2097 (12 primary, 2085 exploratory). Promoted: 0.

## Definitions

- Track 1: a veto skips the entire original ticket. Dollar savings are the negative of the actual profit or loss of skipped tickets. No replacement ticket price is assumed. Ticket tests cluster tickets connected by shared games.
- A: adverse sharp steam; B: at most one leg per player; C: player YES with absolute pregame spread >=10; D: player YES for a bench/rotation player (starter rate <0.5) or a back-to-back. A, C and D apply to legs with ask >=0.80.
- Excess bust = actual bust minus (1 - Kalshi ask). Reduction = original excess-bust rate minus retained excess-bust rate.
- Track 2: flat USD 1 sportsbook paper bets, one per game and market for each strategy. CLV is closing de-vigged probability minus entry de-vigged probability at the entry line. EV at close uses the closing fair probability and the price paid.
- Track 3: flat paper bets costing USD 1 including the Kalshi taker fee 0.07 × ask × (1 − ask). CLV is the later closing Kalshi midpoint minus the entry midpoint.
- Primary tests use chronological forward periods. The historical data were previously examined in AFL-15, so these are not untouched prospective results. NCAAB is shadow-only.

## Primary preregistered hypotheses


### Primary results

| ID | Test | N | Games | Dates | Effect | Retained / net ROI | t game / date | Primary BH q | Primary Bonferroni | Full BH q | Full Bonferroni | Promoted |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| P01 | tickets / CORE5 / forward / walkforward | 265 | 768 | 48 | +19.1% | -58.2% | +2.65 / +2.66 | 0.0649 | 0.1298 | 0.2457 | 1 | no |
| P02 | tickets / CORE5 / forward / A_2.0 | 265 | 768 | 48 | +2.3% | -65.4% | +1.62 / +1.63 | 0.1484 | 1 | 0.4868 | 1 | no |
| P03 | tickets / CORE5 / forward / ABCD_2.0 | 265 | 768 | 48 | +24.4% | -59.1% | +2.96 / +3.05 | 0.05692 | 0.05692 | 0.2012 | 1 | no |
| P04 | board / CORE5 / forward / A_2.0 | 47109 | 1655 | 82 | +0.1% | -2.5% | +2.05 / +2.12 | 0.1469 | 0.4811 | 0.3214 | 1 | no |
| P05 | CORE5 / Total / forward / clean / edge>=0.03 / contemporaneous | 675 | 675 | 331 | +6.7% | +6.7% | +1.89 / +1.92 | 0.1469 | 0.718 | 0.3933 | 1 | no |
| P06 | CORE5 / Total / forward / clean / edge>=0.03 / next | 583 | 583 | 309 | +4.4% | +4.4% | +1.15 / +1.24 | 0.276 | 1 | 0.6888 | 1 | no |
| P07 | CORE5 / Spread / forward / clean / edge>=0.03 / contemporaneous | 269 | 269 | 187 | +9.4% | +9.4% | +1.65 / +1.64 | 0.1484 | 1 | 0.4754 | 1 | no |
| P08 | CORE5 / Total+Spread / forward / clean / edge>=0.02 / delay30 | 316 | 291 | 135 | +6.1% | +6.1% | +1.12 / +1.14 | 0.276 | 1 | 0.7052 | 1 | no |
| P09 | CORE5 / forward / ask=all / steam>=0.02 / spread<=0.03 / contemporaneous | 4310 | 220 | 39 | +11.5% | +11.5% | +1.87 / +1.95 | 0.1469 | 0.7509 | 0.4025 | 1 | no |
| P10 | CORE5 / forward / ask=all / steam>=0.03 / spread<=0.05 / contemporaneous | 2751 | 167 | 38 | +11.5% | +11.5% | +1.66 / +1.81 | 0.1484 | 1 | 0.4752 | 1 | no |
| P11 | CORE5 / forward / ask=all / steam>=0.02 / spread<=0.05 / next | 2792 | 156 | 33 | +15.2% | +15.2% | +1.91 / +1.85 | 0.1469 | 0.8816 | 0.4209 | 1 | no |
| P12 | CORE5 / forward / ask=0.05-0.25 / steam>=0.02 / spread<=0.05 / contemporaneous | 705 | 162 | 38 | +22.7% | +22.7% | +1.14 / +1.11 | 0.276 | 1 | 0.7192 | 1 | no |

For Track 1, effect is the incremental saving per original dollar; for Tracks 2 and 3, effect is net ROI.

## Track 1 — Composite pre-placement bust veto

Board coverage: {"coverage": {"legs": 50811, "games": 2261, "dates": 102, "steam": 7292, "game_line_steam": 7292, "sharp_prop_steam": 0, "broad_prop_steam": 0, "player_yes": 4266, "player_yes_spread": 4092, "player_yes_starter": 3084, "player_yes_b2b": 4266, "tipoff_sources": {"canonical": 50237, "sportsbook_start_fallback": 574}}, "forward_start": "2026-10-04"}

Ticket coverage: {"all_tickets": 574, "core_tickets": 444, "shadow_tickets": 130, "confirmed_pregame": 404, "baseline": {"stake": 1528.9629, "pnl": -1290.6403}}

Pregame ticket-leg coverage: {"coverage": {"legs": 15427, "games": 1039, "dates": 73, "steam": 1087, "game_line_steam": 1087, "sharp_prop_steam": 0, "broad_prop_steam": 0, "player_yes": 5442, "player_yes_spread": 3934, "player_yes_starter": 462, "player_yes_b2b": 4583, "tipoff_sources": {"canonical": 12146, "sportsbook_start_fallback": 3281}}}


### Full high-probability board

| Test | Legs | Flagged | Flagged bust | Flagged excess (pp) | Excess reduction (pp) | Retained ROI | Savings / original USD 1 | t game / date | Savings excl. top | LODO min |
|---|---|---|---|---|---|---|---|---|---|---|
| board / CORE5 / all / A_1.5 | 50811 | 715 | +19.0% | +5.62 | +0.06 | -2.5% | +0.1% | +2.35 / +2.23 | +0.1% | +0.1% |
| board / CORE5 / all / A_2.0 | 50811 | 473 | +19.7% | +5.75 | +0.04 | -2.5% | +0.1% | +2.05 / +2.11 | +0.1% | +0.1% |
| board / CORE5 / all / A_3.0 | 50811 | 224 | +19.2% | +4.50 | +0.01 | -2.5% | +0.0% | +1.19 / +1.20 | +0.0% | +0.0% |
| board / CORE5 / all / A_game_2.0 | 50811 | 473 | +19.7% | +5.75 | +0.04 | -2.5% | +0.1% | +2.05 / +2.11 | +0.1% | +0.1% |
| board / CORE5 / all / A_prop_2.0 | 50811 | 0 | — | — | +0.00 | -2.6% | +0.0% | — / — | +0.0% | +0.0% |
| board / CORE5 / all / B | 50811 | 16305 | +10.9% | +0.72 | -0.44 | -3.1% | +0.5% | +3.29 / +2.70 | +0.5% | +0.4% |
| board / CORE5 / all / C | 50811 | 552 | +14.3% | +1.67 | +0.00 | -2.6% | +0.0% | +1.59 / +1.71 | +0.0% | +0.0% |
| board / CORE5 / all / D | 50811 | 740 | +14.3% | +1.23 | -0.01 | -2.6% | +0.0% | +1.31 / +1.14 | +0.0% | +0.0% |
| board / CORE5 / all / D_intersection | 50811 | 65 | +21.5% | +7.88 | +0.01 | -2.6% | +0.0% | +1.14 / +0.86 | +0.0% | +0.0% |
| board / CORE5 / all / AB_2.0 | 50811 | 16778 | +11.1% | +0.86 | -0.39 | -3.0% | +0.6% | +3.63 / +2.89 | +0.6% | +0.5% |
| board / CORE5 / all / AC_2.0 | 50811 | 1025 | +16.8% | +3.55 | +0.04 | -2.5% | +0.1% | +2.44 / +2.76 | +0.1% | +0.1% |
| board / CORE5 / all / CD | 50811 | 1195 | +14.4% | +1.46 | -0.00 | -2.6% | +0.1% | +1.93 / +1.65 | +0.1% | +0.0% |
| board / CORE5 / all / ABCD_1.5 | 50811 | 17294 | +11.3% | +0.95 | -0.37 | -3.0% | +0.6% | +3.89 / +3.09 | +0.6% | +0.5% |
| board / CORE5 / all / ABCD_2.0 | 50811 | 17052 | +11.2% | +0.89 | -0.39 | -3.0% | +0.6% | +3.76 / +3.03 | +0.6% | +0.5% |
| board / CORE5 / all / ABCD_3.0 | 50811 | 16803 | +11.1% | +0.80 | -0.43 | -3.0% | +0.5% | +3.55 / +2.87 | +0.5% | +0.4% |
| board / CORE5 / all / ABCD_3.0_intersection | 50811 | 16676 | +11.1% | +0.84 | -0.40 | -3.0% | +0.5% | +3.60 / +2.88 | +0.5% | +0.4% |
| board / CORE5 / all / broad_prop_0.015 | 50811 | 0 | — | — | +0.00 | -2.6% | +0.0% | — / — | +0.0% | +0.0% |
| board / CORE5 / all / broad_prop_0.020 | 50811 | 0 | — | — | +0.00 | -2.6% | +0.0% | — / — | +0.0% | +0.0% |
| board / CORE5 / all / broad_prop_0.030 | 50811 | 0 | — | — | +0.00 | -2.6% | +0.0% | — / — | +0.0% | +0.0% |

### Forward high-probability board

| Test | Legs | Flagged | Flagged bust | Flagged excess (pp) | Excess reduction (pp) | Retained ROI | Savings / original USD 1 | t game / date | Savings excl. top | LODO min |
|---|---|---|---|---|---|---|---|---|---|---|
| board / CORE5 / forward / A_1.5 | 47109 | 715 | +19.0% | +5.62 | +0.06 | -2.4% | +0.1% | +2.35 / +2.24 | +0.1% | +0.1% |
| board / CORE5 / forward / A_2.0 | 47109 | 473 | +19.7% | +5.75 | +0.04 | -2.5% | +0.1% | +2.05 / +2.12 | +0.1% | +0.1% |
| board / CORE5 / forward / A_3.0 | 47109 | 224 | +19.2% | +4.50 | +0.01 | -2.5% | +0.0% | +1.19 / +1.20 | +0.0% | +0.0% |
| board / CORE5 / forward / A_game_2.0 | 47109 | 473 | +19.7% | +5.75 | +0.04 | -2.5% | +0.1% | +2.05 / +2.12 | +0.1% | +0.1% |
| board / CORE5 / forward / A_prop_2.0 | 47109 | 0 | — | — | +0.00 | -2.5% | +0.0% | — / — | +0.0% | +0.0% |
| board / CORE5 / forward / B | 47109 | 15530 | +10.9% | +0.74 | -0.43 | -3.0% | +0.5% | +3.25 / +2.63 | +0.5% | +0.4% |
| board / CORE5 / forward / C | 47109 | 552 | +14.3% | +1.67 | +0.00 | -2.5% | +0.0% | +1.59 / +1.72 | +0.0% | +0.0% |
| board / CORE5 / forward / D | 47109 | 740 | +14.3% | +1.23 | -0.01 | -2.5% | +0.0% | +1.31 / +1.14 | +0.0% | +0.0% |
| board / CORE5 / forward / D_intersection | 47109 | 65 | +21.5% | +7.88 | +0.01 | -2.5% | +0.0% | +1.14 / +0.86 | +0.0% | +0.0% |
| board / CORE5 / forward / AB_2.0 | 47109 | 16003 | +11.2% | +0.89 | -0.37 | -2.9% | +0.6% | +3.60 / +2.83 | +0.6% | +0.5% |
| board / CORE5 / forward / AC_2.0 | 47109 | 1025 | +16.8% | +3.55 | +0.04 | -2.4% | +0.1% | +2.44 / +2.78 | +0.1% | +0.1% |
| board / CORE5 / forward / CD | 47109 | 1195 | +14.4% | +1.46 | -0.00 | -2.5% | +0.1% | +1.93 / +1.66 | +0.1% | +0.0% |
| board / CORE5 / forward / ABCD_1.5 | 47109 | 16519 | +11.4% | +0.98 | -0.34 | -2.9% | +0.6% | +3.86 / +3.04 | +0.6% | +0.5% |
| board / CORE5 / forward / ABCD_2.0 | 47109 | 16277 | +11.3% | +0.92 | -0.36 | -2.9% | +0.6% | +3.73 / +2.98 | +0.6% | +0.5% |
| board / CORE5 / forward / ABCD_3.0 | 47109 | 16028 | +11.1% | +0.82 | -0.40 | -3.0% | +0.6% | +3.52 / +2.81 | +0.6% | +0.5% |
| board / CORE5 / forward / ABCD_3.0_intersection | 47109 | 15901 | +11.2% | +0.86 | -0.38 | -2.9% | +0.6% | +3.57 / +2.82 | +0.6% | +0.5% |
| board / CORE5 / forward / walkforward | 50078 | 4195 | +12.4% | +1.10 | -0.04 | -2.5% | +0.2% | +2.60 / +2.19 | +0.2% | +0.1% |

### Walk-forward tickets

| Test | Tickets | Vetoed | Baseline P/L | Savings | Retained P/L | Baseline ROI | Retained ROI | t game / date | Savings excl. top | LODO min |
|---|---|---|---|---|---|---|---|---|---|---|
| tickets / CORE5 / forward / A_1.5 | 265 | 15 | -USD 497.64 | USD 19.95 | -USD 477.68 | -66.2% | -65.2% | +1.69 / +1.71 | +2.7% | +1.6% |
| tickets / CORE5 / forward / A_2.0 | 265 | 13 | -USD 497.64 | USD 17.58 | -USD 480.06 | -66.2% | -65.4% | +1.62 / +1.63 | +2.4% | +1.5% |
| tickets / CORE5 / forward / A_3.0 | 265 | 8 | -USD 497.64 | USD 9.25 | -USD 488.39 | -66.2% | -65.7% | +1.20 / +1.22 | +1.2% | +0.3% |
| tickets / CORE5 / forward / A_game_2.0 | 265 | 13 | -USD 497.64 | USD 17.58 | -USD 480.06 | -66.2% | -65.4% | +1.62 / +1.63 | +2.4% | +1.5% |
| tickets / CORE5 / forward / A_prop_2.0 | 265 | 0 | -USD 497.64 | USD 0.00 | -USD 497.64 | -66.2% | -66.2% | — / — | +0.0% | +0.0% |
| tickets / CORE5 / forward / B | 265 | 56 | -USD 497.64 | USD 119.50 | -USD 378.13 | -66.2% | -63.4% | +1.88 / +1.88 | +16.0% | +8.8% |
| tickets / CORE5 / forward / C | 265 | 43 | -USD 497.64 | USD 72.51 | -USD 425.13 | -66.2% | -62.6% | +2.25 / +2.32 | +9.7% | +7.7% |
| tickets / CORE5 / forward / D | 265 | 52 | -USD 497.64 | USD 93.80 | -USD 403.83 | -66.2% | -61.3% | +1.98 / +2.02 | +12.6% | +7.8% |
| tickets / CORE5 / forward / D_intersection | 265 | 3 | -USD 497.64 | USD 8.37 | -USD 489.26 | -66.2% | -65.8% | +1.00 / +1.00 | +1.1% | +0.0% |
| tickets / CORE5 / forward / AB_2.0 | 265 | 59 | -USD 497.64 | USD 125.36 | -USD 372.28 | -66.2% | -63.1% | +1.99 / +1.99 | +16.8% | +9.8% |
| tickets / CORE5 / forward / AC_2.0 | 265 | 49 | -USD 497.64 | USD 80.33 | -USD 417.31 | -66.2% | -62.1% | +2.20 / +2.26 | +10.8% | +7.9% |
| tickets / CORE5 / forward / CD | 265 | 66 | -USD 497.64 | USD 110.88 | -USD 386.76 | -66.2% | -60.3% | +2.22 / +2.27 | +14.9% | +10.2% |
| tickets / CORE5 / forward / ABCD_1.5 | 265 | 91 | -USD 497.64 | USD 183.21 | -USD 314.43 | -66.2% | -59.1% | +2.96 / +3.05 | +24.6% | +19.9% |
| tickets / CORE5 / forward / ABCD_2.0 | 265 | 91 | -USD 497.64 | USD 183.21 | -USD 314.43 | -66.2% | -59.1% | +2.96 / +3.05 | +24.6% | +19.9% |
| tickets / CORE5 / forward / ABCD_3.0 | 265 | 91 | -USD 497.64 | USD 183.21 | -USD 314.43 | -66.2% | -59.1% | +2.96 / +3.05 | +24.6% | +19.9% |
| tickets / CORE5 / forward / ABCD_3.0_intersection | 265 | 82 | -USD 497.64 | USD 169.89 | -USD 327.74 | -66.2% | -60.1% | +2.73 / +2.81 | +22.8% | +17.6% |
| tickets / CORE5 / forward / walkforward | 265 | 53 | -USD 497.64 | USD 143.44 | -USD 354.19 | -66.2% | -58.2% | +2.65 / +2.66 | +19.2% | +13.0% |
| tickets / CORE5 / forward / combined_without_A_2.0 | 265 | 90 | -USD 497.64 | USD 182.25 | -USD 315.39 | -66.2% | -59.1% | +2.94 / +3.03 | +24.4% | +19.7% |
| tickets / CORE5 / forward / only_A_2.0 | 265 | 1 | -USD 497.64 | USD 0.96 | -USD 496.68 | -66.2% | -66.1% | +0.96 / +0.97 | +0.1% | +0.0% |
| tickets / CORE5 / forward / combined_without_B | 265 | 68 | -USD 497.64 | USD 112.82 | -USD 384.82 | -66.2% | -60.2% | +2.24 / +2.29 | +15.1% | +10.4% |
| tickets / CORE5 / forward / only_B | 265 | 23 | -USD 497.64 | USD 70.39 | -USD 427.25 | -66.2% | -66.2% | +1.10 / +1.10 | +9.4% | +0.2% |
| tickets / CORE5 / forward / combined_without_C | 265 | 84 | -USD 497.64 | USD 172.98 | -USD 324.65 | -66.2% | -59.8% | +2.76 / +2.84 | +23.2% | +18.1% |
| tickets / CORE5 / forward / only_C | 265 | 7 | -USD 497.64 | USD 10.22 | -USD 487.41 | -66.2% | -65.7% | +1.77 / +1.72 | +1.4% | +0.9% |
| tickets / CORE5 / forward / combined_without_D | 265 | 82 | -USD 497.64 | USD 169.89 | -USD 327.74 | -66.2% | -60.1% | +2.73 / +2.81 | +22.8% | +17.6% |
| tickets / CORE5 / forward / only_D | 265 | 9 | -USD 497.64 | USD 13.31 | -USD 484.32 | -66.2% | -65.6% | +1.47 / +1.46 | +1.8% | +0.8% |
| tickets / CORE5 / forward / at_least_1_components | 265 | 91 | -USD 497.64 | USD 183.21 | -USD 314.43 | -66.2% | -59.1% | +2.96 / +3.05 | +24.6% | +19.9% |
| tickets / CORE5 / forward / at_least_2_components | 265 | 51 | -USD 497.64 | USD 88.32 | -USD 409.31 | -66.2% | -61.7% | +1.93 / +1.98 | +11.8% | +7.2% |
| tickets / CORE5 / forward / at_least_3_components | 265 | 22 | -USD 497.64 | USD 31.86 | -USD 465.78 | -66.2% | -64.7% | +1.36 / +1.36 | +4.3% | +1.4% |

### All non-NCAAB tickets

| Test | Tickets | Vetoed | Baseline P/L | Savings | Retained P/L | Baseline ROI | Retained ROI | t game / date | Savings excl. top | LODO min |
|---|---|---|---|---|---|---|---|---|---|---|
| tickets / CORE5 / all574scope / A_1.5 | 444 | 18 | -USD 1,107.54 | USD 44.98 | -USD 1,062.56 | -82.4% | -80.7% | +1.41 / +1.71 | +3.4% | +1.6% |
| tickets / CORE5 / all574scope / A_2.0 | 444 | 14 | -USD 1,107.54 | USD 19.06 | -USD 1,088.48 | -82.4% | -82.2% | +1.80 / +1.79 | +1.4% | +0.9% |
| tickets / CORE5 / all574scope / A_3.0 | 444 | 8 | -USD 1,107.54 | USD 9.25 | -USD 1,098.29 | -82.4% | -82.3% | +1.32 / +1.24 | +0.7% | +0.2% |
| tickets / CORE5 / all574scope / A_game_2.0 | 444 | 14 | -USD 1,107.54 | USD 19.06 | -USD 1,088.48 | -82.4% | -82.2% | +1.80 / +1.79 | +1.4% | +0.9% |
| tickets / CORE5 / all574scope / A_prop_2.0 | 444 | 0 | -USD 1,107.54 | USD 0.00 | -USD 1,107.54 | -82.4% | -82.4% | — / — | +0.0% | +0.0% |
| tickets / CORE5 / all574scope / B | 444 | 94 | -USD 1,107.54 | USD 264.57 | -USD 842.97 | -82.4% | -79.1% | +2.79 / +3.06 | +19.8% | +15.9% |
| tickets / CORE5 / all574scope / C | 444 | 58 | -USD 1,107.54 | USD 93.34 | -USD 1,014.20 | -82.4% | -81.1% | +2.61 / +2.70 | +7.0% | +5.8% |
| tickets / CORE5 / all574scope / D | 444 | 73 | -USD 1,107.54 | USD 123.31 | -USD 984.23 | -82.4% | -80.6% | +2.46 / +2.51 | +9.2% | +6.5% |
| tickets / CORE5 / all574scope / D_intersection | 444 | 5 | -USD 1,107.54 | USD 11.36 | -USD 1,096.18 | -82.4% | -82.3% | +1.36 / +1.27 | +0.8% | +0.2% |
| tickets / CORE5 / all574scope / AB_2.0 | 444 | 98 | -USD 1,107.54 | USD 271.90 | -USD 835.64 | -82.4% | -78.9% | +2.83 / +3.13 | +20.3% | +16.4% |
| tickets / CORE5 / all574scope / AC_2.0 | 444 | 65 | -USD 1,107.54 | USD 102.64 | -USD 1,004.91 | -82.4% | -81.0% | +2.59 / +2.67 | +7.7% | +6.1% |
| tickets / CORE5 / all574scope / CD | 444 | 93 | -USD 1,107.54 | USD 149.95 | -USD 957.60 | -82.4% | -80.2% | +2.68 / +2.86 | +11.2% | +8.5% |
| tickets / CORE5 / all574scope / ABCD_1.5 | 444 | 153 | -USD 1,107.54 | USD 362.59 | -USD 744.96 | -82.4% | -77.0% | +3.30 / +4.00 | +27.1% | +22.8% |
| tickets / CORE5 / all574scope / ABCD_2.0 | 444 | 153 | -USD 1,107.54 | USD 362.59 | -USD 744.96 | -82.4% | -77.0% | +3.30 / +4.00 | +27.1% | +22.8% |
| tickets / CORE5 / all574scope / ABCD_3.0 | 444 | 152 | -USD 1,107.54 | USD 361.11 | -USD 746.43 | -82.4% | -77.0% | +3.31 / +4.02 | +27.0% | +22.8% |
| tickets / CORE5 / all574scope / ABCD_3.0_intersection | 444 | 133 | -USD 1,107.54 | USD 333.41 | -USD 774.13 | -82.4% | -77.6% | +3.30 / +3.95 | +24.9% | +21.4% |

### Confirmed all-pregame tickets

| Test | Tickets | Vetoed | Baseline P/L | Savings | Retained P/L | Baseline ROI | Retained ROI | t game / date | Savings excl. top | LODO min |
|---|---|---|---|---|---|---|---|---|---|---|
| tickets / CORE5 / confirmed_pregame / A_1.5 | 305 | 12 | -USD 719.18 | USD 34.20 | -USD 684.98 | -85.0% | -82.6% | +1.12 / +1.40 | +4.1% | +1.2% |
| tickets / CORE5 / confirmed_pregame / A_2.0 | 305 | 8 | -USD 719.18 | USD 8.28 | -USD 710.91 | -85.0% | -84.9% | +1.08 / +1.17 | +1.0% | +0.2% |
| tickets / CORE5 / confirmed_pregame / A_3.0 | 305 | 7 | -USD 719.18 | USD 6.80 | -USD 712.38 | -85.0% | -84.9% | +1.08 / +0.97 | +0.8% | +0.0% |
| tickets / CORE5 / confirmed_pregame / A_game_2.0 | 305 | 8 | -USD 719.18 | USD 8.28 | -USD 710.91 | -85.0% | -84.9% | +1.08 / +1.17 | +1.0% | +0.2% |
| tickets / CORE5 / confirmed_pregame / A_prop_2.0 | 305 | 0 | -USD 719.18 | USD 0.00 | -USD 719.18 | -85.0% | -85.0% | — / — | +0.0% | +0.0% |
| tickets / CORE5 / confirmed_pregame / B | 305 | 63 | -USD 719.18 | USD 159.76 | -USD 559.42 | -85.0% | -83.2% | +2.14 / +2.33 | +22.8% | +13.0% |
| tickets / CORE5 / confirmed_pregame / C | 305 | 49 | -USD 719.18 | USD 74.56 | -USD 644.62 | -85.0% | -83.6% | +2.64 / +2.61 | +8.9% | +7.2% |
| tickets / CORE5 / confirmed_pregame / D | 305 | 53 | -USD 719.18 | USD 84.80 | -USD 634.38 | -85.0% | -83.3% | +2.67 / +2.89 | +10.1% | +8.1% |
| tickets / CORE5 / confirmed_pregame / D_intersection | 305 | 3 | -USD 719.18 | USD 5.42 | -USD 713.77 | -85.0% | -84.9% | +1.57 / +1.36 | +0.6% | +0.3% |
| tickets / CORE5 / confirmed_pregame / AB_2.0 | 305 | 65 | -USD 719.18 | USD 162.19 | -USD 556.99 | -85.0% | -83.1% | +2.12 / +2.33 | +23.1% | +13.1% |
| tickets / CORE5 / confirmed_pregame / AC_2.0 | 305 | 52 | -USD 719.18 | USD 77.98 | -USD 641.21 | -85.0% | -83.5% | +2.64 / +2.69 | +9.3% | +7.6% |
| tickets / CORE5 / confirmed_pregame / CD | 305 | 72 | -USD 719.18 | USD 110.50 | -USD 608.69 | -85.0% | -82.8% | +2.87 / +3.30 | +13.1% | +11.2% |
| tickets / CORE5 / confirmed_pregame / ABCD_1.5 | 305 | 112 | -USD 719.18 | USD 237.00 | -USD 482.18 | -85.0% | -81.0% | +2.64 / +3.04 | +32.0% | +21.6% |
| tickets / CORE5 / confirmed_pregame / ABCD_2.0 | 305 | 112 | -USD 719.18 | USD 237.00 | -USD 482.18 | -85.0% | -81.0% | +2.64 / +3.04 | +32.0% | +21.6% |
| tickets / CORE5 / confirmed_pregame / ABCD_3.0 | 305 | 111 | -USD 719.18 | USD 235.53 | -USD 483.65 | -85.0% | -81.1% | +2.65 / +3.06 | +31.8% | +21.6% |
| tickets / CORE5 / confirmed_pregame / ABCD_3.0_intersection | 305 | 95 | -USD 719.18 | USD 212.26 | -USD 506.92 | -85.0% | -81.8% | +2.59 / +3.02 | +29.0% | +19.9% |

December 26 coverage: {"dec26_tickets": 40, "coverage": {"legs": 1737, "games": 25, "dates": 1, "steam": 19, "game_line_steam": 19, "sharp_prop_steam": 0, "broad_prop_steam": 0, "player_yes": 1146, "player_yes_spread": 866, "player_yes_starter": 0, "player_yes_b2b": 866, "tipoff_sources": {"sportsbook_start_fallback": 1735, "missing": 2}}, "baseline": {"stake": 205.4454, "pnl": -205.5014}}

### December 26 tickets

| Test | Tickets | Vetoed | Baseline P/L | Savings | Retained P/L | Baseline ROI | Retained ROI | t game / date | Savings excl. top | LODO min |
|---|---|---|---|---|---|---|---|---|---|---|
| tickets / Dec26 / A_1.5 | 40 | 0 | -USD 205.50 | USD 0.00 | -USD 205.50 | -100.0% | -100.0% | — / — | +0.0% | +0.0% |
| tickets / Dec26 / A_2.0 | 40 | 0 | -USD 205.50 | USD 0.00 | -USD 205.50 | -100.0% | -100.0% | — / — | +0.0% | +0.0% |
| tickets / Dec26 / A_3.0 | 40 | 0 | -USD 205.50 | USD 0.00 | -USD 205.50 | -100.0% | -100.0% | — / — | +0.0% | +0.0% |
| tickets / Dec26 / A_game_2.0 | 40 | 0 | -USD 205.50 | USD 0.00 | -USD 205.50 | -100.0% | -100.0% | — / — | +0.0% | +0.0% |
| tickets / Dec26 / A_prop_2.0 | 40 | 0 | -USD 205.50 | USD 0.00 | -USD 205.50 | -100.0% | -100.0% | — / — | +0.0% | +0.0% |
| tickets / Dec26 / B | 40 | 13 | -USD 205.50 | USD 79.12 | -USD 126.38 | -100.0% | -100.0% | — / +57.14 | +39.5% | +0.0% |
| tickets / Dec26 / C | 40 | 0 | -USD 205.50 | USD 0.00 | -USD 205.50 | -100.0% | -100.0% | — / — | +0.0% | +0.0% |
| tickets / Dec26 / D | 40 | 0 | -USD 205.50 | USD 0.00 | -USD 205.50 | -100.0% | -100.0% | — / — | +0.0% | +0.0% |
| tickets / Dec26 / D_intersection | 40 | 0 | -USD 205.50 | USD 0.00 | -USD 205.50 | -100.0% | -100.0% | — / — | +0.0% | +0.0% |
| tickets / Dec26 / AB_2.0 | 40 | 13 | -USD 205.50 | USD 79.12 | -USD 126.38 | -100.0% | -100.0% | — / +57.14 | +39.5% | +0.0% |
| tickets / Dec26 / AC_2.0 | 40 | 0 | -USD 205.50 | USD 0.00 | -USD 205.50 | -100.0% | -100.0% | — / — | +0.0% | +0.0% |
| tickets / Dec26 / CD | 40 | 0 | -USD 205.50 | USD 0.00 | -USD 205.50 | -100.0% | -100.0% | — / — | +0.0% | +0.0% |
| tickets / Dec26 / ABCD_1.5 | 40 | 13 | -USD 205.50 | USD 79.12 | -USD 126.38 | -100.0% | -100.0% | — / +57.14 | +39.5% | +0.0% |
| tickets / Dec26 / ABCD_2.0 | 40 | 13 | -USD 205.50 | USD 79.12 | -USD 126.38 | -100.0% | -100.0% | — / +57.14 | +39.5% | +0.0% |
| tickets / Dec26 / ABCD_3.0 | 40 | 13 | -USD 205.50 | USD 79.12 | -USD 126.38 | -100.0% | -100.0% | — / +57.14 | +39.5% | +0.0% |
| tickets / Dec26 / ABCD_3.0_intersection | 40 | 13 | -USD 205.50 | USD 79.12 | -USD 126.38 | -100.0% | -100.0% | — / +57.14 | +39.5% | +0.0% |
| tickets / Dec26 / walkforward | 40 | 13 | -USD 205.50 | USD 79.12 | -USD 126.38 | -100.0% | -100.0% | — / +57.14 | +39.5% | +0.0% |

### December 26 ticket legs

| Test | Legs | Flagged | Flagged bust | Flagged excess (pp) | Excess reduction (pp) | Retained ROI | Savings / original USD 1 | t game / date | Savings excl. top | LODO min |
|---|---|---|---|---|---|---|---|---|---|---|
| ticket_legs / Dec26 / A_1.5 | 1212 | 0 | — | — | +0.00 | -4.6% | +0.0% | — / — | +0.0% | — |
| ticket_legs / Dec26 / A_2.0 | 1212 | 0 | — | — | +0.00 | -4.6% | +0.0% | — / — | +0.0% | — |
| ticket_legs / Dec26 / A_3.0 | 1212 | 0 | — | — | +0.00 | -4.6% | +0.0% | — / — | +0.0% | — |
| ticket_legs / Dec26 / B | 1212 | 252 | +20.2% | +9.82 | +1.68 | -2.8% | +2.4% | +3.66 / — | +2.4% | — |
| ticket_legs / Dec26 / C | 1212 | 0 | — | — | +0.00 | -4.6% | +0.0% | — / — | +0.0% | — |
| ticket_legs / Dec26 / D | 1212 | 0 | — | — | +0.00 | -4.6% | +0.0% | — / — | +0.0% | — |
| ticket_legs / Dec26 / ABCD_2.0 | 1212 | 252 | +20.2% | +9.82 | +1.68 | -2.8% | +2.4% | +3.66 / — | +2.4% | — |

### Real-ticket legs

| Test | Legs | Flagged | Flagged bust | Flagged excess (pp) | Excess reduction (pp) | Retained ROI | Savings / original USD 1 | t game / date | Savings excl. top | LODO min |
|---|---|---|---|---|---|---|---|---|---|---|
| ticket_legs / CORE5 / highprob / A_1.5 | 10074 | 29 | +17.2% | +0.55 | -0.00 | -1.4% | +0.0% | +0.21 / +0.39 | +0.0% | -0.0% |
| ticket_legs / CORE5 / highprob / A_2.0 | 10074 | 22 | +13.6% | -2.95 | -0.01 | -1.5% | -0.0% | -0.19 / -0.46 | -0.0% | -0.0% |
| ticket_legs / CORE5 / highprob / A_3.0 | 10074 | 12 | +25.0% | +8.00 | +0.01 | -1.4% | +0.0% | +0.55 / +0.94 | +0.0% | +0.0% |
| ticket_legs / CORE5 / highprob / A_game_2.0 | 10074 | 22 | +13.6% | -2.95 | -0.01 | -1.5% | -0.0% | -0.19 / -0.46 | -0.0% | -0.0% |
| ticket_legs / CORE5 / highprob / A_prop_2.0 | 10074 | 0 | — | — | +0.00 | -1.5% | +0.0% | — / — | +0.0% | +0.0% |
| ticket_legs / CORE5 / highprob / B | 10074 | 976 | +15.8% | +5.10 | +0.48 | -0.9% | +0.6% | +2.80 / +2.51 | +0.6% | +0.4% |
| ticket_legs / CORE5 / highprob / C | 10074 | 312 | +16.0% | +5.02 | +0.14 | -1.3% | +0.2% | +1.62 / +1.62 | +0.2% | +0.1% |
| ticket_legs / CORE5 / highprob / D | 10074 | 531 | +14.3% | +3.87 | +0.18 | -1.3% | +0.3% | +0.82 / +0.96 | +0.3% | -0.0% |
| ticket_legs / CORE5 / highprob / D_intersection | 10074 | 9 | +33.3% | +27.22 | +0.02 | -1.4% | +0.0% | +1.23 / +1.02 | +0.0% | -0.0% |
| ticket_legs / CORE5 / highprob / AB_2.0 | 10074 | 998 | +15.7% | +4.92 | +0.47 | -0.9% | +0.6% | +2.75 / +2.49 | +0.6% | +0.4% |
| ticket_legs / CORE5 / highprob / AC_2.0 | 10074 | 334 | +15.9% | +4.49 | +0.13 | -1.3% | +0.2% | +1.53 / +1.62 | +0.2% | +0.1% |
| ticket_legs / CORE5 / highprob / CD | 10074 | 794 | +15.6% | +5.08 | +0.38 | -1.0% | +0.5% | +1.54 / +1.34 | +0.5% | +0.1% |
| ticket_legs / CORE5 / highprob / ABCD_1.5 | 10074 | 1695 | +15.6% | +5.00 | +0.89 | -0.5% | +1.1% | +2.76 / +2.57 | +1.1% | +0.7% |
| ticket_legs / CORE5 / highprob / ABCD_2.0 | 10074 | 1688 | +15.6% | +4.97 | +0.88 | -0.5% | +1.0% | +2.73 / +2.53 | +1.0% | +0.7% |
| ticket_legs / CORE5 / highprob / ABCD_3.0 | 10074 | 1678 | +15.7% | +5.10 | +0.90 | -0.5% | +1.1% | +2.79 / +2.55 | +1.1% | +0.7% |
| ticket_legs / CORE5 / highprob / ABCD_3.0_intersection | 10074 | 1275 | +15.8% | +5.12 | +0.65 | -0.7% | +0.8% | +3.28 / +2.98 | +0.8% | +0.6% |
| ticket_legs / CORE5 / all_legs / B | 11970 | 1088 | +17.8% | +5.32 | +0.44 | -1.5% | +0.6% | +2.80 / +2.77 | +0.6% | +0.4% |
| ticket_legs / CORE5 / all_legs / ABCD_2.0 | 11970 | 1800 | +16.8% | +5.11 | +0.75 | -1.2% | +1.0% | +2.72 / +2.41 | +1.0% | +0.6% |
| ticket_legs / CORE5 / broad_prop_0.015 | 10074 | 0 | — | — | +0.00 | -1.5% | +0.0% | — / — | +0.0% | +0.0% |
| ticket_legs / CORE5 / broad_prop_0.020 | 10074 | 0 | — | — | +0.00 | -1.5% | +0.0% | — / — | +0.0% | +0.0% |
| ticket_legs / CORE5 / broad_prop_0.030 | 10074 | 0 | — | — | +0.00 | -1.5% | +0.0% | — / — | +0.0% | +0.0% |

### Chronological folds

| Test | Tickets | Vetoed | Baseline P/L | Savings | Retained P/L | Baseline ROI | Retained ROI | t game / date | Savings excl. top | LODO min |
|---|---|---|---|---|---|---|---|---|---|---|
| tickets / CORE5 / fold1 / A_2.0 | 16 | 0 | -USD 53.97 | USD 0.00 | -USD 53.97 | -68.3% | -68.3% | — / — | +0.0% | +0.0% |
| tickets / CORE5 / fold1 / B | 16 | 0 | -USD 53.97 | USD 0.00 | -USD 53.97 | -68.3% | -68.3% | — / — | +0.0% | +0.0% |
| tickets / CORE5 / fold1 / C | 16 | 0 | -USD 53.97 | USD 0.00 | -USD 53.97 | -68.3% | -68.3% | — / — | +0.0% | +0.0% |
| tickets / CORE5 / fold1 / D | 16 | 0 | -USD 53.97 | USD 0.00 | -USD 53.97 | -68.3% | -68.3% | — / — | +0.0% | +0.0% |
| tickets / CORE5 / fold1 / ABCD_2.0 | 16 | 0 | -USD 53.97 | USD 0.00 | -USD 53.97 | -68.3% | -68.3% | — / — | +0.0% | +0.0% |
| tickets / CORE5 / fold1 / walkforward | 16 | 0 | -USD 53.97 | USD 0.00 | -USD 53.97 | -68.3% | -68.3% | — / — | +0.0% | +0.0% |
| tickets / CORE5 / fold2 / A_2.0 | 45 | 0 | -USD 149.63 | USD 0.00 | -USD 149.63 | -83.0% | -83.0% | — / — | +0.0% | +0.0% |
| tickets / CORE5 / fold2 / B | 45 | 2 | -USD 149.63 | USD 7.39 | -USD 142.24 | -83.0% | -82.2% | +1.80 / +1.95 | +4.3% | +2.4% |
| tickets / CORE5 / fold2 / C | 45 | 2 | -USD 149.63 | USD 3.81 | -USD 145.82 | -83.0% | -82.6% | +0.85 / +0.89 | +2.2% | +0.0% |
| tickets / CORE5 / fold2 / D | 45 | 0 | -USD 149.63 | USD 0.00 | -USD 149.63 | -83.0% | -83.0% | — / — | +0.0% | +0.0% |
| tickets / CORE5 / fold2 / ABCD_2.0 | 45 | 4 | -USD 149.63 | USD 11.20 | -USD 138.43 | -83.0% | -81.8% | +1.88 / +2.20 | +6.5% | +4.4% |
| tickets / CORE5 / fold2 / walkforward | 45 | 0 | -USD 149.63 | USD 0.00 | -USD 149.63 | -83.0% | -83.0% | — / — | +0.0% | +0.0% |
| tickets / CORE5 / fold3 / A_2.0 | 41 | 0 | -USD 59.41 | USD 0.00 | -USD 59.41 | -96.5% | -96.5% | — / — | +0.0% | +0.0% |
| tickets / CORE5 / fold3 / B | 41 | 3 | -USD 59.41 | USD 5.16 | -USD 54.25 | -96.5% | -96.2% | +1.34 / +1.23 | +8.6% | +2.4% |
| tickets / CORE5 / fold3 / C | 41 | 0 | -USD 59.41 | USD 0.00 | -USD 59.41 | -96.5% | -96.5% | — / — | +0.0% | +0.0% |
| tickets / CORE5 / fold3 / D | 41 | 0 | -USD 59.41 | USD 0.00 | -USD 59.41 | -96.5% | -96.5% | — / — | +0.0% | +0.0% |
| tickets / CORE5 / fold3 / ABCD_2.0 | 41 | 3 | -USD 59.41 | USD 5.16 | -USD 54.25 | -96.5% | -96.2% | +1.34 / +1.23 | +8.6% | +2.4% |
| tickets / CORE5 / fold3 / walkforward | 41 | 0 | -USD 59.41 | USD 0.00 | -USD 59.41 | -96.5% | -96.5% | — / — | +0.0% | +0.0% |
| tickets / CORE5 / fold4 / A_2.0 | 49 | 0 | USD 31.64 | USD 0.00 | USD 31.64 | +32.8% | +32.8% | — / — | +0.0% | +0.0% |
| tickets / CORE5 / fold4 / B | 49 | 3 | USD 31.64 | USD 4.63 | USD 36.28 | +32.8% | +39.5% | +1.10 / +1.03 | +5.1% | +1.0% |
| tickets / CORE5 / fold4 / C | 49 | 12 | USD 31.64 | USD 17.36 | USD 49.00 | +32.8% | +61.9% | +1.23 / +1.86 | +19.1% | +5.1% |
| tickets / CORE5 / fold4 / D | 49 | 12 | USD 31.64 | USD 17.83 | USD 49.47 | +32.8% | +62.8% | +1.25 / +2.15 | +19.7% | +8.4% |
| tickets / CORE5 / fold4 / ABCD_2.0 | 49 | 16 | USD 31.64 | USD 23.02 | USD 54.66 | +32.8% | +74.3% | +1.59 / +2.65 | +25.4% | +15.1% |
| tickets / CORE5 / fold4 / walkforward | 49 | 0 | USD 31.64 | USD 0.00 | USD 31.64 | +32.8% | +32.8% | — / — | +0.0% | +0.0% |
| tickets / CORE5 / fold5 / A_2.0 | 18 | 0 | -USD 25.89 | USD 0.00 | -USD 25.89 | -100.0% | -100.0% | — / — | +0.0% | +0.0% |
| tickets / CORE5 / fold5 / B | 18 | 2 | -USD 25.89 | USD 4.44 | -USD 21.45 | -100.0% | -100.0% | +1.12 / +1.12 | +17.9% | +8.9% |
| tickets / CORE5 / fold5 / C | 18 | 2 | -USD 25.89 | USD 2.12 | -USD 23.77 | -100.0% | -100.0% | +1.11 / +1.11 | +8.5% | +0.0% |
| tickets / CORE5 / fold5 / D | 18 | 8 | -USD 25.89 | USD 12.90 | -USD 12.98 | -100.0% | -100.0% | +3.79 / +3.79 | +47.7% | +35.3% |
| tickets / CORE5 / fold5 / ABCD_2.0 | 18 | 11 | -USD 25.89 | USD 17.36 | -USD 8.52 | -100.0% | -100.0% | +8.81 / +8.81 | +65.7% | +63.8% |
| tickets / CORE5 / fold5 / walkforward | 18 | 0 | -USD 25.89 | USD 0.00 | -USD 25.89 | -100.0% | -100.0% | — / — | +0.0% | +0.0% |
| tickets / CORE5 / fold6 / A_2.0 | 96 | 13 | -USD 240.38 | USD 17.58 | -USD 222.80 | -77.9% | -76.5% | +1.22 / +1.23 | +5.8% | +3.7% |
| tickets / CORE5 / fold6 / B | 96 | 46 | -USD 240.38 | USD 97.88 | -USD 142.50 | -77.9% | -81.8% | +2.11 / +2.07 | +42.7% | +22.1% |
| tickets / CORE5 / fold6 / C | 96 | 27 | -USD 240.38 | USD 49.23 | -USD 191.15 | -77.9% | -73.7% | +1.36 / +1.37 | +16.2% | +11.7% |
| tickets / CORE5 / fold6 / D | 96 | 32 | -USD 240.38 | USD 63.07 | -USD 177.31 | -77.9% | -72.2% | +1.21 / +1.20 | +20.7% | +9.1% |
| tickets / CORE5 / fold6 / ABCD_2.0 | 96 | 57 | -USD 240.38 | USD 126.46 | -USD 113.91 | -77.9% | -78.2% | +2.72 / +2.70 | +52.1% | +32.6% |
| tickets / CORE5 / fold6 / walkforward | 96 | 53 | -USD 240.38 | USD 143.44 | -USD 96.94 | -77.9% | -58.7% | +4.80 / +4.53 | +47.2% | +38.9% |

### NCAAB shadow tickets

| Test | Tickets | Vetoed | Baseline P/L | Savings | Retained P/L | Baseline ROI | Retained ROI | t game / date | Savings excl. top | LODO min |
|---|---|---|---|---|---|---|---|---|---|---|
| tickets / NCAAB / all / A_1.5 | 130 | 4 | -USD 183.10 | USD 12.82 | -USD 170.28 | -99.0% | -96.2% | +1.85 / +1.88 | +7.0% | +4.1% |
| tickets / NCAAB / all / A_2.0 | 130 | 2 | -USD 183.10 | USD 6.35 | -USD 176.75 | -99.0% | -96.4% | +1.10 / +1.10 | +3.5% | +0.5% |
| tickets / NCAAB / all / A_3.0 | 130 | 2 | -USD 183.10 | USD 6.35 | -USD 176.75 | -99.0% | -96.4% | +1.10 / +1.10 | +3.5% | +0.5% |
| tickets / NCAAB / all / A_game_2.0 | 130 | 2 | -USD 183.10 | USD 6.35 | -USD 176.75 | -99.0% | -96.4% | +1.10 / +1.10 | +3.5% | +0.5% |
| tickets / NCAAB / all / A_prop_2.0 | 130 | 0 | -USD 183.10 | USD 0.00 | -USD 183.10 | -99.0% | -99.0% | — / — | +0.0% | +0.0% |
| tickets / NCAAB / all / B | 130 | 28 | -USD 183.10 | USD 48.55 | -USD 134.55 | -99.0% | -98.6% | +3.02 / +3.60 | +26.6% | +22.3% |
| tickets / NCAAB / all / C | 130 | 23 | -USD 183.10 | USD 26.10 | -USD 157.00 | -99.0% | -98.8% | +2.11 / +1.86 | +14.3% | +8.8% |
| tickets / NCAAB / all / D | 130 | 12 | -USD 183.10 | USD 14.50 | -USD 168.60 | -99.0% | -98.9% | +1.49 / +1.32 | +7.9% | +3.0% |
| tickets / NCAAB / all / D_intersection | 130 | 0 | -USD 183.10 | USD 0.00 | -USD 183.10 | -99.0% | -99.0% | — / — | +0.0% | +0.0% |
| tickets / NCAAB / all / AB_2.0 | 130 | 30 | -USD 183.10 | USD 54.90 | -USD 128.20 | -99.0% | -95.1% | +3.26 / +3.80 | +30.1% | +26.0% |
| tickets / NCAAB / all / AC_2.0 | 130 | 25 | -USD 183.10 | USD 32.45 | -USD 150.65 | -99.0% | -95.8% | +2.44 / +2.22 | +17.8% | +12.9% |
| tickets / NCAAB / all / CD | 130 | 24 | -USD 183.10 | USD 27.16 | -USD 155.94 | -99.0% | -98.8% | +2.16 / +1.91 | +14.9% | +9.4% |
| tickets / NCAAB / all / ABCD_1.5 | 130 | 37 | -USD 183.10 | USD 62.30 | -USD 120.80 | -99.0% | -94.8% | +3.80 / +4.32 | +34.1% | +30.2% |
| tickets / NCAAB / all / ABCD_2.0 | 130 | 37 | -USD 183.10 | USD 62.30 | -USD 120.80 | -99.0% | -94.8% | +3.80 / +4.32 | +34.1% | +30.2% |
| tickets / NCAAB / all / ABCD_3.0 | 130 | 37 | -USD 183.10 | USD 62.30 | -USD 120.80 | -99.0% | -94.8% | +3.80 / +4.32 | +34.1% | +30.2% |
| tickets / NCAAB / all / ABCD_3.0_intersection | 130 | 37 | -USD 183.10 | USD 62.30 | -USD 120.80 | -99.0% | -94.8% | +3.80 / +4.32 | +34.1% | +30.2% |
| tickets / NCAAB / forward / walkforward | 118 | 7 | -USD 152.81 | USD 9.29 | -USD 143.52 | -95.8% | -95.6% | +0.98 / +0.96 | +5.9% | +0.0% |

### All 574 tickets, including NCAAB shadow

| Test | Tickets | Vetoed | Baseline P/L | Savings | Retained P/L | Baseline ROI | Retained ROI | t game / date | Savings excl. top | LODO min |
|---|---|---|---|---|---|---|---|---|---|---|
| tickets / ALL574_including_shadow / A_1.5 | 574 | 22 | -USD 1,290.64 | USD 57.80 | -USD 1,232.84 | -84.4% | -82.5% | +1.82 / +2.17 | +3.8% | +2.3% |
| tickets / ALL574_including_shadow / A_2.0 | 574 | 16 | -USD 1,290.64 | USD 25.40 | -USD 1,265.24 | -84.4% | -83.9% | +2.27 / +2.19 | +1.7% | +1.2% |
| tickets / ALL574_including_shadow / A_3.0 | 574 | 10 | -USD 1,290.64 | USD 15.59 | -USD 1,275.05 | -84.4% | -84.0% | +1.92 / +1.71 | +1.0% | +0.6% |
| tickets / ALL574_including_shadow / A_game_2.0 | 574 | 16 | -USD 1,290.64 | USD 25.40 | -USD 1,265.24 | -84.4% | -83.9% | +2.27 / +2.19 | +1.7% | +1.2% |
| tickets / ALL574_including_shadow / A_prop_2.0 | 574 | 0 | -USD 1,290.64 | USD 0.00 | -USD 1,290.64 | -84.4% | -84.4% | — / — | +0.0% | +0.0% |
| tickets / ALL574_including_shadow / B | 574 | 122 | -USD 1,290.64 | USD 313.12 | -USD 977.52 | -84.4% | -81.3% | +3.12 / +3.51 | +20.6% | +17.2% |
| tickets / ALL574_including_shadow / C | 574 | 81 | -USD 1,290.64 | USD 119.44 | -USD 1,171.20 | -84.4% | -83.1% | +2.91 / +2.88 | +7.8% | +6.2% |
| tickets / ALL574_including_shadow / D | 574 | 85 | -USD 1,290.64 | USD 137.81 | -USD 1,152.83 | -84.4% | -82.9% | +2.54 / +2.47 | +9.0% | +6.1% |
| tickets / ALL574_including_shadow / D_intersection | 574 | 5 | -USD 1,290.64 | USD 11.36 | -USD 1,279.28 | -84.4% | -84.3% | +1.39 / +1.28 | +0.7% | +0.2% |
| tickets / ALL574_including_shadow / AB_2.0 | 574 | 128 | -USD 1,290.64 | USD 326.80 | -USD 963.84 | -84.4% | -80.8% | +3.26 / +3.69 | +21.5% | +18.1% |
| tickets / ALL574_including_shadow / AC_2.0 | 574 | 90 | -USD 1,290.64 | USD 135.09 | -USD 1,155.55 | -84.4% | -82.6% | +2.99 / +2.94 | +8.9% | +6.9% |
| tickets / ALL574_including_shadow / CD | 574 | 117 | -USD 1,290.64 | USD 177.11 | -USD 1,113.53 | -84.4% | -82.4% | +2.93 / +2.97 | +11.6% | +8.7% |
| tickets / ALL574_including_shadow / ABCD_1.5 | 574 | 190 | -USD 1,290.64 | USD 424.88 | -USD 865.76 | -84.4% | -79.0% | +3.75 / +4.57 | +27.9% | +24.2% |
| tickets / ALL574_including_shadow / ABCD_2.0 | 574 | 190 | -USD 1,290.64 | USD 424.88 | -USD 865.76 | -84.4% | -79.0% | +3.75 / +4.57 | +27.9% | +24.2% |
| tickets / ALL574_including_shadow / ABCD_3.0 | 574 | 189 | -USD 1,290.64 | USD 423.41 | -USD 867.23 | -84.4% | -79.1% | +3.77 / +4.59 | +27.8% | +24.2% |
| tickets / ALL574_including_shadow / ABCD_3.0_intersection | 574 | 170 | -USD 1,290.64 | USD 395.71 | -USD 894.93 | -84.4% | -79.6% | +3.77 / +4.56 | +26.0% | +23.0% |

### Board — NBA

| Test | Legs | Flagged | Flagged bust | Flagged excess (pp) | Excess reduction (pp) | Retained ROI | Savings / original USD 1 | t game / date | Savings excl. top | LODO min |
|---|---|---|---|---|---|---|---|---|---|---|
| board / NBA / all / A_1.5 | 20700 | 539 | +21.2% | +7.87 | +0.17 | -2.2% | +0.3% | +2.50 / +2.43 | +0.3% | +0.2% |
| board / NBA / all / A_2.0 | 20700 | 340 | +23.2% | +9.41 | +0.13 | -2.2% | +0.2% | +2.38 / +2.61 | +0.2% | +0.2% |
| board / NBA / all / A_3.0 | 20700 | 140 | +22.1% | +7.36 | +0.04 | -2.3% | +0.1% | +1.20 / +1.32 | +0.1% | +0.0% |
| board / NBA / all / B | 20700 | 8054 | +12.0% | +1.01 | -0.30 | -2.7% | +0.7% | +3.78 / +2.67 | +0.7% | +0.5% |
| board / NBA / all / C | 20700 | 432 | +13.0% | +1.01 | -0.01 | -2.4% | +0.0% | +1.15 / +1.37 | +0.0% | +0.0% |
| board / NBA / all / D | 20700 | 739 | +14.3% | +1.26 | -0.01 | -2.4% | +0.1% | +1.33 / +1.17 | +0.1% | +0.0% |
| board / NBA / all / ABCD_2.0 | 20700 | 8633 | +12.5% | +1.37 | -0.08 | -2.4% | +1.0% | +4.49 / +3.24 | +1.0% | +0.8% |

### Board — NFL

| Test | Legs | Flagged | Flagged bust | Flagged excess (pp) | Excess reduction (pp) | Retained ROI | Savings / original USD 1 | t game / date | Savings excl. top | LODO min |
|---|---|---|---|---|---|---|---|---|---|---|
| board / NFL / all / A_1.5 | 9748 | 108 | +13.0% | -0.03 | -0.00 | -1.0% | +0.0% | +0.20 / +0.15 | +0.0% | -0.1% |
| board / NFL / all / A_2.0 | 9748 | 84 | +10.7% | -2.36 | -0.02 | -1.0% | -0.0% | -0.29 / -0.24 | -0.0% | -0.1% |
| board / NFL / all / A_3.0 | 9748 | 59 | +13.6% | +0.12 | -0.00 | -1.0% | +0.0% | +0.25 / +0.17 | +0.0% | -0.0% |
| board / NFL / all / B | 9748 | 8226 | +9.8% | +0.42 | +0.63 | -0.5% | +0.9% | +1.43 / +1.40 | +0.9% | +0.5% |
| board / NFL / all / C | 9748 | 120 | +19.2% | +4.04 | +0.05 | -0.9% | +0.1% | +1.10 / +1.08 | +0.1% | +0.0% |
| board / NFL / all / D | 9748 | 1 | +0.0% | -16.00 | -0.00 | -1.0% | -0.0% | -1.00 / -1.03 | -0.0% | -0.0% |
| board / NFL / all / ABCD_2.0 | 9748 | 8345 | +9.8% | +0.41 | +0.65 | -0.4% | +0.9% | +1.44 / +1.42 | +0.9% | +0.5% |

### Board — NHL

| Test | Legs | Flagged | Flagged bust | Flagged excess (pp) | Excess reduction (pp) | Retained ROI | Savings / original USD 1 | t game / date | Savings excl. top | LODO min |
|---|---|---|---|---|---|---|---|---|---|---|
| board / NHL / all / A_1.5 | 3319 | 68 | +11.8% | -3.18 | -0.06 | -0.5% | -0.1% | -0.57 / -0.57 | -0.1% | -0.1% |
| board / NHL / all / A_2.0 | 3319 | 49 | +10.2% | -5.76 | -0.08 | -0.6% | -0.1% | -1.11 / -1.11 | -0.1% | -0.1% |
| board / NHL / all / A_3.0 | 3319 | 25 | +16.0% | -1.20 | -0.01 | -0.5% | -0.0% | -0.03 / -0.03 | -0.0% | -0.0% |
| board / NHL / all / B | 3319 | 25 | +12.0% | +7.32 | +0.06 | -0.4% | +0.1% | +1.23 / +1.24 | +0.1% | +0.0% |
| board / NHL / all / C | 3319 | 0 | — | — | +0.00 | -0.5% | +0.0% | — / — | +0.0% | +0.0% |
| board / NHL / all / D | 3319 | 0 | — | — | +0.00 | -0.5% | +0.0% | — / — | +0.0% | +0.0% |
| board / NHL / all / ABCD_2.0 | 3319 | 74 | +10.8% | -1.34 | -0.02 | -0.5% | -0.0% | -0.21 / -0.22 | -0.0% | -0.1% |

### Board — NCAAF

| Test | Legs | Flagged | Flagged bust | Flagged excess (pp) | Excess reduction (pp) | Retained ROI | Savings / original USD 1 | t game / date | Savings excl. top | LODO min |
|---|---|---|---|---|---|---|---|---|---|---|
| board / NCAAF / all / A_1.5 | 17044 | 0 | — | — | +0.00 | -4.1% | +0.0% | — / — | +0.0% | +0.0% |
| board / NCAAF / all / A_2.0 | 17044 | 0 | — | — | +0.00 | -4.1% | +0.0% | — / — | +0.0% | +0.0% |
| board / NCAAF / all / A_3.0 | 17044 | 0 | — | — | +0.00 | -4.1% | +0.0% | — / — | +0.0% | +0.0% |
| board / NCAAF / all / B | 17044 | 0 | — | — | +0.00 | -4.1% | +0.0% | — / — | +0.0% | +0.0% |
| board / NCAAF / all / C | 17044 | 0 | — | — | +0.00 | -4.1% | +0.0% | — / — | +0.0% | +0.0% |
| board / NCAAF / all / D | 17044 | 0 | — | — | +0.00 | -4.1% | +0.0% | — / — | +0.0% | +0.0% |
| board / NCAAF / all / ABCD_2.0 | 17044 | 0 | — | — | +0.00 | -4.1% | +0.0% | — / — | +0.0% | +0.0% |

### Board — MLB

| Test | Legs | Flagged | Flagged bust | Flagged excess (pp) | Excess reduction (pp) | Retained ROI | Savings / original USD 1 | t game / date | Savings excl. top | LODO min |
|---|---|---|---|---|---|---|---|---|---|---|
| board / MLB / all / A_1.5 | 0 | 0 | — | — | — | — | — | — / — | — | — |
| board / MLB / all / A_2.0 | 0 | 0 | — | — | — | — | — | — / — | — | — |
| board / MLB / all / A_3.0 | 0 | 0 | — | — | — | — | — | — / — | — | — |
| board / MLB / all / B | 0 | 0 | — | — | — | — | — | — / — | — | — |
| board / MLB / all / C | 0 | 0 | — | — | — | — | — | — / — | — | — |
| board / MLB / all / D | 0 | 0 | — | — | — | — | — | — / — | — | — |
| board / MLB / all / ABCD_2.0 | 0 | 0 | — | — | — | — | — | — / — | — | — |

### Board — NCAAB

| Test | Legs | Flagged | Flagged bust | Flagged excess (pp) | Excess reduction (pp) | Retained ROI | Savings / original USD 1 | t game / date | Savings excl. top | LODO min |
|---|---|---|---|---|---|---|---|---|---|---|
| board / NCAAB / all / A_1.5 | 31908 | 162 | +13.6% | +1.36 | -0.01 | -3.6% | +0.0% | +0.46 / +0.74 | +0.0% | -0.0% |
| board / NCAAB / all / A_2.0 | 31908 | 107 | +14.0% | +1.08 | -0.01 | -3.6% | +0.0% | +0.36 / +0.64 | +0.0% | -0.0% |
| board / NCAAB / all / A_3.0 | 31908 | 45 | +8.9% | -4.82 | -0.01 | -3.6% | -0.0% | -0.73 / -0.60 | -0.0% | -0.0% |
| board / NCAAB / all / A_game_2.0 | 31908 | 107 | +14.0% | +1.08 | -0.01 | -3.6% | +0.0% | +0.36 / +0.64 | +0.0% | -0.0% |
| board / NCAAB / all / A_prop_2.0 | 31908 | 0 | — | — | +0.00 | -3.6% | +0.0% | — / — | +0.0% | +0.0% |
| board / NCAAB / all / B | 31908 | 0 | — | — | +0.00 | -3.6% | +0.0% | — / — | +0.0% | +0.0% |
| board / NCAAB / all / C | 31908 | 0 | — | — | +0.00 | -3.6% | +0.0% | — / — | +0.0% | +0.0% |
| board / NCAAB / all / D | 31908 | 0 | — | — | +0.00 | -3.6% | +0.0% | — / — | +0.0% | +0.0% |
| board / NCAAB / all / D_intersection | 31908 | 0 | — | — | +0.00 | -3.6% | +0.0% | — / — | +0.0% | +0.0% |
| board / NCAAB / all / AB_2.0 | 31908 | 107 | +14.0% | +1.08 | -0.01 | -3.6% | +0.0% | +0.36 / +0.64 | +0.0% | -0.0% |
| board / NCAAB / all / AC_2.0 | 31908 | 107 | +14.0% | +1.08 | -0.01 | -3.6% | +0.0% | +0.36 / +0.64 | +0.0% | -0.0% |
| board / NCAAB / all / CD | 31908 | 0 | — | — | +0.00 | -3.6% | +0.0% | — / — | +0.0% | +0.0% |
| board / NCAAB / all / ABCD_1.5 | 31908 | 162 | +13.6% | +1.36 | -0.01 | -3.6% | +0.0% | +0.46 / +0.74 | +0.0% | -0.0% |
| board / NCAAB / all / ABCD_2.0 | 31908 | 107 | +14.0% | +1.08 | -0.01 | -3.6% | +0.0% | +0.36 / +0.64 | +0.0% | -0.0% |
| board / NCAAB / all / ABCD_3.0 | 31908 | 45 | +8.9% | -4.82 | -0.01 | -3.6% | -0.0% | -0.73 / -0.60 | -0.0% | -0.0% |
| board / NCAAB / all / ABCD_3.0_intersection | 31908 | 45 | +8.9% | -4.82 | -0.01 | -3.6% | -0.0% | -0.73 / -0.60 | -0.0% | -0.0% |

### Board liquidity sensitivity

| Test | Legs | Flagged | Flagged bust | Flagged excess (pp) | Excess reduction (pp) | Retained ROI | Savings / original USD 1 | t game / date | Savings excl. top | LODO min |
|---|---|---|---|---|---|---|---|---|---|---|
| board / CORE5 / spread<=0.05 / A_2.0 | 45682 | 473 | +19.7% | +5.75 | +0.05 | -1.8% | +0.1% | +2.05 / +2.12 | +0.1% | +0.1% |
| board / CORE5 / spread<=0.05 / C | 45682 | 523 | +14.1% | +1.44 | +0.00 | -1.9% | +0.0% | +1.50 / +1.56 | +0.0% | +0.0% |
| board / CORE5 / spread<=0.05 / D | 45682 | 688 | +14.8% | +1.66 | +0.01 | -1.9% | +0.0% | +1.49 / +1.26 | +0.0% | +0.0% |
| board / CORE5 / spread<=0.05 / ABCD_2.0 | 45682 | 16698 | +11.2% | +0.89 | -0.09 | -2.0% | +0.6% | +3.76 / +3.13 | +0.6% | +0.5% |

### Board — player_yes

| Test | Legs | Flagged | Flagged bust | Flagged excess (pp) | Excess reduction (pp) | Retained ROI | Savings / original USD 1 | t game / date | Savings excl. top | LODO min |
|---|---|---|---|---|---|---|---|---|---|---|
| board / CORE5 / player_yes / A_2.0 | 4266 | 0 | — | — | +0.00 | -1.0% | +0.0% | — / — | +0.0% | +0.0% |
| board / CORE5 / player_yes / C | 4266 | 552 | +14.3% | +1.67 | +0.23 | -0.7% | +0.4% | +1.59 / +1.77 | +0.4% | +0.3% |
| board / CORE5 / player_yes / D | 4266 | 740 | +14.3% | +1.23 | +0.24 | -0.7% | +0.4% | +1.31 / +1.16 | +0.4% | +0.2% |
| board / CORE5 / player_yes / ABCD_2.0 | 4266 | 3582 | +13.5% | +0.43 | +1.73 | +0.9% | +1.1% | +1.79 / +1.78 | +1.2% | +0.9% |

### Board — player_no

| Test | Legs | Flagged | Flagged bust | Flagged excess (pp) | Excess reduction (pp) | Retained ROI | Savings / original USD 1 | t game / date | Savings excl. top | LODO min |
|---|---|---|---|---|---|---|---|---|---|---|
| board / CORE5 / player_no / A_2.0 | 16021 | 0 | — | — | +0.00 | -1.6% | +0.0% | — / — | +0.0% | +0.0% |
| board / CORE5 / player_no / C | 16021 | 0 | — | — | +0.00 | -1.6% | +0.0% | — / — | +0.0% | +0.0% |
| board / CORE5 / player_no / D | 16021 | 0 | — | — | +0.00 | -1.6% | +0.0% | — / — | +0.0% | +0.0% |
| board / CORE5 / player_no / ABCD_2.0 | 16021 | 12997 | +10.2% | +0.84 | +0.08 | -1.6% | +1.3% | +3.06 / +3.05 | +1.3% | +1.1% |

### Board — game_team

| Test | Legs | Flagged | Flagged bust | Flagged excess (pp) | Excess reduction (pp) | Retained ROI | Savings / original USD 1 | t game / date | Savings excl. top | LODO min |
|---|---|---|---|---|---|---|---|---|---|---|
| board / CORE5 / game_team / A_2.0 | 17112 | 139 | +17.3% | +3.25 | +0.01 | -3.1% | +0.0% | +1.00 / +0.89 | +0.0% | +0.0% |
| board / CORE5 / game_team / C | 17112 | 0 | — | — | +0.00 | -3.1% | +0.0% | — / — | +0.0% | +0.0% |
| board / CORE5 / game_team / D | 17112 | 0 | — | — | +0.00 | -3.1% | +0.0% | — / — | +0.0% | +0.0% |
| board / CORE5 / game_team / ABCD_2.0 | 17112 | 139 | +17.3% | +3.25 | +0.01 | -3.1% | +0.0% | +1.00 / +0.89 | +0.0% | +0.0% |

### Board — game_total

| Test | Legs | Flagged | Flagged bust | Flagged excess (pp) | Excess reduction (pp) | Retained ROI | Savings / original USD 1 | t game / date | Savings excl. top | LODO min |
|---|---|---|---|---|---|---|---|---|---|---|
| board / CORE5 / game_total / A_2.0 | 13412 | 334 | +20.7% | +6.79 | +0.11 | -3.4% | +0.2% | +1.78 / +1.92 | +0.2% | +0.2% |
| board / CORE5 / game_total / C | 13412 | 0 | — | — | +0.00 | -3.6% | +0.0% | — / — | +0.0% | +0.0% |
| board / CORE5 / game_total / D | 13412 | 0 | — | — | +0.00 | -3.6% | +0.0% | — / — | +0.0% | +0.0% |
| board / CORE5 / game_total / ABCD_2.0 | 13412 | 334 | +20.7% | +6.79 | +0.11 | -3.4% | +0.2% | +1.78 / +1.92 | +0.2% | +0.2% |

Walk-forward daily folds: 67; training/test game overlap: 0; later tickets purged for cross-date game overlap: 191.

## Track 2 — Intraday pregame sharp-to-soft lag


### Total — pooled

| Test | Bets | Signals | Fill rate | ROI | t game / date | ROI excl. top | LODO min | CLV (pp) | EV at close |
|---|---|---|---|---|---|---|---|---|---|
| CORE5 / Total / all / clean / edge>=0.02 / contemporaneous | 2038 | 2038 | +100.0% | +6.8% | +3.38 / +3.44 | +6.7% | +6.5% | +4.12 | +3.0% |
| CORE5 / Total / forward / clean / edge>=0.02 / contemporaneous | 1952 | 1952 | +100.0% | +6.3% | +3.06 / +3.13 | +6.2% | +6.0% | +4.09 | +3.0% |
| CORE5 / Total / all / clean / edge>=0.02 / next | 1849 | 2038 | +90.7% | +5.3% | +2.48 / +2.52 | +5.2% | +5.0% | +3.05 | +1.0% |
| CORE5 / Total / forward / clean / edge>=0.02 / next | 1769 | 1952 | +90.6% | +5.2% | +2.41 / +2.47 | +5.2% | +4.9% | +3.13 | +1.1% |
| CORE5 / Total / all / clean / edge>=0.02 / delay30 | 275 | 2038 | +13.5% | +8.2% | +1.44 / +1.37 | +7.8% | +7.2% | +1.59 | -1.5% |
| CORE5 / Total / forward / clean / edge>=0.02 / delay30 | 197 | 1952 | +10.1% | +8.8% | +1.30 / +1.26 | +8.3% | +7.5% | +1.80 | -1.2% |
| CORE5 / Total / all / clean / edge>=0.02 / next_conditional | 1059 | 2038 | +52.0% | +6.8% | +2.44 / +2.45 | +6.6% | +6.4% | +4.28 | +3.3% |
| CORE5 / Total / forward / clean / edge>=0.02 / next_conditional | 1049 | 1952 | +53.7% | +6.7% | +2.41 / +2.42 | +6.6% | +6.3% | +4.28 | +3.3% |
| CORE5 / Total / all / clean / edge>=0.02 / delay30_conditional | 25 | 2038 | +1.2% | -8.2% | -0.42 / -0.44 | -12.6% | -16.9% | +6.34 | +7.5% |
| CORE5 / Total / forward / clean / edge>=0.02 / delay30_conditional | 21 | 1952 | +1.1% | -18.0% | -0.85 / -0.93 | -23.7% | -25.5% | +6.77 | +8.3% |
| CORE5 / Total / all / all / edge>=0.02 / contemporaneous | 2090 | 2090 | +100.0% | +6.4% | +3.24 / +3.28 | +6.3% | +6.1% | +4.22 | +3.2% |
| CORE5 / Total / forward / all / edge>=0.02 / contemporaneous | 1983 | 1983 | +100.0% | +5.9% | +2.92 / +2.96 | +5.8% | +5.6% | +4.19 | +3.1% |
| CORE5 / Total / all / all / edge>=0.02 / next | 1894 | 2090 | +90.6% | +5.0% | +2.38 / +2.42 | +4.9% | +4.7% | +3.11 | +1.1% |
| CORE5 / Total / forward / all / edge>=0.02 / next | 1797 | 1983 | +90.6% | +5.0% | +2.30 / +2.35 | +4.9% | +4.6% | +3.17 | +1.2% |
| CORE5 / Total / all / all / edge>=0.02 / delay30 | 301 | 2090 | +14.4% | +8.0% | +1.48 / +1.44 | +7.6% | +7.1% | +1.60 | -1.6% |
| CORE5 / Total / forward / all / edge>=0.02 / delay30 | 208 | 1983 | +10.5% | +8.5% | +1.28 / +1.26 | +8.0% | +7.2% | +1.73 | -1.3% |
| CORE5 / Total / all / all / edge>=0.02 / next_conditional | 1078 | 2090 | +51.6% | +6.8% | +2.48 / +2.48 | +6.6% | +6.4% | +4.37 | +3.4% |
| CORE5 / Total / forward / all / edge>=0.02 / next_conditional | 1064 | 1983 | +53.7% | +6.7% | +2.42 / +2.42 | +6.5% | +6.3% | +4.36 | +3.4% |
| CORE5 / Total / all / all / edge>=0.02 / delay30_conditional | 30 | 2090 | +1.4% | -5.4% | -0.32 / -0.33 | -8.9% | -12.3% | +6.21 | +6.9% |
| CORE5 / Total / forward / all / edge>=0.02 / delay30_conditional | 23 | 1983 | +1.2% | -17.5% | -0.87 / -0.94 | -22.6% | -24.1% | +6.69 | +8.1% |
| CORE5 / Total / all / clean / edge>=0.03 / contemporaneous | 702 | 702 | +100.0% | +7.2% | +2.07 / +2.11 | +7.0% | +6.7% | +4.56 | +3.9% |
| CORE5 / Total / forward / clean / edge>=0.03 / contemporaneous | 675 | 675 | +100.0% | +6.7% | +1.89 / +1.92 | +6.4% | +6.1% | +4.61 | +4.0% |
| CORE5 / Total / all / clean / edge>=0.03 / next | 609 | 702 | +86.8% | +4.8% | +1.28 / +1.38 | +4.6% | +4.4% | +3.28 | +1.5% |
| CORE5 / Total / forward / clean / edge>=0.03 / next | 583 | 675 | +86.4% | +4.4% | +1.15 / +1.24 | +4.1% | +4.0% | +3.44 | +1.8% |
| CORE5 / Total / all / clean / edge>=0.03 / delay30 | 96 | 702 | +13.7% | +13.0% | +1.36 / +1.35 | +12.0% | +10.4% | +1.68 | -1.4% |
| CORE5 / Total / forward / clean / edge>=0.03 / delay30 | 71 | 675 | +10.5% | +12.3% | +1.09 / +1.09 | +10.9% | +8.7% | +2.24 | -0.3% |
| CORE5 / Total / all / clean / edge>=0.03 / next_conditional | 280 | 702 | +39.9% | +8.2% | +1.52 / +1.64 | +7.7% | +7.6% | +5.21 | +5.1% |
| CORE5 / Total / forward / clean / edge>=0.03 / next_conditional | 279 | 675 | +41.3% | +8.6% | +1.59 / +1.72 | +8.1% | +8.0% | +5.23 | +5.1% |
| CORE5 / Total / all / clean / edge>=0.03 / delay30_conditional | 5 | 702 | +0.7% | +52.4% | +1.38 / +2.27 | +42.8% | +42.8% | +18.17 | +29.9% |
| CORE5 / Total / forward / clean / edge>=0.03 / delay30_conditional | 5 | 675 | +0.7% | +52.4% | +1.38 / +2.27 | +42.8% | +42.8% | +18.17 | +29.9% |
| CORE5 / Total / all / all / edge>=0.03 / contemporaneous | 762 | 762 | +100.0% | +6.5% | +1.98 / +2.02 | +6.4% | +6.1% | +4.80 | +4.3% |
| CORE5 / Total / forward / all / edge>=0.03 / contemporaneous | 727 | 727 | +100.0% | +6.2% | +1.82 / +1.85 | +6.0% | +5.7% | +4.83 | +4.4% |
| CORE5 / Total / all / all / edge>=0.03 / next | 663 | 762 | +87.0% | +4.7% | +1.32 / +1.42 | +4.5% | +4.3% | +3.38 | +1.6% |
| CORE5 / Total / forward / all / edge>=0.03 / next | 631 | 727 | +86.8% | +4.4% | +1.19 / +1.28 | +4.1% | +3.9% | +3.49 | +1.8% |
| CORE5 / Total / all / all / edge>=0.03 / delay30 | 114 | 762 | +15.0% | +14.0% | +1.59 / +1.67 | +13.1% | +11.9% | +1.55 | -1.7% |
| CORE5 / Total / forward / all / edge>=0.03 / delay30 | 83 | 727 | +11.4% | +14.5% | +1.37 / +1.42 | +13.2% | +11.5% | +2.02 | -0.8% |
| CORE5 / Total / all / all / edge>=0.03 / next_conditional | 308 | 762 | +40.4% | +9.8% | +1.92 / +2.06 | +9.4% | +9.2% | +5.34 | +5.2% |
| CORE5 / Total / forward / all / edge>=0.03 / next_conditional | 307 | 727 | +42.2% | +10.2% | +1.99 / +2.13 | +9.7% | +9.6% | +5.36 | +5.3% |
| CORE5 / Total / all / all / edge>=0.03 / delay30_conditional | 6 | 762 | +0.8% | +47.8% | +1.52 / +2.74 | +39.2% | +39.2% | +15.95 | +25.3% |
| CORE5 / Total / forward / all / edge>=0.03 / delay30_conditional | 5 | 727 | +0.7% | +52.4% | +1.38 / +2.27 | +42.8% | +42.8% | +18.17 | +29.9% |
| CORE5 / Total / all / clean / edge>=0.04 / contemporaneous | 193 | 193 | +100.0% | +14.5% | +2.17 / +2.36 | +13.8% | +13.6% | +5.43 | +5.6% |
| CORE5 / Total / forward / clean / edge>=0.04 / contemporaneous | 190 | 190 | +100.0% | +14.3% | +2.12 / +2.31 | +13.5% | +13.4% | +5.43 | +5.6% |
| CORE5 / Total / all / clean / edge>=0.04 / next | 163 | 193 | +84.5% | +13.4% | +1.84 / +1.99 | +12.6% | +12.4% | +3.47 | +1.9% |
| CORE5 / Total / forward / clean / edge>=0.04 / next | 160 | 190 | +84.2% | +13.7% | +1.86 / +2.01 | +12.9% | +12.7% | +3.47 | +1.9% |
| CORE5 / Total / all / clean / edge>=0.04 / delay30 | 30 | 193 | +15.5% | +26.4% | +1.56 / +1.42 | +23.6% | +18.9% | +1.53 | -1.8% |
| CORE5 / Total / forward / clean / edge>=0.04 / delay30 | 27 | 190 | +14.2% | +29.7% | +1.65 / +1.49 | +26.6% | +21.7% | +1.77 | -1.4% |
| CORE5 / Total / all / clean / edge>=0.04 / next_conditional | 54 | 193 | +28.0% | +24.9% | +2.08 / +2.03 | +23.0% | +22.3% | +6.51 | +7.6% |
| CORE5 / Total / forward / clean / edge>=0.04 / next_conditional | 54 | 190 | +28.4% | +24.9% | +2.08 / +2.03 | +23.0% | +22.3% | +6.51 | +7.6% |
| CORE5 / Total / all / clean / edge>=0.04 / delay30_conditional | 2 | 193 | +1.0% | -5.4% | — / — | -100.0% | — | +18.96 | +31.1% |
| CORE5 / Total / forward / clean / edge>=0.04 / delay30_conditional | 2 | 190 | +1.1% | -5.4% | — / — | -100.0% | — | +18.96 | +31.1% |
| CORE5 / Total / all / all / edge>=0.04 / contemporaneous | 251 | 251 | +100.0% | +10.2% | +1.76 / +1.88 | +9.6% | +9.4% | +5.90 | +6.4% |
| CORE5 / Total / forward / all / edge>=0.04 / contemporaneous | 243 | 243 | +100.0% | +10.7% | +1.82 / +1.93 | +10.1% | +9.8% | +5.85 | +6.3% |
| CORE5 / Total / all / all / edge>=0.04 / next | 217 | 251 | +86.5% | +10.8% | +1.71 / +1.83 | +10.2% | +9.9% | +3.70 | +2.2% |
| CORE5 / Total / forward / all / edge>=0.04 / next | 210 | 243 | +86.4% | +11.3% | +1.76 / +1.87 | +10.6% | +10.3% | +3.60 | +2.0% |
| CORE5 / Total / all / all / edge>=0.04 / delay30 | 46 | 251 | +18.3% | +26.1% | +1.87 / +1.91 | +24.2% | +21.4% | +1.00 | -2.8% |
| CORE5 / Total / forward / all / edge>=0.04 / delay30 | 39 | 243 | +16.0% | +31.5% | +2.08 / +2.05 | +29.3% | +26.3% | +1.30 | -2.3% |
| CORE5 / Total / all / all / edge>=0.04 / next_conditional | 78 | 251 | +31.1% | +18.1% | +1.81 / +1.67 | +16.7% | +15.5% | +6.46 | +7.3% |
| CORE5 / Total / forward / all / edge>=0.04 / next_conditional | 78 | 243 | +32.1% | +18.1% | +1.81 / +1.67 | +16.7% | +15.5% | +6.46 | +7.3% |
| CORE5 / Total / all / all / edge>=0.04 / delay30_conditional | 2 | 251 | +0.8% | -5.4% | — / — | -100.0% | — | +18.96 | +31.1% |
| CORE5 / Total / forward / all / edge>=0.04 / delay30_conditional | 2 | 243 | +0.8% | -5.4% | — / — | -100.0% | — | +18.96 | +31.1% |

### Spread — pooled

| Test | Bets | Signals | Fill rate | ROI | t game / date | ROI excl. top | LODO min | CLV (pp) | EV at close |
|---|---|---|---|---|---|---|---|---|---|
| CORE5 / Spread / all / clean / edge>=0.02 / contemporaneous | 686 | 686 | +100.0% | +4.5% | +1.23 / +1.29 | +4.2% | +4.0% | +3.28 | +1.8% |
| CORE5 / Spread / forward / clean / edge>=0.02 / contemporaneous | 529 | 529 | +100.0% | +5.6% | +1.35 / +1.41 | +5.2% | +4.9% | +3.47 | +2.1% |
| CORE5 / Spread / all / clean / edge>=0.02 / next | 610 | 686 | +88.9% | +2.9% | +0.76 / +0.81 | +2.6% | +2.4% | +1.84 | -1.0% |
| CORE5 / Spread / forward / clean / edge>=0.02 / next | 480 | 529 | +90.7% | +5.7% | +1.33 / +1.41 | +5.5% | +5.0% | +2.25 | -0.3% |
| CORE5 / Spread / all / clean / edge>=0.02 / delay30 | 232 | 686 | +33.8% | -5.1% | -0.81 / -0.85 | -6.0% | -6.8% | +0.80 | -3.0% |
| CORE5 / Spread / forward / clean / edge>=0.02 / delay30 | 119 | 529 | +22.5% | +1.7% | +0.20 / +0.22 | +0.9% | +0.2% | +1.75 | -1.2% |
| CORE5 / Spread / all / clean / edge>=0.02 / next_conditional | 237 | 686 | +34.5% | +2.2% | +0.36 / +0.36 | +1.8% | +1.4% | +2.92 | +1.1% |
| CORE5 / Spread / forward / clean / edge>=0.02 / next_conditional | 208 | 529 | +39.3% | +4.0% | +0.61 / +0.61 | +3.5% | +3.1% | +3.23 | +1.6% |
| CORE5 / Spread / all / clean / edge>=0.02 / delay30_conditional | 22 | 686 | +3.2% | -1.0% | -0.05 / -0.04 | -9.7% | -10.3% | +3.83 | +3.1% |
| CORE5 / Spread / forward / clean / edge>=0.02 / delay30_conditional | 15 | 529 | +2.8% | +26.5% | +1.11 / +1.03 | +21.4% | +16.5% | +6.65 | +8.1% |
| CORE5 / Spread / all / all / edge>=0.02 / contemporaneous | 1200 | 1200 | +100.0% | -1.5% | -0.59 / -0.60 | -2.0% | -2.1% | +4.47 | +3.0% |
| CORE5 / Spread / forward / all / edge>=0.02 / contemporaneous | 1001 | 1001 | +100.0% | -0.1% | -0.04 / -0.04 | -0.3% | -0.5% | +4.74 | +3.0% |
| CORE5 / Spread / all / all / edge>=0.02 / next | 1071 | 1200 | +89.2% | -2.4% | -0.85 / -0.85 | -3.0% | -3.1% | +3.26 | +0.8% |
| CORE5 / Spread / forward / all / edge>=0.02 / next | 907 | 1001 | +90.6% | -0.4% | -0.14 / -0.14 | -0.7% | -0.8% | +3.62 | +0.9% |
| CORE5 / Spread / all / all / edge>=0.02 / delay30 | 273 | 1200 | +22.8% | -8.7% | -1.33 / -1.32 | -11.0% | -11.5% | +1.22 | -1.2% |
| CORE5 / Spread / forward / all / edge>=0.02 / delay30 | 125 | 1001 | +12.5% | +2.6% | +0.30 / +0.33 | +1.0% | +1.0% | +1.73 | -1.3% |
| CORE5 / Spread / all / all / edge>=0.02 / next_conditional | 604 | 1200 | +50.3% | -4.2% | -1.22 / -1.14 | -5.2% | -5.4% | +4.95 | +3.5% |
| CORE5 / Spread / forward / all / edge>=0.02 / next_conditional | 543 | 1001 | +54.2% | -2.8% | -0.83 / -0.87 | -3.0% | -3.2% | +5.21 | +3.3% |
| CORE5 / Spread / all / all / edge>=0.02 / delay30_conditional | 50 | 1200 | +4.2% | -18.7% | -0.94 / -0.78 | -31.4% | -31.8% | +4.26 | +8.7% |
| CORE5 / Spread / forward / all / edge>=0.02 / delay30_conditional | 15 | 1001 | +1.5% | +26.5% | +1.11 / +1.03 | +21.4% | +16.5% | +6.65 | +8.1% |
| CORE5 / Spread / all / clean / edge>=0.03 / contemporaneous | 334 | 334 | +100.0% | +3.4% | +0.65 / +0.64 | +2.9% | +2.3% | +3.88 | +2.8% |
| CORE5 / Spread / forward / clean / edge>=0.03 / contemporaneous | 269 | 269 | +100.0% | +9.4% | +1.65 / +1.64 | +9.0% | +8.1% | +4.24 | +3.4% |
| CORE5 / Spread / all / clean / edge>=0.03 / next | 297 | 334 | +88.9% | +4.9% | +0.89 / +0.88 | +4.3% | +3.7% | +2.10 | -0.6% |
| CORE5 / Spread / forward / clean / edge>=0.03 / next | 240 | 269 | +89.2% | +13.5% | +2.25 / +2.26 | +13.1% | +12.2% | +2.78 | +0.7% |
| CORE5 / Spread / all / clean / edge>=0.03 / delay30 | 105 | 334 | +31.4% | -15.8% | -1.72 / -1.72 | -16.9% | -17.9% | +0.11 | -4.3% |
| CORE5 / Spread / forward / clean / edge>=0.03 / delay30 | 53 | 269 | +19.7% | -1.2% | -0.09 / -0.09 | -3.1% | -4.8% | +1.11 | -2.5% |
| CORE5 / Spread / all / clean / edge>=0.03 / next_conditional | 102 | 334 | +30.5% | +7.5% | +0.80 / +0.80 | +6.5% | +5.7% | +3.92 | +3.0% |
| CORE5 / Spread / forward / clean / edge>=0.03 / next_conditional | 94 | 269 | +34.9% | +12.6% | +1.31 / +1.29 | +11.6% | +10.8% | +4.29 | +3.6% |
| CORE5 / Spread / all / clean / edge>=0.03 / delay30_conditional | 10 | 334 | +3.0% | -5.5% | -0.17 / -0.17 | -16.3% | -16.3% | +5.24 | +6.0% |
| CORE5 / Spread / forward / clean / edge>=0.03 / delay30_conditional | 7 | 269 | +2.6% | +35.1% | +1.00 / +1.00 | +25.6% | +25.6% | +8.16 | +10.9% |
| CORE5 / Spread / all / all / edge>=0.03 / contemporaneous | 833 | 833 | +100.0% | -2.5% | -0.85 / -0.83 | -3.3% | -3.3% | +5.22 | +4.0% |
| CORE5 / Spread / forward / all / edge>=0.03 / contemporaneous | 731 | 731 | +100.0% | -0.4% | -0.13 / -0.13 | -0.5% | -0.9% | +5.50 | +3.9% |
| CORE5 / Spread / all / all / edge>=0.03 / next | 749 | 833 | +89.9% | -2.6% | -0.76 / -0.71 | -3.7% | -3.5% | +3.94 | +1.6% |
| CORE5 / Spread / forward / all / edge>=0.03 / next | 663 | 731 | +90.7% | +0.3% | +0.10 / +0.10 | -0.0% | -0.3% | +4.31 | +1.7% |
| CORE5 / Spread / all / all / edge>=0.03 / delay30 | 138 | 833 | +16.6% | -13.3% | -1.25 / -1.16 | -19.3% | -18.7% | +0.88 | -1.6% |
| CORE5 / Spread / forward / all / edge>=0.03 / delay30 | 58 | 731 | +7.9% | +0.4% | +0.03 / +0.03 | -3.1% | -3.1% | +0.99 | -2.8% |
| CORE5 / Spread / all / all / edge>=0.03 / next_conditional | 453 | 833 | +54.4% | -5.0% | -1.25 / -1.23 | -6.8% | -6.5% | +5.84 | +4.5% |
| CORE5 / Spread / forward / all / edge>=0.03 / next_conditional | 419 | 731 | +57.3% | -2.4% | -0.66 / -0.69 | -2.6% | -2.8% | +5.99 | +4.2% |
| CORE5 / Spread / all / all / edge>=0.03 / delay30_conditional | 35 | 833 | +4.2% | -14.7% | -0.49 / -0.48 | -38.6% | -36.8% | +5.15 | +10.6% |
| CORE5 / Spread / forward / all / edge>=0.03 / delay30_conditional | 7 | 731 | +1.0% | +35.1% | +1.00 / +1.00 | +25.6% | +25.6% | +8.16 | +10.9% |
| CORE5 / Spread / all / clean / edge>=0.04 / contemporaneous | 149 | 149 | +100.0% | +7.6% | +0.98 / +1.00 | +6.9% | +5.9% | +3.72 | +2.6% |
| CORE5 / Spread / forward / clean / edge>=0.04 / contemporaneous | 128 | 128 | +100.0% | +13.3% | +1.62 / +1.65 | +12.6% | +11.5% | +4.09 | +3.2% |
| CORE5 / Spread / all / clean / edge>=0.04 / next | 134 | 149 | +89.9% | +9.8% | +1.21 / +1.23 | +9.1% | +8.5% | +1.51 | -1.6% |
| CORE5 / Spread / forward / clean / edge>=0.04 / next | 114 | 128 | +89.1% | +17.4% | +2.01 / +2.06 | +16.7% | +16.0% | +2.19 | -0.4% |
| CORE5 / Spread / all / clean / edge>=0.04 / delay30 | 34 | 149 | +22.8% | +5.6% | +0.34 / +0.34 | +2.8% | +2.8% | +1.09 | -2.3% |
| CORE5 / Spread / forward / clean / edge>=0.04 / delay30 | 14 | 128 | +10.9% | +62.7% | +3.40 / +3.40 | +59.8% | +59.8% | +4.83 | +4.5% |
| CORE5 / Spread / all / clean / edge>=0.04 / next_conditional | 35 | 149 | +23.5% | +13.4% | +0.84 / +0.87 | +11.0% | +11.0% | +4.37 | +3.9% |
| CORE5 / Spread / forward / clean / edge>=0.04 / next_conditional | 33 | 128 | +25.8% | +20.3% | +1.26 / +1.30 | +17.9% | +17.9% | +4.66 | +4.2% |
| CORE5 / Spread / all / clean / edge>=0.04 / delay30_conditional | 4 | 149 | +2.7% | +40.7% | +0.87 / +0.87 | +23.9% | +23.9% | +5.08 | +5.0% |
| CORE5 / Spread / forward / clean / edge>=0.04 / delay30_conditional | 3 | 128 | +2.3% | +87.6% | +39.20 / +39.20 | +85.9% | +85.9% | +9.70 | +13.7% |
| CORE5 / Spread / all / all / edge>=0.04 / contemporaneous | 606 | 606 | +100.0% | -1.0% | -0.29 / -0.30 | -2.3% | -2.2% | +5.75 | +4.4% |
| CORE5 / Spread / forward / all / edge>=0.04 / contemporaneous | 556 | 556 | +100.0% | -0.9% | -0.30 / -0.30 | -1.1% | -1.3% | +5.91 | +4.1% |
| CORE5 / Spread / all / all / edge>=0.04 / next | 545 | 606 | +89.9% | -5.1% | -1.39 / -1.34 | -5.6% | -6.1% | +4.35 | +1.7% |
| CORE5 / Spread / forward / all / edge>=0.04 / next | 505 | 556 | +90.8% | -2.9% | -0.79 / -0.78 | -3.4% | -3.7% | +4.58 | +1.8% |
| CORE5 / Spread / all / all / edge>=0.04 / delay30 | 55 | 606 | +9.1% | -4.9% | -0.31 / -0.29 | -9.8% | -15.2% | +2.17 | +1.0% |
| CORE5 / Spread / forward / all / edge>=0.04 / delay30 | 17 | 556 | +3.1% | +50.8% | +2.34 / +2.34 | +42.4% | +42.4% | +4.17 | +3.3% |
| CORE5 / Spread / all / all / edge>=0.04 / next_conditional | 344 | 606 | +56.8% | -7.4% | -1.90 / -1.92 | -8.1% | -8.3% | +6.42 | +4.9% |
| CORE5 / Spread / forward / all / edge>=0.04 / next_conditional | 328 | 556 | +59.0% | -4.9% | -1.30 / -1.34 | -5.2% | -5.4% | +6.53 | +4.7% |
| CORE5 / Spread / all / all / edge>=0.04 / delay30_conditional | 15 | 606 | +2.5% | -18.2% | -0.55 / -0.44 | -36.6% | -53.1% | +4.33 | +8.4% |
| CORE5 / Spread / forward / all / edge>=0.04 / delay30_conditional | 3 | 556 | +0.5% | +87.6% | +39.20 / +39.20 | +85.9% | +85.9% | +9.70 | +13.7% |

### Total+Spread — pooled

| Test | Bets | Signals | Fill rate | ROI | t game / date | ROI excl. top | LODO min | CLV (pp) | EV at close |
|---|---|---|---|---|---|---|---|---|---|
| CORE5 / Total+Spread / all / clean / edge>=0.02 / contemporaneous | 2724 | 2724 | +100.0% | +6.2% | +3.51 / +3.55 | +6.1% | +6.0% | +3.91 | +2.7% |
| CORE5 / Total+Spread / forward / clean / edge>=0.02 / contemporaneous | 2481 | 2481 | +100.0% | +6.1% | +3.30 / +3.38 | +6.0% | +5.8% | +3.96 | +2.8% |
| CORE5 / Total+Spread / all / clean / edge>=0.02 / next | 2459 | 2724 | +90.3% | +4.7% | +2.50 / +2.53 | +4.6% | +4.4% | +2.75 | +0.5% |
| CORE5 / Total+Spread / forward / clean / edge>=0.02 / next | 2249 | 2481 | +90.6% | +5.3% | +2.73 / +2.79 | +5.3% | +5.0% | +2.94 | +0.8% |
| CORE5 / Total+Spread / all / clean / edge>=0.02 / delay30 | 507 | 2724 | +18.6% | +2.1% | +0.48 / +0.47 | +1.7% | +1.2% | +1.22 | -2.2% |
| CORE5 / Total+Spread / forward / clean / edge>=0.02 / delay30 | 316 | 2481 | +12.7% | +6.1% | +1.12 / +1.14 | +5.8% | +5.0% | +1.78 | -1.2% |
| CORE5 / Total+Spread / all / clean / edge>=0.02 / next_conditional | 1296 | 2724 | +47.6% | +5.9% | +2.35 / +2.33 | +5.8% | +5.6% | +4.04 | +2.9% |
| CORE5 / Total+Spread / forward / clean / edge>=0.02 / next_conditional | 1257 | 2481 | +50.7% | +6.2% | +2.43 / +2.42 | +6.1% | +5.9% | +4.11 | +3.0% |
| CORE5 / Total+Spread / all / clean / edge>=0.02 / delay30_conditional | 47 | 2724 | +1.7% | -4.9% | -0.34 / -0.33 | -8.9% | -11.7% | +5.16 | +5.5% |
| CORE5 / Total+Spread / forward / clean / edge>=0.02 / delay30_conditional | 36 | 2481 | +1.5% | +0.5% | +0.03 / +0.03 | -2.3% | -7.9% | +6.72 | +8.2% |
| CORE5 / Total+Spread / all / all / edge>=0.02 / contemporaneous | 3290 | 3290 | +100.0% | +3.5% | +2.22 / +2.21 | +3.3% | +3.3% | +4.31 | +3.1% |
| CORE5 / Total+Spread / forward / all / edge>=0.02 / contemporaneous | 2984 | 2984 | +100.0% | +3.9% | +2.40 / +2.39 | +3.8% | +3.7% | +4.38 | +3.1% |
| CORE5 / Total+Spread / all / all / edge>=0.02 / next | 2965 | 3290 | +90.1% | +2.3% | +1.35 / +1.37 | +2.1% | +2.1% | +3.17 | +1.0% |
| CORE5 / Total+Spread / forward / all / edge>=0.02 / next | 2704 | 2984 | +90.6% | +3.2% | +1.79 / +1.84 | +3.1% | +2.9% | +3.32 | +1.1% |
| CORE5 / Total+Spread / all / all / edge>=0.02 / delay30 | 574 | 3290 | +17.4% | +0.0% | +0.01 / +0.01 | -1.0% | -1.3% | +1.42 | -1.4% |
| CORE5 / Total+Spread / forward / all / edge>=0.02 / delay30 | 333 | 2984 | +11.2% | +6.3% | +1.16 / +1.18 | +5.7% | +5.2% | +1.73 | -1.3% |
| CORE5 / Total+Spread / all / all / edge>=0.02 / next_conditional | 1682 | 3290 | +51.1% | +2.8% | +1.30 / +1.26 | +2.5% | +2.4% | +4.58 | +3.4% |
| CORE5 / Total+Spread / forward / all / edge>=0.02 / next_conditional | 1607 | 2984 | +53.9% | +3.5% | +1.61 / +1.60 | +3.4% | +3.2% | +4.65 | +3.4% |
| CORE5 / Total+Spread / all / all / edge>=0.02 / delay30_conditional | 80 | 3290 | +2.4% | -13.8% | -1.00 / -0.83 | -21.5% | -21.9% | +5.00 | +8.0% |
| CORE5 / Total+Spread / forward / all / edge>=0.02 / delay30_conditional | 38 | 2984 | +1.3% | -0.1% | -0.01 / -0.01 | -2.8% | -8.1% | +6.68 | +8.1% |
| CORE5 / Total+Spread / all / clean / edge>=0.03 / contemporaneous | 1036 | 1036 | +100.0% | +5.9% | +2.08 / +2.07 | +5.8% | +5.5% | +4.34 | +3.6% |
| CORE5 / Total+Spread / forward / clean / edge>=0.03 / contemporaneous | 944 | 944 | +100.0% | +7.4% | +2.48 / +2.47 | +7.3% | +7.0% | +4.51 | +3.9% |
| CORE5 / Total+Spread / all / clean / edge>=0.03 / next | 906 | 1036 | +87.5% | +4.8% | +1.56 / +1.58 | +4.6% | +4.3% | +2.89 | +0.8% |
| CORE5 / Total+Spread / forward / clean / edge>=0.03 / next | 823 | 944 | +87.2% | +7.1% | +2.19 / +2.20 | +6.9% | +6.5% | +3.25 | +1.4% |
| CORE5 / Total+Spread / all / clean / edge>=0.03 / delay30 | 201 | 1036 | +19.4% | -2.1% | -0.31 / -0.30 | -2.6% | -3.5% | +0.82 | -3.0% |
| CORE5 / Total+Spread / forward / clean / edge>=0.03 / delay30 | 124 | 944 | +13.1% | +6.6% | +0.77 / +0.72 | +5.7% | +4.4% | +1.71 | -1.4% |
| CORE5 / Total+Spread / all / clean / edge>=0.03 / next_conditional | 382 | 1036 | +36.9% | +8.0% | +1.72 / +1.71 | +7.7% | +7.4% | +4.86 | +4.5% |
| CORE5 / Total+Spread / forward / clean / edge>=0.03 / next_conditional | 373 | 944 | +39.5% | +9.6% | +2.04 / +2.02 | +9.3% | +9.0% | +4.99 | +4.7% |
| CORE5 / Total+Spread / all / clean / edge>=0.03 / delay30_conditional | 15 | 1036 | +1.4% | +13.8% | +0.60 / +0.59 | +8.3% | +3.2% | +9.55 | +14.0% |
| CORE5 / Total+Spread / forward / clean / edge>=0.03 / delay30_conditional | 12 | 944 | +1.3% | +42.3% | +1.87 / +2.06 | +37.8% | +37.9% | +12.33 | +18.8% |
| CORE5 / Total+Spread / all / all / edge>=0.03 / contemporaneous | 1595 | 1595 | +100.0% | +1.8% | +0.81 / +0.81 | +1.4% | +1.4% | +5.02 | +4.1% |
| CORE5 / Total+Spread / forward / all / edge>=0.03 / contemporaneous | 1458 | 1458 | +100.0% | +2.9% | +1.29 / +1.30 | +2.8% | +2.5% | +5.17 | +4.1% |
| CORE5 / Total+Spread / all / all / edge>=0.03 / next | 1412 | 1595 | +88.5% | +0.9% | +0.34 / +0.34 | +0.3% | +0.4% | +3.68 | +1.6% |
| CORE5 / Total+Spread / forward / all / edge>=0.03 / next | 1294 | 1458 | +88.8% | +2.3% | +0.92 / +0.95 | +2.1% | +1.9% | +3.91 | +1.8% |
| CORE5 / Total+Spread / all / all / edge>=0.03 / delay30 | 252 | 1595 | +15.8% | -0.9% | -0.13 / -0.12 | -4.1% | -3.8% | +1.17 | -1.6% |
| CORE5 / Total+Spread / forward / all / edge>=0.03 / delay30 | 141 | 1458 | +9.7% | +8.7% | +1.05 / +1.03 | +7.3% | +6.8% | +1.55 | -1.7% |
| CORE5 / Total+Spread / all / all / edge>=0.03 / next_conditional | 761 | 1595 | +47.7% | +1.0% | +0.32 / +0.32 | -0.0% | +0.1% | +5.63 | +4.8% |
| CORE5 / Total+Spread / forward / all / edge>=0.03 / next_conditional | 726 | 1458 | +49.8% | +2.9% | +0.98 / +1.00 | +2.7% | +2.6% | +5.72 | +4.7% |
| CORE5 / Total+Spread / all / all / edge>=0.03 / delay30_conditional | 41 | 1595 | +2.6% | -5.5% | -0.21 / -0.20 | -25.7% | -23.8% | +7.06 | +13.2% |
| CORE5 / Total+Spread / forward / all / edge>=0.03 / delay30_conditional | 12 | 1458 | +0.8% | +42.3% | +1.87 / +2.06 | +37.8% | +37.9% | +12.33 | +18.8% |
| CORE5 / Total+Spread / all / clean / edge>=0.04 / contemporaneous | 342 | 342 | +100.0% | +11.5% | +2.29 / +2.44 | +11.1% | +10.7% | +4.67 | +4.3% |
| CORE5 / Total+Spread / forward / clean / edge>=0.04 / contemporaneous | 318 | 318 | +100.0% | +13.9% | +2.69 / +2.88 | +13.5% | +13.1% | +4.88 | +4.6% |
| CORE5 / Total+Spread / all / clean / edge>=0.04 / next | 297 | 342 | +86.8% | +11.8% | +2.18 / +2.34 | +11.3% | +11.0% | +2.59 | +0.3% |
| CORE5 / Total+Spread / forward / clean / edge>=0.04 / next | 274 | 318 | +86.2% | +15.3% | +2.73 / +2.93 | +14.8% | +14.4% | +2.94 | +0.9% |
| CORE5 / Total+Spread / all / clean / edge>=0.04 / delay30 | 64 | 342 | +18.7% | +15.4% | +1.28 / +1.21 | +13.9% | +11.5% | +1.27 | -2.1% |
| CORE5 / Total+Spread / forward / clean / edge>=0.04 / delay30 | 41 | 318 | +12.9% | +41.0% | +2.98 / +2.77 | +39.3% | +36.8% | +3.00 | +1.0% |
| CORE5 / Total+Spread / all / clean / edge>=0.04 / next_conditional | 89 | 342 | +26.0% | +20.4% | +2.13 / +2.18 | +19.2% | +18.7% | +5.69 | +6.2% |
| CORE5 / Total+Spread / forward / clean / edge>=0.04 / next_conditional | 87 | 318 | +27.4% | +23.2% | +2.42 / +2.47 | +22.0% | +21.5% | +5.83 | +6.4% |
| CORE5 / Total+Spread / all / clean / edge>=0.04 / delay30_conditional | 6 | 342 | +1.8% | +25.3% | +0.64 / +0.77 | +12.2% | +12.2% | +9.71 | +13.7% |
| CORE5 / Total+Spread / forward / clean / edge>=0.04 / delay30_conditional | 5 | 318 | +1.6% | +50.4% | +1.34 / +1.69 | +40.3% | +40.3% | +13.41 | +20.7% |
| CORE5 / Total+Spread / all / all / edge>=0.04 / contemporaneous | 857 | 857 | +100.0% | +2.3% | +0.75 / +0.79 | +1.3% | +1.5% | +5.79 | +5.0% |
| CORE5 / Total+Spread / forward / all / edge>=0.04 / contemporaneous | 799 | 799 | +100.0% | +2.6% | +0.92 / +0.94 | +2.4% | +2.1% | +5.89 | +4.8% |
| CORE5 / Total+Spread / all / all / edge>=0.04 / next | 762 | 857 | +88.9% | -0.6% | -0.18 / -0.18 | -0.9% | -1.3% | +4.16 | +1.8% |
| CORE5 / Total+Spread / forward / all / edge>=0.04 / next | 715 | 799 | +89.5% | +1.2% | +0.39 / +0.39 | +0.9% | +0.5% | +4.29 | +1.8% |
| CORE5 / Total+Spread / all / all / edge>=0.04 / delay30 | 101 | 857 | +11.8% | +9.2% | +0.86 / +0.81 | +6.7% | +4.6% | +1.66 | -0.7% |
| CORE5 / Total+Spread / forward / all / edge>=0.04 / delay30 | 56 | 799 | +7.0% | +37.4% | +2.98 / +2.93 | +34.7% | +33.9% | +2.35 | -0.3% |
| CORE5 / Total+Spread / all / all / edge>=0.04 / next_conditional | 422 | 857 | +49.2% | -2.7% | -0.72 / -0.72 | -3.3% | -3.4% | +6.42 | +5.3% |
| CORE5 / Total+Spread / forward / all / edge>=0.04 / next_conditional | 406 | 799 | +50.8% | -0.5% | -0.14 / -0.14 | -0.8% | -1.0% | +6.51 | +5.2% |
| CORE5 / Total+Spread / all / all / edge>=0.04 / delay30_conditional | 17 | 857 | +2.0% | -16.6% | -0.56 / -0.46 | -32.7% | -46.3% | +6.42 | +11.6% |
| CORE5 / Total+Spread / forward / all / edge>=0.04 / delay30_conditional | 5 | 799 | +0.6% | +50.4% | +1.34 / +1.69 | +40.3% | +40.3% | +13.41 | +20.7% |

### Line-lag decomposition

| Test | Bets | Signals | Fill rate | ROI | t game / date | ROI excl. top | LODO min | CLV (pp) | EV at close |
|---|---|---|---|---|---|---|---|---|---|
| CORE5 / Total / lag_partition / same_line / edge>=0.02 / contemporaneous | 10 | 10 | +100.0% | +0.7% | +0.02 / +0.02 | -12.4% | -12.4% | +4.03 | +3.5% |
| CORE5 / Total / lag_partition / same_line / edge>=0.02 / next | 8 | 10 | +80.0% | -28.7% | -0.82 / -0.82 | -46.0% | -46.0% | +2.70 | +0.7% |
| CORE5 / Total / lag_partition / same_line / edge>=0.02 / delay30 | 1 | 10 | +10.0% | +92.6% | — / — | — | — | +5.06 | +4.8% |
| CORE5 / Total / lag_partition / half_point / edge>=0.02 / contemporaneous | 1360 | 1360 | +100.0% | +6.6% | +2.78 / +2.83 | +6.5% | +6.3% | +4.23 | +3.1% |
| CORE5 / Total / lag_partition / half_point / edge>=0.02 / next | 1212 | 1360 | +89.1% | +5.6% | +2.16 / +2.23 | +5.4% | +5.1% | +3.38 | +1.5% |
| CORE5 / Total / lag_partition / half_point / edge>=0.02 / delay30 | 64 | 1360 | +4.7% | +13.8% | +1.18 / +1.14 | +12.2% | +9.9% | +0.55 | -3.7% |
| CORE5 / Total / lag_direction / favorable_half_point / edge>=0.02 / contemporaneous | 1342 | 1342 | +100.0% | +6.7% | +2.80 / +2.87 | +6.6% | +6.4% | +4.26 | +3.1% |
| CORE5 / Total / lag_direction / unfavorable_half_point / edge>=0.02 / contemporaneous | 18 | 18 | +100.0% | +2.4% | +0.09 / +0.08 | -6.3% | -6.3% | +1.96 | +0.2% |
| CORE5 / Total / lag_partition / full_point_or_more / edge>=0.02 / contemporaneous | 668 | 668 | +100.0% | +7.2% | +1.95 / +1.96 | +7.0% | +6.6% | +3.91 | +2.9% |
| CORE5 / Total / lag_partition / full_point_or_more / edge>=0.02 / next | 629 | 668 | +94.2% | +5.2% | +1.37 / +1.37 | +5.0% | +4.6% | +2.43 | +0.1% |
| CORE5 / Total / lag_partition / full_point_or_more / edge>=0.02 / delay30 | 210 | 668 | +31.4% | +6.0% | +0.92 / +0.88 | +5.6% | +5.2% | +1.79 | -1.1% |
| CORE5 / Total / lag_direction / favorable_full_point_or_more / edge>=0.02 / contemporaneous | 668 | 668 | +100.0% | +7.2% | +1.95 / +1.96 | +7.0% | +6.6% | +3.91 | +2.9% |
| CORE5 / Total / lag_direction / unfavorable_full_point_or_more / edge>=0.02 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| CORE5 / Total / lag_partition / other_fraction / edge>=0.02 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| CORE5 / Total / lag_partition / other_fraction / edge>=0.02 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| CORE5 / Total / lag_partition / other_fraction / edge>=0.02 / delay30 | 0 | 0 | — | — | — / — | — | — | — | — |
| CORE5 / Total / lag_direction / favorable_other_fraction / edge>=0.02 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| CORE5 / Total / lag_direction / unfavorable_other_fraction / edge>=0.02 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| CORE5 / Total / lag_partition / same_line / edge>=0.03 / contemporaneous | 2 | 2 | +100.0% | +9.0% | — / — | -100.0% | -100.0% | +3.82 | +4.0% |
| CORE5 / Total / lag_partition / same_line / edge>=0.03 / next | 1 | 2 | +50.0% | -100.0% | — / — | — | — | — | — |
| CORE5 / Total / lag_partition / same_line / edge>=0.03 / delay30 | 0 | 2 | +0.0% | — | — / — | — | — | — | — |
| CORE5 / Total / lag_partition / half_point / edge>=0.03 / contemporaneous | 460 | 460 | +100.0% | +2.3% | +0.54 / +0.57 | +1.9% | +1.7% | +4.70 | +4.1% |
| CORE5 / Total / lag_partition / half_point / edge>=0.03 / next | 382 | 460 | +83.0% | -0.8% | -0.17 / -0.19 | -1.2% | -1.3% | +3.60 | +1.9% |
| CORE5 / Total / lag_partition / half_point / edge>=0.03 / delay30 | 24 | 460 | +5.2% | +9.3% | +0.47 / +0.42 | +4.9% | -2.8% | +2.13 | -0.6% |
| CORE5 / Total / lag_direction / favorable_half_point / edge>=0.03 / contemporaneous | 449 | 449 | +100.0% | +1.1% | +0.26 / +0.28 | +0.9% | +0.6% | +4.77 | +4.1% |
| CORE5 / Total / lag_direction / unfavorable_half_point / edge>=0.03 / contemporaneous | 11 | 11 | +100.0% | +49.2% | +1.38 / +1.38 | +39.1% | +39.1% | +2.25 | +1.1% |
| CORE5 / Total / lag_partition / full_point_or_more / edge>=0.03 / contemporaneous | 240 | 240 | +100.0% | +16.6% | +2.74 / +2.70 | +16.2% | +15.2% | +4.32 | +3.7% |
| CORE5 / Total / lag_partition / full_point_or_more / edge>=0.03 / next | 226 | 240 | +94.2% | +14.7% | +2.38 / +2.40 | +14.4% | +13.7% | +2.77 | +0.7% |
| CORE5 / Total / lag_partition / full_point_or_more / edge>=0.03 / delay30 | 72 | 240 | +30.0% | +14.2% | +1.30 / +1.35 | +13.0% | +12.0% | +1.58 | -1.6% |
| CORE5 / Total / lag_direction / favorable_full_point_or_more / edge>=0.03 / contemporaneous | 240 | 240 | +100.0% | +16.6% | +2.74 / +2.70 | +16.2% | +15.2% | +4.32 | +3.7% |
| CORE5 / Total / lag_direction / unfavorable_full_point_or_more / edge>=0.03 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| CORE5 / Total / lag_partition / other_fraction / edge>=0.03 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| CORE5 / Total / lag_partition / other_fraction / edge>=0.03 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| CORE5 / Total / lag_partition / other_fraction / edge>=0.03 / delay30 | 0 | 0 | — | — | — / — | — | — | — | — |
| CORE5 / Total / lag_direction / favorable_other_fraction / edge>=0.03 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| CORE5 / Total / lag_direction / unfavorable_other_fraction / edge>=0.03 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| CORE5 / Spread / lag_partition / same_line / edge>=0.02 / contemporaneous | 23 | 23 | +100.0% | +4.7% | +0.21 / +0.20 | -3.9% | -4.7% | +3.14 | +1.8% |
| CORE5 / Spread / lag_partition / same_line / edge>=0.02 / next | 13 | 23 | +56.5% | +5.8% | +0.20 / +0.20 | -5.3% | -5.3% | +1.85 | -1.2% |
| CORE5 / Spread / lag_partition / same_line / edge>=0.02 / delay30 | 4 | 23 | +17.4% | +43.2% | +0.90 / +0.90 | +27.3% | +27.3% | +1.07 | -2.5% |
| CORE5 / Spread / lag_partition / half_point / edge>=0.02 / contemporaneous | 105 | 105 | +100.0% | -3.1% | -0.32 / -0.32 | -4.2% | -5.1% | +2.19 | +0.1% |
| CORE5 / Spread / lag_partition / half_point / edge>=0.02 / next | 88 | 105 | +83.8% | -9.8% | -0.95 / -0.96 | -11.1% | -12.2% | +1.42 | -1.6% |
| CORE5 / Spread / lag_partition / half_point / edge>=0.02 / delay30 | 54 | 105 | +51.4% | -18.4% | -1.41 / -1.46 | -20.6% | -22.7% | +0.86 | -2.8% |
| CORE5 / Spread / lag_direction / favorable_half_point / edge>=0.02 / contemporaneous | 10 | 10 | +100.0% | +17.3% | +0.54 / +0.54 | +8.1% | +8.1% | +2.75 | +0.8% |
| CORE5 / Spread / lag_direction / unfavorable_half_point / edge>=0.02 / contemporaneous | 95 | 95 | +100.0% | -5.3% | -0.52 / -0.52 | -6.4% | -7.5% | +2.14 | +0.0% |
| CORE5 / Spread / lag_partition / full_point_or_more / edge>=0.02 / contemporaneous | 558 | 558 | +100.0% | +5.9% | +1.48 / +1.55 | +5.6% | +5.3% | +3.47 | +2.0% |
| CORE5 / Spread / lag_partition / full_point_or_more / edge>=0.02 / next | 509 | 558 | +91.2% | +5.1% | +1.20 / +1.27 | +4.7% | +4.4% | +1.91 | -0.9% |
| CORE5 / Spread / lag_partition / full_point_or_more / edge>=0.02 / delay30 | 174 | 558 | +31.2% | -2.1% | -0.29 / -0.29 | -3.2% | -4.3% | +0.77 | -3.0% |
| CORE5 / Spread / lag_direction / favorable_full_point_or_more / edge>=0.02 / contemporaneous | 546 | 546 | +100.0% | +6.3% | +1.56 / +1.62 | +6.1% | +5.6% | +3.49 | +2.0% |
| CORE5 / Spread / lag_direction / unfavorable_full_point_or_more / edge>=0.02 / contemporaneous | 12 | 12 | +100.0% | -8.8% | -0.22 / -0.40 | -26.4% | -22.7% | +2.67 | +3.2% |
| CORE5 / Spread / lag_partition / other_fraction / edge>=0.02 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| CORE5 / Spread / lag_partition / other_fraction / edge>=0.02 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| CORE5 / Spread / lag_partition / other_fraction / edge>=0.02 / delay30 | 0 | 0 | — | — | — / — | — | — | — | — |
| CORE5 / Spread / lag_direction / favorable_other_fraction / edge>=0.02 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| CORE5 / Spread / lag_direction / unfavorable_other_fraction / edge>=0.02 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| CORE5 / Spread / lag_partition / same_line / edge>=0.03 / contemporaneous | 5 | 5 | +100.0% | -19.8% | -0.40 / -0.40 | -51.0% | -51.0% | +3.02 | +1.6% |
| CORE5 / Spread / lag_partition / same_line / edge>=0.03 / next | 3 | 5 | +60.0% | -34.9% | -0.54 / -0.54 | -100.0% | -100.0% | +0.39 | -4.1% |
| CORE5 / Spread / lag_partition / same_line / edge>=0.03 / delay30 | 1 | 5 | +20.0% | +90.9% | — / — | — | — | +0.00 | -4.5% |
| CORE5 / Spread / lag_partition / half_point / edge>=0.03 / contemporaneous | 15 | 15 | +100.0% | +1.0% | +0.04 / +0.04 | -6.4% | -6.4% | +2.94 | +1.9% |
| CORE5 / Spread / lag_partition / half_point / edge>=0.03 / next | 13 | 15 | +86.7% | -8.2% | -0.29 / -0.29 | -17.6% | -17.6% | +2.51 | +1.1% |
| CORE5 / Spread / lag_partition / half_point / edge>=0.03 / delay30 | 9 | 15 | +60.0% | -16.4% | -0.50 / -0.50 | -29.9% | -29.9% | +1.44 | -1.7% |
| CORE5 / Spread / lag_direction / favorable_half_point / edge>=0.03 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| CORE5 / Spread / lag_direction / unfavorable_half_point / edge>=0.03 / contemporaneous | 15 | 15 | +100.0% | +1.0% | +0.04 / +0.04 | -6.4% | -6.4% | +2.94 | +1.9% |
| CORE5 / Spread / lag_partition / full_point_or_more / edge>=0.03 / contemporaneous | 314 | 314 | +100.0% | +3.8% | +0.72 / +0.73 | +3.3% | +3.0% | +3.93 | +2.9% |
| CORE5 / Spread / lag_partition / full_point_or_more / edge>=0.03 / next | 281 | 314 | +89.5% | +5.9% | +1.05 / +1.07 | +5.3% | +5.0% | +2.10 | -0.6% |
| CORE5 / Spread / lag_partition / full_point_or_more / edge>=0.03 / delay30 | 95 | 314 | +30.3% | -16.9% | -1.75 / -1.79 | -18.1% | -19.2% | +0.03 | -4.5% |
| CORE5 / Spread / lag_direction / favorable_full_point_or_more / edge>=0.03 / contemporaneous | 308 | 308 | +100.0% | +5.0% | +0.93 / +0.93 | +4.7% | +4.1% | +3.96 | +2.9% |
| CORE5 / Spread / lag_direction / unfavorable_full_point_or_more / edge>=0.03 / contemporaneous | 6 | 6 | +100.0% | -55.0% | -1.22 / -1.83 | -100.0% | -100.0% | +2.40 | +2.7% |
| CORE5 / Spread / lag_partition / other_fraction / edge>=0.03 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| CORE5 / Spread / lag_partition / other_fraction / edge>=0.03 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| CORE5 / Spread / lag_partition / other_fraction / edge>=0.03 / delay30 | 0 | 0 | — | — | — / — | — | — | — | — |
| CORE5 / Spread / lag_direction / favorable_other_fraction / edge>=0.03 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| CORE5 / Spread / lag_direction / unfavorable_other_fraction / edge>=0.03 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| CORE5 / Total+Spread / lag_partition / same_line / edge>=0.02 / contemporaneous | 33 | 33 | +100.0% | +3.5% | +0.19 / +0.18 | -2.5% | -2.9% | +3.51 | +2.5% |
| CORE5 / Total+Spread / lag_partition / same_line / edge>=0.02 / next | 21 | 33 | +63.6% | -7.4% | -0.34 / -0.34 | -14.6% | -14.6% | +2.19 | -0.5% |
| CORE5 / Total+Spread / lag_partition / same_line / edge>=0.02 / delay30 | 5 | 33 | +15.2% | +53.1% | +1.39 / +1.39 | +43.2% | +43.2% | +1.87 | -1.0% |
| CORE5 / Total+Spread / lag_partition / half_point / edge>=0.02 / contemporaneous | 1465 | 1465 | +100.0% | +6.0% | +2.56 / +2.59 | +5.9% | +5.6% | +4.09 | +2.9% |
| CORE5 / Total+Spread / lag_partition / half_point / edge>=0.02 / next | 1300 | 1465 | +88.7% | +4.5% | +1.81 / +1.85 | +4.4% | +4.1% | +3.26 | +1.3% |
| CORE5 / Total+Spread / lag_partition / half_point / edge>=0.02 / delay30 | 118 | 1465 | +8.1% | -0.9% | -0.11 / -0.11 | -1.9% | -3.4% | +0.72 | -3.2% |
| CORE5 / Total+Spread / lag_direction / favorable_half_point / edge>=0.02 / contemporaneous | 1352 | 1352 | +100.0% | +6.8% | +2.84 / +2.91 | +6.7% | +6.4% | +4.25 | +3.1% |
| CORE5 / Total+Spread / lag_direction / unfavorable_half_point / edge>=0.02 / contemporaneous | 113 | 113 | +100.0% | -4.0% | -0.42 / -0.42 | -5.4% | -5.9% | +2.11 | +0.1% |
| CORE5 / Total+Spread / lag_partition / full_point_or_more / edge>=0.02 / contemporaneous | 1226 | 1226 | +100.0% | +6.6% | +2.42 / +2.46 | +6.5% | +6.2% | +3.72 | +2.5% |
| CORE5 / Total+Spread / lag_partition / full_point_or_more / edge>=0.02 / next | 1138 | 1226 | +92.8% | +5.1% | +1.80 / +1.82 | +5.0% | +4.7% | +2.20 | -0.4% |
| CORE5 / Total+Spread / lag_partition / full_point_or_more / edge>=0.02 / delay30 | 384 | 1226 | +31.3% | +2.3% | +0.47 / +0.46 | +1.8% | +1.2% | +1.33 | -2.0% |
| CORE5 / Total+Spread / lag_direction / favorable_full_point_or_more / edge>=0.02 / contemporaneous | 1214 | 1214 | +100.0% | +6.8% | +2.48 / +2.50 | +6.7% | +6.4% | +3.72 | +2.5% |
| CORE5 / Total+Spread / lag_direction / unfavorable_full_point_or_more / edge>=0.02 / contemporaneous | 12 | 12 | +100.0% | -8.8% | -0.22 / -0.40 | -26.4% | -22.7% | +2.67 | +3.2% |
| CORE5 / Total+Spread / lag_partition / other_fraction / edge>=0.02 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| CORE5 / Total+Spread / lag_partition / other_fraction / edge>=0.02 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| CORE5 / Total+Spread / lag_partition / other_fraction / edge>=0.02 / delay30 | 0 | 0 | — | — | — / — | — | — | — | — |
| CORE5 / Total+Spread / lag_direction / favorable_other_fraction / edge>=0.02 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| CORE5 / Total+Spread / lag_direction / unfavorable_other_fraction / edge>=0.02 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| CORE5 / Total+Spread / lag_partition / same_line / edge>=0.03 / contemporaneous | 7 | 7 | +100.0% | -11.5% | -0.28 / -0.28 | -33.1% | -33.1% | +3.22 | +2.2% |
| CORE5 / Total+Spread / lag_partition / same_line / edge>=0.03 / next | 4 | 7 | +57.1% | -51.2% | -1.05 / -1.05 | -100.0% | -100.0% | +0.39 | -4.1% |
| CORE5 / Total+Spread / lag_partition / same_line / edge>=0.03 / delay30 | 1 | 7 | +14.3% | +90.9% | — / — | — | — | +0.00 | -4.5% |
| CORE5 / Total+Spread / lag_partition / half_point / edge>=0.03 / contemporaneous | 475 | 475 | +100.0% | +2.2% | +0.53 / +0.57 | +1.9% | +1.7% | +4.64 | +4.0% |
| CORE5 / Total+Spread / lag_partition / half_point / edge>=0.03 / next | 395 | 475 | +83.2% | -1.0% | -0.23 / -0.25 | -1.4% | -1.6% | +3.56 | +1.9% |
| CORE5 / Total+Spread / lag_partition / half_point / edge>=0.03 / delay30 | 33 | 475 | +6.9% | +2.3% | +0.14 / +0.12 | -1.1% | -6.9% | +1.93 | -1.0% |
| CORE5 / Total+Spread / lag_direction / favorable_half_point / edge>=0.03 / contemporaneous | 449 | 449 | +100.0% | +1.1% | +0.26 / +0.28 | +0.9% | +0.6% | +4.77 | +4.1% |
| CORE5 / Total+Spread / lag_direction / unfavorable_half_point / edge>=0.03 / contemporaneous | 26 | 26 | +100.0% | +21.4% | +1.00 / +1.00 | +16.2% | +16.2% | +2.64 | +1.6% |
| CORE5 / Total+Spread / lag_partition / full_point_or_more / edge>=0.03 / contemporaneous | 554 | 554 | +100.0% | +9.4% | +2.37 / +2.28 | +9.1% | +8.6% | +4.10 | +3.2% |
| CORE5 / Total+Spread / lag_partition / full_point_or_more / edge>=0.03 / next | 507 | 554 | +91.5% | +9.8% | +2.36 / +2.30 | +9.5% | +9.2% | +2.40 | -0.0% |
| CORE5 / Total+Spread / lag_partition / full_point_or_more / edge>=0.03 / delay30 | 167 | 554 | +30.1% | -3.5% | -0.48 / -0.48 | -4.1% | -5.2% | +0.69 | -3.2% |
| CORE5 / Total+Spread / lag_direction / favorable_full_point_or_more / edge>=0.03 / contemporaneous | 548 | 548 | +100.0% | +10.1% | +2.55 / +2.43 | +9.9% | +9.3% | +4.12 | +3.2% |
| CORE5 / Total+Spread / lag_direction / unfavorable_full_point_or_more / edge>=0.03 / contemporaneous | 6 | 6 | +100.0% | -55.0% | -1.22 / -1.83 | -100.0% | -100.0% | +2.40 | +2.7% |
| CORE5 / Total+Spread / lag_partition / other_fraction / edge>=0.03 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| CORE5 / Total+Spread / lag_partition / other_fraction / edge>=0.03 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| CORE5 / Total+Spread / lag_partition / other_fraction / edge>=0.03 / delay30 | 0 | 0 | — | — | — / — | — | — | — | — |
| CORE5 / Total+Spread / lag_direction / favorable_other_fraction / edge>=0.03 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| CORE5 / Total+Spread / lag_direction / unfavorable_other_fraction / edge>=0.03 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| NBA / Total / lag_partition / same_line / edge>=0.03 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| NBA / Total / lag_partition / half_point / edge>=0.03 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| NBA / Total / lag_partition / full_point_or_more / edge>=0.03 / contemporaneous | 175 | 175 | +100.0% | +15.0% | +2.11 / +2.13 | +14.5% | +13.1% | +4.22 | +3.5% |
| NBA / Spread / lag_partition / same_line / edge>=0.03 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| NBA / Spread / lag_partition / half_point / edge>=0.03 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| NBA / Spread / lag_partition / full_point_or_more / edge>=0.03 / contemporaneous | 211 | 211 | +100.0% | +9.7% | +1.51 / +1.57 | +9.3% | +8.5% | +4.08 | +3.1% |
| NFL / Total / lag_partition / same_line / edge>=0.03 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| NFL / Total / lag_partition / half_point / edge>=0.03 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| NFL / Total / lag_partition / full_point_or_more / edge>=0.03 / contemporaneous | 65 | 65 | +100.0% | +20.8% | +1.80 / +1.78 | +19.6% | +18.5% | +4.57 | +4.2% |
| NFL / Spread / lag_partition / same_line / edge>=0.03 / contemporaneous | 2 | 2 | +100.0% | -1.9% | — / — | -100.0% | -100.0% | +4.45 | +3.9% |
| NFL / Spread / lag_partition / half_point / edge>=0.03 / contemporaneous | 15 | 15 | +100.0% | +1.0% | +0.04 / +0.04 | -6.4% | -6.4% | +2.94 | +1.9% |
| NFL / Spread / lag_partition / full_point_or_more / edge>=0.03 / contemporaneous | 102 | 102 | +100.0% | -9.1% | -0.96 / -0.95 | -10.9% | -12.1% | +3.59 | +2.4% |
| NHL / Total / lag_partition / same_line / edge>=0.03 / contemporaneous | 2 | 2 | +100.0% | +9.0% | — / — | -100.0% | -100.0% | +3.82 | +4.0% |
| NHL / Total / lag_partition / half_point / edge>=0.03 / contemporaneous | 460 | 460 | +100.0% | +2.3% | +0.54 / +0.57 | +1.9% | +1.7% | +4.70 | +4.1% |
| NHL / Total / lag_partition / full_point_or_more / edge>=0.03 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| NHL / Spread / lag_partition / same_line / edge>=0.03 / contemporaneous | 3 | 3 | +100.0% | -31.7% | -0.46 / -0.46 | -100.0% | -100.0% | +2.30 | +0.4% |
| NHL / Spread / lag_partition / half_point / edge>=0.03 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| NHL / Spread / lag_partition / full_point_or_more / edge>=0.03 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| NCAAF / Total / lag_partition / same_line / edge>=0.03 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| NCAAF / Total / lag_partition / half_point / edge>=0.03 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| NCAAF / Total / lag_partition / full_point_or_more / edge>=0.03 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| NCAAF / Spread / lag_partition / same_line / edge>=0.03 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| NCAAF / Spread / lag_partition / half_point / edge>=0.03 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| NCAAF / Spread / lag_partition / full_point_or_more / edge>=0.03 / contemporaneous | 1 | 1 | +100.0% | +87.7% | — / — | — | — | +9.76 | +13.2% |
| MLB / Total / lag_partition / same_line / edge>=0.03 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / Total / lag_partition / half_point / edge>=0.03 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / Total / lag_partition / full_point_or_more / edge>=0.03 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / Spread / lag_partition / same_line / edge>=0.03 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / Spread / lag_partition / half_point / edge>=0.03 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / Spread / lag_partition / full_point_or_more / edge>=0.03 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |

### First dislocation within each line-lag category

| Test | Bets | Signals | Fill rate | ROI | t game / date | ROI excl. top | LODO min | CLV (pp) | EV at close |
|---|---|---|---|---|---|---|---|---|---|
| CORE5 / Total / first_within_lag / same_line / edge>=0.02 / contemporaneous | 24 | 24 | +100.0% | +8.2% | +0.38 / +0.38 | +3.4% | +3.4% | +3.88 | +3.6% |
| CORE5 / Total / first_within_lag / same_line / edge>=0.02 / next | 14 | 24 | +58.3% | -44.4% | -1.82 / -1.90 | -56.1% | -54.9% | +2.53 | +0.4% |
| CORE5 / Total / first_within_lag / same_line / edge>=0.02 / delay30 | 1 | 24 | +4.2% | +92.6% | — / — | — | — | +5.06 | +4.8% |
| CORE5 / Total / first_within_lag / half_point / edge>=0.02 / contemporaneous | 1368 | 1368 | +100.0% | +6.8% | +2.84 / +2.89 | +6.7% | +6.4% | +4.23 | +3.1% |
| CORE5 / Total / first_within_lag / half_point / edge>=0.02 / next | 1218 | 1368 | +89.0% | +5.7% | +2.21 / +2.29 | +5.6% | +5.3% | +3.38 | +1.5% |
| CORE5 / Total / first_within_lag / half_point / edge>=0.02 / delay30 | 64 | 1368 | +4.7% | +13.8% | +1.18 / +1.14 | +12.2% | +9.9% | +0.55 | -3.7% |
| CORE5 / Total / first_within_lag / full_point_or_more / edge>=0.02 / contemporaneous | 668 | 668 | +100.0% | +7.2% | +1.95 / +1.96 | +7.0% | +6.6% | +3.91 | +2.9% |
| CORE5 / Total / first_within_lag / full_point_or_more / edge>=0.02 / next | 629 | 668 | +94.2% | +5.2% | +1.37 / +1.37 | +5.0% | +4.6% | +2.43 | +0.1% |
| CORE5 / Total / first_within_lag / full_point_or_more / edge>=0.02 / delay30 | 210 | 668 | +31.4% | +6.0% | +0.92 / +0.88 | +5.6% | +5.2% | +1.79 | -1.1% |
| CORE5 / Total / first_within_lag / other_fraction / edge>=0.02 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| CORE5 / Total / first_within_lag / other_fraction / edge>=0.02 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| CORE5 / Total / first_within_lag / other_fraction / edge>=0.02 / delay30 | 0 | 0 | — | — | — / — | — | — | — | — |
| CORE5 / Total / first_within_lag / same_line / edge>=0.03 / contemporaneous | 2 | 2 | +100.0% | +9.0% | — / — | -100.0% | -100.0% | +3.82 | +4.0% |
| CORE5 / Total / first_within_lag / same_line / edge>=0.03 / next | 1 | 2 | +50.0% | -100.0% | — / — | — | — | — | — |
| CORE5 / Total / first_within_lag / same_line / edge>=0.03 / delay30 | 0 | 2 | +0.0% | — | — / — | — | — | — | — |
| CORE5 / Total / first_within_lag / half_point / edge>=0.03 / contemporaneous | 460 | 460 | +100.0% | +2.3% | +0.54 / +0.57 | +1.9% | +1.7% | +4.70 | +4.1% |
| CORE5 / Total / first_within_lag / half_point / edge>=0.03 / next | 382 | 460 | +83.0% | -0.8% | -0.17 / -0.19 | -1.2% | -1.3% | +3.60 | +1.9% |
| CORE5 / Total / first_within_lag / half_point / edge>=0.03 / delay30 | 24 | 460 | +5.2% | +9.3% | +0.47 / +0.42 | +4.9% | -2.8% | +2.13 | -0.6% |
| CORE5 / Total / first_within_lag / full_point_or_more / edge>=0.03 / contemporaneous | 240 | 240 | +100.0% | +16.6% | +2.74 / +2.70 | +16.2% | +15.2% | +4.32 | +3.7% |
| CORE5 / Total / first_within_lag / full_point_or_more / edge>=0.03 / next | 226 | 240 | +94.2% | +14.7% | +2.38 / +2.40 | +14.4% | +13.7% | +2.77 | +0.7% |
| CORE5 / Total / first_within_lag / full_point_or_more / edge>=0.03 / delay30 | 72 | 240 | +30.0% | +14.2% | +1.30 / +1.35 | +13.0% | +12.0% | +1.58 | -1.6% |
| CORE5 / Total / first_within_lag / other_fraction / edge>=0.03 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| CORE5 / Total / first_within_lag / other_fraction / edge>=0.03 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| CORE5 / Total / first_within_lag / other_fraction / edge>=0.03 / delay30 | 0 | 0 | — | — | — / — | — | — | — | — |
| CORE5 / Spread / first_within_lag / same_line / edge>=0.02 / contemporaneous | 26 | 26 | +100.0% | +4.2% | +0.20 / +0.20 | -3.4% | -4.1% | +3.38 | +2.3% |
| CORE5 / Spread / first_within_lag / same_line / edge>=0.02 / next | 16 | 26 | +61.5% | +4.7% | +0.19 / +0.19 | -4.2% | -4.2% | +2.12 | -0.6% |
| CORE5 / Spread / first_within_lag / same_line / edge>=0.02 / delay30 | 7 | 26 | +26.9% | +22.5% | +0.66 / +0.66 | +11.1% | +11.1% | +1.42 | -1.7% |
| CORE5 / Spread / first_within_lag / half_point / edge>=0.02 / contemporaneous | 113 | 113 | +100.0% | -3.0% | -0.32 / -0.33 | -4.0% | -4.9% | +2.10 | -0.1% |
| CORE5 / Spread / first_within_lag / half_point / edge>=0.02 / next | 95 | 113 | +84.1% | -10.2% | -1.03 / -1.05 | -11.5% | -12.5% | +1.32 | -1.7% |
| CORE5 / Spread / first_within_lag / half_point / edge>=0.02 / delay30 | 59 | 113 | +52.2% | -18.8% | -1.51 / -1.59 | -20.8% | -22.7% | +0.68 | -3.2% |
| CORE5 / Spread / first_within_lag / full_point_or_more / edge>=0.02 / contemporaneous | 561 | 561 | +100.0% | +6.1% | +1.51 / +1.58 | +5.7% | +5.4% | +3.44 | +2.0% |
| CORE5 / Spread / first_within_lag / full_point_or_more / edge>=0.02 / next | 511 | 561 | +91.1% | +5.0% | +1.20 / +1.26 | +4.7% | +4.4% | +1.88 | -1.0% |
| CORE5 / Spread / first_within_lag / full_point_or_more / edge>=0.02 / delay30 | 176 | 561 | +31.4% | -2.1% | -0.29 / -0.30 | -3.3% | -4.3% | +0.70 | -3.1% |
| CORE5 / Spread / first_within_lag / other_fraction / edge>=0.02 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| CORE5 / Spread / first_within_lag / other_fraction / edge>=0.02 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| CORE5 / Spread / first_within_lag / other_fraction / edge>=0.02 / delay30 | 0 | 0 | — | — | — / — | — | — | — | — |
| CORE5 / Spread / first_within_lag / same_line / edge>=0.03 / contemporaneous | 5 | 5 | +100.0% | -19.8% | -0.40 / -0.40 | -51.0% | -51.0% | +3.02 | +1.6% |
| CORE5 / Spread / first_within_lag / same_line / edge>=0.03 / next | 3 | 5 | +60.0% | -34.9% | -0.54 / -0.54 | -100.0% | -100.0% | +0.39 | -4.1% |
| CORE5 / Spread / first_within_lag / same_line / edge>=0.03 / delay30 | 1 | 5 | +20.0% | +90.9% | — / — | — | — | +0.00 | -4.5% |
| CORE5 / Spread / first_within_lag / half_point / edge>=0.03 / contemporaneous | 15 | 15 | +100.0% | +1.0% | +0.04 / +0.04 | -6.4% | -6.4% | +2.94 | +1.9% |
| CORE5 / Spread / first_within_lag / half_point / edge>=0.03 / next | 13 | 15 | +86.7% | -8.2% | -0.29 / -0.29 | -17.6% | -17.6% | +2.51 | +1.1% |
| CORE5 / Spread / first_within_lag / half_point / edge>=0.03 / delay30 | 9 | 15 | +60.0% | -16.4% | -0.50 / -0.50 | -29.9% | -29.9% | +1.44 | -1.7% |
| CORE5 / Spread / first_within_lag / full_point_or_more / edge>=0.03 / contemporaneous | 314 | 314 | +100.0% | +3.8% | +0.72 / +0.73 | +3.3% | +3.0% | +3.93 | +2.9% |
| CORE5 / Spread / first_within_lag / full_point_or_more / edge>=0.03 / next | 281 | 314 | +89.5% | +5.9% | +1.05 / +1.07 | +5.3% | +5.0% | +2.10 | -0.6% |
| CORE5 / Spread / first_within_lag / full_point_or_more / edge>=0.03 / delay30 | 95 | 314 | +30.3% | -16.9% | -1.75 / -1.79 | -18.1% | -19.2% | +0.03 | -4.5% |
| CORE5 / Spread / first_within_lag / other_fraction / edge>=0.03 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| CORE5 / Spread / first_within_lag / other_fraction / edge>=0.03 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| CORE5 / Spread / first_within_lag / other_fraction / edge>=0.03 / delay30 | 0 | 0 | — | — | — / — | — | — | — | — |
| CORE5 / Total+Spread / first_within_lag / same_line / edge>=0.02 / contemporaneous | 50 | 50 | +100.0% | +6.1% | +0.42 / +0.42 | +2.2% | +2.0% | +3.65 | +3.0% |
| CORE5 / Total+Spread / first_within_lag / same_line / edge>=0.02 / next | 30 | 50 | +60.0% | -18.2% | -1.03 / -1.03 | -23.6% | -23.6% | +2.31 | -0.1% |
| CORE5 / Total+Spread / first_within_lag / same_line / edge>=0.02 / delay30 | 8 | 50 | +16.0% | +31.3% | +1.02 / +1.02 | +22.5% | +22.5% | +1.88 | -0.9% |
| CORE5 / Total+Spread / first_within_lag / half_point / edge>=0.02 / contemporaneous | 1481 | 1481 | +100.0% | +6.0% | +2.60 / +2.63 | +5.9% | +5.7% | +4.07 | +2.9% |
| CORE5 / Total+Spread / first_within_lag / half_point / edge>=0.02 / next | 1313 | 1481 | +88.7% | +4.5% | +1.81 / +1.86 | +4.4% | +4.1% | +3.24 | +1.3% |
| CORE5 / Total+Spread / first_within_lag / half_point / edge>=0.02 / delay30 | 123 | 1481 | +8.3% | -1.8% | -0.21 / -0.21 | -2.8% | -4.2% | +0.62 | -3.4% |
| CORE5 / Total+Spread / first_within_lag / full_point_or_more / edge>=0.02 / contemporaneous | 1229 | 1229 | +100.0% | +6.7% | +2.44 / +2.48 | +6.5% | +6.3% | +3.70 | +2.5% |
| CORE5 / Total+Spread / first_within_lag / full_point_or_more / edge>=0.02 / next | 1140 | 1229 | +92.8% | +5.1% | +1.79 / +1.82 | +4.9% | +4.7% | +2.19 | -0.4% |
| CORE5 / Total+Spread / first_within_lag / full_point_or_more / edge>=0.02 / delay30 | 386 | 1229 | +31.4% | +2.3% | +0.47 / +0.45 | +1.8% | +1.1% | +1.30 | -2.0% |
| CORE5 / Total+Spread / first_within_lag / other_fraction / edge>=0.02 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| CORE5 / Total+Spread / first_within_lag / other_fraction / edge>=0.02 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| CORE5 / Total+Spread / first_within_lag / other_fraction / edge>=0.02 / delay30 | 0 | 0 | — | — | — / — | — | — | — | — |
| CORE5 / Total+Spread / first_within_lag / same_line / edge>=0.03 / contemporaneous | 7 | 7 | +100.0% | -11.5% | -0.28 / -0.28 | -33.1% | -33.1% | +3.22 | +2.2% |
| CORE5 / Total+Spread / first_within_lag / same_line / edge>=0.03 / next | 4 | 7 | +57.1% | -51.2% | -1.05 / -1.05 | -100.0% | -100.0% | +0.39 | -4.1% |
| CORE5 / Total+Spread / first_within_lag / same_line / edge>=0.03 / delay30 | 1 | 7 | +14.3% | +90.9% | — / — | — | — | +0.00 | -4.5% |
| CORE5 / Total+Spread / first_within_lag / half_point / edge>=0.03 / contemporaneous | 475 | 475 | +100.0% | +2.2% | +0.53 / +0.57 | +1.9% | +1.7% | +4.64 | +4.0% |
| CORE5 / Total+Spread / first_within_lag / half_point / edge>=0.03 / next | 395 | 475 | +83.2% | -1.0% | -0.23 / -0.25 | -1.4% | -1.6% | +3.56 | +1.9% |
| CORE5 / Total+Spread / first_within_lag / half_point / edge>=0.03 / delay30 | 33 | 475 | +6.9% | +2.3% | +0.14 / +0.12 | -1.1% | -6.9% | +1.93 | -1.0% |
| CORE5 / Total+Spread / first_within_lag / full_point_or_more / edge>=0.03 / contemporaneous | 554 | 554 | +100.0% | +9.4% | +2.37 / +2.28 | +9.1% | +8.6% | +4.10 | +3.2% |
| CORE5 / Total+Spread / first_within_lag / full_point_or_more / edge>=0.03 / next | 507 | 554 | +91.5% | +9.8% | +2.36 / +2.30 | +9.5% | +9.2% | +2.40 | -0.0% |
| CORE5 / Total+Spread / first_within_lag / full_point_or_more / edge>=0.03 / delay30 | 167 | 554 | +30.1% | -3.5% | -0.48 / -0.48 | -4.1% | -5.2% | +0.69 | -3.2% |
| CORE5 / Total+Spread / first_within_lag / other_fraction / edge>=0.03 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| CORE5 / Total+Spread / first_within_lag / other_fraction / edge>=0.03 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| CORE5 / Total+Spread / first_within_lag / other_fraction / edge>=0.03 / delay30 | 0 | 0 | — | — | — / — | — | — | — | — |

### Soft-book attribution

| Test | Bets | Signals | Fill rate | ROI | t game / date | ROI excl. top | LODO min | CLV (pp) | EV at close |
|---|---|---|---|---|---|---|---|---|---|
| CORE5 / Total / book_partition / draftkings / edge>=0.02 / contemporaneous | 482 | 482 | +100.0% | +6.4% | +1.55 / +1.61 | +6.1% | +5.9% | +4.32 | +3.7% |
| CORE5 / Total / book_partition / draftkings / edge>=0.02 / next | 447 | 482 | +92.7% | +5.6% | +1.27 / +1.35 | +5.3% | +4.8% | +2.86 | +0.9% |
| CORE5 / Total / book_partition / draftkings / edge>=0.02 / delay30 | 129 | 482 | +26.8% | +2.9% | +0.35 / +0.32 | +2.1% | +0.9% | +1.98 | -0.7% |
| CORE5 / Total / book_partition / draftkings / edge>=0.03 / contemporaneous | 130 | 130 | +100.0% | +20.9% | +2.64 / +2.70 | +19.9% | +19.8% | +4.95 | +4.9% |
| CORE5 / Total / book_partition / draftkings / edge>=0.03 / next | 121 | 130 | +93.1% | +15.9% | +1.87 / +1.99 | +14.8% | +14.5% | +2.97 | +1.1% |
| CORE5 / Total / book_partition / draftkings / edge>=0.03 / delay30 | 37 | 130 | +28.5% | +20.3% | +1.29 / +1.23 | +17.8% | +15.6% | +2.42 | +0.1% |
| CORE5 / Total / book_partition / fanduel / edge>=0.02 / contemporaneous | 499 | 499 | +100.0% | +6.1% | +1.48 / +1.47 | +5.8% | +5.3% | +3.88 | +2.4% |
| CORE5 / Total / book_partition / fanduel / edge>=0.02 / next | 471 | 499 | +94.4% | +5.0% | +1.19 / +1.17 | +4.8% | +4.4% | +2.94 | +0.7% |
| CORE5 / Total / book_partition / fanduel / edge>=0.02 / delay30 | 68 | 499 | +13.6% | +10.5% | +0.93 / +0.83 | +9.1% | +7.9% | +1.27 | -2.2% |
| CORE5 / Total / book_partition / fanduel / edge>=0.03 / contemporaneous | 187 | 187 | +100.0% | +4.1% | +0.59 / +0.60 | +3.4% | +2.7% | +4.04 | +2.9% |
| CORE5 / Total / book_partition / fanduel / edge>=0.03 / next | 166 | 187 | +88.8% | +7.1% | +0.98 / +0.98 | +6.4% | +5.6% | +2.93 | +0.8% |
| CORE5 / Total / book_partition / fanduel / edge>=0.03 / delay30 | 29 | 187 | +15.5% | +8.3% | +0.47 / +0.48 | +5.2% | +5.2% | +1.22 | -2.2% |
| CORE5 / Total / book_partition / betmgm / edge>=0.02 / contemporaneous | 308 | 308 | +100.0% | +2.9% | +0.56 / +0.57 | +2.6% | +2.1% | +3.40 | +1.9% |
| CORE5 / Total / book_partition / betmgm / edge>=0.02 / next | 271 | 308 | +88.0% | -1.8% | -0.33 / -0.34 | -2.2% | -2.8% | +2.52 | +0.3% |
| CORE5 / Total / book_partition / betmgm / edge>=0.02 / delay30 | 25 | 308 | +8.1% | +10.8% | +0.58 / +0.60 | +7.4% | +7.5% | -0.34 | -5.1% |
| CORE5 / Total / book_partition / betmgm / edge>=0.03 / contemporaneous | 94 | 94 | +100.0% | +8.6% | +0.92 / +0.96 | +7.7% | +6.9% | +3.27 | +1.7% |
| CORE5 / Total / book_partition / betmgm / edge>=0.03 / next | 72 | 94 | +76.6% | +2.1% | +0.19 / +0.20 | +0.6% | -0.5% | +1.70 | -1.3% |
| CORE5 / Total / book_partition / betmgm / edge>=0.03 / delay30 | 8 | 94 | +8.5% | +8.0% | +0.24 / +0.24 | -3.9% | -3.9% | -1.16 | -6.7% |
| CORE5 / Total / book_partition / williamhill_us / edge>=0.02 / contemporaneous | 155 | 155 | +100.0% | +14.0% | +1.86 / +1.82 | +13.2% | +12.2% | +3.62 | +2.4% |
| CORE5 / Total / book_partition / williamhill_us / edge>=0.02 / next | 121 | 155 | +78.1% | +12.1% | +1.42 / +1.40 | +11.0% | +9.7% | +2.97 | +1.2% |
| CORE5 / Total / book_partition / williamhill_us / edge>=0.02 / delay30 | 4 | 155 | +2.6% | -3.0% | -0.05 / -0.05 | -37.7% | -37.7% | +0.73 | -3.2% |
| CORE5 / Total / book_partition / williamhill_us / edge>=0.03 / contemporaneous | 74 | 74 | +100.0% | +9.8% | +0.89 / +0.88 | +8.0% | +8.0% | +3.94 | +3.2% |
| CORE5 / Total / book_partition / williamhill_us / edge>=0.03 / next | 53 | 74 | +71.6% | +0.1% | +0.01 / +0.01 | -2.5% | -2.5% | +3.74 | +2.6% |
| CORE5 / Total / book_partition / williamhill_us / edge>=0.03 / delay30 | 1 | 74 | +1.4% | -100.0% | — / — | — | — | -3.68 | -11.7% |
| CORE5 / Total / book_partition / caesars / edge>=0.02 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| CORE5 / Total / book_partition / caesars / edge>=0.02 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| CORE5 / Total / book_partition / caesars / edge>=0.02 / delay30 | 0 | 0 | — | — | — / — | — | — | — | — |
| CORE5 / Total / book_partition / caesars / edge>=0.03 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| CORE5 / Total / book_partition / caesars / edge>=0.03 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| CORE5 / Total / book_partition / caesars / edge>=0.03 / delay30 | 0 | 0 | — | — | — / — | — | — | — | — |
| CORE5 / Total / book_partition / fanatics / edge>=0.02 / contemporaneous | 113 | 113 | +100.0% | +1.7% | +0.21 / +0.23 | +0.9% | +0.3% | +4.04 | +2.9% |
| CORE5 / Total / book_partition / fanatics / edge>=0.02 / next | 96 | 113 | +85.0% | +3.3% | +0.35 / +0.38 | +2.2% | +1.6% | +2.87 | +0.6% |
| CORE5 / Total / book_partition / fanatics / edge>=0.02 / delay30 | 1 | 113 | +0.9% | -100.0% | — / — | — | — | +3.91 | +2.9% |
| CORE5 / Total / book_partition / fanatics / edge>=0.03 / contemporaneous | 31 | 31 | +100.0% | -17.6% | -1.06 / -1.04 | -21.3% | -21.3% | +5.40 | +5.5% |
| CORE5 / Total / book_partition / fanatics / edge>=0.03 / next | 25 | 31 | +80.6% | -13.2% | -0.70 / -0.68 | -18.3% | -18.3% | +4.90 | +4.3% |
| CORE5 / Total / book_partition / fanatics / edge>=0.03 / delay30 | 0 | 31 | +0.0% | — | — / — | — | — | — | — |
| CORE5 / Total / book_partition / betrivers / edge>=0.02 / contemporaneous | 481 | 481 | +100.0% | +9.3% | +2.28 / +2.28 | +9.1% | +8.6% | +4.79 | +3.9% |
| CORE5 / Total / book_partition / betrivers / edge>=0.02 / next | 443 | 481 | +92.1% | +8.2% | +1.91 / +1.89 | +7.9% | +7.4% | +3.72 | +1.9% |
| CORE5 / Total / book_partition / betrivers / edge>=0.02 / delay30 | 48 | 481 | +10.0% | +20.6% | +1.56 / +1.53 | +18.8% | +15.9% | +1.90 | -1.2% |
| CORE5 / Total / book_partition / betrivers / edge>=0.03 / contemporaneous | 186 | 186 | +100.0% | +3.0% | +0.46 / +0.49 | +2.5% | +1.7% | +5.47 | +5.3% |
| CORE5 / Total / book_partition / betrivers / edge>=0.03 / next | 172 | 186 | +92.5% | +0.0% | +0.01 / +0.01 | -0.6% | -1.1% | +4.12 | +2.8% |
| CORE5 / Total / book_partition / betrivers / edge>=0.03 / delay30 | 21 | 186 | +11.3% | +13.9% | +0.68 / +0.73 | +9.4% | +6.0% | +2.31 | -0.5% |
| CORE5 / Total / book_partition / espnbet / edge>=0.02 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| CORE5 / Total / book_partition / espnbet / edge>=0.02 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| CORE5 / Total / book_partition / espnbet / edge>=0.02 / delay30 | 0 | 0 | — | — | — / — | — | — | — | — |
| CORE5 / Total / book_partition / espnbet / edge>=0.03 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| CORE5 / Total / book_partition / espnbet / edge>=0.03 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| CORE5 / Total / book_partition / espnbet / edge>=0.03 / delay30 | 0 | 0 | — | — | — / — | — | — | — | — |
| CORE5 / Spread / book_partition / draftkings / edge>=0.02 / contemporaneous | 193 | 193 | +100.0% | +8.1% | +1.19 / +1.29 | +7.6% | +7.2% | +3.20 | +1.6% |
| CORE5 / Spread / book_partition / draftkings / edge>=0.02 / next | 184 | 193 | +95.3% | +4.8% | +0.69 / +0.76 | +4.3% | +3.8% | +2.23 | -0.3% |
| CORE5 / Spread / book_partition / draftkings / edge>=0.02 / delay30 | 73 | 193 | +37.8% | -3.7% | -0.33 / -0.35 | -5.0% | -6.3% | +0.87 | -2.9% |
| CORE5 / Spread / book_partition / draftkings / edge>=0.03 / contemporaneous | 70 | 70 | +100.0% | +15.6% | +1.44 / +1.35 | +14.5% | +13.6% | +4.11 | +3.3% |
| CORE5 / Spread / book_partition / draftkings / edge>=0.03 / next | 65 | 70 | +92.9% | +13.1% | +1.14 / +1.07 | +11.8% | +10.8% | +2.95 | +1.1% |
| CORE5 / Spread / book_partition / draftkings / edge>=0.03 / delay30 | 29 | 70 | +41.4% | -15.1% | -0.85 / -0.83 | -19.1% | -19.1% | -0.24 | -5.0% |
| CORE5 / Spread / book_partition / fanduel / edge>=0.02 / contemporaneous | 169 | 169 | +100.0% | +0.1% | +0.02 / +0.02 | -1.0% | -1.0% | +2.57 | +0.3% |
| CORE5 / Spread / book_partition / fanduel / edge>=0.02 / next | 153 | 169 | +90.5% | +0.3% | +0.03 / +0.04 | -0.4% | -1.0% | +1.42 | -1.9% |
| CORE5 / Spread / book_partition / fanduel / edge>=0.02 / delay30 | 63 | 169 | +37.3% | -0.3% | -0.02 / -0.02 | -1.9% | -3.4% | +0.85 | -3.0% |
| CORE5 / Spread / book_partition / fanduel / edge>=0.03 / contemporaneous | 93 | 93 | +100.0% | -12.2% | -1.25 / -1.25 | -13.4% | -14.5% | +2.81 | +0.7% |
| CORE5 / Spread / book_partition / fanduel / edge>=0.03 / next | 85 | 93 | +91.4% | -7.2% | -0.70 / -0.70 | -8.4% | -9.6% | +1.57 | -1.6% |
| CORE5 / Spread / book_partition / fanduel / edge>=0.03 / delay30 | 30 | 93 | +32.3% | -23.9% | -1.38 / -1.40 | -28.1% | -28.1% | -0.01 | -4.6% |
| CORE5 / Spread / book_partition / betmgm / edge>=0.02 / contemporaneous | 92 | 92 | +100.0% | -6.8% | -0.66 / -0.70 | -8.9% | -9.0% | +3.50 | +2.6% |
| CORE5 / Spread / book_partition / betmgm / edge>=0.02 / next | 75 | 92 | +81.5% | -1.2% | -0.10 / -0.11 | -3.8% | -3.2% | +2.08 | -0.2% |
| CORE5 / Spread / book_partition / betmgm / edge>=0.02 / delay30 | 29 | 92 | +31.5% | -14.5% | -0.73 / -0.76 | -22.0% | -21.4% | +1.77 | -0.6% |
| CORE5 / Spread / book_partition / betmgm / edge>=0.03 / contemporaneous | 54 | 54 | +100.0% | +4.1% | +0.30 / +0.32 | +0.9% | +0.8% | +4.03 | +3.7% |
| CORE5 / Spread / book_partition / betmgm / edge>=0.03 / next | 47 | 54 | +87.0% | +11.5% | +0.80 / +0.85 | +8.0% | +8.0% | +2.06 | -0.2% |
| CORE5 / Spread / book_partition / betmgm / edge>=0.03 / delay30 | 10 | 54 | +18.5% | -42.7% | -1.47 / -1.47 | -57.6% | -57.6% | +0.82 | -2.4% |
| CORE5 / Spread / book_partition / williamhill_us / edge>=0.02 / contemporaneous | 83 | 83 | +100.0% | +11.7% | +1.11 / +1.17 | +10.6% | +9.6% | +3.63 | +2.7% |
| CORE5 / Spread / book_partition / williamhill_us / edge>=0.02 / next | 67 | 83 | +80.7% | +3.9% | +0.33 / +0.35 | +2.3% | +1.0% | +1.51 | -1.5% |
| CORE5 / Spread / book_partition / williamhill_us / edge>=0.02 / delay30 | 27 | 83 | +32.5% | -14.5% | -0.77 / -0.80 | -18.9% | -18.9% | +0.53 | -3.4% |
| CORE5 / Spread / book_partition / williamhill_us / edge>=0.03 / contemporaneous | 36 | 36 | +100.0% | +19.4% | +1.20 / +1.27 | +17.0% | +17.0% | +3.81 | +3.0% |
| CORE5 / Spread / book_partition / williamhill_us / edge>=0.03 / next | 29 | 36 | +80.6% | +6.3% | +0.35 / +0.37 | +2.8% | +2.8% | +0.91 | -2.6% |
| CORE5 / Spread / book_partition / williamhill_us / edge>=0.03 / delay30 | 11 | 36 | +30.6% | -12.4% | -0.41 / -0.41 | -23.6% | -23.6% | +0.86 | -2.7% |
| CORE5 / Spread / book_partition / caesars / edge>=0.02 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| CORE5 / Spread / book_partition / caesars / edge>=0.02 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| CORE5 / Spread / book_partition / caesars / edge>=0.02 / delay30 | 0 | 0 | — | — | — / — | — | — | — | — |
| CORE5 / Spread / book_partition / caesars / edge>=0.03 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| CORE5 / Spread / book_partition / caesars / edge>=0.03 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| CORE5 / Spread / book_partition / caesars / edge>=0.03 / delay30 | 0 | 0 | — | — | — / — | — | — | — | — |
| CORE5 / Spread / book_partition / fanatics / edge>=0.02 / contemporaneous | 38 | 38 | +100.0% | +0.9% | +0.06 / +0.06 | -1.8% | -4.1% | +3.50 | +2.2% |
| CORE5 / Spread / book_partition / fanatics / edge>=0.02 / next | 34 | 38 | +89.5% | -1.6% | -0.10 / -0.09 | -4.6% | -7.3% | +1.78 | -1.1% |
| CORE5 / Spread / book_partition / fanatics / edge>=0.02 / delay30 | 5 | 38 | +13.2% | -40.0% | -1.00 / -1.00 | -75.0% | -75.0% | +1.04 | -2.3% |
| CORE5 / Spread / book_partition / fanatics / edge>=0.03 / contemporaneous | 17 | 17 | +100.0% | +11.6% | +0.50 / +0.53 | +6.4% | +6.4% | +4.93 | +4.9% |
| CORE5 / Spread / book_partition / fanatics / edge>=0.03 / next | 13 | 17 | +76.5% | +32.2% | +1.26 / +1.26 | +27.3% | +27.3% | +2.56 | +0.3% |
| CORE5 / Spread / book_partition / fanatics / edge>=0.03 / delay30 | 1 | 17 | +5.9% | +0.0% | — / — | — | — | -1.48 | -7.4% |
| CORE5 / Spread / book_partition / betrivers / edge>=0.02 / contemporaneous | 111 | 111 | +100.0% | +10.1% | +1.12 / +1.14 | +8.8% | +8.7% | +4.08 | +2.9% |
| CORE5 / Spread / book_partition / betrivers / edge>=0.02 / next | 97 | 111 | +87.4% | +7.8% | +0.81 / +0.81 | +6.4% | +6.1% | +1.87 | -1.4% |
| CORE5 / Spread / book_partition / betrivers / edge>=0.02 / delay30 | 35 | 111 | +31.5% | +3.1% | +0.19 / +0.19 | +0.3% | +0.3% | -0.08 | -4.9% |
| CORE5 / Spread / book_partition / betrivers / edge>=0.03 / contemporaneous | 64 | 64 | +100.0% | +0.7% | +0.06 / +0.06 | -0.7% | -2.0% | +4.84 | +4.2% |
| CORE5 / Spread / book_partition / betrivers / edge>=0.03 / next | 58 | 64 | +90.6% | +1.2% | +0.10 / +0.10 | -0.4% | -0.4% | +2.47 | -0.3% |
| CORE5 / Spread / book_partition / betrivers / edge>=0.03 / delay30 | 24 | 64 | +37.5% | +2.4% | +0.12 / +0.12 | -1.5% | -1.5% | +0.13 | -4.6% |
| CORE5 / Spread / book_partition / espnbet / edge>=0.02 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| CORE5 / Spread / book_partition / espnbet / edge>=0.02 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| CORE5 / Spread / book_partition / espnbet / edge>=0.02 / delay30 | 0 | 0 | — | — | — / — | — | — | — | — |
| CORE5 / Spread / book_partition / espnbet / edge>=0.03 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| CORE5 / Spread / book_partition / espnbet / edge>=0.03 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| CORE5 / Spread / book_partition / espnbet / edge>=0.03 / delay30 | 0 | 0 | — | — | — / — | — | — | — | — |

### First dislocation within each soft book

| Test | Bets | Signals | Fill rate | ROI | t game / date | ROI excl. top | LODO min | CLV (pp) | EV at close |
|---|---|---|---|---|---|---|---|---|---|
| CORE5 / Total / first_within_book / draftkings / edge>=0.02 / contemporaneous | 839 | 839 | +100.0% | +2.3% | +0.73 / +0.77 | +2.1% | +1.8% | +3.75 | +2.6% |
| CORE5 / Total / first_within_book / draftkings / edge>=0.02 / next | 753 | 839 | +89.7% | +2.5% | +0.74 / +0.77 | +2.3% | +1.9% | +2.72 | +0.7% |
| CORE5 / Total / first_within_book / draftkings / edge>=0.02 / delay30 | 160 | 839 | +19.1% | +1.8% | +0.24 / +0.22 | +1.1% | +0.0% | +1.92 | -0.8% |
| CORE5 / Total / first_within_book / draftkings / edge>=0.03 / contemporaneous | 198 | 198 | +100.0% | +19.3% | +2.99 / +3.06 | +18.6% | +18.3% | +4.44 | +3.9% |
| CORE5 / Total / first_within_book / draftkings / edge>=0.03 / next | 176 | 198 | +88.9% | +17.9% | +2.58 / +2.64 | +17.1% | +16.6% | +2.86 | +0.9% |
| CORE5 / Total / first_within_book / draftkings / edge>=0.03 / delay30 | 46 | 198 | +23.2% | +16.9% | +1.21 / +1.16 | +14.9% | +11.6% | +2.39 | +0.0% |
| CORE5 / Total / first_within_book / fanduel / edge>=0.02 / contemporaneous | 841 | 841 | +100.0% | +6.9% | +2.19 / +2.15 | +6.7% | +6.3% | +3.53 | +1.8% |
| CORE5 / Total / first_within_book / fanduel / edge>=0.02 / next | 747 | 841 | +88.8% | +4.8% | +1.43 / +1.40 | +4.6% | +4.3% | +2.77 | +0.3% |
| CORE5 / Total / first_within_book / fanduel / edge>=0.02 / delay30 | 98 | 841 | +11.7% | +9.6% | +1.01 / +0.95 | +8.5% | +7.8% | +1.27 | -2.2% |
| CORE5 / Total / first_within_book / fanduel / edge>=0.03 / contemporaneous | 246 | 246 | +100.0% | +6.3% | +1.05 / +1.04 | +5.7% | +5.2% | +3.94 | +2.7% |
| CORE5 / Total / first_within_book / fanduel / edge>=0.03 / next | 212 | 246 | +86.2% | +8.4% | +1.30 / +1.28 | +7.7% | +7.2% | +2.89 | +0.7% |
| CORE5 / Total / first_within_book / fanduel / edge>=0.03 / delay30 | 37 | 246 | +15.0% | +4.9% | +0.32 / +0.32 | +2.4% | +2.4% | +1.07 | -2.6% |
| CORE5 / Total / first_within_book / betmgm / edge>=0.02 / contemporaneous | 497 | 497 | +100.0% | +4.6% | +1.15 / +1.20 | +4.4% | +4.0% | +3.13 | +1.4% |
| CORE5 / Total / first_within_book / betmgm / edge>=0.02 / next | 418 | 497 | +84.1% | +1.9% | +0.42 / +0.45 | +1.6% | +1.2% | +2.31 | -0.1% |
| CORE5 / Total / first_within_book / betmgm / edge>=0.02 / delay30 | 33 | 497 | +6.6% | +13.2% | +0.81 / +0.80 | +10.5% | +10.5% | -0.45 | -5.3% |
| CORE5 / Total / first_within_book / betmgm / edge>=0.03 / contemporaneous | 133 | 133 | +100.0% | +15.9% | +2.05 / +2.12 | +15.2% | +14.3% | +3.49 | +2.1% |
| CORE5 / Total / first_within_book / betmgm / edge>=0.03 / next | 102 | 133 | +76.7% | +10.9% | +1.20 / +1.26 | +10.0% | +9.3% | +2.15 | -0.4% |
| CORE5 / Total / first_within_book / betmgm / edge>=0.03 / delay30 | 11 | 133 | +8.3% | +13.4% | +0.47 / +0.47 | +5.5% | +5.5% | -1.26 | -6.8% |
| CORE5 / Total / first_within_book / williamhill_us / edge>=0.02 / contemporaneous | 503 | 503 | +100.0% | +4.8% | +1.17 / +1.15 | +4.5% | +4.1% | +3.25 | +1.7% |
| CORE5 / Total / first_within_book / williamhill_us / edge>=0.02 / next | 405 | 503 | +80.5% | +0.9% | +0.21 / +0.21 | +0.6% | +0.0% | +2.51 | +0.3% |
| CORE5 / Total / first_within_book / williamhill_us / edge>=0.02 / delay30 | 37 | 503 | +7.4% | -9.3% | -0.59 / -0.55 | -12.4% | -15.1% | +1.34 | -2.0% |
| CORE5 / Total / first_within_book / williamhill_us / edge>=0.03 / contemporaneous | 140 | 140 | +100.0% | +7.3% | +0.92 / +0.91 | +6.4% | +5.7% | +3.67 | +2.5% |
| CORE5 / Total / first_within_book / williamhill_us / edge>=0.03 / next | 107 | 140 | +76.4% | -0.9% | -0.10 / -0.10 | -2.2% | -2.2% | +2.83 | +0.9% |
| CORE5 / Total / first_within_book / williamhill_us / edge>=0.03 / delay30 | 10 | 140 | +7.1% | -3.6% | -0.11 / -0.11 | -14.9% | -14.9% | +2.25 | -0.2% |
| CORE5 / Total / first_within_book / caesars / edge>=0.02 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| CORE5 / Total / first_within_book / caesars / edge>=0.02 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| CORE5 / Total / first_within_book / caesars / edge>=0.02 / delay30 | 0 | 0 | — | — | — / — | — | — | — | — |
| CORE5 / Total / first_within_book / caesars / edge>=0.03 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| CORE5 / Total / first_within_book / caesars / edge>=0.03 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| CORE5 / Total / first_within_book / caesars / edge>=0.03 / delay30 | 0 | 0 | — | — | — / — | — | — | — | — |
| CORE5 / Total / first_within_book / fanatics / edge>=0.02 / contemporaneous | 367 | 367 | +100.0% | +7.8% | +1.68 / +1.75 | +7.5% | +7.0% | +3.90 | +2.7% |
| CORE5 / Total / first_within_book / fanatics / edge>=0.02 / next | 308 | 367 | +83.9% | +6.1% | +1.17 / +1.21 | +5.6% | +5.1% | +3.07 | +1.0% |
| CORE5 / Total / first_within_book / fanatics / edge>=0.02 / delay30 | 11 | 367 | +3.0% | +21.0% | +0.72 / +0.62 | +12.1% | -6.7% | +1.45 | -1.8% |
| CORE5 / Total / first_within_book / fanatics / edge>=0.03 / contemporaneous | 93 | 93 | +100.0% | +15.4% | +1.64 / +1.66 | +14.1% | +13.2% | +4.71 | +4.3% |
| CORE5 / Total / first_within_book / fanatics / edge>=0.03 / next | 76 | 93 | +81.7% | +17.0% | +1.63 / +1.62 | +15.4% | +13.6% | +3.86 | +2.5% |
| CORE5 / Total / first_within_book / fanatics / edge>=0.03 / delay30 | 5 | 93 | +5.4% | +53.0% | +1.37 / +1.08 | +38.8% | -10.0% | +3.12 | +1.4% |
| CORE5 / Total / first_within_book / betrivers / edge>=0.02 / contemporaneous | 673 | 673 | +100.0% | +8.4% | +2.45 / +2.63 | +8.3% | +8.0% | +4.40 | +3.2% |
| CORE5 / Total / first_within_book / betrivers / edge>=0.02 / next | 614 | 673 | +91.2% | +5.3% | +1.45 / +1.52 | +5.1% | +4.7% | +3.55 | +1.6% |
| CORE5 / Total / first_within_book / betrivers / edge>=0.02 / delay30 | 71 | 673 | +10.5% | +11.2% | +1.00 / +1.00 | +9.8% | +8.7% | +1.23 | -2.6% |
| CORE5 / Total / first_within_book / betrivers / edge>=0.03 / contemporaneous | 219 | 219 | +100.0% | +4.6% | +0.76 / +0.84 | +4.2% | +3.5% | +5.40 | +5.1% |
| CORE5 / Total / first_within_book / betrivers / edge>=0.03 / next | 201 | 219 | +91.8% | +2.0% | +0.31 / +0.35 | +1.5% | +1.1% | +4.19 | +2.9% |
| CORE5 / Total / first_within_book / betrivers / edge>=0.03 / delay30 | 26 | 219 | +11.9% | +14.6% | +0.79 / +0.81 | +10.9% | +8.2% | +2.08 | -0.9% |
| CORE5 / Total / first_within_book / espnbet / edge>=0.02 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| CORE5 / Total / first_within_book / espnbet / edge>=0.02 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| CORE5 / Total / first_within_book / espnbet / edge>=0.02 / delay30 | 0 | 0 | — | — | — / — | — | — | — | — |
| CORE5 / Total / first_within_book / espnbet / edge>=0.03 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| CORE5 / Total / first_within_book / espnbet / edge>=0.03 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| CORE5 / Total / first_within_book / espnbet / edge>=0.03 / delay30 | 0 | 0 | — | — | — / — | — | — | — | — |
| CORE5 / Total / first_within_book / bovada / edge>=0.02 / contemporaneous | 443 | 443 | +100.0% | +9.0% | +2.10 / +2.05 | +8.8% | +8.3% | +4.63 | +4.3% |
| CORE5 / Total / first_within_book / bovada / edge>=0.02 / next | 321 | 443 | +72.5% | +1.3% | +0.25 / +0.25 | +0.9% | +0.5% | +2.20 | -0.3% |
| CORE5 / Total / first_within_book / bovada / edge>=0.02 / delay30 | 15 | 443 | +3.4% | +52.6% | +2.58 / +2.76 | +49.6% | +49.6% | +0.65 | -3.3% |
| CORE5 / Total / first_within_book / bovada / edge>=0.03 / contemporaneous | 215 | 215 | +100.0% | -1.5% | -0.23 / -0.23 | -2.1% | -3.2% | +5.51 | +6.0% |
| CORE5 / Total / first_within_book / bovada / edge>=0.03 / next | 144 | 215 | +67.0% | -9.0% | -1.15 / -1.30 | -10.0% | -11.3% | +2.26 | -0.2% |
| CORE5 / Total / first_within_book / bovada / edge>=0.03 / delay30 | 3 | 215 | +1.4% | +24.6% | +0.40 / +0.40 | -6.5% | -6.5% | +1.26 | -2.1% |
| CORE5 / Spread / first_within_book / draftkings / edge>=0.02 / contemporaneous | 334 | 334 | +100.0% | +6.8% | +1.32 / +1.32 | +6.5% | +6.1% | +2.66 | +0.6% |
| CORE5 / Spread / first_within_book / draftkings / edge>=0.02 / next | 314 | 334 | +94.0% | +6.4% | +1.20 / +1.22 | +6.1% | +5.6% | +1.88 | -0.9% |
| CORE5 / Spread / first_within_book / draftkings / edge>=0.02 / delay30 | 108 | 334 | +32.3% | -1.6% | -0.17 / -0.17 | -2.5% | -4.2% | +0.41 | -3.7% |
| CORE5 / Spread / first_within_book / draftkings / edge>=0.03 / contemporaneous | 147 | 147 | +100.0% | +11.7% | +1.54 / +1.46 | +11.1% | +10.6% | +3.14 | +1.4% |
| CORE5 / Spread / first_within_book / draftkings / edge>=0.03 / next | 138 | 147 | +93.9% | +14.8% | +1.87 / +1.76 | +14.1% | +13.6% | +2.34 | -0.1% |
| CORE5 / Spread / first_within_book / draftkings / edge>=0.03 / delay30 | 41 | 147 | +27.9% | -12.5% | -0.84 / -0.78 | -15.2% | -17.7% | -0.28 | -5.1% |
| CORE5 / Spread / first_within_book / fanduel / edge>=0.02 / contemporaneous | 305 | 305 | +100.0% | +1.2% | +0.21 / +0.21 | +0.5% | -0.1% | +2.27 | -0.3% |
| CORE5 / Spread / first_within_book / fanduel / edge>=0.02 / next | 281 | 305 | +92.1% | +3.8% | +0.68 / +0.67 | +3.5% | +2.5% | +1.52 | -1.7% |
| CORE5 / Spread / first_within_book / fanduel / edge>=0.02 / delay30 | 107 | 305 | +35.1% | +0.5% | +0.06 / +0.05 | -0.4% | -2.2% | +0.40 | -3.8% |
| CORE5 / Spread / first_within_book / fanduel / edge>=0.03 / contemporaneous | 155 | 155 | +100.0% | -3.5% | -0.46 / -0.46 | -4.1% | -4.7% | +2.70 | +0.5% |
| CORE5 / Spread / first_within_book / fanduel / edge>=0.03 / next | 142 | 155 | +91.6% | +3.7% | +0.46 / +0.47 | +3.0% | +2.4% | +1.86 | -1.1% |
| CORE5 / Spread / first_within_book / fanduel / edge>=0.03 / delay30 | 47 | 155 | +30.3% | +0.7% | +0.05 / +0.05 | -1.4% | -1.4% | -0.11 | -4.8% |
| CORE5 / Spread / first_within_book / betmgm / edge>=0.02 / contemporaneous | 182 | 182 | +100.0% | -2.8% | -0.39 / -0.43 | -3.8% | -3.9% | +2.95 | +1.4% |
| CORE5 / Spread / first_within_book / betmgm / edge>=0.02 / next | 153 | 182 | +84.1% | +5.1% | +0.65 / +0.73 | +3.9% | +3.9% | +1.98 | -0.5% |
| CORE5 / Spread / first_within_book / betmgm / edge>=0.02 / delay30 | 42 | 182 | +23.1% | -11.2% | -0.71 / -0.74 | -16.2% | -15.8% | +0.87 | -2.4% |
| CORE5 / Spread / first_within_book / betmgm / edge>=0.03 / contemporaneous | 93 | 93 | +100.0% | +4.8% | +0.48 / +0.50 | +3.0% | +2.9% | +3.85 | +3.1% |
| CORE5 / Spread / first_within_book / betmgm / edge>=0.03 / next | 78 | 93 | +83.9% | +15.8% | +1.46 / +1.56 | +13.8% | +13.8% | +2.30 | +0.1% |
| CORE5 / Spread / first_within_book / betmgm / edge>=0.03 / delay30 | 12 | 93 | +12.9% | -36.9% | -1.37 / -1.37 | -48.5% | -48.5% | +0.85 | -2.4% |
| CORE5 / Spread / first_within_book / williamhill_us / edge>=0.02 / contemporaneous | 212 | 212 | +100.0% | +3.0% | +0.46 / +0.49 | +2.5% | +2.1% | +2.83 | +1.0% |
| CORE5 / Spread / first_within_book / williamhill_us / edge>=0.02 / next | 180 | 212 | +84.9% | +1.4% | +0.20 / +0.22 | +0.9% | +0.4% | +1.60 | -1.4% |
| CORE5 / Spread / first_within_book / williamhill_us / edge>=0.02 / delay30 | 58 | 212 | +27.4% | -18.8% | -1.51 / -1.60 | -20.9% | -20.9% | +0.71 | -3.1% |
| CORE5 / Spread / first_within_book / williamhill_us / edge>=0.03 / contemporaneous | 95 | 95 | +100.0% | +1.4% | +0.14 / +0.14 | +0.3% | +0.3% | +3.76 | +2.7% |
| CORE5 / Spread / first_within_book / williamhill_us / edge>=0.03 / next | 79 | 95 | +83.2% | -0.8% | -0.07 / -0.07 | -2.1% | -2.1% | +2.18 | -0.3% |
| CORE5 / Spread / first_within_book / williamhill_us / edge>=0.03 / delay30 | 23 | 95 | +24.2% | -16.7% | -0.82 / -0.77 | -22.0% | -22.0% | +0.71 | -3.1% |
| CORE5 / Spread / first_within_book / caesars / edge>=0.02 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| CORE5 / Spread / first_within_book / caesars / edge>=0.02 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| CORE5 / Spread / first_within_book / caesars / edge>=0.02 / delay30 | 0 | 0 | — | — | — / — | — | — | — | — |
| CORE5 / Spread / first_within_book / caesars / edge>=0.03 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| CORE5 / Spread / first_within_book / caesars / edge>=0.03 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| CORE5 / Spread / first_within_book / caesars / edge>=0.03 / delay30 | 0 | 0 | — | — | — / — | — | — | — | — |
| CORE5 / Spread / first_within_book / fanatics / edge>=0.02 / contemporaneous | 95 | 95 | +100.0% | +8.7% | +0.89 / +0.91 | +7.7% | +6.9% | +3.33 | +1.9% |
| CORE5 / Spread / first_within_book / fanatics / edge>=0.02 / next | 85 | 95 | +89.5% | +11.4% | +1.11 / +1.14 | +10.3% | +9.4% | +1.65 | -1.4% |
| CORE5 / Spread / first_within_book / fanatics / edge>=0.02 / delay30 | 7 | 95 | +7.4% | -29.9% | -0.85 / -0.85 | -51.5% | -51.5% | +1.25 | -2.0% |
| CORE5 / Spread / first_within_book / fanatics / edge>=0.03 / contemporaneous | 42 | 42 | +100.0% | +4.3% | +0.29 / +0.30 | +2.1% | +2.1% | +3.17 | +1.5% |
| CORE5 / Spread / first_within_book / fanatics / edge>=0.03 / next | 35 | 42 | +83.3% | +14.9% | +0.93 / +0.91 | +12.6% | +12.6% | +1.52 | -1.7% |
| CORE5 / Spread / first_within_book / fanatics / edge>=0.03 / delay30 | 1 | 42 | +2.4% | +0.0% | — / — | — | — | -1.48 | -7.4% |
| CORE5 / Spread / first_within_book / betrivers / edge>=0.02 / contemporaneous | 221 | 221 | +100.0% | +3.8% | +0.59 / +0.59 | +3.1% | +2.6% | +3.44 | +1.5% |
| CORE5 / Spread / first_within_book / betrivers / edge>=0.02 / next | 194 | 221 | +87.8% | +4.9% | +0.71 / +0.71 | +4.2% | +4.0% | +2.06 | -1.1% |
| CORE5 / Spread / first_within_book / betrivers / edge>=0.02 / delay30 | 69 | 221 | +31.2% | +0.6% | +0.05 / +0.05 | -0.8% | -2.1% | -0.08 | -5.0% |
| CORE5 / Spread / first_within_book / betrivers / edge>=0.03 / contemporaneous | 110 | 110 | +100.0% | +3.2% | +0.36 / +0.37 | +2.4% | +1.6% | +4.23 | +2.9% |
| CORE5 / Spread / first_within_book / betrivers / edge>=0.03 / next | 97 | 110 | +88.2% | +1.5% | +0.16 / +0.16 | +0.6% | -0.4% | +2.55 | -0.3% |
| CORE5 / Spread / first_within_book / betrivers / edge>=0.03 / delay30 | 34 | 110 | +30.9% | +11.4% | +0.70 / +0.68 | +8.9% | +6.4% | +0.79 | -3.4% |
| CORE5 / Spread / first_within_book / espnbet / edge>=0.02 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| CORE5 / Spread / first_within_book / espnbet / edge>=0.02 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| CORE5 / Spread / first_within_book / espnbet / edge>=0.02 / delay30 | 0 | 0 | — | — | — / — | — | — | — | — |
| CORE5 / Spread / first_within_book / espnbet / edge>=0.03 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| CORE5 / Spread / first_within_book / espnbet / edge>=0.03 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| CORE5 / Spread / first_within_book / espnbet / edge>=0.03 / delay30 | 0 | 0 | — | — | — / — | — | — | — | — |
| CORE5 / Spread / first_within_book / bovada / edge>=0.02 / contemporaneous | 245 | 245 | +100.0% | +5.0% | +0.82 / +0.84 | +4.5% | +3.7% | +3.94 | +3.2% |
| CORE5 / Spread / first_within_book / bovada / edge>=0.02 / next | 182 | 245 | +74.3% | +2.7% | +0.39 / +0.39 | +2.1% | +1.1% | +1.97 | -0.6% |
| CORE5 / Spread / first_within_book / bovada / edge>=0.02 / delay30 | 34 | 245 | +13.9% | +5.0% | +0.31 / +0.29 | +1.8% | -3.3% | -1.09 | -6.5% |
| CORE5 / Spread / first_within_book / bovada / edge>=0.03 / contemporaneous | 112 | 112 | +100.0% | +0.8% | +0.09 / +0.09 | -0.2% | -1.6% | +4.80 | +4.7% |
| CORE5 / Spread / first_within_book / bovada / edge>=0.03 / next | 80 | 112 | +71.4% | +4.5% | +0.42 / +0.40 | +3.2% | +0.9% | +2.54 | +0.5% |
| CORE5 / Spread / first_within_book / bovada / edge>=0.03 / delay30 | 9 | 112 | +8.0% | +30.9% | +0.94 / +0.94 | +21.0% | +21.0% | -0.37 | -5.1% |

### Seasons

| Test | Bets | Signals | Fill rate | ROI | t game / date | ROI excl. top | LODO min | CLV (pp) | EV at close |
|---|---|---|---|---|---|---|---|---|---|
| CORE5 / Total / season=2020 / edge>=0.02 / contemporaneous | 14 | 14 | +100.0% | +50.4% | +2.31 / +2.09 | +47.0% | +43.5% | +3.81 | +2.8% |
| CORE5 / Total / season=2020 / edge>=0.02 / next | 10 | 14 | +71.4% | +24.3% | +0.85 / +0.77 | +16.7% | +7.5% | +1.40 | -1.9% |
| CORE5 / Total / season=2020 / edge>=0.02 / delay30 | 9 | 14 | +64.3% | +16.9% | +0.55 / +0.53 | +7.5% | +7.5% | +0.72 | -3.2% |
| CORE5 / Total / season=2020 / edge>=0.03 / contemporaneous | 4 | 4 | +100.0% | +43.2% | +0.90 / +1.21 | +27.3% | +27.3% | -3.00 | -10.1% |
| CORE5 / Total / season=2020 / edge>=0.03 / next | 3 | 4 | +75.0% | -3.0% | -0.05 / -0.05 | -50.0% | -50.0% | -3.98 | -12.1% |
| CORE5 / Total / season=2020 / edge>=0.03 / delay30 | 3 | 4 | +75.0% | -3.0% | -0.05 / -0.05 | -50.0% | -50.0% | -3.98 | -12.1% |
| CORE5 / Total / season=2021 / edge>=0.02 / contemporaneous | 21 | 21 | +100.0% | +45.1% | +2.49 / +2.84 | +42.6% | +40.3% | +5.35 | +5.7% |
| CORE5 / Total / season=2021 / edge>=0.02 / next | 19 | 21 | +90.5% | +30.3% | +1.45 / +1.62 | +26.9% | +23.2% | -1.49 | -7.4% |
| CORE5 / Total / season=2021 / edge>=0.02 / delay30 | 18 | 21 | +85.7% | +38.0% | +1.83 / +2.24 | +34.7% | +31.4% | -0.14 | -4.8% |
| CORE5 / Total / season=2021 / edge>=0.03 / contemporaneous | 10 | 10 | +100.0% | +52.3% | +2.06 / +2.41 | +48.0% | +42.7% | +4.86 | +4.7% |
| CORE5 / Total / season=2021 / edge>=0.03 / next | 10 | 10 | +100.0% | +52.7% | +2.07 / +2.42 | +48.5% | +43.2% | -2.86 | -10.0% |
| CORE5 / Total / season=2021 / edge>=0.03 / delay30 | 9 | 10 | +90.0% | +48.3% | +1.72 / +2.15 | +43.0% | +43.0% | -0.55 | -5.6% |
| CORE5 / Total / season=2022 / edge>=0.02 / contemporaneous | 16 | 16 | +100.0% | +7.4% | +0.30 / +0.31 | +1.8% | -4.5% | +4.96 | +4.9% |
| CORE5 / Total / season=2022 / edge>=0.02 / next | 16 | 16 | +100.0% | -4.6% | -0.19 / -0.23 | -11.3% | -18.2% | +2.20 | -0.3% |
| CORE5 / Total / season=2022 / edge>=0.02 / delay30 | 16 | 16 | +100.0% | -4.5% | -0.18 / -0.22 | -11.2% | -18.5% | +0.76 | -3.1% |
| CORE5 / Total / season=2022 / edge>=0.03 / contemporaneous | 4 | 4 | +100.0% | -4.5% | -0.08 / -0.06 | -36.4% | -36.4% | +4.15 | +3.4% |
| CORE5 / Total / season=2022 / edge>=0.03 / next | 4 | 4 | +100.0% | -4.5% | -0.08 / -0.06 | -36.4% | -36.4% | +3.41 | +2.0% |
| CORE5 / Total / season=2022 / edge>=0.03 / delay30 | 4 | 4 | +100.0% | -3.5% | -0.06 / -0.05 | -36.4% | -36.4% | +0.75 | -3.1% |
| CORE5 / Total / season=2023 / edge>=0.02 / contemporaneous | 33 | 33 | +100.0% | -10.2% | -0.61 / -0.52 | -13.4% | -16.7% | +4.38 | +3.8% |
| CORE5 / Total / season=2023 / edge>=0.02 / next | 33 | 33 | +100.0% | -13.4% | -0.80 / -0.68 | -16.7% | -20.1% | +2.07 | -0.6% |
| CORE5 / Total / season=2023 / edge>=0.02 / delay30 | 33 | 33 | +100.0% | -13.2% | -0.81 / -0.68 | -16.4% | -19.9% | +2.12 | -0.5% |
| CORE5 / Total / season=2023 / edge>=0.03 / contemporaneous | 9 | 9 | +100.0% | -15.2% | -0.45 / -0.45 | -28.4% | -28.4% | +3.42 | +1.9% |
| CORE5 / Total / season=2023 / edge>=0.03 / next | 9 | 9 | +100.0% | -15.2% | -0.45 / -0.45 | -28.4% | -28.4% | +1.27 | -2.1% |
| CORE5 / Total / season=2023 / edge>=0.03 / delay30 | 9 | 9 | +100.0% | -4.4% | -0.14 / -0.14 | -16.3% | -16.3% | +1.73 | -1.2% |
| CORE5 / Total / season=2024 / edge>=0.02 / contemporaneous | 872 | 872 | +100.0% | +5.0% | +1.61 / +1.65 | +4.8% | +4.4% | +4.05 | +3.0% |
| CORE5 / Total / season=2024 / edge>=0.02 / next | 789 | 872 | +90.5% | +3.7% | +1.12 / +1.20 | +3.5% | +3.1% | +2.92 | +0.8% |
| CORE5 / Total / season=2024 / edge>=0.02 / delay30 | 62 | 872 | +7.1% | +4.3% | +0.36 / +0.34 | +2.6% | +1.3% | +1.56 | -1.6% |
| CORE5 / Total / season=2024 / edge>=0.03 / contemporaneous | 325 | 325 | +100.0% | +7.7% | +1.52 / +1.54 | +7.3% | +6.6% | +4.65 | +4.2% |
| CORE5 / Total / season=2024 / edge>=0.03 / next | 280 | 325 | +86.2% | +5.7% | +1.04 / +1.13 | +5.2% | +5.1% | +3.20 | +1.4% |
| CORE5 / Total / season=2024 / edge>=0.03 / delay30 | 23 | 325 | +7.1% | +3.8% | +0.19 / +0.20 | -1.0% | -4.7% | +3.15 | +1.4% |
| CORE5 / Total / season=2025 / edge>=0.02 / contemporaneous | 785 | 785 | +100.0% | +8.2% | +2.56 / +2.54 | +8.1% | +7.5% | +3.93 | +2.6% |
| CORE5 / Total / season=2025 / edge>=0.02 / next | 702 | 785 | +89.4% | +8.0% | +2.31 / +2.20 | +7.8% | +7.1% | +3.05 | +1.0% |
| CORE5 / Total / season=2025 / edge>=0.02 / delay30 | 67 | 785 | +8.5% | -5.8% | -0.49 / -0.48 | -7.5% | -8.8% | +2.06 | -0.6% |
| CORE5 / Total / season=2025 / edge>=0.03 / contemporaneous | 261 | 261 | +100.0% | +7.5% | +1.32 / +1.32 | +7.0% | +6.3% | +3.95 | +2.7% |
| CORE5 / Total / season=2025 / edge>=0.03 / next | 222 | 261 | +85.1% | +4.2% | +0.68 / +0.72 | +3.6% | +3.1% | +2.89 | +0.6% |
| CORE5 / Total / season=2025 / edge>=0.03 / delay30 | 19 | 261 | +7.3% | +1.0% | +0.04 / +0.04 | -5.1% | -9.4% | +0.29 | -4.0% |
| CORE5 / Total / season=2026 / edge>=0.02 / contemporaneous | 297 | 297 | +100.0% | +5.4% | +1.03 / +1.14 | +5.0% | +4.4% | +4.69 | +3.9% |
| CORE5 / Total / season=2026 / edge>=0.02 / next | 280 | 297 | +94.3% | +3.5% | +0.64 / +0.70 | +3.1% | +2.3% | +3.89 | +2.4% |
| CORE5 / Total / season=2026 / edge>=0.02 / delay30 | 70 | 297 | +23.6% | +29.0% | +2.66 / +2.55 | +27.8% | +26.1% | +1.68 | -1.4% |
| CORE5 / Total / season=2026 / edge>=0.03 / contemporaneous | 89 | 89 | +100.0% | +0.3% | +0.03 / +0.03 | -0.8% | -1.8% | +6.40 | +7.3% |
| CORE5 / Total / season=2026 / edge>=0.03 / next | 81 | 89 | +91.0% | +0.2% | +0.02 / +0.02 | -1.0% | -2.2% | +5.65 | +5.8% |
| CORE5 / Total / season=2026 / edge>=0.03 / delay30 | 29 | 89 | +32.6% | +26.5% | +1.52 / +1.54 | +23.5% | +18.7% | +2.90 | +0.8% |
| CORE5 / Spread / season=2020 / edge>=0.02 / contemporaneous | 34 | 34 | +100.0% | +6.1% | +0.33 / +0.46 | +0.7% | -1.2% | +2.78 | +1.7% |
| CORE5 / Spread / season=2020 / edge>=0.02 / next | 27 | 34 | +79.4% | -2.6% | -0.12 / -0.20 | -10.2% | -8.3% | +0.99 | -1.7% |
| CORE5 / Spread / season=2020 / edge>=0.02 / delay30 | 20 | 34 | +58.8% | -4.7% | -0.19 / -0.27 | -15.2% | -14.4% | +0.46 | -2.7% |
| CORE5 / Spread / season=2020 / edge>=0.03 / contemporaneous | 18 | 18 | +100.0% | -9.6% | -0.38 / -0.57 | -20.1% | -15.7% | +2.49 | +1.4% |
| CORE5 / Spread / season=2020 / edge>=0.03 / next | 15 | 18 | +83.3% | -30.8% | -1.16 / -1.69 | -45.1% | -39.5% | +0.90 | -1.8% |
| CORE5 / Spread / season=2020 / edge>=0.03 / delay30 | 11 | 18 | +61.1% | -31.6% | -1.11 / -1.38 | -43.9% | -43.6% | -0.50 | -4.7% |
| CORE5 / Spread / season=2021 / edge>=0.02 / contemporaneous | 25 | 25 | +100.0% | -15.2% | -0.78 / -1.13 | -20.2% | -20.0% | +2.45 | +0.1% |
| CORE5 / Spread / season=2021 / edge>=0.02 / next | 19 | 25 | +76.0% | -19.9% | -0.90 / -0.95 | -26.0% | -32.8% | -0.81 | -6.2% |
| CORE5 / Spread / season=2021 / edge>=0.02 / delay30 | 17 | 25 | +68.0% | -21.4% | -0.91 / -1.00 | -28.6% | -28.6% | -1.23 | -6.9% |
| CORE5 / Spread / season=2021 / edge>=0.03 / contemporaneous | 12 | 12 | +100.0% | -51.1% | -2.00 / -2.22 | -65.3% | -65.3% | +3.44 | +2.0% |
| CORE5 / Spread / season=2021 / edge>=0.03 / next | 10 | 12 | +83.3% | -42.7% | -1.47 / -1.74 | -57.6% | -57.6% | -0.04 | -4.7% |
| CORE5 / Spread / season=2021 / edge>=0.03 / delay30 | 9 | 12 | +75.0% | -36.0% | -1.12 / -1.35 | -52.3% | -52.3% | -0.36 | -5.3% |
| CORE5 / Spread / season=2022 / edge>=0.02 / contemporaneous | 44 | 44 | +100.0% | -7.0% | -0.48 / -0.48 | -9.6% | -14.1% | +1.77 | -1.1% |
| CORE5 / Spread / season=2022 / edge>=0.02 / next | 39 | 44 | +88.6% | -15.5% | -1.02 / -1.05 | -18.7% | -24.4% | -1.15 | -6.8% |
| CORE5 / Spread / season=2022 / edge>=0.02 / delay30 | 36 | 44 | +81.8% | -26.0% | -1.65 / -1.62 | -29.4% | -36.6% | -1.45 | -7.3% |
| CORE5 / Spread / season=2022 / edge>=0.03 / contemporaneous | 11 | 11 | +100.0% | -37.4% | -1.37 / -1.37 | -51.6% | -51.6% | -0.99 | -6.5% |
| CORE5 / Spread / season=2022 / edge>=0.03 / next | 10 | 11 | +90.9% | -42.4% | -1.44 / -1.44 | -58.8% | -58.8% | -6.06 | -16.1% |
| CORE5 / Spread / season=2022 / edge>=0.03 / delay30 | 10 | 11 | +90.9% | -44.4% | -1.57 / -1.57 | -59.0% | -59.0% | -4.23 | -12.6% |
| CORE5 / Spread / season=2023 / edge>=0.02 / contemporaneous | 50 | 50 | +100.0% | +4.9% | +0.36 / +0.31 | +2.9% | -2.6% | +3.24 | +1.6% |
| CORE5 / Spread / season=2023 / edge>=0.02 / next | 43 | 50 | +86.0% | -2.2% | -0.15 / -0.13 | -4.6% | -9.4% | +1.49 | -1.8% |
| CORE5 / Spread / season=2023 / edge>=0.02 / delay30 | 38 | 50 | +76.0% | -4.8% | -0.30 / -0.27 | -7.5% | -16.0% | +0.82 | -3.1% |
| CORE5 / Spread / season=2023 / edge>=0.03 / contemporaneous | 23 | 23 | +100.0% | -13.4% | -0.68 / -0.57 | -18.1% | -23.3% | +3.45 | +2.0% |
| CORE5 / Spread / season=2023 / edge>=0.03 / next | 21 | 23 | +91.3% | -27.4% | -1.33 / -1.16 | -33.6% | -39.7% | +0.29 | -4.1% |
| CORE5 / Spread / season=2023 / edge>=0.03 / delay30 | 21 | 23 | +91.3% | -27.4% | -1.32 / -1.15 | -33.5% | -39.6% | -0.08 | -4.7% |
| CORE5 / Spread / season=2024 / edge>=0.02 / contemporaneous | 219 | 219 | +100.0% | +1.7% | +0.27 / +0.30 | +1.0% | +0.4% | +3.36 | +1.9% |
| CORE5 / Spread / season=2024 / edge>=0.02 / next | 193 | 219 | +88.1% | +2.5% | +0.37 / +0.42 | +1.8% | +1.6% | +2.23 | -0.3% |
| CORE5 / Spread / season=2024 / edge>=0.02 / delay30 | 43 | 219 | +19.6% | -6.9% | -0.47 / -0.53 | -9.4% | -11.8% | +1.36 | -1.9% |
| CORE5 / Spread / season=2024 / edge>=0.03 / contemporaneous | 104 | 104 | +100.0% | +4.2% | +0.46 / +0.49 | +3.3% | +1.7% | +4.08 | +3.2% |
| CORE5 / Spread / season=2024 / edge>=0.03 / next | 92 | 104 | +88.5% | +12.6% | +1.29 / +1.39 | +11.7% | +10.1% | +2.76 | +0.7% |
| CORE5 / Spread / season=2024 / edge>=0.03 / delay30 | 21 | 104 | +20.2% | -27.6% | -1.33 / -1.27 | -33.6% | -40.0% | +0.07 | -4.4% |
| CORE5 / Spread / season=2025 / edge>=0.02 / contemporaneous | 230 | 230 | +100.0% | +10.9% | +1.73 / +1.68 | +10.1% | +9.4% | +3.54 | +2.2% |
| CORE5 / Spread / season=2025 / edge>=0.02 / next | 215 | 230 | +93.5% | +9.5% | +1.48 / +1.47 | +9.1% | +8.0% | +2.22 | -0.4% |
| CORE5 / Spread / season=2025 / edge>=0.02 / delay30 | 41 | 230 | +17.8% | +4.4% | +0.29 / +0.32 | +2.0% | -0.0% | +2.36 | +0.0% |
| CORE5 / Spread / season=2025 / edge>=0.03 / contemporaneous | 130 | 130 | +100.0% | +15.2% | +1.87 / +1.76 | +14.5% | +12.8% | +4.64 | +4.2% |
| CORE5 / Spread / season=2025 / edge>=0.03 / next | 117 | 130 | +90.0% | +16.7% | +1.95 / +1.84 | +15.9% | +14.0% | +3.03 | +1.1% |
| CORE5 / Spread / season=2025 / edge>=0.03 / delay30 | 20 | 130 | +15.4% | +19.0% | +0.93 / +0.94 | +14.8% | +11.4% | +2.94 | +0.8% |
| CORE5 / Spread / season=2026 / edge>=0.02 / contemporaneous | 84 | 84 | +100.0% | +5.4% | +0.52 / +0.60 | +4.2% | +3.1% | +3.55 | +2.3% |
| CORE5 / Spread / season=2026 / edge>=0.02 / next | 74 | 84 | +88.1% | +5.5% | +0.49 / +0.55 | +4.2% | +3.0% | +2.37 | -0.1% |
| CORE5 / Spread / season=2026 / edge>=0.02 / delay30 | 37 | 84 | +44.0% | +13.6% | +0.87 / +0.91 | +11.2% | +9.3% | +1.44 | -1.8% |
| CORE5 / Spread / season=2026 / edge>=0.03 / contemporaneous | 36 | 36 | +100.0% | +5.7% | +0.36 / +0.36 | +3.0% | -2.1% | +3.15 | +1.5% |
| CORE5 / Spread / season=2026 / edge>=0.03 / next | 32 | 36 | +88.9% | +7.1% | +0.42 / +0.43 | +4.1% | +1.4% | +1.87 | -1.1% |
| CORE5 / Spread / season=2026 / edge>=0.03 / delay30 | 13 | 36 | +36.1% | +17.5% | +0.65 / +0.68 | +11.0% | +11.1% | -0.12 | -4.9% |

### Sensitivity

| Test | Bets | Signals | Fill rate | ROI | t game / date | ROI excl. top | LODO min | CLV (pp) | EV at close |
|---|---|---|---|---|---|---|---|---|---|
| CORE5 / Total / after_first_snapshot / edge>=0.02 / contemporaneous | 1916 | 1916 | +100.0% | +6.5% | +3.14 / +3.22 | +6.4% | +6.2% | +4.12 | +3.0% |
| CORE5 / Total / after_first_snapshot / edge>=0.02 / next | 1724 | 1916 | +90.0% | +5.1% | +2.34 / +2.39 | +5.1% | +4.8% | +3.21 | +1.3% |
| CORE5 / Total / after_first_snapshot / edge>=0.02 / delay30 | 209 | 1916 | +10.9% | +3.4% | +0.52 / +0.50 | +2.9% | +2.2% | +1.70 | -1.3% |
| CORE5 / Total / after_first_snapshot / edge>=0.03 / contemporaneous | 629 | 629 | +100.0% | +6.1% | +1.66 / +1.69 | +5.9% | +5.5% | +4.62 | +4.0% |
| CORE5 / Total / after_first_snapshot / edge>=0.03 / next | 536 | 629 | +85.2% | +4.1% | +1.02 / +1.11 | +3.8% | +3.6% | +3.57 | +2.0% |
| CORE5 / Total / after_first_snapshot / edge>=0.03 / delay30 | 68 | 629 | +10.8% | +9.2% | +0.80 / +0.87 | +7.8% | +6.7% | +1.68 | -1.4% |
| CORE5 / Spread / after_first_snapshot / edge>=0.02 / contemporaneous | 635 | 635 | +100.0% | +5.3% | +1.39 / +1.43 | +5.0% | +4.7% | +3.41 | +2.0% |
| CORE5 / Spread / after_first_snapshot / edge>=0.02 / next | 562 | 635 | +88.5% | +4.1% | +1.01 / +1.07 | +3.7% | +3.6% | +1.99 | -0.8% |
| CORE5 / Spread / after_first_snapshot / edge>=0.02 / delay30 | 214 | 635 | +33.7% | -2.1% | -0.31 / -0.33 | -3.0% | -3.8% | +0.96 | -2.6% |
| CORE5 / Spread / after_first_snapshot / edge>=0.03 / contemporaneous | 303 | 303 | +100.0% | +4.5% | +0.82 / +0.82 | +3.9% | +3.6% | +4.13 | +3.3% |
| CORE5 / Spread / after_first_snapshot / edge>=0.03 / next | 269 | 303 | +88.8% | +5.1% | +0.89 / +0.90 | +4.5% | +4.1% | +2.43 | +0.0% |
| CORE5 / Spread / after_first_snapshot / edge>=0.03 / delay30 | 94 | 303 | +31.0% | -11.0% | -1.13 / -1.11 | -12.2% | -13.2% | +0.45 | -3.7% |
| CORE5 / Total+Spread / after_first_snapshot / edge>=0.02 / contemporaneous | 2551 | 2551 | +100.0% | +6.2% | +3.37 / +3.43 | +6.1% | +6.0% | +3.95 | +2.8% |
| CORE5 / Total+Spread / after_first_snapshot / edge>=0.02 / next | 2286 | 2551 | +89.6% | +4.9% | +2.50 / +2.54 | +4.8% | +4.6% | +2.92 | +0.8% |
| CORE5 / Total+Spread / after_first_snapshot / edge>=0.02 / delay30 | 423 | 2551 | +16.6% | +0.6% | +0.13 / +0.13 | +0.2% | -0.5% | +1.32 | -2.0% |
| CORE5 / Total+Spread / after_first_snapshot / edge>=0.03 / contemporaneous | 932 | 932 | +100.0% | +5.6% | +1.83 / +1.83 | +5.4% | +5.1% | +4.46 | +3.8% |
| CORE5 / Total+Spread / after_first_snapshot / edge>=0.03 / next | 805 | 932 | +86.4% | +4.4% | +1.34 / +1.38 | +4.2% | +4.0% | +3.19 | +1.3% |
| CORE5 / Total+Spread / after_first_snapshot / edge>=0.03 / delay30 | 162 | 932 | +17.4% | -2.5% | -0.33 / -0.33 | -3.2% | -4.2% | +0.96 | -2.7% |

### Five-minute freshness

| Test | Bets | Signals | Fill rate | ROI | t game / date | ROI excl. top | LODO min | CLV (pp) | EV at close |
|---|---|---|---|---|---|---|---|---|---|
| CORE5 / Total / fresh5 / edge>=0.02 / contemporaneous | 1996 | 1996 | +100.0% | +6.5% | +3.23 / +3.28 | +6.5% | +6.3% | +4.11 | +3.0% |
| CORE5 / Total / fresh5 / edge>=0.02 / next | 1819 | 1996 | +91.1% | +5.3% | +2.47 / +2.50 | +5.2% | +5.0% | +3.09 | +1.1% |
| CORE5 / Total / fresh5 / edge>=0.02 / delay30 | 257 | 1996 | +12.9% | +9.0% | +1.54 / +1.45 | +8.6% | +8.0% | +1.67 | -1.4% |
| CORE5 / Total / fresh5 / edge>=0.03 / contemporaneous | 682 | 682 | +100.0% | +6.7% | +1.90 / +1.95 | +6.5% | +6.2% | +4.58 | +4.0% |
| CORE5 / Total / fresh5 / edge>=0.03 / next | 594 | 682 | +87.1% | +4.6% | +1.20 / +1.31 | +4.3% | +4.1% | +3.41 | +1.7% |
| CORE5 / Total / fresh5 / edge>=0.03 / delay30 | 89 | 682 | +13.0% | +13.3% | +1.34 / +1.34 | +12.2% | +10.5% | +1.93 | -0.9% |
| CORE5 / Spread / fresh5 / edge>=0.02 / contemporaneous | 635 | 635 | +100.0% | +3.6% | +0.94 / +0.96 | +3.3% | +3.0% | +3.29 | +1.7% |
| CORE5 / Spread / fresh5 / edge>=0.02 / next | 570 | 635 | +89.8% | +2.7% | +0.67 / +0.70 | +2.4% | +2.0% | +1.88 | -1.0% |
| CORE5 / Spread / fresh5 / edge>=0.02 / delay30 | 213 | 635 | +33.5% | -6.5% | -1.00 / -1.05 | -7.0% | -8.4% | +0.83 | -2.9% |
| CORE5 / Spread / fresh5 / edge>=0.03 / contemporaneous | 309 | 309 | +100.0% | +2.1% | +0.38 / +0.37 | +1.7% | +0.9% | +3.98 | +3.0% |
| CORE5 / Spread / fresh5 / edge>=0.03 / next | 276 | 309 | +89.3% | +4.2% | +0.74 / +0.71 | +3.8% | +2.9% | +2.22 | -0.4% |
| CORE5 / Spread / fresh5 / edge>=0.03 / delay30 | 98 | 309 | +31.7% | -17.5% | -1.84 / -1.79 | -18.8% | -19.8% | +0.17 | -4.2% |
| CORE5 / Total+Spread / fresh5 / edge>=0.02 / contemporaneous | 2631 | 2631 | +100.0% | +5.8% | +3.23 / +3.24 | +5.8% | +5.5% | +3.91 | +2.7% |
| CORE5 / Total+Spread / fresh5 / edge>=0.02 / next | 2389 | 2631 | +90.8% | +4.7% | +2.45 / +2.47 | +4.6% | +4.4% | +2.80 | +0.6% |
| CORE5 / Total+Spread / fresh5 / edge>=0.02 / delay30 | 470 | 2631 | +17.9% | +2.0% | +0.45 / +0.43 | +1.7% | +1.0% | +1.27 | -2.1% |
| CORE5 / Total+Spread / fresh5 / edge>=0.03 / contemporaneous | 991 | 991 | +100.0% | +5.2% | +1.79 / +1.76 | +5.1% | +4.8% | +4.39 | +3.7% |
| CORE5 / Total+Spread / fresh5 / edge>=0.03 / next | 870 | 991 | +87.8% | +4.4% | +1.41 / +1.42 | +4.3% | +3.9% | +3.03 | +1.0% |
| CORE5 / Total+Spread / fresh5 / edge>=0.03 / delay30 | 187 | 991 | +18.9% | -2.9% | -0.42 / -0.40 | -3.5% | -4.4% | +0.95 | -2.8% |

### Sharp anchors

| Test | Bets | Signals | Fill rate | ROI | t game / date | ROI excl. top | LODO min | CLV (pp) | EV at close |
|---|---|---|---|---|---|---|---|---|---|
| CORE5 / Total / anchor=betonlineag / edge>=0.03 / contemporaneous | 343 | 343 | +100.0% | +11.1% | +2.23 / +2.42 | +10.8% | +10.4% | +5.07 | +4.9% |
| CORE5 / Total / anchor=betonlineag / edge>=0.03 / next | 343 | 343 | +100.0% | +8.2% | +1.63 / +1.77 | +7.9% | +7.4% | +3.33 | +1.6% |
| CORE5 / Total / anchor=betonlineag / edge>=0.03 / delay30 | 86 | 343 | +25.1% | +9.2% | +0.91 / +0.89 | +8.0% | +6.1% | +1.83 | -1.1% |
| CORE5 / Total / anchor=circasports / edge>=0.03 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| CORE5 / Total / anchor=circasports / edge>=0.03 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| CORE5 / Total / anchor=circasports / edge>=0.03 / delay30 | 0 | 0 | — | — | — / — | — | — | — | — |
| CORE5 / Total / anchor=lowvig / edge>=0.03 / contemporaneous | 6 | 6 | +100.0% | -68.2% | -2.14 / -2.14 | -100.0% | -100.0% | +1.33 | -2.0% |
| CORE5 / Total / anchor=lowvig / edge>=0.03 / next | 5 | 6 | +83.3% | -61.8% | -1.62 / -1.62 | -100.0% | -100.0% | -2.62 | -9.5% |
| CORE5 / Total / anchor=lowvig / edge>=0.03 / delay30 | 0 | 6 | +0.0% | — | — / — | — | — | — | — |
| CORE5 / Total / anchor=pinnacle / edge>=0.03 / contemporaneous | 353 | 353 | +100.0% | +4.6% | +0.95 / +0.96 | +4.2% | +3.8% | +4.01 | +2.8% |
| CORE5 / Total / anchor=pinnacle / edge>=0.03 / next | 261 | 353 | +73.9% | +1.7% | +0.29 / +0.31 | +1.1% | +0.7% | +3.34 | +1.5% |
| CORE5 / Total / anchor=pinnacle / edge>=0.03 / delay30 | 10 | 353 | +2.8% | +45.4% | +1.75 / +1.75 | +38.9% | +38.9% | +0.17 | -4.4% |
| CORE5 / Spread / anchor=betonlineag / edge>=0.03 / contemporaneous | 169 | 169 | +100.0% | +7.6% | +1.05 / +1.02 | +7.1% | +6.6% | +4.13 | +3.2% |
| CORE5 / Spread / anchor=betonlineag / edge>=0.03 / next | 163 | 169 | +96.4% | +7.1% | +0.96 / +0.93 | +6.5% | +6.0% | +2.22 | -0.4% |
| CORE5 / Spread / anchor=betonlineag / edge>=0.03 / delay30 | 67 | 169 | +39.6% | -20.6% | -1.78 / -1.78 | -22.3% | -23.9% | +0.26 | -4.1% |
| CORE5 / Spread / anchor=circasports / edge>=0.03 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| CORE5 / Spread / anchor=circasports / edge>=0.03 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| CORE5 / Spread / anchor=circasports / edge>=0.03 / delay30 | 0 | 0 | — | — | — / — | — | — | — | — |
| CORE5 / Spread / anchor=lowvig / edge>=0.03 / contemporaneous | 2 | 2 | +100.0% | -9.0% | — / — | -100.0% | -100.0% | +3.41 | +1.6% |
| CORE5 / Spread / anchor=lowvig / edge>=0.03 / next | 2 | 2 | +100.0% | -2.4% | — / — | -100.0% | -100.0% | -1.47 | -7.4% |
| CORE5 / Spread / anchor=lowvig / edge>=0.03 / delay30 | 2 | 2 | +100.0% | -7.6% | — / — | -100.0% | -100.0% | -2.03 | -8.4% |
| CORE5 / Spread / anchor=pinnacle / edge>=0.03 / contemporaneous | 163 | 163 | +100.0% | -0.9% | -0.12 / -0.13 | -2.0% | -2.1% | +3.57 | +2.4% |
| CORE5 / Spread / anchor=pinnacle / edge>=0.03 / next | 132 | 163 | +81.0% | +2.2% | +0.27 / +0.30 | +1.0% | +0.8% | +2.01 | -0.7% |
| CORE5 / Spread / anchor=pinnacle / edge>=0.03 / delay30 | 36 | 163 | +22.1% | -7.5% | -0.47 / -0.49 | -10.6% | -10.6% | -0.06 | -4.5% |

### Delayed fills excluding close

| Test | Bets | Signals | Fill rate | ROI | t game / date | ROI excl. top | LODO min | CLV (pp) | EV at close |
|---|---|---|---|---|---|---|---|---|---|
| CORE5 / Total / exclude_closing_fill / edge>=0.03 / next | 609 | — | — | +4.8% | +1.28 / +1.38 | +4.6% | +4.4% | +3.28 | +1.5% |
| CORE5 / Total / exclude_closing_fill / edge>=0.03 / delay30 | 96 | — | — | +13.0% | +1.36 / +1.35 | +12.0% | +10.4% | +1.68 | -1.4% |
| CORE5 / Spread / exclude_closing_fill / edge>=0.03 / next | 297 | — | — | +4.9% | +0.89 / +0.88 | +4.3% | +3.7% | +2.10 | -0.6% |
| CORE5 / Spread / exclude_closing_fill / edge>=0.03 / delay30 | 105 | — | — | -15.8% | -1.72 / -1.72 | -16.9% | -17.9% | +0.11 | -4.3% |

### Sports

| Test | Bets | Signals | Fill rate | ROI | t game / date | ROI excl. top | LODO min | CLV (pp) | EV at close |
|---|---|---|---|---|---|---|---|---|---|
| NBA / Total / edge>=0.02 / contemporaneous | 469 | 469 | +100.0% | +5.2% | +1.18 / +1.26 | +5.0% | +4.4% | +3.73 | +2.6% |
| NBA / Total / edge>=0.02 / next | 433 | 469 | +92.3% | +4.6% | +1.02 / +1.10 | +4.4% | +3.9% | +2.30 | -0.2% |
| NBA / Total / edge>=0.02 / delay30 | 14 | 469 | +3.0% | +8.9% | +0.34 / +0.43 | +2.2% | -4.5% | +9.68 | +13.9% |
| NBA / Total / edge>=0.03 / contemporaneous | 175 | 175 | +100.0% | +15.0% | +2.11 / +2.13 | +14.5% | +13.1% | +4.22 | +3.5% |
| NBA / Total / edge>=0.03 / next | 162 | 175 | +92.6% | +15.0% | +2.05 / +2.13 | +14.5% | +14.1% | +2.81 | +0.8% |
| NBA / Total / edge>=0.03 / delay30 | 9 | 175 | +5.1% | +28.1% | +0.88 / +1.76 | +19.7% | +19.7% | +9.56 | +13.6% |
| NFL / Total / edge>=0.02 / contemporaneous | 204 | 204 | +100.0% | +13.0% | +1.98 / +1.83 | +12.6% | +12.2% | +4.55 | +4.2% |
| NFL / Total / edge>=0.02 / next | 198 | 204 | +97.1% | +6.3% | +0.93 / +0.86 | +5.8% | +5.4% | +2.87 | +0.9% |
| NFL / Total / edge>=0.02 / delay30 | 196 | 204 | +96.1% | +5.8% | +0.86 / +0.80 | +5.3% | +4.7% | +1.26 | -2.1% |
| NFL / Total / edge>=0.03 / contemporaneous | 65 | 65 | +100.0% | +20.8% | +1.80 / +1.78 | +19.6% | +18.5% | +4.57 | +4.2% |
| NFL / Total / edge>=0.03 / next | 64 | 65 | +98.5% | +14.0% | +1.20 / +1.17 | +12.7% | +11.4% | +2.68 | +0.6% |
| NFL / Total / edge>=0.03 / delay30 | 63 | 65 | +96.9% | +12.2% | +1.04 / +1.03 | +10.8% | +9.6% | +0.41 | -3.8% |
| NHL / Total / edge>=0.02 / contemporaneous | 1361 | 1361 | +100.0% | +6.4% | +2.69 / +2.73 | +6.3% | +6.1% | +4.21 | +3.1% |
| NHL / Total / edge>=0.02 / next | 1214 | 1361 | +89.2% | +5.4% | +2.09 / +2.17 | +5.3% | +5.0% | +3.37 | +1.5% |
| NHL / Total / edge>=0.02 / delay30 | 62 | 1361 | +4.6% | +14.4% | +1.21 / +1.17 | +12.8% | +10.3% | +0.58 | -3.6% |
| NHL / Total / edge>=0.03 / contemporaneous | 462 | 462 | +100.0% | +2.3% | +0.54 / +0.59 | +2.0% | +1.8% | +4.70 | +4.1% |
| NHL / Total / edge>=0.03 / next | 383 | 462 | +82.9% | -1.1% | -0.23 / -0.26 | -1.5% | -1.6% | +3.60 | +1.9% |
| NHL / Total / edge>=0.03 / delay30 | 24 | 462 | +5.2% | +9.3% | +0.47 / +0.42 | +4.9% | -2.8% | +2.13 | -0.6% |
| NCAAF / Total / edge>=0.02 / contemporaneous | 4 | 4 | +100.0% | -4.1% | -0.07 / -0.10 | -36.4% | -35.8% | -2.40 | -8.8% |
| NCAAF / Total / edge>=0.02 / next | 4 | 4 | +100.0% | -4.1% | -0.07 / -0.10 | -36.4% | -35.8% | -2.24 | -8.6% |
| NCAAF / Total / edge>=0.02 / delay30 | 3 | 4 | +75.0% | +27.8% | +0.44 / +0.66 | -4.5% | -3.7% | -1.12 | -6.3% |
| NCAAF / Total / edge>=0.03 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| NCAAF / Total / edge>=0.03 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| NCAAF / Total / edge>=0.03 / delay30 | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / Total / edge>=0.02 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / Total / edge>=0.02 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / Total / edge>=0.02 / delay30 | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / Total / edge>=0.03 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / Total / edge>=0.03 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / Total / edge>=0.03 / delay30 | 0 | 0 | — | — | — / — | — | — | — | — |
| NBA / Spread / edge>=0.02 / contemporaneous | 364 | 364 | +100.0% | +6.9% | +1.40 / +1.42 | +6.7% | +6.2% | +3.39 | +1.8% |
| NBA / Spread / edge>=0.02 / next | 328 | 364 | +90.1% | +7.7% | +1.48 / +1.51 | +7.4% | +6.9% | +1.99 | -0.8% |
| NBA / Spread / edge>=0.02 / delay30 | 8 | 364 | +2.2% | -4.4% | -0.12 / -0.13 | -18.6% | -23.6% | +4.16 | +3.4% |
| NBA / Spread / edge>=0.03 / contemporaneous | 211 | 211 | +100.0% | +9.7% | +1.51 / +1.57 | +9.3% | +8.5% | +4.08 | +3.1% |
| NBA / Spread / edge>=0.03 / next | 184 | 211 | +87.2% | +15.1% | +2.21 / +2.32 | +14.7% | +13.9% | +2.44 | -0.0% |
| NBA / Spread / edge>=0.03 / delay30 | 6 | 211 | +2.8% | -4.3% | -0.10 / -0.10 | -24.3% | -24.3% | +2.95 | +1.1% |
| NFL / Spread / edge>=0.02 / contemporaneous | 308 | 308 | +100.0% | +1.0% | +0.18 / +0.18 | +0.4% | -0.2% | +3.13 | +1.6% |
| NFL / Spread / edge>=0.02 / next | 273 | 308 | +88.6% | -2.9% | -0.49 / -0.52 | -3.6% | -4.0% | +1.64 | -1.3% |
| NFL / Spread / edge>=0.02 / delay30 | 223 | 308 | +72.4% | -5.6% | -0.86 / -0.90 | -6.5% | -7.3% | +0.67 | -3.2% |
| NFL / Spread / edge>=0.03 / contemporaneous | 119 | 119 | +100.0% | -7.7% | -0.88 / -0.84 | -9.2% | -10.3% | +3.51 | +2.3% |
| NFL / Spread / edge>=0.03 / next | 110 | 119 | +92.4% | -11.2% | -1.21 / -1.17 | -12.8% | -13.9% | +1.58 | -1.4% |
| NFL / Spread / edge>=0.03 / delay30 | 99 | 119 | +83.2% | -16.5% | -1.74 / -1.74 | -17.7% | -18.7% | -0.07 | -4.7% |
| NHL / Spread / edge>=0.02 / contemporaneous | 12 | 12 | +100.0% | +8.8% | +0.26 / +0.26 | -8.0% | -8.0% | +3.35 | +2.3% |
| NHL / Spread / edge>=0.02 / next | 7 | 12 | +58.3% | -16.6% | -0.41 / -0.41 | -42.4% | -42.4% | +2.22 | -0.8% |
| NHL / Spread / edge>=0.02 / delay30 | 0 | 12 | +0.0% | — | — / — | — | — | — | — |
| NHL / Spread / edge>=0.03 / contemporaneous | 3 | 3 | +100.0% | -31.7% | -0.46 / -0.46 | -100.0% | -100.0% | +2.30 | +0.4% |
| NHL / Spread / edge>=0.03 / next | 2 | 3 | +66.7% | -100.0% | — / — | -100.0% | -100.0% | -0.30 | -5.8% |
| NHL / Spread / edge>=0.03 / delay30 | 0 | 3 | +0.0% | — | — / — | — | — | — | — |
| NCAAF / Spread / edge>=0.02 / contemporaneous | 2 | 2 | +100.0% | +87.7% | — / — | +87.7% | +87.7% | +6.02 | +6.2% |
| NCAAF / Spread / edge>=0.02 / next | 2 | 2 | +100.0% | +87.4% | — / — | +85.5% | +85.5% | +2.96 | +0.3% |
| NCAAF / Spread / edge>=0.02 / delay30 | 1 | 2 | +50.0% | +85.5% | — / — | — | — | +0.52 | -4.3% |
| NCAAF / Spread / edge>=0.03 / contemporaneous | 1 | 1 | +100.0% | +87.7% | — / — | — | — | +9.76 | +13.2% |
| NCAAF / Spread / edge>=0.03 / next | 1 | 1 | +100.0% | +89.3% | — / — | — | — | +5.40 | +4.9% |
| NCAAF / Spread / edge>=0.03 / delay30 | 0 | 1 | +0.0% | — | — / — | — | — | — | — |
| MLB / Spread / edge>=0.02 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / Spread / edge>=0.02 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / Spread / edge>=0.02 / delay30 | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / Spread / edge>=0.03 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / Spread / edge>=0.03 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / Spread / edge>=0.03 / delay30 | 0 | 0 | — | — | — / — | — | — | — | — |
| NCAAB / Total / edge>=0.02 / contemporaneous | 872 | 872 | +100.0% | +3.0% | +0.93 / +0.86 | +2.9% | +2.1% | +3.61 | +2.4% |
| NCAAB / Total / edge>=0.02 / next | 776 | 872 | +89.0% | -1.3% | -0.39 / -0.37 | -1.5% | -2.4% | +2.48 | +0.2% |
| NCAAB / Total / edge>=0.02 / delay30 | 12 | 872 | +1.4% | +43.4% | +1.74 / +1.82 | +38.7% | +38.8% | +0.25 | -4.3% |
| NCAAB / Total / edge>=0.03 / contemporaneous | 319 | 319 | +100.0% | -1.2% | -0.23 / -0.25 | -1.6% | -2.7% | +4.74 | +4.5% |
| NCAAB / Total / edge>=0.03 / next | 286 | 319 | +89.7% | -3.9% | -0.68 / -0.74 | -4.2% | -5.5% | +3.25 | +1.6% |
| NCAAB / Total / edge>=0.03 / delay30 | 4 | 319 | +1.3% | -5.7% | -0.11 / -0.14 | -37.4% | -37.4% | -3.47 | -11.3% |
| NCAAB / Total / edge>=0.04 / contemporaneous | 138 | 138 | +100.0% | +0.3% | +0.04 / +0.03 | -0.5% | -3.1% | +6.28 | +7.4% |
| NCAAB / Total / edge>=0.04 / next | 126 | 138 | +91.3% | +1.1% | +0.12 / +0.10 | +0.3% | -2.6% | +4.31 | +3.6% |
| NCAAB / Total / edge>=0.04 / delay30 | 2 | 138 | +1.4% | -6.1% | — / — | -100.0% | — | +0.49 | -3.8% |
| NCAAB / Spread / edge>=0.02 / contemporaneous | 841 | 841 | +100.0% | -1.1% | -0.35 / -0.33 | -1.3% | -2.2% | +3.19 | +1.4% |
| NCAAB / Spread / edge>=0.02 / next | 767 | 841 | +91.2% | -1.1% | -0.33 / -0.31 | -1.3% | -2.5% | +2.05 | -0.7% |
| NCAAB / Spread / edge>=0.02 / delay30 | 14 | 841 | +1.7% | -18.0% | -0.69 / -0.73 | -26.8% | -30.1% | +2.03 | -0.8% |
| NCAAB / Spread / edge>=0.03 / contemporaneous | 538 | 538 | +100.0% | +0.8% | +0.21 / +0.19 | +0.6% | -1.2% | +3.97 | +2.9% |
| NCAAB / Spread / edge>=0.03 / next | 501 | 538 | +93.1% | -0.1% | -0.02 / -0.02 | -0.3% | -2.3% | +2.69 | +0.4% |
| NCAAB / Spread / edge>=0.03 / delay30 | 9 | 538 | +1.7% | -14.6% | -0.43 / -0.57 | -28.4% | -28.4% | +0.52 | -3.6% |
| NCAAB / Spread / edge>=0.04 / contemporaneous | 308 | 308 | +100.0% | +1.6% | +0.29 / +0.30 | +1.2% | +0.1% | +4.82 | +4.5% |
| NCAAB / Spread / edge>=0.04 / next | 285 | 308 | +92.5% | +0.2% | +0.04 / +0.04 | -0.1% | -1.3% | +3.27 | +1.5% |
| NCAAB / Spread / edge>=0.04 / delay30 | 6 | 308 | +1.9% | -3.7% | -0.09 / -0.10 | -23.6% | -23.6% | +0.37 | -3.9% |
| NCAAB / Total+Spread / edge>=0.02 / contemporaneous | 1713 | 1713 | +100.0% | +1.0% | +0.43 / +0.42 | +0.9% | +0.3% | +3.40 | +1.9% |
| NCAAB / Total+Spread / edge>=0.02 / next | 1543 | 1713 | +90.1% | -1.2% | -0.51 / -0.50 | -1.3% | -2.2% | +2.26 | -0.3% |
| NCAAB / Total+Spread / edge>=0.02 / delay30 | 26 | 1713 | +1.5% | +10.3% | +0.55 / +0.62 | +6.9% | +3.4% | +1.24 | -2.3% |
| NCAAB / Total+Spread / edge>=0.03 / contemporaneous | 857 | 857 | +100.0% | +0.1% | +0.02 / +0.02 | -0.1% | -1.3% | +4.25 | +3.5% |
| NCAAB / Total+Spread / edge>=0.03 / next | 787 | 857 | +91.8% | -1.5% | -0.43 / -0.39 | -1.6% | -3.2% | +2.88 | +0.8% |
| NCAAB / Total+Spread / edge>=0.03 / delay30 | 13 | 857 | +1.5% | -11.9% | -0.43 / -0.68 | -20.9% | -20.9% | -0.37 | -5.3% |
| NCAAB / Total+Spread / edge>=0.04 / contemporaneous | 446 | 446 | +100.0% | +1.2% | +0.26 / +0.24 | +0.9% | -0.5% | +5.27 | +5.4% |
| NCAAB / Total+Spread / edge>=0.04 / next | 411 | 446 | +92.2% | +0.5% | +0.10 / +0.09 | +0.2% | -1.7% | +3.59 | +2.2% |
| NCAAB / Total+Spread / edge>=0.04 / delay30 | 8 | 446 | +1.8% | -4.3% | -0.12 / -0.16 | -18.6% | -18.6% | +0.40 | -3.9% |

## Track 3 — Buying the with-steam Kalshi side


### All history

| Test | Bets | Signals | Fill rate | ROI | t game / date | ROI excl. top | LODO min | CLV (pp) | EV at close |
|---|---|---|---|---|---|---|---|---|---|
| CORE5 / all / ask=all / steam>=0.02 / spread<=0.03 / contemporaneous | 4384 | 4384 | +100.0% | +11.3% | +1.87 / +1.95 | +10.9% | +8.6% | +0.25 | -4.6% |
| CORE5 / all / ask=all / steam>=0.02 / spread<=0.03 / next | 2755 | 4384 | +62.8% | +14.6% | +1.84 / +1.76 | +13.9% | +10.9% | +0.07 | -4.8% |
| CORE5 / all / ask=all / steam>=0.02 / spread<=0.03 / delay5 | 2755 | 4384 | +62.8% | +14.6% | +1.84 / +1.76 | +13.9% | +10.9% | +0.07 | -4.8% |
| CORE5 / all / ask=all / steam>=0.02 / spread<=0.03 / delay15 | 2753 | 4384 | +62.8% | +14.4% | +1.82 / +1.73 | +13.8% | +10.8% | +0.07 | -4.8% |
| CORE5 / all / ask=all / steam>=0.02 / spread<=0.05 / contemporaneous | 4450 | 4450 | +100.0% | +11.1% | +1.86 / +1.95 | +10.7% | +8.4% | +0.26 | -4.7% |
| CORE5 / all / ask=all / steam>=0.02 / spread<=0.05 / next | 2827 | 4450 | +63.5% | +15.1% | +1.92 / +1.87 | +14.5% | +11.6% | +0.13 | -5.0% |
| CORE5 / all / ask=all / steam>=0.02 / spread<=0.05 / delay5 | 2827 | 4450 | +63.5% | +15.1% | +1.92 / +1.87 | +14.5% | +11.6% | +0.13 | -5.0% |
| CORE5 / all / ask=all / steam>=0.02 / spread<=0.05 / delay15 | 2827 | 4450 | +63.5% | +15.1% | +1.92 / +1.87 | +14.5% | +11.6% | +0.13 | -5.0% |
| CORE5 / all / ask=all / steam>=0.03 / spread<=0.03 / contemporaneous | 2755 | 2755 | +100.0% | +11.3% | +1.65 / +1.79 | +10.9% | +8.6% | +0.20 | -4.5% |
| CORE5 / all / ask=all / steam>=0.03 / spread<=0.03 / next | 1632 | 2755 | +59.2% | +21.3% | +2.29 / +2.45 | +20.5% | +17.0% | -0.07 | -4.8% |
| CORE5 / all / ask=all / steam>=0.03 / spread<=0.03 / delay5 | 1632 | 2755 | +59.2% | +21.3% | +2.29 / +2.45 | +20.5% | +17.0% | -0.07 | -4.8% |
| CORE5 / all / ask=all / steam>=0.03 / spread<=0.03 / delay15 | 1632 | 2755 | +59.2% | +21.3% | +2.29 / +2.45 | +20.5% | +17.0% | -0.07 | -4.8% |
| CORE5 / all / ask=all / steam>=0.03 / spread<=0.05 / contemporaneous | 2795 | 2795 | +100.0% | +11.5% | +1.69 / +1.84 | +11.1% | +8.9% | +0.21 | -4.5% |
| CORE5 / all / ask=all / steam>=0.03 / spread<=0.05 / next | 1673 | 2795 | +59.9% | +21.1% | +2.31 / +2.48 | +20.4% | +17.0% | -0.02 | -4.9% |
| CORE5 / all / ask=all / steam>=0.03 / spread<=0.05 / delay5 | 1673 | 2795 | +59.9% | +21.1% | +2.31 / +2.48 | +20.4% | +17.0% | -0.02 | -4.9% |
| CORE5 / all / ask=all / steam>=0.03 / spread<=0.05 / delay15 | 1673 | 2795 | +59.9% | +21.1% | +2.31 / +2.48 | +20.4% | +17.0% | -0.02 | -4.9% |
| CORE5 / all / ask=all / steam>=0.04 / spread<=0.03 / contemporaneous | 1713 | 1713 | +100.0% | +9.2% | +1.11 / +1.24 | +8.7% | +5.9% | +0.23 | -4.3% |
| CORE5 / all / ask=all / steam>=0.04 / spread<=0.03 / next | 954 | 1713 | +55.7% | +25.3% | +2.26 / +2.56 | +24.3% | +19.6% | -0.20 | -4.9% |
| CORE5 / all / ask=all / steam>=0.04 / spread<=0.03 / delay5 | 954 | 1713 | +55.7% | +25.3% | +2.26 / +2.56 | +24.3% | +19.6% | -0.20 | -4.9% |
| CORE5 / all / ask=all / steam>=0.04 / spread<=0.03 / delay15 | 954 | 1713 | +55.7% | +25.3% | +2.26 / +2.56 | +24.3% | +19.6% | -0.20 | -4.9% |
| CORE5 / all / ask=all / steam>=0.04 / spread<=0.05 / contemporaneous | 1742 | 1742 | +100.0% | +9.7% | +1.17 / +1.31 | +9.1% | +6.4% | +0.23 | -4.4% |
| CORE5 / all / ask=all / steam>=0.04 / spread<=0.05 / next | 981 | 1742 | +56.3% | +25.3% | +2.28 / +2.59 | +24.3% | +19.7% | -0.15 | -5.0% |
| CORE5 / all / ask=all / steam>=0.04 / spread<=0.05 / delay5 | 981 | 1742 | +56.3% | +25.3% | +2.28 / +2.59 | +24.3% | +19.7% | -0.15 | -5.0% |
| CORE5 / all / ask=all / steam>=0.04 / spread<=0.05 / delay15 | 981 | 1742 | +56.3% | +25.3% | +2.28 / +2.59 | +24.3% | +19.7% | -0.15 | -5.0% |
| CORE5 / all / ask=all / steam>=0.05 / spread<=0.03 / contemporaneous | 1033 | 1033 | +100.0% | +1.0% | +0.10 / +0.12 | +0.4% | -4.3% | +0.19 | -4.3% |
| CORE5 / all / ask=all / steam>=0.05 / spread<=0.03 / next | 558 | 1033 | +54.0% | +17.9% | +1.28 / +1.54 | +16.7% | +11.4% | -0.04 | -4.3% |
| CORE5 / all / ask=all / steam>=0.05 / spread<=0.03 / delay5 | 558 | 1033 | +54.0% | +17.9% | +1.28 / +1.54 | +16.7% | +11.4% | -0.04 | -4.3% |
| CORE5 / all / ask=all / steam>=0.05 / spread<=0.03 / delay15 | 558 | 1033 | +54.0% | +17.9% | +1.28 / +1.54 | +16.7% | +11.4% | -0.04 | -4.3% |
| CORE5 / all / ask=all / steam>=0.05 / spread<=0.05 / contemporaneous | 1045 | 1045 | +100.0% | +1.3% | +0.13 / +0.15 | +0.7% | -3.9% | +0.18 | -4.4% |
| CORE5 / all / ask=all / steam>=0.05 / spread<=0.05 / next | 568 | 1045 | +54.4% | +18.0% | +1.30 / +1.57 | +16.8% | +11.7% | -0.03 | -4.4% |
| CORE5 / all / ask=all / steam>=0.05 / spread<=0.05 / delay5 | 568 | 1045 | +54.4% | +18.0% | +1.30 / +1.57 | +16.8% | +11.7% | -0.03 | -4.4% |
| CORE5 / all / ask=all / steam>=0.05 / spread<=0.05 / delay15 | 568 | 1045 | +54.4% | +18.0% | +1.30 / +1.57 | +16.8% | +11.7% | -0.03 | -4.4% |
| CORE5 / all / ask=0.05-0.25 / steam>=0.02 / spread<=0.03 / contemporaneous | 705 | 705 | +100.0% | +23.5% | +1.19 / +1.14 | +21.0% | +13.3% | +0.16 | -9.7% |
| CORE5 / all / ask=0.05-0.25 / steam>=0.02 / spread<=0.03 / next | 419 | 705 | +59.4% | +48.8% | +1.63 / +1.57 | +44.7% | +30.7% | +0.02 | -9.9% |
| CORE5 / all / ask=0.05-0.25 / steam>=0.02 / spread<=0.03 / delay5 | 419 | 705 | +59.4% | +48.8% | +1.63 / +1.57 | +44.7% | +30.7% | +0.02 | -9.9% |
| CORE5 / all / ask=0.05-0.25 / steam>=0.02 / spread<=0.03 / delay15 | 418 | 705 | +59.3% | +48.2% | +1.61 / +1.54 | +44.1% | +30.1% | +0.03 | -9.8% |
| CORE5 / all / ask=0.05-0.25 / steam>=0.02 / spread<=0.05 / contemporaneous | 719 | 719 | +100.0% | +21.7% | +1.11 / +1.08 | +19.2% | +11.6% | +0.18 | -9.8% |
| CORE5 / all / ask=0.05-0.25 / steam>=0.02 / spread<=0.05 / next | 438 | 719 | +60.9% | +50.2% | +1.71 / +1.68 | +46.3% | +33.0% | +0.11 | -10.0% |
| CORE5 / all / ask=0.05-0.25 / steam>=0.02 / spread<=0.05 / delay5 | 438 | 719 | +60.9% | +50.2% | +1.71 / +1.68 | +46.3% | +33.0% | +0.11 | -10.0% |
| CORE5 / all / ask=0.05-0.25 / steam>=0.02 / spread<=0.05 / delay15 | 438 | 719 | +60.9% | +50.2% | +1.71 / +1.68 | +46.2% | +32.9% | +0.11 | -10.0% |
| CORE5 / all / ask=0.05-0.25 / steam>=0.03 / spread<=0.03 / contemporaneous | 352 | 352 | +100.0% | +12.1% | +0.53 / +0.57 | +9.0% | -2.0% | +0.15 | -9.3% |
| CORE5 / all / ask=0.05-0.25 / steam>=0.03 / spread<=0.03 / next | 194 | 352 | +55.1% | +48.6% | +1.32 / +1.30 | +42.5% | +22.2% | +0.13 | -8.7% |
| CORE5 / all / ask=0.05-0.25 / steam>=0.03 / spread<=0.03 / delay5 | 194 | 352 | +55.1% | +48.6% | +1.32 / +1.30 | +42.5% | +22.2% | +0.13 | -8.7% |
| CORE5 / all / ask=0.05-0.25 / steam>=0.03 / spread<=0.03 / delay15 | 194 | 352 | +55.1% | +48.6% | +1.32 / +1.30 | +42.5% | +22.2% | +0.13 | -8.7% |
| CORE5 / all / ask=0.05-0.25 / steam>=0.03 / spread<=0.05 / contemporaneous | 357 | 357 | +100.0% | +11.9% | +0.53 / +0.58 | +8.9% | -2.0% | +0.19 | -9.3% |
| CORE5 / all / ask=0.05-0.25 / steam>=0.03 / spread<=0.05 / next | 201 | 357 | +56.3% | +45.9% | +1.28 / +1.28 | +40.0% | +20.3% | +0.19 | -8.7% |
| CORE5 / all / ask=0.05-0.25 / steam>=0.03 / spread<=0.05 / delay5 | 201 | 357 | +56.3% | +45.9% | +1.28 / +1.28 | +40.0% | +20.3% | +0.19 | -8.7% |
| CORE5 / all / ask=0.05-0.25 / steam>=0.03 / spread<=0.05 / delay15 | 201 | 357 | +56.3% | +45.9% | +1.28 / +1.28 | +40.0% | +20.3% | +0.19 | -8.7% |
| CORE5 / all / ask=0.05-0.25 / steam>=0.04 / spread<=0.03 / contemporaneous | 172 | 172 | +100.0% | +19.1% | +0.58 / +0.64 | +13.7% | -4.1% | +0.14 | -9.2% |
| CORE5 / all / ask=0.05-0.25 / steam>=0.04 / spread<=0.03 / next | 91 | 172 | +52.9% | +79.3% | +1.47 / +1.48 | +69.7% | +36.0% | +0.29 | -7.6% |
| CORE5 / all / ask=0.05-0.25 / steam>=0.04 / spread<=0.03 / delay5 | 91 | 172 | +52.9% | +79.3% | +1.47 / +1.48 | +69.7% | +36.0% | +0.29 | -7.6% |
| CORE5 / all / ask=0.05-0.25 / steam>=0.04 / spread<=0.03 / delay15 | 91 | 172 | +52.9% | +79.3% | +1.47 / +1.48 | +69.7% | +36.0% | +0.29 | -7.6% |
| CORE5 / all / ask=0.05-0.25 / steam>=0.04 / spread<=0.05 / contemporaneous | 174 | 174 | +100.0% | +20.6% | +0.63 / +0.70 | +15.3% | -2.3% | +0.15 | -9.3% |
| CORE5 / all / ask=0.05-0.25 / steam>=0.04 / spread<=0.05 / next | 93 | 174 | +53.4% | +80.8% | +1.52 / +1.56 | +71.4% | +38.6% | +0.29 | -7.6% |
| CORE5 / all / ask=0.05-0.25 / steam>=0.04 / spread<=0.05 / delay5 | 93 | 174 | +53.4% | +80.8% | +1.52 / +1.56 | +71.4% | +38.6% | +0.29 | -7.6% |
| CORE5 / all / ask=0.05-0.25 / steam>=0.04 / spread<=0.05 / delay15 | 93 | 174 | +53.4% | +80.8% | +1.52 / +1.56 | +71.4% | +38.6% | +0.29 | -7.6% |
| CORE5 / all / ask=0.05-0.25 / steam>=0.05 / spread<=0.03 / contemporaneous | 99 | 99 | +100.0% | +22.0% | +0.62 / +0.69 | +15.9% | -0.0% | +0.25 | -8.4% |
| CORE5 / all / ask=0.05-0.25 / steam>=0.05 / spread<=0.03 / next | 51 | 99 | +51.5% | +95.5% | +1.80 / +1.96 | +83.7% | +53.5% | +0.44 | -6.5% |
| CORE5 / all / ask=0.05-0.25 / steam>=0.05 / spread<=0.03 / delay5 | 51 | 99 | +51.5% | +95.5% | +1.80 / +1.96 | +83.7% | +53.5% | +0.44 | -6.5% |
| CORE5 / all / ask=0.05-0.25 / steam>=0.05 / spread<=0.03 / delay15 | 51 | 99 | +51.5% | +95.5% | +1.80 / +1.96 | +83.7% | +53.5% | +0.44 | -6.5% |
| CORE5 / all / ask=0.05-0.25 / steam>=0.05 / spread<=0.05 / contemporaneous | 101 | 101 | +100.0% | +24.5% | +0.70 / +0.78 | +18.5% | +3.1% | +0.25 | -8.5% |
| CORE5 / all / ask=0.05-0.25 / steam>=0.05 / spread<=0.05 / next | 53 | 101 | +52.5% | +97.5% | +1.88 / +2.10 | +86.2% | +57.5% | +0.44 | -6.5% |
| CORE5 / all / ask=0.05-0.25 / steam>=0.05 / spread<=0.05 / delay5 | 53 | 101 | +52.5% | +97.5% | +1.88 / +2.10 | +86.2% | +57.5% | +0.44 | -6.5% |
| CORE5 / all / ask=0.05-0.25 / steam>=0.05 / spread<=0.05 / delay15 | 53 | 101 | +52.5% | +97.5% | +1.88 / +2.10 | +86.2% | +57.5% | +0.44 | -6.5% |
| CORE5 / all / ask=0.25-0.50 / steam>=0.02 / spread<=0.03 / contemporaneous | 1340 | 1340 | +100.0% | +12.6% | +1.55 / +1.63 | +12.4% | +9.5% | +0.28 | -5.5% |
| CORE5 / all / ask=0.25-0.50 / steam>=0.02 / spread<=0.03 / next | 855 | 1340 | +63.8% | +12.3% | +1.24 / +1.22 | +12.0% | +7.8% | +0.17 | -5.7% |
| CORE5 / all / ask=0.25-0.50 / steam>=0.02 / spread<=0.03 / delay5 | 855 | 1340 | +63.8% | +12.3% | +1.24 / +1.22 | +12.0% | +7.8% | +0.17 | -5.7% |
| CORE5 / all / ask=0.25-0.50 / steam>=0.02 / spread<=0.03 / delay15 | 854 | 1340 | +63.7% | +12.2% | +1.22 / +1.20 | +11.8% | +7.6% | +0.17 | -5.7% |
| CORE5 / all / ask=0.25-0.50 / steam>=0.02 / spread<=0.05 / contemporaneous | 1356 | 1356 | +100.0% | +13.1% | +1.60 / +1.69 | +12.9% | +10.0% | +0.30 | -5.6% |
| CORE5 / all / ask=0.25-0.50 / steam>=0.02 / spread<=0.05 / next | 876 | 1356 | +64.6% | +13.4% | +1.34 / +1.31 | +13.1% | +9.1% | +0.26 | -5.8% |
| CORE5 / all / ask=0.25-0.50 / steam>=0.02 / spread<=0.05 / delay5 | 876 | 1356 | +64.6% | +13.4% | +1.34 / +1.31 | +13.1% | +9.1% | +0.26 | -5.8% |
| CORE5 / all / ask=0.25-0.50 / steam>=0.02 / spread<=0.05 / delay15 | 876 | 1356 | +64.6% | +13.4% | +1.34 / +1.31 | +13.1% | +9.1% | +0.25 | -5.8% |
| CORE5 / all / ask=0.25-0.50 / steam>=0.03 / spread<=0.03 / contemporaneous | 888 | 888 | +100.0% | +18.4% | +1.93 / +1.91 | +18.1% | +13.6% | +0.26 | -5.4% |
| CORE5 / all / ask=0.25-0.50 / steam>=0.03 / spread<=0.03 / next | 532 | 888 | +59.9% | +30.9% | +2.51 / +2.58 | +30.3% | +25.9% | +0.04 | -5.8% |
| CORE5 / all / ask=0.25-0.50 / steam>=0.03 / spread<=0.03 / delay5 | 532 | 888 | +59.9% | +30.9% | +2.51 / +2.58 | +30.3% | +25.9% | +0.04 | -5.8% |
| CORE5 / all / ask=0.25-0.50 / steam>=0.03 / spread<=0.03 / delay15 | 532 | 888 | +59.9% | +30.9% | +2.51 / +2.58 | +30.3% | +25.9% | +0.04 | -5.8% |
| CORE5 / all / ask=0.25-0.50 / steam>=0.03 / spread<=0.05 / contemporaneous | 898 | 898 | +100.0% | +18.9% | +2.00 / +1.97 | +18.6% | +14.2% | +0.28 | -5.4% |
| CORE5 / all / ask=0.25-0.50 / steam>=0.03 / spread<=0.05 / next | 544 | 898 | +60.6% | +31.3% | +2.58 / +2.64 | +30.7% | +26.4% | +0.07 | -6.0% |
| CORE5 / all / ask=0.25-0.50 / steam>=0.03 / spread<=0.05 / delay5 | 544 | 898 | +60.6% | +31.3% | +2.58 / +2.64 | +30.7% | +26.4% | +0.07 | -6.0% |
| CORE5 / all / ask=0.25-0.50 / steam>=0.03 / spread<=0.05 / delay15 | 544 | 898 | +60.6% | +31.3% | +2.58 / +2.64 | +30.7% | +26.4% | +0.07 | -6.0% |
| CORE5 / all / ask=0.25-0.50 / steam>=0.04 / spread<=0.03 / contemporaneous | 570 | 570 | +100.0% | +13.0% | +1.19 / +1.14 | +12.6% | +6.7% | +0.28 | -5.4% |
| CORE5 / all / ask=0.25-0.50 / steam>=0.04 / spread<=0.03 / next | 316 | 570 | +55.4% | +29.9% | +2.06 / +2.04 | +29.1% | +24.4% | -0.14 | -6.1% |
| CORE5 / all / ask=0.25-0.50 / steam>=0.04 / spread<=0.03 / delay5 | 316 | 570 | +55.4% | +29.9% | +2.06 / +2.04 | +29.1% | +24.4% | -0.14 | -6.1% |
| CORE5 / all / ask=0.25-0.50 / steam>=0.04 / spread<=0.03 / delay15 | 316 | 570 | +55.4% | +29.9% | +2.06 / +2.04 | +29.1% | +24.4% | -0.14 | -6.1% |
| CORE5 / all / ask=0.25-0.50 / steam>=0.04 / spread<=0.05 / contemporaneous | 578 | 578 | +100.0% | +13.8% | +1.25 / +1.20 | +13.3% | +7.6% | +0.29 | -5.5% |
| CORE5 / all / ask=0.25-0.50 / steam>=0.04 / spread<=0.05 / next | 325 | 578 | +56.2% | +29.7% | +2.06 / +2.08 | +28.9% | +24.4% | -0.09 | -6.3% |
| CORE5 / all / ask=0.25-0.50 / steam>=0.04 / spread<=0.05 / delay5 | 325 | 578 | +56.2% | +29.7% | +2.06 / +2.08 | +28.9% | +24.4% | -0.09 | -6.3% |
| CORE5 / all / ask=0.25-0.50 / steam>=0.04 / spread<=0.05 / delay15 | 325 | 578 | +56.2% | +29.7% | +2.06 / +2.08 | +28.9% | +24.4% | -0.09 | -6.3% |
| CORE5 / all / ask=0.25-0.50 / steam>=0.05 / spread<=0.03 / contemporaneous | 329 | 329 | +100.0% | -1.7% | -0.12 / -0.13 | -2.6% | -9.9% | +0.26 | -5.4% |
| CORE5 / all / ask=0.25-0.50 / steam>=0.05 / spread<=0.03 / next | 178 | 329 | +54.1% | +14.9% | +0.76 / +0.80 | +13.4% | +3.8% | +0.10 | -5.6% |
| CORE5 / all / ask=0.25-0.50 / steam>=0.05 / spread<=0.03 / delay5 | 178 | 329 | +54.1% | +14.9% | +0.76 / +0.80 | +13.4% | +3.8% | +0.10 | -5.6% |
| CORE5 / all / ask=0.25-0.50 / steam>=0.05 / spread<=0.03 / delay15 | 178 | 329 | +54.1% | +14.9% | +0.76 / +0.80 | +13.4% | +3.8% | +0.10 | -5.6% |
| CORE5 / all / ask=0.25-0.50 / steam>=0.05 / spread<=0.05 / contemporaneous | 329 | 329 | +100.0% | -1.7% | -0.12 / -0.13 | -2.6% | -9.9% | +0.26 | -5.5% |
| CORE5 / all / ask=0.25-0.50 / steam>=0.05 / spread<=0.05 / next | 179 | 329 | +54.4% | +14.3% | +0.74 / +0.78 | +12.8% | +3.8% | +0.06 | -5.8% |
| CORE5 / all / ask=0.25-0.50 / steam>=0.05 / spread<=0.05 / delay5 | 179 | 329 | +54.4% | +14.3% | +0.74 / +0.78 | +12.8% | +3.8% | +0.06 | -5.8% |
| CORE5 / all / ask=0.25-0.50 / steam>=0.05 / spread<=0.05 / delay15 | 179 | 329 | +54.4% | +14.3% | +0.74 / +0.78 | +12.8% | +3.8% | +0.06 | -5.8% |
| CORE5 / all / ask=0.50-0.80 / steam>=0.02 / spread<=0.03 / contemporaneous | 1732 | 1732 | +100.0% | +8.9% | +2.10 / +2.88 | +8.9% | +7.8% | +0.34 | -3.1% |
| CORE5 / all / ask=0.50-0.80 / steam>=0.02 / spread<=0.03 / next | 1109 | 1732 | +64.0% | +8.0% | +1.60 / +1.81 | +7.9% | +6.3% | +0.13 | -3.4% |
| CORE5 / all / ask=0.50-0.80 / steam>=0.02 / spread<=0.03 / delay5 | 1109 | 1732 | +64.0% | +8.0% | +1.60 / +1.81 | +7.9% | +6.3% | +0.13 | -3.4% |
| CORE5 / all / ask=0.50-0.80 / steam>=0.02 / spread<=0.03 / delay15 | 1109 | 1732 | +64.0% | +8.0% | +1.60 / +1.81 | +7.9% | +6.3% | +0.12 | -3.4% |
| CORE5 / all / ask=0.50-0.80 / steam>=0.02 / spread<=0.05 / contemporaneous | 1751 | 1751 | +100.0% | +9.0% | +2.12 / +2.94 | +8.9% | +7.8% | +0.35 | -3.1% |
| CORE5 / all / ask=0.50-0.80 / steam>=0.02 / spread<=0.05 / next | 1124 | 1751 | +64.2% | +8.1% | +1.63 / +1.92 | +8.1% | +6.4% | +0.15 | -3.5% |
| CORE5 / all / ask=0.50-0.80 / steam>=0.02 / spread<=0.05 / delay5 | 1124 | 1751 | +64.2% | +8.1% | +1.63 / +1.92 | +8.1% | +6.4% | +0.15 | -3.5% |
| CORE5 / all / ask=0.50-0.80 / steam>=0.02 / spread<=0.05 / delay15 | 1124 | 1751 | +64.2% | +8.1% | +1.63 / +1.92 | +8.1% | +6.4% | +0.15 | -3.5% |
| CORE5 / all / ask=0.50-0.80 / steam>=0.03 / spread<=0.03 / contemporaneous | 1199 | 1199 | +100.0% | +9.3% | +1.81 / +2.40 | +9.2% | +8.0% | +0.24 | -3.2% |
| CORE5 / all / ask=0.50-0.80 / steam>=0.03 / spread<=0.03 / next | 728 | 1199 | +60.7% | +12.6% | +2.06 / +2.91 | +12.4% | +10.6% | -0.13 | -3.8% |
| CORE5 / all / ask=0.50-0.80 / steam>=0.03 / spread<=0.03 / delay5 | 728 | 1199 | +60.7% | +12.6% | +2.06 / +2.91 | +12.4% | +10.6% | -0.13 | -3.8% |
| CORE5 / all / ask=0.50-0.80 / steam>=0.03 / spread<=0.03 / delay15 | 728 | 1199 | +60.7% | +12.6% | +2.06 / +2.91 | +12.4% | +10.6% | -0.13 | -3.8% |
| CORE5 / all / ask=0.50-0.80 / steam>=0.03 / spread<=0.05 / contemporaneous | 1212 | 1212 | +100.0% | +9.5% | +1.85 / +2.45 | +9.4% | +8.1% | +0.23 | -3.3% |
| CORE5 / all / ask=0.50-0.80 / steam>=0.03 / spread<=0.05 / next | 739 | 1212 | +61.0% | +12.8% | +2.12 / +2.96 | +12.7% | +10.8% | -0.08 | -3.8% |
| CORE5 / all / ask=0.50-0.80 / steam>=0.03 / spread<=0.05 / delay5 | 739 | 1212 | +61.0% | +12.8% | +2.12 / +2.96 | +12.7% | +10.8% | -0.08 | -3.8% |
| CORE5 / all / ask=0.50-0.80 / steam>=0.03 / spread<=0.05 / delay15 | 739 | 1212 | +61.0% | +12.8% | +2.12 / +2.96 | +12.7% | +10.8% | -0.08 | -3.8% |
| CORE5 / all / ask=0.50-0.80 / steam>=0.04 / spread<=0.03 / contemporaneous | 805 | 805 | +100.0% | +7.1% | +1.11 / +1.57 | +7.0% | +4.9% | +0.30 | -3.2% |
| CORE5 / all / ask=0.50-0.80 / steam>=0.04 / spread<=0.03 / next | 451 | 805 | +56.0% | +17.1% | +2.30 / +3.24 | +16.9% | +15.2% | -0.34 | -4.1% |
| CORE5 / all / ask=0.50-0.80 / steam>=0.04 / spread<=0.03 / delay5 | 451 | 805 | +56.0% | +17.1% | +2.30 / +3.24 | +16.9% | +15.2% | -0.34 | -4.1% |
| CORE5 / all / ask=0.50-0.80 / steam>=0.04 / spread<=0.03 / delay15 | 451 | 805 | +56.0% | +17.1% | +2.30 / +3.24 | +16.9% | +15.2% | -0.34 | -4.1% |
| CORE5 / all / ask=0.50-0.80 / steam>=0.04 / spread<=0.05 / contemporaneous | 815 | 815 | +100.0% | +7.2% | +1.15 / +1.62 | +7.1% | +5.2% | +0.29 | -3.2% |
| CORE5 / all / ask=0.50-0.80 / steam>=0.04 / spread<=0.05 / next | 459 | 815 | +56.3% | +17.2% | +2.33 / +3.26 | +17.0% | +15.3% | -0.28 | -4.1% |
| CORE5 / all / ask=0.50-0.80 / steam>=0.04 / spread<=0.05 / delay5 | 459 | 815 | +56.3% | +17.2% | +2.33 / +3.26 | +17.0% | +15.3% | -0.28 | -4.1% |
| CORE5 / all / ask=0.50-0.80 / steam>=0.04 / spread<=0.05 / delay15 | 459 | 815 | +56.3% | +17.2% | +2.33 / +3.26 | +17.0% | +15.3% | -0.28 | -4.1% |
| CORE5 / all / ask=0.50-0.80 / steam>=0.05 / spread<=0.03 / contemporaneous | 501 | 501 | +100.0% | -0.8% | -0.09 / -0.14 | -0.9% | -3.2% | +0.14 | -3.4% |
| CORE5 / all / ask=0.50-0.80 / steam>=0.05 / spread<=0.03 / next | 266 | 501 | +53.1% | +9.4% | +0.92 / +1.26 | +9.1% | +6.5% | -0.21 | -3.8% |
| CORE5 / all / ask=0.50-0.80 / steam>=0.05 / spread<=0.03 / delay5 | 266 | 501 | +53.1% | +9.4% | +0.92 / +1.26 | +9.1% | +6.5% | -0.21 | -3.8% |
| CORE5 / all / ask=0.50-0.80 / steam>=0.05 / spread<=0.03 / delay15 | 266 | 501 | +53.1% | +9.4% | +0.92 / +1.26 | +9.1% | +6.5% | -0.21 | -3.8% |
| CORE5 / all / ask=0.50-0.80 / steam>=0.05 / spread<=0.05 / contemporaneous | 504 | 504 | +100.0% | -0.8% | -0.10 / -0.14 | -1.0% | -3.2% | +0.13 | -3.5% |
| CORE5 / all / ask=0.50-0.80 / steam>=0.05 / spread<=0.05 / next | 269 | 504 | +53.4% | +9.3% | +0.91 / +1.24 | +9.0% | +6.4% | -0.18 | -3.8% |
| CORE5 / all / ask=0.50-0.80 / steam>=0.05 / spread<=0.05 / delay5 | 269 | 504 | +53.4% | +9.3% | +0.91 / +1.24 | +9.0% | +6.4% | -0.18 | -3.8% |
| CORE5 / all / ask=0.50-0.80 / steam>=0.05 / spread<=0.05 / delay15 | 269 | 504 | +53.4% | +9.3% | +0.91 / +1.24 | +9.0% | +6.4% | -0.18 | -3.8% |
| CORE5 / all / ask=0.80-0.95 / steam>=0.02 / spread<=0.03 / contemporaneous | 702 | 702 | +100.0% | +3.2% | +1.24 / +1.43 | +3.1% | +2.3% | -0.02 | -1.9% |
| CORE5 / all / ask=0.80-0.95 / steam>=0.02 / spread<=0.03 / next | 402 | 702 | +57.3% | +4.1% | +1.17 / +1.47 | +4.1% | +3.2% | -0.28 | -2.2% |
| CORE5 / all / ask=0.80-0.95 / steam>=0.02 / spread<=0.03 / delay5 | 402 | 702 | +57.3% | +4.1% | +1.17 / +1.47 | +4.1% | +3.2% | -0.28 | -2.2% |
| CORE5 / all / ask=0.80-0.95 / steam>=0.02 / spread<=0.03 / delay15 | 402 | 702 | +57.3% | +4.1% | +1.17 / +1.47 | +4.1% | +3.2% | -0.28 | -2.2% |
| CORE5 / all / ask=0.80-0.95 / steam>=0.02 / spread<=0.05 / contemporaneous | 724 | 724 | +100.0% | +3.3% | +1.31 / +1.51 | +3.3% | +2.4% | +0.02 | -2.0% |
| CORE5 / all / ask=0.80-0.95 / steam>=0.02 / spread<=0.05 / next | 425 | 724 | +58.7% | +4.4% | +1.28 / +1.56 | +4.3% | +3.6% | -0.15 | -2.2% |
| CORE5 / all / ask=0.80-0.95 / steam>=0.02 / spread<=0.05 / delay5 | 425 | 724 | +58.7% | +4.4% | +1.28 / +1.56 | +4.3% | +3.6% | -0.15 | -2.2% |
| CORE5 / all / ask=0.80-0.95 / steam>=0.02 / spread<=0.05 / delay15 | 425 | 724 | +58.7% | +4.4% | +1.28 / +1.56 | +4.3% | +3.6% | -0.15 | -2.2% |
| CORE5 / all / ask=0.80-0.95 / steam>=0.03 / spread<=0.03 / contemporaneous | 374 | 374 | +100.0% | +1.5% | +0.37 / +0.40 | +1.4% | +0.6% | -0.10 | -2.1% |
| CORE5 / all / ask=0.80-0.95 / steam>=0.03 / spread<=0.03 / next | 194 | 374 | +51.9% | +1.8% | +0.32 / +0.41 | +1.7% | +0.9% | -0.37 | -2.2% |
| CORE5 / all / ask=0.80-0.95 / steam>=0.03 / spread<=0.03 / delay5 | 194 | 374 | +51.9% | +1.8% | +0.32 / +0.41 | +1.7% | +0.9% | -0.37 | -2.2% |
| CORE5 / all / ask=0.80-0.95 / steam>=0.03 / spread<=0.03 / delay15 | 194 | 374 | +51.9% | +1.8% | +0.32 / +0.41 | +1.7% | +0.9% | -0.37 | -2.2% |
| CORE5 / all / ask=0.80-0.95 / steam>=0.03 / spread<=0.05 / contemporaneous | 387 | 387 | +100.0% | +1.5% | +0.40 / +0.44 | +1.5% | +0.7% | -0.07 | -2.1% |
| CORE5 / all / ask=0.80-0.95 / steam>=0.03 / spread<=0.05 / next | 207 | 387 | +53.5% | +2.0% | +0.37 / +0.46 | +1.9% | +1.0% | -0.26 | -2.2% |
| CORE5 / all / ask=0.80-0.95 / steam>=0.03 / spread<=0.05 / delay5 | 207 | 387 | +53.5% | +2.0% | +0.37 / +0.46 | +1.9% | +1.0% | -0.26 | -2.2% |
| CORE5 / all / ask=0.80-0.95 / steam>=0.03 / spread<=0.05 / delay15 | 207 | 387 | +53.5% | +2.0% | +0.37 / +0.46 | +1.9% | +1.0% | -0.26 | -2.2% |
| CORE5 / all / ask=0.80-0.95 / steam>=0.04 / spread<=0.03 / contemporaneous | 193 | 193 | +100.0% | -3.4% | -0.56 / -0.57 | -3.5% | -4.8% | -0.15 | -2.1% |
| CORE5 / all / ask=0.80-0.95 / steam>=0.04 / spread<=0.03 / next | 101 | 193 | +52.3% | -2.3% | -0.31 / -0.40 | -2.6% | -4.2% | -0.33 | -2.1% |
| CORE5 / all / ask=0.80-0.95 / steam>=0.04 / spread<=0.03 / delay5 | 101 | 193 | +52.3% | -2.3% | -0.31 / -0.40 | -2.6% | -4.2% | -0.33 | -2.1% |
| CORE5 / all / ask=0.80-0.95 / steam>=0.04 / spread<=0.03 / delay15 | 101 | 193 | +52.3% | -2.3% | -0.31 / -0.40 | -2.6% | -4.2% | -0.33 | -2.1% |
| CORE5 / all / ask=0.80-0.95 / steam>=0.04 / spread<=0.05 / contemporaneous | 202 | 202 | +100.0% | -3.3% | -0.57 / -0.57 | -3.5% | -4.6% | -0.12 | -2.2% |
| CORE5 / all / ask=0.80-0.95 / steam>=0.04 / spread<=0.05 / next | 109 | 202 | +54.0% | -2.2% | -0.29 / -0.36 | -2.5% | -4.8% | -0.27 | -2.0% |
| CORE5 / all / ask=0.80-0.95 / steam>=0.04 / spread<=0.05 / delay5 | 109 | 202 | +54.0% | -2.2% | -0.29 / -0.36 | -2.5% | -4.8% | -0.27 | -2.0% |
| CORE5 / all / ask=0.80-0.95 / steam>=0.04 / spread<=0.05 / delay15 | 109 | 202 | +54.0% | -2.2% | -0.29 / -0.36 | -2.5% | -4.8% | -0.27 | -2.0% |
| CORE5 / all / ask=0.80-0.95 / steam>=0.05 / spread<=0.03 / contemporaneous | 118 | 118 | +100.0% | -3.8% | -0.54 / -0.53 | -4.0% | -5.8% | +0.11 | -1.9% |
| CORE5 / all / ask=0.80-0.95 / steam>=0.05 / spread<=0.03 / next | 64 | 118 | +54.2% | -2.2% | -0.27 / -0.31 | -2.7% | -4.9% | -0.12 | -1.8% |
| CORE5 / all / ask=0.80-0.95 / steam>=0.05 / spread<=0.03 / delay5 | 64 | 118 | +54.2% | -2.2% | -0.27 / -0.31 | -2.7% | -4.9% | -0.12 | -1.8% |
| CORE5 / all / ask=0.80-0.95 / steam>=0.05 / spread<=0.03 / delay15 | 64 | 118 | +54.2% | -2.2% | -0.27 / -0.31 | -2.7% | -4.9% | -0.12 | -1.8% |
| CORE5 / all / ask=0.80-0.95 / steam>=0.05 / spread<=0.05 / contemporaneous | 125 | 125 | +100.0% | -3.9% | -0.57 / -0.56 | -4.1% | -5.8% | +0.08 | -2.0% |
| CORE5 / all / ask=0.80-0.95 / steam>=0.05 / spread<=0.05 / next | 68 | 125 | +54.4% | -1.4% | -0.18 / -0.21 | -1.8% | -4.9% | -0.12 | -1.8% |
| CORE5 / all / ask=0.80-0.95 / steam>=0.05 / spread<=0.05 / delay5 | 68 | 125 | +54.4% | -1.4% | -0.18 / -0.21 | -1.8% | -4.9% | -0.12 | -1.8% |
| CORE5 / all / ask=0.80-0.95 / steam>=0.05 / spread<=0.05 / delay15 | 68 | 125 | +54.4% | -1.4% | -0.18 / -0.21 | -1.8% | -4.9% | -0.12 | -1.8% |

### Forward period

| Test | Bets | Signals | Fill rate | ROI | t game / date | ROI excl. top | LODO min | CLV (pp) | EV at close |
|---|---|---|---|---|---|---|---|---|---|
| CORE5 / forward / ask=all / steam>=0.02 / spread<=0.03 / contemporaneous | 4310 | 4310 | +100.0% | +11.5% | +1.87 / +1.95 | +11.1% | +8.7% | +0.25 | -4.6% |
| CORE5 / forward / ask=all / steam>=0.02 / spread<=0.03 / next | 2720 | 4310 | +63.1% | +14.6% | +1.82 / +1.74 | +14.0% | +11.0% | +0.07 | -4.8% |
| CORE5 / forward / ask=all / steam>=0.02 / spread<=0.03 / delay5 | 2720 | 4310 | +63.1% | +14.6% | +1.82 / +1.74 | +14.0% | +11.0% | +0.07 | -4.8% |
| CORE5 / forward / ask=all / steam>=0.02 / spread<=0.03 / delay15 | 2718 | 4310 | +63.1% | +14.5% | +1.80 / +1.72 | +13.8% | +10.8% | +0.07 | -4.8% |
| CORE5 / forward / ask=all / steam>=0.02 / spread<=0.05 / contemporaneous | 4376 | 4376 | +100.0% | +11.2% | +1.86 / +1.95 | +10.8% | +8.5% | +0.26 | -4.7% |
| CORE5 / forward / ask=all / steam>=0.02 / spread<=0.05 / next | 2792 | 4376 | +63.8% | +15.2% | +1.91 / +1.85 | +14.6% | +11.6% | +0.13 | -5.0% |
| CORE5 / forward / ask=all / steam>=0.02 / spread<=0.05 / delay5 | 2792 | 4376 | +63.8% | +15.2% | +1.91 / +1.85 | +14.6% | +11.6% | +0.13 | -5.0% |
| CORE5 / forward / ask=all / steam>=0.02 / spread<=0.05 / delay15 | 2792 | 4376 | +63.8% | +15.2% | +1.90 / +1.85 | +14.5% | +11.6% | +0.13 | -5.0% |
| CORE5 / forward / ask=all / steam>=0.03 / spread<=0.03 / contemporaneous | 2711 | 2711 | +100.0% | +11.3% | +1.62 / +1.76 | +10.9% | +8.6% | +0.20 | -4.5% |
| CORE5 / forward / ask=all / steam>=0.03 / spread<=0.03 / next | 1614 | 2711 | +59.5% | +21.1% | +2.25 / +2.40 | +20.3% | +16.7% | -0.07 | -4.8% |
| CORE5 / forward / ask=all / steam>=0.03 / spread<=0.03 / delay5 | 1614 | 2711 | +59.5% | +21.1% | +2.25 / +2.40 | +20.3% | +16.7% | -0.07 | -4.8% |
| CORE5 / forward / ask=all / steam>=0.03 / spread<=0.03 / delay15 | 1614 | 2711 | +59.5% | +21.1% | +2.25 / +2.40 | +20.3% | +16.7% | -0.07 | -4.8% |
| CORE5 / forward / ask=all / steam>=0.03 / spread<=0.05 / contemporaneous | 2751 | 2751 | +100.0% | +11.5% | +1.66 / +1.81 | +11.1% | +8.8% | +0.21 | -4.5% |
| CORE5 / forward / ask=all / steam>=0.03 / spread<=0.05 / next | 1655 | 2751 | +60.2% | +20.9% | +2.27 / +2.43 | +20.2% | +16.7% | -0.02 | -4.9% |
| CORE5 / forward / ask=all / steam>=0.03 / spread<=0.05 / delay5 | 1655 | 2751 | +60.2% | +20.9% | +2.27 / +2.43 | +20.2% | +16.7% | -0.02 | -4.9% |
| CORE5 / forward / ask=all / steam>=0.03 / spread<=0.05 / delay15 | 1655 | 2751 | +60.2% | +20.9% | +2.27 / +2.43 | +20.2% | +16.7% | -0.02 | -4.9% |
| CORE5 / forward / ask=all / steam>=0.04 / spread<=0.03 / contemporaneous | 1688 | 1688 | +100.0% | +9.4% | +1.11 / +1.24 | +8.8% | +6.0% | +0.23 | -4.3% |
| CORE5 / forward / ask=all / steam>=0.04 / spread<=0.03 / next | 948 | 1688 | +56.2% | +25.5% | +2.26 / +2.57 | +24.6% | +19.8% | -0.20 | -4.9% |
| CORE5 / forward / ask=all / steam>=0.04 / spread<=0.03 / delay5 | 948 | 1688 | +56.2% | +25.5% | +2.26 / +2.57 | +24.6% | +19.8% | -0.20 | -4.9% |
| CORE5 / forward / ask=all / steam>=0.04 / spread<=0.03 / delay15 | 948 | 1688 | +56.2% | +25.5% | +2.26 / +2.57 | +24.6% | +19.8% | -0.20 | -4.9% |
| CORE5 / forward / ask=all / steam>=0.04 / spread<=0.05 / contemporaneous | 1717 | 1717 | +100.0% | +9.8% | +1.17 / +1.31 | +9.3% | +6.5% | +0.23 | -4.4% |
| CORE5 / forward / ask=all / steam>=0.04 / spread<=0.05 / next | 975 | 1717 | +56.8% | +25.5% | +2.29 / +2.60 | +24.6% | +19.9% | -0.15 | -5.0% |
| CORE5 / forward / ask=all / steam>=0.04 / spread<=0.05 / delay5 | 975 | 1717 | +56.8% | +25.5% | +2.29 / +2.60 | +24.6% | +19.9% | -0.15 | -5.0% |
| CORE5 / forward / ask=all / steam>=0.04 / spread<=0.05 / delay15 | 975 | 1717 | +56.8% | +25.5% | +2.29 / +2.60 | +24.6% | +19.9% | -0.15 | -5.0% |
| CORE5 / forward / ask=all / steam>=0.05 / spread<=0.03 / contemporaneous | 1022 | 1022 | +100.0% | +1.4% | +0.14 / +0.16 | +0.8% | -3.9% | +0.19 | -4.3% |
| CORE5 / forward / ask=all / steam>=0.05 / spread<=0.03 / next | 558 | 1022 | +54.6% | +17.9% | +1.28 / +1.54 | +16.7% | +11.4% | -0.04 | -4.3% |
| CORE5 / forward / ask=all / steam>=0.05 / spread<=0.03 / delay5 | 558 | 1022 | +54.6% | +17.9% | +1.28 / +1.54 | +16.7% | +11.4% | -0.04 | -4.3% |
| CORE5 / forward / ask=all / steam>=0.05 / spread<=0.03 / delay15 | 558 | 1022 | +54.6% | +17.9% | +1.28 / +1.54 | +16.7% | +11.4% | -0.04 | -4.3% |
| CORE5 / forward / ask=all / steam>=0.05 / spread<=0.05 / contemporaneous | 1034 | 1034 | +100.0% | +1.6% | +0.16 / +0.19 | +1.0% | -3.6% | +0.18 | -4.4% |
| CORE5 / forward / ask=all / steam>=0.05 / spread<=0.05 / next | 568 | 1034 | +54.9% | +18.0% | +1.30 / +1.57 | +16.8% | +11.7% | -0.03 | -4.4% |
| CORE5 / forward / ask=all / steam>=0.05 / spread<=0.05 / delay5 | 568 | 1034 | +54.9% | +18.0% | +1.30 / +1.57 | +16.8% | +11.7% | -0.03 | -4.4% |
| CORE5 / forward / ask=all / steam>=0.05 / spread<=0.05 / delay15 | 568 | 1034 | +54.9% | +18.0% | +1.30 / +1.57 | +16.8% | +11.7% | -0.03 | -4.4% |
| CORE5 / forward / ask=0.05-0.25 / steam>=0.02 / spread<=0.03 / contemporaneous | 691 | 691 | +100.0% | +24.6% | +1.22 / +1.16 | +22.1% | +14.2% | +0.16 | -9.7% |
| CORE5 / forward / ask=0.05-0.25 / steam>=0.02 / spread<=0.03 / next | 413 | 691 | +59.8% | +50.0% | +1.65 / +1.58 | +45.8% | +31.6% | +0.02 | -9.9% |
| CORE5 / forward / ask=0.05-0.25 / steam>=0.02 / spread<=0.03 / delay5 | 413 | 691 | +59.8% | +50.0% | +1.65 / +1.58 | +45.8% | +31.6% | +0.02 | -9.9% |
| CORE5 / forward / ask=0.05-0.25 / steam>=0.02 / spread<=0.03 / delay15 | 412 | 691 | +59.6% | +49.4% | +1.62 / +1.55 | +45.2% | +31.0% | +0.03 | -9.8% |
| CORE5 / forward / ask=0.05-0.25 / steam>=0.02 / spread<=0.05 / contemporaneous | 705 | 705 | +100.0% | +22.7% | +1.14 / +1.11 | +20.3% | +12.5% | +0.18 | -9.9% |
| CORE5 / forward / ask=0.05-0.25 / steam>=0.02 / spread<=0.05 / next | 432 | 705 | +61.3% | +51.3% | +1.73 / +1.69 | +47.3% | +33.9% | +0.11 | -10.0% |
| CORE5 / forward / ask=0.05-0.25 / steam>=0.02 / spread<=0.05 / delay5 | 432 | 705 | +61.3% | +51.3% | +1.73 / +1.69 | +47.3% | +33.9% | +0.11 | -10.0% |
| CORE5 / forward / ask=0.05-0.25 / steam>=0.02 / spread<=0.05 / delay15 | 432 | 705 | +61.3% | +51.3% | +1.73 / +1.69 | +47.3% | +33.8% | +0.11 | -10.0% |
| CORE5 / forward / ask=0.05-0.25 / steam>=0.03 / spread<=0.03 / contemporaneous | 346 | 346 | +100.0% | +11.3% | +0.49 / +0.53 | +8.2% | -3.1% | +0.15 | -9.4% |
| CORE5 / forward / ask=0.05-0.25 / steam>=0.03 / spread<=0.03 / next | 192 | 346 | +55.5% | +47.9% | +1.28 / +1.27 | +41.7% | +21.1% | +0.13 | -8.7% |
| CORE5 / forward / ask=0.05-0.25 / steam>=0.03 / spread<=0.03 / delay5 | 192 | 346 | +55.5% | +47.9% | +1.28 / +1.27 | +41.7% | +21.1% | +0.13 | -8.7% |
| CORE5 / forward / ask=0.05-0.25 / steam>=0.03 / spread<=0.03 / delay15 | 192 | 346 | +55.5% | +47.9% | +1.28 / +1.27 | +41.7% | +21.1% | +0.13 | -8.7% |
| CORE5 / forward / ask=0.05-0.25 / steam>=0.03 / spread<=0.05 / contemporaneous | 351 | 351 | +100.0% | +11.1% | +0.49 / +0.53 | +8.0% | -3.1% | +0.19 | -9.3% |
| CORE5 / forward / ask=0.05-0.25 / steam>=0.03 / spread<=0.05 / next | 199 | 351 | +56.7% | +45.2% | +1.24 / +1.25 | +39.2% | +19.3% | +0.19 | -8.7% |
| CORE5 / forward / ask=0.05-0.25 / steam>=0.03 / spread<=0.05 / delay5 | 199 | 351 | +56.7% | +45.2% | +1.24 / +1.25 | +39.2% | +19.3% | +0.19 | -8.7% |
| CORE5 / forward / ask=0.05-0.25 / steam>=0.03 / spread<=0.05 / delay15 | 199 | 351 | +56.7% | +45.2% | +1.24 / +1.25 | +39.2% | +19.3% | +0.19 | -8.7% |
| CORE5 / forward / ask=0.05-0.25 / steam>=0.04 / spread<=0.03 / contemporaneous | 168 | 168 | +100.0% | +19.0% | +0.57 / +0.62 | +13.5% | -4.8% | +0.14 | -9.2% |
| CORE5 / forward / ask=0.05-0.25 / steam>=0.04 / spread<=0.03 / next | 91 | 168 | +54.2% | +79.3% | +1.47 / +1.48 | +69.7% | +36.0% | +0.29 | -7.6% |
| CORE5 / forward / ask=0.05-0.25 / steam>=0.04 / spread<=0.03 / delay5 | 91 | 168 | +54.2% | +79.3% | +1.47 / +1.48 | +69.7% | +36.0% | +0.29 | -7.6% |
| CORE5 / forward / ask=0.05-0.25 / steam>=0.04 / spread<=0.03 / delay15 | 91 | 168 | +54.2% | +79.3% | +1.47 / +1.48 | +69.7% | +36.0% | +0.29 | -7.6% |
| CORE5 / forward / ask=0.05-0.25 / steam>=0.04 / spread<=0.05 / contemporaneous | 170 | 170 | +100.0% | +20.5% | +0.61 / +0.68 | +15.1% | -2.9% | +0.15 | -9.3% |
| CORE5 / forward / ask=0.05-0.25 / steam>=0.04 / spread<=0.05 / next | 93 | 170 | +54.7% | +80.8% | +1.52 / +1.56 | +71.4% | +38.6% | +0.29 | -7.6% |
| CORE5 / forward / ask=0.05-0.25 / steam>=0.04 / spread<=0.05 / delay5 | 93 | 170 | +54.7% | +80.8% | +1.52 / +1.56 | +71.4% | +38.6% | +0.29 | -7.6% |
| CORE5 / forward / ask=0.05-0.25 / steam>=0.04 / spread<=0.05 / delay15 | 93 | 170 | +54.7% | +80.8% | +1.52 / +1.56 | +71.4% | +38.6% | +0.29 | -7.6% |
| CORE5 / forward / ask=0.05-0.25 / steam>=0.05 / spread<=0.03 / contemporaneous | 99 | 99 | +100.0% | +22.0% | +0.62 / +0.69 | +15.9% | -0.0% | +0.25 | -8.4% |
| CORE5 / forward / ask=0.05-0.25 / steam>=0.05 / spread<=0.03 / next | 51 | 99 | +51.5% | +95.5% | +1.80 / +1.96 | +83.7% | +53.5% | +0.44 | -6.5% |
| CORE5 / forward / ask=0.05-0.25 / steam>=0.05 / spread<=0.03 / delay5 | 51 | 99 | +51.5% | +95.5% | +1.80 / +1.96 | +83.7% | +53.5% | +0.44 | -6.5% |
| CORE5 / forward / ask=0.05-0.25 / steam>=0.05 / spread<=0.03 / delay15 | 51 | 99 | +51.5% | +95.5% | +1.80 / +1.96 | +83.7% | +53.5% | +0.44 | -6.5% |
| CORE5 / forward / ask=0.05-0.25 / steam>=0.05 / spread<=0.05 / contemporaneous | 101 | 101 | +100.0% | +24.5% | +0.70 / +0.78 | +18.5% | +3.1% | +0.25 | -8.5% |
| CORE5 / forward / ask=0.05-0.25 / steam>=0.05 / spread<=0.05 / next | 53 | 101 | +52.5% | +97.5% | +1.88 / +2.10 | +86.2% | +57.5% | +0.44 | -6.5% |
| CORE5 / forward / ask=0.05-0.25 / steam>=0.05 / spread<=0.05 / delay5 | 53 | 101 | +52.5% | +97.5% | +1.88 / +2.10 | +86.2% | +57.5% | +0.44 | -6.5% |
| CORE5 / forward / ask=0.05-0.25 / steam>=0.05 / spread<=0.05 / delay15 | 53 | 101 | +52.5% | +97.5% | +1.88 / +2.10 | +86.2% | +57.5% | +0.44 | -6.5% |
| CORE5 / forward / ask=0.25-0.50 / steam>=0.02 / spread<=0.03 / contemporaneous | 1317 | 1317 | +100.0% | +12.7% | +1.53 / +1.60 | +12.5% | +9.5% | +0.28 | -5.5% |
| CORE5 / forward / ask=0.25-0.50 / steam>=0.02 / spread<=0.03 / next | 844 | 1317 | +64.1% | +12.3% | +1.22 / +1.20 | +11.9% | +7.7% | +0.17 | -5.7% |
| CORE5 / forward / ask=0.25-0.50 / steam>=0.02 / spread<=0.03 / delay5 | 844 | 1317 | +64.1% | +12.3% | +1.22 / +1.20 | +11.9% | +7.7% | +0.17 | -5.7% |
| CORE5 / forward / ask=0.25-0.50 / steam>=0.02 / spread<=0.03 / delay15 | 843 | 1317 | +64.0% | +12.1% | +1.20 / +1.18 | +11.8% | +7.5% | +0.17 | -5.7% |
| CORE5 / forward / ask=0.25-0.50 / steam>=0.02 / spread<=0.05 / contemporaneous | 1333 | 1333 | +100.0% | +13.1% | +1.58 / +1.66 | +12.9% | +10.0% | +0.30 | -5.6% |
| CORE5 / forward / ask=0.25-0.50 / steam>=0.02 / spread<=0.05 / next | 865 | 1333 | +64.9% | +13.4% | +1.32 / +1.29 | +13.0% | +9.0% | +0.26 | -5.8% |
| CORE5 / forward / ask=0.25-0.50 / steam>=0.02 / spread<=0.05 / delay5 | 865 | 1333 | +64.9% | +13.4% | +1.32 / +1.29 | +13.0% | +9.0% | +0.26 | -5.8% |
| CORE5 / forward / ask=0.25-0.50 / steam>=0.02 / spread<=0.05 / delay15 | 865 | 1333 | +64.9% | +13.4% | +1.32 / +1.29 | +13.0% | +9.0% | +0.25 | -5.8% |
| CORE5 / forward / ask=0.25-0.50 / steam>=0.03 / spread<=0.03 / contemporaneous | 871 | 871 | +100.0% | +18.7% | +1.92 / +1.90 | +18.4% | +13.8% | +0.27 | -5.4% |
| CORE5 / forward / ask=0.25-0.50 / steam>=0.03 / spread<=0.03 / next | 525 | 871 | +60.3% | +30.7% | +2.47 / +2.53 | +30.1% | +25.6% | +0.04 | -5.8% |
| CORE5 / forward / ask=0.25-0.50 / steam>=0.03 / spread<=0.03 / delay5 | 525 | 871 | +60.3% | +30.7% | +2.47 / +2.53 | +30.1% | +25.6% | +0.04 | -5.8% |
| CORE5 / forward / ask=0.25-0.50 / steam>=0.03 / spread<=0.03 / delay15 | 525 | 871 | +60.3% | +30.7% | +2.47 / +2.53 | +30.1% | +25.6% | +0.04 | -5.8% |
| CORE5 / forward / ask=0.25-0.50 / steam>=0.03 / spread<=0.05 / contemporaneous | 881 | 881 | +100.0% | +19.2% | +1.99 / +1.95 | +18.9% | +14.4% | +0.28 | -5.4% |
| CORE5 / forward / ask=0.25-0.50 / steam>=0.03 / spread<=0.05 / next | 537 | 881 | +61.0% | +31.1% | +2.53 / +2.59 | +30.5% | +26.2% | +0.07 | -6.0% |
| CORE5 / forward / ask=0.25-0.50 / steam>=0.03 / spread<=0.05 / delay5 | 537 | 881 | +61.0% | +31.1% | +2.53 / +2.59 | +30.5% | +26.2% | +0.07 | -6.0% |
| CORE5 / forward / ask=0.25-0.50 / steam>=0.03 / spread<=0.05 / delay15 | 537 | 881 | +61.0% | +31.1% | +2.53 / +2.59 | +30.5% | +26.2% | +0.07 | -6.0% |
| CORE5 / forward / ask=0.25-0.50 / steam>=0.04 / spread<=0.03 / contemporaneous | 562 | 562 | +100.0% | +13.3% | +1.20 / +1.14 | +12.8% | +6.9% | +0.28 | -5.4% |
| CORE5 / forward / ask=0.25-0.50 / steam>=0.04 / spread<=0.03 / next | 313 | 562 | +55.7% | +30.4% | +2.08 / +2.06 | +29.6% | +24.9% | -0.14 | -6.1% |
| CORE5 / forward / ask=0.25-0.50 / steam>=0.04 / spread<=0.03 / delay5 | 313 | 562 | +55.7% | +30.4% | +2.08 / +2.06 | +29.6% | +24.9% | -0.14 | -6.1% |
| CORE5 / forward / ask=0.25-0.50 / steam>=0.04 / spread<=0.03 / delay15 | 313 | 562 | +55.7% | +30.4% | +2.08 / +2.06 | +29.6% | +24.9% | -0.14 | -6.1% |
| CORE5 / forward / ask=0.25-0.50 / steam>=0.04 / spread<=0.05 / contemporaneous | 570 | 570 | +100.0% | +14.0% | +1.26 / +1.21 | +13.6% | +7.8% | +0.29 | -5.5% |
| CORE5 / forward / ask=0.25-0.50 / steam>=0.04 / spread<=0.05 / next | 322 | 570 | +56.5% | +30.2% | +2.08 / +2.10 | +29.4% | +24.9% | -0.09 | -6.3% |
| CORE5 / forward / ask=0.25-0.50 / steam>=0.04 / spread<=0.05 / delay5 | 322 | 570 | +56.5% | +30.2% | +2.08 / +2.10 | +29.4% | +24.9% | -0.09 | -6.3% |
| CORE5 / forward / ask=0.25-0.50 / steam>=0.04 / spread<=0.05 / delay15 | 322 | 570 | +56.5% | +30.2% | +2.08 / +2.10 | +29.4% | +24.9% | -0.09 | -6.3% |
| CORE5 / forward / ask=0.25-0.50 / steam>=0.05 / spread<=0.03 / contemporaneous | 325 | 325 | +100.0% | -1.5% | -0.11 / -0.11 | -2.4% | -9.7% | +0.26 | -5.4% |
| CORE5 / forward / ask=0.25-0.50 / steam>=0.05 / spread<=0.03 / next | 178 | 325 | +54.8% | +14.9% | +0.76 / +0.80 | +13.4% | +3.8% | +0.10 | -5.6% |
| CORE5 / forward / ask=0.25-0.50 / steam>=0.05 / spread<=0.03 / delay5 | 178 | 325 | +54.8% | +14.9% | +0.76 / +0.80 | +13.4% | +3.8% | +0.10 | -5.6% |
| CORE5 / forward / ask=0.25-0.50 / steam>=0.05 / spread<=0.03 / delay15 | 178 | 325 | +54.8% | +14.9% | +0.76 / +0.80 | +13.4% | +3.8% | +0.10 | -5.6% |
| CORE5 / forward / ask=0.25-0.50 / steam>=0.05 / spread<=0.05 / contemporaneous | 325 | 325 | +100.0% | -1.5% | -0.11 / -0.11 | -2.4% | -9.7% | +0.26 | -5.5% |
| CORE5 / forward / ask=0.25-0.50 / steam>=0.05 / spread<=0.05 / next | 179 | 325 | +55.1% | +14.3% | +0.74 / +0.78 | +12.8% | +3.8% | +0.06 | -5.8% |
| CORE5 / forward / ask=0.25-0.50 / steam>=0.05 / spread<=0.05 / delay5 | 179 | 325 | +55.1% | +14.3% | +0.74 / +0.78 | +12.8% | +3.8% | +0.06 | -5.8% |
| CORE5 / forward / ask=0.25-0.50 / steam>=0.05 / spread<=0.05 / delay15 | 179 | 325 | +55.1% | +14.3% | +0.74 / +0.78 | +12.8% | +3.8% | +0.06 | -5.8% |
| CORE5 / forward / ask=0.50-0.80 / steam>=0.02 / spread<=0.03 / contemporaneous | 1706 | 1706 | +100.0% | +9.0% | +2.09 / +2.84 | +8.9% | +7.9% | +0.35 | -3.1% |
| CORE5 / forward / ask=0.50-0.80 / steam>=0.02 / spread<=0.03 / next | 1097 | 1706 | +64.3% | +7.9% | +1.56 / +1.77 | +7.8% | +6.2% | +0.13 | -3.4% |
| CORE5 / forward / ask=0.50-0.80 / steam>=0.02 / spread<=0.03 / delay5 | 1097 | 1706 | +64.3% | +7.9% | +1.56 / +1.77 | +7.8% | +6.2% | +0.13 | -3.4% |
| CORE5 / forward / ask=0.50-0.80 / steam>=0.02 / spread<=0.03 / delay15 | 1097 | 1706 | +64.3% | +7.9% | +1.56 / +1.77 | +7.8% | +6.2% | +0.12 | -3.4% |
| CORE5 / forward / ask=0.50-0.80 / steam>=0.02 / spread<=0.05 / contemporaneous | 1725 | 1725 | +100.0% | +9.0% | +2.10 / +2.91 | +8.9% | +7.8% | +0.35 | -3.1% |
| CORE5 / forward / ask=0.50-0.80 / steam>=0.02 / spread<=0.05 / next | 1112 | 1725 | +64.5% | +8.1% | +1.60 / +1.88 | +8.0% | +6.3% | +0.15 | -3.5% |
| CORE5 / forward / ask=0.50-0.80 / steam>=0.02 / spread<=0.05 / delay5 | 1112 | 1725 | +64.5% | +8.1% | +1.60 / +1.88 | +8.0% | +6.3% | +0.15 | -3.5% |
| CORE5 / forward / ask=0.50-0.80 / steam>=0.02 / spread<=0.05 / delay15 | 1112 | 1725 | +64.5% | +8.1% | +1.60 / +1.88 | +8.0% | +6.3% | +0.15 | -3.5% |
| CORE5 / forward / ask=0.50-0.80 / steam>=0.03 / spread<=0.03 / contemporaneous | 1182 | 1182 | +100.0% | +9.4% | +1.81 / +2.40 | +9.3% | +8.1% | +0.24 | -3.2% |
| CORE5 / forward / ask=0.50-0.80 / steam>=0.03 / spread<=0.03 / next | 720 | 1182 | +60.9% | +12.5% | +2.03 / +2.87 | +12.3% | +10.5% | -0.13 | -3.8% |
| CORE5 / forward / ask=0.50-0.80 / steam>=0.03 / spread<=0.03 / delay5 | 720 | 1182 | +60.9% | +12.5% | +2.03 / +2.87 | +12.3% | +10.5% | -0.13 | -3.8% |
| CORE5 / forward / ask=0.50-0.80 / steam>=0.03 / spread<=0.03 / delay15 | 720 | 1182 | +60.9% | +12.5% | +2.03 / +2.87 | +12.3% | +10.5% | -0.13 | -3.8% |
| CORE5 / forward / ask=0.50-0.80 / steam>=0.03 / spread<=0.05 / contemporaneous | 1195 | 1195 | +100.0% | +9.6% | +1.85 / +2.44 | +9.5% | +8.2% | +0.23 | -3.3% |
| CORE5 / forward / ask=0.50-0.80 / steam>=0.03 / spread<=0.05 / next | 731 | 1195 | +61.2% | +12.7% | +2.09 / +2.92 | +12.6% | +10.7% | -0.08 | -3.8% |
| CORE5 / forward / ask=0.50-0.80 / steam>=0.03 / spread<=0.05 / delay5 | 731 | 1195 | +61.2% | +12.7% | +2.09 / +2.92 | +12.6% | +10.7% | -0.08 | -3.8% |
| CORE5 / forward / ask=0.50-0.80 / steam>=0.03 / spread<=0.05 / delay15 | 731 | 1195 | +61.2% | +12.7% | +2.09 / +2.92 | +12.6% | +10.7% | -0.08 | -3.8% |
| CORE5 / forward / ask=0.50-0.80 / steam>=0.04 / spread<=0.03 / contemporaneous | 796 | 796 | +100.0% | +7.3% | +1.14 / +1.62 | +7.2% | +5.2% | +0.30 | -3.2% |
| CORE5 / forward / ask=0.50-0.80 / steam>=0.04 / spread<=0.03 / next | 448 | 796 | +56.3% | +17.3% | +2.30 / +3.24 | +17.0% | +15.3% | -0.34 | -4.1% |
| CORE5 / forward / ask=0.50-0.80 / steam>=0.04 / spread<=0.03 / delay5 | 448 | 796 | +56.3% | +17.3% | +2.30 / +3.24 | +17.0% | +15.3% | -0.34 | -4.1% |
| CORE5 / forward / ask=0.50-0.80 / steam>=0.04 / spread<=0.03 / delay15 | 448 | 796 | +56.3% | +17.3% | +2.30 / +3.24 | +17.0% | +15.3% | -0.34 | -4.1% |
| CORE5 / forward / ask=0.50-0.80 / steam>=0.04 / spread<=0.05 / contemporaneous | 806 | 806 | +100.0% | +7.5% | +1.18 / +1.67 | +7.4% | +5.5% | +0.29 | -3.2% |
| CORE5 / forward / ask=0.50-0.80 / steam>=0.04 / spread<=0.05 / next | 456 | 806 | +56.6% | +17.3% | +2.33 / +3.26 | +17.1% | +15.4% | -0.28 | -4.1% |
| CORE5 / forward / ask=0.50-0.80 / steam>=0.04 / spread<=0.05 / delay5 | 456 | 806 | +56.6% | +17.3% | +2.33 / +3.26 | +17.1% | +15.4% | -0.28 | -4.1% |
| CORE5 / forward / ask=0.50-0.80 / steam>=0.04 / spread<=0.05 / delay15 | 456 | 806 | +56.6% | +17.3% | +2.33 / +3.26 | +17.1% | +15.4% | -0.28 | -4.1% |
| CORE5 / forward / ask=0.50-0.80 / steam>=0.05 / spread<=0.03 / contemporaneous | 494 | 494 | +100.0% | -0.2% | -0.03 / -0.04 | -0.4% | -2.5% | +0.14 | -3.4% |
| CORE5 / forward / ask=0.50-0.80 / steam>=0.05 / spread<=0.03 / next | 266 | 494 | +53.8% | +9.4% | +0.92 / +1.26 | +9.1% | +6.5% | -0.21 | -3.8% |
| CORE5 / forward / ask=0.50-0.80 / steam>=0.05 / spread<=0.03 / delay5 | 266 | 494 | +53.8% | +9.4% | +0.92 / +1.26 | +9.1% | +6.5% | -0.21 | -3.8% |
| CORE5 / forward / ask=0.50-0.80 / steam>=0.05 / spread<=0.03 / delay15 | 266 | 494 | +53.8% | +9.4% | +0.92 / +1.26 | +9.1% | +6.5% | -0.21 | -3.8% |
| CORE5 / forward / ask=0.50-0.80 / steam>=0.05 / spread<=0.05 / contemporaneous | 497 | 497 | +100.0% | -0.2% | -0.03 / -0.04 | -0.4% | -2.6% | +0.13 | -3.5% |
| CORE5 / forward / ask=0.50-0.80 / steam>=0.05 / spread<=0.05 / next | 269 | 497 | +54.1% | +9.3% | +0.91 / +1.24 | +9.0% | +6.4% | -0.18 | -3.8% |
| CORE5 / forward / ask=0.50-0.80 / steam>=0.05 / spread<=0.05 / delay5 | 269 | 497 | +54.1% | +9.3% | +0.91 / +1.24 | +9.0% | +6.4% | -0.18 | -3.8% |
| CORE5 / forward / ask=0.50-0.80 / steam>=0.05 / spread<=0.05 / delay15 | 269 | 497 | +54.1% | +9.3% | +0.91 / +1.24 | +9.0% | +6.4% | -0.18 | -3.8% |
| CORE5 / forward / ask=0.80-0.95 / steam>=0.02 / spread<=0.03 / contemporaneous | 690 | 690 | +100.0% | +3.3% | +1.25 / +1.44 | +3.2% | +2.3% | -0.02 | -1.9% |
| CORE5 / forward / ask=0.80-0.95 / steam>=0.02 / spread<=0.03 / next | 396 | 690 | +57.4% | +3.9% | +1.08 / +1.36 | +3.8% | +2.9% | -0.28 | -2.2% |
| CORE5 / forward / ask=0.80-0.95 / steam>=0.02 / spread<=0.03 / delay5 | 396 | 690 | +57.4% | +3.9% | +1.08 / +1.36 | +3.8% | +2.9% | -0.28 | -2.2% |
| CORE5 / forward / ask=0.80-0.95 / steam>=0.02 / spread<=0.03 / delay15 | 396 | 690 | +57.4% | +3.9% | +1.08 / +1.36 | +3.8% | +2.9% | -0.28 | -2.2% |
| CORE5 / forward / ask=0.80-0.95 / steam>=0.02 / spread<=0.05 / contemporaneous | 712 | 712 | +100.0% | +3.4% | +1.32 / +1.53 | +3.3% | +2.5% | +0.02 | -2.0% |
| CORE5 / forward / ask=0.80-0.95 / steam>=0.02 / spread<=0.05 / next | 419 | 712 | +58.8% | +4.2% | +1.20 / +1.47 | +4.1% | +3.3% | -0.15 | -2.2% |
| CORE5 / forward / ask=0.80-0.95 / steam>=0.02 / spread<=0.05 / delay5 | 419 | 712 | +58.8% | +4.2% | +1.20 / +1.47 | +4.1% | +3.3% | -0.15 | -2.2% |
| CORE5 / forward / ask=0.80-0.95 / steam>=0.02 / spread<=0.05 / delay15 | 419 | 712 | +58.8% | +4.2% | +1.20 / +1.47 | +4.1% | +3.3% | -0.15 | -2.2% |
| CORE5 / forward / ask=0.80-0.95 / steam>=0.03 / spread<=0.03 / contemporaneous | 369 | 369 | +100.0% | +1.6% | +0.39 / +0.42 | +1.5% | +0.6% | -0.10 | -2.1% |
| CORE5 / forward / ask=0.80-0.95 / steam>=0.03 / spread<=0.03 / next | 193 | 369 | +52.3% | +1.7% | +0.31 / +0.39 | +1.6% | +0.8% | -0.37 | -2.2% |
| CORE5 / forward / ask=0.80-0.95 / steam>=0.03 / spread<=0.03 / delay5 | 193 | 369 | +52.3% | +1.7% | +0.31 / +0.39 | +1.6% | +0.8% | -0.37 | -2.2% |
| CORE5 / forward / ask=0.80-0.95 / steam>=0.03 / spread<=0.03 / delay15 | 193 | 369 | +52.3% | +1.7% | +0.31 / +0.39 | +1.6% | +0.8% | -0.37 | -2.2% |
| CORE5 / forward / ask=0.80-0.95 / steam>=0.03 / spread<=0.05 / contemporaneous | 382 | 382 | +100.0% | +1.6% | +0.41 / +0.45 | +1.6% | +0.8% | -0.07 | -2.1% |
| CORE5 / forward / ask=0.80-0.95 / steam>=0.03 / spread<=0.05 / next | 206 | 382 | +53.9% | +1.9% | +0.35 / +0.43 | +1.8% | +0.9% | -0.26 | -2.2% |
| CORE5 / forward / ask=0.80-0.95 / steam>=0.03 / spread<=0.05 / delay5 | 206 | 382 | +53.9% | +1.9% | +0.35 / +0.43 | +1.8% | +0.9% | -0.26 | -2.2% |
| CORE5 / forward / ask=0.80-0.95 / steam>=0.03 / spread<=0.05 / delay15 | 206 | 382 | +53.9% | +1.9% | +0.35 / +0.43 | +1.8% | +0.9% | -0.26 | -2.2% |
| CORE5 / forward / ask=0.80-0.95 / steam>=0.04 / spread<=0.03 / contemporaneous | 188 | 188 | +100.0% | -3.4% | -0.54 / -0.55 | -3.5% | -4.8% | -0.15 | -2.1% |
| CORE5 / forward / ask=0.80-0.95 / steam>=0.04 / spread<=0.03 / next | 101 | 188 | +53.7% | -2.3% | -0.31 / -0.40 | -2.6% | -4.2% | -0.33 | -2.1% |
| CORE5 / forward / ask=0.80-0.95 / steam>=0.04 / spread<=0.03 / delay5 | 101 | 188 | +53.7% | -2.3% | -0.31 / -0.40 | -2.6% | -4.2% | -0.33 | -2.1% |
| CORE5 / forward / ask=0.80-0.95 / steam>=0.04 / spread<=0.03 / delay15 | 101 | 188 | +53.7% | -2.3% | -0.31 / -0.40 | -2.6% | -4.2% | -0.33 | -2.1% |
| CORE5 / forward / ask=0.80-0.95 / steam>=0.04 / spread<=0.05 / contemporaneous | 197 | 197 | +100.0% | -3.3% | -0.55 / -0.55 | -3.4% | -4.6% | -0.12 | -2.2% |
| CORE5 / forward / ask=0.80-0.95 / steam>=0.04 / spread<=0.05 / next | 109 | 197 | +55.3% | -2.2% | -0.29 / -0.36 | -2.5% | -4.8% | -0.27 | -2.0% |
| CORE5 / forward / ask=0.80-0.95 / steam>=0.04 / spread<=0.05 / delay5 | 109 | 197 | +55.3% | -2.2% | -0.29 / -0.36 | -2.5% | -4.8% | -0.27 | -2.0% |
| CORE5 / forward / ask=0.80-0.95 / steam>=0.04 / spread<=0.05 / delay15 | 109 | 197 | +55.3% | -2.2% | -0.29 / -0.36 | -2.5% | -4.8% | -0.27 | -2.0% |
| CORE5 / forward / ask=0.80-0.95 / steam>=0.05 / spread<=0.03 / contemporaneous | 118 | 118 | +100.0% | -3.8% | -0.54 / -0.53 | -4.0% | -5.8% | +0.11 | -1.9% |
| CORE5 / forward / ask=0.80-0.95 / steam>=0.05 / spread<=0.03 / next | 64 | 118 | +54.2% | -2.2% | -0.27 / -0.31 | -2.7% | -4.9% | -0.12 | -1.8% |
| CORE5 / forward / ask=0.80-0.95 / steam>=0.05 / spread<=0.03 / delay5 | 64 | 118 | +54.2% | -2.2% | -0.27 / -0.31 | -2.7% | -4.9% | -0.12 | -1.8% |
| CORE5 / forward / ask=0.80-0.95 / steam>=0.05 / spread<=0.03 / delay15 | 64 | 118 | +54.2% | -2.2% | -0.27 / -0.31 | -2.7% | -4.9% | -0.12 | -1.8% |
| CORE5 / forward / ask=0.80-0.95 / steam>=0.05 / spread<=0.05 / contemporaneous | 125 | 125 | +100.0% | -3.9% | -0.57 / -0.56 | -4.1% | -5.8% | +0.08 | -2.0% |
| CORE5 / forward / ask=0.80-0.95 / steam>=0.05 / spread<=0.05 / next | 68 | 125 | +54.4% | -1.4% | -0.18 / -0.21 | -1.8% | -4.9% | -0.12 | -1.8% |
| CORE5 / forward / ask=0.80-0.95 / steam>=0.05 / spread<=0.05 / delay5 | 68 | 125 | +54.4% | -1.4% | -0.18 / -0.21 | -1.8% | -4.9% | -0.12 | -1.8% |
| CORE5 / forward / ask=0.80-0.95 / steam>=0.05 / spread<=0.05 / delay15 | 68 | 125 | +54.4% | -1.4% | -0.18 / -0.21 | -1.8% | -4.9% | -0.12 | -1.8% |

### NBA

| Test | Bets | Signals | Fill rate | ROI | t game / date | ROI excl. top | LODO min | CLV (pp) | EV at close |
|---|---|---|---|---|---|---|---|---|---|
| NBA / all / ask=all / steam>=0.02 / spread<=0.03 / contemporaneous | 3285 | 3285 | +100.0% | +16.3% | +2.12 / +2.22 | +15.7% | +12.9% | +0.31 | -4.6% |
| NBA / all / ask=all / steam>=0.02 / spread<=0.03 / next | 2026 | 3285 | +61.7% | +21.2% | +2.09 / +2.16 | +20.3% | +16.5% | +0.11 | -5.2% |
| NBA / all / ask=all / steam>=0.02 / spread<=0.05 / contemporaneous | 3351 | 3351 | +100.0% | +15.8% | +2.10 / +2.22 | +15.3% | +12.5% | +0.33 | -4.7% |
| NBA / all / ask=all / steam>=0.02 / spread<=0.05 / next | 2097 | 3351 | +62.6% | +21.7% | +2.18 / +2.29 | +20.9% | +17.2% | +0.22 | -5.3% |
| NBA / all / ask=all / steam>=0.03 / spread<=0.03 / contemporaneous | 2003 | 2003 | +100.0% | +16.8% | +1.88 / +2.04 | +16.3% | +13.4% | +0.22 | -4.5% |
| NBA / all / ask=all / steam>=0.03 / spread<=0.03 / next | 1179 | 2003 | +58.9% | +30.4% | +2.55 / +2.94 | +29.4% | +24.8% | -0.18 | -5.4% |
| NBA / all / ask=all / steam>=0.03 / spread<=0.05 / contemporaneous | 2043 | 2043 | +100.0% | +17.0% | +1.92 / +2.09 | +16.5% | +13.7% | +0.23 | -4.6% |
| NBA / all / ask=all / steam>=0.03 / spread<=0.05 / next | 1220 | 2043 | +59.7% | +29.9% | +2.57 / +2.96 | +28.9% | +24.5% | -0.08 | -5.5% |
| NBA / all / ask=all / steam>=0.04 / spread<=0.03 / contemporaneous | 1230 | 1230 | +100.0% | +10.9% | +1.01 / +1.20 | +10.1% | +6.2% | +0.19 | -4.5% |
| NBA / all / ask=all / steam>=0.04 / spread<=0.03 / next | 669 | 1230 | +54.4% | +32.5% | +2.23 / +2.63 | +31.1% | +24.6% | -0.57 | -6.1% |
| NBA / all / ask=all / steam>=0.04 / spread<=0.05 / contemporaneous | 1259 | 1259 | +100.0% | +11.5% | +1.07 / +1.27 | +10.7% | +6.9% | +0.19 | -4.6% |
| NBA / all / ask=all / steam>=0.04 / spread<=0.05 / next | 696 | 1259 | +55.3% | +32.2% | +2.26 / +2.65 | +30.9% | +24.6% | -0.42 | -6.1% |
| NBA / all / ask=all / steam>=0.05 / spread<=0.03 / contemporaneous | 707 | 707 | +100.0% | +0.0% | +0.00 / +0.00 | -0.9% | -5.4% | +0.09 | -4.7% |
| NBA / all / ask=all / steam>=0.05 / spread<=0.03 / next | 348 | 707 | +49.2% | +20.3% | +1.05 / +1.23 | +18.3% | +9.8% | -0.23 | -5.5% |
| NBA / all / ask=all / steam>=0.05 / spread<=0.05 / contemporaneous | 719 | 719 | +100.0% | +0.4% | +0.03 / +0.03 | -0.5% | -5.0% | +0.08 | -4.8% |
| NBA / all / ask=all / steam>=0.05 / spread<=0.05 / next | 358 | 719 | +49.8% | +20.4% | +1.07 / +1.25 | +18.5% | +10.2% | -0.21 | -5.6% |
| NBA / all / ask=all / steam>=0.02 / spread<=0.05 / delay5 | 2097 | 3351 | +62.6% | +21.7% | +2.18 / +2.29 | +20.9% | +17.2% | +0.22 | -5.3% |
| NBA / all / ask=all / steam>=0.02 / spread<=0.05 / delay15 | 2097 | 3351 | +62.6% | +21.7% | +2.18 / +2.29 | +20.9% | +17.2% | +0.21 | -5.3% |
| NBA / all / ask=0.05-0.25 / steam>=0.02 / spread<=0.03 / contemporaneous | 513 | 513 | +100.0% | +41.9% | +1.62 / +1.57 | +38.5% | +27.9% | +0.16 | -10.0% |
| NBA / all / ask=0.05-0.25 / steam>=0.02 / spread<=0.03 / next | 290 | 513 | +56.5% | +76.2% | +1.87 / +1.90 | +70.4% | +51.2% | -0.16 | -11.9% |
| NBA / all / ask=0.05-0.25 / steam>=0.02 / spread<=0.05 / contemporaneous | 527 | 527 | +100.0% | +38.9% | +1.53 / +1.51 | +35.6% | +25.1% | +0.19 | -10.2% |
| NBA / all / ask=0.05-0.25 / steam>=0.02 / spread<=0.05 / next | 309 | 527 | +58.6% | +76.5% | +1.95 / +2.03 | +71.0% | +53.1% | +0.04 | -11.9% |
| NBA / all / ask=0.05-0.25 / steam>=0.03 / spread<=0.03 / contemporaneous | 239 | 239 | +100.0% | +30.9% | +0.98 / +1.10 | +26.5% | +10.2% | +0.07 | -10.3% |
| NBA / all / ask=0.05-0.25 / steam>=0.03 / spread<=0.03 / next | 120 | 239 | +50.2% | +92.0% | +1.69 / +1.80 | +82.3% | +51.4% | -0.24 | -11.5% |
| NBA / all / ask=0.05-0.25 / steam>=0.03 / spread<=0.05 / contemporaneous | 244 | 244 | +100.0% | +30.3% | +0.98 / +1.11 | +26.0% | +10.0% | +0.13 | -10.1% |
| NBA / all / ask=0.05-0.25 / steam>=0.03 / spread<=0.05 / next | 127 | 244 | +52.0% | +85.3% | +1.63 / +1.76 | +76.2% | +46.6% | +0.00 | -11.2% |
| NBA / all / ask=0.05-0.25 / steam>=0.04 / spread<=0.03 / contemporaneous | 102 | 102 | +100.0% | +44.5% | +0.89 / +0.96 | +35.6% | +5.0% | -0.01 | -10.5% |
| NBA / all / ask=0.05-0.25 / steam>=0.04 / spread<=0.03 / next | 48 | 102 | +47.1% | +149.0% | +1.67 / +1.73 | +132.1% | +72.2% | +0.05 | -10.7% |
| NBA / all / ask=0.05-0.25 / steam>=0.04 / spread<=0.05 / contemporaneous | 104 | 104 | +100.0% | +46.5% | +0.94 / +1.01 | +37.8% | +7.9% | +0.00 | -10.6% |
| NBA / all / ask=0.05-0.25 / steam>=0.04 / spread<=0.05 / next | 50 | 104 | +48.1% | +149.0% | +1.73 / +1.82 | +132.8% | +75.8% | +0.05 | -10.7% |
| NBA / all / ask=0.05-0.25 / steam>=0.05 / spread<=0.03 / contemporaneous | 51 | 51 | +100.0% | +51.5% | +0.92 / +0.98 | +40.1% | +7.6% | +0.05 | -10.3% |
| NBA / all / ask=0.05-0.25 / steam>=0.05 / spread<=0.03 / next | 22 | 51 | +43.1% | +154.9% | +1.53 / +1.48 | +129.7% | +58.8% | +0.25 | -9.2% |
| NBA / all / ask=0.05-0.25 / steam>=0.05 / spread<=0.05 / contemporaneous | 53 | 53 | +100.0% | +55.2% | +1.01 / +1.07 | +44.2% | +13.5% | +0.06 | -10.5% |
| NBA / all / ask=0.05-0.25 / steam>=0.05 / spread<=0.05 / next | 24 | 53 | +45.3% | +154.4% | +1.63 / +1.62 | +131.3% | +68.3% | +0.25 | -9.2% |
| NBA / all / ask=0.05-0.25 / steam>=0.02 / spread<=0.05 / delay5 | 309 | 527 | +58.6% | +76.5% | +1.95 / +2.03 | +71.0% | +53.1% | +0.04 | -11.9% |
| NBA / all / ask=0.05-0.25 / steam>=0.02 / spread<=0.05 / delay15 | 309 | 527 | +58.6% | +76.5% | +1.95 / +2.03 | +70.9% | +53.1% | +0.04 | -11.9% |
| NBA / all / ask=0.25-0.50 / steam>=0.02 / spread<=0.03 / contemporaneous | 1032 | 1032 | +100.0% | +20.2% | +2.02 / +2.09 | +19.9% | +16.5% | +0.36 | -5.4% |
| NBA / all / ask=0.25-0.50 / steam>=0.02 / spread<=0.03 / next | 650 | 1032 | +63.0% | +20.4% | +1.69 / +1.76 | +20.0% | +15.7% | +0.20 | -6.0% |
| NBA / all / ask=0.25-0.50 / steam>=0.02 / spread<=0.05 / contemporaneous | 1048 | 1048 | +100.0% | +20.7% | +2.07 / +2.13 | +20.4% | +17.0% | +0.39 | -5.5% |
| NBA / all / ask=0.25-0.50 / steam>=0.02 / spread<=0.05 / next | 670 | 1048 | +63.9% | +21.8% | +1.80 / +1.85 | +21.3% | +16.5% | +0.33 | -6.1% |
| NBA / all / ask=0.25-0.50 / steam>=0.03 / spread<=0.03 / contemporaneous | 669 | 669 | +100.0% | +29.0% | +2.46 / +2.40 | +28.6% | +23.3% | +0.31 | -5.4% |
| NBA / all / ask=0.25-0.50 / steam>=0.03 / spread<=0.03 / next | 404 | 669 | +60.4% | +42.1% | +2.87 / +3.22 | +41.4% | +36.2% | -0.08 | -6.4% |
| NBA / all / ask=0.25-0.50 / steam>=0.03 / spread<=0.05 / contemporaneous | 679 | 679 | +100.0% | +29.5% | +2.52 / +2.46 | +29.2% | +24.0% | +0.32 | -5.5% |
| NBA / all / ask=0.25-0.50 / steam>=0.03 / spread<=0.05 / next | 416 | 679 | +61.3% | +42.3% | +2.95 / +3.27 | +41.6% | +36.5% | -0.01 | -6.7% |
| NBA / all / ask=0.25-0.50 / steam>=0.04 / spread<=0.03 / contemporaneous | 434 | 434 | +100.0% | +17.8% | +1.34 / +1.34 | +17.2% | +9.7% | +0.26 | -5.5% |
| NBA / all / ask=0.25-0.50 / steam>=0.04 / spread<=0.03 / next | 243 | 434 | +56.0% | +37.7% | +2.22 / +2.43 | +36.7% | +31.0% | -0.47 | -7.2% |
| NBA / all / ask=0.25-0.50 / steam>=0.04 / spread<=0.05 / contemporaneous | 442 | 442 | +100.0% | +18.7% | +1.40 / +1.41 | +18.1% | +10.8% | +0.27 | -5.6% |
| NBA / all / ask=0.25-0.50 / steam>=0.04 / spread<=0.05 / next | 252 | 442 | +57.0% | +37.2% | +2.21 / +2.43 | +36.2% | +30.7% | -0.34 | -7.4% |
| NBA / all / ask=0.25-0.50 / steam>=0.05 / spread<=0.03 / contemporaneous | 244 | 244 | +100.0% | +0.6% | +0.04 / +0.04 | -0.5% | -10.3% | +0.19 | -5.7% |
| NBA / all / ask=0.25-0.50 / steam>=0.05 / spread<=0.03 / next | 126 | 244 | +51.6% | +19.3% | +0.81 / +0.90 | +17.2% | +6.0% | -0.14 | -6.7% |
| NBA / all / ask=0.25-0.50 / steam>=0.05 / spread<=0.05 / contemporaneous | 244 | 244 | +100.0% | +0.6% | +0.04 / +0.04 | -0.5% | -10.3% | +0.19 | -5.7% |
| NBA / all / ask=0.25-0.50 / steam>=0.05 / spread<=0.05 / next | 127 | 244 | +52.0% | +18.3% | +0.78 / +0.86 | +16.2% | +5.0% | -0.23 | -7.1% |
| NBA / all / ask=0.25-0.50 / steam>=0.02 / spread<=0.05 / delay5 | 670 | 1048 | +63.9% | +21.8% | +1.80 / +1.85 | +21.3% | +16.5% | +0.33 | -6.1% |
| NBA / all / ask=0.25-0.50 / steam>=0.02 / spread<=0.05 / delay15 | 670 | 1048 | +63.9% | +21.8% | +1.80 / +1.85 | +21.3% | +16.5% | +0.33 | -6.1% |
| NBA / all / ask=0.50-0.80 / steam>=0.02 / spread<=0.03 / contemporaneous | 1302 | 1302 | +100.0% | +9.2% | +1.77 / +2.58 | +9.2% | +8.0% | +0.44 | -3.0% |
| NBA / all / ask=0.50-0.80 / steam>=0.02 / spread<=0.03 / next | 818 | 1302 | +62.8% | +9.8% | +1.61 / +2.04 | +9.7% | +8.0% | +0.27 | -3.4% |
| NBA / all / ask=0.50-0.80 / steam>=0.02 / spread<=0.05 / contemporaneous | 1321 | 1321 | +100.0% | +9.3% | +1.79 / +2.63 | +9.2% | +8.0% | +0.44 | -3.1% |
| NBA / all / ask=0.50-0.80 / steam>=0.02 / spread<=0.05 / next | 833 | 1321 | +63.1% | +10.0% | +1.65 / +2.13 | +9.9% | +8.1% | +0.30 | -3.6% |
| NBA / all / ask=0.50-0.80 / steam>=0.03 / spread<=0.03 / contemporaneous | 880 | 880 | +100.0% | +9.7% | +1.51 / +1.96 | +9.7% | +8.1% | +0.29 | -3.2% |
| NBA / all / ask=0.50-0.80 / steam>=0.03 / spread<=0.03 / next | 530 | 880 | +60.2% | +16.4% | +2.20 / +3.23 | +16.2% | +14.1% | -0.15 | -4.1% |
| NBA / all / ask=0.50-0.80 / steam>=0.03 / spread<=0.05 / contemporaneous | 893 | 893 | +100.0% | +10.0% | +1.56 / +2.02 | +9.9% | +8.2% | +0.28 | -3.3% |
| NBA / all / ask=0.50-0.80 / steam>=0.03 / spread<=0.05 / next | 541 | 893 | +60.6% | +16.6% | +2.27 / +3.29 | +16.5% | +14.3% | -0.06 | -4.0% |
| NBA / all / ask=0.50-0.80 / steam>=0.04 / spread<=0.03 / contemporaneous | 582 | 582 | +100.0% | +3.9% | +0.48 / +0.78 | +3.8% | +1.8% | +0.26 | -3.3% |
| NBA / all / ask=0.50-0.80 / steam>=0.04 / spread<=0.03 / next | 322 | 582 | +55.3% | +18.5% | +2.06 / +2.83 | +18.2% | +16.2% | -0.73 | -5.1% |
| NBA / all / ask=0.50-0.80 / steam>=0.04 / spread<=0.05 / contemporaneous | 592 | 592 | +100.0% | +4.2% | +0.52 / +0.84 | +4.1% | +2.2% | +0.25 | -3.4% |
| NBA / all / ask=0.50-0.80 / steam>=0.04 / spread<=0.05 / next | 330 | 592 | +55.7% | +18.5% | +2.09 / +2.85 | +18.2% | +16.3% | -0.56 | -5.0% |
| NBA / all / ask=0.50-0.80 / steam>=0.05 / spread<=0.03 / contemporaneous | 344 | 344 | +100.0% | -6.2% | -0.60 / -0.98 | -6.5% | -9.9% | +0.03 | -3.7% |
| NBA / all / ask=0.50-0.80 / steam>=0.05 / spread<=0.03 / next | 166 | 344 | +48.3% | +8.9% | +0.67 / +0.90 | +8.3% | +4.9% | -0.44 | -4.7% |
| NBA / all / ask=0.50-0.80 / steam>=0.05 / spread<=0.05 / contemporaneous | 347 | 347 | +100.0% | -6.2% | -0.60 / -0.99 | -6.5% | -9.8% | +0.02 | -3.8% |
| NBA / all / ask=0.50-0.80 / steam>=0.05 / spread<=0.05 / next | 169 | 347 | +48.7% | +8.8% | +0.66 / +0.88 | +8.2% | +4.8% | -0.33 | -4.6% |
| NBA / all / ask=0.50-0.80 / steam>=0.02 / spread<=0.05 / delay5 | 833 | 1321 | +63.1% | +10.0% | +1.65 / +2.13 | +9.9% | +8.1% | +0.30 | -3.6% |
| NBA / all / ask=0.50-0.80 / steam>=0.02 / spread<=0.05 / delay15 | 833 | 1321 | +63.1% | +10.0% | +1.65 / +2.13 | +9.9% | +8.1% | +0.30 | -3.6% |
| NBA / all / ask=0.80-0.95 / steam>=0.02 / spread<=0.03 / contemporaneous | 515 | 515 | +100.0% | +2.3% | +0.68 / +0.82 | +2.2% | +1.5% | -0.01 | -2.0% |
| NBA / all / ask=0.80-0.95 / steam>=0.02 / spread<=0.03 / next | 289 | 515 | +56.1% | +3.3% | +0.71 / +0.90 | +3.2% | +2.2% | -0.41 | -2.6% |
| NBA / all / ask=0.80-0.95 / steam>=0.02 / spread<=0.05 / contemporaneous | 537 | 537 | +100.0% | +2.5% | +0.77 / +0.91 | +2.4% | +1.8% | +0.03 | -2.0% |
| NBA / all / ask=0.80-0.95 / steam>=0.02 / spread<=0.05 / next | 312 | 537 | +58.1% | +3.7% | +0.84 / +1.02 | +3.6% | +2.7% | -0.15 | -2.5% |
| NBA / all / ask=0.80-0.95 / steam>=0.03 / spread<=0.03 / contemporaneous | 261 | 261 | +100.0% | -0.7% | -0.13 / -0.14 | -0.8% | -2.2% | -0.16 | -2.2% |
| NBA / all / ask=0.80-0.95 / steam>=0.03 / spread<=0.03 / next | 136 | 261 | +52.1% | -0.7% | -0.09 / -0.12 | -0.9% | -2.2% | -0.70 | -3.0% |
| NBA / all / ask=0.80-0.95 / steam>=0.03 / spread<=0.05 / contemporaneous | 274 | 274 | +100.0% | -0.5% | -0.09 / -0.10 | -0.6% | -1.9% | -0.11 | -2.2% |
| NBA / all / ask=0.80-0.95 / steam>=0.03 / spread<=0.05 / next | 149 | 274 | +54.4% | -0.2% | -0.02 / -0.03 | -0.4% | -1.7% | -0.40 | -2.9% |
| NBA / all / ask=0.80-0.95 / steam>=0.04 / spread<=0.03 / contemporaneous | 131 | 131 | +100.0% | -7.1% | -0.85 / -0.85 | -7.3% | -9.6% | -0.27 | -2.4% |
| NBA / all / ask=0.80-0.95 / steam>=0.04 / spread<=0.03 / next | 60 | 131 | +45.8% | -6.8% | -0.61 / -0.74 | -7.4% | -10.1% | -0.68 | -2.8% |
| NBA / all / ask=0.80-0.95 / steam>=0.04 / spread<=0.05 / contemporaneous | 140 | 140 | +100.0% | -6.8% | -0.85 / -0.85 | -7.0% | -9.1% | -0.23 | -2.5% |
| NBA / all / ask=0.80-0.95 / steam>=0.04 / spread<=0.05 / next | 68 | 140 | +48.6% | -6.1% | -0.56 / -0.64 | -6.6% | -10.6% | -0.47 | -2.7% |
| NBA / all / ask=0.80-0.95 / steam>=0.05 / spread<=0.03 / contemporaneous | 76 | 76 | +100.0% | -8.6% | -0.83 / -0.81 | -9.0% | -12.1% | +0.04 | -2.1% |
| NBA / all / ask=0.80-0.95 / steam>=0.05 / spread<=0.03 / next | 34 | 76 | +44.7% | -7.8% | -0.57 / -0.61 | -8.9% | -13.9% | +0.07 | -1.8% |
| NBA / all / ask=0.80-0.95 / steam>=0.05 / spread<=0.05 / contemporaneous | 83 | 83 | +100.0% | -8.4% | -0.86 / -0.84 | -8.8% | -11.7% | -0.00 | -2.3% |
| NBA / all / ask=0.80-0.95 / steam>=0.05 / spread<=0.05 / next | 38 | 83 | +45.8% | -5.8% | -0.46 / -0.48 | -6.7% | -13.9% | +0.07 | -1.8% |
| NBA / all / ask=0.80-0.95 / steam>=0.02 / spread<=0.05 / delay5 | 312 | 537 | +58.1% | +3.7% | +0.84 / +1.02 | +3.6% | +2.7% | -0.15 | -2.5% |
| NBA / all / ask=0.80-0.95 / steam>=0.02 / spread<=0.05 / delay15 | 312 | 537 | +58.1% | +3.7% | +0.84 / +1.02 | +3.6% | +2.7% | -0.15 | -2.5% |

### NFL

| Test | Bets | Signals | Fill rate | ROI | t game / date | ROI excl. top | LODO min | CLV (pp) | EV at close |
|---|---|---|---|---|---|---|---|---|---|
| NFL / all / ask=all / steam>=0.02 / spread<=0.03 / contemporaneous | 675 | 675 | +100.0% | -5.1% | -0.51 / -0.68 | -5.9% | -15.9% | +0.04 | -4.7% |
| NFL / all / ask=all / steam>=0.02 / spread<=0.03 / next | 447 | 675 | +66.2% | -11.2% | -0.78 / -1.19 | -12.5% | -21.6% | -0.02 | -4.5% |
| NFL / all / ask=all / steam>=0.02 / spread<=0.05 / contemporaneous | 675 | 675 | +100.0% | -5.1% | -0.51 / -0.68 | -5.9% | -15.9% | +0.04 | -4.7% |
| NFL / all / ask=all / steam>=0.02 / spread<=0.05 / next | 447 | 675 | +66.2% | -11.2% | -0.78 / -1.19 | -12.5% | -21.6% | -0.02 | -4.5% |
| NFL / all / ask=all / steam>=0.03 / spread<=0.03 / contemporaneous | 525 | 525 | +100.0% | -1.5% | -0.14 / -0.16 | -2.6% | -16.1% | +0.16 | -4.3% |
| NFL / all / ask=all / steam>=0.03 / spread<=0.03 / next | 314 | 525 | +59.8% | -4.6% | -0.27 / -0.28 | -6.4% | -28.9% | +0.03 | -4.3% |
| NFL / all / ask=all / steam>=0.03 / spread<=0.05 / contemporaneous | 525 | 525 | +100.0% | -1.5% | -0.14 / -0.16 | -2.6% | -16.1% | +0.16 | -4.3% |
| NFL / all / ask=all / steam>=0.03 / spread<=0.05 / next | 314 | 525 | +59.8% | -4.6% | -0.27 / -0.28 | -6.4% | -28.9% | +0.03 | -4.3% |
| NFL / all / ask=all / steam>=0.04 / spread<=0.03 / contemporaneous | 352 | 352 | +100.0% | +10.7% | +0.73 / +0.74 | +9.1% | -12.8% | +0.42 | -3.8% |
| NFL / all / ask=all / steam>=0.04 / spread<=0.03 / next | 213 | 352 | +60.5% | +8.4% | +0.41 / +0.47 | +5.7% | -22.6% | +0.08 | -4.0% |
| NFL / all / ask=all / steam>=0.04 / spread<=0.05 / contemporaneous | 352 | 352 | +100.0% | +10.7% | +0.73 / +0.74 | +9.1% | -12.8% | +0.42 | -3.8% |
| NFL / all / ask=all / steam>=0.04 / spread<=0.05 / next | 213 | 352 | +60.5% | +8.4% | +0.41 / +0.47 | +5.7% | -22.6% | +0.08 | -4.0% |
| NFL / all / ask=all / steam>=0.05 / spread<=0.03 / contemporaneous | 247 | 247 | +100.0% | +11.6% | +0.65 / +0.65 | +9.3% | -22.4% | +0.44 | -3.5% |
| NFL / all / ask=all / steam>=0.05 / spread<=0.03 / next | 168 | 247 | +68.0% | +17.9% | +0.72 / +0.72 | +14.6% | -29.3% | +0.06 | -3.8% |
| NFL / all / ask=all / steam>=0.05 / spread<=0.05 / contemporaneous | 247 | 247 | +100.0% | +11.6% | +0.65 / +0.65 | +9.3% | -22.4% | +0.44 | -3.5% |
| NFL / all / ask=all / steam>=0.05 / spread<=0.05 / next | 168 | 247 | +68.0% | +17.9% | +0.72 / +0.72 | +14.6% | -29.3% | +0.06 | -3.8% |
| NFL / all / ask=all / steam>=0.02 / spread<=0.05 / delay5 | 447 | 675 | +66.2% | -11.2% | -0.78 / -1.19 | -12.5% | -21.6% | -0.02 | -4.5% |
| NFL / all / ask=all / steam>=0.02 / spread<=0.05 / delay15 | 447 | 675 | +66.2% | -11.2% | -0.78 / -1.19 | -12.5% | -21.6% | -0.02 | -4.5% |
| NFL / all / ask=0.05-0.25 / steam>=0.02 / spread<=0.03 / contemporaneous | 126 | 126 | +100.0% | -46.4% | -2.32 / -1.53 | -51.3% | -94.0% | +0.19 | -8.7% |
| NFL / all / ask=0.05-0.25 / steam>=0.02 / spread<=0.03 / next | 86 | 126 | +68.3% | -39.2% | -1.53 / -1.11 | -46.4% | -90.8% | +0.18 | -8.0% |
| NFL / all / ask=0.05-0.25 / steam>=0.02 / spread<=0.05 / contemporaneous | 126 | 126 | +100.0% | -46.4% | -2.32 / -1.53 | -51.3% | -94.0% | +0.19 | -8.7% |
| NFL / all / ask=0.05-0.25 / steam>=0.02 / spread<=0.05 / next | 86 | 126 | +68.3% | -39.2% | -1.53 / -1.11 | -46.4% | -90.8% | +0.18 | -8.0% |
| NFL / all / ask=0.05-0.25 / steam>=0.03 / spread<=0.03 / contemporaneous | 82 | 82 | +100.0% | -35.7% | -1.27 / -0.89 | -43.2% | -100.0% | +0.30 | -7.8% |
| NFL / all / ask=0.05-0.25 / steam>=0.03 / spread<=0.03 / next | 55 | 82 | +67.1% | -28.5% | -0.81 / -0.59 | -39.7% | -100.0% | +0.30 | -7.2% |
| NFL / all / ask=0.05-0.25 / steam>=0.03 / spread<=0.05 / contemporaneous | 82 | 82 | +100.0% | -35.7% | -1.27 / -0.89 | -43.2% | -100.0% | +0.30 | -7.8% |
| NFL / all / ask=0.05-0.25 / steam>=0.03 / spread<=0.05 / next | 55 | 82 | +67.1% | -28.5% | -0.81 / -0.59 | -39.7% | -100.0% | +0.30 | -7.2% |
| NFL / all / ask=0.05-0.25 / steam>=0.04 / spread<=0.03 / contemporaneous | 51 | 51 | +100.0% | -5.8% | -0.13 / -0.10 | -17.4% | -100.0% | +0.30 | -7.8% |
| NFL / all / ask=0.05-0.25 / steam>=0.04 / spread<=0.03 / next | 35 | 51 | +68.6% | +12.3% | +0.26 / +0.22 | -4.2% | -100.0% | +0.36 | -6.6% |
| NFL / all / ask=0.05-0.25 / steam>=0.04 / spread<=0.05 / contemporaneous | 51 | 51 | +100.0% | -5.8% | -0.13 / -0.10 | -17.4% | -100.0% | +0.30 | -7.8% |
| NFL / all / ask=0.05-0.25 / steam>=0.04 / spread<=0.05 / next | 35 | 51 | +68.6% | +12.3% | +0.26 / +0.22 | -4.2% | -100.0% | +0.36 | -6.6% |
| NFL / all / ask=0.05-0.25 / steam>=0.05 / spread<=0.03 / contemporaneous | 36 | 36 | +100.0% | +8.3% | +0.16 / +0.14 | -7.8% | -100.0% | +0.39 | -7.0% |
| NFL / all / ask=0.05-0.25 / steam>=0.05 / spread<=0.03 / next | 23 | 36 | +63.9% | +70.9% | +1.18 / +1.17 | +48.0% | -100.0% | +0.47 | -5.8% |
| NFL / all / ask=0.05-0.25 / steam>=0.05 / spread<=0.05 / contemporaneous | 36 | 36 | +100.0% | +8.3% | +0.16 / +0.14 | -7.8% | -100.0% | +0.39 | -7.0% |
| NFL / all / ask=0.05-0.25 / steam>=0.05 / spread<=0.05 / next | 23 | 36 | +63.9% | +70.9% | +1.18 / +1.17 | +48.0% | -100.0% | +0.47 | -5.8% |
| NFL / all / ask=0.05-0.25 / steam>=0.02 / spread<=0.05 / delay5 | 86 | 126 | +68.3% | -39.2% | -1.53 / -1.11 | -46.4% | -90.8% | +0.18 | -8.0% |
| NFL / all / ask=0.05-0.25 / steam>=0.02 / spread<=0.05 / delay15 | 86 | 126 | +68.3% | -39.2% | -1.53 / -1.11 | -46.4% | -90.8% | +0.18 | -8.0% |
| NFL / all / ask=0.25-0.50 / steam>=0.02 / spread<=0.03 / contemporaneous | 172 | 172 | +100.0% | -11.1% | -0.58 / -0.71 | -12.8% | -31.4% | +0.01 | -5.6% |
| NFL / all / ask=0.25-0.50 / steam>=0.02 / spread<=0.03 / next | 122 | 172 | +70.9% | -19.1% | -0.76 / -0.91 | -21.7% | -35.4% | +0.07 | -5.3% |
| NFL / all / ask=0.25-0.50 / steam>=0.02 / spread<=0.05 / contemporaneous | 172 | 172 | +100.0% | -11.1% | -0.58 / -0.71 | -12.8% | -31.4% | +0.01 | -5.6% |
| NFL / all / ask=0.25-0.50 / steam>=0.02 / spread<=0.05 / next | 122 | 172 | +70.9% | -19.1% | -0.76 / -0.91 | -21.7% | -35.4% | +0.07 | -5.3% |
| NFL / all / ask=0.25-0.50 / steam>=0.03 / spread<=0.03 / contemporaneous | 140 | 140 | +100.0% | -12.4% | -0.65 / -0.69 | -14.5% | -40.7% | +0.18 | -5.1% |
| NFL / all / ask=0.25-0.50 / steam>=0.03 / spread<=0.03 / next | 85 | 140 | +60.7% | -7.7% | -0.26 / -0.24 | -11.1% | -50.2% | +0.18 | -5.0% |
| NFL / all / ask=0.25-0.50 / steam>=0.03 / spread<=0.05 / contemporaneous | 140 | 140 | +100.0% | -12.4% | -0.65 / -0.69 | -14.5% | -40.7% | +0.18 | -5.1% |
| NFL / all / ask=0.25-0.50 / steam>=0.03 / spread<=0.05 / next | 85 | 140 | +60.7% | -7.7% | -0.26 / -0.24 | -11.1% | -50.2% | +0.18 | -5.0% |
| NFL / all / ask=0.25-0.50 / steam>=0.04 / spread<=0.03 / contemporaneous | 98 | 98 | +100.0% | +4.5% | +0.18 / +0.16 | +1.6% | -37.7% | +0.48 | -4.5% |
| NFL / all / ask=0.25-0.50 / steam>=0.04 / spread<=0.03 / next | 55 | 98 | +56.1% | +6.9% | +0.19 / +0.17 | +1.9% | -62.8% | +0.20 | -4.9% |
| NFL / all / ask=0.25-0.50 / steam>=0.04 / spread<=0.05 / contemporaneous | 98 | 98 | +100.0% | +4.5% | +0.18 / +0.16 | +1.6% | -37.7% | +0.48 | -4.5% |
| NFL / all / ask=0.25-0.50 / steam>=0.04 / spread<=0.05 / next | 55 | 98 | +56.1% | +6.9% | +0.19 / +0.17 | +1.9% | -62.8% | +0.20 | -4.9% |
| NFL / all / ask=0.25-0.50 / steam>=0.05 / spread<=0.03 / contemporaneous | 64 | 64 | +100.0% | +8.2% | +0.27 / +0.21 | +3.9% | -62.3% | +0.60 | -4.3% |
| NFL / all / ask=0.25-0.50 / steam>=0.05 / spread<=0.03 / next | 42 | 64 | +65.6% | +16.6% | +0.38 / +0.29 | +10.2% | -75.6% | +0.30 | -4.7% |
| NFL / all / ask=0.25-0.50 / steam>=0.05 / spread<=0.05 / contemporaneous | 64 | 64 | +100.0% | +8.2% | +0.27 / +0.21 | +3.9% | -62.3% | +0.60 | -4.3% |
| NFL / all / ask=0.25-0.50 / steam>=0.05 / spread<=0.05 / next | 42 | 64 | +65.6% | +16.6% | +0.38 / +0.29 | +10.2% | -75.6% | +0.30 | -4.7% |
| NFL / all / ask=0.25-0.50 / steam>=0.02 / spread<=0.05 / delay5 | 122 | 172 | +70.9% | -19.1% | -0.76 / -0.91 | -21.7% | -35.4% | +0.07 | -5.3% |
| NFL / all / ask=0.25-0.50 / steam>=0.02 / spread<=0.05 / delay15 | 122 | 172 | +70.9% | -19.1% | -0.76 / -0.91 | -21.7% | -35.4% | +0.07 | -5.3% |
| NFL / all / ask=0.50-0.80 / steam>=0.02 / spread<=0.03 / contemporaneous | 264 | 264 | +100.0% | +11.6% | +1.18 / +1.65 | +11.2% | +9.3% | +0.01 | -3.4% |
| NFL / all / ask=0.50-0.80 / steam>=0.02 / spread<=0.03 / next | 171 | 264 | +64.8% | +0.7% | +0.05 / +0.08 | +0.1% | -3.6% | -0.11 | -3.5% |
| NFL / all / ask=0.50-0.80 / steam>=0.02 / spread<=0.05 / contemporaneous | 264 | 264 | +100.0% | +11.6% | +1.18 / +1.65 | +11.2% | +9.3% | +0.01 | -3.4% |
| NFL / all / ask=0.50-0.80 / steam>=0.02 / spread<=0.05 / next | 171 | 264 | +64.8% | +0.7% | +0.05 / +0.08 | +0.1% | -3.6% | -0.11 | -3.5% |
| NFL / all / ask=0.50-0.80 / steam>=0.03 / spread<=0.03 / contemporaneous | 230 | 230 | +100.0% | +12.1% | +1.21 / +2.08 | +11.8% | +9.6% | +0.10 | -3.3% |
| NFL / all / ask=0.50-0.80 / steam>=0.03 / spread<=0.03 / next | 135 | 230 | +58.7% | +2.4% | +0.16 / +0.32 | +1.6% | -3.0% | -0.11 | -3.5% |
| NFL / all / ask=0.50-0.80 / steam>=0.03 / spread<=0.05 / contemporaneous | 230 | 230 | +100.0% | +12.1% | +1.21 / +2.08 | +11.8% | +9.6% | +0.10 | -3.3% |
| NFL / all / ask=0.50-0.80 / steam>=0.03 / spread<=0.05 / next | 135 | 230 | +58.7% | +2.4% | +0.16 / +0.32 | +1.6% | -3.0% | -0.11 | -3.5% |
| NFL / all / ask=0.50-0.80 / steam>=0.04 / spread<=0.03 / contemporaneous | 166 | 166 | +100.0% | +18.6% | +1.74 / +2.93 | +18.1% | +16.4% | +0.52 | -2.6% |
| NFL / all / ask=0.50-0.80 / steam>=0.04 / spread<=0.03 / next | 92 | 166 | +55.4% | +8.3% | +0.44 / +0.74 | +7.4% | +1.0% | -0.02 | -3.3% |
| NFL / all / ask=0.50-0.80 / steam>=0.04 / spread<=0.05 / contemporaneous | 166 | 166 | +100.0% | +18.6% | +1.74 / +2.93 | +18.1% | +16.4% | +0.52 | -2.6% |
| NFL / all / ask=0.50-0.80 / steam>=0.04 / spread<=0.05 / next | 92 | 166 | +55.4% | +8.3% | +0.44 / +0.74 | +7.4% | +1.0% | -0.02 | -3.3% |
| NFL / all / ask=0.50-0.80 / steam>=0.05 / spread<=0.03 / contemporaneous | 122 | 122 | +100.0% | +12.5% | +0.89 / +1.49 | +11.8% | +8.5% | +0.41 | -2.7% |
| NFL / all / ask=0.50-0.80 / steam>=0.05 / spread<=0.03 / next | 80 | 122 | +65.6% | +5.7% | +0.27 / +0.40 | +4.6% | -4.1% | -0.09 | -3.4% |
| NFL / all / ask=0.50-0.80 / steam>=0.05 / spread<=0.05 / contemporaneous | 122 | 122 | +100.0% | +12.5% | +0.89 / +1.49 | +11.8% | +8.5% | +0.41 | -2.7% |
| NFL / all / ask=0.50-0.80 / steam>=0.05 / spread<=0.05 / next | 80 | 122 | +65.6% | +5.7% | +0.27 / +0.40 | +4.6% | -4.1% | -0.09 | -3.4% |
| NFL / all / ask=0.50-0.80 / steam>=0.02 / spread<=0.05 / delay5 | 171 | 264 | +64.8% | +0.7% | +0.05 / +0.08 | +0.1% | -3.6% | -0.11 | -3.5% |
| NFL / all / ask=0.50-0.80 / steam>=0.02 / spread<=0.05 / delay15 | 171 | 264 | +64.8% | +0.7% | +0.05 / +0.08 | +0.1% | -3.6% | -0.11 | -3.5% |
| NFL / all / ask=0.80-0.95 / steam>=0.02 / spread<=0.03 / contemporaneous | 127 | 127 | +100.0% | +8.1% | +2.51 / +4.02 | +8.0% | +7.0% | -0.04 | -1.7% |
| NFL / all / ask=0.80-0.95 / steam>=0.02 / spread<=0.03 / next | 77 | 127 | +60.6% | +6.9% | +1.22 / +2.22 | +6.7% | +4.5% | -0.16 | -1.7% |
| NFL / all / ask=0.80-0.95 / steam>=0.02 / spread<=0.05 / contemporaneous | 127 | 127 | +100.0% | +8.1% | +2.51 / +4.02 | +8.0% | +7.0% | -0.04 | -1.7% |
| NFL / all / ask=0.80-0.95 / steam>=0.02 / spread<=0.05 / next | 77 | 127 | +60.6% | +6.9% | +1.22 / +2.22 | +6.7% | +4.5% | -0.16 | -1.7% |
| NFL / all / ask=0.80-0.95 / steam>=0.03 / spread<=0.03 / contemporaneous | 83 | 83 | +100.0% | +8.8% | +2.19 / +2.77 | +8.6% | +7.9% | +0.08 | -1.6% |
| NFL / all / ask=0.80-0.95 / steam>=0.03 / spread<=0.03 / next | 44 | 83 | +53.0% | +6.6% | +0.83 / +1.50 | +6.2% | +4.9% | -0.14 | -1.7% |
| NFL / all / ask=0.80-0.95 / steam>=0.03 / spread<=0.05 / contemporaneous | 83 | 83 | +100.0% | +8.8% | +2.19 / +2.77 | +8.6% | +7.9% | +0.08 | -1.6% |
| NFL / all / ask=0.80-0.95 / steam>=0.03 / spread<=0.05 / next | 44 | 83 | +53.0% | +6.6% | +0.83 / +1.50 | +6.2% | +4.9% | -0.14 | -1.7% |
| NFL / all / ask=0.80-0.95 / steam>=0.04 / spread<=0.03 / contemporaneous | 43 | 43 | +100.0% | +6.2% | +0.79 / +1.32 | +5.8% | +4.9% | +0.13 | -1.6% |
| NFL / all / ask=0.80-0.95 / steam>=0.04 / spread<=0.03 / next | 32 | 43 | +74.4% | +3.6% | +0.33 / +0.60 | +3.0% | +1.3% | -0.15 | -1.7% |
| NFL / all / ask=0.80-0.95 / steam>=0.04 / spread<=0.05 / contemporaneous | 43 | 43 | +100.0% | +6.2% | +0.79 / +1.32 | +5.8% | +4.9% | +0.13 | -1.6% |
| NFL / all / ask=0.80-0.95 / steam>=0.04 / spread<=0.05 / next | 32 | 43 | +74.4% | +3.6% | +0.33 / +0.60 | +3.0% | +1.3% | -0.15 | -1.7% |
| NFL / all / ask=0.80-0.95 / steam>=0.05 / spread<=0.03 / contemporaneous | 31 | 31 | +100.0% | +7.4% | +0.96 / +1.65 | +6.8% | +5.8% | +0.31 | -1.4% |
| NFL / all / ask=0.80-0.95 / steam>=0.05 / spread<=0.03 / next | 24 | 31 | +77.4% | +5.1% | +0.52 / +0.91 | +4.3% | +3.1% | -0.14 | -1.7% |
| NFL / all / ask=0.80-0.95 / steam>=0.05 / spread<=0.05 / contemporaneous | 31 | 31 | +100.0% | +7.4% | +0.96 / +1.65 | +6.8% | +5.8% | +0.31 | -1.4% |
| NFL / all / ask=0.80-0.95 / steam>=0.05 / spread<=0.05 / next | 24 | 31 | +77.4% | +5.1% | +0.52 / +0.91 | +4.3% | +3.1% | -0.14 | -1.7% |
| NFL / all / ask=0.80-0.95 / steam>=0.02 / spread<=0.05 / delay5 | 77 | 127 | +60.6% | +6.9% | +1.22 / +2.22 | +6.7% | +4.5% | -0.16 | -1.7% |
| NFL / all / ask=0.80-0.95 / steam>=0.02 / spread<=0.05 / delay15 | 77 | 127 | +60.6% | +6.9% | +1.22 / +2.22 | +6.7% | +4.5% | -0.16 | -1.7% |

### NHL

| Test | Bets | Signals | Fill rate | ROI | t game / date | ROI excl. top | LODO min | CLV (pp) | EV at close |
|---|---|---|---|---|---|---|---|---|---|
| NHL / all / ask=all / steam>=0.02 / spread<=0.03 / contemporaneous | 424 | 424 | +100.0% | -1.1% | -0.11 / -0.12 | -5.3% | -7.8% | +0.09 | -4.7% |
| NHL / all / ask=all / steam>=0.02 / spread<=0.03 / next | 282 | 424 | +66.5% | +7.9% | +0.59 / +0.59 | +1.6% | -2.8% | +0.18 | -4.3% |
| NHL / all / ask=all / steam>=0.02 / spread<=0.05 / contemporaneous | 424 | 424 | +100.0% | -1.1% | -0.11 / -0.12 | -5.3% | -7.8% | +0.09 | -4.7% |
| NHL / all / ask=all / steam>=0.02 / spread<=0.05 / next | 283 | 424 | +66.7% | +7.5% | +0.56 / +0.56 | +1.3% | -3.2% | +0.18 | -4.4% |
| NHL / all / ask=all / steam>=0.03 / spread<=0.03 / contemporaneous | 227 | 227 | +100.0% | -7.8% | -0.69 / -0.70 | -10.0% | -13.1% | +0.09 | -4.5% |
| NHL / all / ask=all / steam>=0.03 / spread<=0.03 / next | 139 | 227 | +61.2% | +2.4% | +0.16 / +0.15 | -1.2% | -6.2% | +0.12 | -4.3% |
| NHL / all / ask=all / steam>=0.03 / spread<=0.05 / contemporaneous | 227 | 227 | +100.0% | -7.8% | -0.69 / -0.70 | -10.0% | -13.1% | +0.09 | -4.5% |
| NHL / all / ask=all / steam>=0.03 / spread<=0.05 / next | 139 | 227 | +61.2% | +2.4% | +0.16 / +0.15 | -1.2% | -6.2% | +0.12 | -4.3% |
| NHL / all / ask=all / steam>=0.04 / spread<=0.03 / contemporaneous | 131 | 131 | +100.0% | -10.2% | -0.76 / -0.80 | -13.4% | -15.8% | +0.06 | -4.3% |
| NHL / all / ask=all / steam>=0.04 / spread<=0.03 / next | 72 | 131 | +55.0% | +8.4% | +0.46 / +0.44 | +3.8% | -1.6% | -0.12 | -4.4% |
| NHL / all / ask=all / steam>=0.04 / spread<=0.05 / contemporaneous | 131 | 131 | +100.0% | -10.2% | -0.76 / -0.80 | -13.4% | -15.8% | +0.06 | -4.3% |
| NHL / all / ask=all / steam>=0.04 / spread<=0.05 / next | 72 | 131 | +55.0% | +8.4% | +0.46 / +0.44 | +3.8% | -1.6% | -0.12 | -4.4% |
| NHL / all / ask=all / steam>=0.05 / spread<=0.03 / contemporaneous | 79 | 79 | +100.0% | -22.7% | -1.50 / -2.05 | -27.5% | -30.4% | -0.06 | -4.6% |
| NHL / all / ask=all / steam>=0.05 / spread<=0.03 / next | 42 | 79 | +53.2% | -1.5% | -0.07 / -0.07 | -9.6% | -20.8% | -0.21 | -4.8% |
| NHL / all / ask=all / steam>=0.05 / spread<=0.05 / contemporaneous | 79 | 79 | +100.0% | -22.7% | -1.50 / -2.05 | -27.5% | -30.4% | -0.06 | -4.6% |
| NHL / all / ask=all / steam>=0.05 / spread<=0.05 / next | 42 | 79 | +53.2% | -1.5% | -0.07 / -0.07 | -9.6% | -20.8% | -0.21 | -4.8% |
| NHL / all / ask=all / steam>=0.02 / spread<=0.05 / delay5 | 283 | 424 | +66.7% | +7.5% | +0.56 / +0.56 | +1.3% | -3.2% | +0.18 | -4.4% |
| NHL / all / ask=all / steam>=0.02 / spread<=0.05 / delay15 | 283 | 424 | +66.7% | +7.5% | +0.56 / +0.56 | +1.3% | -3.2% | +0.18 | -4.4% |
| NHL / all / ask=0.05-0.25 / steam>=0.02 / spread<=0.03 / contemporaneous | 66 | 66 | +100.0% | +14.1% | +0.35 / +0.34 | -13.0% | -23.7% | +0.10 | -9.6% |
| NHL / all / ask=0.05-0.25 / steam>=0.02 / spread<=0.03 / next | 43 | 66 | +65.2% | +40.0% | +0.67 / +0.65 | -1.3% | -17.3% | +0.20 | -9.2% |
| NHL / all / ask=0.05-0.25 / steam>=0.02 / spread<=0.05 / contemporaneous | 66 | 66 | +100.0% | +14.1% | +0.35 / +0.34 | -13.0% | -23.7% | +0.10 | -9.6% |
| NHL / all / ask=0.05-0.25 / steam>=0.02 / spread<=0.05 / next | 43 | 66 | +65.2% | +40.0% | +0.67 / +0.65 | -1.3% | -17.3% | +0.20 | -9.2% |
| NHL / all / ask=0.05-0.25 / steam>=0.03 / spread<=0.03 / contemporaneous | 31 | 31 | +100.0% | -7.2% | -0.21 / -0.22 | -23.8% | -23.8% | +0.26 | -7.8% |
| NHL / all / ask=0.05-0.25 / steam>=0.03 / spread<=0.03 / next | 19 | 31 | +61.3% | -1.8% | -0.04 / -0.04 | -29.2% | -29.2% | +0.50 | -7.2% |
| NHL / all / ask=0.05-0.25 / steam>=0.03 / spread<=0.05 / contemporaneous | 31 | 31 | +100.0% | -7.2% | -0.21 / -0.22 | -23.8% | -23.8% | +0.26 | -7.8% |
| NHL / all / ask=0.05-0.25 / steam>=0.03 / spread<=0.05 / next | 19 | 31 | +61.3% | -1.8% | -0.04 / -0.04 | -29.2% | -29.2% | +0.50 | -7.2% |
| NHL / all / ask=0.05-0.25 / steam>=0.04 / spread<=0.03 / contemporaneous | 19 | 19 | +100.0% | -50.0% | -1.44 / -1.49 | -74.9% | -74.9% | +0.38 | -7.3% |
| NHL / all / ask=0.05-0.25 / steam>=0.04 / spread<=0.03 / next | 8 | 19 | +42.1% | -46.1% | -0.86 / -0.83 | -100.0% | -100.0% | +0.50 | -5.2% |
| NHL / all / ask=0.05-0.25 / steam>=0.04 / spread<=0.05 / contemporaneous | 19 | 19 | +100.0% | -50.0% | -1.44 / -1.49 | -74.9% | -74.9% | +0.38 | -7.3% |
| NHL / all / ask=0.05-0.25 / steam>=0.04 / spread<=0.05 / next | 8 | 19 | +42.1% | -46.1% | -0.86 / -0.83 | -100.0% | -100.0% | +0.50 | -5.2% |
| NHL / all / ask=0.05-0.25 / steam>=0.05 / spread<=0.03 / contemporaneous | 12 | 12 | +100.0% | -62.4% | -1.64 / -1.76 | -100.0% | -100.0% | +0.42 | -6.5% |
| NHL / all / ask=0.05-0.25 / steam>=0.05 / spread<=0.03 / next | 6 | 12 | +50.0% | -28.2% | -0.39 / -0.39 | -100.0% | -100.0% | +1.00 | -2.6% |
| NHL / all / ask=0.05-0.25 / steam>=0.05 / spread<=0.05 / contemporaneous | 12 | 12 | +100.0% | -62.4% | -1.64 / -1.76 | -100.0% | -100.0% | +0.42 | -6.5% |
| NHL / all / ask=0.05-0.25 / steam>=0.05 / spread<=0.05 / next | 6 | 12 | +50.0% | -28.2% | -0.39 / -0.39 | -100.0% | -100.0% | +1.00 | -2.6% |
| NHL / all / ask=0.05-0.25 / steam>=0.02 / spread<=0.05 / delay5 | 43 | 66 | +65.2% | +40.0% | +0.67 / +0.65 | -1.3% | -17.3% | +0.20 | -9.2% |
| NHL / all / ask=0.05-0.25 / steam>=0.02 / spread<=0.05 / delay15 | 43 | 66 | +65.2% | +40.0% | +0.67 / +0.65 | -1.3% | -17.3% | +0.20 | -9.2% |
| NHL / all / ask=0.25-0.50 / steam>=0.02 / spread<=0.03 / contemporaneous | 136 | 136 | +100.0% | -14.6% | -1.35 / -1.36 | -16.8% | -19.1% | +0.06 | -5.6% |
| NHL / all / ask=0.25-0.50 / steam>=0.02 / spread<=0.03 / next | 83 | 136 | +61.0% | -4.7% | -0.33 / -0.36 | -8.1% | -10.5% | +0.35 | -4.8% |
| NHL / all / ask=0.25-0.50 / steam>=0.02 / spread<=0.05 / contemporaneous | 136 | 136 | +100.0% | -14.6% | -1.35 / -1.36 | -16.8% | -19.1% | +0.05 | -5.7% |
| NHL / all / ask=0.25-0.50 / steam>=0.02 / spread<=0.05 / next | 84 | 136 | +61.8% | -5.8% | -0.41 / -0.45 | -9.3% | -11.8% | +0.32 | -5.0% |
| NHL / all / ask=0.25-0.50 / steam>=0.03 / spread<=0.03 / contemporaneous | 79 | 79 | +100.0% | -16.9% | -1.12 / -1.09 | -20.7% | -23.5% | +0.03 | -5.7% |
| NHL / all / ask=0.25-0.50 / steam>=0.03 / spread<=0.03 / next | 43 | 79 | +54.4% | +1.8% | +0.08 / +0.08 | -4.8% | -11.0% | +0.32 | -5.0% |
| NHL / all / ask=0.25-0.50 / steam>=0.03 / spread<=0.05 / contemporaneous | 79 | 79 | +100.0% | -16.9% | -1.12 / -1.09 | -20.7% | -23.5% | +0.03 | -5.7% |
| NHL / all / ask=0.25-0.50 / steam>=0.03 / spread<=0.05 / next | 43 | 79 | +54.4% | +1.8% | +0.08 / +0.08 | -4.8% | -11.0% | +0.32 | -5.0% |
| NHL / all / ask=0.25-0.50 / steam>=0.04 / spread<=0.03 / contemporaneous | 38 | 38 | +100.0% | -19.2% | -0.92 / -0.96 | -27.3% | -27.3% | -0.06 | -6.2% |
| NHL / all / ask=0.25-0.50 / steam>=0.04 / spread<=0.03 / next | 18 | 38 | +47.4% | -5.7% | -0.16 / -0.17 | -22.5% | -22.5% | +0.17 | -6.5% |
| NHL / all / ask=0.25-0.50 / steam>=0.04 / spread<=0.05 / contemporaneous | 38 | 38 | +100.0% | -19.2% | -0.92 / -0.96 | -27.3% | -27.3% | -0.06 | -6.2% |
| NHL / all / ask=0.25-0.50 / steam>=0.04 / spread<=0.05 / next | 18 | 38 | +47.4% | -5.7% | -0.16 / -0.17 | -22.5% | -22.5% | +0.17 | -6.5% |
| NHL / all / ask=0.25-0.50 / steam>=0.05 / spread<=0.03 / contemporaneous | 21 | 21 | +100.0% | -59.8% | -2.64 / -2.90 | -73.6% | -73.6% | -0.30 | -6.9% |
| NHL / all / ask=0.25-0.50 / steam>=0.05 / spread<=0.03 / next | 10 | 21 | +47.6% | -46.8% | -1.29 / -1.40 | -76.2% | -76.2% | -0.25 | -8.2% |
| NHL / all / ask=0.25-0.50 / steam>=0.05 / spread<=0.05 / contemporaneous | 21 | 21 | +100.0% | -59.8% | -2.64 / -2.90 | -73.6% | -73.6% | -0.30 | -6.9% |
| NHL / all / ask=0.25-0.50 / steam>=0.05 / spread<=0.05 / next | 10 | 21 | +47.6% | -46.8% | -1.29 / -1.40 | -76.2% | -76.2% | -0.25 | -8.2% |
| NHL / all / ask=0.25-0.50 / steam>=0.02 / spread<=0.05 / delay5 | 84 | 136 | +61.8% | -5.8% | -0.41 / -0.45 | -9.3% | -11.8% | +0.32 | -5.0% |
| NHL / all / ask=0.25-0.50 / steam>=0.02 / spread<=0.05 / delay15 | 84 | 136 | +61.8% | -5.8% | -0.41 / -0.45 | -9.3% | -11.8% | +0.32 | -5.0% |
| NHL / all / ask=0.50-0.80 / steam>=0.02 / spread<=0.03 / contemporaneous | 166 | 166 | +100.0% | +2.2% | +0.30 / +0.34 | +1.6% | -0.6% | +0.15 | -3.2% |
| NHL / all / ask=0.50-0.80 / steam>=0.02 / spread<=0.03 / next | 120 | 166 | +72.3% | +6.0% | +0.70 / +0.75 | +5.3% | +3.1% | +0.11 | -3.3% |
| NHL / all / ask=0.50-0.80 / steam>=0.02 / spread<=0.05 / contemporaneous | 166 | 166 | +100.0% | +2.2% | +0.30 / +0.34 | +1.6% | -0.6% | +0.15 | -3.2% |
| NHL / all / ask=0.50-0.80 / steam>=0.02 / spread<=0.05 / next | 120 | 166 | +72.3% | +6.0% | +0.70 / +0.75 | +5.3% | +3.1% | +0.11 | -3.3% |
| NHL / all / ask=0.50-0.80 / steam>=0.03 / spread<=0.03 / contemporaneous | 89 | 89 | +100.0% | -2.4% | -0.24 / -0.27 | -3.5% | -6.0% | +0.10 | -3.3% |
| NHL / all / ask=0.50-0.80 / steam>=0.03 / spread<=0.03 / next | 63 | 89 | +70.8% | +2.1% | +0.17 / +0.18 | +0.5% | -2.8% | -0.04 | -3.5% |
| NHL / all / ask=0.50-0.80 / steam>=0.03 / spread<=0.05 / contemporaneous | 89 | 89 | +100.0% | -2.4% | -0.24 / -0.27 | -3.5% | -6.0% | +0.10 | -3.3% |
| NHL / all / ask=0.50-0.80 / steam>=0.03 / spread<=0.05 / next | 63 | 89 | +70.8% | +2.1% | +0.17 / +0.18 | +0.5% | -2.8% | -0.04 | -3.5% |
| NHL / all / ask=0.50-0.80 / steam>=0.04 / spread<=0.03 / contemporaneous | 57 | 57 | +100.0% | +5.6% | +0.46 / +0.46 | +4.1% | +0.6% | +0.12 | -3.2% |
| NHL / all / ask=0.50-0.80 / steam>=0.04 / spread<=0.03 / next | 37 | 57 | +64.9% | +27.4% | +2.16 / +2.04 | +25.5% | +22.8% | -0.40 | -4.1% |
| NHL / all / ask=0.50-0.80 / steam>=0.04 / spread<=0.05 / contemporaneous | 57 | 57 | +100.0% | +5.6% | +0.46 / +0.46 | +4.1% | +0.6% | +0.12 | -3.2% |
| NHL / all / ask=0.50-0.80 / steam>=0.04 / spread<=0.05 / next | 37 | 57 | +64.9% | +27.4% | +2.16 / +2.04 | +25.5% | +22.8% | -0.40 | -4.1% |
| NHL / all / ask=0.50-0.80 / steam>=0.05 / spread<=0.03 / contemporaneous | 35 | 35 | +100.0% | +6.6% | +0.45 / +0.55 | +4.0% | +2.4% | +0.00 | -3.5% |
| NHL / all / ask=0.50-0.80 / steam>=0.05 / spread<=0.03 / next | 20 | 35 | +57.1% | +28.7% | +1.77 / +2.09 | +25.3% | +23.4% | -0.33 | -3.8% |
| NHL / all / ask=0.50-0.80 / steam>=0.05 / spread<=0.05 / contemporaneous | 35 | 35 | +100.0% | +6.6% | +0.45 / +0.55 | +4.0% | +2.4% | +0.00 | -3.5% |
| NHL / all / ask=0.50-0.80 / steam>=0.05 / spread<=0.05 / next | 20 | 35 | +57.1% | +28.7% | +1.77 / +2.09 | +25.3% | +23.4% | -0.33 | -3.8% |
| NHL / all / ask=0.50-0.80 / steam>=0.02 / spread<=0.05 / delay5 | 120 | 166 | +72.3% | +6.0% | +0.70 / +0.75 | +5.3% | +3.1% | +0.11 | -3.3% |
| NHL / all / ask=0.50-0.80 / steam>=0.02 / spread<=0.05 / delay15 | 120 | 166 | +72.3% | +6.0% | +0.70 / +0.75 | +5.3% | +3.1% | +0.11 | -3.3% |
| NHL / all / ask=0.80-0.95 / steam>=0.02 / spread<=0.03 / contemporaneous | 60 | 60 | +100.0% | +0.4% | +0.06 / +0.08 | -0.0% | -0.7% | -0.01 | -1.9% |
| NHL / all / ask=0.80-0.95 / steam>=0.02 / spread<=0.03 / next | 36 | 60 | +60.0% | +4.9% | +0.77 / +1.00 | +4.4% | +3.4% | -0.05 | -2.0% |
| NHL / all / ask=0.80-0.95 / steam>=0.02 / spread<=0.05 / contemporaneous | 60 | 60 | +100.0% | +0.4% | +0.06 / +0.08 | -0.0% | -0.7% | -0.01 | -1.9% |
| NHL / all / ask=0.80-0.95 / steam>=0.02 / spread<=0.05 / next | 36 | 60 | +60.0% | +4.9% | +0.77 / +1.00 | +4.4% | +3.4% | -0.05 | -2.0% |
| NHL / all / ask=0.80-0.95 / steam>=0.03 / spread<=0.03 / contemporaneous | 30 | 30 | +100.0% | +0.1% | +0.01 / +0.01 | -0.7% | -1.5% | -0.07 | -2.0% |
| NHL / all / ask=0.80-0.95 / steam>=0.03 / spread<=0.03 / next | 14 | 30 | +46.7% | +10.9% | +1.25 / +1.38 | +9.9% | +9.2% | -0.25 | -2.1% |
| NHL / all / ask=0.80-0.95 / steam>=0.03 / spread<=0.05 / contemporaneous | 30 | 30 | +100.0% | +0.1% | +0.01 / +0.01 | -0.7% | -1.5% | -0.07 | -2.0% |
| NHL / all / ask=0.80-0.95 / steam>=0.03 / spread<=0.05 / next | 14 | 30 | +46.7% | +10.9% | +1.25 / +1.38 | +9.9% | +9.2% | -0.25 | -2.1% |
| NHL / all / ask=0.80-0.95 / steam>=0.04 / spread<=0.03 / contemporaneous | 19 | 19 | +100.0% | +0.7% | +0.07 / +0.07 | -0.5% | -1.6% | -0.22 | -2.2% |
| NHL / all / ask=0.80-0.95 / steam>=0.04 / spread<=0.03 / next | 9 | 19 | +47.4% | +6.5% | +0.48 / +0.55 | +4.4% | +3.1% | -0.33 | -2.2% |
| NHL / all / ask=0.80-0.95 / steam>=0.04 / spread<=0.05 / contemporaneous | 19 | 19 | +100.0% | +0.7% | +0.07 / +0.07 | -0.5% | -1.6% | -0.22 | -2.2% |
| NHL / all / ask=0.80-0.95 / steam>=0.04 / spread<=0.05 / next | 9 | 19 | +47.4% | +6.5% | +0.48 / +0.55 | +4.4% | +3.1% | -0.33 | -2.2% |
| NHL / all / ask=0.80-0.95 / steam>=0.05 / spread<=0.03 / contemporaneous | 11 | 11 | +100.0% | -1.9% | -0.13 / -0.13 | -4.3% | -6.9% | -0.33 | -2.4% |
| NHL / all / ask=0.80-0.95 / steam>=0.05 / spread<=0.03 / next | 6 | 11 | +54.5% | +0.2% | +0.01 / +0.01 | -4.2% | -4.2% | -1.00 | -3.1% |
| NHL / all / ask=0.80-0.95 / steam>=0.05 / spread<=0.05 / contemporaneous | 11 | 11 | +100.0% | -1.9% | -0.13 / -0.13 | -4.3% | -6.9% | -0.33 | -2.4% |
| NHL / all / ask=0.80-0.95 / steam>=0.05 / spread<=0.05 / next | 6 | 11 | +54.5% | +0.2% | +0.01 / +0.01 | -4.2% | -4.2% | -1.00 | -3.1% |
| NHL / all / ask=0.80-0.95 / steam>=0.02 / spread<=0.05 / delay5 | 36 | 60 | +60.0% | +4.9% | +0.77 / +1.00 | +4.4% | +3.4% | -0.05 | -2.0% |
| NHL / all / ask=0.80-0.95 / steam>=0.02 / spread<=0.05 / delay15 | 36 | 60 | +60.0% | +4.9% | +0.77 / +1.00 | +4.4% | +3.4% | -0.05 | -2.0% |

### NCAAF

| Test | Bets | Signals | Fill rate | ROI | t game / date | ROI excl. top | LODO min | CLV (pp) | EV at close |
|---|---|---|---|---|---|---|---|---|---|
| NCAAF / all / ask=all / steam>=0.02 / spread<=0.03 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| NCAAF / all / ask=all / steam>=0.02 / spread<=0.03 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| NCAAF / all / ask=all / steam>=0.02 / spread<=0.05 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| NCAAF / all / ask=all / steam>=0.02 / spread<=0.05 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| NCAAF / all / ask=all / steam>=0.03 / spread<=0.03 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| NCAAF / all / ask=all / steam>=0.03 / spread<=0.03 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| NCAAF / all / ask=all / steam>=0.03 / spread<=0.05 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| NCAAF / all / ask=all / steam>=0.03 / spread<=0.05 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| NCAAF / all / ask=all / steam>=0.04 / spread<=0.03 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| NCAAF / all / ask=all / steam>=0.04 / spread<=0.03 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| NCAAF / all / ask=all / steam>=0.04 / spread<=0.05 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| NCAAF / all / ask=all / steam>=0.04 / spread<=0.05 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| NCAAF / all / ask=all / steam>=0.05 / spread<=0.03 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| NCAAF / all / ask=all / steam>=0.05 / spread<=0.03 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| NCAAF / all / ask=all / steam>=0.05 / spread<=0.05 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| NCAAF / all / ask=all / steam>=0.05 / spread<=0.05 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| NCAAF / all / ask=all / steam>=0.02 / spread<=0.05 / delay5 | 0 | 0 | — | — | — / — | — | — | — | — |
| NCAAF / all / ask=all / steam>=0.02 / spread<=0.05 / delay15 | 0 | 0 | — | — | — / — | — | — | — | — |
| NCAAF / all / ask=0.05-0.25 / steam>=0.02 / spread<=0.03 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| NCAAF / all / ask=0.05-0.25 / steam>=0.02 / spread<=0.03 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| NCAAF / all / ask=0.05-0.25 / steam>=0.02 / spread<=0.05 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| NCAAF / all / ask=0.05-0.25 / steam>=0.02 / spread<=0.05 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| NCAAF / all / ask=0.05-0.25 / steam>=0.03 / spread<=0.03 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| NCAAF / all / ask=0.05-0.25 / steam>=0.03 / spread<=0.03 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| NCAAF / all / ask=0.05-0.25 / steam>=0.03 / spread<=0.05 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| NCAAF / all / ask=0.05-0.25 / steam>=0.03 / spread<=0.05 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| NCAAF / all / ask=0.05-0.25 / steam>=0.04 / spread<=0.03 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| NCAAF / all / ask=0.05-0.25 / steam>=0.04 / spread<=0.03 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| NCAAF / all / ask=0.05-0.25 / steam>=0.04 / spread<=0.05 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| NCAAF / all / ask=0.05-0.25 / steam>=0.04 / spread<=0.05 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| NCAAF / all / ask=0.05-0.25 / steam>=0.05 / spread<=0.03 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| NCAAF / all / ask=0.05-0.25 / steam>=0.05 / spread<=0.03 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| NCAAF / all / ask=0.05-0.25 / steam>=0.05 / spread<=0.05 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| NCAAF / all / ask=0.05-0.25 / steam>=0.05 / spread<=0.05 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| NCAAF / all / ask=0.05-0.25 / steam>=0.02 / spread<=0.05 / delay5 | 0 | 0 | — | — | — / — | — | — | — | — |
| NCAAF / all / ask=0.05-0.25 / steam>=0.02 / spread<=0.05 / delay15 | 0 | 0 | — | — | — / — | — | — | — | — |
| NCAAF / all / ask=0.25-0.50 / steam>=0.02 / spread<=0.03 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| NCAAF / all / ask=0.25-0.50 / steam>=0.02 / spread<=0.03 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| NCAAF / all / ask=0.25-0.50 / steam>=0.02 / spread<=0.05 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| NCAAF / all / ask=0.25-0.50 / steam>=0.02 / spread<=0.05 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| NCAAF / all / ask=0.25-0.50 / steam>=0.03 / spread<=0.03 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| NCAAF / all / ask=0.25-0.50 / steam>=0.03 / spread<=0.03 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| NCAAF / all / ask=0.25-0.50 / steam>=0.03 / spread<=0.05 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| NCAAF / all / ask=0.25-0.50 / steam>=0.03 / spread<=0.05 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| NCAAF / all / ask=0.25-0.50 / steam>=0.04 / spread<=0.03 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| NCAAF / all / ask=0.25-0.50 / steam>=0.04 / spread<=0.03 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| NCAAF / all / ask=0.25-0.50 / steam>=0.04 / spread<=0.05 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| NCAAF / all / ask=0.25-0.50 / steam>=0.04 / spread<=0.05 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| NCAAF / all / ask=0.25-0.50 / steam>=0.05 / spread<=0.03 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| NCAAF / all / ask=0.25-0.50 / steam>=0.05 / spread<=0.03 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| NCAAF / all / ask=0.25-0.50 / steam>=0.05 / spread<=0.05 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| NCAAF / all / ask=0.25-0.50 / steam>=0.05 / spread<=0.05 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| NCAAF / all / ask=0.25-0.50 / steam>=0.02 / spread<=0.05 / delay5 | 0 | 0 | — | — | — / — | — | — | — | — |
| NCAAF / all / ask=0.25-0.50 / steam>=0.02 / spread<=0.05 / delay15 | 0 | 0 | — | — | — / — | — | — | — | — |
| NCAAF / all / ask=0.50-0.80 / steam>=0.02 / spread<=0.03 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| NCAAF / all / ask=0.50-0.80 / steam>=0.02 / spread<=0.03 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| NCAAF / all / ask=0.50-0.80 / steam>=0.02 / spread<=0.05 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| NCAAF / all / ask=0.50-0.80 / steam>=0.02 / spread<=0.05 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| NCAAF / all / ask=0.50-0.80 / steam>=0.03 / spread<=0.03 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| NCAAF / all / ask=0.50-0.80 / steam>=0.03 / spread<=0.03 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| NCAAF / all / ask=0.50-0.80 / steam>=0.03 / spread<=0.05 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| NCAAF / all / ask=0.50-0.80 / steam>=0.03 / spread<=0.05 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| NCAAF / all / ask=0.50-0.80 / steam>=0.04 / spread<=0.03 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| NCAAF / all / ask=0.50-0.80 / steam>=0.04 / spread<=0.03 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| NCAAF / all / ask=0.50-0.80 / steam>=0.04 / spread<=0.05 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| NCAAF / all / ask=0.50-0.80 / steam>=0.04 / spread<=0.05 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| NCAAF / all / ask=0.50-0.80 / steam>=0.05 / spread<=0.03 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| NCAAF / all / ask=0.50-0.80 / steam>=0.05 / spread<=0.03 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| NCAAF / all / ask=0.50-0.80 / steam>=0.05 / spread<=0.05 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| NCAAF / all / ask=0.50-0.80 / steam>=0.05 / spread<=0.05 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| NCAAF / all / ask=0.50-0.80 / steam>=0.02 / spread<=0.05 / delay5 | 0 | 0 | — | — | — / — | — | — | — | — |
| NCAAF / all / ask=0.50-0.80 / steam>=0.02 / spread<=0.05 / delay15 | 0 | 0 | — | — | — / — | — | — | — | — |
| NCAAF / all / ask=0.80-0.95 / steam>=0.02 / spread<=0.03 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| NCAAF / all / ask=0.80-0.95 / steam>=0.02 / spread<=0.03 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| NCAAF / all / ask=0.80-0.95 / steam>=0.02 / spread<=0.05 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| NCAAF / all / ask=0.80-0.95 / steam>=0.02 / spread<=0.05 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| NCAAF / all / ask=0.80-0.95 / steam>=0.03 / spread<=0.03 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| NCAAF / all / ask=0.80-0.95 / steam>=0.03 / spread<=0.03 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| NCAAF / all / ask=0.80-0.95 / steam>=0.03 / spread<=0.05 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| NCAAF / all / ask=0.80-0.95 / steam>=0.03 / spread<=0.05 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| NCAAF / all / ask=0.80-0.95 / steam>=0.04 / spread<=0.03 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| NCAAF / all / ask=0.80-0.95 / steam>=0.04 / spread<=0.03 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| NCAAF / all / ask=0.80-0.95 / steam>=0.04 / spread<=0.05 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| NCAAF / all / ask=0.80-0.95 / steam>=0.04 / spread<=0.05 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| NCAAF / all / ask=0.80-0.95 / steam>=0.05 / spread<=0.03 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| NCAAF / all / ask=0.80-0.95 / steam>=0.05 / spread<=0.03 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| NCAAF / all / ask=0.80-0.95 / steam>=0.05 / spread<=0.05 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| NCAAF / all / ask=0.80-0.95 / steam>=0.05 / spread<=0.05 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| NCAAF / all / ask=0.80-0.95 / steam>=0.02 / spread<=0.05 / delay5 | 0 | 0 | — | — | — / — | — | — | — | — |
| NCAAF / all / ask=0.80-0.95 / steam>=0.02 / spread<=0.05 / delay15 | 0 | 0 | — | — | — / — | — | — | — | — |

### MLB

| Test | Bets | Signals | Fill rate | ROI | t game / date | ROI excl. top | LODO min | CLV (pp) | EV at close |
|---|---|---|---|---|---|---|---|---|---|
| MLB / all / ask=all / steam>=0.02 / spread<=0.03 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / all / ask=all / steam>=0.02 / spread<=0.03 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / all / ask=all / steam>=0.02 / spread<=0.05 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / all / ask=all / steam>=0.02 / spread<=0.05 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / all / ask=all / steam>=0.03 / spread<=0.03 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / all / ask=all / steam>=0.03 / spread<=0.03 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / all / ask=all / steam>=0.03 / spread<=0.05 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / all / ask=all / steam>=0.03 / spread<=0.05 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / all / ask=all / steam>=0.04 / spread<=0.03 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / all / ask=all / steam>=0.04 / spread<=0.03 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / all / ask=all / steam>=0.04 / spread<=0.05 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / all / ask=all / steam>=0.04 / spread<=0.05 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / all / ask=all / steam>=0.05 / spread<=0.03 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / all / ask=all / steam>=0.05 / spread<=0.03 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / all / ask=all / steam>=0.05 / spread<=0.05 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / all / ask=all / steam>=0.05 / spread<=0.05 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / all / ask=all / steam>=0.02 / spread<=0.05 / delay5 | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / all / ask=all / steam>=0.02 / spread<=0.05 / delay15 | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / all / ask=0.05-0.25 / steam>=0.02 / spread<=0.03 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / all / ask=0.05-0.25 / steam>=0.02 / spread<=0.03 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / all / ask=0.05-0.25 / steam>=0.02 / spread<=0.05 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / all / ask=0.05-0.25 / steam>=0.02 / spread<=0.05 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / all / ask=0.05-0.25 / steam>=0.03 / spread<=0.03 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / all / ask=0.05-0.25 / steam>=0.03 / spread<=0.03 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / all / ask=0.05-0.25 / steam>=0.03 / spread<=0.05 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / all / ask=0.05-0.25 / steam>=0.03 / spread<=0.05 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / all / ask=0.05-0.25 / steam>=0.04 / spread<=0.03 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / all / ask=0.05-0.25 / steam>=0.04 / spread<=0.03 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / all / ask=0.05-0.25 / steam>=0.04 / spread<=0.05 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / all / ask=0.05-0.25 / steam>=0.04 / spread<=0.05 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / all / ask=0.05-0.25 / steam>=0.05 / spread<=0.03 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / all / ask=0.05-0.25 / steam>=0.05 / spread<=0.03 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / all / ask=0.05-0.25 / steam>=0.05 / spread<=0.05 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / all / ask=0.05-0.25 / steam>=0.05 / spread<=0.05 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / all / ask=0.05-0.25 / steam>=0.02 / spread<=0.05 / delay5 | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / all / ask=0.05-0.25 / steam>=0.02 / spread<=0.05 / delay15 | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / all / ask=0.25-0.50 / steam>=0.02 / spread<=0.03 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / all / ask=0.25-0.50 / steam>=0.02 / spread<=0.03 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / all / ask=0.25-0.50 / steam>=0.02 / spread<=0.05 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / all / ask=0.25-0.50 / steam>=0.02 / spread<=0.05 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / all / ask=0.25-0.50 / steam>=0.03 / spread<=0.03 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / all / ask=0.25-0.50 / steam>=0.03 / spread<=0.03 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / all / ask=0.25-0.50 / steam>=0.03 / spread<=0.05 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / all / ask=0.25-0.50 / steam>=0.03 / spread<=0.05 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / all / ask=0.25-0.50 / steam>=0.04 / spread<=0.03 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / all / ask=0.25-0.50 / steam>=0.04 / spread<=0.03 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / all / ask=0.25-0.50 / steam>=0.04 / spread<=0.05 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / all / ask=0.25-0.50 / steam>=0.04 / spread<=0.05 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / all / ask=0.25-0.50 / steam>=0.05 / spread<=0.03 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / all / ask=0.25-0.50 / steam>=0.05 / spread<=0.03 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / all / ask=0.25-0.50 / steam>=0.05 / spread<=0.05 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / all / ask=0.25-0.50 / steam>=0.05 / spread<=0.05 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / all / ask=0.25-0.50 / steam>=0.02 / spread<=0.05 / delay5 | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / all / ask=0.25-0.50 / steam>=0.02 / spread<=0.05 / delay15 | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / all / ask=0.50-0.80 / steam>=0.02 / spread<=0.03 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / all / ask=0.50-0.80 / steam>=0.02 / spread<=0.03 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / all / ask=0.50-0.80 / steam>=0.02 / spread<=0.05 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / all / ask=0.50-0.80 / steam>=0.02 / spread<=0.05 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / all / ask=0.50-0.80 / steam>=0.03 / spread<=0.03 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / all / ask=0.50-0.80 / steam>=0.03 / spread<=0.03 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / all / ask=0.50-0.80 / steam>=0.03 / spread<=0.05 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / all / ask=0.50-0.80 / steam>=0.03 / spread<=0.05 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / all / ask=0.50-0.80 / steam>=0.04 / spread<=0.03 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / all / ask=0.50-0.80 / steam>=0.04 / spread<=0.03 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / all / ask=0.50-0.80 / steam>=0.04 / spread<=0.05 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / all / ask=0.50-0.80 / steam>=0.04 / spread<=0.05 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / all / ask=0.50-0.80 / steam>=0.05 / spread<=0.03 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / all / ask=0.50-0.80 / steam>=0.05 / spread<=0.03 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / all / ask=0.50-0.80 / steam>=0.05 / spread<=0.05 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / all / ask=0.50-0.80 / steam>=0.05 / spread<=0.05 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / all / ask=0.50-0.80 / steam>=0.02 / spread<=0.05 / delay5 | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / all / ask=0.50-0.80 / steam>=0.02 / spread<=0.05 / delay15 | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / all / ask=0.80-0.95 / steam>=0.02 / spread<=0.03 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / all / ask=0.80-0.95 / steam>=0.02 / spread<=0.03 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / all / ask=0.80-0.95 / steam>=0.02 / spread<=0.05 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / all / ask=0.80-0.95 / steam>=0.02 / spread<=0.05 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / all / ask=0.80-0.95 / steam>=0.03 / spread<=0.03 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / all / ask=0.80-0.95 / steam>=0.03 / spread<=0.03 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / all / ask=0.80-0.95 / steam>=0.03 / spread<=0.05 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / all / ask=0.80-0.95 / steam>=0.03 / spread<=0.05 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / all / ask=0.80-0.95 / steam>=0.04 / spread<=0.03 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / all / ask=0.80-0.95 / steam>=0.04 / spread<=0.03 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / all / ask=0.80-0.95 / steam>=0.04 / spread<=0.05 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / all / ask=0.80-0.95 / steam>=0.04 / spread<=0.05 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / all / ask=0.80-0.95 / steam>=0.05 / spread<=0.03 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / all / ask=0.80-0.95 / steam>=0.05 / spread<=0.03 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / all / ask=0.80-0.95 / steam>=0.05 / spread<=0.05 / contemporaneous | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / all / ask=0.80-0.95 / steam>=0.05 / spread<=0.05 / next | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / all / ask=0.80-0.95 / steam>=0.02 / spread<=0.05 / delay5 | 0 | 0 | — | — | — / — | — | — | — | — |
| MLB / all / ask=0.80-0.95 / steam>=0.02 / spread<=0.05 / delay15 | 0 | 0 | — | — | — / — | — | — | — | — |

### NCAAB — shadow

| Test | Bets | Signals | Fill rate | ROI | t game / date | ROI excl. top | LODO min | CLV (pp) | EV at close |
|---|---|---|---|---|---|---|---|---|---|
| NCAAB / all / ask=all / steam>=0.02 / spread<=0.03 / contemporaneous | 719 | 719 | +100.0% | -5.5% | -0.56 / -0.59 | -6.8% | -16.9% | +0.58 | -4.8% |
| NCAAB / all / ask=all / steam>=0.02 / spread<=0.03 / next | 620 | 719 | +86.2% | -7.6% | -0.78 / -0.80 | -9.1% | -19.2% | +0.54 | -4.6% |
| NCAAB / all / ask=all / steam>=0.02 / spread<=0.05 / contemporaneous | 798 | 798 | +100.0% | -8.3% | -0.92 / -0.99 | -9.5% | -18.5% | +0.54 | -6.1% |
| NCAAB / all / ask=all / steam>=0.02 / spread<=0.05 / next | 720 | 798 | +90.2% | -11.3% | -1.28 / -1.36 | -12.6% | -22.1% | +0.58 | -5.7% |
| NCAAB / all / ask=all / steam>=0.03 / spread<=0.03 / contemporaneous | 428 | 428 | +100.0% | -7.5% | -0.77 / -0.99 | -8.9% | -15.8% | +0.63 | -4.0% |
| NCAAB / all / ask=all / steam>=0.03 / spread<=0.03 / next | 373 | 428 | +87.1% | -9.1% | -0.89 / -1.19 | -10.7% | -17.9% | +0.57 | -4.0% |
| NCAAB / all / ask=all / steam>=0.03 / spread<=0.05 / contemporaneous | 491 | 491 | +100.0% | -11.1% | -1.29 / -1.86 | -12.3% | -17.7% | +0.62 | -5.3% |
| NCAAB / all / ask=all / steam>=0.03 / spread<=0.05 / next | 439 | 491 | +89.4% | -12.1% | -1.30 / -1.87 | -13.4% | -20.3% | +0.68 | -5.0% |
| NCAAB / all / ask=all / steam>=0.04 / spread<=0.03 / contemporaneous | 254 | 254 | +100.0% | -8.2% | -0.62 / -0.83 | -10.5% | -17.4% | +0.71 | -3.6% |
| NCAAB / all / ask=all / steam>=0.04 / spread<=0.03 / next | 214 | 254 | +84.3% | -5.3% | -0.37 / -0.56 | -8.0% | -14.9% | +0.65 | -3.4% |
| NCAAB / all / ask=all / steam>=0.04 / spread<=0.05 / contemporaneous | 282 | 282 | +100.0% | -11.4% | -0.97 / -1.28 | -13.5% | -20.3% | +0.85 | -4.2% |
| NCAAB / all / ask=all / steam>=0.04 / spread<=0.05 / next | 256 | 282 | +90.8% | -8.1% | -0.65 / -1.00 | -10.4% | -15.6% | +0.92 | -4.0% |
| NCAAB / all / ask=all / steam>=0.05 / spread<=0.03 / contemporaneous | 143 | 143 | +100.0% | -7.0% | -0.41 / -0.48 | -11.1% | -23.1% | +0.98 | -2.4% |
| NCAAB / all / ask=all / steam>=0.05 / spread<=0.03 / next | 123 | 143 | +86.0% | +1.9% | +0.10 / +0.13 | -2.7% | -14.5% | +1.04 | -2.0% |
| NCAAB / all / ask=all / steam>=0.05 / spread<=0.05 / contemporaneous | 161 | 161 | +100.0% | -14.3% | -0.98 / -1.05 | -18.0% | -28.7% | +1.03 | -3.5% |
| NCAAB / all / ask=all / steam>=0.05 / spread<=0.05 / next | 149 | 161 | +92.5% | -8.3% | -0.54 / -0.64 | -12.2% | -23.1% | +1.12 | -3.5% |
| NCAAB / all / ask=all / steam>=0.02 / spread<=0.05 / delay5 | 720 | 798 | +90.2% | -11.3% | -1.28 / -1.36 | -12.6% | -22.1% | +0.58 | -5.7% |
| NCAAB / all / ask=all / steam>=0.02 / spread<=0.05 / delay15 | 720 | 798 | +90.2% | -11.3% | -1.28 / -1.36 | -12.6% | -22.1% | +0.58 | -5.7% |
| NCAAB / all / ask=0.05-0.25 / steam>=0.02 / spread<=0.03 / contemporaneous | 198 | 198 | +100.0% | +2.1% | +0.07 / +0.09 | -2.7% | -22.5% | +0.63 | -8.8% |
| NCAAB / all / ask=0.05-0.25 / steam>=0.02 / spread<=0.03 / next | 162 | 198 | +81.8% | -5.7% | -0.21 / -0.22 | -11.6% | -38.6% | +0.63 | -8.5% |
| NCAAB / all / ask=0.05-0.25 / steam>=0.02 / spread<=0.05 / contemporaneous | 227 | 227 | +100.0% | -8.7% | -0.35 / -0.48 | -13.0% | -28.5% | +0.53 | -11.5% |
| NCAAB / all / ask=0.05-0.25 / steam>=0.02 / spread<=0.05 / next | 204 | 227 | +89.9% | -17.9% | -0.76 / -1.01 | -22.6% | -40.9% | +0.47 | -11.4% |
| NCAAB / all / ask=0.05-0.25 / steam>=0.03 / spread<=0.03 / contemporaneous | 95 | 95 | +100.0% | -10.4% | -0.38 / -0.76 | -16.7% | -16.2% | +0.97 | -5.7% |
| NCAAB / all / ask=0.05-0.25 / steam>=0.03 / spread<=0.03 / next | 81 | 95 | +85.3% | -15.6% | -0.53 / -1.10 | -22.9% | -26.4% | +0.91 | -5.8% |
| NCAAB / all / ask=0.05-0.25 / steam>=0.03 / spread<=0.05 / contemporaneous | 116 | 116 | +100.0% | -26.5% | -1.24 / -2.54 | -31.7% | -32.0% | +0.76 | -9.1% |
| NCAAB / all / ask=0.05-0.25 / steam>=0.03 / spread<=0.05 / next | 104 | 116 | +89.7% | -25.7% | -1.14 / -2.81 | -31.5% | -32.4% | +0.65 | -9.2% |
| NCAAB / all / ask=0.05-0.25 / steam>=0.04 / spread<=0.03 / contemporaneous | 46 | 46 | +100.0% | +11.7% | +0.26 / +0.66 | -0.8% | +0.2% | +1.17 | -4.3% |
| NCAAB / all / ask=0.05-0.25 / steam>=0.04 / spread<=0.03 / next | 41 | 46 | +89.1% | +12.1% | +0.25 / +0.63 | -1.9% | -0.0% | +1.36 | -2.5% |
| NCAAB / all / ask=0.05-0.25 / steam>=0.04 / spread<=0.05 / contemporaneous | 54 | 54 | +100.0% | -4.9% | -0.14 / -0.33 | -15.8% | -13.4% | +1.03 | -6.4% |
| NCAAB / all / ask=0.05-0.25 / steam>=0.04 / spread<=0.05 / next | 51 | 54 | +94.4% | -2.1% | -0.06 / -0.13 | -13.6% | -12.1% | +1.05 | -6.0% |
| NCAAB / all / ask=0.05-0.25 / steam>=0.05 / spread<=0.03 / contemporaneous | 19 | 19 | +100.0% | +15.6% | +0.17 / +0.23 | -15.4% | -58.5% | +2.14 | +2.5% |
| NCAAB / all / ask=0.05-0.25 / steam>=0.05 / spread<=0.03 / next | 17 | 19 | +89.5% | +29.2% | +0.28 / +0.32 | -4.8% | -58.5% | +2.71 | +5.3% |
| NCAAB / all / ask=0.05-0.25 / steam>=0.05 / spread<=0.05 / contemporaneous | 24 | 24 | +100.0% | -8.5% | -0.14 / -0.18 | -33.8% | -64.4% | +1.57 | -2.7% |
| NCAAB / all / ask=0.05-0.25 / steam>=0.05 / spread<=0.05 / next | 23 | 24 | +95.8% | -4.5% | -0.07 / -0.08 | -30.8% | -64.4% | +1.64 | -3.2% |
| NCAAB / all / ask=0.05-0.25 / steam>=0.02 / spread<=0.05 / delay5 | 204 | 227 | +89.9% | -17.9% | -0.76 / -1.01 | -22.6% | -40.9% | +0.47 | -11.4% |
| NCAAB / all / ask=0.05-0.25 / steam>=0.02 / spread<=0.05 / delay15 | 204 | 227 | +89.9% | -17.9% | -0.76 / -1.01 | -22.6% | -40.9% | +0.47 | -11.4% |
| NCAAB / all / ask=0.25-0.50 / steam>=0.02 / spread<=0.03 / contemporaneous | 181 | 181 | +100.0% | -22.2% | -1.60 / -3.93 | -23.9% | -26.0% | +0.57 | -5.3% |
| NCAAB / all / ask=0.25-0.50 / steam>=0.02 / spread<=0.03 / next | 154 | 181 | +85.1% | -27.0% | -1.80 / -4.15 | -29.0% | -31.8% | +0.59 | -5.0% |
| NCAAB / all / ask=0.25-0.50 / steam>=0.02 / spread<=0.05 / contemporaneous | 199 | 199 | +100.0% | -21.7% | -1.70 / -4.22 | -23.3% | -26.2% | +0.55 | -6.3% |
| NCAAB / all / ask=0.25-0.50 / steam>=0.02 / spread<=0.05 / next | 178 | 199 | +89.4% | -27.4% | -2.06 / -5.80 | -29.2% | -30.5% | +0.60 | -5.9% |
| NCAAB / all / ask=0.25-0.50 / steam>=0.03 / spread<=0.03 / contemporaneous | 128 | 128 | +100.0% | -13.2% | -0.78 / -1.12 | -15.5% | -22.6% | +0.59 | -5.2% |
| NCAAB / all / ask=0.25-0.50 / steam>=0.03 / spread<=0.03 / next | 109 | 128 | +85.2% | -18.2% | -1.05 / -1.70 | -20.9% | -25.0% | +0.58 | -5.2% |
| NCAAB / all / ask=0.25-0.50 / steam>=0.03 / spread<=0.05 / contemporaneous | 143 | 143 | +100.0% | -12.5% | -0.78 / -1.37 | -14.5% | -20.8% | +0.58 | -6.2% |
| NCAAB / all / ask=0.25-0.50 / steam>=0.03 / spread<=0.05 / next | 127 | 143 | +88.8% | -18.5% | -1.09 / -1.94 | -20.9% | -26.9% | +0.68 | -5.7% |
| NCAAB / all / ask=0.25-0.50 / steam>=0.04 / spread<=0.03 / contemporaneous | 85 | 85 | +100.0% | -24.5% | -1.36 / -1.92 | -28.2% | -30.5% | +0.76 | -4.8% |
| NCAAB / all / ask=0.25-0.50 / steam>=0.04 / spread<=0.03 / next | 65 | 85 | +76.5% | -17.8% | -0.85 / -1.23 | -22.2% | -27.7% | +0.65 | -5.0% |
| NCAAB / all / ask=0.25-0.50 / steam>=0.04 / spread<=0.05 / contemporaneous | 93 | 93 | +100.0% | -23.9% | -1.39 / -2.42 | -27.2% | -29.2% | +0.90 | -5.2% |
| NCAAB / all / ask=0.25-0.50 / steam>=0.04 / spread<=0.05 / next | 81 | 93 | +87.1% | -18.0% | -0.94 / -1.81 | -21.5% | -23.8% | +0.88 | -5.2% |
| NCAAB / all / ask=0.25-0.50 / steam>=0.05 / spread<=0.03 / contemporaneous | 53 | 53 | +100.0% | -25.0% | -1.07 / -1.17 | -30.4% | -47.6% | +1.06 | -4.2% |
| NCAAB / all / ask=0.25-0.50 / steam>=0.05 / spread<=0.03 / next | 41 | 53 | +77.4% | -10.8% | -0.37 / -0.42 | -17.4% | -28.6% | +1.19 | -3.5% |
| NCAAB / all / ask=0.25-0.50 / steam>=0.05 / spread<=0.05 / contemporaneous | 59 | 59 | +100.0% | -29.2% | -1.40 / -1.52 | -34.0% | -49.3% | +0.99 | -5.2% |
| NCAAB / all / ask=0.25-0.50 / steam>=0.05 / spread<=0.05 / next | 52 | 59 | +88.1% | -19.7% | -0.84 / -0.95 | -25.1% | -40.6% | +0.95 | -5.1% |
| NCAAB / all / ask=0.25-0.50 / steam>=0.02 / spread<=0.05 / delay5 | 178 | 199 | +89.4% | -27.4% | -2.06 / -5.80 | -29.2% | -30.5% | +0.60 | -5.9% |
| NCAAB / all / ask=0.25-0.50 / steam>=0.02 / spread<=0.05 / delay15 | 178 | 199 | +89.4% | -27.4% | -2.06 / -5.80 | -29.2% | -30.5% | +0.60 | -5.9% |
| NCAAB / all / ask=0.50-0.80 / steam>=0.02 / spread<=0.03 / contemporaneous | 210 | 210 | +100.0% | -0.2% | -0.03 / -0.02 | -0.6% | -15.9% | +0.75 | -2.8% |
| NCAAB / all / ask=0.50-0.80 / steam>=0.02 / spread<=0.03 / next | 183 | 210 | +87.1% | -0.3% | -0.05 / -0.03 | -0.9% | -13.9% | +0.64 | -2.9% |
| NCAAB / all / ask=0.50-0.80 / steam>=0.02 / spread<=0.05 / contemporaneous | 230 | 230 | +100.0% | +0.4% | +0.06 / +0.03 | -0.0% | -14.3% | +0.72 | -3.4% |
| NCAAB / all / ask=0.50-0.80 / steam>=0.02 / spread<=0.05 / next | 207 | 230 | +90.0% | +1.4% | +0.21 / +0.14 | +0.9% | -11.7% | +0.82 | -3.1% |
| NCAAB / all / ask=0.50-0.80 / steam>=0.03 / spread<=0.03 / contemporaneous | 143 | 143 | +100.0% | -4.3% | -0.51 / -0.37 | -5.0% | -19.9% | +0.52 | -3.0% |
| NCAAB / all / ask=0.50-0.80 / steam>=0.03 / spread<=0.03 / next | 126 | 143 | +88.1% | -5.0% | -0.54 / -0.48 | -5.8% | -18.6% | +0.44 | -3.1% |
| NCAAB / all / ask=0.50-0.80 / steam>=0.03 / spread<=0.05 / contemporaneous | 160 | 160 | +100.0% | -3.2% | -0.40 / -0.29 | -3.8% | -18.2% | +0.57 | -3.5% |
| NCAAB / all / ask=0.50-0.80 / steam>=0.03 / spread<=0.05 / next | 143 | 160 | +89.4% | -3.2% | -0.38 / -0.31 | -4.0% | -17.4% | +0.71 | -3.2% |
| NCAAB / all / ask=0.50-0.80 / steam>=0.04 / spread<=0.03 / contemporaneous | 94 | 94 | +100.0% | -7.6% | -0.76 / -0.57 | -8.7% | -25.8% | +0.48 | -3.0% |
| NCAAB / all / ask=0.50-0.80 / steam>=0.04 / spread<=0.03 / next | 78 | 94 | +83.0% | -4.3% | -0.40 / -0.38 | -5.5% | -19.2% | +0.35 | -3.2% |
| NCAAB / all / ask=0.50-0.80 / steam>=0.04 / spread<=0.05 / contemporaneous | 105 | 105 | +100.0% | -8.1% | -0.80 / -0.54 | -9.0% | -28.1% | +0.76 | -3.2% |
| NCAAB / all / ask=0.50-0.80 / steam>=0.04 / spread<=0.05 / next | 92 | 105 | +87.6% | -3.7% | -0.35 / -0.26 | -4.9% | -22.6% | +0.91 | -2.9% |
| NCAAB / all / ask=0.50-0.80 / steam>=0.05 / spread<=0.03 / contemporaneous | 55 | 55 | +100.0% | -4.6% | -0.37 / -0.23 | -6.5% | -27.4% | +0.50 | -3.0% |
| NCAAB / all / ask=0.50-0.80 / steam>=0.05 / spread<=0.03 / next | 48 | 55 | +87.3% | +0.1% | +0.01 / +0.01 | -1.9% | -19.0% | +0.43 | -3.1% |
| NCAAB / all / ask=0.50-0.80 / steam>=0.05 / spread<=0.05 / contemporaneous | 61 | 61 | +100.0% | -7.7% | -0.57 / -0.33 | -9.4% | -34.5% | +0.79 | -3.2% |
| NCAAB / all / ask=0.50-0.80 / steam>=0.05 / spread<=0.05 / next | 56 | 61 | +91.8% | -1.7% | -0.13 / -0.08 | -3.6% | -27.8% | +1.03 | -2.8% |
| NCAAB / all / ask=0.50-0.80 / steam>=0.02 / spread<=0.05 / delay5 | 207 | 230 | +90.0% | +1.4% | +0.21 / +0.14 | +0.9% | -11.7% | +0.82 | -3.1% |
| NCAAB / all / ask=0.50-0.80 / steam>=0.02 / spread<=0.05 / delay15 | 207 | 230 | +90.0% | +1.4% | +0.21 / +0.14 | +0.9% | -11.7% | +0.82 | -3.1% |
| NCAAB / all / ask=0.80-0.95 / steam>=0.02 / spread<=0.03 / contemporaneous | 168 | 168 | +100.0% | -3.3% | -0.67 / -0.58 | -3.4% | -10.1% | +0.34 | -1.8% |
| NCAAB / all / ask=0.80-0.95 / steam>=0.02 / spread<=0.03 / next | 148 | 168 | +88.1% | -1.8% | -0.43 / -0.38 | -2.0% | -7.1% | +0.26 | -1.8% |
| NCAAB / all / ask=0.80-0.95 / steam>=0.02 / spread<=0.05 / contemporaneous | 188 | 188 | +100.0% | -3.7% | -0.81 / -0.65 | -3.9% | -11.1% | +0.41 | -2.1% |
| NCAAB / all / ask=0.80-0.95 / steam>=0.02 / spread<=0.05 / next | 170 | 188 | +90.4% | -3.5% | -0.71 / -0.57 | -3.7% | -11.0% | +0.39 | -2.1% |
| NCAAB / all / ask=0.80-0.95 / steam>=0.03 / spread<=0.03 / contemporaneous | 86 | 86 | +100.0% | -2.6% | -0.38 / -0.32 | -2.9% | -13.2% | +0.38 | -1.8% |
| NCAAB / all / ask=0.80-0.95 / steam>=0.03 / spread<=0.03 / next | 72 | 86 | +83.7% | -1.4% | -0.28 / -0.21 | -1.8% | -10.6% | +0.33 | -1.8% |
| NCAAB / all / ask=0.80-0.95 / steam>=0.03 / spread<=0.05 / contemporaneous | 100 | 100 | +100.0% | -3.3% | -0.54 / -0.51 | -3.5% | -11.6% | +0.47 | -2.1% |
| NCAAB / all / ask=0.80-0.95 / steam>=0.03 / spread<=0.05 / next | 86 | 100 | +86.0% | -4.8% | -0.68 / -0.67 | -5.1% | -14.1% | +0.53 | -1.9% |
| NCAAB / all / ask=0.80-0.95 / steam>=0.04 / spread<=0.03 / contemporaneous | 42 | 42 | +100.0% | -1.2% | -0.13 / -0.12 | -1.8% | -9.2% | +0.60 | -1.5% |
| NCAAB / all / ask=0.80-0.95 / steam>=0.04 / spread<=0.03 / next | 39 | 42 | +92.9% | -3.0% | -0.31 / -0.30 | -3.7% | -10.5% | +0.59 | -1.5% |
| NCAAB / all / ask=0.80-0.95 / steam>=0.04 / spread<=0.05 / contemporaneous | 46 | 46 | +100.0% | -2.0% | -0.23 / -0.29 | -2.5% | -6.5% | +0.66 | -1.8% |
| NCAAB / all / ask=0.80-0.95 / steam>=0.04 / spread<=0.05 / next | 44 | 46 | +95.7% | -2.8% | -0.31 / -0.40 | -3.4% | -6.6% | +0.75 | -1.7% |
| NCAAB / all / ask=0.80-0.95 / steam>=0.05 / spread<=0.03 / contemporaneous | 23 | 23 | +100.0% | +6.1% | +0.80 / +0.92 | +5.3% | +2.2% | +0.91 | -1.2% |
| NCAAB / all / ask=0.80-0.95 / steam>=0.05 / spread<=0.03 / next | 22 | 23 | +95.7% | +5.3% | +0.68 / +0.75 | +4.5% | +0.8% | +1.03 | -1.1% |
| NCAAB / all / ask=0.80-0.95 / steam>=0.05 / spread<=0.05 / contemporaneous | 26 | 26 | +100.0% | +3.1% | +0.38 / +0.38 | +2.3% | -2.7% | +1.02 | -1.3% |
| NCAAB / all / ask=0.80-0.95 / steam>=0.05 / spread<=0.05 / next | 25 | 26 | +96.2% | +2.3% | +0.28 / +0.27 | +1.5% | -4.2% | +1.20 | -1.2% |
| NCAAB / all / ask=0.80-0.95 / steam>=0.02 / spread<=0.05 / delay5 | 170 | 188 | +90.4% | -3.5% | -0.71 / -0.57 | -3.7% | -11.0% | +0.39 | -2.1% |
| NCAAB / all / ask=0.80-0.95 / steam>=0.02 / spread<=0.05 / delay15 | 170 | 188 | +90.4% | -3.5% | -0.71 / -0.57 | -3.7% | -11.0% | +0.39 | -2.1% |

### One contract per game

| Test | Bets | Signals | Fill rate | ROI | t game / date | ROI excl. top | LODO min | CLV (pp) | EV at close |
|---|---|---|---|---|---|---|---|---|---|
| CORE5 / one_per_game / ask=all / steam>=0.02 / spread<=0.05 / contemporaneous | 239 | 239 | +100.0% | +0.5% | +0.06 / +0.05 | -6.9% | -8.1% | +0.21 | -4.8% |
| CORE5 / one_per_game / ask=all / steam>=0.02 / spread<=0.05 / next | 163 | 239 | +68.2% | +2.8% | +0.21 / +0.18 | -8.2% | -11.3% | +0.23 | -3.9% |
| CORE5 / one_per_game / ask=all / steam>=0.02 / spread<=0.05 / delay5 | 163 | 239 | +68.2% | +2.8% | +0.21 / +0.18 | -8.2% | -11.3% | +0.23 | -3.9% |
| CORE5 / one_per_game / ask=all / steam>=0.02 / spread<=0.05 / delay15 | 163 | 239 | +68.2% | +2.8% | +0.21 / +0.18 | -8.2% | -11.3% | +0.23 | -3.9% |
| CORE5 / one_per_game / ask=all / steam>=0.03 / spread<=0.05 / contemporaneous | 181 | 181 | +100.0% | -7.2% | -0.90 / -0.79 | -10.0% | -11.9% | +0.12 | -4.7% |
| CORE5 / one_per_game / ask=all / steam>=0.03 / spread<=0.05 / next | 118 | 181 | +65.2% | -1.3% | -0.13 / -0.11 | -5.5% | -8.1% | -0.05 | -4.8% |
| CORE5 / one_per_game / ask=all / steam>=0.03 / spread<=0.05 / delay5 | 118 | 181 | +65.2% | -1.3% | -0.13 / -0.11 | -5.5% | -8.1% | -0.05 | -4.8% |
| CORE5 / one_per_game / ask=all / steam>=0.03 / spread<=0.05 / delay15 | 118 | 181 | +65.2% | -1.3% | -0.13 / -0.11 | -5.5% | -8.1% | -0.05 | -4.8% |
| CORE5 / one_per_game / ask=all / steam>=0.04 / spread<=0.05 / contemporaneous | 130 | 130 | +100.0% | +3.0% | +0.29 / +0.25 | -1.1% | -3.2% | +0.24 | -4.7% |
| CORE5 / one_per_game / ask=all / steam>=0.04 / spread<=0.05 / next | 82 | 130 | +63.1% | +20.2% | +1.45 / +1.17 | +13.9% | +11.7% | -0.02 | -5.0% |
| CORE5 / one_per_game / ask=all / steam>=0.04 / spread<=0.05 / delay5 | 82 | 130 | +63.1% | +20.2% | +1.45 / +1.17 | +13.9% | +11.7% | -0.02 | -5.0% |
| CORE5 / one_per_game / ask=all / steam>=0.04 / spread<=0.05 / delay15 | 82 | 130 | +63.1% | +20.2% | +1.45 / +1.17 | +13.9% | +11.7% | -0.02 | -5.0% |
| CORE5 / one_per_game / ask=all / steam>=0.05 / spread<=0.05 / contemporaneous | 90 | 90 | +100.0% | -19.8% | -1.90 / -1.76 | -24.0% | -25.4% | +0.41 | -4.5% |
| CORE5 / one_per_game / ask=all / steam>=0.05 / spread<=0.05 / next | 50 | 90 | +55.6% | -4.7% | -0.30 / -0.29 | -11.5% | -14.6% | +0.29 | -4.5% |
| CORE5 / one_per_game / ask=all / steam>=0.05 / spread<=0.05 / delay5 | 50 | 90 | +55.6% | -4.7% | -0.30 / -0.29 | -11.5% | -14.6% | +0.29 | -4.5% |
| CORE5 / one_per_game / ask=all / steam>=0.05 / spread<=0.05 / delay15 | 50 | 90 | +55.6% | -4.7% | -0.30 / -0.29 | -11.5% | -14.6% | +0.29 | -4.5% |
| CORE5 / one_per_game / ask=0.05-0.25 / steam>=0.02 / spread<=0.05 / contemporaneous | 173 | 173 | +100.0% | +3.6% | +0.21 / +0.18 | -6.7% | -13.2% | +0.16 | -9.1% |
| CORE5 / one_per_game / ask=0.05-0.25 / steam>=0.02 / spread<=0.05 / next | 112 | 173 | +64.7% | +18.8% | +0.77 / +0.67 | +3.0% | -6.8% | +0.18 | -8.6% |
| CORE5 / one_per_game / ask=0.05-0.25 / steam>=0.02 / spread<=0.05 / delay5 | 112 | 173 | +64.7% | +18.8% | +0.77 / +0.67 | +3.0% | -6.8% | +0.18 | -8.6% |
| CORE5 / one_per_game / ask=0.05-0.25 / steam>=0.02 / spread<=0.05 / delay15 | 112 | 173 | +64.7% | +18.7% | +0.77 / +0.66 | +2.9% | -6.9% | +0.17 | -8.7% |
| CORE5 / one_per_game / ask=0.05-0.25 / steam>=0.03 / spread<=0.05 / contemporaneous | 112 | 112 | +100.0% | -0.7% | -0.04 / -0.04 | -6.3% | -8.4% | +0.36 | -7.9% |
| CORE5 / one_per_game / ask=0.05-0.25 / steam>=0.03 / spread<=0.05 / next | 73 | 112 | +65.2% | +9.4% | +0.41 / +0.48 | +0.0% | +0.0% | +0.36 | -7.6% |
| CORE5 / one_per_game / ask=0.05-0.25 / steam>=0.03 / spread<=0.05 / delay5 | 73 | 112 | +65.2% | +9.4% | +0.41 / +0.48 | +0.0% | +0.0% | +0.36 | -7.6% |
| CORE5 / one_per_game / ask=0.05-0.25 / steam>=0.03 / spread<=0.05 / delay15 | 73 | 112 | +65.2% | +9.4% | +0.41 / +0.48 | +0.0% | +0.0% | +0.36 | -7.6% |
| CORE5 / one_per_game / ask=0.05-0.25 / steam>=0.04 / spread<=0.05 / contemporaneous | 65 | 65 | +100.0% | -23.7% | -1.11 / -1.16 | -32.4% | -34.7% | +0.29 | -8.2% |
| CORE5 / one_per_game / ask=0.05-0.25 / steam>=0.04 / spread<=0.05 / next | 35 | 65 | +53.8% | +5.2% | +0.15 / +0.15 | -10.3% | -14.9% | +0.30 | -7.4% |
| CORE5 / one_per_game / ask=0.05-0.25 / steam>=0.04 / spread<=0.05 / delay5 | 35 | 65 | +53.8% | +5.2% | +0.15 / +0.15 | -10.3% | -14.9% | +0.30 | -7.4% |
| CORE5 / one_per_game / ask=0.05-0.25 / steam>=0.04 / spread<=0.05 / delay15 | 35 | 65 | +53.8% | +5.2% | +0.15 / +0.15 | -10.3% | -14.9% | +0.30 | -7.4% |
| CORE5 / one_per_game / ask=0.05-0.25 / steam>=0.05 / spread<=0.05 / contemporaneous | 39 | 39 | +100.0% | -45.6% | -1.98 / -2.00 | -56.0% | -64.0% | +0.50 | -6.9% |
| CORE5 / one_per_game / ask=0.05-0.25 / steam>=0.05 / spread<=0.05 / next | 23 | 39 | +59.0% | -9.4% | -0.26 / -0.25 | -24.9% | -38.0% | +0.60 | -5.4% |
| CORE5 / one_per_game / ask=0.05-0.25 / steam>=0.05 / spread<=0.05 / delay5 | 23 | 39 | +59.0% | -9.4% | -0.26 / -0.25 | -24.9% | -38.0% | +0.60 | -5.4% |
| CORE5 / one_per_game / ask=0.05-0.25 / steam>=0.05 / spread<=0.05 / delay15 | 23 | 39 | +59.0% | -9.4% | -0.26 / -0.25 | -24.9% | -38.0% | +0.60 | -5.4% |
| CORE5 / one_per_game / ask=0.25-0.50 / steam>=0.02 / spread<=0.05 / contemporaneous | 229 | 229 | +100.0% | +4.1% | +0.50 / +0.50 | +2.9% | +0.9% | +0.22 | -5.4% |
| CORE5 / one_per_game / ask=0.25-0.50 / steam>=0.02 / spread<=0.05 / next | 155 | 229 | +67.7% | +1.2% | +0.13 / +0.12 | -0.6% | -5.2% | +0.04 | -6.1% |
| CORE5 / one_per_game / ask=0.25-0.50 / steam>=0.02 / spread<=0.05 / delay5 | 155 | 229 | +67.7% | +1.2% | +0.13 / +0.12 | -0.6% | -5.2% | +0.04 | -6.1% |
| CORE5 / one_per_game / ask=0.25-0.50 / steam>=0.02 / spread<=0.05 / delay15 | 155 | 229 | +67.7% | +1.2% | +0.13 / +0.12 | -0.6% | -5.2% | +0.04 | -6.1% |
| CORE5 / one_per_game / ask=0.25-0.50 / steam>=0.03 / spread<=0.05 / contemporaneous | 174 | 174 | +100.0% | +6.9% | +0.73 / +0.77 | +5.3% | +2.6% | +0.11 | -5.5% |
| CORE5 / one_per_game / ask=0.25-0.50 / steam>=0.03 / spread<=0.05 / next | 110 | 174 | +63.2% | +18.3% | +1.53 / +1.61 | +15.9% | +12.7% | -0.31 | -6.8% |
| CORE5 / one_per_game / ask=0.25-0.50 / steam>=0.03 / spread<=0.05 / delay5 | 110 | 174 | +63.2% | +18.3% | +1.53 / +1.61 | +15.9% | +12.7% | -0.31 | -6.8% |
| CORE5 / one_per_game / ask=0.25-0.50 / steam>=0.03 / spread<=0.05 / delay15 | 110 | 174 | +63.2% | +18.3% | +1.53 / +1.61 | +15.9% | +12.7% | -0.31 | -6.8% |
| CORE5 / one_per_game / ask=0.25-0.50 / steam>=0.04 / spread<=0.05 / contemporaneous | 127 | 127 | +100.0% | +8.6% | +0.76 / +0.69 | +6.4% | +3.4% | +0.37 | -5.1% |
| CORE5 / one_per_game / ask=0.25-0.50 / steam>=0.04 / spread<=0.05 / next | 76 | 127 | +59.8% | +23.5% | +1.59 / +1.46 | +20.1% | +14.5% | -0.05 | -6.2% |
| CORE5 / one_per_game / ask=0.25-0.50 / steam>=0.04 / spread<=0.05 / delay5 | 76 | 127 | +59.8% | +23.5% | +1.59 / +1.46 | +20.1% | +14.5% | -0.05 | -6.2% |
| CORE5 / one_per_game / ask=0.25-0.50 / steam>=0.04 / spread<=0.05 / delay15 | 76 | 127 | +59.8% | +23.5% | +1.59 / +1.46 | +20.1% | +14.5% | -0.05 | -6.2% |
| CORE5 / one_per_game / ask=0.25-0.50 / steam>=0.05 / spread<=0.05 / contemporaneous | 85 | 85 | +100.0% | -12.0% | -0.88 / -0.98 | -15.5% | -18.6% | +0.46 | -5.2% |
| CORE5 / one_per_game / ask=0.25-0.50 / steam>=0.05 / spread<=0.05 / next | 46 | 85 | +54.1% | +15.0% | +0.76 / +0.85 | +9.1% | +7.1% | +0.19 | -6.3% |
| CORE5 / one_per_game / ask=0.25-0.50 / steam>=0.05 / spread<=0.05 / delay5 | 46 | 85 | +54.1% | +15.0% | +0.76 / +0.85 | +9.1% | +7.1% | +0.19 | -6.3% |
| CORE5 / one_per_game / ask=0.25-0.50 / steam>=0.05 / spread<=0.05 / delay15 | 46 | 85 | +54.1% | +15.0% | +0.76 / +0.85 | +9.1% | +7.1% | +0.19 | -6.3% |
| CORE5 / one_per_game / ask=0.50-0.80 / steam>=0.02 / spread<=0.05 / contemporaneous | 230 | 230 | +100.0% | +1.5% | +0.31 / +0.33 | +1.1% | -1.0% | +0.15 | -3.5% |
| CORE5 / one_per_game / ask=0.50-0.80 / steam>=0.02 / spread<=0.05 / next | 156 | 230 | +67.8% | -1.2% | -0.20 / -0.22 | -1.9% | -2.8% | +0.17 | -3.4% |
| CORE5 / one_per_game / ask=0.50-0.80 / steam>=0.02 / spread<=0.05 / delay5 | 156 | 230 | +67.8% | -1.2% | -0.20 / -0.22 | -1.9% | -2.8% | +0.17 | -3.4% |
| CORE5 / one_per_game / ask=0.50-0.80 / steam>=0.02 / spread<=0.05 / delay15 | 156 | 230 | +67.8% | -1.2% | -0.20 / -0.22 | -1.9% | -2.8% | +0.17 | -3.4% |
| CORE5 / one_per_game / ask=0.50-0.80 / steam>=0.03 / spread<=0.05 / contemporaneous | 173 | 173 | +100.0% | +4.8% | +0.82 / +0.89 | +4.3% | +2.8% | +0.05 | -3.5% |
| CORE5 / one_per_game / ask=0.50-0.80 / steam>=0.03 / spread<=0.05 / next | 113 | 173 | +65.3% | +8.5% | +1.20 / +1.32 | +7.6% | +5.9% | -0.16 | -3.9% |
| CORE5 / one_per_game / ask=0.50-0.80 / steam>=0.03 / spread<=0.05 / delay5 | 113 | 173 | +65.3% | +8.5% | +1.20 / +1.32 | +7.6% | +5.9% | -0.16 | -3.9% |
| CORE5 / one_per_game / ask=0.50-0.80 / steam>=0.03 / spread<=0.05 / delay15 | 113 | 173 | +65.3% | +8.5% | +1.20 / +1.32 | +7.6% | +5.9% | -0.16 | -3.9% |
| CORE5 / one_per_game / ask=0.50-0.80 / steam>=0.04 / spread<=0.05 / contemporaneous | 127 | 127 | +100.0% | +11.2% | +1.61 / +1.72 | +10.6% | +9.2% | +0.13 | -3.7% |
| CORE5 / one_per_game / ask=0.50-0.80 / steam>=0.04 / spread<=0.05 / next | 82 | 127 | +64.6% | +23.2% | +2.85 / +2.97 | +22.1% | +20.7% | -0.43 | -4.7% |
| CORE5 / one_per_game / ask=0.50-0.80 / steam>=0.04 / spread<=0.05 / delay5 | 82 | 127 | +64.6% | +23.2% | +2.85 / +2.97 | +22.1% | +20.7% | -0.43 | -4.7% |
| CORE5 / one_per_game / ask=0.50-0.80 / steam>=0.04 / spread<=0.05 / delay15 | 82 | 127 | +64.6% | +23.2% | +2.85 / +2.97 | +22.1% | +20.7% | -0.43 | -4.7% |
| CORE5 / one_per_game / ask=0.50-0.80 / steam>=0.05 / spread<=0.05 / contemporaneous | 88 | 88 | +100.0% | +4.6% | +0.54 / +0.64 | +3.6% | +2.5% | +0.02 | -4.0% |
| CORE5 / one_per_game / ask=0.50-0.80 / steam>=0.05 / spread<=0.05 / next | 49 | 88 | +55.7% | +14.9% | +1.30 / +1.54 | +12.9% | +11.4% | -0.24 | -4.4% |
| CORE5 / one_per_game / ask=0.50-0.80 / steam>=0.05 / spread<=0.05 / delay5 | 49 | 88 | +55.7% | +14.9% | +1.30 / +1.54 | +12.9% | +11.4% | -0.24 | -4.4% |
| CORE5 / one_per_game / ask=0.50-0.80 / steam>=0.05 / spread<=0.05 / delay15 | 49 | 88 | +55.7% | +14.9% | +1.30 / +1.54 | +12.9% | +11.4% | -0.24 | -4.4% |
| CORE5 / one_per_game / ask=0.80-0.95 / steam>=0.02 / spread<=0.05 / contemporaneous | 169 | 169 | +100.0% | +2.1% | +0.68 / +0.85 | +2.0% | +1.1% | -0.00 | -2.1% |
| CORE5 / one_per_game / ask=0.80-0.95 / steam>=0.02 / spread<=0.05 / next | 109 | 169 | +64.5% | +5.8% | +1.68 / +1.91 | +5.6% | +5.0% | -0.22 | -2.4% |
| CORE5 / one_per_game / ask=0.80-0.95 / steam>=0.02 / spread<=0.05 / delay5 | 109 | 169 | +64.5% | +5.8% | +1.68 / +1.91 | +5.6% | +5.0% | -0.22 | -2.4% |
| CORE5 / one_per_game / ask=0.80-0.95 / steam>=0.02 / spread<=0.05 / delay15 | 109 | 169 | +64.5% | +5.8% | +1.68 / +1.91 | +5.6% | +5.0% | -0.22 | -2.4% |
| CORE5 / one_per_game / ask=0.80-0.95 / steam>=0.03 / spread<=0.05 / contemporaneous | 112 | 112 | +100.0% | +4.0% | +1.06 / +1.35 | +3.8% | +3.3% | -0.02 | -2.2% |
| CORE5 / one_per_game / ask=0.80-0.95 / steam>=0.03 / spread<=0.05 / next | 68 | 112 | +60.7% | +10.2% | +2.66 / +3.26 | +10.0% | +9.5% | -0.28 | -2.6% |
| CORE5 / one_per_game / ask=0.80-0.95 / steam>=0.03 / spread<=0.05 / delay5 | 68 | 112 | +60.7% | +10.2% | +2.66 / +3.26 | +10.0% | +9.5% | -0.28 | -2.6% |
| CORE5 / one_per_game / ask=0.80-0.95 / steam>=0.03 / spread<=0.05 / delay15 | 68 | 112 | +60.7% | +10.2% | +2.66 / +3.26 | +10.0% | +9.5% | -0.28 | -2.6% |
| CORE5 / one_per_game / ask=0.80-0.95 / steam>=0.04 / spread<=0.05 / contemporaneous | 68 | 68 | +100.0% | -2.3% | -0.41 / -0.54 | -2.7% | -3.5% | +0.05 | -2.2% |
| CORE5 / one_per_game / ask=0.80-0.95 / steam>=0.04 / spread<=0.05 / next | 38 | 68 | +55.9% | +3.9% | +0.58 / +0.78 | +3.2% | +2.8% | -0.07 | -2.1% |
| CORE5 / one_per_game / ask=0.80-0.95 / steam>=0.04 / spread<=0.05 / delay5 | 38 | 68 | +55.9% | +3.9% | +0.58 / +0.78 | +3.2% | +2.8% | -0.07 | -2.1% |
| CORE5 / one_per_game / ask=0.80-0.95 / steam>=0.04 / spread<=0.05 / delay15 | 38 | 68 | +55.9% | +3.9% | +0.58 / +0.78 | +3.2% | +2.8% | -0.07 | -2.1% |
| CORE5 / one_per_game / ask=0.80-0.95 / steam>=0.05 / spread<=0.05 / contemporaneous | 44 | 44 | +100.0% | -5.0% | -0.68 / -0.68 | -5.7% | -6.9% | +0.19 | -1.9% |
| CORE5 / one_per_game / ask=0.80-0.95 / steam>=0.05 / spread<=0.05 / next | 27 | 44 | +61.4% | -2.9% | -0.32 / -0.37 | -4.1% | -5.6% | -0.10 | -2.0% |
| CORE5 / one_per_game / ask=0.80-0.95 / steam>=0.05 / spread<=0.05 / delay5 | 27 | 44 | +61.4% | -2.9% | -0.32 / -0.37 | -4.1% | -5.6% | -0.10 | -2.0% |
| CORE5 / one_per_game / ask=0.80-0.95 / steam>=0.05 / spread<=0.05 / delay15 | 27 | 44 | +61.4% | -2.9% | -0.32 / -0.37 | -4.1% | -5.6% | -0.10 | -2.0% |

### Market families, sides and months

| Test | Bets | Signals | Fill rate | ROI | t game / date | ROI excl. top | LODO min | CLV (pp) | EV at close |
|---|---|---|---|---|---|---|---|---|---|
| CORE5 / family=ML / ask=all / steam>=0.02 / spread<=0.05 / contemporaneous | 142 | 142 | +100.0% | +8.3% | +0.67 / +0.64 | +5.8% | +0.9% | +0.13 | -4.6% |
| CORE5 / family=ML / ask=all / steam>=0.02 / spread<=0.05 / next | 94 | 142 | +66.2% | +23.2% | +1.40 / +1.49 | +19.6% | +14.7% | -0.19 | -4.9% |
| CORE5 / family=ML / ask=all / steam>=0.03 / spread<=0.05 / contemporaneous | 88 | 88 | +100.0% | +16.2% | +0.93 / +1.03 | +12.3% | +3.8% | +0.09 | -4.4% |
| CORE5 / family=ML / ask=all / steam>=0.03 / spread<=0.05 / next | 52 | 88 | +59.1% | +20.2% | +1.01 / +0.95 | +17.2% | +11.9% | -0.06 | -4.8% |
| CORE5 / family=ML / ask=all / steam>=0.04 / spread<=0.05 / contemporaneous | 52 | 52 | +100.0% | +17.2% | +0.74 / +0.81 | +10.7% | -2.5% | +0.29 | -4.0% |
| CORE5 / family=ML / ask=all / steam>=0.04 / spread<=0.05 / next | 26 | 52 | +50.0% | +35.7% | +1.27 / +1.69 | +30.2% | +26.5% | +0.12 | -5.1% |
| CORE5 / family=ML / ask=all / steam>=0.05 / spread<=0.05 / contemporaneous | 24 | 24 | +100.0% | +21.2% | +0.65 / +0.97 | +14.5% | +7.9% | +0.45 | -3.5% |
| CORE5 / family=ML / ask=all / steam>=0.05 / spread<=0.05 / next | 10 | 24 | +41.7% | +23.0% | +0.44 / +0.55 | +9.3% | -7.7% | +0.50 | -3.6% |
| CORE5 / family=Spread / ask=all / steam>=0.02 / spread<=0.05 / contemporaneous | 1638 | 1638 | +100.0% | +11.1% | +1.37 / +1.61 | +10.7% | +8.3% | +0.50 | -4.0% |
| CORE5 / family=Spread / ask=all / steam>=0.02 / spread<=0.05 / next | 1058 | 1638 | +64.6% | +8.0% | +0.82 / +1.00 | +7.6% | +4.9% | +0.34 | -4.6% |
| CORE5 / family=Spread / ask=all / steam>=0.03 / spread<=0.05 / contemporaneous | 1048 | 1048 | +100.0% | +13.2% | +1.42 / +1.51 | +12.6% | +7.6% | +0.47 | -3.9% |
| CORE5 / family=Spread / ask=all / steam>=0.03 / spread<=0.05 / next | 624 | 1048 | +59.5% | +20.1% | +1.63 / +1.73 | +19.4% | +14.5% | +0.14 | -4.7% |
| CORE5 / family=Spread / ask=all / steam>=0.04 / spread<=0.05 / contemporaneous | 630 | 630 | +100.0% | +7.3% | +0.60 / +0.67 | +6.4% | -1.6% | +0.55 | -3.7% |
| CORE5 / family=Spread / ask=all / steam>=0.04 / spread<=0.05 / next | 331 | 630 | +52.5% | +21.7% | +1.31 / +1.46 | +20.4% | +12.9% | -0.06 | -5.1% |
| CORE5 / family=Spread / ask=all / steam>=0.05 / spread<=0.05 / contemporaneous | 346 | 346 | +100.0% | -1.2% | -0.07 / -0.08 | -2.9% | -15.3% | +0.91 | -3.0% |
| CORE5 / family=Spread / ask=all / steam>=0.05 / spread<=0.05 / next | 169 | 346 | +48.8% | +12.7% | +0.48 / +0.51 | +10.1% | -13.2% | +0.16 | -4.6% |
| CORE5 / family=Total / ask=all / steam>=0.02 / spread<=0.05 / contemporaneous | 2670 | 2670 | +100.0% | +11.2% | +1.38 / +1.30 | +10.5% | +7.3% | +0.12 | -5.2% |
| CORE5 / family=Total / ask=all / steam>=0.02 / spread<=0.05 / next | 1675 | 2670 | +62.7% | +19.1% | +1.72 / +1.61 | +18.1% | +12.9% | -0.01 | -5.3% |
| CORE5 / family=Total / ask=all / steam>=0.03 / spread<=0.05 / contemporaneous | 1659 | 1659 | +100.0% | +10.2% | +1.10 / +1.10 | +9.6% | +5.8% | +0.05 | -5.0% |
| CORE5 / family=Total / ask=all / steam>=0.03 / spread<=0.05 / next | 997 | 1659 | +60.1% | +21.8% | +1.71 / +1.76 | +20.6% | +14.7% | -0.16 | -5.1% |
| CORE5 / family=Total / ask=all / steam>=0.04 / spread<=0.05 / contemporaneous | 1060 | 1060 | +100.0% | +10.7% | +0.95 / +1.03 | +9.9% | +5.2% | +0.06 | -4.8% |
| CORE5 / family=Total / ask=all / steam>=0.04 / spread<=0.05 / next | 624 | 1060 | +58.9% | +26.7% | +1.72 / +1.92 | +25.3% | +17.9% | -0.22 | -4.9% |
| CORE5 / family=Total / ask=all / steam>=0.05 / spread<=0.05 / contemporaneous | 675 | 675 | +100.0% | +1.8% | +0.14 / +0.16 | +0.9% | -3.8% | -0.15 | -5.0% |
| CORE5 / family=Total / ask=all / steam>=0.05 / spread<=0.05 / next | 389 | 675 | +57.6% | +20.2% | +1.14 / +1.41 | +18.5% | +10.9% | -0.12 | -4.3% |
| CORE5 / side=yes / ask=all / steam>=0.02 / spread<=0.05 / contemporaneous | 2143 | 2143 | +100.0% | +11.6% | +1.29 / +1.43 | +10.8% | +7.5% | +0.36 | -5.0% |
| CORE5 / side=yes / ask=all / steam>=0.03 / spread<=0.05 / contemporaneous | 1318 | 1318 | +100.0% | +9.5% | +0.90 / +0.99 | +8.7% | +4.2% | +0.19 | -5.0% |
| CORE5 / side=yes / ask=0.05-0.25 / steam>=0.02 / spread<=0.05 / contemporaneous | 420 | 420 | +100.0% | +29.6% | +1.08 / +1.20 | +25.4% | +10.9% | +0.15 | -9.6% |
| CORE5 / side=yes / ask=0.05-0.25 / steam>=0.03 / spread<=0.05 / contemporaneous | 204 | 204 | +100.0% | +24.7% | +0.71 / +0.79 | +19.5% | -0.0% | +0.24 | -8.8% |
| CORE5 / side=yes / ask=0.25-0.50 / steam>=0.02 / spread<=0.05 / contemporaneous | 811 | 811 | +100.0% | +10.8% | +1.10 / +1.17 | +10.4% | +6.6% | +0.39 | -5.4% |
| CORE5 / side=yes / ask=0.25-0.50 / steam>=0.03 / spread<=0.05 / contemporaneous | 533 | 533 | +100.0% | +13.2% | +1.10 / +1.19 | +12.7% | +7.4% | +0.18 | -5.7% |
| CORE5 / side=yes / ask=0.50-0.80 / steam>=0.02 / spread<=0.05 / contemporaneous | 718 | 718 | +100.0% | +5.9% | +0.98 / +1.18 | +5.8% | +3.5% | +0.49 | -3.0% |
| CORE5 / side=yes / ask=0.50-0.80 / steam>=0.03 / spread<=0.05 / contemporaneous | 476 | 476 | +100.0% | +0.8% | +0.11 / +0.11 | +0.6% | -3.6% | +0.17 | -3.4% |
| CORE5 / side=yes / ask=0.80-0.95 / steam>=0.02 / spread<=0.05 / contemporaneous | 235 | 235 | +100.0% | +0.6% | +0.13 / +0.11 | +0.5% | -1.1% | +0.19 | -1.7% |
| CORE5 / side=yes / ask=0.80-0.95 / steam>=0.03 / spread<=0.05 / contemporaneous | 123 | 123 | +100.0% | +0.8% | +0.12 / +0.11 | +0.6% | -1.3% | +0.18 | -1.8% |
| CORE5 / side=no / ask=all / steam>=0.02 / spread<=0.05 / contemporaneous | 2307 | 2307 | +100.0% | +10.5% | +1.44 / +1.52 | +9.8% | +7.2% | +0.15 | -4.4% |
| CORE5 / side=no / ask=all / steam>=0.03 / spread<=0.05 / contemporaneous | 1477 | 1477 | +100.0% | +13.3% | +1.64 / +1.75 | +12.8% | +10.6% | +0.22 | -4.1% |
| CORE5 / side=no / ask=0.05-0.25 / steam>=0.02 / spread<=0.05 / contemporaneous | 299 | 299 | +100.0% | +10.6% | +0.39 / +0.37 | +4.7% | -5.4% | +0.24 | -10.3% |
| CORE5 / side=no / ask=0.05-0.25 / steam>=0.03 / spread<=0.05 / contemporaneous | 153 | 153 | +100.0% | -5.2% | -0.21 / -0.25 | -9.3% | -17.9% | +0.12 | -10.0% |
| CORE5 / side=no / ask=0.25-0.50 / steam>=0.02 / spread<=0.05 / contemporaneous | 545 | 545 | +100.0% | +16.5% | +1.39 / +1.60 | +16.1% | +11.5% | +0.14 | -5.9% |
| CORE5 / side=no / ask=0.25-0.50 / steam>=0.03 / spread<=0.05 / contemporaneous | 365 | 365 | +100.0% | +27.2% | +1.92 / +1.95 | +26.5% | +20.9% | +0.44 | -5.0% |
| CORE5 / side=no / ask=0.50-0.80 / steam>=0.02 / spread<=0.05 / contemporaneous | 1033 | 1033 | +100.0% | +11.1% | +2.04 / +2.57 | +11.0% | +9.7% | +0.24 | -3.2% |
| CORE5 / side=no / ask=0.50-0.80 / steam>=0.03 / spread<=0.05 / contemporaneous | 736 | 736 | +100.0% | +15.1% | +2.32 / +2.61 | +15.0% | +13.2% | +0.27 | -3.2% |
| CORE5 / side=no / ask=0.80-0.95 / steam>=0.02 / spread<=0.05 / contemporaneous | 489 | 489 | +100.0% | +4.6% | +1.52 / +1.74 | +4.6% | +3.2% | -0.07 | -2.1% |
| CORE5 / side=no / ask=0.80-0.95 / steam>=0.03 / spread<=0.05 / contemporaneous | 264 | 264 | +100.0% | +1.9% | +0.40 / +0.49 | +1.8% | -0.2% | -0.20 | -2.2% |
| CORE5 / month=2026-10 / ask=all / steam>=0.02 / spread<=0.05 / contemporaneous | 27 | 27 | +100.0% | +44.2% | +1.52 / +1.24 | +30.5% | +22.7% | +0.06 | -4.8% |
| CORE5 / month=2026-11 / ask=all / steam>=0.02 / spread<=0.05 / contemporaneous | 1245 | 1245 | +100.0% | +16.4% | +1.30 / +1.48 | +15.0% | +9.9% | +0.28 | -4.8% |
| CORE5 / month=2026-12 / ask=all / steam>=0.02 / spread<=0.05 / contemporaneous | 3178 | 3178 | +100.0% | +8.7% | +1.29 / +1.31 | +8.1% | +4.7% | +0.26 | -4.7% |

## Player-prop data inventory

{"sharp_event_odds_rows": 5442994, "player_prop_rows": 586003, "excluded_or_nonpregame": 4938, "bookmakers": {"williamhill_us": 80903, "bovada": 79245, "fanduel": 77141, "fanatics": 75571, "draftkings": 71395, "betonlineag": 55189, "betmgm": 48100, "betrivers": 42645, "mybookieag": 29580, "circasports": 2668}, "two_sided_prop_rows": 95683, "matched_contract_sides": 2222, "sportsbook_sequences.parquet_rows": 72477, "sportsbook_sequences.parquet_sources": {"event_odds": 59222, "game_snapshots": 13255}, "crossbook.parquet_rows": 136291, "crossbook.parquet_sources": {"event_odds": 114859, "game_snapshots": 21432}, "sportsbook_expanded.parquet_rows": 43612, "sportsbook_expanded.parquet_sources": {"game_snapshots": 37911, "event_odds": 5701}, "supplemental_player_rows": 0, "supplemental_player_contract_sides": 0}

## Limitations

- Historical quotes do not prove that the recorded price was fillable for a given size. Delayed fills use only recorded later quotes.
- Player-prop coverage is limited to existing timestamped files and exact player and line matches. Missing steam is treated as unknown, not as evidence of no movement.
- The full board uses the latest confirmed pregame quote for each contract, matching AFL-15. Track 3 instead enters at the first quote after favorable steam.
- Ticket dollars retain recorded stakes and profit or loss, including previously noted tickets whose recorded losses exceeded their stakes.
- All periods are retrospective and end on 2026-12-26. December 27 onward and the final holdout were not used.
- The existing player-prop archive matched 2,222 Kalshi contract sides, but no evaluated board leg or ticket leg had two same-book prop observations before its decision time. Prop steam therefore contributed no vetoes.
- Fourteen of 574 tickets had no recorded placement time; their legs were retained in the ticket audit but were not treated as confirmed pregame.
- The walk-forward ticket evaluation purged 191 later tickets that shared games with earlier evaluation dates. The learned veto selected no rules before November 21, 2026.
- Kalshi quotes are sparse: the median next recorded quote was about 94 minutes after the signal, so next, +5 minute and +15 minute fills are nearly identical.
- No MLB sportsbook quotes were present in the staged full-history data, and NCAAF Kalshi contracts had no usable sharp-steam matches.

## Promotion

**0 candidate(s) cleared the full promotion bar.**
Primary-family passes: 0. Full-ledger passes: 0.

## Recommendation for AFL-17

AFL-17: preregister a narrow paper-only study of totals where the soft book differs from the sharp line by at least 1 point (edge >=3%), especially at DraftKings, testing next-snapshot execution and one bet per game. In parallel, evaluate a paper-only ticket veto combining the one-leg-per-player cap, blowout and bench/back-to-back rules, and record repeated player-prop odds before placement. Keep December 27 onward and the final holdout sealed.

AFL-17 was not launched.
