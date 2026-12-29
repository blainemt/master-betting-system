# v2 model contract (read fully before coding)

Repo: /workspace/master-betting (stdlib-only web app `app.py`; do NOT edit app.py, static/, models/*.py v1 files, or other leagues' folders).
Python: `python3` with numpy, pandas, scikit-learn, xgboost, lightgbm installed (user site). Network is available for FREE public data only
(no logins, no paid APIs, respect ToS, modest concurrency <= 6, cache everything under data/raw/<your_dir>/ and never re-download cached files).
Existing cached data: data/raw/nhl_box/*.json (NHL api-web boxscores 2024-25, 2025-26, 2026-27 to date), data/raw/nba_box/*.json (ESPN NBA summaries
2025-26 + current), data/raw/nfl_week_{2020..2026}.csv (nflverse player weekly), data/raw/nfl_games.csv (nfldata schedule incl. spread/total/moneylines),
models/fetch_data.py (fetch helpers), models/harness.py (metrics), v1 models models/{nhl,nba,nfl}.py and their backtests models/backtest_*.json (the v1 numbers are the
"current baseline" families you must beat).

## Evaluation rules (strict)
- Walk-forward, expanding window. Every feature for a game must be computable from data with timestamps strictly BEFORE that game's start
  (same-day earlier games are NOT allowed; use date < game date). Refit per season (or per month for in-season folds).
- The LAST complete season is a HOLDOUT: tune nothing on it; evaluate the chosen family on it exactly once at the end and report separately.
- Model families to compare at minimum: v1 baseline (as in models/<league>.py), GLM (Poisson / NegBin via sklearn PoissonRegressor or statsmodels-free
  implementation), XGBoost (objective count:poisson or reg:tweedie), LightGBM (poisson/tweedie), and a simple ensemble (average of predicted means or of
  probabilities). Optional: quantile models.
- Convert predicted means to full count distributions (Poisson or NegBin with dispersion fit on training folds only; or empirical residual quantiles) so
  P(over line) is available for any half-point line.
- Score: binary log loss + Brier at pseudo lines (line = floor(player's prior-10 mean)+0.5 and also fixed lines listed per market), full-count log score,
  MAE, calibration table (10 bins). Calibrators (isotonic or Platt on probabilities) may be fit ONLY on earlier folds.
- Report a paired date-clustered bootstrap 95% CI of (baseline logloss - model logloss) for each family vs the v1 baseline.
- Leakage checks you must actually run and report: (1) assert feature dates < game date for a random sample, (2) shuffled-label sanity run (should be ~ base-rate
  log loss), (3) drop-the-most-important-feature check if any family looks "too good" (> 0.03 log loss gain vs baseline is suspicious), (4) no use of
  same-game box-score stats (minutes/TOI/targets of the game being predicted).
- Be honest: if a fancy family doesn't beat GLM, say so and choose the simpler one.

## Outputs
1. `models/v2/<dir>/results.json`:
   {"generated": iso, "league": "...", "holdout_season": "...", "data_coverage": {...}, "markets": {"<market>": {
      "families": {"<family>": {"cv": {"n","logloss","brier","count_logscore","mae"}, "holdout": {...same...} or null (only for chosen + baseline),
                                 "ci_vs_baseline": {"diff","lo","hi"}, "calibration": [{"lo","hi","n","pred","obs"}...]}},
      "chosen": "<family>", "features": [...], "leakage_checks": [{"name","result","passed"}], "notes": "..."}}}
   Market keys must use Odds API names: NBA player_points, player_rebounds, player_assists, player_threes; NHL player_shots_on_goal, player_points;
   NFL player_receptions, player_reception_yds, player_pass_yds, player_rush_yds (+ targets6 for WR 6+ targets).
2. `models/v2/<dir>/predict_daily.py`: CLI `python3 models/v2/<dir>/predict_daily.py [--date YYYY-MM-DD]` that (re)builds features from cached data
   (optionally fetching the newest free data, cached), loads the saved chosen models (save them under models/v2/<dir>/artifacts/), and writes
   `data/predictions/<league>_<YYYY-MM-DD>.json`:
   {"generated": iso, "league": "...", "date": "YYYY-MM-DD", "model_version": "...", "players": {"<normalized name>": {"display": "Name", "team": "ABBR",
      "markets": {"<market>": {"family": "...", "mean": float, "pmf": [p0, p1, ...]  (counts; cover >= 99.9% mass) OR "quantiles": [..99 values..]
      (continuous like yards), "features_asof": "YYYY-MM-DD"}}}}}
   Normalized name = models.harness.norm_name(display). Predict for every player plausibly playing in that date's games (ESPN scoreboard for the date).
   It must exit 0 and print a one-line summary; if data is missing it writes nothing and exits non-zero with a message.
3. `models/v2/<dir>/README.md`: features, families, results table (cv + holdout vs baseline), leakage checks, limitations.
Keep runtime of train_eval under ~20 minutes. Do not git commit (the supervisor commits).
