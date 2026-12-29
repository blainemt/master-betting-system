# Round 27887 — first-half scoring and remaining goals

## Head-coach review

R27886's joint-period equation did not reliably beat independence, and its exposed, unpriced history could not establish a bet. Earlier rounds repeatedly recycled outcomes or accepted weak comparators and missing quote custody as progress. Individual substantive critiques of every preceding round remain unfinished. The [preregistration](PREREG.md) lists five possible drills and selects one conditional-scoring equation.

## Result: no supported improvement

Among Portuguese top-division matches, the target is at least two goals in the second half. The baseline uses the smoothed earlier-date league rate; the candidate adds whether the first half contained a goal, shrinking each group toward that baseline. Both are refit by expanding earlier dates, with 2021–23 initializing history and 2023–25 evaluated; same-date matches do not update one another.

| Metric | Baseline | Candidate | Candidate − baseline | 95% match-cluster CI | Holm p |
|---|---:|---:|---:|---|---:|
| Brier | 0.248459 | 0.248584 | +0.000125 | [−0.001104, +0.001388] | 1.000 |
| Log loss | 0.690068 | 0.690325 | +0.000256 | [−0.002234, +0.002814] | 1.000 |

Lower loss is better; neither comparison meets the fixed improvement criterion. There were **612 matches**, 306 in each evaluation season, and 279 events (**45.59%**); candidate forecasts averaged **45.13%**. With no first-half goal, 82/188 matches had two or more second-half goals; with a first-half goal, 197/424 did. These are descriptive counts, not separate tests or causal evidence. The 70–90% forecast band was empty. All four seasons passed the registered schedule and coverage checks; 78 absent halftime scores were inferred as 0–0 only where the final was 0–0, 38 of them in evaluation.

These results use previously exposed historical data, not a blinded prospective holdout. The 5,000-draw match bootstrap intervals are unadjusted and do not separately cover shared teams or dates, fitted-history uncertainty, historical corrections, or the wider adaptive search. Holm adjusts only the two declared comparisons. Retrospective inputs were not independently authenticated as available at halftime. Matched Kalshi asks, contract terms, fees, depth and fills are unavailable: market log loss, paper ROI and executable edge cannot be calculated. Nothing is promoted or wired live.

## Custody and scoreboard

The [protocol](PREREG.md), [input hashes](inputs.sha256), and [planned look](../../codex_manager/look_ledger/SOCCER_R27887_FIRST_HALF_PACE_LOOK.jsonl) were committed as `d842a0a46` before scoring. The [implementation](study.py) and its three passing synthetic tests were committed as `da43d37cd` before the single run. [Results](results.json) and the [scored ledger entry](../../codex_manager/look_ledger/SOCCER_R27887_FIRST_HALF_PACE_SCORED.jsonl) record this as the third and final permitted look on the Portuguese 2023–25 sample; do not reuse it for a further look. Older unindexed research cannot be ruled out.

The previously completed clock, NHL and player-line work is documented in R27761, R27760 and alt-line R74. The as-of coefficient protocol remains unfit and unscored under its unchanged 30-slate and coverage gates; this round did not check, waive or retire them. No sealed outcomes, forward-gate check, live database, real-bet files, placement code, protected processes, bets or orders were involved. This single-item round did not broadly regrade settled legs.

No priced 750x+ ticket or paper hit was produced; joint probability and fill-adjusted EV are unavailable. Fair gross break-even is 0.1333% at 750x and 0.1000% at 1000x before costs. Free space was approximately 22 GiB, below the 25 GB trigger; this round created no bulky derived files to compress, and no other process's files were altered or deleted.
