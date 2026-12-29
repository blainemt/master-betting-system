# Round 27844 — away scoring form versus season mean

## Head-coach review

R27843 aborted before scoring because its frozen source contract failed; R27842's dispersion comparison lost to its baseline and did not have prices. Churning through exposed historical ideas without market evidence does not prove an edge. Individual substantive critiques of every preceding round remain incomplete. This round's [preregistration](PREREG.md) lists five directions and selects B-FORM-01: recent scoring form versus a season average.

## Result: last five worse

In **661 English Premier League matches** (331 in 2023–24, 330 in 2024–25), an away team's probability of scoring at least once was calculated from its goals per match using `1 − exp(−mean)`. The candidate mean used its last five league games; the baseline used all its earlier games in the same season. Both required five earlier games, and matches on the same UTC date could not affect one another. Both include a team's home and away scoring history. They do not control for opponent, venue, lineup or an actual market forecast.

| Metric | Season-mean baseline | Last-five candidate | Candidate − baseline | 95% match-bootstrap CI | Holm-adjusted p |
|---|---:|---:|---:|---|---:|
| Brier | 0.186298 | 0.198178 | +0.011880 | [0.004775, 0.019183] | 0.0040 |
| Log loss | 0.562691 | 0.606982 | +0.044291 | [0.019092, 0.073864] | 0.0040 |

Lower is better. Both adjusted comparisons indicate **worse**, not improved, performance for the candidate. Baseline mean probability was 75.68%, candidate mean 74.85%, observed rate 75.95%. The candidate's descriptive 70–90% band held 327 games, mean forecast 81.54%, observed 74.92%; this is not an independent calibration test. The 5,000-draw intervals resample matches and are unadjusted; they do not account for dependence from repeated teams, dates, provider revisions or broader adaptive research.

Both full evaluation seasons passed the registered 380-match, 20-team and ordered-pair schedule checks. The evaluation is chronological but **historically exposed**, including overlapping matches from R27842; the seasons are not a blind holdout. Provider revisions and pregame publication times are unauthenticated. Neither authentic Kalshi asks nor fees, size, settlement mapping or fills were joined, so market log loss, paper ROI and executable edge are unavailable. No model promotion or live wiring.

## Custody and follow-through

The [preregistration](PREREG.md) and [planned look](../../codex_manager/look_ledger/EPL_R27844_LOOK.jsonl) were committed as `bd7e3abc0` before scoring. The three existing source archive hashes were checked; the 760 eligible matches passed schedule integrity before the forecast subset was formed. [Results](results.json) retain the hashes and [scored ledger entry](../../codex_manager/look_ledger/EPL_R27844_SCORED.jsonl) counts this conservatively as the **second look** on the overlapping R27842 sample. The [runner](study.py) refuses to rescore once its result or closure record exists. Three scoped synthetic tests passed for same-day isolation, season resets, last-five arithmetic and incomplete schedules; pytest emitted only a cache-permission warning.

The live-clock comparison, NHL v2/v3 and player-line curve were previously reported in R27761, R27760 and alt-line R74. The as-of A1/A3/A4 preregistration remains formally unfit and unscored under its existing 30-slate and coverage gates; no gate was waived and no preregistration retired. This round did not check the fwd_dec3 gate, open sealed outcomes, read a live database or real-bet file, touch placement code or protected processes, or place a bet or order.

The [separate scoreboard entry](SCOREBOARD_ENTRY.md) records the unpriced result. The shared scoreboard had pre-existing unrelated edits, so its appended entry remains unstaged. No priced 750x+ paper ticket, verified fill, joint EV or new paper hit was produced; the gross fair break-even probabilities are 0.1333% for 750x and 0.1000% for 1000x before costs. This one-item round did not regrade all legs. Free space was below 25 GiB; this round created no bulky derived files eligible for compression, and no files were deleted.
