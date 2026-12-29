# Signal lab results

Historical prop quotes are not joined by verified player/game identity: all tested thresholds are SYNTHETIC, not executable book lines. All 260 NFL forecasts are fixed-six-target study rows with no prices or closing fair probability. All cached prop quotes were fetched on 2026-10-21, outside the historical discovery/confirmation games; no executable historical prop-line panel is available.
Target is actual minus synthetic line; correction target is actual minus refitted current model mean. Line residual means are descriptive, not evidence of betting edge.
Expanding chronological folds: NBA/NHL 2024 season discovery, 2025 season confirmation; NFL 2021–2024 discovery, 2025 confirmation. Feature asof must precede game date. Same-day outcomes never enter training.
Current saved family/feature specification is reused and refitted per fold. Original family selection used some discovery data: confirmation is the stronger evidence, not a pristine new prospective test.
Probability metrics use the current native NB/empirical distribution refitted on training data, holding distribution parameters fixed for mean corrections. Integer targets use half-point thresholds; no pushes.
BH q=0.10 globally across every tested clue/market; one-sided paired log-loss improvement on equal-weight game-date clusters. Coefficients use train-only standardized features; correlated clues can overlap.
A survivor must also improve MAE, RMSE, log loss and Brier. Joint survivors face a later confirmation gate on MAE, log loss, Brier and ECE. Only candidates passing all confirmation metrics are materialized by models.lab.promote and applied by the daily NBA/NFL generators. Artifacts must match the base family/cutoff and precede the forecast date. Gains on synthetic lines remain paper-only; live betting edge is unknown.
Feature coefficients include a train-fitted intercept: improvements can include general mean-bias correction, not necessarily unique explanatory power of the named clue. No causal attribution. Effect size is the first named feature coefficient per train SD; joint clue coefficients are not a single causal effect.
Hit rate uses all synthetic-line decisions; -110 break-even is 52.38095%. Actual-price hit rate/ROI: untestable without executable historical prices.
NHL shrunk-rate/TOI NB and NBA assists minutes x rate are explicit native-distribution ablations, included in global BH and separately confirmed. Both replacement refinements fail the gate, so current NBA assists and NHL SOG models remain in place. Confidence in live betting edge: unknown.

Cached captures: {'forecast_sources': [('study:wr-six-targets-2026-week06', 132, 0, 0, 0), ('study:wr-six-targets-2026-week07', 128, 0, 0, 0)], 'prop_quote_range': (14929, '2026-10-21T03:35:19.529841+00:00', '2026-10-21T10:22:45.836635+00:00'), 'graded_date_range': ('2026-10-16T00:15:00+00:00', '2026-10-20T00:15:00+00:00'), 'forecasts': 260, 'graded': 116, 'capper_picks': 0}

| Clue | Sport/market | Baseline | N | Effect / SD | OOS lift MAE / RMSE / LL / Brier | BH q | Verdict |
|---|---|---|---:|---:|---|---:|---|
| role/minutes trend | nba/player_points | synthetic half-point recent 10 appearance average | 25845 | 0.5257 | 0.0073441 / 0.0058941 / 0.0011406 / 0.00056237 | 0.0005174 | rejected on confirmation (low confidence) |
| pace | nba/player_points | synthetic half-point recent 10 appearance average | 25845 | -0.009066 | -9.083e-05 / 6.074e-05 / 1.5866e-05 / 7.8833e-06 | 0.9654 | rejected (low confidence) |
| rest/back-to-back | nba/player_points | synthetic half-point recent 10 appearance average | 25845 | -0.02755 | 0.00053938 / -0.00048171 / 7.1006e-05 / 4.5325e-05 | 0.6936 | rejected (low confidence) |
| travel | nba/player_points | synthetic half-point recent 10 appearance average | 25845 | -0.008415 | 9.7021e-06 / -9.4851e-05 / -9.2066e-06 / -4.0085e-06 | 1 | rejected (low confidence) |
| opponent allowed by position | nba/player_points | synthetic half-point recent 10 appearance average | 25845 | 0.01377 | -1.4982e-05 / 3.396e-05 / -6.1667e-06 / -2.8121e-06 | 0.8968 | rejected (low confidence) |
| role/minutes trend | nba/player_rebounds | synthetic half-point recent 10 appearance average | 25845 | 0.2242 | 0.0023464 / 0.0027123 / 0.00071999 / 0.00034114 | 0.005509 | rejected on confirmation (low confidence) |
| pace | nba/player_rebounds | synthetic half-point recent 10 appearance average | 25845 | -0.002804 | 1.6932e-05 / -2.6139e-05 / 8.1898e-06 / 4.2259e-06 | 1 | rejected (low confidence) |
| rest/back-to-back | nba/player_rebounds | synthetic half-point recent 10 appearance average | 25845 | -0.008739 | 4.176e-05 / -0.00038195 / -5.95e-05 / -1.7604e-05 | 1 | rejected (low confidence) |
| travel | nba/player_rebounds | synthetic half-point recent 10 appearance average | 25845 | -0.00319 | 5.4991e-06 / -3.372e-05 / -4.9409e-06 / -2.6185e-06 | 1 | rejected (low confidence) |
| opponent allowed by position | nba/player_rebounds | synthetic half-point recent 10 appearance average | 25845 | 0.004688 | -3.2309e-05 / -1.5443e-05 / -1.6244e-05 / -7.6417e-06 | 1 | rejected (low confidence) |
| role/minutes trend | nba/player_assists | synthetic half-point recent 10 appearance average | 25845 | 0.1412 | 0.001137 / 0.001135 / 0.00068113 / 0.0002897 | 0.003079 | rejected on confirmation (low confidence) |
| pace | nba/player_assists | synthetic half-point recent 10 appearance average | 25845 | -0.006005 | 8.2276e-05 / 0.00010583 / 3.4232e-05 / 1.7137e-05 | 0.4316 | rejected (low confidence) |
| rest/back-to-back | nba/player_assists | synthetic half-point recent 10 appearance average | 25845 | -0.009219 | 0.00032838 / 0.00011345 / -2.6157e-06 / 2.0576e-05 | 1 | rejected (low confidence) |
| travel | nba/player_assists | synthetic half-point recent 10 appearance average | 25845 | 0.000671 | -7.7837e-06 / 1.3364e-05 / 8.2183e-06 / 4.0544e-06 | 0.8968 | rejected (low confidence) |
| opponent allowed by position | nba/player_assists | synthetic half-point recent 10 appearance average | 25845 | 0.004239 | -2.6542e-05 / 1.7626e-05 / -3.3301e-05 / -1.7314e-05 | 1 | rejected (low confidence) |
| recent minutes x shrunk assists rate NB | nba/player_assists | synthetic half-point recent 10 appearance average | 25845 | 0.02772 | -0.018232 / -0.024169 / -0.0081482 / -0.0033512 | 1 | rejected (low confidence) |
| role/minutes trend | nba/player_threes | synthetic half-point recent 10 appearance average | 25845 | 0.07014 | 0.00032969 / 0.00027343 / 0.00044524 / 0.00016056 | 0.05311 | kept (paper-only runtime) (low confidence) |
| pace | nba/player_threes | synthetic half-point recent 10 appearance average | 25845 | -0.0009937 | 2.995e-06 / 1.3579e-05 / -1.2446e-07 / 3.0956e-06 | 0.593 | rejected (low confidence) |
| rest/back-to-back | nba/player_threes | synthetic half-point recent 10 appearance average | 25845 | -0.003792 | 0.00017974 / 2.6046e-05 / -6.7482e-05 / 2.7389e-06 | 0.8968 | rejected (low confidence) |
| travel | nba/player_threes | synthetic half-point recent 10 appearance average | 25845 | 0.0001596 | -3.9922e-06 / -4.6395e-06 / 8.6122e-07 / 7.2879e-08 | 1 | rejected (low confidence) |
| opponent allowed by position | nba/player_threes | synthetic half-point recent 10 appearance average | 25845 | 0.003574 | 0.00032753 / -2.7445e-05 / 0.00032917 / 6.2726e-05 | 5.784e-20 | rejected (low confidence) |
| role/minutes trend | nba/player_points_rebounds_assists | synthetic half-point recent 10 appearance average | 25845 | -0.6416 | -0.0071734 / 0.0071238 / 0.00026608 / -6.9829e-05 | 1 | rejected (low confidence) |
| pace | nba/player_points_rebounds_assists | synthetic half-point recent 10 appearance average | 25845 | 0.03405 | 0.0029146 / 0.0066851 / 0.00049383 / 0.0002753 | 0.4457 | rejected (low confidence) |
| rest/back-to-back | nba/player_points_rebounds_assists | synthetic half-point recent 10 appearance average | 25845 | -0.3527 | 0.013915 / 0.014881 / -0.00016062 / 0.00026889 | 1 | rejected (low confidence) |
| travel | nba/player_points_rebounds_assists | synthetic half-point recent 10 appearance average | 25845 | -0.1427 | -6.7736e-05 / 0.00063346 / -3.7845e-05 / -2.2861e-06 | 0.8968 | rejected (low confidence) |
| opponent allowed by position | nba/player_points_rebounds_assists | synthetic half-point recent 10 appearance average | 25845 | -0.01393 | -0.00081205 / -0.0004743 / 2.9201e-05 / 5.6329e-06 | 1 | rejected (low confidence) |
| role/TOI trend | nhl/player_shots_on_goal | synthetic half-point recent 10 appearance average | 47224 | 0.05973 | 9.7792e-05 / 0.00022138 / 0.00018203 / 8.0621e-05 | 0.4316 | rejected (low confidence) |
| pace | nhl/player_shots_on_goal | synthetic half-point recent 10 appearance average | 47224 | -0.000451 | -0.00012045 / -1.4583e-05 / -9.6149e-06 / -4.5758e-06 | 1 | rejected (low confidence) |
| opponent allowed | nhl/player_shots_on_goal | synthetic half-point recent 10 appearance average | 47224 | 0.004751 | 0.00030512 / 2.5103e-05 / 3.0007e-05 / 1.3552e-05 | 0.07408 | rejected on confirmation (low confidence) |
| rest/back-to-back | nhl/player_shots_on_goal | synthetic half-point recent 10 appearance average | 47224 | -0.005489 | -8.6696e-05 / -0.00013004 / -6.3312e-05 / -2.8473e-05 | 1 | rejected (low confidence) |
| travel | nhl/player_shots_on_goal | synthetic half-point recent 10 appearance average | 47224 | -0.0006855 | -5.9318e-06 / 2.4436e-07 / 3.5375e-06 / 1.1832e-06 | 0.6565 | rejected (low confidence) |
| shrunk last-season rate x recent TOI NB | nhl/player_shots_on_goal | synthetic half-point recent 10 appearance average | 47224 | 0.05216 | -0.011798 / -0.0069532 / -0.0045778 / -0.0018844 | 1 | rejected (low confidence) |
| role/TOI trend | nhl/player_points | synthetic half-point recent 10 appearance average | 47224 | 0.01207 | 1.6181e-05 / 2.4195e-05 / 5.9389e-05 / 1.9002e-05 | 0.2041 | rejected (low confidence) |
| pace | nhl/player_points | synthetic half-point recent 10 appearance average | 47224 | 0.0001684 | -5.3191e-05 / -5.9656e-06 / -4.4432e-06 / -2.4623e-06 | 1 | rejected (low confidence) |
| opponent allowed | nhl/player_points | synthetic half-point recent 10 appearance average | 47224 | 0.001836 | 0.00031186 / 1.3271e-06 / 1.383e-05 / 5.353e-06 | 0.6565 | rejected (low confidence) |
| rest/back-to-back | nhl/player_points | synthetic half-point recent 10 appearance average | 47224 | 0.001123 | 9.7555e-05 / -5.9462e-05 / -0.00012481 / -3.0387e-05 | 1 | rejected (low confidence) |
| travel | nhl/player_points | synthetic half-point recent 10 appearance average | 47224 | 0.001222 | -9.9128e-06 / -7.4748e-06 / -1.4966e-05 / -4.6562e-06 | 1 | rejected (low confidence) |
| role/snap trend | nfl/targets6 | synthetic half-point recent 8 appearance average (targets fixed 5.5) | 8846 | 0.05066 | 0.026239 / 0.0065152 / -0.0022768 / 0.00020363 | 1 | rejected (low confidence) |
| target share trend | nfl/targets6 | synthetic half-point recent 8 appearance average (targets fixed 5.5) | 8846 | 0.01278 | 0.028612 / 0.0099664 / -0.0012811 / 0.00064303 | 1 | rejected (low confidence) |
| opponent allowed by position | nfl/targets6 | synthetic half-point recent 8 appearance average (targets fixed 5.5) | 8846 | 0.02315 | 0.0029421 / -0.00094945 / -0.00037628 / -9.9047e-05 | 1 | rejected (low confidence) |
| rest | nfl/targets6 | synthetic half-point recent 8 appearance average (targets fixed 5.5) | 8846 | -0.09893 | 0.0049652 / 0.00095881 / -0.00029961 / 9.2945e-05 | 1 | rejected (low confidence) |
| historical weather proxy | nfl/targets6 | synthetic half-point recent 8 appearance average (targets fixed 5.5) | 8846 | 0.03638 | 0.0028554 / 0.00012036 / -0.00023856 / -4.2215e-05 | 1 | rejected (low confidence) |
| role/snap trend | nfl/player_receptions | synthetic half-point recent 8 appearance average (targets fixed 5.5) | 13213 | -0.156 | -0.017304 / 0.0024837 / 0.014016 / -0.00095543 | 0.002684 | rejected (low confidence) |
| target share trend | nfl/player_receptions | synthetic half-point recent 8 appearance average (targets fixed 5.5) | 13213 | -0.02228 | -0.017272 / 0.00089418 / 0.0099509 / -0.00068266 | 0.002751 | rejected (low confidence) |
| opponent allowed by position | nfl/player_receptions | synthetic half-point recent 8 appearance average (targets fixed 5.5) | 13213 | -0.0571 | -0.014636 / 0.00038188 / 0.008516 / -0.00056982 | 0.008693 | rejected (low confidence) |
| rest | nfl/player_receptions | synthetic half-point recent 8 appearance average (targets fixed 5.5) | 13213 | -0.08948 | -0.010193 / 0.0039957 / 0.011565 / 7.8469e-05 | 0.01049 | rejected (low confidence) |
| historical weather proxy | nfl/player_receptions | synthetic half-point recent 8 appearance average (targets fixed 5.5) | 13213 | 0.007191 | -0.012633 / 0.0015295 / 0.0098005 / -0.00032695 | 0.003079 | rejected (low confidence) |
| role/snap trend | nfl/player_reception_yds | synthetic half-point recent 8 appearance average (targets fixed 5.5) | 13213 | 0.01695 | 0.011524 / 0.00013606 / 0.00035105 / 0.00017947 | 5.084e-06 | kept (paper-only runtime) (low confidence) |
| target share trend | nfl/player_reception_yds | synthetic half-point recent 8 appearance average (targets fixed 5.5) | 13213 | -0.204 | 0.0084646 / -0.001742 / 0.00023466 / 0.00012116 | 0.01049 | rejected (low confidence) |
| opponent allowed by position | nfl/player_reception_yds | synthetic half-point recent 8 appearance average (targets fixed 5.5) | 13213 | -0.4422 | 0.0073431 / -0.0033107 / -0.00040322 / -0.00016334 | 1 | rejected (low confidence) |
| rest | nfl/player_reception_yds | synthetic half-point recent 8 appearance average (targets fixed 5.5) | 13213 | -0.06209 | 0.0079846 / -0.00022424 / 4.0174e-05 / 4.06e-05 | 1 | rejected (low confidence) |
| historical weather proxy | nfl/player_reception_yds | synthetic half-point recent 8 appearance average (targets fixed 5.5) | 13213 | 0.01135 | 0.0080736 / 1.1893e-05 / 8.2533e-05 / 4.4846e-05 | 0.6565 | rejected (low confidence) |
| role/snap trend | nfl/player_pass_yds | synthetic half-point recent 8 appearance average (targets fixed 5.5) | 2117 | 0.0587 | 0.0029785 / 0.012482 / 2.5727e-05 / 1.2398e-05 | 1 | rejected (low confidence) |
| target share trend | nfl/player_pass_yds | synthetic half-point recent 8 appearance average (targets fixed 5.5) | 2117 | 0.5933 | -0.01747 / -0.022265 / -0.00020073 / -4.1735e-05 | 0.8968 | rejected (low confidence) |
| opponent allowed by position | nfl/player_pass_yds | synthetic half-point recent 8 appearance average (targets fixed 5.5) | 2117 | 1.214 | -0.028267 / -0.016481 / -0.00013204 / -0.00011416 | 1 | rejected (low confidence) |
| rest | nfl/player_pass_yds | synthetic half-point recent 8 appearance average (targets fixed 5.5) | 2117 | -1.189 | -0.044231 / -0.028196 / -0.00061615 / -0.00013482 | 1 | rejected (low confidence) |
| historical weather proxy | nfl/player_pass_yds | synthetic half-point recent 8 appearance average (targets fixed 5.5) | 2117 | -0.1483 | -0.023757 / -0.020274 / -0.00018452 / -7.8266e-05 | 1 | rejected (low confidence) |
| role/snap trend | nfl/player_rush_yds | synthetic half-point recent 8 appearance average (targets fixed 5.5) | 5491 | 0.978 | 0.0050453 / 0.0099131 / 0.0019238 / 0.00090429 | 0.01436 | rejected on confirmation (low confidence) |
| target share trend | nfl/player_rush_yds | synthetic half-point recent 8 appearance average (targets fixed 5.5) | 5491 | 0.1612 | -0.053687 / -0.006331 / -0.00051542 / -0.00025976 | 1 | rejected (low confidence) |
| opponent allowed by position | nfl/player_rush_yds | synthetic half-point recent 8 appearance average (targets fixed 5.5) | 5491 | -0.3104 | -0.087962 / -0.014067 / -0.0014677 / -0.00071018 | 1 | rejected (low confidence) |
| rest | nfl/player_rush_yds | synthetic half-point recent 8 appearance average (targets fixed 5.5) | 5491 | -0.4107 | -0.045247 / -0.00070914 / -0.00018601 / -7.9493e-05 | 1 | rejected (low confidence) |
| historical weather proxy | nfl/player_rush_yds | synthetic half-point recent 8 appearance average (targets fixed 5.5) | 5491 | -0.2597 | -0.10278 / -0.0095703 / -0.0021566 / -0.0010497 | 1 | rejected (low confidence) |
| late injuries/vacated usage | all applicable props | unavailable | 0 | — | — | — | untestable: no suitable pregame data (unknown) |
| goalie confirmation | NHL points | unavailable | 0 | — | — | — | untestable: no suitable pregame data (unknown) |
| line movement | all applicable props | unavailable | 0 | — | — | — | untestable: no suitable pregame data (unknown) |
| game total/spread and blowout | all applicable props | unavailable | 0 | — | — | — | untestable: no suitable pregame data (unknown) |
| NFL man/zone and WR/CB | NFL props | unavailable | 0 | — | — | — | untestable: no suitable pregame data (unknown) |
| NFL forecast weather | NFL props | unavailable | 0 | — | — | — | untestable: no suitable pregame data (unknown) |
| referee crews | NFL props | unavailable | 0 | — | — | — | untestable: no suitable pregame data (unknown) |
| capper consensus (research/X_CAPPERS.md) | all applicable props | unavailable | 0 | — | — | — | untestable: no suitable pregame data (unknown) |
| injury/usage clues NFL/NHL | all applicable props | unavailable | 0 | — | — | — | untestable: no suitable pregame data (unknown) |
| NFL travel distance | NFL props | unavailable | 0 | — | — | — | untestable: no suitable pregame data (unknown) |

## Confirmation: current projection mean vs joint surviving corrections

| Market | N | MAE before → after | Log loss before → after | Brier before → after | ECE before → after | Gate |
|---|---:|---|---|---|---|---|
| nba/player_points | 26224 | 4.61896 → 4.61119 | 0.67679 → 0.67569 | 0.24197 → 0.24145 | 0.01261 → 0.01424 | False |
| nba/player_rebounds | 26224 | 1.89538 → 1.89405 | 0.66547 → 0.66485 | 0.23647 → 0.23620 | 0.00934 → 0.01029 | False |
| nba/player_assists | 26224 | 1.35069 → 1.34933 | 0.66131 → 0.66058 | 0.23449 → 0.23414 | 0.01621 → 0.01685 | False |
| nba/player_threes | 26224 | 0.91270 → 0.91215 | 0.60670 → 0.60625 | 0.21030 → 0.21014 | 0.02244 → 0.02225 | True |
| nba/player_points_rebounds_assists | 26224 | 6.22143 → 6.22143 | 0.69118 → 0.69118 | 0.24824 → 0.24824 | 0.04844 → 0.04844 | False |
| nhl/player_shots_on_goal | 47230 | 1.01200 → 1.01170 | 0.64489 → 0.64488 | 0.22683 → 0.22682 | 0.00667 → 0.00724 | False |
| nhl/player_points | 47230 | 0.52129 → 0.52129 | 0.58051 → 0.58051 | 0.19722 → 0.19722 | 0.00749 → 0.00749 | False |
| nfl/targets6 | 2254 | 1.91508 → 1.91508 | 0.41785 → 0.41785 | 0.13611 → 0.13611 | 0.01944 → 0.01944 | False |
| nfl/player_receptions | 3437 | 1.32296 → 1.32296 | 0.66636 → 0.66636 | 0.22572 → 0.22572 | 0.02702 → 0.02702 | False |
| nfl/player_reception_yds | 3437 | 19.05721 → 19.04392 | 0.66177 → 0.66124 | 0.23447 → 0.23421 | 0.04608 → 0.04485 | True |
| nfl/player_pass_yds | 532 | 63.86487 → 63.86487 | 0.67808 → 0.67808 | 0.24197 → 0.24197 | 0.04743 → 0.04743 | False |
| nfl/player_rush_yds | 1447 | 19.72655 → 19.69939 | 0.66259 → 0.65936 | 0.23508 → 0.23355 | 0.04606 → 0.05050 | False |

## Refinement confirmation

| Refinement | N | MAE before → after | Log loss before → after | Brier before → after | ECE before → after | Verdict |
|---|---:|---|---|---|---|---|
| recent minutes x shrunk assists rate NB | 26224 | 1.35069 → 1.37596 | 0.66131 → 0.67228 | 0.23449 → 0.23882 | 0.01621 → 0.04773 | rejected |
| shrunk last-season rate x recent TOI NB | 47230 | 1.01200 → 1.02497 | 0.64489 → 0.65038 | 0.22683 → 0.22912 | 0.00667 → 0.00926 | rejected |

## Synthetic-line hit rates (confirmation)

These are all-decision hit rates, with no price or minimum-edge selection. Break-even at −110 is 52.38095%; actual-price evaluation is unavailable.

| Market | N | Current hit rate | Candidate hit rate | Candidate minus break-even |
|---|---:|---:|---:|---:|
| nba/player_points | 26224 | 57.009% | 57.222% | 4.841% |
| nba/player_rebounds | 26224 | 59.400% | 59.365% | 6.985% |
| nba/player_assists | 26224 | 60.193% | 60.342% | 7.961% |
| nba/player_threes | 26224 | 66.264% | 66.359% | 13.978% |
| nba/player_points_rebounds_assists | 26224 | 56.387% | 56.387% | 4.006% |
| nhl/player_shots_on_goal | 47230 | 62.678% | 62.689% | 10.308% |
| nhl/player_points | 47230 | 70.603% | 70.603% | 18.222% |
| nfl/targets6 | 2254 | 79.991% | 79.991% | 27.610% |
| nfl/player_receptions | 3437 | 63.515% | 63.515% | 11.134% |
| nfl/player_reception_yds | 3437 | 60.838% | 60.983% | 8.602% |
| nfl/player_pass_yds | 532 | 57.331% | 57.331% | 4.950% |
| nfl/player_rush_yds | 1447 | 59.779% | 60.608% | 8.227% |

## Untestable: no suitable pregame data

- late injuries/vacated usage: NBA absence membership derived from realized participation; no timestamped historical announcements
- goalie confirmation: starter from box score; no confirmation timestamps
- line movement: quote captures lack verified historical box-score linkage for this lab
- game total/spread and blowout: NFL cached closing game lines lack capture timestamps; NBA/NHL no historical market lines
- NFL man/zone and WR/CB: no coverage or assignment data
- NFL forecast weather: only historical prior-game weather; not game-day forecasts
- referee crews: NFL schedule has referee names but no full crew or pregame publication timestamps; NBA/NHL no crew features
- capper consensus (research/X_CAPPERS.md): no historical timestamped graded picks
- injury/usage clues NFL/NHL: no timestamped availability data
- NFL travel distance: schedule venues exist but no geocoded venue/travel feature panel; rest is tested separately
