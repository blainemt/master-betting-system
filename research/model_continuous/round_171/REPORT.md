The strongest counterargument is that neither actual quote age nor last-trade time is known here. The apparent interaction is based on an hourly candle endpoint, uses already-exposed markets, and is not evidence that a stale quote creates a tradable edge. There are only eight later test dates, and recorded candle values do not prove an executable offer. **Verdict: no promotion; confidence high in the verified arithmetic, low in any conclusion about the actual quote-age hypothesis.**

The [preregistration](PREREG.md), committed before the analysis as `b0e168e3c`, tested the open quote-age × width lead using the age of a candle endpoint as a proxy. From the previously selected near-even NCAAB total markets in [round 168](../round_168/PREREG.md), 702 earlier games across 20 Pacific dates trained two ridge regressions for the difference between the recorded last trade and the bid/ask midpoint. The second model added the age-proxy × width interaction to the additive model. Neither fit used settlement. The later test comprised **320 exposed real-Kalshi comparisons across 320 games and 8 dates**, with 159 YES settlements. They are not held-out OOS; the same season and cohort were already studied. There were 1,022 eligible games in both periods combined.

On the later games, mean squared error in predicting last-minus-midpoint was 0.000035371 for the additive model and 0.000035308 for the interaction: a difference of **−0.000000063**. That tiny improvement does not establish that the actual quote-age interaction matters. The forecast exercise added each predicted divergence to the midpoint, clipped it to [0.001, 0.999], and scored the same YES settlements:

| Probability | Brier | Log loss |
|---|---:|---:|
| Interaction forecast | 0.249667 | 0.692482 |
| Additive forecast | 0.249651 | 0.692450 |
| Midpoint | 0.249649 | 0.692446 |
| Recorded YES ask | 0.249786 | 0.692720 |

Interaction minus ask was **−0.000119 Brier and −0.000238 log loss**; interaction minus additive was **+0.000016 and +0.000032**. Negative favors the first probability. The preregistration required ten test dates for date-cluster confidence intervals; eight dates do not meet it. No fill, fees, risk-adjusted return or production recommendation follows from these point estimates. The last trade is not known to be simultaneous with the book, and the endpoint is not the quote's timestamp. An independently timed trade and book and an untouched later settlement cohort are needed to test the actual hypothesis.

The saved [cohort](cohort.csv), [results](results.json), and [analysis](analyze.py) record the prices, outcomes and fitted coefficients. The [independent verifier](verify.py) rejoined the selected rows to the prior cohort, checked the split, timestamps, outcomes and scores, and re-solved both fits using augmented least squares; it passed. The prior cohort's verifier checked its recorded quotes and outcomes against the archived source, though this does not prove historical execution.

The Nov 29 [printed reliability report](../reliability_2026-11-29/REPORT.md) already exists. The frozen live-clock paper test was previously performed; this round independently recomputed the saved [round 125 replay](clock_check.json): **484,280 previously scored unpriced snapshots across 1,232 games**, with **0 synchronized live asks**. Clock-minus-ignore Brier was **−0.048765** and log loss **−0.136264**. These are not new live-ask comparisons or proof of a market edge; [round 158](../round_158/REPORT.md) later corrected shot parsing in a 40-game subset. No Nov 29 live ticket settlements were opened. The queue now marks the repeatedly checked Nov 29 holdout BLOCKED, so it was not reopened or scored again; this round adds **0 held-out OOS comparisons** under that protocol.

Nothing was promoted or changed in production. No bets, orders, RFQs, spending, or live database writes were made. Next, test the actual interaction only when independently synchronized book and trade receipts and a later settled cohort exist; do not reclassify this proxy as a forward result.

VERDICT_SUMMARY: DONE with 320 exposed real-Kalshi test comparisons across 320 games and 8 dates, 702 earlier training games, 0 new held-out OOS comparisons, 0 new timed live-ask comparisons, and 0 models or policies promoted; confidence: high
