# Round 1462 — NBA price-free game winner model

## Head-coach review

R1461 protected the noon embargo, but a loop that only repeats a gate has made no model progress. This round builds a real date-isolated winner forecast, scores it against a fixed Elo benchmark and checks market coverage. It does not recycle the closed prop samples or open a new forward cohort. The training history and prior research are exposed, so do not mistake a historical backtest for a fresh edge.

## Result: no demonstrated market edge; no promotion

The model uses Elo, trailing game margin, rest, back-to-backs and approximate schedule-based travel; the fit sees only earlier dates. On **3,186 games** from January 4, 2024 through April 12, 2026, after 500 warmup games, its home-win log loss was **0.60819** versus Elo **0.61508**, and Brier was **0.21035** versus **0.21342**. The fixed four-test family includes two unavailable market comparisons (p=1). Difference is model minus Elo; lower is better.

| Metric | Difference | Game-bootstrap familywise 95% interval | Holm-adjusted p |
|---|---:|---:|---:|
| Log loss | -0.00689 | [-0.01469, +0.00105] | 0.0984 |
| Brier | -0.00307 | [-0.00642, +0.00037] | 0.0984 |

Neither passes the 5% Holm threshold. Intervals use Bonferroni 98.75% marginal bootstrap quantiles to conservatively support 95% simultaneous coverage across four planned tests; they are not Holm-inverted intervals. The 5,000 game resamples do not capture dependence from shared teams, dates, or overlapping rolling fits. Holm corrects this round's four specified tests, not the full history of model selection and overlapping research.

Both-side model calibration: in the 70–80% range, mean **74.77%**, 535/719 wins (**74.41%**); in 80–90%, mean **84.49%**, 399/487 wins (**81.93%**). These are descriptive and depend on the model-selected bands. Season log loss model/Elo: 2023–24 partial 0.62803/0.62307 (724 games), 2024–25 0.60611/0.61712 (1,231), 2025–26 0.59859/0.60834 (1,231). Per-season scores are descriptive, not additional significance tests.

`data/odds_hist.db` was opened read-only. Its NBA `prop_lines` markets are player assists, points, rebounds and threes; `events` has no prices. There is **no NBA game moneyline close** in this database, so the requested matched de-vigged closing comparison is unavailable. No Kalshi ask, fees, executable fill or paper P&L was established. 750x/1000x ticket count for this study is zero; joint probability, fill-implied payout comparison and paper ROI are unavailable. This model is not validated for making tickets.

## Scope and integrity

Historically timestamped pre-tip injury/lineup records were not established or joined, so injuries are **not included**. Travel is the precomputed approximate city-to-city schedule distance, not observed flights; source data custody and completeness of schedule changes are not independently verified here. Lack of these inputs prevents claiming the complete requested feature set. Rest missing values use a fixed prior, travel missing values use zero plus an indicator. Same-date predictions are all made before the date updates Elo and form, and the logistic fit uses only prior dates; standardization is fit inside each training fold. A pre-score amendment resolves neutral-site orientation without consulting model results; a later reporting correction replaces unadjusted intervals with conservative simultaneous intervals. See [PREREG](PREREG.md) and [AMENDMENT](AMENDMENT.md).

The closed November prop cohorts and 2026–27 factor holdout were excluded. Prior factor research shares some historical team games but uses different outcomes. This is an exposed development look; the dedicated look ledger records registration and the scored result. NHL v1 includes four unstarted Dec 4 games; its all-final gate is not met. NHL v2 and CBB planned cohorts have later date/sample/seal gates; the noon Dec 3 forward cohorts were not opened.

Verification: two tests passed, covering same-date outcome isolation, later-state response, no future games, and unique game IDs. Results and per-game predictions are reproducible with `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 score.py`. Available disk was approximately 12 GB, below 25 GB; no bulky derived files owned by this round were eligible for compression or archiving. No raw or other party's files were removed or changed.
