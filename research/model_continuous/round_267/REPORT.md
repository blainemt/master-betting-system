The strongest counterargument is that the 50 new comparisons come from only two games, with complementary sides and related strikes repeated. They are exposed historical research, and a recorded ask does not establish a fill. The two games give opposite results. **Verdict: leave the model unchanged. Confidence: high in the verified counts and calculations; low in generalizing from two games.**

The [protocol](PREREG.md) was committed as `a1d60f1cc` before opening the added outcomes. Applying the unchanged round 192 rules found **50 newly joined exposed real-Kalshi comparisons**, from **25 NBA contracts across 2 games on December 1 Pacific**: 42 team-total sides in one game and 8 game-total sides in the other. There are 25 YES and 25 NO sides, with 25 hits. The count is new relative to round 266, not necessarily other lanes. All **7,186** previously scored sides were retained with **0 changed or missing**. None of the new sides qualifies as November 29 held-out OOS.

| New exposed sides | Sides / games | Model Brier | Ask Brier | Model − ask Brier | Model log loss | Ask log loss | Model − ask log loss |
|---|---:|---:|---:|---:|---:|---:|---:|
| All | 50 / 2 | 0.13680 | 0.19013 | −0.05333 | 0.42529 | 0.55007 | −0.12478 |
| Team total | 42 / 1 | 0.14617 | 0.22463 | −0.07846 | 0.43987 | 0.63677 | −0.19691 |
| Game total | 8 / 1 | 0.08761 | 0.00900 | +0.07861 | 0.34876 | 0.09485 | +0.25391 |

Negative differences favor the model. Game-cluster 95% intervals for all new sides were **[−0.07846, +0.07861]** for Brier and **[−0.19691, +0.25391]** for log loss. Two-game resampling is too fragile for a population conclusion; a date interval is unavailable for one date. Of the **12** new sides in the 70–90% bucket, **10 hit**, with mean model p **0.77849** and mean ask **0.82417**. Both **2** new sides at 95% or higher hit, with mean model p **0.96686** and mean ask **0.95000**.

The later chronological slice contains **3,768 exposed sides across 19 games and 4 dates**. Model versus ask Brier was **0.14920 versus 0.14880**, and log loss was **0.45973 versus 0.45545**. Model-minus-ask Brier was **+0.00039** (game-cluster 95% interval **[−0.02309, +0.02532]**); log loss was **+0.00427** (**[−0.05486, +0.06712]**). Date-cluster intervals were **[−0.01572, +0.01063]** and **[−0.02711, +0.03003]**, respectively, with only four dates. Whole-cluster resampling used 10,000 draws, seed 192. Positive differences favor the ask. Overall mean p and hit rate are mechanically 0.5 because both sides are included.

| Later-slice model probability | Sides | Games / dates | Hits | Mean model p | Mean ask |
|---|---:|---:|---:|---:|---:|
| 0–10% | 376 | 19 / 4 | 16 | 0.05893 | 0.09090 |
| 10–30% | 800 | 19 / 4 | 121 | 0.19787 | 0.21356 |
| 30–50% | 707 | 19 / 4 | 270 | 0.40013 | 0.41420 |
| 50–70% | 709 | 19 / 4 | 438 | 0.59959 | 0.60065 |
| 70–80% | 386 | 19 / 4 | 309 | 0.75016 | 0.75479 |
| 80–90% | 414 | 19 / 4 | 370 | 0.85059 | 0.84983 |
| 90–95% | 237 | 19 / 4 | 224 | 0.92540 | 0.91692 |
| 95–100% | 139 | 18 / 4 | 136 | 0.96778 | 0.94993 |
| 70–90% combined | 800 | 19 / 4 | 679 | 0.80213 | 0.80397 |

The combined row overlaps its component buckets. Market intervals below resample whole games, retaining related strikes and both sides together.

| Market | Sides / games | Model − ask Brier [95% CI] | Model − ask log loss [95% CI] |
|---|---:|---:|---:|
| Moneyline | 76 / 19 | −0.02588 [−0.11897, +0.05811] | −0.06127 [−0.27475, +0.12732] |
| Spread | 1,254 / 19 | +0.00275 [−0.03556, +0.04138] | +0.01261 [−0.08765, +0.11543] |
| Team total | 1,444 / 19 | +0.00158 [−0.02082, +0.02516] | +0.00574 [−0.04811, +0.06358] |
| Game total | 994 / 18 | −0.00231 [−0.02991, +0.02600] | −0.00336 [−0.06716, +0.06170] |

The earlier training slice has **17 games**, below the frozen **30-game** minimum, so no shrinkage candidate was fitted. The historical split is exposed, not a prospective test. The snapshots contain **4,896 forecasts and 4,230 grades**, with **666 forecast-only tickers**, **0 grade-only tickers**, **0 duplicate forecast or grade tickers**, and **1,224 invalid sides** excluded. The [source hashes](source_manifest.json), [analysis](analyze.py), saved cohort and independent [verifier](verify.py) reproduce **7,236 eligible sides** overall; [verification output](verification.json) records the counts. Receipt and schedule clocks and native contract semantics were not independently authenticated. No player-prop rows were rescored.

The November 29 holdout remains blocked under the later queue instruction: **0 newly qualifying held-out OOS comparisons**. The [December 1 reliability refresh](../reliability_2026-11-29/2026-12-01_REFRESH.md) already exists. The frozen live-clock paper test remains stopped pending new synchronized timed asks: **0 timed live-ask comparisons** were scored. No November 29 live-ticket settlements were opened to fit or choose a rule.

The December 1 freeze was not polled; the next permitted poll is **8:30:07 PM Pacific**, subject to CURRENT 16's new-priced-final gate. Next, score genuinely new eligible NBA grades under the unchanged protocol or check the freeze after that time when new priced finals are likely. Do not promote or kill the freeze before approximately **400 priced games** are pooled. No models or policies were promoted, and no bets, orders, RFQs, spending, Firecrawl calls, production changes or live-database writes occurred.

VERDICT_SUMMARY: DONE with 50 newly scored exposed real-Kalshi comparisons across 2 games, 0 newly scored prospective comparisons, 0 qualifying November 29 held-out OOS comparisons, 0 timed live-ask comparisons, and 0 models or policies promoted; confidence: high
