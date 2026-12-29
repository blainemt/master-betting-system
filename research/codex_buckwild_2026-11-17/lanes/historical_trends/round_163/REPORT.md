# Head coach: stop treating repeated dates as new progress

Round 162 waited for college finals and missed an already-scoreable calibration task. Since then, R1208 and other lanes scored a pooled cap, a pooled market shrink, and thin human-factor proxies. Their results do not establish an edge. This round tests a different, regularized sport-specific shrink on the same exposed dates. It improves on the raw and pooled forecasts, but still loses to the recorded ask and incumbent. **NOT_GO for promotion; fresh forward data are needed.**

## Exposed chronological comparison

The [protocol](PREREG.md) was committed as `3e4da4612` before this fit. It uses previously studied paper-trial prop sides: November 21–24 for fitting, November 25–27 for scoring. The later dates are **exposed**, not an untouched holdout or new forward evidence. Training has 381 high-tail sides, 53 ticker-derived event-day keys and four dates. The fitted raw-model weight in a linear blend with the same-side ask is **0.226 pooled**, and **0.220 NBA / 0.190 NFL / 0.487 NHL** with the preregistered penalty toward that pooled value. Weight 0 means the ask and 1 the raw model. The different values are estimates, not validated sport effects.

| Nov 25–27, raw p >90% | Mean p | Brier | Log loss | Hit − p |
|---|---:|---:|---:|---:|
| Raw model | 92.78% | .15792 | .72179 | −9.98 pp |
| Pooled shrink | 86.25% | .12395 | .40513 | −3.46 pp |
| Sport-adaptive shrink | 86.54% | .12317 | .40181 | −3.75 pp |
| Recorded ask | 84.35% | .11959 | .39573 | −1.56 pp |
| Existing engine | 84.98% | .11910 | .39269 | −2.19 pp |

The test contains **215 sides, 178 hits, 47 proxy event-days and three dates**. Candidate minus ask log loss is **+0.00608**, game-cluster 95% interval **[−0.00762, +0.02381]**; plus means worse. Against pooled it is **−0.00332 [−0.00543, −0.00125]**, and against incumbent **+0.00912 [−0.00264, +0.02607]**. The single prespecified primary two-sided game-cluster bootstrap test gives **p = q_BH = q_BY = 0.5856**, m=1. These are descriptive: prior exposure, repeated model searches and imperfect event keys prevent a discovery claim. The candidate's game-cluster interval for hit minus p is **[−9.99, +2.43] percentage points**. Date intervals in [results.json](results.json) use just three dates and are unstable. Raw p=1 is clipped at .999 for finite log loss, explaining differences from R1208's clipping at .999999.

The unchanged 70–<80% band had **877/1,175** hits, model/ask mean p **75.10%/76.17%**, Brier **.18821/.17887**, log loss **.56343/.53942** and model hit−p **−0.46 pp**. The unchanged 80–90% inclusive band had **915/1,097** hits, mean p **84.51%/83.39%**, Brier **.13856/.13238**, log loss **.45024/.43126**, model hit−p **−1.11 pp**. Both have 49 proxy event-days and three dates. The engine's band log losses were .54021 and .43182. The candidate switches at 90% and can jump at the boundary; market anchoring also does not guarantee monotonicity across a ladder. It is not fit for deployment as written.

| High-tail sport | Sides / hits | Raw / candidate / ask log loss | Hypothetical net / cost |
|---|---:|---:|---:|
| NBA props | 100 / 77 | 1.12736 / .45485 / .43214 | −$6.12 / $83.12 |
| NFL props | 42 / 32 | .63591 / .57575 / .57162 | −$3.70 / $35.70 |
| NHL player points | 73 / 69 | .21562 / .22909 / .24467 | +$3.93 / $65.07 |

Market-level counts, scores and costs are in [results.json](results.json); groups are small and descriptive. The fixed high-tail population costs **$183.89** and loses **$5.89** (−3.20%) when buying one hypothetical contract per side at recorded ask with the rounded-up 7% fee proxy. A one-cent ask stress costs **$185.97** and loses **$7.97** (−4.29%). The predeclared candidate-above-ask-plus-unrounded-fee screen selects **158 sides / 129 wins** and loses **$3.39 on $132.39** (−2.56%), or **$4.90 on $133.90** (−3.66%) at +1c. These are hypothetical accounting, not verified fills or realized profit; a fixed population's return cannot improve just by recalibrating probabilities.

## Limits and next drill

Recorded asks, depth, exact settlement rules and original forecast custody were not independently authenticated; ticker-derived event-day is a proxy, and players and strikes within games remain dependent. Results overlap R1208 and NFL props 163 and **must not be added as independent evidence**. The player-line sample here is not asserted to be the separate 103-leg motivating sample. No unexposed model cohort or economic edge was discovered.

R1209–R1211 already scored exposed proxies for rest, hot streak and coaching on just three later games; they all lost to the ask and are not a forward holdout or a causal measurement of those factors. A real forward test needs timestamped features, authenticated contracts and prices, distinct games and a preregistered, seal-disjoint holdout. The December 2 college freeze awaits verified finals after its first scheduled 8:00 AM Pacific tip and must meet its own identity, venue-rule and seal gates. No embargoed cohort was processed.

[score.py](score.py) reproduces the candidate and [verify.py](verify.py) independently solves the continuous fit and reconciles scores, counts and fee arithmetic; both passed. The requested individual critique of every previous report remains incomplete; sealed material was not opened. **Parlay readiness:** zero new independent forward legs, 750x+ tickets, authenticated maker payouts, proven positive-EV tickets or new hits. A 750x/1000x gross payout needs a joint hit probability above 0.1333%/0.1000% before costs; no new joint calibration or fill haircut is established. Paper only; no orders, RFQs, tickets, protected-service changes or push.
