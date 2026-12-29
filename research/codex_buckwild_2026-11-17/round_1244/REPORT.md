# Head coach: a smaller count is more honest, but these are still old games

R1243's seven-day lag lost to the incumbent on the same repeatedly searched archive. R1238 reported 69 winning fee-clearing sides, but those sides spanned only 30 event proxies. This round scores one deterministic side per event proxy: **30/30 won**, with hypothetical **+$3.72 on $26.28** at recorded asks and fee proxy. The result remains **exposed**, retrospective and unauthenticated. It adds **zero independent forward observations** and does not support promotion or a claim of a profitable edge.

The [protocol](PREREG.md) was committed as `00d5ea5e2` before this round's fit and score. We re-fit R1230/R1238's sport-specific ask-anchored shrink on earlier Nov 6–27 dates for raw player-prop p >90%, then scored Nov 19–27. Both training and evaluation dates, outcomes and model family have been repeatedly examined. Earlier game dates do not prove grades were available at subsequent historical quote times. The current engine is applied retrospectively; `MODEL_CAP=0.95` causes an ask fallback in applicable cells and is not a universal ceiling. Each strategy selects independently where its forecast exceeds the recorded ask plus a rounded-up one-contract 7% quadratic fee proxy, then keeps the lexicographically first ticker/side per date and ticker-derived event. Ticker events are unverified proxies for games.

| Selected raw p >90% | Wins / sides | Event proxies / dates | Forecast / ask Brier | Forecast / ask log loss | Hit minus forecast | Hypothetical net / cost |
|---|---:|---:|---:|---:|---:|---:|
| Tail shrink, one/event | 30 / 30 | 30 / 5 | .01388 / .01901 | .12320 / .14524 | +11.56 pp | +$3.72 / $26.28 (+14.16%) |
| Incumbent, one/event | 54 / 58 | 58 / 8 | .06507 / .06816 | .25587 / .26881 | +6.44 pp | +$4.12 / $49.88 (+8.26%) |
| R1238 tail shrink, all selected sides | 69 / 69 | 30 / 5 | .01296 / .01773 | .11905 / .14039 | +11.20 pp | +$8.27 / $60.73 (+13.62%) |

The first two rows select **different populations**; their metrics and returns are not paired comparisons. The shrink-selected one-per-event sample contains only NHL player-points sides; NBA and NFL contribute none. It has mean candidate p **88.44%** and mean ask **86.53%**. Candidate-minus-ask log loss is **−.02204**, with event-proxy bootstrap 95% interval **[−.02623, −.01855]** and five-date interval **[−.02825, −.01906]**. The event-proxy interval for net per contract is **[$0.1143, $0.1343]**. All observations won: resampling these observations cannot represent unseen losses. These intervals condition on fitted predictions and omit fitting, extensive search and event-identity uncertainty; they cannot establish a forward advantage.

At ask +1¢, with fee recomputed, the original 30 sides hypothetically net **+$3.42 / $26.58**. Reapplying the fee hurdle and one-event rule at the higher price selects **14/14**, net **+$2.01 / $11.99**; it is a different selected population. The incumbent's fixed 58 sides at +1¢ net **+$3.54 / $50.46**; reselecting yields **20/23**, +$0.48 / $19.52. These are price sensitivities, not actual fills. Changing a forecast alone cannot alter a fixed set's dollars.

For the incumbent-selected sample, NBA props were **10/13**, forecast/ask log loss **.57119/.57095**, hypothetical **−$0.44/$10.44**; NHL props were **44/45**, **.16477/.18152**, **+$4.56/$39.44**. No NFL side passed. Incumbent-selected market splits: points **45/46, +$4.71/$40.29**; assists **1/2, −$0.62/$1.62**; points/rebounds/assists **6/7, +$0.57/$5.43**; rebounds **1/1, +$0.16/$0.84**; threes **1/2, −$0.70/$1.70**. These are descriptive, correlated, exposed selections.

| Full frozen test universe by raw model p | Wins / sides | Raw / ask Brier | Raw / ask log loss | Raw hit minus p | Fixed-side hypothetical net / cost |
|---|---:|---:|---:|---:|---:|
| 70–<80% | 2,294 / 3,061 | .18643 / .17976 | .55937 / .54174 | −0.09 pp | −$65.60 / $2,359.60 |
| 80–90% inclusive | 2,384 / 2,913 | .14917 / .14478 | .47619 / .46247 | −2.74 pp | −$71.78 / $2,455.78 |
| Combined 70–90% | 4,678 / 5,974 | .16826 / .16271 | .51881 / .50309 | −1.38 pp | −$137.38 / $4,815.38 |
| >90% | 608 / 731 | .15492 / .12445 | .68481 / .41116 | −10.35 pp | −$0.90 / $608.90 |

These controls contain many related rungs and are not the selected event-limited sample. Recorded quote times, size, settlement terms, exact game identities and actual fills were not independently verified. The price and fee figures are hypothetical one-contract calculations, not realized P&L.

The [results](results.json) contain dated fits, source hashes, selections, controls and market splits. `python3 -B research/codex_buckwild_2026-11-17/round_1244/score.py` reproduces them. The independent [verifier](verify.py) rereads the archive, solves each bounded fit separately, checks selections, costs and scores, and reconciles R1238's source hashes and 69-side baseline; [verification](verification.json) passes with maximum fit-weight difference **5.3×10⁻⁸**. It cannot authenticate provenance or execution.

At approximately 9:26 AM Pacific, ESPN's Dec 2 scoreboard showed the first priced frozen game, UMBC at Army, in progress; the Dec 2 college freeze still required a final, exact-market terminal settlement, identity and original timing gates. R803 remains **WAITING**, not retired, under its published Dec 18 noon Pacific minimum and other original gates. R1209–1211 scored coaching, fatigue and streak proxies on just three exposed later NFL games, not an authenticated forward alt-line holdout. No embargoed cohort was opened. A full individual critique of every prior round and complete settled-leg consolidation were not performed; the sealed-data restrictions and scored-round priority govern this work.

Parlay readiness: **0 new independent forward legs, 0 new 750x+ paper tickets, 0 authenticated maker payouts, 0 proven positive-EV tickets and 0 new hits**. A 750x/1000x gross payout requires joint win chance above **0.1333% / 0.1000%** before costs; neither calibrated joint chance nor actual fill haircut was established. Free disk fluctuated from approximately 23 to 13 GiB; this round created only small derived files, so there was no bulky output of ours to archive. Paper only; no bets, orders, RFQs, tickets, protected-service edits or push.
