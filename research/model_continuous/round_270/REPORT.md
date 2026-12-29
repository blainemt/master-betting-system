The strongest counterargument is that all 50 new comparisons come from one game, with complementary sides and related strikes sharing outcomes. The recorded asks do not establish fills, and these games have already been exposed to research. **Verdict: leave the model unchanged. Confidence: high in the verified counts and arithmetic; low in generalizing from one game.**

The [protocol](PREREG.md) was committed as `a841e61bd` before opening the added outcomes. The unchanged round 192 join found **50 newly scored exposed real-Kalshi sides** from **25 NBA contracts in one game on December 1 Pacific**: 20 spread and 30 team-total sides. There were 25 YES and 25 NO sides, with 25 hits. “New” means absent from round 269; other research may have seen them. All **7,286** earlier sides were retained with **0 changed or missing**. None of the new sides qualifies as November 29 held-out OOS.

| New exposed sides | Sides / games | Model Brier | Ask Brier | Model − ask Brier | Model log loss | Ask log loss | Model − ask log loss |
|---|---:|---:|---:|---:|---:|---:|---:|
| All | 50 / 1 | 0.19620 | 0.26368 | −0.06748 | 0.56383 | 0.74086 | −0.17703 |
| Spread | 20 / 1 | 0.14804 | 0.13678 | +0.01127 | 0.44720 | 0.41524 | +0.03196 |
| Team total | 30 / 1 | 0.22830 | 0.34828 | −0.11998 | 0.64159 | 0.95795 | −0.31636 |

Negative differences favor the model. Game- and date-cluster intervals cannot be estimated from one game on one date. Of the **8** new sides in the 70–90% bucket, **6 hit**; mean model p was **0.79872**, mean ask **0.79250**. There were **0** new sides at p at least 95%.

The later chronological slice now contains **3,868 exposed sides across 20 games and 4 dates**. Model versus ask Brier was **0.14897 versus 0.14914**, and log loss **0.45923 versus 0.45637**. Model-minus-ask Brier was **−0.00016** (game-cluster 95% interval **[−0.02376, +0.02383]**); log loss was **+0.00286** (**[−0.05664, +0.06289]**). Date-cluster intervals were **[−0.01617, +0.01010]** and **[−0.02901, +0.02675]**, respectively, with only four dates. Whole-cluster resampling used 10,000 draws, seed 192. Overall mean model p and hit rate are mechanically 0.5 because both sides are included.

| Later-slice model probability | Sides | Games / dates | Hits | Mean model p | Hit rate | Mean ask |
|---|---:|---:|---:|---:|---:|---:|
| 0–10% | 381 | 20 / 4 | 16 | 0.05909 | 0.04199 | 0.09029 |
| 10–30% | 822 | 20 / 4 | 123 | 0.19769 | 0.14964 | 0.21229 |
| 30–50% | 730 | 20 / 4 | 278 | 0.40024 | 0.38082 | 0.41356 |
| 50–70% | 732 | 20 / 4 | 453 | 0.59949 | 0.61885 | 0.60127 |
| 70–80% | 396 | 20 / 4 | 317 | 0.75025 | 0.80051 | 0.75606 |
| 80–90% | 426 | 20 / 4 | 382 | 0.85069 | 0.89671 | 0.85108 |
| 90–95% | 242 | 20 / 4 | 229 | 0.92547 | 0.94628 | 0.91822 |
| 95–100% | 139 | 18 / 4 | 136 | 0.96778 | 0.97842 | 0.94993 |
| 70–90% combined | 822 | 20 / 4 | 699 | 0.80231 | 0.85036 | 0.80530 |

The combined row overlaps its component buckets. These are game lines, not player props. Market intervals resample whole games, keeping strikes and opposite sides together.

| Market | Sides / games | Model − ask Brier [95% CI] | Model − ask log loss [95% CI] |
|---|---:|---:|---:|
| Moneyline | 80 / 20 | −0.02242 [−0.10932, +0.05830] | −0.05381 [−0.25509, +0.12657] |
| Spread | 1,320 / 20 | +0.00361 [−0.03376, +0.04122] | +0.01510 [−0.08229, +0.11436] |
| Team total | 1,474 / 20 | −0.00089 [−0.02374, +0.02276] | −0.00082 [−0.05655, +0.05693] |
| Game total | 994 / 18 | −0.00231 [−0.02991, +0.02600] | −0.00336 [−0.06716, +0.06170] |

The earlier training slice has **17 games**, below the frozen **30-game** minimum, so no shrinkage candidate was fitted. This split is exposed, not a prospective test. The fingerprinted snapshots contain **4,896 forecasts and 4,280 grades**, with **616 forecast-only tickers**, **0 grade-only tickers**, **0 duplicate forecast or grade tickers**, and **1,224 invalid sides** excluded. The [source manifest](source_manifest.json), [analysis](analyze.py), saved cohort, and independent [verifier](verify.py) reproduce **7,336 eligible sides** overall; [verification output](verification.json) records the checks. Receipt and schedule clocks and native contract semantics were not independently authenticated. No player-prop rows were rescored.

The November 29 holdout remains blocked under the later queue instruction: **0 newly qualifying held-out OOS comparisons**. The [December 1 reliability refresh](../reliability_2026-11-29/2026-12-01_REFRESH.md) already exists. The frozen live-clock test remains stopped pending new synchronized timed asks: **0 timed live-ask comparisons** were scored. No November 29 live-ticket settlements were opened to fit or choose a rule. The December 1 freeze was not polled; its next permitted poll is **9:00:34 PM Pacific**, subject to the new-priced-final gate.

Next, score genuinely new eligible grades under the unchanged protocol, or check the December 1 freeze after its permitted time when newly priced finals are likely. Do not promote or kill that freeze before approximately **400 priced games** are pooled. No models or policies were promoted; no bets, orders, RFQs, spending, Firecrawl calls, production changes, or live-database writes occurred.

VERDICT_SUMMARY: DONE with 50 newly scored exposed real-Kalshi comparisons across 1 game, 0 newly scored prospective comparisons, 0 qualifying November 29 held-out OOS comparisons, 0 timed live-ask comparisons, and 0 models or policies promoted; confidence: high
