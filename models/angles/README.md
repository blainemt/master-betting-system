# Frozen angle research

This is an offline experiment. It never fetches URLs or uses Odds API credits.
`python3 -m models.angles.harness` reuses the v3 cached feature frames and retained
chosen-family OOF predictions. NBA/NHL folds are months, NFL folds are seasons;
corrections train only on earlier OOF dates. Initial folds without 200 prior OOF
observations are excluded. WR6 residuals use clean 2024 only, so no earlier clean
fold is available for its incremental test.

Each angle has two globally BH-corrected tests (q=.10): a standardized raw-angle
covariance with outcome-minus-model probability, and incremental pseudo-line
log-loss improvement from an offset logistic correction versus the same earlier
fold's intercept-only correction. Both use paired date-clustered bootstrap
uncertainty (2,000 replicates). Negative significant effects are failures, not
kept angles. Inputs already present in chosen models test remaining calibration
information; they are not claimed to be newly discovered data. These probes do
not ablate and retrain every underlying GBM for every candidate.

`python3 -m models.angles.confirm` freezes selected positive incremental features
and coefficients before a single final-season evaluation. Its persistent guard
refuses a second look. The old NFL baseline distributions were reconstructed from
prior-season data because old per-row holdout forecasts were not retained.
The 2025 season had already been examined in v2/v3: confirmation is a new frozen
experiment, never fresh blind evidence. Residual-only BH findings remain
unconfirmed and cannot be shipped. Confirmation CIs are not selection-adjusted.

`python3 -m models.angles.ship` trains the confirmed `v4_angle_tilt` composites
for NFL receiving/rushing yards, refitting the original GLM/ensemble through the
operational cutoff. Frozen CV-fitted feature coefficients tilt the full survival
CDF by a constant log-odds shift per player-game. This preserves a proper,
monotone distribution. The NFL daily predictor loads `artifacts/v4/`; it exports
99 quantiles obtained by numerically inverting the original smoothed empirical
CDF under the tilt, including negative-yard support. Reported export mean uses
99-point quantile quadrature. Composite CV after angle selection is exploratory.

Four kept probes are target-share and recent snap-share **levels**, not air-yard
share or snap trend. Related requested variables remain explicitly untested;
there is no post-holdout expansion of the feature search. Missing historical
announcement/forecast timestamps prevent strict teammate-out, confirmed-goalie,
weather forecast and referee tests. Captured lines start after CV/holdout; line
movement cannot be tested on those seasons. Arena altitude is joined from cached
schedule venue teams. No scraping, paid sources, current injuries substituted
for past reports, realized weather, or invented historical prices.

`python3 -m models.angles.finalize` publishes retained results to the angles table
and research logs without scoring a holdout. `python3 -m models.angles.correlations`
regenerates historical OOF outcome, binary residual and normal-score PIT
correlations. NB fold parameters are recovered from retained means/survival
probabilities without validation labels; old NFL empirical distributions are
refit only on earlier seasons and checked against retained OOF probabilities.
Discrete PIT jitter is deterministic per player-game-market and independent
between markets. CIs resample dates (500 replicates); pair n is not independent
game count. Unsupported game-model PIT and absent historical total thresholds
remain null. Historical correlations use pre-angle families. Missing runtime
pairs retain the previous defaults; specific measured stat pairs take precedence.

`python3 -m models.angles.scoreboard` writes and prints the compact scoreboard.
The web app has no numpy/scipy dependency from these modules: it imports only
the stdlib schema and capper tracker. Models remain testing, not profit claims.
