# FBQ-491: NBA Hidden Locks (35-70c) — Opponent Blitz/Trap x Short-Roll Big & Secondary-Creator AST/PTS Spikes

- **Verdict:** `NO EDGE` | EDGE=False | DEPLOYABLE_FIX=False | F3 coverage gate=True
- **Gates detail:** hist matched=False (F1=False, F2=False; market baseline specs=0); PBP aux pass=False (0); F3 taker both-cluster pass=False (15d=0, gid-only=0); maker pass=False (0); |Delta_AS| reduction pass=False (n=0)
- **Multiplicity:** tests=802 (with p=802); BH<=0.05=397; Holm<=0.05=0; family BH<=0.05=413
- **F3 coverage:** quote_time_log unique legs=65,197, ET dates=23 (2026-12-03 00:00:00..2026-12-25 00:00:00); results rows=30,799, settled dates=22; settled NBA PTS/AST legs=6,045; ET slate dates, Nov 28-29 excluded; real Kalshi asks only; exact ceil taker fee; spread<=0.05; DNP excluded.
- **Guardrails:** zero translated_main_fair / synthetic fair==ask rows; historical real-vig consensus from odds_hist multi-book >=2 devig; maker sim via `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet` (rows=9989, dates=10); raw shadow_quotes.db not touched; read-only SQLite ?mode=ro only; no live/API/secrets/bets/git push.

## 1. Data & Fixed Split
- Inputs: `fs_nba_base.parquet`, `data/nba_factors/player_features.pkl`, 2026-27 raw box JSONs (UTC->America/New_York ET slate_date), `data/odds_hist.db` (`?mode=ro`), Dec-2026 `quote_time_log` + `results.jsonl`, `data/nba_factors/summary_slim/*.json`, 2026-27 Oct-Nov stats PBP parquet, `fbq404_work/shadow_sim.parquet`, `maker_fill_simulator.py`.
- F1: 2023-24 -> 2024-25; F2: 2023-24..2024-25 -> 2025-26; F3: Dec-2026 real Kalshi asks (ET slate dates), Nov 28-29 excluded, zero gid overlap.
- Real-vig audit: {'source': 'data/odds_hist.db prop_lines (read-only URI ?mode=ro)', 'n_rows_raw': 238232, 'n_books_distinct': 13, 'consensus_rows': 46429, 'n_books_min': 2, 'frac_over_under_sum_gt_1': 1.0, 'note': 'per-book devig fair_over=io/(io+iu) at latest snapshot (closing), averaged across >=2 books; zero translated_main_fair or synthetic fair==ask rows used.'}
- Causal feature groups: hist=41, blitz=+8, pos=+19, creative=+13; PBP aux=10.
- t2735u creative variables: {'feature_groups': {'hist': ['min_5', 'min_10', 'min_20', 'pts_5', 'pts_10', 'pts_20', 'ast_5', 'ast_10', 'ast_20', 'ast36_5', 'ast36_10', 'ast36_20', 'pts36_5', 'pts36_10', 'pts36_20', 'tpm_10', 'tov_10', 'stl_10', 'fga_10', 'fta_10', 'usage_10', 'ast_share_10', 'pts_share_10', 'min_share_10', 'pts_sd10', 'ast_sd10', 'min_sd10', 'n_prior_games', 'rest_days', 'b2b', 'games_last7', 'team_pace_10', 'team_ast_per_fgm_10', 'team_tpa_rate_10', 'opp_pace_10', 'opp_ast_per_fgm_10', 'opp_tpa_rate_10', 'is_g', 'is_f', 'is_c', 'starter'], 'blitz': ['opp_blitz_z', 'opp_blitz_press_z', 'opp_def_stl100_10', 'opp_def_tovforced100_10', 'opp_allow_ast_per_fgm_10', 'opp_allow_tpa_rate_10', 'opp_allow_fta_rate_10', 'opp_def_pts_per100_10'], 'pos': ['is_big', 'sec_creator', 'star_prior', 'vac_min_prev', 'vac_ast_prev', 'vac_pts_prev', 'vac_usg_prev', 'vac_n_prev', 'vac_star_out_prev', 'vac_c_out_prev', 'vac_big_ast_prev', 'vac_big_min_prev', 'missed_prev_game', 'first_back', 'return_min_lift', 'is_big_x_vac_min', 'is_big_x_vac_ast', 'sec_x_vac_min', 'opp_ast_x_big'], 'creative': ['sr_big_pts', 'sr_big_ast', 'sr_big_pts_spike', 'sr_big_ast_spike', 'sec_ast_spike', 'blitz_x_big_ast', 'blitz_x_big_pts', 'blitz_x_sec_ast', 'blitz_x_sr_big_pts', 'blitz_x_sr_big_ast', 'blitz_x_sec_ast_spike', 'blitz_x_vac_big_ast', 'blitz_trap_env']}, 'pbp_aux': ['pbp_stl_rate_10', 'pbp_tov_forced_rate_10', 'pbp_badpass_rate_10', 'pbp_ast_allowed_rate_10', 'pbp_rim_allowed_rate_10', 'pbp_three_allowed_rate_10', 'pbp_pressure', 'pbp_pressure_x_big_ast', 'pbp_pressure_x_sec_ast', 'pbp_ast_allowed_x_big']}

## 2. Historical OOS F1/F2 Summaries (alt rungs, vs B1_market_close)
| stat | fold | n_train | n_test | band35_70 | games | hit | mkt_brier | NB2 | ResidLogit | HGB | B1_cont |
|---|---|---|---|---|---|---|---|---|---|---|---|
| pts | F1 | 4864 | 2358 | 2358 | 428 | 0.493 | 0.2490 | 0.2616 | 0.2538 | 0.2538 | 0.2732 |
| pts | F2 | 7222 | 2018 | 2018 | 420 | 0.481 | 0.2471 | 0.2609 | 0.2502 | 0.2559 | 0.2747 |
| ast | F1 | 1221 | 490 | 489 | 303 | 0.465 | 0.2397 | 0.2400 | 0.2417 | 0.2518 | 0.2531 |
| ast | F2 | 1711 | 547 | 542 | 314 | 0.431 | 0.2437 | 0.2635 | 0.2591 | 0.2618 | 0.2754 |

## 3. Historical OOS Pass Tables (matched F1 & F2, BH q<=0.05 vs B1_market_close)
- No matched F1&F2 spec passed vs B1_market_close.
Top near-pass historical tests (lowest q_BH):
| stat | fold | model | metric | band | baseline | cl | n | delta | CI | p | q_BH |
|---|---|---|---|---|---|---|---|---|---|---|---|
| pts | F2 | HGB_hist | brier | all_alt | B1_market_close | gid | 2018 | 0.004509 | [0.002065, 0.006914] | 0.0010 | 0.0039 |
| pts | F1 | ResidLogit_full | brier | all_alt | B1_market_close | gid | 2358 | 0.004876 | [0.002086, 0.007893] | 0.0010 | 0.0039 |
| pts | F1 | ResidLogit_full | brier | band35_70 | B1_market_close | gid | 2358 | 0.004876 | [0.002042, 0.007901] | 0.0010 | 0.0039 |
| pts | F1 | HGB_blitz | brier | all_alt | B1_market_close | gid | 2358 | 0.004963 | [0.001503, 0.008262] | 0.0010 | 0.0039 |
| pts | F2 | HGB_blitz | brier | all_alt | B1_market_close | gid | 2018 | 0.005550 | [0.002811, 0.008487] | 0.0010 | 0.0039 |
| pts | F2 | HGB_blitz | brier | all_alt | B1_market_close | date | 2018 | 0.005550 | [0.002661, 0.008489] | 0.0010 | 0.0039 |
| pts | F2 | HGB_blitz | brier | band35_70 | B1_market_close | gid | 2018 | 0.005550 | [0.002792, 0.008582] | 0.0010 | 0.0039 |
| pts | F2 | HGB_blitz | brier | band35_70 | B1_market_close | date | 2018 | 0.005550 | [0.002633, 0.008587] | 0.0010 | 0.0039 |
| pts | F1 | HGB_hist | brier | all_alt | B1_market_close | gid | 2358 | 0.006096 | [0.002457, 0.009525] | 0.0010 | 0.0039 |
| pts | F1 | HGB_hist | brier | band35_70 | B1_market_close | gid | 2358 | 0.006096 | [0.002550, 0.009561] | 0.0010 | 0.0039 |
| pts | F1 | HGB_hist | brier | band35_70 | B1_market_close | date | 2358 | 0.006096 | [0.002415, 0.009724] | 0.0010 | 0.0039 |
| pts | F2 | HGB_pos | brier | all_alt | B1_market_close | gid | 2018 | 0.006221 | [0.003309, 0.009219] | 0.0010 | 0.0039 |
| pts | F2 | HGB_pos | brier | all_alt | B1_market_close | date | 2018 | 0.006221 | [0.003488, 0.009290] | 0.0010 | 0.0039 |
| pts | F2 | HGB_pos | brier | band35_70 | B1_market_close | gid | 2018 | 0.006221 | [0.003455, 0.009089] | 0.0010 | 0.0039 |
| pts | F2 | HGB_pos | brier | band35_70 | B1_market_close | date | 2018 | 0.006221 | [0.003447, 0.009211] | 0.0010 | 0.0039 |
| pts | F2 | HGB_full | brier | all_alt | B1_market_close | gid | 2018 | 0.008805 | [0.005539, 0.012101] | 0.0010 | 0.0039 |
| pts | F2 | HGB_full | brier | all_alt | B1_market_close | date | 2018 | 0.008805 | [0.005494, 0.012103] | 0.0010 | 0.0039 |
| pts | F2 | HGB_full | brier | band35_70 | B1_market_close | gid | 2018 | 0.008805 | [0.005622, 0.012123] | 0.0010 | 0.0039 |
| pts | F2 | HGB_full | brier | band35_70 | B1_market_close | date | 2018 | 0.008805 | [0.005465, 0.012133] | 0.0010 | 0.0039 |
| pts | F2 | HGB_hist | logloss | all_alt | B1_market_close | gid | 2018 | 0.009181 | [0.004225, 0.014405] | 0.0010 | 0.0039 |

## 4. PBP Auxiliary Chronological Split (2025-26 H1 -> H2)
| stat | n_train | n_test | band35_70 | mkt_brier | pbp_brier | mkt_brier_35_70 | pbp_brier_35_70 |
|---|---|---|---|---|---|---|---|
| pts | 978 | 940 | 940 | 0.2480 | 0.2780 | 0.2480 | 0.2780 |
| ast | 286 | 238 | 235 | 0.2455 | 0.3312 | 0.2458 | 0.3312 |
- PBP summary_slim covers 2025-26 season (plus 2 Oct-2026 games); 2026-27 stats PBP ends Nov 30, before all F3 Dec dates; so F3 PBP features use rolling last-10 through Nov 30 only (no Dec PBP).

## 5. F3 Real-Kalshi Summaries & Taker ROI Arms
| stat | legs | games | dates | band35_70 | hit | brier_mid | NB2 | ResidLogit | HGB | PBP |
|---|---|---|---|---|---|---|---|---|---|---|
| pts | 3483 | 104 | 16 | 266 | 0.391 | 0.1445 | 0.1485 | 0.1457 | 0.1717 | 0.1499 |
| ast | 2562 | 104 | 16 | 208 | 0.400 | 0.1268 | 0.1308 | 0.1322 | 0.1831 | 0.2083 |
| arm | stat | n | games | dates | avg_px | hit | ROI | 95% CI (gid) | p | q_BH |
|---|---|---|---|---|---|---|---|---|---|---|
| NB2_full_creative_big_vac_ALL | ALL | 37 | 24 | 12 | 0.606 | 0.730 | 16.63% | [-4.76%, 37.44%] | 0.1089 | 0.1783 |
| NB2_full_edge5_KXNBAAST | ast | 65 | 52 | 12 | 0.619 | 0.723 | 13.12% | [-4.27%, 29.62%] | 0.1189 | 0.1893 |
| HGB_full_edge2_KXNBAAST | ast | 33 | 27 | 14 | 0.463 | 0.545 | 12.92% | [-21.09%, 42.42%] | 0.4248 | 0.5874 |
| pure_yes_50_70_KXNBAAST | ast | 111 | 73 | 13 | 0.650 | 0.748 | 11.54% | [-0.19%, 22.97%] | 0.0530 | 0.0981 |
| NB2_full_edge2_KXNBAAST | ast | 85 | 62 | 13 | 0.613 | 0.706 | 11.46% | [-1.62%, 24.22%] | 0.0900 | 0.1538 |
| NB2_full_creative_blitz_env_ALL | ALL | 93 | 57 | 15 | 0.613 | 0.699 | 10.43% | [-3.00%, 23.42%] | 0.1319 | 0.2087 |
| NB2_full_creative_blitz_spike_ALL | ALL | 51 | 38 | 13 | 0.617 | 0.686 | 7.73% | [-10.91%, 26.07%] | 0.4338 | 0.5937 |
| HGB_full_creative_blitz_env_ALL | ALL | 40 | 31 | 14 | 0.492 | 0.550 | 7.32% | [-20.49%, 34.20%] | 0.6017 | 0.7623 |
| NB2_full_edge5_ALL | ALL | 110 | 67 | 15 | 0.619 | 0.655 | 2.37% | [-11.13%, 15.15%] | 0.7306 | 0.8733 |
| ResidLogit_full_edge2_ALL | ALL | 36 | 29 | 14 | 0.501 | 0.528 | 1.28% | [-31.91%, 32.77%] | 0.9605 | 1.0000 |
| PBP_aux_edge5_KXNBAAST | ast | 200 | 92 | 15 | 0.527 | 0.550 | 0.61% | [-11.88%, 12.17%] | 0.9155 | 1.0000 |
| pure_yes_50_70_ALL | ALL | 218 | 89 | 15 | 0.651 | 0.674 | 0.42% | [-8.65%, 10.23%] | 0.9145 | 1.0000 |
| PBP_aux_edge2_KXNBAAST | ast | 203 | 93 | 15 | 0.527 | 0.547 | -0.11% | [-12.63%, 11.08%] | 0.9545 | 1.0000 |
| NB2_full_edge2_ALL | ALL | 142 | 77 | 15 | 0.611 | 0.627 | -0.65% | [-11.83%, 10.67%] | 0.9085 | 1.0000 |
| pure_yes_35_70_KXNBAAST | ast | 208 | 94 | 15 | 0.527 | 0.543 | -0.67% | [-12.57%, 10.75%] | 0.8946 | 1.0000 |
| HGB_full_edge2_ALL | ALL | 58 | 41 | 14 | 0.485 | 0.500 | -1.02% | [-23.16%, 23.77%] | 0.9505 | 1.0000 |
| PBP_aux_edge5_ALL | ALL | 314 | 97 | 15 | 0.514 | 0.525 | -1.57% | [-12.93%, 9.67%] | 0.7996 | 0.9334 |
| NB2_full_creative_sec_creator_ALL | ALL | 55 | 39 | 12 | 0.629 | 0.636 | -1.99% | [-19.39%, 16.08%] | 0.8366 | 0.9612 |
| pure_yes_35_50_KXNBAPTS | pts | 161 | 72 | 15 | 0.395 | 0.404 | -2.71% | [-22.36%, 17.17%] | 0.7846 | 0.9186 |
| pure_yes_35_70_ALL | ALL | 474 | 99 | 15 | 0.511 | 0.511 | -3.78% | [-12.49%, 4.76%] | 0.4058 | 0.5748 |
| PBP_aux_edge2_ALL | ALL | 343 | 97 | 15 | 0.511 | 0.510 | -3.86% | [-14.46%, 6.37%] | 0.4528 | 0.6113 |
| PBP_aux_edge5_KXNBAPTS | pts | 114 | 63 | 15 | 0.491 | 0.482 | -5.66% | [-23.18%, 12.10%] | 0.5297 | 0.6863 |
| pure_yes_35_70_KXNBAPTS | pts | 266 | 89 | 15 | 0.498 | 0.485 | -6.35% | [-18.69%, 5.97%] | 0.3008 | 0.4468 |
| PBP_aux_edge2_KXNBAPTS | pts | 140 | 71 | 15 | 0.487 | 0.457 | -9.74% | [-25.21%, 6.32%] | 0.2189 | 0.3344 |
| pure_yes_35_50_ALL | ALL | 260 | 85 | 15 | 0.392 | 0.369 | -10.45% | [-26.91%, 5.08%] | 0.1779 | 0.2765 |
| pure_yes_50_70_KXNBAPTS | pts | 107 | 65 | 14 | 0.653 | 0.598 | -11.07% | [-26.15%, 2.26%] | 0.1149 | 0.1851 |
| NB2_full_edge5_KXNBAPTS | pts | 45 | 33 | 13 | 0.620 | 0.556 | -13.13% | [-33.49%, 7.20%] | 0.2169 | 0.3320 |
| NB2_full_edge2_KXNBAPTS | pts | 57 | 39 | 13 | 0.607 | 0.509 | -18.88% | [-38.90%, 0.36%] | 0.0560 | 0.1027 |
| pure_yes_35_50_KXNBAAST | ast | 99 | 62 | 15 | 0.388 | 0.313 | -23.25% | [-45.04%, 0.29%] | 0.0540 | 0.0993 |

## 6. Maker Fill-Conditional Simulation & Adverse Selection
- Shadow cache rows=9989, ET dates=10 (2026-12-08, 2026-12-09, 2026-12-10, 2026-12-11, 2026-12-12...); strict min ask <= L at bid and bid+1c; maker fee 0.0175 ceil; raw shadow_quotes.db offloaded and not touched.
| arm | n_matched | dates | n_fill_bid | fill_rate | y_fill | AS_bid | ROI_fill |
|---|---|---|---|---|---|---|---|
| pure_yes_35_50_KXNBAAST | 34 | 8 | 7 | 0.206 | 0.429 | 0.1050 | 2.74% |
| NB2_full_edge5_ALL | 32 | 7 | 8 | 0.250 | 0.625 | 0.0000 | 0.00% |
| pure_yes_35_70_KXNBAAST | 69 | 8 | 15 | 0.217 | 0.533 | -0.0029 | -1.11% |
| PBP_aux_edge2_KXNBAAST | 67 | 8 | 15 | 0.224 | 0.533 | -0.0040 | -1.11% |
| PBP_aux_edge5_KXNBAAST | 66 | 8 | 15 | 0.227 | 0.533 | -0.0121 | -1.11% |
| pure_yes_50_70_KXNBAAST | 36 | 7 | 8 | 0.222 | 0.625 | -0.0972 | -3.29% |
| pure_yes_50_70_ALL | 66 | 7 | 20 | 0.303 | 0.600 | -0.0818 | -5.73% |
| pure_yes_50_70_KXNBAPTS | 30 | 7 | 12 | 0.400 | 0.583 | -0.0500 | -7.41% |
| PBP_aux_edge5_ALL | 111 | 8 | 30 | 0.270 | 0.467 | -0.0378 | -9.03% |
| pure_yes_35_70_ALL | 160 | 8 | 45 | 0.281 | 0.444 | -0.0368 | -11.62% |
| PBP_aux_edge2_ALL | 119 | 8 | 31 | 0.261 | 0.452 | -0.0526 | -12.06% |
| NB2_full_edge2_ALL | 41 | 7 | 10 | 0.244 | 0.500 | -0.0854 | -13.19% |
| pure_yes_35_70_KXNBAPTS | 91 | 7 | 30 | 0.330 | 0.400 | -0.0396 | -17.47% |
| PBP_aux_edge5_KXNBAPTS | 45 | 7 | 15 | 0.333 | 0.400 | -0.0444 | -17.81% |
| pure_yes_35_50_ALL | 95 | 8 | 25 | 0.263 | 0.320 | -0.0168 | -19.19% |
| PBP_aux_edge2_KXNBAPTS | 52 | 7 | 16 | 0.308 | 0.375 | -0.0865 | -23.37% |
| pure_yes_35_50_KXNBAPTS | 61 | 7 | 18 | 0.295 | 0.278 | -0.0665 | -28.37% |
- |Delta_AS| reduction pass=False (n=0); examples: []

## 7. Frozen Evaluator / Blind Recompute
- Primary F3 diagnostic variants: ['F3_pts_35_70_ResidLogit_full_YES', 'F3_pts_35_70_HGB_full_YES', 'F3_ast_35_70_ResidLogit_full_YES', 'F3_ast_35_70_HGB_full_YES', 'F3_PTSAST_35_70_ResidLogit_full_YES']
- Pred rows evaluated=1422; blind_recompute={"result": "PROMOTE_OK", "preds": "deleted_temp_file", "preds_sha256": "49876f445e625d4bbb908b8bfe9fbcddce7bc2d80d3b3f80ebf65f37e8c789cf", "claimed": "deleted_temp_file", "tol": 0.01, "n_recomputed": 474, "split": {"status": "CLEAN", "checks": ["dates parseable (2026-12-03 .. 2026-12-23)"]}, "comparisons": [{"claim_path": "n", "metric": "n", "claimed_raw": 474, "claimed": "deleted_temp_file", "units": "count", "recomputed": 474, "diff": 0.0, "status": "MATCH"}, {"claim_path": "brier", "metric": "brier", "claimed_raw": 0.23015051, "claimed": "deleted_temp_file", "units": "fraction", "recomputed

## 8. Why It Missed / Next Hypothesis
- EDGE=False because F3 full coverage gate=True, matched F1&F2 Brier/logloss pass vs B1_market_close=False (F1=False, F2=False; matched specs=0), F3 taker both-cluster positive ROI pass=False (15+ ET-date pass=0), maker pass=False (shadow dates=10). DEPLOYABLE_FIX=False from matched F1&F2 Brier/log-loss pass=False or |Delta_AS| reduction pass=False (n=0). Best F3 taker arm (gid): NB2_full_creative_big_vac_ALL n=37 dates=12 ROI=0.1663 q_BH=0.1783. Closest hist q_BH=0.0039 (NB2_hist/brier/all_alt). No synthetic prices or single-date F3 slices were used.
- Next: Re-test the blitz/trap x short-roll big / secondary-creator composite in a forward shadow-lock panel on 20+ ET dates with a refreshed maker quote cache (current cache covers 10 ET dates), and add explicit PBP double-team/trap event tags if a 2026-27 Dec PBP feed becomes available.

## 9. Limitations
- F3 legs are real Kalshi asks only (spread<=0.05, ask_valid, pregame, nearest T-60 snapshot, exact ceil taker fee 0.07, DNP excluded); Nov 28-29 excluded; ET slate_date = game_start_utc -> America/New_York; zero translated_main_fair or synthetic fair==ask rows.
- Historical alt-rung market prices come from odds_hist.db multi-book (>=2 books) devigged closing consensus; fs_parlay_legs consensus_main is main-line only and translated_main_fair is banned and unused. Historical panel is restricted to alt rungs (line != fs_nba_base main line).
- PBP summary_slim covers 2025-26 (plus 2 Oct-2026 games); 2026-27 stats PBP ends Nov 30 before all F3 Dec dates, so F3 PBP uses rolling prior-10 through Nov 30 only. No explicit double-team/trap text exists in the PBP feeds; blitz/trap proxies use steals, bad-pass/lost-ball turnovers forced, assist-per-FGM allowed, 3PA/rim rates allowed.
- Causal features use strictly earlier dates (shift(1)/merge_asof allow_exact_matches=False); box dates converted UTC->ET for 2026-27; F1/F2 gid overlap zero.
- Maker fill-conditional cache fbq404_work/shadow_sim.parquet covers 9 ET dates (Dec 8-21), so maker arms overlap part of F3 and cannot satisfy a 15+ date maker EDGE condition; raw shadow_quotes.db was offloaded and not touched. Taker arms cover the full F3 panel.
- Bootstrap inference uses B=2000 game- and ET-date-clustered resamples; BH and Holm multiplicity correction is applied across all formal tests.
