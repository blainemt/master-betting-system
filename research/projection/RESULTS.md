# Projection v4 — preregistered local study

All nine fixed markets, two candidates, global BH family of 18. Positive Δlogloss means market loss minus candidate loss. Cluster t intervals use equal-weight date means (odds_hist.report.comparison); bootstrap and point loss/Brier/ROI use pooled rows with whole-date resampling (5000, seed 20261021). The clustered t interval and BH q govern the confirmatory loss gate; the bootstrap interval is also reported. All line contracts enter proper scores; paper uses one outcome-independent modal strike, |p−p_mkt|≥.03, median decimal price. Market p is the median of independently no-vigged paired quotes. Pushes are excluded by contracts(); predictions condition on no push. Even-book-count median decimal prices may interpolate between quotes and are not guaranteed executable. NFL seasons use the game_id season, including January regular-season games.

Selection uses only 2024-25 NBA/NHL and 2024 NFL secondary data: opportunity RMSE, then full-stat MSE for rate, then distribution logloss. Primary is NBA/NHL 2025-26, NFL 2025, plus NHL 2026-27 to date; frozen candidates are scored once. Monthly/weekly expanding refits have training dates strictly before block start. Historical player features shift by one appearance; team depth and strength use previous team games; missed-previous status and prior-rotation absence counts never use current-game teammate absences. Usual rotation means at least three appearances in the prior five team games; the previous game absence count is lagged again before use. NBA/NHL blowout proxy is the absolute difference in prior team-game scoring; NFL also has closing spread/total. Features may use earlier games in the evaluation month, as available before each game. EWMA rate uses five-opportunity-game equivalents of empirical-Bayes prior; ridge/XGB predict rate with exposure weights. XGB has 300 trees, depth 4, learning rate .05, seed 20261021. Dispersion and normalized yard residuals fit earlier out-of-fold predictions; initialization before 100 observations uses alpha .1 and a fixed residual grid. C2 logistic fits earlier joined rows; before 200 rows it equals market. No parameter tuning on primary. An initial engineering smoke build exposed provisional NBA and NHL-points primary scores before an audit added the specified prior-game rotation-absence count and NBA/NHL strength differential and corrected NBA UTC-day overlaps to local game days, with a strict player/team as-of guard. NFL scoring labels were also corrected to use the season encoded in game_id, so January regular-season games stay with the preceding fall. Those incomplete-feature caches were discarded; the completed feature recipe was then frozen and evaluated once. This further reinforces the non-blind status and is not an untouched confirmation. Fresh NHL means new relative to the prior v2/v3 work; its points block was also exposed during these engineering smoke checks.

Caveats: Primary 2025 blocks are non-blind: earlier v2/v3 examined them. NHL 2026-27 is shown separately as fresh. Same secondary block selects and describes models: its reported scores are selection-biased, and secondary-selected recipes in retrospective C2/distribution history are not an independent nested validation. Closing NFL spread/total are used only for blowout/pace context: these closing values are known only at kickoff, later than some prop snapshots, and have a timing/leakage caveat. NBA dates use America/New_York game days; home uses ESPN summary away/home ordering. Same-date repeat appearances are conservatively excluded; both player and team feature as-of dates must be earlier than the game day. Raw boxes have no publication timestamps; corrected data may differ from contemporaneous records. NFL snap names use normalized exact matching, missing snaps become zero only in lagged feature matrices; coverage is reported in JSON. NFL player weekly rows omit many DNPs; NHL boxes omit many scratches. No current inactive roster is reconstructed. Zero-opportunity diagnostics cover only listed raw rows; contract scoring inherits played-only joins and cannot measure betting exposure to DNPs. Oracle rate is undefined at zero opportunity (count reported); the two oracle MSE drops overlap and need not sum to total or be positive. Opportunity share is the raw fractional MSE drop, not a causal variance allocation.

Historical public projected minutes/PP-unit captures are absent; comparison is forward-only, unavailable here. NHL actual PP TOI is used where captured, otherwise PP points/goals share is a proxy; both enter only lagged features. No Odds API/network calls; no production imports, forecasts or pick logs changed. Prior production results are copied into JSON for comparison, but probability refits are not run: the requested calibration fallback compares this new mean under naive Poisson versus earlier-OOF-fitted NegBin dispersion, not a claim to isolate calibration of the prior production mean. Yard EDF additionally tests heteroscedastic residual shape. Dispersion includes opportunity/rate prediction errors and is not pure outcome randomness. Poisson is the naive fallback benchmark, not falsely labelled as the production distribution. Prior production log losses use different eligible rows and mean-book p, so comparisons to them are descriptive only.


| Market | Block | MSE | Oracle opportunity MSE | Oracle rate MSE | Opportunity share |
|---|---|---:|---:|---:|---:|
| nba player_points | secondary | 45.75327 | 32.01330 | 12.79885 | 0.30031 |
| nba player_points | primary | 44.76103 | 31.20201 | 12.89476 | 0.30292 |
| nba player_rebounds | secondary | 7.89506 | 5.95023 | 2.69004 | 0.24634 |
| nba player_rebounds | primary | 7.58087 | 5.69575 | 2.42769 | 0.24867 |
| nba player_assists | secondary | 4.12015 | 3.48933 | 0.87432 | 0.15311 |
| nba player_assists | primary | 4.34688 | 3.66317 | 1.05165 | 0.15729 |
| nba player_threes | secondary | 2.09251 | 1.83453 | 0.31194 | 0.12329 |
| nba player_threes | primary | 2.10426 | 1.86251 | 0.29029 | 0.11488 |
| nhl player_points | secondary | 0.71925 | 0.72536 | 0.02253 | -0.00849 |
| nhl player_points | primary | 0.61055 | 0.61763 | 0.01989 | -0.01159 |
| nhl player_shots_on_goal | secondary | 2.62723 | 2.53289 | 0.11656 | 0.03591 |
| nhl player_shots_on_goal | primary | 2.44716 | 2.36723 | 0.12395 | 0.03266 |
| nfl player_receptions | secondary | 4.37623 | 1.12666 | 3.55428 | 0.74255 |
| nfl player_receptions | primary | 3.75368 | 0.98433 | 2.98225 | 0.73777 |
| nfl player_reception_yds | secondary | 795.99554 | 444.84398 | 529.82401 | 0.44115 |
| nfl player_reception_yds | primary | 719.81678 | 390.16874 | 476.88944 | 0.45796 |
| nfl player_rush_yds | secondary | 758.06093 | 320.95131 | 425.63693 | 0.57662 |
| nfl player_rush_yds | primary | 842.55767 | 409.14349 | 479.12915 | 0.51440 |

Opportunity comparisons use identical unique joined player-game rows within each market/block. Gain CI is paired date-bootstrap RMSE(EWMA5) − RMSE(candidate).

| Market | Block | Opportunity model | MAE | RMSE | Bias | RMSE gain vs EWMA5 [95% CI] |
|---|---|---|---:|---:|---:|---|
| nba player_points | secondary | last5 | 5.49719 | 7.40186 | -1.58405 | -0.30368 [-0.43514, -0.18079] |
| nba player_points | secondary | ewma3 (selected) | 5.27272 | 7.01581 | -1.73983 | 0.08237 [0.02613, 0.13919] |
| nba player_points | secondary | ewma5 | 5.34269 | 7.09818 | -1.99677 | 0.00000 [0.00000, 0.00000] |
| nba player_points | secondary | ewma10 | 5.55068 | 7.36216 | -2.38307 | -0.26398 [-0.33977, -0.18680] |
| nba player_points | secondary | ridge | 5.35424 | 7.11843 | -2.11113 | -0.02024 [-0.35973, 0.18904] |
| nba player_points | secondary | xgb | 5.32965 | 7.08562 | -2.02092 | 0.01256 [-0.25912, 0.19304] |
| nba player_points | primary | last5 | 5.24391 | 7.01985 | -1.18750 | -0.24216 [-0.36199, -0.11942] |
| nba player_points | primary | ewma3 (selected) | 5.06277 | 6.69663 | -1.38807 | 0.08106 [0.01528, 0.14465] |
| nba player_points | primary | ewma5 | 5.15185 | 6.77769 | -1.64046 | 0.00000 [0.00000, 0.00000] |
| nba player_points | primary | ewma10 | 5.34154 | 6.99841 | -2.02103 | -0.22072 [-0.30186, -0.13476] |
| nba player_points | primary | ridge | 5.05575 | 6.64737 | -1.67037 | 0.13032 [-0.01658, 0.24268] |
| nba player_points | primary | xgb | 5.02894 | 6.60635 | -1.57517 | 0.17134 [0.09040, 0.25276] |
| nba player_rebounds | secondary | last5 | 5.46371 | 7.34571 | -1.56216 | -0.31836 [-0.44515, -0.19597] |
| nba player_rebounds | secondary | ewma3 (selected) | 5.23628 | 6.95268 | -1.71297 | 0.07467 [0.02017, 0.13033] |
| nba player_rebounds | secondary | ewma5 | 5.29958 | 7.02735 | -1.96118 | 0.00000 [0.00000, 0.00000] |
| nba player_rebounds | secondary | ewma10 | 5.50053 | 7.27835 | -2.32983 | -0.25100 [-0.32273, -0.17907] |
| nba player_rebounds | secondary | ridge | 5.32859 | 7.07555 | -2.09719 | -0.04820 [-0.39540, 0.16617] |
| nba player_rebounds | secondary | xgb | 5.28501 | 7.00912 | -1.97988 | 0.01823 [-0.24300, 0.19156] |
| nba player_rebounds | primary | last5 | 5.22202 | 6.98638 | -1.16690 | -0.24167 [-0.36584, -0.12004] |
| nba player_rebounds | primary | ewma3 (selected) | 5.04500 | 6.66575 | -1.36585 | 0.07896 [0.01297, 0.14186] |
| nba player_rebounds | primary | ewma5 | 5.13052 | 6.74470 | -1.61108 | 0.00000 [0.00000, 0.00000] |
| nba player_rebounds | primary | ewma10 | 5.31675 | 6.96034 | -1.98331 | -0.21563 [-0.29413, -0.13093] |
| nba player_rebounds | primary | ridge | 5.04518 | 6.62397 | -1.66043 | 0.12074 [-0.02523, 0.23050] |
| nba player_rebounds | primary | xgb | 5.01830 | 6.58402 | -1.57744 | 0.16068 [0.08797, 0.23030] |
| nba player_assists | secondary | last5 | 5.41883 | 7.30654 | -1.54549 | -0.33860 [-0.46730, -0.21373] |
| nba player_assists | secondary | ewma3 (selected) | 5.19230 | 6.90315 | -1.69059 | 0.06479 [0.01008, 0.12059] |
| nba player_assists | secondary | ewma5 | 5.25530 | 6.96794 | -1.93227 | 0.00000 [0.00000, 0.00000] |
| nba player_assists | secondary | ewma10 | 5.45244 | 7.21005 | -2.29437 | -0.24211 [-0.31665, -0.16977] |
| nba player_assists | secondary | ridge | 5.28785 | 7.02968 | -2.08848 | -0.06174 [-0.40795, 0.15148] |
| nba player_assists | secondary | xgb | 5.24008 | 6.96794 | -1.96476 | -0.00000 [-0.24377, 0.16745] |
| nba player_assists | primary | last5 | 5.19774 | 6.98568 | -1.17491 | -0.26414 [-0.39782, -0.13316] |
| nba player_assists | primary | ewma3 (selected) | 5.01580 | 6.65186 | -1.38535 | 0.06967 [-0.00094, 0.13700] |
| nba player_assists | primary | ewma5 | 5.09561 | 6.72153 | -1.63687 | 0.00000 [0.00000, 0.00000] |
| nba player_assists | primary | ewma10 | 5.27149 | 6.91545 | -2.00476 | -0.19392 [-0.27990, -0.10393] |
| nba player_assists | primary | ridge | 5.02755 | 6.62413 | -1.70654 | 0.09740 [-0.05867, 0.21807] |
| nba player_assists | primary | xgb | 4.98834 | 6.56099 | -1.59302 | 0.16054 [0.08124, 0.23922] |
| nba player_threes | secondary | last5 | 5.46114 | 7.36530 | -1.53823 | -0.32833 [-0.46541, -0.19572] |
| nba player_threes | secondary | ewma3 (selected) | 5.22337 | 6.95895 | -1.69246 | 0.07801 [0.02350, 0.13612] |
| nba player_threes | secondary | ewma5 | 5.29045 | 7.03696 | -1.95193 | 0.00000 [0.00000, 0.00000] |
| nba player_threes | secondary | ewma10 | 5.49063 | 7.29144 | -2.34582 | -0.25448 [-0.32880, -0.17979] |
| nba player_threes | secondary | ridge | 5.31670 | 7.07676 | -2.11201 | -0.03980 [-0.37490, 0.17002] |
| nba player_threes | secondary | xgb | 5.28500 | 7.04759 | -2.01517 | -0.01063 [-0.33110, 0.19433] |
| nba player_threes | primary | last5 | 5.22143 | 7.01171 | -1.15040 | -0.22937 [-0.36268, -0.09605] |
| nba player_threes | primary | ewma3 (selected) | 5.05750 | 6.69351 | -1.35749 | 0.08883 [0.01553, 0.15762] |
| nba player_threes | primary | ewma5 | 5.15465 | 6.78234 | -1.60843 | 0.00000 [0.00000, 0.00000] |
| nba player_threes | primary | ewma10 | 5.34903 | 7.00457 | -1.98541 | -0.22223 [-0.31049, -0.12943] |
| nba player_threes | primary | ridge | 5.05786 | 6.65308 | -1.68845 | 0.12925 [-0.03336, 0.25177] |
| nba player_threes | primary | xgb | 5.01510 | 6.59296 | -1.57188 | 0.18938 [0.10492, 0.27096] |
| nhl player_points | secondary | last5 | 1.85762 | 2.44721 | 0.05029 | -0.09356 [-0.14065, -0.04571] |
| nhl player_points | secondary | ewma3 | 1.78763 | 2.35931 | 0.00725 | -0.00565 [-0.02793, 0.01721] |
| nhl player_points | secondary | ewma5 | 1.78480 | 2.35365 | -0.03506 | 0.00000 [0.00000, 0.00000] |
| nhl player_points | secondary | ewma10 | 1.79363 | 2.37339 | -0.10415 | -0.01974 [-0.04462, 0.00451] |
| nhl player_points | secondary | ridge | 1.81080 | 2.40882 | -0.22884 | -0.05517 [-0.11892, -0.00184] |
| nhl player_points | secondary | xgb (selected) | 1.75775 | 2.32500 | -0.05889 | 0.02865 [0.00563, 0.05239] |
| nhl player_points | primary | last5 | 1.89814 | 2.54672 | -0.05109 | -0.05878 [-0.09930, -0.02314] |
| nhl player_points | primary | ewma3 | 1.83987 | 2.47143 | -0.07363 | 0.01651 [-0.00267, 0.03045] |
| nhl player_points | primary | ewma5 | 1.86292 | 2.48794 | -0.10308 | 0.00000 [0.00000, 0.00000] |
| nhl player_points | primary | ewma10 | 1.91892 | 2.54876 | -0.12977 | -0.06082 [-0.07754, -0.03632] |
| nhl player_points | primary | ridge | 1.83843 | 2.46054 | -0.15597 | 0.02740 [0.00894, 0.04362] |
| nhl player_points | primary | xgb (selected) | 1.82510 | 2.44505 | -0.13060 | 0.04289 [0.02759, 0.05647] |
| nhl player_shots_on_goal | secondary | last5 | 1.89362 | 2.50266 | 0.02013 | -0.09589 [-0.14230, -0.04790] |
| nhl player_shots_on_goal | secondary | ewma3 | 1.83172 | 2.41516 | -0.02269 | -0.00838 [-0.03151, 0.01452] |
| nhl player_shots_on_goal | secondary | ewma5 | 1.82792 | 2.40678 | -0.05620 | 0.00000 [0.00000, 0.00000] |
| nhl player_shots_on_goal | secondary | ewma10 | 1.83312 | 2.42305 | -0.10947 | -0.01627 [-0.04117, 0.00841] |
| nhl player_shots_on_goal | secondary | ridge | 1.86346 | 2.48238 | -0.25199 | -0.07560 [-0.15493, -0.00947] |
| nhl player_shots_on_goal | secondary | xgb (selected) | 1.81019 | 2.38597 | -0.06245 | 0.02080 [-0.00011, 0.04090] |
| nhl player_shots_on_goal | primary | last5 | 1.90852 | 2.57190 | -0.04223 | -0.07008 [-0.11392, -0.03079] |
| nhl player_shots_on_goal | primary | ewma3 | 1.84939 | 2.49396 | -0.04987 | 0.00786 [-0.01132, 0.02346] |
| nhl player_shots_on_goal | primary | ewma5 | 1.86517 | 2.50182 | -0.07170 | 0.00000 [0.00000, 0.00000] |
| nhl player_shots_on_goal | primary | ewma10 | 1.91329 | 2.54932 | -0.09224 | -0.04750 [-0.06738, -0.02315] |
| nhl player_shots_on_goal | primary | ridge | 1.84890 | 2.47852 | -0.13476 | 0.02330 [0.00627, 0.03901] |
| nhl player_shots_on_goal | primary | xgb (selected) | 1.83822 | 2.46621 | -0.12028 | 0.03561 [0.02014, 0.04966] |
| nfl player_receptions | secondary | last5 | 2.13321 | 2.79524 | -0.15267 | -0.07671 [-0.12410, -0.02496] |
| nfl player_receptions | secondary | ewma3 | 2.06634 | 2.71270 | -0.17606 | 0.00583 [-0.01365, 0.02671] |
| nfl player_receptions | secondary | ewma5 | 2.07214 | 2.71853 | -0.20941 | 0.00000 [0.00000, 0.00000] |
| nfl player_receptions | secondary | ewma10 | 2.12413 | 2.78018 | -0.27262 | -0.06165 [-0.08826, -0.03633] |
| nfl player_receptions | secondary | ridge | 2.05052 | 2.70700 | -0.29567 | 0.01153 [-0.00782, 0.03206] |
| nfl player_receptions | secondary | xgb (selected) | 2.04051 | 2.68835 | -0.24486 | 0.03018 [0.00585, 0.05403] |
| nfl player_receptions | primary | last5 | 2.02746 | 2.62631 | 0.07994 | -0.07106 [-0.10392, -0.03624] |
| nfl player_receptions | primary | ewma3 | 1.97538 | 2.55705 | 0.07000 | -0.00180 [-0.01875, 0.01556] |
| nfl player_receptions | primary | ewma5 | 1.97989 | 2.55525 | 0.04381 | 0.00000 [0.00000, 0.00000] |
| nfl player_receptions | primary | ewma10 | 2.02491 | 2.61473 | -0.02379 | -0.05948 [-0.07906, -0.03901] |
| nfl player_receptions | primary | ridge | 1.94606 | 2.52722 | -0.04353 | 0.02803 [0.00513, 0.05054] |
| nfl player_receptions | primary | xgb (selected) | 1.93006 | 2.50266 | -0.00714 | 0.05259 [0.02205, 0.08603] |
| nfl player_reception_yds | secondary | last5 | 2.07995 | 2.73588 | -0.11785 | -0.07417 [-0.11928, -0.02413] |
| nfl player_reception_yds | secondary | ewma3 | 2.01747 | 2.65537 | -0.13791 | 0.00635 [-0.01237, 0.02612] |
| nfl player_reception_yds | secondary | ewma5 | 2.02555 | 2.66172 | -0.16545 | 0.00000 [0.00000, 0.00000] |
| nfl player_reception_yds | secondary | ewma10 | 2.08008 | 2.72492 | -0.21987 | -0.06320 [-0.08940, -0.03826] |
| nfl player_reception_yds | secondary | ridge | 2.00172 | 2.64855 | -0.25203 | 0.01316 [-0.00560, 0.03311] |
| nfl player_reception_yds | secondary | xgb (selected) | 1.98954 | 2.62742 | -0.20116 | 0.03430 [0.01041, 0.05801] |
| nfl player_reception_yds | primary | last5 | 2.01777 | 2.61436 | 0.10220 | -0.06870 [-0.10094, -0.03392] |
| nfl player_reception_yds | primary | ewma3 | 1.96785 | 2.54633 | 0.09177 | -0.00067 [-0.01755, 0.01698] |
| nfl player_reception_yds | primary | ewma5 | 1.97381 | 2.54566 | 0.06715 | 0.00000 [0.00000, 0.00000] |
| nfl player_reception_yds | primary | ewma10 | 2.01834 | 2.60532 | 0.00198 | -0.05966 [-0.07956, -0.03915] |
| nfl player_reception_yds | primary | ridge | 1.93862 | 2.51576 | -0.01973 | 0.02990 [0.00640, 0.05261] |
| nfl player_reception_yds | primary | xgb (selected) | 1.93076 | 2.49981 | 0.02024 | 0.04585 [0.01584, 0.07769] |
| nfl player_rush_yds | secondary | last5 | 3.30053 | 4.62163 | -0.09591 | -0.07905 [-0.20197, 0.04724] |
| nfl player_rush_yds | secondary | ewma3 | 3.18608 | 4.47974 | -0.18017 | 0.06284 [0.00995, 0.11769] |
| nfl player_rush_yds | secondary | ewma5 | 3.19917 | 4.54258 | -0.27657 | 0.00000 [0.00000, 0.00000] |
| nfl player_rush_yds | secondary | ewma10 | 3.35369 | 4.78458 | -0.54228 | -0.24200 [-0.31003, -0.17489] |
| nfl player_rush_yds | secondary | ridge (selected) | 3.17592 | 4.47507 | -0.44033 | 0.06751 [0.00628, 0.12807] |
| nfl player_rush_yds | secondary | xgb | 3.19157 | 4.50195 | -0.35006 | 0.04063 [-0.03921, 0.12090] |
| nfl player_rush_yds | primary | last5 | 3.28884 | 4.61850 | -0.14988 | -0.07724 [-0.21947, 0.08560] |
| nfl player_rush_yds | primary | ewma3 | 3.22391 | 4.49877 | -0.24626 | 0.04249 [-0.01854, 0.10466] |
| nfl player_rush_yds | primary | ewma5 | 3.25685 | 4.54126 | -0.34052 | 0.00000 [0.00000, 0.00000] |
| nfl player_rush_yds | primary | ewma10 | 3.36670 | 4.71440 | -0.56435 | -0.17315 [-0.24610, -0.10016] |
| nfl player_rush_yds | primary | ridge (selected) | 3.19825 | 4.48865 | -0.50335 | 0.05261 [-0.02378, 0.13226] |
| nfl player_rush_yds | primary | xgb | 3.17809 | 4.41410 | -0.30476 | 0.12716 [0.02711, 0.23130] |

| Market | Selected opportunity / rate / distribution | Listed zero-opportunity rows (test blocks) | Zero misses | Snap missing fraction | PP TOI capture fraction |
|---|---|---:|---:|---:|---:|
| nba player_points | ewma3 / xgb / nb | 12009 | 11842 | n/a | n/a |
| nba player_rebounds | ewma3 / ridge / nb | 12009 | 11842 | n/a | n/a |
| nba player_assists | ewma3 / ridge / nb | 12009 | 11842 | n/a | n/a |
| nba player_threes | ewma3 / xgb / nb | 12009 | 11842 | n/a | n/a |
| nhl player_points | xgb / ridge / nb | 3 | 3 | n/a | 0.99973 |
| nhl player_shots_on_goal | xgb / ewma / nb | 3 | 3 | n/a | 0.99973 |
| nfl player_receptions | xgb / ewma / nb | 28099 | 21469 | 0.01531 | n/a |
| nfl player_reception_yds | xgb / ridge / empirical | 28099 | 21780 | 0.01531 | n/a |
| nfl player_rush_yds | ridge / ewma / empirical | 32163 | 27346 | 0.01531 | n/a |

Listed-box zero-opportunity diagnostic (both test blocks; includes only raw roster rows that exist, not reconstructed scratches):

| Market | Candidate opportunity model | Listed test rows | Zero opportunities | Predicted-positive zero misses |
|---|---|---:|---:|---:|
| nba player_points | last5 | 64860 | 12009 | 10405 |
| nba player_points | ewma3 | 64860 | 12009 | 11842 |
| nba player_points | ewma5 | 64860 | 12009 | 11842 |
| nba player_points | ewma10 | 64860 | 12009 | 11842 |
| nba player_points | ridge | 64860 | 12009 | 11806 |
| nba player_points | xgb | 64860 | 12009 | 11993 |
| nba player_rebounds | last5 | 64860 | 12009 | 10405 |
| nba player_rebounds | ewma3 | 64860 | 12009 | 11842 |
| nba player_rebounds | ewma5 | 64860 | 12009 | 11842 |
| nba player_rebounds | ewma10 | 64860 | 12009 | 11842 |
| nba player_rebounds | ridge | 64860 | 12009 | 11808 |
| nba player_rebounds | xgb | 64860 | 12009 | 11985 |
| nba player_assists | last5 | 64860 | 12009 | 10405 |
| nba player_assists | ewma3 | 64860 | 12009 | 11842 |
| nba player_assists | ewma5 | 64860 | 12009 | 11842 |
| nba player_assists | ewma10 | 64860 | 12009 | 11842 |
| nba player_assists | ridge | 64860 | 12009 | 11806 |
| nba player_assists | xgb | 64860 | 12009 | 11997 |
| nba player_threes | last5 | 64860 | 12009 | 10405 |
| nba player_threes | ewma3 | 64860 | 12009 | 11842 |
| nba player_threes | ewma5 | 64860 | 12009 | 11842 |
| nba player_threes | ewma10 | 64860 | 12009 | 11842 |
| nba player_threes | ridge | 64860 | 12009 | 11809 |
| nba player_threes | xgb | 64860 | 12009 | 11994 |
| nhl player_points | last5 | 99784 | 3 | 3 |
| nhl player_points | ewma3 | 99784 | 3 | 3 |
| nhl player_points | ewma5 | 99784 | 3 | 3 |
| nhl player_points | ewma10 | 99784 | 3 | 3 |
| nhl player_points | ridge | 99784 | 3 | 3 |
| nhl player_points | xgb | 99784 | 3 | 3 |
| nhl player_shots_on_goal | last5 | 99784 | 3 | 3 |
| nhl player_shots_on_goal | ewma3 | 99784 | 3 | 3 |
| nhl player_shots_on_goal | ewma5 | 99784 | 3 | 3 |
| nhl player_shots_on_goal | ewma10 | 99784 | 3 | 3 |
| nhl player_shots_on_goal | ridge | 99784 | 3 | 3 |
| nhl player_shots_on_goal | xgb | 99784 | 3 | 3 |
| nfl player_receptions | last5 | 36670 | 28099 | 2497 |
| nfl player_receptions | ewma3 | 36670 | 28099 | 3538 |
| nfl player_receptions | ewma5 | 36670 | 28099 | 3538 |
| nfl player_receptions | ewma10 | 36670 | 28099 | 3538 |
| nfl player_receptions | ridge | 36670 | 28099 | 23858 |
| nfl player_receptions | xgb | 36670 | 28099 | 21469 |
| nfl player_reception_yds | last5 | 36670 | 28099 | 2497 |
| nfl player_reception_yds | ewma3 | 36670 | 28099 | 3538 |
| nfl player_reception_yds | ewma5 | 36670 | 28099 | 3538 |
| nfl player_reception_yds | ewma10 | 36670 | 28099 | 3538 |
| nfl player_reception_yds | ridge | 36670 | 28099 | 23837 |
| nfl player_reception_yds | xgb | 36670 | 28099 | 21780 |
| nfl player_rush_yds | last5 | 36670 | 32163 | 2860 |
| nfl player_rush_yds | ewma3 | 36670 | 32163 | 5976 |
| nfl player_rush_yds | ewma5 | 36670 | 32163 | 5976 |
| nfl player_rush_yds | ewma10 | 36670 | 32163 | 5976 |
| nfl player_rush_yds | ridge | 36670 | 32163 | 27346 |
| nfl player_rush_yds | xgb | 36670 | 32163 | 29714 |

| Market | Block | Naive Poisson LL | Fitted NB LL | EDF yards LL | Market LL | Prior production LL (all prior rows) |
|---|---|---:|---:|---:|---:|---:|
| nba player_points | secondary | 0.89397 | 0.78765 | n/a | 0.68572 | 0.70080 |
| nba player_points | primary | 0.84563 | 0.73727 | n/a | 0.66579 | 0.70080 |
| nba player_rebounds | secondary | 0.78405 | 0.75919 | n/a | 0.68088 | 0.69403 |
| nba player_rebounds | primary | 0.74008 | 0.71932 | n/a | 0.67126 | 0.69403 |
| nba player_assists | secondary | 0.73194 | 0.72209 | n/a | 0.67956 | 0.69738 |
| nba player_assists | primary | 0.72849 | 0.71724 | n/a | 0.67168 | 0.69738 |
| nba player_threes | secondary | 0.70998 | 0.70401 | n/a | 0.66541 | 0.67951 |
| nba player_threes | primary | 0.69738 | 0.69263 | n/a | 0.66331 | 0.67951 |
| nhl player_points | secondary | 0.78237 | 0.78232 | n/a | 0.67687 | 0.64285 |
| nhl player_points | primary | 0.65343 | 0.65310 | n/a | 0.65040 | 0.64285 |
| nhl player_shots_on_goal | secondary | 0.69352 | 0.69272 | n/a | 0.68575 | 0.68470 |
| nhl player_shots_on_goal | primary | 0.69279 | 0.69252 | n/a | 0.68071 | 0.68470 |
| nfl player_receptions | secondary | 0.71328 | 0.70512 | n/a | 0.65599 | 0.67740 |
| nfl player_receptions | primary | 0.72564 | 0.71600 | n/a | 0.67581 | 0.67740 |
| nfl player_reception_yds | secondary | 1.44977 | 0.76668 | 0.72446 | 0.68492 | 0.71175 |
| nfl player_reception_yds | primary | 1.44625 | 0.75683 | 0.72103 | 0.69138 | 0.71175 |
| nfl player_rush_yds | secondary | 1.46271 | 0.78364 | 0.72595 | 0.67647 | 0.72932 |
| nfl player_rush_yds | primary | 1.64706 | 0.87319 | 0.76283 | 0.69235 | 0.72932 |

| Market | Block | Candidate | n | ΔLL [cluster t CI] | Bootstrap ΔLL CI | ΔBrier [bootstrap CI] | BH q (primary) | Bets | ROI [bootstrap CI] | Verdict |
|---|---|---|---:|---|---|---|---:|---:|---|---|
| nba player_points | secondary | C1 | 13068 | -0.09751 [-0.11775, -0.07727] | [-0.12468, -0.08229] | -0.02681 [-0.03103, -0.02287] | n/a | 5726 | -0.04391 [-0.06787, -0.01997] | selection block |
| nba player_points | secondary | C2 | 13068 | 0.00029 [-0.00053, 0.00111] | [-0.00050, 0.00105] | 0.00014 [-0.00025, 0.00052] | n/a | 21 | -0.37062 [-0.76449, 0.00348] | selection block |
| nba player_points | primary | C1 | 16776 | -0.06719 [-0.07963, -0.05476] | [-0.08581, -0.05812] | -0.01928 [-0.02303, -0.01572] | 1.00000 | 5479 | -0.03349 [-0.05505, -0.01156] | NO-GO |
| nba player_points | primary | C2 | 16776 | 0.00069 [-0.00006, 0.00143] | [-0.00003, 0.00129] | 0.00028 [-0.00003, 0.00060] | 0.31970 | 33 | -0.04493 [-0.38267, 0.26987] | NO-GO |
| nba player_rebounds | secondary | C1 | 8996 | -0.07791 [-0.10132, -0.05450] | [-0.09951, -0.05933] | -0.02062 [-0.02603, -0.01580] | n/a | 5432 | -0.03105 [-0.05631, -0.00499] | selection block |
| nba player_rebounds | secondary | C2 | 8996 | 0.00006 [-0.00144, 0.00157] | [-0.00122, 0.00159] | 0.00008 [-0.00061, 0.00078] | n/a | 1204 | -0.03098 [-0.08011, 0.01734] | selection block |
| nba player_rebounds | primary | C1 | 10905 | -0.04947 [-0.06049, -0.03845] | [-0.05854, -0.03825] | -0.01446 [-0.01746, -0.01154] | 1.00000 | 5063 | -0.03193 [-0.05978, -0.00373] | NO-GO |
| nba player_rebounds | primary | C2 | 10905 | 0.00047 [-0.00079, 0.00173] | [-0.00030, 0.00171] | 0.00034 [-0.00013, 0.00082] | 0.74829 | 182 | 0.00090 [-0.14690, 0.14509] | NO-GO |
| nba player_assists | secondary | C1 | 7768 | -0.04023 [-0.05025, -0.03020] | [-0.05446, -0.03146] | -0.01306 [-0.01610, -0.01003] | n/a | 5106 | -0.03129 [-0.05249, -0.01051] | selection block |
| nba player_assists | secondary | C2 | 7768 | 0.00112 [0.00040, 0.00184] | [0.00039, 0.00177] | 0.00053 [0.00020, 0.00087] | n/a | 171 | 0.06464 [-0.04929, 0.18503] | selection block |
| nba player_assists | primary | C1 | 8701 | -0.04426 [-0.05546, -0.03306] | [-0.05683, -0.03525] | -0.01325 [-0.01678, -0.00977] | 1.00000 | 4583 | -0.02054 [-0.04937, 0.00855] | NO-GO |
| nba player_assists | primary | C2 | 8701 | 0.00036 [-0.00079, 0.00151] | [-0.00064, 0.00163] | 0.00026 [-0.00028, 0.00079] | 0.74829 | 363 | 0.06450 [-0.02688, 0.15496] | NO-GO |
| nba player_threes | secondary | C1 | 7011 | -0.03601 [-0.04446, -0.02755] | [-0.04661, -0.03071] | -0.01539 [-0.01854, -0.01227] | n/a | 4790 | -0.07491 [-0.10151, -0.04905] | selection block |
| nba player_threes | secondary | C2 | 7011 | 0.00120 [-0.00011, 0.00251] | [-0.00016, 0.00238] | 0.00048 [-0.00011, 0.00107] | n/a | 1197 | -0.02569 [-0.07034, 0.02015] | selection block |
| nba player_threes | primary | C1 | 7372 | -0.03187 [-0.04211, -0.02162] | [-0.04091, -0.01967] | -0.00932 [-0.01224, -0.00641] | 1.00000 | 4398 | -0.04833 [-0.07509, -0.02286] | NO-GO |
| nba player_threes | primary | C2 | 7372 | 0.00080 [-0.00058, 0.00218] | [-0.00021, 0.00235] | 0.00049 [-0.00011, 0.00109] | 0.56998 | 783 | -0.02161 [-0.08159, 0.03697] | NO-GO |
| nhl player_points | secondary | C1 | 1510 | -0.12300 [-0.26298, 0.01698] | [-0.24494, -0.00146] | -0.00391 [-0.01023, 0.00117] | n/a | 847 | -0.00786 [-0.09230, 0.07894] | selection block |
| nhl player_points | secondary | C2 | 1510 | -0.01060 [-0.02456, 0.00336] | [-0.02421, 0.00006] | -0.00241 [-0.00687, 0.00042] | n/a | 112 | 0.09926 [-0.10120, 0.29548] | selection block |
| nhl player_points | primary | C1 | 3807 | 0.00337 [-0.00080, 0.00755] | [-0.00635, 0.00246] | -0.00116 [-0.00281, 0.00114] | 0.33507 | 2032 | -0.01566 [-0.06124, 0.04877] | NO-GO |
| nhl player_points | primary | C2 | 3807 | 0.00298 [0.00071, 0.00526] | [-0.00041, 0.00341] | 0.00059 [-0.00021, 0.00157] | 0.09631 | 306 | -0.02165 [-0.12267, 0.12553] | NO-GO |
| nhl player_shots_on_goal | secondary | C1 | 1525 | -0.00670 [-0.01920, 0.00581] | [-0.01987, 0.00501] | -0.00299 [-0.00902, 0.00263] | n/a | 1089 | 0.00115 [-0.05859, 0.05939] | selection block |
| nhl player_shots_on_goal | secondary | C2 | 1525 | 0.00163 [-0.00143, 0.00469] | [-0.00151, 0.00446] | 0.00076 [-0.00074, 0.00218] | n/a | 247 | -0.00297 [-0.14026, 0.13386] | selection block |
| nhl player_shots_on_goal | primary | C1 | 3433 | -0.01132 [-0.01957, -0.00306] | [-0.01791, -0.00559] | -0.00537 [-0.00827, -0.00249] | 1.00000 | 2304 | -0.01503 [-0.05373, 0.02033] | NO-GO |
| nhl player_shots_on_goal | primary | C2 | 3433 | 0.00041 [-0.00153, 0.00235] | [-0.00077, 0.00181] | 0.00025 [-0.00037, 0.00087] | 0.75909 | 439 | -0.03155 [-0.10075, 0.05384] | NO-GO |
| nfl player_receptions | secondary | C1 | 3658 | -0.04062 [-0.06031, -0.02093] | [-0.06656, -0.03254] | -0.01736 [-0.02218, -0.01244] | n/a | 1746 | -0.09023 [-0.14007, -0.03845] | selection block |
| nfl player_receptions | secondary | C2 | 3658 | -0.00139 [-0.00264, -0.00014] | [-0.00184, -0.00018] | -0.00048 [-0.00086, -0.00011] | n/a | 27 | -0.26518 [-0.49251, 0.03432] | selection block |
| nfl player_receptions | primary | C1 | 2976 | -0.04429 [-0.06530, -0.02327] | [-0.06490, -0.02114] | -0.01251 [-0.01774, -0.00739] | 1.00000 | 1934 | -0.02174 [-0.06994, 0.02652] | NO-GO |
| nfl player_receptions | primary | C2 | 2976 | 0.00017 [-0.00044, 0.00077] | [-0.00028, 0.00054] | 0.00005 [-0.00014, 0.00026] | 0.74829 | 9 | -0.14367 [-0.51904, 0.60875] | NO-GO |
| nfl player_reception_yds | secondary | C1 | 6847 | -0.03597 [-0.05945, -0.01249] | [-0.05773, -0.02335] | -0.01408 [-0.01864, -0.00916] | n/a | 1800 | -0.06203 [-0.10306, -0.01903] | selection block |
| nfl player_reception_yds | secondary | C2 | 6847 | -0.00061 [-0.00213, 0.00091] | [-0.00172, 0.00070] | -0.00024 [-0.00086, 0.00030] | n/a | 11 | 0.03178 [-1.00000, 0.92403] | selection block |
| nfl player_reception_yds | primary | C1 | 7824 | -0.02572 [-0.04639, -0.00505] | [-0.05085, -0.01143] | -0.01025 [-0.01552, -0.00435] | 1.00000 | 1978 | -0.01069 [-0.04967, 0.02947] | NO-GO |
| nfl player_reception_yds | primary | C2 | 7824 | 0.00004 [-0.00080, 0.00088] | [-0.00077, 0.00034] | -0.00011 [-0.00038, 0.00017] | 0.92322 | 10 | -0.62455 [-1.00000, -0.53069] | NO-GO |
| nfl player_rush_yds | secondary | C1 | 3320 | -0.06953 [-0.11469, -0.02437] | [-0.07180, -0.03001] | -0.01830 [-0.02717, -0.01035] | n/a | 955 | -0.07350 [-0.13435, -0.01682] | selection block |
| nfl player_rush_yds | secondary | C2 | 3320 | 0.00048 [-0.00409, 0.00505] | [-0.00236, 0.00436] | 0.00044 [-0.00121, 0.00208] | n/a | 136 | 0.03109 [-0.09951, 0.16806] | selection block |
| nfl player_rush_yds | primary | C1 | 3784 | -0.07680 [-0.12706, -0.02655] | [-0.10531, -0.03963] | -0.02087 [-0.03004, -0.01190] | 1.00000 | 973 | -0.03127 [-0.08796, 0.01974] | NO-GO |
| nfl player_rush_yds | primary | C2 | 3784 | -0.00168 [-0.00648, 0.00312] | [-0.00399, 0.00467] | 0.00023 [-0.00193, 0.00232] | 1.00000 | 180 | -0.05789 [-0.19254, 0.09734] | NO-GO |

Calibration fallback: positive change means fitted NB improves on the same mean with naive Poisson. Fraction is (naive LL − fitted LL)/(naive LL − market LL), and is not a decomposition of the old production mean.

| Market | Block | Naive-to-NB LL reduction | Fraction of naive gap to market removed |
|---|---|---:|---:|
| nba player_points | secondary | 0.10632 | 0.51055 |
| nba player_points | primary | 0.10837 | 0.60255 |
| nba player_rebounds | secondary | 0.02486 | 0.24099 |
| nba player_rebounds | primary | 0.02075 | 0.30157 |
| nba player_assists | secondary | 0.00985 | 0.18804 |
| nba player_assists | primary | 0.01125 | 0.19808 |
| nba player_threes | secondary | 0.00598 | 0.13409 |
| nba player_threes | primary | 0.00475 | 0.13941 |
| nhl player_points | secondary | 0.00005 | 0.00045 |
| nhl player_points | primary | 0.00033 | 0.10833 |
| nhl player_shots_on_goal | secondary | 0.00080 | 0.10347 |
| nhl player_shots_on_goal | primary | 0.00027 | 0.02211 |
| nfl player_receptions | secondary | 0.00816 | 0.14247 |
| nfl player_receptions | primary | 0.00964 | 0.19341 |
| nfl player_reception_yds | secondary | 0.68309 | 0.89310 |
| nfl player_reception_yds | primary | 0.68942 | 0.91331 |
| nfl player_rush_yds | secondary | 0.67906 | 0.86369 |
| nfl player_rush_yds | primary | 0.77386 | 0.81058 |

Fresh NHL 2026-27 (separate descriptive evidence; included in preregistered primary):

- nhl player_points C1: n=2241, ΔLL=-0.00460, CI=[-0.01576, 0.00656], bets=1217, ROI=-0.07335, CI=[-0.13077, 0.00356].
- nhl player_points C2: n=2241, ΔLL=-0.00012, CI=[-0.00483, 0.00460], bets=252, ROI=-0.06845, CI=[-0.17485, 0.07560].
- nhl player_shots_on_goal C1: n=1906, ΔLL=-0.00916, CI=[-0.01961, 0.00129], bets=1266, ROI=0.00368, CI=[-0.04134, 0.04949].
- nhl player_shots_on_goal C2: n=1906, ΔLL=0.00076, CI=[-0.00171, 0.00324], bets=256, ROI=-0.07168, CI=[-0.14189, 0.00236].
