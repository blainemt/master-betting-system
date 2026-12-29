# Round 27870 — spread and total joint probability

## Head-coach review

R27869's margin residual model did not beat its normal comparator; its exposed sample and missing prices provided no market edge. Repeated unpriced replays and status-only rounds have not proved ticket value. Individual substantive critiques of every previous round remain unfinished. Five drills and this round's fixed selection appear in [PREREG.md](PREREG.md).

## Result

The direct trailing joint-rate forecast **did not improve** on multiplying the same historical marginal rates for the event home team wins by at least two goals **and** at least three total goals are scored. Evaluation covered **612 matches**, 306 in each of 2023–24 and 2024–25. The two preceding seasons initialized history; only matches on earlier dates informed each forecast, and earlier evaluation dates could update later ones. These are exposed historical seasons, not a blind prospective holdout.

| Metric | Independence product | Direct joint | Difference | 95% match-cluster CI | Holm p |
|---|---:|---:|---:|---|---:|
| Brier | 0.155873 | 0.156252 | +0.000379 | [−0.002338, +0.002950] | 1.000 |
| Log loss | 0.491229 | 0.492082 | +0.000854 | [−0.007769, +0.009012] | 1.000 |

Lower is better; neither prespecified local improvement criterion passed. The joint occurred **118/612 = 19.28%** of matches. The product averaged **17.58%**, the direct joint estimate **21.73%**. The margin marginal averaged **28.54%** versus **25.82%** observed; the total marginal averaged **61.47%** versus **61.11%** observed. There were no candidate forecasts in the 70–90% band. The result does not prove independence or absence of dependence: both forecasts are league-wide rolling rates with no team-specific conditioning, and the target events are mechanically related.

The percentile intervals resample matches and Holm adjusts the two comparisons. They do not separately capture shared teams, dates, uncertainty in estimated history, provider revisions or the wider adaptive research program. The source is retrospectively archived and previously exposed; timestamp custody of forecasts is not established. There are no matched Kalshi asks, settlement terms, fees, depth or fills. Market log loss, ask-based ROI and executable edge are unavailable. Nothing is promoted or wired live.

## Custody and verification

The [preregistration](PREREG.md) and [planned look](../../codex_manager/look_ledger/SOCCER_R27870_SPREAD_TOTAL_LOOK.jsonl) were committed as `19ce256d4`; the [scorer](study.py) and three passing synthetic tests were committed as `3e1f76b56` before the single analysis. The tests check same-date isolation, historical minimum and score arithmetic. The source hashes and [results](results.json) are recorded, as is the [scored ledger entry](../../codex_manager/look_ledger/SOCCER_R27870_SPREAD_TOTAL_SCORED.jsonl). This is the second identified look on the Bundesliga 2023–25 sample, after R27869; at most one further look is available subject to all family and sample rules. Older unindexed work cannot be ruled out.

The previously open as-of A1/A3/A4 coefficient study remains formally unfit and unscored under its existing coverage and 30-slate gates; this report does not inspect, waive or retire it. Prior queue work is documented in R27761 (clock), R27760 (NHL) and alt-line R74 (player-line reliability). No fwd_dec3 gate, sealed outcomes, live database, real-bet data, placement code or protected process was accessed; no bets or orders were placed.

## Scoreboard and parlay readiness

The [scoreboard entry](SCOREBOARD_ENTRY.md) records the model-only result. No priced 750x+ ticket, verified fill, joint ticket probability, paper ROI or hit was produced. Before costs, gross fair break-even is 0.1333% at 750x and 0.1000% at 1000x. This single-item round did not regrade all settled legs. Disk was below 25 GiB available; this round created no bulky derived files to compress and deleted nothing.
