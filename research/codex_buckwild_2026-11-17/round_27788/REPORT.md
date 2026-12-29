# Round 27788 — college player assists: fixed zero-inflation

## Head-coach review
R27787 improved rebound scores against a simple baseline on exposed recorded appearances, but had no matched prices; predictive improvement is not a betting edge. Previous work has too often recycled historical samples, relied on weak baselines or treated repeated waiting as progress. The individual substantive critique of every prior round remains unfinished. The [preregistration](PREREG.md) considered six ideas and selected only an assist-count distribution; it was committed with the planned ledger entry in `bff005789` before scoring.

## Historical result
For each eligible college player appearance in encoded regular seasons 2025 and 2026, the prior mean uses up to ten valid appearances, at least seven, strictly before the target date. Encoded 2023 and 2024 supply initial history, and earlier evaluation-season games may inform later ones. Compare Poisson with mean μ to a zero-inflated Poisson with a fixed 15% structural zero probability and conditional mean μ/0.85, so both have the same unconditional mean. The mixture is an adaptation of the idea bank's heteroscedastic distribution suggestion; the 15% is assumed, not estimated.

**211,850 player appearances, 6,718 players, 12,359 games**. These seasons were previously researched: they are out-of-fit for this fixed equation, not independently blinded. There were 799,664 input rows, 305,740 invalid or ineligible rows, 42 duplicate player-date rows removed, and 282,032 history or insufficient-history rows. Source hashes and season counts are in [results.json](results.json).

| Event | Metric | Poisson | Zero-inflated | Difference | 95% game-cluster CI | Holm p |
|---|---|---:|---:|---:|---|---:|
| 1+ assists | Brier | 0.190150 | 0.191050 | +0.000900 | [+0.000676, +0.001120] | 0.000800 |
| 1+ assists | Log loss | 0.580659 | 0.584442 | +0.003783 | [+0.002793, +0.004738] | 0.000800 |
| 3+ assists | Brier | 0.124627 | 0.124220 | −0.000407 | [−0.000497, −0.000317] | 0.000800 |
| 3+ assists | Log loss | 0.404994 | 0.400278 | −0.004715 | [−0.005092, −0.004350] | 0.000800 |

Difference is candidate minus baseline, so lower is better. Both 3+ comparisons survive the preregistered four-test Holm adjustment; both 1+ comparisons significantly favor the baseline. The candidate is not a general replacement. Intervals are unadjusted percentile intervals from 5,000 whole-game bootstrap draws; they do not separately account for repeated players or shared dates, and Holm does not account for the much broader adaptive research history.

For 1+, the candidate averaged **55.60%** against **60.76%** observed; among 79,008 candidate predictions in the 70–90% band it averaged **78.83%** against **85.06%** observed. For 3+, overall mean was **21.10%** against **21.06%** observed; the 11,645 selected 70–90% forecasts averaged **77.37%** against **76.57%** observed. These dependent, model-selected subsets are descriptive, not independent calibration tests.

A recorded appearance is not a prospectively known roster, and receipt times, stat corrections, exchange contract/void rules, prices, depth, fees and fills are not authenticated. Market log loss, paper ROI and executable value are unavailable. **No promotion or live wiring.** One look is recorded on the specified assist family and sample; no family/window reset is implied, and older unindexed studies cannot be ruled out.

## Custody and operations
[Study code](study.py), [results](results.json), and the planned and scored ledger records preserve the fixed comparison. Three synthetic tests passed, checking strictly earlier inputs and duplicate dates, probability bounds and Holm adjustment, and game-bootstrap output. The script refuses to score after the scored ledger record exists. Its fixed Poisson mixture is not an estimate of the true number of structural zeros.

No priced 750x+ paper ticket or paper hit was created; joint chance and fill-adjusted ROI are unknown. Gross fair break-even is 0.1333% at 750x and 0.1000% at 1000x before costs. The shared scoreboard entry is appended and also saved separately because the shared file has pre-existing edits. The requested wider regrade and individual critique of every earlier round were not performed in this single-item round.

The as-of A1/A3/A4 coefficient prereg remains unfit and unscored under its original 30-slate and coverage gates. R27760, R27761, and alt-line lane R74 already report the NHL, clock and player-line tasks. No fwd_dec3 gate, sealed outcome, live DB, real-bet data, placement code, or protected process was accessed. Available disk was approximately 20 GiB, below 25 GiB; this round generated no bulky derived files to compress and deleted nothing.
