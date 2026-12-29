# Round 27821 — nonstarting batter hit shrinkage

## Head-coach review

R27820 found a distributional difference against a simple Poisson benchmark on exposed historical starts. It did not establish a price advantage or solve participation risk. The long research run has repeatedly treated weak historical comparisons, new windows and status checks as progress toward a betting edge. Individual substantive critiques of every earlier round remain unfinished. This round considered six directions in its [protocol](PREREG.md) and tested only fixed probability shrinkage for nonstarting batters, a limited application of the idea bank's game-weighted reliability shrinkage proposal.

## Result

On **9,029 nonstarting batter appearances in 3,990 games**, fixed shrinkage toward 20% reduced both Brier and log loss relative to a lightly smoothed previous-appearance rate. Both differences pass the prespecified two-comparison Holm rule. This is a comparison with a deliberately simple history-only baseline; it does not show that the candidate improves the prior, more developed MLB specialist model, or beats a market.

| Metric | Light smoothing | Fixed shrinkage | Candidate − baseline | 95% game-cluster CI | Holm p |
|---|---:|---:|---:|---|---:|
| Brier | 0.200813 | 0.188853 | −0.011960 | [−0.013392, −0.010496] | 0.000400 |
| Log loss | 0.602593 | 0.569963 | −0.032630 | [−0.036273, −0.028802] | 0.000400 |

Lower is better. Using five to ten prior qualifying nonstarter appearances, the baseline probability is `(k + .5)/(n + 1)` and the candidate is `(k + 2)/(n + 10)`. The 20% prior and strength 10 were fixed assumptions, not estimated from a training cohort; there is no fitted hierarchy. Candidate mean was **22.49%** against **24.37%** observed hits; baseline mean was **27.45%**. No candidate forecast was in the 70–90% band. The full set includes 594 players, with 4,495 appearances in 2024 and 4,534 in 2025. Earlier games in these seasons can update later history; only strictly earlier dates enter any individual prediction. Twenty-six player-date rows were excluded as same-date duplicates. The aggregate and code do not isolate literal pinch-hit plate appearances: a nonstarter may enter for another reason or receive multiple plate appearances.

Whole-game bootstrap intervals use 5,000 draws and are unadjusted percentile intervals; the centered two-sided p-values are Holm-adjusted over both declared scores. Game clustering does not separately address repeated players, shared dates, input-history uncertainty or the adaptive search over studies. The 2024–25 seasons are out of fit for this fixed equation but were previously exposed in a broader all-appearance study, so they are **not a blind holdout**. Actual nonstarter appearance is known retrospectively; pregame opportunity and lineup uncertainty were not modeled. Source correction timing, settlement and void terms were not authenticated. Timestamped Kalshi asks, fees, depth and fills were not joined. Market loss, ask-based paper ROI and executable edge are unavailable. **No promotion or live wiring.**

## Registration, verification and scoreboard

The [protocol](PREREG.md) and [planned look](../../codex_manager/look_ledger/MLB_R27821_NONSTARTER_HITS_LOOK.jsonl) were committed as `41e580ad8` before outcome scoring. A subsequent audit found the MLB specialist's Phase 4 projected-lineup study scored all appearances, including these nonstarters. The [pre-score addendum](PREREG_ADDENDUM.md), prior-overlap record and amended plan were committed as `0ebe26158` before the selected outcome columns were opened. This is conservatively the **second** sample look and first identified look in the feature family; older unindexed work cannot be ruled out. Any future study must audit overlap and the three-look cap; no more than one sample look remains under this accounting.

Two synthetic tests passed for strictly prior histories, same-date exclusions, nonstarter eligibility, finite scores and game clustering. An initial execution stopped on the pre-score history validation because rolling count included a four-appearance row; the eligibility filter was corrected to enforce the already-frozen five-appearance minimum. It produced no scores or result file before stopping. The successful run verified committed registrations, source hashes before and after scoring, and records exact results in [results.json](results.json) and the [scored ledger](../../codex_manager/look_ledger/MLB_R27821_NONSTARTER_HITS_SCORED.jsonl). The runner refuses a repeat score.

The [scoreboard entry](SCOREBOARD_ENTRY.md) records model-only losses and calibration. No priced 750x+ paper ticket or paper hit was created; joint chance, fill price and ticket ROI are unknown. Gross break-even probability before costs is 0.1333% at 750x and 0.1000% at 1000x. Broad regrading of all settled real/paper legs remains unfinished.

The A1/A3/A4 as-of coefficient protocol remains formally unfit and unscored under its original 30-slate, coverage, freeze and settlement gates; it was not retired or changed. Earlier work completed the requested clock comparison, NHL grade/v3 study and player-line reliability curve. No fwd_dec3 gate check, sealed outcomes, live databases, real-bet files, placement code, protected processes or orders were touched. Free disk was below the 25 GB trigger; this round created no bulky derived files to compress, and deleted nothing.
