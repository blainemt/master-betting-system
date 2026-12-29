# Head coach: another fit still cannot beat the market

R1221's expanding linear tail shrink lost to the ask; NBA-maker R165's signed log-odds shrink also lost on three later dates. Expanding the latter to nine later dates gives it a broader but already exposed examination. **It still loses to the ask and current engine. NOT_GO; no model or policy change.** This is a fresh comparison on reused outcomes, not a new OOS edge.

The [protocol](PREREG.md) was committed as `f231cefe1` before this round's fit. For each Nov 19–27 date, the signed two-parameter market-anchored shrink was fitted to earlier Nov 6–27 player-prop outcomes with raw p >90%. The dates, outcomes and family have already been examined: this is an **exposed chronological split**, not an untouched holdout. Availability of earlier settlements before the historical quote time was not established. There are zero new independent forward legs. The separate Nov 29 mixed-market warning and protected cohorts were not opened.

| Raw p >90%: 731 sides, 608 hits, 124 ticker event-day proxies, 9 dates | Mean p | Hit minus p | Brier | Log loss |
|---|---:|---:|---:|---:|
| Raw model | 93.52% | −10.35 pp | .15492 | .68481 |
| Signed market-anchored shrink | 80.15% | +3.02 pp | .12643 | .41639 |
| Recorded ask | 82.03% | +1.14 pp | .12445 | .41116 |
| Current engine | 82.51% | +0.66 pp | .12418 | .40970 |

Shrink minus ask log loss is **+.00523**, with 95% ticker-event-day-proxy bootstrap interval **[−.00247, +.01244]**; versus current engine **+.00669 [−.00171, +.01469]**. Date-bootstrap intervals are **[+.00018, +.01097]** and **[+.00154, +.01377]**, respectively. Positive is worse for the shrink. Intervals condition on fitted predictions, omit fitting and repeated-search uncertainty, and resample only nine dates or imperfect event proxies. They do not establish significance or an edge. The engine is evaluated with current parameters retrospectively; `MODEL_CAP=0.95` treats the model as missing and falls back to ask in applicable cells, not as a universal ceiling. Clipping raw p to [.001,.999] keeps log loss finite and affects extreme forecasts.

| Original raw-p band | Sides / hits | Raw / ask mean p | Raw / ask Brier | Raw / ask log loss | Hypothetical ask + fee net / cost |
|---|---:|---|---|---|---:|
| 70–<80% | 3,061 / 2,294 | 75.03% / 75.30% | .18643 / .17976 | .55937 / .54174 | −$65.60 / $2,359.60 |
| 80–90% inclusive | 2,913 / 2,384 | 84.58% / 82.96% | .14917 / .14478 | .47619 / .46247 | −$71.78 / $2,455.78 |
| Combined 70–90% | 5,974 / 4,678 | 79.69% / 79.03% | .16826 / .16271 | .51881 / .50309 | −$137.38 / $4,815.38 |

The candidate leaves these bands unchanged. In the high band the hypothetical fixed selection costs **$608.90** and pays $608, net **−$0.90 (−0.15%)**; at ask +1 cent capped at 99 cents with recomputed fee, cost **$616.02**, net **−$8.02 (−1.30%)**. The fee is a per-contract rounded-up 7% quadratic proxy; asks, depth, settlement rules, fees and fills were not independently authenticated. A forecast change cannot alter the return on a fixed selection. These are illustrative paper dollars, not actual P&L.

| Sport, player props above 90% | Sides / hits | Shrink / ask log loss | Hypothetical net / cost |
|---|---:|---:|---:|
| NBA | 300 / 230 | .47490 / .47542 | −$13.14 / $243.14 |
| NFL | 256 / 214 | .44853 / .44074 | +$4.02 / $209.98 |
| NHL | 175 / 164 | .26906 / .25774 | +$8.22 / $155.78 |

These sport splits are exposed, selected and correlated; related rungs share outcomes. The fitted intercepts range from −.321 to −.161, and slopes from +.028 to +.069. The fitted rule can jump at the 90% boundary and can violate whole-ladder ordering; it is not a joint probability model. The [results](results.json) contain input hashes, date fits, market splits and uncertainty. BFGS reported precision loss on three fits: one had a gradient norm below 10⁻⁶, and two were finished by solving the same penalized score equations. The final maximum gradient norm was below 10⁻⁶. The separate [verifier](verify.py) independently solved all nine equations and reconciled tail counts, Brier, log losses and paper net; it did not verify input provenance or execution.

R1209–1211 already scored fatigue, hot-streak and coaching proxies on exposed later data; all lost to the ask and had only three later games. Their results are not a valid adequately powered forward test. Dec 2 college finals are not yet available; first scheduled tip is 8:00 AM Pacific, and the original eligibility and embargo gates remain in force. No protected cohort was processed. This study closes immediately and opens no new forward cohort. Individual critiques of every historical report and comprehensive consolidation were not completed.

Parlay readiness: **0 new independent forward legs, 0 newly constructed 750x+ paper tickets, 0 authenticated maker payouts, 0 proven positive-EV tickets, and 0 new ticket hits**. A 750x/1000x gross payout needs a joint chance above **0.1333% / 0.1000%** before costs; the calibrated joint chance, actual fill haircut and full-day ticket totals remain unknown. Free space was about **20 GiB**, below the requested 25 GB threshold; this round created no bulky derived files suitable for compression, and other work's files were not touched. Paper only; no bets, orders, RFQs, tickets, protected service changes or push.
