# Head coach: another decimal on reused games is not progress toward a winning ticket

R1230's sport-specific fit scored a tiny apparent advantage on the same exposed archive and its NHL weight swung sharply; neither establishes a forward edge. This round tested whether a fixed penalty improves its stability. It did not beat R1230 or the current engine on the evaluated dates. **No model or policy is promoted.** Stop repeatedly tuning this same archive as if each variant were independent evidence; get new settled, authenticated forward observations.

The [protocol](PREREG.md) was written before this round's fit and score. It applies a fixed 0.5 × weight² penalty to the summed training log loss, separately by sport, for an incumbent-to-ask blend when original raw p is above 90%. Each November 19–27 test date uses earlier November 6–27 dates only. This is a score of previously frozen paper-trial grades, but the date split and outcomes have been **repeatedly exposed**, not an untouched held-out test. Earlier event dates do not prove that grades were available before the historical quote. Current engine parameters are applied retrospectively. The existing `MODEL_CAP=0.95` treats model p as missing and falls back to ask in applicable engine cells; it is not a universal probability ceiling.

| Raw p >90%; 731 sides, 608 hits, 124 event-day proxies, 9 dates | Mean p | Hit minus p | Brier | Log loss |
|---|---:|---:|---:|---:|
| Raw model | 93.52% | −10.35 pp | .15492 | .68481 |
| Penalized candidate | 82.16% | +1.02 pp | .12416 | .40990 |
| Recorded ask | 82.03% | +1.14 pp | .12445 | .41116 |
| Current engine | 82.51% | +0.66 pp | .12418 | .40970 |
| R1230 unpenalized sport fit | 82.23% | +0.94 pp | .12399 | .40913 |

Candidate minus ask log loss is **−.00126**, with event-day-proxy 95% percentile interval **[−.00197, −.00075]**; candidate minus engine is **+.00020 [−.00138, +.00166]** and candidate minus R1230 is **+.00077 [+.00040, +.00127]**. Positive means worse. The intervals resample fixed predictions only; they exclude fitting and extensive repeated-search uncertainty, use ticker-derived event-day proxies rather than verified game IDs, and span only nine dates. They are descriptive, not proof of significance or independent performance. NBA and NFL candidate weights were zero for each test date; NHL's penalty reduced its weight on several dates, with later weights still reaching one. Details and date intervals appear in [results](results.json).

| High-tail player props | Sides / wins | Candidate / ask / engine log loss | Hypothetical net / cost at ask + fee |
|---|---:|---|---:|
| NBA | 300 / 230 | .47542 / .47542 / .47737 | −$13.14 / $243.14 |
| NFL | 256 / 214 | .44074 / .44074 / .44074 | +$4.02 / $209.98 |
| NHL | 175 / 164 | .25247 / .25774 / .24829 | +$8.22 / $155.78 |

| Original raw-model p | Sides / wins | Raw / ask log loss | Raw / ask Brier | Hypothetical net / cost at ask + fee |
|---|---:|---|---|---:|
| 70–<80% | 3,061 / 2,294 | .55937 / .54174 | .18643 / .17976 | −$65.60 / $2,359.60 |
| 80–90%, inclusive | 2,913 / 2,384 | .47619 / .46247 | .14917 / .14478 | −$71.78 / $2,455.78 |
| 70–90%, combined | 5,974 / 4,678 | .51881 / .50309 | .16826 / .16271 | −$137.38 / $4,815.38 |

The candidate retains the engine forecast in the controls. High-tail one-contract hypothetical recorded-ask cost including a rounded 7% quadratic fee proxy is **$608.90**, payout $608, net **−$0.90 (−0.15%)**. Ask +1 cent with fee recomputed costs $616.02 and nets **−$8.02 (−1.30%)**. Reforecasting a fixed selection cannot change its P&L. Prices, timing, depth, settlement and fills were not independently authenticated, so these are hypothetical, not realized P&L. Market-type breakdowns are in [results](results.json).

The bounded optimizer independently checked each convex penalized objective; [verify.py](verify.py) passed 101 checks of source hashes, unchanged counts, score and dollar reconciliation against R1230, its unpenalized weights, and the direction of regularization. This verification reuses R1230's comparator and does not independently establish source provenance or fills. Run `python3 -B research/codex_buckwild_2026-11-17/round_1231/score.py` followed by `python3 -B research/codex_buckwild_2026-11-17/round_1231/verify.py`. Git records the prereg and report together, so the commit alone does not independently establish writing order.

The Dec 2 college freeze began at 8:00 AM Pacific; R1230's 8:06 check found no finals. Its full fixed cohort requires settlement and independent identity, actual-start, contract and applicable seal checks. R1209–1211 already scored rest, recent-form and coaching proxies on only three later exposed games, all worse than the ask; an adequately powered forward coefficient test remains open. R803 is formally **WAITING** under its unchanged December 18 noon PT minimum and finality, venue rules and overlapping-seal gates; that is not a score, closure or retirement. No protected cohort was accessed. The current instruction prioritizes scoreable work; a substantive individual critique of every prior report and full eligible-leg regrade were not completed. Only 157 main-round reports were present in the working tree when enumerated.

Parlay readiness: **0 new independent forward legs, 0 new 750x+ paper tickets, 0 authenticated maker payouts, 0 proven positive-EV tickets and 0 new ticket hits**. Gross 750x/1000x requires a joint chance above **0.1333% / 0.1000%** before costs; calibrated joint, actual fill haircut and full-day totals are unknown. Available disk fluctuated to approximately **14.4 GB**, below the 25 GB threshold; this round produced no bulky derived files eligible for compression. No one else's files were compressed or deleted. Paper only; no bets, orders, RFQs, tickets, protected-service changes or push.
