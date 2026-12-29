# FBQ-471: NCAAB Early Non-Conference Blowout Variance vs Mid-Season Conference Familiarity Regime Cliff

- **Verdict:** `NO EDGE` | EDGE=False | DEPLOYABLE_FIX=False | F3 coverage gate=True
- **Gates detail:** hist F1=False F2=True matched_spec=False (0 specs); tail bust matched=False (0 specs); |Delta_AS| reduction pass=False (n=0); F3 ROI both-cluster pass=False (both=0, gid-only=0); maker/AS pass requires n_fill>=20
- **Multiplicity:** tests=1211 (with p=1205); BH<=0.05=50; Holm<=0.05=0; family BH<=0.05=53
- **F3 coverage:** quote_time_log unique legs=65,197, ET dates=23 (2026-12-03 00:00:00..2026-12-25 00:00:00); results rows=30,799, settled dates=22; mapped NCAAB F3 legs=12,013, games=625, ET dates=17; Nov 28-29 excluded; real Kalshi asks only; exact ceil taker fee; spread<=0.05.
- **Guardrails:** NCAAB fs_parlay_legs price sources={'book_game_contract': 68286}; price_source counts ncaab translated rows=0, consensus_main rows=0, book_game_contract rows=68286; maker sim run via `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet` (cache rows=9,989, dates=['2026-12-08', '2026-12-09', '2026-12-10', '2026-12-11', '2026-12-12', '2026-12-13', '2026-12-16', '2026-12-17', '2026-12-18', '2026-12-21']); raw shadow_quotes.db not touched; read-only SQLite only; no live/API/secrets/git push.

## 1. Data & Fixed Split
- Read-only inputs: `data/cbb/games.parquet`, `data/cbb/team_box_*.parquet`, `data/cbb/closing_lines.parquet`, `research/freebuff_runs/fs_ncaab_features.parquet`, `fs_parlay_legs.parquet`, `data/odds_hist.db` (`?mode=ro` audit only), Dec-2026 `quote_time_log` + `results.jsonl`, `fbq404_work/shadow_sim.parquet`, `maker_fill_simulator.py`.
- F1: 2023-24 -> 2024-25; F2: 2023-24..2024-25 -> 2025-26; F3: Dec-2026 real Kalshi asks (ET slate dates), Nov 28-29 excluded, zero gid overlap. 2022-23 raw totals are a descriptive seasonal drift reference (no closing lines).
- Historical NCAAB games with closing lines: {'2023-24': 5443, '2024-25': 5761, '2025-26': 5703, '2026-27': 2233}; conf flag agreement vs fs_ncaab_features=1.0.
- Real-vig audit: NCAAB `book_game_contract` has ask > fair (vig present); zero `consensus_main` / `translated_main_fair` NCAAB rows; `odds_hist.db` NCAAB rows=0.

## 2. Regime Cliff Test: Realized Dispersion by Season / Regime / Month
### 2.1 2022-23 raw total (descriptive, no closing line)
| season | regime | n | mean_total | sd_total |
|---|---|---|---|---|
| 2022-23 | all | 6222 | 142.19 | 18.78 |
| 2022-23 | nonconf | 2119 | 140.82 | 18.80 |
| 2022-23 | conf | 3596 | 141.83 | 18.39 |
| 2022-23 | nonconf_novdec | 1977 | 140.81 | 18.82 |
| 2022-23 | conf_janmar | 3270 | 142.11 | 18.39 |
| 2022-23 | month_01 | 1472 | 141.37 | 18.39 |
| 2022-23 | month_02 | 1399 | 143.06 | 18.54 |
| 2022-23 | month_03 | 554 | 141.73 | 17.94 |
| 2022-23 | month_04 | 3 | 136.33 | 4.99 |
| 2022-23 | month_11 | 1499 | 142.57 | 19.34 |
| 2022-23 | month_12 | 1295 | 141.96 | 19.15 |

### 2.2 OOS residual dispersion vs B1 static Student-t sigma (F1/F2 test seasons)
| mkt | fold | season | regime | spec | n | realized_sd | sigma_t_sd | rms/sigma |
|---|---|---|---|---|---|---|---|---|
| total | F1 | 2024-25 | all | B1 | 5761 | 16.22 | 16.90 | 0.961 |
| total | F1 | 2024-25 | nonconf_early | B1 | 1978 | 15.88 | 16.90 | 0.940 |
| total | F1 | 2024-25 | conf_play | B1 | 3468 | 16.43 | 16.90 | 0.974 |
| total | F1 | 2024-25 | conf_early | B1 | 180 | 16.75 | 16.90 | 0.992 |
| total | F1 | 2024-25 | all | FULL | 5761 | 16.22 | 16.75 | 0.969 |
| total | F1 | 2024-25 | nonconf_early | FULL | 1978 | 15.88 | 17.10 | 0.929 |
| total | F1 | 2024-25 | conf_play | FULL | 3468 | 16.43 | 16.53 | 0.995 |
| total | F1 | 2024-25 | conf_early | FULL | 180 | 16.75 | 15.42 | 1.087 |
| total | F2 | 2025-26 | all | B1 | 5703 | 16.89 | 16.73 | 1.010 |
| total | F2 | 2025-26 | nonconf_early | B1 | 1923 | 16.95 | 16.73 | 1.014 |
| total | F2 | 2025-26 | conf_play | B1 | 3423 | 16.93 | 16.73 | 1.012 |
| total | F2 | 2025-26 | conf_early | B1 | 237 | 16.94 | 16.73 | 1.012 |
| total | F2 | 2025-26 | all | FULL | 5703 | 16.89 | 16.88 | 1.001 |
| total | F2 | 2025-26 | nonconf_early | FULL | 1923 | 16.95 | 17.06 | 0.995 |
| total | F2 | 2025-26 | conf_play | FULL | 3423 | 16.93 | 16.80 | 1.008 |
| total | F2 | 2025-26 | conf_early | FULL | 237 | 16.94 | 16.67 | 1.016 |
| spread | F1 | 2024-25 | all | B1 | 5761 | 11.19 | 11.55 | 0.969 |
| spread | F1 | 2024-25 | nonconf_early | B1 | 1978 | 11.55 | 11.55 | 1.001 |
| spread | F1 | 2024-25 | conf_play | B1 | 3468 | 10.97 | 11.55 | 0.950 |
| spread | F1 | 2024-25 | conf_early | B1 | 180 | 11.35 | 11.55 | 0.987 |
| spread | F1 | 2024-25 | all | FULL | 5761 | 11.19 | 11.60 | 0.965 |
| spread | F1 | 2024-25 | nonconf_early | FULL | 1978 | 11.55 | 11.56 | 1.000 |
| spread | F1 | 2024-25 | conf_play | FULL | 3468 | 10.97 | 11.52 | 0.952 |
| spread | F1 | 2024-25 | conf_early | FULL | 180 | 11.35 | 13.63 | 0.836 |
| spread | F2 | 2025-26 | all | B1 | 5703 | 11.25 | 11.55 | 0.974 |
| spread | F2 | 2025-26 | nonconf_early | B1 | 1923 | 11.78 | 11.55 | 1.019 |
| spread | F2 | 2025-26 | conf_play | B1 | 3423 | 10.98 | 11.55 | 0.950 |
| spread | F2 | 2025-26 | conf_early | B1 | 237 | 10.84 | 11.55 | 0.939 |
| spread | F2 | 2025-26 | all | FULL | 5703 | 11.25 | 11.57 | 0.972 |
| spread | F2 | 2025-26 | nonconf_early | FULL | 1923 | 11.78 | 11.82 | 0.997 |
| spread | F2 | 2025-26 | conf_play | FULL | 3423 | 10.98 | 11.39 | 0.964 |
| spread | F2 | 2025-26 | conf_early | FULL | 237 | 10.84 | 12.47 | 0.870 |

### 2.3 Formal regime dispersion tests (log variance ratio non-conf early vs conf play)
| mkt | season | contrast | n | log_var_ratio | 95% CI | p | q_BH |
|---|---|---|---|---|---|---|---|
| total | 2022-23 | nonconf_vs_conf | 5715 | -0.0132 | [-0.028, 0.001] | 0.0670 | 0.3228 |
| total | 2024-25 | nonconf_early_vs_conf_play | 5446 | -0.0701 | [-0.162, 0.018] | 0.1349 | 0.4754 |
| total | 2025-26 | nonconf_early_vs_conf_play | 5346 | 0.0039 | [-0.082, 0.083] | 0.9225 | 1.0000 |
| spread | 2024-25 | nonconf_early_vs_conf_play | 5446 | 0.1056 | [0.026, 0.191] | 0.0110 | 0.1489 |
| spread | 2025-26 | nonconf_early_vs_conf_play | 5346 | 0.1400 | [0.058, 0.226] | 0.0010 | 0.0327 |

## 3. Driver Groups & t2735u Creative Candidates
- Prior FBQ-457 baseline features: ['pace', 'pace_sd', 'three_pa_rate', 'fta_rate', 'total_sd', 'ot_rate', 'abs_spread', 'spread_mismatch', 'mismatch_x_pace']
- `REGIME_CLIFF`: ['conf_game', 'nonconf_game', 'conf_unknown', 'early_novdec', 'conf_early', 'nonconf_early', 'phase_day_mean', 'game_no_mean', 'game_no_min', 'conf_x_gameno', 'early_x_spread', 'spread_x_conf', 'line_x_conf']
- `DYNAMIC_PHASE`: ['conf_game', 'nonconf_game', 'early_novdec', 'phase_day_mean', 'game_no_mean', 'total_sd', 'sigma_drift', 'total_mean', 'total_line_norm', 'pace_x_phase', 'total_sd_x_conf']
- `TEMPO`: ['pace', 'pace_sd', 'pace_mismatch', 'pace_cv', 'pace_product', 'pace_x_gameno']
- `THREE`: ['three_pa_rate', 'three_pa_allowed', 'three_pa_match', 'three_pa_mismatch', 'three_pa_vol']
- `FOUL_FT`: ['fta_rate', 'fta_allowed', 'fta_match', 'ft_pct', 'fouls_pg', 'fouls_drawn_pg', 'fouls_poss', 'foul_vol', 'fta_vol']
- `SITE`: ['neutral', 'rest_diff', 'b2b_any', 'three_in_four_any', 'early_any', 'neutral_x_three']
- `SPREAD_BLOWOUT`: ['abs_spread', 'spread_sq', 'big_spread', 'huge_spread', 'blowout_rate', 'spread_mismatch', 'mismatch_x_pace', 'spread_x_pace', 'blowout_pace_x']
- `T2735U_CREATIVE`: ['h1_total_mean', 'h1_total_sd', 'h1_share', 'largest_lead', 'steals_pg', 'blocks_pg', 'dreb_pg', 'close_rate', 'paint_rate', 'fb_rate', 'top_rate', 'lead_changes', 'lead_pct', 'tov_rate', 'ast_rate', 'oreb_pg', 'three_pa_x_pace', 'rest_x_three']
- `MARKET_CONTROL`: ['total_line', 'total_line_norm', 'abs_spread']
- **t2735u invented candidates tested:** ['early_novdec', 'conf_early', 'nonconf_early', 'phase_day_mean', 'game_no_mean', 'game_no_min', 'conf_x_gameno', 'early_x_spread', 'spread_x_conf', 'line_x_conf', 'pace_x_phase', 'total_sd_x_conf', 'sigma_drift', 'h1_total_mean', 'h1_total_sd', 'h1_share', 'largest_lead', 'steals_pg', 'blocks_pg', 'dreb_pg', 'total_line_norm', 'pace_x_gameno', 'three_pa_match', 'three_pa_mismatch', 'fouls_poss', 'lead_changes', 'lead_pct', 'paint_rate', 'fb_rate', 'top_rate', 'lead_changes', 'rest_x_three']

## 4. Historical OOS Driver Decomposition (F1/F2, vs closing-line B1 const Student-t)
Negative delta = model better loss. Bands include all, nonconf_early, conf_play, conf_early, 35-65c and 70-92c.
| spec | mkt | fold | n_train | n_test | sig_mean | df | dBrier_all | q_BH | dLogLoss_all | q_BH |
|---|---|---|---|---|---|---|---|---|---|---|
| PRIOR_FBQ457 | total | F1 | 5443 | 5761 | 14.42 | 7.42 | 0.00001 | 1.0000 | 0.00001 | 1.0000 |
| REGIME_CLIFF | total | F1 | 5443 | 5761 | 14.42 | 7.49 | 0.00009 | 0.0482 | 0.00031 | 0.0327 |
| DYNAMIC_PHASE | total | F1 | 5443 | 5761 | 14.50 | 7.51 | 0.00011 | 0.2683 | 0.00036 | 0.2421 |
| TEMPO | total | F1 | 5443 | 5761 | 14.31 | 7.43 | -0.00002 | 0.8714 | -0.00009 | 0.8555 |
| THREE | total | F1 | 5443 | 5761 | 14.57 | 7.41 | 0.00001 | 0.9882 | 0.00001 | 1.0000 |
| FOUL_FT | total | F1 | 5443 | 5761 | 14.41 | 7.41 | 0.00001 | 0.9528 | 0.00003 | 0.9422 |
| SITE | total | F1 | 5443 | 5761 | 14.24 | 7.49 | 0.00009 | 0.1155 | 0.00027 | 0.1063 |
| SPREAD_BLOWOUT | total | F1 | 5443 | 5761 | 14.35 | 7.41 | 0.00004 | 0.5600 | 0.00011 | 0.6355 |
| T2735U_CREATIVE | total | F1 | 5443 | 5761 | 14.38 | 7.52 | 0.00003 | 0.8714 | 0.00013 | 0.8326 |
| MARKET_CONTROL | total | F1 | 5443 | 5761 | 14.53 | 7.51 | -0.00007 | 0.2366 | -0.00025 | 0.2190 |
| FULL | total | F1 | 5443 | 5761 | 14.38 | 7.62 | 0.00018 | 0.1902 | 0.00065 | 0.1976 |
| PRIOR_FBQ457 | total | F2 | 11204 | 5703 | 14.27 | 7.50 | 0.00007 | 0.4654 | 0.00019 | 0.5805 |
| REGIME_CLIFF | total | F2 | 11204 | 5703 | 14.34 | 7.52 | -0.00001 | 0.8656 | -0.00003 | 0.8714 |
| DYNAMIC_PHASE | total | F2 | 11204 | 5703 | 14.54 | 7.37 | -0.00008 | 0.2850 | -0.00028 | 0.2740 |
| TEMPO | total | F2 | 11204 | 5703 | 14.27 | 7.46 | 0.00004 | 0.5913 | 0.00011 | 0.7261 |
| THREE | total | F2 | 11204 | 5703 | 14.32 | 7.39 | 0.00002 | 0.6089 | 0.00008 | 0.5883 |
| FOUL_FT | total | F2 | 11204 | 5703 | 14.30 | 7.42 | 0.00000 | 1.0000 | -0.00002 | 0.9470 |
| SITE | total | F2 | 11204 | 5703 | 14.26 | 7.30 | 0.00001 | 0.3524 | 0.00004 | 0.3946 |
| SPREAD_BLOWOUT | total | F2 | 11204 | 5703 | 14.23 | 7.42 | 0.00006 | 0.1547 | 0.00021 | 0.1943 |
| T2735U_CREATIVE | total | F2 | 11204 | 5703 | 14.54 | 7.42 | -0.00006 | 0.5837 | -0.00021 | 0.5273 |
| MARKET_CONTROL | total | F2 | 11204 | 5703 | 14.67 | 7.42 | -0.00009 | 0.2716 | -0.00032 | 0.2683 |
| FULL | total | F2 | 11204 | 5703 | 14.45 | 7.49 | -0.00001 | 1.0000 | -0.00003 | 0.9933 |
| PRIOR_FBQ457 | spread | F1 | 5443 | 5761 | 9.93 | 7.49 | -0.00001 | 0.9667 | -0.00006 | 0.9159 |
| REGIME_CLIFF | spread | F1 | 5443 | 5761 | 9.95 | 7.55 | 0.00002 | 0.8656 | 0.00007 | 0.8714 |
| DYNAMIC_PHASE | spread | F1 | 5443 | 5761 | 9.76 | 7.49 | 0.00003 | 0.5463 | 0.00011 | 0.5633 |
| TEMPO | spread | F1 | 5443 | 5761 | 9.94 | 7.52 | 0.00001 | 0.8812 | 0.00005 | 0.7045 |
| THREE | spread | F1 | 5443 | 5761 | 9.91 | 7.52 | -0.00001 | 0.8656 | -0.00004 | 0.8656 |
| FOUL_FT | spread | F1 | 5443 | 5761 | 9.84 | 7.61 | 0.00010 | 0.0860 | 0.00034 | 0.1582 |
| SITE | spread | F1 | 5443 | 5761 | 9.89 | 7.54 | 0.00002 | 0.8283 | 0.00008 | 0.8520 |
| SPREAD_BLOWOUT | spread | F1 | 5443 | 5761 | 9.86 | 7.66 | -0.00003 | 0.7261 | -0.00012 | 0.7133 |
| T2735U_CREATIVE | spread | F1 | 5443 | 5761 | 9.97 | 7.58 | 0.00004 | 0.5166 | 0.00015 | 0.4804 |
| MARKET_CONTROL | spread | F1 | 5443 | 5761 | 9.94 | 7.57 | -0.00002 | 0.8520 | -0.00006 | 0.8520 |
| FULL | spread | F1 | 5443 | 5761 | 9.95 | 7.58 | 0.00011 | 0.4265 | 0.00036 | 0.5273 |
| PRIOR_FBQ457 | spread | F2 | 11204 | 5703 | 9.97 | 7.50 | -0.00006 | 0.5118 | -0.00027 | 0.4095 |
| REGIME_CLIFF | spread | F2 | 11204 | 5703 | 9.94 | 7.55 | -0.00004 | 0.4711 | -0.00018 | 0.3591 |
| DYNAMIC_PHASE | spread | F2 | 11204 | 5703 | 9.92 | 7.38 | -0.00006 | 0.1896 | -0.00023 | 0.1400 |
| TEMPO | spread | F2 | 11204 | 5703 | 9.80 | 7.53 | 0.00003 | 0.4566 | 0.00007 | 0.7775 |
| THREE | spread | F2 | 11204 | 5703 | 9.96 | 7.55 | -0.00004 | 0.2305 | -0.00016 | 0.2080 |
| FOUL_FT | spread | F2 | 11204 | 5703 | 9.84 | 7.48 | 0.00001 | 0.8520 | 0.00003 | 0.9470 |
| SITE | spread | F2 | 11204 | 5703 | 9.84 | 7.53 | 0.00006 | 0.1976 | 0.00021 | 0.2735 |
| SPREAD_BLOWOUT | spread | F2 | 11204 | 5703 | 9.91 | 7.55 | -0.00007 | 0.3124 | -0.00023 | 0.3542 |
| T2735U_CREATIVE | spread | F2 | 11204 | 5703 | 10.02 | 7.68 | -0.00009 | 0.0482 | -0.00032 | 0.0987 |
| MARKET_CONTROL | spread | F2 | 11204 | 5703 | 10.00 | 7.54 | -0.00011 | 0.0327 | -0.00043 | 0.0327 |
| FULL | spread | F2 | 11204 | 5703 | 9.95 | 7.67 | -0.00002 | 0.9470 | -0.00006 | 0.9660 |

### 4.1 Matched F1+F2 OOS pass cells (Brier/log-loss, q<=0.05)
- none

## 5. F3 Real-Ask Diagnostics
### 5.1 Series summary
| mkt | legs | games | dates | alt_legs | model_t_sd | B1_t_sd | realized_sd | mean_mid | mean_model | realized_yes |
|---|---|---|---|---|---|---|---|---|---|---|
| total | 6522 | 624 | 17 | 6426 | 16.82 | 16.77 | 16.83 | 0.519 | 0.517 | 0.513 |
| spread | 5491 | 625 | 17 | 5285 | 11.82 | 11.47 | 11.26 | 0.249 | 0.240 | 0.249 |

### 5.2 Market-implied dispersion from tight real Kalshi alt rungs vs realized
| mkt | regime | games | dates | implied_t_sd | realized_sd | ratio | rms_std |
|---|---|---|---|---|---|---|---|
| total | all | 627 | 17 | 17.42 | 16.76 | 0.962 | 0.963 |
| total | nonconf_early | 517 | 17 | 17.39 | 17.08 | 0.982 | 0.983 |
| total | conf_game | 110 | 16 | 17.61 | 15.00 | 0.852 | 0.860 |
| total | nonconf | 517 | 17 | 17.39 | 17.08 | 0.982 | 0.983 |
| spread | all | 627 | 17 | 12.62 | 11.22 | 0.889 | 0.903 |
| spread | nonconf_early | 517 | 17 | 12.73 | 11.33 | 0.890 | 0.907 |
| spread | conf_game | 110 | 16 | 12.11 | 10.73 | 0.886 | 0.885 |
| spread | nonconf | 517 | 17 | 12.73 | 11.33 | 0.890 | 0.907 |
- Implied sigma fitted per game from tight (spread<=0.05) real Kalshi bid/ask mid rung prices using Student-t df from FULL model; realized residual centered on closing line.

## 6. F3 Real-Ask Taker ROI Arms (exact ceil 0.07 fee, spread<=0.05)
| arm | n | games | dates | avg_px | hit | ROI | CI_gid | q_BH | CI_date | q_BH |
|---|---|---|---|---|---|---|---|---|---|---|
| all|35-65|yes | 1126 | 470 | 17 | 0.516 | 0.521 | -0.0280 | [-0.100, 0.049] | 0.8350 | [-0.083, 0.037] | 0.7909 |
| all|35-65|no | 1126 | 470 | 17 | 0.496 | 0.479 | -0.0722 | [-0.154, -0.000] | 0.2844 | [-0.138, -0.012] | 0.1489 |
| all|35-65|edge | 120 | 96 | 17 | 0.556 | 0.492 | -0.1465 | [-0.317, 0.036] | 0.4493 | [-0.367, 0.072] | 0.5682 |
| all|70-92|yes | 2741 | 627 | 17 | 0.841 | 0.830 | -0.0295 | [-0.057, -0.003] | 0.2305 | [-0.051, 0.002] | 0.3218 |
| all|70-92|no | 2741 | 627 | 17 | 0.178 | 0.170 | -0.1187 | [-0.238, 0.009] | 0.3185 | [-0.262, -0.018] | 0.1943 |
| all|70-92|edge | 119 | 87 | 17 | 0.593 | 0.689 | 0.1337 | [-0.009, 0.318] | 0.3428 | [-0.035, 0.329] | 0.5761 |
| nonconf_early|35-65|yes | 943 | 385 | 17 | 0.516 | 0.501 | -0.0666 | [-0.150, 0.017] | 0.4566 | [-0.122, -0.004] | 0.2576 |
| nonconf_early|35-65|no | 943 | 385 | 17 | 0.496 | 0.499 | -0.0321 | [-0.125, 0.058] | 0.8326 | [-0.091, 0.020] | 0.6439 |
| nonconf_early|35-65|edge | 95 | 77 | 15 | 0.563 | 0.516 | -0.1147 | [-0.301, 0.079] | 0.6355 | [-0.294, 0.078] | 0.6417 |
| nonconf_early|70-92|yes | 2289 | 517 | 17 | 0.841 | 0.822 | -0.0393 | [-0.071, -0.009] | 0.1582 | [-0.064, -0.006] | 0.2106 |
| nonconf_early|70-92|no | 2289 | 517 | 17 | 0.178 | 0.178 | -0.0742 | [-0.213, 0.066] | 0.6656 | [-0.220, 0.033] | 0.5837 |
| nonconf_early|70-92|edge | 108 | 78 | 15 | 0.614 | 0.713 | 0.1344 | [-0.014, 0.304] | 0.3542 | [-0.034, 0.351] | 0.5699 |
| conf_game|35-65|yes | 183 | 85 | 15 | 0.517 | 0.628 | 0.1702 | [-0.012, 0.328] | 0.3228 | [0.009, 0.367] | 0.2543 |
| conf_game|35-65|no | 183 | 85 | 15 | 0.495 | 0.372 | -0.2790 | [-0.451, -0.092] | 0.0860 | [-0.476, -0.107] | 0.0327 |
| conf_game|35-65|edge | 25 | 19 | 11 | 0.531 | 0.400 | -0.2743 | [-0.687, 0.140] | 0.5700 | [-0.723, 0.159] | 0.5883 |
| conf_game|70-92|yes | 452 | 110 | 16 | 0.841 | 0.872 | 0.0199 | [-0.044, 0.078] | 0.8520 | [-0.026, 0.077] | 0.7882 |
| conf_game|70-92|no | 452 | 110 | 16 | 0.180 | 0.128 | -0.3413 | [-0.599, -0.059] | 0.1943 | [-0.601, -0.133] | 0.1063 |
| big_spread|35-65|yes | 516 | 207 | 17 | 0.520 | 0.527 | -0.0231 | [-0.139, 0.086] | 0.9091 | [-0.135, 0.104] | 0.9284 |
| big_spread|35-65|no | 516 | 207 | 17 | 0.493 | 0.473 | -0.0780 | [-0.195, 0.045] | 0.5837 | [-0.204, 0.042] | 0.6141 |
| big_spread|35-65|edge | 40 | 31 | 12 | 0.559 | 0.575 | -0.0073 | [-0.312, 0.295] | 1.0000 | [-0.203, 0.222] | 0.9959 |
| big_spread|70-92|yes | 1302 | 260 | 17 | 0.842 | 0.841 | -0.0174 | [-0.056, 0.019] | 0.7691 | [-0.057, 0.026] | 0.8243 |
| big_spread|70-92|no | 1302 | 260 | 17 | 0.176 | 0.159 | -0.1671 | [-0.322, -0.004] | 0.2676 | [-0.375, 0.024] | 0.3761 |
| big_spread|70-92|edge | 79 | 59 | 12 | 0.697 | 0.759 | 0.0667 | [-0.091, 0.217] | 0.7868 | [-0.073, 0.238] | 0.8271 |
| neutral|35-65|yes | 107 | 41 | 11 | 0.489 | 0.439 | -0.1367 | [-0.443, 0.135] | 0.7701 | [-0.427, 0.074] | 0.6282 |
| neutral|35-65|no | 107 | 41 | 11 | 0.524 | 0.561 | 0.0316 | [-0.227, 0.295] | 0.9693 | [-0.159, 0.306] | 0.9542 |
| neutral|70-92|yes | 240 | 60 | 12 | 0.838 | 0.762 | -0.1048 | [-0.214, -0.005] | 0.2567 | [-0.220, -0.030] | 0.1155 |
| neutral|70-92|no | 240 | 60 | 12 | 0.182 | 0.237 | 0.2074 | [-0.245, 0.691] | 0.7812 | [-0.122, 0.742] | 0.6102 |
| pace_high|35-65|yes | 615 | 263 | 17 | 0.508 | 0.525 | -0.0052 | [-0.102, 0.094] | 1.0000 | [-0.084, 0.091] | 1.0000 |
| pace_high|35-65|no | 615 | 263 | 17 | 0.504 | 0.475 | -0.0945 | [-0.193, 0.007] | 0.3250 | [-0.201, -0.018] | 0.1902 |
| pace_high|35-65|edge | 65 | 55 | 17 | 0.552 | 0.462 | -0.1935 | [-0.422, 0.027] | 0.3847 | [-0.446, 0.047] | 0.4530 |
| pace_high|70-92|yes | 1626 | 370 | 17 | 0.841 | 0.838 | -0.0197 | [-0.056, 0.015] | 0.6634 | [-0.049, 0.016] | 0.6450 |
| pace_high|70-92|no | 1626 | 370 | 17 | 0.179 | 0.162 | -0.1620 | [-0.312, 0.000] | 0.2850 | [-0.336, -0.029] | 0.1943 |
| pace_high|70-92|edge | 78 | 56 | 15 | 0.587 | 0.692 | 0.1509 | [-0.015, 0.321] | 0.3460 | [-0.051, 0.330] | 0.5166 |

### 6.1 Maker fill-conditional simulation
- arms matched=26; AS tests=48; shadow dates=['2026-12-08', '2026-12-09', '2026-12-10', '2026-12-11', '2026-12-12', '2026-12-13', '2026-12-16', '2026-12-17', '2026-12-18', '2026-12-21']; maker/AS pass gate requires n_fill>=20
| arm | cluster | n | fill | fill_rate | AS | ROI_fill | 95% CI | q_BH |
|---|---|---|---|---|---|---|---|---|
| all|35-65|yes | gid | 600 | 111 | 0.185 | 0.0356 | 0.1255 | [-0.119, 0.367] | 0.6993 |
| all|35-65|yes | date | 600 | 111 | 0.185 | 0.0356 | 0.1255 | [-0.162, 0.391] | 0.7702 |
| all|35-65|no | gid | 600 | 131 | 0.218 | 0.0233 | -0.0417 | [-0.258, 0.168] | 1.0000 |
| all|35-65|no | date | 600 | 131 | 0.218 | 0.0233 | -0.0417 | [-0.200, 0.238] | 1.0000 |
| all|35-65|edge | gid | 65 | 5 | 0.077 | 0.1077 | -0.0132 | [-1.000, 0.639] | 1.0000 |
| all|35-65|edge | date | 65 | 5 | 0.077 | 0.1077 | -0.0132 | [-1.000, 0.613] | 1.0000 |
| all|70-92|yes | gid | 316 | 34 | 0.108 | 0.0786 | 0.1058 | [-0.047, 0.241] | 0.5331 |
| all|70-92|yes | date | 316 | 34 | 0.108 | 0.0786 | 0.1058 | [0.006, 0.205] | 0.2629 |
| all|70-92|no | gid | 316 | 20 | 0.063 | 0.0538 | 0.0482 | [-0.807, 1.060] | 1.0000 |
| all|70-92|no | date | 316 | 20 | 0.063 | 0.0538 | 0.0482 | [-1.000, 0.871] | 0.9700 |
| nonconf_early|35-65|yes | gid | 539 | 96 | 0.178 | -0.0079 | 0.0073 | [-0.260, 0.271] | 1.0000 |
| nonconf_early|35-65|yes | date | 539 | 96 | 0.178 | -0.0079 | 0.0073 | [-0.306, 0.315] | 1.0000 |
| nonconf_early|35-65|no | gid | 539 | 120 | 0.223 | 0.0204 | 0.0008 | [-0.214, 0.218] | 1.0000 |
| nonconf_early|35-65|no | date | 539 | 120 | 0.223 | 0.0204 | 0.0008 | [-0.145, 0.282] | 1.0000 |
| nonconf_early|35-65|edge | gid | 57 | 5 | 0.088 | 0.0912 | -0.0132 | [-1.000, 0.639] | 1.0000 |
| nonconf_early|35-65|edge | date | 57 | 5 | 0.088 | 0.0912 | -0.0132 | [-1.000, 0.613] | 1.0000 |
| nonconf_early|70-92|yes | gid | 291 | 26 | 0.089 | 0.0455 | 0.0461 | [-0.141, 0.199] | 0.8520 |
| nonconf_early|70-92|yes | date | 291 | 26 | 0.089 | 0.0455 | 0.0461 | [-0.072, 0.172] | 0.8265 |
| nonconf_early|70-92|no | gid | 291 | 20 | 0.069 | 0.0507 | 0.0482 | [-0.798, 1.131] | 1.0000 |
| nonconf_early|70-92|no | date | 291 | 20 | 0.069 | 0.0507 | 0.0482 | [-0.857, 0.814] | 0.9887 |
| conf_game|35-65|yes | gid | 61 | 15 | 0.246 | 0.2623 | 0.8496 | [0.754, 0.974] | 0.0327 |
| conf_game|35-65|yes | date | 61 | 15 | 0.246 | 0.2623 | 0.8496 | [0.754, 0.904] | 0.0327 |
| conf_game|35-65|no | gid | 61 | 11 | 0.180 | 0.0104 | -0.4783 | [-1.000, 0.288] | 1.0000 |
| conf_game|35-65|no | date | 61 | 11 | 0.180 | 0.0104 | -0.4783 | [-0.862, -0.020] | 1.0000 |
| conf_game|70-92|yes | gid | 25 | 8 | 0.320 | 0.1600 | 0.3115 | [0.277, 0.344] | 0.0327 |
| conf_game|70-92|yes | date | 25 | 8 | 0.320 | 0.1600 | 0.3115 | [0.293, 0.337] | 0.0327 |
| conf_game|70-92|no | gid | 25 | 0 | 0.000 | - | - | - | - |
| conf_game|70-92|no | date | 25 | 0 | 0.000 | - | - | - | - |
| big_spread|35-65|yes | gid | 290 | 60 | 0.207 | -0.0098 | 0.0982 | [-0.235, 0.414] | 0.8520 |
| big_spread|35-65|yes | date | 290 | 60 | 0.207 | -0.0098 | 0.0982 | [-0.231, 0.406] | 0.8711 |

## 7. Frozen Evaluator / Blind Recompute
- frozen_evaluator rows=12013 metrics={'n': 12013, 'brier': 0.11780083522150225, 'brier_model': 0.11780083522150225, 'brier_market': 0.11831074669108464, 'brier_skill_vs_market': 0.004309933660665566, 'log_loss': 0.3828379284084094, 'ece_10bin': 0.00807903502350422, 'roi_pre_fee': -0.09694117247343241, 'roi_post_fee': -0.13722369745244462, 'hit_rate': 0.3922417381170399, 'p_value_roi_post_fee_le0': 1.0}
- blind_recompute result=PROMOTE_OK

## 8. Limitations
- F3 real-ask ROI uses KXNCAAMBTOTAL/KXNCAAMBSPREAD settled results in results.jsonl across 17 ET dates (Dec 3-23, 2026); mapped legs after cbb outcome validation; Nov 28-29 excluded.
- Historical F1/F2 gate compares model vs closing-line-centered constant-sigma Student-t B1 (B1_CLOSING_CONST_T) on alt-rung grids because NCAAB local historical real-vig data has main closing lines only, not alt-rung quotes; no synthetic translated_main_fair rows are used.
- NCAAB fs_parlay_legs rows are book_game_contract (ask > fair, real vig); there are zero NCAAB consensus_main / translated_main_fair rows and odds_hist.db has zero NCAAB prop rows. Real-vig main-line ROI diagnostic is not an EDGE claim.
- Closing lines are retrospective provider close evidence (data/cbb README); they are used as pregame line center/controls, not for F3 ROI claims (F3 ROI uses real Kalshi asks).
- F3 team/game mapping uses fuzzy pair/title matching on ET slate date (+/-1 day fallback); kept legs validated by cbb score outcome agreement and inconsistent rows dropped.
- Maker fill-conditional ROI uses FBQ-404 shadow_sim cache (dates 2026-12-08..2026-12-21, 10 ET dates) so only the overlapping F3 subset is fill-simulated; raw shadow_quotes.db not touched; fill-conditional ROI includes adverse selection.
- F3 Dec-2026 is almost entirely early non-conference play, so the F3 sample tests the early non-conference side of the cliff; the mid-season conference side is tested on historical F1/F2/OOS Jan-Mar folds.
- All formal cells (hist scoring, hist dispersion, F3 scoring, F3 dispersion, ROI, maker, tail bust, AS reduction) enter the global BH/Holm multiplicity family; maker ROI and AS reduction pass gating require n_fill>=20 to reject tiny-fill artefacts; many regimes/bands have small n or low fill counts, so CIs are wide.
- Heteroscedastic Student-t models keep mu=0 (centered on closing line) as in FBQ-457 Part A; they model variance/tail shape only, not line direction.

- Script: `fbq471_env_ncaab_conf_vs_nonconf_variance_cliff.py`; Metrics: `fbq471_env_ncaab_conf_vs_nonconf_variance_cliff.json`; Report: `fbq471_env_ncaab_conf_vs_nonconf_variance_cliff.md`; 5-line summary appended to `MASTER_FINDINGS.md`; temp prediction dumps and `fbq471_work/` caches deleted; no SQLite writes/live/API/secrets/git push.
