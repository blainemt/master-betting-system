# Round 27826 — starting-pitcher home runs allowed

## Head coach

R27825 improved its earned-run model against a weak baseline, but the sample was exposed and its high-probability selection mostly vanished. It did not establish a priced betting edge. The earlier run's repeated status-only rounds and historical window hopping were also failures of discipline. This round tests one count equation on a known sample, then closes that sample. The requested individual substantive review of every earlier round remains unfinished.

The [preregistration](PREREG.md) considered six directions and selected the idea bank's negative-binomial prop-distribution idea, applied to starting-pitcher home runs allowed. The chosen fixed dispersion is an assumption; no tuning, market or causal feature is claimed.

## Historical result

Across **8,856 retrospectively recorded starts**, **4,807 games** and **363 pitchers** in 2024–25, a fixed negative-binomial count model beat a Poisson model using the same previous-start mean on all four fixed proper-score comparisons. Earlier 2022–23 starts initialize the rolling histories; each forecast uses only the previous 5–10 eligible starts before that game date. Both seasons and the sample were previously exposed, so this is chronologically out of fit for the fixed formulas, **not a blind or independent holdout**. Candidate minus baseline: negative is better.

| Home runs allowed | Metric | Poisson | Negative binomial | Difference | 95% game-cluster CI | Holm p |
|---|---|---:|---:|---:|---|---:|
| 1+ | Brier | 0.263241 | 0.262605 | −0.000636 | [−0.001057, −0.000226] | 0.00280 |
| 1+ | Log loss | 0.732606 | 0.731056 | −0.001550 | [−0.002464, −0.000661] | 0.00280 |
| 2+ | Brier | 0.143085 | 0.142567 | −0.000518 | [−0.000600, −0.000435] | 0.00080 |
| 2+ | Log loss | 0.477353 | 0.474567 | −0.002785 | [−0.003182, −0.002412] | 0.00080 |

The four improvements survive the prespecified Holm correction. Intervals are unadjusted percentile intervals from 5,000 whole-game resamples; they do not separately account for repeated pitchers, dates, training-history uncertainty or the larger adaptive research program. The two simple probability models are not a current production model or a market baseline.

Calibration warns against use: for **1+** home run, candidate probability averaged **47.23%** versus **51.52%** observed overall. In the candidate's **70–90% band**, its 176 forecasts averaged **74.01%**, but only **55.11%** hit. That selected band is descriptive and correlated, not a separate inferential test. For **2+**, candidate averaged **16.88%** versus **16.35%** observed; no forecasts were in the 70–90% band. Historical starting status is selected retrospectively, and source receipt and correction timing are unauthenticated. No contemporaneous Kalshi ask, fees, depth, fill or verified settlement mapping is available: market log loss, paper ROI, tradable edge and 750x+ ticket EV are unknown. No model is promoted or wired live.

## Custody and follow-through

The protocol and planned ledger record were committed as `59a73c074` before the selected outcomes were read; code followed as `efaba6ddb`. The single-run script verified source hashes against R27824 before and after scoring, matched its exact starter eligibility and sample counts, checked the original preparation code against its commit, and refused conflicting scored looks. The [scored ledger record](../../codex_manager/look_ledger/MLB_R27826_STARTER_HR_SCORED.jsonl) marks this as the **third and final** overlapping sample look after R27824 and R27825. No further variant, sensitivity or new window is permitted on the closed sample. [Results](results.json) include exact scores, counts and hashes. Two synthetic tests passed, covering prior-only inputs, invalid values and adjustment bounds; they do not prove historical data custody.

The as-of A1/A3/A4 coefficient study remains formally unfit and unscored under its unchanged 30-slate and coverage gates. No fwd_dec3 gate, sealed outcomes, live database, real-bet data, placement code or protected process was accessed. No priced 750x+ paper ticket or paper hit was produced; gross break-even probability is 0.1333% at 750x and 0.1000% at 1000x before costs. The [scoreboard entry](SCOREBOARD_ENTRY.md) records model-only results; the shared scoreboard was already modified by other work, so its complete unstaged contents were not staged or committed by this round. No bulky derived files were created and nothing was deleted.
