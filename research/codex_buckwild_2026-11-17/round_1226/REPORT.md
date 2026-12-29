# Head coach: stop counting the same games as fresh evidence

R1225's sport-offset shrink still lost to the market. This round asked whether its training overweighted games with many related player lines, but event-balancing also loses to the ask and current engine. **NOT_GO: no model or policy change.** Confidence is high in the reproduced arithmetic, low in generalization. The same outcomes and dates have been repeatedly examined; **zero new independent forward legs**.

The [protocol](PREREG.md) was committed as `09a2e5318` before this fit. On each November 19–27 test date, fit the high-probability player-prop shrink on earlier November 6–27 grades, weighting each ticker-derived event-day proxy equally while preserving total training weight. The model extends R1225's row-weighted sport-offset log-odds fit; it is compared directly with that fit, the recorded ask and the current engine. This is an **exposed chronological split**, not an untouched holdout or newly prospective OOS test. Prior games' grade availability before the later quote time was not established. Four training dates had no file; the test dates all had one.

| Original raw p >90%: 731 sides, 608 hits, 124 event-day proxies, 9 dates | Mean p | Hit minus p | Brier | Log loss |
|---|---:|---:|---:|---:|
| Raw model | 93.52% | −10.35 pp | .15492 | .68481 |
| Event-balanced shrink | 79.46% | +3.71 pp | .12522 | .41283 |
| R1225 row-weighted shrink | 80.37% | +2.81 pp | .12527 | .41267 |
| Recorded ask | 82.03% | +1.14 pp | .12445 | .41116 |
| Current engine | 82.51% | +0.66 pp | .12418 | .40970 |

Candidate minus ask log loss is **+.00167**, with event-day-proxy bootstrap 95% interval **[−.00747, +.00919]** and date-bootstrap interval **[−.00440, +.00724]**. Against the incumbent it is **+.00312 [−.00661, +.01138]** by event proxy; against the R1225 fit **+.00016 [−.00380, +.00399]**. Positive is worse. These resample fixed predictions and omit fitting and repeated-search uncertainty; event keys may not identify physical games and there are only nine dates. They establish neither a reliable improvement nor a general absence of one.

| Original raw band | Sides / hits | Raw / ask mean p | Raw / ask Brier | Raw / ask log loss | Hypothetical net / cost at ask + fee |
|---|---:|---|---|---|---:|
| 70–<80% | 3,061 / 2,294 | 75.03% / 75.30% | .18643 / .17976 | .55937 / .54174 | −$65.60 / $2,359.60 |
| 80–90% inclusive | 2,913 / 2,384 | 84.58% / 82.96% | .14917 / .14478 | .47619 / .46247 | −$71.78 / $2,455.78 |
| Combined 70–90% | 5,974 / 4,678 | 79.69% / 79.03% | .16826 / .16271 | .51881 / .50309 | −$137.38 / $4,815.38 |

The candidate leaves the control bands unchanged. For the fixed high-band population, a hypothetical one-contract purchase at each recorded ask plus rounded 7% quadratic fee proxy costs **$608.90**, pays $608 and nets **−$0.90 (−0.15%)**. At ask +1 cent, capped at 99 cents and with the fee recomputed, cost is **$616.02**, net **−$8.02 (−1.30%)**. These are illustrative dollars, not authenticated fills, actual fees or realized P&L. Changing forecasts for fixed selections does not change their return.

| Sport, high-band player props | Sides / hits | Shrink / ask log loss | Hypothetical net / cost |
|---|---:|---:|---:|
| NBA | 300 / 230 | .47458 / .47542 | −$13.14 / $243.14 |
| NFL | 256 / 214 | .44665 / .44074 | +$4.02 / $209.98 |
| NHL | 175 / 164 | .25748 / .25774 | +$8.22 / $155.78 |

[Results](results.json) provide per-market splits, all fits, hashes and intervals. Prices, depth, quote timing, settlement terms and execution were not independently authenticated. Related rungs and players are correlated. The fitted rule can jump at 90% or violate ladder ordering, and does not estimate joint probability. Current engine parameters are applied retrospectively: `MODEL_CAP=0.95` treats the model as missing and falls back to ask in applicable cells, not as a universal ceiling. Reproduce with `python3 -B research/codex_buckwild_2026-11-17/round_1226/score.py`; the separate [verifier](verify.py) reconstructs data and independently solves the weighted score equations. [Verification](verification.json) matches counts, loss, Brier and paper net; maximum coefficient difference is below 8×10⁻¹⁰. It does not establish data custody or fills.

R1209–1211 already scored fatigue, streak and coaching proxies on exposed later dates; only three test games, and no genuine forward coefficient test resulted. Do not call that a held-out success. The Dec 2 college freeze awaits finals after its first scheduled 8:00 AM PT tip and all original eligibility and overlapping-seal gates. R803 remains formally **WAITING** until at least December 18 noon PT and its original finality and other conditions; no protected cohort was opened or retired. No new forward cohort was opened. Comprehensive regrading and individual critique of every prior report were not completed.

Parlay readiness: **0 new 750x+ paper tickets, 0 authenticated maker payouts, 0 proven positive-EV tickets, and 0 new hits**. Gross 750x / 1000x break-even joint chances are **0.1333% / 0.1000%** before costs; calibrated joint probability, fill haircut and full-day ticket totals remain unknown. Free disk was approximately **14 GiB**, below the 25 GB threshold; this round created no bulky derived files suitable for compression. Paper only; no bets, orders, RFQs, tickets, protected-service edits or push.
