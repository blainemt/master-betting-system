The strongest counterargument is that these were selected ticket legs with recorded asks, not a prospective, synchronized singles book: individual fills, available size, quote timing, and true order-level fees are unverified. Nine uneven ticket dates, correlated games, and hypothetical fractional contracts make the apparent returns unsuitable for a betting decision. **Verdict: DONE as an exposed paper diagnostic; confidence: high in the reproduced arithmetic, low in generalization. No policy or model was promoted.**

We tested Scout #80's idea that a Brier-inspired allocation might outperform Kelly-like weighting under miscalibration. [Gu et al.](https://arxiv.org/html/2607.06166) derive scoring-rule positions under explicit market assumptions; our long-only, fee-adjusted, selected-side, normalized budget proxy does not satisfy their full setup and does not test their theorem. The [protocol](PREREG.md) was committed as `bad75097f` before this score. Its all-in cost assumes the one-contract rounded 7% taker-fee formula, applied to every fractional share; actual applicable fees, fill sizes, quote age, and order-level rounding may differ. There is no verified execution and this is not actual P&L.

Round 194's already exposed source contains **1,624 paired ticket-leg occurrences**, or **978 distinct date/ticker/side observations across 148 games** after the frozen date-level deduplication. These are reused exposed real-Kalshi comparisons, not newly collected observations. The preregistered model-cap and cost filters retained **386 sides**, **89 games**, **9 ticket dates**, and **330 hits**: 97 NBA, 277 NHL and 12 NFL sides. The selection includes multiple correlated contracts and may include the same contract on different dates. Average model p was **0.87937**, recorded ask **0.83702**, and hit rate **0.85492**. On those 386 sides, model-minus-ask Brier was **+0.00138** and log loss **+0.00390**; positive means worse. These are selected, exposed comparisons and cannot certify an edge.

Each active date receives the same hypothetical $100 allocation. Mean daily returns after the simplified cost are **−3.81%** for Brier-gradient-inspired, **−2.17%** for Kelly-like, and **−5.74%** for equal-dollar. Brier minus Kelly-like was **−1.64 percentage points** with a date-resampled 95% interval **[−2.88, −0.52] pp**; Brier minus equal-dollar was **+1.93 pp** **[+0.04, +3.77] pp**. These intervals describe this tiny selected dataset and do not control for the prior selection of tickets and analysis ideas. No one should infer a reliable future advantage from them.

| Ticket date PT | Selected sides | Brier proxy | Kelly-like | Equal-dollar |
|---|---:|---:|---:|---:|
| Oct 29 | 7 | +28.36% | +28.17% | +22.13% |
| Nov 20 | 1 | +6.38% | +6.38% | +6.38% |
| Nov 21 | 67 | −9.91% | −4.65% | −12.76% |
| Nov 22 | 22 | −10.54% | −7.32% | −12.84% |
| Nov 25 | 35 | +8.02% | +9.07% | +2.96% |
| Nov 26 | 4 | −72.20% | −68.93% | −69.51% |
| Nov 27 | 108 | +0.43% | +2.21% | +0.05% |
| Nov 28 | 133 | +8.49% | +7.98% | +9.61% |
| Nov 30 | 9 | +6.71% | +7.56% | +2.34% |

The few-side dates have the same weight as the larger dates by the frozen rule, and Nov 26 particularly affects the average. [Results and source hashes](results.json), [analysis](analyze.py), and [independent arithmetic check](verify.py) preserve the computation. The grader was not modified. No Nov 29 live-ticket settlements or embargoed capture outcomes were opened.

CURRENT 6 remains OPEN / WAITING: the assigned grade file has **4,080 rows** and SHA-256 `5c9318ba835c830c894798a75aa2a7e9d1d66c23bfd9964041904247800f15f1`, matching round 192; it was not rescored. CURRENT 9 remains OPEN / WAITING: the named unioned historical-tier ledger deliverable with its pass test was not found in the checked local paths; no portfolio API was called. CURRENT 4 remains blocked by the later queue instruction, and the earlier reliability and live-clock reports already exist. No bets, orders, RFQs, spending, live database writes, or production changes occurred.

Next, test sizing only on independently frozen, sufficiently broad future forecasts and executable size-aware asks with actual fee rules, and keep allocation paper-only until then. Do not repeat these exposed legs or infer a promotion from this result.

VERDICT_SUMMARY: DONE with 978 reused exposed real-Kalshi date-side comparisons across 148 games, 386 selected paper sides across 89 games and 9 dates, 0 new held-out OOS comparisons, 0 timed live-ask comparisons, and 0 models or policies promoted; confidence: high
