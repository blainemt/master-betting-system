# Round 27822 — nonstarter strikeout probability shrinkage

## Head-coach review

R27821 beat a simple hit-rate baseline, but it assumed we knew which bench players would appear and had no market prices. It did not establish a betting edge. Many earlier rounds have recycled exposed histories or mistaken weak comparisons for actionable progress. Individual substantive critiques of every previous round remain unfinished. The [preregistration](PREREG.md) considered six directions and selected one empirical-Bayes strikeout equation from the idea bank's reliability-shrinkage idea.

## Result

For **9,029 recorded nonstarting batter appearances in 3,990 games**, a prior estimated in 2022–23 improved Brier and log loss against a lightly smoothed prior-appearance rate in 2024–25. Both comparisons satisfy the predeclared Holm test. This compares with a simple baseline; it does not show an advantage over the MLB specialist model or a market price.

| Metric | Light smoothing | Training-fitted shrinkage | Difference | 95% game-cluster CI | Holm p |
|---|---:|---:|---:|---|---:|
| Brier | 0.235691 | 0.221043 | −0.014648 | [−0.017238, −0.012005] | 0.000400 |
| Log loss | 0.674475 | 0.633881 | −0.040594 | [−0.047217, −0.033482] | 0.000400 |

Difference is candidate minus baseline; lower is better. The fitted beta prior has alpha **20.0012**, beta **40.2188**, implying prior mean **33.21%** and strength **60.22 appearances**. It used players with at least five eligible training rows: **369 players** among 6,370 eligible 2022–23 rows. For each later appearance, the baseline `(k + 0.5)/(n + 1)` and candidate `(k + alpha)/(n + alpha + beta)` use the prior five to ten qualifying nonstarter appearances. Overall candidate probability was **33.19%** versus **33.27%** observed; no candidate predictions were in the 70–90% band. There were 594 evaluation players, with 4,495 appearances in 2024 and 4,534 in 2025. Earlier evaluation-season observations can update later features, but cannot train the fixed prior. The result JSON's `evaluation_appearances` input-count key includes all four years' eligible rows; the evaluation count is the separately reported `n_appearances`.

The 5,000 resamples cluster by whole game; the percentile intervals are not multiplicity-adjusted, while the centered two-sided p-values are Holm-adjusted over both prespecified scores. Clustering does not separately capture repeated batters, shared dates, prior-estimation uncertainty or the wider adaptive search. Actual nonstarter participation is known retrospectively; the study does not predict whether the player will enter or receive a plate appearance. The 2024–25 archives were previously exposed, so these out-of-fit seasons are **not a blind holdout**. Historical correction timing and settlement/void conditions are not certified. No timestamp-matched Kalshi asks, fees, depth or fills were joined. Market log loss, paper ROI and executable edge are unavailable. **No promotion or live wiring.**

## Custody and checks

The [protocol](PREREG.md) and [planned look](../../codex_manager/look_ledger/MLB_R27822_NONSTARTER_STRIKEOUTS_LOOK.jsonl) were committed as `4675d8956` before scoring; the implementation and synthetic tests were committed as `ef8978582`. Two synthetic tests passed for prior-only histories, duplicate dates, training isolation, finite scores and game clustering. Input hashes matched before and after the run; [results](results.json) preserve them and the numerical output.

This is conservatively the **third and final** scored look on the overlapping nonstarter appearance sample: the earlier specialist all-appearance assessment and R27821 count as the first two, even though this round's target is different. The [scored ledger](../../codex_manager/look_ledger/MLB_R27822_NONSTARTER_STRIKEOUTS_SCORED.jsonl) closes that sample. Do not run further variants or shift the window. The strikeout feature family is separately recorded as its first identified look; older unindexed research cannot be ruled out.

The [scoreboard entry](SCOREBOARD_ENTRY.md) records the model-only scores and calibration. No priced 750x+ paper ticket or paper hit was produced; joint probability, fill-adjusted EV and ticket ROI are unknown. Gross break-even probability before costs is 0.1333% at 750x and 0.1000% at 1000x. Broad regrading of all settled real/paper legs remains unfinished.

The A1/A3/A4 as-of coefficient protocol remains formally unfit and unscored under its unchanged capture, coverage and settlement gates. No fwd_dec3 gate check, sealed outcomes, live databases, real-bet files, placement code, protected processes or orders were touched. Free disk was below 25 GB; this round created no bulky derived files to compress and deleted nothing.
