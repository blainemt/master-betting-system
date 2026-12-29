The strongest counterargument is that 408 sides come from only two games on one date, including opposite sides and many correlated strikes. The raw model lost to the recorded Kalshi ask on log loss; a better Brier score here is not evidence of a market edge. **Verdict: DONE for this exposed grade increment; confidence: high in the independently checked arithmetic, low in generalizing from two games.**

The [protocol](PREREG.md) was committed as `7b6091262` before the new outcomes were examined. The new [snapshot](source_manifest.json) contains 204 newly graded tickers versus round 284, all with two valid model-and-ask sides. That yields **408 newly joined exposed comparisons**, from **2 games on December 1**, with **204 hits**. The 204 paired binary contracts make the pooled hit rate 50% by construction; it is not a calibration success. These are NBA game lines, not player props. The recorded ask is not a verified fill. The observations were already in a studied forecast cohort and are not held-out OOS.

| Forecast | Brier | Log loss |
|---|---:|---:|
| Recorded model | 0.10846 | 0.36302 |
| Recorded Kalshi ask | 0.11251 | 0.36028 |
| Model minus ask | −0.00405 | +0.00274 |

Lower is better. The fixed 10,000-draw game-cluster bootstrap gives model-minus-ask 95% intervals **[−0.00468, −0.00343]** for Brier and **[+0.00171, +0.00377]** for log loss. They describe resampling only two games and should not be used as reliable population uncertainty. Date-cluster uncertainty is unavailable with one date.

| Model probability | Sides | Games | Hits | Mean model | Hit rate | Mean ask |
|---|---:|---:|---:|---:|---:|---:|
| 0–10% | 33 | 2 | 0 | 7.05% | 0.00% | 6.70% |
| 10–30% | 92 | 2 | 2 | 19.26% | 2.17% | 17.24% |
| 30–50% | 79 | 2 | 26 | 40.29% | 32.91% | 38.97% |
| 50–70% | 79 | 2 | 53 | 59.71% | 67.09% | 62.56% |
| 70–80% | 40 | 2 | 38 | 75.01% | 95.00% | 79.05% |
| 80–90% | 52 | 2 | 52 | 85.15% | 100.00% | 89.15% |
| 90–95% | 28 | 2 | 28 | 92.37% | 100.00% | 95.36% |
| 95–100% | 5 | 1 | 5 | 96.15% | 100.00% | 96.60% |

The combined 70–90% bucket has **92 sides, 90 hits**, mean model **80.74%**, and mean ask **84.76%**. These bucket observations are dependent and far too concentrated to establish calibration. The fixed earlier training window still has **17 games**, below its **30-game** minimum, so no shrinkage candidate was fitted. All **7,956** prior eligible sides remained present and unchanged. The [delta](delta.jsonl), [analysis](analyze.py), [results](results.json), [increment check](increment_verification.json), and separately coded [verification](verification.json) retain the evidence. The saved sources support the recorded timestamps but do not establish a fill or independently authenticate issuance custody.

The [December 2 reliability refresh](../reliability_2026-11-29/2026-12-02_REFRESH.md) already existed. The frozen [clock-aware test](../live_clock_2026-11-29/PREREG.md) remains stopped pending new synchronized player-state and exact-side timed asks; **0 timed live-ask comparisons** were scored. No November 29 live-ticket settlements were opened for fitting or selecting a rule. The November 29 holdout remains blocked under later queue direction; **0 qualifying November 29 held-out OOS comparisons** were newly scored. CURRENT 13 was not polled before its next permitted time of **3:04:27 AM Pacific**; **0 prospective comparisons** were newly scored. Keep the college freeze paper-only and defer its promote-or-kill decision until approximately 400 priced games are pooled.

The new ejection hypothesis was appended to the queue and shared backlog. The backlog already had unrelated uncommitted changes, so its append is left uncommitted to avoid including another job’s work.

Next, leave CURRENT 6 open until new scoreable grades arrive and avoid rescoring this increment. Continue the unchanged college freeze only under its poll gate. No model or policy was promoted; no bets, orders, RFQs, spending, Firecrawl, production changes or live-database writes occurred.

VERDICT_SUMMARY: DONE with 408 newly joined exposed real-Kalshi comparisons across 2 games, 0 newly scored prospective comparisons, 0 qualifying November 29 held-out OOS comparisons, 0 timed live-ask comparisons, and 0 models or policies promoted; confidence: high
