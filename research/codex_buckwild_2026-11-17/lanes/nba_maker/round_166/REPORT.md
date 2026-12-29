# Head coach: pooled caps still do not beat the incumbent

R165 improved raw tail forecasts but lost to the ask and engine on only three exposed dates. R1241's sport-specific cap extended that work to nine dates but did not beat the incumbent. This round penalizes sport caps toward a pooled cap; it too scores slightly worse than the ask and engine. **NOT_GO for promotion.** Repeatedly fitting this archive supplies no new independent legs or proof of a price edge.

The [protocol](PREREG.md) was committed as `f6be8a7e8` before fitting. For each Nov 19–27 date it fits a pooled incumbent ceiling on earlier Nov 6–27 player-prop grades, then fits each sport ceiling with the fixed penalty `50 × (sport cap − pooled cap)²`. Caps apply only when original raw p is above 90%; otherwise the incumbent is retained. Dates, model family and outcomes are **exposed**, not an untouched or prospective holdout. Game date alone does not establish that grades were available before later quote times. Current engine parameters are applied retrospectively. Its `MODEL_CAP=0.95` treats high raw p as missing and uses ask fallback in applicable cells, not a universal ceiling. An additional cap can alter fallback outputs, create a boundary jump and violate ladder order.

| Raw p >90%: 731 sides, 608 wins, 9 dates | Mean p | Hit minus p | Brier | Log loss |
|---|---:|---:|---:|---:|
| Raw | 93.52% | −10.35 pp | .15492 | .68481 |
| Partially pooled cap | 80.53% | +2.64 pp | .12459 | .41122 |
| Recorded ask | 82.03% | +1.14 pp | .12445 | .41116 |
| Current engine | 82.51% | +0.66 pp | .12418 | .40970 |
| Pooled incumbent cap | 81.06% | +2.11 pp | .12445 | .41091 |

Candidate minus ask log loss is **+.000055**, 95% event-proxy bootstrap interval **[−.00808, +.00685]**, two-sided p **.9948**. Candidate minus incumbent is **+.00151 [−.00678, +.00900]**, p **.6776**. BH q is **.9948** for each of the two predeclared comparisons; this local correction excludes the many earlier variants. There are 124 ticker-derived event-day proxies, not independently verified games. The intervals resample fixed forecasts, omit fitting and prior-search uncertainty, and there are only nine dates. Positive differences favor the benchmark. Scores use .001/.999 probability clipping.

| Original raw-p control | Wins / sides | Raw / incumbent / ask Brier | Raw / incumbent / ask log loss | Hypothetical net / cost |
|---|---:|---:|---:|---:|
| 70–<80% | 2,294 / 3,061 | .18643 / .17996 / .17976 | .55937 / .54224 / .54174 | −$65.60 / $2,359.60 |
| 80–90% inclusive | 2,384 / 2,913 | .14917 / .14483 / .14478 | .47619 / .46251 / .46247 | −$71.78 / $2,455.78 |
| Combined 70–90% | 4,678 / 5,974 | raw .16826 / ask .16271 | raw .51881 / ask .50309 | −$137.38 / $4,815.38 |

The candidate equals the incumbent on controls. Combined hit rate was **78.31%** versus raw mean **79.69%**. The original 103/1,012 warning was not reconstructed; it is not established as a player-only sample.

| Sport, high-tail player props | Wins / sides | Candidate / ask Brier | Candidate / ask log loss | Hypothetical net / cost |
|---|---:|---:|---:|---:|
| NBA | 230 / 300 | .15137 / .15062 | .47726 / .47542 | −$13.14 / $243.14 |
| NFL | 214 / 256 | .13608 / .13547 | .44320 / .44074 | +$4.02 / $209.98 |
| NHL | 164 / 175 | .06186 / .06345 | .25121 / .25774 | +$8.22 / $155.78 |

At one hypothetical contract per fixed high-tail side, recorded asks plus rounded 7% quadratic fee proxy cost **$608.90**, yielding **−$0.90 (−0.15%)**, event-proxy 95% ROI interval **[−4.64%, +4.14%]**. At ask +1 cent, cost is **$616.02**, net **−$8.02 (−1.30%)**, interval **[−5.75%, +2.73%]**. Altering forecasts does not alter the fixed cohort's return.

The prespecified fee-hurdle screen selects **108 sides / 61 event proxies**, 99 wins: hypothetical **+$6.37 on $92.63 (6.88%)**, fixed-prediction event-proxy 95% ROI interval **[+1.10%, +11.86%]**; at +1 cent, **+$5.33 on $93.67 (5.69%)**, interval **[+0.09%, +10.75%]**. This screen is exposed, correlated, and follows extensive searches of the same games; its interval is descriptive and is not corrected for selection or search. Quote chronology, executable size, settlement terms, actual fills, and event identity are unauthenticated. It is not a proven edge or a forward test. [Results](results.json) include market splits, per-date fits and source hashes.

The Dec 2 ESPN group-50 scoreboard at about **9:10 AM PT** had **zero finals and three in-progress games**; the freeze awaits eligible finals and its original identity, contract and seal gates. R803 is formally **WAITING** for its existing Dec 18 noon PT minimum and all finality, venue-rule and overlapping-seal gates; it was not opened, scored or retired. Earlier rounds [1209](../../../round_1209/REPORT.md), [1210](../../../round_1210/REPORT.md) and [1211](../../../round_1211/REPORT.md) scored rest, streak and coaching proxies on 12 exposed sides from three later games; [playbook R164](../../playbook_claims/round_164/REPORT.md) also tested rest and team-form coefficients on 130 exposed alt-total sides across four games, losing to the ask. None is an authenticated forward holdout or a direct coaching effect. No distinct qualifying fresh holdout was identified for a new item-3 score in this round.

[score.py](score.py) reproduces the analysis; [verify.py](verify.py) independently checks all nine pooled and sport grid fits using scalar loss, source-hash agreement with R1241, tail scores, selection, and cost arithmetic. Verification passed but does not authenticate timestamps or fills. The broad individual critique of every previous report and full settled-leg reconciliation remain incomplete. No maker-fill simulation or real execution occurred. Next drill: score the first eligible Dec 2 frozen college finals after the original gates; otherwise seek genuinely new, timestamped data rather than treating another refit as fresh evidence.

Parlay readiness: **0 new independent forward legs, 0 new 750x+ paper tickets, 0 authenticated maker payouts, 0 proven positive-EV tickets and 0 new hits**. Gross break-even joint chance is **0.1333% at 750x** and **0.1000% at 1000x** before costs. Actual fill haircut and calibrated joint probability remain unknown. Paper only; no bets, orders, RFQs, tickets, protected-service edits or pushes.
