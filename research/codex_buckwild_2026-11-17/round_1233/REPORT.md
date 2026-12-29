# Head coach: another fit to the same games is not a winning edge

R1232 correctly recorded WAITING when no new eligible cohort was ready. R1231's penalty weakened the earlier fit without beating the current engine. This round follows the manager's explicit instruction to score a tail-shrink extension while the college games play, but repeated work on the same exposed archive cannot provide new independent evidence. Event-balanced training makes essentially no difference versus the current engine and scores worse than R1230's unweighted sport fit. **No model or policy is promoted.**

The [preregistration](PREREG.md) was committed as `599e093c3` before this round's fitting and score. It gives each ticker-derived event-day proxy equal total training weight, separately by sport, when fitting `ask + w × (current engine p − ask)` on original p >90%. Nov 19–27 predictions use earlier Nov 6–27 dates. The dates and outcomes have been repeatedly exposed; this is an **exposed chronological split**, not an untouched holdout or a new prospective score. Prior game dates do not prove that the results were available at each historical quote time. Current engine parameters are applied retrospectively. `MODEL_CAP=0.95` treats the raw model as missing and falls back to ask in applicable cells, not as a universal 95% ceiling.

| Original p >90%; 731 sides, 608 wins, 124 event-day proxies, 9 dates | Mean p | Hit minus p | Brier | Log loss |
|---|---:|---:|---:|---:|
| Raw model | 93.52% | −10.35 pp | .15492 | .68481 |
| Event-balanced sport shrink | 82.19% | +0.99 pp | .12410 | .40965 |
| Recorded ask | 82.03% | +1.14 pp | .12445 | .41116 |
| Current engine | 82.51% | +0.66 pp | .12418 | .40970 |
| R1230 unweighted sport shrink | 82.23% | +0.94 pp | .12399 | .40913 |

Candidate minus ask log loss is **−.00152**, with 95% event-proxy bootstrap interval **[−.00241, −.00087]** and date interval **[−.00313, −.00029]**. Candidate minus current engine is **−.000057 [−.00161, +.00133]** by event proxy and **[−.00101, +.00099]** by date. Candidate minus R1230 is **+.00052 [+.00021, +.00093]** by proxy. Negative favors the candidate. Intervals resample fixed predictions, omit fitting and repeated-search uncertainty, cover only nine dates, and use ticker-derived proxies rather than authenticated game IDs. They do not establish significance or a tradable edge.

| High-tail player props | Sides / wins | Candidate / ask log loss | Hypothetical net / cost at ask + fee |
|---|---:|---:|---:|
| NBA | 300 / 230 | .47542 / .47542 | −$13.14 / $243.14 |
| NFL | 256 / 214 | .44074 / .44074 | +$4.02 / $209.98 |
| NHL | 175 / 164 | .25141 / .25774 | +$8.22 / $155.78 |

| Original raw p | Sides / wins | Raw / ask Brier | Raw / ask log loss | Hypothetical net / cost at ask + fee |
|---|---:|---:|---:|---:|
| 70–<80% | 3,061 / 2,294 | .18643 / .17976 | .55937 / .54174 | −$65.60 / $2,359.60 |
| 80–90%, inclusive | 2,913 / 2,384 | .14917 / .14478 | .47619 / .46247 | −$71.78 / $2,455.78 |
| 70–90%, combined | 5,974 / 4,678 | .16826 / .16271 | .51881 / .50309 | −$137.38 / $4,815.38 |

The candidate preserves the engine in the control bands. The fixed high-tail population costs **$608.90** for one hypothetical contract per side at recorded ask plus a rounded 7% quadratic fee proxy, pays $608 and nets **−$0.90 (−0.15%)**. Ask +1 cent with recomputed fee nets **−$8.02 / $616.02 (−1.30%)**. Reforecasting fixed sides cannot change P&L. Neither quote timing, depth, rules, event identity, fee applicability nor fills were independently authenticated. These are hypothetical amounts, not realized P&L. [Results](results.json) contain sport, market, date, fit and source details.

The independent [verifier](verify.py) reconstructs source rows, uses bounded objective optimization instead of the scorer's root equation, reconciles the R1230 baseline and both paper costs, and matches 731 sides and 608 wins. Maximum fitted-weight difference is 1.5×10⁻⁸; [verification](verification.json) records hashes. Run `python3 -B research/codex_buckwild_2026-11-17/round_1233/score.py` and then `python3 -B research/codex_buckwild_2026-11-17/round_1233/verify.py`. The verifier does not authenticate original forecasts or execution.

The December 2 college freeze first tipped at 8:00 AM Pacific and was not ready for its complete final-score evaluation at this round's start; identity, actual starts, native contract semantics and applicable seal gates must also be checked. R1209–1211 already scored fatigue, streak and coaching proxies on 12 exposed sides from three later games, each worse than the ask; no distinct, adequately sized, authenticated forward holdout was established here. R803 is formally **WAITING** under its unchanged December 18 noon Pacific, finality, native-rules and overlapping-seal gates; it was not opened, scored or retired. Individual critique of every prior report and a complete eligible-leg regrade were not completed.

Parlay readiness: **0 new independent forward legs, 0 new 750x+ paper tickets, 0 authenticated maker payouts, 0 proven positive-EV tickets and 0 new ticket hits**. A 750x or 1000x gross payout needs joint win probability above **0.1333% or 0.1000%**, respectively, before costs; calibrated joint, fill haircut and full-day totals are unknown. Approximately **28 GiB** was free; this round made only small derived files. Paper only; no bets, orders, RFQs, tickets, protected-service changes or push.
