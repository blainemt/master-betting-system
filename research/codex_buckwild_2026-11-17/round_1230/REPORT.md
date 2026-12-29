# Head coach: a lower loss on the same games is not a new edge

R1229's pooled shrink landed on the ask on every training date. R1227's taper also lost to the ask and incumbent. The repeated weakness is reuse: this round's sport-specific incumbent shrink gets a slightly lower loss on the same archive, but there are no new independent forward legs. It is an exploratory lead, not a model promotion or proof of profitability.

The [protocol](PREREG.md) was written before fitting. It extends R1229 by fitting a separate nonnegative weight for each sport on the current engine's deviation from the recorded ask. It trains on earlier available Nov 6–27 player-prop grades and scores each Nov 19–27 date. The grades, dates and related model families have been repeatedly exposed; the chronological split is **exposed, not an untouched holdout**. Earlier game dates do not establish that their grades were available at the later historical quote. Current engine parameters are applied retrospectively. `MODEL_CAP=0.95` treats the raw model as missing and falls back to ask in applicable cells; it is not a universal probability ceiling. No engine or parameter was changed.

| Original model p >90%: 731 sides, 608 hits, 124 ticker event-day proxies, nine dates | Mean p | Hit minus p | Brier | Log loss |
|---|---:|---:|---:|---:|
| Raw model | 93.52% | −10.35 pp | .15492 | .68481 |
| Sport-specific shrink | 82.23% | +0.94 pp | .12399 | .40913 |
| Recorded ask / pooled shrink | 82.03% | +1.14 pp | .12445 | .41116 |
| Current engine | 82.51% | +0.66 pp | .12418 | .40970 |

Shrink minus ask log loss is **−.00203**, ticker-event-day-proxy bootstrap 95% interval **[−.00318, −.00123]**, and date-bootstrap interval **[−.00346, −.00075]**. Shrink minus current engine is **−.00057 [−.00212, +.00077]** by event-day proxy and **[−.00149, +.00064]** by date. Negative favors shrink. These intervals resample fixed predictions and omit fitting uncertainty, prior searches and uncertainty in event identity; nine dates and dependent related strikes limit their meaning. They do not justify a significance or independent-OOS claim. Log loss clips p to [.001,.999]; the extreme raw score is sensitive to that choice.

NBA's fitted weight was zero on all nine training dates; NFL's incumbent equaled the ask on training rows, so its weight was unidentified and the prespecified tie rule returned zero. NHL's weight varied from 0 to 1. This variation and the sport breakdown are descriptive on exposed data, not a basis for selecting a sport-specific rule.

| High-band player props | Sides / wins | Shrink / ask / engine log loss | Hypothetical net / cost at ask + fee |
|---|---:|---|---:|
| NBA | 300 / 230 | .47542 / .47542 / .47737 | −$13.14 / $243.14 |
| NFL | 256 / 214 | .44074 / .44074 / .44074 | +$4.02 / $209.98 |
| NHL | 175 / 164 | .24925 / .25774 / .24829 | +$8.22 / $155.78 |

| Original model p | Sides / wins | Raw / ask / engine log loss | Hypothetical net / cost at ask + fee |
|---|---:|---|---:|
| 70–<80% | 3,061 / 2,294 | .55937 / .54174 / .54224 | −$65.60 / $2,359.60 |
| 80–90% inclusive | 2,913 / 2,384 | .47619 / .46247 / .46251 | −$71.78 / $2,455.78 |
| 70–90% combined | 5,974 / 4,678 | .51881 / .50309 / .50337 | −$137.38 / $4,815.38 |

The candidate leaves the engine unchanged in these control bands. In the high-band fixed population, buying one hypothetical contract per side at recorded ask plus a per-contract rounded 7% quadratic fee proxy costs **$608.90**, pays $608 and nets **−$0.90 (−0.15%)**; ask +1 cent capped at 99 cents and recomputed fee nets **−$8.02 on $616.02 (−1.30%)**. Altering the forecast on fixed sides cannot change their return. Prices, depth, timing, settlement rules and game identity were not independently authenticated; these are not actual fills or realized P&L. [Results](results.json) give individual markets, dates, source hashes and fitted weights.

The separate [verifier](verify.py) independently reconstructed source rows and fitted weights via bisection; it matched all 731 sides, 608 wins, losses, Brier scores and both fee-proxy costs, with maximum weight difference <1.3×10⁻¹⁵. It does not establish forecast custody or execution. Reproduce with `python3 -B research/codex_buckwild_2026-11-17/round_1230/score.py` and `python3 -B research/codex_buckwild_2026-11-17/round_1230/verify.py`. The prereg and report are committed together, so Git alone does not establish their writing order.

The higher-priority Dec 2 college freeze's first recorded tip was 8:00 AM Pacific; at 8:06 AM Pacific, a read-only ESPN scoreboard query returned 71 games: two in progress and 69 pregame, with no finals. Its independent identity, actual start, contract and finality checks remain required. R1209–R1211 already scored rest, hot-streak and coaching proxies on only three exposed later games, all worse than the ask; they are not an adequately powered forward coefficient test. Do not repeat those unchanged. R803 remains formally **WAITING** for its original Dec 18 noon Pacific and all finality, native-rule and overlapping-seal gates; no protected cohort was opened or retired. The requested individual critique of every historic report and complete regrading were not completed; many round reports are absent from the working tree and protected sets remain off limits.

Parlay readiness: **0 new independent forward legs, 0 new 750x+ paper tickets, 0 authenticated maker payouts, 0 proven positive-EV tickets and 0 new ticket hits**. A 750x/1000x gross payout requires joint win probability above **0.1333% / 0.1000%** before costs; calibrated joint and actual haircut are unknown. Free disk varied from approximately **14 GiB** to **28 GiB** during this round; this round generated no bulky completed derived files to compress, and files belonging to other work were left alone. Paper only; no bets, orders, RFQs, tickets, protected-service changes or pushes.
