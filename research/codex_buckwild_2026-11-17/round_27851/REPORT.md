# Round 27851 — soccer draw distribution

## Head-coach review

R27850 missed its registered Holm threshold and had no prices. The wider sequence of exposed historical tests has not demonstrated an executable betting edge. This round fixes one distinct distribution comparison, enforces the closed-sample boundaries, and treats the result as exploratory. An individual substantive critique of every previous round remains unfinished. Five ideas and the choice are in the [preregistration](PREREG.md).

## Result: no supported improvement

The fixed negative-binomial scoring distributions did not improve draw forecasts over the matched Poisson distributions by the registered rule. The evaluation contains **736 matches**: 366 in 2021–22 and 370 in 2022–23. Both teams needed five prior games, leaving 24 of 760 evaluation matches unscored. An earlier season initialized history; only matches at least two UTC calendar dates earlier contributed to each prediction. Earlier evaluation matches can update later forecasts. These are exposed historical seasons, not a blind prospective holdout.

| Metric | Poisson baseline | Negative-binomial candidate | Candidate − baseline | 95% match-bootstrap CI | Holm p |
|---|---:|---:|---:|---|---:|
| Brier | 0.180309 | 0.180226 | −0.000084 | [−0.000539, +0.000371] | 1.000 |
| Log loss | 0.547877 | 0.547475 | −0.000403 | [−0.001914, +0.001086] | 1.000 |

Lower is better. The Poisson baseline forecast a **24.12%** draw rate, the candidate **24.04%**, against **23.23%** observed. Neither interval excludes zero and neither adjusted comparison passes. The candidate had zero forecasts in the 70–90% band. The 5,000-draw bootstrap resamples matches; it does not separately address shared teams, dates, estimated histories, source revisions or the much wider adaptive search. Both models assume the teams' scores are independent and use the same recent scoring means, without opponent, venue, lineup or injury adjustments. This comparison does not establish whether team scores are independent or whether a different distribution could work.

## Custody and practical limits

The [protocol](PREREG.md), [source hashes](inputs.sha256), and [planned look](../../codex_manager/look_ledger/EPL_R27851_DRAW_LOOK.jsonl) were committed as `8b2b8bd6b` before scoring; the [study](study.py) and three passing synthetic [tests](test_study.py) were committed as `a54351209`. They check probability arithmetic, two-day and same-day isolation, and score arithmetic. Source validation confirmed 380 complete, unique, balanced league matches in each of the three seasons; source hashes were verified both before and after. The [results](results.json) and [scored ledger record](../../codex_manager/look_ledger/EPL_R27851_DRAW_SCORED.jsonl) preserve this first exploratory look. Previously scored closed samples supplied initialization history only and were not evaluated. No sample-window change can reset the family cap; unindexed older prior work remains possible.

No matched native Kalshi asks, fees, settlement terms, executable depth or fills were available. Market log loss, paper ROI, and executable edge are unavailable. No priced 750x+ ticket or paper hit was produced; gross fair break-even is 0.1333% at 750x and 0.1000% at 1000x before costs, not an estimated edge. Nothing is promoted or wired live.

The earlier clock, NHL and player-line reliability items are documented in R27761 and the separate December 9 clock build, R27760, and alt-line lane R74. The as-of A1/A3/A4 coefficient protocol remains formally unfit and unscored under its original 30-slate and coverage gates; this report neither waives nor retires it. No fwd_dec3 gate check, sealed outcomes, live databases, real-bet data, protected processes, placement code, bets or orders were accessed. Disk was below 25 GiB free; this round created no bulky derived files eligible for compression and deleted nothing. The requested comprehensive regrade and individual review of all prior reports were not completed.
