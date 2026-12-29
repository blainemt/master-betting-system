# Head coach: another adjustment still cannot beat the price

R1224 did the requested tail fit, but its pooled log-odds correction lost to the ask and incumbent. Repeating it cannot create evidence. This round extends it with regularized sport offsets across the same nine later dates. The offsets improve the pooled fit but still lose to both comparisons. **NOT_GO; no model or policy change.** There are **zero new independent forward legs**.

The [protocol](PREREG.md) was committed as `eb43b577f` before fitting. For each November 19–27 date, the model is fitted to earlier November 6–27 archived binary player props with raw p above 90%; the objective and partial pooling are specified in the protocol. The data and dates have been repeatedly studied, so this is an **exposed chronological split**, not an untouched held-out or prospective score. Historical settlement availability before each later decision time was not verified. R163's earlier sport-specific linear shrink was tested on three dates; this is a log-odds offset extension, not an independent replication.

| Raw p >90%: 731 sides, 608 hits, 124 ticker event-day proxies, 9 dates | Mean p | Hit minus p | Brier | Log loss |
|---|---:|---:|---:|---:|
| Raw model | 93.52% | −10.35 pp | .15492 | .68481 |
| Sport-offset shrink | 80.37% | +2.81 pp | .12527 | .41267 |
| R1224 pooled shrink | 80.15% | +3.02 pp | .12643 | .41639 |
| Recorded ask | 82.03% | +1.14 pp | .12445 | .41116 |
| Current engine | 82.51% | +0.66 pp | .12418 | .40970 |

Candidate minus ask log loss is **+.00151**, 95% event-day-proxy bootstrap interval **[−.00673, +.00892]**. Candidate minus incumbent is **+.00297 [−.00650, +.01112]**; candidate minus pooled is **−.00372 [−.00779, −.00009]**. Positive means candidate is worse. Date-cluster intervals are **[−.00425, +.00874]**, **[−.00285, +.01142]**, and **[−.00555, −.00120]**, respectively. These resample fixed fitted predictions, exclude fitting and repeated-search uncertainty, use only nine dates, and rely on ticker-derived proxies rather than authenticated physical games. They do not establish an edge or a reliable sport effect.

| Original raw p | Sides / hits | Mean model / ask | Model / ask Brier | Model / ask log loss | Hypothetical ask + fee net / cost |
|---|---:|---:|---:|---:|---:|
| 70–<80% | 3,061 / 2,294 | 75.03% / 75.30% | .18643 / .17976 | .55937 / .54174 | −$65.60 / $2,359.60 |
| 80–90% inclusive | 2,913 / 2,384 | 84.58% / 82.96% | .14917 / .14478 | .47619 / .46247 | −$71.78 / $2,455.78 |
| 70–90% combined | 5,974 / 4,678 | 79.69% / 79.03% | .16826 / .16271 | .51881 / .50309 | −$137.38 / $4,815.38 |

The challenger leaves these bands unchanged. In the high band, buying one hypothetical contract per fixed side at the recorded ask plus a rounded-up 7% quadratic fee proxy costs **$608.90**, pays $608 and nets **−$0.90 (−0.15%)**. With one cent added to the ask, capped at 99 cents and with the fee recomputed, cost is **$616.02**, net **−$8.02 (−1.30%)**. These are illustrative prices, not authenticated fills or actual P&L. A forecast adjustment alone cannot change the return of a fixed selection.

| Player-prop sport above 90% | Sides / hits | Candidate / ask log loss | Hypothetical net / cost |
|---|---:|---:|---:|
| NBA | 300 / 230 | .47496 / .47542 | −$13.14 / $243.14 |
| NFL | 256 / 214 | .44609 / .44074 | +$4.02 / $209.98 |
| NHL | 175 / 164 | .25698 / .25774 | +$8.22 / $155.78 |

Sport results are exposed, correlated and descriptive; related strikes share outcomes. Recorded ask timing, depth, game identity, market settlement and actual execution were not independently authenticated. The incumbent uses current parameters retrospectively; `MODEL_CAP=0.95` sends raw model p at or above that value to the ask in applicable cells, rather than universally capping the probability. The fitted rule may jump at 90% and violate ladder ordering; it does not estimate joint probability.

[Results](results.json) include coefficients, input hashes, all bands and market splits. Reproduce with `python3 -B research/codex_buckwild_2026-11-17/round_1225/score.py`. The separate [verifier](verify.py) independently reconstructed rows and solved the nine penalized score equations; [verification](verification.json) matches tail counts, event-day proxies, Brier, log loss and paper net, with maximum coefficient difference below 2×10⁻¹⁰. It does not authenticate source custody, event identity or execution.

Already-open R803 remains formally **WAITING** under its original December 18 noon PT and finality gates; no protected cohort was opened or retired. The December 2 college freeze awaits its first scheduled 8:00 AM PT tip and subsequent eligible finals. The prior exposed coaching, fatigue and streak proxy tests did not establish a genuine forward coefficient result. The November 29 103-side warning was a mixed-market aggregate; it was not accessed here. Comprehensive individual critique of every historical round and full consolidation were not completed.

Parlay readiness: **0 new 750x+ paper tickets, 0 authenticated maker payouts, 0 proven positive-EV tickets and 0 new hits**. Gross 750x/1000x break-even joint chances are **0.1333%/0.1000%** before costs; calibrated joint probability, actual fill haircut and full-day ticket totals remain unknown. Free disk was approximately **19 GiB**; this round generated only small files and no other work was compressed or deleted. Paper only; no bets, orders, RFQs, tickets, protected-service edits or push.
