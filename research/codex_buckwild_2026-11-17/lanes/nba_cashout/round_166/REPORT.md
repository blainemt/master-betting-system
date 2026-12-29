# Head coach: waiting skipped a score, but reusing old games does not create an edge

R165 waited despite the manager's instruction to score the player-line tail while college finals were pending. R1230 and R1241 then tested many related fits on the same archive. This round tests a different cross-sport transfer on those same exposed dates. It **does not beat the incumbent or the ask**. Verdict **NOT_GO**, confidence high in the checked arithmetic and low in generalization; no model or policy was promoted.

The [protocol](PREREG.md) was committed as `20a1b7a43` before this round's fit. For each November 19–27 test date and target sport, it fits a weight on `ask + w × (current engine p − ask)` using earlier November 6–27 player-prop grades from the *other* sports, and applies that fit where original model p >90%. Dates, outcomes, and neighboring model families were already heavily **exposed**: this is a chronological split, not an untouched holdout or new independent OOS evidence. An earlier game date does not prove its result was available at a subsequent quote. The incumbent uses today's parameters retrospectively. The engine's `MODEL_CAP=0.95` treats raw model p as missing and falls back to the ask in applicable cells; it is not a universal ceiling.

| Raw p >90%, 731 sides / 608 hits | Mean p | Hit minus p | Brier | Log loss |
|---|---:|---:|---:|---:|
| Raw model | 93.52% | −10.35 pp | .15492 | .68481 |
| Cross-sport fit | 82.17% | +1.00 pp | .12469 | .41186 |
| Recorded ask | 82.03% | +1.14 pp | .12445 | .41116 |
| Current engine | 82.51% | +0.66 pp | .12418 | .40970 |

Candidate minus incumbent log loss **+0.00215**, fixed-prediction ticker event-day-proxy bootstrap 95% interval **[+0.00090, +0.00357]**; date-cluster interval **[+0.00051, +0.00373]**. Candidate minus ask is **+0.00069**, event-proxy interval **[−0.00024, +0.00185]**. Positive favors the comparator. There are 124 ticker-derived event-day proxies and nine dates, with correlated rungs; the proxies are not authenticated games. These intervals exclude fit uncertainty, historical quote/grade availability, and extensive adaptive searching. One primary comparison was declared (local BH family m=1), but no valid confirmatory p or BH-adjusted significance is claimed for this exposed search. The resampling sign fractions in the results file are descriptive, not calibrated p-values.

| Player-prop sport | Wins / sides | Candidate / ask Brier | Candidate / ask log loss | Hypothetical net / cost |
|---|---:|---:|---:|---:|
| NBA | 230 / 300 | .15120 / .15062 | .47711 / .47542 | −$13.14 / $243.14 |
| NFL | 214 / 256 | .13547 / .13547 | .44074 / .44074 | +$4.02 / $209.98 |
| NHL | 164 / 175 | .06345 / .06345 | .25774 / .25774 | +$8.22 / $155.78 |

For NHL the learned cross-sport weight is zero on all test dates; for NFL the incumbent equals ask on these sides. NBA weights vary by date. On the unchanged raw-p controls, 70–<80% had **2,294/3,061** hits, candidate/ask Brier **.17996/.17976**, log loss **.54224/.54174**; 80–90% inclusive had **2,384/2,913**, Brier **.14483/.14478**, log loss **.46251/.46247**. Combined 70–90%: **4,678/5,974**, candidate/ask log loss **.50337/.50309**, candidate hit minus p **−0.74 pp**, hypothetical net **−$137.38 / $4,815.38**. Per-market scores and fit weights appear in [results.json](results.json).

One hypothetical contract per high-tail side at the archived ask plus a rounded-up quadratic 7% fee proxy costs **$608.90**, pays $608, and nets **−$0.90 (−0.15%)**. With ask +1¢ capped at 99¢ and fee recomputed, net is **−$8.02 / $616.02 (−1.30%)**. Reforecasting a fixed set does not change its return. Quote timing, depth, contract rules, grade custody, game identity, fees and fills were not independently authenticated; no actual execution or real profit is implied.

The independent [verifier](verify.py) reconstructed eligible source rows and checked the numerical objectives, all high-tail Brier and log loss, wins, and both fee costs; its independent optimizer matched fitted weights to within **1.8×10⁻⁸**. Reproduce with `python3 -B research/codex_buckwild_2026-11-17/lanes/nba_cashout/round_166/score.py` then the verifier. It cannot authenticate provenance or correct repeated exposure.

At approximately 9:09 AM Pacific, the public ESPN Dec 2 group-50 scoreboard listed **0 finals of 71 events**, with three games in progress. The frozen CBB cohort must be scored when eligible final, identity, native-contract and original gates are satisfied. R1209–1211 already scored fatigue, hot-streak and coaching proxies on 12 previously exposed sides from three later games; all lost to the ask and were too small to establish a forward alt-line effect. The next coefficient drill needs a settled, seal-disjoint forward cohort with pregame feature custody and real asks; do not repeat those unchanged. R803 is formally **WAITING** under its published Dec 18 noon PT and original finality, native-rules and overlapping-seal gates; its data were not opened. The requested full individual critique of every prior report was not completed; protected cohorts remain off limits.

Parlay readiness: **0 new independent forward legs, 0 new 750x+ paper tickets, 0 authenticated maker payouts, 0 proven positive-EV tickets and 0 new hits**. Gross break-even at 750x/1000x is 0.1333%/0.1000% before costs; joint calibration and actual payout haircut are unknown. No orders, bets, RFQs, protected-service changes or push.
