The strongest counterargument is that 92 related sides from three already-exposed NBA games are not 92 independent tests, and a recorded ask does not establish a fill. The incremental model score was better than the ask, but this is too little evidence to establish an edge. **Verdict: keep the paper rule unchanged; nothing qualifies for promotion. Confidence: high in the verified counts and arithmetic, low in generalizing from three games.**

The [preregistration](PREREG.md) was committed as `aa4688a2f` before reading new outcomes. CURRENT 6 added **92 exposed real-Kalshi side comparisons across 3 games**, all on December 1 Pacific: 54 game-total and 38 team-total sides. All **7,790** previously scored sides were retained, with **0 changed and 0 missing**. New-side model versus recorded ask Brier was **0.13039 versus 0.16914**, and log loss **0.40387 versus 0.48856**: model minus ask **−0.03875 Brier** and **−0.08469 log loss**. The three-game bootstrap intervals are **[−0.05446, −0.00342]** and **[−0.11048, −0.02955]**, respectively; three clusters make these intervals unstable and there is no date interval from one date. Of **19** new sides with model p in [70%, 90%), **17 hit**, mean p **0.80258**, mean ask **0.82211**. All **4** new sides at p ≥95% hit, mean p **0.96282**, mean ask **0.95750**. These are game lines, not player props.

The later chronological slice contains **4,414 exposed sides across 22 games and 4 Pacific dates**. Model versus ask Brier was **0.14604 versus 0.15362**, and log loss **0.45121 versus 0.46759**. Model minus ask Brier was **−0.00758**, 95% game-cluster interval **[−0.02982, +0.01574]**; log loss **−0.01638**, interval **[−0.07195, +0.04240]**. Date-cluster intervals were **[−0.02978, +0.00717]** and **[−0.06734, +0.02283]**, respectively, with only four dates. Intervals resample entire games or dates using 10,000 draws, seed 192. Both-sided average p and hit rate are mechanically 0.5.

| Later-slice model p | Sides | Games / dates | Hits | Mean p | Hit rate | Mean ask |
|---|---:|---:|---:|---:|---:|---:|
| 0–10% | 442 | 22 / 4 | 16 | 0.05842 | 0.03620 | 0.09210 |
| 10–30% | 933 | 22 / 4 | 135 | 0.19774 | 0.14469 | 0.21494 |
| 30–50% | 831 | 22 / 4 | 315 | 0.40008 | 0.37906 | 0.41410 |
| 50–70% | 833 | 22 / 4 | 517 | 0.59968 | 0.62065 | 0.60085 |
| 70–80% | 452 | 22 / 4 | 363 | 0.75053 | 0.80310 | 0.75498 |
| 80–90% | 481 | 22 / 4 | 435 | 0.85087 | 0.90437 | 0.84763 |
| 90–95% | 275 | 22 / 4 | 262 | 0.92572 | 0.95273 | 0.91578 |
| 95–100% | 167 | 21 / 4 | 164 | 0.96769 | 0.98204 | 0.94946 |
| 70–90% | 933 | 22 / 4 | 798 | 0.80226 | 0.85531 | 0.80274 |

The combined bucket overlaps its component buckets. The earlier slice has **17 games**, below the frozen **30-game** minimum, so no shrinkage candidate was fitted. The [source manifest](source_manifest.json), [analysis](analyze.py), saved cohort and [independent verification](verification.json) reproduce **7,882 eligible sides**; **1,224 invalid sides** were excluded. The snapshot contains **4,896 forecasts**, **4,553 grades**, **343 forecast-only tickers**, **0 grade-only tickers**, and **0 duplicate forecast or grade tickers**. The manifest identifies the scored bytes. Schedule and receipt timestamps and native contract semantics were not independently authenticated. The later slice is exposed, not held-out OOS.

The November 29 holdout remains BLOCKED under the queue's later instruction; **0 newly qualifying November 29 held-out OOS comparisons** were scored. The [December 1 reliability refresh](../reliability_2026-11-29/2026-12-01_REFRESH.md) already exists. The frozen live-clock test remains stopped pending new synchronized timed asks; **0 timed live-ask comparisons** were scored. No November 29 live-ticket settlements were opened to fit or choose a rule. CURRENT 13 was not polled because the next permitted time was **10:06:46 PM Pacific**; it remains WAITING for a new identity-verified final priced game. **0 new prospective comparisons** were scored this round.

Next, score genuinely new eligible NBA grades under the unchanged protocol. After the permitted time, poll the December 1 freeze only when CURRENT 16 permits; score the sealed December 2 freeze after settlement and identity verification. Make no promote or kill decision on the CBB freeze until approximately 400 priced games are pooled. No models or policies were promoted; no bets, orders, RFQs, spending, Firecrawl calls, production changes or live-database writes occurred.

VERDICT_SUMMARY: DONE with 92 newly scored exposed real-Kalshi comparisons across 3 games, 0 newly scored prospective comparisons, 0 qualifying November 29 held-out OOS comparisons, 0 timed live-ask comparisons, and 0 models or policies promoted; confidence: high
