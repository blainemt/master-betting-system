The strongest counterargument is that 74 sides from three already-exposed games are highly dependent, and a recorded ask does not prove a fill. The model scored better than the ask in this increment, but this is not evidence of a deployable edge. **Verdict: keep the paper rule unchanged; nothing qualifies for promotion. Confidence: high in the verified counts and arithmetic, low in generalizing from three games.**

The [preregistration](PREREG.md) was committed as `0be344f9d` before inspecting the new outcomes. CURRENT 6 added **74 exposed real-Kalshi side comparisons across 3 games**, all on December 1 Pacific: 72 game-total and 2 moneyline sides. These are newly scored sides, not necessarily newly observed games. All **7,882** previously scored sides were retained, with **0 changed and 0 missing**. New-side model versus recorded ask Brier was **0.11792 versus 0.18690**, and log loss **0.38309 versus 0.53478**: model minus ask **−0.06898 Brier** and **−0.15169 log loss**. The three-game bootstrap intervals are **[−0.11798, −0.00709]** and **[−0.23852, −0.01235]**, respectively; three clusters make these intervals unstable, and there is no date interval from one date. Of **20** new sides with model p in [70%, 90%), **19 hit**, mean p **0.81951**, mean ask **0.84200**. There were **0** new sides at p ≥95%. These are game lines, not player props.

The later chronological slice contains **4,488 exposed sides across 22 games and 4 Pacific dates**. Model versus ask Brier was **0.14558 versus 0.15417**, and log loss **0.45009 versus 0.46870**. Model minus ask Brier was **−0.00859**, 95% game-cluster interval **[−0.03052, +0.01454]**; log loss **−0.01861**, interval **[−0.07304, +0.03940]**. Date-cluster intervals were **[−0.03136, +0.00717]** and **[−0.07074, +0.02283]**, respectively, with only four dates. Intervals resample entire games or dates using 10,000 draws, seed 192. Both-sided average p and hit rate are mechanically 0.5.

| Later-slice model p | Sides | Games / dates | Hits | Mean p | Hit rate | Mean ask |
|---|---:|---:|---:|---:|---:|---:|
| 0–10% | 447 | 22 / 4 | 16 | 0.05865 | 0.03579 | 0.09217 |
| 10–30% | 953 | 22 / 4 | 136 | 0.19738 | 0.14271 | 0.21435 |
| 30–50% | 843 | 22 / 4 | 320 | 0.40008 | 0.37960 | 0.41415 |
| 50–70% | 845 | 22 / 4 | 524 | 0.59968 | 0.62012 | 0.60084 |
| 70–80% | 459 | 22 / 4 | 369 | 0.75059 | 0.80392 | 0.75525 |
| 80–90% | 494 | 22 / 4 | 448 | 0.85096 | 0.90688 | 0.84846 |
| 90–95% | 280 | 22 / 4 | 267 | 0.92563 | 0.95357 | 0.91589 |
| 95–100% | 167 | 21 / 4 | 164 | 0.96769 | 0.98204 | 0.94946 |
| 70–90% | 953 | 22 / 4 | 817 | 0.80262 | 0.85729 | 0.80357 |

The combined bucket overlaps its component buckets. The earlier slice has **17 games**, below the frozen **30-game** minimum, so no shrinkage candidate was fitted. The [source manifest](source_manifest.json), [analysis](analyze.py), saved cohort and [independent verification](verification.json) reproduce **7,956 eligible sides**; **1,224 invalid sides** were excluded. The snapshot contains **4,896 forecasts**, **4,590 grades**, **306 forecast-only tickers**, **0 grade-only tickers**, and **0 duplicate forecast or grade tickers**. The manifest identifies the scored bytes. Schedule and receipt timestamps and native contract semantics were not independently authenticated. The later slice is exposed, not held-out OOS; no player-prop rows were newly scored.

The November 29 holdout remains BLOCKED under the queue's later instruction: **0 newly qualifying November 29 held-out OOS comparisons**. The [December 1 reliability refresh](../reliability_2026-11-29/2026-12-01_REFRESH.md) already exists. The frozen clock test remains stopped pending new synchronized timed asks: **0 timed live-ask comparisons**. No November 29 live-ticket settlements were opened to fit or choose a rule. CURRENT 13 was not polled; its next permitted poll is **10:06:46 PM Pacific**, and a newly final priced game is required before updating the cumulative score. **0 newly scored prospective comparisons** were made.

Next, score genuinely new eligible NBA grades under the unchanged protocol. After the permitted time, check the December 1 freeze under CURRENT 16; score the sealed December 2 games after settlement and identity verification. Make no promote or kill decision on the CBB freeze before approximately **400 priced games** are pooled. No models or policies were promoted; no bets, orders, RFQs, spending, Firecrawl calls, production changes or live-database writes occurred.

VERDICT_SUMMARY: DONE with 74 newly scored exposed real-Kalshi comparisons across 3 games, 0 newly scored prospective comparisons, 0 qualifying November 29 held-out OOS comparisons, 0 timed live-ask comparisons, and 0 models or policies promoted; confidence: high
