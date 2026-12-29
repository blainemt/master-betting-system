The strongest counterargument is that all 50 new comparisons come from one game: opposite sides and related lines share outcomes, and recorded asks do not prove fills. They were already exposed to research. **Verdict: leave the model unchanged. Confidence: high in the verified counts and arithmetic, low in generalizing from one game.**

The [protocol](PREREG.md) was committed as `047f2b0c2` before the added outcomes were opened. The unchanged round 192 join found **50 newly scored exposed real-Kalshi sides**, from **25 NBA contracts in one December 1 Pacific game**: 46 team-total and 4 game-total sides. There were 25 YES and 25 NO sides, with 25 hits. “New” means absent from round 270; other research may have seen them. All **7,336** previously scored sides were retained with **0 changed or missing**. None of the new sides qualifies as the November 29 held-out cohort.

| New exposed sides | Sides / games | Model Brier | Ask Brier | Model − ask Brier | Model log loss | Ask log loss | Model − ask log loss |
|---|---:|---:|---:|---:|---:|---:|---:|
| All | 50 / 1 | 0.14542 | 0.24235 | −0.09693 | 0.43349 | 0.70950 | −0.27602 |
| Team total | 46 / 1 | 0.10487 | 0.18861 | −0.08374 | 0.33851 | 0.54207 | −0.20357 |
| Game total | 4 / 1 | 0.61178 | 0.86038 | −0.24860 | 1.52578 | 2.63497 | −1.10919 |

Negative differences favor the model. Game- or date-cluster intervals cannot be estimated for one game on one date. Of the **11** new sides in the 70–90% bucket, **8 hit**; mean model p was **0.78620** and mean ask **0.81545**. Both **2** new sides at p at least 95% hit; mean model p was **0.96302** and mean ask **0.96000**.

The later chronological slice contains **3,918 exposed sides across 20 games and 4 dates**. Model versus ask Brier was **0.14893 versus 0.15033**, and log loss **0.45891 versus 0.45960**. Model-minus-ask Brier was **−0.00140** (game-cluster 95% interval **[−0.02467, +0.02268]**); log loss was **−0.00070** (**[−0.06000, +0.06000]**). Date-cluster intervals were **[−0.01936, +0.01010]** and **[−0.03877, +0.02675]**, respectively, with only four dates. Whole-cluster resampling used 10,000 draws, seed 192. Overall mean model p and hit rate are mechanically 0.5 because both sides are included.

| Later-slice model probability | Sides | Games / dates | Hits | Mean model p | Hit rate | Mean ask |
|---|---:|---:|---:|---:|---:|---:|
| 0–10% | 389 | 20 / 4 | 16 | 0.05916 | 0.04113 | 0.09072 |
| 10–30% | 833 | 20 / 4 | 126 | 0.19791 | 0.15126 | 0.21217 |
| 30–50% | 736 | 20 / 4 | 281 | 0.40032 | 0.38179 | 0.41357 |
| 50–70% | 738 | 20 / 4 | 456 | 0.59941 | 0.61789 | 0.60127 |
| 70–80% | 403 | 20 / 4 | 321 | 0.75033 | 0.79653 | 0.75727 |
| 80–90% | 430 | 20 / 4 | 386 | 0.85061 | 0.89767 | 0.85058 |
| 90–95% | 248 | 20 / 4 | 235 | 0.92555 | 0.94758 | 0.91766 |
| 95–100% | 141 | 19 / 4 | 138 | 0.96772 | 0.97872 | 0.95007 |
| 70–90% combined | 833 | 20 / 4 | 707 | 0.80209 | 0.84874 | 0.80544 |

The combined row overlaps its component buckets. These are game lines, not player props. Market intervals resample whole games, keeping strikes and opposite sides together.

| Market | Sides / games | Model − ask Brier [95% game CI] | Model − ask log loss [95% game CI] |
|---|---:|---:|---:|
| Moneyline | 80 / 20 | −0.02242 [−0.10932, +0.05830] | −0.05381 [−0.25509, +0.12657] |
| Spread | 1,320 / 20 | +0.00361 [−0.03376, +0.04122] | +0.01510 [−0.08229, +0.11536] |
| Team total | 1,520 / 20 | −0.00340 [−0.02689, +0.02093] | −0.00695 [−0.06457, +0.05265] |
| Game total | 998 / 19 | −0.00330 [−0.03036, +0.02503] | −0.00779 [−0.07213, +0.05631] |

The earlier training slice has **17 games**, below the frozen **30-game** minimum, so no shrinkage candidate was fitted. The split is exposed, not a prospective test. The fingerprinted snapshots contain **4,896 forecasts and 4,305 grades**, with **591 forecast-only tickers**, **0 grade-only tickers**, **0 duplicate forecast or grade tickers**, and **1,224 invalid sides** excluded. The [source manifest](source_manifest.json), [analysis](analyze.py), saved cohort and independent [verifier](verify.py) reproduce **7,386 eligible sides** overall; [verification output](verification.json) records the checks. Receipt and schedule clocks and native contract semantics were not independently authenticated. No player-prop rows were rescored.

The November 29 holdout remains blocked under the later queue instruction: **0 newly qualifying held-out OOS comparisons**. The [December 1 reliability refresh](../reliability_2026-11-29/2026-12-01_REFRESH.md) already exists. The frozen live-clock test remains stopped pending new synchronized timed asks: **0 timed live-ask comparisons** were scored. No November 29 live-ticket settlements were opened to fit or choose a rule. The December 1 freeze was not polled; its next permitted poll is **9:00:34 PM Pacific**, subject to the new-priced-final gate.

The live grade file changed again after the saved snapshot; the next round can check those later arrivals under the unchanged protocol. Otherwise check the December 1 freeze after its permitted time when newly priced finals are likely. Do not promote or kill the freeze before approximately **400 priced games** are pooled. No models or policies were promoted, and no bets, orders, RFQs, spending, Firecrawl calls, production changes, or live-database writes occurred.

VERDICT_SUMMARY: DONE with 50 newly scored exposed real-Kalshi comparisons across 1 game, 0 newly scored prospective comparisons, 0 qualifying November 29 held-out OOS comparisons, 0 timed live-ask comparisons, and 0 models or policies promoted; confidence: high
