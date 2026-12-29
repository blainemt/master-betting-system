# Head coach: another decimal on the same games is not a breakthrough

R1233 correctly warned that fitting repeatedly to the same exposed archive cannot establish an edge. Its event-balanced shrink was effectively tied with the current engine. This round tests a four-day training half-life; it also lands essentially on the previously scored unweighted fit and does not clearly beat the engine. **No model or policy is promoted.**

The [protocol](PREREG.md) was committed as `ba0391dd6` before fitting or scoring. On each November 19–27 test date it fits, separately by sport, `ask + w × (engine p − ask)` using only earlier dated November 6–27 player-prop grades with original p >90%; each training side gets a weight with a fixed four-day half-life. Below or at 90%, the engine is unchanged. The archive, outcomes and model family are **exposed**; a later-date split here is not an untouched holdout or new prospective OOS evidence. The dates of the games do not prove results were known when later historical quotes were recorded. Current engine parameters are applied retrospectively. `MODEL_CAP=0.95` sends a model probability to the ask fallback in applicable cells, rather than setting a universal 95% ceiling.

| Original p >90%; 731 sides, 608 wins, 124 event-day proxies, 9 dates | Mean p | Hit − p | Brier | Log loss |
|---|---:|---:|---:|---:|
| Raw model | 93.52% | −10.35 pp | .15492 | .68481 |
| Four-day decay | 82.23% | +0.94 pp | .12399 | .409127 |
| Recorded ask | 82.03% | +1.14 pp | .12445 | .411162 |
| Current engine | 82.51% | +0.66 pp | .12418 | .409703 |
| R1230 unweighted sport fit | 82.23% | +0.94 pp | .12399 | .409130 |
| R1233 event-balanced sport fit | 82.19% | +0.99 pp | .12410 | .409646 |

Candidate minus ask log loss is **−.002035**, 95% ticker-derived event-day-proxy bootstrap interval **[−.003119, −.001212]**, date interval **[−.003409, −.000760]**. Candidate minus engine is **−.000576 [−.002082, +.000774]** by event proxy and **[−.001471, +.000657]** by date. Candidate minus R1230 is **−.0000027 [−.0000228, +.0000138]** by event proxy; minus R1233 is **−.000519 [−.000930, −.000208]**. Negative favors the candidate. The intervals resample fixed forecasts and omit fitting and repeated-search uncertainty; only nine dates are available and ticker event keys are proxies, not independently authenticated games. They do not establish independent significance or a tradable edge. The scorer clips probabilities to [.001,.999] for log loss; raw extreme-loss comparisons depend on that choice.

All fitted weights were boundary values: NBA zero on all dates; NFL zero, with the engine equal to the ask on its training sides and the tie rule choosing zero; NHL zero on November 19–21 and one thereafter. In particular, the decay did not uncover an interpretable incremental coefficient; it merely changed one NHL date's earlier unweighted fit. Sport results are selected and descriptive:

| High-tail sport / player props | Sides / wins | Candidate / ask log loss | Hypothetical net / cost |
|---|---:|---:|---:|
| NBA | 300 / 230 | .47542 / .47542 | −$13.14 / $243.14 |
| NFL | 256 / 214 | .44074 / .44074 | +$4.02 / $209.98 |
| NHL | 175 / 164 | .24924 / .25774 | +$8.22 / $155.78 |

The [results](results.json) also contain per-market splits, all daily fits, calibration and source hashes. On the 70–<80% control band, 2,294/3,061 hit, raw/ask Brier **.18643/.17976**, raw/ask log loss **.55937/.54174**, hypothetical net/cost **−$65.60/$2,359.60**. On 80–90% inclusive, 2,384/2,913 hit, Brier **.14917/.14478**, log loss **.47619/.46247**, net/cost **−$71.78/$2,455.78**. Combined 70–90%: 4,678/5,974 hit, raw mean p **79.69%**, raw/ask Brier **.16826/.16271**, log loss **.51881/.50309**, net/cost **−$137.38/$4,815.38**. These rows overlap; the candidate retains the existing engine throughout these bands.

For the fixed high-tail population, one hypothetical contract per side costs **$608.90** at the recorded ask plus a rounded 7% quadratic fee proxy, pays $608, and nets **−$0.90 (−0.15%)**. Ask +1 cent capped at 99 cents with fee recomputed nets **−$8.02 on $616.02 (−1.30%)**. Reforecasting the same fixed sides cannot change P&L. The recorded quote time, depth, exact game identities, settlement rules and applicable fees were not authenticated; these are hypothetical dollars, not realized P&L or verified executable fills. Related rungs and players are dependent.

The separate [verifier](verify.py) independently reconstructed rows, solved the weighted objective with bounded minimization, reconciled source hashes and both prior baselines, and checked counts, losses and fee-proxy costs; its maximum fitted-weight difference was zero. Reproduce with `python3 -B research/codex_buckwild_2026-11-17/round_1234/score.py` and then `python3 -B research/codex_buckwild_2026-11-17/round_1234/verify.py`. [Verification](verification.json) does not establish input custody, available prices or fills.

The December 2 college freeze first tipped at 8:00 AM Pacific and awaits its complete final-score evaluation and original identity, actual-start, native settlement and applicable seal checks. R1209–1211 already scored fatigue, streak and coaching proxies on only 12 exposed sides from three later games, each worse than the ask; no sufficiently powered authenticated forward coefficient test is available from those results. Repeating the same split would not add independent evidence. R803 is formally **WAITING**, not scored or retired, until its original December 18 noon Pacific minimum and finality, native rules and applicable overlapping-seal conditions. No protected cohort was opened. The unembargoed main-round reports available in the working tree were read as a corpus; individual substantive critique of every prior round and a complete eligible-leg regrade were not completed. Missing reports and sealed data cannot be reconstructed as evidence.

Parlay readiness: **0 new independent forward legs, 0 new 750x+ paper tickets, 0 authenticated maker payouts, 0 proven positive-EV tickets and 0 new ticket hits**. A 750x/1000x gross payout requires a joint win probability above **0.1333%/0.1000%** before costs. Calibrated joint probability, actual fill haircut and full-day ticket totals remain unknown. Disk had approximately **14 GiB free**; this round created no bulky completed derived files eligible for compression, and other workers' files were not touched. Paper only; no bets, orders, RFQs, tickets, protected-service changes or pushes.
