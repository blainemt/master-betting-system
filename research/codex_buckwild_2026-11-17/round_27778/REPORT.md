# Round 27778 — starting-goalie save-count dispersion

## Head-coach review

R27777's lower-tail copula improved two scores against independence, but used exposed data, imperfect marginals and no prices. The repeated gate-status rounds and past sample-window hopping produced no independent evidence. The drill is to register a fixed comparison, show the calibration errors as well as the score gains, and demand a priced prospective test before promotion. A substantive individual critique of every prior report remains unfinished.

Six candidate ideas are in the [preregistration](PREREG.md); the selected one adapts the idea bank's negative-binomial prop-distribution concept to goalie saves. The specific dispersion 0.15 is a fixed assumption, not a parameter supplied for this target by the idea bank. This does not test its optional calibration layer.

## Historical comparison

The preregistration and planned look were committed as `b477973d5` before scoring. For each designated starter, both models use his mean saves from the preceding 16 qualifying starts, minimum eight. The candidate uses a negative binomial with variance `mu + 0.15*mu²`; the baseline is Poisson with the same mean. No coefficients are fit and all forecast inputs precede the target UTC date. The fixed events are 25+ and 30+ saves.

The 2023–24 and 2024–25 test comprises **5,063 starts in 2,621 games** from 92 goalies (2,524 and 2,539 starts respectively). Earlier 2022–23 starts supply history. The source contained 3,936 games and 7,872 valid starter records across the three seasons; no duplicate goalie-day rows required exclusion. These seasons are chronologically out of fit but previously exposed and not independently blinded. The goalie-start sample overlaps R27776 and this study is recorded as its **second** look; earlier research may have additional exposure beyond the scoped ledger search.

| Target | Metric | Poisson | Negative binomial | Difference | 95% game-cluster CI | Holm p |
|---|---|---:|---:|---:|---|---:|
| 25+ saves | Brier | 0.257445 | 0.247873 | −0.009573 | [−0.012797, −0.006338] | 0.000800 |
| 25+ saves | Log loss | 0.717621 | 0.689083 | −0.028538 | [−0.036620, −0.020557] | 0.000800 |
| 30+ saves | Brier | 0.210084 | 0.203660 | −0.006424 | [−0.008747, −0.004045] | 0.000800 |
| 30+ saves | Log loss | 0.624351 | 0.596488 | −0.027863 | [−0.035770, −0.019571] | 0.000800 |

Differences are candidate minus baseline; lower is better. All four comparisons favor the candidate after the declared four-test Holm correction. The 95% percentile intervals are unadjusted and resample whole games 5,000 times; the finite simulation resolution limits the p-values. Game clustering retains both goalies from a game but does not account separately for repeated goalies or common date effects. The fixed-mean Poisson comparator is simple, so these results do not establish that the fixed dispersion is optimal.

Calibration exposes remaining error: for 25+, the candidate averaged **49.38%** versus **55.09%** hits; for 30+, it averaged **33.08%** versus **28.62%** hits. The candidate's inclusive 70–90% band had 26 observations at 25+ (73.21% mean prediction, 73.08% hits) and none at 30+. These small, correlated subsets are descriptive, not separate significance tests.

The archive identifies starters retrospectively; it does not establish pregame lineup availability, recorded receipt times, a listed contract, or its void and overtime rules. No matched Kalshi ask, size, fees or fill was available, so market log loss, paper ROI and executable ticket EV are unknown. **No promotion or live wiring.** A separate prospective, price-matched evaluation is needed.

## Custody and next drill

The [study](study.py), [results and source hash](results.json), and planned and scored ledger records preserve the comparison. Two synthetic tests passed for distribution boundaries, Holm adjustment, earlier-only history and duplicate-day exclusion. Reproduce with `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 research/codex_buckwild_2026-11-17/round_27778/study.py`; the source hash identifies the input version. The [scoped scoreboard entry](SCOREBOARD_ENTRY.md) was also appended to the shared working scoreboard; that file has extensive unrelated changes and is not staged in this commit. No priced 750x+ paper ticket or paper hit was created; ticket probability, fill and ROI are unavailable. Fair gross probabilities before costs are 0.1333% for 750x and 0.1000% for 1000x.

The as-of A1/A3/A4 coefficient preregistration is formally reported, unscored; its 30-distinct-slate and coverage requirements remain unchanged. The requested live-clock, player-line reliability, and NHL v3 tasks were already completed in R27761, alt-line lane R74, and R27760. No fwd_dec3 gate, sealed outcome, live database, real-bet data, protected process or placement code was accessed. The broad regrade of all settled real/paper legs also remains unfinished.

Available disk was approximately 3.9 GiB at the final check, below the 25 GB trigger. This round generated no bulky derived artifacts to compress; other workers' files and active logs were left alone and nothing was deleted.
