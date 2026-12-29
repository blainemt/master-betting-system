# Round 27855 — WNBA rest differential and home spread

## Head-coach review

R27854's joint-scoring adjustment did not pass its improvement gate. The persistent weakness is that small changes against unpriced, exposed historical baselines do not demonstrate a market edge. Prior rounds have also recycled samples and relied on unauthenticated timing. The next drill is an independently captured and settled market comparison. The [preregistration](PREREG.md) lists five candidate directions and selects one rest-differential equation. A substantive individual review of every prior report remains unfinished.

## Walk-forward result

Adding capped calendar-day rest difference **did not improve** forecasts of the synthetic home −3.5-point outcome. The evaluation contained **519 games**: 239 in 2024 and 280 in 2025. Each day's model was refit on earlier eligible dates only, and earlier evaluation dates could update later forecasts. Both models used each team's preceding up-to-ten-game signed margin; the candidate added the difference in capped rest. The schedule is a proxy for fatigue, not a measure of player workload. The result is retrospective and the 2024–25 games have been researched before.

| Metric | No-rest baseline | Rest candidate | Candidate − baseline | 95% game-cluster CI | Holm p |
|---|---:|---:|---:|---|---:|
| Brier | 0.215989 | 0.216395 | +0.000406 | [+0.000057, +0.000762] | 0.0504 |
| Log loss | 0.623668 | 0.624481 | +0.000813 | [+0.000003, +0.001653] | 0.0524 |

Lower is better. The unadjusted percentile intervals are from 5,000 whole-game resamples; the two comparison p-values are Holm-adjusted. Neither result passes the 5% adjusted criterion, even though both unadjusted intervals exclude zero. The model mean was **46.77%** versus **47.98%** observed. The selected 70–90% band had **73 games**, mean forecast **77.51%** and observed **83.56%**; it is descriptive, selected and too small to justify a calibration adjustment. The last pre-date fitted rest coefficient was **−0.01389 log-odds per day of capped rest advantage**; it is a changing regularized model parameter, not an independently estimated causal effect or a significance result.

Repeated teams and dates, source revisions, refit uncertainty, and the wider adaptive search are not separately captured by the intervals. The inputs are retrospective archives, not certified as known at the time. The synthetic spread has no authenticated matching Kalshi ask, fees, settlement mapping, displayed size or fills. Market log loss, paper ROI and an executable edge are therefore unavailable. No model is promoted or wired live.

## Custody, verification and scoreboard

The [protocol](PREREG.md), [source hashes](inputs.sha256) and [planned look](../../codex_manager/look_ledger/WNBA_R27855_REST_SPREAD_LOOK.jsonl) were committed as `6471001c2` before scoring. The [implementation](study.py) and [two synthetic tests](test_study.py) were committed as `ff3634c95`; both tests passed, covering prediction-time score isolation, signed margins and the rest cap. [Results](results.json) and the [scored ledger entry](../../codex_manager/look_ledger/WNBA_R27855_REST_SPREAD_SCORED.jsonl) record the single run. This is the third overlapping broad 2024–25 WNBA match-sample look, after the invalid-cohort R27841 and R27854; the sample is **closed**, including subsets. The rest family is the first identified look, subject to unindexed prior work and the family cap. Do not rerun this sample.

The A1/A3/A4 as-of coefficient preregistration remains unfit and unscored under its original 30-slate and coverage gates; this report does not waive or retire them. No fwd_dec3 gate check, sealed outcome, live database, real-bet data, protected process or placement code was accessed. No bets, orders or tickets were placed. Free disk was about 20 GiB, below the 25 GB trigger; this round created no bulky derived files to compress and deleted nothing.

The [scoreboard entry](SCOREBOARD_ENTRY.md) records this model-only comparison. The shared scoreboard had unrelated pre-existing edits, so only the separate entry is included in this commit. There were no priced 750x+ tickets, verified fills or new paper hits; joint EV is unknown. Gross fair break-even before costs is 0.1333% at 750x and 0.1000% at 1000x. A comprehensive regrade of settled legs was not performed in this single-item round.
