# Round 143 — exploratory NBA field-goal-makes interactions

## Head-coach review

Round 142 showed recent form improved a weak, unpriced baseline, but it could not show a market edge. This drill tested whether two interactions add predictive value beyond their own main effects. The same historical sample was already exposed, so any gain requires independent prospective validation.

## NEEDS_FORWARD_DATA — tiny fatigue-by-form improvement, no priced evidence

The **exploratory, exposed, unpriced** 2004–05 NBA monthly walk-forward scored 39,870 manufactured 3+ and 7+ field-goal-makes events from 1,018 games in five held-month folds. YES and NO are complements and count once per event. The result is conditional on a player appearing; it is not a selected-contract analysis. Deltas are interaction model minus its two-main-effect comparator, so negative is better. Intervals are 95% paired game-cluster bootstrap intervals, with Holm adjustment across four preregistered interaction-by-score comparisons.

| Interaction | Log-loss difference [95% CI]; Holm p | Brier difference [95% CI]; Holm p |
|---|---:|---:|
| Back-to-back × recent form | −0.00000959 [−0.00001669, −0.00000242]; 0.0400 | −0.00000287 [−0.00000513, −0.00000072]; 0.0400 |
| Opponent context × baseline-favored orientation | +0.00014741 [+0.00002532, +0.00026675]; 0.0400 | +0.00003266 [−0.00001218, +0.00008059]; 0.1729 |

The fatigue interaction met the prespecified two-score improvement criterion, but its absolute gain was tiny. Its comparator log loss / Brier were 0.43859293 / 0.13828555, versus 0.43858334 / 0.13828269 with the interaction. Its final-fold interaction coefficient was +0.03189 on the log-odds scale, conditional training-game-bootstrap 95% interval [+0.00831, +0.05473], with 200 successful refits. The matchup interaction did not improve either metric and worsened log loss after Holm adjustment; its comparator scored 0.43292519 / 0.13771200 and its interaction scored 0.43307259 / 0.13774466. Its final-fold coefficient was +0.02671 [−0.01528, +0.06301], 200 refits. Coefficients are ridge-shrunk associations, not causal effects or direct percentage-point changes.

Baseline-favorite orientation is a function of the original baseline probability, not a separate YES-versus-NO trading decision. The Poisson baseline is simple, and opponent makes allowed mixes defense, pace, player availability and box completeness. The two-day lag cannot authenticate historical record availability or revisions. The game-cluster intervals condition on fitted forecasts and omit refitting uncertainty, repeated-player/team/date dependence and the wider adaptive search. These limitations, together with exposed sample reuse, make the nominal significance exploratory.

The archive had 24,915 valid player appearances in 1,228 mapped games before history and evaluation eligibility. This is the **second scored look** on the R142 sample and the first identified look for each interaction family; changing seasons would not reset family or sample caps. Unindexed overlap cannot be ruled out.

No authenticated contemporaneous Kalshi asks, fills or compatible settlement terms were available. Market log loss, selected-leg calibration, fee-adjusted ROI, one-cent price stress, and 750x+ ticket EV are unknown. No paper ticket was built or graded, and no coefficient was promoted or wired. The next useful test needs an independent, timestamped and price-matched prospective sample against a stronger baseline, within existing gates and look caps.

## Custody and verification

The [preregistration](PREREG.md) was committed as `aa4208096` before scoring and the planned exploratory look appended to the shared ledger. The [scorer](study.py), [synthetic tests](test_study.py), and planned record were committed as `94a372325` before the one scoring run; all four tests passed. The [results](results.json) and [look records](LOOK_RECORDS.jsonl) retain source and result hashes, folds, uncertainty and ledger custody. The shared ledger has unrelated uncommitted records; this round appended its planned and scored records without committing other lanes' changes.
