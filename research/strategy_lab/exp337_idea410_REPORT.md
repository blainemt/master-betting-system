# Exp 337 — IDEA-410: Model-optimism ratio guard

Written 8:30 PM PT, Dec 26, 2026. Paper only. Spec SHA-256: `90ac3f0918eb5158ce9863137358612dbc062b1ee867771c3b40514c98128759` (locked before outcome analysis).

## Strongest counterargument

The out-of-sample forward data show that the model overstates the legs it likes most, but they do **not** show that removing those legs improves returns. In Dec 15–25, top-decile legs hit slightly **above** their ask on both sides: YES +1.66 pp and NO +0.33 pp. Removing them slightly **reduced** fee-adjusted profit per contract on both sides. The remaining legs also lost money after fees. A ratio cap could therefore discard the legs with the largest claimed upside without fixing the underlying loss. The direct ticket sample is also extremely thin: 21 tickets over two days, with heavily repeated legs, and 28 of 63 top-3 leg occurrences still unsettled.

## Verdict

**Partial support for the model-error hypothesis; no promotion and no demonstrated benefit from a selection cap.**

- Top-decile legs hit below `model_p`: **high confidence**. OOS YES −18.62 pp and NO −15.05 pp; both survive BH and Holm.
- Those legs are approximately priced at the ask, with no demonstrated fee-adjusted edge: **moderate confidence**.
- A hard ratio cap improves results: **low confidence / not supported**. Keep any guard paper-only; prefer shrinking probabilities toward market prices.
- **Winners: none.** The forward OOS slice has only 9 dates (YES 9, NO 8), below the required 14.

## Data and method

- Main cohort: 21 tickets with recorded `fair_mult_model` (Dec 25: 1; Dec 26: 20). 20 lost and 1 is unsettled/unfinalized (D26_COS089_10).
- Main legs: 629 occurrences, 186 unique ticker/side legs. Modeled: 598 occurrences (151 YES, 447 NO), of which 484 settled (105 YES, 379 NO) and 114 unsettled/unfinalized. Unique modeled legs: 155; settled games: 16.
- Main top-3: 63 occurrences; 35 settled (YES 4 of 18, NO 31 of 45) and 28 unsettled/unfinalized. The 4 settled YES occurrences represent only 3 unique legs.
- V-410a: 25 filled Dec 25 tickets, including all 3 cash-outs; 795 leg occurrences, 294 unique. Modeled occurrences: 570; settled 565; confirmed scalar 5. Five games.
- Forward Train Dec 3–14: 17,312 legs, 17,124 settled, 188 confirmed finalized scalar, 12 settled dates, 571 games. Settled YES 5,892; settled NO 11,232. Tickers logged on both sides: 74; sides were analyzed separately.
- Forward OOS Dec 15–25: 14,180 legs, 13,979 settled, 201 confirmed finalized scalar, 9 settled dates, 372 games. Settled YES 5,204; settled NO 8,775. Tickers logged on both sides: 24; sides were analyzed separately.
- Excluded all 655 `row_type == "leg_grades"` rows. Sides were lowercased before grading. Combo NO prices use `side_ask`, falling back to 1 − YES bid; every analyzed combo leg had `side_ask`. Forward-tracker `ask` is already the price of the logged side.
- Settlements: 861 fresh public Kalshi GET market records (batched) plus existing caches of Kalshi public results; no conflicting binary results. Resolved ticket outcomes came from public combo markets and agree with leg-derived outcomes. Confirmed scalar legs were excluded from binary metrics. Unsettled legs remain unsettled/unfinalized.
- Calibration caveat: `pick_log` `cal_p` equals raw `model_prob` since Nov 30; `cal_source` raw/none means uncalibrated. This test uses raw `model_p` for leg ranking. Most combo tickets do store some shrunk probability, but 19 modeled main-leg occurrences and 261 modeled V-410a occurrences have no calibration source.
- `posted_mult` equals the inverse product of the individual leg asks on all 21 main tickets and all 25 Dec 25 tickets. It is **not** the executed combo payout. Actual fee-inclusive fill multiples are lower.
- Main median recorded ratio 1.373; median actual fill multiple / `fair_mult_model` 1.186. Five of 21 main tickets filled below the model fair multiple.
- CIs: 2,000-draw percentile bootstrap by date and by game. Units below are percentage points for hit rates and cents per contract for profit; ROI and Brier are identified separately. † marks low-information cells (fewer than 5 days or games, or few games with hits or misses).
- Multiple comparisons: **N_cells = 134**, all executed. BH and Holm use the larger of the date- and game-cluster p-values. 16 cells have BH q < .05 and 12 have Holm p < .05; several of these are degenerate ticket-arm cells.

## Main leg-level arm

| Side / group | Settled n | Hit rate | Mean ask | Mean model_p |
|---|---:|---:|---:|---:|
| YES top3 | 4 | 1.000 | 0.930 | 0.965 |
| YES other | 101 | 0.931 | 0.873 | 0.893 |
| YES unique_top3 | 2 | 1.000 | 0.940 | 0.982 |
| NO top3 | 31 | 0.677 | 0.836 | 0.906 |
| NO other | 348 | 0.853 | 0.873 | 0.898 |
| NO unique_top3 | 8 | 0.625 | 0.804 | 0.891 |

| Cell | n | Estimate | Date 95% CI | Game 95% CI | BH q | Holm p |
|---|---:|---:|---:|---:|---:|---:|
| main.yes.top3.hit_minus_ask † | 4 | +7.00 | [+6.00, +8.00] | [+5.00, +8.00] | 1.1e-19 | 4.3e-19 |
| main.yes.top3.hit_minus_model † | 4 | +3.47 | [+1.78, +5.16] | [+0.48, +5.16] | 0.034 | 0.463 |
| main.yes.top3.fee_pnl † | 4 | +6.55 | [+5.61, +7.48] | [+4.67, +7.48] | 5.1e-20 | 1.5e-19 |
| main.yes.other.hit_minus_ask † | 101 | +5.72 | [+5.69, +6.50] | [-3.28, +11.95] | 0.761 | 1.000 |
| main.yes.other.hit_minus_model † | 101 | +3.76 | [+3.70, +5.03] | [-4.46, +10.40] | 1.000 | 1.000 |
| main.yes.other.fee_pnl † | 101 | +4.97 | [+4.93, +6.08] | [-3.27, +11.11] | 0.910 | 1.000 |
| main.no.top3.hit_minus_ask † | 31 | -15.87 | [-16.70, +9.00] | [-41.18, +13.56] | 1.000 | 1.000 |
| main.no.top3.hit_minus_model † | 31 | -22.89 | [-23.79, +4.12] | [-48.85, +6.09] | 0.594 | 1.000 |
| main.no.top3.fee_pnl † | 31 | -16.81 | [-17.65, +8.43] | [-41.53, +13.27] | 0.991 | 1.000 |
| main.no.other.hit_minus_ask † | 348 | -2.00 | [-2.29, +6.00] | [-8.07, +5.56] | 1.000 | 1.000 |
| main.no.other.hit_minus_model † | 348 | -4.44 | [-4.78, +5.11] | [-10.40, +3.39] | 1.000 | 1.000 |
| main.no.other.fee_pnl † | 348 | -2.76 | [-3.06, +5.61] | [-8.72, +4.97] | 1.000 | 1.000 |
| main.yes.top3_minus_other.hit_minus_ask † | 4 | +1.28 | [-0.50, +2.31] | [-5.32, +9.96] | 1.000 | 1.000 |
| main.no.top3_minus_other.hit_minus_ask † | 31 | -13.87 | [-14.41, +3.00] | [-43.92, +16.42] | 1.000 | 1.000 |

The YES top-3 result is 4 wins out of 4 and is not evidence of an edge. Its tiny bootstrap variance produces spuriously small p-values. With only two dates, all main date-cluster intervals are unreliable. NO top-3 legs underperformed both ask and model, but the intervals include zero.

## Ticket arm

Sums below use resolved tickets only. Cash-outs are graded on the underlying final settlement.

| Cohort | Ratio | Tickets | Resolved | Wins | Σ cal_joint / fallback | Σ product model_p | Σ 1/posted | Σ actual fill cost | PB p (model) | PB p (posted) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| main | le1.5 | 11 | 10 | 0 | 0.358 | 0.627 | 0.322 | 0.359 | 1.000 | 1.000 |
| main | 1.5to3 | 7 | 7 | 0 | 0.453 | 0.522 | 0.260 | 0.269 | 1.000 | 1.000 |
| main | gt3 | 3 | 3 | 0 | 0.029 | 0.039 | 0.007 | 0.009 | 1.000 | 1.000 |
| v410a | le1.5 | 15 | 15 | 0 | 1.411 | 2.115 | 1.324 | 1.422 | 0.383 | 0.431 |
| v410a | 1.5to3 | 3 | 3 | 0 | 0.038 | 0.051 | 0.017 | 0.028 | 1.000 | 1.000 |
| v410a | gt3 | 7 | 7 | 0 | 0.048 | 0.075 | 0.019 | 0.039 | 1.000 | 1.000 |

Zero ticket wins is compatible with both the model and the market at this sample size; no Poisson-binomial test is significant. Tickets share legs, so even these tests overstate independence. The unresolved D26_COS089_10 ticket carried a model probability of 0.527, which is why the low-ratio bucket loses much of its expected wins when it is excluded. Three Dec 25 tickets have `cal_joint` equal to the posted market probability (1/posted), so `cal_joint` is not always a model estimate.

Ticket game clusters were formed as connected components of tickets sharing games; most tickets connect into one component, leaving many ticket CIs unavailable. The significant-looking main low-ratio ticket P&L cell contains only losses and is degenerate.

## V-410a — Dec 25, including cash-outs

Only D25W5_90PLUS had a recorded `fair_mult_model`; ratios for the other 24 tickets were reconstructed from leg probabilities as specified. All 25 underlying tickets ultimately lost, including the three cash-outs, which had realized +$530.80 in cash-out P&L.

| Cell | n | Estimate | Date 95% CI | Game 95% CI | BH q | Holm p |
|---|---:|---:|---:|---:|---:|---:|
| v410a.yes.top3.hit_minus_ask † | 24 | -15.46 | n/a | [-33.00, +19.63] | 1.000 | 1.000 |
| v410a.yes.top3.hit_minus_model † | 24 | -23.47 | n/a | [-40.11, +9.85] | 1.000 | 1.000 |
| v410a.yes.top3.fee_pnl † | 24 | -16.40 | n/a | [-33.89, +18.57] | 1.000 | 1.000 |
| v410a.yes.other.hit_minus_ask † | 250 | -3.98 | n/a | [-16.34, +19.37] | 1.000 | 1.000 |
| v410a.yes.other.hit_minus_model † | 250 | -5.54 | n/a | [-17.89, +17.61] | 1.000 | 1.000 |
| v410a.yes.other.fee_pnl † | 250 | -4.84 | n/a | [-17.13, +18.33] | 1.000 | 1.000 |
| v410a.no.top3.hit_minus_ask † | 51 | +13.47 | n/a | [-7.40, +20.42] | 1.000 | 1.000 |
| v410a.no.top3.hit_minus_model † | 51 | +4.40 | n/a | [-12.31, +11.69] | 1.000 | 1.000 |
| v410a.no.top3.fee_pnl † | 51 | +12.41 | n/a | [-6.81, +19.32] | 1.000 | 1.000 |
| v410a.no.other.hit_minus_ask † | 240 | +9.44 | n/a | [+5.13, +13.12] | 1.000 | 1.000 |
| v410a.no.other.hit_minus_model † | 240 | +7.47 | n/a | [+2.77, +11.05] | 1.000 | 1.000 |
| v410a.no.other.fee_pnl † | 240 | +8.70 | n/a | [+4.39, +12.35] | 1.000 | 1.000 |
| v410a.yes.top3_minus_other.hit_minus_ask † | 24 | -11.48 | n/a | [-38.86, +24.94] | 1.000 | 1.000 |
| v410a.no.top3_minus_other.hit_minus_ask † | 51 | +4.03 | n/a | [-17.50, +12.60] | 1.000 | 1.000 |

Dec 25 is mixed: top YES legs underperformed, while top NO legs beat both ask and model. No date CI exists for a single day.

## Walk-forward proxy

Frozen training 90th-percentile thresholds for log(model_p/ask): YES 0.1513 (model/ask 1.163); NO 0.0936 (model/ask 1.098). The forward tracker only logs legs with max(model_p, cal_p) ≥ 0.70, so it is a selected proxy.

| Split | Side | Group | n | Hit rate | Mean ask | Mean model_p | Fee-adjusted ROI |
|---|---|---|---:|---:|---:|---:|---:|
| train | YES | top | 594 | 0.566 | 0.595 | 0.790 | -7.46% |
| train | YES | rest | 5298 | 0.834 | 0.846 | 0.825 | -2.31% |
| train | NO | top | 1130 | 0.660 | 0.675 | 0.821 | -4.21% |
| train | NO | rest | 10102 | 0.863 | 0.876 | 0.847 | -2.22% |
| oos | YES | top | 503 | 0.616 | 0.600 | 0.803 | +0.08% |
| oos | YES | rest | 4701 | 0.837 | 0.846 | 0.818 | -2.06% |
| oos | NO | top | 989 | 0.671 | 0.668 | 0.822 | -1.66% |
| oos | NO | rest | 7786 | 0.870 | 0.878 | 0.848 | -1.66% |

| Cell | n | Estimate | Date 95% CI | Game 95% CI | BH q | Holm p |
|---|---:|---:|---:|---:|---:|---:|
| fw.oos.yes.top.hit_minus_ask | 503 | +1.66 | [-4.99, +8.55] | [-5.36, +8.91] | 1.000 | 1.000 |
| fw.oos.yes.top.hit_minus_model | 503 | -18.62 | [-25.97, -10.81] | [-26.49, -10.96] | 5.1e-05 | 0.00043 |
| fw.oos.yes.top.fee_pnl | 503 | +0.05 | [-6.21, +7.29] | [-7.06, +7.60] | 1.000 | 1.000 |
| fw.oos.yes.rest.hit_minus_ask | 4701 | -0.90 | [-2.27, +0.08] | [-2.54, +0.64] | 1.000 | 1.000 |
| fw.oos.yes.rest.hit_minus_model | 4701 | +1.94 | [+0.71, +2.93] | [+0.31, +3.64] | 0.155 | 1.000 |
| fw.oos.yes.rest.fee_pnl | 4701 | -1.76 | [-3.05, -0.75] | [-3.38, -0.12] | 0.204 | 1.000 |
| fw.oos.yes.top_minus_rest.hit_minus_ask | 503 | +2.56 | [-4.49, +10.40] | [-5.26, +9.78] | 1.000 | 1.000 |
| fw.oos.yes.guard.fee_pnl_diff | 4701 | -0.17 | [-0.84, +0.47] | [-0.85, +0.54] | 1.000 | 1.000 |
| fw.oos.no.top.hit_minus_ask | 989 | +0.33 | [-2.30, +2.35] | [-4.25, +4.82] | 1.000 | 1.000 |
| fw.oos.no.top.hit_minus_model | 989 | -15.05 | [-17.66, -13.35] | [-19.73, -10.79] | 7e-10 | 4.7e-09 |
| fw.oos.no.top.fee_pnl | 989 | -1.13 | [-3.93, +0.80] | [-5.70, +3.30] | 1.000 | 1.000 |
| fw.oos.no.rest.hit_minus_ask | 7786 | -0.76 | [-1.59, -0.04] | [-1.91, +0.31] | 0.761 | 1.000 |
| fw.oos.no.rest.hit_minus_model | 7786 | +2.26 | [+1.45, +3.04] | [+1.05, +3.36] | 0.001 | 0.011 |
| fw.oos.no.rest.fee_pnl | 7786 | -1.47 | [-2.31, -0.66] | [-2.58, -0.39] | 0.065 | 1.000 |
| fw.oos.no.top_minus_rest.hit_minus_ask | 989 | +1.09 | [-1.35, +2.73] | [-3.23, +5.32] | 1.000 | 1.000 |
| fw.oos.no.guard.fee_pnl_diff | 7786 | -0.04 | [-0.25, +0.22] | [-0.53, +0.44] | 1.000 | 1.000 |

The predeclared strict success condition for the guard required top legs to hit at or below ask. OOS top legs did not meet that point-estimate condition, although neither side was distinguishable from its ask. Training results are in the appendix.

## V-410b — family shrinkage

Weights were fitted only on Dec 3–14: `p = ask + w × (model_p − ask)`, with w in [0, 1], by sport, market, and side. Global side weights: YES 0.165, NO 0.331.

| Cohort | Ratio definition | Median | Maximum | ≤1.5 | 1.5–3 | >3 |
|---|---|---:|---:|---:|---:|---:|
| main | Recorded / reconstructed | 1.373 | 7.539 | 11 | 7 | 3 |
| main | Raw model_p | 2.248 | 10.246 | 3 | 13 | 5 |
| main | Family-shrunk raw model_p | 1.658 | 4.457 | 4 | 15 | 2 |
| v410a | Recorded / reconstructed | 1.257 | 4.493 | 15 | 3 | 7 |
| v410a | Raw model_p | 1.672 | 5.047 | 11 | 6 | 8 |
| v410a | Family-shrunk raw model_p | 1.332 | 2.210 | 18 | 7 | 0 |

The ratio **does not fully collapse** under the predeclared criterion. On main tickets, shrinkage reduced the median log-ratio by 37.6% relative to raw model probabilities. The recorded `fair_mult_model` already uses shrunk probabilities, and the newly shrunk median (1.658) is higher than the recorded median (1.373). D26_80_1000X falls from recorded 7.539 (raw 10.246) to 4.457; D26_80_500X falls from 5.854 (raw 7.553) to 3.779.

| OOS side | Raw model Brier | Ask Brier | Shrunk Brier |
|---|---:|---:|---:|
| YES | 0.14690 | 0.13943 | 0.13942 |
| NO | 0.12425 | 0.11928 | 0.11962 |

| Cell | n | Estimate | Date 95% CI | Game 95% CI | BH q | Holm p |
|---|---:|---:|---:|---:|---:|---:|
| v410b.oos.yes.shrunk_minus_raw_brier | 5204 | -0.00749 | [-0.01143, -0.00292] | [-0.01167, -0.00369] | 0.006 | 0.066 |
| v410b.oos.yes.shrunk_minus_ask_brier | 5204 | -0.00001 | [-0.00097, 0.00057] | [-0.00068, 0.00061] | 1.000 | 1.000 |
| v410b.main.yes.top3.hit_minus_shrunk † | 4 | +5.81 | [+4.57, +7.04] | [+3.47, +7.04] | 1.1e-09 | 8e-09 |
| v410b.oos.no.shrunk_minus_raw_brier | 8775 | -0.00464 | [-0.00628, -0.00342] | [-0.00700, -0.00252] | 0.00052 | 0.005 |
| v410b.oos.no.shrunk_minus_ask_brier | 8775 | 0.00034 | [-0.00029, 0.00081] | [-0.00062, 0.00126] | 1.000 | 1.000 |
| v410b.main.no.top3.hit_minus_shrunk † | 31 | -21.00 | [-21.94, +7.38] | [-46.87, +8.75] | 0.751 | 1.000 |

Brier rows are raw Brier-score differences, not percentage points. Shrinkage improves on the raw model but does not improve on the ask itself.

## V-308a-style specification curve

Triggered by positive fee-adjusted P&L in main YES top-3 legs and OOS YES top-decile legs. **Failed:** 2 of 12 specifications had positive ROI, and 0 of 12 had a date-clustered CI above zero. Required: at least 75% positive and at least 25% with CI above zero.

| Cell | n | Estimate | Date 95% CI | Game 95% CI | BH q | Holm p |
|---|---:|---:|---:|---:|---:|---:|
| curve.yes.q80.all.roi | 995 | -2.32 | [-6.59, +3.94] | [-9.78, +4.73] | 1.000 | 1.000 |
| curve.yes.q80.70_97.roi | 448 | -4.84 | [-9.32, -0.39] | [-12.26, +2.11] | 0.815 | 1.000 |
| curve.yes.q90.all.roi | 503 | +0.08 | [-10.43, +12.31] | [-12.66, +12.06] | 1.000 | 1.000 |
| curve.yes.q90.70_97.roi | 96 | -7.31 | [-17.08, +2.51] | [-23.18, +7.93] | 1.000 | 1.000 |
| curve.yes.q95.all.roi | 266 | -0.74 | [-19.29, +21.16] | [-17.72, +16.73] | 1.000 | 1.000 |
| curve.yes.q95.70_97.roi † | 4 | -30.51 | [-100.00, +36.22] | [-100.00, +38.04] | 1.000 | 1.000 |
| curve.no.q80.all.roi | 1681 | -0.83 | [-3.79, +1.59] | [-5.29, +3.68] | 1.000 | 1.000 |
| curve.no.q80.70_97.roi | 1020 | -0.20 | [-2.98, +2.63] | [-4.34, +3.94] | 1.000 | 1.000 |
| curve.no.q90.all.roi | 989 | -1.66 | [-5.46, +1.23] | [-8.24, +4.84] | 1.000 | 1.000 |
| curve.no.q90.70_97.roi | 416 | +0.20 | [-5.18, +4.57] | [-6.43, +6.56] | 1.000 | 1.000 |
| curve.no.q95.all.roi | 519 | -1.34 | [-8.49, +4.06] | [-11.82, +9.31] | 1.000 | 1.000 |
| curve.no.q95.70_97.roi | 99 | -6.32 | [-18.66, +1.25] | [-19.38, +6.43] | 1.000 | 1.000 |

Curve values are ROI percentages.

## Overlap with prior gap-veto tests

This test largely repeats earlier gap tests. IDEA-305 (Exp 233) flags `model_p − ask ≥ 3 pp`; IDEA-333 (Exp 279) flags CBB model minus ladder probability ≥ 3 pp; V-333a (Exp 286) flags NBA-prop model minus ladder probability ≥ 6 pp; IDEA-369 (Exp 305) Arm A flags modeled legs with `p_cal ≥ side_ask`. Prior logs already found IDEA-333 and IDEA-305 highly correlated (Exp 279: 0.969).

Overlap uses unique legs, including unsettled ones. Saved prior ledgers are joined on ticker and side. V-333a uses the Exp 293 forward ledger implementing Exp 286; original Exp 286 leg rows were not saved. Reconstructed rules apply the earlier definition to current data.

| Cohort | Prior rule | Joined n | Current flags | Prior flags | Both | Phi | Jaccard |
|---|---|---:|---:|---:|---:|---:|---:|
| main.yes | IDEA-305_Exp233 | 36 | 3 | 16 | 3 | 0.337 | 0.188 |
| main.yes | IDEA-333_Exp279 | 0 | n/a | n/a | n/a | n/a | n/a |
| main.yes | V-333a_Exp286_via_Exp293 | 0 | n/a | n/a | n/a | n/a | n/a |
| main.yes | IDEA-369_Exp305_reconstructed | 36 | 3 | 36 | 3 | n/a | 0.083 |
| main.yes | IDEA-369_Exp305_saved | 22 | 2 | 22 | 2 | n/a | 0.091 |
| main.yes | IDEA-305_Exp233_saved | 0 | n/a | n/a | n/a | n/a | n/a |
| main.no | IDEA-305_Exp233 | 119 | 13 | 49 | 13 | 0.419 | 0.265 |
| main.no | IDEA-333_Exp279 | 0 | n/a | n/a | n/a | n/a | n/a |
| main.no | V-333a_Exp286_via_Exp293 | 0 | n/a | n/a | n/a | n/a | n/a |
| main.no | IDEA-369_Exp305_reconstructed | 119 | 13 | 119 | 13 | n/a | 0.109 |
| main.no | IDEA-369_Exp305_saved | 71 | 5 | 70 | 5 | 0.033 | 0.071 |
| main.no | IDEA-305_Exp233_saved | 8 | 1 | 0 | 0 | n/a | 0.000 |
| fw.oos.yes | IDEA-305_Exp233 | 5276 | 503 | 1373 | 503 | 0.547 | 0.366 |
| fw.oos.yes | IDEA-333_Exp279 | 1223 | 77 | 606 | 77 | 0.262 | 0.127 |
| fw.oos.yes | V-333a_Exp286_via_Exp293 | 422 | 2 | 35 | 2 | 0.229 | 0.057 |
| fw.oos.yes | IDEA-369_Exp305_reconstructed | 5276 | 503 | 2075 | 503 | 0.403 | 0.242 |
| fw.oos.yes | IDEA-369_Exp305_saved | 247 | 5 | 74 | 1 | -0.031 | 0.013 |
| fw.oos.yes | IDEA-305_Exp233_saved | 82 | 0 | 4 | 0 | n/a | 0.000 |
| fw.oos.no | IDEA-305_Exp233 | 8904 | 997 | 1943 | 997 | 0.672 | 0.513 |
| fw.oos.no | IDEA-333_Exp279 | 1584 | 165 | 440 | 165 | 0.550 | 0.375 |
| fw.oos.no | V-333a_Exp286_via_Exp293 | 0 | n/a | n/a | n/a | n/a | n/a |
| fw.oos.no | IDEA-369_Exp305_reconstructed | 8904 | 997 | 3139 | 997 | 0.481 | 0.318 |
| fw.oos.no | IDEA-369_Exp305_saved | 631 | 53 | 218 | 32 | 0.164 | 0.134 |
| fw.oos.no | IDEA-305_Exp233_saved | 320 | 8 | 33 | 1 | 0.012 | 0.025 |

Every OOS top-decile leg on both sides is also flagged by IDEA-305. Correlation between log(model_p/ask) and model_p − ask is 0.963 for OOS YES and 0.980 for OOS NO. Do not count IDEA-410 as independent confirmation.

## Appendix — all predeclared cells

Brier-difference rows are in raw Brier units; curve rows are ROI percentages; other rows are percentage points or cents.

| Cell | n | Estimate | Date 95% CI | Game 95% CI | BH q | Holm p |
|---|---:|---:|---:|---:|---:|---:|
| main.yes.top3.hit_minus_ask † | 4 | +7.00 | [+6.00, +8.00] | [+5.00, +8.00] | 1.1e-19 | 4.3e-19 |
| main.yes.top3.hit_minus_model † | 4 | +3.47 | [+1.78, +5.16] | [+0.48, +5.16] | 0.034 | 0.463 |
| main.yes.top3.fee_pnl † | 4 | +6.55 | [+5.61, +7.48] | [+4.67, +7.48] | 5.1e-20 | 1.5e-19 |
| main.yes.other.hit_minus_ask † | 101 | +5.72 | [+5.69, +6.50] | [-3.28, +11.95] | 0.761 | 1.000 |
| main.yes.other.hit_minus_model † | 101 | +3.76 | [+3.70, +5.03] | [-4.46, +10.40] | 1.000 | 1.000 |
| main.yes.other.fee_pnl † | 101 | +4.97 | [+4.93, +6.08] | [-3.27, +11.11] | 0.910 | 1.000 |
| main.yes.top3_minus_other.hit_minus_ask † | 4 | +1.28 | [-0.50, +2.31] | [-5.32, +9.96] | 1.000 | 1.000 |
| main.yes.unique_top3.hit_minus_ask † | 2 | +6.00 | n/a | [+5.00, +7.00] | 1.000 | 1.000 |
| main.yes.unique_top3.hit_minus_model † | 2 | +1.78 | n/a | [+0.48, +3.08] | 1.000 | 1.000 |
| main.yes.unique_top3.fee_pnl † | 2 | +5.61 | n/a | [+4.67, +6.54] | 1.000 | 1.000 |
| main.le1.5.top3_yes.hit_minus_ask † | 4 | +7.00 | [+6.00, +8.00] | [+5.00, +8.00] | 5.1e-20 | 1.3e-19 |
| main.le1.5.top3_yes.hit_minus_model † | 4 | +3.47 | [+1.78, +5.16] | [+0.48, +5.16] | 0.035 | 0.491 |
| main.1.5to3.top3_yes.hit_minus_ask | 0 | n/a | n/a | n/a | 1.000 | 1.000 |
| main.1.5to3.top3_yes.hit_minus_model | 0 | n/a | n/a | n/a | 1.000 | 1.000 |
| main.gt3.top3_yes.hit_minus_ask | 0 | n/a | n/a | n/a | 1.000 | 1.000 |
| main.gt3.top3_yes.hit_minus_model | 0 | n/a | n/a | n/a | 1.000 | 1.000 |
| main.no.top3.hit_minus_ask † | 31 | -15.87 | [-16.70, +9.00] | [-41.18, +13.56] | 1.000 | 1.000 |
| main.no.top3.hit_minus_model † | 31 | -22.89 | [-23.79, +4.12] | [-48.85, +6.09] | 0.594 | 1.000 |
| main.no.top3.fee_pnl † | 31 | -16.81 | [-17.65, +8.43] | [-41.53, +13.27] | 0.991 | 1.000 |
| main.no.other.hit_minus_ask † | 348 | -2.00 | [-2.29, +6.00] | [-8.07, +5.56] | 1.000 | 1.000 |
| main.no.other.hit_minus_model † | 348 | -4.44 | [-4.78, +5.11] | [-10.40, +3.39] | 1.000 | 1.000 |
| main.no.other.fee_pnl † | 348 | -2.76 | [-3.06, +5.61] | [-8.72, +4.97] | 1.000 | 1.000 |
| main.no.top3_minus_other.hit_minus_ask † | 31 | -13.87 | [-14.41, +3.00] | [-43.92, +16.42] | 1.000 | 1.000 |
| main.no.unique_top3.hit_minus_ask † | 8 | -17.88 | [-21.71, +9.00] | [-52.57, +9.50] | 1.000 | 1.000 |
| main.no.unique_top3.hit_minus_model † | 8 | -26.60 | [-30.99, +4.12] | [-62.07, +1.38] | 0.637 | 1.000 |
| main.no.unique_top3.fee_pnl † | 8 | -18.95 | [-22.86, +8.43] | [-53.63, +9.64] | 1.000 | 1.000 |
| main.le1.5.top3_no.hit_minus_ask † | 15 | -20.87 | [-23.00, +9.00] | [-64.32, +12.78] | 1.000 | 1.000 |
| main.le1.5.top3_no.hit_minus_model † | 15 | -25.85 | [-27.99, +4.12] | [-69.35, +7.44] | 1.000 | 1.000 |
| main.1.5to3.top3_no.hit_minus_ask † | 11 | -18.73 | n/a | [-59.62, +17.75] | 1.000 | 1.000 |
| main.1.5to3.top3_no.hit_minus_model † | 11 | -26.59 | n/a | [-67.71, +10.37] | 1.000 | 1.000 |
| main.gt3.top3_no.hit_minus_ask † | 5 | +5.40 | n/a | [-49.50, +28.43] | 1.000 | 1.000 |
| main.gt3.top3_no.hit_minus_model † | 5 | -5.90 | n/a | [-60.06, +16.46] | 1.000 | 1.000 |
| main.ticket.le1.5.pb_model † | 10 | -3.58 | [-3.74, -2.14] | [-3.74, -2.14] | 1.000 | 1.000 |
| main.ticket.le1.5.pb_posted † | 10 | -3.22 | [-3.40, -1.56] | [-3.40, -1.56] | 1.000 | 1.000 |
| main.ticket.le1.5.fee_pnl † | 10 | -3.59 | [-3.66, -2.99] | [-3.66, -2.99] | 6.6e-36 | 6.6e-36 |
| main.ticket.1.5to3.pb_model † | 7 | -6.47 | n/a | n/a | 1.000 | 1.000 |
| main.ticket.1.5to3.pb_posted † | 7 | -3.72 | n/a | n/a | 1.000 | 1.000 |
| main.ticket.1.5to3.fee_pnl † | 7 | -3.85 | n/a | n/a | 1.000 | 1.000 |
| main.ticket.gt3.pb_model † | 3 | -0.96 | n/a | n/a | 1.000 | 1.000 |
| main.ticket.gt3.pb_posted † | 3 | -0.22 | n/a | n/a | 1.000 | 1.000 |
| main.ticket.gt3.fee_pnl † | 3 | -0.30 | n/a | n/a | 1.000 | 1.000 |
| main.cap2.fee_pnl_diff † | 14 | -1.01 | [-1.10, +0.00] | [-1.10, +0.00] | 0.172 | 1.000 |
| v410a.yes.top3.hit_minus_ask † | 24 | -15.46 | n/a | [-33.00, +19.63] | 1.000 | 1.000 |
| v410a.yes.top3.hit_minus_model † | 24 | -23.47 | n/a | [-40.11, +9.85] | 1.000 | 1.000 |
| v410a.yes.top3.fee_pnl † | 24 | -16.40 | n/a | [-33.89, +18.57] | 1.000 | 1.000 |
| v410a.yes.other.hit_minus_ask † | 250 | -3.98 | n/a | [-16.34, +19.37] | 1.000 | 1.000 |
| v410a.yes.other.hit_minus_model † | 250 | -5.54 | n/a | [-17.89, +17.61] | 1.000 | 1.000 |
| v410a.yes.other.fee_pnl † | 250 | -4.84 | n/a | [-17.13, +18.33] | 1.000 | 1.000 |
| v410a.yes.top3_minus_other.hit_minus_ask † | 24 | -11.48 | n/a | [-38.86, +24.94] | 1.000 | 1.000 |
| v410a.yes.unique_top3.hit_minus_ask † | 8 | -18.87 | n/a | [-37.10, +21.50] | 1.000 | 1.000 |
| v410a.yes.unique_top3.hit_minus_model † | 8 | -26.80 | n/a | [-44.42, +12.77] | 1.000 | 1.000 |
| v410a.yes.unique_top3.fee_pnl † | 8 | -19.84 | n/a | [-38.23, +20.37] | 1.000 | 1.000 |
| v410a.le1.5.top3_yes.hit_minus_ask † | 13 | +8.54 | n/a | [+4.60, +13.40] | 1.000 | 1.000 |
| v410a.le1.5.top3_yes.hit_minus_model † | 13 | +3.42 | n/a | [+0.48, +6.83] | 1.000 | 1.000 |
| v410a.1.5to3.top3_yes.hit_minus_ask † | 3 | -70.00 | n/a | [-75.00, -67.50] | 1.000 | 1.000 |
| v410a.1.5to3.top3_yes.hit_minus_model † | 3 | -79.78 | n/a | [-86.62, -76.36] | 1.000 | 1.000 |
| v410a.gt3.top3_yes.hit_minus_ask † | 8 | -34.00 | n/a | [-75.67, +30.00] | 1.000 | 1.000 |
| v410a.gt3.top3_yes.hit_minus_model † | 8 | -46.04 | n/a | [-86.62, +14.75] | 1.000 | 1.000 |
| v410a.no.top3.hit_minus_ask † | 51 | +13.47 | n/a | [-7.40, +20.42] | 1.000 | 1.000 |
| v410a.no.top3.hit_minus_model † | 51 | +4.40 | n/a | [-12.31, +11.69] | 1.000 | 1.000 |
| v410a.no.top3.fee_pnl † | 51 | +12.41 | n/a | [-6.81, +19.32] | 1.000 | 1.000 |
| v410a.no.other.hit_minus_ask † | 240 | +9.44 | n/a | [+5.13, +13.12] | 1.000 | 1.000 |
| v410a.no.other.hit_minus_model † | 240 | +7.47 | n/a | [+2.77, +11.05] | 1.000 | 1.000 |
| v410a.no.other.fee_pnl † | 240 | +8.70 | n/a | [+4.39, +12.35] | 1.000 | 1.000 |
| v410a.no.top3_minus_other.hit_minus_ask † | 51 | +4.03 | n/a | [-17.50, +12.60] | 1.000 | 1.000 |
| v410a.no.unique_top3.hit_minus_ask † | 11 | +10.36 | n/a | [-14.40, +22.42] | 1.000 | 1.000 |
| v410a.no.unique_top3.hit_minus_model † | 11 | +0.92 | n/a | [-20.00, +10.75] | 1.000 | 1.000 |
| v410a.no.unique_top3.fee_pnl † | 11 | +9.31 | n/a | [-15.28, +21.24] | 1.000 | 1.000 |
| v410a.le1.5.top3_no.hit_minus_ask † | 32 | +16.19 | n/a | [+11.91, +18.29] | 1.000 | 1.000 |
| v410a.le1.5.top3_no.hit_minus_model † | 32 | +8.91 | n/a | [+7.70, +10.62] | 1.000 | 1.000 |
| v410a.1.5to3.top3_no.hit_minus_ask † | 6 | +19.67 | n/a | n/a | 1.000 | 1.000 |
| v410a.1.5to3.top3_no.hit_minus_model † | 6 | +7.66 | n/a | n/a | 1.000 | 1.000 |
| v410a.gt3.top3_no.hit_minus_ask † | 13 | +3.92 | n/a | [-29.69, +28.89] | 1.000 | 1.000 |
| v410a.gt3.top3_no.hit_minus_model † | 13 | -8.22 | n/a | [-38.60, +20.41] | 1.000 | 1.000 |
| v410a.ticket.le1.5.pb_model † | 15 | -9.41 | n/a | n/a | 1.000 | 1.000 |
| v410a.ticket.le1.5.pb_posted † | 15 | -8.83 | n/a | n/a | 1.000 | 1.000 |
| v410a.ticket.le1.5.fee_pnl † | 15 | -9.48 | n/a | n/a | 1.000 | 1.000 |
| v410a.ticket.1.5to3.pb_model † | 3 | -1.25 | n/a | n/a | 1.000 | 1.000 |
| v410a.ticket.1.5to3.pb_posted † | 3 | -0.58 | n/a | n/a | 1.000 | 1.000 |
| v410a.ticket.1.5to3.fee_pnl † | 3 | -0.94 | n/a | n/a | 1.000 | 1.000 |
| v410a.ticket.gt3.pb_model † | 7 | -0.69 | n/a | n/a | 1.000 | 1.000 |
| v410a.ticket.gt3.pb_posted † | 7 | -0.28 | n/a | n/a | 1.000 | 1.000 |
| v410a.ticket.gt3.fee_pnl † | 7 | -0.55 | n/a | n/a | 1.000 | 1.000 |
| v410a.cap2.fee_pnl_diff † | 16 | -2.99 | n/a | n/a | 1.000 | 1.000 |
| fw.train.yes.top.hit_minus_ask | 594 | -2.94 | [-8.02, +2.96] | [-9.13, +3.41] | 1.000 | 1.000 |
| fw.train.yes.top.hit_minus_model | 594 | -22.40 | [-27.51, -17.00] | [-29.05, -15.70] | 7e-10 | 4.7e-09 |
| fw.train.yes.top.fee_pnl | 594 | -4.56 | [-9.86, +1.06] | [-11.15, +1.47] | 0.761 | 1.000 |
| fw.train.yes.rest.hit_minus_ask | 5298 | -1.11 | [-2.40, +0.42] | [-2.67, +0.29] | 0.717 | 1.000 |
| fw.train.yes.rest.hit_minus_model | 5298 | +0.94 | [-0.98, +3.12] | [-0.61, +2.44] | 1.000 | 1.000 |
| fw.train.yes.rest.fee_pnl | 5298 | -1.97 | [-3.13, -0.51] | [-3.51, -0.51] | 0.065 | 1.000 |
| fw.train.yes.top_minus_rest.hit_minus_ask | 594 | -1.83 | [-6.98, +3.54] | [-7.88, +4.84] | 1.000 | 1.000 |
| fw.train.yes.guard.fee_pnl_diff | 5298 | +0.26 | [-0.24, +0.73] | [-0.39, +0.93] | 1.000 | 1.000 |
| fw.train.no.top.hit_minus_ask | 1130 | -1.45 | [-4.92, +1.23] | [-5.69, +2.43] | 1.000 | 1.000 |
| fw.train.no.top.hit_minus_model | 1130 | -16.08 | [-19.91, -13.30] | [-20.47, -11.87] | 2.3e-12 | 1.1e-11 |
| fw.train.no.top.fee_pnl | 1130 | -2.90 | [-6.46, -0.22] | [-7.05, +1.21] | 0.761 | 1.000 |
| fw.train.no.rest.hit_minus_ask | 10102 | -1.24 | [-2.08, -0.41] | [-2.19, -0.30] | 0.069 | 1.000 |
| fw.train.no.rest.hit_minus_model | 10102 | +1.58 | [+1.04, +2.20] | [+0.62, +2.52] | 0.008 | 0.104 |
| fw.train.no.rest.fee_pnl | 10102 | -1.96 | [-2.77, -1.14] | [-2.92, -0.98] | 0.00087 | 0.009 |
| fw.train.no.top_minus_rest.hit_minus_ask | 1130 | -0.20 | [-3.75, +2.43] | [-4.77, +3.77] | 1.000 | 1.000 |
| fw.train.no.guard.fee_pnl_diff | 10102 | +0.10 | [-0.17, +0.45] | [-0.32, +0.53] | 1.000 | 1.000 |
| fw.oos.yes.top.hit_minus_ask | 503 | +1.66 | [-4.99, +8.55] | [-5.36, +8.91] | 1.000 | 1.000 |
| fw.oos.yes.top.hit_minus_model | 503 | -18.62 | [-25.97, -10.81] | [-26.49, -10.96] | 5.1e-05 | 0.00043 |
| fw.oos.yes.top.fee_pnl | 503 | +0.05 | [-6.21, +7.29] | [-7.06, +7.60] | 1.000 | 1.000 |
| fw.oos.yes.rest.hit_minus_ask | 4701 | -0.90 | [-2.27, +0.08] | [-2.54, +0.64] | 1.000 | 1.000 |
| fw.oos.yes.rest.hit_minus_model | 4701 | +1.94 | [+0.71, +2.93] | [+0.31, +3.64] | 0.155 | 1.000 |
| fw.oos.yes.rest.fee_pnl | 4701 | -1.76 | [-3.05, -0.75] | [-3.38, -0.12] | 0.204 | 1.000 |
| fw.oos.yes.top_minus_rest.hit_minus_ask | 503 | +2.56 | [-4.49, +10.40] | [-5.26, +9.78] | 1.000 | 1.000 |
| fw.oos.yes.guard.fee_pnl_diff | 4701 | -0.17 | [-0.84, +0.47] | [-0.85, +0.54] | 1.000 | 1.000 |
| fw.oos.no.top.hit_minus_ask | 989 | +0.33 | [-2.30, +2.35] | [-4.25, +4.82] | 1.000 | 1.000 |
| fw.oos.no.top.hit_minus_model | 989 | -15.05 | [-17.66, -13.35] | [-19.73, -10.79] | 7e-10 | 4.7e-09 |
| fw.oos.no.top.fee_pnl | 989 | -1.13 | [-3.93, +0.80] | [-5.70, +3.30] | 1.000 | 1.000 |
| fw.oos.no.rest.hit_minus_ask | 7786 | -0.76 | [-1.59, -0.04] | [-1.91, +0.31] | 0.761 | 1.000 |
| fw.oos.no.rest.hit_minus_model | 7786 | +2.26 | [+1.45, +3.04] | [+1.05, +3.36] | 0.001 | 0.011 |
| fw.oos.no.rest.fee_pnl | 7786 | -1.47 | [-2.31, -0.66] | [-2.58, -0.39] | 0.065 | 1.000 |
| fw.oos.no.top_minus_rest.hit_minus_ask | 989 | +1.09 | [-1.35, +2.73] | [-3.23, +5.32] | 1.000 | 1.000 |
| fw.oos.no.guard.fee_pnl_diff | 7786 | -0.04 | [-0.25, +0.22] | [-0.53, +0.44] | 1.000 | 1.000 |
| v410b.oos.yes.shrunk_minus_raw_brier | 5204 | -0.00749 | [-0.01143, -0.00292] | [-0.01167, -0.00369] | 0.006 | 0.066 |
| v410b.oos.yes.shrunk_minus_ask_brier | 5204 | -0.00001 | [-0.00097, 0.00057] | [-0.00068, 0.00061] | 1.000 | 1.000 |
| v410b.main.yes.top3.hit_minus_shrunk † | 4 | +5.81 | [+4.57, +7.04] | [+3.47, +7.04] | 1.1e-09 | 8e-09 |
| v410b.oos.no.shrunk_minus_raw_brier | 8775 | -0.00464 | [-0.00628, -0.00342] | [-0.00700, -0.00252] | 0.00052 | 0.005 |
| v410b.oos.no.shrunk_minus_ask_brier | 8775 | 0.00034 | [-0.00029, 0.00081] | [-0.00062, 0.00126] | 1.000 | 1.000 |
| v410b.main.no.top3.hit_minus_shrunk † | 31 | -21.00 | [-21.94, +7.38] | [-46.87, +8.75] | 0.751 | 1.000 |
| curve.yes.q80.all.roi | 995 | -2.32 | [-6.59, +3.94] | [-9.78, +4.73] | 1.000 | 1.000 |
| curve.yes.q80.70_97.roi | 448 | -4.84 | [-9.32, -0.39] | [-12.26, +2.11] | 0.815 | 1.000 |
| curve.yes.q90.all.roi | 503 | +0.08 | [-10.43, +12.31] | [-12.66, +12.06] | 1.000 | 1.000 |
| curve.yes.q90.70_97.roi | 96 | -7.31 | [-17.08, +2.51] | [-23.18, +7.93] | 1.000 | 1.000 |
| curve.yes.q95.all.roi | 266 | -0.74 | [-19.29, +21.16] | [-17.72, +16.73] | 1.000 | 1.000 |
| curve.yes.q95.70_97.roi † | 4 | -30.51 | [-100.00, +36.22] | [-100.00, +38.04] | 1.000 | 1.000 |
| curve.no.q80.all.roi | 1681 | -0.83 | [-3.79, +1.59] | [-5.29, +3.68] | 1.000 | 1.000 |
| curve.no.q80.70_97.roi | 1020 | -0.20 | [-2.98, +2.63] | [-4.34, +3.94] | 1.000 | 1.000 |
| curve.no.q90.all.roi | 989 | -1.66 | [-5.46, +1.23] | [-8.24, +4.84] | 1.000 | 1.000 |
| curve.no.q90.70_97.roi | 416 | +0.20 | [-5.18, +4.57] | [-6.43, +6.56] | 1.000 | 1.000 |
| curve.no.q95.all.roi | 519 | -1.34 | [-8.49, +4.06] | [-11.82, +9.31] | 1.000 | 1.000 |
| curve.no.q95.70_97.roi | 99 | -6.32 | [-18.66, +1.25] | [-19.38, +6.43] | 1.000 | 1.000 |

