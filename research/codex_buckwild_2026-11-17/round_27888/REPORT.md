# Round 27888 — receiver-pair joint probability

## Head-coach review

R27887's first-half scoring feature did not beat its baseline and had no executable price. Across earlier rounds, status loops, recycled observations, weak comparators and untimed prices have repeatedly failed to establish a betting edge. The drill here is one registered equation with prior-only fitting and a clear accounting of the reused sample. The [preregistration](PREREG.md) lists five candidate directions; individual substantive critiques of every prior round remain unfinished.

## Walk-forward result

The event is both of a team's two recorded WR/TE players with the highest prior target averages finishing with at most two receptions. The baseline multiplies their individual Poisson probabilities. The candidate adds an empirical correction estimated from all eligible prior team-game pairs, shrunk by 200 observations and bounded by the two marginal probabilities. No game in a given season-week contributes to that week's correction. Each player forecast uses at least five and up to eight earlier recorded appearances. The first evaluation week had 1,978 prior eligible pairs.

| Metric | Independent baseline | Prior-week correction | Candidate − baseline | 95% game-cluster CI | Holm p |
|---|---:|---:|---:|---|---:|
| Brier | 0.059520 | 0.059417 | −0.000103 | [−0.000377, +0.000163] | 0.4501 |
| Log loss | 0.235735 | 0.228477 | −0.007258 | [−0.013762, −0.001220] | 0.0416 |

Lower loss is better. Log loss meets the fixed two-comparison Holm criterion; Brier does not. The test covered **1,088 team-game pairs across 544 games**, evenly split between 2024 and 2025; the event occurred **72 times (6.62%)**, versus 5.51% predicted by independence and 6.47% by the candidate. The first player's under probability averaged **14.85% versus 18.11% observed**, and the second's **29.98% versus 32.54%**. The candidate had no predictions in the 70–90% band.

This is an adaptive second look at the same previously exposed sample as R27775, whose negative copula worsened log loss. The chronological predictions are out of fit by week, but the evaluation seasons are **not an untouched or prospectively frozen holdout**. The correction can repair marginal errors as well as any dependence error, so the score does not identify a correlation or prove target competition. Retrospective participation determines which receivers qualify; actual pregame availability and historical source receipt times are unverified. The 5,000-draw bootstrap resamples whole games, with both teams together; its unadjusted intervals do not separately account for repeated players, teams, weeks, refit uncertainty, data revisions or the wider adaptive search. Holm covers only the two registered comparisons.

## Custody and economics

The [protocol](PREREG.md), [source hashes](inputs.sha256), and [planned look](../../codex_manager/look_ledger/NFL_R27888_RECEIVER_JOINT_LOOK.jsonl) were committed as `9a94e5d11` before scoring. The [scorer](study.py) and its three passing synthetic tests were committed as `21a1521ff` before the single run. Tests cover same-week isolation, prior-only player history and duplicate exclusion, game-cluster scoring and Holm bounds. The source hashes and the previous study's 1,088-pair/544-game sample counts matched the fixed checks. [Results](results.json) and the [scored ledger record](../../codex_manager/look_ledger/NFL_R27888_RECEIVER_JOINT_SCORED.jsonl) preserve this as the **second** broad receiver-joint family and sample look, counting R27775. Earlier unindexed work cannot be ruled out; check closure before any future study. The scorer refuses to rerun after results exist.

There are no matched Kalshi asks, contract/void rules, fees, depth or fills, so market log loss, paper ROI and executable ticket EV are unavailable. No priced 750x+ paper ticket or hit was produced; fair gross break-even probabilities are 0.1333% at 750x and 0.1000% at 1000x before costs. Nothing is promoted or wired live.

The as-of coefficient preregistration remains unfit and unscored under its unchanged 30-slate and coverage gates; this round did not check, waive or retire them. No fwd_dec3 gate, sealed outcomes, live database, real-bet files, placement code, protected process, bet or order was accessed. Broad regrading remains unfinished. The shared scoreboard already contains unrelated edits; the scoped entry is appended and also recorded separately without staging those edits. Free space was approximately 19 GiB, below the 25 GB trigger; this round created no bulky derived files to compress and did not delete or alter another process's files.
