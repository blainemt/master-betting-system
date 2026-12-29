# Head coach: another fit on the same outcomes is not a breakthrough

R1235's event-sampled shrink lost to the ask and incumbent. This round's partially pooled sport fit gets a slightly lower loss than the ask on the same repeatedly examined games, but it does not clearly beat the current engine and trails the earlier separate-sport fit. The drill is useful only as an exposed comparison, not as a new edge. **No model or policy is promoted.**

The [protocol](PREREG.md) was committed as `ca334e51d` before fitting. For each November 19–27 test date, it fits sport-specific incumbent-to-ask weights, penalizing their deviations from a shared weight, on earlier November 6–27 player-prop grades with original model p >90%. All dates, grades and the model family are **exposed**. Earlier game dates do not establish that results were available before the historical quotes. This is not a new prospective or untouched held-out result. The current engine is applied retrospectively; `MODEL_CAP=0.95` means fallback to ask for applicable model cells, not a universal probability ceiling.

| Original p >90%; 731 sides / 608 wins / 124 event proxies / 9 dates | Mean p | Hit minus p | Brier | Log loss |
|---|---:|---:|---:|---:|
| Raw model | 93.52% | −10.35 pp | .15492 | .68481 |
| Recorded ask | 82.03% | +1.14 pp | .12445 | .41116 |
| Current engine | 82.51% | +0.66 pp | .12418 | .40970 |
| Partially pooled shrink | 82.20% | +0.98 pp | .12408 | .40954 |
| R1230 separate-sport shrink | 82.23% | +0.94 pp | .12399 | .40913 |

Shrink minus ask log loss is **−.00162**, with a 95% ticker-derived event-day proxy interval **[−.00257, −.00095]**; versus incumbent **−.00016 [−.00166, +.00125]**. The corresponding date intervals are **[−.00309, −.00045]** and **[−.00114, +.00094]**. Shrink minus the separate-sport fit is **+.00041**, proxy interval **[+.00018, +.00074]**. Negative favors this round's fit. These fixed-prediction bootstrap intervals omit fitting and repeated-search uncertainty, cover nine dates and use unverified game proxies; they do not establish a significant generalizable edge. Candidate forecasts equaled the ask for all NBA and NFL test sides and differed from it in NHL, concentrating the aggregate difference in one sport.

| Player props above 90% | Sides / wins | Candidate / ask Brier | Candidate / ask log loss | Fixed-side hypothetical net / cost |
|---|---:|---:|---:|---:|
| NBA | 300 / 230 | .15062 / .15062 | .47542 / .47542 | −$13.14 / $243.14 |
| NFL | 256 / 214 | .13547 / .13547 | .44074 / .44074 | +$4.02 / $209.98 |
| NHL | 175 / 164 | .06192 / .06345 | .25098 / .25774 | +$8.22 / $155.78 |

| Original p control | Sides / wins | Raw / ask Brier | Raw / ask log loss | Fixed-side hypothetical net / cost |
|---|---:|---:|---:|---:|
| 70–<80% | 3,061 / 2,294 | .18643 / .17976 | .55937 / .54174 | −$65.60 / $2,359.60 |
| 80–90%, inclusive | 2,913 / 2,384 | .14917 / .14478 | .47619 / .46247 | −$71.78 / $2,455.78 |
| Combined 70–90% | 5,974 / 4,678 | .16826 / .16271 | .51881 / .50309 | −$137.38 / $4,815.38 |

The candidate leaves the incumbent unchanged in those control bands. Buying one hypothetical contract per fixed high-tail side at recorded ask plus the rounded 7% quadratic fee proxy costs **$608.90**, pays $608 and nets **−$0.90 (−0.15%)**. At ask +1 cent with the fee recomputed it nets **−$8.02 / $616.02 (−1.30%)**. Forecast changes alone cannot change fixed-side returns. Quote timing, depth, fee applicability, settlement and fills were not independently authenticated; the sums are not realized P&L. Sport, prop-market, date fits, source hashes and uncertainty are in [results.json](results.json).

[Independent verification](verification.json) reconstructs the inputs, fits the same constrained objective with a different optimizer, reconciles the R1230 benchmark, checks score and control counts, losses and paper costs, and finds maximum weight difference **8.4×10⁻⁶**. Four earlier source dates were missing; all nine test-date files existed. Reproduce with `python3 -B research/codex_buckwild_2026-11-17/round_1236/score.py` and `python3 -B research/codex_buckwild_2026-11-17/round_1236/verify.py`. The verifier does not establish historical custody or execution.

The next requested coefficient step remains unproven. R1209–1211 already scored fatigue, streak and coaching proxies on **12 exposed NFL player-prop sides from three games**, all worse than ask; they are not an authenticated forward alt-game-line holdout. This round did not rerun those outcomes or establish a separate eligible forward set. R803 is formally **WAITING**, not scored or retired, under its existing December 18 noon PT, complete finality, native settlement and applicable overlapping-seal gates. The December 2 college freeze began at 8:00 AM PT and still needs completed games, independent identity, actual-start, settlement and applicable seal checks. No protected cohort was accessed.

Parlay readiness: **0 new independent forward legs, 0 new 750x+ paper tickets, 0 verified maker payouts, 0 proven positive-EV tickets and 0 new hits** in this round. A 750x or 1000x gross payout requires joint win probability above **0.1333% or 0.1000%**, respectively, before costs. Calibrated joint probability, actual fill haircut and full-day ticket totals remain unknown. Disk availability fell to approximately **14 GiB**; this round created only small files and has no bulky derived artifacts of its own to compress. Individual substantive critique of every prior report and complete settled-leg regrading were not completed. Paper only; no bets, orders, RFQs, protected-service changes or push.
