# XRES-041 - Empirical-Bayes Sport/Market Segment Specialization & Half-Kelly Drawdown-Guarded Sizing Walk-Forward Audit

Mode: research only. Read-only derived parquet inputs; no SQLite opened or written; no bets, trading APIs, live wiring, recorders, daemons, secrets, or git commit/push. All new files are under `research/freebuff_runs/`.

**VERDICT: NO EDGE / FAIL.** No V1 or V2 segment-specialized Half-Kelly variant beats both B0 flat equal-dollar and B1 global fractional Kelly on OOS geometric growth AND max drawdown with t >= 2.0 and positive net ROI after 1c-2c slippage stress.

## 1. Data, coverage and guardrails

- Historical panel A (`slq064_work/hist_oos.parquet`, real-vig `book_contract` / `book_game_contract`): NFL player props, NHL player props, NCAAB moneyline/spread/total; YES and NO sides expanded.
- Historical panel B (`slq054_work/hist_nba_oos.parquet`, real-vig NBA consensus main): NBA player props (pts/reb/ast/tpm), YES side only.
- F3 Dec-2026 panel (`xres037_work/panel_entries.parquet`, horizon_min=60, real Kalshi bid/ask/mid_close; ET `slate_et` dates): 18 dates, 27,071 legs, 53,839 side rows (49,022 valid model_p side rows). Cross-check `fbq404_work/f3_audit.parquet`: 18 dates, 26,678 legs.
- Combined candidate side rows: 179,080; model-positive legs (p > ask): 49,678 across 12 segments.
- Real-vig / real-Kalshi only: `translated_main_fair` (zero-vig synthetic ask) was not used. No NBA/NHL/NFL game-line model predictions exist in the historical panels (documented gap); F3 has no NFL and no NBA/NHL game lines.
- Historical CLV is a proxy `p_model - no_vig_fair` (only one consensus snapshot is stored). F3 true CLV is `mid_close - ask`.
- Folds: monthly historical folds, first 2 months (2024-10, 2024-11) warm-up only; OOS folds = 14 (13 historical months + F3 Dec-2026). Prior segment statistics for fold t use strictly folds < t.

## 2. Mandatory empirical maker fill simulation

Ran `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet` (9,989 rows, 10 ET dates; coverage gate 15+ dates = False).

| cell | n | fills | fill rate | AS vs all | ROI fill maker fee | ROI fill taker fee |
|---|---|---|---|---|---|---|
| ALL|bid | 9989 | 1260 | 12.61% | +2.13pp | -0.97% | -2.28% |
| ALL|bid1c | 9989 | 2508 | 25.11% | +0.47pp | -1.78% | -2.89% |
| 35-65|bid | 1714 | 350 | 20.42% | -0.13pp | -2.34% | -4.30% |
| 35-65|bid1c | 1714 | 518 | 30.22% | -0.93pp | -3.78% | -5.71% |
| 65-80|bid | 1474 | 265 | 17.98% | -0.95pp | +0.44% | -0.93% |
| 65-80|bid1c | 1474 | 416 | 28.22% | -0.81pp | +0.33% | -1.04% |
| 80-95|bid | 2355 | 245 | 10.40% | -0.24pp | +0.19% | -0.07% |
| 80-95|bid1c | 2355 | 597 | 25.35% | +0.09pp | -0.06% | -0.28% |

- Maker pricing used expected fill probability 12.61% (bid) with a conservative 2.19pp adverse-selection haircut added to effective entry price, inside the mandated CoS-064 -0.81pp to -2.19pp range. Sensitivity bid+1c uses 25.11% fill and 0.81pp haircut. F3 real future-min-ask fill checks: bid 5.87%, bid+1c 10.90%.

## 3.1 Results - Taker, 0c slippage, 7% taker fee

| variant | bets | staked $ | net ROI | end bankroll | mean daily log | max DD | Sharpe | Sortino | hit rate | t-stat (bet) | positive folds |
|---|---|---|---|---|---|---|---|---|---|---|---|
| B0_flat_equal_dollar | 45364 | 109,389 | -9.15% | 1.00 | -0.027169 | 99.99% | -4.42 | -5.03 | 0.494 | -10.58 | 1/14 |
| B1_global_kelly_025 | 45364 | 120,487 | -8.30% | 1.00 | -0.027169 | 99.99% | -4.43 | -5.12 | 0.494 | -10.58 | 4/14 |
| B1_global_kelly_050 | 45364 | 118,505 | -8.44% | 1.00 | -0.027169 | 99.99% | -4.08 | -4.72 | 0.494 | -10.58 | 2/14 |
| V1_seg_half_kelly_N50 | 14510 | 1,006,108 | +2.77% | 37,849.98 | 0.003926 | 67.68% | 1.50 | 2.28 | 0.545 | -0.72 | 6/14 |
| V1_seg_half_kelly_N100 | 14510 | 951,687 | +2.78% | 36,436.33 | 0.003814 | 67.75% | 1.48 | 2.24 | 0.545 | -0.72 | 6/14 |
| V1_seg_half_kelly_N250 | 14510 | 861,321 | +2.81% | 34,168.52 | 0.003625 | 68.15% | 1.45 | 2.17 | 0.545 | -0.72 | 6/14 |
| V2_seg_half_kelly_5gate_N50 | 2421 | 102,750 | -1.15% | 8,821.66 | -0.000370 | 47.76% | 0.06 | 0.07 | 0.519 | -0.59 | 5/14 |
| V2_seg_half_kelly_5gate_N100 | 2422 | 108,428 | -0.04% | 9,956.01 | -0.000013 | 46.58% | 0.25 | 0.31 | 0.519 | -0.58 | 5/14 |
| V2_seg_half_kelly_5gate_N250 | 2425 | 102,600 | -0.14% | 9,859.42 | -0.000042 | 46.01% | 0.22 | 0.28 | 0.520 | -0.57 | 5/14 |

## 3.2 Results - Taker, 1c slippage, 7% taker fee

| variant | bets | staked $ | net ROI | end bankroll | mean daily log | max DD | Sharpe | Sortino | hit rate | t-stat (bet) | positive folds |
|---|---|---|---|---|---|---|---|---|---|---|---|
| B0_flat_equal_dollar | 45364 | 95,298 | -10.50% | 1.00 | -0.027169 | 99.99% | -4.73 | -5.27 | 0.494 | -15.84 | 1/14 |
| B1_global_kelly_025 | 35082 | 108,339 | -9.23% | 5.47 | -0.022154 | 99.95% | -3.66 | -4.40 | 0.494 | -12.04 | 4/14 |
| B1_global_kelly_050 | 35082 | 105,232 | -9.50% | 1.00 | -0.027169 | 99.99% | -3.83 | -4.45 | 0.494 | -12.04 | 2/14 |
| V1_seg_half_kelly_N50 | 9128 | 1,101,058 | +2.07% | 32,780.17 | 0.003502 | 69.08% | 1.36 | 2.21 | 0.544 | -2.38 | 6/14 |
| V1_seg_half_kelly_N100 | 9128 | 1,079,675 | +2.10% | 32,688.56 | 0.003494 | 68.96% | 1.36 | 2.22 | 0.544 | -2.38 | 6/14 |
| V1_seg_half_kelly_N250 | 9128 | 1,073,902 | +2.24% | 34,011.86 | 0.003611 | 68.51% | 1.39 | 2.27 | 0.544 | -2.38 | 6/14 |
| V2_seg_half_kelly_5gate_N50 | 1680 | 79,560 | -0.83% | 9,341.14 | -0.000201 | 45.67% | 0.07 | 0.09 | 0.517 | -1.60 | 5/14 |
| V2_seg_half_kelly_5gate_N100 | 1680 | 76,428 | -1.21% | 9,075.37 | -0.000286 | 45.59% | 0.01 | 0.01 | 0.517 | -1.60 | 5/14 |
| V2_seg_half_kelly_5gate_N250 | 1681 | 79,797 | -0.36% | 9,709.96 | -0.000087 | 45.36% | 0.14 | 0.18 | 0.517 | -1.58 | 5/14 |

## 3.3 Results - Taker, 2c slippage, 7% taker fee

| variant | bets | staked $ | net ROI | end bankroll | mean daily log | max DD | Sharpe | Sortino | hit rate | t-stat (bet) | positive folds |
|---|---|---|---|---|---|---|---|---|---|---|---|
| B0_flat_equal_dollar | 45364 | 84,401 | -11.86% | 1.00 | -0.027169 | 99.99% | -4.93 | -5.36 | 0.494 | -21.09 | 1/14 |
| B1_global_kelly_025 | 27584 | 104,398 | -9.55% | 31.41 | -0.017001 | 99.70% | -2.89 | -3.58 | 0.497 | -12.71 | 3/14 |
| B1_global_kelly_050 | 27584 | 96,640 | -10.35% | 1.00 | -0.027169 | 99.99% | -3.95 | -4.57 | 0.497 | -12.71 | 3/14 |
| V1_seg_half_kelly_N50 | 4839 | 370,126 | -0.32% | 8,806.32 | -0.000375 | 69.97% | 0.49 | 0.72 | 0.538 | -3.22 | 3/14 |
| V1_seg_half_kelly_N100 | 4839 | 371,742 | -0.27% | 9,014.77 | -0.000306 | 69.70% | 0.51 | 0.74 | 0.538 | -3.22 | 3/14 |
| V1_seg_half_kelly_N250 | 4839 | 376,875 | -0.10% | 9,641.98 | -0.000108 | 68.64% | 0.55 | 0.79 | 0.538 | -3.22 | 3/14 |
| V2_seg_half_kelly_5gate_N50 | 1369 | 43,092 | -10.36% | 5,536.15 | -0.001744 | 58.12% | -1.24 | -1.36 | 0.506 | -3.17 | 1/14 |
| V2_seg_half_kelly_5gate_N100 | 1369 | 43,122 | -10.19% | 5,603.99 | -0.001708 | 57.50% | -1.23 | -1.34 | 0.506 | -3.17 | 1/14 |
| V2_seg_half_kelly_5gate_N250 | 1358 | 43,989 | -9.18% | 5,959.80 | -0.001527 | 54.48% | -1.06 | -1.19 | 0.507 | -3.08 | 1/14 |

## 3.4 Results - Maker at bid, 1.75% maker fee + adverse haircut

| variant | bets | staked $ | net ROI | end bankroll | mean daily log | max DD | Sharpe | Sortino | hit rate | t-stat (bet) | positive folds |
|---|---|---|---|---|---|---|---|---|---|---|---|
| B0_flat_equal_dollar | 45364 | 175,499 | +1.20% | 12,105.06 | 0.000564 | 11.06% | 1.20 | 1.92 | 0.494 | -2.86 | 8/14 |
| B1_global_kelly_025 | 43219 | 5,394,499 | +1.79% | 106,793.33 | 0.006986 | 40.34% | 2.77 | 5.44 | 0.497 | -1.75 | 9/14 |
| B1_global_kelly_050 | 43219 | 4,084,511 | +1.17% | 57,780.77 | 0.005174 | 49.03% | 2.03 | 3.58 | 0.497 | -1.75 | 9/14 |
| V1_seg_half_kelly_N50 | 26589 | 6,286,380 | +2.68% | 178,457.04 | 0.008501 | 37.79% | 3.26 | 6.59 | 0.533 | 5.53 | 11/14 |
| V1_seg_half_kelly_N100 | 26589 | 6,062,779 | +2.72% | 174,625.39 | 0.008437 | 37.27% | 3.25 | 6.58 | 0.533 | 5.53 | 11/14 |
| V1_seg_half_kelly_N250 | 26589 | 5,651,892 | +2.82% | 169,617.64 | 0.008351 | 36.21% | 3.24 | 6.62 | 0.533 | 5.53 | 11/14 |
| V2_seg_half_kelly_5gate_N50 | 6779 | 173,679 | +2.00% | 13,465.94 | 0.000878 | 23.16% | 0.98 | 1.36 | 0.495 | -1.12 | 6/14 |
| V2_seg_half_kelly_5gate_N100 | 7536 | 169,003 | +1.80% | 13,036.76 | 0.000782 | 21.12% | 0.91 | 1.25 | 0.500 | -1.29 | 6/14 |
| V2_seg_half_kelly_5gate_N250 | 7536 | 151,274 | +1.54% | 12,326.16 | 0.000617 | 20.57% | 0.78 | 1.06 | 0.500 | -1.29 | 7/14 |

Maker sensitivity at bid+1c (25.11% fill, 0.81pp adverse haircut): V1 N100 net ROI +2.75%, end bankroll <redacted>, max DD 45.87%, t(bet) 5.08. Maker point estimates are expected-fill diagnostics only: shadow_sim covers 10 ET dates (<15-date gate), F3 real bid fill rate is only 5.87%, and F3 true closing-mid CLV is negative. Maker results do not grant a PASS and do not override the failed 1c-2c taker stress gate.

## 4. Key OOS comparison after 1c slippage stress (taker fee 7%)

| variant | bets | net ROI | end bankroll | mean daily log | max DD | t-stat (bet) | t-stat (day) | positive folds | pass^k |
|---|---|---|---|---|---|---|---|---|---|
| B0_flat_equal_dollar | 45364 | -10.50% | 1.00 | -0.027169 | 99.99% | -15.84 | -5.49 | 1/14 | no |
| B1_global_kelly_025 | 35082 | -9.23% | 5.47 | -0.022154 | 99.95% | -12.04 | -4.24 | 4/14 | no |
| B1_global_kelly_050 | 35082 | -9.50% | 1.00 | -0.027169 | 99.99% | -12.04 | -4.44 | 2/14 | no |
| V1_seg_half_kelly_N100 | 9128 | +2.10% | 32,688.56 | 0.003494 | 68.96% | -2.38 | 1.58 | 6/14 | no |
| V2_seg_half_kelly_5gate_N100 | 1680 | -1.21% | 9,075.37 | -0.000286 | 45.59% | -1.60 | 0.01 | 5/14 | no |

Note on V1 at 1c slippage: stake-weighted net ROI is slightly positive, but the unweighted per-bet mean return and both t-statistics remain below 2.0 (t_bet and t_day shown), and at 2c slippage V1 net ROI turns negative. Large Kelly stakes on high-conviction legs lift weighted PnL while the average leg still loses; this is not a statistically significant edge and fails the promotion gate.

Pass gate check (V1/V2 vs B0 and both B1 variants, growth AND max DD, t>=2.0):

- `taker_slip1` `V1_seg_half_kelly_N100`: pass=False (net ROI +2.10%, t_bet -2.38, t_day 1.58, end $32,688.56, DD 68.96%)
- `taker_slip1` `V2_seg_half_kelly_5gate_N100`: pass=False (net ROI -1.21%, t_bet -1.60, t_day 0.01, end $9,075.37, DD 45.59%)
- `taker_slip2` `V1_seg_half_kelly_N100`: pass=False (net ROI -0.27%, t_bet -3.22, t_day 0.59, end $9,014.77, DD 69.70%)
- `taker_slip2` `V2_seg_half_kelly_5gate_N100`: pass=False (net ROI -10.19%, t_bet -3.17, t_day -1.42, end $5,603.99, DD 57.50%)

## 5. Empirical-Bayes prior segment statistics (taker_slip1, N0=100, OOS folds sample)

| fold | segment | n_pos | n_all | raw ROI | raw CLV prox | raw BSS | EB weight | shrunk ROI | shrunk CLV | V1 gate |
|---|---|---|---|---|---|---|---|---|---|---|
| 2024-12 | NBA|player_assists | 433 | 1413 | -9.90% | +5.16% | -0.003 | 0.812 | -8.04% | +4.20% | no |
| 2024-12 | NBA|player_points | 71 | 1422 | -9.55% | +3.98% | -0.000 | 0.415 | -3.97% | +1.65% | no |
| 2024-12 | NBA|player_rebounds | 48 | 1420 | -23.43% | +5.04% | -0.002 | 0.324 | -7.60% | +1.63% | no |
| 2024-12 | NBA|player_threes | 339 | 1287 | -8.37% | +5.97% | -0.000 | 0.772 | -6.47% | +4.61% | no |
| 2024-12 | NFL|player_reception_yds | 1707 | 5122 | -0.03% | +8.14% | 0.018 | 0.945 | -0.03% | +7.69% | no |
| 2024-12 | NFL|player_receptions | 833 | 2728 | -5.15% | +7.95% | 0.012 | 0.893 | -4.60% | +7.09% | no |
| 2024-12 | NFL|player_rush_yds | 883 | 2476 | +3.23% | +9.43% | 0.049 | 0.898 | +2.90% | +8.47% | YES |
| 2024-12 | NHL|player_points | 0 | 0 | +0.00% | +0.00% | 0.000 | 0.000 | +0.00% | +0.00% | no |
| 2024-12 | NHL|player_shots_on_goal | 0 | 0 | +0.00% | +0.00% | 0.000 | 0.000 | +0.00% | +0.00% | no |
| 2025-10 | NBA|player_assists | 1931 | 6241 | -11.97% | +5.24% | -0.005 | 0.951 | -11.38% | +4.99% | no |
| 2025-10 | NBA|player_points | 401 | 6499 | -15.94% | +3.94% | -0.002 | 0.800 | -12.76% | +3.16% | no |
| 2025-10 | NBA|player_rebounds | 293 | 6405 | -14.06% | +4.88% | -0.001 | 0.746 | -10.48% | +3.64% | no |
| 2025-10 | NBA|player_threes | 1448 | 5871 | -17.44% | +6.03% | -0.009 | 0.935 | -16.32% | +5.64% | no |
| 2025-10 | NCAAB|moneyline | 0 | 0 | +0.00% | +0.00% | 0.000 | 0.000 | +0.00% | +0.00% | no |
| 2025-10 | NCAAB|spread | 0 | 0 | +0.00% | +0.00% | 0.000 | 0.000 | +0.00% | +0.00% | no |
| 2025-10 | NCAAB|total | 0 | 0 | +0.00% | +0.00% | 0.000 | 0.000 | +0.00% | +0.00% | no |
| 2025-10 | NFL|player_reception_yds | 4264 | 13042 | -0.94% | +8.22% | 0.011 | 0.977 | -0.91% | +8.03% | no |
| 2025-10 | NFL|player_receptions | 1933 | 6254 | -2.78% | +8.14% | 0.009 | 0.951 | -2.64% | +7.74% | no |
| 2025-10 | NFL|player_rush_yds | 2209 | 6262 | +0.58% | +9.61% | 0.025 | 0.957 | +0.55% | +9.20% | YES |
| 2025-10 | NHL|player_points | 612 | 2142 | -11.83% | +6.60% | -0.011 | 0.860 | -10.17% | +5.67% | no |
| 2025-10 | NHL|player_shots_on_goal | 554 | 2054 | -6.27% | +7.02% | -0.006 | 0.847 | -5.31% | +5.94% | no |
| 2026-04 | NBA|player_assists | 3201 | 11610 | -12.18% | +5.28% | -0.005 | 0.970 | -11.81% | +5.12% | no |
| 2026-04 | NBA|player_points | 481 | 12406 | -13.63% | +3.92% | -0.002 | 0.828 | -11.28% | +3.25% | no |
| 2026-04 | NBA|player_rebounds | 649 | 12190 | -10.84% | +4.91% | -0.001 | 0.866 | -9.39% | +4.26% | no |
| 2026-04 | NBA|player_threes | 2730 | 11051 | -17.90% | +6.12% | -0.011 | 0.965 | -17.27% | +5.91% | no |
| 2026-04 | NCAAB|moneyline | 1230 | 7680 | -9.74% | +3.84% | -0.004 | 0.925 | -9.00% | +3.55% | no |
| 2026-04 | NCAAB|spread | 778 | 7760 | -12.60% | +3.34% | -0.002 | 0.886 | -11.17% | +2.96% | no |
| 2026-04 | NCAAB|total | 1171 | 7760 | +2.05% | +3.65% | 0.006 | 0.921 | +1.89% | +3.36% | YES |
| 2026-04 | NFL|player_reception_yds | 8126 | 24990 | -0.47% | +8.23% | 0.016 | 0.988 | -0.47% | +8.13% | no |
| 2026-04 | NFL|player_receptions | 3446 | 10852 | +0.94% | +8.31% | 0.021 | 0.972 | +0.91% | +8.08% | YES |
| 2026-04 | NFL|player_rush_yds | 4216 | 12054 | +1.66% | +9.41% | 0.031 | 0.977 | +1.62% | +9.19% | YES |
| 2026-04 | NHL|player_points | 1149 | 4986 | -11.13% | +5.91% | -0.006 | 0.920 | -10.24% | +5.44% | no |
| 2026-04 | NHL|player_shots_on_goal | 1105 | 4840 | -8.20% | +6.19% | -0.004 | 0.917 | -7.52% | +5.68% | no |
| F3_2026-12 | NBA|player_assists | 3256 | 11879 | -12.44% | +5.26% | -0.005 | 0.970 | -12.07% | +5.11% | no |
| F3_2026-12 | NBA|player_points | 486 | 12785 | -14.15% | +3.92% | -0.002 | 0.829 | -11.74% | +3.25% | no |
| F3_2026-12 | NBA|player_rebounds | 662 | 12545 | -10.45% | +4.91% | -0.001 | 0.869 | -9.08% | +4.26% | no |
| F3_2026-12 | NBA|player_threes | 2779 | 11355 | -17.32% | +6.11% | -0.011 | 0.965 | -16.72% | +5.90% | no |
| F3_2026-12 | NCAAB|moneyline | 1241 | 7706 | -9.76% | +3.84% | -0.004 | 0.925 | -9.04% | +3.56% | no |
| F3_2026-12 | NCAAB|spread | 782 | 7786 | -12.36% | +3.33% | -0.002 | 0.887 | -10.96% | +2.96% | no |
| F3_2026-12 | NCAAB|total | 1174 | 7786 | +1.94% | +3.65% | 0.006 | 0.922 | +1.79% | +3.36% | YES |
| F3_2026-12 | NFL|player_reception_yds | 8126 | 24990 | -0.47% | +8.23% | 0.016 | 0.988 | -0.47% | +8.13% | no |
| F3_2026-12 | NFL|player_receptions | 3446 | 10852 | +0.94% | +8.31% | 0.021 | 0.972 | +0.91% | +8.08% | YES |
| F3_2026-12 | NFL|player_rush_yds | 4216 | 12054 | +1.66% | +9.41% | 0.031 | 0.977 | +1.62% | +9.19% | YES |
| F3_2026-12 | NHL|player_points | 1195 | 5246 | -10.37% | +5.90% | -0.005 | 0.923 | -9.57% | +5.44% | no |
| F3_2026-12 | NHL|player_shots_on_goal | 1153 | 5074 | -7.55% | +6.16% | -0.003 | 0.920 | -6.95% | +5.66% | no |

## 6. Per-fold OOS net ROI and bankroll growth (taker_slip1, N0=100)

| fold | B0 ROI/bankroll | B1 0.25 ROI/bankroll | V1 N100 ROI/bankroll | V2 N100 ROI/bankroll |
|---|---|---|---|---|
| 2024-12 | -9.93% / -75.19% | -9.03% / -67.98% | +2.24% / +21.84% | +2.16% / +3.14% |
| 2025-01 | -12.31% / -91.87% | -9.44% / -67.87% | -29.66% / -26.62% | -67.29% / -6.73% |
| 2025-02 | -21.62% / -93.36% | -18.53% / -66.28% | +0.00% / +0.00% | +0.00% / +0.00% |
| 2025-03 | -12.19% / -87.63% | -14.73% / -79.56% | +0.00% / +0.00% | +0.00% / +0.00% |
| 2025-04 | -9.72% / -27.71% | -8.63% / -30.79% | +0.00% / +0.00% | +0.00% / +0.00% |
| 2025-09 | -8.03% / -16.51% | +2.45% / +15.61% | +7.48% / +33.83% | -100.00% / -5.00% |
| 2025-10 | -2.02% / +1.10% | +8.51% / +88.83% | +17.42% / +101.82% | +128.23% / +5.05% |
| 2025-11 | -9.23% / -0.45% | +2.97% / +29.61% | +6.79% / +49.48% | +109.58% / +7.21% |
| 2025-12 | -9.84% / -0.64% | -2.38% / -19.88% | +3.69% / +30.00% | +20.93% / +6.35% |
| 2026-01 | -10.35% / +0.00% | -10.66% / -68.00% | +10.80% / +25.56% | +37.09% / +13.62% |
| 2026-02 | -7.90% / +0.00% | -9.35% / -49.26% | +0.00% / +0.00% | +0.00% / +0.00% |
| 2026-03 | -10.95% / +0.00% | -8.47% / -42.39% | +0.00% / +0.00% | +0.00% / +0.00% |
| 2026-04 | +2.22% / +64.53% | +2.25% / +2.80% | -100.00% / -1.68% | +0.00% / +0.00% |
| F3_2026-12 | -17.87% / -39.22% | -7.65% / -48.82% | -9.04% / -43.57% | -6.43% / -27.03% |

## 7. Per-fold stats for V2 N100 after 2c slippage stress (taker_slip2)

| fold | eligible | bets | net ROI | fold bankroll return | fold max DD | hit rate | t-stat |
|---|---|---|---|---|---|---|---|
| 2024-12 | 3029 | 52 | -8.63% | -11.51% | 23.59% | 0.519 | -0.43 |
| 2025-01 | 1178 | 3 | -68.36% | -3.66% | 3.66% | 0.333 | -0.69 |
| 2025-02 | 748 | 0 | +0.00% | +0.00% | 0.00% | n/a | n/a |
| 2025-03 | 1137 | 0 | +0.00% | +0.00% | 0.00% | n/a | n/a |
| 2025-04 | 467 | 0 | +0.00% | +0.00% | 0.00% | n/a | n/a |
| 2025-09 | 2201 | 1 | -100.00% | -2.78% | 2.78% | 0.000 | n/a |
| 2025-10 | 2617 | 0 | +0.00% | +0.00% | 0.00% | n/a | n/a |
| 2025-11 | 3390 | 2 | +45.63% | +0.92% | 0.60% | 0.500 | 0.04 |
| 2025-12 | 3200 | 1 | -100.00% | -0.61% | 0.61% | 0.000 | n/a |
| 2026-01 | 2504 | 0 | +0.00% | +0.00% | 0.00% | n/a | n/a |
| 2026-02 | 1643 | 0 | +0.00% | +0.00% | 0.00% | n/a | n/a |
| 2026-03 | 1283 | 0 | +0.00% | +0.00% | 0.00% | n/a | n/a |
| 2026-04 | 234 | 0 | +0.00% | +0.00% | 0.00% | n/a | n/a |
| F3_2026-12 | 15475 | 1310 | -9.39% | -32.59% | 41.74% | 0.507 | -3.08 |

## 8. F3 Dec-2026 true CLV and segment counts

| segment | F3 all | F3 pos | mean p - ask | mean mid_close - ask |
|---|---|---|---|---|
| NBA|player_assists | 5089 | 2290 | +4.88% | -0.74% |
| NBA|player_points | 6886 | 3120 | +5.43% | -0.68% |
| NBA|player_rebounds | 7420 | 3282 | +4.64% | -0.64% |
| NBA|player_threes | 6883 | 2936 | +3.71% | -0.70% |
| NCAAB|moneyline | 614 | 284 | +8.89% | -0.48% |
| NCAAB|spread | 8387 | 3575 | +8.19% | -0.86% |
| NCAAB|total | 9667 | 3925 | +6.07% | -1.07% |
| NFL|player_reception_yds | 0 | 0 | n/a | n/a |
| NFL|player_receptions | 0 | 0 | n/a | n/a |
| NFL|player_rush_yds | 0 | 0 | n/a | n/a |
| NHL|player_points | 4076 | 1750 | +4.28% | -0.63% |
| NHL|player_shots_on_goal | 0 | 0 | n/a | n/a |

## 9. Limitations and interpretation

- Historical panels contain player props (NBA/NFL/NHL) and NCAAB game lines; no NBA/NHL/NFL game-line ML/spread/total model predictions were available.
- F3 Dec-2026 panel has NBA/NHL props and NCAAB game lines; no NFL and no NBA/NHL game lines.
- NBA historical panel is YES-side only; its NO-side positive candidates are not evaluable.
- Historical panels carry one consensus snapshot; true closing quote is unavailable. Historical CLV is a proxy = p_model - fair; F3 true CLV = mid_close - ask.
- Maker regime is an expected-fill approximation using shadow_sim fill rates and a mandated-range adverse-selection haircut; shadow_sim covers 10 ET dates (coverage gate 15+ = False), so maker results are secondary diagnostics.
- Historical consensus quotes do not provide future minimum asks; maker fill conditioning for historical folds is not directly observable.
- Kelly sizing uses model probability p without recalibration; F3 and historical panels come from different OOS model families.
- t-stat is computed on staked per-bet net returns (unweighted); daily portfolio t-stat is also reported; PASS requires both >= 2.0 and positive ROI.
- B0 flat equal-dollar is fixed $100 per leg unless daily gross stake exceeds 50% of bankroll, in which case that day's legs are scaled equally; under sustained negative EV this daily cap leads to near-ruin in taker stress.
- Empirical-Bayes shrinkage is estimated per segment from strictly earlier folds; the gate requires positive shrunk net ROI and positive shrunk CLV proxy. After 1c-2c slippage and Kalshi fees, most segment priors are negative, so V1/V2 stay out of those segments or trade much less, but they do not produce positive OOS net ROI or t >= 2.0.

## 10. Files

- Script: `research/freebuff_runs/xres041_segment_specialization_and_kelly_concentration.py`
- JSON: `research/freebuff_runs/xres041_segment_specialization_and_kelly_concentration.json`
- Report: `research/freebuff_runs/xres041_segment_specialization_and_kelly_concentration.md`
- No intermediate raw prediction dumps were written; no shared inputs were deleted.
