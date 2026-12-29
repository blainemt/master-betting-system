# Head coach: a price screen without outcomes is not a model

Round 139's 43-game screen found no positive fee-adjusted floor, but it could not score a forecast or prove depth and left its future cohorts sealed. This round drilled a different problem: can an explicitly frozen quote-width-dependent blend beat real Kalshi asks on settled NBA props? The answer on the available, already exposed data is **no**. It improves the existing model's log loss, but remains worse than the ask and its selected positions lose on the fee proxy. Do not confuse a model improvement with an economic edge.

**Verdict: NOT_GO for this fixed blend on the exposed diagnostic; NEEDS_FORWARD_DATA for an independent prospective test. Confidence: high in the computed sample arithmetic, low in any general edge. No model, trading rule or survivor is promoted.** The [preregistration](PREREG.md), [coach prompts](COACH_PROMPTS.md) and copied mass-search reference were committed as `c62611c4a` before examining the study's target prices and outcomes. The sample was already exposed in earlier project research and is neither a fresh holdout nor a basis for OOS promotion.

## What was tested

For each NBA prop with recorded YES and NO asks, midpoint `m=(yes_ask+1−no_ask)/2`, width `w=yes_ask+no_ask−1`, and frozen YES model `p`, the fixed forecast was `m + t*(p−m)`, where `t=.25` if width ≥4¢ and `.75` otherwise. The selection checks both contract directions using the forecast against ask plus `0.07*P*(1−P)`; ties go to YES. Neither coefficient was fitted. Data are the published paper-trial candidates and grade files; each included ticker had both source timestamps before start and within five minutes, an earlier pregame freeze, matching game identity and start, valid asks, and a binary YES grade. Five-minute timestamps do not prove contemporaneous executable orders, model-vintage integrity, displayed depth, contract/settlement identity or fills. No fresh target cohort was captured.

Discovery Nov 6–19 had **11,190 correlated ticker rows, 71 games and 10 recorded days**; later exposed validation Nov 20–28 had **9,616 rows, 59 games and 8 recorded days**. The slice excludes **5,634** ticker candidates without exactly one pair of candidate sides, **1,077** without one binary YES grade and **151** with invalid probabilities or quotes; other missing-day exclusions, if any, appear in [results](results.json). These counts apply in sequence. Multiple rungs and players share games; rows are not independent wagers. Both splits were previously examined by the wider project.

Positive gain favors the blend. The 95% intervals resample games, not independent teams or dates.

| Comparison | Discovery LL gain (95% game CI) | Later validation LL gain (95% game CI) | Discovery BY q |
|---|---|---|---:|
| Ask loss − blend loss | −0.005885 [−0.009948, −0.001982] | −0.003507 [−0.007910, +0.001163] | .00697 |
| Original model loss − blend loss | +0.011806 [+0.008971, +0.015085] | +0.008215 [+0.005242, +0.011041] | 1.04e−10 |

Validation YES calibration was hit **46.50%**, original model **44.34%**, blend **45.09%**, ask **47.87%**; model/blend/ask log loss **.58166/.57344/.56993**, Brier **.19749/.19419/.19281**. Ask is a cost-side price, not necessarily a fair probability. The date-cluster sensitivity for the two validation gains gives 95% intervals [−.008388, +.000540] and [+.005458, +.010474], respectively; eight days are few. The second comparison improves a poor baseline; it does not beat the price or satisfy the forward promotion gate.

## Paper economics and tests

On discovery, **5,204** selected positions had hypothetical ROI **−7.10%** [−10.83%, −3.57%] after the smooth fee proxy. On validation, **4,989** selected positions had ROI **−1.65%** [−5.69%, +2.94%] with **2,257 hits**; selected hit/blend/ask means were **45.24%/49.81%/44.61%**. Repricing every selected leg at +1¢ and recomputing fees gives **−3.75%** [−7.71%, +0.71%]; the rounded fee proxy gives **−2.58%**. None excluded for stress. YES and NO breakdown and sport/market metrics are in the [scoreboard](SCOREBOARD.md). These are hypothetical recorded-price calculations, not realized fills, and do not establish prospective ROI.

Two discovery hypotheses were tested two-sided with game-clustered t tests; BH/BY were applied to the complete **m=2** discovery family. Two validation comparisons and four alternative date-cluster sensitivity computations repeat the same two hypotheses. The [test ledger](TEST_COUNTS.csv) records **4** executed date-split comparisons, 0 newly enumerated mass-search cells, and inherited heterogeneous count **11,400 → 11,404**. The inherited figure is not a unique-cell count or valid global FDR denominator. Market-type and side tables are descriptive slices, not additional significant findings. Any wider adaptive project search is uncorrected.

The [study](study.py), compact [slice](slice.csv.gz), hashed source inventory in results, and [arithmetic verification](verification.json) make the exposed analysis reproducible. The verifier checks formula and loss arithmetic on the saved slice; it does not independently reconstruct source timestamps, settlement mapping or depth. The [prior-report manifest](prior_reports_manifest.json) records mechanical reads and hashes of 725 top-level reports, not 725 substantive reviews. Round 139's and other named holdouts were not opened.

## Next drill

A different fixed rule must be committed before collecting new pregame exact-side asks, timestamped size and independently preserved forecasts, then scored only after terminal settlement. Investigate whether independently measured update asymmetry and quote age, as opposed to a broad spread proxy, predict both directions of repricing and outcomes; do not tune this blend on the validation slices. The preregistered Dec 2–15 forward interval remains unopened and is not itself a captured cohort. Mass-search coverage of sportsbook movement, NBA game lines and more 1–4-way cells remains incomplete.

No round-created 750x+ paper tickets, maker prices, joint forecasts or hits: **0/0/0/0**. Daily system-wide totals and fill haircut are unknown. Gross joint breakeven is **0.133333% at 750x** or **0.100000% at 1000x**, before fees; the gap to a calibrated joint forecast is unknown. No bets, orders, RFQs, venue tickets, pushes, protected-service changes or sealed-pool reads.
