The strongest counterargument is that the 50 new sides come from only two already-exposed games. Related strikes and both sides share outcomes, and recorded asks do not establish fills. The new sample is too small to generalize. **Verdict: no evidence for promotion. Confidence: high in the verified counts and arithmetic; low in generalizing the result.**

The [protocol](PREREG.md) was committed as `4ba2725d4` before the changed grade outcomes were read. The unchanged round 192 join added **50 exposed real-Kalshi side comparisons across 2 NBA games on December 1 Pacific**: 46 team-total and 4 game-total sides. All **7,536** previously scored sides were retained, with **0 changed and 0 missing**. The 50 new sides had model versus ask Brier **0.08928 versus 0.05804**, and log loss **0.29776 versus 0.23705**; model minus ask was **+0.03124 Brier** and **+0.06070 log loss**, both worse for the model. A two-game interval is not reliable evidence, and a date-cluster interval is unavailable for the one date. In the new 70–90% bucket, **9 of 9** sides hit, with mean model p **0.81177** and mean ask **0.80778**; all **5** new sides at p ≥95% hit, with mean p **0.96677** and mean ask **0.95400**. These are game lines, not player props.

The later chronological slice contains **4,118 exposed sides across 21 games and 4 Pacific dates**. Model versus ask Brier was **0.14719 versus 0.15326**, and log loss **0.45430 versus 0.46649**. Model-minus-ask Brier was **−0.00607**, with 95% whole-game interval **[−0.02965, +0.01834]**; log loss difference was **−0.01219**, interval **[−0.07086, +0.04903]**. Date-cluster intervals were **[−0.03002, +0.00717]** and **[−0.06586, +0.02283]**, respectively, with only four dates. Bootstrap resamples entire games or dates, 10,000 draws, seed 192. Both sides are included, making the overall model mean and hit rate mechanically 0.5.

| Later-slice model p | Sides | Games / dates | Hits | Mean p | Hit rate | Mean ask |
|---|---:|---:|---:|---:|---:|---:|
| 0–10% | 414 | 21 / 4 | 16 | 0.05852 | 0.03865 | 0.09152 |
| 10–30% | 870 | 21 / 4 | 128 | 0.19808 | 0.14713 | 0.21562 |
| 30–50% | 774 | 21 / 4 | 295 | 0.39998 | 0.38114 | 0.41484 |
| 50–70% | 776 | 21 / 4 | 480 | 0.59976 | 0.61856 | 0.60005 |
| 70–80% | 424 | 21 / 4 | 340 | 0.75061 | 0.80189 | 0.75465 |
| 80–90% | 446 | 21 / 4 | 402 | 0.85070 | 0.90135 | 0.84684 |
| 90–95% | 258 | 21 / 4 | 245 | 0.92561 | 0.94961 | 0.91574 |
| 95–100% | 156 | 20 / 4 | 153 | 0.96772 | 0.98077 | 0.94968 |
| 70–90% combined | 870 | 21 / 4 | 742 | 0.80192 | 0.85287 | 0.80191 |

The combined row overlaps its component buckets. The earlier training slice has **17 games**, below the frozen **30-game** minimum, so no shrinkage candidate was fitted. The source snapshot contains **4,896 forecasts and 4,405 grades**, with **491 forecast-only tickers**, **0 grade-only tickers**, **0 duplicate forecast or grade tickers**, and **1,224 invalid sides** excluded. The [manifest](source_manifest.json), [analysis](analyze.py), saved cohort and independent [verifier](verify.py) reproduce **7,586 eligible sides**. Schedule and receipt timestamps and native contract semantics were not independently authenticated. The later slice is an exposed chronological diagnostic, not held-out OOS; no player-prop rows were newly scored.

The November 29 holdout remains blocked under the later queue instruction: **0 newly qualifying November 29 held-out OOS comparisons**. The [December 1 reliability refresh](../reliability_2026-11-29/2026-12-01_REFRESH.md) already exists. The frozen clock test remains stopped pending new synchronized timed asks: **0 timed live-ask comparisons**. The December 1 freeze was not polled; the next permitted poll is **9:32:13 PM Pacific**, with a newly final priced game required before a cumulative update. No November 29 live-ticket settlements were opened to fit or choose a rule.

Next, score genuinely new eligible NBA grades under the unchanged protocol; after its permitted poll time, check the December 1 freeze only under CURRENT 16. Score the sealed December 2 games after settlement and identity verification, keeping unpriced results separate. Do not promote or kill the frozen rule before approximately **400 priced games** are pooled. No models or policies were promoted; no bets, orders, RFQs, spending, Firecrawl calls, production changes, or live-database writes occurred.

VERDICT_SUMMARY: DONE with 50 newly scored exposed real-Kalshi comparisons across 2 games, 0 newly scored prospective comparisons, 0 qualifying November 29 held-out OOS comparisons, 0 timed live-ask comparisons, and 0 models or policies promoted; confidence: high
