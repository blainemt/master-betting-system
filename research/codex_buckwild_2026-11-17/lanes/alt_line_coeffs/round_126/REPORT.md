# Round 126 — NBA assists fatigue × recent form

## Head-coach review

Round 125 found small gains for individual factors against a simple, unpriced assists baseline. It did not show that fatigue changes how recent form should be used, nor did it establish a betting edge. This round tested that interaction against a comparator already including both main effects.

## NOT_GO — no detectable improvement

On **36,388 manufactured 2+ and 5+ assist threshold events in 913 games**, adding the interaction did not improve either proper score after Holm correction. Predictions were generated in five monthly walk-forward folds from December 2021 through April 2022; earlier games trained each fold, with a two-calendar-day boundary. YES and NO are complementary sides of the same event and are counted once. Negative differences favor the interaction.

| Metric | Main effects | With interaction | Difference [95% game-cluster CI] | Holm p |
|---|---:|---:|---:|---:|
| Log loss | 0.41998972 | 0.41998921 | −0.00000051 [−0.00000208, +0.00000108] | 1.000 |
| Brier | 0.13663715 | 0.13663717 | +0.00000002 [−0.00000061, +0.00000066] | 1.000 |

The last-fold interaction coefficient was **+0.00571** on the logit scale; its conditional training-game bootstrap 95% interval was **[−0.00940, +0.01729]** across 200 successful refits. It is a ridge-shrunk association, not a causal effect or direct percentage-point change. The original no-factor baseline had log loss 0.42059176 and Brier 0.13686234; the main-effects comparator already accounts for the two individual effects. Full fold counts and coefficients are in [results.json](results.json).

## Limits and next drill

The 2021–22 data and sample are exposed. Manufactured thresholds, recorded appearances, historical team appearance as a back-to-back proxy and an unauthenticated retrospective source do not establish pregame eligibility, lineup, corrected score receipt, actual contract rules or executable prices. Intervals condition on fitted forecasts and do not cover all fitting, repeated-player, team or date dependence, or the wider adaptive search. The result does not establish a market advantage.

No matched asks, fills or settlement rules were available: model-versus-market loss, fees, +1-cent stress, paper ROI, selected-leg calibration and 750x+ ticket EV are unknown. No ticket was built or graded, and no model was promoted or wired. Next seek a separately eligible, timestamped, priced cohort against a stronger baseline, subject to its original gates and look caps. This is the second look on the overlapping assists sample and first identified look of this interaction family; changing windows does not reset either cap.

The [preregistration](PREREG.md) was committed as `365a983cd`, then the planned look was added to the shared ledger before the run. The [scorer](study.py) and [synthetic tests](test_study.py) were committed as `fffe449de` before the single run; all three tests passed. Both [look records](LOOK_RECORDS.jsonl) are present in the shared ledger and locally. The shared ledger already carried other work, so the append remains in its working tree without committing unrelated changes. No sealed cohort, forward gate, as-of fit, live database, real-bet file, placement code, or protected process was accessed.
