The strongest counterargument is that the 50 new comparisons are 25 contracts from one game, with both sides and related strikes sharing the same outcome. They are exposed to earlier research, and recorded asks do not establish fills. **Verdict: the model was worse than the ask on this addition; leave it unchanged. Confidence: high in the verified counts and arithmetic, low in generalizing from one game.**

The [protocol](PREREG.md) was committed as `63f7ab4c9` before the new outcomes were opened. Applying the unchanged round 192 join found **50 newly scored exposed real-Kalshi sides**, from **25 NBA contracts in one game on December 1 Pacific**: 4 moneyline and 46 spread sides. There were 25 YES and 25 NO sides, with 25 hits. This is new relative to round 267, not necessarily other research lanes. All **7,236** previously scored sides were retained with **0 changed or missing**. None of the new sides qualifies as the November 29 held-out cohort.

| New exposed sides | Sides / games | Model Brier | Ask Brier | Model − ask Brier | Model log loss | Ask log loss | Model − ask log loss |
|---|---:|---:|---:|---:|---:|---:|---:|
| All | 50 / 1 | 0.08491 | 0.05962 | +0.02530 | 0.31754 | 0.24101 | +0.07653 |
| Moneyline | 4 / 1 | 0.22409 | 0.18065 | +0.04344 | 0.64128 | 0.55342 | +0.08786 |
| Spread | 46 / 1 | 0.07281 | 0.04909 | +0.02372 | 0.28939 | 0.21384 | +0.07554 |

Positive model-minus-ask differences favor the ask. Game- and date-cluster intervals cannot be estimated for one game on one date. All **14** new sides in the 70–90% bucket hit; mean model p was **0.81427** and mean ask **0.88857**. There were **0** new sides with p at least 95%.

The later chronological slice now contains **3,818 exposed sides across 20 games and 4 dates**. Model versus ask Brier was **0.14835 versus 0.14764**, and log loss **0.45786 versus 0.45264**. Model-minus-ask Brier was **+0.00072** (game-cluster 95% interval **[−0.02301, +0.02496]**); log loss was **+0.00522** (**[−0.05486, +0.06632]**). Date-cluster intervals were **[−0.01397, +0.01116]** and **[−0.02266, +0.03172]**, respectively, with only four dates. Whole-cluster resampling used 10,000 draws, seed 192. Overall mean p and hit rate are mechanically 0.5 because both sides are included.

| Later-slice model probability | Sides | Games / dates | Hits | Mean model p | Hit rate | Mean ask |
|---|---:|---:|---:|---:|---:|---:|
| 0–10% | 378 | 20 / 4 | 16 | 0.05903 | 0.04233 | 0.09066 |
| 10–30% | 814 | 20 / 4 | 121 | 0.19766 | 0.14865 | 0.21213 |
| 30–50% | 716 | 20 / 4 | 271 | 0.40028 | 0.37849 | 0.41380 |
| 50–70% | 718 | 20 / 4 | 446 | 0.59944 | 0.62117 | 0.60100 |
| 70–80% | 392 | 20 / 4 | 315 | 0.75021 | 0.80357 | 0.75592 |
| 80–90% | 422 | 20 / 4 | 378 | 0.85077 | 0.89573 | 0.85142 |
| 90–95% | 239 | 20 / 4 | 226 | 0.92537 | 0.94561 | 0.91745 |
| 95–100% | 139 | 18 / 4 | 136 | 0.96778 | 0.97842 | 0.94993 |
| 70–90% combined | 814 | 20 / 4 | 693 | 0.80234 | 0.85135 | 0.80543 |

The combined row overlaps its component buckets. These are game lines, not player props. Market results below use game-cluster intervals, keeping repeated strikes and both sides together.

| Market | Sides / games | Model − ask Brier [95% CI] | Model − ask log loss [95% CI] |
|---|---:|---:|---:|
| Moneyline | 80 / 20 | −0.02242 [−0.10932, +0.05830] | −0.05381 [−0.25509, +0.12657] |
| Spread | 1,300 / 20 | +0.00350 [−0.03446, +0.04179] | +0.01484 [−0.08425, +0.11559] |
| Team total | 1,444 / 19 | +0.00158 [−0.02082, +0.02516] | +0.00574 [−0.04811, +0.06358] |
| Game total | 994 / 18 | −0.00231 [−0.02991, +0.02600] | −0.00336 [−0.06716, +0.06170] |

The earlier training slice has **17 games**, below the frozen **30-game** minimum, so no shrinkage candidate was fitted. This chronological split is exposed, not a prospective test. The fingerprinted snapshots contain **4,896 forecasts and 4,255 grades**, with **641 forecast-only tickers**, **0 grade-only tickers**, **0 duplicate forecast or grade tickers**, and **1,224 invalid sides** excluded. The [source manifest](source_manifest.json), [analysis](analyze.py), saved cohort, and independent [verifier](verify.py) reproduce **7,286 eligible sides** overall; [verification output](verification.json) records the checks. Receipt and schedule clocks and native contract semantics were not independently authenticated. No player-prop rows were rescored.

The November 29 holdout remains blocked under the later queue instruction: **0 newly qualifying held-out OOS comparisons**. The [December 1 reliability refresh](../reliability_2026-11-29/2026-12-01_REFRESH.md) already exists. The frozen live-clock paper test remains stopped pending new synchronized timed asks: **0 timed live-ask comparisons** were scored. No November 29 live-ticket settlements were opened to fit or choose a rule. The December 1 freeze was not polled; its next permitted poll is **9:00:34 PM Pacific**, subject to the new-priced-final gate.

Next, score genuinely new eligible NBA grades under the unchanged protocol, or check the freeze after its permitted time when newly priced finals are likely. Do not promote or kill the freeze before approximately **400 priced games** are pooled. No models or policies were promoted; no bets, orders, RFQs, spending, Firecrawl calls, production changes, or live-database writes occurred.

VERDICT_SUMMARY: DONE with 50 newly scored exposed real-Kalshi comparisons across 1 game, 0 newly scored prospective comparisons, 0 qualifying November 29 held-out OOS comparisons, 0 timed live-ask comparisons, and 0 models or policies promoted; confidence: high
