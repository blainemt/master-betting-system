# Head coach: the smoother tail still cannot beat the price

R164's discontinuous tail shrink improved raw loss but lost to the market; its next drill was to find a meaningful way past that weakness. This round fitted a gradual transition, yet it too lost to both the recorded ask and the current engine. **NOT_GO for promotion.** The data and outcomes have been repeatedly exposed, so this is not a new independent forward score.

The [protocol](PREREG.md) was committed as `31ce33963` before fitting or scoring. For each Nov 19–27 test date, earlier Nov 6–27 player-prop grades fit a signed coefficient on the movement from raw model p toward the recorded ask. That movement ramps linearly from zero at raw 90% to full effect at 95%, and p at or below 90% is unchanged. Nine fitted weights range from 0.978 to 1.043. This removes the jump at 90% for a fixed ask, but different asks can still produce inconsistent ladders. Earlier game dates do not establish that each grade was available before each subsequent quote. Model and quote timing, game identity, settlement, available depth and actual fills were not authenticated. The current engine parameters were applied retrospectively; its `MODEL_CAP=0.95` falls back to ask in applicable cells, not a universal 95% ceiling.

| Exposed original raw p >90%, 731 sides, 608 hits, 124 ticker-event-day proxies, 9 dates | Mean p | Hit minus p | Brier | Log loss |
|---|---:|---:|---:|---:|
| Raw model | 93.52% | −10.35 pp | .15492 | .68481 |
| Gradual shrink | 84.57% | −1.39 pp | .12531 | .41560 |
| Recorded ask | 82.03% | +1.14 pp | .12445 | .41116 |
| Current engine | 82.51% | +0.66 pp | .12418 | .40970 |

Shrink minus ask log loss is **+.00443**, event-proxy clustered 95% bootstrap interval **[−.00719, +.01703]**; versus incumbent **+.00589 [−.00511, +.01807]**. Date-bootstrap intervals are [−.00435, +.01355] and [−.00271, +.01525]. Two-sided bootstrap sign p is .484 and .316 respectively; BH q is .484 for each in the two-comparison family. Positive differences mean worse than the comparator. The calculations condition on fitted forecasts, use imperfect game proxies and just nine overlapping dates, and exclude fitting and prior-search uncertainty; these exploratory p-values and intervals are not independent evidence of significance or of absence of an effect. Raw log loss clips probabilities to [.001,.999], so extreme misses are sensitive to clipping.

| Original raw band | Sides / hits | Raw mean p / hit | Raw / ask Brier | Raw / ask log loss | Hypothetical net / cost |
|---|---:|---|---|---|---:|
| 70–<80% | 3,061 / 2,294 | 75.03% / 74.94% | .18643 / .17976 | .55937 / .54174 | −$65.60 / $2,359.60 |
| 80–90% inclusive | 2,913 / 2,384 | 84.58% / 81.84% | .14917 / .14478 | .47619 / .46247 | −$71.78 / $2,455.78 |
| 70–90% combined | 5,974 / 4,678 | 79.69% / 78.31% | .16826 / .16271 | .51881 / .50309 | −$137.38 / $4,815.38 |

The paper rule selects the >90% sides when candidate p exceeds recorded ask plus a per-contract rounded 7% quadratic fee proxy. It selects **431 sides, 367 wins and 119 event-day proxies**, costing **$368.55** and netting **−$1.55 (−0.42% ROI)**. Proxy-game clustered 95% interval for net per contract is **[−$0.0477, +$0.0371]**. On the same sides, ask +1¢ with recomputed fee costs **$372.72**, net **−$5.72 (−1.53%)**. These are illustrative prices, not authenticated fills or realized P&L. Buying all 731 high-band sides at ask plus the fee proxy yields **−$0.90 / $608.90 (−0.15%)**; +1¢ yields **−$8.02 / $616.02 (−1.30%)**. A forecast adjustment alone cannot change a fixed set's P&L.

| High-tail player-prop sport | Sides / hits | Shrink / ask log loss | All-side hypothetical net / cost |
|---|---:|---:|---:|
| NBA | 300 / 230 | .49357 / .47542 | −$13.14 / $243.14 |
| NFL | 256 / 214 | .44237 / .44074 | +$4.02 / $209.98 |
| NHL | 175 / 164 | .24275 / .25774 | +$8.22 / $155.78 |

The separate [market splits](results.json) are descriptive, selected and correlated; they establish no sport or market edge. Concurrent R1227 independently reported a similar taper on exactly the same 731 exposed sides. Its taper applies to a fitted sport-offset correction, whereas this round directly fits the tapered ask shift; their agreement is not independent replication. The existence of that parallel work was discovered after this protocol was committed. Do not repeat more variations on these same outcomes as a substitute for new data.

[Verification](verification.json) independently rebuilt the source rows, scanned the entire coefficient interval on a dense grid, and reconciled counts, forecast scores and selected paper net; maximum fitted objective regret against the grid was zero. It does not verify input custody or execution. Reproduce with `python3 -B` on [score.py](score.py) and [verify.py](verify.py).

R1209–R1211 already scored fatigue, streak and coaching proxies on **12 exposed later sides from three games**, and each candidate lost to the ask; they did not constitute a genuinely forward test of measured coefficients. No fresh eligible forward human-factor sample was established here. R803 remains formally **WAITING** until its original December 18 noon PT and all finality, venue-rule and overlap gates; it was not opened or retired. The Dec 2 college freeze awaits finals after its first 8:00 AM PT tip and all original identity and seal conditions. Individual critiques of every historical report and full consolidation were not completed.

Parlay readiness: **0 new independent forward legs, 0 new 750x+ paper tickets, 0 authenticated maker payouts, 0 proven positive-EV tickets and 0 new ticket hits**. Gross 750x/1000x payouts require joint win chances above **0.1333% / 0.1000%** before costs; calibrated joint chance, actual fill haircut and full-day totals remain unknown. Paper only; no bets, orders, RFQs, tickets, protected-service changes or pushes.
