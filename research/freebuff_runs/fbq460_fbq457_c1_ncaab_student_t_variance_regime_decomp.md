# FBQ-460: FBQ-457 Child #1 — NCAAB Heteroscedastic Student-t Game-Variance Decomposition by Tempo, 3PA-Rate, Foul-Rate & Conference

- **Verdict:** `NO EDGE` | EDGE=False | DEPLOYABLE_FIX=False | F3 coverage gate=True
- **Gates detail:** hist F1=False F2=False matched_spec=False (0 specs); tail bust matched=False (0 specs); |Delta_AS| reduction pass=False (n=0); F3 ROI both-cluster pass=False (both=0, gid-only=0)
- **Multiplicity:** tests=1314 (with p=1298); BH<=0.05=0; Holm<=0.05=0; family BH<=0.05=27
- **F3 coverage:** quote_time_log unique legs=64,984, ET dates=23 (2026-12-03 00:00:00..2026-12-25 00:00:00); results rows=30,799, settled dates=22; Part A NCAAB F3 mapped legs=12,013, games=624; ET slate dates from game_start_utc; Nov 28-29 excluded; real Kalshi asks only; exact ceil taker fee; spread<=0.05.
- **Guardrails:** NCAAB fs_parlay_legs price sources={'book_game_contract': 68286}; price_source counts ncaab translated rows=0, consensus_main rows=0, book_game_contract rows=68286; maker sim run via `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet` (cache rows=9,989, dates=['2026-12-08', '2026-12-09', '2026-12-10', '2026-12-11', '2026-12-12', '2026-12-13', '2026-12-16', '2026-12-17', '2026-12-18', '2026-12-21']); raw shadow_quotes.db not touched; read-only SQLite only; no live/API/secrets/git push.

## 1. Data & Fixed Split
- Read-only inputs: `data/cbb/games.parquet`, `data/cbb/team_box_*.parquet`, `data/cbb/closing_lines.parquet`, `research/freebuff_runs/fs_ncaab_features.parquet`, `fs_parlay_legs.parquet`, `data/odds_hist.db` (`?mode=ro` audit only), Dec-2026 `quote_time_log` + `results.jsonl`, `fbq404_work/shadow_sim.parquet`, `maker_fill_simulator.py`.
- F1: 2023-24 -> 2024-25; F2: 2023-24..2024-25 -> 2025-26; F3: Dec-2026 real Kalshi asks (ET slate dates), Nov 28-29 excluded, zero gid overlap.
- Historical NCAAB games with closing lines: {'2023-24': 5443, '2024-25': 5761, '2025-26': 5703, '2026-27': 2233}; conf flag agreement vs fs_ncaab_features=1.0.
- Real-vig audit: NCAAB `book_game_contract` has ask > fair (vig present); zero `consensus_main` / `translated_main_fair` NCAAB rows; `odds_hist.db` NCAAB rows=0. Real-vig main-line ROI diagnostic: [{'season': '2024-25', 'market': 'spread', 'n': 5762, 'avg_ask': 0.5240240097045898, 'hit_rate': 0.49687608469281497, 'roi_post_fee': -0.08666521276254013, 'ci': [-0.10974053665892387, -0.06293564639754418], 'p_two': 0.0009995002498750624, 'note': 'real-vig book_game_contract main-line YES diagnostic only'}, {'season': '2024-25', 'market': 'total', 'n': 5762, 'avg_ask': 0.5242453217506409, 'hit_rate': 0.5081568899687608, 'roi_post_fee': -0.0663091649145939, 'ci': [-0.08967774129760757, -0.041935772286830576], 'p_two': 0.0009995002498750624, 'note': 'real-vig book_game_contract main-line YES diagnostic only'}, {'season': '2025-26', 'market': 'spread', 'n': 5714, 'avg_ask': 0.5241976976394653, 'hit_rate': 0.4894994749737487, 'roi_post_fee': -0.10051168611338741, 'ci': [-0.12459704425092716, -0.07661374130127085], 'p_two': 0.0009995002498750624, 'note': 'real-vig book_game_contract main-line YES diagnostic only'}, {'season': '2025-26', 'market': 'total', 'n': 5734, 'avg_ask': 0.5240575075149536, 'hit_rate': 0.4998256016742239, 'roi_post_fee': -0.08130004409579343, 'ci': [-0.10549337650470762, -0.058456895513962374], 'p_two': 0.0009995002498750624, 'note': 'real-vig book_game_contract main-line YES diagnostic only'}]

## 2. Driver Groups & t2735u Creative Candidates
- Prior FBQ-457 baseline features: ['pace', 'pace_sd', 'three_pa_rate', 'fta_rate', 'total_sd', 'ot_rate', 'abs_spread', 'spread_mismatch', 'mismatch_x_pace']
- `TEMPO`: ['pace', 'pace_sd', 'pace_mismatch', 'pace_cv', 'pace_product']
- `THREE`: ['three_pa_rate', 'three_pa_allowed', 'three_pa_match', 'three_pa_mismatch', 'three_pa_vol']
- `FOUL_FT`: ['fta_rate', 'fta_allowed', 'fta_match', 'ft_pct', 'fouls_pg', 'fouls_drawn_pg', 'fouls_poss', 'foul_vol', 'fta_vol']
- `CONFERENCE`: ['conf_game', 'nonconf_game', 'conf_unknown', 'conf_x_pace']
- `SITE`: ['neutral', 'rest_diff', 'b2b_any', 'three_in_four_any', 'early_any', 'neutral_x_three']
- `SPREAD_BLOWOUT`: ['abs_spread', 'spread_sq', 'big_spread', 'huge_spread', 'blowout_rate', 'spread_mismatch', 'mismatch_x_pace', 'spread_x_pace', 'blowout_pace_x']
- `T2735U_CREATIVE`: ['close_rate', 'paint_rate', 'fb_rate', 'top_rate', 'lead_changes', 'lead_pct', 'tov_rate', 'ast_rate', 'oreb_pg', 'three_pa_x_pace', 'rest_x_three']
- `MARKET_CONTROL`: ['total_line']
- **t2735u invented candidates tested:** ['pace_mismatch', 'pace_product', 'three_pa_allowed', 'three_pa_match', 'three_pa_mismatch', 'three_pa_vol', 'fta_allowed', 'fta_match', 'fta_vol', 'fouls_drawn_pg', 'foul_vol', 'close_rate', 'paint_rate', 'fb_rate', 'top_rate', 'lead_changes', 'lead_pct', 'tov_rate', 'ast_rate', 'oreb_pg', 'three_pa_x_pace', 'spread_x_pace', 'blowout_pace_x', 'rest_diff', 'b2b_any', 'three_in_four_any', 'early_any', 'conf_x_pace', 'neutral_x_three', 'rest_x_three', 'pace_cv']

## 3. Historical OOS Driver Decomposition (F1/F2, vs closing-line B1 const Student-t)
Model specs include single-driver groups, FBQ-457 prior 9-feature baseline, and FULL union. Negative delta = model better loss.
| spec | mkt | fold | n_train | n_test | sig_mean | df | dBrier_all | q_BH | dLogLoss_all | q_BH |
|---|---|---|---|---|---|---|---|---|---|---|
| PRIOR_FBQ457 | total | F1 | 5443 | 5761 | 14.42 | 7.42 | 0.00001 | 1.0000 | 0.00001 | 1.0000 |
| TEMPO | total | F1 | 5443 | 5761 | 14.26 | 7.41 | -0.00002 | 1.0000 | -0.00009 | 0.9949 |
| THREE | total | F1 | 5443 | 5761 | 14.57 | 7.41 | 0.00001 | 1.0000 | 0.00001 | 1.0000 |
| FOUL_FT | total | F1 | 5443 | 5761 | 14.41 | 7.41 | 0.00001 | 1.0000 | 0.00003 | 1.0000 |
| CONFERENCE | total | F1 | 5443 | 5761 | 14.39 | 7.39 | 0.00004 | 0.2831 | 0.00012 | 0.3530 |
| SITE | total | F1 | 5443 | 5761 | 14.24 | 7.49 | 0.00009 | 0.1697 | 0.00027 | 0.1815 |
| SPREAD_BLOWOUT | total | F1 | 5443 | 5761 | 14.35 | 7.41 | 0.00004 | 0.7069 | 0.00011 | 0.8312 |
| T2735U_CREATIVE | total | F1 | 5443 | 5761 | 14.59 | 7.55 | 0.00002 | 1.0000 | 0.00007 | 1.0000 |
| MARKET_CONTROL | total | F1 | 5443 | 5761 | 14.41 | 7.36 | -0.00006 | 0.6950 | -0.00022 | 0.6029 |
| FULL | total | F1 | 5443 | 5761 | 14.42 | 7.57 | 0.00011 | 0.6636 | 0.00040 | 0.6301 |
| PRIOR_FBQ457 | total | F2 | 11204 | 5703 | 14.27 | 7.50 | 0.00007 | 0.6952 | 0.00019 | 0.7996 |
| TEMPO | total | F2 | 11204 | 5703 | 14.29 | 7.39 | 0.00003 | 0.9793 | 0.00005 | 1.0000 |
| THREE | total | F2 | 11204 | 5703 | 14.32 | 7.39 | 0.00002 | 0.7495 | 0.00008 | 0.7476 |
| FOUL_FT | total | F2 | 11204 | 5703 | 14.30 | 7.42 | 0.00000 | 1.0000 | -0.00002 | 1.0000 |
| CONFERENCE | total | F2 | 11204 | 5703 | 14.24 | 7.39 | 0.00003 | 0.0616 | 0.00009 | 0.0616 |
| SITE | total | F2 | 11204 | 5703 | 14.26 | 7.30 | 0.00001 | 0.5164 | 0.00004 | 0.5125 |
| SPREAD_BLOWOUT | total | F2 | 11204 | 5703 | 14.23 | 7.42 | 0.00006 | 0.2289 | 0.00021 | 0.2289 |
| T2735U_CREATIVE | total | F2 | 11204 | 5703 | 14.46 | 7.60 | -0.00005 | 0.7170 | -0.00015 | 0.7839 |
| MARKET_CONTROL | total | F2 | 11204 | 5703 | 14.50 | 7.36 | -0.00005 | 0.7487 | -0.00018 | 0.7431 |
| FULL | total | F2 | 11204 | 5703 | 14.51 | 7.62 | -0.00001 | 1.0000 | -0.00006 | 1.0000 |
| PRIOR_FBQ457 | spread | F1 | 5443 | 5761 | 9.93 | 7.49 | -0.00001 | 1.0000 | -0.00006 | 1.0000 |
| TEMPO | spread | F1 | 5443 | 5761 | 9.86 | 7.53 | 0.00002 | 0.8312 | 0.00007 | 0.6952 |
| THREE | spread | F1 | 5443 | 5761 | 9.91 | 7.52 | -0.00001 | 1.0000 | -0.00004 | 1.0000 |
| FOUL_FT | spread | F1 | 5443 | 5761 | 9.84 | 7.61 | 0.00010 | 0.1622 | 0.00034 | 0.2048 |
| CONFERENCE | spread | F1 | 5443 | 5761 | 9.89 | 7.28 | -0.00002 | 0.9973 | -0.00008 | 0.9115 |
| SITE | spread | F1 | 5443 | 5761 | 9.89 | 7.54 | 0.00002 | 1.0000 | 0.00008 | 1.0000 |
| SPREAD_BLOWOUT | spread | F1 | 5443 | 5761 | 9.86 | 7.66 | -0.00003 | 0.9086 | -0.00012 | 0.8831 |
| T2735U_CREATIVE | spread | F1 | 5443 | 5761 | 10.02 | 7.65 | 0.00004 | 0.7449 | 0.00015 | 0.6993 |
| MARKET_CONTROL | spread | F1 | 5443 | 5761 | 9.89 | 7.46 | 0.00002 | 0.1697 | 0.00007 | 0.0973 |
| FULL | spread | F1 | 5443 | 5761 | 9.89 | 7.50 | 0.00010 | 0.6018 | 0.00032 | 0.6929 |
| PRIOR_FBQ457 | spread | F2 | 11204 | 5703 | 9.97 | 7.50 | -0.00006 | 0.6682 | -0.00027 | 0.5816 |
| TEMPO | spread | F2 | 11204 | 5703 | 9.93 | 7.65 | -0.00001 | 0.9640 | -0.00004 | 0.9640 |
| THREE | spread | F2 | 11204 | 5703 | 9.96 | 7.55 | -0.00004 | 0.3314 | -0.00016 | 0.3193 |
| FOUL_FT | spread | F2 | 11204 | 5703 | 9.84 | 7.48 | 0.00001 | 1.0000 | 0.00003 | 1.0000 |
| CONFERENCE | spread | F2 | 11204 | 5703 | 9.89 | 7.40 | -0.00002 | 0.5636 | -0.00009 | 0.3530 |
| SITE | spread | F2 | 11204 | 5703 | 9.84 | 7.53 | 0.00006 | 0.3034 | 0.00021 | 0.3530 |
| SPREAD_BLOWOUT | spread | F2 | 11204 | 5703 | 9.91 | 7.55 | -0.00007 | 0.4251 | -0.00023 | 0.5543 |
| T2735U_CREATIVE | spread | F2 | 11204 | 5703 | 9.89 | 7.56 | -0.00004 | 0.1982 | -0.00018 | 0.1815 |
| MARKET_CONTROL | spread | F2 | 11204 | 5703 | 9.93 | 7.43 | -0.00005 | 0.0616 | -0.00020 | 0.0616 |
| FULL | spread | F2 | 11204 | 5703 | 9.93 | 7.70 | -0.00006 | 0.7707 | -0.00023 | 0.7495 |
Driver ranking by mean F1/F2 OOS log-loss delta (negative = better than B1 const):
| spec | mkt | dBrier_F1 | dBrier_F2 | dLogLoss_F1 | dLogLoss_F2 | folds_improved |
|---|---|---|---|---|---|---|
| MARKET_CONTROL | total | -0.00006 | -0.00005 | -0.00022 | -0.00018 | 2 |
| SPREAD_BLOWOUT | spread | -0.00003 | -0.00007 | -0.00012 | -0.00023 | 2 |
| PRIOR_FBQ457 | spread | -0.00001 | -0.00006 | -0.00006 | -0.00027 | 2 |
| THREE | spread | -0.00001 | -0.00004 | -0.00004 | -0.00016 | 2 |
| CONFERENCE | spread | -0.00002 | -0.00002 | -0.00008 | -0.00009 | 2 |
| MARKET_CONTROL | spread | 0.00002 | -0.00005 | 0.00007 | -0.00020 | 1 |
| T2735U_CREATIVE | total | 0.00002 | -0.00005 | 0.00007 | -0.00015 | 1 |
| T2735U_CREATIVE | spread | 0.00004 | -0.00004 | 0.00015 | -0.00018 | 1 |
| TEMPO | total | -0.00002 | 0.00003 | -0.00009 | 0.00005 | 1 |
| FOUL_FT | total | 0.00001 | 0.00000 | 0.00003 | -0.00002 | 0 |
| TEMPO | spread | 0.00002 | -0.00001 | 0.00007 | -0.00004 | 1 |
| FULL | spread | 0.00010 | -0.00006 | 0.00032 | -0.00023 | 1 |
| THREE | total | 0.00001 | 0.00002 | 0.00001 | 0.00008 | 0 |
| PRIOR_FBQ457 | total | 0.00001 | 0.00007 | 0.00001 | 0.00019 | 0 |
| CONFERENCE | total | 0.00004 | 0.00003 | 0.00012 | 0.00009 | 0 |
| SITE | spread | 0.00002 | 0.00006 | 0.00008 | 0.00021 | 0 |
| SITE | total | 0.00009 | 0.00001 | 0.00027 | 0.00004 | 0 |
| SPREAD_BLOWOUT | total | 0.00004 | 0.00006 | 0.00011 | 0.00021 | 0 |
| FULL | total | 0.00011 | -0.00001 | 0.00040 | -0.00006 | 1 |
| FOUL_FT | spread | 0.00010 | 0.00001 | 0.00034 | 0.00003 | 0 |
- Significant improving hist tests (any cell, BH q<=0.05, CI upper<0): 0
- Family-level BH q<=0.05 tests: 27 (examples): HIST|CONFERENCE|total|F2|logloss|all|gid; HIST|FOUL_FT|spread|F1|logloss|all|date; HIST|MARKET_CONTROL|spread|F1|logloss|all|date; TAIL|SPREAD_BLOWOUT|spread|F2|bust|p>=0.80|gid; HIST|MARKET_CONTROL|spread|F2|logloss|all|gid; HIST|MARKET_CONTROL|spread|F2|logloss|all|date; MAKER|all|70-92|yes|bid1c|date; MAKER|alt|70-92|yes|bid1c|date

## 4. F3 Real-Ask Scoring & Rung Diagnostics (15+ ET dates, real Kalshi asks)
- Mapping: {"n_gids": 646, "n_mapped": 646, "match_score_min_kept": 1.3, "outcome_agreement_all": 0.9982549443244142, "outcome_agreement_total": 0.9989278603155154, "outcome_agreement_spread": 0.9974568574023615, "n_legs_kept": 12013, "n_dates": 17, "n_games": 625}
| series | legs | games | dates | alt | sig_FULL | sig_B1 | sig_mkt | real_sd | mean_mid | p_FULL | yes_rate |
|---|---|---|---|---|---|---|---|---|---|---|---|
| KXNCAAMBTOTAL | 6522 | 624 | 17 | 6426 | 14.22 | 14.38 | 16.17 | 16.77 | 0.519 | 0.518 | 0.513 |
| KXNCAAMBSPREAD | 5491 | 625 | 17 | 5285 | 10.11 | 9.83 | 11.59 | 11.22 | 0.249 | 0.240 | 0.249 |
- F3 significant improving scoring tests (vs B1 const or real Kalshi mid): 0 (see JSON `tests`).

## 5. F3 Real-Ask Taker ROI Arms (35-65c vs 70-92c; exact ceil 0.07 fee; spread<=0.05)
Top taker arms by ROI (gid) plus FBQ-457 reproduction arms (alt / all rungs):
| arm | n | games | dates | avg_px | hit | ROI | CI_gid | CI_date | p_gid | q_BH |
|---|---|---|---|---|---|---|---|---|---|---|
| pace_mismatch_high|70-92|edge | 53 | 35 | 12 | 0.544 | 0.736 | +31.8458% | [+4.62%, +68.35%] | [+1.01%, +52.18%] | 0.0200 | 0.2569 |
| three_vol_high|70-92|edge | 53 | 36 | 11 | 0.568 | 0.717 | +23.0172% | [-3.06%, +55.59%] | [+6.51%, +48.45%] | 0.0770 | 0.5020 |
| neutral|70-92|no | 240 | 60 | 12 | 0.182 | 0.237 | +20.7371% | [-22.82%, +70.09%] | [-12.01%, +72.66%] | 0.3638 | 0.9278 |
| conf_game|35-65|yes | 183 | 85 | 15 | 0.517 | 0.628 | +17.0245% | [-1.35%, +32.71%] | [+0.59%, +36.19%] | 0.0670 | 0.4648 |
| short_rest|70-92|no | 52 | 11 | 7 | 0.172 | 0.212 | +13.2853% | [-66.95%, +117.40%] | [-61.54%, +139.04%] | 0.8146 | 1.0000 |
| ft_vol_high|70-92|edge | 85 | 54 | 12 | 0.681 | 0.765 | +9.8158% | [-8.68%, +28.70%] | [-7.83%, +23.81%] | 0.3128 | 0.8695 |
| short_rest|35-65|yes | 23 | 10 | 7 | 0.535 | 0.609 | +9.7179% | [-54.29%, +59.54%] | [-40.90%, +62.91%] | 0.7756 | 1.0000 |
| paint_high|70-92|edge | 53 | 38 | 11 | 0.691 | 0.755 | +7.0377% | [-13.12%, +29.57%] | [-15.60%, +30.45%] | 0.5137 | 1.0000 |
| fastbreak_high|70-92|edge | 84 | 53 | 12 | 0.676 | 0.726 | +5.1180% | [-12.11%, +22.28%] | [-10.52%, +22.03%] | 0.5347 | 1.0000 |
| three_vol_high|35-65|yes | 452 | 188 | 17 | 0.515 | 0.553 | +3.4597% | [-8.54%, +15.55%] | [-8.89%, +16.60%] | 0.5837 | 1.0000 |
| three_mismatch_high|70-92|edge | 63 | 37 | 11 | 0.722 | 0.762 | +3.4483% | [-20.31%, +30.62%] | [-20.70%, +24.53%] | 0.8006 | 1.0000 |
| close_rate_high|70-92|edge | 29 | 18 | 9 | 0.687 | 0.724 | +3.3465% | [-29.65%, +56.58%] | [-35.68%, +43.89%] | 0.9245 | 1.0000 |
| neutral|35-65|no | 107 | 41 | 11 | 0.524 | 0.561 | +3.1637% | [-22.80%, +30.06%] | [-16.35%, +31.85%] | 0.7946 | 1.0000 |
| tempo_high|70-92|edge | 98 | 63 | 14 | 0.661 | 0.694 | +2.7967% | [-12.58%, +20.34%] | [-13.97%, +18.32%] | 0.6997 | 1.0000 |
| all|70-92|edge | 167 | 105 | 15 | 0.679 | 0.713 | +2.7102% | [-10.06%, +16.11%] | [-10.86%, +15.47%] | 0.6477 | 1.0000 |
| alt|70-92|edge | 167 | 105 | 15 | 0.679 | 0.713 | +2.7102% | [-10.61%, +15.02%] | [-10.81%, +15.41%] | 0.6667 | 1.0000 |
| nonconf_game|70-92|edge | 156 | 96 | 13 | 0.704 | 0.737 | +2.5047% | [-10.52%, +16.71%] | [-10.88%, +15.12%] | 0.6857 | 1.0000 |
| fastbreak_high|35-65|yes | 489 | 198 | 17 | 0.514 | 0.546 | +2.2518% | [-9.83%, +14.01%] | [-5.58%, +9.77%] | 0.6927 | 1.0000 |
| pace_cv_high|70-92|edge | 70 | 44 | 13 | 0.671 | 0.700 | +2.1472% | [-14.55%, +19.52%] | [-29.87%, +23.86%] | 0.7726 | 1.0000 |
| paint_high|35-65|yes | 265 | 127 | 17 | 0.509 | 0.540 | +2.0044% | [-13.27%, +16.55%] | [-10.53%, +14.59%] | 0.7696 | 1.0000 |
| alt|35-65|yes | 825 | 462 | 17 | 0.521 | 0.528 | -2.3341% | [-9.38%, +5.08%] | [-7.63%, +4.19%] | 0.5177 | 1.0000 |
| all|35-65|yes | 1126 | 470 | 17 | 0.516 | 0.521 | -2.8033% | [-10.11%, +4.62%] | [-8.41%, +3.90%] | 0.4658 | 1.0000 |
| alt|70-92|yes | 2741 | 627 | 17 | 0.841 | 0.830 | -2.9511% | [-5.85%, -0.25%] | [-5.19%, +0.27%] | 0.0250 | 0.2870 |
| all|70-92|no | 2741 | 627 | 17 | 0.178 | 0.170 | -11.8676% | [-23.77%, +0.45%] | [-26.80%, -2.22%] | 0.0610 | 0.4397 |
| alt|70-92|no | 2741 | 627 | 17 | 0.178 | 0.170 | -11.8676% | [-23.62%, +0.21%] | [-26.09%, -1.96%] | 0.0540 | 0.4073 |
- Formal F3 taker ROI arms=125 (full list in JSON `tests`).

## 6. Maker Fill-Conditional Sim (FBQ-404 shadow_sim cache; strict ask_crosses_bid_pretip)
- maker_fill_simulator.standardize_shadow_cache + cell_stats on fbq404_work/shadow_sim.parquet; strict min ask <= L at bid and bid+1c; B=2000 gid/date bootstrap; maker fee 0.0175 ceil. shadow dates=['2026-12-08', '2026-12-09', '2026-12-10', '2026-12-11', '2026-12-12', '2026-12-13', '2026-12-16', '2026-12-17', '2026-12-18', '2026-12-21']; matched arms=98
Top maker cells by fill-conditional ROI (bid-1c gid rows) plus FBQ-457 reproduction arms:
| arm | variant | n | fills | fill_rate | y_all | y_fill | adv_vs_all | ROI_fill | CI_gid | p | q_BH |
|---|---|---|---|---|---|---|---|---|---|---|---|
| close_rate_high|70-92|no | bid1c | 29 | 6 | 0.2069 | 0.345 | 0.667 | 0.3218 | +257.1429% | [+35.14%, +552.17%] | 0.0260 | 0.2884 |
| close_rate_high|70-92|no | bid | 29 | 3 | 0.1034 | 0.345 | 0.667 | 0.3218 | +194.1176% | [-100.00%, +525.00%] | 0.1605 | 0.7009 |
| pace_cv_high|70-92|no | bid | 127 | 9 | 0.0709 | 0.197 | 0.444 | 0.2476 | +103.0457% | [-100.00%, +276.01%] | 0.2910 | 0.8394 |
| lead_changes_high|70-92|no | bid1c | 43 | 8 | 0.1860 | 0.209 | 0.375 | 0.1657 | +89.8734% | [-100.00%, +337.51%] | 0.3868 | 0.9509 |
| conf_game|35-65|yes | bid | 61 | 15 | 0.2459 | 0.738 | 1.000 | 0.2623 | +84.9568% | [+75.44%, +96.08%] | 0.0010 | 0.0616 |
| pace_mismatch_high|35-65|edge | bid1c | 23 | 1 | 0.0435 | 0.565 | 1.000 | 0.4348 | +75.4386% | [+75.44%, +75.44%] | 0.0016 | 0.0671 |
| three_vol_high|35-65|edge | bid1c | 31 | 1 | 0.0323 | 0.548 | 1.000 | 0.4516 | +75.4386% | [+75.44%, +75.44%] | 0.0015 | 0.0671 |
| foul_high|70-92|no | bid | 155 | 12 | 0.0774 | 0.277 | 0.417 | 0.1392 | +70.6485% | [-65.52%, +222.58%] | 0.3608 | 0.9256 |
| three_mismatch_high|35-65|edge | bid1c | 26 | 3 | 0.1154 | 0.615 | 1.000 | 0.3846 | +67.5978% | [+63.93%, +75.44%] | 0.0010 | 0.0616 |
| neutral|35-65|no | bid1c | 47 | 12 | 0.2553 | 0.574 | 0.833 | 0.2589 | +64.2036% | [+10.13%, +102.90%] | 0.0290 | 0.3034 |
| three_mismatch_high|35-65|edge | bid | 26 | 2 | 0.0769 | 0.615 | 1.000 | 0.3846 | +63.9344% | [+63.93%, +63.93%] | 0.0011 | 0.0616 |
| conf_game|35-65|yes | bid1c | 61 | 21 | 0.3443 | 0.738 | 0.905 | 0.1671 | +63.5112% | [+22.59%, +84.11%] | 0.0100 | 0.1936 |
| huge_spread|70-92|no | bid | 182 | 11 | 0.0604 | 0.181 | 0.364 | 0.1823 | +58.7302% | [-100.00%, +234.73%] | 0.5167 | 1.0000 |
| neutral|35-65|no | bid | 47 | 9 | 0.1915 | 0.574 | 0.778 | 0.2033 | +57.6577% | [-24.09%, +110.54%] | 0.1350 | 0.6682 |
| three_mismatch_high|35-65|no | bid | 191 | 41 | 0.2147 | 0.445 | 0.683 | 0.2379 | +36.7187% | [+2.26%, +70.49%] | 0.0420 | 0.3657 |
| pace_cv_high|70-92|no | bid1c | 127 | 34 | 0.2677 | 0.197 | 0.294 | 0.0973 | +34.5895% | [-33.17%, +115.73%] | 0.3748 | 0.9401 |
| alt|35-65|yes | bid | 428 | 62 | 0.1449 | 0.556 | 0.694 | 0.1375 | +33.0034% | [+7.38%, +57.68%] | 0.0170 | 0.2372 |
| three_mismatch_high|70-92|no | bid | 127 | 10 | 0.0787 | 0.189 | 0.300 | 0.1110 | +32.7434% | [-100.00%, +204.63%] | 0.7736 | 1.0000 |
| tempo_high|70-92|no | bid | 184 | 13 | 0.0707 | 0.185 | 0.308 | 0.1229 | +32.0132% | [-100.00%, +183.02%] | 0.6947 | 1.0000 |
| conf_game|70-92|yes | bid | 25 | 8 | 0.3200 | 0.840 | 1.000 | 0.1600 | +31.1475% | [+27.66%, +34.36%] | 0.0010 | 0.0616 |
| alt|35-65|yes | bid1c | 428 | 103 | 0.2407 | 0.556 | 0.631 | 0.0750 | +21.4046% | [+0.14%, +41.56%] | 0.0490 | 0.4021 |
| all|35-65|yes | bid | 600 | 111 | 0.1850 | 0.550 | 0.586 | 0.0356 | +12.5541% | [-12.85%, +35.99%] | 0.3158 | 0.8722 |
| all|35-65|yes | bid1c | 600 | 162 | 0.2700 | 0.550 | 0.574 | 0.0241 | +10.5695% | [-9.87%, +30.19%] | 0.3108 | 0.8658 |
| all|70-92|no | bid | 316 | 20 | 0.0633 | 0.196 | 0.250 | 0.0538 | +4.8218% | [-81.38%, +115.83%] | 0.9645 | 1.0000 |
| all|70-92|no | bid1c | 316 | 72 | 0.2278 | 0.196 | 0.208 | 0.0121 | -4.9430% | [-46.56%, +42.29%] | 1.0000 | 1.0000 |

## 7. Tail Bust & Adverse-Selection Reduction Tests
| id | n | delta_bust | CI | p | q_BH |
|---|---|---|---|---|---|
| TAIL|SPREAD_BLOWOUT|total|F1|bust|p>=0.80|gid | 46290 | 0.00073 | [0.00025, 0.00127] | 0.0050 | 0.1442 |
| TAIL|PRIOR_FBQ457|total|F2|bust|p>=0.80|gid | 46047 | 0.00166 | [0.00063, 0.00272] | 0.0040 | 0.1207 |
| TAIL|SPREAD_BLOWOUT|total|F2|bust|p>=0.80|gid | 45792 | 0.00062 | [0.00018, 0.00111] | 0.0070 | 0.1697 |
| TAIL|FOUL_FT|spread|F1|bust|p>=0.80|gid | 46207 | 0.00052 | [0.00015, 0.00093] | 0.0060 | 0.1622 |
| TAIL|FULL|spread|F1|bust|p>=0.80|gid | 46335 | 0.00134 | [0.00039, 0.00229] | 0.0080 | 0.1815 |
| TAIL|PRIOR_FBQ457|spread|F2|bust|p>=0.80|gid | 45529 | -0.00070 | [-0.00125, -0.00018] | 0.0090 | 0.1815 |
| TAIL|SPREAD_BLOWOUT|spread|F2|bust|p>=0.80|gid | 45458 | -0.00101 | [-0.00151, -0.00052] | 0.0010 | 0.0616 |
| id | n | AS_arm | AS_base | |AS|_diff | CI | p | q_BH |
|---|---|---|---|---|---|---|---|
| AS|tempo_high|35-65|edge|gid | 39 | -0.3846 | 0.0356 | 0.3490 | [0.1441, 0.5190] | 0.0016 | 0.0671 |
| AS|tempo_high|35-65|edge|date | 39 | -0.3846 | 0.0356 | 0.3490 | [0.1187, 0.4363] | 0.0031 | 0.0976 |
| AS|three_mismatch_high|35-65|no|date | 191 | 0.2379 | 0.0356 | 0.2023 | [0.0869, 0.2569] | 0.0020 | 0.0683 |
| AS|three_mismatch_high|35-65|edge|gid | 26 | 0.3846 | 0.0356 | 0.3490 | [0.1155, 0.5540] | 0.0023 | 0.0759 |
| AS|three_mismatch_high|35-65|edge|date | 26 | 0.3846 | 0.0356 | 0.3490 | [0.2021, 0.5161] | 0.0015 | 0.0671 |
| AS|conf_game|35-65|yes|gid | 61 | 0.2623 | 0.0356 | 0.2267 | [0.0470, 0.3930] | 0.0071 | 0.1697 |
| AS|fastbreak_high|35-65|edge|date | 26 | -0.3462 | 0.0356 | 0.3106 | [0.0933, 0.4835] | 0.0090 | 0.1815 |
| AS|lead_changes_high|70-92|no|date | 43 | -0.2093 | 0.0538 | 0.1555 | [0.0360, 0.3368] | 0.0091 | 0.1815 |

## 8. Frozen Evaluator / Blind Recompute & Limitations
- Frozen evaluator variant: F3_NCAAB_FULL_YES_all; metrics={"n": 12013, "brier": 0.11783940335033664, "brier_model": 0.11783940335033664, "brier_market": 0.11831074669108464, "brier_skill_vs_market": 0.003983943588647065, "log_loss": 0.3830285207182028, "ece_10bin": 0.006997678375359559, "roi_pre_fee": -0.09694117247343244, "roi_post_fee": -0.13722369745244462, "hit_rate": 0.3922417381170399, "p_value_roi_post_fee_le0": 1.0}
- blind_recompute={"result": "PROMOTE_OK", "tol": 0.01, "n_recomputed": 12013, "split": {"status": "CLEAN", "checks": ["dates parseable (2026-12-03 .. 2026-12-23)"]}, "comparisons": [{"claim_path": "n", "metric": "n", "claimed_raw": 12013, "claimed": 12013.0, "units": "count", "recomputed": 12013, "diff": 0.0, "status": "MATCH"}, {"claim_path": "brier", "metric": "brier", "claimed_raw": 0.11783940335033664, "claimed": 0.11783940335033664, "units": "fraction", "recomputed": 0.11783940335033664, "diff": 0.0, "status": "MATCH"}, {"claim_path": "log_loss", "metric": "log_loss", "claimed_raw": 0.3830285207182028, "c
- **Why it missed:** All p-valued formal tests fail global BH q<=0.05 (best global q about 0.0596 on near-zero loss deltas); the expanded variance drivers change OOS Brier/log-loss only by about 1e-4 to 4e-4 and no matched F1+F2 spec beats the closing-line B1 constant Student-t; F3 real-ask taker ROI is negative or insignificant after multiplicity; positive maker fill cells are low-fill/low-n and fail both-cluster BH q<=0.05; the FBQ-457 alt convex maker pass does not survive the stricter global family and both-cluster requirement (as SLQ-048 also flagged).
- **Next hypothesis:** Test market-anchored variance calibration (log sigma scaling with closing total line and market-implied dispersion from real Kalshi rung spreads) and pre-register a forward shadow-fill maker test in the high pace-mismatch / 3PA style-mismatch cells over 20+ ET dates instead of the retrospective 10-date cache.
- F3 real-ask ROI uses KXNCAAMBTOTAL/KXNCAAMBSPREAD settled results in results.jsonl across 17 ET dates (Dec 3-23, 2026); 12,013 mapped legs after cbb outcome validation; Nov 28-29 excluded.
- Historical F1/F2 gate compares model vs closing-line-centered constant-sigma Student-t B1 (B1_CLOSING_CONST_T) on alt-rung grids because NCAAB local historical real-vig data has main closing lines only, not alt-rung quotes; no synthetic translated_main_fair rows are used.
- NCAAB fs_parlay_legs rows are book_game_contract (ask > fair, real vig); there are zero NCAAB consensus_main / translated_main_fair rows and odds_hist.db has zero NCAAB prop rows. Real-vig main-line ROI diagnostic is not an EDGE claim.
- Closing lines are retrospective provider close evidence (data/cbb README); they are used as pregame line center/controls, not for F3 ROI claims (F3 ROI uses real Kalshi asks).
- F3 team/game mapping uses fuzzy pair/title matching on ET slate date (+/-1 day fallback); kept legs validated by cbb score outcome agreement and inconsistent rows dropped.
- Maker fill-conditional ROI uses FBQ-404 shadow_sim cache (dates 2026-12-08..2026-12-21, 10 ET dates) so only the overlapping F3 subset is fill-simulated; raw shadow_quotes.db not touched; fill-conditional ROI includes adverse selection.
- All formal cells (hist scoring, F3 scoring, ROI, maker, tail bust, AS reduction) enter the global BH/Holm multiplicity family; many regimes/bands have small n or low fill counts, so CIs are wide.
- Heteroscedastic Student-t models keep mu=0 (centered on closing line) as in FBQ-457 Part A; they model variance/tail shape only, not line direction.

## 9. Artifacts
- Script: `fbq460_fbq457_c1_ncaab_student_t_variance_regime_decomp.py`; Metrics: `fbq460_fbq457_c1_ncaab_student_t_variance_regime_decomp.json`; Report: `fbq460_fbq457_c1_ncaab_student_t_variance_regime_decomp.md`; 5-line summary appended to `MASTER_FINDINGS.md`; temp prediction dumps and `fbq460_work/` caches deleted; no SQLite writes/live/API/secrets/git push.
