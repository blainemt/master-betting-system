# FBQ-928: Residual-over-mid-logit monotone GBDT with <=5 pre-registered sparse features

Research run: 2026-12-28. Research only. Read-only derived files. No SQLite database was opened or changed. No recorder, live model, port, trading API, running process, secrets or git push was touched. All new files are inside `/workspace/master-betting/research/freebuff_runs/`. Heavy monotone-GBDT walk-forward fits, placebo refits and bootstrap CIs ran in Agent37 Tier 2 cloud sandboxes; local Python built compact panels, ran the global BH/Holm rollup, frozen evaluator/blind recompute and formatted this report.

## 1. Verdict and strongest counterargument

- **Verdict: NO EDGE** (`EDGE=False`, `DEPLOYABLE_FIX=False`); confidence: high that a <=5-feature monotone residual GBDT does not beat Kalshi mid on Brier/log-loss; high that no fee-adjusted ROI edge exists; F3 inference is limited to the fixed test window.

- **F3 status: INCONCLUSIVE** — Dec-2026 fixed test window 2026-12-11..2026-12-27 has 14 ET dates vs 15 required; full multi-date quote_time_log+results coverage is 58,711 legs / 22 ET dates (audit {'tickers': 33736, 'rows_quote': 1429137, 'legs_latest': 58711, 'et_dates': 22, 'test_et_dates': 14}).

- **Strongest counterargument first:** The pre-registered sparse monotone residual GBDT cannot beat Kalshi mid on proper scores: on the Dec-2026 F3 fixed test its overall dBrier vs mid is 0.00071 and dLogLoss is 0.00244; no band/season cell beats mid on both Brier and log-loss with game- and ET-date-clustered 95% CIs entirely below 0 AND global BH+Holm significance. Parent 912/901 already showed the market mid is at the information frontier on the available public features; the fixed F3 test window has only 14 ET dates (<15 required), so the EDGE date gate is unreachable by construction. The counterargument that a residual model just learns noise is confirmed; every apparent point gain is paired against a price-aligned placebo. 

- **Gate check:** F3 mono-beats-mid significant calibration cells = 0; F3 mono-beats-B1 significant cells = 2; historical mono-beats-market significant cells = 0; ROI cells tested (only where proper score beat mid and B1) = 9; gate-passing ROI cells = 0; global beneficial BH = 10, beneficial Holm = 3.

## 2. Objective / hypothesis

- **Parent diagnosis (FBQ-912):** the served model hurts mid (F3 dBrier +0.00625, dLogLoss +0.02110); many noisy features likely cause the harm. FBQ-901: no feature family beat Kalshi mid OOS on proper scores.

- **Hypothesis:** a monotone-constrained GBDT on `logit(mid)` offset with <=5 pre-registered features (those with positive prior OOS point estimates in FBQ-912/FBQ-901) does not lose to mid and improves log-loss by a significant margin in at least one band OOS.

- **Counterargument tested first:** any residual model just learns noise; best case equals mid. Every mono-GBDT cell is paired with a price-aligned (mid-decile) feature-permutation placebo, and ROI cells only run if the proper score beats both Kalshi mid and B1 close; each ROI cell also gets a price-matched placebo ROI.

## 3. Data, fixed splits and guardrails

- **Historical panels (rebuilt from parent verified inputs; read-only):** NBA assists/threes 44,817 contract rows (seasons 2023-24..2025-26); NHL points 7,572 rows (2023-24..2026-27 partial). Real-vig consensus `market_p`/prices (books>=2, overround>1.02); `translated_main_fair` used=0; no Nov 28-29 rows fit.

- **Historical walk-forward:** expanding seasons (train < test); test folds NBA 2024-25, 2025-26; NHL 2024-25, 2025-26, 2026-27 partial. Each contract row expands to two side-oriented rows (primary/over +1, secondary/under -1) so models are complement-symmetric; main proper-score cells use primary-side main segment; ROI cells use both sides on real-vig main rows.

- **F3 Dec-2026 real Kalshi panel:** built from the full multi-date `quote_time_log` (latest pregame snapshot per ticker-side) joined to `results.jsonl`: 58,711 target legs / 22 ET dates; fixed split train 2026-12-03..2026-12-10 (21,578 rows) and test 2026-12-11..2026-12-27 (37,133 rows, 14 ET dates), zero game overlap; spread<=0.05, ask in [0.05,0.97]. ET dates from `game_start_utc` in America/New_York; box date-vs-ET verification {'NBA': {'box_games': 256, 'matched': 256, 'date_eq_et_frac': 1.0}, 'NHL': {'box_games': 492, 'matched': 492, 'date_eq_et_frac': 1.0}}. B1 close from `sharp_event_odds` exact-line close (partial: 1190 test rows).

- **Guardrails:** real Kalshi asks (F3) or real-vig consensus (historical) only; exact taker fee `ceil(7*p*(1-p))/100`; spread<=0.05; DNP/void excluded; no maker-ROI claim; no naive independent product; no nth-root smear; game- and ET-date-clustered 95% bootstrap CIs; BH and Holm across every tested cell; no SQLite opened/written.

## 4. Methods

- **Pre-registered <=5 features (from parents' positive OOS point estimates, no test peeking):** `f_stat_trend3_10` = prior 3 vs 10-game actual stat trend (912 cand_stat_trend3_10, NBA assists/threes 2024 dBrier -0.00056/-0.00046); `f_stat_vol8` = prior 8-game stat std (912 cand_stat_vol8, NBA assists 2024 dBrier -0.00037); `f_team_totvol5` = team prior 5-game total-points std (912 cand_team_totvol5, NHL 2024 dBrier -0.00246); `f_min_cv5` = prior 5-game minutes/TOI CV (901 cand_hist_min_cv, NBA dBrier -0.000259, p=0.005); `f_rest` = prior rest days (901 historical schedule family NBA dBrier -0.000129, p=0.147). All are strictly prior to the slate date and oriented by side sign (over/yes +1, under/no -1).

- **Model:** LightGBM binary GBDT with `init_score = logit(mid)` (a true residual offset; raw tree scores `f(x)` add to logit(mid): `p = sigmoid(logit(mid) + f(x))`). Monotone constraints on side-oriented features: `{'f_stat_trend3_10': 1, 'f_stat_vol8': 0, 'f_team_totvol5': 0, 'f_min_cv5': 0, 'f_rest': 1}` (+1 trend and rest; 0 sign-free for the volatility/TOI features whose direction depends on the line/mid). Fixed pre-registered hyperparameters: lr 0.03, 200 rounds, num_leaves 7, max_depth 3, min_data_in_leaf 200, lambda_l2 10, bagging 0.8. No test-tuned early stopping or feature selection.

- **Comparisons:** paired Brier/log-loss deltas (candidate - baseline; negative = candidate better) with game- and ET-date-clustered bootstrap 95% CIs and two-sided cluster-t p (p_value=max(p_game,p_date)); global BH and Holm over every delta/placebo/ROI/candidate cell. Each mono cell is paired against a price-aligned placebo (features permuted within mid-decile bands in train and test independently, same GBDT refit); ROI only where the proper score beat both Kalshi mid and B1 close, with price-matched band-placebo ROI.

- **Feature discovery (>=2 new causal candidates):** `cand_min_trend3_8` = player trailing 3- vs 8-game minutes/TOI (coach/rotation microstructure; NBA/NHL opportunity and F3 box minutes, strict prior date); `cand_team_pace_trend3_10` = team trailing 3- vs 10-game total points/goals before the slate date (scheme/pace matchup; local games tables and F3 ET-date games). Each candidate is added to the 5-feature residual GBDT and WF-tested by season (historical) or expanding ET date (F3).

## 5. Dec-2026 F3 real Kalshi results (primary)

Train rows 21,578; test rows 37,133; test ET dates 14 (<15 required -> F3 INCONCLUSIVE for EDGE); game overlap 0.

### 5.1 Model hyperparameters and coverage

- n_train=20095, n_test=33682, resid_pred_mean=0.00437, resid_pred_sd=0.18052; monotone={'f_stat_trend3_10': 1, 'f_stat_vol8': 0, 'f_team_totvol5': 0, 'f_min_cv5': 0, 'f_rest': 1}; test feature coverage={'f_stat_trend3_10': 21493, 'f_stat_vol8': 21493, 'f_team_totvol5': 21683, 'f_min_cv5': 21493, 'f_rest': 21654, 'cand_min_trend3_8': 21654, 'cand_team_pace_trend3_10': 21683}.

### 5.2 Overall mono-GBDT vs mid, B1 close, served model, placebo (fixed test)

| family | model | baseline | metric | estimate | ci_game_lo | ci_date_lo | p_value | q_bh_global | p_holm_global | n | dates |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| f3_mono_vs_mid | mono_gbdt | kalshi_mid | brier | 0.00071 | 0.00024 | 0.00017 | 0.02413 | 0.13805 | 1.00000 | 33682 | 14 |
| f3_mono_vs_mid | mono_gbdt | kalshi_mid | logloss | 0.00244 | 0.00089 | 0.00065 | 0.01263 | 0.07876 | 1.00000 | 33682 | 14 |
| f3_placebo_vs_mid | placebo_gbdt | kalshi_mid | brier | 0.00042 | 0.00024 | 0.00028 | 0.00000 | 0.00007 | 0.00039 | 33682 | 14 |
| f3_placebo_vs_mid | placebo_gbdt | kalshi_mid | logloss | 0.00136 | 0.00080 | 0.00088 | 0.00000 | 0.00003 | 0.00016 | 33682 | 14 |
| f3_mono_vs_placebo | mono_gbdt | placebo_gbdt | brier | 0.00028 | -0.00021 | -0.00022 | 0.34089 | 0.54757 | 1.00000 | 33682 | 14 |
| f3_served_vs_mid | served_model_p | kalshi_mid | brier | 0.00625 | 0.00377 | 0.00492 | 0.00000 | 0.00000 | 0.00000 | 33682 | 14 |
| f3_mono_vs_placebo | mono_gbdt | placebo_gbdt | logloss | 0.00108 | -0.00054 | -0.00049 | 0.25122 | 0.46425 | 1.00000 | 33682 | 14 |
| f3_served_vs_mid | served_model_p | kalshi_mid | logloss | 0.02110 | 0.01281 | 0.01585 | 0.00000 | 0.00000 | 0.00000 | 33682 | 14 |
| f3_mono_vs_b1 | mono_gbdt | b1_close | brier | -0.01589 | -0.02445 | -0.02240 | 0.00067 | 0.01031 | 0.14522 | 1140 | 8 |
| f3_placebo_vs_b1 | placebo_gbdt | b1_close | brier | -0.01728 | -0.02639 | -0.02333 | 0.00011 | 0.00283 | 0.02455 | 1140 | 8 |
| f3_mono_vs_b1 | mono_gbdt | b1_close | logloss | -0.03637 | -0.05709 | -0.05178 | 0.00087 | 0.01263 | 0.18900 | 1140 | 8 |
| f3_placebo_vs_b1 | placebo_gbdt | b1_close | logloss | -0.03891 | -0.05983 | -0.05271 | 0.00023 | 0.00430 | 0.05151 | 1140 | 8 |

### 5.3 Per-ask-band mono-GBDT vs mid (and placebo vs mid; B1 where covered)

| family | band | metric | estimate | ci_game_lo | ci_date_lo | p_value | q_bh_global | p_holm_global | n | dates |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| f3_band_vs_mid | 0.00-0.15 | brier | 0.00027 | 0.00002 | 0.00006 | 0.02747 | 0.14553 | 1.00000 | 6919 | 14 |
| f3_band_placebo_vs_mid | 0.00-0.15 | brier | 0.00012 | -0.00003 | -0.00004 | 0.15465 | 0.34472 | 1.00000 | 6919 | 14 |
| f3_band_vs_mid | 0.00-0.15 | logloss | 0.00147 | 0.00012 | 0.00024 | 0.03618 | 0.17783 | 1.00000 | 6919 | 14 |
| f3_band_placebo_vs_mid | 0.00-0.15 | logloss | 0.00057 | -0.00028 | -0.00032 | 0.20744 | 0.41310 | 1.00000 | 6919 | 14 |
| f3_band_vs_b1 | 0.00-0.15 | brier | -0.14830 | -0.21883 | -0.23318 | 0.00251 | 0.02320 | 0.51983 | 26 | 5 |
| f3_band_vs_b1 | 0.00-0.15 | logloss | -0.36098 | -0.54848 | -0.57941 | 0.00592 | 0.04881 | 1.00000 | 26 | 5 |
| f3_band_vs_mid | 0.15-0.30 | brier | 0.00111 | 0.00042 | 0.00033 | 0.00985 | 0.06500 | 1.00000 | 7367 | 14 |
| f3_band_placebo_vs_mid | 0.15-0.30 | brier | 0.00036 | 0.00001 | 0.00015 | 0.06774 | 0.24075 | 1.00000 | 7367 | 14 |
| f3_band_vs_mid | 0.15-0.30 | logloss | 0.00352 | 0.00154 | 0.00125 | 0.00632 | 0.05034 | 1.00000 | 7367 | 14 |
| f3_band_placebo_vs_mid | 0.15-0.30 | logloss | 0.00130 | 0.00021 | 0.00056 | 0.03923 | 0.18260 | 1.00000 | 7367 | 14 |
| f3_band_vs_b1 | 0.15-0.30 | brier | -0.04534 | -0.06707 | -0.06531 | 0.00024 | 0.00430 | 0.05301 | 128 | 8 |
| f3_band_vs_b1 | 0.15-0.30 | logloss | -0.09760 | -0.14551 | -0.13447 | 0.00040 | 0.00668 | 0.08828 | 128 | 8 |
| f3_band_vs_mid | 0.30-0.45 | brier | 0.00074 | -0.00093 | -0.00093 | 0.37830 | 0.59272 | 1.00000 | 2375 | 14 |
| f3_band_placebo_vs_mid | 0.30-0.45 | brier | 0.00028 | -0.00073 | -0.00056 | 0.58504 | 0.75500 | 1.00000 | 2375 | 14 |
| f3_band_vs_mid | 0.30-0.45 | logloss | 0.00161 | -0.00212 | -0.00225 | 0.40694 | 0.61844 | 1.00000 | 2375 | 14 |
| f3_band_placebo_vs_mid | 0.30-0.45 | logloss | 0.00070 | -0.00158 | -0.00129 | 0.55892 | 0.72944 | 1.00000 | 2375 | 14 |
| f3_band_vs_b1 | 0.30-0.45 | brier | 0.00157 | -0.00442 | -0.00447 | 0.65625 | 0.81943 | 1.00000 | 398 | 8 |
| f3_band_vs_b1 | 0.30-0.45 | logloss | 0.00321 | -0.01040 | -0.01013 | 0.68183 | 0.83394 | 1.00000 | 398 | 8 |
| f3_band_vs_mid | 0.45-0.60 | brier | 0.00154 | -0.00053 | -0.00006 | 0.16246 | 0.34491 | 1.00000 | 838 | 14 |
| f3_band_placebo_vs_mid | 0.45-0.60 | brier | -0.00016 | -0.00176 | -0.00123 | 0.83878 | 0.94057 | 1.00000 | 838 | 14 |
| f3_band_vs_mid | 0.45-0.60 | logloss | 0.00313 | -0.00110 | -0.00010 | 0.16275 | 0.34491 | 1.00000 | 838 | 14 |
| f3_band_placebo_vs_mid | 0.45-0.60 | logloss | -0.00030 | -0.00356 | -0.00246 | 0.85541 | 0.95255 | 1.00000 | 838 | 14 |
| f3_band_vs_b1 | 0.45-0.60 | brier | 0.00879 | -0.00619 | -0.00296 | 0.26015 | 0.46950 | 1.00000 | 64 | 8 |
| f3_band_vs_b1 | 0.45-0.60 | logloss | 0.01749 | -0.01270 | -0.00631 | 0.26959 | 0.48276 | 1.00000 | 64 | 8 |
| f3_band_vs_mid | 0.60-0.75 | brier | 0.00037 | -0.00101 | -0.00107 | 0.66832 | 0.82827 | 1.00000 | 3078 | 14 |
| f3_band_placebo_vs_mid | 0.60-0.75 | brier | 0.00159 | 0.00071 | 0.00033 | 0.00188 | 0.01893 | 0.39396 | 3078 | 14 |
| f3_band_vs_mid | 0.60-0.75 | logloss | 0.00097 | -0.00226 | -0.00255 | 0.64243 | 0.81094 | 1.00000 | 3078 | 14 |
| f3_band_placebo_vs_mid | 0.60-0.75 | logloss | 0.00374 | 0.00169 | 0.00079 | 0.00183 | 0.01893 | 0.38456 | 3078 | 14 |
| f3_band_vs_b1 | 0.60-0.75 | brier | -0.00049 | -0.00588 | -0.00631 | 0.88943 | 0.95845 | 1.00000 | 420 | 8 |
| f3_band_vs_b1 | 0.60-0.75 | logloss | -0.00067 | -0.01308 | -0.01397 | 0.93358 | 0.97583 | 1.00000 | 420 | 8 |
| f3_band_vs_mid | 0.75-0.90 | brier | 0.00105 | 0.00046 | 0.00049 | 0.00207 | 0.01991 | 0.43037 | 7800 | 14 |
| f3_band_placebo_vs_mid | 0.75-0.90 | brier | 0.00059 | 0.00024 | 0.00025 | 0.00180 | 0.01893 | 0.38061 | 7800 | 14 |
| f3_band_vs_mid | 0.75-0.90 | logloss | 0.00350 | 0.00155 | 0.00163 | 0.00173 | 0.01893 | 0.36861 | 7800 | 14 |
| f3_band_placebo_vs_mid | 0.75-0.90 | logloss | 0.00190 | 0.00081 | 0.00072 | 0.00178 | 0.01893 | 0.37685 | 7800 | 14 |
| f3_band_vs_b1 | 0.75-0.90 | brier | -0.07637 | -0.11756 | -0.10205 | 0.00017 | 0.00382 | 0.03671 | 82 | 8 |
| f3_band_vs_b1 | 0.75-0.90 | logloss | -0.16937 | -0.25770 | -0.22173 | 0.00019 | 0.00396 | 0.04171 | 82 | 8 |
| f3_band_vs_mid | 0.90-1.00 | brier | 0.00027 | 0.00006 | 0.00010 | 0.00929 | 0.06312 | 1.00000 | 5305 | 14 |
| f3_band_placebo_vs_mid | 0.90-1.00 | brier | 0.00014 | 0.00002 | -0.00001 | 0.08773 | 0.26823 | 1.00000 | 5305 | 14 |
| f3_band_vs_mid | 0.90-1.00 | logloss | 0.00175 | 0.00027 | 0.00063 | 0.01246 | 0.07876 | 1.00000 | 5305 | 14 |
| f3_band_placebo_vs_mid | 0.90-1.00 | logloss | 0.00085 | 0.00003 | -0.00005 | 0.09188 | 0.26823 | 1.00000 | 5305 | 14 |
| f3_band_vs_b1 | 0.90-1.00 | brier | -0.14415 | -0.22551 | -0.22725 | 0.00779 | 0.05806 | 1.00000 | 22 | 5 |
| f3_band_vs_b1 | 0.90-1.00 | logloss | -0.35481 | -0.56867 | -0.58814 | 0.02280 | 0.13504 | 1.00000 | 22 | 5 |

### 5.4 Sport x market cells vs mid (n>=50)

| cell | metric | estimate | ci_game_lo | ci_date_lo | p_value | q_bh_global | p_holm_global | n | dates |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| NBA|player_assists | brier | 0.00030 | -0.00141 | -0.00124 | 0.74516 | 0.88275 | 1.00000 | 4236 | 12 |
| NBA|player_assists | logloss | 0.00163 | -0.00359 | -0.00285 | 0.52734 | 0.71238 | 1.00000 | 4236 | 12 |
| NBA|player_points | brier | 0.00112 | 0.00001 | -0.00043 | 0.14169 | 0.32088 | 1.00000 | 6008 | 12 |
| NBA|player_points | logloss | 0.00383 | 0.00032 | -0.00063 | 0.09420 | 0.26863 | 1.00000 | 6008 | 12 |
| NBA|player_rebounds | brier | 0.00060 | -0.00057 | -0.00039 | 0.29202 | 0.50720 | 1.00000 | 6164 | 12 |
| NBA|player_rebounds | logloss | 0.00267 | -0.00104 | -0.00030 | 0.14077 | 0.32088 | 1.00000 | 6164 | 12 |
| NBA|player_threes | brier | 0.00165 | 0.00053 | 0.00051 | 0.00698 | 0.05372 | 1.00000 | 5676 | 12 |
| NBA|player_threes | logloss | 0.00497 | 0.00148 | 0.00151 | 0.00805 | 0.05809 | 1.00000 | 5676 | 12 |
| NCAAB|ncaab_game | brier | 0.00000 | 0.00000 | 0.00000 | 0.00000 | 0.00000 | 0.00000 | 322 | 11 |
| NCAAB|ncaab_game | logloss | 0.00001 | 0.00001 | 0.00000 | 0.00003 | 0.00109 | 0.00743 | 322 | 11 |
| NCAAB|ncaab_spread | brier | 0.00000 | -0.00000 | -0.00000 | 0.25805 | 0.46950 | 1.00000 | 3822 | 10 |
| NCAAB|ncaab_spread | logloss | 0.00000 | -0.00000 | -0.00000 | 0.52223 | 0.71238 | 1.00000 | 3822 | 10 |
| NCAAB|ncaab_total | brier | 0.00000 | 0.00000 | 0.00000 | 0.03783 | 0.18206 | 1.00000 | 4996 | 10 |
| NCAAB|ncaab_total | logloss | 0.00001 | 0.00000 | 0.00000 | 0.06122 | 0.23503 | 1.00000 | 4996 | 10 |
| NHL|player_points_nhl | brier | 0.00112 | -0.00007 | 0.00013 | 0.10168 | 0.27632 | 1.00000 | 2458 | 8 |
| NHL|player_points_nhl | logloss | 0.00304 | -0.00086 | 0.00036 | 0.12667 | 0.30880 | 1.00000 | 2458 | 8 |

### 5.5 Expanding WF by ET date (sensitivity)

| family | metric | cells | median_delta | positive_cells | min_p |
| --- | --- | --- | --- | --- | --- |
| f3_wf_mono_vs_mid | brier | 14.00000 | 0.00008 | 9.00000 | 0.00006 |
| f3_wf_mono_vs_mid | logloss | 14.00000 | 0.00057 | 9.00000 | 0.00000 |
| f3_wf_pooled_vs_mid | brier | 1.00000 | 0.00037 | 1.00000 | 0.08361 |
| f3_wf_pooled_vs_mid | logloss | 1.00000 | 0.00141 | 1.00000 | 0.02681 |

### 5.6 ROI cells (only where proper score beat mid AND B1 close on both Brier/log-loss)

_No F3 ROI cells: the residual GBDT did not beat Kalshi mid AND B1 close on both Brier and log-loss in any ask band (calibration gate failed), so the task rule suppresses F3 ROI._

## 6. Historical season walk-forward results

### 6.1 Fold summary (train/test rows, residual distribution)

| panel | sport | market | fold | partial | n_train | n_test | resid_pred_mean | resid_pred_sd | p_model_mean | mid_mean |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| nba | NBA | player_assists | season_2024 | 0 | 14600 | 15536 | -0.00134 | 0.11569 | 0.49967 | 0.50000 |
| nba | NBA | player_assists | season_2025 | 0 | 29974 | 17402 | -0.00090 | 0.11199 | 0.49978 | 0.50000 |
| nba | NBA | player_threes | season_2024 | 0 | 13190 | 14016 | 0.00115 | 0.15531 | 0.50010 | 0.49981 |
| nba | NBA | player_threes | season_2025 | 0 | 27070 | 14744 | 0.00100 | 0.13252 | 0.50024 | 0.50000 |
| nhl | NHL | player_points | season_2024 | 0 | 4411 | 3020 | 0.00062 | 0.20478 | 0.50012 | 0.50000 |
| nhl | NHL | player_points | season_2025 | 0 | 7405 | 3132 | -0.00212 | 0.18987 | 0.49949 | 0.50000 |
| nhl | NHL | player_points | season_2026 | 1 | 10509 | 4482 | 0.00283 | 0.16430 | 0.50063 | 0.50000 |

### 6.2 Mono-GBDT vs market / placebo (Brier/log-loss, main primary side)

| panel | sport | market | season | side | family | model | baseline | metric | estimate | ci_game_lo | ci_date_lo | p_value | q_bh_global | p_holm_global | n |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| nba | NBA | player_assists | 2024.00000 | n/a | hist_mono_vs_mid | mono_gbdt | market_p | brier | 0.00032 | -0.00029 | -0.00020 | 0.31640 | 0.52384 | 1.00000 | 6499 |
| nba | NBA | player_assists | 2024.00000 | n/a | hist_placebo_vs_mid | placebo_gbdt | market_p | brier | 0.00061 | 0.00004 | 0.00008 | 0.06620 | 0.24075 | 1.00000 | 6499 |
| nba | NBA | player_assists | 2024.00000 | n/a | hist_mono_vs_placebo | mono_gbdt | placebo_gbdt | brier | -0.00029 | -0.00119 | -0.00106 | 0.52394 | 0.71238 | 1.00000 | 6499 |
| nba | NBA | player_assists | 2024.00000 | n/a | hist_mono_vs_mid | mono_gbdt | market_p | logloss | 0.00066 | -0.00058 | -0.00043 | 0.31290 | 0.52384 | 1.00000 | 6499 |
| nba | NBA | player_assists | 2024.00000 | n/a | hist_placebo_vs_mid | placebo_gbdt | market_p | logloss | 0.00126 | 0.00010 | 0.00019 | 0.06206 | 0.23503 | 1.00000 | 6499 |
| nba | NBA | player_assists | 2024.00000 | n/a | hist_mono_vs_placebo | mono_gbdt | placebo_gbdt | logloss | -0.00060 | -0.00243 | -0.00218 | 0.51203 | 0.71238 | 1.00000 | 6499 |
| nba | NBA | player_assists | 2025.00000 | n/a | hist_mono_vs_mid | mono_gbdt | market_p | brier | -0.00010 | -0.00073 | -0.00078 | 0.76333 | 0.88945 | 1.00000 | 5913 |
| nba | NBA | player_assists | 2025.00000 | n/a | hist_placebo_vs_mid | placebo_gbdt | market_p | brier | 0.00034 | -0.00014 | -0.00010 | 0.16008 | 0.34491 | 1.00000 | 5913 |
| nba | NBA | player_assists | 2025.00000 | n/a | hist_mono_vs_placebo | mono_gbdt | placebo_gbdt | brier | -0.00044 | -0.00130 | -0.00131 | 0.31748 | 0.52384 | 1.00000 | 5913 |
| nba | NBA | player_assists | 2025.00000 | n/a | hist_mono_vs_mid | mono_gbdt | market_p | logloss | -0.00022 | -0.00150 | -0.00161 | 0.75368 | 0.88376 | 1.00000 | 5913 |
| nba | NBA | player_assists | 2025.00000 | n/a | hist_placebo_vs_mid | placebo_gbdt | market_p | logloss | 0.00068 | -0.00028 | -0.00021 | 0.16177 | 0.34491 | 1.00000 | 5913 |
| nba | NBA | player_assists | 2025.00000 | n/a | hist_mono_vs_placebo | mono_gbdt | placebo_gbdt | logloss | -0.00090 | -0.00265 | -0.00269 | 0.31375 | 0.52384 | 1.00000 | 5913 |
| nba | NBA | player_threes | 2024.00000 | n/a | hist_mono_vs_mid | mono_gbdt | market_p | brier | 0.00010 | -0.00076 | -0.00086 | 0.82965 | 0.93488 | 1.00000 | 6099 |
| nba | NBA | player_threes | 2024.00000 | n/a | hist_placebo_vs_mid | placebo_gbdt | market_p | brier | 0.00059 | -0.00000 | -0.00002 | 0.08207 | 0.26700 | 1.00000 | 6099 |
| nba | NBA | player_threes | 2024.00000 | n/a | hist_mono_vs_placebo | mono_gbdt | placebo_gbdt | brier | -0.00048 | -0.00161 | -0.00183 | 0.43069 | 0.64604 | 1.00000 | 6099 |
| nba | NBA | player_threes | 2024.00000 | n/a | hist_mono_vs_mid | mono_gbdt | market_p | logloss | 0.00007 | -0.00174 | -0.00192 | 0.94269 | 0.98091 | 1.00000 | 6099 |
| nba | NBA | player_threes | 2024.00000 | n/a | hist_placebo_vs_mid | placebo_gbdt | market_p | logloss | 0.00122 | -0.00002 | -0.00004 | 0.08111 | 0.26700 | 1.00000 | 6099 |
| nba | NBA | player_threes | 2024.00000 | n/a | hist_mono_vs_placebo | mono_gbdt | placebo_gbdt | logloss | -0.00115 | -0.00349 | -0.00384 | 0.36645 | 0.58379 | 1.00000 | 6099 |
| nba | NBA | player_threes | 2025.00000 | n/a | hist_mono_vs_mid | mono_gbdt | market_p | brier | -0.00062 | -0.00142 | -0.00142 | 0.13174 | 0.31373 | 1.00000 | 5736 |
| nba | NBA | player_threes | 2025.00000 | n/a | hist_placebo_vs_mid | placebo_gbdt | market_p | brier | 0.00017 | -0.00030 | -0.00021 | 0.49017 | 0.71238 | 1.00000 | 5736 |
| nba | NBA | player_threes | 2025.00000 | n/a | hist_mono_vs_placebo | mono_gbdt | placebo_gbdt | brier | -0.00079 | -0.00172 | -0.00189 | 0.10438 | 0.27847 | 1.00000 | 5736 |
| nba | NBA | player_threes | 2025.00000 | n/a | hist_mono_vs_mid | mono_gbdt | market_p | logloss | -0.00128 | -0.00295 | -0.00296 | 0.13454 | 0.31714 | 1.00000 | 5736 |
| nba | NBA | player_threes | 2025.00000 | n/a | hist_placebo_vs_mid | placebo_gbdt | market_p | logloss | 0.00032 | -0.00065 | -0.00047 | 0.52543 | 0.71238 | 1.00000 | 5736 |
| nba | NBA | player_threes | 2025.00000 | n/a | hist_mono_vs_placebo | mono_gbdt | placebo_gbdt | logloss | -0.00160 | -0.00352 | -0.00388 | 0.11244 | 0.28859 | 1.00000 | 5736 |
| nhl | NHL | player_points | 2024.00000 | n/a | hist_mono_vs_mid | mono_gbdt | market_p | brier | 0.00228 | -0.00058 | -0.00058 | 0.13938 | 0.32088 | 1.00000 | 1498 |
| nhl | NHL | player_points | 2024.00000 | n/a | hist_placebo_vs_mid | placebo_gbdt | market_p | brier | 0.00220 | -0.00038 | -0.00038 | 0.05598 | 0.22670 | 1.00000 | 1498 |
| nhl | NHL | player_points | 2024.00000 | n/a | hist_mono_vs_placebo | mono_gbdt | placebo_gbdt | brier | 0.00008 | -0.00374 | -0.00374 | 0.96798 | 0.98864 | 1.00000 | 1498 |
| nhl | NHL | player_points | 2024.00000 | n/a | hist_mono_vs_mid | mono_gbdt | market_p | logloss | 0.00456 | -0.00148 | -0.00148 | 0.15553 | 0.34472 | 1.00000 | 1498 |
| nhl | NHL | player_points | 2024.00000 | n/a | hist_placebo_vs_mid | placebo_gbdt | market_p | logloss | 0.00466 | -0.00102 | -0.00102 | 0.05692 | 0.22670 | 1.00000 | 1498 |
| nhl | NHL | player_points | 2024.00000 | n/a | hist_mono_vs_placebo | mono_gbdt | placebo_gbdt | logloss | -0.00010 | -0.00804 | -0.00804 | 0.98080 | 0.98936 | 1.00000 | 1498 |
| nhl | NHL | player_points | 2025.00000 | n/a | hist_mono_vs_mid | mono_gbdt | market_p | brier | 0.00022 | -0.00283 | -0.00283 | 0.88425 | 0.95845 | 1.00000 | 1537 |
| nhl | NHL | player_points | 2025.00000 | n/a | hist_placebo_vs_mid | placebo_gbdt | market_p | brier | 0.00176 | 0.00014 | 0.00014 | 0.06936 | 0.24278 | 1.00000 | 1537 |
| nhl | NHL | player_points | 2025.00000 | n/a | hist_mono_vs_placebo | mono_gbdt | placebo_gbdt | brier | -0.00154 | -0.00494 | -0.00494 | 0.38157 | 0.59272 | 1.00000 | 1537 |
| nhl | NHL | player_points | 2025.00000 | n/a | hist_mono_vs_mid | mono_gbdt | market_p | logloss | 0.00020 | -0.00610 | -0.00610 | 0.94895 | 0.98291 | 1.00000 | 1537 |
| nhl | NHL | player_points | 2025.00000 | n/a | hist_placebo_vs_mid | placebo_gbdt | market_p | logloss | 0.00371 | 0.00026 | 0.00026 | 0.06737 | 0.24075 | 1.00000 | 1537 |
| nhl | NHL | player_points | 2025.00000 | n/a | hist_mono_vs_placebo | mono_gbdt | placebo_gbdt | logloss | -0.00351 | -0.01063 | -0.01063 | 0.34134 | 0.54757 | 1.00000 | 1537 |
| nhl | NHL | player_points | 2026.00000 | n/a | hist_mono_vs_mid | mono_gbdt | market_p | brier | 0.00205 | 0.00031 | 0.00013 | 0.04789 | 0.20114 | 1.00000 | 2178 |
| nhl | NHL | player_points | 2026.00000 | n/a | hist_placebo_vs_mid | placebo_gbdt | market_p | brier | 0.00082 | -0.00034 | -0.00044 | 0.23102 | 0.43386 | 1.00000 | 2178 |
| nhl | NHL | player_points | 2026.00000 | n/a | hist_mono_vs_placebo | mono_gbdt | placebo_gbdt | brier | 0.00123 | -0.00085 | -0.00176 | 0.38438 | 0.59272 | 1.00000 | 2178 |
| nhl | NHL | player_points | 2026.00000 | n/a | hist_mono_vs_mid | mono_gbdt | market_p | logloss | 0.00446 | 0.00067 | 0.00015 | 0.04609 | 0.20114 | 1.00000 | 2178 |
| nhl | NHL | player_points | 2026.00000 | n/a | hist_placebo_vs_mid | placebo_gbdt | market_p | logloss | 0.00181 | -0.00073 | -0.00089 | 0.20929 | 0.41321 | 1.00000 | 2178 |
| nhl | NHL | player_points | 2026.00000 | n/a | hist_mono_vs_placebo | mono_gbdt | placebo_gbdt | logloss | 0.00265 | -0.00170 | -0.00384 | 0.38745 | 0.59272 | 1.00000 | 2178 |

### 6.3 Per-ask-band mono vs market (main, primary side)

| panel | sport | market | season | band | metric | estimate | ci_game_lo | ci_date_lo | p_value | q_bh_global | p_holm_global | n |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| nba | NBA | player_assists | 2024.00000 | 0.30-0.45 | brier | -0.00027 | -0.00144 | -0.00156 | 0.65274 | 0.81943 | 1.00000 | 1030 |
| nba | NBA | player_assists | 2024.00000 | 0.30-0.45 | logloss | -0.00054 | -0.00303 | -0.00329 | 0.67051 | 0.82827 | 1.00000 | 1030 |
| nba | NBA | player_assists | 2024.00000 | 0.45-0.60 | brier | 0.00053 | -0.00022 | -0.00019 | 0.22505 | 0.42952 | 1.00000 | 4246 |
| nba | NBA | player_assists | 2024.00000 | 0.45-0.60 | logloss | 0.00109 | -0.00042 | -0.00038 | 0.21940 | 0.42590 | 1.00000 | 4246 |
| nba | NBA | player_assists | 2024.00000 | 0.60-0.75 | brier | 0.00009 | -0.00094 | -0.00135 | 0.88994 | 0.95845 | 1.00000 | 1223 |
| nba | NBA | player_assists | 2024.00000 | 0.60-0.75 | logloss | 0.00018 | -0.00196 | -0.00278 | 0.89425 | 0.95845 | 1.00000 | 1223 |
| nba | NBA | player_assists | 2025.00000 | 0.30-0.45 | brier | -0.00076 | -0.00198 | -0.00190 | 0.22685 | 0.42952 | 1.00000 | 851 |
| nba | NBA | player_assists | 2025.00000 | 0.30-0.45 | logloss | -0.00162 | -0.00421 | -0.00405 | 0.22418 | 0.42952 | 1.00000 | 851 |
| nba | NBA | player_assists | 2025.00000 | 0.45-0.60 | brier | -0.00011 | -0.00103 | -0.00098 | 0.81074 | 0.92601 | 1.00000 | 3955 |
| nba | NBA | player_assists | 2025.00000 | 0.45-0.60 | logloss | -0.00022 | -0.00210 | -0.00198 | 0.81376 | 0.92601 | 1.00000 | 3955 |
| nba | NBA | player_assists | 2025.00000 | 0.60-0.75 | brier | 0.00042 | -0.00081 | -0.00069 | 0.54250 | 0.71870 | 1.00000 | 1107 |
| nba | NBA | player_assists | 2025.00000 | 0.60-0.75 | logloss | 0.00084 | -0.00170 | -0.00143 | 0.54569 | 0.71870 | 1.00000 | 1107 |
| nba | NBA | player_threes | 2024.00000 | 0.15-0.30 | brier | -0.00244 | -0.00548 | -0.00525 | 0.10125 | 0.27632 | 1.00000 | 157 |
| nba | NBA | player_threes | 2024.00000 | 0.15-0.30 | logloss | -0.00705 | -0.01573 | -0.01519 | 0.09905 | 0.27566 | 1.00000 | 157 |
| nba | NBA | player_threes | 2024.00000 | 0.30-0.45 | brier | -0.00142 | -0.00314 | -0.00311 | 0.10488 | 0.27847 | 1.00000 | 1572 |
| nba | NBA | player_threes | 2024.00000 | 0.30-0.45 | logloss | -0.00325 | -0.00700 | -0.00699 | 0.08894 | 0.26823 | 1.00000 | 1572 |
| nba | NBA | player_threes | 2024.00000 | 0.45-0.60 | brier | 0.00102 | -0.00026 | -0.00026 | 0.17949 | 0.37293 | 1.00000 | 2990 |
| nba | NBA | player_threes | 2024.00000 | 0.45-0.60 | logloss | 0.00211 | -0.00049 | -0.00048 | 0.17044 | 0.35792 | 1.00000 | 2990 |
| nba | NBA | player_threes | 2024.00000 | 0.60-0.75 | brier | 0.00017 | -0.00152 | -0.00188 | 0.86595 | 0.95255 | 1.00000 | 1366 |
| nba | NBA | player_threes | 2024.00000 | 0.60-0.75 | logloss | 0.00036 | -0.00310 | -0.00379 | 0.86359 | 0.95255 | 1.00000 | 1366 |
| nba | NBA | player_threes | 2025.00000 | 0.15-0.30 | brier | 0.00179 | -0.00375 | -0.00282 | 0.54398 | 0.71870 | 1.00000 | 68 |
| nba | NBA | player_threes | 2025.00000 | 0.15-0.30 | logloss | 0.00502 | -0.01041 | -0.00810 | 0.54758 | 0.71870 | 1.00000 | 68 |
| nba | NBA | player_threes | 2025.00000 | 0.30-0.45 | brier | -0.00116 | -0.00283 | -0.00257 | 0.11751 | 0.29830 | 1.00000 | 1641 |
| nba | NBA | player_threes | 2025.00000 | 0.30-0.45 | logloss | -0.00246 | -0.00605 | -0.00552 | 0.12567 | 0.30880 | 1.00000 | 1641 |
| nba | NBA | player_threes | 2025.00000 | 0.45-0.60 | brier | -0.00019 | -0.00145 | -0.00137 | 0.77009 | 0.88945 | 1.00000 | 2613 |
| nba | NBA | player_threes | 2025.00000 | 0.45-0.60 | logloss | -0.00038 | -0.00295 | -0.00279 | 0.76941 | 0.88945 | 1.00000 | 2613 |
| nba | NBA | player_threes | 2025.00000 | 0.60-0.75 | brier | -0.00091 | -0.00248 | -0.00261 | 0.28250 | 0.50199 | 1.00000 | 1414 |
| nba | NBA | player_threes | 2025.00000 | 0.60-0.75 | logloss | -0.00186 | -0.00510 | -0.00543 | 0.28667 | 0.50266 | 1.00000 | 1414 |
| nhl | NHL | player_points | 2024.00000 | 0.30-0.45 | brier | 0.00021 | -0.00337 | -0.00337 | 0.91176 | 0.96172 | 1.00000 | 499 |
| nhl | NHL | player_points | 2024.00000 | 0.30-0.45 | logloss | 0.00050 | -0.00752 | -0.00752 | 0.90672 | 0.96079 | 1.00000 | 499 |
| nhl | NHL | player_points | 2024.00000 | 0.45-0.60 | brier | 0.00404 | -0.00110 | -0.00110 | 0.09142 | 0.26823 | 1.00000 | 656 |
| nhl | NHL | player_points | 2024.00000 | 0.45-0.60 | logloss | 0.00824 | -0.00221 | -0.00221 | 0.09037 | 0.26823 | 1.00000 | 656 |
| nhl | NHL | player_points | 2024.00000 | 0.60-0.75 | brier | 0.00218 | -0.00436 | -0.00436 | 0.48123 | 0.71238 | 1.00000 | 330 |
| nhl | NHL | player_points | 2024.00000 | 0.60-0.75 | logloss | 0.00413 | -0.00917 | -0.00917 | 0.51712 | 0.71238 | 1.00000 | 330 |
| nhl | NHL | player_points | 2025.00000 | 0.30-0.45 | brier | -0.00264 | -0.00650 | -0.00650 | 0.13067 | 0.31373 | 1.00000 | 551 |
| nhl | NHL | player_points | 2025.00000 | 0.30-0.45 | logloss | -0.00605 | -0.01457 | -0.01457 | 0.10858 | 0.28503 | 1.00000 | 551 |
| nhl | NHL | player_points | 2025.00000 | 0.45-0.60 | brier | 0.00604 | 0.00228 | 0.00228 | 0.00113 | 0.01454 | 0.24238 | 627 |
| nhl | NHL | player_points | 2025.00000 | 0.45-0.60 | logloss | 0.01239 | 0.00473 | 0.00473 | 0.00102 | 0.01383 | 0.21877 | 627 |
| nhl | NHL | player_points | 2025.00000 | 0.60-0.75 | brier | -0.00550 | -0.01056 | -0.01056 | 0.04716 | 0.20114 | 1.00000 | 357 |
| nhl | NHL | player_points | 2025.00000 | 0.60-0.75 | logloss | -0.01127 | -0.02220 | -0.02220 | 0.05256 | 0.21681 | 1.00000 | 357 |
| nhl | NHL | player_points | 2026.00000 | 0.15-0.30 | brier | 0.00110 | -0.00147 | -0.00021 | 0.48019 | 0.71238 | 1.00000 | 208 |
| nhl | NHL | player_points | 2026.00000 | 0.15-0.30 | logloss | 0.00254 | -0.00519 | -0.00135 | 0.57114 | 0.74120 | 1.00000 | 208 |
| nhl | NHL | player_points | 2026.00000 | 0.30-0.45 | brier | 0.00224 | -0.00001 | 0.00087 | 0.02832 | 0.14553 | 1.00000 | 971 |
| nhl | NHL | player_points | 2026.00000 | 0.30-0.45 | logloss | 0.00498 | -0.00007 | 0.00169 | 0.02835 | 0.14553 | 1.00000 | 971 |
| nhl | NHL | player_points | 2026.00000 | 0.45-0.60 | brier | 0.00093 | -0.00249 | -0.00284 | 0.62890 | 0.79822 | 1.00000 | 677 |
| nhl | NHL | player_points | 2026.00000 | 0.45-0.60 | logloss | 0.00195 | -0.00502 | -0.00571 | 0.61794 | 0.78864 | 1.00000 | 677 |
| nhl | NHL | player_points | 2026.00000 | 0.60-0.75 | brier | 0.00448 | -0.00083 | -0.00085 | 0.13797 | 0.32088 | 1.00000 | 322 |
| nhl | NHL | player_points | 2026.00000 | 0.60-0.75 | logloss | 0.00942 | -0.00151 | -0.00146 | 0.12699 | 0.30880 | 1.00000 | 322 |

### 6.4 ROI cells for historical calibration-winning bands (real-vig, exact taker fee, placebo)

| panel | market | season | band | label | n_bets | dates | mean_ask | hit_rate | roi_pct | roi_ci_game_lo | roi_ci_game_hi | roi_ci_date_lo | roi_ci_date_hi | p_roi_le0_game | placebo_mean_roi_pct | placebo_p | q_bh_global | p_holm_global |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| nba | player_assists | 2024.0000 | 0.30-0.45 | NBA|player_assists|season_2024|0.30-0.45|mono>ask | 98.0000 | 73 | 0.4293 | 0.4286 | -3.3172 | -27.3717 | 16.1525 | -27.1752 | 18.0554 | 0.6096 | -10.0974 | 0.2749 | 0.7823 | 1.0000 |
| nba | player_assists | 2025.0000 | 0.30-0.45 | NBA|player_assists|season_2025|0.30-0.45|mono>ask | 52.0000 | 42 | 0.4351 | 0.4615 | 1.7225 | -23.5044 | 30.7556 | -27.2563 | 29.7335 | 0.3865 | -13.4120 | 0.1355 | 0.5927 | 1.0000 |
| nba | player_assists | 2025.0000 | 0.45-0.60 | NBA|player_assists|season_2025|0.45-0.60|mono>ask | 756.0000 | 153 | 0.5207 | 0.4775 | -11.7743 | -18.0469 | -3.9660 | -18.4766 | -4.8093 | 0.9960 | -10.7782 | 0.6215 | 0.9992 | 1.0000 |
| nba | player_threes | 2024.0000 | 0.30-0.45 | NBA|player_threes|season_2024|0.30-0.45|mono>ask | 466.0000 | 146 | 0.4153 | 0.3906 | -10.7858 | -22.4632 | -1.4940 | -19.4205 | -2.7663 | 0.9681 | -17.9196 | 0.0677 | 0.9886 | 1.0000 |
| nba | player_threes | 2025.0000 | 0.30-0.45 | NBA|player_threes|season_2025|0.30-0.45|mono>ask | 471.0000 | 145 | 0.4164 | 0.4183 | -3.9502 | -14.3127 | 7.3091 | -14.6692 | 7.4367 | 0.7490 | -14.6971 | 0.0279 | 0.8828 | 1.0000 |
| nba | player_threes | 2025.0000 | 0.45-0.60 | NBA|player_threes|season_2025|0.45-0.60|mono>ask | 884.0000 | 156 | 0.5172 | 0.5113 | -4.0842 | -9.6290 | 2.4993 | -10.0304 | 2.0926 | 0.8964 | -9.2910 | 0.0558 | 0.9584 | 1.0000 |
| nba | player_threes | 2025.0000 | 0.60-0.75 | NBA|player_threes|season_2025|0.60-0.75|mono>ask | 352.0000 | 129 | 0.6395 | 0.6818 | 3.5805 | -4.0131 | 9.5859 | -5.8603 | 11.3602 | 0.2151 | -8.8312 | 0.0080 | 0.4212 | 1.0000 |
| nhl | player_points | 2025.0000 | 0.30-0.45 | NHL|player_points|season_2025|0.30-0.45|mono>ask | 261.0000 | 84 | 0.4014 | 0.4751 | 13.1544 | -2.2545 | 28.3492 | -2.2545 | 28.3492 | 0.0677 | -9.3621 | 0.0040 | 0.2407 | 1.0000 |
| nhl | player_points | 2025.0000 | 0.60-0.75 | NHL|player_points|season_2025|0.60-0.75|mono>ask | 175.0000 | 78 | 0.6491 | 0.6686 | -0.5540 | -11.8857 | 9.5049 | -11.8857 | 9.5049 | 0.5020 | -11.1168 | 0.0239 | 0.7124 | 1.0000 |

## 7. Multiplicity and feature discovery

- Formal ledger: **231** tests; global BH q<=0.05: 28 (beneficial 10); global Holm<=0.05: 11 (beneficial 3).

| family | tests | bh_sig | holm_sig | beneficial_bh | beneficial_holm |
| --- | --- | --- | --- | --- | --- |
| f3_band_placebo_vs_mid | 14 | 4 | 0 | 0 | 0 |
| f3_band_vs_b1 | 14 | 6 | 2 | 6 | 2 |
| f3_band_vs_mid | 14 | 2 | 0 | 0 | 0 |
| f3_cell_vs_mid | 16 | 2 | 2 | 0 | 0 |
| f3_mono_vs_b1 | 2 | 2 | 0 | 2 | 0 |
| f3_mono_vs_mid | 2 | 0 | 0 | 0 | 0 |
| f3_mono_vs_placebo | 2 | 0 | 0 | 0 | 0 |
| f3_placebo_vs_b1 | 2 | 2 | 1 | 2 | 1 |
| f3_placebo_vs_mid | 2 | 2 | 2 | 0 | 0 |
| f3_served_vs_mid | 2 | 2 | 2 | 0 | 0 |
| f3_wf_mono_vs_mid | 28 | 2 | 2 | 0 | 0 |
| f3_wf_pooled_vs_mid | 2 | 0 | 0 | 0 | 0 |
| feature_discovery | 32 | 2 | 0 | 0 | 0 |
| hist_band_vs_mid | 48 | 2 | 0 | 0 | 0 |
| hist_mono_vs_mid | 14 | 0 | 0 | 0 | 0 |
| hist_mono_vs_placebo | 14 | 0 | 0 | 0 | 0 |
| hist_placebo_vs_mid | 14 | 0 | 0 | 0 | 0 |
| roi_cells | 9 | 0 | 0 | 0 | 0 |

### 7.1 New candidate-variable WF tests (negative delta = added candidate improves)

| panel | sport | market | season | candidate | metric | estimate | ci_game_lo | ci_game_hi | p_value | q_bh_global | p_holm_global | n |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| nba | NBA | player_assists | 2024 | cand_min_trend3_8 | brier | -0.00009 | -0.00053 | 0.00048 | 0.72719 | 0.87490 | 1.00000 | 6499 |
| nba | NBA | player_assists | 2024 | cand_min_trend3_8 | logloss | -0.00017 | -0.00106 | 0.00099 | 0.74308 | 0.88275 | 1.00000 | 6499 |
| nba | NBA | player_assists | 2024 | cand_team_pace_trend3_10 | brier | -0.00000 | -0.00027 | 0.00029 | 0.99924 | 0.99924 | 1.00000 | 6499 |
| nba | NBA | player_assists | 2024 | cand_team_pace_trend3_10 | logloss | -0.00001 | -0.00057 | 0.00057 | 0.97152 | 0.98864 | 1.00000 | 6499 |
| nba | NBA | player_assists | 2025 | cand_min_trend3_8 | brier | 0.00043 | 0.00011 | 0.00074 | 0.00311 | 0.02662 | 0.63942 | 5913 |
| nba | NBA | player_assists | 2025 | cand_min_trend3_8 | logloss | 0.00089 | 0.00024 | 0.00151 | 0.00310 | 0.02662 | 0.63942 | 5913 |
| nba | NBA | player_assists | 2025 | cand_team_pace_trend3_10 | brier | 0.00007 | -0.00012 | 0.00031 | 0.54316 | 0.71870 | 1.00000 | 5913 |
| nba | NBA | player_assists | 2025 | cand_team_pace_trend3_10 | logloss | 0.00015 | -0.00023 | 0.00065 | 0.51863 | 0.71238 | 1.00000 | 5913 |
| nba | NBA | player_threes | 2024 | cand_min_trend3_8 | brier | -0.00013 | -0.00053 | 0.00026 | 0.50628 | 0.71238 | 1.00000 | 6099 |
| nba | NBA | player_threes | 2024 | cand_min_trend3_8 | logloss | -0.00027 | -0.00111 | 0.00055 | 0.51174 | 0.71238 | 1.00000 | 6099 |
| nba | NBA | player_threes | 2024 | cand_team_pace_trend3_10 | brier | -0.00005 | -0.00045 | 0.00034 | 0.82013 | 0.92867 | 1.00000 | 6099 |
| nba | NBA | player_threes | 2024 | cand_team_pace_trend3_10 | logloss | -0.00011 | -0.00093 | 0.00070 | 0.79878 | 0.91801 | 1.00000 | 6099 |
| nba | NBA | player_threes | 2025 | cand_min_trend3_8 | brier | -0.00006 | -0.00037 | 0.00024 | 0.68232 | 0.83394 | 1.00000 | 5736 |
| nba | NBA | player_threes | 2025 | cand_min_trend3_8 | logloss | -0.00012 | -0.00076 | 0.00050 | 0.69221 | 0.84158 | 1.00000 | 5736 |
| nba | NBA | player_threes | 2025 | cand_team_pace_trend3_10 | brier | -0.00002 | -0.00029 | 0.00030 | 0.90036 | 0.95845 | 1.00000 | 5736 |
| nba | NBA | player_threes | 2025 | cand_team_pace_trend3_10 | logloss | -0.00005 | -0.00060 | 0.00061 | 0.87851 | 0.95845 | 1.00000 | 5736 |
| nhl | NHL | player_points | 2024 | cand_min_trend3_8 | brier | -0.00053 | -0.00224 | 0.00087 | 0.48659 | 0.71238 | 1.00000 | 1498 |
| nhl | NHL | player_points | 2024 | cand_min_trend3_8 | logloss | -0.00106 | -0.00470 | 0.00175 | 0.50698 | 0.71238 | 1.00000 | 1498 |
| nhl | NHL | player_points | 2024 | cand_team_pace_trend3_10 | brier | -0.00171 | -0.00435 | 0.00059 | 0.15669 | 0.34472 | 1.00000 | 1498 |
| nhl | NHL | player_points | 2024 | cand_team_pace_trend3_10 | logloss | -0.00340 | -0.00892 | 0.00144 | 0.18264 | 0.37337 | 1.00000 | 1498 |
| nhl | NHL | player_points | 2025 | cand_min_trend3_8 | brier | 0.00101 | -0.00094 | 0.00304 | 0.28723 | 0.50266 | 1.00000 | 1537 |
| nhl | NHL | player_points | 2025 | cand_min_trend3_8 | logloss | 0.00225 | -0.00181 | 0.00642 | 0.26015 | 0.46950 | 1.00000 | 1537 |
| nhl | NHL | player_points | 2025 | cand_team_pace_trend3_10 | brier | 0.00129 | -0.00120 | 0.00387 | 0.31695 | 0.52384 | 1.00000 | 1537 |
| nhl | NHL | player_points | 2025 | cand_team_pace_trend3_10 | logloss | 0.00280 | -0.00249 | 0.00842 | 0.30902 | 0.52384 | 1.00000 | 1537 |
| nhl | NHL | player_points | 2026 | cand_min_trend3_8 | brier | -0.00038 | -0.00119 | 0.00055 | 0.37403 | 0.59179 | 1.00000 | 2178 |
| nhl | NHL | player_points | 2026 | cand_min_trend3_8 | logloss | -0.00089 | -0.00261 | 0.00110 | 0.34021 | 0.54757 | 1.00000 | 2178 |
| nhl | NHL | player_points | 2026 | cand_team_pace_trend3_10 | brier | -0.00057 | -0.00228 | 0.00088 | 0.50676 | 0.71238 | 1.00000 | 2178 |
| nhl | NHL | player_points | 2026 | cand_team_pace_trend3_10 | logloss | -0.00129 | -0.00486 | 0.00187 | 0.49334 | 0.71238 | 1.00000 | 2178 |
| f3 | F3 | all | 2026 | cand_min_trend3_8 | brier | -0.00001 | -0.00028 | 0.00032 | 0.95312 | 0.98291 | 1.00000 | 21654 |
| f3 | F3 | all | 2026 | cand_min_trend3_8 | logloss | -0.00009 | -0.00086 | 0.00091 | 0.86591 | 0.95255 | 1.00000 | 21654 |
| f3 | F3 | all | 2026 | cand_team_pace_trend3_10 | brier | 0.00014 | -0.00015 | 0.00040 | 0.30319 | 0.52266 | 1.00000 | 21683 |
| f3 | F3 | all | 2026 | cand_team_pace_trend3_10 | logloss | 0.00049 | -0.00035 | 0.00132 | 0.23825 | 0.44383 | 1.00000 | 21683 |

## 8. Frozen evaluator and blind recompute

| eval | n | hit_rate | brier | log_loss | roi_pre_fee | roi_post_fee | ci_lo | ci_hi | p_roi_le0 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| nba/season_wf/mono_gbdt | 30852 | 0.4571 | 0.2388 | 0.6701 | -0.1068 | -0.1405 | -0.1531 | -0.1285 | 1.0000 |
| nhl/season_wf/mono_gbdt | 5317 | 0.4324 | 0.2346 | 0.6611 | -0.1130 | -0.1481 | -0.1865 | -0.1075 | 1.0000 |
| f3/fixed_test/mono_gbdt | 33682 | 0.4960 | 0.1362 | 0.4350 | -0.0524 | -0.0885 | -0.1054 | -0.0672 | 1.0000 |

- `blind_recompute.py` historical: result=PROMOTE_OK, reproduction_ok=1, promotion_edge=PASS, brier_skill_vs_market=0.00880206583799803, n=36169, blocks=[].

- `blind_recompute.py` F3: result=REPRO_OK_NO_EDGE, reproduction_ok=1, promotion_edge=FAIL, brier_skill_vs_market=-0.004243040662722519, n=33682, blocks=[].

## 9. Why it missed and next branches

- The counterargument was largely confirmed: the pre-registered 5-feature monotone residual GBDT does not beat Kalshi mid on Brier/log-loss in the F3 fixed test or historical folds with both cluster-CI uppers below 0 and global BH+Holm significance; residual predictions stay close to mid and the price-aligned placebo is statistically indistinguishable in most cells. The F3 fixed test window has only 14 ET dates (<15), so EDGE is unreachable by construction; in F3 no band beat mid and B1 close on both proper-score point estimates, so no F3 ROI test opened, while historical point-estimate winners opened 9 ROI cells, none gate-passing (all CI lower bounds <=0 and global BH p=1).

- Next branch 1: expand the information set outside public box/schedule features (e.g., real-time line-movement/order-flow and news-timing microstructure built causally from quote_time_log) and demand a residual model beats mid on Brier/log-loss with clustered CIs before any blend/ROI test.

- Next branch 2: rerun the same pre-registered sparse monotone residual GBDT once the Dec-2026 forward tracker reaches >=15 test ET dates with full B1 close coverage and a longer train window, keeping the exact feature list, monotone signs, hyperparameters and placebo frozen.

## 10. Files produced and disk hygiene

- Report `/workspace/master-betting/research/freebuff_runs/fbq928_ml_market_residual_monotone_gbdt_sparse_features.md`; metrics `/workspace/master-betting/research/freebuff_runs/fbq928_ml_market_residual_monotone_gbdt_sparse_features.json`; script `/workspace/master-betting/research/freebuff_runs/fbq928_ml_market_residual_monotone_gbdt_sparse_features.py`; OOS preds CSV kept only if EDGE or DEPLOYABLE FIX -> `preds_csv_kept=False`. Intermediate panels, prediction parquets and temporary Agent37 job outputs were deleted after frozen evaluator/blind recompute; no shared input parquet or existing study report was overwritten; no SQLite opened; no git commit/push.

## 11. Six-line summary

1. Verdict: NO EDGE (EDGE=False, DEPLOYABLE_FIX=False); strongest counterargument first: The pre-registered sparse monotone residual GBDT cannot beat Kalshi mid on proper scores: on the Dec-2026 F3 fixed test its overall dBrier vs mid is 0.00071 and dLogLoss is 0.00244; no band/season cell beats mid on both Brier and log-loss with game- and ET-date-clustered 95% CIs entirely below 0 AND global BH+Holm significance. Parent 912/901 already showed the market mid is at the information frontier on the available public features; the fixed F3 test window has only 14 ET dates (<15 required), so the EDGE date gate is unreachable by construction. The counterargument that a residual model just learns noise is confirmed; every apparent point gain is paired against a price-aligned placebo. 

2. F3 Dec-2026 real Kalshi: train 2026-12-03..2026-12-10, test 2026-12-11..2026-12-27 (14 ET dates <15 required -> F3 INCONCLUSIVE); mono-beats-mid significant cells = 0; mono-beats-B1 significant cells = 2.

3. Historical season WF: mono beats market cells (both cluster CI uppers<0, BH+Holm) = 0 of 62 tested; placebo cells show no systematic gain.

4. ROI cells tested only where proper score beat mid and B1 = 9; gate-passing = 0; global beneficial BH 10, beneficial Holm 3.

5. Feature discovery: 32 WF tests of 2 new prior-only candidates (['cand_min_trend3_8', 'cand_team_pace_trend3_10']); see table for any BH/Holm survivor.

6. Guardrails/hygiene: real Kalshi asks + real-vig consensus only, translated_main_fair=0, ET dates via America/New_York, exact taker fee, no maker claim, no SQLite, no bets/APIs/secrets/live wiring/git commit/push; shared inputs untouched.
