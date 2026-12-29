# Round 27873 — home-team total and match-total joint probability

## Head-coach review

R27872 failed its source-integrity gate and delivered no score. Good: it did not invent the missing finals. Weak: a repeated run or a repaired outcome file would have crossed its frozen protocol. The broader campaign has repeatedly treated exposed replays, weak baselines, missing price custody and status-only activity as progress. This round scores one distinct equation; the [preregistration](PREREG.md) records five possible drills. An individual substantive critique of every previous round is still unfinished.

## Result

On 740 historical Spanish league matches, a joint-probability formula that accounts for the shared home goals scored better than multiplying the same model's marginal probabilities. Both comparisons meet the preregistered two-test Holm criterion. **The comparator is structurally naive:** home goals contribute to the match total, so improvement is expected when accounting for that overlap. It does not establish an edge against a stronger calibrated joint model or a market.

The event is home goals ≥2 **and** total goals ≥3, in regulation as recorded. The marginal rates come from each team's own scoring in up to ten earlier matches, at least five, with all forecasts for a date made before its results update histories. The 2021–23 seasons initialize history; 375 matches in 2023–24 and 365 in 2024–25 are evaluated in date order. Earlier evaluation dates inform later forecasts. These are out-of-fit predictions but the archive was exposed by prior research; they are not a blind prospective holdout.

| Metric | Independence baseline | Overlap candidate | Candidate − baseline | 95% match-cluster CI | Holm p |
|---|---:|---:|---:|---|---:|
| Brier | 0.244957 | 0.222426 | −0.022531 | [−0.030543, −0.014667] | 0.000400 |
| Log loss | 0.743555 | 0.647319 | −0.096237 | [−0.123925, −0.069240] | 0.000400 |

The event occurred 254/740 times (34.32%); average baseline prediction was 19.30%, candidate 30.25%. Five candidate forecasts were in the inclusive 70–90% band (mean 75.95%, two hits): far too few for a useful reliability claim. The 5,000-draw match bootstrap does not separately account for repeated teams, shared dates, estimated histories, source revisions or the wider adaptive research search. Intervals are ordinary percentile intervals, not multiplicity-adjusted confidence intervals.

All four schedules passed the double-round-robin check. Finals were complete in the first three seasons; the fourth had 370/380. Ten absent final scores were excluded without replacement, as prespecified after R27872 disclosed the missing final round. Another ten evaluation matches lacked sufficient prior team history. Missing a whole round may bias the result. This is a new full-time team/total target, not a re-run of R27872's first-half/margin protocol, and its missing outcomes were not substituted.

## Economics, custody and checks

There are no authenticated contemporaneous Kalshi prices, fees, depth, fill records or verified settlement rules for this synthetic event. Market log loss, paper ROI at ask and fill-adjusted joint EV are unavailable; nothing is promoted or wired live. No priced 750x+ paper ticket or hit was produced. Before costs, fair gross break-even probabilities are 0.1333% at 750x and 0.1000% at 1000x.

The [protocol](PREREG.md) and [planned ledger entry](../../codex_manager/look_ledger/SOCCER_R27873_TEAM_TOTAL_LOOK.jsonl) were committed as `c3080f29e` before scoring; the [scorer](study.py) and synthetic tests were committed as `ae128e6aa` before the one analysis. Three tests passed for the overlap formula, same-day isolation and minimum history, and score/Holm calculations. [Results](results.json) include source hashes and coverage; the [scored ledger entry](../../codex_manager/look_ledger/SOCCER_R27873_TEAM_TOTAL_SCORED.jsonl) records the first identified family and sample look. Unindexed older work cannot be ruled out. The runner refuses a repeat score. This round formally reports the existing as-of A1/A3/A4 coefficient protocol as unfit and unscored under its unchanged 30-slate and coverage gates; it neither waives nor retires the protocol.

The [scoped scoreboard entry](SCOREBOARD_ENTRY.md) is also appended to the shared scoreboard; pre-existing unrelated scoreboard edits are not included in this round's commit. No fwd_dec3 gate, sealed outcome, live database, real-bet data, placement code or protected process was accessed, and no bet or order was placed. The requested broad regrade of all settled legs was not performed in this one-item round. Free disk varied from roughly 5.7 to 22 GiB during the round, below the 25 GiB trigger. This round created no bulky derived files to compress; no files were deleted or taken from other work.
