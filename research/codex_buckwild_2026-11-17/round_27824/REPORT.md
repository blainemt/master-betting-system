# Round 27824 — starting-pitcher earned-run distribution

## Head-coach review

R27823 aborted before scoring because the NHL response failed validation and the offending response was not preserved. That is a custody failure, not a negative result. Too many previous rounds confused exposed historical replays, weak benchmarks or repeated status checks with an edge. Individual substantive critiques of every prior round remain unfinished. The [preregistration](PREREG.md) considered six directions and selected one application of the idea bank's negative-binomial prop-distribution idea.

## Result

The fixed negative-binomial model improved both proper scores at both preregistered thresholds compared with a Poisson distribution using the same recent-start mean. All four comparisons pass the four-test Holm rule. This is a comparison to a simple baseline, not to a market or a developed pitcher model.

| Event | Score | Poisson | Negative binomial | Difference | 95% game-cluster CI | Holm p |
|---|---|---:|---:|---:|---|---:|
| 2+ earned runs | Brier | 0.251003 | 0.245161 | −0.005842 | [−0.006786, −0.004890] | 0.000800 |
| 2+ earned runs | Log loss | 0.708052 | 0.687927 | −0.020124 | [−0.022818, −0.017358] | 0.000800 |
| 4+ earned runs | Brier | 0.209469 | 0.206091 | −0.003378 | [−0.003735, −0.003032] | 0.000800 |
| 4+ earned runs | Log loss | 0.635411 | 0.619940 | −0.015471 | [−0.016925, −0.014038] | 0.000800 |

Difference is candidate minus baseline, with lower better. On **8,856 recorded starts in 4,807 games** by 363 pitchers, 2024 supplied 4,403 starts and 2025 supplied 4,453. Both models use the mean earned runs in the pitcher's previous five to ten starts on strictly earlier dates. The negative binomial assumes variance `mu + 0.15*mu²`; this dispersion is fixed, not estimated. Earlier evaluation-season starts update later histories. The selection conditions on actual starting, known only retrospectively.

At 2+, mean candidate probability was **62.41%** versus **62.10%** observed. Its descriptive 70–90% band had **2,694 starts**, mean **76.77%** versus **66.33%** observed: overall calibration does not imply tail calibration. At 4+, mean probability was **24.53%** versus **26.99%** observed; no candidate probabilities fell in the 70–90% band. The selected bands are descriptive and correlated, not separate hypothesis tests.

The 95% percentile intervals use 5,000 game-cluster resamples; the centered-bootstrap two-sided p-values are Holm-adjusted over four comparisons. Intervals are not multiplicity-adjusted. Game clustering does not separately address repeated pitchers, shared dates, historical input uncertainty or the broader adaptive search. Both seasons are out of fit for this fixed equation but previously exposed in other research; **this is not a blind holdout**. The model omits pitcher workload, opponents and park; start availability, corrections and settlement terms were not authenticated. No timestamped Kalshi ask, fee, depth or fill was joined. Market log loss, ask-based ROI and executable edge are unavailable. **No promotion or live wiring.**

## Custody and verification

The [protocol](PREREG.md) and [planned ledger record](../../codex_manager/look_ledger/MLB_R27824_STARTER_ER_LOOK.jsonl) were committed in `6ecd8aa69` before outcome scoring; implementation and synthetic tests were committed as `b640040b4`. Two direct synthetic checks passed for strictly prior histories, same-date exclusions, finite scores and Holm bounds. Two pytest launches stalled on filesystem I/O and were stopped; the same test functions passed via direct invocation. Source hashes matched before and after scoring; the [results](results.json) record hashes and all scores. The runner refuses to score again if results or the scored record exist. The [scored record](../../codex_manager/look_ledger/MLB_R27824_STARTER_ER_SCORED.jsonl) is the first identified look in this family and sample. Older unindexed work cannot be ruled out. Starter K/outs and team-run studies cover related games but different outcome/observation units.

The A1/A3/A4 as-of coefficient preregistration remains formally unfit and unscored under its unchanged 30-slate and coverage gates; it was neither retired nor changed. No fwd_dec3 gate check, sealed outcomes, live database, real-bet file, placement code or protected process was accessed.

The [scoreboard entry](SCOREBOARD_ENTRY.md) records available model-only scores and calibration. The shared scoreboard already contains unrelated unstaged edits; this round appends its entry without staging those edits. No priced 750x+ paper ticket or paper hit was produced; joint probability, fill-adjusted EV and paper ROI are unknown. Gross break-even probabilities before costs are 0.1333% at 750x and 0.1000% at 1000x. Broad regrading of all settled real/paper legs remains unfinished. Disk free fell below the 25 GB trigger during the round; this round created no bulky derived files to compress, and no files were deleted.
