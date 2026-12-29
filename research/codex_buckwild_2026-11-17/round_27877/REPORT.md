# Round 27877 — NHL regulation-to-final total wedge

## Head-coach review

R27876 correctly found no reliable gain in the overtime home-win wedge, but its sample was exposed and no prices were matched. The research program has repeatedly confused status loops, reused samples, weak comparators and unpriced replays with evidence of an executable edge. The next standard is independently captured prices and outcomes. Individual substantive critiques of every previous round remain unfinished; five candidate drills and the one selected equation appear in [PREREG.md](PREREG.md).

## Result: no Holm-significant improvement

For the synthetic difference between an official-final total of at least seven and an end-of-regulation total of at least seven, an expanding empirical joint-frequency forecast had lower Brier and log loss than the product of the two marginal frequencies, but **neither comparison met the preregistered Holm-adjusted 0.05 threshold**. The 95% intervals below are ordinary, unadjusted game-bootstrap intervals; their exclusion of zero does not override the multiplicity-adjusted decision.

| Metric | Independent product | Empirical joint | Joint − product | 95% game-bootstrap CI | Holm p |
|---|---:|---:|---:|---|---:|
| Brier | 0.066234 | 0.065673 | −0.000561 | [−0.001100, −0.000029] | 0.0560 |
| Log loss | 0.261006 | 0.255457 | −0.005550 | [−0.010487, −0.000681] | 0.0560 |

The wedge occurred in **154 of 2,180 games (7.06%)**, compared with average forecasts of **4.66%** for the product and **7.16%** for the joint model. The sample covers 868 games in 2020–21 and 1,312 in 2021–22; 2018–19 and 2019–20 initialize history. Earlier evaluation dates update the forecast, but results from the same date do not. No candidate forecasts fell in the 70–90% range. The historical seasons were already exposed, so forecasts are out of fit in time, not from a blind prospective holdout.

The comparison uses a deliberately simple independence baseline: a game reaching overtime and its final total are structurally related, including through score parity. These averages say nothing about a specific game's price. Shootout scores in the source contain a nominal winner increment; the study subtracts it to reconstruct the tied regulation score. This is a **synthetic official-score calculation**, not an authenticated settlement rule for a particular market. Five thousand game-resampling draws do not separately account for dates, teams, training-history uncertainty, source revisions or the wider adaptive search.

## Custody and verification

The [protocol](PREREG.md) and [planned ledger record](../../codex_manager/look_ledger/NHL_R27877_TOTAL_WEDGE_LOOK.jsonl) were committed as `1e5724371` before scoring; the [scorer](study.py) and synthetic tests were committed as `53a323f43` before the single attempt. Three tests passed for regulation reconstruction, same-day isolation and loss/multiplicity arithmetic. The scorer verified the archived source hash, 125 team-season responses, R27876's two-club consistency and season-coverage checks, and post-regulation score parity. It recorded the [results](results.json) and [scored look](../../codex_manager/look_ledger/NHL_R27877_TOTAL_WEDGE_SCORED.jsonl): this is the **second scored look on the overlapping historical sample**, and the first identified look in this distinct total-wedge family. Unindexed prior work cannot be ruled out. Do not rerun this attempt.

No matched Kalshi asks, fees, depth, fills or authenticated contract settlement are available. Market log loss, ask ROI and executable 750x/1000x joint EV are unavailable; no priced paper ticket or new paper hit was produced, and nothing is promoted or wired live. At gross payouts of 750x and 1000x, fair break-even win probabilities before costs are 0.1333% and 0.1000%, respectively; this study does not establish either ticket's economics. [SCOREBOARD_ENTRY.md](SCOREBOARD_ENTRY.md) records the result without staging unrelated changes to the shared scoreboard.

The as-of A1/A3/A4 coefficient preregistration remains formally unfit and unscored under its unchanged 30-slate and coverage gates; this neither waives nor retires it. No fwd_dec3 gate, sealed outcome, live database, real-bet file, placement code or protected process was accessed; no bet or order was placed. Broad regrading of settled legs was not performed in this one-item round. Free disk was approximately 5.6 GiB, below the 25 GiB trigger, but this round made no bulky derived files to compress. No files were deleted.
