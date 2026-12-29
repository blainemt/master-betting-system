# Round 27786 — NBA blocked-shot count distribution

## Head coach

R27785's reception calibration won against a prior calibration model on exposed appearances but had no authenticated prices; it closed that sample and did not prove a betting edge. Earlier rounds too often recycled samples and substituted status for progress. This round tests a distinct fixed count equation with honest limits. A substantive individual critique of every prior round remains unfinished. The [preregistration](PREREG.md) lists five other ideas; only player-block count dispersion was tested.

## Result

The preregistration and [planned look](../../codex_manager/look_ledger/NBA_R27786_PLAYER_BLOCKS_LOOK.jsonl) were committed as `4e29dba83` before the historical scoring run. Forecasts use each player's previous ten qualifying appearances, minimum seven, strictly before the current date. The comparator is a Poisson with that prior mean; the candidate is a negative binomial with the same mean and variance `mu + 0.15 mu²`. The dispersion is our fixed adaptation of the idea bank's prop-distribution idea, not a value supplied by the source. No calibration or coefficients were fitted.

The 2024 and 2025 encoded evaluation seasons contain **51,244 player appearances, 646 players and 2,462 games**; 2023 supplies starting history and earlier appearances in an evaluation season can inform later forecasts. These weeks and seasons were already exposed in previous work and are not a blind holdout; the forecasts are conditional on a recorded appearance. Source hash and exclusions are in [results.json](results.json).

| Blocks | Metric | Poisson | Negative binomial | Difference | 95% game-cluster CI | Holm p |
|---|---|---:|---:|---:|---|---:|
| 1+ | Brier | 0.196342 | 0.195223 | −0.001118 | [−0.001239, −0.000995] | 0.00080 |
| 1+ | Log loss | 0.634419 | 0.631689 | −0.002730 | [−0.003061, −0.002405] | 0.00080 |
| 2+ | Brier | 0.078867 | 0.078517 | −0.000349 | [−0.000410, −0.000288] | 0.00080 |
| 2+ | Log loss | 0.284676 | 0.283091 | −0.001585 | [−0.001782, −0.001392] | 0.00080 |

Difference is candidate minus comparator; lower scores are better. All four comparisons favor the candidate after the prespecified four-test Holm correction. Intervals are unadjusted percentiles from 5,000 whole-game resamples; repeated players and shared date effects are not separately clustered. P-values have finite bootstrap resolution and do not account for the wider adaptive research search.

Overall, 1+ predictions averaged **30.57%** against **31.64%** observed; among 2,501 candidate forecasts in the inclusive 70–90% band, mean p was **77.78%** versus **69.21%** hits. For 2+, the overall mean was **9.98%** versus **9.71%** observed; in the 70–90% band, **78.63%** versus **71.13%** on 142 appearances. Those model-selected and dependent slices are descriptive; neither establishes a haircut. The Poisson comparison is simple, and the dispersion was not compared with an independently calibrated alternative.

Actual pregame lineups, injuries, DNP and void terms, statistical correction timing, market quotes, depth, fees and fills were not verified. Ask log loss, paper ROI and executable edge are unknown. No model is promoted or wired live. This is conservatively the **third and final** look on the overlapping NBA player-appearance sample after R27783 and R27784; no new variants or windows on it. It is not an NBA game-winner study. A search of available ledgers and git subjects found no matching block-count family, but older unindexed analyses cannot be ruled out.

## Custody and scoreboard

[Study code](study.py), [results](results.json), planned and scored ledger records, and [scoreboard entry](SCOREBOARD_ENTRY.md) preserve the comparison. Two synthetic tests passed for strictly prior inputs, duplicate dates, zero-mean probabilities and Holm adjustment. The runner verifies that the preregistration and look were committed before accessing the source and refuses to rescore after the scored record is written; reproduction requires preserving that one-look restriction and checking the source hash.

No priced 750x+ paper ticket or paper hit was created; joint probability and fill-adjusted EV are unknown. Gross fair break-even is 0.1333% at 750x or 0.1000% at 1000x before fees. The shared scoreboard has extensive unrelated working-tree edits; the scoped entry is also preserved separately and those other edits are not staged.

The previously open as-of A1/A3/A4 coefficient preregistration remains unfit and unscored, with its original 30-slate and coverage gates intact, as reported in the December 8 as-of study; this does not retire or modify it. No fwd_dec3 gate check, sealed outcome, live database, real-bet data, placement code or protected process was accessed. Available disk varied from about 3.8 to 20 GiB during the round, below 25 GiB; this round produced no bulky derived files of its own to compress, and nothing was deleted.
