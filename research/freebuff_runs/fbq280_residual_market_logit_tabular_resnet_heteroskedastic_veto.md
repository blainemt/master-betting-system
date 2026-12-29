# FBQ-280 - Residual-Over-Market-Logit Tabular ResNet/MLP with Heteroskedastic
Uncertainty & Venn-Abers Calibration vs FBQ-259 Static VETO

## Verdict
- EDGE cells (positive post-fee ROI, date CI>0, BH q<=0.05): []
- DEPLOYABLE FIX cells (see JSON): ['NHL|F1|resnet_ens5_taker', 'NFL|F1|resnet_ens5_taker', 'POOLED|F1|resnet_ens5_taker', 'NHL|F2|resnet_ens5_taker', 'NFL|F2|resnet_ens5_taker', 'POOLED|F2|resnet_ens5_taker', 'NHL|F1|resnet_ens5_taker', 'NFL|F1|resnet_ens5_taker', 'POOLED|F1|resnet_ens5_taker', 'NHL|F2|resnet_ens5_taker', 'NFL|F2|resnet_ens5_taker', 'POOLED|F2|resnet_ens5_taker']

## Data and method
- sports: ['NHL', 'NFL', 'POOLED']
- pools: [0.8, 0.9]
- folds: [{'name': 'F1', 'train': ['2023-24'], 'test': '2024-25'}, {'name': 'F2', 'train': ['2023-24', '2024-25'], 'test': '2025-26'}]
- excluded_dates: Nov 28 and Nov 29
- panel_rows: 51045
- feature_columns: ['f_mean', 'f_sd', 'f_z', 'f_min_mean', 'f_min_sd', 'f_pct_min24', 'f_pct_min20', 'f_prior_over', 'f_rest_days', 'f_b2b', 'f_three_in_four', 'f_travel', 'f_tz', 'f_opp_b2b', 'f_pace', 'f_dvp', 'f_p_pf36', 'f_blowout', 'f_blowout_rate', 'f_n_prior', 'f_alt_line', 'f_prior_miss', 'f_line_vs_modal', 'f_ewm5_stat', 'f_ewm5_usage', 'f_target_share', 'f_wopr', 'f_route', 'f_snap', 'f_spread', 'f_total', 'f_implied', 'f_abs_spread', 'f_rest', 'f_wind', 'f_temp', 'f_is_qb', 'f_is_rb', 'f_is_wr', 'f_is_te', 'f_toi', 'f_pp_toi', 'f_pp_share', 'f_shifts', 'f_rate_prior', 'f_rate_prior3', 'f_toi_trend', 'f_backup', 'f_close_ml', 'f_close_tot', 'f_team_gf10', 'f_team_ga10', 'f_opp_team_gf10', 'f_opp_team_ga10', 'f_p_model', 'f_p_market', 'f_early', 'f_min_games', 'f_tempo', 'f_pred_tempo', 'f_neutral', 'f_is_conf', 'f_home_games', 'f_away_games', 'f_home_cont', 'f_away_cont']
- Model: 5-member deep ensemble of residual-over-market-logit Tabular ResNets (delta logit added to logit(p_market); LayerNorm; SiLU; Dropout; AdamW weight decay=1e-4; early stopping on a strictly chronological inner validation split).
- Heteroskedastic sigma_theta(x) = sqrt(sigma_ens^2 + (std_p/(p*(1-p)))^2), sigma_ens from the member residual spread.
- Nested-OOF Venn-Abers calibration fitted on the train fold; test rows kept when the VA width <= train q80.
- Baselines: market (ask proxy), LightGBM, CatBoost, and FBQ-259 static VETO30 (abstain above the train-fold top-30% dispersion quantile).
- Fees: taker ceil(0.07*p*(1-p)*100)/100, maker stress ceil(0.0175*p*(1-p)*100)/100.
- Metrics: Brier, log-loss, 10-bin ECE, ECE on p>=0.90; ROI = sum(net)/sum(stake) over legs where predicted p > ask + fee; Sharpe annualized (sqrt(252)).
- Bootstrap CIs: B=1000, game- and date-clustered; BH + Holm across all tested cells.

## Fold results (metric rows)
| group | fold | pool | model | n | Brier | log loss | ECE all | n p>=0.90 | ECE p>=0.90 |
|---|---|---|---|---:|---:|---:|---:|---:|---:|
| NHL | F1 | 0.8 | market | 68 | 0.242438 | 0.680859 | 0.136246 | 0 | NA |
| NHL | F1 | 0.8 | gbdt_lgbm | 68 | 0.321313 | 1.039295 | 0.288408 | 68 | 0.288408 |
| NHL | F1 | 0.8 | gbdt_cat | 68 | 0.367428 | 3.014205 | 0.367311 | 68 | 0.367311 |
| NHL | F1 | 0.8 | resnet_ens5 | 8 | 0.383847 | 1.088195 | 0.335465 | 1 | 0.904775 |
| NHL | F1 | 0.8 | veto30 | 68 | 0.285807 | 0.833667 | 0.204810 | 2 | 0.932394 |
| NFL | F1 | 0.8 | market | 1742 | 0.240475 | 0.675846 | 0.037226 | 0 | NA |
| NFL | F1 | 0.8 | gbdt_lgbm | 1742 | 0.363883 | 1.513088 | 0.350081 | 1381 | 0.345502 |
| NFL | F1 | 0.8 | gbdt_cat | 1742 | 0.389549 | 1.824799 | 0.378719 | 1607 | 0.391118 |
| NFL | F1 | 0.8 | resnet_ens5 | 460 | 0.240596 | 0.676847 | 0.090828 | 0 | NA |
| NFL | F1 | 0.8 | veto30 | 1692 | 0.334912 | 1.320719 | 0.303082 | 621 | 0.332687 |
| POOLED | F1 | 0.8 | market | 1810 | 0.240548 | 0.676034 | 0.036672 | 0 | NA |
| POOLED | F1 | 0.8 | gbdt_lgbm | 1810 | 0.362281 | 1.495844 | 0.347754 | 1440 | 0.341619 |
| POOLED | F1 | 0.8 | gbdt_cat | 1810 | 0.385797 | 1.826884 | 0.376051 | 1604 | 0.386879 |
| POOLED | F1 | 0.8 | resnet_ens5 | 766 | 0.294893 | 1.631032 | 0.206262 | 263 | 0.365536 |
| POOLED | F1 | 0.8 | veto30 | 1797 | 0.330002 | 1.286588 | 0.295461 | 636 | 0.331531 |
| NHL | F2 | 0.8 | market | 68 | 0.189843 | 0.568259 | 0.062164 | 0 | NA |
| NHL | F2 | 0.8 | gbdt_lgbm | 68 | 0.217651 | 0.709664 | 0.171631 | 68 | 0.171631 |
| NHL | F2 | 0.8 | gbdt_cat | 68 | 0.248819 | 1.593162 | 0.234118 | 57 | 0.219875 |
| NHL | F2 | 0.8 | resnet_ens5 | 68 | 0.210411 | 0.622390 | 0.155159 | 1 | 0.930103 |
| NHL | F2 | 0.8 | veto30 | 58 | 0.214295 | 0.641141 | 0.116848 | 3 | 0.265727 |
| NFL | F2 | 0.8 | market | 1527 | 0.246103 | 0.684833 | 0.039501 | 0 | NA |
| NFL | F2 | 0.8 | gbdt_lgbm | 1527 | 0.425709 | 1.804283 | 0.418341 | 1027 | 0.431704 |
| NFL | F2 | 0.8 | gbdt_cat | 1527 | 0.401850 | 1.537742 | 0.372760 | 822 | 0.457709 |
| NFL | F2 | 0.8 | resnet_ens5 | 187 | 0.285273 | 0.769015 | 0.189263 | 0 | NA |
| NFL | F2 | 0.8 | veto30 | 1446 | 0.399063 | 1.618663 | 0.381612 | 512 | 0.452687 |
| POOLED | F2 | 0.8 | market | 1595 | 0.243704 | 0.679863 | 0.038963 | 0 | NA |
| POOLED | F2 | 0.8 | gbdt_lgbm | 1595 | 0.416682 | 1.756218 | 0.407795 | 1092 | 0.414215 |
| POOLED | F2 | 0.8 | gbdt_cat | 1595 | 0.406358 | 1.557882 | 0.385834 | 1068 | 0.431717 |
| POOLED | F2 | 0.8 | resnet_ens5 | 242 | 0.301827 | 0.815436 | 0.229497 | 0 | NA |
| POOLED | F2 | 0.8 | veto30 | 1531 | 0.391276 | 1.573966 | 0.370700 | 525 | 0.449669 |
| NHL | F1 | 0.9 | market | 2 | 0.457987 | 1.131408 | 0.676131 | 0 | NA |
| NHL | F1 | 0.9 | gbdt_lgbm | 2 | 0.944064 | 3.562411 | 0.971630 | 2 | 0.971630 |
| NHL | F1 | 0.9 | gbdt_cat | 2 | 0.999855 | 9.577109 | 0.999928 | 2 | 0.999928 |
| NHL | F1 | 0.9 | resnet_ens5 | 2 | 0.803875 | 2.269062 | 0.896591 | 0 | NA |
| NHL | F1 | 0.9 | veto30 | 2 | 0.869358 | 2.694056 | 0.932394 | 2 | 0.932394 |
| NFL | F1 | 0.9 | market | 637 | 0.240281 | 0.676981 | 0.092455 | 0 | NA |
| NFL | F1 | 0.9 | gbdt_lgbm | 637 | 0.354290 | 2.206037 | 0.348010 | 637 | 0.348010 |
| NFL | F1 | 0.9 | gbdt_cat | 637 | 0.342818 | 1.958030 | 0.328855 | 626 | 0.333813 |
| NFL | F1 | 0.9 | resnet_ens5 | 442 | 0.241011 | 0.679814 | 0.092444 | 1 | 0.000051 |
| NFL | F1 | 0.9 | veto30 | 626 | 0.343178 | 1.998083 | 0.329907 | 626 | 0.329907 |
| POOLED | F1 | 0.9 | market | 639 | 0.240962 | 0.678404 | 0.092256 | 0 | NA |
| POOLED | F1 | 0.9 | gbdt_lgbm | 639 | 0.356356 | 2.208829 | 0.350365 | 639 | 0.350365 |
| POOLED | F1 | 0.9 | gbdt_cat | 639 | 0.360159 | 2.116760 | 0.350864 | 585 | 0.363335 |
| POOLED | F1 | 0.9 | resnet_ens5 | 238 | 0.363604 | 3.498005 | 0.362516 | 238 | 0.362516 |
| POOLED | F1 | 0.9 | veto30 | 636 | 0.344459 | 1.986948 | 0.331531 | 636 | 0.331531 |
| NHL | F2 | 0.9 | market | 3 | 0.219807 | 0.630383 | 0.244146 | 0 | NA |
| NHL | F2 | 0.9 | gbdt_lgbm | 3 | 0.315256 | 1.207232 | 0.305015 | 3 | 0.305015 |
| NHL | F2 | 0.9 | gbdt_cat | 3 | 0.333326 | 3.787355 | 0.333322 | 3 | 0.333322 |
| NHL | F2 | 0.9 | veto30 | 3 | 0.292833 | 0.944685 | 0.265727 | 3 | 0.265727 |
| NFL | F2 | 0.9 | market | 538 | 0.243969 | 0.680543 | 0.037842 | 0 | NA |
| NFL | F2 | 0.9 | gbdt_lgbm | 538 | 0.457489 | 2.923207 | 0.455321 | 538 | 0.455321 |
| NFL | F2 | 0.9 | gbdt_cat | 538 | 0.432668 | 2.406593 | 0.423728 | 423 | 0.446619 |
| NFL | F2 | 0.9 | resnet_ens5 | 325 | 0.295869 | 0.802405 | 0.218147 | 0 | NA |
| NFL | F2 | 0.9 | veto30 | 516 | 0.454726 | 2.714848 | 0.450841 | 516 | 0.450841 |
| POOLED | F2 | 0.9 | market | 541 | 0.243835 | 0.680265 | 0.038986 | 0 | NA |
| POOLED | F2 | 0.9 | gbdt_lgbm | 541 | 0.456951 | 2.915467 | 0.454928 | 541 | 0.454928 |
| POOLED | F2 | 0.9 | gbdt_cat | 541 | 0.454550 | 2.320622 | 0.450359 | 419 | 0.464518 |
| POOLED | F2 | 0.9 | resnet_ens5 | 79 | 0.268728 | 0.731245 | 0.143838 | 0 | NA |
| POOLED | F2 | 0.9 | veto30 | 531 | 0.448549 | 2.660476 | 0.443893 | 531 | 0.443893 |

## Paired score comparisons (date-clustered, candidate vs market)
| group | fold | model | metric | delta | 95% CI | BH q | Holm p |
|---|---|---|---|---|---:|---:|
| NHL | F1 | gbdt_lgbm | brier | 0.078874 [0.018747, 0.144795] | 0.0362 | 1.0000 |
| NHL | F1 | gbdt_lgbm | log_loss | 0.358436 [0.130656, 0.610861] | 0.0216 | 1.0000 |
| NHL | F1 | gbdt_cat | brier | 0.124990 [0.040924, 0.210826] | 0.0096 | 0.9071 |
| NHL | F1 | gbdt_cat | log_loss | 2.333346 [1.384869, 3.247340] | 0.0050 | 0.7592 |
| NHL | F1 | resnet_ens5 | brier | 0.016191 [-0.006906, 0.041488] | 0.2786 | 1.0000 |
| NHL | F1 | resnet_ens5 | log_loss | 0.047074 [-0.015034, 0.112256] | 0.2231 | 1.0000 |
| NHL | F1 | veto30 | brier | 0.043368 [-0.003453, 0.095155] | 0.1365 | 1.0000 |
| NHL | F1 | veto30 | log_loss | 0.152809 [0.019276, 0.298078] | 0.0587 | 1.0000 |
| NFL | F1 | gbdt_lgbm | brier | 0.123408 [0.096240, 0.149198] | 0.0050 | 0.7592 |
| NFL | F1 | gbdt_lgbm | log_loss | 0.837242 [0.610362, 1.099108] | 0.0050 | 0.7592 |
| NFL | F1 | gbdt_cat | brier | 0.149074 [0.122502, 0.175111] | 0.0050 | 0.7592 |
| NFL | F1 | gbdt_cat | log_loss | 1.148953 [1.023442, 1.295836] | 0.0050 | 0.7592 |
| NFL | F1 | resnet_ens5 | brier | 0.009999 [0.003000, 0.018448] | 0.0138 | 1.0000 |
| NFL | F1 | resnet_ens5 | log_loss | 0.046540 [0.011806, 0.096719] | 0.0050 | 0.7592 |
| NFL | F1 | veto30 | brier | 0.091845 [0.067299, 0.115629] | 0.0050 | 0.7592 |
| NFL | F1 | veto30 | log_loss | 0.627332 [0.410988, 0.886294] | 0.0050 | 0.7592 |
| POOLED | F1 | gbdt_lgbm | brier | 0.121732 [0.095640, 0.148175] | 0.0050 | 0.7592 |
| POOLED | F1 | gbdt_lgbm | log_loss | 0.819809 [0.611394, 1.073166] | 0.0050 | 0.7592 |
| POOLED | F1 | gbdt_cat | brier | 0.145249 [0.119684, 0.169661] | 0.0050 | 0.7592 |
| POOLED | F1 | gbdt_cat | log_loss | 1.150850 [1.042758, 1.272346] | 0.0050 | 0.7592 |
| POOLED | F1 | resnet_ens5 | brier | 0.032157 [0.016702, 0.047576] | 0.0050 | 0.7592 |
| POOLED | F1 | resnet_ens5 | log_loss | 0.434460 [0.214229, 0.713944] | 0.0050 | 0.7592 |
| POOLED | F1 | veto30 | brier | 0.090024 [0.065535, 0.113231] | 0.0050 | 0.7592 |
| POOLED | F1 | veto30 | log_loss | 0.609505 [0.407208, 0.858562] | 0.0050 | 0.7592 |
| NHL | F2 | gbdt_lgbm | brier | 0.027808 [-0.019331, 0.077048] | 0.3194 | 1.0000 |
| NHL | F2 | gbdt_lgbm | log_loss | 0.141406 [-0.017631, 0.337216] | 0.1356 | 1.0000 |
| NHL | F2 | gbdt_cat | brier | 0.058976 [0.007069, 0.118477] | 0.0561 | 1.0000 |
| NHL | F2 | gbdt_cat | log_loss | 1.024904 [0.418479, 1.678152] | 0.0050 | 0.7592 |
| NHL | F2 | resnet_ens5 | brier | 0.020568 [-0.004768, 0.047670] | 0.2023 | 1.0000 |
| NHL | F2 | resnet_ens5 | log_loss | 0.054131 [-0.007631, 0.117061] | 0.1479 | 1.0000 |
| NHL | F2 | veto30 | brier | 0.007653 [-0.023554, 0.040594] | 0.7200 | 1.0000 |
| NHL | F2 | veto30 | log_loss | 0.032120 [-0.060877, 0.128778] | 0.6773 | 1.0000 |
| NFL | F2 | gbdt_lgbm | brier | 0.179607 [0.144385, 0.214215] | 0.0050 | 0.7592 |
| NFL | F2 | gbdt_lgbm | log_loss | 1.119450 [0.789326, 1.485415] | 0.0050 | 0.7592 |
| NFL | F2 | gbdt_cat | brier | 0.155747 [0.123181, 0.188496] | 0.0050 | 0.7592 |
| NFL | F2 | gbdt_cat | log_loss | 0.852909 [0.683611, 1.021274] | 0.0050 | 0.7592 |
| NFL | F2 | resnet_ens5 | brier | 0.027193 [0.017211, 0.036502] | 0.0050 | 0.7592 |
| NFL | F2 | resnet_ens5 | log_loss | 0.064639 [0.041040, 0.087905] | 0.0050 | 0.7592 |
| NFL | F2 | veto30 | brier | 0.146179 [0.113003, 0.175888] | 0.0050 | 0.7592 |
| NFL | F2 | veto30 | log_loss | 0.893096 [0.582827, 1.247705] | 0.0050 | 0.7592 |
| POOLED | F2 | gbdt_lgbm | brier | 0.172977 [0.140659, 0.204285] | 0.0050 | 0.7592 |
| POOLED | F2 | gbdt_lgbm | log_loss | 1.076355 [0.738310, 1.429085] | 0.0050 | 0.7592 |
| POOLED | F2 | gbdt_cat | brier | 0.162654 [0.130875, 0.192841] | 0.0050 | 0.7592 |
| POOLED | F2 | gbdt_cat | log_loss | 0.878019 [0.695243, 1.041342] | 0.0050 | 0.7592 |
| POOLED | F2 | resnet_ens5 | brier | 0.036147 [0.023916, 0.047899] | 0.0050 | 0.7592 |
| POOLED | F2 | resnet_ens5 | log_loss | 0.080614 [0.056472, 0.106074] | 0.0050 | 0.7592 |
| POOLED | F2 | veto30 | brier | 0.140273 [0.109280, 0.169467] | 0.0050 | 0.7592 |
| POOLED | F2 | veto30 | log_loss | 0.856389 [0.551574, 1.193474] | 0.0050 | 0.7592 |
| NHL | F1 | gbdt_lgbm | brier | 0.486077 [0.447024, 0.525130] | 0.0050 | 0.7592 |
| NHL | F1 | gbdt_lgbm | log_loss | 2.431003 [2.341594, 2.520413] | 0.0050 | 0.7592 |
| NHL | F1 | gbdt_cat | brier | 0.541868 [0.502773, 0.580963] | 0.0050 | 0.7592 |
| NHL | F1 | gbdt_cat | log_loss | 8.445701 [8.060563, 8.830839] | 0.0050 | 0.7592 |
| NHL | F1 | resnet_ens5 | brier | 0.345888 [0.307164, 0.384611] | 0.0050 | 0.7592 |
| NHL | F1 | resnet_ens5 | log_loss | 1.137653 [1.050022, 1.225285] | 0.0050 | 0.7592 |
| NHL | F1 | veto30 | brier | 0.411371 [0.372318, 0.450424] | 0.0050 | 0.7592 |
| NHL | F1 | veto30 | log_loss | 1.562648 [1.473239, 1.652058] | 0.0050 | 0.7592 |
| NFL | F1 | gbdt_lgbm | brier | 0.114009 [0.068877, 0.166577] | 0.0050 | 0.7592 |
| NFL | F1 | gbdt_lgbm | log_loss | 1.529056 [0.963311, 2.023105] | 0.0050 | 0.7592 |
| NFL | F1 | gbdt_cat | brier | 0.102537 [0.057604, 0.150946] | 0.0050 | 0.7592 |
| NFL | F1 | gbdt_cat | log_loss | 1.281049 [0.759843, 1.808523] | 0.0050 | 0.7592 |
| NFL | F1 | resnet_ens5 | brier | 0.022889 [-0.002317, 0.048046] | 0.1365 | 1.0000 |
| NFL | F1 | resnet_ens5 | log_loss | 0.196073 [0.057144, 0.374917] | 0.0138 | 1.0000 |
| NFL | F1 | veto30 | brier | 0.102202 [0.060755, 0.151581] | 0.0050 | 0.7592 |
| NFL | F1 | veto30 | log_loss | 1.302250 [0.780128, 1.845681] | 0.0050 | 0.7592 |
| POOLED | F1 | gbdt_lgbm | brier | 0.115393 [0.071343, 0.173838] | 0.0050 | 0.7592 |
| POOLED | F1 | gbdt_lgbm | log_loss | 1.530426 [1.011378, 2.076357] | 0.0050 | 0.7592 |
| POOLED | F1 | gbdt_cat | brier | 0.119197 [0.077373, 0.166173] | 0.0050 | 0.7592 |
| POOLED | F1 | gbdt_cat | log_loss | 1.438357 [1.128290, 1.810999] | 0.0050 | 0.7592 |
| POOLED | F1 | resnet_ens5 | brier | 0.050449 [0.013860, 0.083333] | 0.0216 | 1.0000 |
| POOLED | F1 | resnet_ens5 | log_loss | 1.078209 [0.500377, 1.678012] | 0.0050 | 0.7592 |
| POOLED | F1 | veto30 | brier | 0.103170 [0.055054, 0.153779] | 0.0050 | 0.7592 |
| POOLED | F1 | veto30 | log_loss | 1.303065 [0.769336, 1.829278] | 0.0050 | 0.7592 |
| NHL | F2 | gbdt_lgbm | brier | 0.095450 [-0.092718, 0.453326] | 0.6735 | 1.0000 |
| NHL | F2 | gbdt_lgbm | log_loss | 0.576849 [-0.336283, 2.358271] | 0.7071 | 1.0000 |
| NHL | F2 | gbdt_cat | brier | 0.113519 [-0.093520, 0.509138] | 0.6974 | 1.0000 |
| NHL | F2 | gbdt_cat | log_loss | 3.156972 [-0.364999, 10.156072] | 0.7071 | 1.0000 |
| NHL | F2 | resnet_ens5 | brier | 0.021064 [-0.054820, 0.154305] | 0.6730 | 1.0000 |
| NHL | F2 | resnet_ens5 | log_loss | 0.057598 [-0.145955, 0.419639] | 0.7071 | 1.0000 |
| NHL | F2 | veto30 | brier | 0.073027 [-0.088949, 0.378520] | 0.7073 | 1.0000 |
| NHL | F2 | veto30 | log_loss | 0.314303 [-0.295010, 1.488086] | 0.7079 | 1.0000 |
| NFL | F2 | gbdt_lgbm | brier | 0.213519 [0.160376, 0.287520] | 0.0050 | 0.7592 |
| NFL | F2 | gbdt_lgbm | log_loss | 2.242664 [1.460600, 2.819444] | 0.0050 | 0.7592 |
| NFL | F2 | gbdt_cat | brier | 0.188698 [0.127939, 0.263342] | 0.0050 | 0.7592 |
| NFL | F2 | gbdt_cat | log_loss | 1.726050 [1.008640, 2.284369] | 0.0050 | 0.7592 |
| NFL | F2 | resnet_ens5 | brier | 0.049165 [0.019808, 0.074479] | 0.0050 | 0.7592 |
| NFL | F2 | resnet_ens5 | log_loss | 0.166973 [0.049206, 0.320837] | 0.0096 | 0.9071 |
| NFL | F2 | veto30 | brier | 0.200456 [0.140250, 0.270576] | 0.0050 | 0.7592 |
| NFL | F2 | veto30 | log_loss | 1.951746 [1.221786, 2.546709] | 0.0050 | 0.7592 |
| POOLED | F2 | gbdt_lgbm | brier | 0.213115 [0.152680, 0.285506] | 0.0050 | 0.7592 |
| POOLED | F2 | gbdt_lgbm | log_loss | 2.235202 [1.454170, 2.857378] | 0.0050 | 0.7592 |
| POOLED | F2 | gbdt_cat | brier | 0.210714 [0.156146, 0.269789] | 0.0050 | 0.7592 |
| POOLED | F2 | gbdt_cat | log_loss | 1.640357 [1.197905, 2.134639] | 0.0050 | 0.7592 |
| POOLED | F2 | resnet_ens5 | brier | 0.044546 [0.001008, 0.078934] | 0.0871 | 1.0000 |
| POOLED | F2 | resnet_ens5 | log_loss | 0.402070 [0.119994, 0.669737] | 0.0138 | 1.0000 |
| POOLED | F2 | veto30 | brier | 0.199749 [0.141491, 0.263341] | 0.0050 | 0.7592 |
| POOLED | F2 | veto30 | log_loss | 1.942666 [1.221595, 2.541993] | 0.0050 | 0.7592 |

## Post-fee ROI cells
| group | fold | strategy | n selected | ROI | game 95% CI | date 95% CI | date BH q | date Holm p |
|---|---|---|---|---:|---:|---:|---:|
| NHL | F1 | market_taker | 0 | NA | NA | NA | NA | NA |
| NHL | F1 | market_maker_stress | 0 | NA | NA | NA | NA | NA |
| NHL | F1 | gbdt_lgbm_taker | 68 | -0.0813 | ['-0.2672', '0.1103'] | ['-0.2687', '0.1094'] | 0.4704 | NA |
| NHL | F1 | gbdt_lgbm_maker_stress | 68 | -0.0677 | ['-0.2508', '0.1225'] | ['-0.2456', '0.1240'] | 0.6386 | NA |
| NHL | F1 | gbdt_cat_taker | 68 | -0.0813 | ['-0.2575', '0.0957'] | ['-0.2615', '0.1109'] | 0.5603 | NA |
| NHL | F1 | gbdt_cat_maker_stress | 68 | -0.0677 | ['-0.2525', '0.1150'] | ['-0.2537', '0.1097'] | 0.5616 | NA |
| NHL | F1 | resnet_ens5_taker | 8 | -0.2904 | ['-0.8253', '0.2599'] | ['-0.8253', '0.2657'] | 0.4359 | NA |
| NHL | F1 | resnet_ens5_maker_stress | 8 | -0.2802 | ['-0.8228', '0.2749'] | ['-0.8211', '0.2833'] | 0.4209 | NA |
| NHL | F1 | veto30_taker | 68 | -0.0813 | ['-0.2659', '0.1103'] | ['-0.2603', '0.1031'] | 0.5610 | NA |
| NHL | F1 | veto30_maker_stress | 68 | -0.0677 | ['-0.2447', '0.1358'] | ['-0.2608', '0.1088'] | 0.6386 | NA |
| NFL | F1 | market_taker | 0 | NA | NA | NA | NA | NA |
| NFL | F1 | market_maker_stress | 0 | NA | NA | NA | NA | NA |
| NFL | F1 | gbdt_lgbm_taker | 1742 | -0.0818 | ['-0.1369', '-0.0299'] | ['-0.1392', '-0.0240'] | 0.0216 | NA |
| NFL | F1 | gbdt_lgbm_maker_stress | 1742 | -0.0678 | ['-0.1226', '-0.0143'] | ['-0.1245', '0.0010'] | 0.0936 | NA |
| NFL | F1 | gbdt_cat_taker | 1696 | -0.0817 | ['-0.1350', '-0.0262'] | ['-0.1391', '-0.0233'] | 0.0216 | NA |
| NFL | F1 | gbdt_cat_maker_stress | 1697 | -0.0672 | ['-0.1242', '-0.0132'] | ['-0.1277', '-0.0050'] | 0.0587 | NA |
| NFL | F1 | resnet_ens5_taker | 256 | 0.0937 | ['-0.0692', '0.2484'] | ['-0.0917', '0.2519'] | 0.4399 | NA |
| NFL | F1 | resnet_ens5_maker_stress | 261 | 0.1066 | ['-0.0592', '0.2524'] | ['-0.0678', '0.2583'] | 0.3467 | NA |
| NFL | F1 | veto30_taker | 1629 | -0.0785 | ['-0.1344', '-0.0214'] | ['-0.1391', '-0.0085'] | 0.0531 | NA |
| NFL | F1 | veto30_maker_stress | 1643 | -0.0656 | ['-0.1220', '-0.0119'] | ['-0.1318', '0.0028'] | 0.1129 | NA |
| POOLED | F1 | market_taker | 0 | NA | NA | NA | NA | NA |
| POOLED | F1 | market_maker_stress | 0 | NA | NA | NA | NA | NA |
| POOLED | F1 | gbdt_lgbm_taker | 1810 | -0.0818 | ['-0.1338', '-0.0303'] | ['-0.1401', '-0.0197'] | 0.0327 | NA |
| POOLED | F1 | gbdt_lgbm_maker_stress | 1810 | -0.0678 | ['-0.1225', '-0.0138'] | ['-0.1262', '-0.0088'] | 0.0654 | NA |
| POOLED | F1 | gbdt_cat_taker | 1763 | -0.0827 | ['-0.1371', '-0.0331'] | ['-0.1402', '-0.0179'] | 0.0430 | NA |
| POOLED | F1 | gbdt_cat_maker_stress | 1766 | -0.0702 | ['-0.1280', '-0.0143'] | ['-0.1258', '-0.0061'] | 0.0654 | NA |
| POOLED | F1 | resnet_ens5_taker | 574 | -0.0199 | ['-0.1237', '0.0730'] | ['-0.1226', '0.0699'] | 0.7080 | NA |
| POOLED | F1 | resnet_ens5_maker_stress | 581 | -0.0089 | ['-0.1139', '0.0941'] | ['-0.1153', '0.0847'] | 0.8844 | NA |
| POOLED | F1 | veto30_taker | 1725 | -0.0753 | ['-0.1307', '-0.0227'] | ['-0.1343', '-0.0061'] | 0.0684 | NA |
| POOLED | F1 | veto30_maker_stress | 1742 | -0.0626 | ['-0.1194', '-0.0074'] | ['-0.1239', '0.0015'] | 0.0996 | NA |
| NHL | F2 | market_taker | 0 | NA | NA | NA | NA | NA |
| NHL | F2 | market_maker_stress | 0 | NA | NA | NA | NA | NA |
| NHL | F2 | gbdt_lgbm_taker | 68 | 0.0535 | ['-0.0919', '0.1816'] | ['-0.0846', '0.1893'] | 0.5905 | NA |
| NHL | F2 | gbdt_lgbm_maker_stress | 68 | 0.0685 | ['-0.0729', '0.1971'] | ['-0.0602', '0.1997'] | 0.4128 | NA |
| NHL | F2 | gbdt_cat_taker | 64 | 0.0548 | ['-0.0820', '0.2018'] | ['-0.0906', '0.1987'] | 0.6115 | NA |
| NHL | F2 | gbdt_cat_maker_stress | 64 | 0.0698 | ['-0.0748', '0.2123'] | ['-0.0791', '0.1999'] | 0.4851 | NA |
| NHL | F2 | resnet_ens5_taker | 4 | -0.2127 | ['-1.0000', '0.6023'] | ['-1.0000', '0.5878'] | 0.7079 | NA |
| NHL | F2 | resnet_ens5_maker_stress | 5 | -0.3644 | ['-1.0000', '0.3011'] | ['-1.0000', '0.3204'] | 0.3854 | NA |
| NHL | F2 | veto30_taker | 58 | 0.0283 | ['-0.1430', '0.1875'] | ['-0.1388', '0.1781'] | 0.7721 | NA |
| NHL | F2 | veto30_maker_stress | 58 | 0.0431 | ['-0.1264', '0.2042'] | ['-0.1288', '0.1992'] | 0.6770 | NA |
| NFL | F2 | market_taker | 0 | NA | NA | NA | NA | NA |
| NFL | F2 | market_maker_stress | 0 | NA | NA | NA | NA | NA |
| NFL | F2 | gbdt_lgbm_taker | 1527 | -0.1025 | ['-0.1829', '-0.0251'] | ['-0.1781', '-0.0257'] | 0.0182 | NA |
| NFL | F2 | gbdt_lgbm_maker_stress | 1527 | -0.0865 | ['-0.1600', '-0.0137'] | ['-0.1689', '-0.0112'] | 0.0561 | NA |
| NFL | F2 | gbdt_cat_taker | 1262 | -0.1046 | ['-0.1883', '-0.0239'] | ['-0.1992', '-0.0203'] | 0.0467 | NA |
| NFL | F2 | gbdt_cat_maker_stress | 1266 | -0.0872 | ['-0.1713', '-0.0058'] | ['-0.1809', '-0.0031'] | 0.0805 | NA |
| NFL | F2 | resnet_ens5_taker | 175 | -0.1459 | ['-0.3150', '0.0192'] | ['-0.2962', '0.0244'] | 0.1712 | NA |
| NFL | F2 | resnet_ens5_maker_stress | 176 | -0.1367 | ['-0.3174', '0.0336'] | ['-0.2959', '0.0448'] | 0.2023 | NA |
| NFL | F2 | veto30_taker | 1445 | -0.1091 | ['-0.1810', '-0.0344'] | ['-0.1888', '-0.0303'] | 0.0216 | NA |
| NFL | F2 | veto30_maker_stress | 1445 | -0.0931 | ['-0.1725', '-0.0208'] | ['-0.1741', '-0.0138'] | 0.0498 | NA |
| POOLED | F2 | market_taker | 0 | NA | NA | NA | NA | NA |
| POOLED | F2 | market_maker_stress | 0 | NA | NA | NA | NA | NA |
| POOLED | F2 | gbdt_lgbm_taker | 1595 | -0.0943 | ['-0.1616', '-0.0244'] | ['-0.1680', '-0.0192'] | 0.0498 | NA |
| POOLED | F2 | gbdt_lgbm_maker_stress | 1595 | -0.0783 | ['-0.1470', '-0.0102'] | ['-0.1551', '-0.0023'] | 0.0805 | NA |
| POOLED | F2 | gbdt_cat_taker | 1505 | -0.0947 | ['-0.1687', '-0.0253'] | ['-0.1680', '-0.0256'] | 0.0216 | NA |
| POOLED | F2 | gbdt_cat_maker_stress | 1507 | -0.0776 | ['-0.1511', '-0.0049'] | ['-0.1458', '-0.0058'] | 0.0805 | NA |
| POOLED | F2 | resnet_ens5_taker | 241 | -0.0527 | ['-0.2597', '0.1612'] | ['-0.2931', '0.1361'] | 0.7003 | NA |
| POOLED | F2 | resnet_ens5_maker_stress | 242 | -0.0333 | ['-0.2522', '0.1628'] | ['-0.2991', '0.1489'] | 0.7995 | NA |
| POOLED | F2 | veto30_taker | 1530 | -0.1021 | ['-0.1754', '-0.0268'] | ['-0.1811', '-0.0281'] | 0.0292 | NA |
| POOLED | F2 | veto30_maker_stress | 1530 | -0.0860 | ['-0.1616', '-0.0137'] | ['-0.1652', '-0.0099'] | 0.0531 | NA |
| NHL | F1 | market_taker | 0 | NA | NA | NA | NA | NA |
| NHL | F1 | market_maker_stress | 0 | NA | NA | NA | NA | NA |
| NHL | F1 | gbdt_lgbm_taker | 2 | -1.0000 | ['-1.0000', '-1.0000'] | ['-1.0000', '-1.0000'] | 0.4704 | NA |
| NHL | F1 | gbdt_lgbm_maker_stress | 2 | -1.0000 | ['-1.0000', '-1.0000'] | ['-1.0000', '-1.0000'] | 0.6386 | NA |
| NHL | F1 | gbdt_cat_taker | 2 | -1.0000 | ['-1.0000', '-1.0000'] | ['-1.0000', '-1.0000'] | 0.5603 | NA |
| NHL | F1 | gbdt_cat_maker_stress | 2 | -1.0000 | ['-1.0000', '-1.0000'] | ['-1.0000', '-1.0000'] | 0.5616 | NA |
| NHL | F1 | resnet_ens5_taker | 2 | -1.0000 | ['-1.0000', '-1.0000'] | ['-1.0000', '-1.0000'] | 0.4359 | NA |
| NHL | F1 | resnet_ens5_maker_stress | 2 | -1.0000 | ['-1.0000', '-1.0000'] | ['-1.0000', '-1.0000'] | 0.4209 | NA |
| NHL | F1 | veto30_taker | 2 | -1.0000 | ['-1.0000', '-1.0000'] | ['-1.0000', '-1.0000'] | 0.5610 | NA |
| NHL | F1 | veto30_maker_stress | 2 | -1.0000 | ['-1.0000', '-1.0000'] | ['-1.0000', '-1.0000'] | 0.6386 | NA |
| NFL | F1 | market_taker | 0 | NA | NA | NA | NA | NA |
| NFL | F1 | market_maker_stress | 0 | NA | NA | NA | NA | NA |
| NFL | F1 | gbdt_lgbm_taker | 637 | -0.0015 | ['-0.0902', '0.0953'] | ['-0.1038', '0.0894'] | 0.0216 | NA |
| NFL | F1 | gbdt_lgbm_maker_stress | 637 | 0.0139 | ['-0.0816', '0.1058'] | ['-0.0922', '0.1055'] | 0.0936 | NA |
| NFL | F1 | gbdt_cat_taker | 637 | -0.0015 | ['-0.0973', '0.0887'] | ['-0.1055', '0.0809'] | 0.0216 | NA |
| NFL | F1 | gbdt_cat_maker_stress | 637 | 0.0139 | ['-0.0807', '0.1107'] | ['-0.0911', '0.1033'] | 0.0587 | NA |
| NFL | F1 | resnet_ens5_taker | 295 | 0.1175 | ['-0.0512', '0.2946'] | ['-0.0352', '0.2614'] | 0.4399 | NA |
| NFL | F1 | resnet_ens5_maker_stress | 302 | 0.1329 | ['-0.0324', '0.2927'] | ['-0.0247', '0.2597'] | 0.3467 | NA |
| NFL | F1 | veto30_taker | 626 | 0.0017 | ['-0.0912', '0.0963'] | ['-0.1055', '0.0946'] | 0.0531 | NA |
| NFL | F1 | veto30_maker_stress | 626 | 0.0172 | ['-0.0755', '0.1050'] | ['-0.0970', '0.1191'] | 0.1129 | NA |
| POOLED | F1 | market_taker | 0 | NA | NA | NA | NA | NA |
| POOLED | F1 | market_maker_stress | 0 | NA | NA | NA | NA | NA |
| POOLED | F1 | gbdt_lgbm_taker | 639 | -0.0049 | ['-0.0980', '0.0918'] | ['-0.1086', '0.0829'] | 0.0327 | NA |
| POOLED | F1 | gbdt_lgbm_maker_stress | 639 | 0.0104 | ['-0.0849', '0.1039'] | ['-0.0927', '0.1015'] | 0.0654 | NA |
| POOLED | F1 | gbdt_cat_taker | 616 | -0.0039 | ['-0.1044', '0.0841'] | ['-0.1167', '0.0796'] | 0.0430 | NA |
| POOLED | F1 | gbdt_cat_maker_stress | 616 | 0.0113 | ['-0.0903', '0.1043'] | ['-0.0952', '0.0976'] | 0.0654 | NA |
| POOLED | F1 | resnet_ens5_taker | 238 | 0.0476 | ['-0.1389', '0.2307'] | ['-0.1159', '0.1870'] | 0.7080 | NA |
| POOLED | F1 | resnet_ens5_maker_stress | 238 | 0.0646 | ['-0.1265', '0.2328'] | ['-0.1011', '0.2018'] | 0.8844 | NA |
| POOLED | F1 | veto30_taker | 636 | -0.0041 | ['-0.0952', '0.0877'] | ['-0.1180', '0.0835'] | 0.0684 | NA |
| POOLED | F1 | veto30_maker_stress | 636 | 0.0112 | ['-0.0749', '0.1014'] | ['-0.1000', '0.1077'] | 0.0996 | NA |
| NHL | F2 | market_taker | 0 | NA | NA | NA | NA | NA |
| NHL | F2 | market_maker_stress | 0 | NA | NA | NA | NA | NA |
| NHL | F2 | gbdt_lgbm_taker | 3 | -0.0829 | ['-1.0000', '0.4002'] | ['-1.0000', '0.4002'] | 0.5905 | NA |
| NHL | F2 | gbdt_lgbm_maker_stress | 3 | -0.0701 | ['-1.0000', '0.4201'] | ['-1.0000', '0.4201'] | 0.4128 | NA |
| NHL | F2 | gbdt_cat_taker | 3 | -0.0829 | ['-1.0000', '0.4002'] | ['-1.0000', '0.4002'] | 0.6115 | NA |
| NHL | F2 | gbdt_cat_maker_stress | 3 | -0.0701 | ['-1.0000', '0.4201'] | ['-1.0000', '0.4201'] | 0.4851 | NA |
| NHL | F2 | resnet_ens5_taker | 0 | NA | NA | NA | NA | NA |
| NHL | F2 | resnet_ens5_maker_stress | 0 | NA | NA | NA | NA | NA |
| NHL | F2 | veto30_taker | 3 | -0.0829 | ['-1.0000', '0.4002'] | ['-1.0000', '0.4002'] | 0.7721 | NA |
| NHL | F2 | veto30_maker_stress | 3 | -0.0701 | ['-1.0000', '0.4201'] | ['-1.0000', '0.4201'] | 0.6770 | NA |
| NFL | F2 | market_taker | 0 | NA | NA | NA | NA | NA |
| NFL | F2 | market_maker_stress | 0 | NA | NA | NA | NA | NA |
| NFL | F2 | gbdt_lgbm_taker | 538 | -0.0675 | ['-0.2067', '0.0579'] | ['-0.2166', '0.0567'] | 0.0182 | NA |
| NFL | F2 | gbdt_lgbm_maker_stress | 538 | -0.0507 | ['-0.1874', '0.0803'] | ['-0.2090', '0.0689'] | 0.0561 | NA |
| NFL | F2 | gbdt_cat_taker | 537 | -0.0680 | ['-0.2046', '0.0508'] | ['-0.2181', '0.0433'] | 0.0467 | NA |
| NFL | F2 | gbdt_cat_maker_stress | 537 | -0.0512 | ['-0.1892', '0.0689'] | ['-0.2001', '0.0762'] | 0.0805 | NA |
| NFL | F2 | resnet_ens5_taker | 320 | -0.0513 | ['-0.2168', '0.1128'] | ['-0.2591', '0.0990'] | 0.1712 | NA |
| NFL | F2 | resnet_ens5_maker_stress | 321 | -0.0323 | ['-0.2066', '0.1339'] | ['-0.2153', '0.1272'] | 0.2023 | NA |
| NFL | F2 | veto30_taker | 516 | -0.0766 | ['-0.2135', '0.0627'] | ['-0.2411', '0.0462'] | 0.0216 | NA |
| NFL | F2 | veto30_maker_stress | 516 | -0.0598 | ['-0.1947', '0.0733'] | ['-0.2162', '0.0631'] | 0.0498 | NA |
| POOLED | F2 | market_taker | 0 | NA | NA | NA | NA | NA |
| POOLED | F2 | market_maker_stress | 0 | NA | NA | NA | NA | NA |
| POOLED | F2 | gbdt_lgbm_taker | 541 | -0.0676 | ['-0.2097', '0.0541'] | ['-0.2092', '0.0514'] | 0.0498 | NA |
| POOLED | F2 | gbdt_lgbm_maker_stress | 541 | -0.0508 | ['-0.1811', '0.0721'] | ['-0.2058', '0.0711'] | 0.0805 | NA |
| POOLED | F2 | gbdt_cat_taker | 479 | -0.1056 | ['-0.2435', '0.0313'] | ['-0.2379', '0.0269'] | 0.0216 | NA |
| POOLED | F2 | gbdt_cat_maker_stress | 480 | -0.0913 | ['-0.2282', '0.0480'] | ['-0.2442', '0.0328'] | 0.0805 | NA |
| POOLED | F2 | resnet_ens5_taker | 67 | -0.2904 | ['-0.5695', '0.0315'] | ['-0.5619', '-0.0348'] | 0.7003 | NA |
| POOLED | F2 | resnet_ens5_maker_stress | 69 | -0.2464 | ['-0.5371', '0.0779'] | ['-0.5231', '0.0029'] | 0.7995 | NA |
| POOLED | F2 | veto30_taker | 531 | -0.0723 | ['-0.2078', '0.0475'] | ['-0.2325', '0.0509'] | 0.0292 | NA |
| POOLED | F2 | veto30_maker_stress | 531 | -0.0555 | ['-0.1933', '0.0809'] | ['-0.2108', '0.0669'] | 0.0531 | NA |

## Gate assessment
- EDGE candidate cells (resnet_ens5 taker, positive ROI, date CI>0, BH q<=0.05): []
- DEPLOYABLE FIX candidate cells (resnet_ens5 improved on market log-loss/tail ECE in both folds): see JSON
- F3 zero-refit: Dec 2026 real-ask legs scored with market (ask) predictions only; no auditable feature mapping for a zero-refit model prediction

## Reproducibility
- Script: `fbq280_residual_market_logit_tabular_resnet_heteroskedastic_veto.py`; compact metrics: `fbq280_residual_market_logit_tabular_resnet_heteroskedastic_veto.json`.
- ROI quotes are historical sportsbook implied-price proxies, not executable Kalshi asks.
- No raw prediction dumps retained; no SQLite write connections were opened.
