# FBQ-962: Hidden luck versus opportunity quality: rebound chances, assisted scoring and NHL shot attempts behind recent production

**Verdict: NO EDGE** | Confidence: moderate that no executable OOS edge exists in the tested NBA/NHL rotation; MLB arm is INCONCLUSIVE (no real-vig MLB prop prices, 2-day PBP only); several cell samples are small.

## Strongest counterargument first
- The market already sees the box score, recent minutes, shot volume and role news; finishing-luck residuals computed from public last-10-game box scores are likely already priced into consensus closes and Kalshi asks. After taker fees (`ceil(0.07*p*(1-p)*100)/100` per contract) and spread (<=0.05 filter), any residual edge must survive multiplicity across 73 tested cells. F3 Dec-2026 quote gaps also leave few test ET dates per sport, so a small effect could be missed; we report wide clustered CIs rather than claiming a null effect is proven.

## What was tested
- **Hypothesis:** recent production above opportunity quality (finishing/conversion luck) regresses relative to market; persistent opportunity changes (minutes, shot attempts, rebound chance channel, power-play role) should be separated from luck using empirical-Bayes shrinkage. Both directions are allowed: fitted coefficient sign is learned inside each training fold; the preregistered primary directional prior is fade (negative coefficient on conversion excess).
- **Primary test (preregistered):** NBA historical expanding WF (F1 train 2023-24 -> test 2024-25; F2 train 2023-24+2024-25 -> test 2025-26), EB-shrunk last-10 conversion residual vs prior baseline; opportunities: pts=(fga+0.44*fta), reb=(own+opp missed shots)*min/48, ast=team_fgm*min/48, tpm=tpa; logistic offset model on real-vig `nv_over`; Brier/log-loss with game- and ET-date-clustered bootstrap CIs.
- **Historical pricing:** NBA `fs_nba_base.parquet` real-vig consensus main (`nbooks_all>=2`, vig>0, DNP excluded min>=1); NHL `fs_nhl_contracts_features.parquet` real-vig consensus main (`books>=2`, panel appearance `cur_toi>0`, DNP excluded). No synthetic translated_main_fair rows used. Nov 28-29, 2026 excluded from fitting; dates after Dec 26 holdout not scored.
- **F3 Dec-2026 execution check:** full `quote_time_log` scan (5-240 min to tip, closest to 30, both sides, `ask_valid`, spread<=0.05, settled tickers via `results.jsonl`); ET slate dates from `game_start_utc` converted to America/New_York; DNP excluded; canonical FBQ-911 Design B rolling-origin folds fit only on earlier dates; real Kalshi asks with exact taker fee; price-matched placebo.
- **MLB:** `data/odds_hist.db` has 0 MLB prop markets and `feature_mart/pbp/mlb_batter_game.parquet` covers only 2026-06-01..02 (rows=484, games=24); hard-hit vs BABIP luck computed descriptively only (mean hard_hit_pct=0.379, mean BABIP proxy=0.265); no prices, no ROI claim.

## Data census and coverage
- NBA historical frame: 65679 rows, 1262 games, 466 ET dates; by season: {"2023-24": 21153, "2024-25": 23019, "2025-26": 21507}
- NHL historical frame: 12910 rows, 385 games, 301 ET dates; by season: {"2023-24": 3732, "2024-25": 2768, "2025-26": 2898, "2026-27": 3512}
- F3 quote coverage audit (all sports, full quote_time_log + results): 21 settled ET dates (2026-12-03..2026-12-28), 33338 settled tickers / 66676 ticker-side legs; 15+ dates & 23k+ legs gate = True (files=614, rows_scanned=3581780)
- F3 NBA rows: 14294 (OOS model rows 12457, 18 ET dates); F3 NHL rows: 2346 (OOS model rows 1644, 15 ET dates)
- ET conversion: all UTC timestamps converted to America/New_York before joins; box `slate_date_et` used directly; no UTC date-string slicing.

## Historical walk-forward calibration (model vs market close, negative delta = model better)
| Cell | n | Dates | Base loss | Model loss | Delta | 95% CI game | 95% CI date | p_used | q_BH | Holm |
|---|---:|---:|---:|---:|---:|---|---|---:|---:|---:|
| Hist WF NBA luck_conv primary vs nv_over (F1+F2 pooled) [brier] | 44526 | 320 | 0.24540 | 0.24515 | -0.00025 | [-0.00044, -0.00007] | [-0.00043, -0.00005] | 0.0130 | 0.0678 | 0.7930 |
| Hist WF NBA luck_conv primary vs nv_over (F1+F2 pooled) [logloss] | 44526 | 320 | 0.68382 | 0.68330 | -0.00052 | [-0.00092, -0.00012] | [-0.00089, -0.00011] | 0.0130 | 0.0678 | 0.7930 |
| Hist WF NBA full (luck+opp) vs nv_over (F1+F2 pooled) [brier] | 44526 | 320 | 0.24540 | 0.24519 | -0.00021 | [-0.00041, -0.00001] | [-0.00042, -0.00002] | 0.0440 | 0.1190 | 1.0000 |
| Hist WF NBA full (luck+opp) vs nv_over (F1+F2 pooled) [logloss] | 44526 | 320 | 0.68382 | 0.68339 | -0.00043 | [-0.00085, -0.00002] | [-0.00084, +0.00001] | 0.0540 | 0.1338 | 1.0000 |
| Hist WF NBA luck_conv primary vs nv_over (F1) [brier] | 23019 | 161 | 0.24506 | 0.24478 | -0.00028 | [-0.00054, -0.00002] | [-0.00052, -0.00003] | 0.0360 | 0.1110 | 1.0000 |
| Hist WF NBA luck_conv primary vs nv_over (F1) [logloss] | 23019 | 161 | 0.68310 | 0.68253 | -0.00057 | [-0.00109, -0.00003] | [-0.00106, -0.00006] | 0.0310 | 0.1078 | 1.0000 |
| Hist WF NBA luck_conv primary vs nv_over (F2) [brier] | 21507 | 159 | 0.24576 | 0.24554 | -0.00022 | [-0.00051, +0.00007] | [-0.00050, +0.00008] | 0.1560 | 0.3163 | 1.0000 |
| Hist WF NBA luck_conv primary vs nv_over (F2) [logloss] | 21507 | 159 | 0.68458 | 0.68412 | -0.00046 | [-0.00106, +0.00011] | [-0.00105, +0.00013] | 0.1180 | 0.2461 | 1.0000 |
| Hist WF NHL luck_conv primary vs consensus_main (F1+F2+F3 pooled) [brier] | 9178 | 202 | 0.24191 | 0.24167 | -0.00024 | [-0.00089, +0.00039] | [-0.00087, +0.00035] | 0.4700 | 0.7002 | 1.0000 |
| Hist WF NHL luck_conv primary vs consensus_main (F1+F2+F3 pooled) [logloss] | 9178 | 202 | 0.67665 | 0.67613 | -0.00052 | [-0.00191, +0.00078] | [-0.00186, +0.00070] | 0.4420 | 0.6722 | 1.0000 |
| Hist WF NHL full (luck+opp) vs consensus_main (pooled) [brier] | 9178 | 202 | 0.24191 | 0.24194 | +0.00003 | [-0.00076, +0.00087] | [-0.00069, +0.00079] | 0.9640 | 1.0000 | 1.0000 |
| Hist WF NHL full (luck+opp) vs consensus_main (pooled) [logloss] | 9178 | 202 | 0.67665 | 0.67670 | +0.00005 | [-0.00158, +0.00165] | [-0.00141, +0.00155] | 0.9780 | 1.0000 | 1.0000 |
| Hist WF NHL luck_conv primary vs consensus_main (F1) [brier] | 2768 | 96 | 0.24450 | 0.24466 | +0.00015 | [-0.00133, +0.00165] | [-0.00124, +0.00162] | 0.8180 | 1.0000 | 1.0000 |
| Hist WF NHL luck_conv primary vs consensus_main (F1) [logloss] | 2768 | 96 | 0.68200 | 0.68235 | +0.00035 | [-0.00282, +0.00318] | [-0.00277, +0.00331] | 0.8280 | 1.0000 | 1.0000 |
| Hist WF NHL luck_conv primary vs consensus_main (F2) [brier] | 2898 | 92 | 0.24325 | 0.24235 | -0.00090 | [-0.00187, +0.00013] | [-0.00190, +0.00004] | 0.0890 | 0.2030 | 1.0000 |
| Hist WF NHL luck_conv primary vs consensus_main (F2) [logloss] | 2898 | 92 | 0.67949 | 0.67760 | -0.00190 | [-0.00381, +0.00011] | [-0.00398, +0.00008] | 0.0660 | 0.1554 | 1.0000 |
| Hist WF NHL luck_conv primary vs consensus_main (F3) [brier] | 3512 | 14 | 0.23876 | 0.23874 | -0.00001 | [-0.00093, +0.00095] | [-0.00075, +0.00065] | 0.9770 | 1.0000 | 1.0000 |
| Hist WF NHL luck_conv primary vs consensus_main (F3) [logloss] | 3512 | 14 | 0.67008 | 0.67001 | -0.00007 | [-0.00197, +0.00187] | [-0.00171, +0.00126] | 0.9700 | 1.0000 | 1.0000 |

## Mandatory autonomous feature discovery (all included in BH/Holm)
| Candidate | Sport | Test cell | n | Delta loss (model - market) | 95% CI game | 95% CI date | p_used | q_BH | Holm |
|---|---|---|---:|---:|---|---|---:|---:|---:|
| cand_C1_luck_conv_shrunk | NBA | Cand NBA C1_luck_conv_shrunk vs nv_over (F1+F2) [brier] | 44526 | -0.00025 | [-0.00044, -0.00006] | [-0.00044, -0.00007] | 0.0080 | 0.0678 | 0.5520 |
| cand_C1_luck_conv_shrunk | NBA | Cand NBA C1_luck_conv_shrunk vs nv_over (F1+F2) [logloss] | 44526 | -0.00052 | [-0.00091, -0.00014] | [-0.00091, -0.00014] | 0.0120 | 0.0678 | 0.7680 |
| cand_C2_opp_dev_shrunk | NBA | Cand NBA C2_opp_dev_shrunk vs nv_over (F1+F2) [brier] | 44526 | -0.00020 | [-0.00039, -0.00002] | [-0.00039, -0.00001] | 0.0380 | 0.1110 | 1.0000 |
| cand_C2_opp_dev_shrunk | NBA | Cand NBA C2_opp_dev_shrunk vs nv_over (F1+F2) [logloss] | 44526 | -0.00042 | [-0.00080, -0.00003] | [-0.00080, -0.00004] | 0.0370 | 0.1110 | 1.0000 |
| cand_C3_shot_luck_3p | NBA | Cand NBA C3_shot_luck_3p vs nv_over (F1+F2) [brier] | 44526 | -0.00026 | [-0.00043, -0.00007] | [-0.00044, -0.00007] | 0.0080 | 0.0678 | 0.5520 |
| cand_C3_shot_luck_3p | NBA | Cand NBA C3_shot_luck_3p vs nv_over (F1+F2) [logloss] | 44526 | -0.00053 | [-0.00090, -0.00015] | [-0.00090, -0.00015] | 0.0070 | 0.0678 | 0.5040 |
| cand_C4_team_ast_share_dev | NBA | Cand NBA C4_team_ast_share_dev vs nv_over (F1+F2) [brier] | 44526 | -0.00025 | [-0.00043, -0.00007] | [-0.00044, -0.00007] | 0.0070 | 0.0678 | 0.5040 |
| cand_C4_team_ast_share_dev | NBA | Cand NBA C4_team_ast_share_dev vs nv_over (F1+F2) [logloss] | 44526 | -0.00051 | [-0.00087, -0.00015] | [-0.00088, -0.00015] | 0.0070 | 0.0678 | 0.5040 |
| cand_C5_reb_channel_dev | NBA | Cand NBA C5_reb_channel_dev vs nv_over (F1+F2) [brier] | 44526 | -0.00023 | [-0.00040, -0.00005] | [-0.00039, -0.00005] | 0.0140 | 0.0681 | 0.8260 |
| cand_C5_reb_channel_dev | NBA | Cand NBA C5_reb_channel_dev vs nv_over (F1+F2) [logloss] | 44526 | -0.00047 | [-0.00080, -0.00010] | [-0.00082, -0.00010] | 0.0120 | 0.0678 | 0.7680 |
| cand_C6_min_trend | NBA | Cand NBA C6_min_trend vs nv_over (F1+F2) [brier] | 44526 | -0.00015 | [-0.00035, +0.00003] | [-0.00034, +0.00003] | 0.1060 | 0.2345 | 1.0000 |
| cand_C6_min_trend | NBA | Cand NBA C6_min_trend vs nv_over (F1+F2) [logloss] | 44526 | -0.00032 | [-0.00069, +0.00005] | [-0.00071, +0.00008] | 0.1100 | 0.2362 | 1.0000 |
| cand_C7_fatigue_b2b_travel | NBA | Cand NBA C7_fatigue_b2b_travel vs nv_over (F1+F2) [brier] | 44526 | -0.00023 | [-0.00041, -0.00004] | [-0.00043, -0.00004] | 0.0230 | 0.0884 | 1.0000 |
| cand_C7_fatigue_b2b_travel | NBA | Cand NBA C7_fatigue_b2b_travel vs nv_over (F1+F2) [logloss] | 44526 | -0.00048 | [-0.00085, -0.00008] | [-0.00086, -0.00009] | 0.0190 | 0.0771 | 1.0000 |
| cand_C8_line_move_steam | NBA | Cand NBA C8_line_move_steam vs nv_over (F1+F2) [brier] | 44526 | -0.00024 | [-0.00042, -0.00007] | [-0.00042, -0.00008] | 0.0090 | 0.0678 | 0.5940 |
| cand_C8_line_move_steam | NBA | Cand NBA C8_line_move_steam vs nv_over (F1+F2) [logloss] | 44526 | -0.00050 | [-0.00088, -0.00015] | [-0.00085, -0.00014] | 0.0080 | 0.0678 | 0.5520 |
| cand_C13_three_luck_player | NBA | Cand NBA C13_three_luck_player vs nv_over (F1+F2) [brier] | 44526 | -0.00025 | [-0.00043, -0.00007] | [-0.00044, -0.00007] | 0.0110 | 0.0678 | 0.7150 |
| cand_C13_three_luck_player | NBA | Cand NBA C13_three_luck_player vs nv_over (F1+F2) [logloss] | 44526 | -0.00051 | [-0.00088, -0.00016] | [-0.00088, -0.00014] | 0.0050 | 0.0678 | 0.3650 |
| cand_C1_luck_conv_shrunk | NHL | Cand NHL C1_luck_conv_shrunk vs consensus_main (pooled) [brier] | 9178 | -0.00024 | [-0.00089, +0.00042] | [-0.00086, +0.00035] | 0.4820 | 0.7037 | 1.0000 |
| cand_C1_luck_conv_shrunk | NHL | Cand NHL C1_luck_conv_shrunk vs consensus_main (pooled) [logloss] | 9178 | -0.00052 | [-0.00181, +0.00081] | [-0.00189, +0.00066] | 0.4180 | 0.6633 | 1.0000 |
| cand_C2_opp_dev_shrunk | NHL | Cand NHL C2_opp_dev_shrunk vs consensus_main (pooled) [brier] | 9178 | +0.00002 | [-0.00073, +0.00078] | [-0.00073, +0.00077] | 0.9390 | 1.0000 | 1.0000 |
| cand_C2_opp_dev_shrunk | NHL | Cand NHL C2_opp_dev_shrunk vs consensus_main (pooled) [logloss] | 9178 | +0.00003 | [-0.00161, +0.00162] | [-0.00151, +0.00160] | 1.0000 | 1.0000 | 1.0000 |
| cand_C9_nhl_shooting_luck | NHL | Cand NHL C9_nhl_shooting_luck vs consensus_main (pooled) [brier] | 9178 | -0.00027 | [-0.00094, +0.00041] | [-0.00089, +0.00031] | 0.4040 | 0.6633 | 1.0000 |
| cand_C9_nhl_shooting_luck | NHL | Cand NHL C9_nhl_shooting_luck vs consensus_main (pooled) [logloss] | 9178 | -0.00057 | [-0.00192, +0.00080] | [-0.00179, +0.00062] | 0.4080 | 0.6633 | 1.0000 |
| cand_C10_nhl_sog_rate_dev | NHL | Cand NHL C10_nhl_sog_rate_dev vs consensus_main (pooled) [brier] | 9178 | -0.00025 | [-0.00090, +0.00036] | [-0.00087, +0.00034] | 0.4370 | 0.6722 | 1.0000 |
| cand_C10_nhl_sog_rate_dev | NHL | Cand NHL C10_nhl_sog_rate_dev vs consensus_main (pooled) [logloss] | 9178 | -0.00055 | [-0.00192, +0.00075] | [-0.00182, +0.00059] | 0.4180 | 0.6633 | 1.0000 |
| cand_C11_nhl_pp_share_trend | NHL | Cand NHL C11_nhl_pp_share_trend vs consensus_main (pooled) [brier] | 9178 | -0.00008 | [-0.00078, +0.00060] | [-0.00074, +0.00053] | 0.8010 | 1.0000 | 1.0000 |
| cand_C11_nhl_pp_share_trend | NHL | Cand NHL C11_nhl_pp_share_trend vs consensus_main (pooled) [logloss] | 9178 | -0.00019 | [-0.00164, +0.00124] | [-0.00154, +0.00109] | 0.7860 | 1.0000 | 1.0000 |
| cand_C7_nhl_b2b | NHL | Cand NHL C7_nhl_b2b vs consensus_main (pooled) [brier] | 9178 | -0.00032 | [-0.00101, +0.00033] | [-0.00103, +0.00030] | 0.3640 | 0.6327 | 1.0000 |
| cand_C7_nhl_b2b | NHL | Cand NHL C7_nhl_b2b vs consensus_main (pooled) [logloss] | 9178 | -0.00068 | [-0.00211, +0.00064] | [-0.00214, +0.00061] | 0.3380 | 0.6018 | 1.0000 |
| cand_C14_nhl_pdo10 | NHL | Cand NHL C14_nhl_pdo10 vs consensus_main (pooled) [brier] | 9178 | -0.00019 | [-0.00084, +0.00045] | [-0.00082, +0.00039] | 0.5470 | 0.7735 | 1.0000 |
| cand_C14_nhl_pdo10 | NHL | Cand NHL C14_nhl_pdo10 vs consensus_main (pooled) [logloss] | 9178 | -0.00042 | [-0.00174, +0.00096] | [-0.00171, +0.00081] | 0.5510 | 0.7735 | 1.0000 |
| cand_C15_nhl_shot_minus_goal | NHL | Cand NHL C15_nhl_shot_minus_goal vs consensus_main (pooled) [brier] | 9178 | -0.00013 | [-0.00079, +0.00053] | [-0.00080, +0.00051] | 0.7370 | 0.9956 | 1.0000 |
| cand_C15_nhl_shot_minus_goal | NHL | Cand NHL C15_nhl_shot_minus_goal vs consensus_main (pooled) [logloss] | 9178 | -0.00028 | [-0.00172, +0.00109] | [-0.00168, +0.00095] | 0.6940 | 0.9559 | 1.0000 |

- Verified source columns: see `fbq962_preregistration.json` candidate list (box_et fga/fgm/tpa/tpm/fta/reb/ast/min/team_fgm/team_fga; player_features rest_days/b2b/travel_miles/three_luck; fs_nba_base has_move/move/open_lead; panel y_goals/y_sog/cur_toi/pp_share_trend/pdo10/shot_minus_goal; nhl boxes; mlb_batter_game hard_hits/batted_balls/hits/home_runs).
- Local DuckDB tables: none verified in the project tree; no database was opened for this study; parquet-derived tables were used.

## Historical descriptive cells (price-matched)
| Cell | n | n1 | n0 | Diff | 95% CI game | 95% CI date | p_used | q_BH | Holm |
|---|---:|---:|---:|---:|---|---|---:|---:|---:|
| Hist NBA high-luck vs price-matched controls (over minus nv_over) | 44526 | 22263 | 22263 | -0.01233 | [-0.02249, -0.00271] | [-0.02164, -0.0035] | 0.0120 | 0.0678 | 0.7680 |
| Hist NBA high-luck minus low-luck (over minus nv_over) | 44526 | 22263 | 22263 | -0.01164 | [-0.02188, -0.00232] | [-0.02117, -0.00264] | 0.0170 | 0.0730 | 0.9860 |
| Hist NHL high-luck vs price-matched controls (over minus fair) | 9178 | 4589 | 4589 | -0.01469 | [-0.03532, 0.00707] | [-0.03533, 0.00684] | 0.1740 | 0.3362 | 1.0000 |
| Hist NHL high-luck minus low-luck (over minus fair) | 9178 | 4589 | 4589 | -0.01158 | [-0.03194, 0.01044] | [-0.03163, 0.00989] | 0.3100 | 0.5657 | 1.0000 |

## F3 Dec-2026 calibration vs Kalshi mid
| Cell | n | Dates | Base loss | Model loss | Delta | 95% CI game | 95% CI date | p_used | q_BH | Holm |
|---|---:|---:|---:|---:|---:|---|---|---:|---:|---:|
| F3 Dec-2026 NBA luck_conv model vs Kalshi mid [brier] | 12457 | 14 | 0.13515 | 0.13540 | +0.00024 | [+0.00001, +0.00046] | [+0.00001, +0.00046] | 0.0400 | 0.1123 | 1.0000 |
| F3 Dec-2026 NBA luck_conv model vs Kalshi mid [logloss] | 12457 | 14 | 0.43244 | 0.43322 | +0.00078 | [+0.00010, +0.00141] | [-0.00001, +0.00146] | 0.0550 | 0.1338 | 1.0000 |
| F3 Dec-2026 NBA full model vs Kalshi mid [brier] | 12457 | 14 | 0.13515 | 0.13544 | +0.00028 | [+0.00003, +0.00054] | [+0.00004, +0.00051] | 0.0310 | 0.1078 | 1.0000 |
| F3 Dec-2026 NBA full model vs Kalshi mid [logloss] | 12457 | 14 | 0.43244 | 0.43340 | +0.00096 | [+0.00023, +0.00173] | [+0.00019, +0.00171] | 0.0170 | 0.0730 | 0.9860 |
| F3 Dec-2026 NHL luck_conv model vs Kalshi mid [brier] | 1644 | 11 | 0.12854 | 0.12910 | +0.00056 | [-0.00013, +0.00125] | [-0.00028, +0.00131] | 0.1750 | 0.3362 | 1.0000 |
| F3 Dec-2026 NHL luck_conv model vs Kalshi mid [logloss] | 1644 | 11 | 0.41525 | 0.41683 | +0.00158 | [-0.00059, +0.00362] | [-0.00133, +0.00402] | 0.2770 | 0.5185 | 1.0000 |
| F3 Dec-2026 NHL full model vs Kalshi mid [brier] | 1644 | 11 | 0.12854 | 0.12998 | +0.00144 | [+0.00026, +0.00276] | [+0.00009, +0.00267] | 0.0330 | 0.1095 | 1.0000 |
| F3 Dec-2026 NHL full model vs Kalshi mid [logloss] | 1644 | 11 | 0.41525 | 0.41889 | +0.00364 | [+0.00003, +0.00723] | [+0.00012, +0.00703] | 0.0500 | 0.1304 | 1.0000 |

## F3 Dec-2026 real-ask ROI cells (fee-adjusted dollars, real Kalshi asks only)
| Cell | n bets | Dates | ROI | Hit | Avg ask | CI game | CI date | Placebo ROI | Δ vs placebo | p_used | q_BH | Holm | Folds |
|---|---:|---:|---:|---:|---:|---|---|---:|---:|---:|---:|---:|---|
| F3 NBA model-rule (p-ask>=0.02) band 0.20-0.80 | 329 | 7 | -0.0570 | 0.435 | 0.438 | [-0.2005, +0.1042] | [-0.1559, +0.2077] | -0.0952 | 0.0383 | 0.7741 | 1.0000 | 1.0000 | {"1.0": -0.061134723579011195, "3.0": 0.3968253968253967} |
| F3 NBA model-rule band 0.35-0.65 (sensitivity) | 87 | 7 | -0.1380 | 0.402 | 0.430 | [-0.3752, +0.1028] | [-0.3791, +0.0825] | -0.0697 | -0.0683 | 0.9325 | 1.0000 | 1.0000 | {"1.0": -0.12798751223565075, "3.0": -1.0} |
| F3 NBA high-luck fade NO (median split) | 2351 | 14 | -0.1062 | 0.496 | 0.510 | [-0.1570, -0.0578] | [-0.1426, -0.0648] | -0.0729 | -0.0333 | 1.0000 | 1.0000 | 1.0000 | {"1.0": -0.11602657327485363, "2.0": -0.0469518477601969, "3.0": -0.13381882283342872} |
| F3 NBA low-luck YES (median split) | 2534 | 14 | -0.1103 | 0.417 | 0.440 | [-0.1700, -0.0494] | [-0.1786, -0.0318] | -0.1038 | -0.0066 | 0.9995 | 1.0000 | 1.0000 | {"1.0": -0.03962566532564823, "2.0": -0.0860791561020614, "3.0": -0.18789567032695792} |
| F3 NBA full model (luck+opp) rule band 0.20-0.80 | 567 | 10 | -0.0718 | 0.453 | 0.455 | [-0.1792, +0.0450] | [-0.1583, +0.1448] | -0.095 | 0.0232 | 0.8826 | 1.0000 | 1.0000 | {"1.0": -0.08714546234226067, "2.0": 0.20277071193272378, "3.0": 0.3968253968253967} |
| F3 NHL model-rule (p-ask>=0.02) band 0.20-0.80 | 75 | 6 | -0.2998 | 0.227 | 0.315 | [-0.5337, -0.0733] | [-0.3726, -0.2401] | -0.1197 | -0.1801 | 1.0000 | 1.0000 | 1.0000 | {"1.0": -0.2997857621284534} |
| F3 NHL model-rule band 0.35-0.65 (sensitivity) | 22 | 6 | -0.5424 | 0.182 | 0.393 | [-0.8891, -0.1219] | [-0.8649, -0.0991] | -0.1532 | -0.3892 | 0.9915 | 1.0000 | 1.0000 | {"1.0": -0.5424249082785668} |
| F3 NHL high-luck fade NO (median split) | 289 | 11 | -0.0356 | 0.685 | 0.703 | [-0.1544, +0.0763] | [-0.1574, +0.0855] | -0.0463 | 0.0107 | 0.7501 | 0.9956 | 1.0000 | {"1.0": -0.15645089955913694, "2.0": 0.30977471293767184, "3.0": -0.04619652381200837} |
| F3 NHL low-luck YES (median split) | 344 | 11 | -0.1270 | 0.305 | 0.316 | [-0.2908, +0.0437] | [-0.2868, +0.0858] | -0.1196 | -0.0074 | 0.9295 | 1.0000 | 1.0000 | {"1.0": -0.10017024290087596, "2.0": -0.021791437872163984, "3.0": -0.2647658058119094} |

## Verdict and gate
- Verdict: **NO EDGE** | confidence: moderate-strong that no executable NBA/NHL edge survives fees + multiplicity in these windows; MLB is INCONCLUSIVE due to missing real-vig prop prices and only 2 days of PBP.
- Multiplicity: 73 cells tested; BH q<=0.05: 0; Holm<=0.05: 0.
- EDGE cells: none | DEPLOYABLE FIX/process cells: none.
- Min 50 bets by any F3 ROI cell: True | Min 15 ET dates by any F3 ROI cell: False.
- Gate requires real-ask fee-adjusted ROI>0, both game- and ET-date-clustered 95% CI lower bounds >0, BH q<=0.05 and Holm<=0.05, n>=50 bets over >=15 ET dates, fold-consistent direction, and model beats B1_market_close and Kalshi mid on Brier/log-loss.
- No maker-ROI claim was made (no fill-conditional maker simulation run; shadow_quotes.db not used). Same-game combos not used; no SGP baseline used.

## Next branches (2)
1. Add real-vig closing/ask prop panels for MLB (odds_hist has zero MLB markets) plus multi-season PBP hard-hit/plate-appearance data; run the same EB opportunity-vs-luck decomposition on MLB hits/TB props with real asks.
2. For NHL, fetch multi-season play-by-play shot-attempt/xG data to replace the box SOG/TOI proxy; test shot-attempt volume vs SOG conversion with real-ask F3 over >=15 ET dates and a pre-declared single cell.

## Artifacts
- Report: `research/freebuff_runs/fbq962_feat_hidden_luck_opportunity_quality_conversion.md`
- Metrics: `research/freebuff_runs/fbq962_feat_hidden_luck_opportunity_quality_conversion.json`
- Script: `research/freebuff_runs/fbq962_feat_hidden_luck_opportunity_quality_conversion.py`
- OOS predictions CSV: not written because verdict is NO EDGE (kept only if EDGE or DEPLOYABLE FIX).
- Preregistration: `research/freebuff_runs/fbq962_preregistration.json`
