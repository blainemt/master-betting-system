# FBQ-597: NBA Hidden Box-Score Luck — Playmakers with Cold Teammate 3PT% (L5-L10) -> AST YES Reversion (35-70c)

- **Verdict:** `NO EDGE` | EDGE=False | DEPLOYABLE_FIX=False | F3 coverage gate=True
- **Gates detail:** hist matched=False (F1=False, F2=False; market baseline specs=0); F3 Kalshi-mid score pass=False (0 tests); PBP aux pass=False (0); F3 taker both-cluster pass=False (15d=0, gid-only=0); maker pass=False (0); |Delta_AS| reduction pass=False (n=0)
- **Multiplicity:** tests=898 (with p=898); BH<=0.05=260; Holm<=0.05=0; family BH<=0.05=248
- **F3 coverage:** quote_time_log unique legs=65,573, ET dates=24 (2026-12-03 00:00:00..2026-12-26 00:00:00); results rows=30,802, settled dates=23; settled NBA AST legs=2,562 over 16 ET dates; ET slate dates, Nov 28-29 excluded; real Kalshi asks only; exact ceil taker fee; spread<=0.05; DNP excluded.
- **Guardrails:** zero translated_main_fair / synthetic fair==ask rows; historical real-vig consensus_main + odds_hist multi-book >=2 devig; maker sim via `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet` (rows=9989, dates=10); raw shadow_quotes.db not touched; read-only SQLite ?mode=ro only; no live/API/secrets/bets/git push.

## 1. Data & Fixed Split
- Inputs: `fs_nba_base.parquet`, `fs_parlay_legs.parquet`, `data/nba_factors/player_features.pkl`, 2026-27 raw box JSONs (`data/raw/nba_v2/box`, `data/raw/nba_box`, guardian backfill box, UTC->America/New_York ET slate_date), `data/odds_hist.db` (`?mode=ro`), Dec-2026 `quote_time_log` + `results.jsonl`, `data/nba_factors/summary_slim/*.json`, 2026-27 Oct-Nov stats PBP parquet, `fbq404_work/shadow_sim.parquet`, `maker_fill_simulator.py`.
- F1: 2023-24 -> 2024-25; F2: 2023-24..2024-25 -> 2025-26; F3: Dec-2026 real Kalshi asks (ET slate dates), Nov 28-29 excluded, zero gid overlap.
- Real-vig audits: consensus_main={'total_rows': 949971, 'nba_rows': 779307, 'nba_translated_main_fair_banned': 631421, 'nba_consensus_main_rows': 147886, 'fair_eq_ask_rate': 0.0, 'base_join_match_rate': 1.0}; odds_hist={'source': 'data/odds_hist.db prop_lines (read-only URI ?mode=ro)', 'n_rows_raw': 91079, 'n_books_distinct': 13, 'consensus_rows': 17631, 'n_books_min': 2, 'frac_over_under_sum_gt_1': 1.0, 'note': 'per-book devig fair_over=io/(io+iu) at latest snapshot (closing), averaged across >=2 books; zero translated_main_fair or synthetic fair==ask rows used.'}
- Causal feature groups: hist=36, cold=+16, creative=+16; PBP aux=7.
- t2735u creative variables: {'feature_groups': {'hist': ['min_5', 'min_10', 'min_20', 'pts_5', 'pts_10', 'pts_20', 'tpm_5', 'tpm_10', 'tpa_10', 'tov_10', 'fga_10', 'fta_10', 'usage_10', 'ast_5', 'ast_10', 'ast_20', 'ast36_5', 'ast36_10', 'ast36_20', 'ast_share_10', 'ast_per_fgm_20', 'ast_share_ast_20', 'ast_sd10', 'n_prior_games', 'rest_days', 'b2b', 'games_last7', 'team_pace_10', 'team_tpa_rate_10', 'team_ast_per_fgm_10', 'opp_pace_10', 'opp_ast_per_fgm_10', 'is_g', 'is_f', 'is_c', 'starter'], 'cold': ['tm3p_5', 'tm3p_10', 'tm3p_20', 'tm3p_base', 'tm3p_cold_5', 'tm3p_cold_10', 'tm3p_cold_20', 'tm_lost3_5', 'tm_lost3_10', 'ast_luck_5', 'ast_luck_10', 'ast_dip_5', 'ast_dip_10', 'cold_ast_lost_10', 'cold_ast_lost_5', 'ast36_mom_10'], 'creative': ['cold_x_dip_10', 'cold_x_dip_5', 'cold_x_dip_20', 'cold_flag_x_dip', 'lost_ast_x_dip', 'cold_x_vol_10', 'ast_exposure_3p', 'cold_ast_reversion_score', 'cold_ast_reversion_score5', 'tm3p_low_flag', 'cold2pp_flag', 'ast_dip_flag', 'is_playmaker', 'pm_cold_dip', 'ast_dip_norm', 'cold_x_dip_norm']}, 'pbp_aux': ['pbp_ast3_share_5', 'pbp_ast3_share_10', 'pbp_ast3_pg_10', 'pbp_ast_pg_10', 'pbp_team_3pt_ast_share_10', 'pbp_ast3_x_cold_10', 'pbp_lost3_x_ast3_10']}

## 2. Historical OOS F1/F2 Summaries (AST real-vig panels, vs B1_market_close)
| panel | fold | n_train | n_test | band35_70 | games | hit | mkt_brier | ResidLogit | HGB | NB2 |
|---|---|---|---|---|---|---|---|---|---|---|
| main_consensus | F1 | 6115 | 6241 | 6176 | 433 | 0.482 | 0.2448 | 0.2468 | 0.2504 | 0.2591 |
| main_consensus | F2 | 12356 | 5638 | 5601 | 428 | 0.480 | 0.2446 | 0.2454 | 0.2466 | 0.2511 |
| odds_hist_alt | F1 | 5970 | 5679 | 5653 | 432 | 0.480 | 0.2450 | 0.2475 | 0.2505 | 0.2601 |
| odds_hist_alt | F2 | 11649 | 5229 | 5211 | 422 | 0.474 | 0.2445 | 0.2453 | 0.2462 | 0.2516 |

## 3. Historical OOS Pass Tables (matched F1 & F2, BH q<=0.05 vs B1_market_close)
- No matched F1&F2 spec passed vs B1_market_close.
Top near-pass historical tests (lowest q_BH):
| panel | fold | model | metric | band | baseline | cl | n | delta | CI | p | q_BH |
|---|---|---|---|---|---|---|---|---|---|---|---|
| odds_hist_alt | F1 | Uni_ast_dip_flag | logloss | all | B1_market_close | gid | 5679 | -0.000982 | [-0.001620, -0.000340] | 0.0010 | 0.0050 |
| main_consensus | F1 | ResidLogit_full | brier | band35_70 | B1_market_close | gid | 6176 | 0.002018 | [0.000796, 0.003187] | 0.0010 | 0.0050 |
| main_consensus | F1 | ResidLogit_full | brier | band35_70 | B1_market_close | date | 6176 | 0.002018 | [0.000875, 0.003198] | 0.0010 | 0.0050 |
| main_consensus | F2 | HGB_cold | brier | all | B1_market_close | gid | 5638 | 0.002168 | [0.000894, 0.003438] | 0.0010 | 0.0050 |
| main_consensus | F2 | HGB_cold | brier | band35_70 | B1_market_close | gid | 5601 | 0.002230 | [0.000966, 0.003488] | 0.0010 | 0.0050 |
| main_consensus | F2 | HGB_cold | brier | band35_70 | B1_market_close | date | 5601 | 0.002230 | [0.001013, 0.003502] | 0.0010 | 0.0050 |
| main_consensus | F2 | HGB_hist | brier | all | B1_market_close | gid | 5638 | 0.002787 | [0.001494, 0.004067] | 0.0010 | 0.0050 |
| main_consensus | F2 | HGB_hist | brier | all | B1_market_close | date | 5638 | 0.002787 | [0.001357, 0.004181] | 0.0010 | 0.0050 |
| main_consensus | F2 | HGB_hist | brier | band35_70 | B1_market_close | gid | 5601 | 0.002850 | [0.001485, 0.004226] | 0.0010 | 0.0050 |
| main_consensus | F2 | HGB_hist | brier | band35_70 | B1_market_close | date | 5601 | 0.002850 | [0.001366, 0.004277] | 0.0010 | 0.0050 |
| main_consensus | F1 | HGB_hist | brier | band35_70 | B1_market_close | gid | 6176 | 0.003517 | [0.001995, 0.004969] | 0.0010 | 0.0050 |
| main_consensus | F1 | HGB_hist | brier | band35_70 | B1_market_close | date | 6176 | 0.003517 | [0.002002, 0.004955] | 0.0010 | 0.0050 |
| main_consensus | F1 | HGB_hist | brier | all | B1_market_close | gid | 6241 | 0.003608 | [0.002196, 0.005107] | 0.0010 | 0.0050 |
| main_consensus | F1 | HGB_hist | brier | all | B1_market_close | date | 6241 | 0.003608 | [0.002100, 0.005054] | 0.0010 | 0.0050 |
| main_consensus | F2 | HGB_full | logloss | all | B1_market_close | gid | 5638 | 0.004066 | [0.001337, 0.006750] | 0.0010 | 0.0050 |
| main_consensus | F2 | HGB_cold | logloss | all | B1_market_close | gid | 5638 | 0.004541 | [0.002069, 0.007152] | 0.0010 | 0.0050 |
| main_consensus | F2 | HGB_cold | logloss | band35_70 | B1_market_close | gid | 5601 | 0.004673 | [0.002110, 0.007266] | 0.0010 | 0.0050 |
| main_consensus | F2 | HGB_cold | logloss | band35_70 | B1_market_close | date | 5601 | 0.004673 | [0.002076, 0.007186] | 0.0010 | 0.0050 |
| odds_hist_alt | F1 | HGB_cold | brier | all | B1_market_close | gid | 5679 | 0.005238 | [0.003179, 0.007226] | 0.0010 | 0.0050 |
| odds_hist_alt | F1 | HGB_cold | brier | all | B1_market_close | date | 5679 | 0.005238 | [0.002998, 0.007390] | 0.0010 | 0.0050 |

## 4. PBP Auxiliary Chronological Split (2025-26 H1 -> H2)
| n_train | n_test | band35_70 | mkt_brier | pbp_brier | mkt_brier_35_70 | pbp_brier_35_70 |
|---|---|---|---|---|---|---|
| 5372 | 4854 | 4830 | 0.2447 | 0.2511 | 0.2448 | 0.2511 |
- PBP summary_slim covers 2025-26 (plus 2 Oct-2026 games); 2026-27 stats PBP ends Nov 30, before all F3 Dec dates; F3 PBP features use rolling prior through Nov 30 only (no Dec PBP feed).

## 5. F3 Real-Kalshi Summaries & Taker ROI Arms
| stat | legs | games | dates | band35_70 | hit | brier_mid | ResidLogit | HGB | NB2 | PBP |
|---|---|---|---|---|---|---|---|---|---|---|
| ast | 2562 | 104 | 16 | 208 | 0.400 | 0.1268 | 0.1276 | 0.1867 | 0.1297 | 0.1284 |
| arm | n | games | dates | avg_px | hit | ROI | 95% CI (gid) | p | q_BH |
|---|---|---|---|---|---|---|---|---|---|
| NB2_full_edge5_KXNBAAST | 39 | 31 | 13 | 0.601 | 0.718 | 15.70% | [-7.38%, 35.71%] | 0.1769 | 0.2964 |
| pure_yes_50_70_KXNBAAST | 111 | 73 | 13 | 0.650 | 0.748 | 11.54% | [0.14%, 22.73%] | 0.0490 | 0.1517 |
| NB2_full_edge2_KXNBAAST | 65 | 47 | 14 | 0.606 | 0.692 | 10.51% | [-6.08%, 26.49%] | 0.2199 | 0.3399 |
| pure_yes_35_70_KXNBAAST | 208 | 94 | 15 | 0.527 | 0.543 | -0.67% | [-12.35%, 10.82%] | 0.9065 | 0.9219 |
| pure_yes_35_70_reversion_score | 79 | 54 | 15 | 0.506 | 0.481 | -8.50% | [-28.86%, 12.79%] | 0.3928 | 0.4697 |
| pure_yes_35_70_dip10_pos | 81 | 56 | 15 | 0.507 | 0.469 | -10.94% | [-31.11%, 8.15%] | 0.2729 | 0.3847 |
| pure_yes_35_70_cold_any | 41 | 27 | 12 | 0.508 | 0.415 | -21.48% | [-46.50%, 4.64%] | 0.1059 | 0.2379 |
| pure_yes_35_50_KXNBAAST | 99 | 62 | 15 | 0.388 | 0.313 | -23.25% | [-45.54%, -0.83%] | 0.0390 | 0.1246 |
| pure_yes_35_70_cold_lostast05 | 41 | 29 | 13 | 0.495 | 0.366 | -29.01% | [-56.86%, 1.58%] | 0.0680 | 0.1938 |

## 6. Maker Fill-Conditional Simulation & Adverse Selection
- Shadow cache rows=9989, ET dates=10 (2026-12-08, 2026-12-09, 2026-12-10, 2026-12-11, 2026-12-12...); strict min ask <= L at bid and bid+1c; maker fee 0.0175 ceil; raw shadow_quotes.db offloaded and not touched.
| arm | n_matched | dates | n_fill_bid | fill_rate | y_fill | AS_bid | ROI_fill |
|---|---|---|---|---|---|---|---|
| pure_yes_35_50_KXNBAAST | 34 | 8 | 7 | 0.206 | 0.429 | 0.1050 | 2.74% |
| pure_yes_35_70_KXNBAAST | 69 | 8 | 15 | 0.217 | 0.533 | -0.0029 | -1.11% |
| pure_yes_50_70_KXNBAAST | 36 | 7 | 8 | 0.222 | 0.625 | -0.0972 | -3.29% |
- |Delta_AS| reduction pass=False (n=0); examples: []

## 7. Frozen Evaluator / Blind Recompute
- Primary F3 diagnostic variants: ['F3_AST_35_70_ResidLogit_full_YES', 'F3_AST_35_70_HGB_full_YES', 'F3_AST_35_70_PBP_ResidLogit_YES']
- Pred rows evaluated=624; blind_recompute={"result": "PROMOTE_OK", "preds": "deleted_temp_file", "preds_sha256": "cddb190147840129275579c2ee211dca93a99869d8ad65009aba94ddc2e49189", "claimed": "deleted_temp_file", "tol": 0.01, "n_recomputed": 208, "split": {"status": "CLEAN", "checks": ["dates parseable (2026-12-03 .. 2026-12-23)"]}, "comparisons": [{"claim_path": "n", "metric": "n", "claimed_raw": 208, "claimed": "deleted_temp_file", "units": "count", "recomputed": 208, "diff": 0.0, "status": "MATCH"}, {"claim_path": "brier", "metric": "brier", "claimed_raw": 0.21060613, "claimed": "deleted_temp_file", "units": "fraction", "recomputed

## 8. Why It Missed / Next Hypothesis
- EDGE=False because F3 full coverage gate=True, matched F1&F2 Brier/logloss pass vs B1_market_close=False (F1=False, F2=False; matched specs=0), F3 Kalshi-mid score pass=False (0 tests), F3 taker both-cluster positive ROI pass=False (15+ ET-date pass=0), maker pass=False (shadow dates=10). DEPLOYABLE_FIX=False from matched F1&F2 Brier/log-loss pass=False AND (F3 Kalshi-mid score pass=False OR |Delta_AS| reduction pass=False). Best F3 taker arm (gid): NB2_full_edge5_KXNBAAST n=39 dates=13 ROI=0.1570 q_BH=0.2964. Closest hist q_BH=0.0050 (main_consensus/ResidLogit_full/brier/band35_70). No synthetic prices or single-date F3 slices were used.
- Next: Re-test the cold-teammate-3PT x AST-dip composite on a refreshed Dec-2026/Jan-2027 panel with passer-level potential-assist tracking data (true passes leading to missed 3PT shots) and a 20+ ET-date shadow maker quote cache; current box/PBP feeds lack passer IDs on missed shots, so coldness and AST luck are box-score proxies.

## 9. Limitations
- F3 legs are real Kalshi asks only (spread<=0.05, ask_valid, pregame, nearest T-60 snapshot, exact ceil taker fee 0.07, DNP excluded); Nov 28-29 excluded; ET slate_date = game_start_utc -> America/New_York; zero translated_main_fair or synthetic fair==ask rows.
- Historical main-line prices come from fs_parlay_legs consensus_main (real-vig, fair==ask rate 0); odds_hist multi-book >=2 devig closing consensus provides the alt-rung sensitivity panel. Historical Kalshi mid is unavailable in the book panel; F1/F2 use B1_market_close and F3 uses real Kalshi mid_yes, so beating both baselines is checked per-period where each exists.
- PBP summary_slim covers 2025-26 (plus 2 Oct-2026 games); 2026-27 stats PBP ends Nov 30 before all F3 Dec dates, so F3 PBP uses rolling prior through Nov 30 only. No passer ID exists on missed shots in the available PBP feeds, so teammate 3PT coldness and AST luck use strictly prior box-score teammate 3P% excluding the player, expected-vs-actual 3PM, and AST residual vs team-FGM baseline.
- Causal features use strictly earlier dates (shift(1)/merge_asof allow_exact_matches=False); box dates converted UTC->ET for 2026-27; F1/F2 gid overlap zero.
- Maker fill-conditional cache fbq404_work/shadow_sim.parquet covers 10 ET dates, so maker arms overlap part of F3 and cannot satisfy a 15+ date maker EDGE condition; raw shadow_quotes.db was offloaded and not touched. Taker arms cover the full F3 AST panel.
- Bootstrap inference uses B=2000 game- and ET-date-clustered resamples; BH and Holm multiplicity correction is applied across all formal tests.
