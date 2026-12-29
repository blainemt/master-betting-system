# MR-51 REPORT — rolling mean of recent nights' model misses added to CBB mean_total (IDEA-342)
Run Dec 10 2026 ~1:30 AM PT, paper only, plain python3. PREREG committed first (62a8ec5b7). Data: data/cbb/oos_predictions.parquet (read-only), 2025 = 6,292 games / 151 nights, 2026 = 6,300 games / 147 nights. All numbers below are from results.json / second_pass_results.json / extras_results.json in this folder. Improvement = mean per-game NLL(comparator) − NLL(arm), nats, positive = arm better; CIs are night-clustered bootstrap (B 2000, seed 20261210).

## Verdict
**IDEA-342: KEEP (paper) under the preregistered rule, confidence moderate that the improvement is real on this file, low that it transfers live or is an edge vs the market.** **V-342a (NBA totals): SKIPPED, no NBA totals out-of-sample prediction file with a mean total and finals exists** (searched data/predictions, nba_1q, nba_factors, iteration, projection_cache and a `mean_total` grep of research; found only Elo win-prob game files, player-prop caches and NBA 1Q work). No live promotion made by this round.

## Counterarguments first
1. The gain closes only a small part of the gap to the market: on the games that have a close, the close beats M0 by +0.02836 nats pooled [+0.02342, +0.03407]; the best arm (M3_7) closes about 8.7% of that gap (M2_7 8.1%). The close arm, which already prices whatever this term captures, stays ~0.026 nats better than any arm. This is a model-repair result, not an edge (consistent with Scout #278).
2. The model residual is mostly slow within-season drift, not one-night shocks: mean (actual − mean_total) by month is 2025: Nov +0.26, Dec +0.74, Jan −1.96, Feb −1.13, Mar −1.16; 2026: Nov +4.00, Dec +1.09, Jan −1.25, Feb −1.49, Mar −2.17 (extras_results.json, post-hoc, descriptive). The early-season sign and size differ across the two seasons (+0.26 vs +4.00 in Nov), so a fixed calendar term would not reproduce this; a trailing mean adapts to it. The fully expanding window (ALL) gains much less (pooled +0.00155 vs M0), i.e. recency matters, not just level.
3. Only two seasons; k and the shift are each fitted on one season. The season-level shift trained on the other season has the wrong sign for the held-out season both times (training shifts s = +0.222 and −0.708; held-out season means −0.631 and +0.359), which is why M1 is worse than M0. Two draws cannot tell us how stable k is (k2_7 = 0.708 fitted on 2026, 0.565 fitted on 2025).
4. oos_predictions provenance was not audited (stated in PREREG). If mean_total in the file was generated differently from the live model, or the live model has since been recalibrated, this may not transfer. No 2027 forward check was run (not preregistered).
5. Seasons 2025 per-arm CIs vs M0 include 0 for every arm (e.g. M2_7 +0.00198 [−0.00040, +0.00445]); the 2026 and pooled CIs exclude 0. The 0.001 rule was met by point estimates only in 2025. Six arms were tried (strict add-on guards this).

## Main results: held-out improvement vs M0 and vs M1 (nats per game, [95% CI])
| Arm | 2025 vs M0 | 2025 vs M1 | 2026 vs M0 | 2026 vs M1 | Pooled vs M0 | Pooled vs M1 |
|---|---|---|---|---|---|---|
| M1 shift (train season) | −0.00063 [−0.00108, −0.00015] | — | −0.00143 [−0.00337, +0.00036] | — | −0.00103 [−0.00200, −0.00015] | — |
| M2_3 | +0.00109 [−0.00139, +0.00356] | +0.00172 [−0.00090, +0.00431] | +0.00628 [+0.00331, +0.00947] | +0.00771 [+0.00390, +0.01181] | +0.00369 [+0.00172, +0.00580] | +0.00472 [+0.00245, +0.00720] |
| M2_7 | +0.00198 [−0.00040, +0.00445] | +0.00261 [+0.00010, +0.00515] | +0.00724 [+0.00361, +0.01127] | +0.00867 [+0.00398, +0.01385] | +0.00461 [+0.00243, +0.00714] | +0.00564 [+0.00313, +0.00864] |
| M2_14 | +0.00166 [−0.00065, +0.00402] | +0.00229 [−0.00005, +0.00479] | +0.00702 [+0.00331, +0.01106] | +0.00845 [+0.00384, +0.01347] | +0.00434 [+0.00220, +0.00670] | +0.00537 [+0.00292, +0.00831] |
| M3_3 | +0.00112 [−0.00127, +0.00361] | +0.00175 [−0.00081, +0.00428] | +0.00449 [+0.00183, +0.00715] | +0.00591 [+0.00318, +0.00894] | +0.00280 [+0.00095, +0.00461] | +0.00383 [+0.00194, +0.00587] |
| M3_7 | +0.00200 [−0.00039, +0.00447] | +0.00263 [+0.00016, +0.00514] | +0.00600 [+0.00258, +0.00965] | +0.00743 [+0.00367, +0.01161] | +0.00401 [+0.00194, +0.00623] | +0.00503 [+0.00277, +0.00758] |
| M3_14 | +0.00162 [−0.00074, +0.00402] | +0.00225 [−0.00010, +0.00466] | +0.00591 [+0.00260, +0.00946] | +0.00734 [+0.00363, +0.01152] | +0.00377 [+0.00171, +0.00593] | +0.00479 [+0.00265, +0.00719] |
| M1o (oracle own-season shift, descriptive) | +0.00087 [−0.00066, +0.00229] | +0.00149 [−0.00051, +0.00336] | +0.00009 [−0.00048, +0.00070] | +0.00151 [−0.00084, +0.00406] | +0.00048 [−0.00034, +0.00123] | +0.00150 [+0.00002, +0.00305] |
| M2_ALL (descriptive) | +0.00028 | +0.00091 | +0.00282 | +0.00425 | +0.00155 | +0.00258 |
| M3_ALL (descriptive) | −0.00013 | +0.00050 | +0.00278 | +0.00421 | +0.00133 | +0.00235 |
Keep rule: all six arms (M2_3/7/14, M3_3/7/14) pass the preregistered point rule (≥ 0.001 vs M0 and vs M1 in both 2025 and 2026), and all six pass the strict add-on (pooled vs M1 CI lower bound > 0). Weakest pass: M2_3 2025 vs M0 +0.00109 (margin 0.00009). Best arm: M2_7 / M3_7 (7 nights is the best window in both seasons, 3 and 14 very close). The absolute NLL of M0 was 4.24173 (2025) and 4.29455 (2026); M2_7 4.23975 and 4.28731.
Fitted k (nats-optimal, fitted on the other season): M2_3 0.688/0.446, M2_7 0.708/0.565, M2_14 0.661/0.527 (2025-held-out/2026-held-out).

## Does the season-level shift explain the gain? No.
M1 (train-season shift) is worse than M0 in both seasons (−0.00063, −0.00143) because the shift flips sign between seasons. The oracle shift that uses the held-out season's own mean (M1o, cheating) gains only +0.00087 (2025) and +0.00009 (2026) vs M0, versus +0.00198 and +0.00724 for M2_7. M3 (shift plus rolling beyond the shift) is almost identical to M2 (pooled M3_7 +0.00401 vs M2_7 +0.00461 vs M0), so the rolling term carries the gain. Placebo (post-hoc): shuffling which night's residuals sit in which calendar slot (200 shuffles) gives mean gain −0.00038 (2025) and −0.00060 (2026) and the shuffled 95th percentile 0.00071 / 0.00097; real M2_7 is +0.00198 / +0.00724 (null fractions ≥ real: 0.01 and 0.00), so the gain is time-local information, not an artifact of the term's form.
Robustness: CRPS gives the same ordering (pooled M2_7 +0.04537 [+0.02574, +0.06754] vs M0; M1 −0.00669 [−0.01565, +0.00148]). With a refit scalar sd per arm (training RMS) M2_7 pooled is +0.00486 [+0.00268, +0.00734], M1 −0.00107.

## Persistence (secondary): does the trailing mean predict the next residual?
Slope of game residual on trailing w-night mean, season intercepts, SE clustered by night (pooled; per season in results.json):
| w | model residual e: pooled slope (se) | 2025 | 2026 | close residual r: pooled slope (se) | 2025 | 2026 |
|---|---|---|---|---|---|---|
| 3 | +0.594 (0.071) | +0.353 (0.142) | +0.702 (0.082) | −0.014 (0.103) | −0.081 (0.150) | +0.038 (0.141) |
| 7 | +0.658 (0.070) | +0.473 (0.143) | +0.733 (0.078) | −0.076 (0.139) | −0.035 (0.197) | −0.118 (0.195) |
| 14 | +0.634 (0.071) | +0.445 (0.148) | +0.707 (0.077) | −0.157 (0.185) | −0.010 (0.241) | −0.379 (0.272) |
Night-level Newey–West versions give the same slopes with similar SEs (e.g. w=7 pooled model e +0.658 se 0.078; close r −0.076 se 0.130). The close residual does not persist (consistent with Scout #278's +0.006, se 0.099 for 7 days); the model's residual persists strongly. That asymmetry is exactly why the term repairs the model but cannot beat the market: the market already contains the information the term recovers.

## Gap to the market (games with a close: 2025 n=5,762; 2026 n=5,735; pooled n=11,497)
Held-out NLL: 2025 M0 4.23375, M1 4.23488, M2_7 4.23238, M3_7 4.23253, close C0 (Normal(close, sd_total)) 4.20816; 2026 M0 4.27743, M1 4.27688, M2_7 4.27422, M3_7 4.27373, C0 4.24629; pooled M0 4.25554, M2_7 4.25325, M3_7 4.25308, C0 4.22718.
Close minus M0: 2025 +0.02559 [+0.01976, +0.03139]; 2026 +0.03114 [+0.02274, +0.04011]; pooled +0.02836 [+0.02342, +0.03407] (with a fitted close sd C1: pooled +0.02714). Share of that gap closed by M2_7 / M3_7: 2025 5.4% / 4.8%; 2026 10.3% / 11.9%; pooled 8.1% / 8.7%. After the best term the close still has lower NLL than M2_7 by 0.02607 nats pooled (CI 0.02152 to 0.03098) and lower than M3_7 by 0.02590 (CI 0.02120 to 0.03114).

## Independent second pass
second_pass.py re-derives the results without importing the main script: per-game Python loops for the trailing window, scipy minimize_scalar on the normal NLL for s and k (not the closed form), scipy norm.logpdf for NLL, and a Frisch–Waugh cluster-robust slope. Max absolute difference in all 24 point improvements (M1, M2_w, M3_w, both comparators, both seasons) = 1.4e-9 nats; k and s agree to 6 digits; pooled slopes agree (model e 0.5940/0.6581/0.6340 and close r −0.0141/−0.0756/−0.1568 both ways). The normal-approx cluster CIs match the bootstrap CIs closely (2025 M2_7 vs M0 [−0.00039, +0.00435] vs bootstrap [−0.00040, +0.00445]). Re-running run_mr51.py reproduced results.json byte for byte.

## Not done / limits
No V-342a (no file). No 2027 forward check, no live wiring, no check on how the live model's mean_total differs from this file. The shuffled-night placebo and the monthly means were added after seeing the main result (labelled post-hoc). Multiplicity: 24 counted cells + descriptive cells; the pooled effects clear 0 by CI with room, the 2025 vs M0 effects do not.
## Suggested next test (not run)
Fit the same term on the live model's 2027 pre-tip forecasts vs finals (forecasts.jsonl), where the data are genuinely forward, before any promotion; and compare against a model-side fix (why does mean_total run ~4 points low in November 2026 and 1–2 high Jan–Mar?).
