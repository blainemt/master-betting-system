The strongest counterargument is that the new results cover only **two games** with repeated strikes and both sides of each contract. The games were already underway before this round's protocol, the source has been researched before, and recorded asks do not establish fills. The result cannot establish a betting edge. **Verdict: leave the model unchanged; confidence high in the checked counts and calculations, low in generalizing from these games.**

The [protocol](PREREG.md) was committed as `19c1999af` before opening the new outcomes. The unchanged round 192 split and round 263 joining rules found **50 newly scored exposed real-Kalshi sides** from **25 contracts, 2 NBA games and 1 Pacific date, December 1**. There were **40 spread sides** from one game and **10 team-total sides** from the other; 25 YES and 25 NO. These are game lines, not player props. The prior player-prop sample was not rescored. **Zero** of the new sides are held-out OOS. Relative to the saved round 263 cohort, all **7,036** previous sides were retained with **0 changed or missing**.

| New exposed sides | Sides / games | Model Brier | Ask Brier | Model − ask Brier | Model log loss | Ask log loss | Model − ask log loss |
|---|---:|---:|---:|---:|---:|---:|---:|
| All | 50 / 2 | 0.13821 | 0.15012 | −0.01191 | 0.42528 | 0.44870 | −0.02342 |
| Spread | 40 / 1 | 0.11063 | 0.09139 | +0.01924 | 0.36094 | 0.31050 | +0.05043 |
| Team total | 10 / 1 | 0.24854 | 0.38504 | −0.13650 | 0.68263 | 1.00146 | −0.31882 |

Negative differences favor the model. The paired game-cluster 95% intervals on all 50 sides were **[−0.13650, +0.01924]** for Brier and **[−0.31882, +0.05043]** for log loss, but two-game resampling cannot support a reliable population conclusion. A date interval is unavailable with one date. On the new 70–90% sides, **9 of 9** hit, mean model p **0.78719**, mean ask **0.85444**; on the new 95%+ sides, **2 of 2** hit, mean p **0.95630**, mean ask **0.99000**.

The later chronological slice now has **3,618 exposed sides across 19 games and 4 dates**. Model versus ask Brier was **0.14930 versus 0.14827**, log loss **0.46043 versus 0.45446**. Model-minus-ask Brier was **+0.00103** (game-cluster 95% interval **[−0.02349, +0.02689]**); log loss was **+0.00597** (**[−0.05559, +0.07105]**). Date-cluster intervals were **[−0.01585, +0.01390]** and **[−0.02563, +0.03858]**, respectively, using only four dates. Whole-cluster resampling used 10,000 draws, seed 192. Positive differences favor the ask. Mean p and hit rate over all sides are mechanically 0.5 because both contract sides are included.

| Later-slice model probability | Sides | Games / dates | Hits | Mean p | Mean ask |
|---|---:|---:|---:|---:|---:|
| 0–10% | 360 | 19 / 4 | 16 | 0.05911 | 0.09033 |
| 10–30% | 767 | 19 / 4 | 115 | 0.19783 | 0.21334 |
| 30–50% | 681 | 19 / 4 | 259 | 0.40038 | 0.41423 |
| 50–70% | 683 | 19 / 4 | 423 | 0.59933 | 0.60047 |
| 70–80% | 370 | 19 / 4 | 298 | 0.75023 | 0.75400 |
| 80–90% | 397 | 19 / 4 | 354 | 0.85058 | 0.85063 |
| 90–95% | 228 | 19 / 4 | 215 | 0.92530 | 0.91794 |
| 95–100% | 132 | 17 / 4 | 129 | 0.96782 | 0.95015 |
| 70–90% combined | 767 | 19 / 4 | 652 | 0.80217 | 0.80402 |

The combined row overlaps its component buckets. The earlier training slice has **17 games**, below the frozen **30-game** minimum, so no shrinkage candidate was fitted. This historical split is exposed, not a new prospective test. The source snapshots contain **4,896 forecasts and 4,155 grades**, with **741 forecast-only tickers**, **0 grade-only tickers**, **0 duplicate forecast or grade tickers**, and **1,224 invalid sides** excluded. The [source hashes](source_manifest.json), [analysis](analyze.py), saved cohort, and independent [verifier](verify.py) allow reproduction; its [output](verification.json) confirms **7,086** eligible sides overall. Receipt and schedule timestamps and contract semantics were not independently authenticated.

The November 29 holdout remains blocked under the later queue instruction; **0 newly qualifying held-out OOS comparisons** were scored. The [December 1 reliability refresh](../reliability_2026-11-29/2026-12-01_REFRESH.md) already exists. The frozen live-clock paper test remains under its stop rule pending new synchronized timed asks: **0 clock snapshots, 0 clock games and 0 timed live-ask comparisons** were scored this round, so clock-minus-ignore and clock-minus-ask Brier and log-loss differences are unavailable. No November 29 live ticket settlements were opened to fit or choose a rule.

The December 1 CBB freeze was not polled: the last poll began at **8:00:06 PM Pacific**, and the next is permitted no earlier than **8:30:07 PM Pacific**. Next, apply this unchanged protocol only when new NBA grades arrive and check the CBB freeze after that gate when new finals are likely. Do not promote or kill the CBB freeze before approximately **400 priced games** are pooled. No models or policies were promoted; no bets, orders, RFQs, spending, Firecrawl calls, production changes or live-database writes occurred.

VERDICT_SUMMARY: DONE with 50 newly scored exposed real-Kalshi comparisons across 2 games, 0 newly scored prospective comparisons, 0 qualifying November 29 held-out OOS comparisons, 0 timed live-ask comparisons, and 0 models or policies promoted; confidence: high
