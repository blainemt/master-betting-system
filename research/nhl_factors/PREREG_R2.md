# NHL factor extension — frozen before outcome evaluation

This extension preserves the existing situational protocol. Cached data only; no fetching, paid odds, order endpoints, or production writes during evaluation. Season start year determines blocks: training before 2024, selection 2024, confirmation 2025 onward. Results from related earlier research are already exposed; this is a temporal holdout, not a pristine blind experiment.

## Added hypotheses

On modal, non-push, real priced SOG and points contracts, test positive correlation of each strictly lagged factor with y minus no-vig market probability: prior TOI (`toi_prior`), lagged PP share (`pp_share5`), lagged PP TOI (`pp_toi_ewm5`), home ice (`home`), and negative opponent recent shot/point allowance (`opp_ewm10`, reverse sign corrected below). Opponent allowance predicts MORE outcomes: its final frozen sign is positive. IDs R2-{SOG,PTS}-{TOI,PPshare,PPtoi,Home,OppAllowance}. Missing inputs stay missing. No same-game TOI, shots, points, or PP usage enters predictions. PP share is a historical role proxy, not confirmed PP1. Individual Corsi/Fenwick rate and line overlap belong to the already assigned shot-rate study; no duplicate reconstructed factors here. Goals has no priced scored contract cache and is explicitly unavailable rather than substituted with points. GSAx has no timestamped cached feature and is unavailable; save percentage and backup status are not labelled GSAx.

Selection correlations are descriptive; confirmatory one-sided game-clustered null-centered bootstrap p-values use frozen signs. Combine added factor tests with the original family, including P15, and calibration tests in BH q=0.10. Missing/constant tests retain p=1 for family accounting. Bootstrap seed and replicates follow the original protocol. Family-wide FDR is recomputed after both rounds. No dropping failed hypotheses.

## Calibration

Evaluate cached C1 (negative-binomial projection), C2 (market-anchored projection), and naive Poisson separately for SOG and points. These are cached research probabilities, NOT assumed to be the actual production Model %. Inspect production baseline provenance; without a matching historical production forecast, no production calibration may ship. For each baseline fit a logistic calibrator intercept+slope on logit(p), L2 C=1, and isotonic regression. Choose the calibrator with lower 2024 log loss fitted on earlier seasons; refit the selected type on all seasons before 2025, then evaluate 2025+ once without refitting on confirmatory labels. At least 100 earlier rows with both classes required, otherwise unavailable. One-sided game-cluster bootstrap test for improvement in log loss. Full reliability buckets [0,.1),...,[.9,1] with N, mean prediction, hit rate; ECE is the count-weighted absolute gap. Report Brier and log loss on identical rows, plus separate season counts. Missing probabilities and pushes excluded, never replaced.

## Adoption

All original profit/sample/FDR gates remain necessary for factor adoption. Additionally any probability adjustment must improve BOTH confirmatory Brier and log loss, and must not increase fixed-bucket ECE. Calibration requires BH q<0.10 and those same three metric gates, plus verified matching production baseline. A failed provenance gate is a research survivor only, never a production change. No opportunistic fallback after viewing confirmation. Report unavailable markets/inputs and protocol deviations explicitly.

## Existing runner audit corrections, before execution

Restore the defined-but-not-returned P15 travel factor. Replace bootstrap-normal p-values with empirical null-centered bootstrap tails. Original primary single-factor p-values are restricted to confirmation for the requested selection/confirmation split; retain 2024 descriptive results. Keep original all-period associations as descriptive only. Outputs belong in this research directory; do not overwrite shared caches. The original MA-NB is conditional on an earlier-training dispersion diagnostic; if not implemented, report it unimplemented, never claim it tested. Original standalone model removes an extra goal for all OT games, which is wrong for regulation outcomes; only shootout goals must be removed. That audit fix precedes evaluation.

## Production provenance supplement (before computing production outcomes)

The served v3 distribution can be replayed from cached out-of-fold means at actual bookmaker strikes via the read-only `engine.tailcal.oof/bundle/actual/score` helpers. Add R2-{SOG,PTS}-served calibration tests to the same family. If that replay has no training-season forecasts, use the fixed logistic calibrator (no isotonic selection) fitted on 2024 only, evaluate 2025+; disclose this narrower training span. Distribution parameters in the saved bundle may be fitted on later data: inspect provenance and block shipment unless earlier-only parameters are demonstrable. This replay is then a sensitivity audit, not a valid untouched OOS production forecast. Existing tail calibration is a separate incumbent and may already calibrate either market; do not assume the user's raw-points description still matches current code.

## Post-execution data-dictionary deviation

The extension's `opp_ewm10` was misidentified: `models/projection_v4/panels.py` defines `opp` as player opportunity, not opponent allowance. The computed association is discarded and both OppAllowance hypotheses are retained as unavailable with p=1. No replacement feature is selected after outcomes. This does not count as evidence about opponent suppression. Original P08 still tests cached opponent block rate.

## Post-execution market-baseline audit correction

`odds_hist.eval.contracts` populates scored-cache `market_p` with the mean of book no-vig probabilities; the original protocol specifies their median. All prop factor and combined-model results are recomputed using medians from the existing paired quote cache on the exact event/market/player/strike key. No missing median is filled with the mean. This audit correction was made after preliminary outcomes were visible and is disclosed. C2 remains the cached research predictor originally trained against its mean-book baseline. Cached quotes are pregame closing proxies, not independently verified final executable closes.

## Post-execution paper-rule audit correction

The inherited code bet both top and bottom factor terciles, whereas the frozen text specifies the top signed tercile. Paper factor results are recomputed using only the top signed tercile, with earlier-season cut points. ROI bootstrap replicates now match the original protocol. This is an audit correction after preliminary outcomes, not a new strategy search.

## Production replay provenance correction

Source inspection established that the final saved bundle was fitted through confirmatory dates; a mean-based replay using its distribution is invalid. Those preliminary sensitivity scores are discarded. The same frozen calibration hypotheses are instead evaluated using retained fold-fitted `_p` arrays, whose fixed strike ordering is defined in `v3_runner.market_frame`: only exact saved strikes joined to real modal contracts are eligible. No interpolation or final-bundle distribution is used. The raw served family is distinct from the current tail-runtime incumbent; this round does not claim incremental improvement over that incumbent. Missing later-season OOF forecasts remain unavailable.
