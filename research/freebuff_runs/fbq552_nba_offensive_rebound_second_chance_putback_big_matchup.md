# FBQ-552: NBA Offensive-Rebound Putback & Box-Out Vulnerability Index — Team DREB% Weakness x Opponent OREB Big -> REB & PTS YES (35-70c)

- **Verdict:** `NO EDGE` | EDGE=False | DEPLOYABLE_FIX=False | F3 coverage gate=True
- **Gates detail:** hist matched=False (F1=False, F2=False; market baseline specs=0); PBP aux pass=False (0); F3 taker both-cluster pass=False (15d=0, gid-only=0); maker pass=False (0); |Delta_AS| reduction pass=False (n=0).
- **Multiplicity:** tests=1258 (with p=1258); BH<=0.05=449; Holm<=0.05=0; family-BH<=0.05=427; B=2000 gid/ET-date clustered bootstrap.

## 1. Coverage & Guardrails
- Full F3 coverage gate=True | quote_time_log files=492, rows=2951200, unique_legs=65198, ET dates=23 (2026-12-03 00:00:00..2026-12-25 00:00:00); results.jsonl rows=30799, settled dates=22.
- F3 series coverage: {"KXNBAPTS": {"settled_rows": 3483, "tickers": 3483, "games": 104, "et_dates": 16, "date_min": "2026-12-03", "date_max": "2026-12-23"}, "KXNBAREB": {"settled_rows": 3753, "tickers": 3753, "games": 104, "et_dates": 16, "date_min": "2026-12-03", "date_max": "2026-12-23"}}
- Real-vig `consensus_main` audit: total fs_parlay rows=949971, NBA consensus_main=147886, banned translated_main_fair=631421, fair==ask rate=0.000000, featured legs=38079, join match=1.0000, line match=1.0000, hit agree=1.0000; translated_main_fair used=0.
- Box cache audit: rows=90951; PBP audit={"gids": 1577, "player_games": 18535, "team_games": 3154, "putback_pts": 15044.0, "putback_att": 12703.0, "pbp_oreb": 56978.0, "note": "summary_slim 2025-26 + nba_v2 summary 2026-27 through 2026-12-21; strictly-prior rolling putback/OREB states"}
- ET slate_date joins: game_start_utc -> America/New_York; box/SBN UTC -> ET; Nov 28-29 excluded; DNP excluded from F3.

## 2. Hypothesis & Composite Feature Groups
- **Composite causal index:** player prior-10 offensive-rebound rate (OREB/36, OREB share) x opponent prior-10 defensive-rebounding weakness (1 - DREB%, OREB allowed/100) x opponent DREB% allowed to centers/bigs (opponent OREB conceded to C/F), plus team small-ball/switch proxy (opponent center-minute share, opponent 3PA rate, team height) and prior putback points/attempts from PBP.
- **Feature groups:** `hist` (baseline prior rolling) -> `reb` (+player OREB/DREB profile, team/opponent DREB weakness, C-OREB-allowed, small-ball context) -> `matchup` (+causal z composites and player OREB x opponent weakness interactions) -> `creative` (+t2735u flags/index). PBP aux model adds 2025-26 putback/OREB PBP states.
- **t2735u creative additions:** reb_vuln_idx, reb_c_vuln_idx, smallball_vuln_idx, big_oreb_x_oppweak, c_oreb_x_oppcweak, big_oreb_x_oppcweak, height_x_oppweak, reb_putback_index, putback PBP states and big-putback x opponent weakness.

## 3. Historical OOS F1/F2 vs B1_market_close (real-vig consensus_main)
| stat | fold | n_train | n_test | n_35-65 | mkt_Brier | B1_cont | ResidHist | ResidReb | ResidMatchup | ResidCreative | HGBCreative |
|---|---|---|---|---|---|---|---|---|---|---|---|
| pts | F1 | 6356 | 6499 | 6498 | 0.2491 | 0.2782 | 0.2516 | 0.2533 | 0.2547 | 0.2551 | 0.2532 |
| pts | F2 | 12855 | 6286 | 6272 | 0.2495 | 0.2759 | 0.2506 | 0.2509 | 0.2512 | 0.2510 | 0.2516 |
| reb | F1 | 6393 | 6405 | 6402 | 0.2463 | 0.2682 | 0.2484 | 0.2489 | 0.2498 | 0.2498 | 0.2488 |
| reb | F2 | 12798 | 6140 | 6131 | 0.2466 | 0.2706 | 0.2467 | 0.2471 | 0.2474 | 0.2473 | 0.2481 |

Top 20 F1/F2 gid-clustered score delta cells (negative = better than B1_market_close):
| stat | fold | model | metric | band | n | delta | CI | p | q_BH | q_Holm |
|---|---|---|---|---|---|---|---|---|---|---|
| reb | F2 | ResidLogit_hist | brier | band35_70 | 6132 | 0.00015 | [-0.00065, 0.00092] | 0.7286 | 0.8452 | 1.0000 |
| reb | F2 | ResidLogit_hist | brier | band35_65 | 6131 | 0.00016 | [-0.00060, 0.00091] | 0.6717 | 0.8078 | 1.0000 |
| reb | F2 | ResidLogit_hist | logloss | band35_70 | 6132 | 0.00029 | [-0.00135, 0.00176] | 0.7136 | 0.8390 | 1.0000 |
| reb | F2 | ResidLogit_hist | logloss | band35_65 | 6131 | 0.00032 | [-0.00132, 0.00184] | 0.7136 | 0.8390 | 1.0000 |
| reb | F2 | ResidLogit_reb | brier | band35_70 | 6132 | 0.00054 | [-0.00029, 0.00142] | 0.2289 | 0.4061 | 1.0000 |
| reb | F2 | ResidLogit_reb | brier | band35_65 | 6131 | 0.00055 | [-0.00036, 0.00141] | 0.2299 | 0.4073 | 1.0000 |
| reb | F2 | HGB_reb | brier | band35_70 | 6132 | 0.00067 | [-0.00049, 0.00181] | 0.2599 | 0.4412 | 1.0000 |
| reb | F2 | HGB_reb | brier | band35_65 | 6131 | 0.00070 | [-0.00047, 0.00180] | 0.2439 | 0.4249 | 1.0000 |
| reb | F2 | ResidLogit_creative | brier | band35_70 | 6132 | 0.00073 | [-0.00028, 0.00174] | 0.1589 | 0.3090 | 1.0000 |
| reb | F2 | ResidLogit_creative | brier | band35_65 | 6131 | 0.00073 | [-0.00022, 0.00172] | 0.1369 | 0.2792 | 1.0000 |
| reb | F2 | HGB_hist | brier | band35_70 | 6132 | 0.00074 | [-0.00043, 0.00196] | 0.2199 | 0.3957 | 1.0000 |
| reb | F2 | HGB_hist | brier | band35_65 | 6131 | 0.00077 | [-0.00038, 0.00195] | 0.1909 | 0.3553 | 1.0000 |
| reb | F2 | ResidLogit_matchup | brier | band35_70 | 6132 | 0.00086 | [-0.00007, 0.00176] | 0.0820 | 0.1909 | 1.0000 |
| reb | F2 | ResidLogit_matchup | brier | band35_65 | 6131 | 0.00086 | [-0.00005, 0.00180] | 0.0660 | 0.1599 | 1.0000 |
| reb | F2 | HGB_matchup | brier | band35_70 | 6132 | 0.00107 | [0.00000, 0.00213] | 0.0510 | 0.1285 | 1.0000 |
| reb | F2 | HGB_matchup | brier | band35_65 | 6131 | 0.00109 | [0.00002, 0.00217] | 0.0480 | 0.1222 | 1.0000 |
| reb | F2 | ResidLogit_reb | logloss | band35_70 | 6132 | 0.00110 | [-0.00078, 0.00283] | 0.2449 | 0.4261 | 1.0000 |
| reb | F2 | ResidLogit_reb | logloss | band35_65 | 6131 | 0.00112 | [-0.00069, 0.00276] | 0.2319 | 0.4103 | 1.0000 |
| pts | F2 | ResidLogit_hist | brier | band35_65 | 6272 | 0.00112 | [0.00035, 0.00193] | 0.0030 | 0.0106 | 1.0000 |
| pts | F2 | ResidLogit_hist | brier | band35_70 | 6272 | 0.00112 | [0.00037, 0.00189] | 0.0050 | 0.0165 | 1.0000 |

## 4. PBP Auxiliary Chronological Split (2025-26 H1 -> H2)
| stat | split_date | n_train | n_test | brier_market | brier_pbp |
|---|---|---|---|---|---|
| pts | 2026-01-18 | 3104 | 2989 | 0.2493 | 0.2572 |
| reb | 2026-01-18 | 3076 | 2873 | 0.2466 | 0.2546 |

## 5. F3 Dec-2026 Real Kalshi (PTS/REB 35-70c YES)
| stat | legs | dates | n_35-70 | mid_Brier | ResidCreative | HGBCreative | ResidMatchup |
|---|---|---|---|---|---|---|---|
| pts | 3483 | 16 | 266 | 0.2344 | 0.2362 | 0.2400 | 0.2360 |
| reb | 3753 | 16 | 254 | 0.2238 | 0.2253 | 0.2281 | 0.2244 |

Taker arms (top 20 by gid-clustered ROI; exact ceil fee):
| arm | stat | n | dates | avg_px | hit | ROI | CI_gid | CI_date | q_BH |
|---|---|---|---|---|---|---|---|---|---|
| PBP_ResidLogit_35_70_edge2_KXNBAREB | reb | 48 | 12 | 0.517 | 0.521 | -3.10% | [-28.55%, 20.06%] | [-37.81%, 19.14%] | 0.8817 |
| pure_yes_35_70_filter_smallball_vuln_ALL | ALL | 198 | 13 | 0.518 | 0.505 | -6.06% | [-19.76%, 8.17%] | [-22.13%, 11.94%] | 0.5663 |
| pure_yes_35_70_KXNBAPTS | pts | 266 | 15 | 0.498 | 0.485 | -6.35% | [-19.49%, 5.71%] | [-16.90%, 4.59%] | 0.5013 |
| pure_yes_35_70_filter_reb_vuln_idx_ALL | ALL | 221 | 16 | 0.490 | 0.466 | -8.62% | [-19.57%, 1.84%] | [-18.45%, 0.93%] | 0.2527 |
| pure_yes_35_70_ALL | ALL | 520 | 16 | 0.511 | 0.485 | -8.79% | [-17.34%, -0.53%] | [-18.98%, 0.87%] | 0.0921 |
| pure_yes_35_65_filter_reb_vuln_idx_ALL | ALL | 171 | 16 | 0.431 | 0.409 | -9.27% | [-23.94%, 5.77%] | [-25.20%, 4.27%] | 0.3470 |
| NB2_creative_35_70_edge2_KXNBAPTS | pts | 43 | 13 | 0.595 | 0.558 | -9.30% | [-32.52%, 13.21%] | [-35.62%, 19.13%] | 0.6039 |
| pure_yes_35_70_filter_big_oppweak_ALL | ALL | 193 | 15 | 0.494 | 0.466 | -9.35% | [-21.76%, 3.78%] | [-24.37%, 5.74%] | 0.3314 |
| HGB_creative_35_65_edge5_KXNBAPTS | pts | 30 | 12 | 0.385 | 0.367 | -9.47% | [-50.95%, 33.84%] | [-38.46%, 27.24%] | 0.8049 |
| HGB_creative_35_70_edge5_KXNBAPTS | pts | 30 | 12 | 0.385 | 0.367 | -9.47% | [-50.04%, 35.63%] | [-38.00%, 25.28%] | 0.8049 |
| pure_yes_35_65_filter_smallball_vuln_ALL | ALL | 135 | 13 | 0.439 | 0.415 | -9.66% | [-27.92%, 9.34%] | [-28.09%, 16.65%] | 0.5052 |
| pure_yes_35_70_filter_big_putback_ALL | ALL | 173 | 16 | 0.516 | 0.480 | -10.43% | [-25.35%, 5.13%] | [-26.30%, 5.57%] | 0.3553 |
| HGB_matchup_35_65_edge5_ALL | ALL | 33 | 12 | 0.387 | 0.364 | -10.58% | [-45.95%, 31.95%] | [-39.16%, 26.97%] | 0.7564 |
| HGB_matchup_35_70_edge5_ALL | ALL | 33 | 12 | 0.387 | 0.364 | -10.58% | [-49.18%, 33.45%] | [-39.07%, 26.72%] | 0.7547 |
| pure_yes_35_65_KXNBAPTS | pts | 197 | 15 | 0.431 | 0.401 | -10.99% | [-27.43%, 5.75%] | [-26.62%, 2.89%] | 0.3913 |
| pure_yes_35_70_KXNBAREB | reb | 254 | 16 | 0.525 | 0.484 | -11.22% | [-21.08%, -0.30%] | [-21.77%, -0.51%] | 0.1222 |
| pure_yes_35_65_ALL | ALL | 367 | 16 | 0.438 | 0.392 | -14.28% | [-26.26%, -1.83%] | [-26.09%, -3.01%] | 0.0627 |
| PBP_ResidLogit_35_65_edge2_KXNBAREB | reb | 33 | 10 | 0.440 | 0.394 | -14.42% | [-49.04%, 21.80%] | [-70.00%, 21.35%] | 0.6011 |
| HGB_creative_35_65_edge5_ALL | ALL | 40 | 12 | 0.392 | 0.350 | -15.00% | [-48.49%, 21.62%] | [-43.37%, 15.62%] | 0.5713 |
| HGB_creative_35_70_edge5_ALL | ALL | 40 | 12 | 0.392 | 0.350 | -15.00% | [-50.31%, 18.90%] | [-42.60%, 18.48%] | 0.5981 |

## 6. Maker Fill-Conditional Simulation & Adverse Selection
- Shadow cache rows=9989; ET dates=['2026-12-08', '2026-12-09', '2026-12-10', '2026-12-11', '2026-12-12', '2026-12-13', '2026-12-16', '2026-12-17', '2026-12-18', '2026-12-21'] (strict min ask <= L at bid and bid+1c; maker fee 0.0175 ceil; raw shadow_quotes.db not touched).
| arm | n_matched | dates | n_fill_bid | fill_rate | y_fill | AS_bid | ROI_fill |
|---|---|---|---|---|---|---|---|
| pure_yes_35_65_KXNBAREB | 54 | 8 | 8 | 0.148 | 0.625 | 0.2176 | 41.64% |
| pure_yes_35_65_filter_smallball_vuln_ALL | 40 | 6 | 12 | 0.300 | 0.500 | 0.1000 | 13.21% |
| pure_yes_35_70_KXNBAREB | 81 | 8 | 15 | 0.185 | 0.600 | 0.1062 | 7.40% |
| pure_yes_35_70_filter_smallball_vuln_ALL | 56 | 6 | 16 | 0.286 | 0.500 | 0.0357 | -0.62% |
| pure_yes_35_70_ALL | 172 | 8 | 45 | 0.262 | 0.467 | 0.0016 | -8.38% |
| NB2_creative_35_70_edge5_ALL | 31 | 7 | 9 | 0.290 | 0.556 | 0.1685 | -9.58% |
| NB2_creative_35_70_edge2_ALL | 40 | 7 | 11 | 0.275 | 0.545 | 0.1455 | -12.79% |
| pure_yes_35_65_ALL | 129 | 8 | 32 | 0.248 | 0.375 | -0.0048 | -13.92% |
| pure_yes_35_70_filter_big_oppweak_ALL | 62 | 8 | 10 | 0.161 | 0.400 | -0.0677 | -15.61% |
| pure_yes_35_70_KXNBAPTS | 91 | 7 | 30 | 0.330 | 0.400 | -0.0396 | -17.47% |
| pure_yes_35_70_filter_oreb_high_ALL | 34 | 8 | 5 | 0.147 | 0.400 | -0.0706 | -23.08% |
| pure_yes_35_70_filter_reb_vuln_idx_ALL | 77 | 8 | 17 | 0.221 | 0.353 | -0.1276 | -24.24% |
| pure_yes_35_65_filter_big_oppweak_ALL | 51 | 8 | 9 | 0.176 | 0.333 | -0.0392 | -26.11% |
| pure_yes_35_65_filter_reb_vuln_idx_ALL | 62 | 8 | 14 | 0.226 | 0.286 | -0.1498 | -31.39% |
| pure_yes_35_65_KXNBAPTS | 75 | 7 | 24 | 0.320 | 0.292 | -0.0683 | -32.76% |
- |Delta_AS| reduction pass=False (n=0).

## 7. Frozen Evaluator / Blind Recompute
- Primary F3 diagnostic variants: ['F3_pts_35_70_ResidLogit_creative_YES', 'F3_pts_35_70_HGB_creative_YES', 'F3_reb_35_70_ResidLogit_creative_YES', 'F3_reb_35_70_HGB_creative_YES', 'F3_PTSREB_35_70_ResidLogit_creative_YES']
- Pred rows evaluated=1560; blind_recompute={"result": "PROMOTE_OK", "preds": "deleted_temp_file", "preds_sha256": "174e3dfdb81f964a5792b631c33d3e347c2603f66a1a4fb8cf93e93a7145ebb1", "claimed": "deleted_temp_file", "tol": 0.01, "n_recomputed": 520, "split": {"status": "CLEAN", "checks": ["dates parseable (2026-12-03 .. 2026-12-23)"]}, "comparisons": [{"claim_path": "n", "metric": "n", "claimed_raw": 520, "claimed": "deleted_temp_file", "units": "count", "recomputed": 520, "diff": 0.0, "status": "MATCH"}, {"claim_path": "brier", "metric": "brier", "claimed_raw": 0.23087583, "claimed": "deleted_temp_file", "units": "fraction", "recomputed

## 8. Why It Missed / Next Hypothesis
- No matched F1/F2 OOS Brier/logloss improvement vs B1_market_close (both clusters, BH q<=0.05), no positive F3 real-ask taker ROI both-cluster BH pass, and no fill-conditional |Delta_AS| reduction pass. Opponent DREB weakness x big OREB did not add incremental information beyond the closing market line.
- Next: Test in-game/within-season lineup-level small-ball exposure (center minutes and switch rate inferred from tracking/PBP matchups) rather than team season-average DREB weakness, and evaluate same-game injury-driven center absences as a causal box-out vacuum shock with pre-tip known inactive lists.

## 9. Limitations
- Historical panel uses fs_parlay_legs.parquet real-vig consensus_main (devigged consensus, fair != ask); translated_main_fair and synthetic fair==ask rows are banned and unused.
- Consensus_main prices are main-line props clustered near 0.50; B1_market_close is a strong vig-free probability baseline, so OOS Brier/log-loss improvements are small by construction.
- Team DREB% weakness and C-OREB-allowed are prior-10-game box-score rolling estimates (strict shift(1)); F3 2026-27 season context is only ~2 months of prior games.
- PBP putback/OREB features cover 2025-26 and 2026-27 games only (summary_slim + nba_v2 summary through 2026-12-21); F1/F2 main models are box-derived only and PBP is tested in a 2025-26 H1->H2 chronological split plus F3 auxiliary model.
- F3 settled PTS/REB legs span 16 ET dates (>=15 gate); Dec-25 games not yet settled.
- Shadow maker cache fbq404_work/shadow_sim.parquet covers 10 ET dates (<15), so maker arms are diagnostic and cannot satisfy the 15+ date maker EDGE condition.
- Bootstrap uses B=2000 game- and ET-date-clustered resamples; BH and Holm multiplicity correction applied across all formal tests.
