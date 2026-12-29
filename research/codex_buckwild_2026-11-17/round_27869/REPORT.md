# Round 27869 — Bundesliga margin residual distribution

## Head-coach review

R27868 improved a joint forecast against a weak independence comparator. That was a mathematical consistency drill, not proof of a market edge. Across the prior work, recycled samples, status-only rounds, weak controls and missing executable prices have repeatedly obscured whether anything would win. Individual substantive critiques of every preceding round remain unfinished. The [preregistration](PREREG.md) records five candidate drills and selects the idea bank's empirical margin residual equation.

## Result

A trailing empirical residual distribution **did not improve** the synthetic home −1.5-goal forecast against a normal residual distribution. The chronological evaluation included **592 matches**: 296 in each of 2023–24 and 2024–25. Each source season passed the complete 306-match, 18-team ordered double round-robin check; the other 10 matches in each evaluation season lacked the required team history. Histories and residuals use strictly earlier dates, with earlier evaluation-season matches updating later forecasts. The two earlier seasons initialize history. These are retrospective seasons held out from the fixed equation, not an independently sealed prospective cohort; the archive may have been exposed.

| Metric | Normal baseline | Empirical candidate | Candidate − baseline | 95% match-cluster CI | Holm p |
|---|---:|---:|---:|---|---:|
| Brier | 0.176164 | 0.177672 | +0.001508 | [−0.000253, +0.003327] | 0.2072 |
| Log loss | 0.531321 | 0.534579 | +0.003258 | [−0.001885, +0.008605] | 0.2310 |

Lower is better. Neither comparison met the registered improvement rule. The normal model averaged **22.04%**, the empirical model **20.51%**, and **152/592 (25.68%)** home teams won by at least two. There were no candidate forecasts in the 70–90% band. The bootstrap resamples whole matches but does not separately account for shared teams, dates, fitted-history uncertainty, provider revisions or the large adaptive research program. Holm adjustment covers this round's two comparisons, not all historical research. Failure here does not establish that discrete margin models cannot work.

The threshold is synthetic. There are no authenticated pregame Kalshi asks, fees, depth, fills or contract settlement terms, so market log loss, ROI and executable EV are unavailable. No model is promoted or wired live.

## Custody and scoreboard

The [protocol](PREREG.md) and [planned look](../../codex_manager/look_ledger/SOCCER_R27869_MARGIN_LOOK.jsonl) were committed as `8082afc7b` before opening the four source bodies; the [scorer](study.py) and two passing synthetic tests were committed as `bee683881` before the one analysis. They check same-date isolation and scoring arithmetic; source integrity and hashes were checked in the scorer. The [results](results.json) list source hashes and the [scored ledger record](../../codex_manager/look_ledger/SOCCER_R27869_MARGIN_SCORED.jsonl) registers this first identified family and sample look. R27867's distinct Bundesliga half/full protocol aborted before source or scoring and remains aborted. Source files are archived beside the report. The shared scoreboard has extensive unrelated working changes; this round's entry is also preserved separately as [SCOREBOARD_ENTRY.md](SCOREBOARD_ENTRY.md).

No priced 750x+ ticket, verified fill or paper hit was produced; joint ticket probability and paper ROI are unavailable. Before costs, fair gross break-even is 0.1333% at 750x and 0.1000% at 1000x; this test establishes no ticket economics. This single-item round did not regrade all settled legs.

The as-of A1/A3/A4 coefficient protocol remains formally unfit and unscored under its existing 30-slate and coverage gates, which this report does not waive or retire. No fwd_dec3 gate, sealed outcomes, live database, real-bet data, placement code or protected process was accessed, and no bet or order was placed. Free disk was below 25 GiB; this round produced no bulky derived output to compress and deleted nothing.
