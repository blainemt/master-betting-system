# XRES-025: Live Scoring Run Overreaction Follow-up

## Hypothesis
After a large in-game scoring run, the side whose price fell may be below fair value after fees.

## Data and Proxy
The permitted `research/live_game/` directory contains protocol documents but no readable capture table with score, clock, run, or live quote fields. `fs_nba_base.parquet` was therefore used only as a closest proxy: pregame NBA main-line market probability (`nv_over`) versus a fixed prior-only logistic calibration model. No live scoring-run conclusion can be drawn. No SQLite was opened.

## Fixed Walk-Forward Folds
F1 trains 2023-24 and tests 2024-25; F2 trains 2023-24 plus 2024-25 and tests 2025-26. Rows dated 2026-11-28 and 2026-11-29 were excluded. The 2026-27 fold is unavailable in this panel; the Dec 1-16 real-ask panel is a zero-refit secondary check only.

| Fold | n | Market Brier | Model Brier | Model dBrier | Market log loss | Model log loss | Model dLogLoss | ROI post-fee |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| F1 | 25256 | 0.244754 | 0.244949 | 0.000195 | 0.682423 | 0.682836 | 0.000413 | -0.068791 |
| F2 | 23975 | 0.245371 | 0.244940 | -0.000431 | 0.683785 | 0.682902 | -0.000884 | -0.070499 |
| POOLED | 49231 | 0.245054 | 0.244945 | -0.000110 | 0.683086 | 0.682868 | -0.000218 | -0.069623 |

## Bootstrap and Multiplicity
CIs use 1,000 game-clustered and date-clustered draws. Negative paired deltas favor the model. The reported bootstrap p-values, BH q-values, and Holm p-values cover both metrics, each fold, pooled, and both clusterings. No proper-score gate passed in every fold and pooled. Test details are in the JSON.

## 2026-27 Forward Check
The Dec 1-16 2026 NBA real-Kalshi-ask panel had n={fwd.get('n',0)} rows. It is descriptive, not a refit or live-state test. Model and market metrics: Brier {n(fwd.get('brier'))} vs {n(fwd.get('brier_market'))}; log loss {n(fwd.get('log_loss'))} vs {n(fwd.get('log_loss_market'))}; fee-adjusted ROI {n(fwd.get('roi_post_fee'))}. This panel cannot earn EDGE because it does not encode the hypothesized live scoring-run state.

## Verdict
**INCONCLUSIVE.** The required live exposure is absent from the permitted data. The proxy comparison is not a deployable fix, and no executable EDGE is claimed. `blind_recompute.py` is run on the canonical pooled prediction slice as an audit, but its result cannot convert this proxy into a live finding.

## Why it missed:
No joinable live score/clock/run-state and side-ask observation was available. The derived pregame panels cannot distinguish a price fall caused by a scoring run from ordinary market movement.

## Next hypothesis:
Persist a small, joinable live panel keyed by ticker and game with timestamp, score differential, last-N-minute scoring run, clock, side ask, and final outcome; then repeat the same fixed folds with an explicit run-state challenger.

## Limitations
The NBA main-line proxy is not live and uses market-derived pregame features. The forward panel is a real-ask sanity check but is not a historical executable live sample. Cluster bootstrap intervals do not account for model-selection uncertainty. No bets or trading APIs were used.

## 5-line summary
1. Proxy OOS pooled n=49231; model dBrier=-0.000110, dLogLoss=-0.000218 versus market.
2. Game/date clustered 95% CIs are reported per fold and pooled in the JSON; no every-fold gate passed.
3. Live score, clock, run, and in-game quote fields were unavailable in permitted local inputs.
4. Verdict: INCONCLUSIVE; Why it missed: the live overreaction state is not identifiable.
5. Artifacts: `xres025_live_scoring_run_overreaction_followup.py`, `xres025_live_scoring_run_overreaction_followup.json`, `xres025_live_scoring_run_overreaction_followup_preds.csv`, and this report.
