# Round 27812 — relief-pitcher strikeout distribution

## Head-coach review

R27811 found an apparent game-total improvement on exposed data, then properly closed the overlapping team-run sample; there was no executable price or evidence of profit. The broader sequence has repeatedly used exposed outcomes and weak baselines, and has confused repeated gate checks with progress. The drill is to register a distinct observation unit, report both wins and losses, and require a priced forward test before any promotion. A substantive individual critique of every earlier report remains unfinished.

## Result

The [preregistration](PREREG.md) and [planned look](../../codex_manager/look_ledger/MLB_R27812_RELIEF_K_LOOK.jsonl) were committed as `6febbaba6` before the selected outcome rows were read. The idea bank's negative-binomial prop distribution was applied to **relief-pitcher strikeout counts**. For each recorded relief appearance, both distributions use the mean of up to ten earlier valid relief appearances, minimum five, excluding all same-day appearances. The candidate assumes variance μ + 0.15μ²; the baseline is Poisson with the same μ. The dispersion is fixed, not fitted.

| Strikeouts | Metric | Poisson | Negative binomial | Candidate − baseline | 95% game-cluster CI | Holm p |
|---|---|---:|---:|---:|---|---:|
| 1+ | Brier | 0.225333 | 0.226683 | +0.001350 | [+0.001065, +0.001652] | 0.000800 |
| 1+ | Log loss | 0.644707 | 0.646178 | +0.001471 | [+0.000696, +0.002278] | 0.000800 |
| 2+ | Brier | 0.210219 | 0.208541 | −0.001677 | [−0.001829, −0.001526] | 0.000800 |
| 2+ | Log loss | 0.616954 | 0.612488 | −0.004466 | [−0.004842, −0.004090] | 0.000800 |

Lower is better. **Both 2+ comparisons favor the candidate under the four-test Holm rule; both 1+ comparisons favor Poisson.** The percentile intervals are unadjusted; the centered-bootstrap p-values use 5,000 whole-game draws and have limited numerical resolution. Games are clusters, but repeated pitchers, common dates, adaptive research selection and source errors are not separately accounted for.

There were **30,113 appearances, 4,847 games and 714 pitchers**: 15,008 appearances in 2024 and 15,105 in 2025. History initializes from 2022–23 and may use earlier dates within evaluation seasons. Of 84,802 input pitcher rows, 19,780 were starters or invalid; 82 same-pitcher/date relief rows were removed. For 1+, the candidate averaged 61.29% vs 67.84% observed; among 6,948 candidate predictions in the inclusive 70–90% band, it averaged 76.61% vs 73.95% observed. For 2+, it averaged 29.21% vs 29.49% observed; its 70–90% band had 188 appearances, averaging 78.53% vs 63.30% observed. These are descriptive, dependent slices, not an independently validated haircut.

The seasons and archive have been exposed to other research. The fixed formula is evaluated out of fit, but this is **not a blind holdout**. Prior specialist strikeout and outs backtests studied starting pitchers; this study excludes them and uses relief appearances, although the games overlap other research. Inclusion depends on the pitcher actually appearing, which is unavailable as a pregame selection rule. Historical receipt times, stat corrections, player availability and settlement/void rules were not authenticated. No timestamped Kalshi asks, fees, depth or fills were joined. Market log loss, ask-based paper ROI and executable edge are unavailable. No model is promoted or wired live.

## Custody and scoreboard

The [study](study.py), [results and input hashes](results.json), and [scored ledger entry](../../codex_manager/look_ledger/MLB_R27812_RELIEF_K_SCORED.jsonl) preserve the registered first family and sample look. Source hashes still matched immediately after scoring. Three synthetic tests passed for prior-only features, same-day duplicate and starter exclusions, finite scores and Holm output. The runner refuses a second score. The [scoped scoreboard entry](SCOREBOARD_ENTRY.md) is also appended to the shared scoreboard; its pre-existing unrelated working-tree edits are not included in this round's commit.

No priced 750x+ paper ticket or paper hit was produced; joint fill-adjusted EV and paper ROI are unknown. Gross fair break-even is 0.1333% at 750x and 0.1000% at 1000x before costs. The existing as-of A1/A3/A4 coefficient preregistration remains formally **unfit and unscored** under its original 30-slate and coverage gates. The fwd_dec3 gate was not checked, and sealed outcomes, live databases, real-bet files, protected processes and placement code were not accessed. Free disk was approximately 5.2 GiB, below the 25 GB threshold; this round created no bulky derived files to compress and deleted nothing. Broad regrading of settled legs remains unfinished.
