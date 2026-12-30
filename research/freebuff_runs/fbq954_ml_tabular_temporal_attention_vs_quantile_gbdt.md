# FBQ-954: Small tabular neural network over recent player-game sequences versus monotone and quantile GBDT for prop distributions

Research run: 2026-12-29. Research only. Read-only derived files. No SQLite database was opened or changed. No recorder, live model, port, trading API, running process, secrets or git push was touched. All new files are inside `/workspace/master-betting/research/freebuff_runs/`. Heavy MLP/quantile-GBDT walk-forward fits, placebo refits and bootstrap CIs ran in Agent37 Tier 2 cloud sandboxes; local Python built compact panels, ran the global BH/Holm rollup, frozen evaluator/blind recompute and formatted this report.

## 1. Verdict and strongest counterargument

- **Verdict: NO EDGE** (`EDGE=False`, `DEPLOYABLE_FIX=False`); confidence: high against any fee-adjusted ROI edge in the evaluated windows; moderate on proper-score comparisons (historical consensus has no separate B1 close; F3 Design B training folds are short).
- **F3 status: OK** — Dec-2026 F3 NBA prop panel (full multi-date `quote_time_log` joined to `results.jsonl`) has 33081 legs / 19 ET dates; Design B OOS test rows 29314 over 15 ET dates (15+ required); B1 close matched test rows 2186.
- **Strongest counterargument first:** The market mid is already at the information frontier for public player-game sequences: on Dec-2026 F3 Design B OOS the primary MLP sequence model dBrier vs mid is 0.04165 and dLogLoss is 0.14570 (quantile GBDT 0.02339/0.09041; monotone GBDT 0.00077/0.00256); no family cell beats mid on both proper scores with game- and ET-date-clustered 95% CIs entirely below 0 and global BH+Holm significance. Sequence models have limited incremental information over the line and price already; fees and spread make any residual edge non-tradable.
- **Hypothesis check (sequence NN vs quantile GBDT):** the primary sequence MLP beats the quantile GBDT on both Brier and log-loss in one historical cell (player_points 2024-25: dBrier -0.00574, dLogLoss -0.01205, global BH+Holm significant; n=6375), consistent with the hypothesis that fixed-length sequences can beat a quantile GBDT in a single fold. Both models still lose to market mid in that cell and the direction does not replicate in 2025-26 or Dec-2026 F3, so this is not an edge.

## 2. Objective / hypothesis

- **Hypothesis:** public box-score aggregates are largely priced, but sequence information about role transitions may be lost when compressed into rolling means; a small regularized sequence/tabular network should improve lower-tail prop forecasts over a monotone quantile GBDT, without necessarily beating the market.
- **Counterargument tested first:** the market may already price sequence/role information, and fees plus spread may exceed any remaining advantage. Every model cell is paired against a price-matched placebo (mid-decile feature permutation refit) and ROI cells are evaluated only when proper scores beat both mid and B1 close.

## 3. Data, fixed splits and guardrails

- **Historical panel (local scored projection_cache NBA props, read-only):** 67526 main-line real-vig consensus contract rows (books>=2, overround>1.02) across 1254 games / 463 ET dates; by market {'player_points': 18466, 'player_rebounds': 18150, 'player_assists': 14747, 'player_threes': 16163}. `translated_main_fair` rows used = 0; Nov 28-29 fit rows = 0. Universal strictly-prior player-games = 19593 rows.
- **Historical walk-forward:** expanding seasons with zero game overlap: train seasons < 2024 -> test 2024 (2024-25); train seasons < 2025 -> test 2025 (2025-26).
- **Dec-2026 F3 real Kalshi NBA props:** built from full multi-date `research/model_continuous/quote_time_log` joined to `research/forward_tracker/results.jsonl` (series KXNBAPTS/KXNBA3PT/KXNBAAST/KXNBAREB, latest pregame snapshot per ticker-side); full-universe audit None; panel legs 33081 / design-B OOS test rows 29314 over 15 ET dates. Spread<=0.05, ask in [0.05,0.97], outcomes only finalized yes/no (void/DNP excluded). ET dates derived from `game_start_utc` in America/New_York; box-date vs ET verification {'box_games': 256, 'matched': 256, 'date_eq_et_frac': 1.0}.
- **F3 canonical Design B rolling-origin folds (FBQ-911):** train 12-03..06 -> test 12-07..13; train 12-03..13 -> test 12-14..19; train 12-03..19 -> test 12-21..27; each ET date OOS exactly once; models fit only on each fold's earlier training dates. No fit on Nov 28-29, 2026.
- **Guardrails:** real-vig historical consensus or real Kalshi asks only; exact taker fee `ceil(0.07*p*(1-p)*100)/100`; spread<=0.05 (F3); no maker-ROI claim; no same-game product ROI; game- and ET-date-clustered 95% bootstrap CIs; global BH and Holm across every tested cell; no SQLite opened/written.

## 4. Methods

- **Fixed-length sequences (strictly prior games):** for each player and market, K=8 last played games strictly before the prediction date, per game `[stat, activity(minutes/opportunity), starter, mask]`; context `[rest_days, home, stat_m5, stat_m10, act_m5, team_pace5, missing_seq]`. No same-date or future game is used.
- **Primary model (`mlp_seq_k8_h64_e4`):** small tabular neural network, player entity embedding dim 4, one tanh hidden layer 64, softmax over count bins 0..Cmax (points 50, rebounds 30, assists 20, threes 15), Adam lr 3e-3, 100 epochs (90 in F3), weight decay 3e-3, batch 128. Preregistered architecture grid: ['mlp_seq_k8_h64_e4', 'mlp_seq_k5_h32_e4', 'mlp_seq_k8_h32_e4', 'mlp_seq_k8_h64_e0'].
- **Quantile GBDT:** LightGBM `objective=quantile`, 19 taus 0.05..0.95, learning rate 0.05, 150 rounds (120 in F3), num_leaves 15, min_data_in_leaf 30, lambda_l2 5. Quantile crossing is constrained by per-row rearrangement (sorting predicted quantiles across tau); binary probabilities are linearly interpolated from the sorted quantile CDF and clipped [0.01,0.99].
- **Monotone GBDT baseline:** LightGBM binary residual on `init_score=logit(mid)` with 5 preregistered features and monotone constraints `{'f_stat_trend3_10': 1, 'f_stat_vol8': 0, 'f_min_cv5': 0, 'f_rest': 1, 'f_team_totvol5': 0}`.
- **Market-logit anchoring:** for MLP and quantile-GBDT probabilities, final binary probability `p = sigmoid(logit(mid) + beta * clip(logit(p_model)-logit(mid), -4, 4))` with scalar beta in [0,1] fit by 1-D logistic regression on each training fold. Monotone GBDT is anchored directly through its `logit(mid)` offset.
- **Feature discovery (>=2 new causal candidates):** ['cand_stat_trend3_8', 'cand_min_trend3_8', 'cand_starter_swing', 'cand_team_pace_trend3_10'] — trailing 3- vs 8-game stat trend, trailing 3- vs 8-game minutes/opportunity trend, starter-rate swing (last 3 vs last 10), and team pace trend 3 vs 10 games. Each candidate is added to the 5-feature monotone GBDT and WF-tested on historical seasons and F3 folds; all cells enter global BH/Holm.
- **Statistics:** paired Brier/log-loss deltas (candidate - baseline; negative = candidate better) with game- and ET-date-clustered bootstrap 95% CIs and two-sided cluster-t p (`p_value=max(p_game,p_date)`); global BH and Holm across every delta/placebo/ROI/candidate cell; price-matched placebo ROI for every ROI cell.

## 5. Historical NBA walk-forward results

| family_id | metric | estimate | ci_game_lo | ci_date_lo | p_value | q_bh_global | p_holm_global | n |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| hist|player_points|season_2024|mlp|vs_mid|brier | brier | 0.0003 | -0.0002 | -0.0003 | 0.2763 | 0.4333 | 1.0000 | 6375 |
| hist|player_points|season_2024|mlp|vs_mid|logloss | logloss | 0.0006 | -0.0005 | -0.0005 | 0.2802 | 0.4370 | 1.0000 | 6375 |
| hist|player_points|season_2024|qgbdt|vs_mid|brier | brier | 0.0061 | 0.0039 | 0.0039 | 0.0000 | 0.0000 | 0.0000 | 6375 |
| hist|player_points|season_2024|qgbdt|vs_mid|logloss | logloss | 0.0127 | 0.0083 | 0.0082 | 0.0000 | 0.0000 | 0.0000 | 6375 |
| hist|player_points|season_2024|mono|vs_mid|brier | brier | 0.0013 | 0.0004 | 0.0003 | 0.0080 | 0.0226 | 1.0000 | 6375 |
| hist|player_points|season_2024|mono|vs_mid|logloss | logloss | 0.0027 | 0.0008 | 0.0007 | 0.0076 | 0.0216 | 1.0000 | 6375 |
| hist|player_points|season_2025|mlp|vs_mid|brier | brier | -0.0001 | -0.0004 | -0.0005 | 0.6385 | 0.7648 | 1.0000 | 6177 |
| hist|player_points|season_2025|mlp|vs_mid|logloss | logloss | -0.0002 | -0.0007 | -0.0010 | 0.6385 | 0.7648 | 1.0000 | 6177 |
| hist|player_points|season_2025|qgbdt|vs_mid|brier | brier | 0.0019 | 0.0007 | 0.0005 | 0.0087 | 0.0238 | 1.0000 | 6177 |
| hist|player_points|season_2025|qgbdt|vs_mid|logloss | logloss | 0.0039 | 0.0016 | 0.0011 | 0.0080 | 0.0226 | 1.0000 | 6177 |
| hist|player_points|season_2025|mono|vs_mid|brier | brier | 0.0008 | 0.0002 | 0.0000 | 0.0185 | 0.0462 | 1.0000 | 6177 |
| hist|player_points|season_2025|mono|vs_mid|logloss | logloss | 0.0017 | 0.0003 | 0.0001 | 0.0184 | 0.0460 | 1.0000 | 6177 |
| hist|player_rebounds|season_2024|mlp|vs_mid|brier | brier | 0.0088 | 0.0064 | 0.0065 | 0.0000 | 0.0000 | 0.0000 | 6228 |
| hist|player_rebounds|season_2024|mlp|vs_mid|logloss | logloss | 0.0196 | 0.0143 | 0.0148 | 0.0000 | 0.0000 | 0.0000 | 6228 |
| hist|player_rebounds|season_2024|qgbdt|vs_mid|brier | brier | 0.0072 | 0.0053 | 0.0053 | 0.0000 | 0.0000 | 0.0000 | 6228 |
| hist|player_rebounds|season_2024|qgbdt|vs_mid|logloss | logloss | 0.0160 | 0.0121 | 0.0118 | 0.0000 | 0.0000 | 0.0000 | 6228 |
| hist|player_rebounds|season_2024|mono|vs_mid|brier | brier | 0.0010 | 0.0001 | -0.0001 | 0.0624 | 0.1311 | 1.0000 | 6228 |
| hist|player_rebounds|season_2024|mono|vs_mid|logloss | logloss | 0.0020 | 0.0001 | -0.0002 | 0.0620 | 0.1311 | 1.0000 | 6228 |
| hist|player_rebounds|season_2025|mlp|vs_mid|brier | brier | 0.0000 | -0.0004 | -0.0004 | 0.8771 | 0.9344 | 1.0000 | 5916 |
| hist|player_rebounds|season_2025|mlp|vs_mid|logloss | logloss | 0.0001 | -0.0009 | -0.0008 | 0.8873 | 0.9416 | 1.0000 | 5916 |
| hist|player_rebounds|season_2025|qgbdt|vs_mid|brier | brier | 0.0015 | 0.0001 | 0.0002 | 0.0304 | 0.0700 | 1.0000 | 5916 |
| hist|player_rebounds|season_2025|qgbdt|vs_mid|logloss | logloss | 0.0032 | 0.0003 | 0.0005 | 0.0287 | 0.0671 | 1.0000 | 5916 |
| hist|player_rebounds|season_2025|mono|vs_mid|brier | brier | -0.0002 | -0.0010 | -0.0010 | 0.6170 | 0.7648 | 1.0000 | 5916 |
| hist|player_rebounds|season_2025|mono|vs_mid|logloss | logloss | -0.0004 | -0.0019 | -0.0019 | 0.6221 | 0.7648 | 1.0000 | 5916 |
| hist|player_assists|season_2024|mlp|vs_mid|brier | brier | 0.0158 | 0.0124 | 0.0121 | 0.0000 | 0.0000 | 0.0000 | 5355 |
| hist|player_assists|season_2024|mlp|vs_mid|logloss | logloss | 0.0368 | 0.0295 | 0.0287 | 0.0000 | 0.0000 | 0.0000 | 5355 |
| hist|player_assists|season_2024|qgbdt|vs_mid|brier | brier | 0.0070 | 0.0049 | 0.0047 | 0.0000 | 0.0000 | 0.0000 | 5355 |
| hist|player_assists|season_2024|qgbdt|vs_mid|logloss | logloss | 0.0153 | 0.0107 | 0.0105 | 0.0000 | 0.0000 | 0.0000 | 5355 |
| hist|player_assists|season_2024|mono|vs_mid|brier | brier | 0.0007 | -0.0001 | -0.0001 | 0.1050 | 0.2041 | 1.0000 | 5355 |
| hist|player_assists|season_2024|mono|vs_mid|logloss | logloss | 0.0014 | -0.0003 | -0.0002 | 0.1049 | 0.2041 | 1.0000 | 5355 |
| hist|player_assists|season_2025|mlp|vs_mid|brier | brier | -0.0001 | -0.0003 | -0.0003 | 0.4355 | 0.5878 | 1.0000 | 4834 |
| hist|player_assists|season_2025|mlp|vs_mid|logloss | logloss | -0.0002 | -0.0006 | -0.0006 | 0.4283 | 0.5857 | 1.0000 | 4834 |
| hist|player_assists|season_2025|qgbdt|vs_mid|brier | brier | 0.0008 | -0.0003 | -0.0004 | 0.1848 | 0.3209 | 1.0000 | 4834 |
| hist|player_assists|season_2025|qgbdt|vs_mid|logloss | logloss | 0.0017 | -0.0007 | -0.0009 | 0.1880 | 0.3253 | 1.0000 | 4834 |
| hist|player_assists|season_2025|mono|vs_mid|brier | brier | 0.0002 | -0.0006 | -0.0006 | 0.6394 | 0.7648 | 1.0000 | 4834 |
| hist|player_assists|season_2025|mono|vs_mid|logloss | logloss | 0.0003 | -0.0011 | -0.0012 | 0.6604 | 0.7769 | 1.0000 | 4834 |
| hist|player_threes|season_2024|mlp|vs_mid|brier | brier | 0.0260 | 0.0228 | 0.0220 | 0.0000 | 0.0000 | 0.0000 | 5642 |
| hist|player_threes|season_2024|mlp|vs_mid|logloss | logloss | 0.0590 | 0.0515 | 0.0500 | 0.0000 | 0.0000 | 0.0000 | 5642 |
| hist|player_threes|season_2024|qgbdt|vs_mid|brier | brier | 0.0044 | 0.0028 | 0.0029 | 0.0000 | 0.0000 | 0.0000 | 5642 |
| hist|player_threes|season_2024|qgbdt|vs_mid|logloss | logloss | 0.0094 | 0.0059 | 0.0061 | 0.0000 | 0.0000 | 0.0000 | 5642 |
| hist|player_threes|season_2024|mono|vs_mid|brier | brier | 0.0001 | -0.0007 | -0.0007 | 0.7942 | 0.8898 | 1.0000 | 5642 |
| hist|player_threes|season_2024|mono|vs_mid|logloss | logloss | 0.0001 | -0.0016 | -0.0016 | 0.8941 | 0.9468 | 1.0000 | 5642 |
| hist|player_threes|season_2025|mlp|vs_mid|brier | brier | -0.0000 | -0.0002 | -0.0002 | 0.6401 | 0.7648 | 1.0000 | 5108 |
| hist|player_threes|season_2025|mlp|vs_mid|logloss | logloss | -0.0001 | -0.0004 | -0.0005 | 0.6870 | 0.8043 | 1.0000 | 5108 |
| hist|player_threes|season_2025|qgbdt|vs_mid|brier | brier | 0.0004 | -0.0002 | -0.0003 | 0.2757 | 0.4333 | 1.0000 | 5108 |
| hist|player_threes|season_2025|qgbdt|vs_mid|logloss | logloss | 0.0009 | -0.0004 | -0.0007 | 0.2522 | 0.4068 | 1.0000 | 5108 |
| hist|player_threes|season_2025|mono|vs_mid|brier | brier | -0.0002 | -0.0009 | -0.0011 | 0.5909 | 0.7436 | 1.0000 | 5108 |
| hist|player_threes|season_2025|mono|vs_mid|logloss | logloss | -0.0005 | -0.0018 | -0.0023 | 0.5814 | 0.7365 | 1.0000 | 5108 |

### 5.1 Pairwise family comparisons and placebos

| family_id | metric | estimate | ci_game_lo | ci_date_lo | p_value | q_bh_global | p_holm_global | n |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| hist|player_points|season_2024|mlp|vs_placebo|brier | brier | -0.0001 | -0.0009 | -0.0009 | 0.7709 | 0.8682 | 1.0000 | 6375 |
| hist|player_points|season_2024|mlp|placebo_vs_mid|brier | brier | 0.0004 | -0.0001 | -0.0002 | 0.2082 | 0.3522 | 1.0000 | 6375 |
| hist|player_points|season_2024|mlp|vs_placebo|logloss | logloss | -0.0002 | -0.0017 | -0.0017 | 0.7689 | 0.8682 | 1.0000 | 6375 |
| hist|player_points|season_2024|mlp|placebo_vs_mid|logloss | logloss | 0.0009 | -0.0003 | -0.0004 | 0.2097 | 0.3524 | 1.0000 | 6375 |
| hist|player_points|season_2024|qgbdt|vs_placebo|brier | brier | -0.0011 | -0.0022 | -0.0024 | 0.0630 | 0.1318 | 1.0000 | 6375 |
| hist|player_points|season_2024|qgbdt|placebo_vs_mid|brier | brier | 0.0072 | 0.0052 | 0.0050 | 0.0000 | 0.0000 | 0.0000 | 6375 |
| hist|player_points|season_2024|qgbdt|vs_placebo|logloss | logloss | -0.0027 | -0.0050 | -0.0054 | 0.0352 | 0.0796 | 1.0000 | 6375 |
| hist|player_points|season_2024|qgbdt|placebo_vs_mid|logloss | logloss | 0.0154 | 0.0112 | 0.0109 | 0.0000 | 0.0000 | 0.0000 | 6375 |
| hist|player_points|season_2024|mono|vs_placebo|brier | brier | 0.0005 | -0.0007 | -0.0006 | 0.4143 | 0.5696 | 1.0000 | 6375 |
| hist|player_points|season_2024|mono|placebo_vs_mid|brier | brier | 0.0008 | -0.0001 | -0.0001 | 0.0478 | 0.1052 | 1.0000 | 6375 |
| hist|player_points|season_2024|mono|vs_placebo|logloss | logloss | 0.0011 | -0.0013 | -0.0012 | 0.3974 | 0.5551 | 1.0000 | 6375 |
| hist|player_points|season_2024|mono|placebo_vs_mid|logloss | logloss | 0.0016 | -0.0002 | -0.0001 | 0.0489 | 0.1071 | 1.0000 | 6375 |
| hist|player_points|season_2024|mlp_vs_qgbdt|brier | brier | -0.0057 | -0.0072 | -0.0072 | 0.0000 | 0.0000 | 0.0000 | 6375 |
| hist|player_points|season_2024|mlp_vs_qgbdt|logloss | logloss | -0.0121 | -0.0151 | -0.0151 | 0.0000 | 0.0000 | 0.0000 | 6375 |
| hist|player_points|season_2024|qgbdt_vs_mono|brier | brier | 0.0048 | 0.0025 | 0.0025 | 0.0000 | 0.0002 | 0.0136 | 6375 |
| hist|player_points|season_2024|qgbdt_vs_mono|logloss | logloss | 0.0100 | 0.0054 | 0.0054 | 0.0000 | 0.0001 | 0.0100 | 6375 |
| hist|player_points|season_2024|mlp_vs_mono|brier | brier | -0.0010 | -0.0021 | -0.0021 | 0.0846 | 0.1717 | 1.0000 | 6375 |
| hist|player_points|season_2024|mlp_vs_mono|logloss | logloss | -0.0020 | -0.0042 | -0.0044 | 0.0795 | 0.1631 | 1.0000 | 6375 |
| hist|player_points|season_2025|mlp|vs_placebo|brier | brier | -0.0003 | -0.0006 | -0.0006 | 0.0279 | 0.0658 | 1.0000 | 6177 |
| hist|player_points|season_2025|mlp|placebo_vs_mid|brier | brier | 0.0003 | -0.0001 | -0.0001 | 0.1608 | 0.2927 | 1.0000 | 6177 |
| hist|player_points|season_2025|mlp|vs_placebo|logloss | logloss | -0.0007 | -0.0012 | -0.0012 | 0.0280 | 0.0658 | 1.0000 | 6177 |
| hist|player_points|season_2025|mlp|placebo_vs_mid|logloss | logloss | 0.0005 | -0.0001 | -0.0002 | 0.1613 | 0.2927 | 1.0000 | 6177 |
| hist|player_points|season_2025|qgbdt|vs_placebo|brier | brier | -0.0008 | -0.0016 | -0.0016 | 0.0244 | 0.0590 | 1.0000 | 6177 |
| hist|player_points|season_2025|qgbdt|placebo_vs_mid|brier | brier | 0.0027 | 0.0013 | 0.0010 | 0.0009 | 0.0029 | 0.3203 | 6177 |
| hist|player_points|season_2025|qgbdt|vs_placebo|logloss | logloss | -0.0017 | -0.0032 | -0.0032 | 0.0212 | 0.0518 | 1.0000 | 6177 |
| hist|player_points|season_2025|qgbdt|placebo_vs_mid|logloss | logloss | 0.0056 | 0.0027 | 0.0021 | 0.0008 | 0.0026 | 0.2794 | 6177 |
| hist|player_points|season_2025|mono|vs_placebo|brier | brier | 0.0005 | -0.0004 | -0.0004 | 0.3212 | 0.4836 | 1.0000 | 6177 |
| hist|player_points|season_2025|mono|placebo_vs_mid|brier | brier | 0.0004 | -0.0001 | -0.0001 | 0.1382 | 0.2619 | 1.0000 | 6177 |
| hist|player_points|season_2025|mono|vs_placebo|logloss | logloss | 0.0009 | -0.0009 | -0.0008 | 0.3182 | 0.4805 | 1.0000 | 6177 |
| hist|player_points|season_2025|mono|placebo_vs_mid|logloss | logloss | 0.0008 | -0.0002 | -0.0002 | 0.1377 | 0.2618 | 1.0000 | 6177 |
| hist|player_points|season_2025|mlp_vs_qgbdt|brier | brier | -0.0020 | -0.0031 | -0.0029 | 0.0003 | 0.0012 | 0.1184 | 6177 |
| hist|player_points|season_2025|mlp_vs_qgbdt|logloss | logloss | -0.0040 | -0.0064 | -0.0059 | 0.0003 | 0.0011 | 0.1112 | 6177 |
| hist|player_points|season_2025|qgbdt_vs_mono|brier | brier | 0.0010 | -0.0002 | -0.0006 | 0.1734 | 0.3083 | 1.0000 | 6177 |
| hist|player_points|season_2025|qgbdt_vs_mono|logloss | logloss | 0.0021 | -0.0004 | -0.0011 | 0.1628 | 0.2946 | 1.0000 | 6177 |
| hist|player_points|season_2025|mlp_vs_mono|brier | brier | -0.0009 | -0.0017 | -0.0017 | 0.0143 | 0.0369 | 1.0000 | 6177 |
| hist|player_points|season_2025|mlp_vs_mono|logloss | logloss | -0.0019 | -0.0034 | -0.0035 | 0.0142 | 0.0368 | 1.0000 | 6177 |
| hist|player_rebounds|season_2024|mlp|vs_placebo|brier | brier | 0.0074 | 0.0050 | 0.0050 | 0.0000 | 0.0000 | 0.0001 | 6228 |
| hist|player_rebounds|season_2024|mlp|placebo_vs_mid|brier | brier | 0.0014 | 0.0007 | 0.0006 | 0.0009 | 0.0029 | 0.3209 | 6228 |
| hist|player_rebounds|season_2024|mlp|vs_placebo|logloss | logloss | 0.0168 | 0.0117 | 0.0117 | 0.0000 | 0.0000 | 0.0000 | 6228 |
| hist|player_rebounds|season_2024|mlp|placebo_vs_mid|logloss | logloss | 0.0029 | 0.0014 | 0.0012 | 0.0009 | 0.0029 | 0.3209 | 6228 |
| hist|player_rebounds|season_2024|qgbdt|vs_placebo|brier | brier | -0.0012 | -0.0026 | -0.0026 | 0.0935 | 0.1842 | 1.0000 | 6228 |
| hist|player_rebounds|season_2024|qgbdt|placebo_vs_mid|brier | brier | 0.0085 | 0.0063 | 0.0064 | 0.0000 | 0.0000 | 0.0000 | 6228 |
| hist|player_rebounds|season_2024|qgbdt|vs_placebo|logloss | logloss | -0.0029 | -0.0059 | -0.0059 | 0.0728 | 0.1505 | 1.0000 | 6228 |
| hist|player_rebounds|season_2024|qgbdt|placebo_vs_mid|logloss | logloss | 0.0189 | 0.0143 | 0.0143 | 0.0000 | 0.0000 | 0.0000 | 6228 |
| hist|player_rebounds|season_2024|mono|vs_placebo|brier | brier | -0.0002 | -0.0013 | -0.0014 | 0.7283 | 0.8348 | 1.0000 | 6228 |
| hist|player_rebounds|season_2024|mono|placebo_vs_mid|brier | brier | 0.0012 | 0.0005 | 0.0006 | 0.0005 | 0.0019 | 0.2048 | 6228 |
| hist|player_rebounds|season_2024|mono|vs_placebo|logloss | logloss | -0.0004 | -0.0026 | -0.0028 | 0.7322 | 0.8366 | 1.0000 | 6228 |
| hist|player_rebounds|season_2024|mono|placebo_vs_mid|logloss | logloss | 0.0024 | 0.0010 | 0.0012 | 0.0005 | 0.0019 | 0.1997 | 6228 |
| hist|player_rebounds|season_2024|mlp_vs_qgbdt|brier | brier | 0.0015 | -0.0003 | -0.0003 | 0.1298 | 0.2496 | 1.0000 | 6228 |
| hist|player_rebounds|season_2024|mlp_vs_qgbdt|logloss | logloss | 0.0036 | -0.0005 | -0.0006 | 0.0983 | 0.1926 | 1.0000 | 6228 |
| hist|player_rebounds|season_2024|qgbdt_vs_mono|brier | brier | 0.0063 | 0.0042 | 0.0043 | 0.0000 | 0.0000 | 0.0000 | 6228 |
| hist|player_rebounds|season_2024|qgbdt_vs_mono|logloss | logloss | 0.0140 | 0.0095 | 0.0100 | 0.0000 | 0.0000 | 0.0000 | 6228 |
| hist|player_rebounds|season_2024|mlp_vs_mono|brier | brier | 0.0078 | 0.0053 | 0.0055 | 0.0000 | 0.0000 | 0.0000 | 6228 |
| hist|player_rebounds|season_2024|mlp_vs_mono|logloss | logloss | 0.0176 | 0.0123 | 0.0127 | 0.0000 | 0.0000 | 0.0000 | 6228 |
| hist|player_rebounds|season_2025|mlp|vs_placebo|brier | brier | -0.0000 | -0.0005 | -0.0004 | 0.9943 | 0.9969 | 1.0000 | 5916 |
| hist|player_rebounds|season_2025|mlp|placebo_vs_mid|brier | brier | 0.0000 | -0.0001 | -0.0001 | 0.5056 | 0.6669 | 1.0000 | 5916 |
| hist|player_rebounds|season_2025|mlp|vs_placebo|logloss | logloss | -0.0000 | -0.0010 | -0.0009 | 0.9819 | 0.9929 | 1.0000 | 5916 |
| hist|player_rebounds|season_2025|mlp|placebo_vs_mid|logloss | logloss | 0.0001 | -0.0001 | -0.0001 | 0.5005 | 0.6618 | 1.0000 | 5916 |
| hist|player_rebounds|season_2025|qgbdt|vs_placebo|brier | brier | -0.0007 | -0.0016 | -0.0016 | 0.1406 | 0.2655 | 1.0000 | 5916 |
| hist|player_rebounds|season_2025|qgbdt|placebo_vs_mid|brier | brier | 0.0022 | 0.0007 | 0.0009 | 0.0023 | 0.0072 | 0.8133 | 5916 |

### 5.2 Historical ROI cells and feature discovery

| family_id | metric | estimate | p_value | q_bh_global | p_holm_global | n |
| --- | --- | --- | --- | --- | --- | --- |
| hist|player_points|season_2025|mlp|all|model>ask | roi_pct | -3.8755 | 0.7291 | 0.8348 | 1.0000 | 151 |
| hist|player_rebounds|season_2025|mono|all|model>ask | roi_pct | -4.4482 | 0.9641 | 0.9885 | 1.0000 | 1634 |
| hist|player_threes|season_2025|mono|all|model>ask | roi_pct | -3.6622 | 0.9004 | 0.9509 | 1.0000 | 1321 |
| hist|player_points|season_2024|cand_stat_trend3_8|brier | brier | -0.0000 | 0.9889 | 0.9947 | 1.0000 | 6375 |
| hist|player_points|season_2024|cand_stat_trend3_8|logloss | logloss | -0.0000 | 0.9969 | 0.9969 | 1.0000 | 6375 |
| hist|player_points|season_2024|cand_min_trend3_8|brier | brier | -0.0003 | 0.3734 | 0.5374 | 1.0000 | 6375 |
| hist|player_points|season_2024|cand_min_trend3_8|logloss | logloss | -0.0005 | 0.3718 | 0.5373 | 1.0000 | 6375 |
| hist|player_points|season_2024|cand_starter_swing|brier | brier | 0.0000 | 0.9272 | 0.9634 | 1.0000 | 6375 |
| hist|player_points|season_2024|cand_starter_swing|logloss | logloss | 0.0000 | 0.9283 | 0.9634 | 1.0000 | 6375 |
| hist|player_points|season_2024|cand_team_pace_trend3_10|brier | brier | 0.0001 | 0.4854 | 0.6484 | 1.0000 | 6375 |
| hist|player_points|season_2024|cand_team_pace_trend3_10|logloss | logloss | 0.0002 | 0.4869 | 0.6488 | 1.0000 | 6375 |
| hist|player_points|season_2025|cand_stat_trend3_8|brier | brier | 0.0001 | 0.7181 | 0.8314 | 1.0000 | 6177 |
| hist|player_points|season_2025|cand_stat_trend3_8|logloss | logloss | 0.0001 | 0.7268 | 0.8348 | 1.0000 | 6177 |
| hist|player_points|season_2025|cand_min_trend3_8|brier | brier | -0.0004 | 0.0937 | 0.1842 | 1.0000 | 6177 |
| hist|player_points|season_2025|cand_min_trend3_8|logloss | logloss | -0.0008 | 0.0925 | 0.1842 | 1.0000 | 6177 |
| hist|player_points|season_2025|cand_starter_swing|brier | brier | 0.0002 | 0.2561 | 0.4105 | 1.0000 | 6177 |
| hist|player_points|season_2025|cand_starter_swing|logloss | logloss | 0.0004 | 0.2546 | 0.4095 | 1.0000 | 6177 |
| hist|player_points|season_2025|cand_team_pace_trend3_10|brier | brier | -0.0001 | 0.3929 | 0.5533 | 1.0000 | 6177 |
| hist|player_points|season_2025|cand_team_pace_trend3_10|logloss | logloss | -0.0002 | 0.3929 | 0.5533 | 1.0000 | 6177 |
| hist|player_rebounds|season_2024|cand_stat_trend3_8|brier | brier | 0.0000 | 0.9782 | 0.9929 | 1.0000 | 6228 |
| hist|player_rebounds|season_2024|cand_stat_trend3_8|logloss | logloss | 0.0000 | 0.9852 | 0.9929 | 1.0000 | 6228 |
| hist|player_rebounds|season_2024|cand_min_trend3_8|brier | brier | 0.0001 | 0.8169 | 0.8978 | 1.0000 | 6228 |
| hist|player_rebounds|season_2024|cand_min_trend3_8|logloss | logloss | 0.0002 | 0.8233 | 0.9011 | 1.0000 | 6228 |
| hist|player_rebounds|season_2024|cand_starter_swing|brier | brier | 0.0002 | 0.1831 | 0.3191 | 1.0000 | 6228 |
| hist|player_rebounds|season_2024|cand_starter_swing|logloss | logloss | 0.0004 | 0.1758 | 0.3094 | 1.0000 | 6228 |
| hist|player_rebounds|season_2024|cand_team_pace_trend3_10|brier | brier | 0.0000 | 0.9726 | 0.9897 | 1.0000 | 6228 |
| hist|player_rebounds|season_2024|cand_team_pace_trend3_10|logloss | logloss | 0.0000 | 0.9641 | 0.9885 | 1.0000 | 6228 |
| hist|player_rebounds|season_2025|cand_stat_trend3_8|brier | brier | 0.0001 | 0.6260 | 0.7648 | 1.0000 | 5916 |
| hist|player_rebounds|season_2025|cand_stat_trend3_8|logloss | logloss | 0.0002 | 0.6117 | 0.7643 | 1.0000 | 5916 |
| hist|player_rebounds|season_2025|cand_min_trend3_8|brier | brier | 0.0001 | 0.6246 | 0.7648 | 1.0000 | 5916 |
| hist|player_rebounds|season_2025|cand_min_trend3_8|logloss | logloss | 0.0002 | 0.6409 | 0.7648 | 1.0000 | 5916 |
| hist|player_rebounds|season_2025|cand_starter_swing|brier | brier | -0.0000 | 0.6965 | 0.8137 | 1.0000 | 5916 |
| hist|player_rebounds|season_2025|cand_starter_swing|logloss | logloss | -0.0001 | 0.7002 | 0.8161 | 1.0000 | 5916 |
| hist|player_rebounds|season_2025|cand_team_pace_trend3_10|brier | brier | -0.0000 | 0.8105 | 0.8978 | 1.0000 | 5916 |
| hist|player_rebounds|season_2025|cand_team_pace_trend3_10|logloss | logloss | -0.0001 | 0.8049 | 0.8978 | 1.0000 | 5916 |
| hist|player_assists|season_2024|cand_stat_trend3_8|brier | brier | 0.0004 | 0.1641 | 0.2952 | 1.0000 | 5355 |
| hist|player_assists|season_2024|cand_stat_trend3_8|logloss | logloss | 0.0009 | 0.1497 | 0.2776 | 1.0000 | 5355 |
| hist|player_assists|season_2024|cand_min_trend3_8|brier | brier | 0.0003 | 0.3723 | 0.5373 | 1.0000 | 5355 |
| hist|player_assists|season_2024|cand_min_trend3_8|logloss | logloss | 0.0006 | 0.3535 | 0.5166 | 1.0000 | 5355 |
| hist|player_assists|season_2024|cand_starter_swing|brier | brier | 0.0001 | 0.5253 | 0.6860 | 1.0000 | 5355 |
| hist|player_assists|season_2024|cand_starter_swing|logloss | logloss | 0.0002 | 0.5100 | 0.6693 | 1.0000 | 5355 |
| hist|player_assists|season_2024|cand_team_pace_trend3_10|brier | brier | 0.0001 | 0.5768 | 0.7364 | 1.0000 | 5355 |
| hist|player_assists|season_2024|cand_team_pace_trend3_10|logloss | logloss | 0.0002 | 0.5701 | 0.7315 | 1.0000 | 5355 |
| hist|player_assists|season_2025|cand_stat_trend3_8|brier | brier | 0.0001 | 0.7239 | 0.8344 | 1.0000 | 4834 |
| hist|player_assists|season_2025|cand_stat_trend3_8|logloss | logloss | 0.0002 | 0.7145 | 0.8291 | 1.0000 | 4834 |
| hist|player_assists|season_2025|cand_min_trend3_8|brier | brier | 0.0010 | 0.0001 | 0.0003 | 0.0239 | 4834 |
| hist|player_assists|season_2025|cand_min_trend3_8|logloss | logloss | 0.0021 | 0.0001 | 0.0002 | 0.0214 | 4834 |
| hist|player_assists|season_2025|cand_starter_swing|brier | brier | -0.0000 | 0.8155 | 0.8978 | 1.0000 | 4834 |
| hist|player_assists|season_2025|cand_starter_swing|logloss | logloss | -0.0001 | 0.8350 | 0.9053 | 1.0000 | 4834 |
| hist|player_assists|season_2025|cand_team_pace_trend3_10|brier | brier | -0.0002 | 0.1523 | 0.2805 | 1.0000 | 4834 |
| hist|player_assists|season_2025|cand_team_pace_trend3_10|logloss | logloss | -0.0003 | 0.1643 | 0.2952 | 1.0000 | 4834 |
| hist|player_threes|season_2024|cand_stat_trend3_8|brier | brier | -0.0001 | 0.5305 | 0.6892 | 1.0000 | 5642 |
| hist|player_threes|season_2024|cand_stat_trend3_8|logloss | logloss | -0.0002 | 0.5411 | 0.6995 | 1.0000 | 5642 |
| hist|player_threes|season_2024|cand_min_trend3_8|brier | brier | -0.0001 | 0.5584 | 0.7183 | 1.0000 | 5642 |
| hist|player_threes|season_2024|cand_min_trend3_8|logloss | logloss | -0.0002 | 0.6250 | 0.7648 | 1.0000 | 5642 |
| hist|player_threes|season_2024|cand_starter_swing|brier | brier | 0.0001 | 0.5507 | 0.7101 | 1.0000 | 5642 |
| hist|player_threes|season_2024|cand_starter_swing|logloss | logloss | 0.0003 | 0.4934 | 0.6542 | 1.0000 | 5642 |
| hist|player_threes|season_2024|cand_team_pace_trend3_10|brier | brier | -0.0001 | 0.7387 | 0.8421 | 1.0000 | 5642 |
| hist|player_threes|season_2024|cand_team_pace_trend3_10|logloss | logloss | -0.0001 | 0.7204 | 0.8322 | 1.0000 | 5642 |
| hist|player_threes|season_2025|cand_stat_trend3_8|brier | brier | 0.0000 | 0.8156 | 0.8978 | 1.0000 | 5108 |

- Quantile crossing pre-constraint rate (historical mean): 0.7106; post-constraint = 0.0000.

## 6. Dec-2026 F3 Design B real Kalshi results

| family_id | metric | estimate | ci_game_lo | ci_date_lo | p_value | q_bh_global | p_holm_global | n |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| f3|mlp|vs_mid|brier | brier | 0.0416 | 0.0358 | 0.0289 | 0.0000 | 0.0000 | 0.0003 | 27119 |
| f3|mlp|vs_placebo|brier | brier | 0.0014 | -0.0079 | -0.0194 | 0.9159 | 0.9582 | 1.0000 | 27119 |
| f3|mlp|placebo_vs_mid|brier | brier | 0.0402 | 0.0333 | 0.0214 | 0.0002 | 0.0008 | 0.0794 | 27119 |
| f3|mlp|vs_mid|logloss | logloss | 0.1457 | 0.1249 | 0.1037 | 0.0000 | 0.0000 | 0.0000 | 27119 |
| f3|mlp|vs_placebo|logloss | logloss | 0.0195 | -0.0120 | -0.0476 | 0.6415 | 0.7648 | 1.0000 | 27119 |
| f3|mlp|placebo_vs_mid|logloss | logloss | 0.1262 | 0.1034 | 0.0656 | 0.0004 | 0.0015 | 0.1589 | 27119 |
| f3|mlp|vs_b1|brier | brier | 0.0206 | 0.0054 | -0.0003 | 0.0276 | 0.0656 | 1.0000 | 2061 |
| f3|mlp|vs_b1|logloss | logloss | 0.0942 | 0.0547 | 0.0355 | 0.0011 | 0.0036 | 0.3948 | 2061 |
| f3|qgbdt|vs_mid|brier | brier | 0.0234 | 0.0189 | 0.0117 | 0.0049 | 0.0145 | 1.0000 | 27119 |
| f3|qgbdt|vs_placebo|brier | brier | 0.0015 | -0.0008 | -0.0027 | 0.6403 | 0.7648 | 1.0000 | 27119 |
| f3|qgbdt|placebo_vs_mid|brier | brier | 0.0219 | 0.0184 | 0.0139 | 0.0000 | 0.0002 | 0.0136 | 27119 |
| f3|qgbdt|vs_mid|logloss | logloss | 0.0904 | 0.0736 | 0.0503 | 0.0003 | 0.0012 | 0.1239 | 27119 |
| f3|qgbdt|vs_placebo|logloss | logloss | 0.0047 | -0.0027 | -0.0096 | 0.6529 | 0.7731 | 1.0000 | 27119 |
| f3|qgbdt|placebo_vs_mid|logloss | logloss | 0.0857 | 0.0716 | 0.0590 | 0.0000 | 0.0000 | 0.0000 | 27119 |
| f3|qgbdt|vs_b1|brier | brier | -0.0002 | -0.0127 | -0.0110 | 0.9702 | 0.9893 | 1.0000 | 2061 |
| f3|qgbdt|vs_b1|logloss | logloss | 0.0153 | -0.0189 | -0.0159 | 0.3858 | 0.5492 | 1.0000 | 2061 |
| f3|mono|vs_mid|brier | brier | 0.0008 | 0.0002 | 0.0002 | 0.0130 | 0.0341 | 1.0000 | 27119 |
| f3|mono|vs_placebo|brier | brier | 0.0003 | -0.0004 | -0.0001 | 0.3352 | 0.4947 | 1.0000 | 27119 |
| f3|mono|placebo_vs_mid|brier | brier | 0.0005 | 0.0003 | 0.0002 | 0.0003 | 0.0012 | 0.1267 | 27119 |
| f3|mono|vs_mid|logloss | logloss | 0.0026 | 0.0007 | 0.0007 | 0.0120 | 0.0317 | 1.0000 | 27119 |
| f3|mono|vs_placebo|logloss | logloss | 0.0012 | -0.0009 | -0.0001 | 0.2436 | 0.3992 | 1.0000 | 27119 |
| f3|mono|placebo_vs_mid|logloss | logloss | 0.0014 | 0.0007 | 0.0006 | 0.0008 | 0.0028 | 0.2986 | 27119 |
| f3|mono|vs_b1|brier | brier | -0.0185 | -0.0257 | -0.0257 | 0.0000 | 0.0000 | 0.0006 | 2061 |
| f3|mono|vs_b1|logloss | logloss | -0.0418 | -0.0578 | -0.0575 | 0.0000 | 0.0000 | 0.0003 | 2061 |

### 6.1 F3 per fold, per market, bands, variants

| family_id | metric | estimate | ci_game_lo | ci_date_lo | p_value | q_bh_global | p_holm_global | n |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| f3|mlp_vs_qgbdt|brier | brier | 0.0183 | 0.0149 | 0.0149 | 0.0000 | 0.0000 | 0.0000 | 27119 |
| f3|mlp_vs_qgbdt|logloss | logloss | 0.0553 | 0.0433 | 0.0422 | 0.0000 | 0.0000 | 0.0000 | 27119 |
| f3|qgbdt_vs_mono|brier | brier | 0.0226 | 0.0177 | 0.0113 | 0.0069 | 0.0199 | 1.0000 | 27119 |
| f3|qgbdt_vs_mono|logloss | logloss | 0.0879 | 0.0713 | 0.0487 | 0.0005 | 0.0017 | 0.1796 | 27119 |
| f3|mlp_vs_mono|brier | brier | 0.0409 | 0.0347 | 0.0285 | 0.0000 | 0.0000 | 0.0005 | 27119 |
| f3|mlp_vs_mono|logloss | logloss | 0.1431 | 0.1224 | 0.1018 | 0.0000 | 0.0000 | 0.0001 | 27119 |
| f3|mlp_seq_k5_h32_e4|vs_mid|brier | brier | 0.0343 | 0.0289 | 0.0255 | 0.0000 | 0.0000 | 0.0000 | 27119 |
| f3|mlp_seq_k5_h32_e4|vs_mid|logloss | logloss | 0.1144 | 0.0963 | 0.0859 | 0.0000 | 0.0000 | 0.0000 | 27119 |
| f3|mlp_seq_k8_h32_e4|vs_mid|brier | brier | 0.0370 | 0.0315 | 0.0255 | 0.0000 | 0.0000 | 0.0001 | 27119 |
| f3|mlp_seq_k8_h32_e4|vs_mid|logloss | logloss | 0.1252 | 0.1065 | 0.0872 | 0.0000 | 0.0000 | 0.0000 | 27119 |
| f3|mlp_seq_k8_h64_e0|vs_mid|brier | brier | 0.0222 | 0.0178 | 0.0118 | 0.0004 | 0.0015 | 0.1501 | 27119 |
| f3|mlp_seq_k8_h64_e0|vs_mid|logloss | logloss | 0.0695 | 0.0556 | 0.0393 | 0.0001 | 0.0006 | 0.0565 | 27119 |
| f3|fold_1|mlp|vs_mid|brier | brier | 0.0452 | 0.0383 | 0.0421 | 0.0000 | 0.0000 | 0.0000 | 8735 |
| f3|fold_1|mlp|vs_mid|logloss | logloss | 0.1691 | 0.1470 | 0.1604 | 0.0000 | 0.0000 | 0.0000 | 8735 |
| f3|fold_1|qgbdt|vs_mid|brier | brier | 0.0235 | 0.0187 | 0.0193 | 0.0000 | 0.0000 | 0.0000 | 8735 |
| f3|fold_1|qgbdt|vs_mid|logloss | logloss | 0.1078 | 0.0886 | 0.0860 | 0.0000 | 0.0000 | 0.0000 | 8735 |
| f3|fold_1|mono|vs_mid|brier | brier | 0.0019 | 0.0005 | 0.0006 | 0.0192 | 0.0476 | 1.0000 | 8735 |
| f3|fold_1|mono|vs_mid|logloss | logloss | 0.0065 | 0.0019 | 0.0031 | 0.0152 | 0.0389 | 1.0000 | 8735 |
| f3|fold_2|mlp|vs_mid|brier | brier | 0.0356 | 0.0275 | 0.0284 | 0.0000 | 0.0000 | 0.0000 | 6323 |
| f3|fold_2|mlp|vs_mid|logloss | logloss | 0.1221 | 0.0972 | 0.0911 | 0.0000 | 0.0000 | 0.0000 | 6323 |
| f3|fold_2|qgbdt|vs_mid|brier | brier | 0.0148 | 0.0114 | 0.0130 | 0.0000 | 0.0000 | 0.0000 | 6323 |
| f3|fold_2|qgbdt|vs_mid|logloss | logloss | 0.0646 | 0.0497 | 0.0566 | 0.0000 | 0.0000 | 0.0000 | 6323 |
| f3|fold_2|mono|vs_mid|brier | brier | -0.0001 | -0.0010 | -0.0005 | 0.9016 | 0.9509 | 1.0000 | 6323 |
| f3|fold_2|mono|vs_mid|logloss | logloss | -0.0002 | -0.0027 | -0.0008 | 0.9054 | 0.9510 | 1.0000 | 6323 |
| f3|fold_3|mlp|vs_mid|brier | brier | 0.0423 | 0.0307 | 0.0201 | 0.0303 | 0.0700 | 1.0000 | 12061 |
| f3|fold_3|mlp|vs_mid|logloss | logloss | 0.1412 | 0.1027 | 0.0688 | 0.0237 | 0.0576 | 1.0000 | 12061 |
| f3|fold_3|qgbdt|vs_mid|brier | brier | 0.0278 | 0.0169 | 0.0061 | 0.1480 | 0.2754 | 1.0000 | 12061 |
| f3|fold_3|qgbdt|vs_mid|logloss | logloss | 0.0913 | 0.0548 | 0.0215 | 0.1143 | 0.2213 | 1.0000 | 12061 |
| f3|fold_3|mono|vs_mid|brier | brier | 0.0004 | -0.0000 | -0.0001 | 0.1744 | 0.3086 | 1.0000 | 12061 |
| f3|fold_3|mono|vs_mid|logloss | logloss | 0.0011 | -0.0000 | -0.0004 | 0.1463 | 0.2732 | 1.0000 | 12061 |
| f3|player_points|mlp|vs_mid|brier | brier | 0.0299 | 0.0228 | 0.0172 | 0.0001 | 0.0002 | 0.0210 | 7332 |
| f3|player_points|mlp|vs_mid|logloss | logloss | 0.0859 | 0.0655 | 0.0512 | 0.0000 | 0.0001 | 0.0063 | 7332 |
| f3|player_points|qgbdt|vs_mid|brier | brier | 0.0191 | 0.0136 | 0.0090 | 0.0093 | 0.0254 | 1.0000 | 7332 |
| f3|player_points|qgbdt|vs_mid|logloss | logloss | 0.0671 | 0.0471 | 0.0331 | 0.0029 | 0.0089 | 1.0000 | 7332 |
| f3|player_points|mono|vs_mid|brier | brier | 0.0007 | -0.0004 | -0.0002 | 0.2416 | 0.3971 | 1.0000 | 7332 |
| f3|player_points|mono|vs_mid|logloss | logloss | 0.0023 | -0.0010 | -0.0003 | 0.1703 | 0.3049 | 1.0000 | 7332 |
| f3|player_rebounds|mlp|vs_mid|brier | brier | 0.0466 | 0.0369 | 0.0288 | 0.0004 | 0.0015 | 0.1532 | 7592 |
| f3|player_rebounds|mlp|vs_mid|logloss | logloss | 0.1647 | 0.1294 | 0.1026 | 0.0003 | 0.0011 | 0.1119 | 7592 |
| f3|player_rebounds|qgbdt|vs_mid|brier | brier | 0.0281 | 0.0205 | 0.0130 | 0.0180 | 0.0454 | 1.0000 | 7592 |
| f3|player_rebounds|qgbdt|vs_mid|logloss | logloss | 0.1107 | 0.0858 | 0.0606 | 0.0022 | 0.0069 | 0.7809 | 7592 |
| f3|player_rebounds|mono|vs_mid|brier | brier | 0.0016 | 0.0005 | 0.0004 | 0.0198 | 0.0489 | 1.0000 | 7592 |
| f3|player_rebounds|mono|vs_mid|logloss | logloss | 0.0049 | 0.0017 | 0.0012 | 0.0277 | 0.0656 | 1.0000 | 7592 |
| f3|player_assists|mlp|vs_mid|brier | brier | 0.0457 | 0.0354 | 0.0277 | 0.0001 | 0.0002 | 0.0212 | 5198 |
| f3|player_assists|mlp|vs_mid|logloss | logloss | 0.1570 | 0.1229 | 0.0930 | 0.0000 | 0.0002 | 0.0199 | 5198 |
| f3|player_assists|qgbdt|vs_mid|brier | brier | 0.0287 | 0.0213 | 0.0133 | 0.0032 | 0.0096 | 1.0000 | 5198 |
| f3|player_assists|qgbdt|vs_mid|logloss | logloss | 0.1044 | 0.0793 | 0.0517 | 0.0007 | 0.0024 | 0.2611 | 5198 |
| f3|player_assists|mono|vs_mid|brier | brier | 0.0003 | -0.0009 | -0.0003 | 0.6329 | 0.7648 | 1.0000 | 5198 |
| f3|player_assists|mono|vs_mid|logloss | logloss | 0.0008 | -0.0027 | -0.0014 | 0.6527 | 0.7731 | 1.0000 | 5198 |
| f3|player_threes|mlp|vs_mid|brier | brier | 0.0455 | 0.0389 | 0.0376 | 0.0000 | 0.0000 | 0.0000 | 6997 |
| f3|player_threes|mlp|vs_mid|logloss | logloss | 0.1794 | 0.1521 | 0.1492 | 0.0000 | 0.0000 | 0.0000 | 6997 |
| f3|player_threes|qgbdt|vs_mid|brier | brier | 0.0189 | 0.0130 | 0.0095 | 0.0004 | 0.0013 | 0.1345 | 6997 |
| f3|player_threes|qgbdt|vs_mid|logloss | logloss | 0.0824 | 0.0616 | 0.0447 | 0.0000 | 0.0001 | 0.0044 | 6997 |
| f3|player_threes|mono|vs_mid|brier | brier | 0.0004 | -0.0007 | -0.0002 | 0.4240 | 0.5814 | 1.0000 | 6997 |
| f3|player_threes|mono|vs_mid|logloss | logloss | 0.0016 | -0.0015 | 0.0003 | 0.2515 | 0.4068 | 1.0000 | 6997 |

### 6.2 F3 bands

| family_id | metric | estimate | ci_game_lo | ci_date_lo | p_value | q_bh_global | p_holm_global | n |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| f3|0.00-0.15|mlp|vs_mid|brier | brier | 0.0251 | 0.0198 | 0.0144 | 0.0029 | 0.0089 | 1.0000 | 5237 |
| f3|0.00-0.15|mlp|vs_mid|logloss | logloss | 0.0818 | 0.0664 | 0.0509 | 0.0003 | 0.0012 | 0.1170 | 5237 |
| f3|0.00-0.15|qgbdt|vs_mid|brier | brier | 0.0144 | 0.0104 | 0.0046 | 0.0700 | 0.1458 | 1.0000 | 5237 |
| f3|0.00-0.15|qgbdt|vs_mid|logloss | logloss | 0.0604 | 0.0455 | 0.0283 | 0.0043 | 0.0127 | 1.0000 | 5237 |
| f3|0.15-0.30|mlp|vs_mid|brier | brier | 0.0469 | 0.0401 | 0.0342 | 0.0000 | 0.0000 | 0.0000 | 6491 |
| f3|0.15-0.30|mlp|vs_mid|logloss | logloss | 0.1631 | 0.1389 | 0.1192 | 0.0000 | 0.0000 | 0.0000 | 6491 |
| f3|0.15-0.30|qgbdt|vs_mid|brier | brier | 0.0272 | 0.0221 | 0.0147 | 0.0011 | 0.0037 | 0.4048 | 6491 |
| f3|0.15-0.30|qgbdt|vs_mid|logloss | logloss | 0.1030 | 0.0852 | 0.0608 | 0.0000 | 0.0002 | 0.0183 | 6491 |
| f3|0.30-0.45|mlp|vs_mid|brier | brier | 0.0675 | 0.0541 | 0.0487 | 0.0000 | 0.0000 | 0.0000 | 1851 |
| f3|0.30-0.45|mlp|vs_mid|logloss | logloss | 0.2569 | 0.2042 | 0.1761 | 0.0000 | 0.0000 | 0.0000 | 1851 |
| f3|0.30-0.45|qgbdt|vs_mid|brier | brier | 0.0319 | 0.0237 | 0.0176 | 0.0005 | 0.0017 | 0.1787 | 1851 |
| f3|0.30-0.45|qgbdt|vs_mid|logloss | logloss | 0.1179 | 0.0867 | 0.0612 | 0.0009 | 0.0029 | 0.3200 | 1851 |
| f3|0.45-0.60|mlp|vs_mid|brier | brier | 0.0941 | 0.0509 | 0.0371 | 0.0050 | 0.0147 | 1.0000 | 313 |
| f3|0.45-0.60|mlp|vs_mid|logloss | logloss | 0.3346 | 0.1782 | 0.1230 | 0.0056 | 0.0162 | 1.0000 | 313 |
| f3|0.45-0.60|qgbdt|vs_mid|brier | brier | 0.0794 | 0.0415 | 0.0360 | 0.0073 | 0.0209 | 1.0000 | 313 |
| f3|0.45-0.60|qgbdt|vs_mid|logloss | logloss | 0.2683 | 0.1392 | 0.1059 | 0.0142 | 0.0368 | 1.0000 | 313 |
| f3|0.60-0.75|mlp|vs_mid|brier | brier | 0.0604 | 0.0496 | 0.0464 | 0.0000 | 0.0000 | 0.0000 | 2548 |
| f3|0.60-0.75|mlp|vs_mid|logloss | logloss | 0.2270 | 0.1827 | 0.1690 | 0.0000 | 0.0000 | 0.0000 | 2548 |
| f3|0.60-0.75|qgbdt|vs_mid|brier | brier | 0.0299 | 0.0220 | 0.0187 | 0.0001 | 0.0006 | 0.0563 | 2548 |
| f3|0.60-0.75|qgbdt|vs_mid|logloss | logloss | 0.1067 | 0.0789 | 0.0613 | 0.0002 | 0.0008 | 0.0737 | 2548 |
| f3|0.75-0.90|mlp|vs_mid|brier | brier | 0.0433 | 0.0364 | 0.0301 | 0.0000 | 0.0000 | 0.0001 | 6764 |
| f3|0.75-0.90|mlp|vs_mid|logloss | logloss | 0.1507 | 0.1263 | 0.1081 | 0.0000 | 0.0000 | 0.0000 | 6764 |
| f3|0.75-0.90|qgbdt|vs_mid|brier | brier | 0.0245 | 0.0193 | 0.0121 | 0.0026 | 0.0082 | 0.9324 | 6764 |
| f3|0.75-0.90|qgbdt|vs_mid|logloss | logloss | 0.0982 | 0.0802 | 0.0561 | 0.0001 | 0.0005 | 0.0504 | 6764 |
| f3|0.90-1.00|mlp|vs_mid|brier | brier | 0.0235 | 0.0179 | 0.0117 | 0.0096 | 0.0257 | 1.0000 | 3915 |
| f3|0.90-1.00|mlp|vs_mid|logloss | logloss | 0.0731 | 0.0568 | 0.0412 | 0.0016 | 0.0053 | 0.5931 | 3915 |
| f3|0.90-1.00|qgbdt|vs_mid|brier | brier | 0.0144 | 0.0096 | 0.0047 | 0.0711 | 0.1476 | 1.0000 | 3915 |
| f3|0.90-1.00|qgbdt|vs_mid|logloss | logloss | 0.0585 | 0.0434 | 0.0291 | 0.0027 | 0.0083 | 0.9433 | 3915 |

### 6.3 F3 ROI cells and feature discovery

| family_id | metric | estimate | p_value | q_bh_global | p_holm_global | n | dates |
| --- | --- | --- | --- | --- | --- | --- | --- |
| f3|fold_1|cand_stat_trend3_8|brier | brier | -0.0008 | 0.1713 | 0.3056 | 1.0000 | 8735 | 6 |
| f3|fold_1|cand_stat_trend3_8|logloss | logloss | -0.0023 | 0.2094 | 0.3524 | 1.0000 | 8735 | 6 |
| f3|fold_1|cand_min_trend3_8|brier | brier | -0.0002 | 0.8082 | 0.8978 | 1.0000 | 8735 | 6 |
| f3|fold_1|cand_min_trend3_8|logloss | logloss | -0.0010 | 0.5858 | 0.7390 | 1.0000 | 8735 | 6 |
| f3|fold_1|cand_starter_swing|brier | brier | -0.0010 | 0.0075 | 0.0214 | 1.0000 | 8735 | 6 |
| f3|fold_1|cand_starter_swing|logloss | logloss | -0.0027 | 0.0146 | 0.0376 | 1.0000 | 8735 | 6 |
| f3|fold_1|cand_team_pace_trend3_10|brier | brier | 0.0003 | 0.3222 | 0.4838 | 1.0000 | 8735 | 6 |
| f3|fold_1|cand_team_pace_trend3_10|logloss | logloss | 0.0010 | 0.2825 | 0.4394 | 1.0000 | 8735 | 6 |
| f3|fold_2|cand_stat_trend3_8|brier | brier | 0.0005 | 0.0298 | 0.0694 | 1.0000 | 6323 | 3 |
| f3|fold_2|cand_stat_trend3_8|logloss | logloss | 0.0017 | 0.0273 | 0.0651 | 1.0000 | 6323 | 3 |
| f3|fold_2|cand_min_trend3_8|brier | brier | 0.0003 | 0.4090 | 0.5651 | 1.0000 | 6323 | 3 |
| f3|fold_2|cand_min_trend3_8|logloss | logloss | 0.0009 | 0.3819 | 0.5452 | 1.0000 | 6323 | 3 |
| f3|fold_2|cand_starter_swing|brier | brier | 0.0004 | 0.4028 | 0.5611 | 1.0000 | 6323 | 3 |
| f3|fold_2|cand_starter_swing|logloss | logloss | 0.0015 | 0.2725 | 0.4315 | 1.0000 | 6323 | 3 |
| f3|fold_2|cand_team_pace_trend3_10|brier | brier | 0.0004 | 0.0754 | 0.1553 | 1.0000 | 6323 | 3 |
| f3|fold_2|cand_team_pace_trend3_10|logloss | logloss | 0.0014 | 0.0421 | 0.0937 | 1.0000 | 6323 | 3 |
| f3|fold_3|cand_stat_trend3_8|brier | brier | -0.0000 | 0.8588 | 0.9187 | 1.0000 | 12061 | 6 |
| f3|fold_3|cand_stat_trend3_8|logloss | logloss | -0.0000 | 0.9600 | 0.9884 | 1.0000 | 12061 | 6 |
| f3|fold_3|cand_min_trend3_8|brier | brier | -0.0001 | 0.4481 | 0.6033 | 1.0000 | 12061 | 6 |
| f3|fold_3|cand_min_trend3_8|logloss | logloss | -0.0003 | 0.6302 | 0.7648 | 1.0000 | 12061 | 6 |
| f3|fold_3|cand_starter_swing|brier | brier | -0.0001 | 0.6469 | 0.7694 | 1.0000 | 12061 | 6 |
| f3|fold_3|cand_starter_swing|logloss | logloss | -0.0004 | 0.5180 | 0.6781 | 1.0000 | 12061 | 6 |
| f3|fold_3|cand_team_pace_trend3_10|brier | brier | 0.0002 | 0.2770 | 0.4333 | 1.0000 | 12061 | 6 |
| f3|fold_3|cand_team_pace_trend3_10|logloss | logloss | 0.0004 | 0.3259 | 0.4851 | 1.0000 | 12061 | 6 |

- Quantile crossing pre-constraint rate (F3 mean): 0.9081; post-constraint = 0.0000.

## 7. Multiplicity, frozen evaluation and limitations

- **Formal ledger:** 521 tests; global BH q<=0.05: 211 (beneficial 14); Holm <=0.05: 124 (beneficial 4). Gate-passing ROI cells: 0.
- **Frozen evaluator / blind recompute:** see `fbq954_work/frozen_eval_summary.json` and `fbq954_work/blind_recompute_summary.json` (run by the frozen stage; canonical `frozen_evaluator.py` and `blind_recompute.py`).
- **Limitations:** historical real-vig consensus has no separate B1 close or bid/ask spread; historical sequences use scored player-game opportunity as the activity proxy; F3 training folds are short (4-13 ET dates) and F3 features are missing for ~11% of legs (imputed); no maker-ROI claim is made; Kalshi mid/fees/spread may make any residual edge non-tradable.
- **Next branches:** (i) Obtain longer real-vig multi-season player minutes/role transition panels (full player box history + injury/rotation feeds) to give sequence networks enough signal beyond recent stat means. (ii) Pair sequence distribution models with executable live Kalshi/other prop quotes over a full season (>=50 bets, >=15 ET dates) and a fill-conditional maker simulation before any ROI claim.

## 8. Artifacts and guardrails

- Report: `research/freebuff_runs/fbq954_ml_tabular_temporal_attention_vs_quantile_gbdt.md`; metrics: `research/freebuff_runs/fbq954_ml_tabular_temporal_attention_vs_quantile_gbdt.json`; script: `research/freebuff_runs/fbq954_ml_tabular_temporal_attention_vs_quantile_gbdt.py`; preregistration: `research/freebuff_runs/fbq954_preregistration.json`. OOS predictions CSV kept: `False` (kept only for EDGE or DEPLOYABLE FIX). Intermediate raw prediction/panel dumps were deleted after frozen evaluation.
- Guardrails verified: `translated_main_fair` rows used = 0; real-vig consensus / real Kalshi asks; exact ceil fee; ET slate-date joins; full multi-date F3 coverage; no maker claim; no SQLite opened or written; no bets/APIs/secrets/live edits; no tracked report overwritten; no git commit or push.

