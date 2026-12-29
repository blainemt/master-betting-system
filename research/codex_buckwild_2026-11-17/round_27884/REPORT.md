# Round 27884 — venue and halftime comeback

## Head-coach review

R27883 showed that halftime deficit size improves a pooled comeback baseline that ignores the score; the absence of timed executable prices leaves its betting value unknown. Across prior rounds, repeated exposed history, weak baselines, overlapping samples and missing price custody have not demonstrated an executable edge. Individual substantive critiques of every prior report remain unfinished. Five possible drills and the chosen B-MAT-07 venue equation are in the [preregistration](PREREG.md).

## Result: no reliable improvement

For a team trailing at halftime in Italy's top league, the candidate adds whether the trailing side is home or away to the R27883 deficit-aware forecast. The candidate shrinks each venue-and-deficit group's previous recovery rate to its deficit-group baseline; recovery means drawing or winning at full time. All matches on the same date are forecast before that date's results update the history. The 2021–23 seasons initialize the model and the evaluation covers 2023–25; earlier evaluation dates update later predictions.

| Metric | Deficit baseline | Venue candidate | Candidate − baseline | 95% game-bootstrap CI | Holm p |
|---|---:|---:|---:|---|---:|
| Brier | 0.198193 | 0.197521 | −0.000672 | [−0.002651, +0.001460] | 1.000 |
| Log loss | 0.576484 | 0.575515 | −0.000969 | [−0.007390, +0.006605] | 1.000 |

Lower is better. Neither prespecified comparison meets the improvement criterion. There were **432 games**, 223 and 209 in the respective evaluation seasons; **134 recovered**. The candidate averaged **28.81%**, versus **31.02%** observed. Home trailing teams recovered in 71/200 games and away trailing teams in 63/232; these unadjusted counts are descriptive, not an independent venue effect. No candidate forecasts fell in the 70–90% band.

This is the **third and final scored look** on the registered sample and the broad soccer halftime comeback family. R27882 and R27883 examined the same games; the choice of venue followed those exposed results. Walk-forward predictions are out of fit by date but are not a blind prospective holdout. The 5,000 game-bootstrap percentile intervals are unadjusted; Holm covers the two declared tests. They do not account separately for shared teams, dates, estimation-history uncertainty, provider revisions or the wider adaptive search. Ten fixtures in 2024–25 lacked finals and were excluded under the fixed protocol. Historical halftime data lack authenticated receipt times.

No authenticated Kalshi asks, settlement mapping, fees, depth or fills were joined. Market log loss, ask-based ROI, fill-adjusted ticket EV and executable edge remain unknown. No model is promoted or wired live.

## Custody and checks

The [protocol](PREREG.md), [input hashes](inputs.sha256) and [planned look](../../codex_manager/look_ledger/SOCCER_R27884_VENUE_LOOK.jsonl) were committed as `49c053713` before the score. The [runner](study.py) and [synthetic tests](test_study.py) were committed as `d13fda32e`; three tests passed for the formula and same-day isolation, identical forecast scoring and schedule rejection. The [results](results.json) and [scored look](../../codex_manager/look_ledger/SOCCER_R27884_VENUE_SCORED.jsonl) record this single attempt. The existing as-of A1/A3/A4 protocol remains formally unfit and unscored under its original 30-slate and coverage gates; this round did not check, waive or retire it. No sealed outcomes, live databases, real-bet data, placement code or protected processes were accessed, and no bets or orders placed.

The [scoreboard entry](SCOREBOARD_ENTRY.md) records the model-only comparison. No priced 750x+ paper ticket, fill-adjusted joint probability or paper hit was produced. Fair gross break-even before costs is 0.1333% at 750x and 0.1000% at 1000x; this test does not establish either probability. This single-item round did not broadly regrade settled legs. Free disk was about 22 GiB, below the 25 GB trigger; this round produced no bulky derived files eligible for compression, and no files were deleted or other processes' files altered.
