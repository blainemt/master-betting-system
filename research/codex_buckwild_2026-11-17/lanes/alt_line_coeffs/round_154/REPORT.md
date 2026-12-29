# Round 154 — exploratory field-goal-attempt coefficients

## Head-coach review

Round 153 found no surviving interaction and could not observe selected sides. This round tests a distinct volume target, but another exposed box-score exercise does not establish an edge at an actual ask. The next real drill is independent point-in-time, price-matched validation, subject to the frozen gates and family caps.

## Exploratory result — form and opponent proxy survive the prespecified score test

Monthly walk-forward evaluation of **exposed, unpriced, manufactured** 5+ and 10+ NBA player field-goal-attempt events scored 37,244 binary events across 952 games, December 2002–April 2003. Complementary YES and NO forecasts are one event, not independent observations or observed side selection. Candidate-minus-baseline changes below are averaged over events; negative favors the candidate. Intervals are pointwise 95% paired game-cluster bootstrap intervals. P-values are Holm-adjusted across all eight planned feature-by-metric tests, with unavailable coaching assigned p=1.

| Term | Log-loss change [95% CI]; Holm p | Brier change [95% CI]; Holm p |
|---|---:|---:|
| Back-to-back proxy | +0.000017 [−0.000077, +0.000105]; 1.000 | −0.000014 [−0.000045, +0.000018]; 1.000 |
| Recent attempt form | −0.000404 [−0.000474, −0.000335]; 0.0040 | −0.000120 [−0.000143, −0.000099]; 0.0040 |
| Opponent attempts allowed | −0.000985 [−0.001353, −0.000630]; 0.0040 | −0.000280 [−0.000405, −0.000151]; 0.0040 |
| Coaching identity | Unavailable | Unavailable |

Form and opponent volume each satisfy the preregistered rule of improving both scores at Holm p < 0.05; fatigue does not. The baseline log loss was 0.416217 and Brier 0.129190. The last-fold log-odds coefficient for form was +0.2053, with a conditional 95% training-game bootstrap interval [+0.1727, +0.2364]; opponent volume was +0.2248 [+0.1717, +0.2802] per ten attempts above the centering point before clipping; fatigue was −0.0150 [−0.0688, +0.0366]. Each coefficient interval used 200 successful refits. These coefficients are associations and not causal effects or percentage-point changes. Bootstrap resolution and adjustment set the reported minimum Holm p to approximately 0.004.

The archive had 23,939 valid appearances in 1,189 eligible games before prior-history requirements and monthly evaluation. The two-calendar-day outcome lag limits obvious leakage but historical receipt and revision times were not authenticated. The B2B term is inferred from recorded appearances, and opponent volume also reflects pace, personnel and incomplete boxes. The baseline is a simple Poisson model, not production probabilities or a market benchmark. Forecasts condition on appearing; listings, DNP and settlement rules are unknown. Score intervals condition on the fitted predictions and omit retraining uncertainty, repeated players/teams/dates and the broader adaptive search. This old season and related data were previously exposed; these findings are hypotheses for independent validation, not proof of prospective performance.

No authenticated asks, fills or contract terms were available, so market log loss, calibration of selected legs, fee-adjusted ROI, one-cent stress and 750x+ ticket economics are unknown. No ticket was built or graded. No feature was promoted or wired. Overall verdict: **NEEDS_FORWARD_DATA** for economic use; the two historical terms pass only this exploratory scoring criterion.

## Custody and verification

The [preregistration](PREREG.md) was committed as `bc0c0a4fc`, then the planned look was appended to the shared ledger before outcome access. The [scorer](study.py), [synthetic tests](test_study.py), and planned record were committed as `f03d34b11` before the single scoring run. All five synthetic tests passed. [Results](results.json), the selected archive, and [look records](LOOK_RECORDS.jsonl) preserve hashes and the scored entry. This is the first identified look in each scored field-goal-attempt family and on these manufactured threshold events; unindexed overlaps cannot be excluded. The shared ledger contains other lanes' changes, so only this round's planned and scored entries were appended, without committing other lanes' files. No forward gate, sealed cohort, live database, real-bet data, protected process, or placement code was accessed.
