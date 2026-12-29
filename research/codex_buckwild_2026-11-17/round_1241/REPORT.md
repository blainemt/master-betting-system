# Head coach: stop treating another cap on the same games as fresh progress

R1240's pooled cap did not beat the incumbent. A sport-specific fit gives a slightly better score than that pooled cap on the same exposed dates, but still trails the current engine. **NOT_GO: no model or policy change.** A new authenticated forward sample is needed; repeating variations on these outcomes cannot prove an edge.

The [protocol](PREREG.md) was written before this round's fit and score. For each November 19–27 date and sport, it fits an incumbent ceiling on earlier November 6–27 player-prop grades whose original raw model p exceeds 90%, then scores that date. The outcomes, dates, and model family have been repeatedly **exposed**; this is a chronological split, not an untouched held-out or new prospective test. Game dates do not establish that grades were available before later historical quotes. Current engine parameters were applied retrospectively. The existing `MODEL_CAP=0.95` treats raw probabilities at or above its threshold as missing and falls back to the ask in applicable cells; it is not a universal ceiling. This extra cap can also change fallback outputs.

| Original raw p >90%: 731 sides, 608 wins, nine dates | Mean p | Hit minus p | Brier | Log loss |
|---|---:|---:|---:|---:|
| Raw | 93.52% | −10.35 pp | .15492 | .68481 |
| Sport-specific cap | 80.61% | +2.57 pp | .12433 | .41006 |
| Pooled incumbent cap (R1240 method) | 81.06% | +2.11 pp | .12445 | .41091 |
| Recorded ask | 82.03% | +1.14 pp | .12445 | .41116 |
| Current engine | 82.51% | +0.66 pp | .12418 | .40970 |

Candidate minus incumbent log loss is **+.00036**, with fixed-prediction 95% ticker event-day-proxy interval **[−.00804, +.00769]** and date interval **[−.00722, +.00846]**. Candidate minus ask is **−.00110**, proxy interval **[−.00923, +.00595]**. Negative favors candidate. There are 124 ticker-derived event-day proxies, not independently verified games, and only nine dates; intervals omit fitting and repeated-search uncertainty. Fitted sport caps changed 307/731 forecasts, including 30 where the incumbent equaled the ask; equality does not itself prove a fallback path. Caps can break continuity or ladder order.

| Sport, player props | Wins / sides | Candidate / ask Brier | Candidate / ask log loss | Hypothetical net / cost |
|---|---:|---:|---:|---:|
| NBA | 230 / 300 | .15143 / .15062 | .47747 / .47542 | −$13.14 / $243.14 |
| NFL | 214 / 256 | .13540 / .13547 | .44034 / .44074 | +$4.02 / $209.98 |
| NHL | 164 / 175 | .06168 / .06345 | .25021 / .25774 | +$8.22 / $155.78 |

| Original raw-p controls | Wins / sides | Raw / ask Brier | Raw / ask log loss | Hypothetical net / cost |
|---|---:|---:|---:|---:|
| 70–<80% | 2,294 / 3,061 | .18643 / .17976 | .55937 / .54174 | −$65.60 / $2,359.60 |
| 80–90% inclusive | 2,384 / 2,913 | .14917 / .14478 | .47619 / .46247 | −$71.78 / $2,455.78 |
| 70–90% combined | 4,678 / 5,974 | .16826 / .16271 | .51881 / .50309 | −$137.38 / $4,815.38 |

The candidate retains the incumbent in the controls. One hypothetical contract per high-tail side at recorded ask plus rounded 7% quadratic fee costs **$608.90**, pays **$608**, net **−$0.90 (−0.15%)**; an additional cent per ask nets **−$8.02 / $616.02 (−1.30%)**. Reforecasting fixed sides cannot change their returns. Quotes, timing, depth, rules, settlement and fills were not independently authenticated, so these are hypothetical. [Results](results.json) contain market splits, nine fits and source hashes.

The [verifier](verify.py) independently rebuilt source rows, exhaustively checked all 21 sport-specific grid fits, reconciled all high-tail scores and fee cost, and checked baseline scores against R1239; see [verification](verification.json). It does not authenticate provenance, games or execution. Run `python3 -B research/codex_buckwild_2026-11-17/round_1241/score.py` and then `python3 -B research/codex_buckwild_2026-11-17/round_1241/verify.py`. The prereg and report were committed together, so Git alone does not establish their writing order.

At 9:06 AM Pacific, the ESPN scoreboard reported UMBC–Army in progress; no final was available in the group-50 scoreboard. The Dec 2 college freeze remains pending its original finality, identity and contract gates. R1209–1211 already scored coaching, fatigue and streak proxies on 12 exposed sides in three later games; they did not establish a forward alt-line coefficient test. R803 remains WAITING under its existing December 18 noon Pacific and other release gates; it was not opened or retired. No embargoed data were accessed. Individual substantive critiques of all prior rounds and a complete settled-leg regrade were not completed.

Parlay readiness: **0 new independent forward legs, 0 new 750x+ paper tickets, 0 authenticated maker payouts, 0 proven positive-EV tickets, and 0 new ticket hits**. At 750x/1000x, gross payout requires joint win probability above **0.1333%/0.1000%** before costs. Actual joint probability, fill haircut and full-day counts remain unknown. Available disk was about 14 GiB; this round created no bulky derived files eligible for archival. Paper only; no bets, orders, RFQs, tickets, protected-service edits or push.
