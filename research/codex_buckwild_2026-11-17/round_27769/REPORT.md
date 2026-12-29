# Round 27769 — shared kicker opportunity joint equation

## Head-coach review

R27768's fixed negative-dependence kicker model made both scores worse and underpredicted the event. Earlier rounds frequently recycled exposed observations, relied on weak baselines, or treated status checks as progress. A paper model needs honest joint calibration and evidence against actual prices; this round supplies only an historical test. The prereg considers six ideas, and selects the idea bank's kicker opportunity / made-versus-missed relationship for one fixed comparison.

## Result

The [preregistration](PREREG.md) and planned look were committed as `c824677c1` before scoring. The event is **at least one field goal made and at least one missed by the same kicker**. Both forecasts use the kicker's preceding eight recorded appearances, minimum five. The candidate assumes a shared gamma opportunity factor of fixed shape 4, while the baseline assumes independence between the same negative-binomial marginal forecasts. The model treats recorded misses and makes as separate counts, and makes no claim that blocked kicks are classified as misses.

The exposed 2024–25 archive contains **1,013 kicker appearances in 539 games**, 509 in 2024 and 504 in 2025; zero duplicate rows were removed. Each forecast uses earlier player-weeks, and no coefficient was fitted to the test seasons. However, this archive was previously examined, so it is not an independent blind holdout; it overlaps the sample in R27768. Count this as its conservative second sample look, with at most one further look on that sample.

| Metric | Independence | Shared opportunity | Difference | 95% game-cluster CI | Holm-adjusted p |
|---|---:|---:|---:|---|---:|
| Brier | 0.161456 | 0.162439 | +0.000983 | [+0.000261, +0.001687] | 0.011998 |
| Log loss | 0.606637 | 0.607371 | +0.000734 | [−0.001502, +0.002891] | 0.525095 |

Lower is better. **The candidate worsened Brier score after Holm correction; the log-loss difference is inconclusive.** Whole-game percentile bootstrap intervals use 5,000 resamples and are unadjusted; centered two-sided p-values are adjusted across the two prespecified metrics. Game clustering does not account for repeated kickers over time or shared week effects.

The event occurred **18.46%** of appearances; the independent model predicted **15.86%**, and the shared-opportunity candidate **17.15%** on average. Marginal makes of at least one averaged **74.39% predicted versus 83.61% observed**, and misses averaged **21.36% versus 24.09%**. Marginal underprediction limits any causal interpretation of the joint comparison. The candidate had **zero observations** in its 70–90% probability band.

Appearance-based selection excludes DNPs and has no independently established pregame roster availability or source-publication timing. No Kalshi asks, sizes, fees, fills or contract settlement rules were matched. Market log loss and paper ROI are unavailable; this result is not evidence of an executable edge. **Do not promote or wire this equation.**

## Verification and scoreboard

Two synthetic tests passed, checking prior-only inputs, duplicate exclusion, joint bounds and Holm adjustment. Reproduce with `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 research/codex_buckwild_2026-11-17/round_27769/study.py`; [results.json](results.json) contains the exact numbers and input hashes. This is a historical comparison, not the sealed fwd_dec3 study; no gate was checked, and no sealed outcomes, live database, betting data or placement code was touched.

The round produced no priced 750x+ tickets or paper hits; joint ticket chance, fill and EV are unavailable. Gross break-even before costs is 0.1333% at 750x and 0.1000% at 1000x. The shared scoreboard has unrelated working-tree changes; this round's entry is also saved separately for a scoped commit. Available disk was below 25 GB; this round created no bulky derived files to compress, and no files were deleted.
