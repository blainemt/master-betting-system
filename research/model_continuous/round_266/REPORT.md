The strongest counterargument is that the 50 new comparisons come from only two games, with complementary sides and related strikes repeated. This is exposed historical research, and a recorded ask is not a fill. The small addition favors the model, but it does not establish an edge. **Verdict: leave the model unchanged. Confidence: high in the verified counts and calculations; low in generalizing from these games.**

Under the [protocol](PREREG.md), committed as `2db8b66fd` before opening the added outcomes, the unchanged round 192 rules joined **50 newly scored exposed real-Kalshi comparisons**, from **25 NBA team-total contracts in 2 games on December 1 Pacific**. They contain 25 YES and 25 NO sides and 25 hits. The count is new relative to round 265, not necessarily to other research lanes. All **7,136** previously scored sides were retained with **0 changed or missing**. These comparisons include **0 qualifying November 29 held-out OOS sides**.

For the new sides, model versus recorded same-side ask Brier was **0.13977 versus 0.16341**, and log loss was **0.42168 versus 0.47586**. Model minus ask was **−0.02364 Brier** and **−0.05418 log loss**; negative favors the model. A two-game bootstrap is too fragile for a reliable population claim, and a date-cluster interval is unavailable for one date. Of the **12** new sides in the 70–90% bucket, **10 hit**, with mean model p **0.82940** and mean ask **0.83250**. Both **2** new sides at 95% or higher hit, with mean model p **0.96415** and mean ask **0.94000**.

The full later chronological slice contains **3,718 exposed sides across 19 games and 4 dates**. Model versus ask Brier was **0.14936 versus 0.14825**, and log loss was **0.46019 versus 0.45418**. Model-minus-ask Brier was **+0.00111** (game-cluster 95% interval **[−0.02265, +0.02629]**); log loss was **+0.00601** (**[−0.05387, +0.06929]**). Date-cluster intervals were **[−0.01396, +0.01315]** and **[−0.02253, +0.03612]**, respectively, with only four dates. Whole-cluster resampling used 10,000 draws, seed 192. Positive differences favor the ask; overall mean p and hit rate are mechanically 0.5 because both sides are included.

| Later-slice model probability | Sides | Games / dates | Hits | Mean model p | Mean ask |
|---|---:|---:|---:|---:|---:|
| 0–10% | 371 | 19 / 4 | 16 | 0.05895 | 0.09081 |
| 10–30% | 788 | 19 / 4 | 119 | 0.19751 | 0.21395 |
| 30–50% | 699 | 19 / 4 | 267 | 0.40025 | 0.41526 |
| 50–70% | 701 | 19 / 4 | 433 | 0.59946 | 0.59960 |
| 70–80% | 379 | 19 / 4 | 304 | 0.75031 | 0.75351 |
| 80–90% | 409 | 19 / 4 | 365 | 0.85085 | 0.85015 |
| 90–95% | 234 | 19 / 4 | 221 | 0.92540 | 0.91731 |
| 95–100% | 137 | 18 / 4 | 134 | 0.96780 | 0.94993 |
| 70–90% combined | 788 | 19 / 4 | 669 | 0.80249 | 0.80367 |

The combined row overlaps its component buckets. Market results below use game-cluster intervals, retaining all strikes and both sides within each resampled game.

| Market | Sides / games | Model − ask Brier [95% CI] | Model − ask log loss [95% CI] |
|---|---:|---:|---:|
| Moneyline | 76 / 19 | −0.02588 [−0.11897, +0.05811] | −0.06127 [−0.27475, +0.12732] |
| Spread | 1,254 / 19 | +0.00275 [−0.03556, +0.04138] | +0.01261 [−0.08765, +0.11543] |
| Team total | 1,402 / 19 | +0.00398 [−0.01824, +0.02730] | +0.01181 [−0.04196, +0.06893] |
| Game total | 986 / 17 | −0.00297 [−0.03096, +0.02512] | −0.00545 [−0.07129, +0.05909] |

The earlier training slice contains **17 games**, below the fixed **30-game** minimum, so no shrinkage candidate was fitted. The historical split is exposed, not a prospective test. The snapshots contain **4,896 forecasts and 4,205 grades**, with **691 forecast-only tickers**, **0 grade-only tickers**, **0 duplicate forecast or grade tickers**, and **1,224 invalid sides** excluded. The [source hashes](source_manifest.json), [analysis](analyze.py), saved cohort and independent [verifier](verify.py) reproduce **7,186 eligible sides** overall. Receipt and schedule timestamps and native contract semantics were not independently authenticated. No player-prop rows were rescored.

The November 29 holdout remains blocked under the later queue instruction: **0 newly qualifying held-out OOS comparisons**. The [December 1 reliability refresh](../reliability_2026-11-29/2026-12-01_REFRESH.md) already exists. The frozen live-clock test remains stopped pending new synchronized timed asks: **0 timed live-ask comparisons** were scored. No November 29 live-ticket settlements were opened to fit or choose a rule.

The December 1 freeze was not polled; the next permitted poll is **8:30:07 PM Pacific**, subject to CURRENT 16's new-priced-final gate. Next, score genuinely new eligible grades under the unchanged protocol or check the freeze after that time when new priced finals are likely. Do not promote or kill the freeze before approximately **400 priced games** are pooled. No models or policies were promoted, and no bets, orders, RFQs, spending, Firecrawl calls, production changes or live-database writes occurred.

VERDICT_SUMMARY: DONE with 50 newly scored exposed real-Kalshi comparisons across 2 games, 0 newly scored prospective comparisons, 0 qualifying November 29 held-out OOS comparisons, 0 timed live-ask comparisons, and 0 models or policies promoted; confidence: high
