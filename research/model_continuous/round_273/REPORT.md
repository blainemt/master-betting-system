The strongest counterargument is that 100 new sides represent only two games, not 100 independent tests. Both sides of each contract and related lines share outcomes, the games are already exposed to research, and recorded asks do not establish fills. **Verdict: no evidence for promotion. Confidence: high in the verified counts and arithmetic; low in generalizing the result.**

The [protocol](PREREG.md) was committed as `56a8c8baa` before the new grades were inspected. Under the unchanged round 192 join, the saved snapshot adds **100 exposed real-Kalshi side comparisons across 2 NBA games on December 1 Pacific**: 4 moneyline, 46 spread and 50 game-total sides. All **7,386** previously scored sides were retained, with **0 changed and 0 missing**. These are new to this sequence, not independent held-out outcomes.

| New exposed sides | Sides / games | Model Brier | Ask Brier | Model − ask Brier | Model log loss | Ask log loss | Model − ask log loss |
|---|---:|---:|---:|---:|---:|---:|---:|
| All | 100 / 2 | 0.11745 | 0.23934 | −0.12189 | 0.37770 | 0.67193 | −0.29423 |
| Moneyline | 4 / 1 | 0.16673 | 0.54025 | −0.37352 | 0.52480 | 1.32820 | −0.80340 |
| Spread | 46 / 1 | 0.07798 | 0.14685 | −0.06887 | 0.29247 | 0.43921 | −0.14674 |
| Game total | 50 / 1 | 0.14982 | 0.30036 | −0.15054 | 0.44434 | 0.83352 | −0.38918 |

Negative differences favor the model. A two-game bootstrap is not reliable evidence of generalization; a date-cluster interval is unavailable with one date. For the new sides, **17 of 18** in the 70–90% bucket hit, mean model p **0.80978**, mean ask **0.73111**. All **5** new sides at p ≥95% hit, mean model p **0.96014**, mean ask **0.91800**.

The later chronological slice now contains **4,018 exposed sides across 21 games and 4 dates**. Model versus ask Brier was **0.14814 versus 0.15254**; log loss was **0.45688 versus 0.46489**. Model-minus-ask Brier was **−0.00440** (95% whole-game interval **[−0.02815, +0.02038]**); log loss was **−0.00800** (**[−0.06745, +0.05361]**). Date-cluster intervals were **[−0.02686, +0.00717]** and **[−0.05747, +0.02283]**, respectively, with only four dates. The bootstrap resampled whole games or dates, 10,000 draws with seed 192. The overall model mean and hit rate are mechanically 0.5 because both sides are included.

| Later-slice model p | Sides | Games / dates | Hits | Mean model p | Hit rate | Mean ask |
|---|---:|---:|---:|---:|---:|---:|
| 0–10% | 400 | 21 / 4 | 16 | 0.05914 | 0.04000 | 0.09188 |
| 10–30% | 851 | 21 / 4 | 127 | 0.19774 | 0.14924 | 0.21363 |
| 30–50% | 757 | 21 / 4 | 288 | 0.40030 | 0.38045 | 0.41345 |
| 50–70% | 759 | 21 / 4 | 470 | 0.59944 | 0.61924 | 0.60140 |
| 70–80% | 412 | 21 / 4 | 329 | 0.75067 | 0.79854 | 0.75716 |
| 80–90% | 439 | 21 / 4 | 395 | 0.85067 | 0.89977 | 0.84770 |
| 90–95% | 254 | 21 / 4 | 241 | 0.92558 | 0.94882 | 0.91614 |
| 95–100% | 146 | 20 / 4 | 143 | 0.96746 | 0.97945 | 0.94897 |
| 70–90% combined | 851 | 21 / 4 | 724 | 0.80226 | 0.85076 | 0.80387 |

The combined row overlaps its component buckets. These are game lines, not player props. The earlier training slice contains **17 games**, below the frozen **30-game** minimum, so no shrinkage candidate was fitted. This is an exposed chronological split, not an OOS test. The source snapshots contain **4,896 forecasts and 4,355 grades**, with **541 forecast-only tickers**, **0 grade-only tickers**, **0 duplicate forecast or grade tickers**, and **1,224 invalid sides** excluded. The [manifest](source_manifest.json), [analysis](analyze.py), saved cohort and independent [verifier](verify.py) reproduce **7,486 eligible sides**; [verification output](verification.json) records the checks. Schedule and receipt timestamps and native contract semantics were not independently authenticated. No player-prop rows were rescored.

The Backup Bot [log](../../backup_bot/BACKUP_LOG.md) records the Buckwild offload completed at 6:35 PM Pacific, allowing the read-only source check. The November 29 holdout remains blocked under the later queue instruction: **0 newly qualifying November 29 held-out OOS comparisons**. The [December 1 reliability refresh](../reliability_2026-11-29/2026-12-01_REFRESH.md) already exists. The frozen clock test remains stopped pending new synchronized timed asks: **0 timed live-ask comparisons**. No November 29 live-ticket settlements were opened to fit or choose a rule. The December 1 freeze was not polled; its next permitted poll is **9:32:13 PM Pacific** and requires a newly final priced game before updating the cumulative score.

Next, score genuinely new eligible grades under the unchanged protocol or poll the December 1 freeze after its permitted time. Do not promote or kill the freeze before approximately **400 priced games** are pooled. No models or policies were promoted; no bets, orders, RFQs, spending, Firecrawl calls, production changes, or live-database writes occurred.

VERDICT_SUMMARY: DONE with 100 newly scored exposed real-Kalshi comparisons across 2 games, 0 newly scored prospective comparisons, 0 qualifying November 29 held-out OOS comparisons, 0 timed live-ask comparisons, and 0 models or policies promoted; confidence: high
