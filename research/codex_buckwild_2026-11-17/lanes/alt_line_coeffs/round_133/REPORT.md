# Round 133 — college team-total matchup × baseline-favorite orientation

## Head-coach review

Round 132 found no detectable value from a fatigue-by-form interaction; its exposed, unpriced history could not establish a betting edge. This round tested the separate matchup interaction against a comparator already containing both main effects. The changes in score are tiny and neither survives correction.

## NOT_GO — no detectable improvement

This **exploratory, exposed, unpriced** 2020–21 college study used monthly expanding walk-forward fits for January–March 2021, after December training. The evaluation covered **10,660 manufactured 65+ and 80+ team-total events in 2,665 games**. YES and NO are exact complements and count as one event. The model used an opponent's prior scoring allowed and an indicator of the side favored by the baseline; the interaction is a proxy, not a test of independently selected YES and NO contracts.

Negative differences favor adding the interaction. Intervals are paired 95% whole-game bootstrap intervals; p-values are Holm-adjusted over both metrics.

| Metric | Main effects | With interaction | Difference [95% game CI] | Holm p |
|---|---:|---:|---:|---:|
| Log loss | 0.54580994 | 0.54578669 | −0.00002325 [−0.00012237, +0.00007760] | 1.000 |
| Brier | 0.18253515 | 0.18252468 | −0.00001046 [−0.00005053, +0.00003193] | 1.000 |

The final-fold interaction coefficient was **+0.07256** on the log-odds scale per unit of the product feature, with a conditional training-game bootstrap 95% interval **[−0.02111, +0.15770]**, from 200 successful refits. It is not a causal estimate. See [results.json](results.json) for fold sizes, coefficients and source hash.

This is the interaction family's second identified scored look (R118 was first) and the third overlapping look on the R131 sample, which is now **closed**. The earlier family result is not an independent confirmation. The absence of a significant gain is not proof of zero effect. The intervals condition on fitted predictions and do not fully cover model fitting, repeated teams, shared dates, historical revisions or the wider adaptive search. Opponent points allowed mixes pace, schedule and defense. The archive does not authenticate the receipt time of historical data. Thresholds were manufactured; no matched Kalshi ask, actual contract, fill or settlement price was available. Market loss, +1-cent stress, fee-adjusted ROI, calibrated selected-leg hit rates and 750x+ ticket economics remain unknown. No change was promoted or wired.

## Custody and next drill

The [preregistration](PREREG.md) was committed as `5c42f8828`, and the planned look was registered before scoring. The [scorer and six synthetic checks](test_study.py) were committed as `5be33ea84` before the single run; all six checks passed. [Look records](LOOK_RECORDS.jsonl) preserve the planned and scored registrations; the shared ledger has pre-existing unrelated modifications and was appended without committing them. The source hash matched the frozen R131 archive.

Do not reopen this sample. Further work requires an eligible distinct question and sample under the family cap, and a separately timed, priced forward comparison before any betting claim.
