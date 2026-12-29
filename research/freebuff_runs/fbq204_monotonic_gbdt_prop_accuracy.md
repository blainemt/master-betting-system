# FBQ-204 Monotonic-Constrained GBDT Prop Accuracy

## Verdict
**NO EDGE.** Constrained models did not beat unconstrained GBDTs consistently, and GH-008 conformal taker/maker gates accepted zero rows, so no post-fee ROI edge was estimable.

## Data and method
- Full chronological folds: F1 2023-24 -> 2024-25, F2 2023-24 + 2024-25 -> 2025-26, and NHL F3 through available 2026-27 YTD; zero `gid` overlap by season; Nov 28-29 excluded.
- NBA uses `fs_nba_base.parquet`; NHL uses the verified derived line-level `fs_nhl_contracts_features.parquet` because `fs_nhl_dataset.parquet` has no market lines or prices.
- Models are XGBoost, LightGBM, and CatBoost with `logit(p_mkt)` as an offset; each has unconstrained and constrained variants.
- Verified proxies: NBA `min_mean` for minutes and `pace_game` for pace; NHL `toi_prior` for minutes and rolling team scoring for team-total context. `team_total`, `opp_pace`, and `minutes_proj` are unavailable.
- CIs use 1,000 game- and date-clustered bootstrap replicates. BH and Holm corrections span all date-clustered tested cells.
- The GH-008 conformal lower bound was trained only on the final 20% date slice of each training window; all reported gated counts are zero, so ROI cells are `NA`, not zero.

## Primary metrics

| Sport | Fold | Model | Slice | n | Brier | Log loss | ECE | Delta Brier vs market (date CI) | BH q | Holm p | Taker gated ROI (date CI) |
|---|---|---|---|---:|---:|---:|---:|---|---:|---:|---|
| NBA_main | F1 | market | overall | 25256 | 0.244754 | 0.682423 | 0.015790 | +0.000000 [+0.000000, +0.000000] | 1.0000 | 1.0000 | +nan% [+nan%, +nan%] n=0 |
| NBA_main | F1 | xgboost_free | overall | 25256 | 0.245310 | 0.683570 | 0.013864 | +0.000556 [+0.000040, +0.001037] | 0.0700 | 1.0000 | +nan% [+nan%, +nan%] n=0 |
| NBA_main | F1 | xgboost_mono | overall | 25256 | 0.245445 | 0.683843 | 0.014504 | +0.000691 [+0.000172, +0.001172] | 0.0152 | 0.7040 | +nan% [+nan%, +nan%] n=0 |
| NBA_main | F1 | lightgbm_free | overall | 25256 | 0.246012 | 0.685036 | 0.020110 | +0.001258 [+0.000680, +0.001833] | 0.0000 | 0.0000 | +nan% [+nan%, +nan%] n=0 |
| NBA_main | F1 | lightgbm_mono | overall | 25256 | 0.246030 | 0.685062 | 0.021237 | +0.001275 [+0.000745, +0.001852] | 0.0000 | 0.0000 | +nan% [+nan%, +nan%] n=0 |
| NBA_main | F1 | catboost_free | overall | 25256 | 0.245116 | 0.683177 | 0.012678 | +0.000362 [-0.000082, +0.000776] | 0.1635 | 1.0000 | +nan% [+nan%, +nan%] n=0 |
| NBA_main | F1 | catboost_mono | overall | 25256 | 0.245057 | 0.683053 | 0.010598 | +0.000303 [-0.000125, +0.000713] | 0.2114 | 1.0000 | +nan% [+nan%, +nan%] n=0 |
| NBA_main | F2 | market | overall | 23975 | 0.245371 | 0.683785 | 0.016188 | +0.000000 [+0.000000, +0.000000] | 1.0000 | 1.0000 | +nan% [+nan%, +nan%] n=0 |
| NBA_main | F2 | xgboost_free | overall | 23975 | 0.245307 | 0.683664 | 0.007753 | -0.000064 [-0.000405, +0.000300] | 0.9444 | 1.0000 | +nan% [+nan%, +nan%] n=0 |
| NBA_main | F2 | xgboost_mono | overall | 23975 | 0.245244 | 0.683537 | 0.003499 | -0.000126 [-0.000462, +0.000228] | 0.6280 | 1.0000 | +nan% [+nan%, +nan%] n=0 |
| NBA_main | F2 | lightgbm_free | overall | 23975 | 0.245300 | 0.683647 | 0.007528 | -0.000071 [-0.000468, +0.000379] | 0.9444 | 1.0000 | +nan% [+nan%, +nan%] n=0 |
| NBA_main | F2 | lightgbm_mono | overall | 23975 | 0.245522 | 0.684101 | 0.008553 | +0.000151 [-0.000257, +0.000582] | 0.6162 | 1.0000 | +nan% [+nan%, +nan%] n=0 |
| NBA_main | F2 | catboost_free | overall | 23975 | 0.245125 | 0.683283 | 0.004720 | -0.000245 [-0.000585, +0.000103] | 0.2247 | 1.0000 | +nan% [+nan%, +nan%] n=0 |
| NBA_main | F2 | catboost_mono | overall | 23975 | 0.245032 | 0.683087 | 0.002721 | -0.000339 [-0.000646, +0.000007] | 0.1026 | 1.0000 | +nan% [+nan%, +nan%] n=0 |
| NHL | F1 | market | overall | 3035 | 0.244195 | 0.681334 | 0.016453 | +0.000000 [+0.000000, +0.000000] | 1.0000 | 1.0000 | +nan% [+nan%, +nan%] n=0 |
| NHL | F1 | xgboost_free | overall | 3035 | 0.249631 | 0.692849 | 0.041576 | +0.005435 [+0.002834, +0.008017] | 0.0000 | 0.0000 | +nan% [+nan%, +nan%] n=0 |
| NHL | F1 | xgboost_mono | overall | 3035 | 0.249417 | 0.692677 | 0.046723 | +0.005222 [+0.002201, +0.008036] | 0.0000 | 0.0000 | +nan% [+nan%, +nan%] n=0 |
| NHL | F1 | lightgbm_free | overall | 3035 | 0.257547 | 0.710259 | 0.078026 | +0.013351 [+0.009053, +0.017823] | 0.0000 | 0.0000 | +nan% [+nan%, +nan%] n=0 |
| NHL | F1 | lightgbm_mono | overall | 3035 | 0.256729 | 0.709137 | 0.085852 | +0.012534 [+0.008031, +0.016585] | 0.0000 | 0.0000 | +nan% [+nan%, +nan%] n=0 |
| NHL | F1 | catboost_free | overall | 3035 | 0.249693 | 0.692795 | 0.050738 | +0.005498 [+0.003072, +0.007911] | 0.0000 | 0.0000 | +nan% [+nan%, +nan%] n=0 |
| NHL | F1 | catboost_mono | overall | 3035 | 0.250559 | 0.695149 | 0.051875 | +0.006363 [+0.003251, +0.009234] | 0.0000 | 0.0000 | +nan% [+nan%, +nan%] n=0 |
| NHL | F2 | market | overall | 3093 | 0.240934 | 0.674689 | 0.035159 | +0.000000 [+0.000000, +0.000000] | 1.0000 | 1.0000 | +nan% [+nan%, +nan%] n=0 |
| NHL | F2 | xgboost_free | overall | 3093 | 0.243003 | 0.679109 | 0.022510 | +0.002069 [-0.000650, +0.004753] | 0.2114 | 1.0000 | +nan% [+nan%, +nan%] n=0 |
| NHL | F2 | xgboost_mono | overall | 3093 | 0.243133 | 0.679339 | 0.022732 | +0.002199 [-0.000546, +0.005034] | 0.1600 | 1.0000 | +nan% [+nan%, +nan%] n=0 |
| NHL | F2 | lightgbm_free | overall | 3093 | 0.245639 | 0.685079 | 0.031126 | +0.004705 [+0.001419, +0.008157] | 0.0116 | 0.5400 | +nan% [+nan%, +nan%] n=0 |
| NHL | F2 | lightgbm_mono | overall | 3093 | 0.245331 | 0.684304 | 0.035708 | +0.004397 [+0.001277, +0.007697] | 0.0041 | 0.2000 | +nan% [+nan%, +nan%] n=0 |
| NHL | F2 | catboost_free | overall | 3093 | 0.243388 | 0.680003 | 0.027660 | +0.002454 [-0.000248, +0.005088] | 0.1268 | 1.0000 | +nan% [+nan%, +nan%] n=0 |
| NHL | F2 | catboost_mono | overall | 3093 | 0.243634 | 0.680436 | 0.034040 | +0.002700 [+0.000537, +0.004864] | 0.0079 | 0.3760 | +nan% [+nan%, +nan%] n=0 |
| NHL | F3 | market | overall | 4147 | 0.232835 | 0.657373 | 0.019811 | +0.000000 [+0.000000, +0.000000] | 1.0000 | 1.0000 | +nan% [+nan%, +nan%] n=0 |
| NHL | F3 | xgboost_free | overall | 4147 | 0.235237 | 0.662384 | 0.018195 | +0.002401 [+0.000121, +0.004571] | 0.0708 | 1.0000 | +nan% [+nan%, +nan%] n=0 |
| NHL | F3 | xgboost_mono | overall | 4147 | 0.234700 | 0.661294 | 0.026182 | +0.001865 [+0.000191, +0.003659] | 0.0642 | 1.0000 | +nan% [+nan%, +nan%] n=0 |
| NHL | F3 | lightgbm_free | overall | 4147 | 0.237460 | 0.667392 | 0.020952 | +0.004625 [+0.002241, +0.007011] | 0.0000 | 0.0000 | +nan% [+nan%, +nan%] n=0 |
| NHL | F3 | lightgbm_mono | overall | 4147 | 0.236432 | 0.665261 | 0.025053 | +0.003596 [+0.001507, +0.005168] | 0.0079 | 0.3760 | +nan% [+nan%, +nan%] n=0 |
| NHL | F3 | catboost_free | overall | 4147 | 0.238194 | 0.668939 | 0.028503 | +0.005359 [+0.003228, +0.007072] | 0.0000 | 0.0000 | +nan% [+nan%, +nan%] n=0 |
| NHL | F3 | catboost_mono | overall | 4147 | 0.237935 | 0.668249 | 0.036414 | +0.005100 [+0.003762, +0.006703] | 0.0000 | 0.0000 | +nan% [+nan%, +nan%] n=0 |
| NBA_alt_yes | F1 | market | overall | 84233 | 0.160595 | 0.489083 | 0.005722 | +0.000000 [+0.000000, +0.000000] | 1.0000 | 1.0000 | +nan% [+nan%, +nan%] n=0 |
| NBA_alt_yes | F1 | market | tail_p85 | 24320 | 0.069972 | 0.261643 | 0.006000 | +0.000000 [+0.000000, +0.000000] | 1.0000 | 1.0000 | +nan% [+nan%, +nan%] n=0 |
| NBA_alt_yes | F1 | xgboost_free | overall | 84233 | 0.160323 | 0.487117 | 0.005129 | -0.000272 [-0.000744, +0.000201] | 0.3282 | 1.0000 | +nan% [+nan%, +nan%] n=0 |
| NBA_alt_yes | F1 | xgboost_free | tail_p85 | 25451 | 0.068334 | 0.255180 | 0.005451 | -0.000981 [-0.001181, -0.000790] | 0.0000 | 0.0000 | +nan% [+nan%, +nan%] n=0 |
| NBA_alt_yes | F1 | xgboost_mono | overall | 84233 | 0.160272 | 0.487020 | 0.005232 | -0.000323 [-0.000785, +0.000147] | 0.2224 | 1.0000 | +nan% [+nan%, +nan%] n=0 |
| NBA_alt_yes | F1 | xgboost_mono | tail_p85 | 25506 | 0.068431 | 0.255537 | 0.005428 | -0.000984 [-0.001178, -0.000803] | 0.0000 | 0.0000 | +nan% [+nan%, +nan%] n=0 |
| NBA_alt_yes | F1 | lightgbm_free | overall | 84233 | 0.160594 | 0.487656 | 0.004741 | -0.000002 [-0.000514, +0.000559] | 1.0000 | 1.0000 | +nan% [+nan%, +nan%] n=0 |
| NBA_alt_yes | F1 | lightgbm_free | tail_p85 | 25972 | 0.069251 | 0.257683 | 0.003793 | -0.001046 [-0.001261, -0.000835] | 0.0000 | 0.0000 | +nan% [+nan%, +nan%] n=0 |
| NBA_alt_yes | F1 | lightgbm_mono | overall | 84233 | 0.160618 | 0.487732 | 0.005483 | +0.000023 [-0.000526, +0.000583] | 1.0000 | 1.0000 | +nan% [+nan%, +nan%] n=0 |
| NBA_alt_yes | F1 | lightgbm_mono | tail_p85 | 25861 | 0.069791 | 0.258988 | 0.002834 | -0.001027 [-0.001236, -0.000831] | 0.0000 | 0.0000 | +nan% [+nan%, +nan%] n=0 |
| NBA_alt_yes | F1 | catboost_free | overall | 84233 | 0.160288 | 0.487198 | 0.004818 | -0.000308 [-0.000838, +0.000253] | 0.3613 | 1.0000 | +nan% [+nan%, +nan%] n=0 |
| NBA_alt_yes | F1 | catboost_free | tail_p85 | 25583 | 0.069062 | 0.257458 | 0.005897 | -0.000851 [-0.001059, -0.000640] | 0.0000 | 0.0000 | +nan% [+nan%, +nan%] n=0 |
| NBA_alt_yes | F1 | catboost_mono | overall | 84233 | 0.160275 | 0.487129 | 0.004420 | -0.000320 [-0.000859, +0.000261] | 0.3613 | 1.0000 | +nan% [+nan%, +nan%] n=0 |
| NBA_alt_yes | F1 | catboost_mono | tail_p85 | 25679 | 0.068713 | 0.256692 | 0.005852 | -0.000842 [-0.001066, -0.000646] | 0.0000 | 0.0000 | +nan% [+nan%, +nan%] n=0 |
| NBA_alt_yes | F2 | market | overall | 81883 | 0.160600 | 0.488778 | 0.005105 | +0.000000 [+0.000000, +0.000000] | 1.0000 | 1.0000 | +nan% [+nan%, +nan%] n=0 |
| NBA_alt_yes | F2 | market | tail_p85 | 23447 | 0.067325 | 0.254792 | 0.008888 | +0.000000 [+0.000000, +0.000000] | 1.0000 | 1.0000 | +nan% [+nan%, +nan%] n=0 |
| NBA_alt_yes | F2 | xgboost_free | overall | 81883 | 0.159681 | 0.485141 | 0.004886 | -0.000919 [-0.001308, -0.000538] | 0.0000 | 0.0000 | +nan% [+nan%, +nan%] n=0 |
| NBA_alt_yes | F2 | xgboost_free | tail_p85 | 25559 | 0.068028 | 0.254444 | 0.003243 | -0.001207 [-0.001448, -0.000964] | 0.0000 | 0.0000 | +nan% [+nan%, +nan%] n=0 |
| NBA_alt_yes | F2 | xgboost_mono | overall | 81883 | 0.159646 | 0.485111 | 0.004244 | -0.000953 [-0.001320, -0.000584] | 0.0000 | 0.0000 | +nan% [+nan%, +nan%] n=0 |
| NBA_alt_yes | F2 | xgboost_mono | tail_p85 | 25604 | 0.068922 | 0.256804 | 0.003538 | -0.001180 [-0.001412, -0.000933] | 0.0000 | 0.0000 | +nan% [+nan%, +nan%] n=0 |
| NBA_alt_yes | F2 | lightgbm_free | overall | 81883 | 0.159745 | 0.485264 | 0.005325 | -0.000854 [-0.001299, -0.000389] | 0.0000 | 0.0000 | +nan% [+nan%, +nan%] n=0 |
| NBA_alt_yes | F2 | lightgbm_free | tail_p85 | 25777 | 0.068885 | 0.256677 | 0.002855 | -0.001276 [-0.001527, -0.001012] | 0.0000 | 0.0000 | +nan% [+nan%, +nan%] n=0 |
| NBA_alt_yes | F2 | lightgbm_mono | overall | 81883 | 0.159825 | 0.485458 | 0.005475 | -0.000774 [-0.001250, -0.000312] | 0.0041 | 0.2000 | +nan% [+nan%, +nan%] n=0 |
| NBA_alt_yes | F2 | lightgbm_mono | tail_p85 | 25833 | 0.069033 | 0.257113 | 0.002688 | -0.001181 [-0.001439, -0.000919] | 0.0000 | 0.0000 | +nan% [+nan%, +nan%] n=0 |
| NBA_alt_yes | F2 | catboost_free | overall | 81883 | 0.159824 | 0.485577 | 0.004755 | -0.000776 [-0.001167, -0.000397] | 0.0000 | 0.0000 | +nan% [+nan%, +nan%] n=0 |
| NBA_alt_yes | F2 | catboost_free | tail_p85 | 25723 | 0.068751 | 0.256636 | 0.003434 | -0.001089 [-0.001313, -0.000845] | 0.0000 | 0.0000 | +nan% [+nan%, +nan%] n=0 |
| NBA_alt_yes | F2 | catboost_mono | overall | 81883 | 0.159878 | 0.485788 | 0.004473 | -0.000722 [-0.001093, -0.000368] | 0.0000 | 0.0000 | +nan% [+nan%, +nan%] n=0 |
| NBA_alt_yes | F2 | catboost_mono | tail_p85 | 25669 | 0.068581 | 0.256438 | 0.004017 | -0.001050 [-0.001267, -0.000817] | 0.0000 | 0.0000 | +nan% [+nan%, +nan%] n=0 |
| NBA_alt_no | F1 | market | overall | 201560 | 0.087725 | 0.286239 | 0.010133 | +0.000000 [+0.000000, +0.000000] | 1.0000 | 1.0000 | +nan% [+nan%, +nan%] n=0 |
| NBA_alt_no | F1 | market | tail_p85 | 137437 | 0.038035 | 0.151499 | 0.010986 | +0.000000 [+0.000000, +0.000000] | 1.0000 | 1.0000 | +nan% [+nan%, +nan%] n=0 |
| NBA_alt_no | F1 | xgboost_free | overall | 201560 | 0.087783 | 0.283972 | 0.006464 | +0.000058 [-0.000144, +0.000260] | 0.6345 | 1.0000 | +nan% [+nan%, +nan%] n=0 |
| NBA_alt_no | F1 | xgboost_free | tail_p85 | 134315 | 0.035285 | 0.140019 | 0.004746 | -0.000179 [-0.000233, -0.000125] | 0.0000 | 0.0000 | +nan% [+nan%, +nan%] n=0 |
| NBA_alt_no | F1 | xgboost_mono | overall | 201560 | 0.088057 | 0.285699 | 0.010084 | +0.000332 [+0.000126, +0.000530] | 0.0041 | 0.2000 | +nan% [+nan%, +nan%] n=0 |
| NBA_alt_no | F1 | xgboost_mono | tail_p85 | 134425 | 0.035663 | 0.142618 | 0.007126 | -0.000122 [-0.000169, -0.000073] | 0.0000 | 0.0000 | +nan% [+nan%, +nan%] n=0 |
| NBA_alt_no | F1 | lightgbm_free | overall | 201560 | 0.087978 | 0.284316 | 0.006926 | +0.000253 [+0.000041, +0.000459] | 0.0334 | 1.0000 | +nan% [+nan%, +nan%] n=0 |
| NBA_alt_no | F1 | lightgbm_free | tail_p85 | 134707 | 0.035857 | 0.141416 | 0.004707 | -0.000167 [-0.000229, -0.000107] | 0.0000 | 0.0000 | +nan% [+nan%, +nan%] n=0 |
| NBA_alt_no | F1 | lightgbm_mono | overall | 201560 | 0.088237 | 0.286135 | 0.010953 | +0.000512 [+0.000285, +0.000732] | 0.0000 | 0.0000 | +nan% [+nan%, +nan%] n=0 |
| NBA_alt_no | F1 | lightgbm_mono | tail_p85 | 134503 | 0.035979 | 0.143480 | 0.007564 | -0.000111 [-0.000171, -0.000057] | 0.0000 | 0.0000 | +nan% [+nan%, +nan%] n=0 |
| NBA_alt_no | F1 | catboost_free | overall | 201560 | 0.087916 | 0.284826 | 0.007889 | +0.000191 [-0.000043, +0.000410] | 0.1790 | 1.0000 | +nan% [+nan%, +nan%] n=0 |
| NBA_alt_no | F1 | catboost_free | tail_p85 | 134734 | 0.035789 | 0.142247 | 0.006176 | -0.000152 [-0.000217, -0.000087] | 0.0000 | 0.0000 | +nan% [+nan%, +nan%] n=0 |
| NBA_alt_no | F1 | catboost_mono | overall | 201560 | 0.088009 | 0.285639 | 0.009966 | +0.000284 [+0.000037, +0.000513] | 0.0510 | 1.0000 | +nan% [+nan%, +nan%] n=0 |
| NBA_alt_no | F1 | catboost_mono | tail_p85 | 134941 | 0.036184 | 0.144193 | 0.007605 | -0.000128 [-0.000195, -0.000065] | 0.0000 | 0.0000 | +nan% [+nan%, +nan%] n=0 |
| NBA_alt_no | F2 | market | overall | 191200 | 0.088999 | 0.290235 | 0.009927 | +0.000000 [+0.000000, +0.000000] | 1.0000 | 1.0000 | +nan% [+nan%, +nan%] n=0 |
| NBA_alt_no | F2 | market | tail_p85 | 128758 | 0.038744 | 0.153924 | 0.011022 | +0.000000 [+0.000000, +0.000000] | 1.0000 | 1.0000 | +nan% [+nan%, +nan%] n=0 |
| NBA_alt_no | F2 | xgboost_free | overall | 191200 | 0.088837 | 0.287134 | 0.006147 | -0.000162 [-0.000316, -0.000007] | 0.0708 | 1.0000 | +nan% [+nan%, +nan%] n=0 |
| NBA_alt_no | F2 | xgboost_free | tail_p85 | 125774 | 0.035914 | 0.141740 | 0.004380 | -0.000229 [-0.000284, -0.000172] | 0.0000 | 0.0000 | +nan% [+nan%, +nan%] n=0 |
| NBA_alt_no | F2 | xgboost_mono | overall | 191200 | 0.089005 | 0.288780 | 0.009866 | +0.000006 [-0.000154, +0.000168] | 1.0000 | 1.0000 | +nan% [+nan%, +nan%] n=0 |
| NBA_alt_no | F2 | xgboost_mono | tail_p85 | 125989 | 0.036344 | 0.144777 | 0.007385 | -0.000165 [-0.000209, -0.000118] | 0.0000 | 0.0000 | +nan% [+nan%, +nan%] n=0 |
| NBA_alt_no | F2 | lightgbm_free | overall | 191200 | 0.088840 | 0.286869 | 0.005403 | -0.000159 [-0.000339, +0.000017] | 0.1341 | 1.0000 | +nan% [+nan%, +nan%] n=0 |
| NBA_alt_no | F2 | lightgbm_free | tail_p85 | 125940 | 0.036049 | 0.141748 | 0.003898 | -0.000259 [-0.000325, -0.000193] | 0.0000 | 0.0000 | +nan% [+nan%, +nan%] n=0 |
| NBA_alt_no | F2 | lightgbm_mono | overall | 191200 | 0.089091 | 0.288939 | 0.009712 | +0.000091 [-0.000101, +0.000277] | 0.4774 | 1.0000 | +nan% [+nan%, +nan%] n=0 |
| NBA_alt_no | F2 | lightgbm_mono | tail_p85 | 126228 | 0.036455 | 0.145131 | 0.007516 | -0.000194 [-0.000243, -0.000144] | 0.0000 | 0.0000 | +nan% [+nan%, +nan%] n=0 |
| NBA_alt_no | F2 | catboost_free | overall | 191200 | 0.088994 | 0.287843 | 0.007164 | -0.000005 [-0.000187, +0.000178] | 1.0000 | 1.0000 | +nan% [+nan%, +nan%] n=0 |
| NBA_alt_no | F2 | catboost_free | tail_p85 | 125743 | 0.036029 | 0.142542 | 0.005394 | -0.000215 [-0.000265, -0.000157] | 0.0000 | 0.0000 | +nan% [+nan%, +nan%] n=0 |
| NBA_alt_no | F2 | catboost_mono | overall | 191200 | 0.089120 | 0.289122 | 0.009950 | +0.000121 [-0.000059, +0.000308] | 0.2884 | 1.0000 | +nan% [+nan%, +nan%] n=0 |
| NBA_alt_no | F2 | catboost_mono | tail_p85 | 125990 | 0.036499 | 0.145271 | 0.007629 | -0.000172 [-0.000219, -0.000121] | 0.0000 | 0.0000 | +nan% [+nan%, +nan%] n=0 |

## Reproducibility
- Metrics CSV: `fbq204_monotonic_gbdt_prop_accuracy_metrics.csv`.
- JSON contains the verified schema-derived feature lists, formulas, fold definitions, and all metric rows.
- No SQLite source was required; no database was opened.
