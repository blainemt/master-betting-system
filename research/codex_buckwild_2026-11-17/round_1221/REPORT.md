# Head coach: another fit that cannot beat the price

R1220 improved raw tail forecasts but lost to the ask and incumbent. R1218's ask-anchored shrink lost on one later-date split. Expanding that shrink across nine test dates gets much closer to the market, but still loses to both benchmarks. **NOT_GO; no model or policy change. Confidence: high in the arithmetic on this archive, low in generalization.** The same grades have been repeatedly researched; there are **zero new independent forward legs**.

The [protocol](PREREG.md) was committed as `e785d6b35` before fitting and scoring. For each Nov 19–27 date the weight on raw model p in `ask + w × (raw p − ask)` was fitted using earlier Nov 6–27 player-prop grades with raw p >90%. Fitted weights were 0, 0.0046, 0, 0, 0, 0.0481, 0.0496, 0.0459 and 0.0419, in chronological order. Training grew from 597 to 1,228 sides. Outcomes and this date split are **exposed**, not an untouched holdout. Earlier game dates do not prove grades were available before the historical decision time. The 103-side Nov 29 mixed-market warning was not reconstructed or opened here.

| Raw p >90%: 731 sides, 608 wins, 124 event-day proxies, 9 dates | Mean p | Hit − p | Brier | Log loss |
|---|---:|---:|---:|---:|
| Raw model | 93.52% | −10.35 pp | .15492 | .68481 |
| Expanding market-anchored shrink | 82.15% | +1.03 pp | .12464 | .41155 |
| Recorded ask | 82.03% | +1.14 pp | .12445 | .41116 |
| Current engine | 82.51% | +0.66 pp | .12418 | .40970 |

Shrink minus ask log loss **+.00038**, ticker-derived event-day cluster 95% interval **[−.00022, +.00130]**; versus incumbent **+.00184 [+ .00015, +.00367]**. Date-cluster intervals are **[+.00002, +.00096]** and **[+.00031, +.00389]**, respectively. Positive is worse. Intervals resample fixed predictions, exclude fitted-weight and repeated-search uncertainty, have only nine overlapping test dates and use event proxies rather than authenticated game identities. Do not interpret them as independent significance tests. The engine uses current parameters retrospectively; `MODEL_CAP=0.95` treats raw p at or above the threshold as missing and falls back to ask in applicable cells, not as a universal ceiling.

| Raw-p band | Sides / wins | Raw / ask mean p | Raw / ask Brier | Raw / ask log loss | Fixed ask + fee proxy net / cost |
|---|---:|---|---|---|---:|
| 70–<80% | 3,061 / 2,294 | 75.03% / 75.30% | .18643 / .17976 | .55937 / .54174 | −$65.60 / $2,359.60 |
| 80–90% inclusive | 2,913 / 2,384 | 84.58% / 82.96% | .14917 / .14478 | .47619 / .46247 | −$71.78 / $2,455.78 |
| Combined 70–90% | 5,974 / 4,678 | 79.69% / 79.03% | .16826 / .16271 | .51881 / .50309 | −$137.38 / $4,815.38 |

The challenger leaves these lower-band probabilities unchanged. Above 90%, paper cost is **$608.90**, payout $608, and net **−$0.90 (−0.15%)**; at ask +1 cent capped at 99 cents and recomputed fee proxy, cost **$616.02** and net **−$8.02 (−1.30%)**. The fee proxy is the per-contract rounded-up 7% quadratic fee; these are illustrative prices and dollars, not verified executions, actual fees or realized P&L. Changing the forecast on a fixed selection does not change its return.

| High-band sport, player props | Sides / wins | Shrink / ask log loss | Paper net / cost |
|---|---:|---:|---:|
| NBA | 300 / 230 | .47668 / .47542 | −$13.14 / $243.14 |
| NFL | 256 / 214 | .44087 / .44074 | +$4.02 / $209.98 |
| NHL | 175 / 164 | .25699 / .25774 | +$8.22 / $155.78 |

Sport and [market](results.json) splits are selected, exposed and correlated. Related player rungs share outcomes; quote capture timing, depth, settlement rules and fills were not independently authenticated. They do not establish an edge. Reproduce with `python3 -B research/codex_buckwild_2026-11-17/round_1221/score.py`; [verify.py](verify.py) independently solves the nine weight score equations and checks the high-band count, Brier, log loss and cost. It does not establish input provenance or execution.

R1209–1211 already scored fatigue, streak and coaching proxies on exposed later-date data; all lost to the ask, with only three test games. They are not a genuinely forward or adequately powered coaching/fatigue study. Dec 2 college awaits finals after its first scheduled 8:00 AM Pacific tip and applicable identity and seal gates. R803 retains its December 18 noon Pacific and other original gates; no sealed set was opened. No fresh cohort was registered. Individual critique of every historical round and comprehensive regrading were not completed. The running scoreboard already has uncommitted changes from other work, so this round's market/sport update is isolated in [SCOREBOARD_ENTRY.md](SCOREBOARD_ENTRY.md).

Parlay readiness: **0 new 750x+ paper tickets, 0 authenticated maker payouts, 0 proven positive-EV tickets and 0 new hits**. Gross 750x/1000x requires joint probability above **0.1333%/0.1000%** before costs; calibrated joint probability, actual fill haircut and full-day ticket totals remain unknown. Free disk was approximately **29 GiB**. Paper only; no bets, orders, RFQs, tickets, protected-service changes or push.
