# Head coach: the tail still has to beat the market

Round 163's continuous shrink could not push a high forecast below 90% and lost to the ask. Subsequent pooled caps, isotonic fits, sport-dependent ask blends and human-factor proxies reused the same exposed evidence. This round tests a different sport-partially-pooled **raw-probability cap**, not a new independent set of picks. **NOT_GO for promotion:** the capped forecast improves on raw but loses to the recorded ask and current engine; its paper screen also loses money. Do not change the model.

The [protocol](PREREG.md) was committed as `ce3d16965` before this fit and score. Nov 21–24 fitted caps of **79.45% NBA, 82.88% NFL and 91.26% NHL**, shrinking each sport's observed hit rate toward the pooled training rate of 83.46% using 40 fixed pseudo-observations. Training had **381 sides, 318 wins, 53 ticker-derived event-day keys and four dates**. This is distinct from historical-trends R163's sport-dependent *ask blend*. It leaves p ≤90% untouched, so a downward discontinuity can arise at 90%; it is not a coherent ladder calibration. The engine's existing `MODEL_CAP=0.95` instead treats high raw forecasts as missing in applicable cells and falls back to ask.

Nov 25–27 is chronologically later but its results have already been examined extensively. It is **exposed**, not an untouched or independent holdout. These are the very same observations scored in R1208 and other lanes; add **zero** independent legs.

| Later raw band | Sides / event-day keys / dates | Hits | Mean raw / candidate / ask | Brier raw / candidate / ask / current engine | Log loss raw / candidate / ask / current engine |
|---|---:|---:|---|---|---|
| >90% | 215 / 47 / 3 | 178 | 92.78% / 84.05% / 84.35% | .15792 / .13688 / .11959 / .11910 | 1.07519 / .43624 / .39573 / .39269 |
| 70–<80% | 1,175 / 49 / 3 | 877 | 75.10% / 75.10% / 76.17% | .18821 / .18821 / .17887 / .17925 | .56343 / .56343 / .53942 / .54021 |
| 80–90% inclusive | 1,097 / 49 / 3 | 915 | 84.51% / 84.51% / 83.39% | .13856 / .13856 / .13238 / .13264 | .45024 / .45024 / .43126 / .43182 |

Combined 70–90%: **1,792/2,272**, 78.87% hit versus raw/candidate **79.65%** and ask **79.66%**; Brier raw/candidate .16424 versus ask .15642, log loss .50878 versus .48719. Calibration alone does not establish an edge. Raw p=1 was clipped to 1−10⁻⁶ only for finite log loss; a few extreme misses can dominate its score. The incumbent uses current parameters retrospectively, not an authenticated historical production forecast.

For the high band candidate-minus-ask log loss is **+0.04050**, proxy-game bootstrap 95% interval **[−0.02008, +0.11095]**; date bootstrap **[−0.01131, +0.09859]** uses just three dates. Candidate hit minus p is **−1.26 percentage points**, proxy-game interval **[−9.20, +6.23] pp**. The two-sided game-key sign-flip p and local BY q are **0.3926** for the one preregistered primary comparison (m=1). Sign symmetry, unverified game keys, fixed fitted coefficients, extensive prior searching and only three dates make these exploratory; q does not account for earlier tests and the interval does not prove calibration or a trading edge.

| High-tail player props | Sides / wins | Candidate / ask log loss | Candidate / ask Brier | Hypothetical ask + fee net / cost |
|---|---:|---:|---:|---:|
| NBA | 100 / 77 | .54106 / .43214 | .17770 / .13596 | −$6.12 / $83.12 |
| NFL | 42 / 32 | .56328 / .57162 | .18588 / .18772 | −$3.70 / $35.70 |
| NHL | 73 / 69 | .21956 / .24467 | .05278 / .05796 | +$3.93 / $65.07 |

The [results](results.json) contain player-market breakdowns and all bands. The sport results are small, correlated and selected after extensive previous examination; no sport-specific edge is established. Multiple sides and rungs share outcomes, and ticker-derived event keys are not authenticated physical-game IDs.

The fixed high-band population costs **$183.89** at recorded asks plus the rounded per-contract 7% fee proxy and hypothetically loses **$5.89 (−3.20%)**. The prespecified candidate screen selects **92 sides / 30 proxy event keys**, with **74 wins**, costing **$74.82** and losing **$0.82 (−1.10%)**; the game-key 95% interval for net per contract is **[−$0.0871, +$0.0690]**. At ask +1¢ (capped at 99¢) and recalculated fee, the same screen costs **$75.72** and loses **$1.72 (−2.27%)**. These are hypothetical prices, not verified fills or realized P&L. Original quote time, size, contract settlement and event identity were not independently authenticated.

## Coaching, fatigue and hot streaks

The requested third priority was already scored in [R1209](../../../round_1209/REPORT.md), [R1210](../../../round_1210/REPORT.md), and [R1211](../../../round_1211/REPORT.md). Their later-date analyses reused **12 sides in three games**, with seven wins; their rest, threshold-streak and fourth-down decision proxies all had higher log loss than the ask. These are exposed, very small proxy tests—not an authentic independent forward holdout, a causal coaching test, or evidence that these factors can never matter.

A second [protocol](PREREG_HUMAN.md), committed as `43442773e` before fitting, jointly estimates prior rest and prior team-winning-form coefficients on the distinct NFL alt-total population already used in NBA microstructure R163. It trains on **165 sides, 5 games and 2 dates**, and scores **130 sides, 4 games and 3 dates**, with **59 hits**. Both periods are exposed; these are repeated rungs, not 130 independent events. The fitted signed log-odds coefficients are **+0.668 for rest** and **−1.635 for team form**, conditional on each other and the fitted intercept. They are team-level proxies, not measured fatigue or a player hot hand, and coaching was not available in this dataset.

| Exposed NFL alt totals | Mean p | Hit minus p | Brier | Log loss |
|---|---:|---:|---:|---:|
| Raw model | 49.70% | −4.32 pp | .25184 | .69684 |
| Intercept-only control | 49.76% | −4.38 pp | .26266 | .71852 |
| Joint rest/form | 49.40% | −4.01 pp | .22580 | .63547 |
| Recorded ask | 45.24% | +0.15 pp | .19445 | .58229 |

Joint minus control log loss is **−0.08306**, game-cluster interval **[−0.41412, +0.24411]**, two-sided bootstrap p and local BY q **0.684** (m=1). Joint minus ask is **+0.05318 [−0.31689, +0.27261]**. Four game clusters, an exposed sample and previous searching make these descriptive, not a replicable result; the middle 70–90% band has **zero sides**. On the fixed later sides, one hypothetical contract at ask plus rounded fee loses **$2.05 on $61.05 (−3.36%)**; at +1¢ it loses **$3.36 on $62.36 (−5.39%)**. Actual fills and original quote/feature custody remain unverified. The same sides were already scored in NBA microstructure R163; do not add them as new independent observations. [Results](human_results.json), [scorer](score_human.py), and [independent score-equation check](verify_human.py) document the calculation. No model or coefficient was promoted.

R803 is formally **WAITING** for its existing Dec 18 noon Pacific minimum and applicable finality, venue-rule and overlapping-seal gates; it was not opened or retired. The Dec 2 college freeze awaits final games after the scheduled 8:00 AM Pacific first tip, and must also satisfy its own identity and seal gates. The manager's separate 103-pick/1,012-pick example was not reconstructed from these reused sides. The next useful work is scoring eligible newly settled, seal-disjoint forecasts at authentic native asks.

Parlay readiness: **0 new independent forward legs, 0 new 750x+ paper constructions, 0 authenticated maker payouts, 0 proven positive-EV tickets and 0 new hits**. Gross break-even is 0.1333% at 750x and 0.1000% at 1000x before costs; daily ticket totals, calibrated joint and fill haircut remain unknown.

Reproduce with `python3 -B` on [score.py](score.py); [verify.py](verify.py) independently checks training caps, high-band counts, Brier/log loss, middle-band wins, screen selection and fee/stress costs. Input and parameter hashes are recorded in results. Verification does not establish custody, execution or correct venue settlement. The requested comprehensive individual critique of every prior research report was not completed. Paper only; no bets, orders, RFQs, tickets, protected-service edits or push.
