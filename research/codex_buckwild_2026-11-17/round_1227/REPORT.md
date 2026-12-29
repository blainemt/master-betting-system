# Head coach: another tweak to the same games is not forward progress

R1226's event-balanced tail fit still lost to the ask, and R1225's sport-offset fit could jump at 90%. This round scored a gradual transition, but it also lost to the ask and current engine. **NOT_GO: no model or policy is promoted.** The more important weakness is that R1218–R1227 repeatedly reuse the same outcomes. These are not new independent legs; the next useful evidence is a genuinely new eligible cohort, not another variation fitted to this archive.

The [protocol](PREREG.md) was committed as `73bcaafc7` before this calculation. On each November 19–27 test date, the R1225 sport-offset correction was fitted on earlier available November 6–27 binary player-prop grades. The correction is tapered linearly from zero at raw p = 90% to its full fitted amount at 95%, leaving raw p at or below 90% unchanged. This removes the specified boundary jump for fixed ask and sport; it does not guarantee a monotonic ladder or a coherent joint. The dates, outcomes and model family were already repeatedly examined. This is an **exposed chronological split**, not an untouched holdout or independently validated OOS result. Earlier game dates alone do not prove prior grades were available at the historical quote time.

| Original raw p >90%: 731 sides, 608 hits, 124 ticker event-day proxies, 9 dates | Mean p | Hit minus p | Brier | Log loss |
|---|---:|---:|---:|---:|
| Raw | 93.52% | −10.35 pp | .15492 | .68481 |
| Tapered sport-offset fit | 84.19% | −1.02 pp | .12522 | .41434 |
| Untapered R1225 fit | 80.37% | +2.81 pp | .12527 | .41267 |
| Recorded ask | 82.03% | +1.14 pp | .12445 | .41116 |
| Current engine | 82.51% | +0.66 pp | .12418 | .40970 |

Taper minus ask log loss is **+.00318**, ticker-event-day-proxy bootstrap 95% interval **[−.00629, +.01322]**; versus untapered **+.00167 [−.01278, +.01712]**; versus current engine **+.00463 [−.00426, +.01409]**. The date-bootstrap interval versus ask is **[−.00261, +.01125]**. Positive favors the comparator. Intervals resample fixed predictions, exclude fit and repeated-search uncertainty, use unverified game proxies and only nine dates; they cannot establish significance or generalization. Raw log loss clips to [.001,.999], making it sensitive to the clipping choice at extreme probabilities. The incumbent is applied retrospectively; `MODEL_CAP=0.95` falls back to the ask when applicable and is not a universal 95% ceiling.

| Original raw p | Sides / hits | Raw / ask mean p | Raw / ask Brier | Raw / ask log loss | Hypothetical ask + fee net / cost |
|---|---:|---|---|---|---:|
| 70–<80% | 3,061 / 2,294 | 75.03% / 75.30% | .18643 / .17976 | .55937 / .54174 | −$65.60 / $2,359.60 |
| 80–90% inclusive | 2,913 / 2,384 | 84.58% / 82.96% | .14917 / .14478 | .47619 / .46247 | −$71.78 / $2,455.78 |
| 70–90% combined | 5,974 / 4,678 | 79.69% / 79.03% | .16826 / .16271 | .51881 / .50309 | −$137.38 / $4,815.38 |

The candidate leaves these control bands unchanged. In the fixed >90% population, a hypothetical one-contract purchase at each recorded ask plus a per-contract rounded 7% quadratic fee proxy costs **$608.90**, pays $608 and nets **−$0.90 (−0.15%)**. Adding one cent to each ask, capped at 99 cents, with fee recomputed gives **−$8.02 on $616.02 (−1.30%)**. A forecast adjustment on fixed sides cannot change their return. Prices, quote timing, depth, game identity, venue settlement and fees were not independently authenticated; these are not actual fills or realized P&L.

| Sport, high-band player props | Sides / hits | Taper / ask log loss | Hypothetical net / cost |
|---|---:|---:|---:|
| NBA | 300 / 230 | .48915 / .47542 | −$13.14 / $243.14 |
| NFL | 256 / 214 | .44471 / .44074 | +$4.02 / $209.98 |
| NHL | 175 / 164 | .24165 / .25774 | +$8.22 / $155.78 |

Sport and market splits are descriptive, exposed and correlated; related strikes share outcomes. Per-market figures and date fits are in [results.json](results.json). The separate [verifier](verify.py) rebuilt the source rows and solved the fit equations independently, matching 731 sides, 608 hits, Brier, log loss and paper net, with maximum coefficient difference <2×10⁻¹⁰; boundary arithmetic checks passed. Neither verifies source custody or execution. Reproduce with `python3 -B research/codex_buckwild_2026-11-17/round_1227/score.py` and then `python3 -B research/codex_buckwild_2026-11-17/round_1227/verify.py`.

R803 remains formally **WAITING** until at least December 18 noon Pacific and all original finality, venue-rule and overlap gates; it was not opened or retired. The December 2 college freeze awaits finals after its 8:00 AM Pacific first tip and its original identity and applicable seal checks. R1209–R1211 already scored fatigue, streak and coaching proxies on three exposed later games; none was a genuine adequately powered forward coefficient test. No new forward cohort was opened. Individual scientific critiques of every prior report and full consolidation were not completed.

Parlay readiness: **0 new independent forward legs, 0 new 750x+ paper tickets, 0 authenticated maker payouts, 0 proven positive-EV tickets, 0 new ticket hits**. Gross 750x/1000x breakeven joint probabilities are **0.1333%/0.1000%** before costs; actual fill haircut and calibrated joint remain unknown. Free space was approximately **28 GiB**, above the requested 25 GB threshold. Paper only; no bets, orders, RFQs, tickets, protected-service changes or push.
