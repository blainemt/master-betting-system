# Round 27820 — MLB batter walk count distributions

## Head-coach review

R27819 improved a batter-strikeout score against a weak uncalibrated comparator on exposed starts and without prices. It did not establish a betting advantage. The long run has too often confused repeated gate checks, window changes or weak historical comparisons with progress toward executable value. Individual substantive critiques of every earlier round remain unfinished. The [preregistration](PREREG.md) considered six ideas and selected the idea bank's negative-binomial prop-distribution equation, applied to batter walks.

## Result

On **84,844 batter starts in 4,850 games**, the candidate improved both 1+ walk scores but worsened the 2+ Brier score. The 2+ log-loss difference did not meet the four-comparison Holm criterion. These are predictive comparisons against an uncomplicated Poisson baseline, not evidence of a priced advantage.

| Event | Metric | Poisson | Negative binomial | Difference | 95% game-cluster CI | Holm p |
|---|---|---:|---:|---:|---|---:|
| 1+ walks | Brier | 0.210064 | 0.209235 | −0.000829 | [−0.000888, −0.000766] | 0.000800 |
| 1+ walks | Log loss | 0.671659 | 0.670134 | −0.001525 | [−0.001654, −0.001386] | 0.000800 |
| 2+ walks | Brier | 0.043703 | 0.043830 | +0.000127 | [+0.000116, +0.000139] | 0.000800 |
| 2+ walks | Log loss | 0.192422 | 0.192475 | +0.000053 | [−0.000064, +0.000169] | 0.369526 |

Difference is candidate minus baseline; lower loss is better. For 1+, the candidate mean was **26.02%** versus **28.25%** observed; its inclusive 70–90% band comprised just 33 starts, with mean 72.62% versus 60.61% hits. For 2+, candidate mean was **5.80%** versus **4.43%** observed, and there were no 70–90% predictions. These bands are descriptive, not separate inference or a validated haircut.

Both models use the same mean of a batter's previous five to ten qualifying starts on strictly earlier dates. The negative binomial assumes variance `mu + 0.15*mu²`; 0.15 is fixed, not estimated. It does not enforce the finite number of plate appearances. Earlier evaluation-season games update later histories. The 2024 and 2025 seasons contribute 42,401 and 42,443 starts; there are 744 batters. Starting status is known retrospectively. Across 2022–25, 3,698 duplicate batter-date records were removed, as were invalid or nonstarter rows; [results](results.json) provide counts and source hashes. Walks include intentional walks.

The 5,000-draw bootstrap resamples complete games; intervals are unadjusted and centered two-sided p-values are Holm-adjusted over all four comparisons. Game clustering does not address repeated batters, common dates, training-history uncertainty or the wider adaptive search. Seasons and source archives were previously exposed: they are out of fit but **not an independent blind holdout**. Historical correction timing, authenticated pregame lineups, settlement and void terms are unverified. No timestamp-matched Kalshi asks, fees, depth or fills were joined. Market log loss, ask-based paper ROI and executable edge are unavailable. **No promotion or live wiring.**

## Custody, verification and scoreboard

The [protocol](PREREG.md) and [planned look](../../codex_manager/look_ledger/MLB_R27820_BATTER_WALKS_LOOK.jsonl) were committed as `808098e61` before scoring. This different outcome nevertheless overlaps the prior two batter-start studies, and the [scored record](../../codex_manager/look_ledger/MLB_R27820_BATTER_WALKS_SCORED.jsonl) conservatively counts it as the **third and final sample look**; do not run another variant or window on that sample. The walk-count feature family itself is registered as a first look, subject to all sample and family caps. Older unindexed research cannot be ruled out. Source hashes matched before and after scoring, and the reused preparation code matched its prior committed version. Two synthetic tests passed for strictly prior histories, same-day exclusions, finite scores and Holm adjustment. The runner refuses a repeated score.

The [scoreboard entry](SCOREBOARD_ENTRY.md) records the result; it is appended to the shared scoreboard, which already had unrelated working-tree changes, so those changes are not staged. No priced 750x+ paper ticket or paper hit was produced; joint probability, actual fill and ticket ROI are unknown. Gross break-even probabilities are 0.1333% at 750x and 0.1000% at 1000x before costs. Broad regrading of all settled real/paper legs remains unfinished.

The requested NHL grade/v3, college clock comparison and player-line reliability curve were previously completed in R27760, R27761 and alt-line lane R74. The as-of A1/A3/A4 protocol remains unfit and unscored under its existing gates. This round did not check the fwd_dec3 gate, inspect sealed outcomes or live databases, read real-bet files, change protected processes or placement code, or place orders. Available disk was about 4.9 GiB, below 25 GiB; this round created no bulky derived files to compress and deleted nothing.
