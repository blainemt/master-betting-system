# FBQ-524: NBA Physicality x Referee Whistle-Crew Foul-Draw Index — FTA-Driven PTS YES & Opposing Big Foul-Trouble REB YES

- **Verdict:** `NO EDGE` | EDGE=False | DEPLOYABLE_FIX=False | F3 coverage gate=True
- **Gates detail:** hist matched=False (F1=False, F2=False; market baseline specs=0); PBP aux pass=False (0); F3 taker both-cluster pass=False (15d=0, gid-only=0); maker pass=False (0); |Delta_AS| reduction pass=False (n=0).
- **Multiplicity:** tests=980 (with p=980); BH<=0.05=482; Holm<=0.05=0; family-BH<=0.05=475; B=2000 gid/ET-date clustered bootstrap.

## 1. Coverage & Guardrails
- Full F3 coverage gate=True | quote_time_log files=492, rows=2951200, unique legs=65198, ET dates=23 (2026-12-03 00:00:00..2026-12-25 00:00:00); results.jsonl rows=30799, settled dates=22.
- F3 series coverage: {"KXNBAPTS": {"settled_rows": 3483, "tickers": 3483, "games": 104, "et_dates": 16, "date_min": "2026-12-03", "date_max": "2026-12-23"}, "KXNBAREB": {"settled_rows": 3753, "tickers": 3753, "games": 104, "et_dates": 16, "date_min": "2026-12-03", "date_max": "2026-12-23"}}
- Real-vig audit (odds_hist): {"source": "data/odds_hist.db prop_lines (read-only URI ?mode=ro)", "n_rows_raw": 271394, "n_books_distinct": 13, "consensus_rows": 51816, "n_books_min": 2, "frac_over_under_sum_gt_1": 1.0, "note": "per-book devig fair_over=io/(io+iu) at latest snapshot (closing), averaged across >=2 books; zero translated_main_fair or synthetic fair==ok rows used."}
- consensus_main audit: {"fs_parlay_nba_total": 779307, "nba_translated_main_fair_banned_rows": 631421, "nba_consensus_main_rows": 147886, "pts_reb_consensus_main_rows": 38493, "fair_eq_ask_rate_pts_reb": 0.0, "note": "translated_main_fair is banned and not used in any ROI/EDGE claim."}
- Crew data audit: {"refs_games": 3662, "officials": 89, "f3_games_scanned": 113, "f3_games_with_crew": 108, "f3_et_dates_with_crew": null, "note": "per-official prior-date shrunk deviation in fouls/100poss (whistle), FTA/100poss and pace, shrink K=8; F3 uses history through 2026-10-20 strictly before Dec-2026; missing crew -> 0 (league mean)."}
- Historical panel: [{"rows": 36409, "by_season_stat": {"('2023-24', 'pts')": 6165, "('2023-24', 'reb')": 6286, "('2024-25', 'pts')": 6189, "('2024-25', 'reb')": 6045, "('2025-26', 'pts')": 5991, "('2025-26', 'reb')": 5733}, "band35_65": 36401, "crew_cov": 0.98110357, "fta36_cov": 0.98882145}]

## 2. Hypothesis & Composite Feature Groups
- **Composite causal index:** player drive/paint-contact FTA rate (prior 5/10/20 FTA/36, FTA/FGA, FT rate, FT points share), opponent team foul-rate (prior-10 PF committed / FTA allowed per 100 poss), and shrunk referee-crew whistle tendency (per-official prior-date deviation in fouls/100 poss and FTA/100 poss, shrink K=8).
- **Creative t2735u additions:** slasher flag, whistle x FTA, crew x team draw, opponent-center prior PF x crew (foul-trouble), big rebounding x foul-trouble index, PBP foul/paint/free-throw rates (2025-26 + 2026-27 Oct-Nov).
- **Feature groups:** hist (baseline prior rolling) -> phys (+physicality/team/opponent) -> whistle (+crew tendencies) -> full (+creative interactions).

## 3. Historical OOS F1/F2 vs B1_market_close
| stat | fold | n_train | n_test | n_35-65 | mkt_Brier | B1_cont | ResidFull | HGBFull | ResidWhistle | HGBWhistle |
|---|---|---|---|---|---|---|---|---|---|---|
| pts | F1 | 6165 | 6189 | 6189 | 0.2491 | 0.2765 | 0.2514 | 0.2529 | 0.2510 | 0.2528 |
| pts | F2 | 12354 | 5991 | 5991 | 0.2496 | 0.2755 | 0.2515 | 0.2524 | 0.2516 | 0.2521 |
| reb | F1 | 6286 | 6045 | 6045 | 0.2463 | 0.2746 | 0.2513 | 0.2502 | 0.2511 | 0.2500 |
| reb | F2 | 12331 | 5733 | 5733 | 0.2468 | 0.2741 | 0.2484 | 0.2479 | 0.2481 | 0.2482 |

BH-significant F1/F2 score cells (negative delta = better than B1_market_close):
| stat | fold | model | metric | band | cluster | n | delta | CI | q_BH |
|---|---|---|---|---|---|---|---|---|---|
| reb | F2 | ResidLogit_whistle | brier | band35_65 | gid | 5733 | 0.00129 | [0.00021, 0.00240] | 0.0357 |
| reb | F2 | ResidLogit_whistle | brier | band35_65 | date | 5733 | 0.00129 | [0.00015, 0.00240] | 0.0488 |
| reb | F2 | ResidLogit_whistle | brier | band35_70 | gid | 5733 | 0.00129 | [0.00019, 0.00242] | 0.0470 |
| pts | F2 | ResidLogit_hist | brier | band35_65 | gid | 5991 | 0.00132 | [0.00046, 0.00218] | 0.0052 |
| pts | F2 | ResidLogit_hist | brier | band35_65 | date | 5991 | 0.00132 | [0.00046, 0.00212] | 0.0141 |
| pts | F2 | ResidLogit_hist | brier | band35_70 | gid | 5991 | 0.00132 | [0.00051, 0.00214] | 0.0076 |
| pts | F2 | ResidLogit_hist | brier | band35_70 | date | 5991 | 0.00132 | [0.00044, 0.00219] | 0.0098 |
| reb | F2 | ResidLogit_full | brier | band35_65 | gid | 5733 | 0.00151 | [0.00041, 0.00261] | 0.0259 |
| reb | F2 | ResidLogit_full | brier | band35_65 | date | 5733 | 0.00151 | [0.00033, 0.00261] | 0.0414 |
| reb | F2 | ResidLogit_full | brier | band35_70 | gid | 5733 | 0.00151 | [0.00042, 0.00259] | 0.0259 |
| reb | F2 | ResidLogit_full | brier | band35_70 | date | 5733 | 0.00151 | [0.00033, 0.00262] | 0.0318 |
| reb | F2 | HGB_phys | brier | band35_65 | gid | 5733 | 0.00163 | [0.00035, 0.00289] | 0.0224 |

## 4. PBP Auxiliary Chronological Split (2025-26 H1 -> H2)
| stat | split_date | n_train | n_test | brier_mkt | brier_pbp |
|---|---|---|---|---|---|
| pts | 2026-01-19 | 2960 | 2787 | 0.2494 | 0.2548 |
| reb | 2026-01-19 | 2891 | 2604 | 0.2468 | 0.2514 |

## 5. F3 Dec-2026 Real Kalshi (PTS/REB 35-65c YES)
| stat | legs | dates | n_35-65 | mid_Brier | ResidFull | HGBFull | ResidWhistle | HGBWhistle |
|---|---|---|---|---|---|---|---|---|
| pts | 3483 | 16 | 197 | 0.2453 | 0.2471 | 0.2515 | 0.2473 | 0.2504 |
| reb | 3753 | 16 | 170 | 0.2294 | 0.2287 | 0.2314 | 0.2285 | 0.2321 |

Taker arms (top 20 by gid-clustered ROI; exact ceil fee):
| arm | stat | n | dates | avg_px | hit | ROI | CI_gid | CI_date | q_BH |
|---|---|---|---|---|---|---|---|---|---|
| HGB_phys_edge2_KXNBAPTS | pts | 109 | 15 | 0.377 | 0.404 | 1.66% | [-23.97%, 27.34%] | [-30.28%, 37.05%] | 1.0000 |
| HGB_whistle_edge2_KXNBAPTS | pts | 109 | 15 | 0.379 | 0.404 | 1.13% | [-25.73%, 26.93%] | [-34.45%, 39.39%] | 1.0000 |
| HGB_phys_edge5_KXNBAPTS | pts | 67 | 15 | 0.369 | 0.388 | -0.15% | [-34.21%, 34.86%] | [-37.44%, 38.55%] | 1.0000 |
| HGB_full_edge2_KXNBAPTS | pts | 106 | 15 | 0.377 | 0.396 | -0.24% | [-25.30%, 26.24%] | [-37.96%, 37.21%] | 1.0000 |
| HGB_phys_edge2_ALL | ALL | 123 | 15 | 0.385 | 0.398 | -1.72% | [-25.70%, 23.81%] | [-33.20%, 31.50%] | 0.9852 |
| HGB_full_edge2_ALL | ALL | 125 | 15 | 0.382 | 0.392 | -2.45% | [-24.56%, 19.45%] | [-35.23%, 32.07%] | 0.9530 |
| HGB_whistle_edge2_ALL | ALL | 120 | 15 | 0.381 | 0.383 | -4.45% | [-28.82%, 20.15%] | [-36.49%, 35.33%] | 0.8655 |
| HGB_phys_edge5_ALL | ALL | 70 | 15 | 0.372 | 0.371 | -5.14% | [-39.30%, 27.20%] | [-40.69%, 38.60%] | 0.8816 |
| HGB_full_edge5_KXNBAPTS | pts | 74 | 15 | 0.369 | 0.365 | -6.12% | [-36.26%, 27.39%] | [-44.36%, 36.30%] | 0.8728 |
| pure_yes_35_70_KXNBAPTS | pts | 266 | 15 | 0.498 | 0.485 | -6.35% | [-19.13%, 5.89%] | [-17.87%, 4.85%] | 0.4668 |
| pure_yes_35_70_ALL | ALL | 520 | 16 | 0.511 | 0.485 | -8.79% | [-17.28%, -0.39%] | [-18.41%, 0.98%] | 0.0887 |
| HGB_full_edge5_ALL | ALL | 79 | 15 | 0.370 | 0.354 | -9.15% | [-37.28%, 21.99%] | [-44.23%, 33.00%] | 0.7562 |
| pure_yes_35_70_filter_crew_high_ALL | ALL | 148 | 12 | 0.514 | 0.480 | -10.23% | [-29.76%, 7.42%] | [-30.48%, 9.94%] | 0.4685 |
| HGB_whistle_edge5_KXNBAPTS | pts | 69 | 15 | 0.370 | 0.348 | -10.88% | [-43.55%, 21.86%] | [-51.44%, 37.29%] | 0.7055 |
| pure_yes_35_65_KXNBAPTS | pts | 197 | 15 | 0.431 | 0.401 | -10.99% | [-28.29%, 5.24%] | [-27.29%, 3.34%] | 0.3288 |
| pure_yes_35_70_filter_slasher_ALL | ALL | 195 | 15 | 0.505 | 0.467 | -11.18% | [-26.28%, 3.61%] | [-25.02%, 4.41%] | 0.2599 |
| pure_yes_35_70_KXNBAREB | reb | 254 | 16 | 0.525 | 0.484 | -11.22% | [-22.13%, -0.74%] | [-21.67%, 0.02%] | 0.0784 |
| HGB_whistle_edge5_ALL | ALL | 70 | 15 | 0.370 | 0.343 | -12.09% | [-44.62%, 21.13%] | [-52.23%, 34.99%] | 0.6585 |
| pure_yes_35_70_filter_phys_idx_ALL | ALL | 321 | 15 | 0.506 | 0.458 | -12.94% | [-23.24%, -1.51%] | [-23.75%, -3.13%] | 0.0523 |
| pure_yes_35_70_filter_big_foultrouble_ALL | ALL | 138 | 16 | 0.508 | 0.457 | -13.51% | [-30.12%, 4.87%] | [-32.13%, 3.65%] | 0.2470 |

## 6. Maker Fill-Conditional Simulation & Adverse Selection
- Shadow cache rows=9989; ET dates=['2026-12-08', '2026-12-09', '2026-12-10', '2026-12-11', '2026-12-12', '2026-12-13', '2026-12-16', '2026-12-17', '2026-12-18', '2026-12-21'] (strict min ask <= L at bid and bid+1c; maker fee 0.0175 ceil; raw shadow_quotes.db not touched).
| arm | n_matched | dates | n_fill_bid | fill_rate | y_fill | AS_bid | ROI_fill |
|---|---|---|---|---|---|---|---|
| pure_yes_35_65_KXNBAREB | 54 | 8 | 8 | 0.148 | 0.625 | 0.2176 | 41.64% |
| pure_yes_35_65_filter_big_foultrouble_ALL | 36 | 7 | 8 | 0.222 | 0.500 | 0.0833 | 12.68% |
| pure_yes_35_70_KXNBAREB | 81 | 8 | 15 | 0.185 | 0.600 | 0.1062 | 7.40% |
| pure_yes_35_70_filter_big_foultrouble_ALL | 49 | 7 | 13 | 0.265 | 0.538 | 0.0283 | 0.00% |
| HGB_phys_edge2_ALL | 50 | 7 | 14 | 0.280 | 0.357 | -0.0629 | -7.24% |
| pure_yes_35_70_ALL | 172 | 8 | 45 | 0.262 | 0.467 | 0.0016 | -8.38% |
| HGB_phys_edge2_KXNBAPTS | 44 | 7 | 12 | 0.273 | 0.333 | -0.0530 | -9.50% |
| HGB_full_edge5_ALL | 32 | 7 | 12 | 0.375 | 0.333 | -0.0104 | -10.91% |
| HGB_full_edge5_KXNBAPTS | 30 | 7 | 12 | 0.400 | 0.333 | 0.0000 | -10.91% |
| HGB_full_edge2_ALL | 51 | 7 | 15 | 0.294 | 0.333 | -0.0196 | -11.03% |
| pure_yes_35_70_filter_crew_high_ALL | 59 | 6 | 19 | 0.322 | 0.474 | -0.0178 | -11.33% |
| pure_yes_35_65_ALL | 129 | 8 | 32 | 0.248 | 0.375 | -0.0048 | -13.92% |
| pure_yes_35_70_KXNBAPTS | 91 | 7 | 30 | 0.330 | 0.400 | -0.0396 | -17.47% |
| HGB_full_edge2_KXNBAPTS | 43 | 7 | 13 | 0.302 | 0.308 | -0.0179 | -17.86% |
| HGB_phys_edge5_ALL | 31 | 7 | 10 | 0.323 | 0.300 | -0.0548 | -22.48% |
- |Delta_AS| reduction pass=False (n=0).

## 7. Frozen Evaluator / Blind Recompute
- Primary F3 diagnostic variants: ['F3_pts_35_70_ResidLogit_full_YES', 'F3_pts_35_70_HGB_full_YES', 'F3_reb_35_70_ResidLogit_full_YES', 'F3_reb_35_70_HGB_full_YES', 'F3_PTSREB_35_70_ResidLogit_full_YES']
- Pred rows evaluated=1560; blind_recompute={"result": "PROMOTE_OK", "preds": "deleted_temp_file", "preds_sha256": "b55354a2c71d78d012e539da175c43c49a57e800497f5821cb91f8250ae6f837", "claimed": "deleted_temp_file", "tol": 0.01, "n_recomputed": 520, "split": {"status": "CLEAN", "checks": ["dates parseable (2026-12-03 .. 2026-12-23)"]}, "comparisons": [{"claim_path": "n", "metric": "n", "claimed_raw": 520, "claimed": "deleted_temp_file", "units": "count", "recomputed": 520, "diff": 0.0, "status": "MATCH"}, {"claim_path": "brier", "metric": "brier", "claimed_raw": 0.23005452, "claimed": "deleted_temp_file", "units": "fraction", "recomputed

## 8. Why It Missed / Next Hypothesis
- No matched F1/F2 OOS Brier/logloss improvement vs B1_market_close (clustered CI, BH q<=0.05), no F3 real-ask taker ROI both-cluster pass, and no fill-conditional |Delta_AS| reduction pass.
- Next: Stress-test the physicality x whistle index on player-level PBP shooting-foul-drawn counts (2026-27 play-by-play after Nov 30) and add referee-crew-specific FTA-line interactions only with multi-season crew history; test opposing-center foul-trouble as a same-game substitution/minutes outcome rather than a pre-tip index.

## 9. Limitations
- Historical panel uses odds_hist multi-book (>=2 books) devigged closing consensus; translated_main_fair and synthetic fair==ask rows are banned and unused.
- Crew whistle tendency is estimated from prior games only with shrink K=8; F3 crew is available for 16 of 18 ET dates via ESPN summary/context files, missing crew set to 0 (league mean).
- F3 settled PTS/REB legs span 16 ET dates (>=15 gate); Dec-25 games not yet settled.
- Shadow maker cache fbq404_work/shadow_sim.parquet covers 10 ET dates (<15), so maker arms are diagnostic and cannot satisfy the 15+ date maker EDGE condition.
- PBP foul/paint/free-throw features cover 2025-26 and 2026-27 Oct-Nov only; F1/F2 main models use box-derived physicality + crew features available across seasons.
- Bootstrap uses B=2000 game- and ET-date-clustered resamples; BH and Holm multiplicity correction applied across all formal tests.
