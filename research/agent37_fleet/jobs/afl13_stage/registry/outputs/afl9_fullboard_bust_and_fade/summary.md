# AFL-9 — Full-board bust prediction, contrarian fades, and 3-leg paper tickets

Research/paper only. No live models, parlay builders, or trading scripts were changed; no protected databases were opened; no git push; no real bets.

## Verdict

**0 candidates cleared the full promotion bar.** Across 1233 tests, 493 passed BH and 181 passed Bonferroni. No positive strategy met every promotion requirement.

## Batch telemetry

| Batch ID | Shards | Wall time | Estimated cost | Deleted | cleanup_errors | Remaining balance |
|---|---|---|---|---|---|---|
| 9a263dd588724feca59f75c44f883858 | 36/36 | 58.6 s | 0.00776 USD | 36/36 | [] | 55.583574 USD |

Each sandbox used 2 vCPU / 4 GB. Other batches’ sandboxes were left untouched. Auto top-up remains off.

## Data and cutoff

All 36 shards verified staged inputs. Maximum game date: **2026-12-25**. Rows dated >= 2026-12-27: **0**. Final-holdout rows: **0**. Walk-forward game overlap: **0**.

From AFL-8’s 338,333 real-Kalshi legs, 77,870 confirmed-pregame legs with ask >= 0.80 were retained. Unknown-timing fs_forward rows were excluded. No real-Kalshi MLB full-board data were available. NCAAB is shadow-only and excluded from the pooled model.

| Sport | Legs | Games | Dates | Player props | Prior player history | Closing spread | Injury data | Opposite ask |
|---|---|---|---|---|---|---|---|---|
| NBA | 18590 | 376 | 52 | 9398 | 9363 | 18526 | 9398 | 18472 |
| NCAAB | 29137 | 1907 | 47 | 0 | 0 | 3240 | 0 | 29137 |
| NCAAF | 17007 | 1412 | 58 | 0 | 0 | 0 | 0 | 17007 |
| NFL | 9596 | 75 | 29 | 9596 | 8982 | 9596 | 9596 | 9596 |
| NHL | 3540 | 349 | 49 | 1433 | 1431 | 3517 | 0 | 3537 |

- Only confirmed-pregame real Kalshi asks >=0.80 retained; unknown-timing fs_forward rows excluded.
- Player histories restricted to current season and strictly earlier dates.
- NBA box_pg records dnp=0 throughout; dnp_rate10 is inferred from missed prior team games.
- NFL minutes use offensive snaps; NFL starter_rate10 uses prior offensive snap share >=50%.
- NFL weekly injury reports have no publication timestamp; joined to the same scheduled week as pregame reports.
- Closing lines are the last pregame lines and may postdate an earlier Kalshi quote.
- NFL and college candles record yes bid and yes ask. Kalshi opposite ask is the exchange-equivalent complement of the observed bid, never 1 minus the favorite ask.
- College closing-line export does not overlap NCAAF board dates; separate Kalshi pregame market context added.
- Player history ends December 23 for NBA and December 15 for NHL; later legs use only the last available earlier history.

## Track 1 — Walk-forward bust prediction

Each scope uses its first 25% of dates (minimum five) for initial training and predicts four subsequent blocks from strictly earlier dates. Top deciles and quintiles rank predicted excess bust probability, model probability minus (1 − ask), within sport and date. Lift is actual bust rate minus the Kalshi-implied bust rate.

### Evaluation at ask >= 0.80; trained at ask >= 0.80

| Scope | Model | OOS legs | AUC | Kalshi AUC | Brier | Kalshi Brier | Top 10% bust / lift pp | Top 20% bust / lift pp |
|---|---|---|---|---|---|---|---|---|
| POOLED | logistic | 43945 | 0.608 | 0.640 | 0.1126 | 0.1023 | 15.8% / 3.36 | 14.0% / 2.80 |
| POOLED | l1_logistic | 43945 | 0.625 | 0.640 | 0.1068 | 0.1023 | 14.9% / 3.35 | 13.4% / 3.05 |
| POOLED | hgb | 43945 | 0.611 | 0.640 | 0.1055 | 0.1023 | 13.1% / 2.30 | 12.9% / 2.62 |
| POOLED | rf | 43945 | 0.621 | 0.640 | 0.1033 | 0.1023 | 11.9% / 2.51 | 12.1% / 2.50 |
| NBA | logistic | 15477 | 0.606 | 0.651 | 0.1047 | 0.0998 | 14.2% / 2.16 | 12.5% / 1.56 |
| NBA | l1_logistic | 15477 | 0.628 | 0.651 | 0.1007 | 0.0998 | 12.2% / 1.95 | 10.9% / 1.63 |
| NBA | hgb | 15477 | 0.614 | 0.651 | 0.1033 | 0.0998 | 13.3% / 1.26 | 12.6% / 1.50 |
| NBA | rf | 15477 | 0.613 | 0.651 | 0.1014 | 0.0998 | 10.6% / 1.08 | 11.2% / 1.66 |
| NFL | logistic | 6874 | 0.604 | 0.667 | 0.0888 | 0.0813 | 11.2% / -1.95 | 9.1% / -1.98 |
| NFL | l1_logistic | 6874 | 0.640 | 0.667 | 0.0828 | 0.0813 | 3.3% / -3.09 | 4.3% / -1.73 |
| NFL | hgb | 6874 | 0.604 | 0.667 | 0.0856 | 0.0813 | 9.6% / -1.36 | 8.2% / -1.44 |
| NFL | rf | 6874 | 0.613 | 0.667 | 0.0837 | 0.0813 | 8.0% / -0.38 | 7.0% / -1.21 |
| NHL | logistic | 2923 | 0.599 | 0.619 | 0.0996 | 0.0956 | 13.3% / 1.61 | 13.0% / 1.86 |
| NHL | l1_logistic | 2923 | 0.618 | 0.619 | 0.0960 | 0.0956 | 5.8% / 2.90 | 4.8% / 1.31 |
| NHL | hgb | 2923 | 0.575 | 0.619 | 0.1006 | 0.0956 | 12.0% / 0.94 | 9.4% / -0.41 |
| NHL | rf | 2923 | 0.605 | 0.619 | 0.0964 | 0.0956 | 11.7% / 1.07 | 11.4% / 1.82 |
| NCAAF | logistic | 16215 | 0.627 | 0.617 | 0.1163 | 0.1173 | 19.2% / 7.05 | 17.7% / 6.48 |
| NCAAF | l1_logistic | 16215 | 0.621 | 0.617 | 0.1165 | 0.1173 | 15.4% / 7.34 | 14.4% / 6.41 |
| NCAAF | hgb | 16215 | 0.594 | 0.617 | 0.1188 | 0.1173 | 16.6% / 5.93 | 15.1% / 4.39 |
| NCAAF | rf | 16215 | 0.610 | 0.617 | 0.1170 | 0.1173 | 15.0% / 6.00 | 15.1% / 5.27 |
| NCAAB shadow | logistic | 21314 | 0.658 | 0.664 | 0.0896 | 0.0894 | 14.5% / 2.88 | 12.4% / 2.46 |
| NCAAB shadow | l1_logistic | 21314 | 0.667 | 0.664 | 0.0889 | 0.0894 | 10.1% / 3.23 | 8.7% / 2.34 |
| NCAAB shadow | hgb | 21314 | 0.645 | 0.664 | 0.0903 | 0.0894 | 12.1% / 2.20 | 10.8% / 1.85 |
| NCAAB shadow | rf | 21314 | 0.655 | 0.664 | 0.0895 | 0.0894 | 13.7% / 4.24 | 11.8% / 2.60 |

### Evaluation at ask >= 0.85; trained at ask >= 0.80

| Scope | Model | OOS legs | AUC | Kalshi AUC | Brier | Kalshi Brier | Top 10% bust / lift pp | Top 20% bust / lift pp |
|---|---|---|---|---|---|---|---|---|
| POOLED | logistic | 34218 | 0.594 | 0.619 | 0.0969 | 0.0873 | 13.0% / 3.54 | 11.4% / 2.81 |
| POOLED | l1_logistic | 34218 | 0.607 | 0.619 | 0.0914 | 0.0873 | 12.3% / 3.73 | 11.0% / 3.14 |
| POOLED | hgb | 34218 | 0.594 | 0.619 | 0.0901 | 0.0873 | 11.4% / 2.66 | 11.0% / 2.68 |
| POOLED | rf | 34218 | 0.598 | 0.619 | 0.0881 | 0.0873 | 10.2% / 2.80 | 10.1% / 2.49 |
| NBA | logistic | 12102 | 0.578 | 0.625 | 0.0876 | 0.0835 | 10.7% / 1.16 | 9.7% / 1.04 |
| NBA | l1_logistic | 12102 | 0.599 | 0.625 | 0.0842 | 0.0835 | 9.2% / 1.13 | 8.3% / 0.92 |
| NBA | hgb | 12102 | 0.591 | 0.625 | 0.0864 | 0.0835 | 9.8% / 0.55 | 10.0% / 1.40 |
| NBA | rf | 12102 | 0.578 | 0.625 | 0.0852 | 0.0835 | 7.1% / -0.17 | 8.4% / 0.97 |
| NFL | logistic | 5528 | 0.579 | 0.641 | 0.0724 | 0.0668 | 8.3% / -1.10 | 6.9% / -1.33 |
| NFL | l1_logistic | 5528 | 0.609 | 0.641 | 0.0681 | 0.0668 | 2.1% / -2.67 | 3.1% / -1.64 |
| NFL | hgb | 5528 | 0.577 | 0.641 | 0.0699 | 0.0668 | 8.5% / -0.15 | 6.5% / -1.02 |
| NFL | rf | 5528 | 0.575 | 0.641 | 0.0690 | 0.0668 | 5.5% / -1.04 | 5.5% / -1.10 |
| NHL | logistic | 2155 | 0.605 | 0.617 | 0.0874 | 0.0839 | 10.3% / 1.07 | 11.7% / 3.07 |
| NHL | l1_logistic | 2155 | 0.610 | 0.617 | 0.0846 | 0.0839 | 6.5% / 3.67 | 4.7% / 1.47 |
| NHL | hgb | 2155 | 0.584 | 0.617 | 0.0879 | 0.0839 | 9.5% / 0.97 | 8.1% / 0.35 |
| NHL | rf | 2155 | 0.605 | 0.617 | 0.0844 | 0.0839 | 12.5% / 5.08 | 10.6% / 3.61 |
| NCAAF | logistic | 12345 | 0.615 | 0.598 | 0.1018 | 0.1030 | 15.7% / 7.00 | 14.8% / 6.66 |
| NCAAF | l1_logistic | 12345 | 0.602 | 0.598 | 0.1021 | 0.1030 | 13.6% / 7.34 | 12.8% / 6.47 |
| NCAAF | hgb | 12345 | 0.582 | 0.598 | 0.1039 | 0.1030 | 15.2% / 6.00 | 13.7% / 4.76 |
| NCAAF | rf | 12345 | 0.600 | 0.598 | 0.1024 | 0.1030 | 14.2% / 6.69 | 13.7% / 5.61 |
| NCAAB shadow | logistic | 18229 | 0.638 | 0.645 | 0.0782 | 0.0782 | 10.2% / 2.47 | 9.4% / 2.16 |
| NCAAB shadow | l1_logistic | 18229 | 0.650 | 0.645 | 0.0776 | 0.0782 | 7.8% / 3.30 | 7.2% / 2.60 |
| NCAAB shadow | hgb | 18229 | 0.625 | 0.645 | 0.0787 | 0.0782 | 10.2% / 2.64 | 8.7% / 1.83 |
| NCAAB shadow | rf | 18229 | 0.632 | 0.645 | 0.0782 | 0.0782 | 10.7% / 3.81 | 9.3% / 2.28 |

### Separately trained models at ask >= 0.85

| Scope | Model | OOS legs | AUC | Kalshi AUC | Brier | Kalshi Brier | Top 10% lift pp | Top 20% lift pp |
|---|---|---|---|---|---|---|---|---|
| POOLED | logistic | 34218 | 0.576 | 0.619 | 0.0938 | 0.0873 | 3.23 | 2.93 |
| POOLED | hgb | 34218 | 0.587 | 0.619 | 0.0899 | 0.0873 | 2.27 | 2.27 |
| NBA | logistic | 12102 | 0.571 | 0.625 | 0.0885 | 0.0835 | 0.68 | 0.70 |
| NBA | hgb | 12102 | 0.581 | 0.625 | 0.0872 | 0.0835 | 0.10 | 1.11 |
| NFL | logistic | 5528 | 0.573 | 0.641 | 0.0730 | 0.0668 | -0.50 | -0.73 |
| NFL | hgb | 5528 | 0.578 | 0.641 | 0.0694 | 0.0668 | 1.40 | 0.34 |
| NHL | logistic | 2155 | 0.606 | 0.617 | 0.1153 | 0.0839 | 1.88 | 2.41 |
| NHL | hgb | 2155 | 0.582 | 0.617 | 0.0882 | 0.0839 | 1.38 | 1.28 |
| NCAAF | logistic | 12345 | 0.617 | 0.598 | 0.1016 | 0.1030 | 8.17 | 7.43 |
| NCAAF | hgb | 12345 | 0.581 | 0.598 | 0.1041 | 0.1030 | 5.11 | 4.71 |
| NCAAB | logistic | 18229 | 0.637 | 0.645 | 0.0785 | 0.0782 | 2.36 | 2.11 |
| NCAAB | hgb | 18229 | 0.617 | 0.645 | 0.0788 | 0.0782 | 3.01 | 1.86 |

### Feature importance and calibration

HGB importance is the increase in out-of-sample Brier score after permuting a feature in the final fold. Full importance values, logistic coefficients, and calibration bins are in summary.json.

| Scope | Top HGB features |
|---|---|
| POOLED | ask (0.00483), abs_closing_spread (0.00043), opp_def (0.00040), bid_ask_spread (0.00026), kalshi_pregame_abs_spread (0.00026), team_closing_spread (0.00020), min_std10 (0.00019), team_pace (0.00015) |
| NBA | ask (0.00349), side_cushion (0.00102), min_trend (0.00024), ask_size (0.00019), bid_ask_spread (0.00019), line_z_score (0.00012), opp_def (0.00008), is_b2b (0.00008) |
| NFL | ask (0.00485), stat_trend (0.00074), min_std10 (0.00069), min_mean10 (0.00059), rest_days (0.00048), closing_total (0.00044), line_z_score (0.00039), line_vs_player_mean10 (0.00036) |
| NHL | team_closing_spread (0.00630), ask (0.00033), abs_closing_spread (0.00028), kalshi_pregame_total (0.00026), backed_team_spread (0.00020), min_std10 (0.00018), stat_trend (0.00013), total_line_vs_close (0.00009) |
| NCAAF | ask (0.00542), bid_ask_spread (0.00166), kalshi_pregame_abs_spread (0.00058), fam_Spread (0.00015), volume (0.00011), kalshi_pregame_total (0.00009), is_yes (0.00007), fam_Total (0.00004) |
| NCAAB | ask (0.00453), kalshi_pregame_abs_spread (0.00023), ask_size (0.00021), minutes_to_tip (0.00016), kalshi_pregame_total (0.00007), ask_logit (0.00006), bid_ask_spread (0.00006), is_yes (0.00004) |

Pooled HGB calibration:

| Predicted bust bin | Legs | Mean prediction | Actual bust | Kalshi implied bust |
|---|---|---|---|---|
| (-0.001, 0.02] | 288 | 1.7% | 5.2% | 2.9% |
| (0.02, 0.05] | 6416 | 3.7% | 5.8% | 4.2% |
| (0.05, 0.1] | 12762 | 7.4% | 8.9% | 7.5% |
| (0.1, 0.15] | 9957 | 12.4% | 13.1% | 11.8% |
| (0.15, 0.2] | 8455 | 17.4% | 16.2% | 14.7% |
| (0.2, 0.3] | 4765 | 23.1% | 17.0% | 15.8% |
| (0.3, 0.5] | 1214 | 38.4% | 15.8% | 11.7% |
| (0.5, 1.001] | 88 | 53.8% | 17.0% | 9.9% |

Univariate forward diagnostics, pooled non-shadow:

| Condition | Legs | Bust | Implied | Lift pp | t game / date |
|---|---|---|---|---|---|
| low minutes (<20) | 2330 | 11.5% | 11.1% | 0.32 | 0.34 / 0.45 |
| minutes decline (<-3) | 1887 | 9.6% | 10.4% | -0.83 | -0.72 / -0.76 |
| minutes volatility (>6) | 6069 | 9.6% | 9.9% | -0.29 | -0.47 / -0.46 |
| prior missed games (>=0.2) | 3622 | 10.7% | 10.6% | 0.08 | 0.11 / 0.10 |
| back-to-back | 2529 | 12.7% | 10.0% | 2.70 | 2.38 / 2.58 |
| usage decline | 7527 | 11.3% | 10.7% | 0.64 | 1.26 / 1.12 |
| questionable | 462 | 9.7% | 9.6% | 0.10 | 0.04 / 0.04 |
| limited practice | 551 | 7.1% | 9.3% | -2.26 | -1.12 / -1.75 |
| closing spread >=7.5 | 6546 | 11.2% | 10.3% | 0.87 | 1.32 / 1.26 |
| closing spread >=10.5 | 2602 | 11.8% | 10.3% | 1.45 | 1.24 / 1.15 |
| favorite team | 10774 | 10.5% | 10.3% | 0.19 | 0.42 / 0.37 |
| underdog team | 10297 | 11.0% | 10.3% | 0.70 | 1.36 / 1.43 |
| wide bid-ask (>0.03) | 6383 | 14.2% | 8.7% | 5.46 | 9.80 / 8.11 |
| YES | 10265 | 13.9% | 11.5% | 2.38 | 4.13 / 3.33 |
| NO | 31224 | 11.4% | 10.2% | 1.19 | 3.60 / 3.66 |
| negative side cushion | 72 | 29.2% | 14.5% | 14.68 | 1.38 / 1.32 |

## Track 2 — Contrarian fades

Opposite asks were matched on the exact same ticker and timestamp as the AFL-8 quote. No opposite price was inferred as 1 − favorite ask. NBA and NHL logs directly record both sides. NFL and college candles record YES bid and YES ask; in Kalshi’s unified binary order book, NO ask = 1 − YES bid. Candle-derived prices are reported separately.

| Scope | Favorites 0.85–0.99 | Matched | Coverage | Direct opposite ask | Candle order book | Mean vig | Median vig | 90th pct vig |
|---|---|---|---|---|---|---|---|---|
| ALL | 62930 | 62823 | 99.8% | 26414 | 36409 | 0.0404 | 0.0200 | 0.0800 |
| source:college_pregame_candles | 28698 | 28698 | 100.0% | 0 | 28698 | 0.0579 | 0.0300 | 0.1500 |
| source:nfl_pregame_candles | 7711 | 7711 | 100.0% | 0 | 7711 | 0.0171 | 0.0100 | 0.0300 |
| source:nightly_game_lines | 9134 | 9027 | 98.8% | 9027 | 0 | 0.0232 | 0.0200 | 0.0300 |
| source:quote_time_log | 17387 | 17387 | 100.0% | 17387 | 0 | 0.0308 | 0.0200 | 0.0500 |
| sport:NBA | 14672 | 14567 | 99.3% | 14567 | 0 | 0.0216 | 0.0200 | 0.0300 |
| sport:NCAAB | 24952 | 24952 | 100.0% | 9244 | 15708 | 0.0483 | 0.0300 | 0.0900 |
| sport:NCAAF | 12990 | 12990 | 100.0% | 0 | 12990 | 0.0633 | 0.0200 | 0.2000 |
| sport:NFL | 7711 | 7711 | 100.0% | 0 | 7711 | 0.0171 | 0.0100 | 0.0300 |
| sport:NHL | 2605 | 2603 | 99.9% | 2603 | 0 | 0.0248 | 0.0100 | 0.0300 |

ROI = total profit / total cost, including taker fee 0.07 × p × (1 − p). Results below are forward-only. “Fade YES” buys NO against a YES favorite; “fade NO” buys YES against a NO favorite. Vig = favorite ask + opposite ask − 1.

| Fade | Legs | Hit | Opposite ask | Vig | Net ROI | t game / date | LODO ROI | Excl. top payout |
|---|---|---|---|---|---|---|---|---|
| ALL non-shadow, opposite <= 0.15 | 25727 | 8.7% | 0.096 | 0.019 | -15.5% | -5.32 / -6.17 | -16.8% to -14.8% | -15.6% |
| ALL non-shadow, opposite <= 0.10 | 14650 | 6.2% | 0.071 | 0.018 | -18.2% | -4.49 / -5.85 | -19.5% to -17.5% | -18.3% |
| ALL non-shadow, opposite <= 0.05 | 3740 | 3.3% | 0.042 | 0.018 | -25.3% | -3.08 / -2.86 | -32.2% to -23.7% | -25.9% |
| NBA, opposite <= 0.15 | 10614 | 8.5% | 0.095 | 0.019 | -16.3% | -4.01 / -4.33 | -17.4% to -14.6% | -16.4% |
| NBA, opposite <= 0.10 | 6189 | 6.3% | 0.070 | 0.019 | -16.5% | -2.76 / -3.24 | -18.4% to -14.9% | -16.7% |
| NBA, opposite <= 0.05 | 1685 | 3.6% | 0.043 | 0.020 | -22.5% | -1.82 / -2.09 | -26.5% to -19.1% | -23.8% |
| NFL, opposite <= 0.15 | 5173 | 6.9% | 0.087 | 0.018 | -25.7% | -3.45 / -4.21 | -28.8% to -23.6% | -26.0% |
| NFL, opposite <= 0.10 | 3528 | 5.2% | 0.068 | 0.019 | -27.9% | -3.35 / -4.16 | -31.5% to -25.8% | -28.3% |
| NFL, opposite <= 0.05 | 1111 | 3.0% | 0.045 | 0.020 | -37.5% | -3.97 / -5.52 | -39.8% to -33.9% | -39.4% |
| NHL, opposite <= 0.15 | 1913 | 8.7% | 0.092 | 0.015 | -11.6% | -1.41 / -1.65 | -14.7% to -8.6% | -12.2% |
| NHL, opposite <= 0.10 | 1078 | 6.6% | 0.063 | 0.016 | -2.1% | -0.16 / -0.18 | -8.7% to +2.4% | -3.4% |
| NHL, opposite <= 0.05 | 434 | 3.2% | 0.029 | 0.014 | +3.6% | 0.10 / 0.10 | -20.2% to +10.9% | -3.7% |
| NCAAF, opposite <= 0.15 | 8027 | 10.1% | 0.105 | 0.020 | -10.0% | -1.80 / -2.47 | -11.7% to -7.1% | -10.1% |
| NCAAF, opposite <= 0.10 | 3855 | 6.9% | 0.078 | 0.017 | -16.6% | -1.99 / -3.43 | -19.7% to -14.7% | -16.9% |
| NCAAF, opposite <= 0.05 | 510 | 3.5% | 0.043 | 0.013 | -23.9% | -0.80 / -0.75 | -51.9% to -14.4% | -28.0% |
| NCAAB, opposite <= 0.15 | 15780 | 7.8% | 0.089 | 0.029 | -17.3% | -4.96 / -4.87 | -18.9% to -16.1% | -17.4% |
| NCAAB, opposite <= 0.10 | 10045 | 5.6% | 0.067 | 0.028 | -21.0% | -4.70 / -3.92 | -23.2% to -18.2% | -21.2% |
| NCAAB, opposite <= 0.05 | 3412 | 2.9% | 0.040 | 0.022 | -32.6% | -3.92 / -3.25 | -38.6% to -27.0% | -33.3% |
| NCAAF Total, opposite <= 0.15 | 2706 | 10.6% | 0.109 | 0.018 | -7.7% | -1.17 / -0.99 | -11.7% to -3.1% | -8.0% |
| NCAAF Total, opposite <= 0.10 | 1209 | 6.8% | 0.082 | 0.015 | -22.1% | -2.33 / -1.94 | -29.4% to -15.3% | -23.1% |
| NCAAF Total, opposite <= 0.05 | 75 | 2.7% | 0.047 | 0.013 | -46.9% | -1.25 / -0.93 | -100.0% to -37.5% | -73.1% |
| NBA Spread, opposite <= 0.15 | 2510 | 7.4% | 0.078 | 0.020 | -11.0% | -0.84 / -0.83 | -16.7% to -6.3% | -11.4% |
| NBA Spread, opposite <= 0.10 | 1883 | 5.6% | 0.061 | 0.021 | -13.0% | -0.85 / -0.93 | -18.5% to -8.4% | -13.8% |
| NBA Spread, opposite <= 0.05 | 896 | 3.2% | 0.042 | 0.022 | -27.9% | -1.48 / -1.50 | -36.9% to -23.3% | -30.4% |
| NBA PTS, opposite <= 0.15 | 1433 | 9.8% | 0.104 | 0.016 | -10.9% | -1.79 / -3.22 | -12.7% to -9.0% | -11.5% |
| NBA PTS, opposite <= 0.10 | 707 | 7.9% | 0.077 | 0.016 | -3.8% | -0.32 / -0.30 | -11.8% to +4.1% | -5.5% |
| NBA PTS, opposite <= 0.05 | 104 | 2.9% | 0.044 | 0.014 | -38.9% | -1.11 / -1.17 | -57.7% to -29.0% | -58.9% |

### Side splits

| Fade | Legs | Hit | Opposite ask | Vig | Net ROI | t game / date | LODO ROI | Excl. top payout |
|---|---|---|---|---|---|---|---|---|
| ALL non-shadow, opposite <= 0.15, fade YES | 5492 | 9.4% | 0.101 | 0.017 | -12.9% | -2.30 / -2.03 | -16.3% to -11.0% | -13.1% |
| ALL non-shadow, opposite <= 0.15, fade NO | 20235 | 8.5% | 0.095 | 0.019 | -16.3% | -4.87 / -5.12 | -17.5% to -14.9% | -16.3% |
| ALL non-shadow, opposite <= 0.10, fade YES | 2648 | 6.8% | 0.071 | 0.016 | -10.6% | -1.17 / -1.37 | -14.9% to -9.0% | -11.1% |
| ALL non-shadow, opposite <= 0.10, fade NO | 12002 | 6.1% | 0.071 | 0.019 | -19.9% | -4.43 / -4.92 | -21.6% to -19.0% | -20.0% |
| ALL non-shadow, opposite <= 0.05, fade YES | 660 | 3.6% | 0.034 | 0.015 | -0.2% | -0.01 / -0.01 | -12.2% to +4.2% | -4.3% |
| ALL non-shadow, opposite <= 0.05, fade NO | 3080 | 3.3% | 0.044 | 0.019 | -29.6% | -3.49 / -3.47 | -35.4% to -27.9% | -30.2% |
| NCAAF Total, opposite <= 0.15, fade YES | 1260 | 10.8% | 0.107 | 0.019 | -5.4% | -0.51 / -0.59 | -9.8% to -1.0% | -6.0% |
| NCAAF Total, opposite <= 0.15, fade NO | 1446 | 10.5% | 0.110 | 0.018 | -9.7% | -1.02 / -0.83 | -16.9% to -3.5% | -10.3% |
| NCAAF Total, opposite <= 0.10, fade YES | 575 | 7.3% | 0.082 | 0.015 | -15.9% | -1.08 / -1.34 | -20.3% to -9.6% | -17.8% |
| NCAAF Total, opposite <= 0.10, fade NO | 634 | 6.3% | 0.082 | 0.015 | -27.8% | -2.19 / -1.63 | -41.4% to -20.3% | -29.5% |
| NCAAF Total, opposite <= 0.05, fade YES | 35 | 2.9% | 0.047 | 0.014 | -42.5% | -0.73 / -0.74 | -100.0% to -29.5% | -100.0% |
| NCAAF Total, opposite <= 0.05, fade NO | 40 | 2.5% | 0.048 | 0.013 | -50.7% | -1.02 / -1.10 | -100.0% to -38.3% | -100.0% |
| NBA Spread, opposite <= 0.15, fade YES | 20 | 10.0% | 0.132 | 0.015 | -28.6% | -0.41 / -0.40 | -100.0% to -15.4% | -62.6% |
| NBA Spread, opposite <= 0.15, fade NO | 2490 | 7.3% | 0.077 | 0.020 | -10.7% | -0.83 / -0.83 | -15.7% to -6.1% | -11.2% |
| NBA Spread, opposite <= 0.10, fade YES | 2 | 0.0% | 0.095 | 0.010 | -100.0% | — / — | — to — | -100.0% |
| NBA Spread, opposite <= 0.10, fade NO | 1881 | 5.6% | 0.061 | 0.021 | -12.8% | -0.84 / -0.92 | -18.4% to -8.3% | -13.6% |
| NBA Spread, opposite <= 0.05, fade YES | 0 | — | — | — | — | — | — | — |
| NBA Spread, opposite <= 0.05, fade NO | 896 | 3.2% | 0.042 | 0.022 | -27.9% | -1.48 / -1.50 | -36.9% to -23.3% | -30.4% |
| NBA PTS, opposite <= 0.15, fade YES | 323 | 10.8% | 0.116 | 0.014 | -12.0% | -0.87 / -1.00 | -18.7% to -7.1% | -14.4% |
| NBA PTS, opposite <= 0.15, fade NO | 1110 | 9.5% | 0.101 | 0.016 | -10.6% | -1.52 / -2.82 | -12.4% to -9.0% | -11.4% |
| NBA PTS, opposite <= 0.10, fade YES | 105 | 13.3% | 0.088 | 0.014 | +41.7% | 1.13 / 1.28 | +27.9% to +60.3% | +32.6% |
| NBA PTS, opposite <= 0.10, fade NO | 602 | 7.0% | 0.075 | 0.017 | -13.1% | -1.04 / -1.03 | -20.2% to -7.3% | -15.1% |
| NBA PTS, opposite <= 0.05, fade YES | 1 | 0.0% | 0.040 | 0.010 | -100.0% | — / — | — to — | — |
| NBA PTS, opposite <= 0.05, fade NO | 103 | 2.9% | 0.044 | 0.014 | -38.3% | -1.09 / -1.15 | -57.3% to -28.3% | -58.5% |

### Model-targeted fades

Targets use the prespecified pooled HGB walk-forward model, reranked among legs with ask >= 0.85. NCAAB uses a separate shadow model.

| Fade | Legs | Hit | Opposite ask | Vig | Net ROI | t game / date | LODO ROI | Excl. top payout |
|---|---|---|---|---|---|---|---|---|
| ALL non-shadow, top10 | 3488 | 11.4% | 0.150 | 0.062 | -27.9% | -5.77 / -5.73 | -29.8% to -26.3% | -28.1% |
| ALL non-shadow, top20 | 6890 | 11.0% | 0.138 | 0.054 | -24.3% | -6.00 / -5.53 | -26.1% to -22.3% | -24.4% |
| NBA, top10 | 1483 | 11.9% | 0.116 | 0.032 | -2.7% | -0.24 / -0.22 | -7.7% to +2.3% | -3.2% |
| NBA, top20 | 2939 | 11.4% | 0.110 | 0.027 | -1.8% | -0.20 / -0.19 | -4.4% to +1.0% | -2.1% |
| NFL, top10 | 628 | 5.7% | 0.097 | 0.017 | -44.4% | -3.28 / -4.23 | -49.1% to -38.6% | -45.9% |
| NFL, top20 | 1240 | 6.2% | 0.088 | 0.018 | -33.5% | -2.55 / -3.01 | -42.1% to -29.1% | -34.3% |
| NHL, top10 | 282 | 9.2% | 0.127 | 0.024 | -31.1% | -2.55 / -2.55 | -37.6% to -28.3% | -33.5% |
| NHL, top20 | 540 | 8.5% | 0.113 | 0.024 | -28.8% | -2.96 / -3.43 | -33.7% to -27.0% | -30.3% |
| NCAAF, top10 | 1095 | 14.5% | 0.232 | 0.139 | -40.5% | -7.37 / -9.70 | -43.1% to -38.2% | -40.8% |
| NCAAF, top20 | 2171 | 13.9% | 0.211 | 0.120 | -37.5% | -8.78 / -10.01 | -38.5% to -34.3% | -37.7% |
| NCAAB, top10 | 1836 | 10.2% | 0.151 | 0.076 | -35.8% | -6.53 / -6.96 | -38.1% to -34.1% | -36.1% |
| NCAAB, top20 | 3659 | 8.7% | 0.127 | 0.058 | -34.8% | -7.72 / -7.02 | -37.6% to -33.5% | -35.0% |
| NCAAF Total, top10 | 654 | 15.6% | 0.263 | 0.172 | -43.4% | -7.04 / -10.26 | -45.4% to -40.8% | -43.9% |
| NCAAF Total, top20 | 1134 | 15.6% | 0.241 | 0.151 | -38.3% | -7.27 / -8.26 | -40.2% to -35.5% | -38.6% |
| NBA Spread, top10 | 645 | 12.1% | 0.082 | 0.021 | +38.0% | 1.36 / 1.36 | +23.2% to +44.4% | +36.4% |
| NBA Spread, top20 | 1181 | 11.7% | 0.085 | 0.021 | +29.3% | 1.30 / 1.37 | +18.9% to +35.4% | +28.4% |
| NBA PTS, top10 | 170 | 10.0% | 0.150 | 0.046 | -36.7% | -2.62 / -3.63 | -41.0% to -31.4% | -40.3% |
| NBA PTS, top20 | 338 | 11.5% | 0.133 | 0.034 | -17.6% | -1.47 / -2.13 | -22.4% to -12.6% | -19.6% |
| ALL non-shadow, top10, fade YES | 816 | 13.0% | 0.204 | 0.117 | -39.2% | -5.52 / -7.16 | -41.9% to -36.1% | -39.7% |
| ALL non-shadow, top10, fade NO | 2672 | 10.9% | 0.133 | 0.046 | -22.7% | -3.65 / -3.42 | -25.5% to -20.5% | -22.9% |
| ALL non-shadow, top10, direct only | 1765 | 11.4% | 0.117 | 0.031 | -7.6% | -0.80 / -0.74 | -11.6% to -3.4% | -8.0% |
| ALL non-shadow, top10, tight spread <=0.02 | 2223 | 10.2% | 0.107 | 0.014 | -10.3% | -1.29 / -1.40 | -12.9% to -8.1% | -10.7% |
| ALL non-shadow, top10, opposite ask <=0.10 | 1243 | 7.0% | 0.069 | 0.019 | -5.2% | -0.34 / -0.36 | -12.6% to -2.9% | -6.3% |
| ALL non-shadow, top20, fade YES | 1522 | 13.1% | 0.173 | 0.088 | -27.6% | -4.07 / -4.84 | -29.8% to -25.2% | -28.0% |
| ALL non-shadow, top20, fade NO | 5368 | 10.4% | 0.128 | 0.045 | -23.1% | -4.66 / -4.26 | -25.6% to -20.9% | -23.2% |
| ALL non-shadow, top20, direct only | 3479 | 11.0% | 0.110 | 0.027 | -6.1% | -0.79 / -0.81 | -8.2% to -4.1% | -6.3% |
| ALL non-shadow, top20, tight spread <=0.02 | 4447 | 10.3% | 0.104 | 0.014 | -7.1% | -1.12 / -1.26 | -9.1% to -5.6% | -7.3% |
| ALL non-shadow, top20, opposite ask <=0.10 | 2714 | 6.4% | 0.067 | 0.019 | -9.4% | -0.89 / -0.93 | -13.7% to -7.2% | -9.9% |

## Track 3 — Cross-game 3-leg paper rule

One ticket per date, distinct games and players, excluding NCAAB, with posted multiplier >= 1.10. The selector starts with the highest asks and replaces later legs only when needed to reach 1.10×. Results average 200 deterministic tie-break draws. All variants cover the same 53 out-of-sample dates. RFQ ratios include fees and use only earlier actual fills.

| Variant | Dates | Hit | Median posted × | RFQ ROI | Date 95% CI | t game / date | Cross-game 0.983 | Posted | Tie-draw 5–95% | Excl. top date |
|---|---|---|---|---|---|---|---|---|---|---|
| a_unfiltered | 53 | 84.5% | 1.109 | -9.4% | -14.8% to -4.9% | -3.69 / -3.65 | -7.8% | -6.2% | -17.1% to -2.9% | -9.8% |
| b_afl7_filtered | 53 | 84.3% | 1.109 | -9.6% | -14.9% to -5.1% | -3.81 / -3.78 | -8.0% | -6.4% | -17.1% to -2.9% | -10.0% |
| c_filtered_plus_veto | 53 | 85.5% | 1.109 | -8.3% | -13.5% to -4.2% | -3.49 / -3.45 | -6.7% | -5.1% | -17.0% to -0.9% | -8.8% |
| c_unfiltered_plus_veto | 53 | 86.0% | 1.109 | -7.8% | -12.8% to -3.8% | -3.35 / -3.32 | -6.1% | -4.5% | -15.3% to -0.9% | -8.2% |
| b_filtered_no_099 | 53 | 84.6% | 1.108 | -9.4% | -14.6% to -5.4% | -4.07 / -4.04 | -7.8% | -6.2% | -19.0% to -2.7% | -9.9% |
| c_filtered_plus_quintile_veto | 53 | 86.1% | 1.109 | -7.6% | -12.8% to -3.5% | -3.17 / -3.14 | -6.0% | -4.3% | -15.1% to -0.8% | -8.1% |

- b_afl7_filtered minus a_unfiltered: -0.19 pp ROI; date-clustered t = -0.43.
- c_filtered_plus_veto minus b_afl7_filtered: +1.27 pp ROI; date-clustered t = 1.36.
- c_filtered_plus_veto minus a_unfiltered: +1.08 pp ROI; date-clustered t = 1.16.

## Track 4 — Watchlists

### NHL Spread

| Slice | Legs | Games | Hit | Mean ask | Net ROI | t game / date | LODO ROI |
|---|---|---|---|---|---|---|---|
| full | 257 | 220 | 91.4% | 0.884 | +2.7% | 1.29 / 1.25 | +2.2% to +3.7% |
| forward | 187 | 164 | 90.4% | 0.880 | +1.8% | 0.70 / 0.65 | +1.0% to +3.2% |
| side=yes | 0 | — | — | — | — | — | — |
| side=no | 257 | 220 | 91.4% | 0.884 | +2.7% | 1.29 / 1.25 | +2.2% to +3.7% |
| forward|side=no | 187 | 164 | 90.4% | 0.880 | +1.8% | 0.70 / 0.65 | +1.0% to +3.2% |
| ask=0.85-0.90 | 180 | 180 | 91.7% | 0.867 | +4.7% | 2.01 / 1.99 | +4.2% to +6.2% |
| ask=0.85-0.90|side=no | 180 | 180 | 91.7% | 0.867 | +4.7% | 2.01 / 1.99 | +4.2% to +6.2% |
| ask=0.90-0.95 | 67 | 66 | 92.5% | 0.917 | +0.3% | 0.10 / 0.10 | -0.2% to +1.9% |
| ask=0.90-0.95|side=no | 67 | 66 | 92.5% | 0.917 | +0.3% | 0.10 / 0.10 | -0.2% to +1.9% |
| ask=0.95+ | 10 | 10 | 80.0% | 0.955 | -16.5% | -1.18 / -1.18 | -18.9% to -7.1% |
| ask=0.95+|side=no | 10 | 10 | 80.0% | 0.955 | -16.5% | -1.18 / -1.18 | -18.9% to -7.1% |
| first half | 113 | 96 | 90.3% | 0.886 | +1.0% | 0.30 / 0.31 | +0.2% to +3.3% |
| second half | 144 | 124 | 92.4% | 0.881 | +3.9% | 1.58 / 1.39 | +3.1% to +5.7% |
| spread<=0.01 | 221 | 196 | 91.4% | 0.881 | +2.9% | 1.29 / 1.30 | +2.5% to +4.1% |
| spread 0.01-0.02 | 29 | 27 | 93.1% | 0.900 | +2.7% | 0.52 / 0.51 | +1.4% to +6.3% |
| spread 0.02-0.05 | 2 | 2 | 100.0% | 0.875 | +13.3% | — / — | — to — |
| spread>0.05 | 5 | 3 | 80.0% | 0.910 | -12.6% | -0.62 / — | — to — |
| ask_size <= median 9130 | 129 | 110 | 90.7% | 0.894 | +0.7% | 0.22 / 0.22 | +0.0% to +2.3% |
| ask_size > median 9130 | 128 | 123 | 92.2% | 0.873 | +4.7% | 1.74 / 1.50 | +4.0% to +7.1% |
| source=nightly_game_lines | 257 | 220 | 91.4% | 0.884 | +2.7% | 1.29 / 1.25 | +2.2% to +3.7% |
| fade opposite | 257 | 220 | 8.6% | 0.132 | -38.9% | -2.99 / -2.87 | -45.4% to -35.9% |

Liquidity: spread available for 257/257; mean 0.0158, median 0.0100, 90th percentile 0.0200. Ask size available for 257 (median 9130.0); volume available for 0 (median —).

### NFL Passing

| Slice | Legs | Games | Hit | Mean ask | Net ROI | t game / date | LODO ROI |
|---|---|---|---|---|---|---|---|
| full | 476 | 68 | 92.0% | 0.913 | +0.2% | 0.09 / 0.08 | -0.6% to +1.5% |
| forward | 333 | 47 | 93.4% | 0.912 | +1.8% | 0.90 / 0.82 | +0.8% to +3.1% |
| side=yes | 112 | 63 | 93.8% | 0.881 | +5.5% | 1.92 / 1.84 | +4.6% to +7.2% |
| forward|side=yes | 79 | 44 | 96.2% | 0.882 | +8.2% | 3.38 / 2.68 | +7.3% to +11.0% |
| side=no | 364 | 68 | 91.5% | 0.923 | -1.4% | -0.62 / -0.67 | -2.1% to -0.0% |
| forward|side=no | 254 | 47 | 92.5% | 0.922 | -0.1% | -0.06 / -0.06 | -1.0% to +0.9% |
| ask=0.85-0.90 | 179 | 66 | 89.4% | 0.871 | +1.7% | 0.71 / 0.64 | +0.6% to +3.3% |
| ask=0.85-0.90|side=yes | 85 | 55 | 94.1% | 0.872 | +7.0% | 2.05 / 2.00 | +6.1% to +9.3% |
| ask=0.85-0.90|side=no | 94 | 63 | 85.1% | 0.870 | -3.0% | -0.76 / -0.95 | -4.3% to -2.0% |
| ask=0.90-0.95 | 158 | 68 | 91.8% | 0.919 | -0.7% | -0.28 / -0.23 | -1.4% to +1.6% |
| ask=0.90-0.95|side=yes | 27 | 24 | 92.6% | 0.911 | +1.0% | 0.18 / 0.13 | -0.4% to +9.1% |
| ask=0.90-0.95|side=no | 131 | 68 | 91.6% | 0.920 | -1.0% | -0.39 / -0.40 | -1.7% to +0.2% |
| ask=0.95+ | 139 | 65 | 95.7% | 0.962 | -0.8% | -0.38 / -0.35 | -1.2% to +1.2% |
| ask=0.95+|side=no | 139 | 65 | 95.7% | 0.962 | -0.8% | -0.38 / -0.35 | -1.2% to +1.2% |
| first half | 247 | 35 | 93.1% | 0.913 | +1.4% | 0.54 / 0.41 | -0.0% to +4.5% |
| second half | 229 | 33 | 90.8% | 0.913 | -1.1% | -0.42 / -0.46 | -2.1% to +0.4% |
| spread<=0.01 | 340 | 68 | 90.6% | 0.906 | -0.6% | -0.30 / -0.26 | -1.4% to +0.8% |
| spread 0.01-0.02 | 103 | 49 | 96.1% | 0.925 | +3.4% | 1.31 / 1.25 | +2.8% to +5.6% |
| spread 0.02-0.05 | 33 | 23 | 93.9% | 0.952 | -1.7% | -0.26 / -0.32 | -4.4% to +4.2% |
| source=nfl_pregame_candles | 476 | 68 | 92.0% | 0.913 | +0.2% | 0.09 / 0.08 | -0.6% to +1.5% |
| fade opposite | 476 | 68 | 8.0% | 0.101 | -25.2% | -1.61 / -1.44 | -37.2% to -18.7% |

Liquidity: spread available for 476/476; mean 0.0137, median 0.0100, 90th percentile 0.0200. Ask size available for 0 (median —); volume available for 0 (median —).

### NBA 3PM

| Slice | Legs | Games | Hit | Mean ask | Net ROI | t game / date | LODO ROI |
|---|---|---|---|---|---|---|---|
| full | 1821 | 109 | 91.0% | 0.908 | -0.4% | -0.44 / -0.38 | -0.9% to +0.1% |
| forward | 1821 | 109 | 91.0% | 0.908 | -0.4% | -0.44 / -0.38 | -0.9% to +0.1% |
| side=yes | 410 | 109 | 90.7% | 0.892 | +0.9% | 0.53 / 0.64 | +0.2% to +2.0% |
| forward|side=yes | 410 | 109 | 90.7% | 0.892 | +0.9% | 0.53 / 0.64 | +0.2% to +2.0% |
| side=no | 1411 | 109 | 91.1% | 0.913 | -0.7% | -0.81 / -0.74 | -1.1% to -0.1% |
| forward|side=no | 1411 | 109 | 91.1% | 0.913 | -0.7% | -0.81 / -0.74 | -1.1% to -0.1% |
| ask=0.85-0.90 | 731 | 109 | 88.6% | 0.871 | +0.9% | 0.64 / 0.66 | +0.1% to +1.7% |
| ask=0.85-0.90|side=yes | 217 | 102 | 90.3% | 0.870 | +2.8% | 1.15 / 1.69 | +2.0% to +3.9% |
| ask=0.85-0.90|side=no | 514 | 109 | 87.9% | 0.871 | +0.0% | 0.02 / 0.02 | -0.7% to +1.1% |
| ask=0.90-0.95 | 759 | 109 | 92.1% | 0.919 | -0.3% | -0.28 / -0.19 | -0.9% to +1.0% |
| ask=0.90-0.95|side=yes | 184 | 93 | 92.4% | 0.915 | +0.4% | 0.17 / 0.14 | -0.7% to +3.0% |
| ask=0.90-0.95|side=no | 575 | 109 | 92.0% | 0.920 | -0.6% | -0.45 / -0.33 | -1.2% to +0.6% |
| ask=0.95+ | 331 | 103 | 94.0% | 0.965 | -2.8% | -1.90 / -2.38 | -3.4% to -2.1% |
| ask=0.95+|side=yes | 9 | 6 | 66.7% | 0.959 | -30.7% | -1.90 / -1.74 | -40.7% to -12.7% |
| ask=0.95+|side=no | 322 | 102 | 94.7% | 0.965 | -2.1% | -1.61 / -2.25 | -2.6% to -1.6% |
| first half | 601 | 34 | 91.2% | 0.908 | -0.2% | -0.11 / -0.08 | -1.9% to +0.9% |
| second half | 1220 | 75 | 91.0% | 0.908 | -0.4% | -0.46 / -0.42 | -0.9% to +0.3% |
| spread<=0.01 | 938 | 109 | 90.5% | 0.903 | -0.5% | -0.40 / -0.35 | -1.1% to +0.2% |
| spread 0.01-0.02 | 564 | 107 | 92.7% | 0.909 | +1.4% | 1.08 / 1.49 | +1.0% to +2.0% |
| spread 0.02-0.05 | 276 | 81 | 89.9% | 0.917 | -2.6% | -1.45 / -1.24 | -3.2% to -0.6% |
| spread>0.05 | 43 | 24 | 88.4% | 0.936 | -6.0% | -0.80 / -0.80 | -7.8% to +1.3% |
| ask_size <= median 51 | 206 | 93 | 89.3% | 0.886 | +0.1% | 0.02 / 0.03 | -1.0% to +1.1% |
| ask_size > median 51 | 204 | 97 | 92.2% | 0.899 | +1.8% | 0.81 / 0.78 | +1.1% to +3.7% |
| volume <= median 11.24 | 911 | 108 | 92.0% | 0.913 | +0.2% | 0.16 / 0.14 | -0.3% to +0.9% |
| volume > median 11.24 | 910 | 109 | 90.1% | 0.903 | -0.9% | -0.75 / -0.89 | -1.4% to -0.3% |
| open_interest <= median 11 | 913 | 108 | 92.0% | 0.913 | +0.2% | 0.17 / 0.15 | -0.3% to +0.9% |
| open_interest > median 11 | 908 | 109 | 90.1% | 0.903 | -0.9% | -0.75 / -0.90 | -1.4% to -0.4% |
| source=quote_time_log | 1821 | 109 | 91.0% | 0.908 | -0.4% | -0.44 / -0.38 | -0.9% to +0.1% |
| fade opposite | 1821 | 109 | 9.0% | 0.114 | -25.7% | -4.14 / -3.65 | -29.5% to -22.0% |

Liquidity: spread available for 1821/1821; mean 0.0216, median 0.0100, 90th percentile 0.0300. Ask size available for 410 (median 51.0); volume available for 1821 (median 11.2).

## Multiple testing and promotion

All 1233 tests are in multiple_testing_ledger.csv and multiple_testing_ledger.jsonl. BH and Bonferroni corrections cover the full AFL-9 ledger. A cumulative Bonferroni column also accounts for 7910 available tests from earlier batches.

Positive forward non-shadow strategy tests before applying the remaining requirements: 70. Promoted: 0.

| Track | Hypothesis | N | Net ROI | t game / date | BH q | Bonferroni |
|---|---|---|---|---|---|---|
| T4 | NFL Passing|forward|side=yes | 79 | +8.2% | 3.38 / 2.68 | 0.0393 | 1.0000 |
| T2 | NBA Spread|model top10|mixed|opposite ask <=0.10 | 472 | +59.0% | 1.63 / 1.67 | 0.2033 | 1.0000 |
| T2 | NBA Spread|model top10|fade NO | 642 | +39.2% | 1.39 / 1.38 | 0.3057 | 1.0000 |
| T2 | NBA Spread|model top10|mixed|direct only | 645 | +38.0% | 1.36 / 1.36 | 0.3136 | 1.0000 |
| T2 | NBA Spread|model top10|mixed | 645 | +38.0% | 1.36 / 1.36 | 0.3136 | 1.0000 |
| T2 | NBA Spread|model top20|fade NO | 1176 | +30.2% | 1.33 / 1.40 | 0.3144 | 1.0000 |
| T2 | NBA Spread|model top20|mixed|direct only | 1181 | +29.3% | 1.30 / 1.37 | 0.3309 | 1.0000 |
| T2 | NBA Spread|model top20|mixed | 1181 | +29.3% | 1.30 / 1.37 | 0.3309 | 1.0000 |
| T2 | NBA Spread|model top20|mixed|opposite ask <=0.10 | 817 | +37.3% | 1.30 / 1.29 | 0.3470 | 1.0000 |
| T2 | NBA Spread|model top10|mixed|tight spread <=0.02 | 448 | +35.8% | 1.21 / 1.21 | 0.3831 | 1.0000 |

All dates through December 26 were examined in earlier research, so these internal forward splits are not an untouched holdout.

## Recommendation for AFL-10

For AFL-10, freeze a small paper-only watchlist: NHL spreads at 0.85–0.90 (NO), NFL passing YES, and model-targeted fades of NBA spreads, restricted to liquid quotes with bid-ask spread <= 0.02. Use the raw Kalshi price as the baseline and test a strongly market-anchored residual model, excluding wide-spread contracts before ranking. Collect timestamped injury, lineup, and both-side quote data for future paper evaluation. Keep December 27 onward and the final holdout untouched.

AFL-10 was not launched.
