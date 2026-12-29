# FBQ-673 — exact trivariate NBA scoring decomposition FFT

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False). Generated 2026-12-26T10:08:09.138412+00:00.

## Hypothesis and design
Exact decomposition `PTS = 3*3PM + 2*2PM + FTM` via discrete FFT convolution of zero-inflated NB2 components, with marginal PTS/3PM alt-rung calibration, conditioned on causal shot-diet features, opponent paint-DFG%, opponent 3PA-allowed, and referee whistle-crew FTA rate. Evaluate out-of-sample walk-forward folds F1/F2 on historical real-vig `consensus_main` and F3 Dec-2026 real Kalshi asks/mid. Formal gates require strictly beating BOTH `B1_market_close` (F1/F2) AND Kalshi mid (plus devig proxy) with clustered 95% CI and BH q<=0.05.

## Data audit and guardrails
- F3 coverage gate=True: Dec ET settled dates=20, valid ticker-sides=58,148, F3 matched legs=26,824, legs dates=17, games=105.
- F3 alt-rung anchor coverage: pts alt=2131 with both anchors=1890 (+88.691%), tpm alt=2337 with both anchors=2337 (+100.000%).
- `translated_main_fair` rows used=0; banned rows available=631,421; `consensus_main` fair==ask rate=+0.000000. Historical marginal NBA legs=146,292.
- Feature coverage: paint DFG non-null=+0.989, mean=+0.546, rim DFG mean=+0.617, PZ non-null=+0.965, ref crew non-null=+0.964. PBP static profile is 2026-only and descriptive, never gate-eligible.
- RFQ audit uses true combo prices; empirical pair cuts OO=+1.0273, UU=+1.0335, constant=1.0854; no nth-root smearing or naive pA*pB claims.

## F1/F2 out-of-sample marginal results vs B1_market_close
| fold | cell | model | n | d_brier | d_ll |
|---|---|---|---|---|---|
| F1 | marg_pts_yes | MARG_FFT_RAW | 6499 | +0.05796 | +0.17914 |
| F1 | marg_pts_no | MARG_FFT_RAW | 6499 | +0.05796 | +0.17914 |
| F1 | marg_pts_yes | MARG_PLATT | 6499 | +0.00100 | +0.00201 |
| F1 | marg_pts_no | MARG_PLATT | 6499 | +0.00100 | +0.00201 |
| F1 | marg_pts_yes | MARG_RESID_CORE | 6499 | +0.00039 | +0.00079 |
| F1 | marg_pts_no | MARG_RESID_CORE | 6499 | +0.00039 | +0.00079 |
| F1 | marg_pts_yes | MARG_RESID_STRUCT | 6499 | +0.00130 | +0.00262 |
| F1 | marg_pts_no | MARG_RESID_STRUCT | 6499 | +0.00130 | +0.00262 |
| F1 | marg_pts_yes | MARG_RESID_CREATIVE | 6499 | +0.00302 | +0.00613 |
| F1 | marg_pts_no | MARG_RESID_CREATIVE | 6499 | +0.00302 | +0.00613 |
| F1 | marg_tpm_yes | MARG_FFT_RAW | 5871 | +0.02359 | +0.06525 |
| F1 | marg_tpm_no | MARG_FFT_RAW | 5871 | +0.02359 | +0.06525 |
| F1 | marg_tpm_yes | MARG_PLATT | 5871 | +0.00700 | +0.01481 |
| F1 | marg_tpm_no | MARG_PLATT | 5871 | +0.00700 | +0.01481 |
| F1 | marg_tpm_yes | MARG_RESID_CORE | 5871 | +0.00025 | +0.00047 |
| F1 | marg_tpm_no | MARG_RESID_CORE | 5871 | +0.00025 | +0.00047 |
| F1 | marg_tpm_yes | MARG_RESID_STRUCT | 5871 | +0.00191 | +0.00398 |
| F1 | marg_tpm_no | MARG_RESID_STRUCT | 5871 | +0.00191 | +0.00398 |
| F1 | marg_tpm_yes | MARG_RESID_CREATIVE | 5871 | +0.00227 | +0.00474 |
| F1 | marg_tpm_no | MARG_RESID_CREATIVE | 5871 | +0.00227 | +0.00474 |
| F2 | marg_pts_yes | MARG_FFT_RAW | 6286 | +0.05323 | +0.15637 |
| F2 | marg_pts_no | MARG_FFT_RAW | 6286 | +0.05323 | +0.15637 |
| F2 | marg_pts_yes | MARG_PLATT | 6286 | +0.00032 | +0.00064 |
| F2 | marg_pts_no | MARG_PLATT | 6286 | +0.00032 | +0.00064 |
| F2 | marg_pts_yes | MARG_RESID_CORE | 6286 | -0.00001 | -0.00001 |
| F2 | marg_pts_no | MARG_RESID_CORE | 6286 | -0.00001 | -0.00001 |
| F2 | marg_pts_yes | MARG_RESID_STRUCT | 6286 | +0.00033 | +0.00066 |
| F2 | marg_pts_no | MARG_RESID_STRUCT | 6286 | +0.00033 | +0.00066 |
| F2 | marg_pts_yes | MARG_RESID_CREATIVE | 6286 | +0.00063 | +0.00128 |
| F2 | marg_pts_no | MARG_RESID_CREATIVE | 6286 | +0.00063 | +0.00128 |
| F2 | marg_tpm_yes | MARG_FFT_RAW | 5484 | +0.01944 | +0.05528 |
| F2 | marg_tpm_no | MARG_FFT_RAW | 5484 | +0.01944 | +0.05528 |
| F2 | marg_tpm_yes | MARG_PLATT | 5484 | +0.00478 | +0.01003 |
| F2 | marg_tpm_no | MARG_PLATT | 5484 | +0.00478 | +0.01003 |
| F2 | marg_tpm_yes | MARG_RESID_CORE | 5484 | +0.00001 | +0.00000 |
| F2 | marg_tpm_no | MARG_RESID_CORE | 5484 | +0.00001 | +0.00000 |
| F2 | marg_tpm_yes | MARG_RESID_STRUCT | 5484 | +0.00003 | +0.00003 |
| F2 | marg_tpm_no | MARG_RESID_STRUCT | 5484 | +0.00003 | +0.00003 |
| F2 | marg_tpm_yes | MARG_RESID_CREATIVE | 5484 | +0.00039 | +0.00079 |
| F2 | marg_tpm_no | MARG_RESID_CREATIVE | 5484 | +0.00039 | +0.00079 |

## F1/F2 out-of-sample joint pair results vs B1_market_close
| fold | cell | model | n | d_brier | d_ll |
|---|---|---|---|---|---|
| F1 | same_pts_tpm_oo | FBQ625_COP_T4 | 5842 | -0.01102 | -0.02765 |
| F1 | same_pts_tpm_oo | TRI_NB2_T4 | 5842 | -0.00893 | -0.01861 |
| F1 | same_pts_tpm_oo | TRI_NB2_GAUSS | 5842 | -0.00894 | -0.01873 |
| F1 | same_pts_tpm_oo | TRI_NB2_DIET | 5842 | -0.00850 | -0.01117 |
| F1 | same_pts_tpm_oo | DM_NB2_FFT | 5842 | -0.01121 | -0.02810 |
| F1 | same_pts_tpm_oo | TRI_NB2_DIET_LOGIT | 5842 | -0.00725 | -0.00917 |
| F1 | same_pts_tpm_uu | FBQ625_COP_T4 | 5842 | -0.02074 | -0.04981 |
| F1 | same_pts_tpm_uu | TRI_NB2_T4 | 5842 | -0.01937 | -0.03224 |
| F1 | same_pts_tpm_uu | TRI_NB2_GAUSS | 5842 | -0.01939 | -0.03307 |
| F1 | same_pts_tpm_uu | TRI_NB2_DIET | 5842 | -0.01922 | -0.02732 |
| F1 | same_pts_tpm_uu | DM_NB2_FFT | 5842 | -0.02145 | -0.05131 |
| F1 | same_pts_tpm_uu | TRI_NB2_DIET_LOGIT | 5842 | -0.01760 | -0.03490 |
| F2 | same_pts_tpm_oo | FBQ625_COP_T4 | 5476 | -0.01221 | -0.03096 |
| F2 | same_pts_tpm_oo | TRI_NB2_T4 | 5476 | -0.01042 | -0.02082 |
| F2 | same_pts_tpm_oo | TRI_NB2_GAUSS | 5476 | -0.01048 | -0.02113 |
| F2 | same_pts_tpm_oo | TRI_NB2_DIET | 5476 | -0.00977 | -0.01176 |
| F2 | same_pts_tpm_oo | DM_NB2_FFT | 5476 | -0.01278 | -0.03218 |
| F2 | same_pts_tpm_oo | TRI_NB2_DIET_LOGIT | 5476 | -0.00979 | -0.01277 |
| F2 | same_pts_tpm_uu | FBQ625_COP_T4 | 5476 | -0.02228 | -0.05335 |
| F2 | same_pts_tpm_uu | TRI_NB2_T4 | 5476 | -0.01864 | -0.00599 |
| F2 | same_pts_tpm_uu | TRI_NB2_GAUSS | 5476 | -0.01866 | -0.00803 |
| F2 | same_pts_tpm_uu | TRI_NB2_DIET | 5476 | -0.01885 | +0.00964 |
| F2 | same_pts_tpm_uu | DM_NB2_FFT | 5476 | -0.02238 | -0.05359 |
| F2 | same_pts_tpm_uu | TRI_NB2_DIET_LOGIT | 5476 | -0.01846 | -0.02633 |

## F3 alt-rung marginal results vs Kalshi mid and devig proxy (out-of-sample Dec-2026)
| cell | model | n | d_brier_mid | d_ll_mid | d_brier_devig | d_ll_devig |
|---|---|---|---|---|---|---|
| marg_pts_alt_yes | MARG_FFT_RAW | 2131 | +0.01422 | +0.06809 | +0.01422 | +0.06809 |
| marg_pts_alt_no | MARG_FFT_RAW | 2131 | +0.01422 | +0.06809 | +0.01422 | +0.06809 |
| marg_pts_alt_yes | MARG_PLATT | 2131 | +0.11259 | +0.26050 | +0.11259 | +0.26050 |
| marg_pts_alt_no | MARG_PLATT | 2131 | +0.11259 | +0.26050 | +0.11259 | +0.26050 |
| marg_pts_alt_yes | MARG_RESID_CORE | 2131 | +0.00049 | +0.00241 | +0.00049 | +0.00241 |
| marg_pts_alt_no | MARG_RESID_CORE | 2131 | +0.00049 | +0.00241 | +0.00049 | +0.00241 |
| marg_pts_alt_yes | MARG_RESID_STRUCT | 2131 | +0.00046 | +0.00224 | +0.00046 | +0.00224 |
| marg_pts_alt_no | MARG_RESID_STRUCT | 2131 | +0.00046 | +0.00224 | +0.00046 | +0.00224 |
| marg_pts_alt_yes | MARG_RESID_CREATIVE | 2131 | +0.00073 | +0.00383 | +0.00073 | +0.00383 |
| marg_pts_alt_no | MARG_RESID_CREATIVE | 2131 | +0.00073 | +0.00383 | +0.00073 | +0.00383 |
| marg_tpm_alt_yes | MARG_FFT_RAW | 2337 | +0.00415 | +0.01768 | +0.00415 | +0.01768 |
| marg_tpm_alt_no | MARG_FFT_RAW | 2337 | +0.00415 | +0.01768 | +0.00415 | +0.01768 |
| marg_tpm_alt_yes | MARG_PLATT | 2337 | +0.04599 | +0.12608 | +0.04599 | +0.12608 |
| marg_tpm_alt_no | MARG_PLATT | 2337 | +0.04599 | +0.12608 | +0.04599 | +0.12608 |
| marg_tpm_alt_yes | MARG_RESID_CORE | 2337 | +0.00012 | +0.00033 | +0.00012 | +0.00033 |
| marg_tpm_alt_no | MARG_RESID_CORE | 2337 | +0.00012 | +0.00033 | +0.00012 | +0.00033 |
| marg_tpm_alt_yes | MARG_RESID_STRUCT | 2337 | +0.00003 | +0.00009 | +0.00003 | +0.00009 |
| marg_tpm_alt_no | MARG_RESID_STRUCT | 2337 | +0.00003 | +0.00009 | +0.00003 | +0.00009 |
| marg_tpm_alt_yes | MARG_RESID_CREATIVE | 2337 | +0.00005 | +0.00020 | +0.00005 | +0.00020 |
| marg_tpm_alt_no | MARG_RESID_CREATIVE | 2337 | +0.00005 | +0.00020 | +0.00005 | +0.00020 |
| marg_pts_alt_anchor_yes | ANCHOR_TRI_GLOB | 1890 | +0.01302 | +0.03903 | +0.01302 | +0.03903 |
| marg_pts_alt_anchor_yes | ANCHOR_TRI_DIET | 1890 | +0.01400 | +0.05408 | +0.01400 | +0.05408 |
| marg_pts_alt_anchor_yes | ANCHOR_DM_FFT | 1890 | +0.00014 | +0.00016 | +0.00014 | +0.00016 |
| marg_tpm_alt_anchor_yes | ANCHOR_TRI_GLOB | 2337 | -0.00002 | +0.00019 | -0.00002 | +0.00019 |
| marg_tpm_alt_anchor_yes | ANCHOR_TRI_DIET | 2337 | -0.00006 | -0.00001 | -0.00006 | -0.00001 |
| marg_tpm_alt_anchor_yes | ANCHOR_DM_FFT | 2337 | +0.00002 | +0.00036 | +0.00002 | +0.00036 |

## F3 joint pair results and RFQ fair-correlation cuts (out-of-sample)
| cell | model | n | d_brier_mid | d_ll_mid | roi_emp_edge | roi_const_edge |
|---|---|---|---|---|---|---|
| same_pts_tpm_oo | FBQ625_COP_T4 | 1172 | -0.00660 | -0.02405 | +27.367% | +37.601% |
| same_pts_tpm_oo | TRI_NB2_T4 | 1172 | -0.00612 | -0.01867 | +25.934% | +21.401% |
| same_pts_tpm_oo | TRI_NB2_GAUSS | 1172 | -0.00593 | -0.01785 | +26.078% | +21.191% |
| same_pts_tpm_oo | TRI_NB2_DIET | 1172 | -0.00658 | -0.01618 | +26.776% | +23.102% |
| same_pts_tpm_oo | DM_NB2_FFT | 1172 | -0.00730 | -0.02528 | +24.392% | +22.354% |
| same_pts_tpm_oo | TRI_NB2_DIET_LOGIT | 1172 | -0.00698 | -0.01717 | +28.877% | +25.456% |
| same_pts_tpm_uu | FBQ625_COP_T4 | 1171 | -0.00575 | -0.01767 | +11.535% | +13.845% |
| same_pts_tpm_uu | TRI_NB2_T4 | 1171 | -0.00438 | +0.03348 | +11.726% | +10.466% |
| same_pts_tpm_uu | TRI_NB2_GAUSS | 1171 | -0.00426 | +0.03383 | +11.422% | +10.451% |
| same_pts_tpm_uu | TRI_NB2_DIET | 1171 | -0.00416 | +0.03480 | +11.839% | +9.782% |
| same_pts_tpm_uu | DM_NB2_FFT | 1171 | -0.00623 | -0.01879 | +12.666% | +11.975% |
| same_pts_tpm_uu | TRI_NB2_DIET_LOGIT | 1171 | -0.00415 | +0.00138 | +16.308% | +10.685% |

## t2735u creative walk-forward tests
| market | variable | fold | n | d_brier | d_ll | q_bh_brier |
|---|---|---|---|---|---|---|
| pts | cr_3pa_x_tpa | F1 | 6499 | -0.00002 | -0.00004 | +0.2757 |
| pts | cr_3pa_x_tpa | F2 | 6286 | +0.00004 | +0.00008 | +1.0000 |
| pts | cr_3pa_x_tpa | F3 | 2131 | +0.00000 | -0.00000 | +1.0000 |
| pts | cr_crew_x_fta | F1 | 6499 | +0.00007 | +0.00014 | +1.0000 |
| pts | cr_crew_x_fta | F2 | 6286 | +0.00002 | +0.00003 | +1.0000 |
| pts | cr_crew_x_fta | F3 | 2131 | -0.00000 | +0.00000 | +1.0000 |
| pts | cr_crew_x_ftshare | F1 | 6499 | +0.00035 | +0.00071 | +1.0000 |
| pts | cr_crew_x_ftshare | F2 | 6286 | +0.00003 | +0.00007 | +1.0000 |
| pts | cr_crew_x_ftshare | F3 | 2131 | +0.00000 | +0.00003 | +1.0000 |
| pts | cr_paint_minus_rim | F1 | 6499 | +0.00001 | +0.00003 | +1.0000 |
| pts | cr_paint_minus_rim | F2 | 6286 | -0.00002 | -0.00003 | +0.9560 |
| pts | cr_paint_minus_rim | F3 | 2131 | +0.00003 | +0.00012 | +1.0000 |
| pts | cr_paint_x_rim | F1 | 6499 | -0.00006 | -0.00013 | +0.8799 |
| pts | cr_paint_x_rim | F2 | 6286 | +0.00008 | +0.00015 | +1.0000 |
| pts | cr_paint_x_rim | F3 | 2131 | +0.00000 | +0.00001 | +1.0000 |
| pts | cr_rim_dfg_x_ft | F1 | 6499 | +0.00001 | +0.00003 | +1.0000 |
| pts | cr_rim_dfg_x_ft | F2 | 6286 | +0.00004 | +0.00008 | +1.0000 |
| pts | cr_rim_dfg_x_ft | F3 | 2131 | -0.00001 | -0.00004 | +1.0000 |
| pts | drop_x_wing | F1 | 6499 | +0.00045 | +0.00091 | +1.0000 |
| pts | drop_x_wing | F2 | 6286 | +0.00001 | +0.00001 | +1.0000 |
| pts | drop_x_wing | F3 | 2131 | +0.00002 | +0.00008 | +1.0000 |
| pts | prior_paint_fg_pct10 | F1 | 6499 | -0.00003 | -0.00005 | +1.0000 |
| pts | prior_paint_fg_pct10 | F2 | 6286 | -0.00012 | -0.00025 | +0.1073 |
| pts | prior_paint_fg_pct10 | F3 | 2131 | -0.00008 | -0.00030 | +0.4266 |
| pts | prior_rim_fg_pct10 | F1 | 6499 | -0.00004 | -0.00007 | +0.9610 |
| pts | prior_rim_fg_pct10 | F2 | 6286 | -0.00012 | -0.00024 | +0.2328 |
| pts | prior_rim_fg_pct10 | F3 | 2131 | -0.00010 | -0.00032 | +0.4174 |
| pts | prior_tpa_share_sd_pace | F1 | 6499 | -0.00004 | -0.00007 | +1.0000 |
| pts | prior_tpa_share_sd_pace | F2 | 6286 | +0.00007 | +0.00015 | +1.0000 |
| pts | prior_tpa_share_sd_pace | F3 | 2131 | +0.00001 | +0.00003 | +1.0000 |
| pts | prior_z3_fg_pct10 | F1 | 6499 | -0.00013 | -0.00026 | +0.0418 |
| pts | prior_z3_fg_pct10 | F2 | 6286 | -0.00003 | -0.00005 | +1.0000 |
| pts | prior_z3_fg_pct10 | F3 | 2131 | +0.00016 | +0.00064 | +1.0000 |
| pts | teammate_abs_shock | F1 | 6499 | +0.00024 | +0.00049 | +1.0000 |
| pts | teammate_abs_shock | F2 | 6286 | +0.00013 | +0.00025 | +1.0000 |
| pts | teammate_abs_shock | F3 | 2131 | +0.00005 | +0.00020 | +1.0000 |
| tpm | cr_3pa_x_tpa | F1 | 5871 | +0.00002 | +0.00001 | +1.0000 |
| tpm | cr_3pa_x_tpa | F2 | 5484 | -0.00015 | -0.00032 | +0.2239 |
| tpm | cr_3pa_x_tpa | F3 | 2337 | -0.00009 | -0.00035 | +0.6245 |
| tpm | cr_crew_x_fta | F1 | 5871 | -0.00013 | -0.00027 | +0.0723 |
| tpm | cr_crew_x_fta | F2 | 5484 | +0.00001 | +0.00002 | +1.0000 |
| tpm | cr_crew_x_fta | F3 | 2337 | -0.00000 | -0.00001 | +1.0000 |
| tpm | cr_crew_x_ftshare | F1 | 5871 | +0.00000 | +0.00000 | +1.0000 |
| tpm | cr_crew_x_ftshare | F2 | 5484 | +0.00000 | +0.00001 | +1.0000 |
| tpm | cr_crew_x_ftshare | F3 | 2337 | -0.00000 | -0.00000 | +1.0000 |
| tpm | cr_paint_minus_rim | F1 | 5871 | +0.00008 | +0.00016 | +1.0000 |
| tpm | cr_paint_minus_rim | F2 | 5484 | +0.00008 | +0.00017 | +1.0000 |
| tpm | cr_paint_minus_rim | F3 | 2337 | +0.00015 | +0.00048 | +1.0000 |
| tpm | cr_paint_x_rim | F1 | 5871 | +0.00000 | +0.00000 | +1.0000 |
| tpm | cr_paint_x_rim | F2 | 5484 | -0.00009 | -0.00020 | +0.1802 |
| tpm | cr_paint_x_rim | F3 | 2337 | +0.00005 | +0.00010 | +1.0000 |
| tpm | cr_rim_dfg_x_ft | F1 | 5871 | -0.00001 | -0.00002 | +1.0000 |
| tpm | cr_rim_dfg_x_ft | F2 | 5484 | -0.00002 | -0.00004 | +1.0000 |
| tpm | cr_rim_dfg_x_ft | F3 | 2337 | +0.00000 | +0.00000 | +1.0000 |
| tpm | drop_x_wing | F1 | 5871 | +0.00108 | +0.00219 | +1.0000 |
| tpm | drop_x_wing | F2 | 5484 | -0.00012 | -0.00026 | +0.7808 |
| tpm | drop_x_wing | F3 | 2337 | +0.00004 | +0.00011 | +1.0000 |
| tpm | prior_paint_fg_pct10 | F1 | 5871 | +0.00008 | +0.00017 | +1.0000 |
| tpm | prior_paint_fg_pct10 | F2 | 5484 | +0.00003 | +0.00007 | +1.0000 |
| tpm | prior_paint_fg_pct10 | F3 | 2337 | -0.00001 | -0.00002 | +0.8704 |
| tpm | prior_rim_fg_pct10 | F1 | 5871 | +0.00006 | +0.00012 | +1.0000 |
| tpm | prior_rim_fg_pct10 | F2 | 5484 | -0.00000 | -0.00001 | +0.1209 |
| tpm | prior_rim_fg_pct10 | F3 | 2337 | -0.00005 | -0.00013 | +0.4184 |
| tpm | prior_tpa_share_sd_pace | F1 | 5871 | +0.00001 | +0.00002 | +1.0000 |
| tpm | prior_tpa_share_sd_pace | F2 | 5484 | -0.00002 | -0.00004 | +0.7603 |
| tpm | prior_tpa_share_sd_pace | F3 | 2337 | +0.00002 | +0.00003 | +1.0000 |
| tpm | prior_z3_fg_pct10 | F1 | 5871 | -0.00001 | -0.00002 | +1.0000 |
| tpm | prior_z3_fg_pct10 | F2 | 5484 | +0.00005 | +0.00010 | +1.0000 |
| tpm | prior_z3_fg_pct10 | F3 | 2337 | +0.00002 | +0.00009 | +1.0000 |
| tpm | teammate_abs_shock | F1 | 5871 | +0.00001 | +0.00002 | +1.0000 |
| tpm | teammate_abs_shock | F2 | 5484 | +0.00000 | +0.00000 | +1.0000 |
| tpm | teammate_abs_shock | F3 | 2337 | +0.00001 | +0.00003 | +1.0000 |

## Multiplicity, gates and maker diagnostic
- Formal tests=563, BH<=0.05=103, Holm<=0.05=0; B=2000 gid/ET-date clustered bootstrap.
- Matched specs passing historical B1 + F3 mid/devig prob gates=0; passing ROI too=0. Hist B1 prob pass=43, F3 mid prob pass=0, F3 ROI pass=41.
- Maker fill-conditional diagnostic on `fbq404_work/shadow_sim.parquet`: shadow dates=10 (<15 => maker_roi_claim=False), NBA rows=5536, matched arms=7.

## Frozen evaluator and blind recompute
- Primary F3 alt panel/model: `tpm` / `ANCHOR_TRI_DIET`; frozen metrics={"brier": 0.10915033524874869, "brier_market": 0.10921381044073598, "brier_model": 0.10915033524874869, "brier_skill_vs_market": 0.0005812011478323331, "hit_rate": 0.34488660676080446, "log_loss": 0.36836686816781494, "n": 2337, "p_value_roi_post_fee_le0": 0.7701149425287356, "roi_post_fee": -0.017989314846515135}; blind result=PROMOTE_OK.

## Why it missed / limitations
- No matched marginal/joint spec cleared both historical B1 folds (F1/F2) and F3 Kalshi-mid/devig prob gates plus ROI: prob specs=0, edge specs=0, hist B1 pass=43, F3 mid pass=0, F3 ROI pass=41.
- F1/F2 historically have no Kalshi mid; Kalshi mid/devig evaluation exists only for F3 Dec-2026. F3 alt PTS anchored tests cover both-anchor rows only; structural/un-anchored tests cover all alt rows. Frozen evaluator uses Kalshi mid as p_market for the diagnostic primary panel; real-ask ROI is reported separately. Maker shadow cache has 10 dates and is never a sole EDGE basis.

## Artifacts
- `research/freebuff_runs/fbq673_decomp_nba_pts_ft_2pt_3pt_exact_trivariate_fft.py`
- `research/freebuff_runs/fbq673_decomp_nba_pts_ft_2pt_3pt_exact_trivariate_fft.json`
- `research/freebuff_runs/fbq673_decomp_nba_pts_ft_2pt_3pt_exact_trivariate_fft.md`
