# FBQ-549: NBA Transition & Fast-Break Frequency Asymmetry — Opponent Live-Ball TOV Rate x Wing Transition Share -> PTS & 3PM YES (35-70c)

- **Verdict:** `NO EDGE` | EDGE=False | DEPLOYABLE_FIX=False | F3 coverage gate=True
- **Gates detail:** hist matched=False (F1=False, F2=False; market baseline specs=0); PBP aux pass=False (0); F3 taker both-cluster pass=False (15d=0, gid-only=0); maker pass=False (0); |Delta_AS| reduction pass=False (n=0)
- **Multiplicity:** tests=588 (with p=588); BH<=0.05=302; Holm<=0.05=0; family BH<=0.05=331; B=2000 gid/ET-date clustered bootstrap
- **F3 coverage:** quote_time_log unique legs=65,198, ET dates=23 (2026-12-03 00:00:00..2026-12-25 00:00:00); results rows=30,799, settled dates=22; settled NBA PTS/3PM legs=6,959; ET slate dates, Nov 28-29 excluded; real Kalshi asks only; exact ceil taker fee; spread<=0.05; DNP excluded.
- **Guardrails:** zero translated_main_fair / synthetic fair==ask rows; historical real-vig consensus from odds_hist multi-book >=2 devig; maker sim via `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet` (rows=9989, dates=10); raw shadow_quotes.db not touched; read-only SQLite ?mode=ro only; no live/API/secrets/bets/git push.

## 1. Data & Fixed Split
- Inputs: `fs_nba_base.parquet`, `data/nba_factors/player_features.pkl`, 2026-27 raw box JSONs (UTC->America/New_York ET slate_date), `data/odds_hist.db` (`?mode=ro`), Dec-2026 `quote_time_log` + `results.jsonl`, `data/nba_factors/summary_slim/*.json` PBP (2025-26), 2026-27 Oct-Nov stats PBP parquet, `fbq404_work/shadow_sim.parquet`, `maker_fill_simulator.py`.
- F1: 2023-24 -> 2024-25; F2: 2023-24..2024-25 -> 2025-26; F3: Dec-2026 real Kalshi asks (ET slate dates), Nov 28-29 excluded, zero gid overlap.
- Hist alt-rung panel: rows=11,087; by season/stat={"('2023-24', 'pts')": 4864, "('2023-24', 'tpm')": 1066, "('2024-25', 'pts')": 2358, "('2024-25', 'tpm')": 297, "('2025-26', 'pts')": 2018, "('2025-26', 'tpm')": 484}; band35_70=8886; feature coverage `pts_10`=0.984, `tpm_10`=0.984.
- PBP transition audit: {"pbp_summary_team_games": 2474, "pbp_stats26_team_games": 897, "pbp_summary_player_games": 25460, "pbp_stats26_player_games": 6123, "pbp_team_dates": 206, "pbp_date_min": "2025-10-21", "pbp_date_max": "2026-11-30", "note": "live-ball TOV forced = steals + bad-pass/lost-ball TOV (non-dead-ball), transition shot = own shot <=8s after forced live-ball TOV; rolling prior-10 strictly earlier dates; 2025-26 summary_slim + 2026-27 Oct-Nov stats PBP."}
- Real-vig odds_hist audit: {"source": "data/odds_hist.db prop_lines (read-only URI ?mode=ro)", "n_rows_raw": 264977, "n_books_distinct": 13, "consensus_rows": 47624, "n_books_min": 2, "frac_over_under_sum_gt_1": 1.0, "note": "per-book devig fair_over=io/(io+iu) at latest snapshot (closing), averaged across >=2 books; zero translated_main_fair or synthetic fair==ask rows used."}
- F3 series coverage: {"KXNBAPTS": {"settled_rows": 3483, "tickers": 3483, "games": 104, "et_dates": 16, "date_min": "2026-12-03", "date_max": "2026-12-23"}, "KXNBA3PT": {"settled_rows": 3476, "tickers": 3476, "games": 104, "et_dates": 16, "date_min": "2026-12-03", "date_max": "2026-12-23"}}

## 2. Hypothesis & Feature Groups
- **Hypothesis:** opponent live-ball turnover creation (steals + bad-pass/lost-ball TOV forced) fuels transition/fast-break scoring for wings/guards (PTS) and transition trailer 3PA/3PM (3PM) more than half-court post bigs. Causal features: box-score live-ball TOV-forced proxy (opponent steals + TOV forced per 100 poss prior-10) x wing transition-scoring proxy (prior tpm36 + stl36 + pts36), plus PBP rolling prior-10 live-ball TOV forced and <=8s transition shot/3PA/3PM rates (2025-26 summary + 2026-27 Oct-Nov stats PBP).
- **Creative t2735u additions:** ['trans_asym_3pa', 'trans_asym_wing_tpm', 'fastbreak_env_box', 'wing_fastbreak_slope', 'fastbreak_env_frac', 'trans_asym_x_pace']
- **PBP features:** ['opp_pbp_live_tov_10', 'opp_pbp_trans_shot_rate_10', 'opp_pbp_trans_3pa_rate_10', 'opp_pbp_trans_3pm_rate_10', 'opp_pbp_trans_pts_rate_10', 'team_pbp_trans_shot_rate_10', 'team_pbp_trans_3pa_rate_10', 'team_pbp_trans_3pm_rate_10', 'pbp_pl_trans_shot_share_10', 'pbp_pl_trans_3pa_share_10', 'pbp_pl_trans_3pm_rate_10', 'pbp_pl_trans_pts_rate_10', 'pbp_trans_asym', 'pbp_trans_asym_style', 'pbp_trans_x_3pa', 'pbp_trans_x_wing_tpm', 'pbp_trans_x_plshare', 'pbp_trans_x_pl3pm', 'pbp_fast_env']
- **Feature groups:** hist (prior rolling box) -> trans (+box transition asymmetry) -> full (+creative interactions); PBP aux adds rolling PBP transition rates and interactions.

## 3. Historical OOS F1/F2 vs B1_market_close
| stat | fold | n_train | n_test | n_35-70 | gid_overlap | mkt_Brier | B1_cont | ResidFull | HGBFull | ResidTrans |
|---|---|---|---|---|---|---|---|---|---|---|
| pts | F1 | 4864 | 2358 | 2358 | 0 | 0.2490 | 0.2732 | 0.2530 | 0.2565 | 0.2529 |
| pts | F2 | 7222 | 2018 | 2018 | 0 | 0.2471 | 0.2747 | 0.2496 | 0.2494 | 0.2499 |
| tpm | F1 | 1066 | 297 | 282 | 0 | 0.2277 | 0.2435 | 0.2596 | 0.2633 | 0.2550 |
| tpm | F2 | 1363 | 484 | 414 | 0 | 0.2282 | 0.2383 | 0.2392 | 0.2486 | 0.2355 |

## 4. PBP Auxiliary Chronological Split (2025-26 H1 -> H2)
| stat | n_train | n_test | n_35-70 | brier_mkt | brier_pbp | brier_mkt_35-70 | brier_pbp_35-70 |
|---|---|---|---|---|---|---|---|
| pts | 1009 | 940 | 940 | 0.2480 | 0.2635 | 0.2480 | 0.2635 |
| tpm | 257 | 212 | 190 | 0.2361 | 0.2637 | 0.2387 | 0.2642 |

## 5. F3 Dec-2026 Real Kalshi (PTS/3PM 35-70c YES)
| stat | legs | dates | n_35-70 | mid_Brier | ResidFull | HGBFull | PBP_Resid |
|---|---|---|---|---|---|---|---|
| pts | 3483 | 16 | 266 | 0.1445 | 0.1451 | 0.1722 | 0.1688 |
| tpm | 3476 | 16 | 180 | 0.1344 | 0.1402 | 0.1739 | 0.1662 |

Taker arms (top 20 by gid-clustered ROI; exact ceil fee):
| arm | stat | n | dates | avg_px | hit | ROI | CI_gid | CI_date | q_BH |
|---|---|---|---|---|---|---|---|---|---|
| HGB_full_edge2_KXNBA3PT | tpm | 32 | 11 | 0.422 | 0.500 | 12.99% | [-27.50%, 54.98%] | [-22.62%, 47.18%] | 0.6549 |
| HGB_full_edge5_ALL | ALL | 33 | 12 | 0.436 | 0.515 | 12.96% | [-24.77%, 49.64%] | [-26.20%, 57.26%] | 0.6135 |
| NB2_full_edge2_KXNBA3PT | tpm | 54 | 13 | 0.576 | 0.630 | 5.59% | [-15.35%, 25.33%] | [-15.18%, 26.65%] | 0.6871 |
| pure_yes_50_70_KXNBA3PT | tpm | 91 | 16 | 0.670 | 0.725 | 5.18% | [-7.67%, 16.84%] | [-9.40%, 15.85%] | 0.5166 |
| HGB_full_edge2_ALL | ALL | 52 | 15 | 0.457 | 0.481 | 0.77% | [-29.71%, 29.50%] | [-29.59%, 33.24%] | 1.0000 |
| pure_yes_35_70_KXNBA3PT | tpm | 180 | 16 | 0.528 | 0.550 | 0.30% | [-10.96%, 12.97%] | [-16.77%, 14.48%] | 1.0000 |
| pure_yes_35_50_KXNBAPTS | pts | 161 | 15 | 0.395 | 0.404 | -2.71% | [-24.21%, 17.48%] | [-26.14%, 21.72%] | 0.8604 |
| pure_yes_50_70_ALL | ALL | 198 | 16 | 0.660 | 0.657 | -3.50% | [-13.79%, 5.72%] | [-14.71%, 6.26%] | 0.5976 |
| pure_yes_35_70_ALL | ALL | 446 | 16 | 0.510 | 0.511 | -3.57% | [-12.33%, 5.17%] | [-13.70%, 5.16%] | 0.5500 |
| pure_yes_35_50_ALL | ALL | 250 | 16 | 0.391 | 0.392 | -4.63% | [-18.91%, 10.52%] | [-19.33%, 13.75%] | 0.6998 |
| NB2_full_edge2_ALL | ALL | 116 | 15 | 0.588 | 0.578 | -4.96% | [-17.83%, 8.89%] | [-20.46%, 8.00%] | 0.5902 |
| pure_yes_35_70_KXNBAPTS | pts | 266 | 15 | 0.498 | 0.485 | -6.35% | [-18.45%, 5.31%] | [-17.39%, 4.89%] | 0.3800 |
| pure_yes_35_50_KXNBA3PT | tpm | 89 | 14 | 0.384 | 0.371 | -8.21% | [-30.23%, 15.33%] | [-41.07%, 21.21%] | 0.6135 |
| NB2_full_edge5_KXNBAPTS | pts | 49 | 13 | 0.612 | 0.571 | -9.62% | [-28.41%, 8.51%] | [-29.82%, 8.19%] | 0.3706 |
| pure_yes_50_70_KXNBAPTS | pts | 107 | 14 | 0.653 | 0.598 | -11.07% | [-26.11%, 2.58%] | [-23.62%, 3.44%] | 0.1739 |
| NB2_full_edge5_ALL | ALL | 83 | 14 | 0.593 | 0.542 | -11.61% | [-26.25%, 3.31%] | [-24.40%, -0.61%] | 0.1873 |
| NB2_full_edge2_KXNBAPTS | pts | 62 | 13 | 0.598 | 0.532 | -13.84% | [-31.35%, 4.14%] | [-33.36%, 9.04%] | 0.2017 |
| NB2_full_edge5_KXNBA3PT | tpm | 34 | 11 | 0.566 | 0.500 | -14.70% | [-42.11%, 11.74%] | [-39.16%, 10.63%] | 0.3777 |

## 6. Maker Fill-Conditional Simulation & Adverse Selection
- Shadow cache rows=9989; ET dates=['2026-12-08', '2026-12-09', '2026-12-10', '2026-12-11', '2026-12-12', '2026-12-13', '2026-12-16', '2026-12-17', '2026-12-18', '2026-12-21'] (strict min ask <= L at bid and bid+1c; maker fee 0.0175 ceil; raw shadow_quotes.db not touched).
| arm | n_matched | dates | n_fill_bid | fill_rate | y_fill | AS_bid | ROI_fill |
|---|---|---|---|---|---|---|---|
| pure_yes_50_70_KXNBAPTS | 30 | 7 | 12 | 0.400 | 0.583 | -0.0500 | -7.41% |
| NB2_full_edge2_ALL | 30 | 7 | 9 | 0.300 | 0.556 | 0.0556 | -10.71% |
| pure_yes_35_70_KXNBAPTS | 91 | 7 | 30 | 0.330 | 0.400 | -0.0396 | -17.47% |
| pure_yes_50_70_ALL | 58 | 8 | 17 | 0.293 | 0.529 | -0.1258 | -17.81% |
| pure_yes_35_70_ALL | 153 | 8 | 45 | 0.294 | 0.378 | -0.0993 | -22.30% |
| pure_yes_35_50_KXNBA3PT | 34 | 8 | 10 | 0.294 | 0.300 | -0.1118 | -24.05% |
| pure_yes_35_50_ALL | 95 | 8 | 28 | 0.295 | 0.286 | -0.0827 | -26.81% |
| pure_yes_35_50_KXNBAPTS | 61 | 7 | 18 | 0.295 | 0.278 | -0.0665 | -28.37% |
| pure_yes_35_70_KXNBA3PT | 62 | 8 | 15 | 0.242 | 0.333 | -0.1989 | -31.88% |
- |Delta_AS| reduction pass=False (n=0).

## 7. Frozen Evaluator / Blind Recompute
- Primary F3 diagnostic variants: ['F3_pts_35_70_ResidLogit_full_YES', 'F3_pts_35_70_PBP_ResidLogit_YES', 'F3_tpm_35_70_ResidLogit_full_YES', 'F3_tpm_35_70_PBP_ResidLogit_YES', 'F3_PTS3PT_35_70_ResidLogit_full_YES']
- Pred rows evaluated=1338; blind_recompute={"result": "PROMOTE_OK", "preds": "deleted_temp_file", "preds_sha256": "8ea595adfa71cc8cfdc79c3c9d61598e4426d9d5da125c4d7285bd3d6d7f32c1", "claimed": "deleted_temp_file", "tol": 0.01, "n_recomputed": 446, "split": {"status": "CLEAN", "checks": ["dates parseable (2026-12-03 .. 2026-12-23)"]}, "comparisons": [{"claim_path": "n", "metric": "n", "claimed_raw": 446, "claimed": "deleted_temp_file", "units": "count", "recomputed": 446, "diff": 0.0, "status": "MATCH"}, {"claim_path": "brier", "metric": "brier", "claimed_raw": 0.23739145, "claimed": "deleted_temp_file", "units": "fraction", "recomputed

## 8. Why It Missed / Next Hypothesis
- No causal transition/fast-break feature set beat B1_market_close consistently across F1 & F2 with BH q<=0.05 in both clusters, and no F3 real-ask taker/maker arm delivered positive net ROI with BH q<=0.05. Market closing prices already price team live-ball turnover pressure and wing 3PM/PTS prop levels.
- Next: Stress-test the PBP transition-window threshold (<=6/8/10s) with 2026-27 Dec play-by-play after it is captured, and test quarter-specific transition asymmetry (Q1/Q3 pace bursts) as a same-game alt-rung pricing signal; also test player-level transition 3PA share as a direct 3PM dispersion feature once full-season 2026-27 PBP exists.

## 9. Limitations
- Historical panel uses odds_hist multi-book (>=2 books) devigged closing consensus; translated_main_fair and synthetic fair==ask rows are banned and unused.
- PBP transition parsing covers 2025-26 summary_slim plus 2026-27 Oct-Nov stats PBP; F1/F2 main models use box-derived live-ball TOV-forced x wing transition-scoring proxy across all seasons, while PBP rolling features are tested in the 2025-26 H1->H2 aux split and applied to Dec-2026 F3 using prior-only rolling.
- F3 settled PTS/3PM legs span 16 ET dates (>=15 gate); Dec-25 games not yet settled.
- Shadow maker cache fbq404_work/shadow_sim.parquet covers 9 ET dates (<15), so maker arms are diagnostic and cannot satisfy the 15+ date maker EDGE condition.
- 2026-27 PBP stats player_id -> ESPN pid mapping uses team+surname from PBP descriptions and 2026-27 box rosters; ambiguous or unmatched non-player descriptions are skipped at player level (team level unaffected).
- Bootstrap uses B=2000 game- and ET-date-clustered resamples; BH and Holm multiplicity correction applied across all formal tests.
