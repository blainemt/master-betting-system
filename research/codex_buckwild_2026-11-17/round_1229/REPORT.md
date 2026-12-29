# Head coach: stop calling the same archive progress

R1228 waited after a long series of exposed tail fits. R1227's taper lost to the ask and incumbent, and the recurring weakness is that the same settled outcomes are being searched repeatedly. This round tests a different operational fit, but it lands exactly on the existing market benchmark: **no new independent evidence and no promotion**. Confidence is **high in the checked arithmetic, low in generalization**.

For each November 19–27 test date, fit a pooled weight on the existing engine's deviation from the recorded ask using only earlier November 6–27 player-prop grades: `ask + w × (incumbent − ask)`, with `w` constrained to [0,1]. The [protocol](PREREG.md) was written before this fit, but both are committed together, so Git alone does not establish the timing. Every training fit chose **w = 0**: the tested forecast equals the ask on every raw-p >90% side. This extends R1221's raw-to-ask fit using the current engine's market-specific outputs; it produces no new market benchmark score. Current engine parameters are applied retrospectively. Its `MODEL_CAP=0.95` treats the raw model as missing and falls back to ask in applicable cells; the engine was not changed.

| Raw p >90%, exposed Nov 19–27 | Mean p | Hit minus p | Brier | Log loss |
|---|---:|---:|---:|---:|
| Raw | 93.52% | −10.35 pp | .15492 | .68481 |
| Candidate and recorded ask, identical | 82.03% | +1.14 pp | .12445 | .41116 |
| Current engine | 82.51% | +0.66 pp | .12418 | .40970 |

There are **731 sides, 608 hits, 124 ticker-derived event-day proxies and nine dates**. Candidate-minus-incumbent log loss is **+.00146**, proxy-cluster percentile interval **[−.00023, +.00317]**; date-cluster interval **[+.00010, +.00303]**. Positive favors the incumbent. Candidate-minus-ask is exactly zero by construction. These intervals condition on fitted predictions, omit repeated search and fitting uncertainty, use unverified game proxies, and have only nine dates. Prior grades' availability at the historical quote time has not been established. These are **exposed chronological comparisons**, not a genuine untouched OOS test.

| Raw-p band | Sides / hits | Raw / incumbent / ask log loss | Hypothetical net / cost at ask + fee |
|---|---:|---|---:|
| 70–<80% | 3,061 / 2,294 | .55937 / .54224 / .54174 | −$65.60 / $2,359.60 |
| 80–90% | 2,913 / 2,384 | .47619 / .46251 / .46247 | −$71.78 / $2,455.78 |
| Combined 70–90% | 5,974 / 4,678 | .51881 / .50337 / .50309 | −$137.38 / $4,815.38 |

The candidate leaves the incumbent unchanged in these control bands. Above 90%, one hypothetical contract per fixed side at recorded ask plus the per-contract rounded 7% quadratic fee proxy costs **$608.90**, returns $608 and nets **−$0.90 (−0.15%)**. Ask +1 cent capped at 99 cents and recomputed fee gives **−$8.02 / $616.02 (−1.30%)**. Prices, timing, depth, game identity, settlement and fills were not independently authenticated. Forecast changes alone do not alter fixed-selection dollars.

| Sport, high-band player props | Sides / hits | Candidate = ask / incumbent log loss | Hypothetical net / cost |
|---|---:|---|---:|
| NBA | 300 / 230 | .47542 / .47737 | −$13.14 / $243.14 |
| NFL | 256 / 214 | .44074 / .44074 | +$4.02 / $209.98 |
| NHL | 175 / 164 | .25774 / .24829 | +$8.22 / $155.78 |

The [results](results.json) include market-level splits, fit counts, dates, input hashes and intervals. Related rungs and players are dependent; sport differences are descriptive, not evidence of a new edge. Run `python3 -B research/codex_buckwild_2026-11-17/round_1229/score.py` and `python3 -B research/codex_buckwild_2026-11-17/round_1229/verify.py`. The independent [verification](verification.json) rebuilds source rows and confirms the zero-weight optimum using the convex loss's boundary derivative, plus counts, losses, Brier and cost; it does not verify execution or original custody.

R803 remains **WAITING** on its original December 18 noon Pacific and all other gates; no protected cohort was opened. The December 2 college freeze awaits eligible finals and original identity, settlement and seal conditions. R1209–R1211 previously scored rest, streak and coaching proxies on just three exposed later games; no adequately powered genuinely forward coefficient test has been established. The individual critique of every historical round and comprehensive regrading were not completed.

Parlay readiness: **0 new independent forward legs, 0 new 750x+ paper tickets, 0 authenticated maker payouts, 0 proven positive-EV tickets, and 0 new hits**. A 750x / 1000x gross payout needs a joint probability above **0.1333% / 0.1000%** before costs; calibrated joint, actual haircut and full-day ticket totals are unknown. Free disk was approximately **14 GiB**; this round generated only small files and no bulky round-owned output could be compressed. Paper only; no orders, bets, RFQs, tickets, protected-service changes or push.
