# Round 144 — exploratory NBA points + rebounds + assists coefficients

## Head-coach review

Round 143's tiny field-goal interaction gain was measured on exposed historical games without prices. It was not evidence of an executable edge. This drill tested a distinct composite player target with the same strict separation between historical prediction and any future market claim.

## NEEDS_FORWARD_DATA — form and opponent proxy improve a simple baseline

The **exploratory, exposed, unpriced** 2004–05 NBA monthly walk-forward scored **39,870 manufactured 15+ and 30+ points + rebounds + assists events across 1,018 games**. Each complementary YES/NO event is counted once, so this is not an analysis of selected sides. Candidate minus baseline loss is shown below; negative favors the candidate. Intervals are paired 95% game-cluster bootstrap intervals; p-values are Holm-adjusted across eight prespecified term-by-score comparisons, including unavailable coaching. Intervals themselves are pointwise, not multiplicity-adjusted.

| Feature | Log-loss difference [95% CI]; Holm p | Brier difference [95% CI]; Holm p |
|---|---:|---:|
| Back-to-back | +0.0000494 [−0.0000339, +0.0001353]; 0.7661 | +0.0000282 [−0.0000016, +0.0000596]; 0.3178 |
| Recent composite form | −0.0002670 [−0.0003171, −0.0002178]; 0.0040 | −0.0000858 [−0.0001028, −0.0000688]; 0.0040 |
| Opponent composite allowed | −0.0003556 [−0.0005499, −0.0001539]; 0.0040 | −0.0002086 [−0.0002833, −0.0001359]; 0.0040 |
| Coaching | Unavailable: verified dated assignments absent | Unavailable |

Form and opponent-allowed met the preregistered improvement criterion for both scores; back-to-back did not. Baseline log loss / Brier were 0.368379 / 0.114607; form scored 0.368112 / 0.114521 and opponent allowed scored 0.368023 / 0.114398. Final-fold ridge coefficients on the log-odds scale, with conditional training-game bootstrap 95% intervals, were −0.0211 [−0.0763, +0.0317] for back-to-back, +0.1692 [+0.1415, +0.2016] per unit of the defined log form feature, and +0.0915 [+0.0551, +0.1233] per 25 opponent composite units allowed, before feature clipping. Each coefficient interval had 200 successful refits. These are associations, not causal effects or percentage-point changes.

The archive contained 24,915 valid recorded appearances from 1,228 mapped games before history and evaluation eligibility. The December–April forecasts use only earlier-month training and a two-day lag on historical results. The baseline is a simple prior-appearance normal model; improvement over it says nothing about beating the existing production model or market. The opponent proxy combines pace, points, rebounds, assists, incomplete box scores and availability; recorded team games do not authenticate schedule completeness. Historical receipt and revision timestamps are unavailable; lagging is not proof of data availability. Forecasts condition on player appearance and do not model DNPs, listing or settlement. Score intervals condition on fitted forecasts and omit refitting, repeated-player, team and date dependence, and the wider adaptive search. The sample has already been exposed in earlier rounds and cannot serve as an independent validation.

No authenticated contemporaneous asks, fills or compatible settlement rules were supplied. Market log loss, fee-adjusted ROI, one-cent stress and 750x+ ticket EV are unknown. No ticket was built or graded, no coefficient was promoted or wired, and no market edge is claimed. The next meaningful step is independently timestamped, price-matched prospective validation against a stronger frozen baseline, after the applicable gates and within family caps.

## Custody and verification

The [original preregistration](PREREG.md) was committed as `e19d841ce` and its planned look registered. Source schema metadata showed that its `total_rebounds` column does not exist; that plan was **aborted unscored** as required. Before reading outcome values, the [separate corrected preregistration](PREREG_CORRECTED.md), changing only the source field to `rebounds`, was committed as `8ca8e551f` and registered. The [scorer](study.py), [five synthetic tests](test_study.py), and local planned/abort records were committed as `6cf1c1d6a` before the one scoring run. The [results](results.json) preserve source hashes, folds, estimates and intervals. The [look records](LOOK_RECORDS.jsonl) also record the completed look and closures.

This is the third and final conservative overlapping look on the 2004–05 games after rounds 142–143; the overlapping sample is closed. The three tested composite target families have one scored look each; coaching remains unscored. Family caps apply across all windows and seasons; future work also must respect sample closures. The shared ledger already includes other lanes' uncommitted records; this round appended its own records without committing their changes.
