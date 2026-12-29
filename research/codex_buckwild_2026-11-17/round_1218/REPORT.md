# Head coach: stop counting the same data as progress

R1211 scored a coaching-decision proxy on only three later games; it lost to the ask and could not establish a coaching effect. R1208's constant cap lost to the market and incumbent. This round extended that main-loop cap study with an ask-anchored fit and a 95% threshold split, but a later check found that the concurrent [NBA microstructure R164](../lanes/nba_microstructure/round_164/REPORT.md) had already fitted essentially the same candidate on exactly the same rows. This is a **replication, not a new edge or independent score**. The concurrent lane should have been checked before committing the protocol. **NOT_GO; no production change.**

The [protocol](PREREG.md) was committed as `cd82f9be7` before this round's fitting. It uses already-exposed paper-trial prop sides, training Nov 21–24 and evaluating Nov 25–27; this is a chronological split, **not an untouched holdout**. Training contained 381 sides, 53 ticker-derived event-day keys, four dates, and 318 wins. The fitted candidate is `ask + 0.226 × (raw p − ask)` for raw p >90%; the unchanged raw p is used below that cutoff. The grid-fitted constant cap was 83.5%. This rule may jump at 90%, and the engine's `MODEL_CAP=0.95` is an ask fallback in applicable cells, not a universal cap. Incumbent parameters are evaluated retrospectively, not established as the ones in force at every archived quote.

| Later p >90%, 215 sides / 47 event-day keys / 3 dates, 178 wins | Mean p | Hit minus p | Brier | Log loss |
|---|---:|---:|---:|---:|
| Raw model | 92.78% | −9.98 pp | .15792 | 1.07519 |
| Ask-anchored shrink | 86.25% | −3.46 pp | .12396 | .40516 |
| Constant cap | 83.50% | −0.71 pp | .14253 | .45937 |
| Recorded ask | 84.35% | −1.56 pp | .11959 | .39573 |
| Existing engine | 84.98% | −2.19 pp | .11910 | .39269 |

Candidate minus ask log loss is **+0.00943**, ticker-derived game-key bootstrap 95% interval **[−0.00293, +0.02739]**. Candidate minus incumbent is **+0.01247 [+0.00138, +0.02866]**; candidate minus cap is **−0.05421 [−0.12848, +0.00097]**. Positive means the candidate is worse. These fixed-fit intervals do not account for repeated research, estimated weight uncertainty or dependence beyond ticker event keys; only three dates are available. In particular, the apparent disadvantage against the incumbent is not a valid independent significance claim. Raw log loss uses 1−10⁻⁶ clipping, so a few wrong probabilities of one can dominate it.

| Raw-p band | Sides / hits | Raw / shrink / ask mean p | Raw / shrink / ask log loss | Raw / shrink / ask Brier |
|---|---:|---|---|---|
| 70–<80% | 1,175 / 877 | 75.10% / 75.10% / 76.17% | .56343 / .56343 / .53942 | .18821 / .18821 / .17887 |
| 80–90% inclusive | 1,097 / 915 | 84.51% / 84.51% / 83.39% | .45024 / .45024 / .43126 | .13856 / .13856 / .13238 |
| >90–<95% | 179 / 155 | 91.78% / 87.87% / 86.73% | .40414 / .37780 / .37654 | .11791 / .11188 / .11114 |
| ≥95% | 36 / 23 | 97.74% / 78.20% / 72.50% | 4.41182 / .54120 / .49120 | .35681 / .18404 / .16159 |

For ≥95%, the existing engine exactly equals ask on these 36 rows. Candidate minus ask log loss is **+0.05000**, game-key interval **[−0.02144, +0.09233]**. These threshold slices are exposed, selected and small; they do not establish a new threshold effect.

Buying one hypothetical contract per fixed high-band side at the recorded ask plus `ceil(100 × .07 × ask × (1−ask))/100` costs **$183.89** and nets **−$5.89, ROI −3.20%**. This is an illustrative fee proxy, not verified execution or realized P&L. The fitted probabilities do not change the returns of a fixed selection.

| Sport, player props | Sides / wins | Shrink / ask log loss | Hypothetical net / cost |
|---|---:|---:|---:|
| NBA | 100 / 77 | .45570 / .43214 | −$6.12 / $83.12 |
| NFL | 42 / 32 | .57683 / .57162 | −$3.70 / $35.70 |
| NHL | 73 / 69 | .23716 / .24467 | +$3.93 / $65.07 |

The [results](results.json) provide player-prop categories, Brier, calibration, date and event-key intervals and input hashes. Related strikes, sides and players share outcomes; event keys are proxies and original quote timing, depth, market identity, venue settlement and actual fills were not independently authenticated. These sport-level results are descriptive and do not establish an edge. `python3 -B round_1218/score.py` from the parent directory reproduces the fit; [verify.py](verify.py) independently rebuilt source rows, optimized the training objective continuously, and checked log loss, Brier, cap and paper dollars. It does not verify custody or execution.

R1209–R1211 already scored exposed fatigue, streak and coaching proxies, but not a genuine forward holdout of measured coefficients. The Dec 2 college freeze has its first scheduled tip at 8:00 AM Pacific and awaits finals and the applicable identity and seal gates. Do not inspect embargoed cohorts. Next, score that freeze when eligible; thereafter use a genuinely new, seal-disjoint, timestamp-authenticated priced cohort for human factors. No result here supports model promotion.

Parlay readiness: **0 new independent forward legs, 0 new 750x+ paper tickets, 0 authenticated maker payouts, 0 proven positive-EV tickets and 0 new ticket hits**. Gross 750x/1000x break-even joint probabilities are 0.1333%/0.1000% before costs; the joint distribution, actual fill haircut and full-day ticket counts remain unknown. The requested individual critique of every prior report and full consolidation were not completed. Approximately 27 GiB was free at final check; this round created only small files. Paper only; no bets, orders, RFQs, tickets, protected-service edits or push.
