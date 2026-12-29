# Round 27845 — EPL home scoring form decay

## Head-coach review

R27844's last-five model lost to a season average, and its historical comparison had no executable prices. R27843 stopped correctly before scoring because its frozen initialization-season slug was wrong; its abort was not evidence about the equation. The broader sequence of exposed, unpriced historical tests has not demonstrated an edge. Individual substantive critiques of every previous report remain unfinished. Six candidate drills are listed in the [preregistration](PREREG.md); this round tests just one, backlog B-FORM-01.

## Result: decay was worse

For 745 EPL matches in 2019–20 and 2020–21, the forecast target was the home team scoring at least twice. A Poisson model used the team's prior 5–10 matches, strictly before the current UTC date. The baseline weighted them equally; the candidate used a two-match half-life. Prior matches from either venue were included, and earlier evaluation matches could update later predictions. No opponent or venue adjustment was applied. The two evaluation seasons are chronological holdouts for the fixed equation, but their records are public, historically exposed and not a blind forward sample.

| Metric | Equal-weight baseline | Decay candidate | Candidate − baseline | 95% match-bootstrap CI | Holm-adjusted p |
|---|---:|---:|---:|---|---:|
| Brier | 0.231829 | 0.243237 | +0.011409 | [0.003823, 0.018843] | 0.0046 |
| Log loss | 0.660719 | 0.696068 | +0.035349 | [0.015272, 0.055469] | 0.0016 |

Lower is better: **the candidate was worse on both comparisons**, which pass the two-metric Holm test in the direction against the candidate. The sample comprises 371 matches in the first season and 374 in the second. The baseline and candidate averaged 37.81% and 37.00%, respectively, versus 40.81% observed. In the candidate's selected 70–90% band, 52 matches averaged 76.65% forecast versus 59.62% observed; this is descriptive, dependent and too small to establish a general haircut.

The 5,000-draw intervals resample whole matches and are unadjusted. They do not separately capture repeated teams, shared dates, provider revisions or the larger adaptive search. Historical receipt and correction times were not authenticated. No timestamp-matched Kalshi asks, fees, size, fills or settlement mapping were joined, so market log loss, ask-based paper ROI and executable value are unknown. **No promotion or live wiring.**

## Custody and follow-through

The [preregistration](PREREG.md) and [planned look](../../codex_manager/look_ledger/EPL_R27845_LOOK.jsonl) were committed as `4124cc823` before scoring. R27843's [abort](../../codex_manager/look_ledger/EPL_R27843_ABORT.jsonl) had counted zero scored looks; this is the first scored look for the same registered family and sample. The new protocol explicitly accepts the provider's initialization-season slug while retaining strict full-season checks. All four existing archive hashes matched, and each of the three seasons had 380 matches, 20 teams and a complete home/away schedule. [Results](results.json), the [runner](study.py) and the [scored look](../../codex_manager/look_ledger/EPL_R27845_SCORED.jsonl) preserve the evidence. Three synthetic tests passed for the equation and weighting, same-day isolation and schedule rejection. The runner refused a second score.

The existing as-of A1/A3/A4 coefficient protocol remains **unfit and unscored** under its unchanged 30-distinct-slate and input-coverage gates; this report does not waive or retire it. The prior clock, NHL v2/v3 and player-line curve work is recorded in R27761, R27760 and alt-line R74. This round did not check the fwd_dec3 gate, read sealed outcomes, access a live database or real-bet file, change placement code or protected processes, or place bets or orders.

The [scoreboard entry](SCOREBOARD_ENTRY.md) records the unpriced result; the shared scoreboard already had unrelated edits, so the appended entry is not staged. No priced 750x+ paper ticket, verified fill, joint EV or new paper hit was produced. Fair gross pre-fee break-even is 0.1333% at 750x and 0.1000% at 1000x. Broad regrading was not performed in this single-item round. Free disk fell to about 6.8 GiB, below the 25 GB trigger; the four input archives were already compressed and this round produced no bulky eligible derived files. No files were deleted.
