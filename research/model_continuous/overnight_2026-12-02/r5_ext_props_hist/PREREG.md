# R5 PREREG — extension of the overnight leads to analogous prop markets/sports (Kalshi history, hit vs ask). Paper only.

Written Dec 3 2026 ~1:25 AM PT BEFORE any candle for these tickers is fetched or scored. Sample id `r5_kx_ext_props_hist` (new; not in LOOK_LEDGER).
Why: Blaine's 10:37 PM order to extend NO-side chalk, the ask-conditional floor, and reliability by family to analogous sports/markets on fresh samples only.
Overlap: none of these series is in R1/R2/R4 or in the closed Nov 6-27 klegs samples (those are Nov 2026 NBA/NHL/CBB). CBB excluded entirely (sealed look).

## Sample
Kalshi `/historical/markets` (settled before the 2026-10-03 historical cutoff), public GET:
- NBA 2025-26: KXNBASTL, KXNBABLK (steals NO .90+ was the worst Dec 1-2 forward cell, -13.0).
- NHL 2025-26: KXNHLGOAL, KXNHLAST (NHL goals NO .70-.825 was -7.5 forward).
- WNBA 2026: KXWNBAPTS, KXWNBAREB, KXWNBAAST, KXWNBA3PT (analogous sport to NBA props).
- MLB 2026 regular season: KXMLBKS, KXMLBTB, KXMLBHR.
- NFL Sep 2026 (only what settled before cutoff): KXNFLPASSYDS, KXNFLRECYDS.
Game start = ESPN scoreboard (same team-pair/date matching as R4). Quote = last hourly candle with end <= start, window [start-3h, start].
YES at yes_ask, NO at 1 - yes_bid; require 0 < bid <= ask < 1 and side ask in [.02, .98]. Scalar/DNP settlements excluded and counted.
Fetch budget (seeded shuffle, seed 20261203, then take the first N per league; so any cut is a random subsample): NBA 12,000, NHL 12,000, WNBA 12,000, MLB 15,000, NFL all.
If the fetch is cut short by the 8:30 AM deadline, the scorer uses whatever is fetched (a random subsample) and reports the fraction.

## Split (frozen now)
Per league, TRAIN = dates before the league's median event date over the market universe (computed from market lists, not outcomes); TEST = on/after. Primary statistics are on TEST; TRAIN shown for replication only.

## Primary hypotheses (TEST, game-clustered percentile bootstrap, 2000 draws, seed 20261203)
For each league L in {NBA_STLBLK, NHL_GOALAST, WNBA, MLB, NFL}:
- P1_L: hit - ask (pts) for all sides with ask in [.825, .98] (the floor).
- P2_L: hit - ask for NO sides with ask in [.85, .98] (NO-side chalk).
- P3_L: hit - ask for YES sides with ask in [.70, .90] (least-wrong analogue).
- P4_L: Brier(ask - 0.011) - Brier(ask) for sides with ask >= .70 (MR-19 ~1 pt offset).
## Secondary grid (same Holm family)
series x side x band {[.50,.70), [.70,.825), [.825,.90), [.90,.98]}: hit - ask on TEST, plus fee-adjusted r = y - a - 0.07a(1-a), hit/ask ratio (IDEA-187), TRAIN value.
Cells with n < 30 or < 5 games are reported but flagged as non-evidence.
Holm across ALL primary + grid tests in R5 together. Every test registered as one look on `r5_kx_ext_props_hist`.
## Reading rule
"Avoid" = Holm p < .05 with CI below 0 on TEST and TRAIN same sign. "Least wrong" = smallest |hit - ask| with CI including 0 and n >= 200; no cell is called an edge unless the existing promotion rule passes (it cannot here: there is no model p, so this round can only describe ask calibration).
No model probabilities are used (n_model = 0); this round says nothing about model edge.

## Amendment A1 (before any candle fetched; only market lists and ESPN schedules seen)
- The NFL historical list also contains the 2025-26 season (Oct 2025 - Feb 2026); it is included (fresh, never looked at). NFL budget set to 12,000 (seeded shuffle), not "all".
- MLB doubleheaders (event code ending G1/G2) are excluded and counted (2,540 markets): ESPN start cannot be matched to game 1 vs 2 safely.
- Team aliases added for matching only (WNBA CON->CONN, POR->PDX; MLB/NFL standard codes). Unmatched counts per league are in universe_meta.json.
- Universe after matching: NBA STL/BLK 10,862 (all taken; series starts Jan 13 2026), NHL goal/ast 67,842 (12,000 taken), WNBA 17,292 (12,000), MLB 284,863 (15,000), NFL 19,116 (12,000). Split dates (median event date): NBA 2026-03-13, NHL 2026-03-06, WNBA 2026-07-16, MLB 2026-06-26, NFL 2025-12-14.
