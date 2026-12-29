# GH-032 — NBA Referee Whistle, Spatial Shot-Chart Matchup, Positional Defense & Travel Feature Scout (Scout-002)

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False)

Research only. Read-only inputs; no bets, no trading API calls, no live model changes, no git commit. ROI tests use the exact Kalshi taker fee `ceil(0.07*p*(1-p))`; all score and ROI tests use B=2000 game- and ET-date-clustered bootstrap CIs and a global BH + Holm ledger over all 88 pre-registered tests.

## Data and audits
- Historical panel: `fs_nba_base.parquet` 2023-24..2025-26, 4 markets (pts/reb/ast/tpm), Nov 28-29 excluded; **67,218 rows** matched to read-only `data/odds_hist.db` real-vig consensus (books>=2, overround>1.02, latest snapshot/book, devig; match rate 91.8957%, mean |nv_over-cons_over|=0.00020, corr=0.9996). Notes: task-named `ps_*_dataset.parquet` / `corr_legs.parquet` at repo root do not exist (stale paths); `fs_nba_base.parquet` in repo root also absent — actual panel used from `research/runpod_gpu/batch16_build/data/`.
- F3 Dec-2026 real Kalshi panel: all snapshots, nearest T-60 entry, pregame, ask_valid, bid>0, 0<ask<1, spread<=0.05, minutes_to_tip 5..400; ET slate date from game_start_utc; main line closest mid to 0.50; raw 2026-27 box join (DNP excluded); **6,167 rows across 19 ET dates, 129 games, 2026-12-03..2026-12-27**; by stat {'pts': 1681, 'reb': 1630, 'ast': 1439, 'tpm': 1417}; ask35-70=1081 rows; train 12-03..10=1,665, test 12-11..27=4,502 rows over 12 ET dates (ask35-70 test rows=742, dates=12).
- Full F3 coverage gate (all-sport Dec-2026 qtl joined to finalized results, FBQ-915 definition): joined_legs_dec=33,724, joined_et_dates_dec=22, **full_f3_coverage_gate=True** (requires 15+ ET dates and 23k+ legs). NB: 4-series NBA unique joined tickers Dec-2026 = 16,566 (<23k) because the gate counts all sports/series; F3 test window has only 12 ET dates (<15-date ROI gate).
- F3 B1 close (sharp_event_odds player markets, close/close_alts, median novig across books): 866 / 6,167 rows over 8 ET dates ({'pts': 269, 'reb': 250, 'ast': 148, 'tpm': 199}), only 2026-12-16..12-26 — diagnostic only.
- Referee crews: historical games with crew=3660/3678 (unknown crew share 0.0145); F3 crews from nba_v2/summary gameInfo.officials, 0.703 games with all 3 refs known; priors shrunk K=10.0 using strictly prior ref-days and causal league means.
- Shot text parse (summary_slim 2025-26 + nba_v2/summary 2026-27; shooter=first participant, blocked plays included as misses, FTs/turnovers excluded): 281,655 events, 281,373 mapped to roster (drop 0.0010), FGA ratio vs box by season {'2025-26': 1.0050901317204692, '2026-27': 1.005404125083726}; zone shares {'three': 0.3811720012071506, 'mid': 0.3296657257992935, 'rim': 0.28916227299355596}; distance observed 0.731. No true x/y shot coordinates exist locally (player_shot.parquet / ppa001_cache absent; only PBP text zones).
- Existing-grid overlap (honest novelty): `player_features.pkl` and `fs_nba_base` already contain `dvp_posg_*`, `travel_miles`, `tz_shift`, `altitude_visitor`, `arch_pf`, `posg_pf`, and crew columns `crew_index`, `crew_z`, `p_fta_rate`, `crew_x_fta`; thus referee/positional/travel novelty is NOT largely absent from existing data. Truly new families tested here: causal crew whistle priors/interactions, shot-chart spatial proxies and parsed play-text zone features, plus unified positional/defense features and jet-lag composites; 2023-25 lack play text so SHOT_TRUE only trains in 2025-26 (S1) and F3.

## Methods
- Historical folds: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26. F3 fixed split: train 2026-12-03..10 -> test 2026-12-11..27. Cells: ALL ask [0.05,0.95], MID ask [0.35,0.70].
- Models: market-anchored OffsetLogit (offset=logit(B1), C=0.05) and HistGradientBoostingClassifier (market logit included as feature, 180 trees, lr 0.05, 15 leaves, min leaf 50) baselines. EXIST_BOX = abs_spread, team_spread, line, box rolling player mean/sd/z/min/p_min_lt24, rest_days, b2b, home_flag, starter_pf, stat dummies. EXIST_GRID = EXIST_BOX + 20 existing grid features (p_pf36, t_pace, pace_game, dvp_stat, dvp_posg_stat, t_blowout_game, t_garbage_game, blowout_sens, blowout_rate_prior, travel_miles, tz_shift, altitude_visitor, opp_rest_days, opp_b2b, rest_adv, three_in_four, four_in_six, five_in_eight, games_last7, n_prior). New families: G_REF (7 crew features), G_SHOT (11 box shot-profile/opponent-allowance proxy features; +13 parsed play-text true zone features in F3), G_POS (4 positional/height features), G_JET (4 jet-lag composites), G_ALL (all families).
- Formal ledger: 40 hist incremental (5 models x 2 folds x 2 cells x 2 metrics vs EXIST_GRID), 8 hist GBDT (GRID_GBDT, ALL_GBDT x 2 folds x ALL x 2 metrics vs EXIST_GRID), 20 F3 incremental (5 models x 2 cells x 2 metrics vs EXIST_GRID), 16 F3 ROI (4 models x 2 cells x 2 arms [ALL, EDGE0] at real Kalshi asks), 4 supplementary S1 true-shot (G_SHOT_TRUE vs EXIST_GRID, 2025-26 train <=12-31 test >=2026-01-01, 2 cells x 2 metrics) = 88 tests. Hist ask proxy = consensus `po` (not real Kalshi asks); no historical ROI claimed. F3 ROI uses real Kalshi asks only; EDGE0 = p_model > ask + taker_fee. Price-matched placebo (0.05-wide ask buckets) reported for EDGE0.

## Results
### Ledger summary
- n_tests=88 ({'hist_increment_vs_grid': 40, 'f3_increment_vs_grid': 20, 'f3_roi': 16, 'hist_gbdt_vs_grid': 8, 's1_shot_true_vs_grid': 4}); BH<=0.05: 0, Holm<=0.05: 0; beneficial BH: 0, beneficial Holm: 0; min BH q=1.0000; min Holm q=1.0000.

### Historical F1/F2 incremental (delta vs EXIST_GRID predictions; negative = model better)
| fold | cell | model | n_test | dBrier_vs_grid | dLL_vs_grid | dLL_CI_date | p_cons_dLL |
| --- | --- | --- | --- | --- | --- | --- | --- |
| F1 | ALL | G_REF | 22930 | 0.00002 | 0.00004 | [-0.00026, 0.00037] | 0.6157 |
| F1 | ALL | G_SHOT | 22930 | 0.00010 | 0.00020 | [-0.00042, 0.00084] | 0.7671 |
| F1 | ALL | G_POS | 22930 | -0.00001 | -0.00003 | [-0.00019, 0.00014] | 0.3808 |
| F1 | ALL | G_JET | 22930 | 0.00008 | 0.00016 | [-0.00000, 0.00035] | 0.9740 |
| F1 | ALL | G_ALL | 22930 | 0.00010 | 0.00020 | [-0.00044, 0.00086] | 0.7261 |
| F1 | MID | G_REF | 22682 | 0.00000 | 0.00001 | [-0.00029, 0.00033] | 0.5167 |
| F1 | MID | G_SHOT | 22682 | 0.00012 | 0.00025 | [-0.00038, 0.00088] | 0.7961 |
| F1 | MID | G_POS | 22682 | -0.00001 | -0.00001 | [-0.00018, 0.00016] | 0.4528 |
| F1 | MID | G_JET | 22682 | 0.00009 | 0.00019 | [0.00001, 0.00038] | 0.9790 |
| F1 | MID | G_ALL | 22682 | 0.00012 | 0.00024 | [-0.00043, 0.00093] | 0.7556 |
| F2 | ALL | G_REF | 21389 | -0.00001 | -0.00002 | [-0.00022, 0.00019] | 0.4348 |
| F2 | ALL | G_SHOT | 21389 | 0.00011 | 0.00022 | [-0.00038, 0.00081] | 0.7936 |
| F2 | ALL | G_POS | 21389 | 0.00007 | 0.00014 | [0.00000, 0.00027] | 0.9780 |
| F2 | ALL | G_JET | 21389 | 0.00001 | 0.00003 | [-0.00001, 0.00006] | 0.9395 |
| F2 | ALL | G_ALL | 21389 | 0.00019 | 0.00038 | [-0.00026, 0.00106] | 0.8816 |
| F2 | MID | G_REF | 21271 | -0.00001 | -0.00003 | [-0.00024, 0.00016] | 0.3663 |
| F2 | MID | G_SHOT | 21271 | 0.00013 | 0.00025 | [-0.00034, 0.00085] | 0.8186 |
| F2 | MID | G_POS | 21271 | 0.00007 | 0.00013 | [0.00000, 0.00026] | 0.9775 |
| F2 | MID | G_JET | 21271 | 0.00002 | 0.00004 | [-0.00001, 0.00008] | 0.9635 |
| F2 | MID | G_ALL | 21271 | 0.00020 | 0.00039 | [-0.00027, 0.00105] | 0.8966 |

### Historical F1/F2 GBDT (ALL cell, delta vs EXIST_GRID offset-logit predictions)
| fold | model | dBrier_vs_grid | dLL_vs_grid | dLL_CI_date | p_cons_dLL |
| --- | --- | --- | --- | --- | --- |
| F1 | GRID_GBDT | 0.00131 | 0.00276 | [0.00143, 0.00404] | 1.0000 |
| F1 | ALL_GBDT | 0.00086 | 0.00181 | [0.00048, 0.00312] | 0.9970 |
| F2 | GRID_GBDT | 0.00037 | 0.00080 | [-0.00038, 0.00196] | 0.9240 |
| F2 | ALL_GBDT | 0.00006 | 0.00015 | [-0.00109, 0.00141] | 0.6087 |

### F3 Dec-2026 incremental (test 12-11..27, delta vs EXIST_GRID predictions)
| cell | model | n_test | dates | dBrier_vs_grid | dLL_vs_grid | dLL_CI_date | p_cons_dLL |
| --- | --- | --- | --- | --- | --- | --- | --- |
| ALL | G_REF | 4502 | 12 | 0.00055 | 0.00237 | [-0.00962, 0.00963] | 0.7956 |
| ALL | G_SHOT | 4502 | 12 | 0.00147 | 0.00761 | [-0.00075, 0.01377] | 0.9915 |
| ALL | G_POS | 4502 | 12 | 0.00072 | 0.00181 | [-0.00043, 0.00404] | 0.9465 |
| ALL | G_JET | 4502 | 12 | 0.00031 | 0.00101 | [-0.00196, 0.00546] | 0.8441 |
| ALL | G_ALL | 4502 | 12 | 0.00337 | 0.01492 | [-0.00074, 0.02659] | 0.9990 |
| MID | G_REF | 742 | 12 | 0.00485 | 0.02219 | [-0.00095, 0.04403] | 0.9970 |
| MID | G_SHOT | 742 | 12 | 0.00159 | 0.02234 | [-0.00444, 0.04858] | 0.9640 |
| MID | G_POS | 742 | 12 | 0.00128 | 0.00263 | [-0.00610, 0.01143] | 0.7371 |
| MID | G_JET | 742 | 12 | 0.00045 | 0.00128 | [-0.00054, 0.00350] | 0.9365 |
| MID | G_ALL | 742 | 12 | 0.00579 | 0.03929 | [0.00571, 0.07626] | 0.9950 |

### F3 Dec-2026 ROI at real Kalshi asks (test 12-11..27; exact ceil(0.07p(1-p)) taker fee)
| cell | model|arm | n | dates | hit | mean_ask | ROI | CI_gid | CI_date | placebo_ROI |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ALL | EXIST_GRID|ALL | 4502 | 12 | 40.43% | 0.423 | -8.38% | [-11.18%, -5.26%] | [-10.61%, -6.15%] | -8.38% |
| ALL | EXIST_GRID|EDGE0 | 2421 | 12 | 47.46% | 0.492 | -7.02% | [-10.72%, -3.43%] | [-11.53%, -2.65%] | -8.62% |
| ALL | G_REF|ALL | 4502 | 12 | 40.43% | 0.423 | -8.38% | [-11.26%, -5.58%] | [-10.80%, -6.08%] | -8.38% |
| ALL | G_REF|EDGE0 | 2257 | 12 | 47.28% | 0.484 | -6.00% | [-9.59%, -2.44%] | [-9.47%, -2.41%] | -10.46% |
| ALL | G_SHOT|ALL | 4502 | 12 | 40.43% | 0.423 | -8.38% | [-11.20%, -5.45%] | [-10.82%, -6.11%] | -8.38% |
| ALL | G_SHOT|EDGE0 | 2288 | 12 | 47.95% | 0.491 | -5.85% | [-9.46%, -2.34%] | [-9.85%, -1.27%] | -9.74% |
| ALL | G_ALL|ALL | 4502 | 12 | 40.43% | 0.423 | -8.38% | [-11.26%, -5.39%] | [-10.80%, -6.10%] | -8.38% |
| ALL | G_ALL|EDGE0 | 2048 | 12 | 47.85% | 0.493 | -6.49% | [-10.39%, -2.72%] | [-11.40%, -1.56%] | -9.87% |
| MID | EXIST_GRID|ALL | 742 | 12 | 49.73% | 0.507 | -5.70% | [-12.76%, 1.56%] | [-14.67%, 2.05%] | -5.70% |
| MID | EXIST_GRID|EDGE0 | 357 | 12 | 55.18% | 0.546 | -2.55% | [-12.08%, 6.49%] | [-15.01%, 9.47%] | -8.75% |
| MID | G_REF|ALL | 742 | 12 | 49.73% | 0.507 | -5.70% | [-13.93%, 1.62%] | [-14.40%, 2.16%] | -5.70% |
| MID | G_REF|EDGE0 | 353 | 12 | 55.24% | 0.543 | -1.90% | [-11.32%, 7.74%] | [-11.62%, 7.84%] | -9.53% |
| MID | G_SHOT|ALL | 742 | 12 | 49.73% | 0.507 | -5.70% | [-13.10%, 1.29%] | [-14.48%, 2.54%] | -5.70% |
| MID | G_SHOT|EDGE0 | 355 | 12 | 55.49% | 0.547 | -2.17% | [-10.26%, 5.56%] | [-13.69%, 7.99%] | -7.93% |
| MID | G_ALL|ALL | 742 | 12 | 49.73% | 0.507 | -5.70% | [-13.26%, 1.48%] | [-14.59%, 2.51%] | -5.70% |
| MID | G_ALL|EDGE0 | 340 | 12 | 55.29% | 0.545 | -2.16% | [-11.23%, 5.99%] | [-12.26%, 8.75%] | -9.10% |

### F3 diagnostics vs Kalshi mid (not in formal ledger)
| cell | model | dBrier_vs_mid | dLL_vs_mid | dLL_CI_date | p_cons_dLL |
| --- | --- | --- | --- | --- | --- |
| ALL | EXIST_BOX | 0.00268 | 0.00885 | [0.00507, 0.01298] | 1.0000 |
| ALL | EXIST_GRID | 0.01229 | 0.03368 | [0.01568, 0.05446] | 1.0000 |
| ALL | G_REF | 0.01284 | 0.03604 | [0.02357, 0.05024] | 1.0000 |
| ALL | G_SHOT | 0.01376 | 0.04129 | [0.02300, 0.05920] | 1.0000 |
| ALL | G_POS | 0.01301 | 0.03549 | [0.01890, 0.05566] | 1.0000 |
| ALL | G_JET | 0.01260 | 0.03468 | [0.01582, 0.06147] | 1.0000 |
| ALL | G_ALL | 0.01566 | 0.04860 | [0.03074, 0.06540] | 1.0000 |
| MID | EXIST_BOX | 0.00860 | 0.02206 | [0.00927, 0.03765] | 1.0000 |
| MID | EXIST_GRID | 0.03504 | 0.11311 | [0.06521, 0.15735] | 1.0000 |
| MID | G_REF | 0.03989 | 0.13530 | [0.07667, 0.19832] | 1.0000 |
| MID | G_SHOT | 0.03663 | 0.13545 | [0.07205, 0.20659] | 1.0000 |
| MID | G_POS | 0.03632 | 0.11574 | [0.06811, 0.16173] | 1.0000 |
| MID | G_JET | 0.03549 | 0.11439 | [0.06860, 0.16142] | 1.0000 |
| MID | G_ALL | 0.04083 | 0.15239 | [0.08181, 0.22926] | 1.0000 |

### Supplementary S1 within-2025-26 true-shot split (G_SHOT_TRUE vs EXIST_GRID)
| cell | model | n_train | n_test | dBrier_vs_grid | dLL_vs_grid | dLL_CI_date | p_cons_dLL |
| --- | --- | --- | --- | --- | --- | --- | --- |
| ALL | G_SHOT_TRUE | 8188 | 12052 | 0.00015 | 0.00031 | [-0.00068, 0.00128] | 0.7436 |
| MID | G_SHOT_TRUE | 8126 | 12009 | 0.00012 | 0.00024 | [-0.00066, 0.00120] | 0.6812 |

## Gates and verdict
- coverage_gate=True (all-sport Dec-2026 15+ dates & 23k+ legs); hist F1/F2 ran=True.
- F3 test dates: all-cell=12, MID(35-70)=12 (both < 15-date ROI gate).
- Primary F3 cell/model/arm: MID / G_ALL / EDGE0: ROI=-2.16%, n=340, CI_gid=[-11.23%, 5.99%], CI_date=[-12.26%, 8.75%]; BH q=1.0000, Holm q=1.0000.
- Primary F3 G_ALL vs Kalshi mid (MID cell): dBrier=0.04083, dLL=0.15239 (see diagnostics table); beats_mid_brier=False, beats_mid_logloss=False; G_ALL vs EXIST_GRID dLL=0.0393 (MID cell).
- Deploy cells (beneficial BH log-loss score tests): none.
- **Verdict: NO EDGE** — 0 beneficial BH / 0 beneficial Holm findings across 88 tests; F3 ROI cannot satisfy the 15-ET-date gate (12 dates) and B1 close coverage is limited to 8 dates.

## Limitations and next steps
- True spatial shot-chart x/y geometry is unavailable locally; play-text zones are coarse (rim/mid/three) and only cover 2025-26 and 2026-27. 2023-25 training cannot include SHOT_TRUE.
- Historical `ask` is consensus `po` proxy (no real historical Kalshi asks); MID cell on historical data is nearly identical to ALL because `po` spans ~0.05-0.79. No historical ROI is claimed.
- F3 test window is 12 ET dates (19 total), below the 15-date ROI gate; B1 close covers only 2026-12-16..26 (8 dates, 866 rows).
- F3 `dvp_stat`, `dvp_posg_stat`, `t_pace`, blowout features use causal 2026-27 box rolling approximations; `blowout_sens` for F3 is an empirical prior-10 blowout-vs-close minutes difference proxy rather than the exact historical definition. Referee crew unknown rate is 29.7% for F3 all-3-known vs 3.4% historical unknown.
- Existing repository features already include positional defense, travel/timezone, altitude and crew index terms; marginal signal from re-derived versions is minimal.
- Next: only revisit with true shot-chart coordinates (NBA Stats ShotChartDetail / Second Spectrum) and longer F3 settlement history (15+ ET dates) with real Kalshi asks and sharp close; keep current models unchanged.

## Files
- Scripts: `research/freebuff_runs/scout002_build_features.py`, `scout002_build_panels.py`, `scout002_eval.py`
- Work artifacts (not deliverables): large intermediates and cloud logs removed; audit panels preserved at `research/freebuff_runs/scout002_work/inputs/` (`hist_panel.parquet`, `f3_panel.parquet`, `panels_meta.json`) plus `features_meta.json`
- Report: `research/freebuff_runs/gh032_scout_002.md`, `gh032_scout_002.json`; MASTER_FINDINGS summary appended
