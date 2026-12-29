# FBQ-721: Causal Online Bayesian Model Averaging Across Sport x Stat Regimes

**Date:** 2026-12-26  |  **Verdict:** **NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False)

## 1. Objective
Test whether strictly causal, exponentially tilted posterior log-score weights over four diverse base families (GBDT residual, ridge-logit residual, NB2/parametric, and market prior) adapt better than static equal/simplex ensembles and the market baseline across F1/F2 historical real-vig folds and F3 Dec-2026 real Kalshi asks.

## 2. Data & Guardrails
- Historical rows=112,089; seasons={'2023-24': 26810, '2024-25': 43463, '2025-26': 41816}; sports={'NBA': 73146, 'NCAAB': 33666, 'NHL': 5277}; date range=['2023-10-10', '2026-04-16']. Sources: NBA `fs_nba_base.parquet` real-vig `nv_over`; NHL/NCAAB `fs_parlay_legs.parquet` real-vig `book_contract`/`book_game_contract`. `translated_main_fair` used=0; Nov 28-29 excluded; F1/F2 gid overlap={'F1': 0, 'F2': 0}.
- F3 rows=28,514, tickers=28,514, games=853, ET dates=18 (2026-12-03..2026-12-25), paired YES/NO real Kalshi quotes, spread<=0.05, exact ceil taker fees. Global coverage: quote files=523, quote rows=3,032,158, settled quote tickers=30,952, settled ET dates=20, coverage gate (>=15 ET dates and >=23k legs)=True.
- Guardrails: ET `slate_date` computed from `game_start_utc` via `America/New_York`; `odds_hist.db` opened only with read-only URI (`{'opened_read_only': True, 'prop_lines_rows': 689912, 'snapshot_min': '2023-09-08T00:10:41Z', 'snapshot_max': '2026-10-21T01:00:36Z', 'overlap_with_dec2026_f3': False}`); no `translated_main_fair`; no maker-ROI claim (maker simulation is diagnostic only); no live/model/API/secrets/bets.

## 3. Method
- **Base families:** (1) GBDT residual over market logit (`HistGradientBoostingRegressor`); (2) ridge-logit residual with L2=100; (3) NB2 count model for NBA/NHL player props and regularized Platt-line parametric model for NCAAB team markets where actual magnitudes are absent; (4) market prior. All fit only on prior seasons; F3 is zero-refit on all historical seasons.
- **Causal online BMA:** weights `w_t = softmax(tau * S_t)` where `S_t = gamma*S_(t-1) + mean_date log p_k(y)` updates only after scoring each date. F1 fixed default={'gamma': 0.95, 'tau': 2.0}; F2 tuned on F1 OOS={'gamma': 0.99, 'tau': 4.0, 'F1_logloss': 0.6647460894519296}; F3 tuned on F1+F2 OOS={'gamma': 0.99, 'tau': 4.0, 'F1_F2_logloss': 0.6650818236761875}.
- F1 mean BMA weights={'gbdt': 0.18787166198739153, 'ridge': 0.17642620085497898, 'param': 0.31426826635693067, 'market': 0.3214338708006988}; last date weights={'gbdt': 0.17935443002083046, 'ridge': 0.23974837896940987, 'param': 0.291086584674585, 'market': 0.28981060633517464}.
- F2 mean BMA weights={'gbdt': 0.009269773113444294, 'ridge': 0.08989949353774453, 'param': 0.38836466560755145, 'market': 0.5124660677412598}; last date weights={'gbdt': 0.008452755275191973, 'ridge': 0.20983615090812752, 'param': 0.39713308001032205, 'market': 0.38457801380635837}.
- F3 mean BMA weights={'gbdt': 0.0033378245963091692, 'ridge': 0.29274161474445176, 'param': 0.12996041460729063, 'market': 0.5739601460519484}; last date weights={'gbdt': 0.0018185458565750932, 'ridge': 0.33286815312679713, 'param': 0.01487029830185292, 'market': 0.650443002714775}.

## 4. Core OOS Results
Clustered B=2000 bootstrap by `gid` and ET `date`; negative delta = model beats benchmark.

| Fold | Model | Brier | LogLoss | ECE |
|---|---|---|---|---|
| F1 | BMA | 0.237889 | 0.665817 | 0.020286 |
| F1 | equal | 0.238644 | 0.667344 | 0.027747 |
| F1 | simplex | 0.238970 | 0.668035 | 0.032678 |
| F1 | market | 0.237243 | 0.664594 | 0.009772 |
| F1 | gbdt | 0.243531 | 0.678706 | 0.064811 |
| F1 | ridge | 0.246255 | 0.685238 | 0.042421 |
| F1 | param | 0.237548 | 0.665249 | 0.007948 |
| F2 | BMA | 0.237619 | 0.665431 | 0.008961 |
| F2 | equal | 0.237810 | 0.665853 | 0.015551 |
| F2 | simplex | 0.237666 | 0.665522 | 0.012260 |
| F2 | market | 0.237747 | 0.665762 | 0.014207 |
| F2 | gbdt | 0.241075 | 0.674524 | 0.045382 |
| F2 | ridge | 0.237581 | 0.665326 | 0.006363 |
| F2 | param | 0.237889 | 0.665969 | 0.009189 |
| F3 | BMA | 0.128310 | 0.413426 | 0.006757 |
| F3 | equal | 0.128804 | 0.416140 | 0.009302 |
| F3 | simplex | 0.129274 | 0.418296 | 0.007149 |
| F3 | market | 0.127763 | 0.411017 | 0.004832 |
| F3 | gbdt | 0.134557 | 0.443473 | 0.073375 |
| F3 | ridge | 0.128070 | 0.412617 | 0.011371 |
| F3 | param | 0.143456 | 0.472266 | 0.080735 |

### Formal BMA comparisons
| Fold | Comparison | Metric | Delta | CI_gid | CI_date | p_raw | BH q | Holm p |
|---|---|---|---|---|---|---|---|---|
| F1 | BMA_vs_market | brier | 0.000647 | [0.000325, 0.000956] | [0.000328, 0.000972] | 0.0020 | 0.0038 | 0.0380 |
| F1 | BMA_vs_market | logloss | 0.001223 | [0.000620, 0.001882] | [0.000522, 0.001928] | 0.0010 | 0.0024 | 0.0440 |
| F1 | BMA_vs_equal | brier | -0.000754 | [-0.000876, -0.000634] | [-0.000894, -0.000616] | 0.0010 | 0.0024 | 0.0380 |
| F1 | BMA_vs_equal | logloss | -0.001527 | [-0.001776, -0.001286] | [-0.001820, -0.001226] | 0.0010 | 0.0024 | 0.0380 |
| F1 | BMA_vs_simplex | brier | -0.001081 | [-0.001249, -0.000914] | [-0.001268, -0.000892] | 0.0010 | 0.0024 | 0.0380 |
| F1 | BMA_vs_simplex | logloss | -0.002218 | [-0.002571, -0.001882] | [-0.002616, -0.001835] | 0.0010 | 0.0024 | 0.0380 |
| F2 | BMA_vs_market | brier | -0.000128 | [-0.000256, -0.000006] | [-0.000253, -0.000007] | 0.0440 | 0.0576 | 0.0440 |
| F2 | BMA_vs_market | logloss | -0.000331 | [-0.000575, -0.000070] | [-0.000604, -0.000054] | 0.0230 | 0.0336 | 1.0000 |
| F2 | BMA_vs_equal | brier | -0.000191 | [-0.000343, -0.000034] | [-0.000342, -0.000047] | 0.0190 | 0.0289 | 1.0000 |
| F2 | BMA_vs_equal | logloss | -0.000422 | [-0.000780, -0.000078] | [-0.000757, -0.000087] | 0.0250 | 0.0352 | 1.0000 |
| F2 | BMA_vs_simplex | brier | -0.000048 | [-0.000135, 0.000040] | [-0.000128, 0.000035] | 0.2789 | 0.3418 | 1.0000 |
| F2 | BMA_vs_simplex | logloss | -0.000091 | [-0.000289, 0.000098] | [-0.000289, 0.000101] | 0.3668 | 0.4356 | 1.0000 |
| F3 | BMA_vs_market | brier | 0.000547 | [0.000302, 0.000818] | [0.000109, 0.001125] | 0.0030 | 0.0052 | 0.0380 |
| F3 | BMA_vs_market | logloss | 0.002408 | [0.001275, 0.003549] | [0.000643, 0.004830] | 0.0030 | 0.0052 | 0.0380 |
| F3 | BMA_vs_equal | brier | -0.000494 | [-0.000819, -0.000170] | [-0.000945, -0.000001] | 0.0500 | 0.0633 | 0.0440 |
| F3 | BMA_vs_equal | logloss | -0.002714 | [-0.004001, -0.001337] | [-0.004779, -0.000267] | 0.0290 | 0.0393 | 1.0000 |
| F3 | BMA_vs_simplex | brier | -0.000964 | [-0.001318, -0.000608] | [-0.001448, -0.000462] | 0.0020 | 0.0038 | 0.0380 |
| F3 | BMA_vs_simplex | logloss | -0.004870 | [-0.006345, -0.003377] | [-0.007158, -0.002460] | 0.0010 | 0.0024 | 0.2989 |

## 5. F3 Real-Ask Taker ROI (fee-adjusted)
- BMA: trades=3324, dates=7, ROI=-0.135867, CI_gid=[-0.218206, -0.067663], CI_date=[-0.164351, -0.090909], p_gid=0.0010, p_date=0.0010.
- market: trades=0, dates=0, ROI=na, CI_gid=na, CI_date=na, p_gid=na, p_date=na.
- equal: trades=14230, dates=18, ROI=-0.025303, CI_gid=[-0.036959, -0.013716], CI_date=[-0.035186, -0.016711], p_gid=0.0010, p_date=0.0010.
- Maker diagnostic: {'maker_claim_made': False, 'shadow_sim_path': '/workspace/master-betting/research/freebuff_runs/fbq404_work/shadow_sim.parquet', 'shadow_sim_rows': 9989, 'shadow_sim_et_dates': 10, 'maker_claim_allowed_15_dates': False, 'note': 'diagnostic only; no maker-priced ROI/EDGE claim made'}. No maker-priced ROI or EDGE claim is made.

## 6. Creative Candidate Variables (NBA quote-derived, chronological OOS)
| Fold | Candidate | Coef | dBrier | p_Brier | dLogLoss | p_LL |
|---|---|---|---|---|---|---|
| F1 | c_late_quote | -0.0085 | 0.000331 | 0.0010 | 0.000680 | 0.0010 |
| F1 | c_quote_depth | 0.0361 | 0.000480 | 0.0110 | 0.000983 | 0.0120 |
| F1 | c_quote_window | -0.0018 | 0.000006 | 0.7046 | 0.000014 | 0.6807 |
| F2 | c_late_quote | 0.0012 | -0.000000 | 0.9885 | -0.000000 | 0.9915 |
| F2 | c_quote_depth | 0.0319 | 0.000726 | 0.0020 | 0.001490 | 0.0020 |
| F2 | c_quote_window | 0.0011 | -0.000002 | 0.5707 | -0.000003 | 0.5927 |
| F3 | c_late_quote | -0.0007 | 0.000031 | 0.0010 | 0.000102 | 0.0010 |
| F3 | c_quote_depth | 0.0251 | -0.004292 | 0.0010 | -0.013372 | 0.0010 |
| F3 | c_quote_window | 0.0035 | -0.000516 | 0.0010 | -0.001647 | 0.0010 |
- Global multiplicity across 38 formal tests: BH<=0.05 count=28, Holm<=0.05 count=20.

## 7. Strongest Counterargument & Gate Verdict
- **Counterargument tested head-on:** a market-anchored ensemble can only beat Kalshi mid by taking real quote risk or by fitting noise; if BMA mostly puts weight on the market prior, its apparent gain over equal/simplex is just removing weak base families, not creating edge over the market. The promotion bar therefore requires BMA to beat equal, simplex, AND market/Kalshi mid on both clustered OOS Brier and log-loss with global BH q<=0.05 across all three folds.
- **Gate result:** verdict=NO EDGE, promotion_bar_pass=False, coverage_gate=True, BH<=0.05=28, Holm<=0.05=20.
- Promotion comparisons failed: 8 of 18 (listed in JSON `gates.promotion_details`).
- **Limitations:** F3 historical head-to-head against Kalshi mid is only available on F3 because `quote_time_log` starts 2026-12-03; F1/F2 compare against real-vig B1_market_close only. NFL has no finalized binary F3 results in the local results file. The parametric family uses NB2 for count props and Platt-line calibration for NCAAB team markets because historical NCAAB actual magnitudes are absent.

## 8. Verification & Artifacts
- `frozen_evaluator.py`: ran=True, rc=0, status=discard (verification-only proxy).
- `blind_recompute.py`: ran=True, rc=0, parsed={"result": "REPRO_OK_NO_EDGE", "preds": "/workspace/master-betting/research/freebuff_runs/_fbq721_tmp_preds.csv", "reproduction_ok": true, "promotion_edge": "FAIL", "brier_skill_vs_market": -0.00428204578361191, "preds_sha256": "1404ce71e4199b81e0a561b13322fddc8a9724db9f520e16d341cfc9fd725c2c", "claimed": "/workspace/master-betting/research/freebuff_runs/_fbq721_tmp_claim.json", "tol": 0.01, "n_recomputed": 28514, "split": {"status": "CLEAN", "checks": ["dates parseable (2026-12-03 .. 2026-12-25.
- Temp verification dumps deleted=True; only final required per-row predictions remain.
- Artifacts: `research/freebuff_runs/fbq721_fbq696_c2_online_bayesian_model_averaging_posterior_log_score_weights.py`, `.json`, `.md`, `_preds.csv`; MASTER_FINDINGS.md 5-line append.
- Read-only inputs only; no SQLite writes, no live wiring, no bets/API/secrets, no git commit/push.
