# SLQ-074: FBQ-661 DEPLOYABLE FIX Execution Frontier: Containment-Seeded SGPx RFQ Quote-Acceptance Thresholds, CONST_CORR_MID and Dilution Audit

**Verdict: NO EDGE (EDGE=False, DEPLOYABLE_FIX=True conditional on live RFQ quotes; generated 2026-12-26T14:07:40.886657+00:00)**

## Executive summary
- Coverage gate: F3 full gate=True (Dec settled ET dates=20, valid ticker-sides=59609, matched F3 legs=27688 / dates=17 / games=107).
- Formal tests=1622 across the entire grid (BH<=0.05=128, Holm<=0.05=0); B=2000 gid/ET-date clustered bootstrap plus 5-day circular block wealth paths.
- F3 core_uu ROI_all: indep ask H=1.00 +13.194%, H=1.09 +4.189%; CONST_CORR_MID H=1.00 -23.368%. hyb3_uu indep H=1.00 +14.998%, H=1.09 +5.758%; CONST_CORR H=1.00 -22.294%.
- F3 controls: hyb4_uu indep H=1.00 +13.439%; orthogonal T4 -21.995%; singles T5 -4.748%.

## Strongest counterargument tested head-on
Counterargument: if the live Kalshi RFQ market maker prices same-player PTS+3PM Under+Under correlation near CONST_CORR_MID, then the containment lift is already priced in, core_uu/hyb3_uu have negative EV at every realistic H>=1.05, and adding disjoint 80-92c legs dilutes any surplus and raises discrete-$1 variance.
- Under CONST_CORR_MID pricing (M_train * mid/fair product), F3 core_uu ROI at H=1.00 is -23.368%; hyb3_uu -22.294%; hyb4_uu -22.968%. The counterargument is CONFIRMED for CONST_CORR_MID-priced quotes: EV is negative already at H=1.00 and worsens monotonically for H>=1.03.
- Under naive independent ask-product pricing, positive realized ROI exists only when the quote is near the product of asks (H below the tier break-even H*): core_uu indep H=1.00 +13.194% vs H=1.09 +4.189%. Any market maker quoting at CONST_CORR_MID would fail the quote-acceptance filter.
- Dilution verdict: 0/420 dilution tests survive Holm correction; 16 pass BH-only (mostly T2 hyb3>core at matched H and W0; no hyb4 ROI contrast passes BH). Therefore adding 80-92c legs does NOT robustly beat pure core_uu after BH+Holm; the point-estimate hyb3 improvement is not multiplicity-robust.
- Dilution: paired (hyb3-core) and (hyb4-core) contrasts are reported at matched H and matched $1 bankroll W0, with date-clustered paired bootstrap and BH+Holm over the whole grid. See dilution section and JSON for exact q-values.

## Method and data
- Read-only inputs: `fs_parlay_legs.parquet` (real-vig consensus_main NBA core; translated_main_fair used=0, banned=631421), `fs_nba_base.parquet` (historical alt-line band legs + archetype map), `quote_time_log/log/*.parquet`, `results.jsonl`, `data/real_kalshi_combos.jsonl` (read-only audit). No SQLite DB was opened or modified.
- F3 coverage: date 2026-12-03..2026-12-25, 17 ET dates, 27688 matched legs, 107 games; Dec settled ET dates=20, valid ticker-sides=59609. Nov 28-29 excluded; DNP excluded; ET slate dates from UTC->America/New_York.
- Walk-forward: F1 2023-24 -> 2024-25; F2 2023-24..2024-25 -> 2025-26; F3 train 2023-24..2025-26 -> Dec-2026 real Kalshi asks. COP_T4 Student-t(4) copula fitted only on training seasons; M_train fitted only on training seasons; orthogonal control T4 uses M=1.0 because SLQ-069 found cross-game residual correlation near 0 (empirical M_cross diagnostic is stored in JSON).
- Pricing bases: (a) indep_ask = product of leg asks * H; (b) const_corr_mid = M_train * product of leg mid/fair * H (T1-T3), M=1.0 * mid/fair product (T4 orthogonal), fair price (T5 single). Exact ceil taker fee applied. F1/F2 hybrid hp legs use book-implied alt-line fair as price proxy (diagnostic only); F3 hybrid legs use real Kalshi asks.

## Walk-forward probability calibration (COP_T4 vs B1/devig and CONST_CORR_MID)
| fold | arch | n | n_dates | hit | mean model | dBrier vs B1/devig | CI_gid | dBrier vs CONST_CORR_MID |
|---|---|---:|---:|---:|---:|---|---:|---:|
| F1 | T1_core_uu | 5838 | 160 | +0.404 | +0.399 | -0.02075 | [-0.02405, -0.01769] | -0.00053 |
| F1 | T2_hyb3_uu | 5484 | 134 | +0.349 | +0.339 | -0.01548 | [-0.01827, -0.01260] | -0.00016 |
| F1 | T3_hyb4_uu | 4299 | 90 | +0.297 | +0.288 | -0.01110 | [-0.01367, -0.00845] | -0.00069 |
| F2 | T1_core_uu | 5476 | 159 | +0.407 | +0.398 | -0.02229 | [-0.02554, -0.01885] | -0.00036 |
| F2 | T2_hyb3_uu | 5221 | 139 | +0.348 | +0.339 | -0.01590 | [-0.01885, -0.01280] | +0.00007 |
| F2 | T3_hyb4_uu | 3886 | 89 | +0.313 | +0.289 | -0.01445 | [-0.01732, -0.01137] | -0.00007 |
| F3 | T1_core_uu | 1207 | 17 | +0.392 | +0.409 | -0.00560 | [-0.00946, -0.00158] | -0.02243 |
| F3 | T2_hyb3_uu | 1194 | 16 | +0.348 | +0.349 | -0.00577 | [-0.00964, -0.00203] | -0.01435 |
| F3 | T3_hyb4_uu | 1114 | 13 | +0.297 | +0.297 | -0.00426 | [-0.00784, -0.00080] | -0.01382 |

F1/F2 gap-tier and archetype stratification tables are in JSON (`folds.F1/F2.stratification`); F3 is shown below.

## F3 real-ask RFQ haircut surface (ROI all tickets)
### Pricing base: indep_ask
| arch | H=1.00 | H=1.03 | H=1.06 | H=1.09 | H=1.12 | H=1.15 | H=1.20 | n_dates |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| T1_core_uu | +13.194% | +10.017% | +7.008% | +4.189% | +1.510% | -1.030% | -4.968% | 17 |
| T2_hyb3_uu | +14.998% | +11.736% | +8.658% | +5.758% | +3.003% | +0.425% | -3.622% | 16 |
| T3_hyb4_uu | +13.439% | +10.213% | +7.149% | +4.237% | +1.504% | -1.078% | -5.091% | 13 |
| T4_orthogonal_2_3leg | -21.995% | -24.234% | -26.281% | -28.244% | -30.060% | -31.772% | -34.471% | 16 |
| T5_singles_ptstpm_under | -4.748% | -7.397% | -9.866% | -12.152% | -14.326% | -16.324% | -19.307% | 17 |

### Pricing base: const_corr_mid
| arch | H=1.00 | H=1.03 | H=1.06 | H=1.09 | H=1.12 | H=1.15 | H=1.20 | n_dates |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| T1_core_uu | -23.368% | -25.238% | -26.933% | -28.435% | -29.812% | -31.060% | -32.884% | 17 |
| T2_hyb3_uu | -22.294% | -24.391% | -26.367% | -28.210% | -29.911% | -31.484% | -33.881% | 16 |
| T3_hyb4_uu | -22.968% | -25.123% | -27.138% | -29.044% | -30.842% | -32.535% | -35.157% | 13 |
| T4_orthogonal_2_3leg | -19.060% | -21.436% | -23.623% | -25.641% | -27.562% | -29.326% | -32.105% | 16 |
| T5_singles_ptstpm_under | -3.532% | -6.175% | -8.695% | -11.043% | -13.262% | -15.319% | -18.365% | 17 |

## F3 E[log W]/slate at $1 discrete bankrolls (selected one-ticket-per-ET-date policy)
| arch | pricing | H | B0=$10 | B0=$25 | B0=$100 | B0=$500 | CVaR95 dd $100 | P(ruin) $100 |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| T1_core_uu | indep_ask | 1.00 | +0.0319 | +0.0149 | +0.0118 | +0.0150 | +0.305 | +0.000 |
| T1_core_uu | indep_ask | 1.09 | +0.0632 | +0.0336 | +0.0220 | +0.0316 | +0.222 | +0.000 |
| T1_core_uu | indep_ask | 1.20 | +0.0647 | +0.0346 | +0.0239 | +0.0286 | +0.197 | +0.000 |
| T1_core_uu | const_corr_mid | 1.00 | +0.0317 | +0.0148 | +0.0018 | +0.0058 | +0.164 | +0.000 |
| T1_core_uu | const_corr_mid | 1.09 | +0.0382 | +0.0184 | +0.0052 | +0.0074 | +0.147 | +0.000 |
| T1_core_uu | const_corr_mid | 1.20 | +0.0547 | +0.0281 | +0.0084 | +0.0123 | +0.149 | +0.000 |
| T2_hyb3_uu | indep_ask | 1.00 | +0.0788 | +0.0437 | +0.0302 | +0.0377 | +0.178 | +0.000 |
| T2_hyb3_uu | indep_ask | 1.09 | +0.0814 | +0.0455 | +0.0320 | +0.0371 | +0.137 | +0.000 |
| T2_hyb3_uu | indep_ask | 1.20 | +0.0864 | +0.0491 | +0.0312 | +0.0368 | +0.123 | +0.000 |
| T2_hyb3_uu | const_corr_mid | 1.00 | +0.0907 | +0.0523 | +0.0167 | +0.0288 | +0.094 | +0.000 |
| T2_hyb3_uu | const_corr_mid | 1.09 | +0.0687 | +0.0368 | +0.0114 | +0.0156 | +0.086 | +0.000 |
| T2_hyb3_uu | const_corr_mid | 1.20 | +0.0830 | +0.0467 | +0.0153 | +0.0176 | +0.084 | +0.000 |
| T3_hyb4_uu | indep_ask | 1.00 | +0.0523 | +0.0253 | +0.0126 | +0.0105 | +0.202 | +0.000 |
| T3_hyb4_uu | indep_ask | 1.09 | +0.0477 | +0.0227 | -0.0019 | +0.0081 | +0.168 | +0.000 |
| T3_hyb4_uu | indep_ask | 1.20 | +0.0586 | +0.0289 | +0.0056 | +0.0114 | +0.129 | +0.000 |
| T3_hyb4_uu | const_corr_mid | 1.00 | +0.0812 | +0.0430 | +0.0132 | +0.0186 | +0.114 | +0.000 |
| T3_hyb4_uu | const_corr_mid | 1.09 | +0.0753 | +0.0392 | +0.0118 | +0.0131 | +0.114 | +0.000 |
| T3_hyb4_uu | const_corr_mid | 1.20 | +0.0437 | +0.0205 | +0.0057 | +0.0044 | +0.125 | +0.000 |
| T4_orthogonal_2_3leg | indep_ask | 1.00 | -0.0330 | -0.0112 | -0.0026 | -0.0005 | +0.154 | +0.000 |
| T4_orthogonal_2_3leg | indep_ask | 1.09 | +0.0219 | +0.0097 | +0.0026 | +0.0005 | +0.150 | +0.000 |
| T4_orthogonal_2_3leg | indep_ask | 1.20 | +0.0121 | +0.0051 | +0.0013 | +0.0003 | +0.150 | +0.000 |
| T4_orthogonal_2_3leg | const_corr_mid | 1.00 | -0.0220 | -0.0079 | -0.0019 | -0.0004 | +0.153 | +0.000 |
| T4_orthogonal_2_3leg | const_corr_mid | 1.09 | +0.0398 | +0.0190 | +0.0053 | +0.0011 | +0.151 | +0.000 |
| T4_orthogonal_2_3leg | const_corr_mid | 1.20 | +0.0329 | +0.0153 | +0.0042 | +0.0009 | +0.152 | +0.000 |
| T5_singles_ptstpm_under | indep_ask | 1.00 | +0.0198 | +0.0088 | +0.0023 | +0.0005 | +0.046 | +0.000 |
| T5_singles_ptstpm_under | indep_ask | 1.09 | -0.1967 | -0.0002 | -0.0000 | -0.0000 | +0.152 | +0.000 |
| T5_singles_ptstpm_under | indep_ask | 1.20 | +0.0144 | +0.0062 | +0.0016 | +0.0003 | +0.144 | +0.000 |
| T5_singles_ptstpm_under | const_corr_mid | 1.00 | +0.0014 | +0.0006 | +0.0001 | +0.0000 | +0.038 | +0.000 |
| T5_singles_ptstpm_under | const_corr_mid | 1.09 | -0.1367 | +0.0010 | +0.0002 | +0.0000 | +0.157 | +0.000 |
| T5_singles_ptstpm_under | const_corr_mid | 1.20 | -0.1965 | -0.0025 | -0.0006 | -0.0001 | +0.149 | +0.000 |

Note on the E[logW] table: values are the point selected-ticket policy; the full JSON has date-clustered CIs, p-values, gid/date multiplicity results and 5-day block-bootstrap CVaR/P(ruin). No F3_LOGW cell survives BH<=0.05; small 16-17 date samples with $1-minimum bets can show positive realized point log-growth even when all-ticket ROI is negative.

## RFQ quote-acceptance thresholds (F3 primary; max tolerable haircut H*, min fill multiple; model acceptance uses bankroll-aware cmax table in JSON)
| arch | gap_tier | pricing | n | n_dates | median base | H*_roi | H*_roi CI_gid | H*_model(median p) | min fill_mult (median ROI) | min fill_mult (model) |
|---|---|---|---:|---:|---:|---:|---|---:|---:|---:|
| T1_core_uu | le4 <=4 | indep_ask | 338 | 17 | +0.189 | +1.262 | [+1.157, +1.379] | +1.167 | +4.204 | +4.545 |
| T1_core_uu | le4 <=4 | const_corr_mid | 338 | 17 | +0.283 | +0.840 | [+0.763, +0.918] | +0.777 | +4.206 | +4.545 |
| T1_core_uu | b4_8 (4,8] | indep_ask | 244 | 17 | +0.339 | +1.240 | [+1.148, +1.333] | +1.209 | +2.379 | +2.439 |
| T1_core_uu | b4_8 (4,8] | const_corr_mid | 244 | 17 | +0.513 | +0.826 | [+0.770, +0.887] | +0.799 | +2.360 | +2.439 |
| T1_core_uu | b8_12 (8,12] | indep_ask | 240 | 17 | +0.510 | +1.006 | [+0.929, +1.082] | +1.176 | +1.948 | +1.667 |
| T1_core_uu | b8_12 (8,12] | const_corr_mid | 240 | 17 | +0.783 | +0.663 | [+0.613, +0.716] | +0.766 | +1.926 | +1.667 |
| T1_core_uu | gt12 >12 | indep_ask | 385 | 17 | +0.234 | +1.116 | [+1.047, +1.187] | +1.154 | +3.828 | +3.704 |
| T1_core_uu | gt12 >12 | const_corr_mid | 385 | 17 | +0.352 | +0.742 | [+0.696, +0.789] | +0.767 | +3.829 | +3.704 |
| T2_hyb3_uu | le4 <=4 | indep_ask | 335 | 16 | +0.163 | +1.206 | [+1.085, +1.340] | +1.103 | +5.079 | +5.556 |
| T2_hyb3_uu | le4 <=4 | const_corr_mid | 335 | 16 | +0.244 | +0.810 | [+0.721, +0.903] | +0.738 | +5.061 | +5.556 |
| T2_hyb3_uu | b4_8 (4,8] | indep_ask | 241 | 16 | +0.286 | +1.300 | [+1.195, +1.403] | +1.190 | +2.692 | +2.941 |
| T2_hyb3_uu | b4_8 (4,8] | const_corr_mid | 241 | 16 | +0.428 | +0.866 | [+0.787, +0.941] | +0.795 | +2.702 | +2.941 |
| T2_hyb3_uu | b8_12 (8,12] | indep_ask | 238 | 16 | +0.444 | +1.036 | [+0.940, +1.123] | +1.147 | +2.173 | +1.961 |
| T2_hyb3_uu | b8_12 (8,12] | const_corr_mid | 238 | 16 | +0.674 | +0.684 | [+0.629, +0.743] | +0.757 | +2.169 | +1.961 |
| T2_hyb3_uu | gt12 >12 | indep_ask | 380 | 16 | +0.205 | +1.134 | [+1.051, +1.226] | +1.073 | +4.304 | +4.545 |
| T2_hyb3_uu | gt12 >12 | const_corr_mid | 380 | 16 | +0.302 | +0.754 | [+0.694, +0.817] | +0.728 | +4.389 | +4.545 |
| T3_hyb4_uu | le4 <=4 | indep_ask | 306 | 13 | +0.141 | +1.234 | [+1.095, +1.419] | +1.131 | +5.725 | +6.250 |
| T3_hyb4_uu | le4 <=4 | const_corr_mid | 306 | 13 | +0.208 | +0.837 | [+0.734, +0.946] | +0.770 | +5.751 | +6.250 |
| T3_hyb4_uu | b4_8 (4,8] | indep_ask | 224 | 13 | +0.229 | +1.218 | [+1.081, +1.344] | +1.223 | +3.588 | +3.571 |
| T3_hyb4_uu | b4_8 (4,8] | const_corr_mid | 224 | 13 | +0.344 | +0.816 | [+0.733, +0.909] | +0.814 | +3.561 | +3.571 |
| T3_hyb4_uu | b8_12 (8,12] | indep_ask | 224 | 13 | +0.389 | +1.022 | [+0.916, +1.117] | +1.104 | +2.513 | +2.326 |
| T3_hyb4_uu | b8_12 (8,12] | const_corr_mid | 224 | 13 | +0.584 | +0.682 | [+0.615, +0.756] | +0.736 | +2.509 | +2.326 |
| T3_hyb4_uu | gt12 >12 | indep_ask | 360 | 13 | +0.174 | +1.132 | [+1.041, +1.221] | +1.092 | +5.080 | +5.263 |
| T3_hyb4_uu | gt12 >12 | const_corr_mid | 360 | 13 | +0.258 | +0.760 | [+0.694, +0.830] | +0.736 | +5.091 | +5.263 |

Machine-readable acceptance rule: for a live RFQ quote at price q over base b (indep ask product or M_train*mid/fair), ACCEPT iff q <= b * H*; equivalently gross fill_mult=1/q >= 1/(b*H*). Model ROI break-even: c_max(p)=max cent price with c+fee(c)<=p; unconstrained by base, accept iff q<=c_max(p_cop_t4). Full tables are in the JSON (`folds.*.thresholds` and `rfq_acceptance_model_table`).

## Dilution audit: paired (hyb3_uu - core_uu) and (hyb4_uu - core_uu), F3
| contrast | pricing | H | d_ROI | CI_date | p_le0 | d_logW($100) | CI_date | p_le0 |
|---|---|---:|---:|---|---:|---:|---|---:|
| T2_hyb3_uu_minus_core_uu | indep_ask | 1.00 | +102.353% | [-97.693%, +337.417%] | +0.187 | +0.0161 | [-0.0328, +0.0660] | +0.255 |
| T3_hyb4_uu_minus_core_uu | indep_ask | 1.00 | +15.021% | [-170.986%, +242.502%] | +0.478 | -0.0064 | [-0.0474, +0.0348] | +0.617 |
| T2_hyb3_uu_minus_core_uu | indep_ask | 1.09 | +75.619% | [+25.589%, +125.805%] | +0.002 | +0.0075 | [+0.0047, +0.0102] | +0.000 |
| T3_hyb4_uu_minus_core_uu | indep_ask | 1.09 | -161.597% | [-351.042%, -6.675%] | +0.985 | -0.0367 | [-0.0763, -0.0040] | +0.990 |
| T2_hyb3_uu_minus_core_uu | indep_ask | 1.20 | +50.456% | [+11.327%, +102.618%] | +0.005 | +0.0046 | [+0.0018, +0.0078] | +0.000 |
| T3_hyb4_uu_minus_core_uu | indep_ask | 1.20 | -147.180% | [-394.485%, +157.255%] | +0.843 | -0.0319 | [-0.0763, +0.0124] | +0.917 |
| T2_hyb3_uu_minus_core_uu | const_corr_mid | 1.00 | +156.653% | [+22.468%, +340.254%] | +0.003 | +0.0143 | [+0.0021, +0.0301] | +0.000 |
| T3_hyb4_uu_minus_core_uu | const_corr_mid | 1.00 | +154.552% | [-91.799%, +414.116%] | +0.128 | +0.0135 | [-0.0086, +0.0370] | +0.140 |
| T2_hyb3_uu_minus_core_uu | const_corr_mid | 1.09 | +133.077% | [+6.506%, +309.641%] | +0.010 | +0.0113 | [+0.0007, +0.0256] | +0.010 |
| T3_hyb4_uu_minus_core_uu | const_corr_mid | 1.09 | +175.865% | [+0.000%, +408.235%] | +0.033 | +0.0157 | [-0.0006, +0.0366] | +0.036 |
| T2_hyb3_uu_minus_core_uu | const_corr_mid | 1.20 | +133.021% | [+18.416%, +285.138%] | +0.001 | +0.0112 | [+0.0020, +0.0230] | +0.001 |
| T3_hyb4_uu_minus_core_uu | const_corr_mid | 1.20 | +37.427% | [+0.000%, +93.472%] | +0.122 | +0.0040 | [-0.0008, +0.0112] | +0.110 |

## F3 core_uu gap tier and player archetype stratification (COP_T4 probability)
| tier | n | n_dates | hit | mean model | dBrier vs devig | CI_gid | dBrier vs CONST_CORR |
|---|---:|---:|---:|---:|---|---:|---:|
| le4 <=4 | 338 | 17 | +0.281 | +0.278 | -0.00923 | [-0.01630, -0.00247] | -0.00511 |
| b4_8 (4,8] | 244 | 17 | +0.455 | +0.444 | -0.01042 | [-0.02122, -0.00001] | -0.01981 |
| b8_12 (8,12] | 240 | 17 | +0.492 | +0.563 | +0.00582 | [-0.00800, +0.01862] | -0.05200 |
| gt12 >12 | 385 | 17 | +0.387 | +0.405 | -0.00647 | [-0.01421, +0.00056] | -0.02088 |

| archetype | n | n_dates | hit | mean model | dBrier vs devig | dBrier vs CONST_CORR |
|---|---:|---:|---:|---:|---:|---:|
| center | 101 | 17 | +0.515 | +0.496 | -0.00836 | -0.02984 |
| forward | 482 | 17 | +0.380 | +0.399 | -0.00470 | -0.02075 |
| guard | 624 | 17 | +0.381 | +0.402 | -0.00584 | -0.02254 |

## CoS-088 disclosure and confidence
- CoS-088: 0 real 2-leg containment RFQ quotes on disk; containment rows are multi-leg cross-game parlays. All H-grid prices here are synthetic haircut surfaces relative to book/Kalshi ask product or M_train*mid/fair; live RFQ fill pricing is UNVERIFIED until >=15 ET dates of real 2-leg/3-leg containment quotes are logged.
- RFQ audit on disk: pregame rows=185, direct 2-leg pregame rows=1, containment rows=50 (median legs=43.5).
- Confidence: HIGH that CONST_CORR_MID-priced quotes destroy containment EV at H>=1.00 and that fee+cut arithmetic sets a hard break-even surface; HIGH on F3 coverage and exact ceiling fee mechanics; MODERATE on independent-ask break-even H* because F1/F2 hybrid prices use a book-implied fair proxy and F3 has 17 core_uu / 16 hyb3 / 13 hyb4 ET dates (hyb4 <14 flag TOO SHORT); LOW/UNKNOWN on live RFQ fill pricing until >=15 ET dates of real 2-leg/3-leg containment quotes are logged.

## Guardrails
- Research only; zero SQLite writes or reads; zero bets/APIs/secrets/live wiring; all writes under `research/freebuff_runs/`; no git commit/push; no intermediate prediction dumps retained.
- CoS-064: translated_main_fair used=0; real-vig consensus_main/book and real Kalshi asks only; ET slate dates; Nov 28-29/DNP excluded; exact ceil taker fee; no maker ROI/EDGE claim.
- Artifacts: script `research/freebuff_runs/slq074_fbq661_containment_sgpx_rfq_acceptance_frontier_and_dilution_audit.py`, JSON and this MD; 5-point summary appended to MASTER_FINDINGS.md.
