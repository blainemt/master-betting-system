# FBQ-630: Exact Arithmetic Containment #2: NFL QB Passing Yards >= WR1 Receiving Yards & QB Pass-TDs >= WR1 Rec-TDs Joint PMF vs Kalshi RFQ

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False; generated 2026-12-26T03:51:45.069620+00:00)

## Executive summary
- **Exact decomposition:** discrete Dirichlet-Gamma Gamma-Poisson (NB2) model with causal means and IID shares; discrete FFT convolution of WR1 and other-receivers PMFs matches analytic NB total PMF (n checked=200, max_abs_diff=+0.000000).
- **Historical panel 2020-2025:** rows=3160, games=1598, dates_et=329, seasons={2020: 467, 2021: 533, 2022: 538, 2023: 540, 2024: 540, 2025: 542}; WR1 modal real-vig book matches n=1095 (2023-25 only; 2020-22 have no book odds in allowed local inputs).
- **Containment arithmetic audit:** QB1 pass yds < WR1 rec yds rate=+0.0222; QB pass TD < WR rec TD rate=+0.0111; joint violation=+0.0259 (rare backup/trick passers).
- **Formal F1/F2 tests:** n=92; BH<=0.05=7, Holm<=0.05=4, both-metric+CI+BH passes=7; matched F1&F2 prob passes per cell: {"wr_rec_yds_modal_oo": [], "qb_wr_yds_pair_oo": [], "qb_wr_td_pair_oo": []}.
- **F3 Dec-2026 audit:** quote_time_log global rows=3,003,686 tickers=66,105 et_dates=24 (15+ global gate=True); NFL player-prop quote rows=0; results.jsonl NFL rows=0; derived kalshi_2026 props rows=2010 games=16 et_dates=5 (settled non-null actuals=0); F3 NFL-prop 15+ ET-date gate=False.
- **F3 derived pricing diagnostic:** panel rows=1763 across 5 ET dates / 16 games; mean model joint p=+0.2254 vs mean Kalshi mid pair=+0.1896 vs mean H29-1.0854 combo ask=+0.2204; positive-EV rows before settled outcomes=920.
- **F3 settled diagnostic (HOU-PHI only):** n=225 rows / 1 games / 1 ET dates; hit=+0.0000; model Brier=+0.03422 vs mid Brier=+0.03436; taker ROI post-fee=-100.00%; NOT gate-eligible (1 game, 1 date).
- **Gate:** B1_market_close available only for WR leg (real-vig modal reception yards); Kalshi mid and QB pass-yards/pass-TD/rec-TD real-vig closes absent; F3 15+ ET-date NFL-prop real asks absent; shadow_sim NFL rows=0. Consequently EDGE=False, DEPLOYABLE_FIX=False.

## Data & fixed split
- Historical: `data/raw/nfl_week_2020.csv` through `data/raw/nfl_week_2025.csv` REG weekly player stats; `data/raw/nfl_games.csv` REG schedule/close context (gameday ET game date; no raw UTC [:10] slicing); strictly causal prior EWM5 features per player/team computed with shift-before-EWM; current-game QB1 chosen by prior EWM pass attempts and WR1 by prior EWM targets among current-game players; minimum 1 prior game.
- Real-vig odds: `research/nfl_specialist/ns9_cos028/fs_nfl_contracts_features_clean.parquet` source `book_2023_2025`, market `player_reception_yds`, `modal=TRUE`, `market_p` consensus main; no `translated_main_fair` rows in source (used=0); 2020-2022 have no book odds rows.
- Expanding walk-forward (zero gid overlap): F1 train 2020-2023 -> test 2024; F2 train 2020-2024 -> test 2025. Nov 28-29 excluded (none in NFL historical panel).
- F3: `research/model_continuous/quote_time_log/log/*.parquet` + `research/forward_tracker/results.jsonl` audited read-only; derived 2026 Kalshi prop rows from clean parquet with `start_utc` UTC -> America/New_York ET `slate_date`; spread<=0.05, 0<bid<ask<1; H29 1.0854 RFQ cut; exact ceil taker fee; DNP excluded by construction (rows only from players with market quotes).

## Containment decomposition & exact PMF
- Model: T = QB passing yards ~ NB2(rT,p), Dirichlet-Gamma share S~Beta(rW,rO) with rW+rO=rT => W~NB2(rW,p), O~NB2(rO,p), independent, T=W+O. Exact joint formula: P(T>Lq, W>Lw)=sum_{w>Lw} P(W=w) P(O>=max(0,Lq-w)). Same for pass-TD/wr-rec-TD counts.
- FFT certificate: `{"n_checked": 200, "max_abs_pmf_diff": 1.9081958235744878e-17, "max_abs_sum_diff": 1.3322676295501878e-15, "max_abs_pmf_diff_joint": null, "exact_joint_vs_fft_convolution_note": "Dirichlet-Gamma Gamma-Poisson: W~NB(rW,p), O~NB(rO,p) independent, rW+rO=rT => W+O~NB(rT,p); discrete FFT convolution of W and O PMFs matches analytic NB total PMF."}`
- QB causal threshold `qb_line_causal = round5(qb_prior_py_ewm5)` (flagged causal proxy; no historical real-vig QB pass-yards close exists locally). WR threshold is the real-vig modal main line.

## Walk-forward F1/F2 results
| fold | cell | n | games | dates | hit | base Brier | variant Brier |
|---|---|---|---|---|---|---|---|
| F1 | wr_rec_yds_modal_oo | 373 | 193 | 51 | +0.5228 | +0.24926 | {"CONT_FFT_BASE": "+0.28307", "CONT_FFT_CREATIVE": "+0.27994"} |
| F1 | qb_wr_yds_pair_oo | 373 | 193 | 51 | +0.3378 | n/a | {"CONT_FFT_BASE": "+0.22439", "CONT_FFT_CREATIVE": "+0.22518"} |
| F1 | qb_wr_td_pair_oo | 540 | 272 | 58 | +0.3167 | n/a | {"CONT_FFT_BASE": "+0.21123", "CONT_FFT_CREATIVE": "+0.21328"} |
| F2 | wr_rec_yds_modal_oo | 383 | 194 | 48 | +0.4360 | +0.24972 | {"CONT_FFT_BASE": "+0.25378", "CONT_FFT_CREATIVE": "+0.25272"} |
| F2 | qb_wr_yds_pair_oo | 383 | 194 | 48 | +0.3029 | n/a | {"CONT_FFT_BASE": "+0.20480", "CONT_FFT_CREATIVE": "+0.20564"} |
| F2 | qb_wr_td_pair_oo | 542 | 272 | 57 | +0.3081 | n/a | {"CONT_FFT_BASE": "+0.20859", "CONT_FFT_CREATIVE": "+0.21012"} |


### Formal tests (all folded into BH/Holm multiplicity)
| fold | cell | variant | baseline | metric | n | delta (model-base) | CI gid | CI date | p | q_bh | pass |
|---|---|---|---|---|---|---|---|---|---|---|---|
| F1 | creative_wr_modal | opp_wr_funnel_prior | B1_MARKET_CLOSE | brier | 373 | +0.00947 | [+0.0039, +0.0153] | [+0.0048, +0.0147] | +0.9995 | +1.0000 | False |
| F1 | creative_wr_modal | opp_wr_funnel_prior | B1_MARKET_CLOSE | logloss | 373 | +0.01923 | [+0.0079, +0.0310] | [+0.0096, +0.0297] | +0.9995 | +1.0000 | False |
| F1 | creative_wr_modal | pbp_qb_deep_rate_prior | B1_MARKET_CLOSE | brier | 373 | +0.00356 | [-0.0002, +0.0074] | [+0.0003, +0.0071] | +0.9680 | +1.0000 | False |
| F1 | creative_wr_modal | pbp_qb_deep_rate_prior | B1_MARKET_CLOSE | logloss | 373 | +0.00730 | [-0.0004, +0.0153] | [+0.0007, +0.0146] | +0.9695 | +1.0000 | False |
| F1 | creative_wr_modal | pbp_team_trail_pass_rate_prior | B1_MARKET_CLOSE | brier | 373 | +0.00058 | [-0.0011, +0.0022] | [-0.0011, +0.0024] | +0.7621 | +0.9683 | False |
| F1 | creative_wr_modal | pbp_team_trail_pass_rate_prior | B1_MARKET_CLOSE | logloss | 373 | +0.00116 | [-0.0022, +0.0044] | [-0.0022, +0.0048] | +0.7621 | +0.9683 | False |
| F1 | creative_wr_modal | pbp_wr_rz_tgt_ewm5_prior | B1_MARKET_CLOSE | brier | 373 | -0.00001 | [-0.0000, +0.0000] | [-0.0000, +0.0000] | +0.3593 | +0.6887 | False |
| F1 | creative_wr_modal | pbp_wr_rz_tgt_ewm5_prior | B1_MARKET_CLOSE | logloss | 373 | -0.00001 | [-0.0001, +0.0001] | [-0.0001, +0.0001] | +0.3588 | +0.6887 | False |
| F1 | creative_wr_modal | qb_adot_prior | B1_MARKET_CLOSE | brier | 373 | +0.00285 | [+0.0004, +0.0054] | [+0.0006, +0.0050] | +0.9890 | +1.0000 | False |
| F1 | creative_wr_modal | qb_adot_prior | B1_MARKET_CLOSE | logloss | 373 | +0.00574 | [+0.0008, +0.0109] | [+0.0012, +0.0102] | +0.9895 | +1.0000 | False |
| F1 | creative_wr_modal | qb_deep_rate_prior | B1_MARKET_CLOSE | brier | 373 | -0.00086 | [-0.0022, +0.0005] | [-0.0024, +0.0005] | +0.1049 | +0.2926 | False |
| F1 | creative_wr_modal | qb_deep_rate_prior | B1_MARKET_CLOSE | logloss | 373 | -0.00172 | [-0.0043, +0.0010] | [-0.0048, +0.0011] | +0.1049 | +0.2926 | False |
| F1 | creative_wr_modal | qb_rush_share_prior | B1_MARKET_CLOSE | brier | 373 | +0.00129 | [-0.0012, +0.0039] | [-0.0015, +0.0043] | +0.8416 | +0.9683 | False |
| F1 | creative_wr_modal | qb_rush_share_prior | B1_MARKET_CLOSE | logloss | 373 | +0.00261 | [-0.0025, +0.0079] | [-0.0030, +0.0087] | +0.8426 | +0.9683 | False |
| F1 | creative_wr_modal | wr_adot_prior | B1_MARKET_CLOSE | brier | 373 | +0.00061 | [-0.0005, +0.0018] | [-0.0006, +0.0019] | +0.8491 | +0.9683 | False |
| F1 | creative_wr_modal | wr_adot_prior | B1_MARKET_CLOSE | logloss | 373 | +0.00123 | [-0.0011, +0.0036] | [-0.0011, +0.0039] | +0.8491 | +0.9683 | False |
| F1 | creative_wr_modal | wr_share_of_qb_yds_prior | B1_MARKET_CLOSE | brier | 373 | -0.00069 | [-0.0021, +0.0006] | [-0.0019, +0.0005] | +0.1574 | +0.3811 | False |
| F1 | creative_wr_modal | wr_share_of_qb_yds_prior | B1_MARKET_CLOSE | logloss | 373 | -0.00143 | [-0.0042, +0.0011] | [-0.0040, +0.0009] | +0.1524 | +0.3790 | False |
| F1 | creative_wr_modal | wr_target_share_vol_prior | B1_MARKET_CLOSE | brier | 373 | +0.00055 | [-0.0006, +0.0018] | [-0.0005, +0.0016] | +0.8141 | +0.9683 | False |
| F1 | creative_wr_modal | wr_target_share_vol_prior | B1_MARKET_CLOSE | logloss | 373 | +0.00111 | [-0.0012, +0.0035] | [-0.0011, +0.0033] | +0.8161 | +0.9683 | False |
| F1 | creative_wr_modal | wr_yac_per_rec_prior | B1_MARKET_CLOSE | brier | 373 | +0.00269 | [-0.0038, +0.0088] | [-0.0046, +0.0090] | +0.7926 | +0.9683 | False |
| F1 | creative_wr_modal | wr_yac_per_rec_prior | B1_MARKET_CLOSE | logloss | 373 | +0.00555 | [-0.0078, +0.0181] | [-0.0093, +0.0185] | +0.7961 | +0.9683 | False |
| F1 | qb_wr_td_pair_oo | CONT_FFT_BASE | GAUSS_COPULA | brier | 540 | -0.00171 | [-0.0042, +0.0008] | [-0.0038, +0.0004] | +0.0955 | +0.2926 | False |
| F1 | qb_wr_td_pair_oo | CONT_FFT_BASE | GAUSS_COPULA | logloss | 540 | -0.00501 | [-0.0120, +0.0018] | [-0.0107, +0.0008] | +0.0815 | +0.2890 | False |
| F1 | qb_wr_td_pair_oo | CONT_FFT_BASE | INDEP_PRODUCT | brier | 540 | -0.00754 | [-0.0135, -0.0018] | [-0.0128, -0.0023] | +0.0045 | +0.0506 | False |
| F1 | qb_wr_td_pair_oo | CONT_FFT_BASE | INDEP_PRODUCT | logloss | 540 | -0.02348 | [-0.0408, -0.0062] | [-0.0381, -0.0088] | +0.0010 | +0.0153 | True |
| F1 | qb_wr_td_pair_oo | CONT_FFT_CREATIVE | GAUSS_COPULA | brier | 540 | -0.00171 | [-0.0043, +0.0008] | [-0.0039, +0.0005] | +0.1000 | +0.2926 | False |
| F1 | qb_wr_td_pair_oo | CONT_FFT_CREATIVE | GAUSS_COPULA | logloss | 540 | -0.00509 | [-0.0120, +0.0017] | [-0.0108, +0.0006] | +0.0780 | +0.2890 | False |
| F1 | qb_wr_td_pair_oo | CONT_FFT_CREATIVE | INDEP_PRODUCT | brier | 540 | -0.00740 | [-0.0134, -0.0014] | [-0.0128, -0.0021] | +0.0070 | +0.0575 | False |
| F1 | qb_wr_td_pair_oo | CONT_FFT_CREATIVE | INDEP_PRODUCT | logloss | 540 | -0.02329 | [-0.0402, -0.0059] | [-0.0379, -0.0085] | +0.0010 | +0.0153 | True |
| F1 | qb_wr_yds_pair_oo | CONT_FFT_BASE | B1_PROXY_COMPOSITE | brier | 373 | -0.00139 | [-0.0100, +0.0073] | [-0.0099, +0.0074] | +0.3773 | +0.7084 | False |
| F1 | qb_wr_yds_pair_oo | CONT_FFT_BASE | B1_PROXY_COMPOSITE | logloss | 373 | -0.00129 | [-0.0239, +0.0219] | [-0.0226, +0.0205] | +0.4498 | +0.7958 | False |
| F1 | qb_wr_yds_pair_oo | CONT_FFT_BASE | GAUSS_COPULA | brier | 373 | +0.00007 | [-0.0008, +0.0010] | [-0.0010, +0.0012] | +0.5602 | +0.8736 | False |
| F1 | qb_wr_yds_pair_oo | CONT_FFT_BASE | GAUSS_COPULA | logloss | 373 | +0.00021 | [-0.0022, +0.0028] | [-0.0026, +0.0033] | +0.5707 | +0.8751 | False |
| F1 | qb_wr_yds_pair_oo | CONT_FFT_BASE | INDEP_PRODUCT | brier | 373 | -0.01503 | [-0.0219, -0.0082] | [-0.0219, -0.0077] | +0.0005 | +0.0115 | True |
| F1 | qb_wr_yds_pair_oo | CONT_FFT_BASE | INDEP_PRODUCT | logloss | 373 | -0.05039 | [-0.0726, -0.0285] | [-0.0721, -0.0269] | +0.0005 | +0.0115 | True |
| F1 | qb_wr_yds_pair_oo | CONT_FFT_CREATIVE | B1_PROXY_COMPOSITE | brier | 373 | -0.00060 | [-0.0098, +0.0085] | [-0.0094, +0.0084] | +0.4408 | +0.7958 | False |
| F1 | qb_wr_yds_pair_oo | CONT_FFT_CREATIVE | B1_PROXY_COMPOSITE | logloss | 373 | +0.00094 | [-0.0231, +0.0249] | [-0.0205, +0.0228] | +0.5272 | +0.8664 | False |
| F1 | qb_wr_yds_pair_oo | CONT_FFT_CREATIVE | GAUSS_COPULA | brier | 373 | -0.00007 | [-0.0010, +0.0009] | [-0.0011, +0.0011] | +0.4473 | +0.7958 | False |
| F1 | qb_wr_yds_pair_oo | CONT_FFT_CREATIVE | GAUSS_COPULA | logloss | 373 | -0.00004 | [-0.0025, +0.0025] | [-0.0030, +0.0031] | +0.5007 | +0.8664 | False |
| F1 | qb_wr_yds_pair_oo | CONT_FFT_CREATIVE | INDEP_PRODUCT | brier | 373 | -0.01383 | [-0.0208, -0.0067] | [-0.0209, -0.0065] | +0.0005 | +0.0115 | True |
| F1 | qb_wr_yds_pair_oo | CONT_FFT_CREATIVE | INDEP_PRODUCT | logloss | 373 | -0.04798 | [-0.0704, -0.0266] | [-0.0699, -0.0238] | +0.0005 | +0.0115 | True |
| F1 | wr_rec_yds_modal_oo | CONT_FFT_BASE | B1_MARKET_CLOSE | brier | 373 | +0.03382 | [+0.0177, +0.0502] | [+0.0173, +0.0491] | +1.0000 | +1.0000 | False |
| F1 | wr_rec_yds_modal_oo | CONT_FFT_BASE | B1_MARKET_CLOSE | logloss | 373 | +0.07400 | [+0.0398, +0.1097] | [+0.0390, +0.1071] | +1.0000 | +1.0000 | False |
| F1 | wr_rec_yds_modal_oo | CONT_FFT_CREATIVE | B1_MARKET_CLOSE | brier | 373 | +0.03068 | [+0.0153, +0.0468] | [+0.0144, +0.0466] | +1.0000 | +1.0000 | False |
| F1 | wr_rec_yds_modal_oo | CONT_FFT_CREATIVE | B1_MARKET_CLOSE | logloss | 373 | +0.06761 | [+0.0343, +0.1029] | [+0.0317, +0.1022] | +1.0000 | +1.0000 | False |
| F2 | creative_wr_modal | opp_wr_funnel_prior | B1_MARKET_CLOSE | brier | 383 | +0.00034 | [-0.0003, +0.0010] | [-0.0005, +0.0011] | +0.8391 | +0.9683 | False |
| F2 | creative_wr_modal | opp_wr_funnel_prior | B1_MARKET_CLOSE | logloss | 383 | +0.00067 | [-0.0007, +0.0020] | [-0.0009, +0.0023] | +0.8391 | +0.9683 | False |
| F2 | creative_wr_modal | pbp_qb_deep_rate_prior | B1_MARKET_CLOSE | brier | 383 | +0.00017 | [-0.0006, +0.0009] | [-0.0005, +0.0009] | +0.6642 | +0.9547 | False |
| F2 | creative_wr_modal | pbp_qb_deep_rate_prior | B1_MARKET_CLOSE | logloss | 383 | +0.00033 | [-0.0011, +0.0017] | [-0.0011, +0.0017] | +0.6637 | +0.9547 | False |
| F2 | creative_wr_modal | pbp_team_trail_pass_rate_prior | B1_MARKET_CLOSE | brier | 383 | -0.00057 | [-0.0012, -0.0000] | [-0.0011, -0.0000] | +0.0255 | +0.1303 | False |
| F2 | creative_wr_modal | pbp_team_trail_pass_rate_prior | B1_MARKET_CLOSE | logloss | 383 | -0.00114 | [-0.0024, -0.0000] | [-0.0021, -0.0000] | +0.0255 | +0.1303 | False |
| F2 | creative_wr_modal | pbp_wr_rz_tgt_ewm5_prior | B1_MARKET_CLOSE | brier | 383 | +0.00004 | [-0.0006, +0.0007] | [-0.0006, +0.0007] | +0.5462 | +0.8664 | False |
| F2 | creative_wr_modal | pbp_wr_rz_tgt_ewm5_prior | B1_MARKET_CLOSE | logloss | 383 | +0.00008 | [-0.0012, +0.0013] | [-0.0012, +0.0013] | +0.5457 | +0.8664 | False |
| F2 | creative_wr_modal | qb_adot_prior | B1_MARKET_CLOSE | brier | 383 | -0.00034 | [-0.0014, +0.0007] | [-0.0013, +0.0007] | +0.2464 | +0.5596 | False |
| F2 | creative_wr_modal | qb_adot_prior | B1_MARKET_CLOSE | logloss | 383 | -0.00067 | [-0.0029, +0.0015] | [-0.0027, +0.0014] | +0.2494 | +0.5596 | False |
| F2 | creative_wr_modal | qb_deep_rate_prior | B1_MARKET_CLOSE | brier | 383 | +0.00008 | [-0.0024, +0.0026] | [-0.0020, +0.0023] | +0.5237 | +0.8664 | False |
| F2 | creative_wr_modal | qb_deep_rate_prior | B1_MARKET_CLOSE | logloss | 383 | +0.00018 | [-0.0048, +0.0054] | [-0.0040, +0.0046] | +0.5302 | +0.8664 | False |
| F2 | creative_wr_modal | qb_rush_share_prior | B1_MARKET_CLOSE | brier | 383 | +0.00002 | [-0.0000, +0.0001] | [-0.0000, +0.0001] | +0.8631 | +0.9683 | False |
| F2 | creative_wr_modal | qb_rush_share_prior | B1_MARKET_CLOSE | logloss | 383 | +0.00005 | [-0.0000, +0.0001] | [-0.0001, +0.0002] | +0.8631 | +0.9683 | False |
| F2 | creative_wr_modal | wr_adot_prior | B1_MARKET_CLOSE | brier | 383 | -0.00047 | [-0.0009, -0.0000] | [-0.0008, -0.0002] | +0.0255 | +0.1303 | False |
| F2 | creative_wr_modal | wr_adot_prior | B1_MARKET_CLOSE | logloss | 383 | -0.00094 | [-0.0019, -0.0000] | [-0.0016, -0.0003] | +0.0255 | +0.1303 | False |
| F2 | creative_wr_modal | wr_share_of_qb_yds_prior | B1_MARKET_CLOSE | brier | 383 | -0.00048 | [-0.0028, +0.0015] | [-0.0023, +0.0013] | +0.3383 | +0.6887 | False |
| F2 | creative_wr_modal | wr_share_of_qb_yds_prior | B1_MARKET_CLOSE | logloss | 383 | -0.00110 | [-0.0058, +0.0030] | [-0.0051, +0.0027] | +0.3218 | +0.6729 | False |
| F2 | creative_wr_modal | wr_target_share_vol_prior | B1_MARKET_CLOSE | brier | 383 | -0.00040 | [-0.0010, +0.0002] | [-0.0010, +0.0001] | +0.0855 | +0.2890 | False |
| F2 | creative_wr_modal | wr_target_share_vol_prior | B1_MARKET_CLOSE | logloss | 383 | -0.00080 | [-0.0020, +0.0003] | [-0.0020, +0.0003] | +0.0855 | +0.2890 | False |
| F2 | creative_wr_modal | wr_yac_per_rec_prior | B1_MARKET_CLOSE | brier | 383 | +0.00048 | [-0.0028, +0.0038] | [-0.0022, +0.0034] | +0.6207 | +0.9270 | False |
| F2 | creative_wr_modal | wr_yac_per_rec_prior | B1_MARKET_CLOSE | logloss | 383 | +0.00099 | [-0.0056, +0.0077] | [-0.0044, +0.0070] | +0.6247 | +0.9270 | False |
| F2 | qb_wr_td_pair_oo | CONT_FFT_BASE | GAUSS_COPULA | brier | 542 | -0.00077 | [-0.0031, +0.0016] | [-0.0036, +0.0017] | +0.2794 | +0.5977 | False |
| F2 | qb_wr_td_pair_oo | CONT_FFT_BASE | GAUSS_COPULA | logloss | 542 | -0.00253 | [-0.0089, +0.0038] | [-0.0103, +0.0044] | +0.2324 | +0.5482 | False |
| F2 | qb_wr_td_pair_oo | CONT_FFT_BASE | INDEP_PRODUCT | brier | 542 | -0.00517 | [-0.0107, +0.0006] | [-0.0119, +0.0009] | +0.0410 | +0.1984 | False |
| F2 | qb_wr_td_pair_oo | CONT_FFT_BASE | INDEP_PRODUCT | logloss | 542 | -0.01667 | [-0.0329, -0.0007] | [-0.0367, +0.0011] | +0.0200 | +0.1303 | False |
| F2 | qb_wr_td_pair_oo | CONT_FFT_CREATIVE | GAUSS_COPULA | brier | 542 | -0.00052 | [-0.0029, +0.0019] | [-0.0033, +0.0020] | +0.3488 | +0.6887 | False |
| F2 | qb_wr_td_pair_oo | CONT_FFT_CREATIVE | GAUSS_COPULA | logloss | 542 | -0.00218 | [-0.0087, +0.0042] | [-0.0097, +0.0046] | +0.2624 | +0.5747 | False |
| F2 | qb_wr_td_pair_oo | CONT_FFT_CREATIVE | INDEP_PRODUCT | brier | 542 | -0.00470 | [-0.0103, +0.0010] | [-0.0113, +0.0014] | +0.0640 | +0.2802 | False |
| F2 | qb_wr_td_pair_oo | CONT_FFT_CREATIVE | INDEP_PRODUCT | logloss | 542 | -0.01622 | [-0.0324, -0.0001] | [-0.0355, +0.0012] | +0.0245 | +0.1303 | False |
| F2 | qb_wr_yds_pair_oo | CONT_FFT_BASE | B1_PROXY_COMPOSITE | brier | 383 | -0.00611 | [-0.0135, +0.0018] | [-0.0127, +0.0007] | +0.0560 | +0.2575 | False |
| F2 | qb_wr_yds_pair_oo | CONT_FFT_BASE | B1_PROXY_COMPOSITE | logloss | 383 | -0.01304 | [-0.0321, +0.0079] | [-0.0305, +0.0067] | +0.0960 | +0.2926 | False |
| F2 | qb_wr_yds_pair_oo | CONT_FFT_BASE | GAUSS_COPULA | brier | 383 | -0.00073 | [-0.0018, +0.0003] | [-0.0018, +0.0003] | +0.0880 | +0.2890 | False |
| F2 | qb_wr_yds_pair_oo | CONT_FFT_BASE | GAUSS_COPULA | logloss | 383 | -0.00219 | [-0.0053, +0.0006] | [-0.0052, +0.0006] | +0.0675 | +0.2821 | False |

- Full test list in JSON (`n_formal_tests=92`); BH<=0.05=7, Holm<=0.05=4.

### Creative t2735u causal variables WF-tested (univariate, WR modal cell vs B1_market_close)
| fold | feature | n_test | logit weight | dBrier vs B1 | dLL vs B1 | p | q_bh |
|---|---|---|---|---|---|---|---|
| F1 | qb_adot_prior | 373 | +0.100 | +0.00285 | +0.00574 | +0.9890 | n/a |
| F1 | qb_deep_rate_prior | 373 | -0.058 | -0.00086 | -0.00172 | +0.1049 | n/a |
| F1 | qb_rush_share_prior | 373 | +0.085 | +0.00129 | +0.00261 | +0.8416 | n/a |
| F1 | wr_adot_prior | 373 | +0.046 | +0.00061 | +0.00123 | +0.8491 | n/a |
| F1 | wr_yac_per_rec_prior | 373 | -0.225 | +0.00269 | +0.00555 | +0.7926 | n/a |
| F1 | wr_share_of_qb_yds_prior | 373 | -0.060 | -0.00069 | -0.00143 | +0.1574 | n/a |
| F1 | wr_target_share_vol_prior | 373 | -0.040 | +0.00055 | +0.00111 | +0.8141 | n/a |
| F1 | opp_wr_funnel_prior | 373 | +0.204 | +0.00947 | +0.01923 | +0.9995 | n/a |
| F1 | pbp_team_trail_pass_rate_prior | 373 | -0.083 | +0.00058 | +0.00116 | +0.7621 | n/a |
| F1 | pbp_qb_deep_rate_prior | 373 | +0.177 | +0.00356 | +0.00730 | +0.9680 | n/a |
| F1 | pbp_wr_rz_tgt_ewm5_prior | 373 | +0.001 | -0.00001 | -0.00001 | +0.3593 | n/a |
| F2 | qb_adot_prior | 383 | -0.042 | -0.00034 | -0.00067 | +0.2464 | n/a |
| F2 | qb_deep_rate_prior | 383 | -0.108 | +0.00008 | +0.00018 | +0.5237 | n/a |
| F2 | qb_rush_share_prior | 383 | -0.002 | +0.00002 | +0.00005 | +0.8631 | n/a |
| F2 | wr_adot_prior | 383 | -0.021 | -0.00047 | -0.00094 | +0.0255 | n/a |
| F2 | wr_yac_per_rec_prior | 383 | -0.125 | +0.00048 | +0.00099 | +0.6207 | n/a |
| F2 | wr_share_of_qb_yds_prior | 383 | -0.100 | -0.00048 | -0.00110 | +0.3383 | n/a |
| F2 | wr_target_share_vol_prior | 383 | +0.021 | -0.00040 | -0.00080 | +0.0855 | n/a |
| F2 | opp_wr_funnel_prior | 383 | -0.024 | +0.00034 | +0.00067 | +0.8391 | n/a |
| F2 | pbp_team_trail_pass_rate_prior | 383 | -0.028 | -0.00057 | -0.00114 | +0.0255 | n/a |
| F2 | pbp_qb_deep_rate_prior | 383 | +0.030 | +0.00017 | +0.00033 | +0.6642 | n/a |
| F2 | pbp_wr_rz_tgt_ewm5_prior | 383 | +0.025 | +0.00004 | +0.00008 | +0.5462 | n/a |

- Creative features non-null rates in panel: `{"qb_adot_prior": 1.0, "qb_deep_rate_prior": 1.0, "qb_rush_share_prior": 1.0, "wr_adot_prior": 1.0, "wr_yac_per_rec_prior": 1.0, "wr_share_of_qb_yds_prior": 1.0, "wr_target_share_vol_prior": 0.9806962025316456, "opp_wr_funnel_prior": 1.0, "pbp_team_trail_pass_rate_prior": 0.5037974683544304, "pbp_qb_deep_rate_prior": 0.4990506329113924, "pbp_wr_rz_tgt_ewm5_prior": 0.5015822784810127}` (PBP 2023-2026 only; 2020-2022 NaN-median-imputed).

## RFQ haircut audit
- `{"source": "data/real_kalshi_combos.jsonl (read-only)", "total_rows": 1841, "rows_with_legs": 96, "rows_with_priced_joint_cut": 9, "raw_cut_median": 1.0, "per_leg_cut_median": 1.0, "pair2_cut_median_proxy": 1.0, "h29_constant_cut": 1.0854, "same_team_passyds_recyds_pair_occurrences": 547, "same_team_passyds_recyds_containment_pairs": 28, "direct_2leg_same_team_containment_priced_quotes": 0, "note": "No direct 2-leg same-team QB pass-yds + WR1 rec-yds RFQ quote exists; H29 constant 1.0854 is used and is conservative vs empirical per-leg cuts."}`

## F3 Dec-2026 real-ask audit & diagnostics
- Global quote_time_log: `{"rows": 3003686, "tickers": 66105, "et_dates": 24, "nov2829_rows": 0}`; NFL series: `[{"series": "KXNFLSPREAD", "rows": 68410, "tickers": 1002, "et_dates": 12}, {"series": "KXNFLTOTAL", "rows": 50540, "tickers": 741, "et_dates": 12}, {"series": "KXNFLGAME", "rows": 5320, "tickers": 78, "et_dates": 12}]`; NFL player-prop quote rows=0; results.jsonl: `{"rows": 30802, "nfl_rows": 0}`.
- Derived kalshi_2026 props audit: `{"rows": 2010, "markets": {"player_reception_yds": 1723, "player_pass_yds": 287}, "et_dates": 5, "date_min": "2026-12-24", "date_max": "2026-12-28", "games": 16, "settled_actual_nonnull": 0}`; F3 panel audit: `{"panel_rows": 1763, "et_dates": 5, "games": 16, "teams": 30, "settled_rows": 225, "settled_games": 1, "settled_et_dates": 1, "nfl_prop_quote_time_log_rows": 0, "results_jsonl_nfl_rows": 0, "f3_nfl_prop_15date_gate": false, "f3_note": "quote_time_log has zero NFL player-prop rows; derived kalshi_2026 props part spans 5 ET dates (Dec 24-28) with only HOU-PHI settled at run time; 15+ ET-date F3 NFL-prop real-ask gate FAILS."}`.
- F3 pricing diagnostic: `{"n": 1763, "et_dates": 5, "games": 16, "mean_p_model": 0.22543050017596786, "mean_kalshi_mid_pair": 0.18962464549064098, "mean_combo_ask_const": 0.2204161120363017, "mean_combo_cost_const": 0.23500488117980714, "n_positive_ev_vs_combo_cost": 920, "note": "H29 1.0854 RFQ cut + exact ceil taker fees; settled outcomes only HOU-PHI; 5 ET dates < 15 gate."}`.
- F3 settled diagnostic: `{"n": 225, "n_games": 1, "n_dates": 1, "hit_rate": 0.0, "brier_model": 0.03421742048601883, "brier_mid": 0.034355035583333325, "logloss_model": 0.15894242623784316, "logloss_mid": 0.13998876420503384, "n_selected": 114, "taker_roi_post_fee": -1.0, "date_min": "2026-12-24", "date_max": "2026-12-24", "gate_eligible": false, "note": "Settled subset is one HOU-PHI game (Dec 24 ET), below 15 ET-date/cluster requirements; diagnostic only, no ROI claim."}`.

## Maker fill simulation diagnostic (CoS-064 Guardrail 3)
- `{"maker_roi_claim": false, "function_used": "maker_fill_simulator.standardize_shadow_cache", "shadow_sim_path": "fbq404_work/shadow_sim.parquet", "shadow_rows": 9989, "shadow_dates": 10, "shadow_sports": ["NBA", "NCAAB", "NHL"], "shadow_nfl_rows": 0, "n_matched_maker_arms": 0, "note": "shadow_sim.parquet has zero NFL rows; maker simulation cannot be estimated. Diagnostic only; no maker ROI/EDGE claim.", "ok": true}`

## Gates & verdict
- `{"coverage_gate": false, "f3_global_15plus_coverage": true, "f3_nfl_prop_15date_gate": false, "kalshi_mid_available_nfl_props_hist": false, "kalshi_mid_available_nfl_props_f3_settled": false, "B1_market_close_available_wr_leg": true, "B1_market_close_available_qb_passyds_passTD_leg": false, "EDGE": false, "DEPLOYABLE_FIX": false, "gate_note": "EDGE requires beating BOTH B1_market_close AND Kalshi mid OOS on F1/F2 (clustered CI, BH q<=0.05) AND positive F3 real-ask taker/maker ROI on 15+ ET dates. Kalshi mid for NFL props and 15+ ET-date F3 NFL player-prop real asks are absent (quote_time_log has 0 NFL prop rows; results.jsonl 0 NFL rows; derived kalshi_2026 props only 5 ET dates, 1 settled game), and historical QB pass-yds/pass-TD/rec-TD real-vig closes are absent; therefore no EDGE/DEPLOYABLE FIX claim is certifiable."}`
- Cell gates: `{"wr_rec_yds_modal_oo": {"F1_prob_pass_pairs": [], "F2_prob_pass_pairs": [], "matched_F1_F2_prob_pass_pairs": [], "F3_kalshi_mid_prob_pass": false, "F3_real_ask_roi_pass": false, "edge_pass": false, "deployable_pass": false}, "qb_wr_yds_pair_oo": {"F1_prob_pass_pairs": ["CONT_FFT_BASE|INDEP_PRODUCT", "CONT_FFT_CREATIVE|INDEP_PRODUCT"], "F2_prob_pass_pairs": [], "matched_F1_F2_prob_pass_pairs": [], "F3_kalshi_mid_prob_pass": false, "F3_real_ask_roi_pass": false, "edge_pass": false, "deployable_pass": false}, "qb_wr_td_pair_oo": {"F1_prob_pass_pairs": [], "F2_prob_pass_pairs": [], "matched_F1_F2_prob_pass_pairs": [], "F3_kalshi_mid_prob_pass": false, "F3_real_ask_roi_pass": false, "edge_pass": false, "deployable_pass": false}}`
- **Verdict: NO EDGE**

## Frozen evaluator / blind recompute
- Primary F2 OOS panel: `F2|wr_rec_yds_modal_oo|CONT_FFT_BASE|vs_B1_MARKET_CLOSE`; frozen metrics: `{"n": 383, "hit_rate": 0.4360313315926893, "brier": 0.25378443724342475, "brier_model": 0.25378443724342475, "brier_market": 0.2497158407239135, "brier_skill_vs_market": -0.016292905198631358, "log_loss": 0.7028477058861189, "log_loss_market": 0.6925781190570754, "roi_pre_fee": -0.13121514122993588, "roi_post_fee": -0.16462994349032298, "p_value_roi_post_fee_le0": 1.0}`; blind_recompute: `{"result": "REPRO_OK_NO_EDGE", "n_recomputed": 383, "comparisons": [{"claim_path": "n", "metric": "n", "claimed_raw": 383, "claimed": 383.0, "units": "count", "recomputed": 383, "diff": 0.0, "status": "MATCH"}, {"claim_path": "brier_model", "metric": "brier_model", "claimed_raw": 0.25378443724342475, "claimed": 0.25378443724342475, "units": "fraction", "recomputed": 0.25378443724342475, "diff": 0.0, "status": "MATCH"}, {"claim_path": "brier_market", "metric": "brier_market", "claimed_raw": 0.2497158407239135, "claimed": 0.2497158407239135, "units": "fraction", "recomputed": 0.2497158407239135, "diff": 0.0, "status": "MATCH"}, {"claim_path": "brier_skill_vs_market", "metric": "brier_skill_vs_market", "claimed_raw": -0.016292905198631358, "claimed": -0.016292905198631358, "units": "fraction", "recomputed": -0.016292905198631358, "diff": 0.0, "status": "MATCH"}, {"claim_path": "log_loss", "metric": "log_loss", "claimed_raw": 0.7028477058861189, "claimed": 0.7028477058861189, "units": "fraction", "recomputed": 0.7028477058861189, "diff": 0.0, "status": "MATCH"}, {"claim_path": "roi_post_fee", "metric": "roi_post_fee", "claimed_raw": -0.16462994349032298, "claimed": -0.16462994349032298, "units": "fraction", "recomputed": -0.16462994349032298, "diff": 0.0, "status": "MATCH"}, {"claim_path": "roi_pre_fee", "metric": "roi_pre_fee", "claimed_raw": -0.13121514122993588, "claimed": -0.13121514122993588, "units": "fraction", "recomputed": -0.13121514122993588, "diff": 0.0, "status": "MA`.

## Guardrails
- Research only; read-only inputs (parquet/csv/jsonl; no SQLite writes, no live wiring, no bets/APIs/secrets, no git push).
- CoS-064 Guardrail 1: real-vig consensus main / real Kalshi asks only; `translated_main_fair` rows used=0; no synthetic-ask ROI/EDGE claims.
- CoS-064 Guardrail 2: ET slate_date from UTC start timestamps for F3; Nov 28-29 excluded; global 15+ date/23k+ ticker coverage audited; NFL-prop F3 15+ date gate explicitly reported False.
- CoS-064 Guardrail 3: maker_fill_simulator.py run as diagnostic on fbq404_work/shadow_sim.parquet; zero NFL rows; no maker ROI claim.
- Disk hygiene: temp prediction dumps deleted after frozen evaluator/blind recompute; only script, compact JSON and report remain.

## Why this misses and next hypothesis
- **Why:** NO EDGE: strict EDGE gate requires beating BOTH B1_market_close and Kalshi mid OOS on F1/F2 plus positive real-ask taker/fill-conditional maker ROI on 15+ ET-date Dec-2026 F3 NFL props. Kalshi mid for NFL props does not exist historically or in quote_time_log and results.jsonl; historical real-vig QB pass-yards/pass-TD/rec-TD closes are absent; F3 NFL player props exist only as 5 ET dates of derived kalshi_2026 rows with 1 settled game (HOU-PHI), below the 15+ ET-date gate; shadow_sim has zero NFL rows. Formal F1/F2 tests vs available real-vig B1_market_close (WR modal line) and vs independent product / Gaussian copula are reported for transparency; no certifiable EDGE or DEPLOYABLE FIX condition is met.
- **Next:** Next: obtain real-vig QB pass-yards / pass-TD / rec-TD historical closes and 15+ ET dates of settled real Kalshi NFL player-prop asks (or shadow maker quotes incl. NFL), then re-test the exact Dirichlet-Gamma FFT joint vs B1_market_close and Kalshi mid with a pre-registered single primary containment pair (QB pass yds + WR1 rec yds, same team).

## Artifacts
- Script: `research/freebuff_runs/fbq630_containment_nfl_qb_pass_yds_ge_wr1_rec_yds_fft_rfq.py`
- Metrics JSON: `research/freebuff_runs/fbq630_containment_nfl_qb_pass_yds_ge_wr1_rec_yds_fft_rfq.json`
- Report MD: `research/freebuff_runs/fbq630_containment_nfl_qb_pass_yds_ge_wr1_rec_yds_fft_rfq.md`
