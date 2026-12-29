# BUG-006 retrain gate: PREREG (written before any model was scored)
Date: 2026-12-09. Paper only. Owner lane: Model Researcher. Live files untouched.

## What is compared
- **A (current):** the live p0 artifacts `models/v2/nfl/artifacts/p0/<market>.pkl` (trained on rows with date < 2026-10-20 using the buggy snap join), fed features built the way live serving builds them (buggy join).
- **U (repro):** unpatched copy of core.py (`unpatched/core.py`, only change is an absolute ROOT), rebuild features and retrain from the same code path as `models/v2/market/p0_train.py` (frozen families from results.json, spec columns/chain from `artifacts/v3/<market>.pkl`, same seeds). Must reproduce A.
- **B (retrain):** same as U but with `patched/core.py` (the BUG-006 patch applied to a copy). Saved to `model_patched/<market>.pkl`.
- **C (keep + fixed join):** A's weights fed the patched-join features.
Families are NOT re-selected (fixed: targets6 p0_v2_ensemble_no_dvp; player_receptions p0_lightgbm_no_dvp; player_reception_yds p0_v2_glm_no_dvp; player_pass_yds p0_v2_glm_no_dvp; player_rush_yds p0_v2_ensemble_no_dvp). Train window for U/B: date < 2026-10-20 (same as live artifacts).

## Holdouts
- **H1 (primary, truly out of sample for A, U and B):** all 2026 player-market rows with date >= 2026-10-20 (weeks 7-13, games through 2026-12-07). No model saw these rows' labels.
- **H2 (secondary, the existing p0 diagnostic holdout):** 2025 season, models trained on seasons < 2025 (`folds(z,'nfl',True)`). Used for the reproduction check vs stored `p0_*_holdout.npz`, and scored again at real book lines (odds_hist.db prop_lines, 2025 season; receptions, reception yds, rush yds only) where a line can be matched. Reused diagnostic holdout, not blind.

## Metrics
- Primary: row-level binary log loss of P(y > line) at the pipeline's pseudo-line (`line` column; 5.5 for targets6), as in `v3_common.score`, pooled over the 5 markets, paired difference **B minus A** per row. Secondary: per-market diffs; count log score (native); Brier; fixed-line loss; real-book-line log loss on H2.
- Bootstrap: game-clustered (cluster = game_id, all markets of a game move together), 2000 draws, seed 20261203, 95% percentile CI. Per-market tests Holm-adjusted across the 5 markets (one-sided bootstrap p for diff < 0).

## Pass rule (SWAP gate)
SWAP iff ALL hold on H1: (1) pooled B-minus-A log-loss diff has CI upper bound < 0; (2) reproduction check passes (U vs A: pooled H1 log loss within 0.003 and mean absolute difference of predicted means < 2% of mean prediction; any gap reported); (3) no material shift for unaffected players (rows whose features are identical between buggy and patched frames: share with |dp| > 0.02 at the line below 2% and pooled unaffected-row diff CI not significantly positive, i.e. CI lower bound <= 0 or diff <= 0 is NOT required; a significantly worse unaffected set, CI lower > 0, blocks SWAP).
Otherwise KEEP; then score C vs A on H1 (same bootstrap) and recommend fixed-join inference for A if C-A CI upper < 0 (else KEEP as-is, join fix harmless/neutral).

## Splits reported (descriptive)
- Affected players = player_id with at least one snap row recovered by the patch in 2020-2026 (all recovered names, e.g. Gainwell, Knight) vs all other players.
- Affected rows = H1 rows whose model-feature vector differs (|delta| > 1e-9) between buggy and patched frames (includes later games in the trailing window).
- Unaffected-row prediction shift: mean/p99/max |dp| and |dmean| between B and A.
## Confidence conventions
High/moderate/low stated in REPORT.md. Effects expected small (about 1% of training rows touched), so a not-significant result is the prior (moderate confidence).
