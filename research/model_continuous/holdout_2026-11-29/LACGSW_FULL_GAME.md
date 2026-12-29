# LAC@GSW full T0 score (event 401910059) — one game, paper, not certified

Independent recompute at 8:07:28 PM PT Nov 29, 2026. Live Kalshi API returned all 209 paper tickers. Status: 99 finalized yes, 110 finalized no. Zero active, determined, or scalar. Same T0 filters as round score.py: start 2026-11-30T01:30Z strictly after T0 (2026-11-29T08:25:44Z); paper freeze 10:59:18 AM PT Nov 29 and recorded asks 17:55–17:56Z both at or after T0 and before start; settlement after start and after T0; status finalized; result yes or no; unique (ticker, side); binary only. Source is `data/paper_trial_2026-11-06_to_2026-12-05/days/2026-11-29/candidates.json.gz` included candidates. NBA R_prod = 0.13*p+0.87*ask, or ask if p>=0.95. Engine hashes still `174ea2ac` / `d0c8827e`. Log loss clips p to [0.001, 0.999].

This replaces the r125–r129 partials for this game. Those 299 sides match this set exactly on p, ask, R_prod, y, and market_result. The other 72 are the sides those rounds left active or determined. Do not add r125/r126/r127/r128/r129, or any later remainder round, onto the 4,174 as if a partial were the game. Do not call r128 or r129 the game.

| slice | n | hits | hit | mean p | R_prod | ask | model−ask Brier | model−ask LL | R_prod−ask Brier | R_prod−ask LL |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| ALL | 371 | 165 | 0.4447 | 0.4471 | 0.4584 | 0.4601 | +0.00371 | +0.00991 | +0.00002 | +0.00009 |
| p>=0.80 | 38 | 30 | 0.7895 | 0.8472 | 0.8533 | 0.8542 | +0.00325 | +0.01023 | +0.00029 | +0.00049 |
| 80–90 | 37 | 29 | 0.7838 | 0.8455 | 0.8525 | 0.8535 | +0.00351 | +0.01146 | +0.00032 | +0.00063 |
| p>=0.95 | 0 | | | | | | | | | |

197 YES sides, 174 NO sides. 162 tickers have both sides. Market results on sides: 185 yes, 186 no. Opposite sides are not independent. One game. Settlements range 5:55 PM PT to 8:05 PM PT Nov 29. The 72 previously leftover sides settled 8:03:45–8:05:35 PM PT (50 market_result no, 22 yes; 30 hits).

Not BEATS-ASK. Not certified. Model is slightly worse than the ask. R_prod is a tie with the ask. CURRENT 4 stays OPEN. This is one game of the Nov 29 holdout, not the holdout. Reliability unique n stays 4,174. This game is not added to that table. No promote. No bets. No RFQs.

Confidence: high in the 371-row arithmetic, T0 filters, live ticker status, and the match to `/workspace/lacgsw_full_t0_score.json` (0 mismatches) and to the r125–r129 cohort values (0 mismatches). Low that any of this generalizes. Unknown for a live-ask edge beyond these recorded pregame asks.
