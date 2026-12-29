# Head coach: transfer failed before it could prove an edge

R1236's partially pooled fit eked out another tiny improvement on the same exposed outcomes; it still did not clearly beat the incumbent. This round tests whether the incumbent's tail signal transfers between prop types within the same sport. **It collapses to the recorded ask on all 731 evaluated sides. NOT_GO for promotion.** Reusing this archive does not create new independent evidence.

The [protocol](PREREG.md) was committed as `e4b963be4` before this fit and score. For each Nov 19–27 test date, sport and target prop type, the fit used only earlier Nov 6–27 high-tail rows of the same sport in *other* prop types; it chose the weight of the current engine's deviation from the ask. All 66 date/sport/target fits selected zero: 7 NHL fits had no other eligible type, NFL fits had flat objectives, and the supported NBA fits selected the zero boundary. Thus the NHL component does not test cross-market transfer; NFL supplies no identifiable incumbent deviation. The engine's `MODEL_CAP=0.95` makes raw p missing in applicable cells and uses the ask fallback, rather than imposing a universal ceiling. The incumbent is applied retrospectively.

| Original p >90%; 731 sides, 608 wins, 124 ticker event-day proxies, 9 dates | Mean p | Hit − p | Brier | Log loss |
|---|---:|---:|---:|---:|
| Raw model | 93.52% | −10.35 pp | .15492 | .68481 |
| Cross-market shrink = recorded ask | 82.03% | +1.14 pp | .12445 | .41116 |
| Current engine | 82.51% | +0.66 pp | .12418 | .40970 |
| R1230 same-sport fit | 82.23% | +0.94 pp | .12399 | .40913 |

Candidate minus ask log loss is exactly zero; candidate minus incumbent is **+.00146**, with ticker-event-day-proxy bootstrap 95% interval **[−.00018, +.00318]**, and nine-date interval **[+.00016, +.00303]**. Positive favors the comparator. These are fixed-prediction descriptive intervals with no fitting or repeated-search uncertainty, and event proxies are not authenticated games. Dates and outcomes have been repeatedly exposed, so this is an **exposed chronological analysis**, not an untouched or prospective OOS test. Earlier event dates do not prove grades were available before later quote decisions.

| Raw p band | Sides / wins | Raw / ask Brier | Raw / ask log loss | Hypothetical net / cost at ask + fee |
|---|---:|---:|---:|---:|
| 70–<80% | 3,061 / 2,294 | .18643 / .17976 | .55937 / .54174 | −$65.60 / $2,359.60 |
| 80–90%, inclusive | 2,913 / 2,384 | .14917 / .14478 | .47619 / .46247 | −$71.78 / $2,455.78 |
| Combined 70–90% | 5,974 / 4,678 | .16826 / .16271 | .51881 / .50309 | −$137.38 / $4,815.38 |

The candidate leaves the incumbent unchanged in these controls. For the fixed >90% sides, one hypothetical contract at each recorded ask plus a per-contract rounded 7% quadratic fee proxy costs **$608.90**, pays $608 and nets **−$0.90 (−0.15%)**; ask +1 cent capped at 99 cents and recomputed fee nets **−$8.02 / $616.02 (−1.30%)**. Forecast changes cannot change the fixed-side return. Quote timing, depth, game identity, settlement, applicable fees and fills were not independently authenticated; this is not realized P&L.

| Sport, high-tail player props | Sides / wins | Candidate = ask / incumbent log loss | Hypothetical net / cost |
|---|---:|---:|---:|
| NBA | 300 / 230 | .47542 / .47737 | −$13.14 / $243.14 |
| NFL | 256 / 214 | .44074 / .44074 | +$4.02 / $209.98 |
| NHL | 175 / 164 | .25774 / .24829 | +$8.22 / $155.78 |

Individual prop types, fits, controls, source hashes and intervals are in [results.json](results.json). The independent [verifier](verify.py) reconstructs the rows and fits using bisection, reconciles R1230 baselines, Brier, log loss and paper costs; its maximum coefficient difference was **0**. Four early training dates were missing; all nine test-date files were present. Reproduce with `python3 -B research/codex_buckwild_2026-11-17/round_1237/score.py` and `python3 -B research/codex_buckwild_2026-11-17/round_1237/verify.py`. The arithmetic checks do not establish real execution or historical data custody.

The latest eligible published December 2 college status check at **8:20 AM PT** reported the only priced game whose scheduled tip had passed, Army–UMBC, in progress; no final was established. Remaining games need finality, independent team/market identity, timing, native settlement and applicable seal checks. R803 is formally **WAITING**, not scored or retired, until its original December 18 noon PT minimum and finality, native settlement and applicable overlap gates. R1209–R1211 already scored crude coaching, fatigue and streak proxies on 12 exposed sides from three games; these did not beat the ask and are not an authenticated forward alt-game-line holdout. No sealed cohort was accessed.

Parlay readiness: **0 new independent forward legs, 0 new 750x+ paper tickets, 0 verified maker payouts, 0 proven positive-EV tickets and 0 new hits**. Gross 750x / 1000x break-even joint probabilities are **0.1333% / 0.1000%**, before costs; calibrated joint probability, actual fill haircut and whole-day totals are unknown. Disk free was approximately **28 GiB**, above the cleanup threshold. A full individual critique of every prior report and complete settled-leg regrade were not performed. Paper only; no bets, orders, RFQs, protected-service changes or push.
