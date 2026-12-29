# Round 27852 — soccer joint-score equation

## Head-coach review

R27851's distribution comparison did not pass its Holm threshold and had no prices. The run of exposed historical tests has not demonstrated a market edge, and changing targets does not create independent evidence. This round tested one fixed dependence equation; five candidates and the selection are in the [preregistration](PREREG.md). Individual substantive reviews of all earlier rounds remain unfinished.

## Result

The fixed positive-dependence correction did **not** improve the independent baseline. It predicts the probability that both EPL teams score at least twice, using each team's last up-to-ten earlier matches to estimate its marginal. The candidate adds a fixed 0.5 Farlie-Gumbel-Morgenstern dependence term. Matches dated less than two UTC days before the target are excluded from its history; earlier evaluation-season games can update later predictions. These seasons are previously exposed, so this is a chronological historical test, not a blind holdout.

The evaluation included **736 matches**: 366 in 2021–22 and 370 in 2022–23; 24 of 760 matches lacked the required histories. The independent baseline averaged **17.81%**, the candidate **20.14%**, and the event occurred **14.54%**. The candidate's inclusive 70–90% band had no observations.

| Metric | Independent baseline | Dependence candidate | Candidate − baseline | 95% match-cluster CI | Holm p |
|---|---:|---:|---:|---|---:|
| Brier | 0.130809 | 0.133490 | +0.002681 | [+0.001412, +0.003942] | 0.000800 |
| Log loss | 0.438957 | 0.443291 | +0.004333 | [−0.000577, +0.009032] | 0.0778 |

Lower is better. The Brier comparison favors the baseline after the two-test Holm adjustment; the log-loss difference does not survive. Both forecasts overpredict the observed rate, so the assumed positive correction further increases existing overprediction. This comparison does not identify the true dependence or rule out other models. Intervals are unadjusted percentiles from 5,000 whole-match resamples; they do not separately account for repeated teams, shared dates, history estimation, source revisions or the much larger adaptive search. Both models omit opponent, venue, lineup and injury information. No authenticated exact-side Kalshi asks, fees, depth, fills or settlement terms were joined; market loss, paper ROI and executable edge are unknown. No promotion or live wiring.

## Custody and verification

The [protocol](PREREG.md), source manifest and [planned ledger entry](../../codex_manager/look_ledger/EPL_R27852_JOINT_LOOK.jsonl) were committed as `ecc99f319` before scoring. The [implementation](study.py) and [synthetic tests](test_study.py) were committed as `7084ec6d6`; three tests passed for the fixed equation, history boundary, same-day isolation, scoring and duplicate rejection. Source hashes, parser hash, registration and strict season-completeness checks passed before the single score, with hashes rechecked afterward. The [results](results.json) and [scored ledger entry](../../codex_manager/look_ledger/EPL_R27852_JOINT_SCORED.jsonl) count this conservatively as the second broad soccer score-dependence family look and second overlapping 2021–23 match-cohort look. Earlier unindexed research remains possible; changing windows does not reset the cap.

The as-of A1/A3/A4 coefficient protocol remains unfit and unscored under its original coverage and 30-slate gates. Earlier work on clock, NHL and player-line reliability is documented in R27761 and the Dec 9 clock build, R27760, and alt-line lane R74. No fwd_dec3 gate check, sealed outcomes, live database, real-bet files, placement code or protected processes were accessed; no orders or bets were placed. Disk free space was below 25 GB; this round generated no bulky files eligible for compression and deleted nothing.

## Scoreboard and parlay readiness

The [scoreboard entry](SCOREBOARD_ENTRY.md) records the model-only results. No priced 750x+ paper ticket, fill-adjusted joint probability, paper ROI or new hit was produced. Fair gross break-even is 0.1333% at 750x and 0.1000% at 1000x before costs; this study does not establish an edge. A comprehensive regrade of settled legs and individual review of all prior rounds were not performed in this single-item round.
