# FBQ-981: Assists driven by teammates' hot shooting: fade assist props after teammate conversion luck

**Verdict: NO EDGE** | Confidence: moderate that no executable OOS edge exists in the NBA assist prop channel after fees and multiplicity; NHL assists arm is INCONCLUSIVE (no real-vig NHL assists market); PBP candidates untestable in multi-season WF (6 Dec-2026 ET dates only).

## Strongest counterargument first
- The market already sees teammate box-score shooting, team FG% and recent assist totals; any teammate hot-shooting residual in a 10-game window is likely priced into consensus closes and Kalshi asks. After exact taker fees (`ceil(0.07*p*(1-p)*100)/100` per contract) and the <=0.05 spread filter, the residual must survive questions across every tested cell. Multi-season on-court teammate shooting splits are unavailable, so box team totals are only a proxy for the shooter set on the floor with the passer.

## What was tested
- **Hypothesis:** players whose recent assists exceed what teammates' season shooting rates imply regress relative to the market; preregistered directional prior is fade (negative coefficient on the teammate-shooting assist-luck residual), with fitted sign learned inside each training fold so continuation is also reported.
- **Primary test (preregistered):** NBA historical expanding WF (F1 train 2023-24 -> test 2024-25; F2 train 2023-24+2024-25 -> test 2025-26), `tm_shot_luck_ast_shrunk` = EB-shrunk recent-10 mean of (ast - prior_assist_share_per_teammate_fgm * prior_teammate_FG_pct * teammate_FGA); logistic offset model on real-vig `nv_over`; Brier/log-loss with game- and ET-date-clustered bootstrap CIs.
- **Historical pricing:** NBA `fs_nba_base.parquet` complete-game `stat==ast` rows, real-vig consensus main (`nbooks_all>=2`, vig>0, DNP excluded min>=1); 201 rows with no box_et match (postponed/absent games) excluded. No synthetic translated_main_fair rows used.
- **F3 Dec-2026 execution check:** full `quote_time_log` scan (5-240 min to tip, closest to 30, both sides, `ask_valid`, spread<=0.05, settled tickers via `results.jsonl`, NBA `prop_assists`); ET slate dates from `game_start_utc` converted to America/New_York; DNP excluded; canonical FBQ-911 Design B rolling-origin folds fit only on earlier dates; real Kalshi asks with exact taker fee; price-matched placebo.
- **NHL assists:** `feature_mart/prop_lines/sport=icehockey_nhl` markets = {"player_shots_on_goal": 41796, "player_points": 23032}; no real-vig assists market -> arm INCONCLUSIVE (descriptive only, no ROI claim).

## Data census and coverage
- NBA historical assist frame: 14839 rows, 1289 games, 475 ET dates; by season: {"2023-24": 4692, "2024-25": 5284, "2025-26": 4863}; primary feature coverage 0.970
- F3 quote coverage audit (all sports, full quote_time_log + results): 22 settled ET dates (2026-12-03..2026-12-29), 36044 settled tickers / 72088 ticker-side legs; 15+ dates & 23k+ legs gate = True (files=650, rows_scanned=3821484)
- F3 NBA assists rows: 2784 (OOS model rows 2427, 18 ET dates)
- PBP coverage: NBA PBP window ['2026-12-20', '2026-12-26'] (6 ET dates); C12/C13 PBP candidates are untestable in historical WF (n_test=0, p=1 in multiplicity).
- ET conversion: all UTC timestamps converted to America/New_York before joins; box `date_et` used directly; no UTC date-string slicing.

## Historical walk-forward calibration (model vs market close, negative delta = model better)
| Cell | n | Dates | Base loss | Model loss | Delta | 95% CI game | 95% CI date | p_used | q_BH | Holm |
|---|---:|---:|---:|---:|---:|---|---|---:|---:|---:|
| Hist WF NBA tm_shot_luck assists primary vs nv_over (F1+F2 pooled) [brier] | 10147 | 322 | 0.24493 | 0.24500 | +0.00007 | [-0.00038, +0.00053] | [-0.00040, +0.00050] | 0.8030 | 0.9664 | 1.0000 |
| Hist WF NBA tm_shot_luck assists primary vs nv_over (F1+F2 pooled) [logloss] | 10147 | 322 | 0.68295 | 0.68308 | +0.00013 | [-0.00077, +0.00100] | [-0.00077, +0.00106] | 0.8130 | 0.9664 | 1.0000 |
| Hist WF NBA full (tm_luck+tm_fg+min+poss) vs nv_over (F1+F2 pooled) [brier] | 10147 | 322 | 0.24493 | 0.24494 | +0.00001 | [-0.00053, +0.00053] | [-0.00058, +0.00053] | 0.9840 | 1.0000 | 1.0000 |
| Hist WF NBA full (tm_luck+tm_fg+min+poss) vs nv_over (F1+F2 pooled) [logloss] | 10147 | 322 | 0.68295 | 0.68296 | +0.00001 | [-0.00107, +0.00110] | [-0.00113, +0.00108] | 0.9820 | 1.0000 | 1.0000 |
| Hist WF NBA tm_shot_luck assists primary vs nv_over (F1) [brier] | 5284 | 161 | 0.24529 | 0.24457 | -0.00072 | [-0.00115, -0.00033] | [-0.00112, -0.00029] | 0.0020 | 0.0420 | 0.1240 |
| Hist WF NBA tm_shot_luck assists primary vs nv_over (F1) [logloss] | 5284 | 161 | 0.68367 | 0.68220 | -0.00147 | [-0.00231, -0.00065] | [-0.00230, -0.00064] | 0.0010 | 0.0420 | 0.0630 |
| Hist WF NBA full model vs nv_over (F1) [brier] | 5284 | 161 | 0.24529 | 0.24451 | -0.00078 | [-0.00132, -0.00024] | [-0.00134, -0.00022] | 0.0020 | 0.0420 | 0.1240 |
| Hist WF NBA full model vs nv_over (F1) [logloss] | 5284 | 161 | 0.68367 | 0.68209 | -0.00158 | [-0.00273, -0.00052] | [-0.00268, -0.00049] | 0.0090 | 0.1417 | 0.5400 |
| Hist WF NBA tm_shot_luck assists primary vs nv_over (F2) [brier] | 4863 | 161 | 0.24454 | 0.24546 | +0.00092 | [+0.00012, +0.00173] | [+0.00015, +0.00168] | 0.0250 | 0.3045 | 1.0000 |
| Hist WF NBA tm_shot_luck assists primary vs nv_over (F2) [logloss] | 4863 | 161 | 0.68218 | 0.68404 | +0.00186 | [+0.00028, +0.00344] | [+0.00013, +0.00350] | 0.0290 | 0.3045 | 1.0000 |
| Hist WF NBA full model vs nv_over (F2) [brier] | 4863 | 161 | 0.24454 | 0.24540 | +0.00086 | [-0.00005, +0.00178] | [-0.00007, +0.00179] | 0.0710 | 0.3832 | 1.0000 |
| Hist WF NBA full model vs nv_over (F2) [logloss] | 4863 | 161 | 0.68218 | 0.68391 | +0.00173 | [-0.00013, +0.00351] | [-0.00018, +0.00364] | 0.0730 | 0.3832 | 1.0000 |

## Mandatory autonomous feature discovery (all included in BH/Holm)
| Candidate | Test cell | n | Delta loss (model - market) | 95% CI game | 95% CI date | p_used | q_BH | Holm |
|---|---|---:|---:|---|---|---:|---:|---:|
| cand_C1_primary_tm_shot_luck_ast | Cand NBA C1_primary_tm_shot_luck_ast vs nv_over (F1+F2) [brier] | 10147 | +0.00007 | [-0.00041, +0.00050] | [-0.00039, +0.00052] | 0.7880 | 0.9664 | 1.0000 |
| cand_C1_primary_tm_shot_luck_ast | Cand NBA C1_primary_tm_shot_luck_ast vs nv_over (F1+F2) [logloss] | 10147 | +0.00013 | [-0.00076, +0.00101] | [-0.00082, +0.00102] | 0.8130 | 0.9664 | 1.0000 |
| cand_C2_tm_fg_luck_shrunk | Cand NBA C2_tm_fg_luck_shrunk vs nv_over (F1+F2) [brier] | 10147 | -0.00009 | [-0.00034, +0.00016] | [-0.00033, +0.00016] | 0.4970 | 0.8240 | 1.0000 |
| cand_C2_tm_fg_luck_shrunk | Cand NBA C2_tm_fg_luck_shrunk vs nv_over (F1+F2) [logloss] | 10147 | -0.00018 | [-0.00067, +0.00033] | [-0.00066, +0.00033] | 0.4890 | 0.8240 | 1.0000 |
| cand_C3_ast_conv_dev_shrunk | Cand NBA C3_ast_conv_dev_shrunk vs nv_over (F1+F2) [brier] | 10147 | -0.00007 | [-0.00050, +0.00037] | [-0.00051, +0.00035] | 0.7650 | 0.9664 | 1.0000 |
| cand_C3_ast_conv_dev_shrunk | Cand NBA C3_ast_conv_dev_shrunk vs nv_over (F1+F2) [logloss] | 10147 | -0.00016 | [-0.00106, +0.00067] | [-0.00103, +0.00075] | 0.7600 | 0.9664 | 1.0000 |
| cand_C4_team_ast_share_dev | Cand NBA C4_team_ast_share_dev vs nv_over (F1+F2) [brier] | 10147 | -0.00016 | [-0.00041, +0.00009] | [-0.00042, +0.00011] | 0.2370 | 0.4816 | 1.0000 |
| cand_C4_team_ast_share_dev | Cand NBA C4_team_ast_share_dev vs nv_over (F1+F2) [logloss] | 10147 | -0.00033 | [-0.00083, +0.00021] | [-0.00085, +0.00021] | 0.2610 | 0.5138 | 1.0000 |
| cand_C5_min_trend | Cand NBA C5_min_trend vs nv_over (F1+F2) [brier] | 10147 | -0.00017 | [-0.00036, +0.00003] | [-0.00036, +0.00003] | 0.1060 | 0.4127 | 1.0000 |
| cand_C5_min_trend | Cand NBA C5_min_trend vs nv_over (F1+F2) [logloss] | 10147 | -0.00034 | [-0.00074, +0.00006] | [-0.00074, +0.00007] | 0.1140 | 0.4127 | 1.0000 |
| cand_C6_tm_fg3_luck | Cand NBA C6_tm_fg3_luck vs nv_over (F1+F2) [brier] | 10147 | -0.00018 | [-0.00040, +0.00003] | [-0.00039, +0.00005] | 0.1190 | 0.4127 | 1.0000 |
| cand_C6_tm_fg3_luck | Cand NBA C6_tm_fg3_luck vs nv_over (F1+F2) [logloss] | 10147 | -0.00036 | [-0.00079, +0.00009] | [-0.00079, +0.00009] | 0.1310 | 0.4127 | 1.0000 |
| cand_C7_team_poss_proxy_dev | Cand NBA C7_team_poss_proxy_dev vs nv_over (F1+F2) [brier] | 10147 | -0.00018 | [-0.00038, +0.00002] | [-0.00039, +0.00002] | 0.0880 | 0.4127 | 1.0000 |
| cand_C7_team_poss_proxy_dev | Cand NBA C7_team_poss_proxy_dev vs nv_over (F1+F2) [logloss] | 10147 | -0.00035 | [-0.00075, +0.00009] | [-0.00078, +0.00010] | 0.1250 | 0.4127 | 1.0000 |
| cand_C8_player_ast_share_dev | Cand NBA C8_player_ast_share_dev vs nv_over (F1+F2) [brier] | 10147 | +0.00005 | [-0.00036, +0.00049] | [-0.00036, +0.00049] | 0.8020 | 0.9664 | 1.0000 |
| cand_C8_player_ast_share_dev | Cand NBA C8_player_ast_share_dev vs nv_over (F1+F2) [logloss] | 10147 | +0.00010 | [-0.00080, +0.00097] | [-0.00079, +0.00099] | 0.8390 | 0.9788 | 1.0000 |
| cand_C9_fatigue_b2b_travel | Cand NBA C9_fatigue_b2b_travel vs nv_over (F1+F2) [brier] | 10147 | -0.00017 | [-0.00037, +0.00004] | [-0.00037, +0.00005] | 0.1230 | 0.4127 | 1.0000 |
| cand_C9_fatigue_b2b_travel | Cand NBA C9_fatigue_b2b_travel vs nv_over (F1+F2) [logloss] | 10147 | -0.00034 | [-0.00075, +0.00008] | [-0.00078, +0.00010] | 0.1230 | 0.4127 | 1.0000 |
| cand_C10_line_move_steam | Cand NBA C10_line_move_steam vs nv_over (F1+F2) [brier] | 10147 | -0.00019 | [-0.00038, +0.00001] | [-0.00038, +0.00002] | 0.0700 | 0.3832 | 1.0000 |
| cand_C10_line_move_steam | Cand NBA C10_line_move_steam vs nv_over (F1+F2) [logloss] | 10147 | -0.00037 | [-0.00077, +0.00001] | [-0.00078, +0.00003] | 0.0660 | 0.3832 | 1.0000 |
| cand_C11_t_opp_ast_per_fgm | Cand NBA C11_t_opp_ast_per_fgm vs nv_over (F1+F2) [brier] | 10147 | -0.00009 | [-0.00035, +0.00018] | [-0.00035, +0.00017] | 0.5130 | 0.8287 | 1.0000 |
| cand_C11_t_opp_ast_per_fgm | Cand NBA C11_t_opp_ast_per_fgm vs nv_over (F1+F2) [logloss] | 10147 | -0.00017 | [-0.00068, +0.00037] | [-0.00072, +0.00037] | 0.5590 | 0.8804 | 1.0000 |
| f3_cand_C1_primary_tm_shot_luck_ast | F3 Cand NBA C1_primary_tm_shot_luck_ast vs Kalshi mid [brier] | 2427 | +0.00069 | [-0.00026, +0.00165] | [+0.00009, +0.00145] | 0.1460 | 0.4380 | 1.0000 |
| f3_cand_C1_primary_tm_shot_luck_ast | F3 Cand NBA C1_primary_tm_shot_luck_ast vs Kalshi mid [logloss] | 2427 | +0.00195 | [-0.00079, +0.00490] | [+0.00027, +0.00416] | 0.1830 | 0.4433 | 1.0000 |
| f3_cand_C2_tm_fg_luck_shrunk | F3 Cand NBA C2_tm_fg_luck_shrunk vs Kalshi mid [brier] | 2427 | +0.00011 | [-0.00050, +0.00072] | [-0.00017, +0.00051] | 0.7210 | 0.9664 | 1.0000 |
| f3_cand_C2_tm_fg_luck_shrunk | F3 Cand NBA C2_tm_fg_luck_shrunk vs Kalshi mid [logloss] | 2427 | +0.00048 | [-0.00136, +0.00239] | [-0.00047, +0.00191] | 0.5880 | 0.9003 | 1.0000 |
| f3_cand_C3_ast_conv_dev_shrunk | F3 Cand NBA C3_ast_conv_dev_shrunk vs Kalshi mid [brier] | 2427 | +0.00066 | [-0.00032, +0.00165] | [+0.00008, +0.00134] | 0.1970 | 0.4433 | 1.0000 |
| f3_cand_C3_ast_conv_dev_shrunk | F3 Cand NBA C3_ast_conv_dev_shrunk vs Kalshi mid [logloss] | 2427 | +0.00190 | [-0.00116, +0.00499] | [-0.00010, +0.00429] | 0.1970 | 0.4433 | 1.0000 |
| f3_cand_C4_team_ast_share_dev | F3 Cand NBA C4_team_ast_share_dev vs Kalshi mid [brier] | 2427 | +0.00045 | [-0.00086, +0.00176] | [-0.00063, +0.00142] | 0.4850 | 0.8240 | 1.0000 |
| f3_cand_C4_team_ast_share_dev | F3 Cand NBA C4_team_ast_share_dev vs Kalshi mid [logloss] | 2427 | +0.00183 | [-0.00223, +0.00584] | [-0.00180, +0.00494] | 0.3550 | 0.6777 | 1.0000 |
| f3_cand_C5_min_trend | F3 Cand NBA C5_min_trend vs Kalshi mid [brier] | 2427 | +0.00004 | [-0.00062, +0.00068] | [-0.00038, +0.00049] | 0.9220 | 1.0000 | 1.0000 |
| f3_cand_C5_min_trend | F3 Cand NBA C5_min_trend vs Kalshi mid [logloss] | 2427 | +0.00013 | [-0.00191, +0.00211] | [-0.00105, +0.00167] | 0.9010 | 1.0000 | 1.0000 |
| f3_cand_C6_tm_fg3_luck | F3 Cand NBA C6_tm_fg3_luck vs Kalshi mid [brier] | 2427 | +0.00010 | [-0.00053, +0.00063] | [-0.00013, +0.00040] | 0.7770 | 0.9664 | 1.0000 |
| f3_cand_C6_tm_fg3_luck | F3 Cand NBA C6_tm_fg3_luck vs Kalshi mid [logloss] | 2427 | +0.00039 | [-0.00142, +0.00216] | [-0.00052, +0.00170] | 0.6630 | 0.9664 | 1.0000 |
| f3_cand_C7_team_poss_proxy_dev | F3 Cand NBA C7_team_poss_proxy_dev vs Kalshi mid [brier] | 2427 | +0.00039 | [-0.00053, +0.00129] | [-0.00079, +0.00150] | 0.4910 | 0.8240 | 1.0000 |
| f3_cand_C7_team_poss_proxy_dev | F3 Cand NBA C7_team_poss_proxy_dev vs Kalshi mid [logloss] | 2427 | +0.00127 | [-0.00140, +0.00394] | [-0.00215, +0.00490] | 0.4300 | 0.7968 | 1.0000 |
| f3_cand_C8_player_ast_share_dev | F3 Cand NBA C8_player_ast_share_dev vs Kalshi mid [brier] | 2427 | +0.00067 | [-0.00028, +0.00157] | [+0.00013, +0.00130] | 0.1890 | 0.4433 | 1.0000 |
| f3_cand_C8_player_ast_share_dev | F3 Cand NBA C8_player_ast_share_dev vs Kalshi mid [logloss] | 2427 | +0.00186 | [-0.00079, +0.00468] | [+0.00031, +0.00417] | 0.1780 | 0.4433 | 1.0000 |
| pbp_unavailable | Cand NBA C12_pbp_q4_min_share vs nv_over (F1+F2) | 0 | n/a | n/a | n/a | 1.0000 | 1.0000 | 1.0000 |
| pbp_unavailable | Cand NBA C13_pbp_assist_play_rate vs nv_over (F1+F2) | 0 | n/a | n/a | n/a | 1.0000 | 1.0000 | 1.0000 |

- Primary fold coefficients: F1: primary_coef=-0.0581 (fade_prior_met=True, n_train=4692); F2: primary_coef=-0.0846 (fade_prior_met=True, n_train=9976)
- Fold direction: F1 delta Brier -0.00072 (model better) vs F2 delta Brier +0.00092 (model worse); direction reverses across seasons, so the F1-only improvement is not replicated and does not qualify as DEPLOYABLE FIX.
- Verified source columns: box_et (ast, fgm, fga, tpm, tpa, ftm, fta, tov, min, team, gid, date_et); fs_nba_base (nv_over, over, po, pu, nbooks_all, line, actual, min, b2b, travel_miles, has_move, move, open_lead); player_features (t_opp_ast_per_fgm, t_pace, t_opp3pa_rate, t_bench_share); pbp (nba_stints, nba_plays, nba_player_box; 6 dates only).
- Local DuckDB tables: none verified in the project tree; no database was opened for this study; parquet/pkl-derived tables were used.

## Historical descriptive cells (price-matched)
| Cell | n | n1 | n0 | Diff | 95% CI game | 95% CI date | p_used | q_BH | Holm |
|---|---:|---:|---:|---:|---|---|---:|---:|---:|
| Hist NBA high tm-assist-luck vs price-matched controls (over minus nv_over) | 10147 | 4983 | 5164 | -0.01840 | [-0.03830, +0.00034] | [-0.03716, -0.00008] | 0.0570 | 0.3832 | 1.0000 |
| Hist NBA high tm-assist-luck minus low-luck (over minus nv_over) | 10147 | 4983 | 5164 | -0.02112 | [-0.04064, -0.00041] | [-0.03989, -0.00209] | 0.0470 | 0.3832 | 1.0000 |

## F3 Dec-2026 calibration vs Kalshi mid
| Cell | n | Dates | Base loss | Model loss | Delta | 95% CI game | 95% CI date | p_used | q_BH | Holm |
|---|---:|---:|---:|---:|---:|---|---|---:|---:|---:|
| F3 Dec-2026 NBA tm_shot_luck assists primary vs Kalshi mid [brier] | 2427 | 14 | 0.12512 | 0.12581 | +0.00069 | [-0.00026, +0.00161] | [+0.00009, +0.00143] | 0.1550 | 0.4433 | 1.0000 |
| F3 Dec-2026 NBA tm_shot_luck assists primary vs Kalshi mid [logloss] | 2427 | 14 | 0.40670 | 0.40865 | +0.00195 | [-0.00098, +0.00517] | [+0.00023, +0.00435] | 0.1910 | 0.4433 | 1.0000 |
| F3 Dec-2026 NBA full model vs Kalshi mid [brier] | 2427 | 14 | 0.12512 | 0.12599 | +0.00087 | [-0.00024, +0.00201] | [-0.00038, +0.00227] | 0.2100 | 0.4562 | 1.0000 |
| F3 Dec-2026 NBA full model vs Kalshi mid [logloss] | 2427 | 14 | 0.40670 | 0.40931 | +0.00261 | [-0.00088, +0.00620] | [-0.00139, +0.00667] | 0.2210 | 0.4641 | 1.0000 |

## F3 Dec-2026 real-ask ROI cells (fee-adjusted dollars, real Kalshi asks only)
| Cell | n bets | Dates | ROI | Hit | Avg ask | CI game | CI date | Placebo ROI | Δ vs placebo | p_used | q_BH | Holm | Folds |
|---|---:|---:|---:|---:|---:|---|---|---:|---:|---:|---:|---:|---|
| F3 NBA tm_shot_luck assists model-rule (p-ask>=0.02) band 0.20-0.80 | 192 | 9 | -0.0329 | 0.469 | 0.460 | [-0.2315, +0.1958] | [-0.2827, +0.0552] | -0.1063 | +0.0734 | 0.7396 | 0.9664 | 1.0000 | {"1.0": -0.016874503456483825, "2.0": -0.40104166666666674} |
| F3 NBA tm_shot_luck assists model-rule band 0.35-0.65 (sensitivity) | 43 | 8 | -0.3327 | 0.326 | 0.445 | [-0.6459, -0.0242] | [-0.5834, -0.0030] | -0.1305 | -0.2022 | 0.9840 | 1.0000 | 1.0000 | {"1.0": -0.3070017074065379, "2.0": -0.5833333333333333} |
| F3 NBA high tm-assist-luck fade NO (median split) | 400 | 14 | -0.1792 | 0.487 | 0.521 | [-0.2868, -0.0708] | [-0.2712, -0.0864] | -0.1222 | -0.0571 | 1.0000 | 1.0000 | 1.0000 | {"1.0": -0.06729356786169978, "2.0": -0.21718970028570161, "3.0": -0.2562436871034003} |
| F3 NBA low tm-assist-luck YES (median split) | 442 | 14 | -0.1244 | 0.425 | 0.445 | [-0.2575, +0.0083] | [-0.2790, -0.0040] | -0.1051 | -0.0193 | 0.9800 | 1.0000 | 1.0000 | {"1.0": -0.00341154704118676, "2.0": -0.057342497608267276, "3.0": -0.3012948672550837} |
| F3 NBA full model (tm_luck+tm_fg+min+poss) rule band 0.20-0.80 | 275 | 14 | -0.0111 | 0.480 | 0.463 | [-0.1884, +0.1774] | [-0.1374, +0.1582] | -0.1023 | +0.0912 | 0.6002 | 0.9003 | 1.0000 | {"1.0": -0.010776626914812846, "2.0": 0.0798917077510043, "3.0": -0.049963983863158} |

## Verdict and gate
- Verdict: **NO EDGE** | confidence: moderate for NO EDGE on NBA assists; NHL assists INCONCLUSIVE (no real-vig assists market); PBP discovery limited to 6 Dec-2026 ET dates.
- Multiplicity: 63 cells tested; BH q<=0.05: 3; Holm<=0.05: 0.
- EDGE cells: none | DEPLOYABLE FIX/process cells: none.
- Min 50 bets by any F3 ROI cell: True | Min 15 ET dates by any F3 ROI cell: False.
- Gate requires real-ask fee-adjusted ROI>0, both game- and ET-date-clustered 95% CI lower bounds >0, BH q<=0.05 and Holm<=0.05, n>=50 bets over >=15 ET dates, fold-consistent direction, and model beats B1_market_close and Kalshi mid on Brier/log-loss.
- No maker-ROI claim was made (no fill-conditional maker simulation run; shadow_quotes.db/derived shadow panel not used). Same-game combos not used; no SGP baseline used.

## Next branches (2)
1. Acquire multi-season on-court player tracking / lineup data (or full multi-season NBA PBP) to compute the actual shooter set on the floor with the passer and isolate teammate shooting luck from team totals; test a single pre-declared cell with real asks over >=15 ET dates.
2. For NHL, obtain a real-vig player_assists market panel (odds_hist has none) plus multi-season shift-level teammate shooting data; replicate the assist-luck decomposition with real prices and full F3 coverage.

## Artifacts
- Report: `research/freebuff_runs/fbq981_feat_teammate_shooting_luck_assist_regression.md`
- Metrics: `research/freebuff_runs/fbq981_feat_teammate_shooting_luck_assist_regression.json`
- Script: `research/freebuff_runs/fbq981_feat_teammate_shooting_luck_assist_regression.py`
- OOS predictions CSV: not written because verdict is not EDGE/DEPLOYABLE FIX
- Preregistration: `research/freebuff_runs/fbq981_preregistration.json`
