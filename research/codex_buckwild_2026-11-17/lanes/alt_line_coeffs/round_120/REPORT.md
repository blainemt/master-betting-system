# Round 120 — NBA fatigue × recent scoring form

## Head-coach review

Round 119 found that recent form improved a simple unpriced baseline, but it did not prove an edge against a market. This drill asks whether fatigue changes that form signal, using a comparator that already includes both main effects. It does not.

## NOT_GO — interaction did not improve either score

The exposed 2023–24 historical appearance sample produced **39,136 manufactured 10+ and 20+ point events from 958 games**, evaluated in five monthly folds from December 2023 through April 2024. November supplied initial training. Each month was fit on previous games with the registered two-calendar-day boundary. This is the second identified look on the R119 sample and the second identified look for this interaction family, not an independent holdout.

The full model adds the back-to-back × EWM3 form term to the fitted main effects. Differences are full minus main effects; negative favors the interaction. Intervals are unadjusted 95% paired whole-game bootstrap intervals; p-values are Holm-adjusted across the two registered comparisons.

| Metric | Main effects | With interaction | Difference [95% game CI] | Holm p |
|---|---:|---:|---:|---:|
| Log loss | 0.39081379 | 0.39081430 | +0.00000051 [−0.00000110, +0.00000216] | 0.8394 |
| Brier | 0.12423292 | 0.12423314 | +0.00000023 [−0.00000035, +0.00000078] | 0.8394 |

The unchanged baseline scored **0.39110161** log loss and **0.12434411** Brier. The last-fold interaction coefficient was **+0.01054** on the logit scale, with 95% training-game-bootstrap interval **[−0.00439, +0.02616]** from 200 successful refits. It is a ridge-shrunk conditional association, not a causal effect. Individual fold estimates and sample counts appear in [results.json](results.json).

## Limits and next drill

The source is retrospective and exposed; it cannot authenticate pregame receipt, later corrections, available lineups, or real contract thresholds. Back-to-back comes from recorded team appearances, and the scores condition on a player appearing. YES and NO are complementary outcomes and are counted once, not as independent observations. Game-cluster intervals condition on the fitted forecasts and do not fully account for repeated players, teams, dates, fit uncertainty or broader adaptive research. There are no matched Kalshi asks, fees, fills, or settlement terms, so price stress, market log loss, paper ROI and 750x+ ticket EV are unavailable. No ticket was constructed or graded and no model was promoted or wired live.

Next, seek timestamped, independently priced forward evidence rather than interpret this null as an economic result. Respect all sample and family caps and sealed gates.

The [preregistration](PREREG.md) was committed as `8cc01bd24`; the shared exploratory planned look was registered before reading the selected historical outcomes. The [scorer](study.py), [synthetic checks](test_study.py) and local planned record were committed as `06b09e0be` before the single score. Three synthetic checks passed for date boundaries, previous-day and target isolation, fitting, complementarity and Holm arithmetic. The [local look records](LOOK_RECORDS.jsonl) also preserve the planned and scored shared-ledger entries; unrelated shared-ledger edits were left intact. No forward gate, sealed cohort, live database, real-bet file, placement code, or protected process was accessed. There is no new market scoreboard result.
