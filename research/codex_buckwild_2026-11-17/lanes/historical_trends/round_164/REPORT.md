# Head coach: a lower cap still has to beat the ask

Round 163's sport-specific shrink lost to both the ask and the current engine on the same heavily examined three dates. We tested an earlier split instead. The cap materially improves the raw tail forecast but again loses to both comparators. **NOT_GO for promotion**: the dates were previously exposed, the apparent paper profit is uncertain and disappears with a one-cent stress, and this rule breaks ladder ordering near its threshold.

## Exposed chronological test

The [protocol](PREREG.md) was committed as `e5a0e4449` before this fit. It extends R1208's pooled player-prop cap by fitting Nov 6–18 and evaluating Nov 19–24, rather than fitting Nov 21–24 and evaluating Nov 25–27. Nov 21–24 trained the earlier study; the entire sample has been examined before. **This is an exposed date split, not an untouched holdout or independent forward proof.** Training contains 597 high-tail sides, 463 wins, 120 ticker-derived event-day keys and nine dates. Four daily grade files in the registered interval were absent. The fitted cap is **77.6%**, versus R1208's 83.5%; the difference shows substantial date sensitivity, not a validated regime change.

| Nov 19–24, raw p >90% | Mean p | Hit − p | Brier | Log loss |
|---|---:|---:|---:|---:|
| Raw model | 93.83% | −10.50 pp | .15367 | .91031 |
| Fitted cap | 77.60% | +5.73 pp | .14218 | .46069 |
| Recorded ask | 81.06% | +2.27 pp | .12647 | .41759 |
| Current engine | — | — | .12629 | .41679 |

There are **516 sides, 430 wins, 77 proxy event-days and six dates**. Candidate minus ask log loss is **+0.04310**, event-key bootstrap 95% interval **[−0.00712, +0.10219]**; positive is worse. The centered two-sided game-key bootstrap gives **p = q_BH = q_BY = .1204**, m=1 for this preregistered comparison. Candidate minus current-engine log loss is **+0.04390**. The broader search is not included in that q, the observations are exposed, and the proxy event keys and small number of dates limit inference. Raw values of p=1 are clipped to 0.999999 for log loss, so extreme misses strongly affect its score. Candidate hit minus p is **+5.73 pp**, game-key interval **[+0.66, +10.55] pp**; it underpredicts this later sample on average.

| Unchanged raw model band | Sides / wins | Model mean / hit | Model vs ask Brier | Model vs ask log loss |
|---|---:|---:|---:|---:|
| 70–<80% | 1,886 / 1,417 | 74.98% / 75.13% | .18531 / .18032 | .55683 / .54318 |
| 80–90% inclusive | 1,816 / 1,469 | 84.62% / 80.89% | .15558 / .15227 | .49186 / .48132 |

The 90% cutoff creates a downward jump from 90% to 77.6%; it is not a coherent monotonic ladder. An unchanged mid-band calibration near zero does not prove executable edge.

## Hypothetical contract economics

Buying one contract for each fixed high-tail side at the recorded ask and a rounded-up 7% quadratic fee proxy costs **$425.01**, pays **$430.00**, and nets **+$4.99 / +1.17%**. The event-key bootstrap 95% ROI interval is **[−4.59%, +6.28%]**. At ask +1¢, capped at 99¢ with recalculated fees, cost is **$430.05**, net is **−$0.05 / −0.01%**. These are hypothetical prices, not authenticated fills; merely changing a probability does not change the fixed population's P&L.

| Player-prop sport | Sides / wins | Cap / ask log loss | Net / cost at ask + proxy fee |
|---|---:|---:|---:|
| NBA | 200 / 153 | .54559 / .49705 | −$7.02 / $160.02 |
| NFL | 214 / 182 | .43940 / .41506 | +$7.72 / $174.28 |
| NHL | 102 / 95 | .33887 / .26710 | +$4.29 / $90.71 |

Sport and market rows in [results.json](results.json) are descriptive, correlated and not independent discoveries. Recorded ask age, executable depth, original forecast custody, exact game identity, settlement and actual fees were not independently authenticated. No model or coefficient was promoted.

## Other priorities and next drill

The separate manager warning of **103 sides at 94.57% predicted / 73.79% hit** is from the November 29 **all-market** aggregate in the [manager report](../../../../codex_manager/leg_grades_resume_2026-12-01.md), not established as a player-only cohort. Its single-slate correlated sides must not be equated with our test. We did not process the November 29 grades or any protected holdout.

The requested coaching, fatigue and hot-streak coefficient work has already been scored as tiny exposed proxies in [R1209](../../../round_1209/REPORT.md), [R1210](../../../round_1210/REPORT.md), [R1211](../../../round_1211/REPORT.md), and [playbook claims R164](../../playbook_claims/round_164/REPORT.md). Those tests do **not** establish a forward holdout or a causal coaching effect. The separate [NBA human R164](../../nba_human/round_164/REPORT.md) scored five prospectively frozen NBA totals, but its fixed workload shifts were not fitted coaching coefficients. No distinct authenticated forward coefficient cohort was identified or scored here; do not treat these overlapping proxy results as new independent evidence. R803 remains **WAITING** under its documented Dec 18 noon PT minimum and finality, venue and overlap gates; it was neither scored nor retired.

The Dec 2 college freeze awaits finals after its 8:00 AM Pacific first tip, plus its own identity, venue-rule and seal gates. The next useful drill is a genuinely new, timestamped, seal-disjoint real-price coefficient cohort, not another fit to these sides. **Parlay readiness:** zero newly validated independent legs, zero new 750x+ paper constructions, and no authenticated maker payout, joint calibration or positive-EV ticket. Break-even gross joint chance is 0.1333% at 750x and 0.1000% at 1000x before costs; actual fill haircut remains unknown.

[score.py](score.py) reproduces the analysis; [verify.py](verify.py) independently reconciles the training grid, counts, high-band Brier and log loss, and fee and stress arithmetic. Both passed. A full individual critique of every historic report remains incomplete. Paper only; no bets, orders, RFQs, tickets, protected-service changes or push.
