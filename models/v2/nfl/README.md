# NFL v2 player props

Reproduce with `python3 models/v2/nfl/train_eval.py`, then `python3 models/v2/nfl/report.py`. Forecast with `python3 models/v2/nfl/predict_daily.py --date YYYY-MM-DD`. Only free cached nflverse data is used. Artifacts are local trusted Python pickles.

## Results

Binary log loss (lower is better). CV is expanding seasons 2021–2024. Holdout is 2025, evaluated once after family selection. Live is 2026 weeks 1–6 with models fitted through 2025; this is a retrospective current-season backtest, not independently timestamped prospective performance. Production artifacts subsequently fit all observed games through 2026-10-19.

| Market | Selected | CV n | CV loss | 2025 loss | v1 2025 loss | Live loss |
|---|---|---:|---:|---:|---:|---:|
| targets6 | ensemble | 8846 | 0.4477 | 0.4169 | 0.4266 | 0.4858 |
| player_receptions | v1 | 13213 | 0.6672 | 0.6529 | 0.6529 | 0.6726 |
| player_reception_yds | glm | 13213 | 0.6694 | 0.6624 | 0.6689 | 0.6693 |
| player_pass_yds | ensemble | 2117 | 0.6720 | 0.6671 | 0.6826 | 0.6893 |
| player_rush_yds | ensemble | 5491 | 0.6737 | 0.6638 | 0.6729 | 0.6490 |

Blaine WR6 is fixed (2020–2022 training, 2023 calibration); CV comparisons in 2021–2023 are contaminated. WR6 selection uses only 2024. All other markets select using mean 2021–2024 pseudo-line loss; prefer GLM within 0.002 of the best. Hyperparameters are fixed before evaluation. No holdout-based selection. Receptions retains v1: the new families did not beat it.

| WR6 family | Honest 2024 loss | Gain vs Blaine | Date bootstrap 95% CI |
|---|---:|---:|---|
| v1 | 0.4412 | 0.0000 | [0.0000, 0.0000] |
| glm | 0.4369 | 0.0042 | [-0.0073, 0.0141] |
| xgboost | 0.4365 | 0.0046 | [-0.0042, 0.0127] |
| lightgbm | 0.4345 | 0.0067 | [-0.0023, 0.0154] |
| ensemble | 0.4322 | 0.0089 | [-0.0002, 0.0173] |

`results.json` contains every family, MAE, Brier, integer outcome log score, fixed-line loss, ten-bin calibration, seasonal metrics, date-clustered bootstrap CIs (800 replicates), and checks. CIs crossing zero do not establish superiority. CV selection uncertainty is not included.

## Data and features

Weekly player stats 2020–2026, schedules, cached snap counts, and 2026 weekly rosters. Source URLs:

- `https://github.com/nflverse/nflverse-data/releases/download/snap_counts/snap_counts_{season}.csv`
- `https://github.com/nflverse/nflverse-data/releases/download/weekly_rosters/roster_weekly_2026.csv`
- Existing `data/raw/nfl_week_{season}.csv` and `data/raw/nfl_games.csv` supplied by the workspace.

Three/eight appearance means for targets, receptions, receiving yards, attempts, passing yards, carries, rushing yards, target share, air-yard share, WOPR, receiving air yards and offensive snap share; EWMA (alpha .35) shares; prior team attempts/pass rate; routes proxy = snap EWMA × prior team attempts; prior opponent targets/yards allowed to the position (WR/TE/RB, QB structural zero); rest, home, TE indicator, week, dome, market total and implied team total. Team/opponent windows use eight prior games. Player history stops at a team change and excludes appearances more than 365 days old. Snap names are normalized and matched by game/team; missing snaps are zero, a limitation.

Schedule spread sign: positive means home favored. Home implied total = total/2 + spread/2; away = total/2 − spread/2. Historical closing-ish consensus lines are allowed here; operational forecasts must substitute CURRENT market lines. Missing lines use 44 total and zero spread plus a missing flag. Roof is known venue information. Actual same-game temperature/wind are excluded because their pregame publication times are unavailable; lagged prior-game weather averages serve as weak proxies, with defaults 60°F and 5 mph. These are not weather forecasts.

## Families and distributions

v1: exact saved Blaine WR6 probability at 5.5; ridge alpha 5 on prior 3/8 targets/receptions/yards, QB attempts/yards. TE extends WR ridge, RB uses carries/rush yards because v1 has no RB market. Historical v1 QB same-game attempt eligibility is replaced with prior-three mean attempts >=10. A genuine continuous team spell is enforced for all models, correcting the v1 team-history filter. Thus ridge comparisons use the v1 estimator on the shared honest population, rather than reproducing its biased eligibility.

GLM: standardized Poisson regression alpha .1 for counts; Gaussian ridge alpha 100 for yards. XGBoost: count:poisson / reg:tweedie, 130 shallow trees; LightGBM: poisson / tweedie, 130 trees with seven leaves. Ensemble averages the three new means and fits its own distribution. Counts use training residual method-of-moments negative-binomial dispersion, except v1 Poisson. Frozen WR6 redistributes Poisson mass above/below six to reproduce the saved probability exactly. That auxiliary full-count distribution is not part of Blaine’s original binary model. Yards use 999 training residual quantiles standardized by sqrt(mean), except QB absolute residuals, with Gaussian smoothing for probabilities and integer-yard log scores. Exported 99 quantiles use the empirical residuals; they approximate the smoothed scoring distribution. No probability calibration is applied, so no calibrator uses future folds.

Pseudo lines: floor(prior-ten same-spell mean)+0.5; WR6 always 5.5. Additional fixed lines: receptions 3.5, receiving yards 49.5, passing yards 224.5, rushing yards 49.5. These are forecasting diagnostics, not sportsbook lines or betting returns. Yards may be negative; empirical quantiles preserve that support. Count PMFs cover at least 99.9% mass.

## Checks and limitations

Executed 500 random provenance checks per market, all strictly before the game date. Histories update in date batches: no same-day games can enter features. No same-game targets, snaps, attempts, yards, or realized weather enter predictors or QB eligibility. Shuffled-label GLM checks compare to a line-conditioned training base rate; numerical results and pass/fail are in results.json. Any >0.03 CV gain triggers top-feature ablation; none was triggered in this run. Feature selection and residual distribution fits use training data only.

Population is conditional on recorded participation and at least three prior same-team appearances. This excludes rookies, recent transfers and some backups; daily output lists explicit abstentions. Rosters use the latest cached week no later than the scheduled week, ACT status only. This is not injury reporting or confirmed participation. Players without any recorded stat row are not scored as zero; snap-only appearances can therefore be underrepresented. Live snapshots are supplied data and independently unverified. Raw file publication timestamps and historical market availability are not archived; strict game-date provenance is enforced but historical source availability cannot be independently certified.

The predictor uses nfl_games.csv as explicitly requested, not ESPN. With no --date it picks the next scheduled date. It rebuilds prior features, checks artifact cutoff before issuance date, and exits nonzero without writing if no games/usable data exist. Current cached files are never re-downloaded. Refresh missing snapshots under data/raw/nfl_v2 before retraining; supplied weekly stats remain read-only.

## Frozen week-six study

Matched 115/132 forecasts across 14 games; 17 missing identities/game stat rows excluded as unknown. Player-weighted calibrated loss 0.4202, raw 0.4206, prior-hit 0.4496. Equal-game calibrated loss 0.4217. Frozen forecasts are graded unchanged, not reconstructed.


## v3 upgrade and frozen evaluation

Run `PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=2 python3 models/v2/nfl/v3_train.py`. A persisted holdout guard refuses a second scoring run. Original v2 artifacts remain unchanged; `results_v2.json` and `README_v2.md` retain the original reports. Selection in `artifacts/v3/selection.json` is frozen before holdout scoring. `results.json` chooses among old and new families by CV with the existing simplicity tolerance; daily inference reads that choice.

The v2 holdout was already examined. This is a frozen new-model evaluation on the same seasons, not a fresh blind holdout. All model inputs use dates strictly before the game; NBA inferred absences and NHL starter identity are explicitly permitted exceptions with availability caveats. Half-life candidates 3/7/14 appearances are compared by CV only. GLM and LightGBM learn multiplicative corrections to the EB opportunity chain. NB excess variance is exp(b0) × mean^b1, fitted by training likelihood. Yards use a training-fitted heteroscedastic Gaussian; negative-yard support is retained. Selection uses binary loss at the original scoring lines; CRPS is reported as an independent distribution diagnostic rather than tuned on holdout.

| Market | Daily chosen | v3 challenger | CV v1 / v2 / v3 | Holdout v1 / v2 / v3 | v3 CV Brier / CRPS | v3 holdout Brier / CRPS |
|---|---|---|---|---|---|---|
| targets6 | v3_lightgbm | v3_lightgbm | 0.45622 / 0.44771 / 0.44785 | 0.42660 / 0.41695 / 0.41903 | 0.14594 / 1.355 | 0.13705 / 1.267 |
| player_receptions | v3_lightgbm | v3_lightgbm | 0.66719 / 0.66719 / 0.65793 | 0.65291 / 0.65291 / 0.63983 | 0.23223 / 0.962 | 0.22442 / 0.895 |
| player_reception_yds | glm | v3_eb_h7 | 0.67832 / 0.66937 / 0.69254 | 0.66891 / 0.66241 / 0.69537 | 0.24705 / 14.801 | 0.24863 / 14.189 |
| player_pass_yds | ensemble | v3_glm | 0.68341 / 0.67203 / 0.67972 | 0.68260 / 0.66706 / 0.67001 | 0.24035 / 44.960 | 0.23808 / 44.849 |
| player_rush_yds | ensemble | v3_eb_h7 | 0.67711 / 0.67371 / 0.68010 | 0.67293 / 0.66384 / 0.67855 | 0.24358 / 14.681 | 0.24282 / 14.588 |

Calibration tables, date-clustered 1,000-replicate CIs, per-line metrics, feature ablations and shuffled-label results are in results.json. Positive improvement CI means baseline minus candidate loss. Holdout absolute-loss CIs are labelled separately. NHL v2 count logscore has the opposite sign from v3. NFL retains pseudo-line-only selection; fixed-line scores are separate. WR6 selection and CI comparisons should use clean 2024 only: the saved Blaine baseline trained on 2021–23.

- targets6: CV gain vs v2 `{'diff': -0.0001374219470806068, 'lo': -0.0034375125233556134, 'hi': 0.0034235916585419546, 'clusters': 251}`; holdout loss CI `{'diff': 0.41902844931642674, 'lo': 0.3989205500491788, 'hi': 0.43993085991309566, 'clusters': 64}`.
- player_receptions: CV gain vs v2 `{'diff': 0.00926045050026715, 'lo': 0.005329559320974113, 'hi': 0.013075112712624225, 'clusters': 251}`; holdout loss CI `{'diff': 0.6398349415685686, 'lo': 0.6291505985369479, 'hi': 0.6492412960427885, 'clusters': 64}`.
- player_reception_yds: CV gain vs v2 `{'diff': -0.023168972167907368, 'lo': -0.028130438982230218, 'hi': -0.017954410764479355, 'clusters': 251}`; holdout loss CI `{'diff': 0.6953718361365794, 'lo': 0.6875018223553164, 'hi': 0.702679578077143, 'clusters': 64}`.
- player_pass_yds: CV gain vs v2 `{'diff': -0.007692885059011271, 'lo': -0.01391928434573159, 'hi': -0.0011343345511342048, 'clusters': 248}`; holdout loss CI `{'diff': 0.6700122289237773, 'lo': 0.6480120071479101, 'hi': 0.6896481258795578, 'clusters': 64}`.
- player_rush_yds: CV gain vs v2 `{'diff': -0.0063924178469046845, 'lo': -0.013219819308084834, 'hi': 0.0002652970267514536, 'clusters': 251}`; holdout loss CI `{'diff': 0.6785505059421504, 'lo': 0.672878714873306, 'hi': 0.6839562090224287, 'clusters': 64}`.

- No claim of sportsbook superiority without eligible closing odds.
- NHL actual starter marker is assumed to represent pregame confirmation; announcement timestamps unavailable. Daily fallback uses .900 prior until confirmed.
- NHL cached summary provides SOG, not all shot attempts. Attempts/60 unavailable; SOG/60 used explicitly.
- NFL FTN availability and PBP coverage recorded in raw source manifest. No invented FTN routes. Lagged weather remains a weak proxy, not a forecast.
- NBA absence proxy can leak late DNP information; clean models and paired sensitivity reported.
- NHL/NFL old holdout per-row forecasts missing: old holdout CRPS and paired improvement CIs unavailable.

Targets = prior projected team dropbacks × snap share × shrunk targets/(snaps × prior team dropbacks). Receptions multiply an aDOT-shrunk catch rate; receiving yards multiply shrunk yards/reception. QB yards use dropbacks × shrunk Y/A. Implied total, spread and pass-rate are learned correction inputs. Opponent-adjusted EPA state has a learned coefficient, never a fixed bump. Prior target rank defines WR1/WR2; TE/RB defense uses position. PBP availability is explicit. FTN play charting does not establish complete routes and is not used as if it did. Lagged weather retained; no realized same-game weather.

Training runtime: 17.7 seconds. No wager profitability established.

## Final audit of retained forecasts

All three requested daily files are validated separately after generation. These checks do not change model choices. Target-game outcome mutation checks: [{"name": "v3_same_date_outcome_mutation", "passed": true, "result": "On 2020-12-28, changed every current player count, snap share and usage stat. All original and v3 predictors unchanged."}]

| Market/version | CV log loss | CV Brier | CV CRPS | Holdout log loss | Holdout Brier | Holdout CRPS |
|---|---:|---:|---:|---:|---:|---:|
| targets6 v1 | 0.45622 | 0.14921 | 1.38446 | 0.42660 | 0.13847 | unavailable |
| targets6 v2 | 0.44771 | 0.14626 | 1.37424 | 0.41695 | 0.13550 | unavailable |
| targets6 v3 | 0.44785 | 0.14594 | 1.35502 | 0.41903 | 0.13705 | 1.26741 |
| player_receptions v1 | 0.66719 | 0.23719 | 0.97413 | 0.65291 | 0.23044 | unavailable |
| player_receptions v2 | 0.66719 | 0.23719 | 0.97413 | 0.65291 | 0.23044 | unavailable |
| player_receptions v3 | 0.65793 | 0.23223 | 0.96239 | 0.63983 | 0.22442 | 0.89549 |
| player_reception_yds v1 | 0.67832 | 0.24252 | 13.97150 | 0.66891 | 0.23795 | unavailable |
| player_reception_yds v2 | 0.66937 | 0.23795 | 13.85334 | 0.66241 | 0.23486 | unavailable |
| player_reception_yds v3 | 0.69254 | 0.24705 | 14.80061 | 0.69537 | 0.24863 | 14.18904 |
| player_pass_yds v1 | 0.68341 | 0.24467 | 45.67179 | 0.68260 | 0.24449 | unavailable |
| player_pass_yds v2 | 0.67203 | 0.23717 | 44.50649 | 0.66706 | 0.23636 | unavailable |
| player_pass_yds v3 | 0.67972 | 0.24035 | 44.96042 | 0.67001 | 0.23808 | 44.84929 |
| player_rush_yds v1 | 0.67711 | 0.24204 | 14.30541 | 0.67293 | 0.24010 | unavailable |
| player_rush_yds v2 | 0.67371 | 0.24032 | 14.23381 | 0.66384 | 0.23570 | unavailable |
| player_rush_yds v3 | 0.68010 | 0.24358 | 14.68124 | 0.67855 | 0.24282 | 14.58774 |

WR6 selection audit: `{"issue": "Original v3 WR6 selection used calendar year >=2024 rather than season==2024, admitting late 2023-season games. Original frozen choice not revised after holdout. Source now uses exact season IDs.", "correct_2024_scores": {"v3_eb_h7": 0.43534485495095215, "v3_glm": 0.4328481372350536, "v3_lightgbm": 0.4286774885333011, "ensemble": 0.43221951404593256, "v1": 0.44115995221633364}, "correct_2024_choice": "v3_lightgbm", "frozen_choice_unchanged": true}`. This is a post-run validation of retained CV predictions; holdout never changes the frozen choice.

WR6 clean-2024-only gain vs v2: `{"diff": 0.003542025512631482, "lo": -0.00082745402814574, "hi": 0.007696562166603247, "clusters": 65}`. Pooled earlier-year CIs contain baseline contamination and do not establish significance. The v3 targets holdout loss is slightly worse than v2 (choice remains fixed from CV). FTN CSVs for 2022–2026 were retrieved and cached, but not used: their schema has play charting without player routes/participation. PBP data are used.

Unavailable NHL/NFL v1/v2 holdout CRPS and paired holdout improvement intervals are intentionally not fabricated. Old reports did not save per-row holdout predictions; original aggregate metrics are retained. Absolute v3 holdout loss CIs are available. No original family was reselected from holdout.

Runtime excludes already cached source/feature preparation.

## Frozen v4 angle corrections

`models/angles/` retains the globally BH-corrected discovery and guarded one-look
confirmation experiment. Receiving yards now uses `v4_angle_tilt` over the prior
GLM; rushing yards uses the same family over the prior ensemble. Features are
prior target-share EWMA and prior-three snap-share **levels**, not air-yard share
or snap trend. The joint 2025 gains versus the previous chosen families are
0.00692 [0.00383, 0.01006] and 0.01789 [0.00962, 0.02790] log loss respectively.
2025 had already been examined in prior v2/v3 research; this is not fresh blind
evidence. Full CDF tilts preserve monotonicity and negative-yard support; the
predictor numerically inverts them to export 99 quantiles. Frozen CV coefficients
are combined with original base families refit through 2026-10-19, under
`artifacts/v4/`. Composite CV is exploratory after feature selection; its first
season retains base probabilities when no earlier OOF calibration data exists.
Earlier result tables above document v2/v3; current choices live in results.json
and research/MODEL_SCOREBOARD.md. No other market choice changed.
