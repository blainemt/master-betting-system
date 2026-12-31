# FBQ-972: Which model residuals decay from open to close? A decay classifier to choose entry timing per signal

Run date: 2026-12-30. Research only: no bets, no orders/trading APIs, no DB writes, no secrets, no live edits, no git commit/push. All new files are inside `research/freebuff_runs/`.

**Verdict: NO EDGE** (`EDGE=False`, `DEPLOYABLE_FIX=False`; confidence: moderate).

## 0. Bottom line (strongest counterargument first)

1. **Strongest counterargument:** The market may already price each signal at open, and the exact taker fee plus spread may exceed any remaining timing advantage.

2. **Primary timing test P1 (preregistered, `F1_nhl_b2b_sog_under`):** D = mean(residual open - residual close) = -0.0036 (game CI [-0.0076, +0.0011], ET-date CI [-0.0075, +0.0009]; p game/date = 0.937/0.945) on n=149 player-markets over 20 games and 20 ET dates. Positive D means the residual decays toward zero from open to close. Residual open 0.0792, close 0.0827; share removed open-to-close = -0.045 (game CI -0.194 to 0.037).

3. **Decay classifier P2 walk-forward OOS ROI:** n=312 bets, 53 ET dates, 71 games; chosen-open fraction 0.740; fee-adjusted ROI -0.14% (game CI [-10.99%, +10.81%], date CI [-11.84%, +12.64%]; p game 0.510). Always-open ROI -0.29%; always-close ROI +0.31%.

4. **Why it missed:** Fee-adjusted OOS ROI at real-vig/Kalshi asks does not pass the gate: positive ROI with both game- and ET-date-clustered 95% CI lower bounds > 0, BH/Holm q<=0.05, n>=50 over >=15 dates, consistent fold direction, and beating B1_market_close and Kalshi mid on Brier and log-loss are required. At least one of these fails. The NHL B2B SOG under residual is already present at open and does not decay toward close.

5. **Next branches:** (i) Extend opening-snapshot coverage backward to 2023-24/2024-25 with real-vig multi-book quotes and Kalshi asks so the season walk-forward has multiple full OOS folds. (ii) Build a higher-frequency late-info feed (lineups, injuries, goalie/starting-five news) timestamped before open/mid/close and test whether late-info residuals decay more than scheduled-info residuals.

## 1. Data verification and guardrails

| Input | Verified content / use |
|---|---|
| `research/feature_mart/prop_lines/` | NBA events 98, NHL 100, NFL 99 triple-snapshot pregame events; matched same-line panel n=3424 rows, 296 events, 178 ET dates; by season {'2024-25': 703, '2025-26': 2417, '2026-27': 304} |
| Outcomes | NBA fs matched 0.9555802332037757; NHL fs matched 0.9714779602420052; NFL fs matched 0.9182785299806576 |
| PBP/local feature tables | NHL pbp prior-5 coverage 0.971; NBA Q1 foul prior-5 coverage 0.953; NFL PBP feature coverage {'f_route': 0.9182785299806576, 'f_target_share': 0.9182785299806576, 'f_snap': 0.9182785299806576} |
| Guardrails | translated_main_fair rows used = 0; real-vig consensus/book quotes; exact ceil fee; spread<=0.05 for ROI; DNP/void/pushes excluded; UTC->America/New_York ET slate dates; strict season walk-forward; no fit on Nov 28-29; no maker claim; no SQLite opened |

## 2. Residual decay by family (same-line, nbooks>=2 open+close)

| Family | n | games | dates | resid open | resid close | D (open-close) | CI game | CI date | p game/date | share removed | share CI game |
|---|---|---|---|---|---|---|---|---|---|---|---|
| F1_nhl_b2b_sog_under | 149 | 20 | 20 | 0.0792 | 0.0827 | -0.0036 | [-0.0076, +0.0011] | [-0.0075, +0.0009] | 0.937/0.945 | -0.045 | [-0.1937, +0.0371] |
| F2_nhl_role_D_sog_under | 117 | 51 | 50 | -0.0067 | -0.0068 | 0.0002 | [-0.0035, +0.0038] | [-0.0034, +0.0045] | 0.500/0.477 | -0.024 | [-0.5899, +0.4692] |
| F3_nhl_pp_low_sog_under | 245 | 52 | 51 | 0.0034 | 0.0042 | -0.0008 | [-0.0037, +0.0024] | [-0.0042, +0.0027] | 0.695/0.681 | -0.247 | [-0.8285, +0.6879] |
| F5_nba_b2b_under | 66 | 16 | 16 | 0.1138 | 0.1110 | 0.0028 | [-0.0039, +0.0122] | [-0.0042, +0.0134] | 0.265/0.234 | 0.025 | [-0.1320, +0.2558] |
| F6_nba_form_over | 15 | 12 | 12 | 0.1671 | 0.1622 | 0.0049 | [-0.0087, +0.0161] | [-0.0086, +0.0154] | 0.206/0.205 | 0.029 | [-0.2059, +0.5625] |
| F7_nba_foul_env_over | 215 | 54 | 54 | -0.0289 | -0.0295 | 0.0006 | [-0.0027, +0.0039] | [-0.0027, +0.0039] | 0.384/0.345 | -0.020 | [-0.3457, +0.4082] |
| F8_nfl_late_season_under | 315 | 29 | 14 | 0.0454 | 0.0464 | -0.0011 | [-0.0037, +0.0016] | [-0.0041, +0.0012] | 0.782/0.810 | -0.023 | [-0.3346, +0.3072] |

Season-by-season decay cells are in the JSON (`family_decay_by_season`) and open/mid/close levels below. `F4_nhl_b2b_points_under` had 0 matched open+close same-line rows in the triple-snapshot NHL panel (the matched NHL triple panel contains player_shots_on_goal only) and is reported as insufficient data rather than substituted.

### Open/mid/close residual levels by family and season

| Family | Season | n | n dates | open p | open resid | mid p | mid resid | close p | close resid |
|---|---|---|---|---|---|---|---|---|---|
| F1_nhl_b2b_sog_under | 2024-25 | 16 | 3 | 0.5001 | -0.1876 | 0.4986 | -0.1861 | 0.5021 | -0.1896 |
| F1_nhl_b2b_sog_under | 2025-26 | 121 | 15 | 0.4884 | 0.0984 | 0.4874 | 0.0993 | 0.4831 | 0.1037 |
| F1_nhl_b2b_sog_under | 2026-27 | 12 | 2 | 0.5090 | 0.2410 | 0.5140 | 0.2360 | 0.5156 | 0.2344 |
| F2_nhl_role_D_sog_under | 2024-25 | 25 | 12 | 0.5104 | -0.0304 | 0.5086 | -0.0286 | 0.5084 | -0.0284 |
| F2_nhl_role_D_sog_under | 2025-26 | 81 | 34 | 0.4905 | -0.0090 | 0.4910 | -0.0095 | 0.4886 | -0.0071 |
| F2_nhl_role_D_sog_under | 2026-27 | 11 | 4 | 0.4809 | 0.0646 | 0.4870 | 0.0130 | 0.5011 | 0.0444 |
| F3_nhl_pp_low_sog_under | 2024-25 | 57 | 13 | 0.4980 | 0.0635 | 0.4974 | 0.0640 | 0.4952 | 0.0662 |
| F3_nhl_pp_low_sog_under | 2025-26 | 157 | 34 | 0.4853 | -0.0140 | 0.4845 | -0.0165 | 0.4821 | -0.0107 |
| F3_nhl_pp_low_sog_under | 2026-27 | 31 | 4 | 0.4706 | -0.0190 | 0.4819 | -0.0486 | 0.4858 | -0.0342 |
| F5_nba_b2b_under | 2024-25 | 8 | 4 | 0.4825 | 0.1425 | 0.4851 | 0.2292 | 0.4969 | 0.1281 |
| F5_nba_b2b_under | 2025-26 | 58 | 12 | 0.5108 | 0.1099 | 0.5099 | 0.0863 | 0.5120 | 0.1087 |
| F6_nba_form_over | 2024-25 | 2 | 1 | - | - | - | - | - | - |
| F6_nba_form_over | 2025-26 | 13 | 11 | 0.4979 | 0.2713 | 0.5007 | 0.2266 | 0.5026 | 0.2667 |
| F7_nba_foul_env_over | 2024-25 | 69 | 21 | 0.5005 | -0.0078 | 0.4996 | -0.0087 | 0.5004 | -0.0076 |
| F7_nba_foul_env_over | 2025-26 | 146 | 33 | 0.4978 | -0.0389 | 0.4993 | -0.0326 | 0.4987 | -0.0398 |
| F8_nfl_late_season_under | 2024-25 | 21 | 2 | 0.4999 | 0.1191 | 0.4986 | 0.1014 | 0.4886 | 0.1305 |
| F8_nfl_late_season_under | 2025-26 | 294 | 12 | 0.5075 | 0.0401 | 0.5071 | 0.0436 | 0.5072 | 0.0404 |

## 3. Walk-forward decay classifier (P2)

- OOS n=312, dates=53, games=71. Folds: {'2024-25': {'train_n': 0, 'test_n': 51, 'skipped': True, 'reason': 'no_prior_open_snapshots_train'}, '2025-26': {'train_n': 51, 'test_n': 293, 'train_seasons': ['2024-25'], 'train_dates': 26, 'test_dates': 50, 'timing_fit_success': True, 'outcome_fit_success': True, 'mean_early_better_train': 0.5098039215686274}, '2026-27': {'train_n': 344, 'test_n': 19, 'train_seasons': ['2024-25', '2025-26'], 'train_dates': 76, 'test_dates': 3, 'timing_fit_success': True, 'outcome_fit_success': True, 'mean_early_better_train': 0.4563953488372093}}
- No 2023-24 opening snapshots exist, so the 2024-25 OOS fold has no prior-season training data and is skipped (INCONCLUSIVE_NO_PRIOR_TRAIN); 2025-26 trains on 2024-25; 2026-27 (NHL only) trains on 2024-25+2025-26.

| Cell | n | dates | ROI | CI game | CI date | p game/date | chosen open |
|---|---|---|---|---|---|---|---|
| pooled | 312 | 53 | -0.14% | [-10.99%, +10.81%] | [-11.84%, +12.64%] | 0.510/0.522 | 0.740 |
| fold_2025-26 | 293 | 50 | +0.03% | [-10.61%, +10.43%] | [-11.36%, +12.27%] | 0.508/0.513 | 0.778 |
| fold_2026-27 | 19 | 3 | -2.74% | [-69.33%, +53.36%] | [-31.19%, +78.80%] | 0.515/0.615 | 0.158 |
| family_F1_nhl_b2b_sog_under | 19 | 10 | +16.04% | [-10.47%, +41.42%] | [-11.65%, +43.78%] | 0.116/0.119 | 0.737 |
| family_F2_nhl_role_D_sog_under | 11 | 8 | +21.82% | [-33.99%, +78.14%] | [-32.81%, +77.82%] | 0.211/0.209 | 0.636 |
| family_F3_nhl_pp_low_sog_under | 21 | 12 | -25.32% | [-65.58%, +23.92%] | [-52.58%, +13.59%] | 0.848/0.921 | 0.476 |
| family_F5_nba_b2b_under | 16 | 9 | +2.99% | [-31.65%, +40.36%] | [-30.78%, +43.89%] | 0.430/0.437 | 0.750 |
| family_F6_nba_form_over | 5 | 5 | +44.81% | [-29.13%, +86.10%] | [-29.46%, +86.10%] | 0.058/0.069 | 0.800 |
| family_F7_nba_foul_env_over | 51 | 22 | -1.25% | [-26.87%, +21.54%] | [-26.85%, +22.34%] | 0.522/0.557 | 0.667 |
| family_F8_nfl_late_season_under | 189 | 12 | -1.41% | [-16.61%, +12.95%] | [-18.00%, +17.79%] | 0.563/0.585 | 0.794 |
| always_open | 312 | 53 | -0.29% | [-10.76%, +9.83%] | [-12.26%, +11.54%] | 0.531/0.543 | - |
| always_close | 312 | 53 | +0.31% | [-11.36%, +10.92%] | [-11.34%, +13.15%] | 0.467/0.478 | - |

- Calibration vs market close: model Brier 0.2448, logloss 0.6826; B1_market_close Brier 0.2440, logloss 0.6810; improvement Brier -0.000798, logloss -0.001596. Kalshi mid is not available for the historical prop families; F3 covers Kalshi mid.
## 4. Feature discovery (WF OOS, all candidates in global BH/Holm)

- OOS panel n=2026, dates=102, games=177. Market close Brier 0.2461, logloss 0.6853; control Brier 0.2543, logloss 0.7027.

| Candidate | n | coverage | dBrier vs ctrl | CI game | p game/date | dLogloss vs ctrl | p game/date |
|---|---|---|---|---|---|---|---|
| D1_mkt_line_change_open_close | 2026 | 1.000 | -0.000008 | [-0.000201, +0.000166] | 0.542/0.563 | -0.000026 | 0.548/0.566 |
| D2_mkt_open_nbooks | 2026 | 1.000 | -0.000146 | [-0.000192, -0.000104] | 1.000/1.000 | -0.000315 | 1.000/1.000 |
| D3_mkt_open_vig | 2026 | 1.000 | -0.000119 | [-0.000176, -0.000065] | 1.000/1.000 | -0.000261 | 1.000/1.000 |
| D4_mkt_open_dispersion | 2026 | 1.000 | -0.000185 | [-0.000273, -0.000105] | 1.000/1.000 | -0.000413 | 1.000/1.000 |
| D5_mkt_snapshot_gap_hours | 2026 | 1.000 | 0.000008 | [+0.000004, +0.000012] | 0.001/0.001 | 0.000017 | 0.001/0.001 |
| D6_nhl_pbp_pp_share_prior5 | 461 | 0.228 | -0.009147 | [-0.018887, -0.000299] | 0.979/0.937 | -0.022391 | 0.981/0.972 |
| D7_nhl_pbp_top1_share_prior5 | 461 | 0.228 | -0.006053 | [-0.015048, +0.001939] | 0.934/0.881 | -0.013701 | 0.941/0.905 |
| D8_nhl_pbp_iff_rate_prior5 | 461 | 0.228 | -0.006983 | [-0.017904, +0.003689] | 0.905/0.873 | -0.016086 | 0.925/0.889 |
| D9_nba_pbp_opp_q1_bench2_rate_prior5 | 448 | 0.221 | -0.002932 | [-0.007207, +0.001559] | 0.900/0.893 | -0.006120 | 0.892/0.896 |
| D10_nba_pbp_opp_q1_foul_rate_prior5 | 503 | 0.248 | -0.000953 | [-0.012581, +0.009023] | 0.540/0.577 | -0.001934 | 0.554/0.516 |
| D11_nfl_route_share_prior | 0 | - | insufficient | - | - | - | - |
| D12_nfl_target_share_prior | 0 | - | insufficient | - | - | - | - |
| D13_nfl_snap_share_prior | 0 | - | insufficient | - | - | - | - |

Feature sources: D1-D5 are market microstructure from `prop_lines` open/mid/close consensus; D6-D8 use local play-by-play-derived `research/freebuff_runs/fbq957_work/pbp_features.parquet` (NHL play-by-play; source columns pp_share, top_share, iff, ev_seconds) prior-5 as-of strictly earlier dates; D9-D10 use `research/freebuff_runs/fbq894_work/pbp_q1_foul_team.parquet` (NBA play-by-play Q1 foul/hook table; source columns q1_two_foul_bench_rate_raw, q1_starter_foul_rate36) opponent prior-5; D11-D13 use NFL PBP-derived opportunity features in `fs_parlay_legs.parquet` (f_route, f_target_share, f_snap). Limitation: the `research/feature_mart/pbp/` cache windows (NBA 2026-12-20..26, NHL 2026-03-28..29, NFL 2026-09-09..12-26) do not overlap the odds triple-snapshot panel (NBA through 2026-04, NHL through 2026-10-20, NFL through 2026-01), so the mandatory PBP discovery used the locally verified full-history play-by-play-derived tables above; no synthetic features were substituted.


## 5. Dec-2026 F3 audit and secondary execution check

- Coverage: quote_time_log files=648, rows=3812158, distinct tickers=85108, snapshot ET dates=26; results finalized yes/no=37723, joined finalized tickers=37534 over 24 ET dates. Full F3 coverage gate=True.
- Both-stage valid F3 panel rows=38706, tickers=19653, ET dates=22.
- F3 early-minus-late residual decay (yes side, Kalshi mid):

| Sport | Series | n | dates | resid early | resid late | D | CI date | p date |
|---|---|---|---|---|---|---|---|---|
| NBA | KXNBA3PT | 4311 | 21 | 0.0016 | 0.0033 | -0.0017 | [-0.0025, -0.0011] | 1.000 |
| NBA | KXNBAAST | 3150 | 21 | 0.0032 | 0.0049 | -0.0017 | [-0.0027, -0.0009] | 1.000 |
| NBA | KXNBAPTS | 4414 | 21 | -0.0056 | -0.0027 | -0.0029 | [-0.0042, -0.0015] | 1.000 |
| NBA | KXNBAREB | 4582 | 21 | -0.0064 | -0.0041 | -0.0023 | [-0.0034, -0.0013] | 1.000 |
| NHL | KXNHLPTS | 2971 | 18 | -0.0064 | -0.0057 | -0.0008 | [-0.0016, +0.0001] | 0.960 |
- F3 Design B execution check: folds=[{'fold': 1, 'train_n': 4977, 'test_n': 10351, 'train_dates': ['2026-12-03', '2026-12-06'], 'test_dates': ['2026-12-07', '2026-12-13'], 'timing_fit_success': True, 'outcome_fit_success': True}, {'fold': 2, 'train_n': 15328, 'test_n': 6825, 'train_dates': ['2026-12-03', '2026-12-13'], 'test_dates': ['2026-12-14', '2026-12-19'], 'timing_fit_success': True, 'outcome_fit_success': True}, {'fold': 3, 'train_n': 22153, 'test_n': 12637, 'train_dates': ['2026-12-03', '2026-12-19'], 'test_dates': ['2026-12-21', '2026-12-27'], 'timing_fit_success': True, 'outcome_fit_success': True}]; cells={'all_sides_timing': {'n': 29813, 'n_dates': 16, 'roi': -0.0472460068919888, 'ci_game': [-0.048289064670583824, -0.04623400902663582], 'ci_date': [-0.048451160334808285, -0.04598962219961564], 'p_game': 1.0, 'p_date': 1.0}, 'yes_only_timing': {'n': 14977, 'n_dates': 16, 'roi': -0.06792469734098064, 'ci_game': [-0.08879646875735235, -0.046037392716184955], 'ci_date': [-0.08580601755263383, -0.0503983472181498], 'p_game': 1.0, 'p_date': 1.0}, 'no_only_timing': {'n': 14836, 'n_dates': 16, 'roi': -0.03411915374051076, 'ci_game': [-0.04892309066168662, -0.02050350064490287], 'ci_date': [-0.04368994921051687, -0.023585836449580014], 'p_game': 1.0, 'p_date': 1.0}}; calibration={'model': {'brier': 0.136915341171534, 'logloss': 0.4373215691167418, 'n': 29813}, 'kalshi_mid_early': {'brier': 0.13691376496830243, 'logloss': 0.4373045860290821, 'n': 29813}, 'kalshi_mid_late': {'brier': 0.13635243182504278, 'logloss': 0.4357924998082107, 'n': 29813}, 'B1_market_close': {'brier': 0.13635243182504278, 'logloss': 0.4357924998082107, 'n': 29813}, 'model_vs_kalshi_mid_late_brier_improvement': -0.0005629093464912337, 'model_vs_kalshi_mid_late_brier_ci_game': [-0.0008607597097956688, -0.00028449895222127644], 'model_vs_kalshi_mid_late_brier_ci_date': [-0.0009387115841469947, -0.0002877302207898202], 'model_vs_kalshi_mid_late_brier_p_game': 1.0, 'model_vs_kalshi_mid_late_brier_p_date': 1.0, 'model_vs_kalshi_mid_late_logloss_improvement': -0.0015290693085310192, 'model_vs_kalshi_mid_late_logloss_ci_game': [-0.002399247378923781, -0.0006786359537551792], 'model_vs_kalshi_mid_late_logloss_ci_date': [-0.002555861007537022, -0.0006914354905137238], 'model_vs_kalshi_mid_late_logloss_p_game': 1.0, 'model_vs_kalshi_mid_late_logloss_p_date': 1.0}
- F3 status: COVERAGE_OK. No maker-ROI claim; taker asks only.

## 6. Multiplicity and gate

- Ledger tests=68, min p=0.0010, BH<=0.05 count=4, Holm<=0.05 count=0, min BH q=0.0339, min Holm q=0.0679.

| Gate check | Value |
|---|---|
| roi_positive | False |
| ci_game_lower_gt0 | False |
| ci_date_lower_gt0 | False |
| bh_q_le_005 | False |
| holm_q_le_005 | False |
| n_ge_50 | True |
| dates_ge_15 | True |
| consistent_direction_folds | False |
| beats_b1_market_close_brier_logloss | False |
| beats_kalshi_mid_brier_logloss | False |
| primary_panel_adequate | True |
| f1_decay_gate_bh_q_le_05 | False |
| kalshi_mid_historical_available | False |
| f3_full_coverage_gate | True |

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False; confidence moderate).

## 7. Limitations, artifacts, next branches

- Data limitation: opening snapshots in odds_hist prop_lines exist only for 2024-25 onward and are sparse in 2024-25 (NBA 38, NHL 22, NFL 5 triple events); no 2023-24 open snapshots; NBA/NFL have no 2026-27 prop odds in the mart; Kalshi mid is unavailable for historical prop families (F3 covers Kalshi mid).
- No maker-ROI claim; no SQLite database opened; no intermediate prediction dumps kept (verdict not EDGE/DEPLOYABLE FIX).
- Artifacts: `research/freebuff_runs/fbq972_env_residual_decay_classifier_open_to_close.py`, `.json`, `.md`, `fbq972_preregistration.json`; MASTER_FINDINGS appended only.

