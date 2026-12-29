# FBQ-893 — Winner's-curse correction: selection-aware shrinkage of model_p toward the ask (k by selection z-score)

Generated: 2026-12-28T22:50:39.146535+00:00. Research only. Read-only parquet/jsonl inputs (no SQLite opened or written); no bets, RFQs, trading APIs, recorder/live-model/daemon changes, secrets, git commit or push. All new files are inside `research/freebuff_runs/`.

## Verdict — NO EDGE

- **Verdict: NO EDGE** (`EDGE=False`, `DEPLOYABLE_FIX=False`). Confidence: high for NO EDGE on OOS ROI in this Dec-2026 window (model_p and any shrink toward ask lose to real asks; test has 12 ET dates < 15-date EDGE gate); moderate for the generalization of k(z) to future slates (train has 8 ET dates, band k unstable).
- **Strongest counterargument first:** Selection-aware shrinkage can only remove loss; it cannot create edge. On the test window the market ask itself is slightly overpriced versus outcomes (hit-ask -0.61pp), so even k=0 (p_adj=ask) leaves negative fee-adjusted EV, and any positive k puts p_adj back above a market that already beats model_p on Brier/log-loss.
- **Fixed split:** train 2026-12-03..2026-12-10 (25658 entries, 8 ET dates, 355 games); test 2026-12-11..2026-12-27 (42343 entries, 12 ET dates, 430 games); train/test game overlap = 0. Test ET dates = 12 (<15 EDGE gate). Nov 28-29 rows = 0.
- **Baseline test (real Kalshi ask, exact taker fee, one contract):** n=42343, hit 43.44%, mean model_p 49.71%, mean ask 44.05%, mean fee 1.47c, raw bias (hit - model_p) -6.27pp, realized net -2.08c/contract, **ROI -4.56%**; game-clustered 95% CI [-6.40%, -2.55%], ET-date CI [-5.68%, -3.29%].
- **EDGE gate checks:** oos_roi_positive=False; game_clustered_ci_lb_gt_0=False; date_clustered_ci_lb_gt_0=False; n_bets_ge_50=True; test_et_dates_ge_15=False; any_shrink_rule_survives_placebo_bh_and_holm=False; primary_rule_survives_placebo_bh_and_holm=False; shrink_model_beats_mid_brier_and_logloss=False; shrink_model_beats_market_close_brier_and_logloss=False.
- **Primary shrinkage fix (`p_adj = ask + k(z)*(model_p-ask)`, train-fit k, keep iff p_adj > ask+fee):** test n_kept=997 (2.4% of universe), kept ROI -1.68% (baseline -4.56%), loss avoided $872.84 vs price-matched placebo $872.43 (delta $0.41, p=0.485); survives BH/Holm=False.
- **Bias test:** raw model_p bias on full test -6.27pp -> shrunk p_adj bias -0.66pp (share of bias removed 89.4%). This confirms the hypothesis mechanically (p_adj collapses toward the ask) but the ask itself is slightly overpriced, so the shrunk probabilities still lose after fees.

## 1. Data audit and guardrails

- **Verified row counts (read-only parquet):** kalshi_pregame_snapshots=3,028,906; book_game_snapshots_dec=1,515,041; sharp_event_odds=5,442,994; kalshi_combo_legs=17,881; nba_games=3,904; nhl_games=4,547; nfl_games=1,127; nba_box_player_games=6,579; nhl_box_player_games=17,712; nba_injury_snapshots=14,430; panel_settled=1,417,576; panel_entries=178,725; shadow_sim=9,989.
- **quote_time_log:** 586 files / 3,350,182 metadata rows; results.jsonl lines=34399.
- **F3 coverage gate:** full quote_time_log + results.jsonl settled panel = 1,417,576 pregame quote rows, 22 ET dates (2026-12-03..2026-12-27), 67,436 settled ticker-sides, 33,718 tickers; PASS=True.
- **Entry panel:** 178,725 entries / 20 ET dates / 8 series. Universe = model_p > real Kalshi ask, spread <= 0.05, bid > 0, ask in (0,1), settled yes/no: 68,001 entries, 25,837 tickers, 785 games; translated-source rows dropped = 0.
- **Guardrails:** `translated_main_fair` rows used = 0; real Kalshi bid/ask only; exact taker fee via `frozen_evaluator.taker_fee(1, ask)`; spread <= 0.05; DNP/void excluded (settled yes/no only); ET slate_date from game_start_utc -> America/New_York (panel `slate_et`); Nov 28-29 rows used = 0; no SQLite opened/written; no maker-ROI claim (all ROI is taker at real ask; shadow_sim is descriptive only, raw shadow_quotes.db not opened); no naive independent product baseline; no nth-root smear; chronological fixed split with zero game overlap.
- **Prior-season split note:** the Dec-2026 Kalshi quote panel is the only local panel with served `model_p` + settled outcomes; the batch19 prior-season tables lack served `model_p`/outcomes, so the feasible chronological split is the fixed Dec-2026 train/test stated above (no prior-season fitting; no Nov 28-29 fitting).

## 2. Methods

- **Selection z-score:** `z = (model_p - ask) / sqrt(ask*(1-ask))` (how many Bernoulli outcome SDs the served model claims above the real ask). Bands: fixed cuts [0, 0.10, 0.20, 0.35, 0.50, 0.75, 1.00, 1.50, 99]. Sensitivity bands: train-quantile z bands (5 bins) and `se = sqrt(model_p*(1-model_p))` with the same fixed cuts.
- **Shrinkage coefficient k per band (train only):** `k_ols = sum(gap*(hit-ask)) / sum(gap^2)` where `gap = model_p - ask`; game-clustered bootstrap CI (B=2000). Deployable k = clip(k_ols, 0, 1) (a shrinkage weight); bands with < 20 train entries default to k=0. Unclipped k, ratio estimator `mean(hit-ask)/mean(gap)`, and a single global k are sensitivity variants.
- **Shrunk probability:** `p_adj = clip(ask + k(z)*(model_p - ask), 0.001, 0.999)`.
- **Simulated builder selection rule:** keep a leg iff `p_adj > ask + taker fee` (no negative-EV leg reaches tickets); sensitivity `p_adj > ask`; top-20%-per-ET-date by shrunk edge; plus a shuffle-k placebo that permutes k within 10c ask bands (breaks the z link, keeps the k distribution). All rules are fit on train 12-03..12-10 and evaluated OOS on test 12-11..12-27.
- **Loss avoided vs placebo:** exact ask-cent stratified random veto of the same size and price mix (price-matched placebo), with game- and ET-date-clustered bootstrap; one-sided p for higher avoided loss than same-price random. Profit per contract = hit - ask - fee; ROI = sum(profit)/sum(ask+fee). Fees exact Kalshi taker ceil(0.07*p*(1-p)*100)/100.
- **Calibration:** bias, Brier and log-loss on test for model_p, ask, Kalshi mid, B1 market close (`mid_close`, last pre-tip mid), last pre-tip ask (`ask_close`), and each p_adj variant; deltas tested with game- and ET-date-clustered t (conservative p_used = max of the two cluster p-values) and BH/Holm.
- **Feature discovery:** strictly-prior (causal) candidate variables from local box/games tables and market microstructure, walk-forward OOS calibration (train < date) and feature-tail veto cells vs exact-ask-cent placebo, BH/Holm.

## 3. Train k table (exact, primary z bands; train 12-03..12-10)

| z band | n_train | mean gap | mean ask | hit | raw bias pp | k_ols | boot 95% CI | k_clipped (deployable) | k_ratio | p(k<1) |
|---|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|
| 0-0.1 | 12,856 | 0.017 | 0.492 | 48.37% | -2.49 | -0.1884 | [-0.8787, 0.5242] | 0.0000 | -0.5011 | 0.0005 |
| 0.1-0.2 | 7,292 | 0.053 | 0.477 | 47.57% | -5.39 | -0.0015 | [-0.3637, 0.3747] | 0.0000 | -0.0248 | 0.0000 |
| 0.2-0.35 | 3,872 | 0.099 | 0.431 | 42.10% | -10.93 | -0.1235 | [-0.4495, 0.1714] | 0.0000 | -0.1029 | 0.0000 |
| 0.35-0.5 | 985 | 0.166 | 0.408 | 38.68% | -18.77 | -0.1416 | [-0.5452, 0.2551] | 0.0000 | -0.1292 | 0.0000 |
| 0.5-0.75 | 488 | 0.249 | 0.363 | 37.91% | -23.22 | 0.0850 | [-0.3264, 0.4615] | 0.0850 | 0.0656 | 0.0000 |
| 0.75-1 | 110 | 0.308 | 0.246 | 20.00% | -35.43 | -0.1154 | [-0.5584, 0.3856] | 0.0000 | -0.1496 | 0.0000 |
| 1-1.5 | 43 | 0.421 | 0.229 | 27.91% | -37.08 | 0.1255 | [-0.4130, 0.6769] | 0.1255 | 0.1198 | 0.0010 |
| 1.5-99 | 12 | 0.816 | 0.159 | 8.33% | -89.18 | -0.0996 | [-0.2072, -0.0105] | 0.0000 | -0.0929 | 0.0000 |
| **global** | 25,658 | 0.052 | 0.471 | NA | NA | -0.0537 | [-0.2601, 0.1477] | 0.0000 | -0.1302 | 0.0000 |

**Sensitivity k tables (same estimator):**

| Table | Band | n_train | k_ols | boot 95% CI | k_clipped | p(k<1) |
|---|---|---:|---:|---|---:|---:|
| quantile-z | q1 | 5,132 | -2.1216 | [-4.4709, 0.2394] | 0.0000 | 0.0042 |
| quantile-z | q2 | 5,131 | -0.4156 | [-1.4573, 0.5931] | 0.0000 | 0.0042 |
| quantile-z | q3 | 5,130 | -0.0015 | [-0.5498, 0.5518] | 0.0000 | 0.0002 |
| quantile-z | q4 | 5,132 | -0.0459 | [-0.4197, 0.3204] | 0.0000 | 0.0000 |
| quantile-z | q5 | 5,133 | -0.0473 | [-0.2839, 0.1817] | 0.0000 | 0.0000 |
| se=sqrt(model_p(1-model_p)) | 0-0.1 | 12,812 | -0.3196 | [-1.0566, 0.4621] | 0.0000 | 0.0002 |
| se=sqrt(model_p(1-model_p)) | 0.1-0.2 | 7,336 | 0.0305 | [-0.3261, 0.3638] | 0.0305 | 0.0000 |
| se=sqrt(model_p(1-model_p)) | 0.2-0.35 | 3,737 | -0.1577 | [-0.4481, 0.1240] | 0.0000 | 0.0000 |
| se=sqrt(model_p(1-model_p)) | 0.35-0.5 | 807 | -0.0783 | [-0.5620, 0.3936] | 0.0000 | 0.0000 |
| se=sqrt(model_p(1-model_p)) | 0.5-0.75 | 583 | -0.0972 | [-0.6638, 0.4213] | 0.0000 | 0.0001 |
| se=sqrt(model_p(1-model_p)) | 0.75-1 | 188 | 0.0361 | [-0.6037, 0.6307] | 0.0361 | 0.0010 |
| se=sqrt(model_p(1-model_p)) | 1-1.5 | 145 | 0.2880 | [-0.4556, 0.8689] | 0.2880 | 0.0164 |
| se=sqrt(model_p(1-model_p)) | 1.5-99 | 50 | -0.1689 | [-0.6637, 0.1596] | 0.0000 | 0.0000 |

**Reading the table:** k_ols is near zero or negative in almost every z band in train (global k_ols -0.0537), i.e. the calibrated probability is essentially the ask, not a shrunk version of model_p. The only bands with positive clipped k are small-sample tails; k varies non-monotonically across bands, so z carries no stable shrinkage structure train->test.

## 4. Simulated builder selection rule on train and test

| Split | Rule | n kept | share kept | kept bias raw pp | kept bias adj pp | kept net c | kept ROI | kept dates | actual avoid $ | placebo avoid $ | delta $ | z | p |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| train | R_primary_clipped_k_askfee | 490 | 1.9% | -25.09 | -0.66 | 0.08 | 0.22% | 8 | 549.61 | 536.22 | 13.39 | 1.70 | 0.0449 |
| train | R_primary_clipped_k_askonly | 531 | 2.1% | -24.34 | -0.46 | 0.22 | 0.60% | 8 | 550.38 | 535.26 | 15.12 | 1.84 | 0.0330 |
| train | R_unclipped_k_askfee | 490 | 1.9% | -25.09 | -0.66 | 0.08 | 0.22% | 8 | 549.61 | 536.22 | 13.39 | 1.70 | 0.0449 |
| train | R_ratio_clipped_k_askfee | 240 | 0.9% | -23.22 | 4.34 | 5.12 | 16.23% | 8 | 561.50 | 542.88 | 18.62 | 3.18 | 0.0007 |
| train | R_quantile_bands_askfee | 0 | 0.0% | NA | NA | NA | NA% | 0 | 549.21 | 549.21 | 0.00 | NA | NA |
| train | R_z2_se_askfee | 145 | 0.6% | -20.16 | 1.26 | 8.13 | 13.07% | 7 | 561.00 | 546.62 | 14.38 | 2.82 | 0.0024 |
| train | R_global_clipped_k_askfee | 0 | 0.0% | NA | NA | NA | NA% | 0 | 549.21 | 549.21 | 0.00 | NA | NA |
| train | R_top20pct_per_date_by_shrunk_edge | 5,128 | 20.0% | -5.33 | 0.21 | -0.62 | -1.47% | 8 | 517.54 | 470.54 | 47.00 | 2.64 | 0.0041 |
| test | R_primary_clipped_k_askfee | 997 | 2.4% | -23.77 | -1.10 | -0.60 | -1.68% | 12 | 872.84 | 872.43 | 0.41 | 0.04 | 0.4846 |
| test | R_primary_clipped_k_askonly | 1,134 | 2.7% | -21.85 | -0.21 | 0.21 | 0.64% | 12 | 881.21 | 869.60 | 11.61 | 1.05 | 0.1474 |
| test | R_unclipped_k_askfee | 997 | 2.4% | -23.77 | -1.10 | -0.60 | -1.68% | 12 | 872.84 | 872.43 | 0.41 | 0.04 | 0.4846 |
| test | R_ratio_clipped_k_askfee | 454 | 1.1% | -23.54 | -0.71 | -0.41 | -1.65% | 12 | 876.94 | 871.24 | 5.70 | 0.78 | 0.2182 |
| test | R_quantile_bands_askfee | 0 | 0.0% | NA | NA | NA | NA% | 0 | 878.78 | 878.78 | -0.00 | NA | NA |
| test | R_z2_se_askfee | 98 | 0.2% | -32.17 | -10.55 | -3.64 | -5.89% | 9 | 875.21 | 877.47 | -2.26 | -0.51 | 0.6947 |
| test | R_global_clipped_k_askfee | 0 | 0.0% | NA | NA | NA | NA% | 0 | 878.78 | 878.78 | -0.00 | NA | NA |
| test | R_top20pct_per_date_by_shrunk_edge | 8,465 | 20.0% | -6.42 | -0.40 | -1.21 | -3.13% | 12 | 776.16 | 738.78 | 37.38 | 1.62 | 0.0526 |

**Primary rule (`R_primary_clipped_k_askfee`) on test:** n_kept=997 (2.4% of universe), kept net -0.60c/contract, kept ROI -1.68% (baseline -4.56%), kept bias raw -23.77pp / adj -1.10pp.
- Kept-subset ROI clustered 95% CI: game [-21.28%, 18.99%], ET date [-19.80%, 17.39%].
- Veto delta vs exact-ask-cent placebo, cluster bootstrap: game 95% CI [-45.64, 47.41], one-sided p=0.516; ET date [-37.53, 36.97], one-sided p=0.519.
**Shuffle-k placebo (k permuted within 10c ask bands):** n_kept=301, kept net -0.69c, kept ROI -1.54%, delta vs placebo $-11.53; the real z-band rule adds no demonstrable loss-avoidance over this permutation.

## 5. OOS bias and calibration (test 12-11..12-27)

| Model | mean p | Brier | log-loss |
|---|---:|---:|---:|
| model_p | 49.71% | 0.14082 | 0.45099 |
| ask | 44.05% | 0.13458 | 0.42937 |
| mid | 43.23% | 0.13453 | 0.42901 |
| mid_close | 43.30% | 0.13406 | 0.42769 |
| ask_close | 44.30% | 0.13423 | 0.42848 |
| p_adj_primary | 44.10% | 0.13457 | 0.42937 |
| p_adj_unclipped | 43.59% | 0.13469 | 0.42957 |
| p_adj_ratio | 44.09% | 0.13457 | 0.42937 |
| p_adj_quantile | 44.05% | 0.13458 | 0.42937 |
| p_adj_z2 | 44.12% | 0.13461 | 0.42948 |
| p_adj_global_clipped | 44.05% | 0.13458 | 0.42937 |
| p_adj_global_unclipped | 43.74% | 0.13462 | 0.42942 |

**Bias on test:** full universe raw -6.27pp -> p_adj_primary -0.66pp (removed 89.4%; shrunk bias ET-date CI [-1.31pp, -0.01pp], p=0.0463).
- Primary-rule kept subset: raw bias -23.77pp -> adj -1.10pp (n=997; removed 95.4%).

**Calibration comparisons on test (positive delta = candidate better; p_used = max of game/date cluster p):**

| Candidate | Baseline | Metric | n | mean delta | p_date | p_game | p_used |
|---|---|---|---:|---:|---:|---:|---:|
| p_adj_primary | model_p | brier | 42,343 | 0.006246 | 0.0002 | 0.0010 | 0.0010 |
| p_adj_primary | model_p | log_loss | 42,343 | 0.021622 | 0.0002 | 0.0007 | 0.0007 |
| p_adj_primary | mid | brier | 42,343 | -0.000045 | 0.5941 | 0.8252 | 0.8252 |
| p_adj_primary | mid | log_loss | 42,343 | -0.000360 | 0.2780 | 0.6414 | 0.6414 |
| p_adj_primary | mid_close | brier | 42,343 | -0.000510 | 0.0266 | 0.0405 | 0.0405 |
| p_adj_primary | mid_close | log_loss | 42,343 | -0.001682 | 0.0326 | 0.0621 | 0.0621 |
| p_adj_primary | ask_close | brier | 42,343 | -0.000347 | 0.0898 | 0.0710 | 0.0898 |
| p_adj_primary | ask_close | log_loss | 42,343 | -0.000893 | 0.1158 | 0.1316 | 0.1316 |
| p_adj_primary | ask | brier | 42,343 | 0.000003 | 0.9571 | 0.9717 | 0.9717 |
| p_adj_primary | ask | log_loss | 42,343 | 0.000002 | 0.9872 | 0.9901 | 0.9901 |
| p_adj_unclipped | model_p | brier | 42,343 | 0.006131 | 0.0002 | 0.0027 | 0.0027 |
| p_adj_unclipped | model_p | log_loss | 42,343 | 0.021426 | 0.0002 | 0.0017 | 0.0017 |
| p_adj_unclipped | mid | brier | 42,343 | -0.000159 | 0.0693 | 0.3440 | 0.3440 |
| p_adj_unclipped | mid | log_loss | 42,343 | -0.000556 | 0.0638 | 0.3231 | 0.3231 |
| p_adj_unclipped | mid_close | brier | 42,343 | -0.000625 | 0.0062 | 0.0054 | 0.0062 |
| p_adj_unclipped | mid_close | log_loss | 42,343 | -0.001878 | 0.0131 | 0.0108 | 0.0131 |
| p_adj_unclipped | ask_close | brier | 42,343 | -0.000461 | 0.0215 | 0.0666 | 0.0666 |
| p_adj_unclipped | ask_close | log_loss | 42,343 | -0.001090 | 0.0618 | 0.1306 | 0.1306 |
| p_adj_unclipped | ask | brier | 42,343 | -0.000112 | 0.0852 | 0.5594 | 0.5594 |
| p_adj_unclipped | ask | log_loss | 42,343 | -0.000194 | 0.4120 | 0.7070 | 0.7070 |
| p_adj_ratio | model_p | brier | 42,343 | 0.006246 | 0.0002 | 0.0010 | 0.0010 |
| p_adj_ratio | model_p | log_loss | 42,343 | 0.021623 | 0.0002 | 0.0007 | 0.0007 |
| p_adj_ratio | mid | brier | 42,343 | -0.000045 | 0.5501 | 0.8149 | 0.8149 |
| p_adj_ratio | mid | log_loss | 42,343 | -0.000359 | 0.2700 | 0.6343 | 0.6343 |
| p_adj_ratio | mid_close | brier | 42,343 | -0.000510 | 0.0253 | 0.0337 | 0.0337 |
| p_adj_ratio | mid_close | log_loss | 42,343 | -0.001681 | 0.0337 | 0.0579 | 0.0579 |
| p_adj_ratio | ask_close | brier | 42,343 | -0.000347 | 0.0855 | 0.0588 | 0.0855 |
| p_adj_ratio | ask_close | log_loss | 42,343 | -0.000893 | 0.1156 | 0.1223 | 0.1223 |
| p_adj_ratio | ask | brier | 42,343 | 0.000003 | 0.9468 | 0.9647 | 0.9647 |
| p_adj_ratio | ask | log_loss | 42,343 | 0.000003 | 0.9786 | 0.9833 | 0.9833 |
| p_adj_quantile | model_p | brier | 42,343 | 0.006243 | 0.0002 | 0.0013 | 0.0013 |
| p_adj_quantile | model_p | log_loss | 42,343 | 0.021620 | 0.0002 | 0.0009 | 0.0009 |
| p_adj_quantile | mid | brier | 42,343 | -0.000048 | 0.3956 | 0.7737 | 0.7737 |
| p_adj_quantile | mid | log_loss | 42,343 | -0.000362 | 0.2713 | 0.6103 | 0.6103 |
| p_adj_quantile | mid_close | brier | 42,343 | -0.000513 | 0.0216 | 0.0201 | 0.0216 |
| p_adj_quantile | mid_close | log_loss | 42,343 | -0.001684 | 0.0379 | 0.0476 | 0.0476 |
| p_adj_quantile | ask_close | brier | 42,343 | -0.000350 | 0.0726 | 0.0381 | 0.0726 |
| p_adj_quantile | ask_close | log_loss | 42,343 | -0.000896 | 0.1162 | 0.1038 | 0.1162 |
| p_adj_quantile | ask | brier | 42,343 | 0.000000 | 1.0000 | 1.0000 | 1.0000 |
| p_adj_quantile | ask | log_loss | 42,343 | 0.000000 | 1.0000 | 1.0000 | 1.0000 |
| p_adj_z2 | model_p | brier | 42,343 | 0.006203 | 0.0001 | 0.0010 | 0.0010 |
| p_adj_z2 | model_p | log_loss | 42,343 | 0.021515 | 0.0002 | 0.0007 | 0.0007 |
| p_adj_z2 | mid | brier | 42,343 | -0.000087 | 0.4712 | 0.7070 | 0.7070 |
| p_adj_z2 | mid | log_loss | 42,343 | -0.000467 | 0.1524 | 0.5756 | 0.5756 |
| p_adj_z2 | mid_close | brier | 42,343 | -0.000552 | 0.0202 | 0.0450 | 0.0450 |
| p_adj_z2 | mid_close | log_loss | 42,343 | -0.001789 | 0.0140 | 0.0624 | 0.0624 |
| p_adj_z2 | ask_close | brier | 42,343 | -0.000389 | 0.0815 | 0.0783 | 0.0815 |
| p_adj_z2 | ask_close | log_loss | 42,343 | -0.001001 | 0.0679 | 0.1254 | 0.1254 |
| p_adj_z2 | ask | brier | 42,343 | -0.000040 | 0.7521 | 0.7736 | 0.7736 |
| p_adj_z2 | ask | log_loss | 42,343 | -0.000105 | 0.7275 | 0.7472 | 0.7472 |
| p_adj_global_clipped | model_p | brier | 42,343 | 0.006243 | 0.0002 | 0.0013 | 0.0013 |
| p_adj_global_clipped | model_p | log_loss | 42,343 | 0.021620 | 0.0002 | 0.0009 | 0.0009 |
| p_adj_global_clipped | mid | brier | 42,343 | -0.000048 | 0.3956 | 0.7737 | 0.7737 |
| p_adj_global_clipped | mid | log_loss | 42,343 | -0.000362 | 0.2713 | 0.6103 | 0.6103 |
| p_adj_global_clipped | mid_close | brier | 42,343 | -0.000513 | 0.0216 | 0.0201 | 0.0216 |
| p_adj_global_clipped | mid_close | log_loss | 42,343 | -0.001684 | 0.0379 | 0.0476 | 0.0476 |
| p_adj_global_clipped | ask_close | brier | 42,343 | -0.000350 | 0.0726 | 0.0381 | 0.0726 |
| p_adj_global_clipped | ask_close | log_loss | 42,343 | -0.000896 | 0.1162 | 0.1038 | 0.1162 |
| p_adj_global_clipped | ask | brier | 42,343 | 0.000000 | 1.0000 | 1.0000 | 1.0000 |
| p_adj_global_clipped | ask | log_loss | 42,343 | 0.000000 | 1.0000 | 1.0000 | 1.0000 |
| p_adj_global_unclipped | model_p | brier | 42,343 | 0.006203 | 0.0003 | 0.0024 | 0.0024 |
| p_adj_global_unclipped | model_p | log_loss | 42,343 | 0.021574 | 0.0003 | 0.0014 | 0.0014 |
| p_adj_global_unclipped | mid | brier | 42,343 | -0.000088 | 0.2375 | 0.4783 | 0.4783 |
| p_adj_global_unclipped | mid | log_loss | 42,343 | -0.000407 | 0.2214 | 0.4581 | 0.4581 |
| p_adj_global_unclipped | mid_close | brier | 42,343 | -0.000553 | 0.0155 | 0.0037 | 0.0155 |
| p_adj_global_unclipped | mid_close | log_loss | 42,343 | -0.001729 | 0.0355 | 0.0160 | 0.0355 |
| p_adj_global_unclipped | ask_close | brier | 42,343 | -0.000390 | 0.0498 | 0.0408 | 0.0498 |
| p_adj_global_unclipped | ask_close | log_loss | 42,343 | -0.000941 | 0.1102 | 0.1045 | 0.1102 |
| p_adj_global_unclipped | ask | brier | 42,343 | -0.000040 | 0.4689 | 0.6961 | 0.6961 |
| p_adj_global_unclipped | ask | log_loss | 42,343 | -0.000045 | 0.7210 | 0.8732 | 0.8732 |

## 6. Per-cell OOS vs price-matched placebo (test; primary z bands)

| z band | train k | n_test | hit | model_p | ask | bias raw pp | net c | ROI | placebo net c | delta $ | z | p(worse than placebo) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0-0.1 | -0.1884 | 19,401 | 44.82% | 47.67% | 46.01% | -2.85 | -2.59 | -5.46% | -2.20 | 75.51 | 2.16 | 0.0155 |
| 0.1-0.2 | -0.0015 | 11,726 | 44.49% | 50.55% | 45.31% | -6.06 | -2.29 | -4.89% | -2.19 | 10.58 | 0.32 | 0.3741 |
| 0.2-0.35 | -0.1235 | 7,423 | 41.60% | 51.04% | 41.15% | -9.44 | -1.11 | -2.59% | -1.99 | -66.00 | -2.29 | 0.9891 |
| 0.35-0.5 | -0.1416 | 2,532 | 38.74% | 54.60% | 38.11% | -15.86 | -1.00 | -2.52% | -1.40 | -10.15 | -0.56 | 0.7139 |
| 0.5-0.75 | 0.0850 | 1,117 | 34.47% | 55.84% | 32.37% | -21.37 | 0.49 | 1.43% | -0.77 | -14.04 | -1.28 | 0.8992 |
| 0.75-1 | -0.1154 | 121 | 19.01% | 52.96% | 22.60% | -33.96 | -5.07 | -21.07% | -1.28 | 4.59 | 1.17 | 0.1218 |
| 1-1.5 | 0.1255 | 17 | 0.00% | 53.12% | 16.12% | -53.12 | -17.59 | -100.00% | -3.30 | 2.43 | 1.75 | 0.0403 |
| 1.5-99 | -0.0996 | 6 | 66.67% | 99.00% | 18.67% | -32.33 | 46.33 | 227.87% | -2.40 | -2.92 | -3.16 | 0.9992 |

## 7. Feature discovery (new causal candidates, strict walk-forward OOS)

| Feature | Definition | coverage % | train n | test n |
|---|---|---:|---:|---:|
| opp_pts_allowed_r5 | scheme/matchup: opponent team's trailing-5-game points allowed (box, strictly prior) | 64.9% | 14,356 | 29,751 |
| team_pace_r5 | opportunity quality: player's team trailing-5-game total points per game (box, strictly prior) | 67.1% | 15,063 | 30,537 |
| blowout_abs_margin_r5 | schedule/physicality: player's team trailing-5-game mean absolute margin (garbage-time risk) | 67.1% | 15,063 | 30,537 |
| starter_min_share_r5 | coach/rotation microstructure: NBA team trailing-5-game share of minutes by starters | 58.0% | 11,804 | 27,623 |
| model_age_min | market microstructure: served model age in minutes at the entry snapshot | 100.0% | 25,658 | 42,343 |
| ask_rel_dev | market microstructure: entry logit(ask) minus expansion mean logit(ask) of same series x line on strictly prior ET dates | 95.7% | 22,808 | 42,291 |

**Walk-forward OOS calibration (logit base = mid + model_p; +feature; positive delta = feature better):**

| Feature | n_oos | dates | Brier base | Brier feat | dBrier | p_used | LL base | LL feat | dLL | p_used |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| opp_pts_allowed_r5 | 29,751 | 12 | 0.13642 | 0.13649 | -0.000068 | 0.6226 | 0.43527 | 0.43549 | -0.000221 | 0.5985 |
| team_pace_r5 | 30,537 | 12 | 0.13572 | 0.13585 | -0.000122 | 0.5225 | 0.43338 | 0.43379 | -0.000407 | 0.4583 |
| blowout_abs_margin_r5 | 30,537 | 12 | 0.13572 | 0.13585 | -0.000124 | 0.6052 | 0.43338 | 0.43380 | -0.000420 | 0.5701 |
| starter_min_share_r5 | 27,623 | 12 | 0.13669 | 0.13675 | -0.000058 | 0.5240 | 0.43614 | 0.43635 | -0.000213 | 0.5268 |
| model_age_min | 42,343 | 12 | 0.13449 | 0.13448 | 0.000008 | 0.8910 | 0.42898 | 0.42897 | 0.000008 | 0.9600 |
| ask_rel_dev | 42,291 | 12 | 0.13462 | 0.13463 | -0.000015 | 0.8735 | 0.42930 | 0.42938 | -0.000074 | 0.7894 |

**Feature-tail veto cells (bottom/top 20% train threshold; price-matched exact ask-cent placebo, test):**

| Feature | Tail | threshold | n_flag | share | flag net c | flag ROI | kept ROI | actual avoid $ | placebo avoid $ | delta $ | z | p |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| opp_pts_allowed_r5 | low | 99.4 | 2,657 | 8.9% | -0.61 | -0.93% | -6.52% | 16.27 | 57.66 | -41.39 | -2.31 | 0.9895 |
| opp_pts_allowed_r5 | high | 113.8 | 10,938 | 36.8% | -2.40 | -5.97% | -5.61% | 262.80 | 267.31 | -4.51 | -0.15 | 0.5587 |
| team_pace_r5 | low | 7.8 | 2,586 | 8.5% | 1.02 | 1.42% | -6.41% | -26.39 | 44.47 | -70.86 | -4.02 | 1.0000 |
| team_pace_r5 | high | 227 | 12,013 | 39.3% | -3.18 | -8.22% | -3.67% | 382.21 | 283.11 | 99.10 | 3.19 | 0.0007 |
| blowout_abs_margin_r5 | low | 3.2 | 2,750 | 9.0% | 0.08 | 0.11% | -6.25% | -2.11 | 49.87 | -51.98 | -2.88 | 0.9980 |
| blowout_abs_margin_r5 | high | 13.2 | 10,137 | 33.2% | -2.70 | -6.64% | -4.67% | 273.51 | 236.35 | 37.16 | 1.23 | 0.1090 |
| starter_min_share_r5 | low | 0.6012 | 8,052 | 29.1% | -1.67 | -4.16% | -7.41% | 134.13 | 212.64 | -78.51 | -2.83 | 0.9977 |
| starter_min_share_r5 | high | 0.663 | 4,497 | 16.3% | -3.54 | -9.43% | -5.91% | 159.14 | 110.64 | 48.50 | 2.16 | 0.0153 |
| model_age_min | low | 18.8 | 5,395 | 12.7% | -1.48 | -2.88% | -4.84% | 79.70 | 96.72 | -17.02 | -0.70 | 0.7580 |
| model_age_min | high | 1105 | 3,311 | 7.8% | -0.29 | -0.48% | -5.02% | 9.47 | 57.65 | -48.18 | -2.39 | 0.9916 |
| ask_rel_dev | low | -1.411 | 8,720 | 20.6% | -2.93 | -28.73% | -3.40% | 255.17 | 192.85 | 62.32 | 3.57 | 0.0002 |
| ask_rel_dev | high | 1.555 | 9,145 | 21.6% | -1.64 | -1.93% | -6.35% | 150.30 | 153.59 | -3.29 | -0.14 | 0.5545 |

- `team_pace_r5|high` cluster checks: delta vs exact-ask-cent placebo game 95% CI [-19.53, 232.84], one-sided p=0.070; ET date [-32.12, 224.09], p=0.072.
- `ask_rel_dev|low` cluster checks: delta vs exact-ask-cent placebo game 95% CI [1.16, 118.19], one-sided p=0.027; ET date [32.29, 105.80], p=0.002.
**Feature multiplicity summary:** 2/12 feature-tail veto cells survive family BH/Holm; 1/12 survive global Holm across the full ledger (['ask_rel_dev|low']): ask_rel_dev|low (n_flag=8720, flag net -2.93c, kept ROI -3.40%, delta $62.32, p=0.0002, family q=0.0021, family Holm=0.0021, global q=0.0016, global Holm=0.0227); team_pace_r5|high (n_flag=12013, flag net -3.18c, kept ROI -3.67%, delta $99.10, p=0.0007, family q=0.0043, family Holm=0.0079, global q=0.0044, global Holm=0.0892). These are secondary feature-veto process leads, not the FBQ-893 selection-shrinkage fix; kept subset ROI is still negative, test window has 12 ET dates (<15), and no positive fee-adjusted ROI is proven.

## 8. Shadow-sim descriptive check (no maker claim)

- PROXY ONLY: 10 ET shadow_sim dates (<15); raw shadow_quotes.db not opened/offloaded; no maker-ROI claim made in this study (all ROI is taker at real ask); descriptive only: n_all=9989, n_model_positive=4047, dates=10, bias_all=0.09pp, model_positive bias=-8.47pp.

## 9. Multiplicity ledger

- Global formal tests: 144; BH q<=0.05 hits: 52; Holm p<=0.05 hits: 17.

| Family | tests | BH<=0.05 | Holm<=0.05 | min p | min q_BH | min p_Holm |
|---|---:|---:|---:|---:|---:|---:|
| cell_zband_oos_placebo | 8 | 0 | 0 | 0.0155 | 0.1242 | 0.1242 |
| feature_calibration | 12 | 0 | 0 | 0.4583 | 0.9339 | 1.0000 |
| feature_veto_placebo | 12 | 2 | 2 | 0.0002 | 0.0021 | 0.0021 |
| k_band_train_vs_k1 | 22 | 22 | 22 | 0.0000 | 0.0000 | 0.0000 |
| shrink_rule_test_placebo | 6 | 0 | 0 | 0.0526 | 0.3153 | 0.3153 |
| shrink_rule_train_placebo | 6 | 6 | 3 | 0.0007 | 0.0044 | 0.0044 |
| shrinkage_calibration_vs_baselines | 78 | 22 | 0 | 0.0007 | 0.0067 | 0.0515 |

## 10. Verification hooks

- **frozen_evaluator.py** eval on OOS model_p taker table at real ask (stake=contract, taker, --no-log): rc=0; n=42343, brier_model=0.14081784218003046, brier_market=0.13457501121791088, log_loss=0.45099411290026997, roi_post_fee=-0.04559695072532349, brier_skill_vs_market=-0.04638922862143313.
- **blind_recompute.py**: rc=0, result=REPRO_OK_NO_EDGE, reproduction_ok=True, promotion_edge=FAIL, brier_skill_vs_market=-0.04638922862143313 (counts/Brier/log-loss/ROI reproduce; model does not beat the real ask on Brier -> REPRO_OK_NO_EDGE).

## 11. Interpretation, recommendation, next branches, hygiene

- **Interpretation:** the parent diagnosis (served model_p is ~6pp overconfident in the model-positive universe) is confirmed on the train (12-03..12-10) and test (12-11..12-27) windows. Selection-aware shrinkage with k fit by z bands removes most of the raw bias mechanically (p_adj collapses toward the real ask because k_ols is near zero or negative), but it cannot make the model beat the ask: the real ask is itself slightly overpriced versus outcomes, the primary selection rule keeps a small high-z subset that does not beat its price-matched placebo after multiplicity, and the shrunk probabilities do not beat Kalshi mid or B1 market close on Brier/log-loss.
- **Why it missed:** (1) the bias is a level shift, not a z-dependent winner's-curse effect, so k(z) has no stable z-band structure; (2) shrinking toward the ask cannot beat the ask, and the ask carries a small negative drift after fees; (3) the test window has 12 ET dates (<15), so the EDGE gate is unreachable by construction.
- **Secondary process lead (not promoted):** feature-tail veto hits ['ask_rel_dev|low'] survive family/global multiplicity but are not the selection-shrinkage fix and keep a negative-ROI subset; report only.
- **Recommendation:** do not deploy a selection-shrinkage model_p fix. Keep the market ask / mid as the anchor and treat served model_p as biased. Revisit only with a longer panel (>=15 test ET dates) and a model that is trained against realized outcomes rather than the ask.
- **Next 2 branches:** (1) build a market-anchored residual model (logit(mid) + features with outcome calibration) and test OOS with >=15 ET dates; (2) collect a longer multi-month served-model_p panel to test whether any z-band k structure persists out of the Dec-2026 window.
- **Artifacts/hygiene:** script `research/freebuff_runs/fbq893_prob_winners_curse_selection_shrinkage.py`; compact JSON `fbq893_prob_winners_curse_selection_shrinkage.json`; report `fbq893_prob_winners_curse_selection_shrinkage.md`; OOS preds CSV kept=False (verdict NO EDGE); temporary preds and run work deleted after frozen_evaluator/blind_recompute; derived panel parquets deleted (builder script retained); no existing git-tracked report overwritten; no SQLite opened/written; no bets/RFQs/trading APIs/secrets/live wiring; no git commit/push.
