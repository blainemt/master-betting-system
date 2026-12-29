# Round 27863 — conditional component-interval joint probability

## Head-coach review

R27862's opponent adjustment did not improve a basic soccer model, and it had no authenticated prices or independent prospective test. Repeating exposed comparisons against weak baselines cannot establish a betting edge. The five candidate drills and selected equation are in [PREREG.md](PREREG.md). Individual substantive critiques of every previous round remain unfinished.

## Result: conditional equation beats the interval cap

For the same-player event **points ≥10 and points + rebounds + assists <20**, a points-interval cap was compared as a probability forecast with the cap multiplied by the player's smoothed historical conditional frequency. The walk-forward evaluation includes **50,598 recorded appearances from 625 players in 2,462 games**, with 25,077 in encoded 2024 and 25,521 in 2025. At least 10 earlier appearances were required; the most recent 20 at least two UTC dates before each game supplied the calculations. Earlier evaluation appearances could update later forecasts.

| Score | Interval cap | Conditional candidate | Candidate − cap | 95% game-cluster CI | Holm p |
|---|---:|---:|---:|---|---:|
| Brier | 0.173464 | 0.100314 | −0.073150 | [−0.074760, −0.071567] | 0.000400 |
| Log loss | 0.519211 | 0.345619 | −0.173593 | [−0.177808, −0.169392] | 0.000400 |

Lower is better. Both differences pass the two-test local Holm rule. The baseline averaged **33.92%**, candidate **12.86%**, and the joint event occurred **11.55%** of appearances. The candidate had **zero** observations in the descriptive 70–90% probability band. The source contained 79,105 rows in the three seasons, with zero rows excluded by the specified validity and duplicate checks.

This result mostly demonstrates why a necessary-condition probability is a loose forecast for a stricter joint event. It does **not** show that the candidate outperforms a competitive joint model, correctly estimates dependence, or is calibrated for selected tickets. Smoothed empirical interval probabilities are treated as the comparator; they are not a proven upper confidence bound on the true probability. The 95% intervals resample games and the p-values adjust for the two registered scores. Intervals condition on the fitted histories and do not separately capture repeated players, teams, dates, source corrections or the wider adaptive search.

The historical archive and evaluation seasons were previously exposed, so this is chronological out-of-fit research rather than an untouched prospective holdout. Eligibility conditions on recorded appearances and cannot predict whether a player will actually participate. Historical data receipt times, injuries, contract thresholds and settlement are not authenticated. No matched Kalshi asks, depth, fees or fills were available: market log loss, ask-based ROI and executable edge are unknown. No model is promoted or wired live.

## Custody and verification

The [protocol](PREREG.md) and [planned ledger record](../../codex_manager/look_ledger/NBA_R27863_COMPONENT_PRA_LOOK.jsonl) were committed as `df26c44db` before the analysis. The [scorer](study.py) and [three passing synthetic tests](test_study.py) were committed as `12529244a` before the single scoring run. The tests cover the two-day boundary, target-outcome isolation, duplicate and invalid input exclusion, scoring arithmetic and game grouping. Input hashes matched before and after scoring. [Results](results.json) and the [scored ledger record](../../codex_manager/look_ledger/NBA_R27863_COMPONENT_PRA_SCORED.jsonl) preserve this first identified look in the specified family; unindexed past work cannot be ruled out. No variants or sensitivity runs were scored.

The previously open as-of A1/A3/A4 coefficient study remains formally **unfit and unscored** under its existing coverage and 30-slate gates; this report does not waive or retire it. The clock, NHL and 70–90% player-line studies were previously reported in R27761, R27760 and alt-line R74. No fwd_dec3 gate check, sealed outcome, live database, real-bet file, placement code or protected process was accessed; no bet or order was placed.

## Scoreboard and limits

The [scoreboard entry](SCOREBOARD_ENTRY.md) records this model-only result; it is also appended to the shared scoreboard, whose unrelated pre-existing edits are left unstaged. No priced 750x+ paper ticket, verified fill, joint ticket probability, paper ROI or new hit was produced. Gross fair break-even before costs is 0.1333% at 750x and 0.1000% at 1000x; this study does not establish those economics. This single-item round did not perform a broad regrade.

Free disk space was approximately 6 GiB at the final check, below the requested 25 GB threshold. This round produced no bulky derived files eligible for compression; existing files and other processes' files were not deleted or altered to free space.
