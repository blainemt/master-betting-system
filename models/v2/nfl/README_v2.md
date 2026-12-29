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

## Wave N replay and weekend context (2026-10-30)

No v4 feature is promoted. See `research/loop_runs/nflcfb_2026-10-30/N_SUMMARY.md` for the per-market weekend NO GO and exact evidence. `v4_replay.py` reconstructs the actual selected P0 constructor (including aliases), refits weekly on earlier PT dates, refits the existing receiving-yards signal, and evaluates the exported serving distribution. October22/29 operational parity passes; October25 retains mismatches. Historical publication certification is incomplete. Never call retained raw OOF or a final fitted artifact a certified historical served probability.

Reproduce in order (all raw downloads and replay data stay under `data/raw/nfl_v4/`; no live model artifact is rewritten):

```sh
python3 models/v2/nfl/v4_replay.py
python3 models/v2/nfl/v4_real2026.py
python3 models/v2/nfl/v4_injuries.py
python3 models/v2/nfl/v4_games.py
python3 models/v2/nfl/v4_report.py
python3 -m pytest -q tests/test_nfl_v4.py -p no:cacheprovider
```

The replay cache is immutable per run directory; source/protocol changes require a new cache namespace, never silent reuse as a new experiment. Cached HTTP failures are retained too. The 2026 stats release is `stats_player/stats_player_week_2026.csv` (the older `player_stats/player_stats_2026.csv` returns404). The additive loader preserves original observations and appends completed newer dates only. Existing PBP context is still the incumbent cached `nfl_v2/v3/pbp_teams.csv`; do not claim all selected PBP variables were refreshed with the weekly player stats.

The daily CLI now uses matched public ESPN pregame events/current game lines, the current cached weekly roster and additive stats, and public Open-Meteo kickoff-hour forecasts. When ESPN lacks stadium coordinates it explicitly uses the venue city center, not exact stadium coordinates. It caches current ESPN injury evidence and discloses prior target/carry share of reported absent teammates. No unvalidated injury/QB/weather/game-script effect is added to the selected mean. Every player and market carries `inputs`, selected-model column names, missing-input reasons and explicit adjustment flags. New-team players still follow incumbent eligibility; a mover admission change did not pass a paired gate. All new forecast files are research/paper.

Forecast writes are exclusive: existing base files get `_v4.json`, and a timestamped `_v4_...json` is used when both already exist. `N_WEEKEND_OUTPUTS.json` identifies the latest reviewed outputs. No frozen list is regenerated. `weekend_gate.py` is only an admission recommendation until the exact proposed `N_SHARED_HOOK.diff` is applied by the operator; no shared serving file was edited by Wave N. No predictive promotion means there is no NFL_V4 switch or PROMOTED entry.
