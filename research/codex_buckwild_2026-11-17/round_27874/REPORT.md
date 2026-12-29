# Round 27874 — home-team goal dispersion

## Head-coach review

R27873's overlap equation beat an independence product for nested events. That baseline made a gain expected, and the test had no verified price or fill. Across the larger program, repeated exposed replays, weak baselines, untracked dependencies and status-only rounds have not established an executable edge. Individual substantive critiques of every earlier round remain unfinished. Five possible drills and the one selected equation are in [PREREG.md](PREREG.md).

## Result: no reliable improvement

For the event **home team scores at least two goals**, a negative-binomial forecast with fixed dispersion 0.15 did not meet the registered improvement rule against a Poisson forecast with the same prior team-goal mean. The historical walk-forward evaluation has **746 matches**: 378 in 2023–24 and 368 in 2024–25. Team means use five to ten previous matches; same-date results cannot enter predictions. Two earlier seasons initialize histories, and earlier evaluation dates update later forecasts. The sample was already exposed by previous research: predictions are out of fit in time, but these are not blind prospective holdouts.

| Metric | Poisson baseline | Negative binomial | Candidate − baseline | 95% match-cluster CI | Holm p |
|---|---:|---:|---:|---|---:|
| Brier | 0.232912 | 0.232458 | −0.000453 | [−0.001913, +0.001019] | 0.5477 |
| Log loss | 0.668925 | 0.666682 | −0.002243 | [−0.005720, +0.001148] | 0.3731 |

Lower is better. The home team scored at least twice in **297/746 matches (39.81%)**; average baseline and candidate forecasts were **36.43%** and **35.25%**. The candidate's 70–90% band had eight matches, mean forecast **74.57%**, three hits; that is too small for a useful reliability estimate. Neither paired comparison survives the two-test Holm correction. The 5,000-draw match bootstrap intervals are ordinary percentile intervals, not multiplicity-adjusted, and do not separately account for repeated teams, shared dates, estimation uncertainty, provider revisions or the wider adaptive search. The fixed 0.15 dispersion is assumed rather than fitted; a simple prior-mean model is not a market benchmark.

All four source files passed the fixed fixture and ordered double-round-robin checks. The 2024–25 source lacks **ten final-round scores**, which were excluded without replacement, and four further evaluation matches lacked enough home-team history. Missing a full round could bias the outcome. The source is retrospective, and original receipt times, later corrections and settlement rules are not authenticated.

## Custody and economics

The [protocol](PREREG.md) and [planned ledger entry](../../codex_manager/look_ledger/SOCCER_R27874_HOME_COUNT_LOOK.jsonl) were committed as `850a54394` before scoring; the [scorer](study.py) and [synthetic tests](test_study.py) were committed as `b12d3ba4f` first. Three tests passed for negative-binomial tail arithmetic, same-day isolation, and scoring/Holm arithmetic. The scorer checks committed inputs, source hashes and the ledger, refuses repeat scoring, and records [results](results.json) and a [scored ledger entry](../../codex_manager/look_ledger/SOCCER_R27874_HOME_COUNT_SCORED.jsonl). This is the **second scored look on the overlapping Spanish sample** and the first identified look in this home-team count-dispersion family; older unindexed work cannot be excluded. The distinct opposing-score-dependence family remains closed.

No matched Kalshi asks, fees, depth or fills are available. Market log loss, paper ROI at ask and fill-adjusted joint EV are unavailable; no model is promoted or wired live. No priced 750x+ paper ticket or hit was produced. Before costs, fair gross break-even is 0.1333% at 750x and 0.1000% at 1000x. The [scoreboard entry](SCOREBOARD_ENTRY.md) is appended to the shared scoreboard; unrelated pre-existing scoreboard edits are not staged in this round's commit.

The as-of A1/A3/A4 coefficient preregistration remains formally unfit and unscored under its original 30-slate and coverage gates; this neither checks nor waives the gates or retires the study. The earlier live-clock, NHL v2/v3 and player-line reliability work is documented in R27761, R27760 and alt-line R74. No fwd_dec3 gate, sealed outcomes, live database, real-bet files, placement code or protected process was accessed; no bet or order was placed. Broad regrading of all settled legs remains unfinished in this one-item round. Free disk was approximately 21 GiB, below the 25 GiB trigger; this round produced no bulky derived files to compress, and no files were deleted.
