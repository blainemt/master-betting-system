The strongest counterargument is that the new result comes from only **two games**, with both sides of each contract and multiple related strikes repeated. It is exposed historical research, and recorded asks do not establish fills. It cannot establish a market edge. **Verdict: keep the model unchanged; confidence high in the verified counts and arithmetic, low in generalizing from these games.**

The higher-priority CURRENT 6 source gained grades after round 193. Using the fixed [protocol](PREREG.md), committed as `4b482c9de` before reading the newly added outcomes, the unchanged chronological split and calibrated-family stop rule from round 192, this round joined **100 newly scored exposed real-Kalshi sides** across **50 contracts, 2 NBA games and 1 Pacific date (December 1)**. They are 8 moneyline sides and 92 spread sides, consisting of 50 YES and 50 NO sides. The 100 are new relative to the round 192 cohort; overlap with other research lanes was not audited. All began before this round's protocol; **0 are held-out OOS**. The comparison uses recorded same-side native asks, not actual fills.

| New exposed sides | Sides / games | Model Brier | Ask Brier | Model − ask Brier | Model log loss | Ask log loss | Model − ask log loss |
|---|---:|---:|---:|---:|---:|---:|---:|
| All | 100 / 2 | 0.19258 | 0.16580 | +0.02678 | 0.56235 | 0.49520 | +0.06715 |
| Moneyline | 8 / 2 | 0.26869 | 0.20870 | +0.05999 | 0.73094 | 0.60901 | +0.12193 |
| Spread | 92 / 2 | 0.18596 | 0.16207 | +0.02389 | 0.54769 | 0.48530 | +0.06239 |

Positive differences mean the model is worse than the ask. On the new 70–90% sides, **13 of 19 hit**, versus mean model probability **0.81085** and mean ask **0.88421**; there were **0** new 95%+ sides. The two-game bootstrap is too fragile to interpret as a population interval and a date-cluster interval is unavailable from one date. Mean p and hit rate for all 100 are mechanically 0.5 because both complementary sides are included.

The later chronological evaluation now contains **3,568 exposed sides across 19 games and 4 dates**, including the **3,468** previously scored sides. Model versus ask Brier was **0.14946 versus 0.14825**, and log loss was **0.46092 versus 0.45454**. Model-minus-ask Brier was **+0.00121** (95% game-cluster interval **[−0.02366, +0.02750]**) and log loss **+0.00638** (**[−0.05601, +0.07222]**); date-cluster intervals are **[−0.01606, +0.01506]** and **[−0.02575, +0.04134]**, respectively, with only four dates. Intervals use 10,000 resamples with seed 192 and retain all sides within a sampled cluster. The intervals cross zero; the study cannot establish a model advantage.

| Later raw model probability | Sides | Games / dates | Hits | Mean model p | Mean ask |
|---|---:|---:|---:|---:|---:|
| 0–10% | 355 | 19 / 4 | 16 | 0.05904 | 0.09093 |
| 10–30% | 758 | 19 / 4 | 115 | 0.19765 | 0.21398 |
| 30–50% | 670 | 19 / 4 | 252 | 0.40013 | 0.41472 |
| 50–70% | 672 | 19 / 4 | 419 | 0.59957 | 0.59997 |
| 70–80% | 365 | 19 / 4 | 293 | 0.75036 | 0.75296 |
| 80–90% | 393 | 19 / 4 | 350 | 0.85063 | 0.85028 |
| 90–95% | 225 | 19 / 4 | 212 | 0.92534 | 0.91729 |
| 95–100% | 130 | 16 / 3 | 127 | 0.96800 | 0.94954 |
| 70–90% combined | 758 | 19 / 4 | 643 | 0.80235 | 0.80342 |

The 70–90% combined row overlaps the two component rows. These are game lines, not player props. The candidate shrinkage fit remained **unfitted** because the earlier training slice has **17 games**, below the preregistered **30-game** minimum. The previously examined player-prop sample was not rescored. The model and source have been studied before; the old lane's discovery evaluation had its own December 9 embargo, so these exposed results do not preserve blindness for this researcher.

The stable, fingerprinted [forecast and grade snapshots](source_manifest.json) held **4,896 forecasts and 4,130 grades**. There were **766 forecast-only tickers**, **0 grade-only tickers**, **0 duplicate forecast or grade tickers**, and **1,224 invalid sides** excluded. All **6,936** previously retained sides match the saved prior cohort, with **0 changed or missing**; this includes **3,468** earlier training sides. The independent [verifier](verify.py) checks the saved source hashes, pre-start issue and receipt timing, terminal result, joins, all bucket counts, paired scores, and bootstrap intervals; its [output](verification.json) records **7,036 eligible sides** in all. Receipt and schedule clocks and native contract semantics were not independently authenticated, and a saved ask does not prove execution. The source grade file changed again after the snapshot, so its later additions were not included; check them in a subsequent round under the same stop rule.

The separate November 29 holdout remained blocked by the later queue instruction; **0 new qualifying held-out comparisons** were scored. The [December 1 printed reliability refresh](../reliability_2026-11-29/2026-12-01_REFRESH.md) already exists. The frozen [clock paper test](../live_clock_2026-11-29/REPORT.md) remains under the queue's stop rule pending new synchronized timed asks; this round scored **0 live-clock snapshots, 0 live-clock games and 0 timed live-ask comparisons**, with clock-minus-ignore and clock-minus-ask Brier and log-loss differences unavailable. No November 29 live-ticket settlement was opened to fit or choose a rule.

The December 1 CBB freeze was not polled because the last poll began at **8:00:06 PM PT** and the queue requires at least 30 minutes between polls. Next, score newly arrived NBA grades under the unchanged protocol and revisit the CBB freeze no earlier than **8:30:07 PM PT**. Do not promote or kill the CBB freeze before approximately **400 priced games** are pooled. No model or policy was promoted; no production changes, bets, orders, RFQs, spending, Firecrawl calls or live-database writes occurred.

VERDICT_SUMMARY: DONE with 100 newly scored exposed real-Kalshi comparisons across 2 games, 0 newly scored prospective comparisons, 0 qualifying November 29 held-out OOS comparisons, 0 timed live-ask comparisons, and 0 models or policies promoted; confidence: high
