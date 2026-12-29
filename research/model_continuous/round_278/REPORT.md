The strongest counterargument is that 106 correlated sides from one previously exposed NBA game cannot establish an edge, and the recorded asks do not prove fills. The model was worse than the ask on both scores for these new sides. **Verdict: keep the paper rule unchanged and do not promote. Confidence: high in the verified counts and arithmetic; low in generalizing from one game.**

The [preregistration](PREREG.md) was committed as `3d21d0071` before the new outcomes were read. CURRENT 6 added **106 exposed real-Kalshi comparisons across one NBA game**, all on December 1 Pacific: 2 moneyline, 66 spread and 38 team-total sides. All **7,684** previously scored sides were retained, with **0 changed and 0 missing**. New-side model versus ask Brier was **0.09672 versus 0.09427**, and log loss was **0.34228 versus 0.32045**: model minus ask **+0.00245 Brier** and **+0.02182 log loss**. A one-game interval is unavailable. Of **24** sides with model p in [70%, 90%), **24 hit**, mean p **0.81517**, mean ask **0.87458**. The single side at p ≥95% hit, with p **0.95678** and ask **1.00**. These are game lines, not player props.

The later chronological slice now has **4,322 exposed sides across 22 games and 4 Pacific dates**. Model versus ask Brier was **0.14638 versus 0.15329**, and log loss **0.45222 versus 0.46714**. Model minus ask Brier was **−0.00691**, 95% game-cluster interval **[−0.02969, +0.01684]**; log loss **−0.01493**, interval **[−0.07171, +0.04502]**. Date-cluster intervals were **[−0.02928, +0.00717]** and **[−0.06639, +0.02283]**, respectively, with only four dates. Intervals resample entire games or dates using 10,000 draws, seed 192. Both-sided average p and hit rate are mechanically 0.5. The earlier slice has **17 games**, below the frozen 30-game minimum, so no shrinkage candidate was fitted.

| Later-slice model p | Sides | Games / dates | Hits | Mean p | Hit rate | Mean ask |
|---|---:|---:|---:|---:|---:|---:|
| 0–10% | 432 | 22 / 4 | 16 | 0.05850 | 0.03704 | 0.09218 |
| 10–30% | 914 | 22 / 4 | 133 | 0.19775 | 0.14551 | 0.21525 |
| 30–50% | 814 | 22 / 4 | 308 | 0.40013 | 0.37838 | 0.41424 |
| 50–70% | 816 | 22 / 4 | 507 | 0.59962 | 0.62132 | 0.60067 |
| 70–80% | 443 | 22 / 4 | 356 | 0.75060 | 0.80361 | 0.75463 |
| 80–90% | 471 | 22 / 4 | 425 | 0.85084 | 0.90234 | 0.84722 |
| 90–95% | 269 | 22 / 4 | 256 | 0.92556 | 0.95167 | 0.91532 |
| 95–100% | 163 | 21 / 4 | 160 | 0.96781 | 0.98160 | 0.94926 |
| 70–90% combined | 914 | 22 / 4 | 781 | 0.80225 | 0.85449 | 0.80234 |

The combined bucket overlaps its component buckets. The [source manifest](source_manifest.json), [analysis](analyze.py), saved cohort and [independent verification](verification.json) reproduce **7,790 eligible sides**; **1,224 invalid sides** were excluded. The snapshot contains **4,896 forecasts**, **4,507 grades**, **389 forecast-only tickers**, **0 grade-only tickers**, and **0 duplicate forecast or grade tickers**. The snapshot was taken after the initial changed-file check; the manifest identifies the actual scored bytes. Schedule and receipt timestamps and contract semantics were not independently authenticated. The later slice is exposed, not held-out OOS.

The November 29 holdout remains BLOCKED under the later queue instruction; **0 newly qualifying November 29 held-out OOS comparisons** were scored. The [December 1 reliability refresh](../reliability_2026-11-29/2026-12-01_REFRESH.md) already exists. The frozen live-clock test remains stopped by the later queue direction pending new synchronized timed asks; **0 timed live-ask comparisons** were scored. No November 29 live-ticket settlements were opened to fit or choose a rule. CURRENT 13 was not polled because the next permitted time was **10:06:46 PM Pacific**; it remains WAITING for a new identity-verified final priced game. **0 new prospective comparisons** were scored this round.

The original idea lead was appended to the shared backlog and the queue; the backlog already contained unrelated uncommitted edits, so it was left uncommitted to avoid including another job’s work.

Next, score genuinely new eligible NBA grades under the unchanged protocol. After the permitted time, poll the December 1 freeze only when the CURRENT 16 gate allows it; score the sealed December 2 freeze after settlement and identity verification. Make no promote or kill decision on the CBB freeze until approximately 400 priced games are pooled. No models or policies were promoted; no bets, orders, RFQs, spending, Firecrawl calls, production changes or live-database writes occurred.

VERDICT_SUMMARY: DONE with 106 newly scored exposed real-Kalshi comparisons across 1 game, 0 newly scored prospective comparisons, 0 qualifying November 29 held-out OOS comparisons, 0 timed live-ask comparisons, and 0 models or policies promoted; confidence: high
