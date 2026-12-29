# FBQ-846: CatBoost with direct fee-adjusted EV and focal objectives on NBA assists/threes and NHL points

Research run: 2026-12-27. Research only. No SQLite database was opened or changed. No recorder, live model, port, trading API, running process, git commit or push was touched. All new files are inside `/workspace/master-betting/research/freebuff_runs/`. Heavy CatBoost training, feature-driven CatBoost refits and per-cell cluster bootstrap/placebo sweeps ran in Agent37 Tier 2 cloud sandboxes (three parallel jobs, total estimated cost about $0.01); local Python built compact inputs, ran the global BH/Holm rollup, frozen evaluator/blind-recompute checks and formatted this report.

## 1. Verdict and strongest counterargument
- **Verdict: NO EDGE** (`EDGE=False`, `DEPLOYABLE_FIX=False`); confidence: high (for rejecting the tiny-2025-win to positive-ROI hypothesis across tested cells); moderate overall because the parent tiny wins were already non-significant and custom focal/EV hyperparameters were fixed.
- **Strongest counterargument first:** The premise itself fails under the parent protocol: CatBoost log-loss did not reproduce any tiny 2025 market Brier win (market won all 15 main-line season cells), and our focal/EV objectives moved calibration in the wrong direction (higher Brier, worse log-loss, positive-ROI cells 2/60 and none significant); a differently tuned focal/EV implementation on main-line-only training could behave differently, but that is speculative and the price-matched placebo shows no selection skill.
- **Gate check:** 60 selected-bet ROI cells were tested; positive-ROI cells = 2/60, cells with both game- and ET-date-clustered 95% CI lower bounds > 0 = 0, cells passing n>=50 / >=15 dates / both CI >0 / BH q<=0.05 / Holm<=0.05 = 0; 0 models beat Kalshi mid and 0 beat B1 close significantly on Brier/log-loss; F3 test window has 8 ET dates (<15 required).
- **Why this is not a calibration/process fix either:** no CatBoost objective beat the market on Brier or log-loss in any season cell; 0 model-vs-baseline comparisons are significant favorable results; 143/215 cells survive global BH (142 harmful, 1 feature candidate NHL 2024 cand_shot_quality8 with q=0.0465) and 95/215 survive Holm (all harmful), so 0 beneficial results survive both BH and Holm.

## 2. Objective / hypothesis
- Parent diagnosis: isolated single-season market wins on NBA assists/threes 2025 and NHL points 2025 (~0.0003-0.0004 Brier) were not significant under log-loss training; log-loss spends capacity on rows that are never bet.
- Hypothesis: training CatBoost on a differentiable fee-adjusted EV objective or focal objective concentrates fit on bettable rows and turns the tiny Brier wins into positive selected-bet ROI in the next season.
- Counterargument tested first: custom focal/EV objectives overfit probability noise; if the 2025 wins were chance, focal/EV objectives should degrade calibration and not create ROI.

## 3. Data, fixed splits and guardrails
Targets, row counts and splits (all verified read-only derived files; parent intermediate season parquets had been deleted, so the parent's exact feature builder was reused on the same verified inputs):

| Verified input | Rows / count | Use |
| --- | --- | --- |
| research/runpod_gpu/batch19_build/data/kalshi_pregame_snapshots.parquet | 3,028,906 | Dec-2026 Kalshi prop universe audit |
| .../book_game_snapshots_dec.parquet | 1,515,041 | game markets only (no prop close) |
| .../sharp_event_odds.parquet | 5,442,994 | B1 close player props (Dec-15..26 close snapshots only) |
| research/forward_tracker/results.jsonl | 31,540 lines / 31,153 graded tickers | outcomes |
| .../nba_games.parquet, nhl_games.parquet | 3,904 / 4,547 | schedule, pace, congestion |
| .../nba_box_player_games.parquet, nhl_box_player_games.parquet | 6,579 / 17,712 | F3 box prior-form candidates |
| data/projection_cache/nba_{assists,threes}_scored.pkl | 23,804 / 21,013 | historical NBA contracts + parent features |
| data/projection_cache/nhl_contracts.pkl + nhl_raw.pkl + nhl_r2/*.pkl (4,085 files) + nhl_factors/games_analysis.pkl | 14,298 contracts / 147,005 player-games | historical NHL points contracts + parent features |

- Rebuilt target season panels: NBA assists/threes 44,817 contract rows (main 35,641) for seasons 2023-24..2025-26; NHL points 7,572 rows (main 6,870) for 2023-24..2026-27 partial (through 2026-10-20).
- Real-vig historical prices are the book consensus quotes already in the scored panels: mean overround 1.0695 (NBA assists, mean books 4.29), 1.0684 (NBA threes, 5.71), 1.0660 (NHL points, 3.12); ROI gate requires books>=2 and overround>1.02. `translated_main_fair` rows used = 0.
- Fixed season split (strict chronological): NBA tests 2024-25 (fit 2023-24) and 2025-26 (fit 2023-24..2024-25); NHL tests 2024-25 (fit 2023-24), 2025-26 (fit 2023-24..2024-25) and partial 2026-27 (fit 2023-24..2025-26, reported with `partial=True`). No Nov 28-29 rows were fit.
- Dec-2026 F3 coverage (full multi-date `research/model_continuous/quote_time_log` joined to results.jsonl): **53,449 graded pregame legs, 20 ET dates, 809 games** (NBA 28,456, NCAAB 20,784, NHL 4,209) — passes 15+ dates / 23k+ legs. Target study cells: 17,137 legs, 18 ET dates, 207 games (NBA assists 5,497; NBA threes 7,431; NHL points 4,209).
- F3 fixed split: train 2026-12-03..2026-12-12 (8,682 legs, 10 ET dates, 121 games), test 2026-12-13..2026-12-26 (8,455 legs, **8 ET dates**, 86 games; zero game overlap). An expanding-by-ET-date retrain each test date was also run (each test date predicted only by models fit on strictly earlier ET dates). ET dates come from `game_start_utc` converted to America/New_York; box-score dates were verified 100% equal to ET slate dates via the game tables' start_utc.
- F3 real asks with spread <= 0.05 and 0.05 <= ask <= 0.97 for selection; exact taker fee `ceil(7*p*(1-p)*100)/100` (same as frozen_evaluator). B1 close from sharp_event_odds exact-line player props matches only 808/8,455 test legs (9.6%; book main lines; no close before Dec 15), so B1 coverage is partial and cannot certify the full test window.
- Guardrails: no maker-ROI claim (shadow_quotes.db is 0 bytes and `fbq404_work/shadow_sim.parquet` is absent; maker_fill_simulator not invoked); no SQLite DB opened; no recorders/live models/ports/APIs/bets/RFQs/secrets; no git commit or push; DNP excluded by the pregame market rows (no DNP rows in the scored contract inputs or pregame quote legs).

## 4. Methods
- Identical parent pregame feature sets for all objectives: NBA 29 features (line + 28 parent features), NHL 77 features (line + parent rolling/team-context features). No same-game outcome columns were used; all rolling features are shifted strictly prior.
- CatBoost classifiers: (1) `cb_logloss` = standard binary Logloss; (2) `cb_focal` = binary focal loss gamma=2.0 implemented as a CatBoost custom `calc_ders_range` objective (numeric Hessian clipped); (3) `cb_ev` = direct fee-adjusted EV/asymmetric weighted BCE, weights w0=cost for losses and w1=1-cost for wins with cost = offered price + exact taker fee (same formulation as FBQ-655), implemented as a CatBoost custom objective. All use iterations=350, learning_rate=0.05, l2_leaf_reg=3.0, Bernoulli subsample=0.85, rsm=0.8, seed=20261227, depth tuned only on earlier-season/group holdout validation (depth=4 or 6) and then held fixed across objectives.
- Evaluated on main-line rows: Brier/log-loss vs vig-free market close (season) or Kalshi mid (F3). Selected-bet ROI: primary (over) and secondary (under) sides selected when p_model - offered price >= 2pp, price in [0.05,0.97], real-vig gate; exact taker fee; cluster bootstrap 95% CI and cluster-robust p by game and by ET date; price-band-matched random-selection placebo (300 draws) for every cell.
- Multiple testing: global BH and Holm across all 215 formal cells (plus family-level BH/Holm), covering sport x market x objective Brier/logloss comparisons, selected ROI cells, feature-discovery tests and F3 tests. F3 was compared against Kalshi mid and, on exact-line subsets, B1 market close.
- Feature discovery (>=2 new candidate variables; strict prior, WF OOS): NBA `cand_pace10` (team prior 10-game total-points pace), `cand_cong4` (prior games in last 4 days), `cand_min_trend` (prior 3- vs 8-game minutes trend), `cand_vig` (book overround-1), `cand_book_basis` (actual-book vs consensus price); NHL `cand_pace10`, `cand_cong4`, `cand_shot_quality8` (prior iff/icf ratio), `cand_pp_eff8` (prior PP points per PP minute), `cand_vig`; F3 `box_stat3` (prior 3-game box stat form) and `box_cong4` (team 4-day congestion). Each candidate was added alone to the base CatBoost log-loss model and tested OOS on every test season, game-clustered.

## 5. Season walk-forward results
### 5.1 Brier / log-loss (main segment, real-vig market close)
| sport | market | season | model | n | brier | logloss | market_brier | market_logloss |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| NBA | player_assists | 2024 | cb_ev | 6499 | 0.26944 | 0.81852 | 0.24494 | 0.68294 |
| NBA | player_assists | 2024 | cb_focal | 6499 | 0.25417 | 0.75521 | 0.24494 | 0.68294 |
| NBA | player_assists | 2024 | cb_logloss | 6499 | 0.25060 | 0.69450 | 0.24494 | 0.68294 |
| NBA | player_assists | 2024 | market | 6499 | 0.24494 | 0.68294 | n/a | n/a |
| NBA | player_assists | 2025 | cb_ev | 5913 | 0.26086 | 0.82515 | 0.24474 | 0.68258 |
| NBA | player_assists | 2025 | cb_focal | 5913 | 0.25048 | 0.71026 | 0.24474 | 0.68258 |
| NBA | player_assists | 2025 | cb_logloss | 5913 | 0.24729 | 0.68772 | 0.24474 | 0.68258 |
| NBA | player_assists | 2025 | market | 5913 | 0.24474 | 0.68258 | n/a | n/a |
| NBA | player_threes | 2024 | cb_ev | 6099 | 0.25635 | 0.77243 | 0.23752 | 0.66730 |
| NBA | player_threes | 2024 | cb_focal | 6099 | 0.24980 | 0.72234 | 0.23752 | 0.66730 |
| NBA | player_threes | 2024 | cb_logloss | 6099 | 0.24518 | 0.68372 | 0.23752 | 0.66730 |
| NBA | player_threes | 2024 | market | 6099 | 0.23752 | 0.66730 | n/a | n/a |
| NBA | player_threes | 2025 | cb_ev | 5736 | 0.25205 | 0.72458 | 0.24045 | 0.67369 |
| NBA | player_threes | 2025 | cb_focal | 5736 | 0.24865 | 0.70697 | 0.24045 | 0.67369 |
| NBA | player_threes | 2025 | cb_logloss | 5736 | 0.24377 | 0.68046 | 0.24045 | 0.67369 |
| NBA | player_threes | 2025 | market | 5736 | 0.24045 | 0.67369 | n/a | n/a |
| NHL | player_points | 2024 | cb_ev | 1498 | 0.29325 | 1.05134 | 0.24274 | 0.67821 |
| NHL | player_points | 2024 | cb_focal | 1498 | 0.26192 | 0.88315 | 0.24274 | 0.67821 |
| NHL | player_points | 2024 | cb_logloss | 1498 | 0.25961 | 0.71457 | 0.24274 | 0.67821 |
| NHL | player_points | 2024 | market | 1498 | 0.24274 | 0.67821 | n/a | n/a |
| NHL | player_points | 2025 | cb_ev | 1537 | 0.33858 | 1.49993 | 0.24056 | 0.67393 |
| NHL | player_points | 2025 | cb_focal | 1537 | 0.26318 | 0.87875 | 0.24056 | 0.67393 |
| NHL | player_points | 2025 | cb_logloss | 1537 | 0.25145 | 0.69634 | 0.24056 | 0.67393 |
| NHL | player_points | 2025 | market | 1537 | 0.24056 | 0.67393 | n/a | n/a |
| NHL | player_points | 2026 | cb_ev | 2178 | 0.27254 | 1.04633 | 0.22315 | 0.63686 |
| NHL | player_points | 2026 | cb_focal | 2178 | 0.25095 | 0.71364 | 0.22315 | 0.63686 |
| NHL | player_points | 2026 | cb_logloss | 2178 | 0.23709 | 0.66780 | 0.22315 | 0.63686 |
| NHL | player_points | 2026 | market | 2178 | 0.22315 | 0.63686 | n/a | n/a |

- Every CatBoost objective is worse than the market close in every full season and every target cell. `cb_logloss` is the closest (NBA assists 2025 ΔBrier +0.00255, NBA threes 2025 +0.00332, NHL points 2025 +0.01089); `cb_focal` and `cb_ev` are much worse on Brier and log-loss (e.g., NHL points 2025 cb_ev Brier 0.3386 vs market 0.2406). None beats the market.

### 5.2 Selected-bet ROI at real-vig prices (main-line, exact taker fee, cluster CIs, placebo)
Positive-ROI cells (all 60 selection cells have a price-matched placebo; full table in JSON):
| sport | market | season | objective | side | split | n | dates | hit_rate | mean_price | roi_pct | roi_ci_game_lo | roi_ci_game_hi | roi_ci_date_lo | roi_ci_date_hi | p_roi_game | placebo_mean_roi_pct | placebo_p | q_bh_global |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| NHL | player_points | 2025 | cb_focal | secondary | n/a | 355 | 91 | 0.4817 | 0.4293 | 8.5049 | -4.3340 | 22.3291 | -4.3340 | 22.3291 | 0.2145 | 5.4183 | 0.3189 | 0.2635 |
| NHL | player_points | 2025 | cb_logloss | secondary | n/a | 403 | 89 | 0.5310 | 0.5092 | 0.6574 | -10.4764 | 11.5344 | -10.4764 | 11.5344 | 0.9101 | 1.8560 | 0.6246 | 0.9274 |

- 58/60 selection cells have negative point-estimate ROI. The only positive cells are NHL points 2025 `cb_focal` secondary (+8.50%, n=355, 91 dates, game/date CI lower -4.33%, p=0.215, placebo p=0.319) and NHL points 2025 `cb_logloss` secondary (+0.66%, n=403, 89 dates, CI lower -10.48%, p=0.910, placebo p=0.625). Neither has CI lower > 0 or BH/Holm significance.
- Selected cells rarely beat their price-matched placebo (e.g., NBA assists 2025 cb_logloss primary ROI -7.71% vs placebo -16.04%, p_placebo=0.013, still negative; most placebo p>0.25). There is no cell with positive ROI and both clustered CIs above zero.

### 5.3 Multiplicity and feature discovery
- Formal ledger: **215 tests**; global BH q<=0.05: 143 (beneficial 1, harmful 142); global Holm<=0.05: 95 (beneficial 0, harmful 95). All significant cells except one are worse than market or negative ROI; the single beneficial global-BH survivor is the NHL points 2024 feature candidate `cand_shot_quality8` (ΔBrier -0.00508, p=0.031, q=0.0465), which fails Holm (p_holm=1.0), is insignificant in 2025 (ΔBrier +0.00041, p=0.800) and 2026 (+0.00025, p=0.826), and does not improve selected ROI. **Zero beneficial cells survive both global BH and Holm.**
| family | tests | BH_q<=0.05 | Holm<=0.05 | beneficial_BH |
| --- | --- | --- | --- | --- |
| f3_b1_brier | 18 | 10 | 4 | 0 |
| f3_b1_logloss | 18 | 10 | 5 | 0 |
| f3_mid_brier | 18 | 14 | 12 | 0 |
| f3_mid_logloss | 18 | 16 | 12 | 0 |
| feature_discovery | 41 | 6 | 2 | 1 |
| roi_selection | 60 | 45 | 25 | 0 |
| season_brier | 21 | 21 | 19 | 0 |
| season_logloss | 21 | 21 | 16 | 0 |

- New candidate-variable WF tests (delta Brier vs base CatBoost log-loss; negative = improvement; every candidate has a strict-prior construction):
| sport | market | season | candidate | estimate | ci_game_lo | ci_game_hi | p_value | q_bh_global | p_holm_global | delta_logloss |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| NBA | player_assists | 2024 | cand_book_basis | -0.00061 | -0.00166 | 0.00026 | 0.20049 | 0.24984 | 1.00000 | -0.00129 |
| NBA | player_assists | 2024 | cand_cong4 | -0.00038 | -0.00121 | 0.00052 | 0.37740 | 0.44098 | 1.00000 | -0.00078 |
| NBA | player_assists | 2024 | cand_min_trend | -0.00066 | -0.00162 | 0.00035 | 0.18886 | 0.23885 | 1.00000 | -0.00139 |
| NBA | player_assists | 2024 | cand_pace10 | -0.00093 | -0.00184 | -0.00005 | 0.05756 | 0.07921 | 1.00000 | -0.00191 |
| NBA | player_assists | 2024 | cand_vig | -0.00068 | -0.00171 | 0.00025 | 0.15219 | 0.19593 | 1.00000 | -0.00141 |
| NBA | player_assists | 2025 | cand_book_basis | 0.00054 | -0.00002 | 0.00114 | 0.07195 | 0.09668 | 1.00000 | 0.00111 |
| NBA | player_assists | 2025 | cand_cong4 | 0.00073 | 0.00018 | 0.00135 | 0.01638 | 0.02497 | 1.00000 | 0.00149 |
| NBA | player_assists | 2025 | cand_min_trend | 0.00072 | 0.00017 | 0.00132 | 0.02076 | 0.03143 | 1.00000 | 0.00149 |
| NBA | player_assists | 2025 | cand_pace10 | 0.00023 | -0.00036 | 0.00085 | 0.47766 | 0.53619 | 1.00000 | 0.00051 |
| NBA | player_assists | 2025 | cand_vig | 0.00001 | -0.00057 | 0.00058 | 0.96258 | 0.97162 | 1.00000 | 0.00005 |
| NBA | player_assists | 2026 | box_cong4 | 0.00023 | -0.00118 | 0.00170 | 0.74258 | 0.78262 | 1.00000 | n/a |
| NBA | player_assists | 2026 | box_stat3 | 0.00103 | -0.00073 | 0.00264 | 0.15634 | 0.20007 | 1.00000 | n/a |
| NBA | player_threes | 2024 | cand_book_basis | 0.00188 | 0.00063 | 0.00312 | 0.00257 | 0.00452 | 0.24124 | 0.00382 |
| NBA | player_threes | 2024 | cand_cong4 | 0.00168 | 0.00085 | 0.00258 | 0.00015 | 0.00037 | 0.01957 | 0.00348 |
| NBA | player_threes | 2024 | cand_min_trend | 0.00099 | -0.00017 | 0.00184 | 0.03798 | 0.05555 | 1.00000 | 0.00202 |
| NBA | player_threes | 2024 | cand_pace10 | 0.00045 | -0.00045 | 0.00137 | 0.33004 | 0.38775 | 1.00000 | 0.00082 |
| NBA | player_threes | 2024 | cand_vig | 0.00007 | -0.00085 | 0.00098 | 0.87933 | 0.90027 | 1.00000 | 0.00006 |
| NBA | player_threes | 2025 | cand_book_basis | 0.00025 | -0.00037 | 0.00082 | 0.46121 | 0.52745 | 1.00000 | 0.00053 |
| NBA | player_threes | 2025 | cand_cong4 | 0.00027 | -0.00041 | 0.00085 | 0.42161 | 0.48735 | 1.00000 | 0.00063 |
| NBA | player_threes | 2025 | cand_min_trend | -0.00016 | -0.00076 | 0.00043 | 0.61438 | 0.65392 | 1.00000 | -0.00033 |
| NBA | player_threes | 2025 | cand_pace10 | -0.00046 | -0.00114 | 0.00016 | 0.17565 | 0.22346 | 1.00000 | -0.00094 |
| NBA | player_threes | 2025 | cand_vig | 0.00041 | -0.00029 | 0.00105 | 0.22392 | 0.27354 | 1.00000 | 0.00091 |
| NBA | player_threes | 2026 | box_cong4 | 0.00167 | 0.00021 | 0.00321 | 0.03378 | 0.05044 | 1.00000 | n/a |
| NBA | player_threes | 2026 | box_stat3 | 0.00255 | 0.00097 | 0.00374 | 0.00016 | 0.00040 | 0.02080 | n/a |
| NHL | player_points | 2024 | cand_cong4 | -0.00171 | -0.00654 | 0.00323 | 0.48219 | 0.53619 | 1.00000 | -0.00359 |
| NHL | player_points | 2024 | cand_pace10 | -0.00202 | -0.00673 | 0.00261 | 0.39977 | 0.46459 | 1.00000 | -0.00423 |
| NHL | player_points | 2024 | cand_pp_eff8 | -0.00274 | -0.00771 | 0.00167 | 0.25176 | 0.29905 | 1.00000 | -0.00518 |
| NHL | player_points | 2024 | cand_shot_quality8 | -0.00508 | -0.00952 | -0.00040 | 0.03095 | 0.04654 | 1.00000 | -0.01071 |
| NHL | player_points | 2024 | cand_vig | -0.00164 | -0.00664 | 0.00286 | 0.51518 | 0.56225 | 1.00000 | -0.00371 |
| NHL | player_points | 2025 | cand_cong4 | 0.00206 | -0.00051 | 0.00453 | 0.13662 | 0.17802 | 1.00000 | 0.00482 |
| NHL | player_points | 2025 | cand_pace10 | 0.00068 | -0.00266 | 0.00389 | 0.69291 | 0.73387 | 1.00000 | 0.00213 |
| NHL | player_points | 2025 | cand_pp_eff8 | -0.00005 | -0.00440 | 0.00384 | 0.97896 | 0.98354 | 1.00000 | 0.00005 |
| NHL | player_points | 2025 | cand_shot_quality8 | 0.00041 | -0.00290 | 0.00376 | 0.80047 | 0.83544 | 1.00000 | 0.00131 |
| NHL | player_points | 2025 | cand_vig | -0.00047 | -0.00335 | 0.00295 | 0.76530 | 0.80263 | 1.00000 | -0.00091 |
| NHL | player_points | 2026 | box_cong4 | 0.00167 | -0.00042 | 0.00383 | 0.20219 | 0.24984 | 1.00000 | n/a |
| NHL | player_points | 2026 | box_stat3 | 0.00002 | -0.00362 | 0.00386 | 0.99271 | 0.99271 | 1.00000 | n/a |
| NHL | player_points | 2026 | cand_cong4 | 0.00119 | -0.00099 | 0.00334 | 0.28961 | 0.34213 | 1.00000 | 0.00296 |
| NHL | player_points | 2026 | cand_pace10 | 0.00027 | -0.00210 | 0.00276 | 0.82416 | 0.85360 | 1.00000 | 0.00046 |
| NHL | player_points | 2026 | cand_pp_eff8 | 0.00154 | -0.00080 | 0.00396 | 0.20140 | 0.24984 | 1.00000 | 0.00349 |
| NHL | player_points | 2026 | cand_shot_quality8 | 0.00025 | -0.00175 | 0.00285 | 0.82580 | 0.85360 | 1.00000 | 0.00090 |
| NHL | player_points | 2026 | cand_vig | 0.00250 | 0.00036 | 0.00492 | 0.03735 | 0.05501 | 1.00000 | 0.00594 |

- Best nominal feature result is NHL points 2024 `cand_shot_quality8` (ΔBrier -0.00508, p=0.031, CI [-0.0095,-0.0004]); it is the only beneficial global-BH survivor (q=0.0465) but fails Holm (p_holm=1.0), is insignificant in 2025 (+0.00041, p=0.800) and 2026 (+0.00025, p=0.826), and does not replicate. No candidate improves consistently across seasons or survives both BH and Holm. Several candidates are significantly worse (e.g., NBA threes 2024 cand_cong4 +0.00168 p=0.00015; NBA threes F3 box_stat3 +0.00255 p=0.00016).

## 6. Dec-2026 real Kalshi F3 fixed split and expanding check
| sport | market | split | model | n | brier | logloss | market_brier | market_logloss |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| NBA | player_assists | expanding | cb_ev | 2948 | 0.22581 | 1.31218 | 0.12346 | 0.40480 |
| NBA | player_assists | expanding | cb_focal | 2948 | 0.18023 | 0.70470 | 0.12346 | 0.40480 |
| NBA | player_assists | expanding | cb_logloss | 2948 | 0.12643 | 0.41797 | 0.12346 | 0.40480 |
| NBA | player_assists | fixed | cb_ev | 2948 | 0.53342 | 4.51363 | 0.12346 | 0.40480 |
| NBA | player_assists | fixed | cb_focal | 2948 | 0.16808 | 0.56443 | 0.12346 | 0.40480 |
| NBA | player_assists | fixed | cb_logloss | 2948 | 0.12720 | 0.41925 | 0.12346 | 0.40480 |
| NHL | player_points | expanding | cb_ev | 836 | 0.33523 | 2.52738 | 0.11218 | 0.37567 |
| NHL | player_points | expanding | cb_focal | 836 | 0.15290 | 0.52406 | 0.11218 | 0.37567 |
| NHL | player_points | expanding | cb_logloss | 836 | 0.11564 | 0.39012 | 0.11218 | 0.37567 |
| NHL | player_points | fixed | cb_ev | 836 | 0.66175 | 4.77910 | 0.11218 | 0.37567 |
| NHL | player_points | fixed | cb_focal | 836 | 0.16876 | 0.56815 | 0.11218 | 0.37567 |
| NHL | player_points | fixed | cb_logloss | 836 | 0.11590 | 0.38740 | 0.11218 | 0.37567 |
| NBA | player_threes | expanding | cb_ev | 3955 | 0.20892 | 1.14949 | 0.13114 | 0.42208 |
| NBA | player_threes | expanding | cb_focal | 3955 | 0.18339 | 0.65088 | 0.13114 | 0.42208 |
| NBA | player_threes | expanding | cb_logloss | 3955 | 0.13428 | 0.43351 | 0.13114 | 0.42208 |
| NBA | player_threes | fixed | cb_ev | 3955 | 0.23420 | 1.19175 | 0.13114 | 0.42208 |
| NBA | player_threes | fixed | cb_focal | 3955 | 0.17465 | 0.54635 | 0.13114 | 0.42208 |
| NBA | player_threes | fixed | cb_logloss | 3955 | 0.13785 | 0.44575 | 0.13114 | 0.42208 |

- F3 selected-bet ROI on test rows at real Kalshi asks (spread<=0.05, exact fee, cluster CIs game/ET-date, placebo):
| sport | market | objective | split | n | dates | hit_rate | mean_price | roi_pct | roi_ci_game_lo | roi_ci_date_lo | p_roi_game | placebo_mean_roi_pct | placebo_p |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| NBA | player_assists | cb_ev | expanding | 1014 | 8 | 0.4152 | 0.4332 | -14.6119 | -23.1403 | -25.3165 | 0.0011 | -12.8328 | 0.6379 |
| NBA | player_assists | cb_focal | expanding | 1438 | 8 | 0.1822 | 0.2080 | -22.5988 | -31.9865 | -27.0852 | 0.0000 | -20.7676 | 0.6047 |
| NBA | player_assists | cb_logloss | expanding | 840 | 8 | 0.5702 | 0.5811 | -9.7514 | -19.4360 | -15.3401 | 0.0621 | -7.7623 | 0.6977 |
| NHL | player_points | cb_ev | expanding | 394 | 4 | 0.3503 | 0.3644 | -31.4612 | -43.3808 | -47.6397 | 0.0000 | -26.5785 | 0.7143 |
| NHL | player_points | cb_focal | expanding | 418 | 4 | 0.1555 | 0.2029 | -37.5449 | -57.6508 | -54.1599 | 0.0012 | -37.2996 | 0.5017 |
| NHL | player_points | cb_logloss | expanding | 310 | 4 | 0.6742 | 0.6789 | -13.8309 | -19.6178 | -18.3020 | 0.0000 | -7.4012 | 0.9003 |
| NBA | player_threes | cb_ev | expanding | 1217 | 8 | 0.4224 | 0.4373 | -18.3509 | -26.3917 | -31.6024 | 0.0000 | -13.5051 | 0.8372 |
| NBA | player_threes | cb_focal | expanding | 1997 | 8 | 0.1748 | 0.1917 | -19.9133 | -28.8429 | -27.2186 | 0.0000 | -20.7532 | 0.4219 |
| NBA | player_threes | cb_logloss | expanding | 1104 | 8 | 0.5951 | 0.6034 | -10.5937 | -16.5865 | -15.4066 | 0.0020 | -8.6301 | 0.7143 |
| NBA | player_assists | cb_ev | fixed | 1675 | 8 | 0.3755 | 0.3856 | -14.2898 | -21.2296 | -18.7158 | 0.0001 | -14.8069 | 0.4551 |
| NBA | player_assists | cb_focal | fixed | 1438 | 8 | 0.1502 | 0.1745 | -21.8492 | -31.4473 | -30.9395 | 0.0000 | -21.7519 | 0.5150 |
| NBA | player_assists | cb_logloss | fixed | 879 | 8 | 0.5620 | 0.5730 | -8.8964 | -17.7581 | -16.7385 | 0.0704 | -9.1395 | 0.4917 |
| NHL | player_points | cb_ev | fixed | 472 | 4 | 0.3008 | 0.3196 | -27.2649 | -45.3562 | -58.0718 | 0.0081 | -29.5489 | 0.3522 |
| NHL | player_points | cb_focal | fixed | 412 | 4 | 0.1383 | 0.1922 | -38.5913 | -58.2293 | -55.0890 | 0.0006 | -38.3993 | 0.5083 |
| NHL | player_points | cb_logloss | fixed | 292 | 4 | 0.6575 | 0.6609 | -15.5097 | -25.8364 | -25.8892 | 0.0031 | -8.1530 | 0.9136 |
| NBA | player_threes | cb_ev | fixed | 1522 | 8 | 0.3377 | 0.3436 | -16.6876 | -26.1743 | -24.0040 | 0.0006 | -15.9104 | 0.5415 |
| NBA | player_threes | cb_focal | fixed | 1943 | 8 | 0.1719 | 0.1892 | -20.3577 | -29.2729 | -26.7806 | 0.0000 | -20.7954 | 0.4252 |
| NBA | player_threes | cb_logloss | fixed | 1409 | 8 | 0.4187 | 0.4284 | -17.3405 | -25.1182 | -25.1211 | 0.0001 | -13.3303 | 0.8472 |

- No F3 selection cell has positive ROI; all are negative (-8.9% to -38.6% point estimates). The F3 test window has only 8 ET dates (NHL 4), below the mandatory 15-date gate, so F3 alone cannot certify EDGE even if ROI were positive.
- Baselines: Kalshi mid beats every CatBoost objective on Brier and log-loss in every F3 cell (0 of 36 model-vs-mid comparisons have the model better); cb_logloss is closest (e.g., NBA threes expanding Brier 0.1343 vs mid 0.1311, Δ +0.0031, p=0.0008; NBA assists expanding 0.1264 vs 0.1235, Δ +0.0030, p=0.058; NHL points expanding 0.1156 vs 0.1122, Δ +0.0035, p=0.234; all log-loss deltas are also positive).
- B1 market-close comparison: only 808/8,455 F3 test legs (9.6%) have an exact-line sharp book close; on that subset all 36 B1 comparisons show positive deltas (worse than B1 close) and 0 show a significant model win. B1_market_close coverage is insufficient to certify the full F3 test window; both the B1 and mid conditions fail.

## 7. Frozen evaluator and blind recompute
- Canonical `frozen_evaluator.py` evaluation (entry price = real offer/ask, exact taker fee, game-cluster bootstrap B=500). Note: `evaluate` scores every OOS main row with `p_model` and computes ROI from the entry ask for every row regardless of selection threshold, so frozen ROI is identical across objectives (buy-every-leg benchmark, all negative); objective differences show in frozen Brier/log-loss and in the selected-bet tables:
| eval | n | hit_rate | brier | log_loss | roi_post_fee | ci_lo | ci_hi | p_roi_le0 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| f3|expanding|cb_ev | 7739 | 0.4958 | 0.2290 | 1.3603 | -0.1141 | -0.1418 | -0.0833 | 1.0000 |
| f3|expanding|cb_focal | 7739 | 0.4958 | 0.1789 | 0.6577 | -0.1141 | -0.1418 | -0.0833 | 1.0000 |
| f3|expanding|cb_logloss | 7739 | 0.4958 | 0.1293 | 0.4229 | -0.1141 | -0.1418 | -0.0833 | 1.0000 |
| f3|fixed|cb_ev | 7739 | 0.4958 | 0.3944 | 2.8447 | -0.1141 | -0.1418 | -0.0833 | 1.0000 |
| f3|fixed|cb_focal | 7739 | 0.4958 | 0.1715 | 0.5556 | -0.1141 | -0.1418 | -0.0833 | 1.0000 |
| f3|fixed|cb_logloss | 7739 | 0.4958 | 0.1314 | 0.4294 | -0.1141 | -0.1418 | -0.0833 | 1.0000 |
| nba|all|cb_ev | 24247 | 0.4691 | 0.2599 | 0.7863 | -0.1360 | -0.1474 | -0.1237 | 1.0000 |
| nba|all|cb_focal | 24247 | 0.4691 | 0.2509 | 0.7246 | -0.1360 | -0.1474 | -0.1237 | 1.0000 |
| nba|all|cb_logloss | 24247 | 0.4691 | 0.2468 | 0.6868 | -0.1360 | -0.1474 | -0.1237 | 1.0000 |
| nhl|all|cb_ev | 5213 | 0.4301 | 0.2980 | 1.1815 | -0.1494 | -0.1866 | -0.1098 | 1.0000 |
| nhl|all|cb_focal | 5213 | 0.4301 | 0.2577 | 0.8110 | -0.1494 | -0.1866 | -0.1098 | 1.0000 |
| nhl|all|cb_logloss | 5213 | 0.4301 | 0.2478 | 0.6897 | -0.1494 | -0.1866 | -0.1098 | 1.0000 |

- `blind_recompute.py` on primary season cb_logloss OOS predictions (NBA+NHL main): result=REPRO_OK_NO_EDGE, reproduction_ok=True, brier_skill_vs_market=-0.016898342492021268, blocks=[].

## 8. Files produced and disk hygiene
- Report: `/workspace/master-betting/research/freebuff_runs/fbq846_ml_catboost_direct_fee_ev_objective_props.md`; metrics JSON: `/workspace/master-betting/research/freebuff_runs/fbq846_ml_catboost_direct_fee_ev_objective_props.json`; script: `/workspace/master-betting/research/freebuff_runs/fbq846_ml_catboost_direct_fee_ev_objective_props.py`. No `_preds.csv` is kept because the verdict is NO EDGE (OOS prediction tables were temporary for frozen_evaluator/blind_recompute and deleted). No intermediate panel/agent37/prediction parquets remain; all new files are inside `research/freebuff_runs/`; no shared input parquet or existing study report was overwritten; no git commit or push was made.

## 9. Six-line summary
1. Verdict: NO EDGE (EDGE=False, DEPLOYABLE_FIX=False); strongest counterargument first: CatBoost log-loss did not reproduce the tiny 2025 market wins under the parent protocol and focal/EV objectives degraded calibration and created no selected-bet edge.
2. Season walk-forward (real-vig consensus book prices, books>=2/overround>1.02): all three CatBoost objectives are worse than the market close on Brier and log-loss in every NBA assists/threes and NHL points season cell; 0/114 model-vs-baseline comparisons are significant model wins; best nominal feature (NHL 2024 cand_shot_quality8) survives global BH only (q=0.0465), fails Holm and flips sign in 2025/2026, so no beneficial result survives both BH and Holm.
3. Selected-bet ROI: 58/60 cells negative; the two positive cells (NHL points 2025 cb_focal secondary +8.50%, n=355/91 dates, CI lower -4.33%, p=0.215; cb_logloss secondary +0.66%, n=403/89 dates, CI lower -10.48%, p=0.910) fail CI, BH/Holm and placebo checks; 0 cells pass n>=50 / >=15 dates / both clustered CIs >0 / BH q<=0.05 / Holm<=0.05.
4. F3 Dec-2026 real Kalshi asks: full quote_time_log+results coverage passes (53,449 legs, 20 ET dates, 809 games), study cells 17,137 legs / 18 ET dates; fixed test 2026-12-13..26 has 8,455 legs / 8 ET dates (<15 gate) and zero game overlap; every F3 objective loses to Kalshi mid on Brier/log-loss, all F3 selection ROI cells are negative (-8.9% to -38.6%), B1 close exact-line coverage is only 9.6% (808/8,455) and all 36 B1 comparisons are worse than B1.
5. Guardrails/hygiene: translated_main_fair used=0; ET dates via America/New_York; exact ceil fee; no maker-ROI claim, no SQLite opened, no bets/APIs/secrets/live wiring/git push; artifacts `fbq846_ml_catboost_direct_fee_ev_objective_props.{py,md,json}`; intermediate panels/preds deleted; MASTER_FINDINGS append-only.
