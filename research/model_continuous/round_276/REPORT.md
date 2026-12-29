The strongest counterargument is that all 50 new sides come from one already-exposed NBA game. Related strikes and opposite sides share outcomes, and recorded asks do not prove fills. The result cannot establish an edge. **Verdict: no evidence for promotion. Confidence: high in the verified counts and arithmetic; low in generalizing from this game.**

The [protocol](PREREG.md) was committed as `7e21a8d65` before the new grade outcomes were read. Under the unchanged round 192 join, the source added **50 exposed real-Kalshi side comparisons in one NBA game**, all game totals on December 1 Pacific. All **7,586** previously scored sides were retained, with **0 changed and 0 missing**. The new sides' model versus ask Brier scores were **0.09238 versus 0.08827**, and log losses were **0.30304 versus 0.32099**. Model minus ask was **+0.00411 Brier** and **−0.01795 log loss**: the ask was better on Brier and the model was better on log loss. A one-game interval is unavailable. In the new 70–90% bucket, **8 of 8** sides hit, mean model p **0.81055** and mean ask **0.62875**. All **6** new sides at p ≥95% hit, mean model p **0.97208** and mean ask **0.93000**. These are game lines, not player props.

The later chronological slice has **4,168 exposed sides across 21 games and 4 Pacific dates**. Model versus ask Brier was **0.14654 versus 0.15248**, and log loss was **0.45249 versus 0.46475**. Model-minus-ask Brier was **−0.00595**, with 95% whole-game interval **[−0.02935, +0.01820]**; log loss was **−0.01226**, interval **[−0.07021, +0.04807]**. Date-cluster intervals were **[−0.02890, +0.00717]** and **[−0.06428, +0.02283]**, respectively, with only four dates. The bootstrap resamples whole games or dates, 10,000 draws, seed 192. Including both sides makes overall mean p and hit rate mechanically 0.5.

| Later-slice model p | Sides | Games / dates | Hits | Mean p | Hit rate | Mean ask |
|---|---:|---:|---:|---:|---:|---:|
| 0–10% | 423 | 21 / 4 | 16 | 0.05818 | 0.03783 | 0.09241 |
| 10–30% | 878 | 21 / 4 | 128 | 0.19800 | 0.14579 | 0.21720 |
| 30–50% | 782 | 21 / 4 | 299 | 0.40014 | 0.38235 | 0.41560 |
| 50–70% | 784 | 21 / 4 | 484 | 0.59960 | 0.61735 | 0.59931 |
| 70–80% | 427 | 21 / 4 | 343 | 0.75054 | 0.80328 | 0.75307 |
| 80–90% | 451 | 21 / 4 | 407 | 0.85073 | 0.90244 | 0.84508 |
| 90–95% | 261 | 21 / 4 | 248 | 0.92565 | 0.95019 | 0.91464 |
| 95–100% | 162 | 20 / 4 | 159 | 0.96788 | 0.98148 | 0.94895 |
| 70–90% combined | 878 | 21 / 4 | 750 | 0.80200 | 0.85421 | 0.80033 |

The combined row overlaps its component buckets. The earlier training slice has **17 games**, below the frozen **30-game** minimum, so no shrinkage candidate was fitted. The source snapshot has **4,896 forecasts and 4,430 grades**, with **466 forecast-only tickers**, **0 grade-only tickers**, **0 duplicate forecast or grade tickers**, and **1,224 invalid sides** excluded. The [manifest](source_manifest.json), [analysis](analyze.py), saved cohort and independent [verifier](verify.py) reproduce **7,636 eligible sides**; [verification output](verification.json) records the checks. Schedule and receipt timestamps and native contract semantics were not independently authenticated. The later slice is an exposed chronological diagnostic, not held-out OOS; no player-prop rows were newly scored.

The November 29 holdout remains blocked under the later queue instruction: **0 newly qualifying November 29 held-out OOS comparisons**. The [December 1 reliability refresh](../reliability_2026-11-29/2026-12-01_REFRESH.md) already exists. The frozen clock test remains stopped pending new synchronized timed asks: **0 timed live-ask comparisons**. The December 1 prospective freeze was not polled; its next permitted poll is **9:32:13 PM Pacific**, and a newly final priced game is required before updating the cumulative score. No November 29 live-ticket settlements were opened to fit or choose a rule.

Next, score genuinely new eligible NBA grades under the unchanged protocol. After the permitted poll time, check the December 1 freeze under CURRENT 16; score the sealed December 2 games after settlement and identity verification, keeping unpriced results separate. Do not promote or kill the frozen rule before approximately **400 priced games** are pooled. No models or policies were promoted; no bets, orders, RFQs, spending, Firecrawl calls, production changes, or live-database writes occurred.

VERDICT_SUMMARY: DONE with 50 newly scored exposed real-Kalshi comparisons across 1 game, 0 newly scored prospective comparisons, 0 qualifying November 29 held-out OOS comparisons, 0 timed live-ask comparisons, and 0 models or policies promoted; confidence: high
