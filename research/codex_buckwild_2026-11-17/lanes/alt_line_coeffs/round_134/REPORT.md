# Round 134 — NBA made-threes coefficients

## Head-coach review

Round 133 found no reliable improvement from a college matchup interaction and closed its sample. It had no prices, so it could not establish a betting edge. This round tested a different target, NBA made threes, using a new older sample and separately registered coefficient families.

## NEEDS_FORWARD_DATA — three exploratory signals, no market evidence

An **exposed, unpriced, retrospective** 2018–19 study used expanding monthly fits to forecast manufactured 1+ and 3+ made-threes events in December 2018 through April 2019. The sample consists of recorded player appearances, so it conditions on playing and does not model nonappearance. YES and NO are complements and count once. The baseline is a simple normal approximation fitted from up to ten previous appearances, with a conservative two-date lag; it is not the production model or a market forecast.

All three available individual terms improved **both** scores relative to that baseline after Holm adjustment across eight planned comparisons. Negative differences favor the term. These are 95% paired game-cluster bootstrap intervals; Holm-adjusted p-values are two-sided. Each row's comparison uses the same events for both scores in that row.

| Term | Events / games | Log-loss difference [95% CI] | Brier difference [95% CI] | Holm p, both |
|---|---:|---:|---:|---:|
| Back-to-back | 36,782 / 903 | −0.001456 [−0.002014, −0.000906] | −0.000730 [−0.000952, −0.000523] | 0.003998 |
| Recent form | 36,782 / 903 | −0.000128 [−0.000177, −0.000079] | −0.000054 [−0.000074, −0.000034] | 0.003998 |
| Opponent threes allowed | 36,690 / 901 | −0.001757 [−0.002419, −0.001062] | −0.000754 [−0.001012, −0.000499] | 0.003998 |

Baseline log loss / Brier were 0.460405 / 0.149734 for back-to-back and form, and 0.460242 / 0.149671 for matchup. Baseline scores differ because some matchup histories are missing. The final-fold ridge coefficients, on the log-odds scale, were −0.2705 for back-to-back (conditional training-game 95% CI [−0.3150, −0.2254]), +0.1204 per unit of recent-form feature ([+0.0788, +0.1562]), and +0.2992 per five opponent made threes allowed per game ([+0.2482, +0.3566]); each interval uses 200 successful training-game refits. As a scale example only, the back-to-back coefficient changes a baseline probability of 50% to about 43.3%. None of these estimates is a causal fatigue, form or defensive effect. Coaching was unavailable because no dated historical identity source was authenticated; both coaching test slots remained in the Holm family with p=1.

These improvements are against a deliberately simple and potentially miscalibrated baseline, not against the production model, a matched Kalshi ask or another strong count model. The manufactured thresholds are not authenticated contracts; no contemporaneous quote, fill, settlement rule or fee is available. No market log loss, paper ROI, +1-cent price stress, individual-leg economic edge or 750x+ ticket value can be calculated. No ticket was built or graded, and nothing was promoted or wired.

The whole-game intervals condition on fitted predictions and do not capture all training uncertainty, player/team/date dependence, previous adaptive searches or source revisions. Prior box scores have no authenticated historical receipt times; opponent totals can include pace, opponent quality and incomplete boxes. The archive also omits real-time lineup and shot-quality context. These findings are leads, not proof of repeatability or profitability.

## Custody and next drill

The [preregistration](PREREG.md) was committed as `60ee6d089`; its planned exploratory look was registered before obtaining outcomes. The [scorer](study.py) and four synthetic checks in [test_study.py](test_study.py) were committed as `fbf583224` before the one scoring run; all four checks passed. The [results](results.json), [source hashes](source.json), and [look records](LOOK_RECORDS.jsonl) retain the sample, fold and registration details. The archive's regular season contained 1,231 valid games; five scored months cover up to 903 games. The shared ledger already contained unrelated changes, so this round appended its planned and scored records without committing others' work.

Next, test whether these associations survive a separately timed, price-matched prospective sample and a stronger count-model comparator, subject to look-family limits and existing seals. Do not reuse this exposed history as independent confirmation.
