# FBQ-695: NCAAB Hidden Box-Score Luck - Opponent 3PT% Allowed Luck Regression (High-3PA Allowed w/ Lucky Low Opp-3PT%) -> Alt-OVER & Dog Spread

**Verdict: NO EDGE** - hist_matched=[]; F3 score vs Kalshi mid pass models=[]; F3 real-ask ROI pass models=[]; maker AS cut=False

Research only; zero live wiring; zero bets; no SQLite opened (parquet/JSON/quote logs only); read-only inputs.

## 1. Data, splits, and CoS-064 guardrail audit
- Global Dec-2026 `quote_time_log` coverage: 3,012,304 rows, 66,491 distinct legs, 24 ET dates (2026-12-03 00:00:00..2026-12-26 00:00:00), 520 files. Results.jsonl: 31,540 rows, 31,153 binary outcomes, 22 ET dates.
- Full 15+ ET date / 23k+ leg Dec-2026 F3 coverage gate: **True**; KXNCAAMBTOTAL final panel: 6,484 settled tickers / 637 events / 637 games / 17 ET dates (main 642, alt 5842); KXNCAAMBSPREAD final panel: 5,552 settled tickers / 641 events / 641 games / 17 ET dates (dog 2802, dog-main 649).
- Historical real-vig baselines from `closing_lines.parquet`: `B1_market_close` total de-vig (19,189 games, half-line rate 0.988) and spread de-vig (half-line rate 0.987, odds covered 19,156); integer lines excluded.
- CoS-064 guardrail 1: real-vig closing/consensus or real Kalshi asks only; NCAAB `fs_parlay_legs` audit = 68286 rows, price_source={'book_game_contract': 68286}, translated_main_fair rows used = **0**.
- CoS-064 guardrail 2: ET slate dates via `start_utc -> America/New_York` for cbb games and `game_start_utc -> America/New_York` for quote logs; Nov 28-29 excluded from all historical folds; F1 = 2023-24 -> 2024-25, F2 = 2023-24..2024-25 -> 2025-26, F3 = Dec-2026 real asks.
- CoS-064 guardrail 3 / RFQ: single-leg NCAAB total and margin tickers only; zero multi-leg RFQ/SGP/nth-root smearing; DNP not applicable to game total/spread markets. Maker sim runs on `fbq404_work/shadow_sim.parquet` (10 dates < 15 required); maker cannot qualify for EDGE/DEPLOYABLE FIX.

## 2. Causal 3PA/3PT-luck features (t2735u-c)
- Per team-day: strictly prior rolling 10/5/15-game means (shifted, min 3/2/5), empirical-Bayes shrunk to expanding league prior (K=6). No same-game or future data.
- Defensive luck: `def_luck_pts = 3 * prior_def_3pa * (1-RHO) * (L_def_3pt_pct - prior_def_3pt_pct) * prior_poss` with RHO=0.25 (~75% noise). Positive when opponent 3PT% is lucky-low; high-3PA allowed x low opp-3PT% index `luck3_index = z(def_3pa) - z(def_3pt_pct)` and `luck3_inter = max(z_3pa,0)*max(-z_3pt,0)`.
- Offensive luck: `own_luck_pts = 3 * prior_own_3pa * (1-RHO) * (prior_own_3pt_pct - L_own_3pt_pct) * prior_poss`. Total regression signal = def_luck - own_luck; team overrating = def_luck + own_luck. Recency = last-5 minus last-15 defensive luck; volatility = rolling 10-game SD of 3PT%.
- Formal total models: TOT_LUCK_CORE / EXT / STRUCT. Formal spread models: SPR_LUCK_CORE / EXT / STRUCT (ticker-oriented team/opponent luck, dog x lucky-favorite fade interactions).

### Historical OOS vs B1_market_close (clustered bootstrap B=2000, BH global q)

| Fold | Market | Test season | Model | n | Brier model | Brier B1 | dBrier | CI_gid | CI_date | dLL | CI_gid | CI_date | p | q_BH | Pass |
|---|---|---|---|---:|---:|---:|---:|---|---|---:|---|---|---:|---:|---|
| F1 | total | 2024-25 | TOT_LUCK_CORE | 5687 | 0.2501 | 0.2499 | +0.0002 | [-0.0002,+0.0007] | [-0.0001,+0.0006] | +0.0005 | [-0.0003,+0.0013] | [-0.0003,+0.0012] | 0.514 | 1 | False |
| F1 | total | 2024-25 | TOT_LUCK_EXT | 5687 | 0.2510 | 0.2499 | +0.0012 | [+0.0002,+0.0022] | [+0.0002,+0.0021] | +0.0024 | [+0.0004,+0.0044] | [+0.0005,+0.0042] | 0.028 | 0.2738 | False |
| F1 | total | 2024-25 | TOT_LUCK_STRUCT | 5687 | 0.2511 | 0.2499 | +0.0012 | [+0.0001,+0.0024] | [+0.0001,+0.0023] | +0.0024 | [+0.0002,+0.0048] | [+0.0002,+0.0048] | 0.066 | 0.4498 | False |
| F1 | spread | 2024-25 | SPR_LUCK_CORE | 11374 | 0.2500 | 0.2499 | +0.0002 | [-0.0005,+0.0009] | [-0.0005,+0.0008] | +0.0004 | [-0.0009,+0.0018] | [-0.0009,+0.0016] | 1 | 1 | False |
| F1 | spread | 2024-25 | SPR_LUCK_EXT | 11374 | 0.2504 | 0.2499 | +0.0006 | [-0.0003,+0.0014] | [-0.0002,+0.0014] | +0.0011 | [-0.0006,+0.0027] | [-0.0004,+0.0027] | 0.296 | 0.883 | False |
| F1 | spread | 2024-25 | SPR_LUCK_STRUCT | 11374 | 0.2506 | 0.2499 | +0.0007 | [-0.0002,+0.0016] | [-0.0002,+0.0016] | +0.0014 | [-0.0005,+0.0032] | [-0.0004,+0.0033] | 0.242 | 0.8692 | False |
| F2 | total | 2025-26 | TOT_LUCK_CORE | 5642 | 0.2499 | 0.2500 | -0.0001 | [-0.0003,+0.0001] | [-0.0003,+0.0001] | -0.0002 | [-0.0007,+0.0003] | [-0.0007,+0.0003] | 0.758 | 1 | False |
| F2 | total | 2025-26 | TOT_LUCK_EXT | 5642 | 0.2502 | 0.2500 | +0.0002 | [-0.0005,+0.0009] | [-0.0005,+0.0009] | +0.0004 | [-0.0010,+0.0018] | [-0.0011,+0.0018] | 1 | 1 | False |
| F2 | total | 2025-26 | TOT_LUCK_STRUCT | 5642 | 0.2503 | 0.2500 | +0.0003 | [-0.0005,+0.0011] | [-0.0006,+0.0011] | +0.0006 | [-0.0011,+0.0022] | [-0.0013,+0.0023] | 1 | 1 | False |
| F2 | spread | 2025-26 | SPR_LUCK_CORE | 11244 | 0.2501 | 0.2500 | +0.0001 | [-0.0004,+0.0006] | [-0.0004,+0.0006] | +0.0002 | [-0.0008,+0.0012] | [-0.0008,+0.0012] | 1 | 1 | False |
| F2 | spread | 2025-26 | SPR_LUCK_EXT | 11244 | 0.2502 | 0.2500 | +0.0002 | [-0.0003,+0.0008] | [-0.0003,+0.0008] | +0.0005 | [-0.0007,+0.0017] | [-0.0007,+0.0017] | 0.806 | 1 | False |
| F2 | spread | 2025-26 | SPR_LUCK_STRUCT | 11244 | 0.2500 | 0.2500 | -0.0000 | [-0.0007,+0.0006] | [-0.0006,+0.0006] | +0.0000 | [-0.0014,+0.0013] | [-0.0013,+0.0013] | 1 | 1 | False |

### Creative t2735u univariate walk-forward tests (offset = logit B1_market_close)

| Market | Feature | F1 dBrier | F1 dLL | F1 p | F2 dBrier | F2 dLL | F2 p | Min p | Brier+LL better folds |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| spread | b2b_any | -0.0000 | +0.0000 | 0 | -0.0000 | +0.0000 | 0 | 0 | 0/2 |
| spread | close8 | -0.0000 | +0.0000 | 0 | -0.0000 | +0.0000 | 0 | 0 | 0/2 |
| spread | dog_x_opp_overrate | -0.0000 | -0.0001 | 1 | -0.0001 | -0.0002 | 0.118 | 0.118 | 2/2 |
| spread | dog_x_team_minus_opp | -0.0001 | -0.0003 | 0.518 | -0.0001 | -0.0002 | 0.746 | 0.518 | 2/2 |
| spread | dog_x_team_overrate | -0.0001 | -0.0002 | 0.434 | +0.0001 | +0.0001 | 1 | 0.434 | 1/2 |
| spread | early_season | -0.0000 | +0.0000 | 0 | -0.0000 | +0.0000 | 0 | 0 | 0/2 |
| spread | is_dog | +0.0002 | +0.0004 | 0.264 | +0.0001 | +0.0001 | 0.018 | 0.018 | 0/2 |
| spread | opp_def_2pt_pct | +0.0001 | +0.0002 | 0.274 | +0.0000 | +0.0001 | 0.6 | 0.274 | 0/2 |
| spread | opp_def_3pa | +0.0002 | +0.0003 | 0.224 | +0.0000 | +0.0001 | 0.55 | 0.224 | 0/2 |
| spread | opp_def_3pt_pct | -0.0002 | -0.0003 | 0.026 | +0.0000 | +0.0000 | 1 | 0.026 | 1/2 |
| spread | opp_def_luck_pts | -0.0001 | -0.0003 | 0.056 | +0.0000 | +0.0000 | 1 | 0.056 | 1/2 |
| spread | opp_luck3_index | -0.0000 | -0.0000 | 1 | +0.0001 | +0.0002 | 0.646 | 0.646 | 1/2 |
| spread | opp_net_tot_luck | +0.0001 | +0.0002 | 0.048 | +0.0000 | +0.0000 | 0.468 | 0.048 | 0/2 |
| spread | opp_overrate | -0.0001 | -0.0003 | 0.604 | -0.0001 | -0.0002 | 0.714 | 0.604 | 2/2 |
| spread | opp_own_3pt_pct | +0.0001 | +0.0002 | 0.876 | -0.0001 | -0.0002 | 0.26 | 0.26 | 1/2 |
| spread | opp_own_luck_pts | +0.0001 | +0.0002 | 0.938 | -0.0001 | -0.0002 | 0.304 | 0.304 | 1/2 |
| spread | rest_diff | -0.0000 | +0.0000 | 0 | -0.0000 | +0.0000 | 0 | 0 | 0/2 |
| spread | spread_abs | -0.0000 | +0.0000 | 0 | -0.0000 | +0.0000 | 0 | 0 | 0/2 |
| spread | team_def_2pt_pct | +0.0001 | +0.0002 | 0.292 | +0.0000 | +0.0001 | 0.612 | 0.292 | 0/2 |
| spread | team_def_3pa | +0.0002 | +0.0003 | 0.21 | +0.0000 | +0.0001 | 0.544 | 0.21 | 0/2 |
| spread | team_def_3pt_pct | -0.0002 | -0.0003 | 0.032 | +0.0000 | +0.0000 | 1 | 0.032 | 1/2 |
| spread | team_def_luck_pts | -0.0001 | -0.0003 | 0.048 | +0.0000 | +0.0000 | 1 | 0.048 | 1/2 |
| spread | team_luck3_index | -0.0000 | -0.0000 | 1 | +0.0001 | +0.0002 | 0.6 | 0.6 | 1/2 |
| spread | team_minus_opp_overrate | -0.0003 | -0.0005 | 0.538 | -0.0002 | -0.0004 | 0.66 | 0.538 | 2/2 |
| spread | team_net_tot_luck | +0.0001 | +0.0002 | 0.046 | +0.0000 | +0.0000 | 0.468 | 0.046 | 0/2 |
| spread | team_overrate | -0.0001 | -0.0003 | 0.554 | -0.0001 | -0.0002 | 0.738 | 0.554 | 2/2 |
| spread | team_own_3pt_pct | +0.0001 | +0.0002 | 0.818 | -0.0001 | -0.0002 | 0.28 | 0.28 | 1/2 |
| spread | team_own_luck_pts | +0.0001 | +0.0002 | 0.976 | -0.0001 | -0.0002 | 0.316 | 0.316 | 1/2 |
| spread | total_luck_net | -0.0000 | +0.0000 | 0 | -0.0000 | +0.0000 | 0 | 0 | 0/2 |
| total | 3pa_matchup_avg | +0.0000 | +0.0001 | 0.204 | -0.0000 | -0.0001 | 0.89 | 0.204 | 1/2 |
| total | b2b_any | -0.0000 | -0.0000 | 1 | -0.0000 | -0.0001 | 0.784 | 0.784 | 2/2 |
| total | close8 | -0.0001 | -0.0001 | 1 | -0.0001 | -0.0002 | 0.878 | 0.878 | 2/2 |
| total | def_2pt_pct_avg | +0.0003 | +0.0006 | 0.064 | -0.0000 | -0.0000 | 1 | 0.064 | 1/2 |
| total | def_3p_vol_avg | -0.0000 | -0.0000 | 0.99 | +0.0000 | +0.0000 | 1 | 0.99 | 1/2 |
| total | def_3pa_avg | +0.0000 | +0.0000 | 1 | +0.0001 | +0.0002 | 0.572 | 0.572 | 0/2 |
| total | def_3pt_pct_avg | +0.0001 | +0.0002 | 0.944 | -0.0001 | -0.0002 | 0.378 | 0.378 | 1/2 |
| total | def_ft_pct_avg | +0.0001 | +0.0003 | 0.766 | -0.0000 | -0.0001 | 1 | 0.766 | 1/2 |
| total | def_fta_rate_avg | +0.0000 | +0.0001 | 0.826 | +0.0000 | +0.0000 | 1 | 0.826 | 0/2 |
| total | def_luck_pts_avg | +0.0002 | +0.0004 | 0.676 | -0.0001 | -0.0002 | 0.516 | 0.516 | 1/2 |
| total | def_luck_recency_avg | +0.0000 | +0.0000 | 1 | -0.0000 | -0.0000 | 0.218 | 0.218 | 1/2 |
| total | early_season | +0.0000 | +0.0001 | 1 | +0.0001 | +0.0001 | 0.016 | 0.016 | 0/2 |
| total | luck3_index_avg | +0.0000 | +0.0000 | 1 | +0.0000 | +0.0000 | 0.148 | 0.148 | 0/2 |
| total | luck3_index_diff | +0.0003 | +0.0006 | 0.44 | +0.0002 | +0.0004 | 0.258 | 0.258 | 0/2 |
| total | luck3_inter_avg | +0.0005 | +0.0010 | 0.068 | -0.0000 | -0.0000 | 1 | 0.068 | 1/2 |
| total | luck_x_highpa_avg | +0.0005 | +0.0010 | 0.09 | -0.0000 | -0.0000 | 1 | 0.09 | 1/2 |
| total | own_3p_vol_avg | -0.0000 | -0.0000 | 1 | +0.0000 | +0.0000 | 1 | 1 | 1/2 |
| total | own_3pa_avg | -0.0000 | -0.0001 | 0.098 | -0.0000 | -0.0001 | 1 | 0.098 | 2/2 |
| total | own_3pt_pct_avg | +0.0000 | +0.0000 | 0.388 | +0.0000 | +0.0000 | 1 | 0.388 | 0/2 |
| total | own_luck_pts_avg | +0.0000 | +0.0000 | 0.422 | +0.0000 | +0.0000 | 1 | 0.422 | 0/2 |
| total | pace_avg | -0.0000 | -0.0000 | 1 | +0.0000 | +0.0000 | 1 | 1 | 1/2 |
| total | rest_diff | +0.0000 | +0.0000 | 0.756 | +0.0000 | +0.0000 | 1 | 0.756 | 0/2 |
| total | spread_abs | -0.0000 | -0.0000 | 1 | -0.0001 | -0.0002 | 0.39 | 0.39 | 2/2 |
| total | tot_luck_net_avg | -0.0000 | -0.0001 | 1 | -0.0001 | -0.0001 | 1 | 1 | 2/2 |
| total | tot_luck_net_diff | +0.0000 | +0.0001 | 1 | -0.0000 | -0.0000 | 1 | 1 | 1/2 |
| total | total_centered | +0.0000 | +0.0000 | 1 | -0.0000 | -0.0000 | 1 | 1 | 1/2 |
| total | tov_avg | +0.0000 | +0.0000 | 1 | +0.0000 | +0.0000 | 1 | 1 | 0/2 |

## 3. F3 Dec-2026 Kalshi panels
- KXNCAAMBTOTAL: pivot 11,075 rows / 675 events / 17 dates; final 6,484 tickers / 637 events / 637 gids / 17 ET dates; outcome agreement 1.00000; spread coverage 0.996; lines 103.5..205.5; unmatched events 0.
- KXNCAAMBSPREAD: pivot 8,346 rows / 675 events / 17 dates; team match rate 0.9986; final 5,552 tickers / 641 events / 641 gids / 17 ET dates; outcome agreement 0.99802; dog rows 2802, dog-main 649; lines 1.5..71.5; unmatched events 0.
- F3 calibration Brier: brier_TOT_LUCK_CORE=0.1284, brier_TOT_LUCK_EXT=0.1288, brier_TOT_LUCK_STRUCT=0.1287, brier_mid_total=0.1283, brier_SPR_LUCK_CORE=0.1057, brier_SPR_LUCK_EXT=0.1056, brier_SPR_LUCK_STRUCT=0.1056, brier_mid_spread=0.1059.

### F3 score vs Kalshi mid (all settled tickers; B=2000 clustered bootstrap; BH global q)

| Market | Subset | Model | n | Brier model | Brier mid | dBrier | CI_gid | CI_date | dLL | CI_gid | CI_date | p | q_BH | Pass |
|---|---|---|---:|---:|---:|---:|---|---|---:|---|---|---:|---:|---|
| total | all | TOT_LUCK_CORE | 6484 | 0.1284 | 0.1283 | +0.0001 | [-0.0002,+0.0003] | [-0.0003,+0.0003] | +0.0002 | [-0.0006,+0.0009] | [-0.0009,+0.0011] | 1 | 1 | False |
| total | main | TOT_LUCK_CORE | 642 | 0.2172 | 0.2171 | +0.0001 | [-0.0005,+0.0008] | [-0.0008,+0.0010] | +0.0003 | [-0.0011,+0.0018] | [-0.0016,+0.0022] | 1 | 1 | False |
| total | alt | TOT_LUCK_CORE | 5842 | 0.1186 | 0.1186 | +0.0000 | [-0.0001,+0.0002] | [-0.0003,+0.0003] | +0.0002 | [-0.0005,+0.0009] | [-0.0009,+0.0010] | 1 | 1 | False |
| total | alt_over | TOT_LUCK_CORE | 3184 | 0.1291 | 0.1291 | -0.0001 | [-0.0004,+0.0002] | [-0.0005,+0.0003] | -0.0002 | [-0.0012,+0.0008] | [-0.0016,+0.0009] | 1 | 1 | False |
| total | all | TOT_LUCK_EXT | 6484 | 0.1288 | 0.1283 | +0.0005 | [-0.0001,+0.0011] | [-0.0000,+0.0011] | +0.0014 | [-0.0005,+0.0033] | [-0.0001,+0.0033] | 0.128 | 0.6626 | False |
| total | main | TOT_LUCK_EXT | 642 | 0.2183 | 0.2171 | +0.0012 | [-0.0002,+0.0029] | [-0.0004,+0.0026] | +0.0026 | [-0.0007,+0.0062] | [-0.0011,+0.0056] | 0.288 | 0.883 | False |
| total | alt | TOT_LUCK_EXT | 5842 | 0.1189 | 0.1186 | +0.0004 | [-0.0002,+0.0009] | [-0.0001,+0.0009] | +0.0012 | [-0.0006,+0.0031] | [-0.0003,+0.0031] | 0.212 | 0.8111 | False |
| total | alt_over | TOT_LUCK_EXT | 3184 | 0.1295 | 0.1291 | +0.0003 | [-0.0005,+0.0011] | [-0.0004,+0.0011] | +0.0010 | [-0.0017,+0.0036] | [-0.0014,+0.0035] | 0.916 | 1 | False |
| total | all | TOT_LUCK_STRUCT | 6484 | 0.1287 | 0.1283 | +0.0004 | [-0.0002,+0.0011] | [-0.0001,+0.0011] | +0.0011 | [-0.0009,+0.0034] | [-0.0006,+0.0035] | 0.406 | 1 | False |
| total | main | TOT_LUCK_STRUCT | 642 | 0.2185 | 0.2171 | +0.0014 | [-0.0004,+0.0032] | [-0.0002,+0.0028] | +0.0031 | [-0.0008,+0.0070] | [-0.0005,+0.0060] | 0.188 | 0.7736 | False |
| total | alt | TOT_LUCK_STRUCT | 5842 | 0.1189 | 0.1186 | +0.0003 | [-0.0003,+0.0008] | [-0.0002,+0.0010] | +0.0009 | [-0.0011,+0.0029] | [-0.0009,+0.0033] | 0.734 | 1 | False |
| total | alt_over | TOT_LUCK_STRUCT | 3184 | 0.1293 | 0.1291 | +0.0002 | [-0.0006,+0.0010] | [-0.0007,+0.0012] | +0.0008 | [-0.0019,+0.0035] | [-0.0022,+0.0039] | 1 | 1 | False |
| spread | all | SPR_LUCK_CORE | 5552 | 0.1057 | 0.1059 | -0.0002 | [-0.0006,+0.0002] | [-0.0004,+0.0000] | -0.0005 | [-0.0017,+0.0007] | [-0.0011,+0.0004] | 0.496 | 1 | False |
| spread | dog | SPR_LUCK_CORE | 2802 | 0.0904 | 0.0904 | -0.0000 | [-0.0005,+0.0005] | [-0.0006,+0.0005] | -0.0001 | [-0.0017,+0.0016] | [-0.0016,+0.0013] | 1 | 1 | False |
| spread | dog_main | SPR_LUCK_CORE | 649 | 0.1429 | 0.1425 | +0.0004 | [-0.0005,+0.0013] | [-0.0007,+0.0013] | +0.0008 | [-0.0016,+0.0032] | [-0.0020,+0.0031] | 0.998 | 1 | False |
| spread | fav | SPR_LUCK_CORE | 2750 | 0.1213 | 0.1217 | -0.0004 | [-0.0010,+0.0001] | [-0.0010,+0.0004] | -0.0009 | [-0.0025,+0.0006] | [-0.0025,+0.0014] | 0.51 | 1 | False |
| spread | all | SPR_LUCK_EXT | 5552 | 0.1056 | 0.1059 | -0.0004 | [-0.0008,+0.0000] | [-0.0006,-0.0001] | -0.0009 | [-0.0020,+0.0002] | [-0.0016,+0.0001] | 0.154 | 0.7133 | False |
| spread | dog | SPR_LUCK_EXT | 2802 | 0.0903 | 0.0904 | -0.0001 | [-0.0006,+0.0003] | [-0.0006,+0.0003] | -0.0005 | [-0.0019,+0.0009] | [-0.0018,+0.0007] | 1 | 1 | False |
| spread | dog_main | SPR_LUCK_EXT | 649 | 0.1426 | 0.1425 | +0.0000 | [-0.0008,+0.0009] | [-0.0009,+0.0009] | -0.0001 | [-0.0024,+0.0021] | [-0.0028,+0.0023] | 1 | 1 | False |
| spread | fav | SPR_LUCK_EXT | 2750 | 0.1211 | 0.1217 | -0.0006 | [-0.0012,-0.0000] | [-0.0012,+0.0002] | -0.0013 | [-0.0028,+0.0003] | [-0.0030,+0.0011] | 0.26 | 0.8767 | False |
| spread | all | SPR_LUCK_STRUCT | 5552 | 0.1056 | 0.1059 | -0.0004 | [-0.0009,+0.0001] | [-0.0007,-0.0000] | -0.0009 | [-0.0023,+0.0005] | [-0.0018,+0.0002] | 0.184 | 0.7736 | False |
| spread | dog | SPR_LUCK_STRUCT | 2802 | 0.0903 | 0.0904 | -0.0002 | [-0.0008,+0.0004] | [-0.0008,+0.0004] | -0.0007 | [-0.0026,+0.0010] | [-0.0025,+0.0008] | 1 | 1 | False |
| spread | dog_main | SPR_LUCK_STRUCT | 649 | 0.1428 | 0.1425 | +0.0003 | [-0.0007,+0.0013] | [-0.0008,+0.0011] | +0.0008 | [-0.0018,+0.0035] | [-0.0019,+0.0031] | 1 | 1 | False |
| spread | fav | SPR_LUCK_STRUCT | 2750 | 0.1212 | 0.1217 | -0.0005 | [-0.0012,+0.0002] | [-0.0011,+0.0002] | -0.0010 | [-0.0029,+0.0009] | [-0.0027,+0.0013] | 0.628 | 1 | False |

### F3 real-ask taker ROI (spread<=0.05, exact ceil 7%*(1-p) taker fee, edge>1c, 15+ ET dates gate)

| Market | Subset | Model | Trades | Dates | Yes share | Win rate | Avg edge | Avg price | ROI | CI_gid | CI_date | p | q_BH | Dates>=15 | Pass |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---|---|
| total | all | TOT_LUCK_CORE | 0 | 0 | NA | NA | NA | NA | NA | [NA,NA] | [NA,NA] | NA | NA | False | False |
| total | main | TOT_LUCK_CORE | 0 | 0 | NA | NA | NA | NA | NA | [NA,NA] | [NA,NA] | NA | NA | False | False |
| total | alt | TOT_LUCK_CORE | 0 | 0 | NA | NA | NA | NA | NA | [NA,NA] | [NA,NA] | NA | NA | False | False |
| total | alt_over | TOT_LUCK_CORE | 0 | 0 | NA | NA | NA | NA | NA | [NA,NA] | [NA,NA] | NA | NA | False | False |
| total | all | TOT_LUCK_EXT | 176 | 16 | 0.30 | 0.369 | 0.020 | 0.432 | -0.1807 | [-0.4077,+0.0636] | [-0.3527,+0.0242] | 0.137 | 0.6698 | True | False |
| total | main | TOT_LUCK_EXT | 62 | 16 | 0.27 | 0.435 | 0.022 | 0.460 | -0.0927 | [-0.3490,+0.1761] | [-0.2965,+0.1732] | 0.486 | 1 | True | False |
| total | alt | TOT_LUCK_EXT | 114 | 13 | 0.31 | 0.333 | 0.020 | 0.417 | -0.2336 | [-0.4985,+0.0495] | [-0.4308,+0.0077] | 0.092 | 0.5397 | False | False |
| total | alt_over | TOT_LUCK_EXT | 89 | 13 | 0.26 | 0.292 | 0.020 | 0.394 | -0.2919 | [-0.6374,+0.0842] | [-0.5791,+0.0047] | 0.132 | 0.6638 | False | False |
| total | all | TOT_LUCK_STRUCT | 201 | 15 | 0.35 | 0.398 | 0.020 | 0.456 | -0.1604 | [-0.3609,+0.0566] | [-0.3327,+0.0953] | 0.184 | 0.7736 | True | False |
| total | main | TOT_LUCK_STRUCT | 70 | 15 | 0.37 | 0.357 | 0.022 | 0.472 | -0.2739 | [-0.4923,-0.0538] | [-0.4473,-0.0408] | 0.02 | 0.22 | True | False |
| total | alt | TOT_LUCK_STRUCT | 131 | 15 | 0.34 | 0.420 | 0.020 | 0.447 | -0.0961 | [-0.3359,+0.1355] | [-0.3098,+0.2218] | 0.481 | 1 | True | False |
| total | alt_over | TOT_LUCK_STRUCT | 89 | 15 | 0.29 | 0.371 | 0.020 | 0.412 | -0.1379 | [-0.4746,+0.2222] | [-0.4608,+0.3458] | 0.476 | 1 | True | False |
| spread | all | SPR_LUCK_CORE | 45 | 12 | 0.22 | 0.311 | 0.015 | 0.455 | -0.3440 | [-0.6967,+0.0950] | [-0.6540,+0.1580] | 0.167 | 0.7536 | False | False |
| spread | dog | SPR_LUCK_CORE | 24 | 8 | 0.17 | 0.167 | 0.017 | 0.455 | -0.6482 | [-0.9191,-0.1981] | [-0.8962,-0.3112] | 0.016 | 0.2011 | False | False |
| spread | dog_main | SPR_LUCK_CORE | 14 | 8 | 0.21 | 0.214 | 0.017 | 0.456 | -0.5495 | [-1.0000,+0.0417] | [-0.8894,+0.0684] | 0.069 | 0.4498 | False | False |
| spread | fav | SPR_LUCK_CORE | 21 | 7 | 0.29 | 0.476 | 0.013 | 0.455 | +0.0030 | [-0.6696,+0.5799] | [-0.4547,+0.8183] | 0.968 | 1 | False | False |
| spread | all | SPR_LUCK_EXT | 45 | 12 | 0.31 | 0.444 | 0.018 | 0.438 | -0.0272 | [-0.3959,+0.4129] | [-0.3341,+0.7909] | 0.957 | 1 | False | False |
| spread | dog | SPR_LUCK_EXT | 13 | 5 | 0.23 | 0.308 | 0.021 | 0.456 | -0.3517 | [-0.8358,+0.3333] | [-0.7033,+1.3958] | 0.418 | 1 | False | False |
| spread | dog_main | SPR_LUCK_EXT | 7 | 5 | 0.43 | 0.286 | 0.022 | 0.400 | -0.3174 | [-1.0000,+0.8382] | [-1.0000,+1.6490] | 0.686 | 1 | False | False |
| spread | fav | SPR_LUCK_EXT | 32 | 11 | 0.34 | 0.500 | 0.017 | 0.430 | +0.1119 | [-0.3693,+0.6641] | [-0.2171,+0.7680] | 0.642 | 1 | False | False |
| spread | all | SPR_LUCK_STRUCT | 108 | 13 | 0.48 | 0.519 | 0.018 | 0.444 | +0.1198 | [-0.1134,+0.3777] | [-0.1179,+0.4437] | 0.322 | 0.9141 | False | False |
| spread | dog | SPR_LUCK_STRUCT | 44 | 9 | 0.45 | 0.455 | 0.018 | 0.438 | -0.0025 | [-0.3994,+0.3636] | [-0.4024,+0.4907] | 0.967 | 1 | False | False |
| spread | dog_main | SPR_LUCK_STRUCT | 21 | 9 | 0.67 | 0.381 | 0.018 | 0.417 | -0.1238 | [-0.5531,+0.3237] | [-0.5310,+0.5153] | 0.705 | 1 | False | False |
| spread | fav | SPR_LUCK_STRUCT | 64 | 10 | 0.50 | 0.562 | 0.017 | 0.449 | +0.2016 | [-0.1007,+0.4806] | [-0.0309,+0.5486] | 0.189 | 0.7736 | False | False |

## 4. Maker fill-conditional simulation (shadow_sim.parquet, B=2000)
- shadow_sim covers 10 dates (<15 required); maker gate cannot qualify; rows=3501, games=323, dates=10.

| Cell | n | n_fill | Fill rate | y_all | y_fill | AS (y_fill-y_all) | ROI fill | CI_gid | CI_date | p | q_BH | Dates>=15 |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---|
| KXNCAAMBTOTAL|yes|bid | 871 | 94 | 0.108 | 0.475 | +0.596 | +0.120 | +0.1417 | [-0.1325,+0.3719] | [-0.1544,+0.4436] | 0.2719 | 0.8768 | False |
| KXNCAAMBTOTAL|yes|bid1c | 871 | 161 | 0.185 | 0.475 | +0.534 | +0.059 | +0.0651 | [-0.1404,+0.2537] | [-0.2058,+0.3250] | 0.4828 | 1 | False |
| KXNCAAMBTOTAL|no|bid | 887 | 112 | 0.126 | 0.545 | +0.375 | -0.170 | -0.1489 | [-0.3741,+0.1049] | [-0.3176,+0.1282] | 1 | 1 | False |
| KXNCAAMBTOTAL|no|bid1c | 887 | 219 | 0.247 | 0.545 | +0.406 | -0.138 | -0.1059 | [-0.2644,+0.0618] | [-0.2570,+0.0989] | 1 | 1 | False |
| KXNCAAMBSPREAD|yes|bid | 863 | 117 | 0.136 | 0.483 | +0.607 | +0.124 | +0.1829 | [-0.0489,+0.3986] | [-0.0423,+0.3776] | 0.1079 | 0.5937 | False |
| KXNCAAMBSPREAD|yes|bid1c | 863 | 219 | 0.254 | 0.483 | +0.571 | +0.088 | +0.1141 | [-0.0270,+0.2598] | [-0.0164,+0.2263] | 0.08296 | 0.5215 | False |
| KXNCAAMBSPREAD|no|bid | 880 | 129 | 0.147 | 0.543 | +0.628 | +0.085 | +0.0475 | [-0.1182,+0.2137] | [-0.0516,+0.2085] | 0.3558 | 0.994 | False |
| KXNCAAMBSPREAD|no|bid1c | 880 | 218 | 0.248 | 0.543 | +0.578 | +0.035 | -0.0156 | [-0.1433,+0.1096] | [-0.0757,+0.0730] | 1 | 1 | False |

## 5. Frozen evaluator + blind recompute (primary F3 total predictions)
- Primary total model: `TOT_LUCK_CORE`. Temp prediction CSV + eval JSON + claimed JSON deleted after verification: True.
- frozen_evaluator ran=True returncode=0; blind_recompute ran=True returncode=0. Frozen variant recorded status=discard (verification-only proxy at mid prices, not an EDGE claim).
- blind_recompute parsed: result=`REPRO_OK_NO_EDGE`, reproduction_ok=True, brier_skill_vs_market=-0.000399, n_recomputed=6484; claimed metrics matched within tol (blocks=[]).

## 6. Multiplicity, gates, and verdict
- Formal cells with finite p: 180; global BH and Holm applied across all formal cells; family BH stored in JSON.
- Historical matched models beating B1_market_close on both F1 & F2 (Brier + log-loss, both clustered CIs <0, q_BH<=0.05): [] (F1 []; F2 []).
- F3 score vs Kalshi mid pass models: [] (0 cells); F3 real-ask ROI pass models: [] (0 cells); maker AS cut: False.
- Gate result: **NO EDGE** - hist_matched=[]; F3 score vs Kalshi mid pass models=[]; F3 real-ask ROI pass models=[]; maker AS cut=False. Pass-178 rule note: 0 models beat Kalshi mid on F3 score; Pass 178 rule -> NO EDGE.

## 7. What we checked / limitations / next hypothesis
- Checked: zero gid overlap between train/test seasons; ET dates; Nov 28-29 excluded; real-vig total and spread closing de-vig; full global quote_time_log coverage; outcome agreement results.jsonl vs game scores for both total and spread panels; real Kalshi asks spread<=0.05 with exact ceil fees; maker fill-conditional AS simulation.
- Limitations: historical F1/F2 have no local Kalshi mid series, so F1/F2 head-to-head is strictly vs real-vig B1_market_close and F3 is strictly vs Kalshi mid; F3 snapshot uses nearest-to-T-60 within 5..240 minutes; Kalshi margin ladder only posts positive 'wins by over' lines so dog coverage from historical closing spread is mapped to dog margin tickers; shadow maker sim has 10 dates (<15) so maker is diagnostic only.
- Next hypothesis: if F3 under-dispersion or dog-side mispricing persists, test direct Kalshi margin-curve residual scaling and cross-market total/spread consistency filters with pre-registered WF folds.

## Artifacts
- Script: `research/freebuff_runs/fbq695_ncaab_f3_three_point_defense_luck_regression_alt_totals.py`
- Report: `research/freebuff_runs/fbq695_ncaab_f3_three_point_defense_luck_regression_alt_totals.md`
- Metrics: `research/freebuff_runs/fbq695_ncaab_f3_three_point_defense_luck_regression_alt_totals.json`
- MASTER_FINDINGS append: `research/freebuff_runs/MASTER_FINDINGS.md` (5-line verified summary)
