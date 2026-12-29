# Round 27878 — previous-night overtime and NHL totals

## Head-coach review

R27877 found no Holm-significant improvement for its synthetic overtime total wedge; exposed games and a weak independence comparator did not establish betting value. Across earlier rounds, recycled samples, status-only loops, unpriced tests and weak controls have repeatedly fallen short of evidence of executable edge. Individual substantive critiques of every earlier round remain unfinished. Five candidate drills and the selected equation are in [PREREG.md](PREREG.md).

## Result: no supported improvement

Conditioning an expanding pooled total-goals forecast on whether either team played overtime or a shootout the prior calendar day **did not reliably improve** the probability of an official final total of at least seven goals. The candidate shrinks each group's prior event rate toward the pooled earlier-game rate. Both are simple historical-rate forecasts, not team-specific models or market prices. The target includes the nominal shootout winning-goal increment.

| Metric | Pooled baseline | OT-conditioned model | Model − baseline | 95% game-bootstrap CI | Holm p |
|---|---:|---:|---:|---|---:|
| Brier | 0.246797 | 0.246730 | −0.000068 | [−0.000329, +0.000204] | 1.000 |
| Log loss | 0.686731 | 0.686595 | −0.000136 | [−0.000667, +0.000415] | 1.000 |

Lower is better. Neither comparison met the preregistered improvement rule. The evaluation covered **2,179 games**: 868 in 2020–21 and 1,311 in 2021–22; one evaluation game lacked prior-game history for at least one team and was excluded by the eligibility rule. The model predicted **42.74%** on average, versus **44.24%** observed; the pooled baseline averaged **42.85%**. Of 136 games with a prior-night OT team, 68 went over 6.5; the candidate averaged 45.15% and the baseline 42.90%. In the other 2,043 games, 896 went over; candidate mean was 42.58% and baseline mean 42.84%. These groups are descriptive, not separately tested. There were no model predictions in the 70–90% band.

Earlier dates, including earlier evaluation dates, update the counts; same-date games do not update each other. The 2018–20 seasons initialize the history. The archive was already exposed, so this is an out-of-fit chronological assessment, not an untouched prospective sample. The 5,000-draw bootstrap resamples whole games but does not separately account for shared teams, dates, serial dependence, training-history uncertainty, provider revisions or the broad adaptive search. Intervals are unadjusted; Holm covers the two declared comparisons. The indicator is not an estimate of travel, player fatigue, or a causal effect of overtime.

## Custody and economics

The [protocol](PREREG.md) and [planned ledger record](../../codex_manager/look_ledger/NHL_R27878_PRIOR_OT_LOOK.jsonl) were committed as `d9a343c58` before loading outcomes. The [scorer](study.py) and [synthetic tests](test_study.py) were committed as `14ca89792` before the one run. Three tests passed for previous-night timing, same-date isolation, and score/adjustment behavior. The archive hash and full numerical output are in [results.json](results.json). The [scored ledger record](../../codex_manager/look_ledger/NHL_R27878_PRIOR_OT_SCORED.jsonl) closes the 2020–22 NHL sample after its third look, including R27876 and R27877. No further variants or windows on closed families or samples are authorized.

There are no matched Kalshi asks, authenticated settlement rules, fees, depth or fills. Market log loss, paper ROI and executable ticket EV are unavailable. No 750x+ paper ticket was built or graded; gross fair break-even is 0.1333% at 750x and 0.1000% at 1000x before costs. This result neither establishes an edge nor promotes or wires a model. The as-of coefficient prereg remains unfit and unscored under its original gates. No fwd_dec3 gate, sealed outcome, live database, real-bet file, placement code or protected process was accessed, and no bet or order was placed. This one-item round did not regrade all settled legs.

The shared scoreboard already contains unrelated working-tree changes; this round appends its result and provides a [portable entry](SCOREBOARD_ENTRY.md), while the commit excludes the shared file to avoid capturing those changes. Free disk is below 25 GiB; this round created no bulky derived files to compress, and no files were deleted.
