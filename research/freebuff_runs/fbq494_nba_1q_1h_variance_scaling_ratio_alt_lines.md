# FBQ-494: NBA 1Q & 1H Alt-Spread/Total Variance-Scaling Audit

Empirical `sigma_1Q` / `sigma_1H` non-`sqrt(t)` distortion by spread and pace, with leak-free causal variance models tested OOS vs `B1_market_close` (F1/F2) and real Dec-2026 Kalshi period mids/asks (F3).

- **Verdict:** `DEPLOYABLE FIX` | EDGE=False | DEPLOYABLE_FIX=True | F3 coverage gate=True
- **Gates detail:** hist F1=True F2=True matched_spec=True (5 matched keys); F3 real-ask ROI both-cluster pass=False (both=0, gid-only=0); F3 score vs real mid pass=False (n=0)
- **Multiplicity:** tests=324 (with p=324); BH<=0.05=20; Holm<=0.05=0; family BH<=0.05=47
- **F3 coverage:** quote_time_log unique legs=65,197, ET dates=23 (2026-12-03 00:00:00..2026-12-25 00:00:00); results.jsonl rows=30,799, settled ET dates=22; mapped period legs=7,525 across 18 ET dates / 118 games; ET slate_date from UTC; Nov 28-29 excluded; real Kalshi asks only; exact ceil 0.07 fee; spread<=0.05.
- **Guardrails:** fs_parlay_legs NBA rows by price_source=[{"sport": "NBA", "market": "pts", "price_source": "translated_main_fair", "n": 260047, "vig": 0.0, "fair_eq_ask": 260047.0}, {"sport": "NBA", "market": "reb", "price_source": "translated_main_fair", "n": 175318, "vig": 0.0, "fair_eq_ask": 175318.0}, {"sport": "NBA", "market": "ast", "price_source": "translated_main_fair", "n": 115525, "vig": 0.0, "fair_eq_ask": 115525.0}, {"sport": "NBA", "market": "tpm", "price_source": "translated_main_fair", "n": 80531, "vig": 0.0, "fair_eq_ask": 80531.0}, {"sport": "NBA", "market": "pts", "price_source": "consensus_main", "n": 38694, "vig": 0.033827391943371116, "fair_eq_ask": 0.0}, {"sport": "NBA", "market": "reb", "price_source": "consensus_main", "n": 38292, "vig": 0.03406979565141991, "fair_eq_ask": 0.0}, {"sport": "NBA", "market": "ast", "price_source": "consensus_main", "n": 36390, "vig": 0.03482321169340994, "fair_eq_ask": 0.0}, {"sport": "NBA", "market": "tpm", "price_source": "consensus_main", "n": 34510, "vig": 0.034384603811343215, "fair_eq_ask": 0.0}]; NBA game/period rows=[]; translated_main_fair game/period rows=0; odds_hist.db read-only prop-only audit; maker sim via `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet` cache rows=9,989 (shadow dates=['2026-12-08', '2026-12-09', '2026-12-10', '2026-12-11', '2026-12-12', '2026-12-13', '2026-12-16', '2026-12-17', '2026-12-18', '2026-12-21']); matched arms=0; no maker ROI claim; read-only SQLite only; no live/API/secrets/git push.

## 1. Data, Split & Availability
- Read-only inputs: `nba_espn_2023_2026.csv`, `data/nba_1q/player_q1.pkl`, `data/nba_factors/summary_slim/*.json`, `data/nba_factors/team_games.pkl`, `data/raw/nba_v2/summary/*.json`, `data/raw/nba_v2/updates/*/*.json`, `research/strategy_lab/leg_selection_grid_data/periods/snapshots.json` + `mk_KXNBA1Q*/1H*.json`, Dec-2026 `quote_time_log` + `results.jsonl`, `fs_parlay_legs.parquet` (audit only), `data/odds_hist.db` (`?mode=ro`, audit only), `fbq404_work/shadow_sim.parquet`, `maker_fill_simulator.py`.
- Split: F1 `2023-24 -> 2024-25`; F2 `2023-24..2024-25 -> 2025-26`; F3 Dec-2026 real Kalshi period asks (18 ET dates, 2026-12-03..2026-12-23 after quote_time_log overlap; Nov 28-29 excluded); zero gid overlap across seasons; no test gid in train.
- Historical games: {"2023-24": 1231, "2024-25": 1230, "2025-26": 1231}; dropped missing closing lines: {"n": 1, "note": "1 game (2024-11-04 UTAH@CHI) dropped: missing closing total/spread in ESPN CSV"}; Q1 outcomes coverage {"2023-24": 1231, "2024-25": 1230, "2025-26": 1231}; 1H outcomes coverage {"2023-24": 0, "2024-25": 0, "2025-26": 1231}.
- Q1 validation (`player_q1` vs official `summary_slim` linescores 2025-26): {"n": 1231, "exact_team_q1_match": 0.9861900893582454, "mean_abs_diff": 0.01462225832656377, "max_abs_diff": 6.0}
- 1H availability limit: summary_slim has linescores only for 2025-26 (1231 games); 2023-24/2024-25 1H team scores are absent locally, so historical 1H F1/F2 OOS is not estimable; 1H empirical ratio (2025-26) and F3 are reported.
- F3 outcome validation: linescore-derived y agrees with Kalshi `mk_*.json` results on all matched legs; dropped={"no_snap": 1045, "post_tip": 0, "spread_gt": 411, "invalid_quote": 0, "not_final": 0, "bad_result": 0, "date_out": 10323, "nov_excl": 916, "no_game": 0, "linescore_mismatch": 0}; qts==tip fraction=0.727 (pre-tip closing snapshot included; strict qts<tip legs=2056).
- Historical F1/F2 baseline note: no historical book/Kalshi 1Q/1H quotes exist locally (ESS-002; odds_hist only player props). `B1_market_close` for F1/F2 is the real full-game closing line (ESPN/DraftKings close) with naive linear mean and `sqrt(t)` Student-t scaling; a Gaussian `B1_cont` diagnostic is also reported but never used as the gate baseline.

## 2. Empirical sigma_1Q / sigma_1H Distortion vs Naive sqrt(t)
`ratio = sigma_period / (sigma_full_game * sqrt(t))`; t=0.25 for 1Q, 0.50 for 1H; `bias = mean(actual_period - market_line*t)`.
| period | group | n | sigma_tot | naive_tot | ratio_tot | bias_tot | sigma_spr | naive_spr | ratio_spr | bias_spr |
|---|---|---|---|---|---|---|---|---|---|---|
| 1Q | pooled | 3692 | 8.12 | 8.94 | 0.908 | 0.45 | 8.29 | 6.85 | 1.210 | 0.18 |
| 1Q | 2023-24 | 1231 | 8.10 | 8.86 | 0.913 | 0.03 | 8.33 | 6.79 | 1.227 | 0.33 |
| 1Q | 2024-25 | 1230 | 8.05 | 8.80 | 0.914 | 0.28 | 8.30 | 6.78 | 1.223 | 0.02 |
| 1Q | 2025-26 | 1231 | 8.19 | 9.16 | 0.894 | 1.02 | 8.23 | 6.96 | 1.182 | 0.20 |
| 1H | pooled | 1231 | 12.11 | 12.95 | 0.935 | 0.95 | 11.14 | 9.85 | 1.131 | -0.10 |
| 1H | 2025-26 | 1231 | 12.11 | 12.95 | 0.935 | 0.95 | 11.14 | 9.85 | 1.131 | -0.10 |

Regime ratios by spread magnitude and pace (total-line terciles):
| period | bucket_type | bucket | n | ratio_tot | ratio_spr | bias_tot | bias_spr |
|---|---|---|---|---|---|---|---|
| 1Q | spread_bucket | fav5-8.5 | 1140 | 0.931 | 1.220 | 0.10 | 0.04 |
| 1Q | spread_bucket | fav<=4.5 | 1470 | 0.891 | 1.179 | 0.58 | -0.03 |
| 1Q | spread_bucket | fav>=9 | 1082 | 0.909 | 1.246 | 0.63 | 0.63 |
| 1Q | pace_bucket | high | 1206 | 0.877 | 1.138 | 0.71 | 0.30 |
| 1Q | pace_bucket | low | 1271 | 0.947 | 1.225 | 0.16 | -0.02 |
| 1Q | pace_bucket | mid | 1215 | 0.901 | 1.272 | 0.49 | 0.28 |
| 1H | spread_bucket | fav5-8.5 | 359 | 0.952 | 1.135 | 0.85 | -0.14 |
| 1H | spread_bucket | fav<=4.5 | 488 | 0.918 | 1.112 | 0.51 | -0.37 |
| 1H | spread_bucket | fav>=9 | 384 | 0.940 | 1.159 | 1.61 | 0.28 |
| 1H | pace_bucket | high | 356 | 0.868 | 1.132 | 0.74 | -0.70 |
| 1H | pace_bucket | low | 448 | 0.998 | 1.106 | 1.53 | -0.36 |
| 1H | pace_bucket | mid | 427 | 0.931 | 1.158 | 0.52 | 0.67 |
- Cross spread_x_pace cells are stored in JSON `sigma_audit`.

## 3. Feature Groups & t2735u Creative Candidates
- **Core spread/pace:** `['abs_spread', 'pace', 'total_line', 'spread_x_pace', 'pace_x_total']`
- **t2735u invented causal candidates:** `['q1_share', 'q1_total_mean', 'h1_total_mean', 'blowout_rate', 'close_rate', 'margin_sd', 'total_sd', 'tp_rate', 'fta_rate', 'starter_min', 'bench_share', 'q4_close_starter_min', 'rest_diff', 'b2b_any', 'q1_share_x_spread']`
- All features are strictly pre-tip causal from prior team games (no same-game targets, no future data). Candidate variables include prior Q1 scoring share, prior Q1/H1 pace, prior blowout/close rates, prior margin/total volatility, prior 3PA/FTA rates, prior starter minutes / bench share / Q4 close starter minutes, rest/B2B, and interactions with spread.

## 4. Historical OOS F1/F2 vs B1_market_close (1Q)
Negative delta = model loss lower than `B1_market_close` naive `sqrt(t)` Student-t baseline. Formal gate requires same cell to pass F1 and F2 with BH q<=0.05. 1H historical F1/F2 is not estimable (missing 2023-24/2024-25 1H team scores). `b1_sigma` is the naive `sqrt(t)*full-game residual SD`; `const_sigma` is the fitted Student-t scale parameter (not the raw SD); `realized_sd` is the empirical test residual SD.
| period | market | fold | spec | n_train | n_test | b1_sigma | realized_sd | const_sigma | df_model | df_b1 |
|---|---|---|---|---|---|---|---|---|---|---|
| 1Q | total | F1 | CONST_PERIOD_T | 1231 | 1230 | 8.864 | 8.378 | 7.132 | 7.60 | 7.35 |
| 1Q | total | F1 | VAR_SPREAD_PACE | 1231 | 1230 | 8.864 | 8.378 | - | 7.29 | 7.35 |
| 1Q | total | F1 | VAR_T2735U | 1231 | 1230 | 8.864 | 8.378 | - | 7.09 | 7.35 |
| 1Q | total | F2 | CONST_PERIOD_T | 2461 | 1231 | 8.833 | 8.436 | 7.196 | 7.55 | 7.36 |
| 1Q | total | F2 | VAR_SPREAD_PACE | 2461 | 1231 | 8.833 | 8.436 | - | 7.60 | 7.36 |
| 1Q | total | F2 | VAR_T2735U | 2461 | 1231 | 8.833 | 8.436 | - | 7.52 | 7.36 |
| 1Q | spread | F1 | CONST_PERIOD_T | 1231 | 1230 | 6.792 | 8.623 | 7.465 | 7.57 | 7.20 |
| 1Q | spread | F1 | VAR_SPREAD_PACE | 1231 | 1230 | 6.792 | 8.623 | - | 7.54 | 7.20 |
| 1Q | spread | F1 | VAR_T2735U | 1231 | 1230 | 6.792 | 8.623 | - | 7.61 | 7.20 |
| 1Q | spread | F2 | CONST_PERIOD_T | 2461 | 1231 | 6.788 | 8.650 | 7.378 | 7.62 | 7.20 |
| 1Q | spread | F2 | VAR_SPREAD_PACE | 2461 | 1231 | 6.788 | 8.650 | - | 7.53 | 7.20 |
| 1Q | spread | F2 | VAR_T2735U | 2461 | 1231 | 6.788 | 8.650 | - | 7.62 | 7.20 |

Formal historical OOS score tests (all cells in JSON):
| per | mkt | fold | spec | metric | n | b1_loss | model_loss | delta | CI_gid | p | q_BH |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1Q | total | F1 | CONST_PERIOD_T | brier | 15990 | 0.1614 | 0.1604 | -0.00098 | [-0.0017, -0.0002] | 0.0090 | 0.0790 |
| 1Q | total | F1 | CONST_PERIOD_T | logloss | 15990 | 0.4946 | 0.4905 | -0.00411 | [-0.0069, -0.0015] | 0.0040 | 0.0617 |
| 1Q | total | F1 | VAR_SPREAD_PACE | brier | 15990 | 0.1614 | 0.1605 | -0.00090 | [-0.0016, -0.0002] | 0.0190 | 0.1079 |
| 1Q | total | F1 | VAR_SPREAD_PACE | logloss | 15990 | 0.4946 | 0.4908 | -0.00378 | [-0.0065, -0.0011] | 0.0070 | 0.0731 |
| 1Q | total | F1 | VAR_T2735U | brier | 15990 | 0.1614 | 0.1606 | -0.00076 | [-0.0015, -0.0000] | 0.0350 | 0.1596 |
| 1Q | total | F1 | VAR_T2735U | logloss | 15990 | 0.4946 | 0.4914 | -0.00324 | [-0.0060, -0.0005] | 0.0230 | 0.1164 |
| 1Q | total | F2 | CONST_PERIOD_T | brier | 16003 | 0.1619 | 0.1610 | -0.00092 | [-0.0016, -0.0002] | 0.0140 | 0.0925 |
| 1Q | total | F2 | CONST_PERIOD_T | logloss | 16003 | 0.4962 | 0.4926 | -0.00363 | [-0.0061, -0.0012] | 0.0030 | 0.0486 |
| 1Q | total | F2 | VAR_SPREAD_PACE | brier | 16003 | 0.1619 | 0.1611 | -0.00086 | [-0.0016, -0.0001] | 0.0200 | 0.1098 |
| 1Q | total | F2 | VAR_SPREAD_PACE | logloss | 16003 | 0.4962 | 0.4928 | -0.00337 | [-0.0060, -0.0008] | 0.0150 | 0.0934 |
| 1Q | total | F2 | VAR_T2735U | brier | 16003 | 0.1619 | 0.1611 | -0.00081 | [-0.0015, -0.0001] | 0.0370 | 0.1641 |
| 1Q | total | F2 | VAR_T2735U | logloss | 16003 | 0.4962 | 0.4929 | -0.00328 | [-0.0059, -0.0006] | 0.0160 | 0.0960 |
| 1Q | spread | F1 | CONST_PERIOD_T | brier | 17220 | 0.1492 | 0.1486 | -0.00054 | [-0.0008, -0.0002] | 0.0020 | 0.0463 |
| 1Q | spread | F1 | CONST_PERIOD_T | logloss | 17220 | 0.4607 | 0.4589 | -0.00184 | [-0.0032, -0.0006] | 0.0110 | 0.0792 |
| 1Q | spread | F1 | VAR_SPREAD_PACE | brier | 17220 | 0.1492 | 0.1486 | -0.00054 | [-0.0008, -0.0003] | 0.0010 | 0.0270 |
| 1Q | spread | F1 | VAR_SPREAD_PACE | logloss | 17220 | 0.4607 | 0.4588 | -0.00190 | [-0.0032, -0.0006] | 0.0070 | 0.0731 |
| 1Q | spread | F1 | VAR_T2735U | brier | 17220 | 0.1492 | 0.1488 | -0.00043 | [-0.0007, -0.0001] | 0.0050 | 0.0648 |
| 1Q | spread | F1 | VAR_T2735U | logloss | 17220 | 0.4607 | 0.4590 | -0.00173 | [-0.0031, -0.0005] | 0.0100 | 0.0790 |
| 1Q | spread | F2 | CONST_PERIOD_T | brier | 17234 | 0.1454 | 0.1451 | -0.00031 | [-0.0006, -0.0001] | 0.0150 | 0.0934 |
| 1Q | spread | F2 | CONST_PERIOD_T | logloss | 17234 | 0.4510 | 0.4500 | -0.00104 | [-0.0022, 0.0001] | 0.0650 | 0.2567 |
| 1Q | spread | F2 | VAR_SPREAD_PACE | brier | 17234 | 0.1454 | 0.1450 | -0.00035 | [-0.0006, -0.0001] | 0.0130 | 0.0877 |
| 1Q | spread | F2 | VAR_SPREAD_PACE | logloss | 17234 | 0.4510 | 0.4498 | -0.00123 | [-0.0025, -0.0000] | 0.0430 | 0.1785 |
| 1Q | spread | F2 | VAR_T2735U | brier | 17234 | 0.1454 | 0.1451 | -0.00022 | [-0.0005, 0.0001] | 0.1729 | 0.5659 |
| 1Q | spread | F2 | VAR_T2735U | logloss | 17234 | 0.4510 | 0.4504 | -0.00062 | [-0.0020, 0.0007] | 0.3568 | 0.7364 |
- Matched F1&F2 hist pass keys: 5; examples=[["1Q", "CONST_PERIOD_T", "total", "logloss", "band70_92", "gid"], ["1Q", "VAR_SPREAD_PACE", "total", "brier", "band70_92", "gid"], ["1Q", "VAR_SPREAD_PACE", "total", "logloss", "band70_92", "gid"], ["1Q", "VAR_T2735U", "total", "brier", "band70_92", "gid"], ["1Q", "VAR_T2735U", "total", "logloss", "band70_92", "gid"]]

## 5. F3 Real Kalshi Period Scoring & Real-Ask Taker ROI
B1_market_close on F3 = real Kalshi period mid `(bid+ask)/2` (real-vig, spread<=0.05). Model probabilities use full-game quote_time_log main lines + causal team features. ROI uses real yes ask (`ask`) or no ask (`1-bid`), exact ceil 0.07 taker fee, no synthetic zero-vig rows.
| per | mkt | n | games | dates | mid_brier | const_brier | sp_br | t2735u_brier | mid_ll | t2735u_ll |
|---|---|---|---|---|---|---|---|---|---|---|
| 1Q | total | 1531 | 118 | 18 | 0.1617 | 0.1645 | 0.1644 | 0.1643 | 0.4936 | 0.4998 |
| 1Q | spread | 1530 | 118 | 18 | 0.1741 | 0.1744 | 0.1742 | 0.1742 | 0.5235 | 0.5236 |
| 1H | total | 2225 | 118 | 18 | 0.1462 | 0.1504 | 0.1504 | 0.1503 | 0.4550 | 0.4631 |
| 1H | spread | 2239 | 118 | 18 | 0.1577 | 0.1580 | 0.1580 | 0.1580 | 0.4845 | 0.4848 |

F3 real-ask taker ROI arms (selected/all; full list in JSON):
| arm | n | games | dates | avg_px | hit | ROI | CI_gid | CI_date | p_gid |
|---|---|---|---|---|---|---|---|---|---|
| ALL|all|yes|p_CONST_PERIOD_T | 7525 | 118 | 18 | 0.375 | 0.374 | -4.2135% | [-10.79%, +2.71%] | [-11.54%, +1.07%] | 0.2399 |
| ALL|all|no|p_CONST_PERIOD_T | 7525 | 118 | 18 | 0.641 | 0.626 | -4.7885% | [-8.90%, -0.71%] | [-8.10%, -0.85%] | 0.0260 |
| ALL|all|edge|p_CONST_PERIOD_T | 3245 | 118 | 18 | 0.502 | 0.503 | -3.0371% | [-12.17%, +5.81%] | [-11.03%, +4.96%] | 0.4938 |
| ALL|35-65|yes|p_CONST_PERIOD_T | 1787 | 118 | 18 | 0.482 | 0.468 | -6.7557% | [-15.60%, +2.70%] | [-16.27%, -0.45%] | 0.1639 |
| ALL|35-65|no|p_CONST_PERIOD_T | 1787 | 118 | 18 | 0.531 | 0.532 | -3.4361% | [-11.92%, +5.01%] | [-9.26%, +4.49%] | 0.4508 |
| ALL|35-65|edge|p_CONST_PERIOD_T | 1057 | 117 | 18 | 0.511 | 0.510 | -3.9353% | [-15.88%, +7.96%] | [-14.57%, +5.82%] | 0.5297 |
| ALL|70-92|yes|p_CONST_PERIOD_T | 1031 | 118 | 18 | 0.834 | 0.861 | +1.5147% | [-3.78%, +6.52%] | [-3.52%, +6.04%] | 0.5387 |
| ALL|70-92|no|p_CONST_PERIOD_T | 1031 | 118 | 18 | 0.185 | 0.139 | -30.7003% | [-51.79%, -7.74%] | [-48.89%, -8.71%] | 0.0110 |
| ALL|70-92|edge|p_CONST_PERIOD_T | 794 | 116 | 18 | 0.414 | 0.435 | +1.1968% | [-11.47%, +14.77%] | [-12.80%, +13.65%] | 0.8886 |
| 1Q|TOTAL|all|yes|p_CONST_PERIOD_T | 1531 | 118 | 18 | 0.508 | 0.487 | -6.9825% | [-16.49%, +2.77%] | [-18.79%, +1.36%] | 0.1689 |
| 1Q|TOTAL|all|no|p_CONST_PERIOD_T | 1531 | 118 | 18 | 0.507 | 0.513 | -1.9436% | [-12.18%, +7.88%] | [-10.42%, +10.27%] | 0.7096 |
| 1Q|TOTAL|all|edge|p_CONST_PERIOD_T | 1024 | 116 | 18 | 0.527 | 0.518 | -4.7995% | [-15.46%, +6.58%] | [-14.15%, +6.11%] | 0.4008 |
| 1Q|TOTAL|35-65|yes|p_CONST_PERIOD_T | 374 | 118 | 18 | 0.507 | 0.439 | -16.7555% | [-31.62%, -1.72%] | [-35.81%, -4.58%] | 0.0320 |
| 1Q|TOTAL|35-65|no|p_CONST_PERIOD_T | 374 | 118 | 18 | 0.505 | 0.561 | +7.0118% | [-9.05%, +22.79%] | [-4.95%, +26.60%] | 0.3858 |
| 1Q|TOTAL|35-65|edge|p_CONST_PERIOD_T | 333 | 113 | 18 | 0.512 | 0.477 | -10.1898% | [-26.17%, +5.67%] | [-23.00%, +5.31%] | 0.2239 |
| 1Q|TOTAL|70-92|yes|p_CONST_PERIOD_T | 420 | 118 | 18 | 0.834 | 0.840 | -0.9568% | [-8.41%, +5.73%] | [-8.57%, +5.01%] | 0.8096 |
| 1Q|TOTAL|70-92|no|p_CONST_PERIOD_T | 420 | 118 | 18 | 0.183 | 0.160 | -19.3160% | [-46.61%, +9.25%] | [-44.19%, +14.92%] | 0.1789 |
| 1Q|TOTAL|70-92|edge|p_CONST_PERIOD_T | 283 | 106 | 18 | 0.384 | 0.406 | +1.7519% | [-16.08%, +20.99%] | [-19.34%, +22.40%] | 0.8396 |
| 1Q|SPREAD|all|yes|p_CONST_PERIOD_T | 1530 | 118 | 18 | 0.248 | 0.262 | -0.8162% | [-12.05%, +10.64%] | [-15.84%, +12.62%] | 0.8416 |
| 1Q|SPREAD|all|no|p_CONST_PERIOD_T | 1530 | 118 | 18 | 0.767 | 0.738 | -5.7745% | [-9.76%, -1.98%] | [-9.93%, -0.92%] | 0.0050 |
| 1Q|SPREAD|all|edge|p_CONST_PERIOD_T | 169 | 40 | 11 | 0.606 | 0.598 | -4.1200% | [-27.71%, +18.25%] | [-37.34%, +29.40%] | 0.7146 |
| 1Q|SPREAD|35-65|yes|p_CONST_PERIOD_T | 370 | 118 | 18 | 0.445 | 0.446 | -4.0251% | [-16.50%, +8.87%] | [-22.45%, +12.37%] | 0.5167 |
| 1Q|SPREAD|35-65|no|p_CONST_PERIOD_T | 370 | 118 | 18 | 0.568 | 0.554 | -5.8164% | [-16.35%, +4.05%] | [-18.56%, +8.81%] | 0.2779 |
| 1Q|SPREAD|35-65|edge|p_CONST_PERIOD_T | 71 | 33 | 11 | 0.527 | 0.563 | +3.0131% | [-28.13%, +35.48%] | [-38.04%, +43.99%] | 0.8496 |
| 1H|TOTAL|all|yes|p_CONST_PERIOD_T | 2225 | 118 | 18 | 0.509 | 0.511 | -2.5935% | [-11.22%, +5.70%] | [-10.61%, +3.77%] | 0.5597 |
| 1H|TOTAL|all|no|p_CONST_PERIOD_T | 2225 | 118 | 18 | 0.510 | 0.489 | -7.0193% | [-15.86%, +1.80%] | [-13.68%, +0.83%] | 0.1249 |
| 1H|TOTAL|all|edge|p_CONST_PERIOD_T | 1809 | 117 | 18 | 0.470 | 0.483 | -0.8484% | [-12.02%, +10.21%] | [-10.30%, +7.62%] | 0.8456 |
| 1H|TOTAL|35-65|yes|p_CONST_PERIOD_T | 542 | 118 | 18 | 0.509 | 0.520 | -1.5638% | [-16.78%, +13.07%] | [-14.53%, +7.97%] | 0.8366 |
| 1H|TOTAL|35-65|no|p_CONST_PERIOD_T | 542 | 118 | 18 | 0.505 | 0.480 | -8.5859% | [-23.19%, +6.22%] | [-18.10%, +4.62%] | 0.2629 |
| 1H|TOTAL|35-65|edge|p_CONST_PERIOD_T | 536 | 117 | 18 | 0.507 | 0.517 | -1.8496% | [-17.18%, +13.16%] | [-12.97%, +8.61%] | 0.8256 |
| 1H|TOTAL|70-92|yes|p_CONST_PERIOD_T | 599 | 118 | 18 | 0.836 | 0.873 | +2.6759% | [-3.82%, +8.36%] | [-3.93%, +8.30%] | 0.3808 |
| 1H|TOTAL|70-92|no|p_CONST_PERIOD_T | 599 | 118 | 18 | 0.185 | 0.127 | -36.4602% | [-61.02%, -8.86%] | [-60.02%, -8.41%] | 0.0110 |
| 1H|TOTAL|70-92|edge|p_CONST_PERIOD_T | 507 | 116 | 18 | 0.432 | 0.454 | +1.4736% | [-11.78%, +14.18%] | [-12.89%, +14.17%] | 0.8156 |
| 1H|SPREAD|all|yes|p_CONST_PERIOD_T | 2239 | 118 | 18 | 0.238 | 0.238 | -6.0561% | [-18.10%, +5.82%] | [-15.11%, +3.16%] | 0.3218 |
| 1H|SPREAD|all|no|p_CONST_PERIOD_T | 2239 | 118 | 18 | 0.778 | 0.762 | -3.9371% | [-7.71%, -0.18%] | [-7.00%, -1.19%] | 0.0430 |
| 1H|SPREAD|all|edge|p_CONST_PERIOD_T | 243 | 54 | 15 | 0.565 | 0.531 | -8.9112% | [-31.82%, +11.92%] | [-32.82%, +8.07%] | 0.3538 |
| 1H|SPREAD|35-65|yes|p_CONST_PERIOD_T | 501 | 118 | 18 | 0.461 | 0.449 | -6.7009% | [-19.92%, +6.08%] | [-16.91%, +5.14%] | 0.3168 |
| 1H|SPREAD|35-65|no|p_CONST_PERIOD_T | 501 | 118 | 18 | 0.552 | 0.551 | -3.6716% | [-14.32%, +7.01%] | [-13.60%, +5.47%] | 0.4918 |
| 1H|SPREAD|35-65|edge|p_CONST_PERIOD_T | 117 | 48 | 14 | 0.518 | 0.538 | +0.0159% | [-26.47%, +27.05%] | [-31.52%, +26.54%] | 0.9855 |
| ALL|all|yes|p_VAR_T2735U | 7525 | 118 | 18 | 0.375 | 0.374 | -4.2135% | [-10.67%, +2.63%] | [-11.53%, +1.26%] | 0.2389 |
| ALL|all|no|p_VAR_T2735U | 7525 | 118 | 18 | 0.641 | 0.626 | -4.7885% | [-8.79%, -0.80%] | [-8.02%, -0.41%] | 0.0110 |
| ALL|all|edge|p_VAR_T2735U | 3350 | 118 | 18 | 0.470 | 0.473 | -2.7601% | [-12.12%, +6.72%] | [-11.69%, +5.30%] | 0.5647 |
| ALL|35-65|yes|p_VAR_T2735U | 1787 | 118 | 18 | 0.482 | 0.468 | -6.7557% | [-15.84%, +2.68%] | [-15.24%, +0.00%] | 0.1469 |
| ALL|35-65|no|p_VAR_T2735U | 1787 | 118 | 18 | 0.531 | 0.532 | -3.4361% | [-11.73%, +5.07%] | [-9.06%, +4.28%] | 0.4408 |
| ALL|35-65|edge|p_VAR_T2735U | 1039 | 117 | 18 | 0.509 | 0.506 | -4.2174% | [-16.20%, +7.38%] | [-16.83%, +7.16%] | 0.4928 |
| ALL|70-92|yes|p_VAR_T2735U | 1031 | 118 | 18 | 0.834 | 0.861 | +1.5147% | [-4.01%, +6.45%] | [-3.85%, +6.01%] | 0.5757 |
| ALL|70-92|no|p_VAR_T2735U | 1031 | 118 | 18 | 0.185 | 0.139 | -30.7003% | [-51.00%, -8.88%] | [-48.99%, -8.84%] | 0.0100 |
| ALL|70-92|edge|p_VAR_T2735U | 800 | 114 | 18 | 0.403 | 0.425 | +1.6686% | [-10.54%, +14.43%] | [-13.31%, +13.84%] | 0.8316 |
| 1Q|TOTAL|all|yes|p_VAR_T2735U | 1531 | 118 | 18 | 0.508 | 0.487 | -6.9825% | [-16.42%, +3.19%] | [-18.88%, +1.30%] | 0.1549 |
| 1Q|TOTAL|all|no|p_VAR_T2735U | 1531 | 118 | 18 | 0.507 | 0.513 | -1.9436% | [-12.15%, +6.88%] | [-10.22%, +9.90%] | 0.6697 |
| 1Q|TOTAL|all|edge|p_VAR_T2735U | 1030 | 115 | 18 | 0.516 | 0.511 | -4.2540% | [-15.13%, +6.31%] | [-13.70%, +6.49%] | 0.4548 |
| 1Q|TOTAL|35-65|yes|p_VAR_T2735U | 374 | 118 | 18 | 0.507 | 0.439 | -16.7555% | [-31.84%, -1.47%] | [-36.62%, -4.74%] | 0.0300 |
| 1Q|TOTAL|35-65|no|p_VAR_T2735U | 374 | 118 | 18 | 0.505 | 0.561 | +7.0118% | [-8.17%, +22.69%] | [-5.27%, +25.39%] | 0.3398 |
| 1Q|TOTAL|35-65|edge|p_VAR_T2735U | 334 | 113 | 18 | 0.512 | 0.482 | -9.3571% | [-25.39%, +6.97%] | [-22.51%, +7.05%] | 0.2669 |
| 1Q|TOTAL|70-92|yes|p_VAR_T2735U | 420 | 118 | 18 | 0.834 | 0.840 | -0.9568% | [-7.66%, +5.85%] | [-9.28%, +4.76%] | 0.8326 |
| 1Q|TOTAL|70-92|no|p_VAR_T2735U | 420 | 118 | 18 | 0.183 | 0.160 | -19.3160% | [-48.09%, +10.30%] | [-44.58%, +14.31%] | 0.1929 |
| 1Q|TOTAL|70-92|edge|p_VAR_T2735U | 295 | 104 | 18 | 0.376 | 0.407 | +4.0583% | [-12.54%, +21.90%] | [-17.60%, +24.98%] | 0.6517 |
| 1Q|SPREAD|all|yes|p_VAR_T2735U | 1530 | 118 | 18 | 0.248 | 0.262 | -0.8162% | [-12.05%, +10.76%] | [-15.92%, +12.03%] | 0.8506 |
| 1Q|SPREAD|all|no|p_VAR_T2735U | 1530 | 118 | 18 | 0.767 | 0.738 | -5.7745% | [-9.72%, -1.76%] | [-10.01%, -1.17%] | 0.0070 |
| 1Q|SPREAD|all|edge|p_VAR_T2735U | 168 | 40 | 13 | 0.483 | 0.500 | +0.0834% | [-28.06%, +29.76%] | [-37.82%, +42.59%] | 0.9785 |
- Total arms: 78; both-cluster BH pass=0; examples=[]

## 6. Maker Sim, Guardrails, Frozen Evaluator
- Maker: maker_fill_simulator.standardize_shadow_cache + cell_stats on fbq404_work/shadow_sim.parquet; strict min ask <= L at bid and bid+1c; B=2000 gid/date bootstrap; maker fee 0.0175 ceil. shadow_sim cache has NCAAB totals/spreads and NBA/NHL props only; NBA 1Q/1H period series have zero overlap, so no maker ROI claim is made. shadow_quotes.db is offloaded. shadow rows=9989, dates=['2026-12-08', '2026-12-09', '2026-12-10', '2026-12-11', '2026-12-12', '2026-12-13', '2026-12-16', '2026-12-17', '2026-12-18', '2026-12-21'], series=['KXNBA3PT', 'KXNBAAST', 'KXNBAPTS', 'KXNBAREB', 'KXNCAAMBGAME', 'KXNCAAMBSPREAD', 'KXNCAAMBTOTAL', 'KXNHLPTS'], matched arms=0.
- Real-vig audit: fs_parlay_legs NBA rows are player props only (pts/reb/ast/tpm); zero NBA game total/spread or 1Q/1H period rows; translated_main_fair is never used for ROI/EDGE. Historical F1/F2 baseline B1_market_close = real full-game ESPN/DraftKings closing line with naive sqrt(t) Student-t scaling (no historical period quotes exist locally, ESS-002). F3 ROI uses real Kalshi period asks only. odds_hist.db read-only (prop_lines only). shadow_quotes.db read-only if present; offloaded in this environment.
- odds_hist tables=['events', 'prop_lines', 'ledger', 'runs']; prop_lines markets=[{'sport': 'basketball_nba', 'market': 'player_points', 'n': 147187}, {'sport': 'basketball_nba', 'market': 'player_rebounds', 'n': 124261}, {'sport': 'basketball_nba', 'market': 'player_threes', 'n': 117853}, {'sport': 'basketball_nba', 'market': 'player_assists', 'n': 91091}, {'sport': 'americanfootball_nfl', 'market': 'player_reception_yds', 'n': 63984}, {'sport': 'americanfootball_nfl', 'market': 'player_receptions', 'n': 57351}, {'sport': 'icehockey_nhl', 'market': 'player_shots_on_goal', 'n': 41796}, {'sport': 'americanfootball_nfl', 'market': 'player_rush_yds', 'n': 23357}, {'sport': 'icehockey_nhl', 'market': 'player_points', 'n': 23032}]
- shadow_quotes.db audit={'present': False}
- Frozen evaluator variant: F3_PERIOD_VAR_T2735U_YES_all; metrics={"n": 7525, "brier": 0.16028638157183406, "brier_model": 0.16028638157183406, "brier_market": 0.15850793355481727, "brier_skill_vs_market": -0.011219930618814988, "log_loss": 0.4893398057086413, "ece_10bin": 0.015458410418417062, "roi_pre_fee": -0.00814695165642257, "roi_post_fee": -0.054408672230298445, "hit_rate": 0.37448504983388703, "p_value_roi_post_fee_le0": 0.848575712143928}
- blind_recompute={"result": "PROMOTE_OK", "tol": 0.01, "n_recomputed": 7525, "split": {"status": "CLEAN", "checks": ["dates parseable (2026-12-03 .. 2026-12-23)"]}, "comparisons": [{"claim_path": "n", "metric": "n", "claimed_raw": 7525, "claimed": 7525.0, "units": "count", "recomputed": 7525, "diff": 0.0, "status": "MATCH"}, {"claim_path": "brier", "metric": "brier", "claimed_raw": 0.16028638157183406, "claimed": 0.16028638157183406, "units": "fraction", "recomputed": 0.16028638157183406, "diff": 0.0, "status": "MATCH"}, {"claim_path": "log_loss", "metric": "log_loss", "claimed_raw": 0.4893398057086413, "claimed": 0.4893398057086413, "units": "fraction", "recomputed": 0.4893398057086413, "diff": 0.0, "status

## 7. Why It Missed / Limitations
- DEPLOYABLE_FIX gate met via matched F1&F2 OOS 1Q improvements vs B1_market_close naive sqrt(t) Student-t baseline (matched keys=5; BH q<=0.05). EDGE=False: F3 real-ask taker ROI has no arm with both gid+date CIs>0 and BH q<=0.05; maker period arms have zero overlap with mandated shadow_sim cache; nearest arm={"arm": "ALL|70-92|yes|p_CONST_PERIOD_T", "regime": "ALL", "regime_desc": "all period legs", "band": "70-92", "policy": "yes", "spec": "p_CONST_PERIOD_T", "n": 1031, "n_games": 118, "n_dates": 18, "avg_price": 0.8341125121241514, "hit_rate": 0.8612997090203686, "roi": 0.015147184909974272, "ci_gid": [-0.03780772658537026, 0.06522562794822748], "ci_date": [-0.03523814821324961, 0.06035014485735092], "p_gid": 0.5387306346826587, "p_date": 0.5727136431784108, "market_mix": {"('1H', 'spread')": 12, "('1H', 'total')": 599, "('1Q', 'total')": 420}, "model_conditioned": false, "status": "ok"}. Historical 1H F1/F2 is not estimable (missing 2023-24/2024-25 1H linescores); F3 real Kalshi mid may already embed period variance recalibration.
- No historical 1Q/1H period book/Kalshi quotes exist locally (ESS-002; odds_hist has player props only). F1/F2 B1_market_close is therefore a real full-game closing-line anchor with naive sqrt(t) Student-t scaling, not a historical period quote; this tests non-sqrt(t) distortion against the market-close-anchored scaling assumption.
- Historical 1H team scores exist only for 2025-26 (summary_slim), so 1H F1/F2 OOS is not estimable; 1H empirical ratio (2025-26) and 1H F3 model (trained on 2025-26 only) are reported separately and are not part of the strict F1&F2 matched gate.
- F3 period snapshots are single pre-tip snapshots per ticker; ~73% have quote_ts == tip epoch (closing snapshot) and ~27% strictly earlier. Primary uses quote_ts <= tip; strict quote_ts < tip is much smaller and reported as sensitivity count.
- F3 mapping requires both Kalshi 1Q/1H period ticker and quote_time_log full-game main total/spread for the same game code; Dec 1-2 (no quote_time_log) and Dec 15/20 (no quote_time_log games) are excluded, leaving 18 ET dates in the F3 period panel (global quote_time_log+results coverage gate still uses all 15+ dates/23k+ legs).
- F3 real Kalshi period mids are sharp, real-vig prices with spread<=0.05; beating the naive sqrt(t) historical baseline does not imply beating real Kalshi mids or earning positive net-of-fee ROI.
- Maker arm simulation via maker_fill_simulator.py on shadow_sim.parquet has zero overlap with NBA 1Q/1H period series (cache contains NCAAB totals/spreads and NBA/NHL props); raw shadow_quotes.db is offloaded. No maker ROI or |Delta_AS| claim is made.
- Formal cells enter a single global BH/Holm family across hist scoring, F3 scoring, ROI and maker tests; alt-line grids are fixed half-integer grids mimicking observed Kalshi 1Q/1H rungs (1Q total +/-12 step2, 1H total +/-18 step2, spread 1.5..13.5/19.5 step2).
- Next hypothesis: Collect historical/forward Kalshi NBA 1Q/1H period quote panels over 20+ ET dates and test whether empirical period variance recalibration beats real Kalshi mids/asks after fees; add period market-implied variance scaling and pre-registered shadow-fill maker test once shadow_sim includes 1Q/1H period series.

## 8. Artifacts
- Script: `fbq494_nba_1q_1h_variance_scaling_ratio_alt_lines.py`; Metrics: `fbq494_nba_1q_1h_variance_scaling_ratio_alt_lines.json`; Report: `fbq494_nba_1q_1h_variance_scaling_ratio_alt_lines.md`; 5-line summary appended to `MASTER_FINDINGS.md` after verifier PASS; temp prediction dumps deleted; no SQLite writes/live/API/secrets/git push.
