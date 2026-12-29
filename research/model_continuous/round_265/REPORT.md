The strongest counterargument is that all 50 new comparisons come from one game, with repeated strikes and both sides of each contract. The game was already underway before the protocol; recorded asks do not establish fills. This is not evidence of an edge. **Verdict: leave the model unchanged. Confidence: high in the verified counts and calculations; low in generalizing from one game.**

The [protocol](PREREG.md) was committed as `79f591927` before the added outcomes were opened. Applying the unchanged round 192 rules found **50 newly joined exposed real-Kalshi comparisons**, from **25 team-total contracts in 1 NBA game on December 1 Pacific**. There are 25 YES and 25 NO sides, with 25 hits in total. These are game lines, not player props. All **7,086** previously scored sides were retained with **0 changed or missing**. The new comparisons contain **0 held-out OOS sides**.

For the new sides, model versus ask Brier was **0.16339 versus 0.13119**, and log loss was **0.48149 versus 0.41249**. Model minus ask is therefore **+0.03221 Brier** and **+0.06900 log loss**, favoring the ask. Neither a game- nor date-cluster interval is available for one game on one date. Of the 9 new sides in the 70–90% bucket, 7 hit, mean model p **0.79410**, mean ask **0.73556**. Of 3 new sides at 95% or higher, 3 hit, mean model p **0.96906**, mean ask **0.94667**. These bucket counts are not independent trials.

The entire later chronological slice now has **3,668 exposed sides across 19 games and 4 dates**. Model versus ask Brier was **0.14949 versus 0.14804**, and log loss was **0.46071 versus 0.45388**. Model-minus-ask Brier was **+0.00145** (game-cluster 95% interval **[−0.02267, +0.02701]**); log loss was **+0.00683** (**[−0.05374, +0.07102]**). Date-cluster intervals were **[−0.01348, +0.01465]** and **[−0.02097, +0.03982]**, respectively, with only four dates. Whole-cluster resampling used 10,000 draws, seed 192. Positive differences favor the ask; mean p and hit rate for the full slice are mechanically 0.5 because both sides are included.

| Later-slice model probability | Sides | Games / dates | Hits | Mean model p | Mean ask |
|---|---:|---:|---:|---:|---:|
| 0–10% | 365 | 19 / 4 | 16 | 0.05893 | 0.09049 |
| 10–30% | 776 | 19 / 4 | 117 | 0.19792 | 0.21424 |
| 30–50% | 692 | 19 / 4 | 263 | 0.40030 | 0.41558 |
| 50–70% | 694 | 19 / 4 | 430 | 0.59941 | 0.59928 |
| 70–80% | 376 | 19 / 4 | 302 | 0.75036 | 0.75346 |
| 80–90% | 400 | 19 / 4 | 357 | 0.85069 | 0.85000 |
| 90–95% | 230 | 19 / 4 | 217 | 0.92536 | 0.91752 |
| 95–100% | 135 | 18 / 4 | 132 | 0.96785 | 0.95007 |
| 70–90% combined | 776 | 19 / 4 | 659 | 0.80208 | 0.80322 |

The combined row overlaps its component buckets. Later-slice market results are below; intervals resample whole games, not individual strikes.

| Market | Sides / games | Model − ask Brier [95% CI] | Model − ask log loss [95% CI] |
|---|---:|---:|---:|
| Moneyline | 76 / 19 | −0.02588 [−0.11897, +0.05811] | −0.06127 [−0.27475, +0.12732] |
| Spread | 1,254 / 19 | +0.00275 [−0.03556, +0.04138] | +0.01261 [−0.08765, +0.11543] |
| Team total | 1,352 / 18 | +0.00500 [−0.01809, +0.02835] | +0.01425 [−0.04155, +0.07113] |
| Game total | 986 / 17 | −0.00297 [−0.03096, +0.02512] | −0.00545 [−0.07129, +0.05909] |

The earlier training slice contains **17 games**, below the fixed **30-game** minimum, so no shrinkage candidate was fitted. The historical split is exposed, not a prospective test. Source snapshots contain **4,896 forecasts and 4,180 grades**, with **716 forecast-only tickers**, **0 grade-only tickers**, **0 duplicate forecast or grade tickers**, and **1,224 invalid sides** excluded. The [source hashes](source_manifest.json), [analysis](analyze.py), saved cohort and independent [verifier](verify.py) reproduce **7,136 eligible sides** overall. Receipt and schedule timestamps and contract semantics were not independently authenticated.

The November 29 holdout remains blocked under the later queue instruction: **0 newly qualifying held-out OOS comparisons**. The [December 1 reliability refresh](../reliability_2026-11-29/2026-12-01_REFRESH.md) already exists. The frozen live-clock test remains stopped pending new synchronized timed asks: **0 timed live-ask comparisons** were scored. No November 29 live-ticket settlements were opened to fit or choose a rule.

The December 1 freeze was not polled; the next permitted poll is **8:30:07 PM Pacific**, subject to CURRENT 16's new-final gate. Next, score genuinely new eligible grades under the existing protocol or check the freeze after that time when new priced finals are likely. Do not promote or kill the freeze before approximately **400 priced games** are pooled. No models or policies were promoted, and no bets, orders, RFQs, spending, Firecrawl calls, production changes or live-database writes occurred.

VERDICT_SUMMARY: DONE with 50 newly scored exposed real-Kalshi comparisons across 1 game, 0 newly scored prospective comparisons, 0 qualifying November 29 held-out OOS comparisons, 0 timed live-ask comparisons, and 0 models or policies promoted; confidence: high
