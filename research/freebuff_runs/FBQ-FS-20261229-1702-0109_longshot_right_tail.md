# FBQ-FS-20261229-1702-0109 — longshot_right_tail walk-forward (ALL sports)

**Verdict: NO EDGE / NOT DEPLOYABLE (research only, fail-closed). EDGE=False.**
**Generated:** 2026-12-29  |  **Cutoff:** all data slate_date <= 2026-12-26  |  **Bootstrap B:** 1500 (game-cluster)  |  **Variants:** 61 (29 baseline V01-V29 + 32 new V30-V61; V45/V46 have zero eligible rows)

Scope: hypothesis family `longshot_right_tail` (all sports; intake untested audit rows: FBQ-747, FBQ-809). New variants test price-band geometry (ultra-longshot 0.03-0.05, shoulder 0.35-0.45), sport-specific fade/buy, right-tail OVER props/totals by band and inverse side, prior-game near-miss/exact-line continuation and fade, rolling-Gaussian and live-model longshot edges, FBQ-747 ceiling-YES v2, and FBQ-809 NFL NO-ceiling proxy. Research only: no bets/orders/trading APIs, no live model edits (`game_model.py`, `picks.py` untouched), no SQLite opened, no credential reads, no git commit/push. All new files are under `research/freebuff_runs/`.

## 1. Bottom line

- **Zero certified edges.** 267 ledger rows (204 formal strategy cells + 63 calibration cells) across 61 variants; **0 formal cells pass BH q <= 0.05** and **0 pass Holm**. 11 strategy cells had positive post-fee ROI; the best positive cell is V51_prior_two_nm_low_buy_yes_longshot with ROI +34.80% (q=1.0).
- **Favorite-longshot bias is real but not exploitable after fees.** F3 real-ask longshot buy (low side 0.05-0.35) runs at hit-ask about -1.3pp to -2.1pp and post-fee ROI about -13% to -21%; fade high side is closer to fair but still negative post-fee.
- **Near-miss lines and inverse side:** post-game selected inverse conditional hit is 100% by construction and NOT tradable. Pre-game prior-game near-miss / exact-line rules (V13-V19, V45-V51) do not produce a certified edge; best is small-n V51 F2 n=30 (+34.8%, p=0.08, q=1.0).
- **FBQ-747 (contrarian ceiling YES):** live-model NO calibration is close to market (Brier model 0.1391 vs NO ask 0.1354; ECE 0.0186). All FBQ-747 analog/live variants (V24-V29, V58-V59) are NO EDGE.
- **FBQ-809 (NFL structural player NO ceilings): data gap.** F3 holdout has 0 NFL rows; historical NFL prop NO 0.85-0.98 rows are 531 total (502 in T0 2023-24; F1 n=23, F2 n=6, pooled OOS n=29 < 30). Role/target-share/snap-share veto features are absent from the frozen panel. Price-only proxy V60/V61 is INSUFFICIENT_N.

## 2. Pre-registered design, data coverage and guardrails

- Splits: T0 train 2023-24 (fit/prior only), F1 test 2024-25, F2 test 2025-26, F3 Dec-2026 real-Kalshi zero-refit holdout. Static price/selection rules have no fitted parameters; prior features use strictly prior games only.
- **CoS-064 synthetic-ask ban:** historical sources are real-vig `book_contract` / `book_game_contract` / `gh029_nba` consensus_main; `translated_main_fair` zero-vig rows are never read. `fair_eq_ask_rate = 0.0` on the unified panel.
- **ET slate dates + full F3 coverage:** F3 built from `game_start_utc -> America/New_York` slate_date, `quote_time_log` + `results.jsonl`; F3 has 21 ET dates (2026-12-03..2026-12-26), 946 games, 28,708 legs; quote audit has 597 snapshots, 1,019,232 matched pregame quote rows, 33,913 settled results. Gate (>=15 dates & >=23k legs) = true.
- **No maker claim:** all ROI/EDGE metrics are taker-only with exact cent-rounded Kalshi fee `ceil(0.07*p*(1-p)*100)/100`; no maker/synthetic fill claim.
- **No live DB / no bets / no live edits; writes only under research/freebuff_runs/.**

### Data coverage

| split | n legs | date range | low-ask 0.05-0.35 |
|---|---:|---|---:|
| T0 | 38,765 | 2023-09-07..2024-04-18 | 2,605 |
| F1 | 54,183 | 2024-09-05..2025-04-17 | 4,528 |
| F2 | 54,626 | 2025-09-04..2026-04-16 | 2,898 |
| F3 | 28,708 | 2026-12-03..2026-12-26 | 25,903 |

F3 by sport: {'NBA': 14484, 'NCAAB': 11828, 'NFL': 0, 'NHL': 2396}

## 3. New variants and out-of-sample results (real asks, exact fees)

All 61 variants are in the multiple-testing ledger. Table below shows the new V30-V61 representative OOS_pooled (F1+F2+F3) or F3-only cells; per-split rows (F1/F2/F3/OOS) are in the ledger CSV. `q` is BH-adjusted across the hypothesis family.

| variant | split | n | hit | mean ask | ROI post-fee | 95% CI | p | q_BH | verdict |
|---|---|---:|---:|---:|---:|---|---:|---:|---|
| V30_ultra_longshot_f3_buy_low_003_05 | F3 | 1550 | 0.029 | 0.044 | -46.14% | [-60.90%, -29.83%] | 1.000 | 1.00 | NO EDGE |
| V31_ultra_longshot_f3_fade_high_003_05 | F3 | 1550 | 0.971 | 0.974 | -1.32% | [-2.21%, -0.52%] | 0.999 | 1.00 | NO EDGE |
| V32_shoulder_035_045_buy_low | F3 | 1855 | 0.370 | 0.391 | -9.97% | [-15.42%, -4.14%] | 1.000 | 1.00 | NO EDGE |
| V32_shoulder_035_045_buy_low | OOS_pooled | 16673 | 0.377 | 0.411 | -12.70% | [-14.28%, -11.06%] | 1.000 | 1.00 | NO EDGE |
| V33_shoulder_035_045_fade_high | F3 | 1855 | 0.630 | 0.625 | -2.32% | [-6.04%, +1.15%] | 0.904 | 1.00 | NO EDGE |
| V33_shoulder_035_045_fade_high | OOS_pooled | 16673 | 0.623 | 0.647 | -6.57% | [-7.63%, -5.54%] | 1.000 | 1.00 | NO EDGE |
| V34_right_tail_over_005_015_fade_under | F3 | 6840 | 0.911 | 0.918 | -1.86% | [-2.76%, -0.97%] | 1.000 | 1.00 | NO EDGE |
| V34_right_tail_over_005_015_fade_under | OOS_pooled | 6853 | 0.911 | 0.918 | -1.86% | [-2.73%, -1.00%] | 1.000 | 1.00 | NO EDGE |
| V35_right_tail_over_015_035_buy_over | F3 | 7307 | 0.210 | 0.228 | -14.63% | [-19.47%, -10.11%] | 1.000 | 1.00 | NO EDGE |
| V35_right_tail_over_015_035_buy_over | OOS_pooled | 8789 | 0.221 | 0.239 | -13.96% | [-18.08%, -9.78%] | 1.000 | 1.00 | NO EDGE |
| V36_right_tail_over_015_035_fade_under | F3 | 7307 | 0.790 | 0.792 | -2.19% | [-3.56%, -0.71%] | 1.000 | 1.00 | NO EDGE |
| V36_right_tail_over_015_035_fade_under | OOS_pooled | 8789 | 0.779 | 0.790 | -3.44% | [-4.79%, -2.11%] | 1.000 | 1.00 | NO EDGE |
| V37_longshot_fade_NBA | F3 | 13628 | 0.835 | 0.840 | -2.31% | [-3.06%, -1.58%] | 1.000 | 1.00 | NO EDGE |
| V37_longshot_fade_NBA | OOS_pooled | 13748 | 0.834 | 0.840 | -2.32% | [-3.13%, -1.62%] | 1.000 | 1.00 | NO EDGE |
| V38_longshot_fade_NFL | OOS_pooled | 1739 | 0.722 | 0.787 | -10.33% | [-13.11%, -7.49%] | 1.000 | 1.00 | NO EDGE |
| V39_longshot_fade_NCAAB | F3 | 10014 | 0.857 | 0.863 | -2.25% | [-3.42%, -1.05%] | 1.000 | 1.00 | NO EDGE |
| V39_longshot_fade_NCAAB | OOS_pooled | 15445 | 0.844 | 0.854 | -2.74% | [-3.60%, -1.82%] | 1.000 | 1.00 | NO EDGE |
| V40_longshot_fade_NHL | F3 | 2261 | 0.840 | 0.840 | -1.56% | [-4.12%, +0.85%] | 0.879 | 1.00 | NO EDGE |
| V40_longshot_fade_NHL | OOS_pooled | 2397 | 0.833 | 0.835 | -1.84% | [-4.52%, +0.46%] | 0.935 | 1.00 | NO EDGE |
| V41_longshot_buy_NBA | F3 | 13628 | 0.165 | 0.180 | -14.97% | [-18.31%, -11.61%] | 1.000 | 1.00 | NO EDGE |
| V41_longshot_buy_NBA | OOS_pooled | 13748 | 0.166 | 0.181 | -15.10% | [-18.15%, -11.55%] | 1.000 | 1.00 | NO EDGE |
| V42_longshot_buy_NFL | OOS_pooled | 1739 | 0.278 | 0.288 | -9.80% | [-17.19%, -2.52%] | 0.995 | 1.00 | NO EDGE |
| V43_longshot_buy_NCAAB | F3 | 10014 | 0.143 | 0.158 | -16.22% | [-22.30%, -10.30%] | 1.000 | 1.00 | NO EDGE |
| V43_longshot_buy_NCAAB | OOS_pooled | 15445 | 0.156 | 0.185 | -21.80% | [-25.70%, -17.98%] | 1.000 | 1.00 | NO EDGE |
| V44_longshot_buy_NHL | F3 | 2261 | 0.160 | 0.179 | -17.42% | [-28.12%, -5.98%] | 0.997 | 1.00 | NO EDGE |
| V44_longshot_buy_NHL | OOS_pooled | 2397 | 0.167 | 0.187 | -17.19% | [-27.06%, -5.88%] | 0.999 | 1.00 | NO EDGE |
| V45_prior_exact_line_fade_no_longshot | F3 | 0 | n/a | n/a | n/a | n/a | n/a | n/a | INSUFFICIENT_N |
| V45_prior_exact_line_fade_no_longshot | OOS_pooled | 0 | n/a | n/a | n/a | n/a | n/a | n/a | INSUFFICIENT_N |
| V46_prior_exact_line_buy_yes_longshot | F3 | 0 | n/a | n/a | n/a | n/a | n/a | n/a | INSUFFICIENT_N |
| V46_prior_exact_line_buy_yes_longshot | OOS_pooled | 0 | n/a | n/a | n/a | n/a | n/a | n/a | INSUFFICIENT_N |
| V47_prior_nm_high_buy_yes_longshot | F3 | 852 | 0.222 | 0.208 | -0.96% | [-13.41%, +11.01%] | 0.574 | 1.00 | NO EDGE |
| V47_prior_nm_high_buy_yes_longshot | OOS_pooled | 978 | 0.225 | 0.220 | -5.02% | [-16.37%, +5.73%] | 0.801 | 1.00 | NO EDGE |
| V48_prior_any_nm_fade_no_longshot | F3 | 2666 | 0.813 | 0.819 | -2.58% | [-4.60%, -0.52%] | 0.993 | 1.00 | NO EDGE |
| V48_prior_any_nm_fade_no_longshot | OOS_pooled | 3056 | 0.801 | 0.813 | -3.36% | [-5.29%, -1.44%] | 0.999 | 1.00 | NO EDGE |
| V49_prior_any_nm_buy_yes_longshot | F3 | 2666 | 0.187 | 0.200 | -13.19% | [-21.27%, -5.41%] | 1.000 | 1.00 | NO EDGE |
| V49_prior_any_nm_buy_yes_longshot | OOS_pooled | 3056 | 0.199 | 0.213 | -13.02% | [-19.88%, -6.29%] | 1.000 | 1.00 | NO EDGE |
| V50_prior_two_nm_low_fade_no_longshot | F3 | 517 | 0.818 | 0.797 | +0.64% | [-3.70%, +4.50%] | 0.389 | 1.00 | NO EDGE |
| V50_prior_two_nm_low_fade_no_longshot | OOS_pooled | 623 | 0.801 | 0.792 | -0.98% | [-5.14%, +3.06%] | 0.685 | 1.00 | NO EDGE |
| V51_prior_two_nm_low_buy_yes_longshot | F3 | 517 | 0.182 | 0.221 | -23.62% | [-36.93%, -8.86%] | 0.999 | 1.00 | NO EDGE |
| V51_prior_two_nm_low_buy_yes_longshot | OOS_pooled | 623 | 0.199 | 0.235 | -20.97% | [-33.73%, -7.69%] | 0.999 | 1.00 | NO EDGE |
| V52_rolling_model_buy_yes_longshot_edge05 | F3 | 2645 | 0.183 | 0.194 | -12.36% | [-20.47%, -4.91%] | 0.999 | 1.00 | NO EDGE |
| V52_rolling_model_buy_yes_longshot_edge05 | OOS_pooled | 3103 | 0.201 | 0.209 | -10.44% | [-17.29%, -4.03%] | 0.999 | 1.00 | NO EDGE |
| V53_rolling_model_fade_no_longshot_edge05 | F3 | 2182 | 0.834 | 0.824 | -0.53% | [-2.70%, +1.63%] | 0.682 | 1.00 | NO EDGE |
| V53_rolling_model_fade_no_longshot_edge05 | OOS_pooled | 2431 | 0.822 | 0.820 | -1.47% | [-3.73%, +0.59%] | 0.925 | 1.00 | NO EDGE |
| V54_live_model_buy_yes_longshot_edge05 | F3 | 1010 | 0.164 | 0.170 | -10.61% | [-22.55%, +2.45%] | 0.945 | 1.00 | NO EDGE |
| V55_live_model_fade_no_longshot_edge05 | F3 | 732 | 0.751 | 0.760 | -3.47% | [-7.93%, +1.08%] | 0.926 | 1.00 | NO EDGE |
| V56_live_model_buy_yes_longshot_edge02 | F3 | 2326 | 0.148 | 0.159 | -13.90% | [-24.02%, -3.78%] | 0.995 | 1.00 | NO EDGE |
| V57_live_model_fade_no_longshot_edge02 | F3 | 1804 | 0.789 | 0.788 | -1.84% | [-4.64%, +0.82%] | 0.906 | 1.00 | NO EDGE |
| V58_fbq747_live_ceiling_yes_v2 | F3 | 696 | 0.250 | 0.270 | -13.83% | [-25.96%, -1.44%] | 0.985 | 1.00 | NO EDGE |
| V59_fbq747_live_ceiling_fade_no_v2 | F3 | 696 | 0.750 | 0.747 | -2.17% | [-6.86%, +2.41%] | 0.813 | 1.00 | NO EDGE |
| V60_fbq809_nfl_prop_no_ceiling_buy_no | OOS_pooled | 29 | 0.931 | 0.909 | +1.28% | [-9.56%, +9.70%] | 0.365 | 1.00 | INSUFFICIENT_N |
| V61_fbq809_nfl_prop_no_ceiling_fade_yes | OOS_pooled | 29 | 0.069 | 0.159 | -60.23% | [-100.00%, -1.22%] | 0.977 | 1.00 | INSUFFICIENT_N |

Notes: V30/V31 are F3-only (historical real-vig sources have no asks below 0.0526). V60/V61 (FBQ-809) fail n>=30. V45/V46 (prior actual exactly equals half-point line) have zero eligible rows by integer-vs-half-point geometry and are counted as INSUFFICIENT_N.

## 4. Calibration (real asks, hit vs mean ask and fair)

| cell | n | hit | mean ask | mean fair | Brier ask | ECE | hit-ask pp | ROI post-fee |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| F3|longshot_buy|005_015 | 12712 | 0.0887 | 0.1018 | 0.0911 | 0.0803 | 0.0131 | -1.31 | -20.63% |
| F3|longshot_fade|005_015 | 12712 | 0.9113 | 0.9196 | 0.9089 | 0.0801 | 0.0088 | -0.83 | -1.97% |
| F3|longshot_buy|015_025 | 9209 | 0.1798 | 0.1948 | 0.1848 | 0.1470 | 0.0150 | -1.50 | -14.95% |
| F3|longshot_fade|015_025 | 9209 | 0.8202 | 0.8252 | 0.8152 | 0.1468 | 0.0074 | -0.51 | -2.36% |
| F3|longshot_buy|025_035 | 5706 | 0.2709 | 0.2916 | 0.2827 | 0.1970 | 0.0207 | -2.07 | -13.05% |
| F3|longshot_fade|025_035 | 5706 | 0.7291 | 0.7261 | 0.7173 | 0.1965 | 0.0029 | 0.29 | -2.29% |
| F3|longshot_buy|003_005 | 1550 | 0.0290 | 0.0439 | 0.0348 | 0.0285 | 0.0149 | -1.49 | -46.14% |
| F3|longshot_fade|003_005 | 1550 | 0.9710 | 0.9740 | 0.9652 | 0.0282 | 0.0030 | -0.30 | -1.32% |
| F3|longshot_buy|035_045 | 1855 | 0.3698 | 0.3908 | 0.3828 | 0.2333 | 0.0210 | -2.10 | -9.97% |
| F3|longshot_fade|035_045 | 1855 | 0.6302 | 0.6251 | 0.6172 | 0.2332 | 0.0081 | 0.50 | -2.32% |
| F3|series_KXNBA3PT|longshot_buy|005_035 | 3603 | 0.1643 | 0.1820 | 0.1718 | 0.1308 | 0.0177 | -1.77 | -16.55% |
| F3|series_KXNBA3PT|longshot_fade|005_035 | 3603 | 0.8357 | 0.8384 | 0.8282 | 0.1304 | 0.0035 | -0.28 | -1.98% |
| F3|series_KXNBAAST|longshot_buy|005_035 | 2578 | 0.1521 | 0.1689 | 0.1590 | 0.1250 | 0.0168 | -1.68 | -16.96% |
| F3|series_KXNBAAST|longshot_fade|005_035 | 2578 | 0.8479 | 0.8508 | 0.8410 | 0.1246 | 0.0191 | -0.28 | -1.90% |
| F3|series_KXNBAPTS|longshot_buy|005_035 | 3619 | 0.1763 | 0.1847 | 0.1753 | 0.1397 | 0.0105 | -0.84 | -11.80% |
| F3|series_KXNBAPTS|longshot_fade|005_035 | 3619 | 0.8237 | 0.8341 | 0.8247 | 0.1395 | 0.0108 | -1.04 | -2.92% |
| F3|series_KXNBAREB|longshot_buy|005_035 | 3828 | 0.1646 | 0.1795 | 0.1691 | 0.1318 | 0.0149 | -1.49 | -15.29% |
| F3|series_KXNBAREB|longshot_fade|005_035 | 3828 | 0.8354 | 0.8413 | 0.8309 | 0.1316 | 0.0128 | -0.59 | -2.33% |
| F3|series_KXNCAAMBSPREAD|longshot_buy|005_035 | 4094 | 0.1385 | 0.1493 | 0.1400 | 0.1120 | 0.0108 | -1.08 | -14.86% |
| F3|series_KXNCAAMBSPREAD|longshot_fade|005_035 | 4094 | 0.8615 | 0.8692 | 0.8600 | 0.1120 | 0.0090 | -0.77 | -2.34% |
| F3|series_KXNCAAMBTOTAL|longshot_buy|005_035 | 5920 | 0.1468 | 0.1633 | 0.1521 | 0.1210 | 0.0165 | -1.65 | -17.08% |
| F3|series_KXNCAAMBTOTAL|longshot_fade|005_035 | 5920 | 0.8532 | 0.8592 | 0.8479 | 0.1208 | 0.0128 | -0.60 | -2.18% |
| F3|series_KXNHLPTS|longshot_buy|005_035 | 2261 | 0.1597 | 0.1788 | 0.1695 | 0.1277 | 0.0199 | -1.91 | -17.42% |
| F3|series_KXNHLPTS|longshot_fade|005_035 | 2261 | 0.8403 | 0.8398 | 0.8305 | 0.1273 | 0.0108 | 0.05 | -1.56% |
| OOS_pooled|longshot_buy|005_015 | 13682 | 0.0866 | 0.1033 | 0.0906 | 0.0788 | 0.0167 | -1.67 | -23.54% |
| OOS_pooled|longshot_fade|005_015 | 13682 | 0.9134 | 0.9220 | 0.9094 | 0.0784 | 0.0091 | -0.86 | -2.00% |
| OOS_pooled|fbq809_NFL_prop_NO_085_098 | 29 | 0.9310 | 0.9092 | 0.8515 | 0.0677 | 0.0282 | 2.18 | +1.28% |

Calibration read: F3 longshot low-side asks are slightly overpriced versus realized hit in every band (hit-ask about -0.3pp to -2.1pp); fade/high side is near fair with normal-vig overround. Fees dominate the residual.

## 5. Near-miss lines and inverse side (post-game-selected diagnostic only)

Definition: half-point line, |actual - line| == 0.5, consistency-checked, DNP excluded. Inverse side is the opposite of the losing over/under side. Inverse conditional hit is 100% by construction and is NOT a tradable claim; it is excluded from EDGE claims and formal strategy multiplicity.

| split | n scored | near-miss share | over-loss share | under-loss share | longshot over n | over near-miss share | inv cond over n / ask / ROI | longshot under n | under near-miss share | inv cond under n / ask / ROI |
|---|---:|---:|---:|---:|---:|---:|---|---:|---:|---|
| F1 | 37,557 | 0.283 | 0.157 | 0.126 | 1,305 | 0.170 | 222 / 0.790 / +23.77% | 497 | 0.157 | 78 / 0.779 / +25.30% |
| F2 | 38,227 | 0.275 | 0.153 | 0.121 | 190 | 0.379 | 72 / 0.750 / +29.95% | 3 | 0.000 | n/a |
| F3 | 16,801 | 0.248 | 0.147 | 0.101 | 10,799 | 0.165 | 1784 / 0.820 / +19.73% | 5,014 | 0.145 | 727 / 0.809 / +21.30% |
| OOS_pooled | 92,585 | 0.273 | 0.154 | 0.119 | 12,294 | 0.169 | 2078 / 0.815 / +20.48% | 5,514 | 0.146 | 805 / 0.806 / +21.68% |

Pre-game prior near-miss strategy results (V13-V19, V45-V51): none certified; see ledger. V51 F2 is n=30 ROI +34.8% (p=0.08, q=1.0) and must be treated as small-sample noise; pooled OOS for V51 is negative (-21.0%).

## 6. FBQ-747 and FBQ-809 audit rows

- **FBQ-747 live-model calibration (F3 props, n=16862/16880):** mean model P(NO) 0.640, actual NO hit 0.631, Brier model 0.1391 vs NO ask 0.1354, ECE 0.0186.
  Model NO 0.80-0.86 band: n=2443, model P(NO) 0.832, actual NO hit 0.824, mean NO ask 0.840, mean YES ask 0.179.
  Tested variants: V24-V29 (hist analog + live ceiling YES/inverse) and new V58-V59 (live ceiling v2/inverse). All are NO EDGE; V58 F3 n=696 ROI -13.83% (q=1.0), V59 F3 n=696 ROI -2.17% (q=1.0).
- **FBQ-809 NFL structural NO ceilings: data gap.** NFL prop NO 0.85-0.98 historical n=531 by split {'T0': 502, 'F1': 23, 'F2': 6}, by season {'2023-24': 502, '2024-25': 23, '2025-26': 6}; F3 NFL rows=0. Role/target-share/snap-share veto features available=False. Price-only proxy V60/V61 is INSUFFICIENT_N (pooled OOS n=29: V60 +1.28%, V61 -60.23%; no certification possible).

## 7. Leakage checks

- Strict chronological splits: True (T0 max 2024-04-18 < F1 min 2024-09-05; F1 max 2025-04-17 < F2 min 2025-09-04; F2 max 2026-04-16 < F3 min 2026-12-03).
- Prior-feature lookahead violations: 0 across 92,592 checked prop legs (strict date < leg date).
- Max date used: 2026-12-26; cutoff <= 2026-12-26 enforced: True.
- fair == ask rate: 0.0 (no translated_main_fair synthetic asks).
- Outcome consistency actual vs y after filters: 1.0 over 131,347 scored rows.
- F3 slate dates use America/New_York ET game dates (from game_start_utc), not raw UTC slicing; Nov 28-29 excluded globally.

## 8. Multiple testing and canonical validation

- Ledger: `FBQ-FS-20261229-1702-0109_multiple_testing_ledger.csv` — 267 rows; formal strategy cells 204, calibration cells 63. BH and Holm q-values computed globally; q_bh_hypothesis is BH within strategy/model cells. Zero cells pass q <= 0.05 with positive post-fee ROI.
- Frozen evaluator (`frozen_evaluator/1.0.1`) logged 59 variant-level representative rows to append-only `experiment_log.jsonl` (family `longshot_right_tail`, status discard, taker exact fee). Label sanity: ['OK', 'SKIPPED'].
- Blind recompute on headline new-variant OOS cell V34_right_tail_over_005_015_fade_under: result=REPRO_OK_NO_EDGE (cli_rc=0, reproduction_ok=True). Claimed: {"headline_oos_V34_right_tail_over_005_015_fade_under": {"n": 6853, "hit_rate": 0.9106960455275062, "brier": 0.08055676088779977, "roi_post_fee": -0.017686639236915977}}
- Disk hygiene: `eval_preds.parquet` and all temp CSVs were deleted after logging/blind recompute; no raw prediction dumps remain. Shared inputs were not modified.

## 9. Limitations and interpretation

- Historical real-vig longshot alt-line coverage is thin in NBA (274-270 low-ask legs) and NFL/NHL props (book_contract); translated_main_fair NBA alt ladder rows are zero-vig synthetic and banned.
- F3 holdout contains no NFL rows; NCAAB game contracts lack final score actuals so near-miss diagnostics cover NBA/NHL props only.
- Prior-game features use normalized player names for historical book_contract (no player id) and pid/box joins for F3; name collisions are possible.
- Near-miss inverse conditional ROI is post-game selected and excluded from EDGE claims and multiplicity testing.
- Historical multi-book consensus (gh029_nba) uses median across >=3 books; book_contract/book_game_contract are real-vig contract prices with ask>fair.
- FBQ-809 role/target-share/snap-share veto features are absent from the frozen panel and F3 has no NFL rows; only the price-only NFL NO-ceiling proxy is tested.
- All new V30-V61 variants are static/prior-feature rules declared before evaluation; no outcome-based threshold tuning.

## 10. Files

- Report: `research/freebuff_runs/FBQ-FS-20261229-1702-0109_longshot_right_tail.md`
- Compact JSON: `research/freebuff_runs/FBQ-FS-20261229-1702-0109_longshot_right_tail.json`
- Ledger: `research/freebuff_runs/FBQ-FS-20261229-1702-0109_multiple_testing_ledger.csv`
- Variant summary: `research/freebuff_runs/FBQ-FS-20261229-1702-0109_variant_summary.csv`
- Calibration: `research/freebuff_runs/FBQ-FS-20261229-1702-0109_calibration_summary.csv`
- Work scripts/inputs: `research/freebuff_runs/fbq_fs_20261229_1702_0109_longshot_work/` (run script `run_all.py`; finalize script `finalize.py`)
