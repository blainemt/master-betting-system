# Round 132 — college team-total fatigue × form interaction

## Head-coach review

Round 131's opponent scoring proxy beat a weak historical baseline, but its data were exposed and had no executable prices. Its separate fatigue and form coefficient families are closed. This round tested a distinct interaction with both main effects already present in the comparator; it found no evidence of a useful gain and cannot establish a betting edge.

## NOT_GO — no detectable improvement

In this **exploratory, exposed and unpriced** 2020–21 college sample, the back-to-back-by-recent-scoring-form interaction did not improve either proper score after Holm correction. Monthly expanding walk-forward folds in January–March 2021 scored **10,932 manufactured 65+ and 80+ team-total events across 2,801 games**. December supplied training; prior dates were separated by the registered two-calendar-day boundary. Each YES and NO pair is an exact complement and counts once. Negative differences favor the interaction. Intervals are paired 95% whole-game bootstrap intervals; p-values are Holm-adjusted across the two metrics.

| Metric | Main effects | With interaction | Difference [95% game CI] | Holm p |
|---|---:|---:|---:|---:|
| Log loss | 0.56788893 | 0.56788898 | +0.000000050 [−0.000001329, +0.000001408] | 1.000 |
| Brier | 0.19052334 | 0.19052344 | +0.000000106 [−0.000000448, +0.000000637] | 1.000 |

The final-fold interaction coefficient was **+0.00549** on the log-odds scale per unit of the product feature, with a training-game bootstrap 95% interval **[−0.00652, +0.01753]** (200 successful refits). Its meaning depends on the feature's scale and does not establish causality. See [results.json](results.json) for each fold's coefficients and counts.

The same historical sample was used in R131: this is its **second** scored look and the interaction family's **second** identified scored look across all windows, not an independent confirmation. R116 was the first interaction-family look. The result is not proof of zero effect. Scores and intervals condition on the fitted predictions; they do not capture all fit uncertainty, repeated teams, shared dates, data revisions, or the wider adaptive search. The historical back-to-back indicator does not establish travel, actual fatigue or contemporaneous data receipt. Thresholds were manufactured; no matched Kalshi asks, contract availability, fee-adjusted prices, fills or payouts were available. Market comparison, +1-cent stress, paper ROI and 750x+ ticket economics are therefore unknown. No model change was promoted or wired.

## Custody and next drill

The [preregistration](PREREG.md) was committed as `7535d7542` and its planned look registered before this score. The [scorer](study.py) and [six synthetic checks](test_study.py) were committed as `162075ce9` before scoring. [Look records](LOOK_RECORDS.jsonl) preserve planned and scored registrations. The source SHA-256 matches R131. A future drill must respect both the remaining family and sample caps, avoid all closed and sealed cohorts, and seek authenticated, priced prospective evidence before any betting or deployment claim.
