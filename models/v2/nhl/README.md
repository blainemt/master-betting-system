# NHL skater props v2

Run from the repository root:

```sh
python3 models/v2/nhl/fetch.py
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 models/v2/nhl/train_eval.py
python3 models/v2/nhl/predict_daily.py --date 2026-10-21
```

All fetches are public, cached in `data/raw/nhl_v2/`, with at most six concurrent requests. Existing api-web boxscores are read from `data/raw/nhl_box/`. The stats REST timeonice and summary reports work without authentication; shiftcharts are unnecessary. Season queries silently truncate at 10,000 rows, so the final fetch uses 200-game partitions and stable gameId/playerId pagination. Old truncated discovery caches are retained but never used by training.

Features include prior 3/5/10/20-game outcome means and EWMAs, season means, v1 shrunken last-10 means, prior TOI and PP TOI, PP share, shots and points per 60, PP points share, position, home status, season/career games played, team and opponent prior 10/20 shots/goals for and against, team goalie save percentage, and rest/back-to-back flags. Rolling windows cross season boundaries; season means and v1 features reset at the season boundary. EWMAs use the preceding 100 appearances, initialized to fixed priors. Cold starts use fixed defaults. Player/team history is explicitly filtered to dates strictly less than the target date.

Goalie features aggregate saves and shots faced by the opposing team's goalies over its preceding 20 games, shrunk by 90 saves / 100 shots. Actual same-game starter identity is never a feature. Position and team membership come from boxscore metadata, assumed knowable pregame; outcomes and minutes from that boxscore only update history after prediction features are built. Models are conditional on playing positive TOI; they do not model scratches or injuries.

Families: exact v1 shrunken Poisson SOG baseline and refitted v1 Poisson GLM; standardized ridge Poisson GLM with new features; NB2 log-link IRLS with training-only moment dispersion; XGBoost count:poisson; LightGBM poisson; and an equally weighted mean ensemble of the four new models. Ensemble NB dispersion is half the NB GLM training estimate. Points uses an explicitly labelled v1 analogue with a fixed 0.45 prior and weight 10 because the original v1 implements only SOG. Tree settings and regularization are fixed in code. Selection minimizes pooled CV binary log loss, preferring the Poisson GLM if within 0.001 of the best family.

Expanding monthly validation covers 2024–25, initially training on 2023–24. Selection and settings are frozen before the 2025–26 holdout is evaluated; only baseline and chosen family receive holdout metrics. Saved operational models then refit on all data through 2025–26. Live 2026–27 evaluation uses those frozen pre-live models with rolling prior-date features. The daily artifacts use the same pre-live models. Live outcomes are never used to select a family.

Isotonic calibration is evaluated as a separate probability-only ensemble diagnostic, fitting only on earlier completed CV folds; the first month uses uncalibrated probabilities. It is not eligible for selection because one pooled calibrator across several lines does not define a coherent count PMF. Saved selected models always supply a full Poisson or NB count distribution. Daily PMFs cover at least 99.995% mass.

Binary scores pool the pseudo line floor(prior-10 mean)+0.5 and fixed SOG lines 1.5/2.5/3.5 or points lines 0.5/1.5 equally. Each line also has separate scores in results.json. Log loss and Brier are lower-is-better; count log score is mean log probability, higher-is-better. MAE evaluates predicted means. Confidence intervals are paired date-clustered bootstrap intervals (1,000 resamples); positive baseline-minus-family differences favor the family. They do not adjust for model selection.

Data coverage: {"games": 4076, "skater_games": 146714, "by_season": {"2023": 47221, "2024": 47224, "2025": 47230, "2026": 5039}, "pp_toi_coverage": 1.0}

## player_shots_on_goal

Chosen: **glm_poisson**.

| Family | CV log loss | CV Brier | CV count log score | CV MAE | Gain 95% CI | Holdout log loss | Live log loss |
|---|---:|---:|---:|---:|---|---:|---:|
| v1_baseline | 0.52275 | 0.17599 | -1.59097 | 1.0729 | 0.00000 [0.00000, 0.00000] | 0.51922 | 0.53670 |
| v1_glm | 0.51138 | 0.17159 | -1.56717 | 1.0477 | 0.01137 [0.00990, 0.01283] | — | — |
| glm_poisson | 0.50413 | 0.16882 | -1.55359 | 1.0269 | 0.01862 [0.01690, 0.02029] | 0.49832 | 0.49860 |
| negbin_glm | 0.50504 | 0.16916 | -1.55282 | 1.0292 | 0.01771 [0.01620, 0.01922] | — | — |
| xgboost | 0.50392 | 0.16873 | -1.55373 | 1.0270 | 0.01883 [0.01730, 0.02034] | — | — |
| lightgbm | 0.50468 | 0.16905 | -1.55563 | 1.0305 | 0.01807 [0.01662, 0.01947] | — | — |
| ensemble | 0.50330 | 0.16852 | -1.55058 | 1.0264 | 0.01945 [0.01794, 0.02092] | — | — |

Leakage checks:

- strict_prior_dates: PASS. "All 146714 feature provenance dates < game date; includes random sample of 1000."
- same_game_stats: PASS. "Features built before updating player/team histories; outcomes, same-game TOI and goalie identity excluded from design matrix."
- shuffled_labels: PASS. {"logloss": 0.5742429347440121, "constant_mean_logloss": 0.5737719017920148, "difference": 0.0004710329519973522}
- drop_important_feature: PASS. "Not triggered: selected family gain <= 0.03."
- same_date_outcome_perturbation_and_v1_parity: PASS. "100 sampled histories: injecting same-date SOG/points/TOI/PP=999 changes no features; SOG baseline and TOI equal original v1 implementation."

Earlier-fold isotonic diagnostic: {"logloss": 0.5038505201042179, "brier": 0.1686970044103386, "n": 47224, "note": "Earlier-fold isotonic on ensemble; diagnostic, not eligible for count-model selection."}

The tree/ensemble families did not justify selection over the chosen simpler model under the predefined rule.

## player_points

Chosen: **glm_poisson**.

| Family | CV log loss | CV Brier | CV count log score | CV MAE | Gain 95% CI | Holdout log loss | Live log loss |
|---|---:|---:|---:|---:|---|---:|---:|
| v1_baseline | 0.49395 | 0.16349 | -0.85030 | 0.5519 | 0.00000 [0.00000, 0.00000] | 0.49858 | 0.51467 |
| v1_glm | 0.48065 | 0.15870 | -0.83096 | 0.5269 | 0.01330 [0.01186, 0.01476] | — | — |
| glm_poisson | 0.47495 | 0.15659 | -0.82320 | 0.5191 | 0.01901 [0.01757, 0.02049] | 0.47934 | 0.48009 |
| negbin_glm | 0.47553 | 0.15679 | -0.82405 | 0.5168 | 0.01843 [0.01688, 0.01998] | — | — |
| xgboost | 0.47609 | 0.15702 | -0.82467 | 0.5197 | 0.01787 [0.01654, 0.01930] | — | — |
| lightgbm | 0.47692 | 0.15727 | -0.82586 | 0.5241 | 0.01704 [0.01576, 0.01852] | — | — |
| ensemble | 0.47497 | 0.15659 | -0.82313 | 0.5194 | 0.01898 [0.01767, 0.02039] | — | — |

Leakage checks:

- strict_prior_dates: PASS. "All 146714 feature provenance dates < game date; includes random sample of 1000."
- same_game_stats: PASS. "Features built before updating player/team histories; outcomes, same-game TOI and goalie identity excluded from design matrix."
- shuffled_labels: PASS. {"logloss": 0.5269585239384668, "constant_mean_logloss": 0.5251818518582811, "difference": 0.001776672080185615}
- drop_important_feature: PASS. "Not triggered: selected family gain <= 0.03."
- same_date_outcome_perturbation_and_v1_parity: PASS. "100 sampled histories: injecting same-date SOG/points/TOI/PP=999 changes no features; SOG baseline and TOI equal original v1 implementation."

Earlier-fold isotonic diagnostic: {"logloss": 0.4754840500932711, "brier": 0.15681164207612186, "n": 47224, "note": "Earlier-fold isotonic on ensemble; diagnostic, not eligible for count-model selection."}

The tree/ensemble families did not justify selection over the chosen simpler model under the predefined rule.

## Operational limitations

No bookmaker lines, prices, starting-goalie announcements, injuries, confirmed combinations, or scratches are supplied. Daily candidates come from dated-game teams and their season roster endpoint; historical roster snapshots are not guaranteed by NHL, and all roster skaters can include inactive players. The season roster endpoint supplies full display names. Opponent and team context for a traded player follows the target-game team; player history follows the player ID. Missing supplemental stats default to zero, and coverage is reported. Daily refresh gets completed boxscores strictly before the target date and no later than yesterday; it does not retrain the frozen model. Future dates use all available earlier history. Cached schedules are immutable; delete a dated cache manually if an official reschedule must be reflected. No empirical claim of beating a baseline should be inferred where the date-clustered interval includes zero. Distribution assumptions may miss tail dependence, changing roles, and overdispersion. Results provide forecasting comparisons, not estimates of betting profit.


## v3 upgrade and frozen evaluation

Run `PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=2 python3 models/v2/nhl/v3_train.py`. A persisted holdout guard refuses a second scoring run. Original v2 artifacts remain unchanged; `results_v2.json` and `README_v2.md` retain the original reports. Selection in `artifacts/v3/selection.json` is frozen before holdout scoring. `results.json` chooses among old and new families by CV with the existing simplicity tolerance; daily inference reads that choice.

The v2 holdout was already examined. This is a frozen new-model evaluation on the same seasons, not a fresh blind holdout. All model inputs use dates strictly before the game; NBA inferred absences and NHL starter identity are explicitly permitted exceptions with availability caveats. Half-life candidates 3/7/14 appearances are compared by CV only. GLM and LightGBM learn multiplicative corrections to the EB opportunity chain. NB excess variance is exp(b0) × mean^b1, fitted by training likelihood. Yards use a training-fitted heteroscedastic Gaussian; negative-yard support is retained. Selection uses binary loss at the original scoring lines; CRPS is reported as an independent distribution diagnostic rather than tuned on holdout.

| Market | Daily chosen | v3 challenger | CV v1 / v2 / v3 | Holdout v1 / v2 / v3 | v3 CV Brier / CRPS | v3 holdout Brier / CRPS |
|---|---|---|---|---|---|---|
| player_shots_on_goal | v3_glm | v3_glm | 0.52275 / 0.50413 / 0.50126 | 0.51922 / 0.49832 / 0.49600 | 0.16775 / 0.691 | 0.16578 / 0.684 |
| player_points | v3_glm | v3_glm | 0.49395 / 0.47495 / 0.47462 | 0.49858 / 0.47934 / 0.47891 | 0.15644 / 0.294 | 0.15812 / 0.299 |

Calibration tables, date-clustered 1,000-replicate CIs, per-line metrics, feature ablations and shuffled-label results are in results.json. Positive improvement CI means baseline minus candidate loss. Holdout absolute-loss CIs are labelled separately. NHL v2 count logscore has the opposite sign from v3. NFL retains pseudo-line-only selection; fixed-line scores are separate. WR6 selection and CI comparisons should use clean 2024 only: the saved Blaine baseline trained on 2021–23.

- player_shots_on_goal: CV gain vs v2 `{'diff': 0.0028750111869013475, 'lo': 0.0021747675736562937, 'hi': 0.0035771782699540637, 'clusters': 178}`; holdout loss CI `{'diff': 0.4959991030662825, 'lo': 0.49278596993138857, 'hi': 0.4991314427995822, 'clusters': 167}`.
- player_points: CV gain vs v2 `{'diff': 0.00032571636387837544, 'lo': -0.00026125222073206106, 'hi': 0.0008562296765829689, 'clusters': 178}`; holdout loss CI `{'diff': 0.47891034066819055, 'lo': 0.4736439527037437, 'hi': 0.4835594561316702, 'clusters': 167}`.

- No claim of sportsbook superiority without eligible closing odds.
- NHL actual starter marker is assumed to represent pregame confirmation; announcement timestamps unavailable. Daily fallback uses .900 prior until confirmed.
- NHL cached summary provides SOG, not all shot attempts. Attempts/60 unavailable; SOG/60 used explicitly.
- NFL FTN availability and PBP coverage recorded in raw source manifest. No invented FTN routes. Lagged weather remains a weak proxy, not a forecast.
- NBA absence proxy can leak late DNP information; clean models and paired sensitivity reported.
- NHL/NFL old holdout per-row forecasts missing: old holdout CRPS and paired improvement CIs unavailable.

ES/PP/SH means use cached timeonice endpoints. PP1/PP2 proxy = top five/next five prior PP usage on team. Goalie save% shrinks with 180 saves/200 shots; actual explicit starter identity is assumed announced pregame, but historical announcement timestamps are absent and confirmation cannot be certified. A backup entering midgame is never selected by minutes. Daily unconfirmed goalies default to .900. Cached summary lacks blocked/missed attempts; the rate is SOG/60, not mislabeled attempts/60.

Training runtime: 99.8 seconds. No wager profitability established.

## Final audit of retained forecasts

All three requested daily files are validated separately after generation. These checks do not change model choices. Target-game outcome mutation checks: [{"name": "v3_same_game_outcome_mutation", "passed": true, "result": "Changing current skater TOI/SOG/goals/assists leaves all features unchanged. Explicit opponent starter ID intentionally held fixed."}]

| Market/version | CV log loss | CV Brier | CV CRPS | Holdout log loss | Holdout Brier | Holdout CRPS |
|---|---:|---:|---:|---:|---:|---:|
| player_shots_on_goal v1 | 0.52275 | 0.17599 | 0.72223 | 0.51922 | 0.17461 | unavailable |
| player_shots_on_goal v2 | 0.50413 | 0.16882 | 0.69529 | 0.49832 | 0.16664 | unavailable |
| player_shots_on_goal v3 | 0.50126 | 0.16775 | 0.69079 | 0.49600 | 0.16578 | 0.68449 |
| player_points v1 | 0.49395 | 0.16349 | 0.30587 | 0.49858 | 0.16538 | unavailable |
| player_points v2 | 0.47495 | 0.15659 | 0.29405 | 0.47934 | 0.15832 | unavailable |
| player_points v3 | 0.47462 | 0.15644 | 0.29373 | 0.47891 | 0.15812 | 0.29938 |

Unavailable NHL/NFL v1/v2 holdout CRPS and paired holdout improvement intervals are intentionally not fabricated. Old reports did not save per-row holdout predictions; original aggregate metrics are retained. Absolute v3 holdout loss CIs are available. No original family was reselected from holdout.

Runtime excludes already cached source/feature preparation. The optimized NHL feature builder was verified identical to the original builder across all 146,714 rows.
