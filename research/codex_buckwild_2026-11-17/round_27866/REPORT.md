# Round 27866 — opposite-side reception and yardage joint

## Head-coach review

R27865's component-conditioned PRA model did not reliably beat its comparator. Its data were exposed and it had no executable prices. The history of repeated status reports, repeated sample cuts, weak baselines and unpriced historical tests has not proved an edge; the next real standard is a price-matched prospective result. The [preregistration](PREREG.md) lists five possible drills and selects only the same-player reception-NO and yardage-YES equation from the idea bank. Individual substantive critiques of every earlier round remain unfinished.

## Result

For the event **at most two receptions and at least 40 receiving yards**, the candidate uses the complement of the previously tested theta=1 Clayton lower-tail copula; the baseline multiplies the same two fixed marginal probabilities. The fixed chronological study covers **6,677 recorded appearances, 421 players and 544 games**: 3,370 appearances in 2024 and 3,307 in 2025. Each player forecast uses at most eight earlier recorded appearances, with at least five required. Earlier evaluation weeks can update subsequent forecasts.

| Metric | Product baseline | Copula candidate | Candidate − baseline | 95% game-cluster CI | Holm p |
|---|---:|---:|---:|---|---:|
| Brier | 0.032672 | 0.025713 | −0.006959 | [−0.007401, −0.006505] | 0.000400 |
| Log loss | 0.161641 | 0.127457 | −0.034184 | [−0.036437, −0.031822] | 0.000400 |

Both comparisons meet the registered Holm criterion. **Calibration remains poor**: the event occurred in 162/6,677 appearances (**2.43%**), versus **9.71%** predicted by the product and **5.57%** by the candidate. For the underlying marginals, reception-under mean was 51.81% versus 51.62% observed, and yardage-over mean was 29.27% versus 31.90% observed. There were no candidate forecasts in the 70–90% band. The candidate moves in the right direction against a weak independence comparator, but still overpredicts this rare event by more than a factor of two. This does not establish calibrated joint probabilities or identify the true dependence.

The same historical rows and marginal forecasts were exposed in R27767 and R27777; the candidate is an algebraic complement of the earlier lower-tail equation. These are date-ordered forecasts, not an independently blind prospective test. The 5,000-draw intervals resample whole games; they do not separately capture repeated players, shared weeks, historical revisions, model specification or the broader adaptive search. Selection conditions on actual appearance; source receipt time, lineup availability, listed contract settlement and void terms were not independently established. There are no matched native Kalshi asks, depth, fees, fills or combo quotes, so market log loss, paper ROI and executable ticket EV are unavailable. Nothing is promoted or wired live.

## Custody and verification

The [protocol](PREREG.md) and [planned ledger record](../../codex_manager/look_ledger/NFL_R27866_REC_NO_YARDS_YES_LOOK.jsonl) were committed as `49595c46c` before this result, and the [scorer](study.py) and three passing synthetic tests as `c6a1872f6` before the single run. Source hashes matched the earlier same-sample run and were unchanged during scoring. The [results](results.json) and [scored ledger record](../../codex_manager/look_ledger/NFL_R27866_REC_NO_YARDS_YES_SCORED.jsonl) record the **third and final** identified broad family and sample look; both are now closed, regardless of date window, tail or copula variant. Unindexed prior work cannot be ruled out.

The earlier A1/A3/A4 as-of coefficient prereg remains formally unfit and unscored under its original 30-slate and coverage gates; this report does not waive or retire it. Prior queue work is documented in R27761 (clock), R27760 (NHL), and alt-line R74 (70–90% curve and unvalidated haircut). No fwd_dec3 gate check, sealed outcomes, live databases, real-bet files, placement code or protected process were accessed. No bet or order was placed.

## Scoreboard and limits

The [scoreboard entry](SCOREBOARD_ENTRY.md) records the model-only comparison. The shared scoreboard has pre-existing unrelated changes, so this standalone entry avoids staging another process's work. No priced 750x+ ticket, verified joint price, fill or new paper hit was produced. Gross fair break-even before costs is 0.1333% at 750x and 0.1000% at 1000x; this study does not establish those economics. Broad regrading was not performed in this single-item round.

Available disk was below 25 GiB, but this round created no bulky derived files of its own to compress. No files were deleted or taken from another process.

Citation correction: the preregistration's reference to idea-bank “round 13 item 39” is a labeling error; the quoted idea is **round 114, item 39**. This corrects the source citation only and does not change the registered test.
