# FBQ-744 — Podcast Alpha #3: NBA full 2PA + 3PA + FTA discrete points decomposition PMF

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False). Generated 2026-12-26T20:49:28.567654+00:00.

## Hypothesis and design
Exact decomposition `PTS = 2*Binomial(2PA,p2) + 3*Binomial(3PA,p3) + Binomial(FTA,pFT)` via exact FFT convolution of three binomial-attempt channels with a shared correlated shot-volume factor (usage x minutes, Gamma mixture over volume nodes) and Beta-mixture conversion uncertainty. Hierarchical empirical-Bayes shrinkage on attempt rates and conversion rates toward shot-diet group means (pseudo-count hyperparameters fitted on train seasons), plus causal shot-diet, opponent paint-DFG/rim-DFG, 3PA-allowed and referee whistle-crew tilts. Evaluate out-of-sample walk-forward folds F1/F2 on historical real-vig `consensus_main` and zero-refit F3 Dec-2026 real Kalshi asks/mid; head-to-head against FBQ-623 (same-player PTS+TPM decomposition), `B1_market_close`, Kalshi mid/devig, and continuous Gaussian/NB2/independent-volume/calibration-only ablations. Formal gates require strictly beating BOTH `B1_market_close` (F1/F2) AND Kalshi mid (plus devig proxy) with clustered 95% CI and BH/Holm q<=0.05.

## Data audit and guardrails
- F3 coverage gate=True: Dec ET settled dates=20, valid ticker-sides=59,609, F3 matched legs=28,238, legs dates=17, games=109.
- F3 alt-rung anchor coverage: pts alt=2252 with both anchors=1991 (+88.410%), tpm alt=2459 with both anchors=2459 (+100.000%).
- `translated_main_fair` rows used=0; banned rows available=631,421; `consensus_main` fair==ask rate=+0.000000. Historical marginal NBA legs=146,292.
- Feature coverage: paint DFG non-null=+0.989, mean=+0.546, rim DFG mean=+0.617, PZ non-null=+0.965, ref crew non-null=+0.964, creative non-null=+0.965. PBP static profile is 2026-only and descriptive, never gate-eligible.
- Fit F1 train=['2023-24']: rows=22754, group_counts={'other': 14780, 'wing': 6249, 'ft_driver': 1725}, k_att={'a3': 0.0, 'a2': 5.0, 'a1': 5.0}, k_conv={'a3': 320.0, 'a2': 80.0, 'a1': 5.0}, disp_vol={'other': 12.402535492796575, 'wing': 8.75868877795259, 'ft_driver': 24.515980127273185}, tau_conv={'a3': 400.0, 'a2': 400.0, 'a1': 53.47662193358735}, disp_nb2={'pts': 8.184943379085999, 'tpm': 7.800097684851408}.
- Fit F2 train=['2023-24', '2024-25']: rows=45570, group_counts={'other': 29829, 'wing': 12552, 'ft_driver': 3189}, k_att={'a3': 0.0, 'a2': 5.0, 'a1': 5.0}, k_conv={'a3': 320.0, 'a2': 40.0, 'a1': 5.0}, disp_vol={'other': 12.09578949079815, 'wing': 7.897226793902332, 'ft_driver': 24.411993888784675}, tau_conv={'a3': 400.0, 'a2': 400.0, 'a1': 55.50757991200293}, disp_nb2={'pts': 7.873767817640384, 'tpm': 8.14851643036487}.
- Fit F3 train=['2023-24', '2024-25', '2025-26']: rows=68945, group_counts={'other': 44699, 'wing': 18783, 'ft_driver': 5463}, k_att={'a3': 0.0, 'a2': 5.0, 'a1': 5.0}, k_conv={'a3': 320.0, 'a2': 40.0, 'a1': 5.0}, disp_vol={'other': 11.809243544571165, 'wing': 7.481210567254095, 'ft_driver': 22.109412866692775}, tau_conv={'a3': 400.0, 'a2': 400.0, 'a1': 54.76410458490584}, disp_nb2={'pts': 7.781282058778486, 'tpm': 7.623150235693055}.
- RFQ audit uses true combo prices; empirical pair cuts OO=+1.0273, UU=+1.0335, constant=1.0854; no nth-root smearing or naive pA*pB claims.

## F1/F2 out-of-sample marginal results vs B1_market_close
| fold | cell | model | n | d_brier | d_ll |
|---|---|---|---|---|---|
| F1 | marg_pts_yes | ATT_FFT_RAW | 6499 | +0.02886 | +0.07812 |
| F1 | marg_pts_no | ATT_FFT_RAW | 6499 | +0.02886 | +0.07812 |
| F1 | marg_pts_yes | ATT_FFT_INDEP | 6499 | +0.04112 | +0.12129 |
| F1 | marg_pts_no | ATT_FFT_INDEP | 6499 | +0.04112 | +0.12129 |
| F1 | marg_pts_yes | ATT_GAUSS | 6499 | +0.02772 | +0.08063 |
| F1 | marg_pts_no | ATT_GAUSS | 6499 | +0.02772 | +0.08063 |
| F1 | marg_pts_yes | ATT_NB2 | 6499 | +0.03430 | +0.09505 |
| F1 | marg_pts_no | ATT_NB2 | 6499 | +0.03430 | +0.09505 |
| F1 | marg_pts_yes | ATT_PLATT | 6499 | +0.00073 | +0.00146 |
| F1 | marg_pts_no | ATT_PLATT | 6499 | +0.00073 | +0.00146 |
| F1 | marg_pts_yes | ATT_RESID_CORE | 6499 | +0.00017 | +0.00034 |
| F1 | marg_pts_no | ATT_RESID_CORE | 6499 | +0.00017 | +0.00034 |
| F1 | marg_pts_yes | ATT_RESID_STRUCT | 6499 | +0.00112 | +0.00226 |
| F1 | marg_pts_no | ATT_RESID_STRUCT | 6499 | +0.00112 | +0.00226 |
| F1 | marg_pts_yes | ATT_RESID_CREATIVE | 6499 | +0.00287 | +0.00583 |
| F1 | marg_pts_no | ATT_RESID_CREATIVE | 6499 | +0.00287 | +0.00583 |
| F1 | marg_tpm_yes | ATT_FFT_RAW | 5871 | +0.01005 | +0.02442 |
| F1 | marg_tpm_no | ATT_FFT_RAW | 5871 | +0.01005 | +0.02442 |
| F1 | marg_tpm_yes | ATT_FFT_INDEP | 5871 | +0.01234 | +0.03032 |
| F1 | marg_tpm_no | ATT_FFT_INDEP | 5871 | +0.01234 | +0.03032 |
| F1 | marg_tpm_yes | ATT_GAUSS | 5871 | +0.01228 | +0.02983 |
| F1 | marg_tpm_no | ATT_GAUSS | 5871 | +0.01228 | +0.02983 |
| F1 | marg_tpm_yes | ATT_NB2 | 5871 | +0.00929 | +0.02223 |
| F1 | marg_tpm_no | ATT_NB2 | 5871 | +0.00929 | +0.02223 |
| F1 | marg_tpm_yes | ATT_PLATT | 5871 | +0.00518 | +0.01099 |
| F1 | marg_tpm_no | ATT_PLATT | 5871 | +0.00518 | +0.01099 |
| F1 | marg_tpm_yes | ATT_RESID_CORE | 5871 | +0.00034 | +0.00067 |
| F1 | marg_tpm_no | ATT_RESID_CORE | 5871 | +0.00034 | +0.00067 |
| F1 | marg_tpm_yes | ATT_RESID_STRUCT | 5871 | +0.00201 | +0.00422 |
| F1 | marg_tpm_no | ATT_RESID_STRUCT | 5871 | +0.00201 | +0.00422 |
| F1 | marg_tpm_yes | ATT_RESID_CREATIVE | 5871 | +0.00224 | +0.00468 |
| F1 | marg_tpm_no | ATT_RESID_CREATIVE | 5871 | +0.00224 | +0.00468 |
| F2 | marg_pts_yes | ATT_FFT_RAW | 6286 | +0.02921 | +0.07478 |
| F2 | marg_pts_no | ATT_FFT_RAW | 6286 | +0.02921 | +0.07478 |
| F2 | marg_pts_yes | ATT_FFT_INDEP | 6286 | +0.04199 | +0.11861 |
| F2 | marg_pts_no | ATT_FFT_INDEP | 6286 | +0.04199 | +0.11861 |
| F2 | marg_pts_yes | ATT_GAUSS | 6286 | +0.02771 | +0.07447 |
| F2 | marg_pts_no | ATT_GAUSS | 6286 | +0.02771 | +0.07447 |
| F2 | marg_pts_yes | ATT_NB2 | 6286 | +0.03412 | +0.08876 |
| F2 | marg_pts_no | ATT_NB2 | 6286 | +0.03412 | +0.08876 |
| F2 | marg_pts_yes | ATT_PLATT | 6286 | +0.00031 | +0.00061 |
| F2 | marg_pts_no | ATT_PLATT | 6286 | +0.00031 | +0.00061 |
| F2 | marg_pts_yes | ATT_RESID_CORE | 6286 | -0.00000 | +0.00000 |
| F2 | marg_pts_no | ATT_RESID_CORE | 6286 | -0.00000 | +0.00000 |
| F2 | marg_pts_yes | ATT_RESID_STRUCT | 6286 | +0.00032 | +0.00066 |
| F2 | marg_pts_no | ATT_RESID_STRUCT | 6286 | +0.00032 | +0.00066 |
| F2 | marg_pts_yes | ATT_RESID_CREATIVE | 6286 | +0.00065 | +0.00132 |
| F2 | marg_pts_no | ATT_RESID_CREATIVE | 6286 | +0.00065 | +0.00132 |

## F1/F2 out-of-sample joint pair results vs B1_market_close and FBQ-623
| fold | cell | model | n | d_brier_B1 | d_ll_B1 | d_brier_vs_FBQ623 | d_ll_vs_FBQ623 |
|---|---|---|---|---|---|---|---|
| F1 | same_pts_tpm_oo | ATT_FFT_PAIR | 5842 | +0.00134 | +0.01240 | +0.00884 | +0.03240 |
| F1 | same_pts_tpm_oo | ATT_FFT_INDEP_PAIR | 5842 | +0.00731 | +0.03518 | +0.01481 | +0.05518 |
| F1 | same_pts_tpm_oo | ATT_GAUSS_PAIR | 5842 | +0.00377 | +0.02007 | +0.01127 | +0.04007 |
| F1 | same_pts_tpm_oo | FBQ623_T4 | 5842 | -0.00750 | -0.02000 | n/a | n/a |
| F1 | same_pts_tpm_oo | FBQ625_COP_T4 | 5842 | -0.01102 | -0.02765 | n/a | n/a |
| F1 | same_pts_tpm_uu | ATT_FFT_PAIR | 5842 | -0.00216 | -0.00739 | +0.00375 | +0.01051 |
| F1 | same_pts_tpm_uu | ATT_FFT_INDEP_PAIR | 5842 | +0.00198 | +0.00408 | +0.00788 | +0.02198 |
| F1 | same_pts_tpm_uu | ATT_GAUSS_PAIR | 5842 | -0.00596 | -0.01237 | -0.00005 | +0.00553 |
| F1 | same_pts_tpm_uu | FBQ623_T4 | 5842 | -0.00591 | -0.01790 | n/a | n/a |
| F1 | same_pts_tpm_uu | FBQ625_COP_T4 | 5842 | -0.02074 | -0.04981 | n/a | n/a |
| F2 | same_pts_tpm_oo | ATT_FFT_PAIR | 5476 | -0.00046 | +0.00212 | +0.00908 | +0.02737 |
| F2 | same_pts_tpm_oo | ATT_FFT_INDEP_PAIR | 5476 | +0.00559 | +0.02326 | +0.01513 | +0.04852 |
| F2 | same_pts_tpm_oo | ATT_GAUSS_PAIR | 5476 | +0.00054 | +0.00314 | +0.01009 | +0.02839 |
| F2 | same_pts_tpm_oo | FBQ623_T4 | 5476 | -0.00954 | -0.02526 | n/a | n/a |
| F2 | same_pts_tpm_oo | FBQ625_COP_T4 | 5476 | -0.01221 | -0.03096 | n/a | n/a |
| F2 | same_pts_tpm_uu | ATT_FFT_PAIR | 5476 | -0.00557 | -0.01653 | +0.00308 | +0.00873 |
| F2 | same_pts_tpm_uu | ATT_FFT_INDEP_PAIR | 5476 | -0.00154 | -0.00501 | +0.00711 | +0.02025 |
| F2 | same_pts_tpm_uu | ATT_GAUSS_PAIR | 5476 | -0.00974 | -0.02326 | -0.00109 | +0.00200 |
| F2 | same_pts_tpm_uu | FBQ623_T4 | 5476 | -0.00865 | -0.02526 | n/a | n/a |
| F2 | same_pts_tpm_uu | FBQ625_COP_T4 | 5476 | -0.02228 | -0.05335 | n/a | n/a |

## F3 alt-rung marginal results vs Kalshi mid and devig proxy (out-of-sample Dec-2026)
| cell | model | n | d_brier_mid | d_ll_mid | d_brier_devig | d_ll_devig |
|---|---|---|---|---|---|---|
| marg_pts_alt_yes | ATT_FFT_RAW | 2252 | +0.00838 | +0.04191 | +0.00838 | +0.04191 |
| marg_pts_alt_no | ATT_FFT_RAW | 2252 | +0.00838 | +0.04191 | +0.00838 | +0.04191 |
| marg_pts_alt_yes | ATT_FFT_INDEP | 2252 | +0.01089 | +0.11988 | +0.01089 | +0.11988 |
| marg_pts_alt_no | ATT_FFT_INDEP | 2252 | +0.01089 | +0.11988 | +0.01089 | +0.11988 |
| marg_pts_alt_yes | ATT_GAUSS | 2252 | +0.00776 | +0.05442 | +0.00776 | +0.05442 |
| marg_pts_alt_no | ATT_GAUSS | 2252 | +0.00776 | +0.05442 | +0.00776 | +0.05442 |
| marg_pts_alt_yes | ATT_NB2 | 2252 | +0.00887 | +0.04169 | +0.00887 | +0.04169 |
| marg_pts_alt_no | ATT_NB2 | 2252 | +0.00887 | +0.04169 | +0.00887 | +0.04169 |
| marg_pts_alt_yes | ATT_PLATT | 2252 | +0.10487 | +0.24581 | +0.10487 | +0.24581 |
| marg_pts_alt_no | ATT_PLATT | 2252 | +0.10487 | +0.24581 | +0.10487 | +0.24581 |
| marg_pts_alt_yes | ATT_RESID_CORE | 2252 | +0.00096 | +0.00492 | +0.00096 | +0.00492 |
| marg_pts_alt_no | ATT_RESID_CORE | 2252 | +0.00096 | +0.00492 | +0.00096 | +0.00492 |
| marg_pts_alt_yes | ATT_RESID_STRUCT | 2252 | +0.00100 | +0.00512 | +0.00100 | +0.00512 |
| marg_pts_alt_no | ATT_RESID_STRUCT | 2252 | +0.00100 | +0.00512 | +0.00100 | +0.00512 |
| marg_pts_alt_yes | ATT_RESID_CREATIVE | 2252 | +0.00129 | +0.00701 | +0.00129 | +0.00701 |
| marg_pts_alt_no | ATT_RESID_CREATIVE | 2252 | +0.00129 | +0.00701 | +0.00129 | +0.00701 |
| marg_tpm_alt_yes | ATT_FFT_RAW | 2459 | +0.00379 | +0.02145 | +0.00379 | +0.02145 |
| marg_tpm_alt_no | ATT_FFT_RAW | 2459 | +0.00379 | +0.02145 | +0.00379 | +0.02145 |
| marg_tpm_alt_yes | ATT_FFT_INDEP | 2459 | +0.00529 | +0.04263 | +0.00529 | +0.04263 |
| marg_tpm_alt_no | ATT_FFT_INDEP | 2459 | +0.00529 | +0.04263 | +0.00529 | +0.04263 |
| marg_tpm_alt_yes | ATT_GAUSS | 2459 | +0.00415 | +0.03283 | +0.00415 | +0.03283 |
| marg_tpm_alt_no | ATT_GAUSS | 2459 | +0.00415 | +0.03283 | +0.00415 | +0.03283 |
| marg_tpm_alt_yes | ATT_NB2 | 2459 | +0.00400 | +0.01519 | +0.00400 | +0.01519 |
| marg_tpm_alt_no | ATT_NB2 | 2459 | +0.00400 | +0.01519 | +0.00400 | +0.01519 |
| marg_tpm_alt_yes | ATT_PLATT | 2459 | +0.01968 | +0.05992 | +0.01968 | +0.05992 |
| marg_tpm_alt_no | ATT_PLATT | 2459 | +0.01968 | +0.05992 | +0.01968 | +0.05992 |
| marg_tpm_alt_yes | ATT_RESID_CORE | 2459 | +0.00011 | +0.00028 | +0.00011 | +0.00028 |
| marg_tpm_alt_no | ATT_RESID_CORE | 2459 | +0.00011 | +0.00028 | +0.00011 | +0.00028 |
| marg_tpm_alt_yes | ATT_RESID_STRUCT | 2459 | +0.00003 | +0.00012 | +0.00003 | +0.00012 |
| marg_tpm_alt_no | ATT_RESID_STRUCT | 2459 | +0.00003 | +0.00012 | +0.00003 | +0.00012 |
| marg_tpm_alt_yes | ATT_RESID_CREATIVE | 2459 | +0.00007 | +0.00031 | +0.00007 | +0.00031 |
| marg_tpm_alt_no | ATT_RESID_CREATIVE | 2459 | +0.00007 | +0.00031 | +0.00007 | +0.00031 |
| marg_pts_alt_anchor_yes | ATT_ANCHOR | 1991 | +0.00109 | +0.00363 | +0.00109 | +0.00363 |
| marg_tpm_alt_anchor_yes | ATT_ANCHOR | 2459 | +0.00105 | +0.00702 | +0.00105 | +0.00702 |

### F3 alt-rung real-ask taker ROI (exact ceil fee, model-edge selection)
| market | model | n | n_dates | roi | ci_gid | ci_date | p_le0_cons |
|---|---|---|---|---|---|---|---|
| pts | ATT_FFT_RAW | 1785 | 17 | -1.8969% | [-0.0446,+0.0062] | [-0.0417,+0.0040] | +0.9490 |
| pts | ATT_FFT_INDEP | 1954 | 17 | -2.7320% | [-0.0452,-0.0099] | [-0.0427,-0.0148] | +1.0000 |
| pts | ATT_GAUSS | 1863 | 17 | -2.0534% | [-0.0459,+0.0033] | [-0.0402,+0.0017] | +0.9660 |
| pts | ATT_NB2 | 1816 | 17 | -0.6182% | [-0.0299,+0.0190] | [-0.0303,+0.0194] | +0.6897 |
| pts | ATT_PLATT | 2252 | 17 | -9.1880% | [-0.1728,-0.0069] | [-0.1830,-0.0028] | +0.9845 |
| pts | ATT_RESID_CORE | 642 | 17 | -1.4251% | [-0.0451,+0.0158] | [-0.0432,+0.0116] | +0.8501 |
| pts | ATT_RESID_STRUCT | 682 | 17 | -1.8164% | [-0.0472,+0.0101] | [-0.0489,+0.0091] | +0.8951 |
| pts | ATT_RESID_CREATIVE | 961 | 17 | -3.4140% | [-0.0592,-0.0086] | [-0.0520,-0.0229] | +1.0000 |
| tpm | ATT_FFT_RAW | 1514 | 17 | -3.0831% | [-0.0584,-0.0039] | [-0.0625,-0.0039] | +0.9880 |
| tpm | ATT_FFT_INDEP | 1855 | 17 | -2.2528% | [-0.0435,-0.0012] | [-0.0499,-0.0003] | +0.9835 |
| tpm | ATT_GAUSS | 1629 | 17 | -3.1540% | [-0.0554,-0.0080] | [-0.0605,-0.0067] | +0.9980 |
| tpm | ATT_NB2 | 1338 | 17 | -5.5826% | [-0.0965,-0.0153] | [-0.0894,-0.0237] | +1.0000 |
| tpm | ATT_PLATT | 2391 | 17 | -14.4797% | [-0.2394,-0.0530] | [-0.2345,-0.0490] | +0.9990 |
| tpm | ATT_RESID_CORE | 0 | None | n/a | n/a | n/a | n/a |
| tpm | ATT_RESID_STRUCT | 93 | 16 | -3.3381% | [-0.1352,+0.0564] | [-0.1293,+0.0537] | +0.7656 |
| tpm | ATT_RESID_CREATIVE | 161 | 17 | -4.9444% | [-0.1217,+0.0151] | [-0.0898,-0.0153] | +0.9955 |

## F3 joint pair results and RFQ fair-correlation cuts (out-of-sample)
| cell | model | n | d_brier_mid | d_ll_mid | d_brier_vs_FBQ623 | d_ll_vs_FBQ623 | roi_emp_edge | roi_const_edge |
|---|---|---|---|---|---|---|---|---|
| same_pts_tpm_oo | ATT_FFT_PAIR | 1230 | +0.00139 | +0.00675 | +0.00665 | +0.02522 | +24.920% | +20.756% |
| same_pts_tpm_oo | ATT_FFT_INDEP_PAIR | 1230 | +0.00634 | +0.04246 | +0.01160 | +0.06094 | +24.238% | +18.421% |
| same_pts_tpm_oo | ATT_GAUSS_PAIR | 1230 | +0.00187 | +0.01153 | +0.00714 | +0.03001 | +25.429% | +16.285% |
| same_pts_tpm_oo | FBQ623_T4 | 1230 | -0.00526 | -0.01848 | n/a | n/a | +22.727% | +20.297% |
| same_pts_tpm_oo | FBQ625_COP_T4 | 1230 | -0.00628 | -0.02298 | n/a | n/a | +25.574% | +36.630% |
| same_pts_tpm_uu | ATT_FFT_PAIR | 1229 | +0.01253 | +0.02863 | -0.08828 | -0.20133 | +10.209% | +5.082% |
| same_pts_tpm_uu | ATT_FFT_INDEP_PAIR | 1229 | +0.01707 | +0.04966 | -0.08374 | -0.18030 | +9.618% | +4.591% |
| same_pts_tpm_uu | ATT_GAUSS_PAIR | 1229 | +0.00912 | +0.02270 | -0.09169 | -0.20726 | +10.349% | +5.021% |
| same_pts_tpm_uu | FBQ623_T4 | 1229 | +0.10081 | +0.22996 | n/a | n/a | +29.443% | +24.593% |
| same_pts_tpm_uu | FBQ625_COP_T4 | 1229 | -0.00548 | -0.01860 | n/a | n/a | +11.214% | +12.759% |

## Creative candidate walk-forward tests (3 new volume/FT/pace variables)
| market | variable | fold | n | d_brier | d_ll | q_bh_brier |
|---|---|---|---|---|---|---|
| pts | cr_fta_rate_x_opp_fta_allowed | F1 | 6499 | +0.00003 | +0.00006 | +1.0000 |
| pts | cr_fta_rate_x_opp_fta_allowed | F2 | 6286 | +0.00022 | +0.00044 | +1.0000 |
| pts | cr_fta_rate_x_opp_fta_allowed | F3 | 2252 | -0.00000 | -0.00001 | +1.0000 |
| pts | cr_pace_x_tpa36 | F1 | 6499 | -0.00000 | -0.00000 | +1.0000 |
| pts | cr_pace_x_tpa36 | F2 | 6286 | +0.00008 | +0.00016 | +1.0000 |
| pts | cr_pace_x_tpa36 | F3 | 2252 | -0.00000 | -0.00002 | +1.0000 |
| pts | cr_vol_unc_x_tpa | F1 | 6499 | +0.00000 | +0.00001 | +1.0000 |
| pts | cr_vol_unc_x_tpa | F2 | 6286 | +0.00000 | +0.00000 | +1.0000 |
| pts | cr_vol_unc_x_tpa | F3 | 2252 | -0.00000 | -0.00001 | +1.0000 |
| tpm | cr_fta_rate_x_opp_fta_allowed | F1 | 5871 | -0.00000 | +0.00000 | +1.0000 |
| tpm | cr_fta_rate_x_opp_fta_allowed | F2 | 5484 | -0.00004 | -0.00008 | +1.0000 |
| tpm | cr_fta_rate_x_opp_fta_allowed | F3 | 2459 | -0.00001 | -0.00004 | +1.0000 |
| tpm | cr_pace_x_tpa36 | F1 | 5871 | -0.00003 | -0.00007 | +0.6929 |
| tpm | cr_pace_x_tpa36 | F2 | 5484 | -0.00005 | -0.00011 | +1.0000 |
| tpm | cr_pace_x_tpa36 | F3 | 2459 | -0.00004 | -0.00014 | +1.0000 |
| tpm | cr_vol_unc_x_tpa | F1 | 5871 | +0.00004 | +0.00009 | +1.0000 |
| tpm | cr_vol_unc_x_tpa | F2 | 5484 | -0.00001 | -0.00003 | +0.5489 |
| tpm | cr_vol_unc_x_tpa | F3 | 2459 | +0.00002 | +0.00007 | +1.0000 |

## Strongest counterargument tested head-on
- Question: Does the discrete 3-channel attempt/conversion FFT beat continuous-moment (Gaussian), NB2, independent-volume, calibration-only (Platt), and FBQ-623 baselines on OOS metrics?
- F3 alt PTS YES dBrier vs Kalshi mid: {"ATT_FFT_INDEP": 0.01089174474671847, "ATT_FFT_RAW": 0.008379977857741593, "ATT_GAUSS": 0.00776163300349168, "ATT_NB2": 0.008869419470209913, "ATT_PLATT": 0.10486598615024371, "ATT_RESID_CORE": 0.0009550950357267566, "ATT_RESID_CREATIVE": 0.001290544998432837, "ATT_RESID_STRUCT": 0.0009957219504949054}
- Ablation deltas (ATT_FFT_RAW minus rival; negative means FFT better): Gauss=+0.00062, IndepVol=-0.00251, NB2=-0.00049, Platt=-0.09649.
- Verdict on counterargument: the strict dual-baseline gate already embeds the counterargument (market prices the decomposition; any raw shape gain must survive calibration-only, Gaussian, NB2, independent-volume and FBQ-623 head-to-head tests with BH/Holm).

## Multiplicity, gates and maker diagnostic
- Formal tests=527, BH<=0.05=58, Holm<=0.05=0; B=2000 gid/ET-date clustered bootstrap.
- Matched specs passing historical B1 + F3 mid/devig prob gates=0; passing ROI too=0. Hist B1 prob pass=17, F3 mid prob pass=0, F3 ROI pass=28.
- Note on F3 ROI-pass rows: they are model-independent RFQ ALL-combo arms or baseline pair arms in same_pts_tpm (every model shares the same ALL-arm profit, and baseline FBQ-623/FBQ-625 arms also pass), not model-specific predictive edge; all F3 alt-rung marginal taker ROI is negative and no model clears the dual-baseline probabilistic gate, so the verdict stays fail-closed NO EDGE.
- Maker fill-conditional diagnostic on `fbq404_work/shadow_sim.parquet`: shadow dates=10 (<15 => maker_roi_claim=False), NBA rows=5536, matched arms=14.

## Frozen evaluator and blind recompute
- Primary F3 alt panel/model: `tpm` / `ATT_RESID_STRUCT`; frozen metrics={"brier": 0.10858331205352023, "brier_market": 0.10855394469296464, "brier_model": 0.10858331205352023, "brier_skill_vs_market": -0.00027053241260510674, "hit_rate": 0.34444896299308664, "log_loss": 0.3667182754455945, "n": 2459, "p_value_roi_post_fee_le0": 0.8185907046476761, "roi_post_fee": -0.021227914071437648}; blind result=REPRO_OK_NO_EDGE.

## Why it missed / limitations
- No matched marginal/joint spec cleared both historical B1 folds (F1/F2) and F3 Kalshi-mid/devig prob gates plus ROI: prob specs=0, edge specs=0, hist B1 pass=17, F3 mid pass=0, F3 ROI pass=28.
- F1/F2 historically have no Kalshi mid; Kalshi mid/devig evaluation exists only for F3 Dec-2026. F3 alt PTS anchored tests cover both-anchor rows only; structural/un-anchored tests cover all alt rows. Frozen evaluator uses Kalshi mid as p_market for the diagnostic primary panel; real-ask ROI is reported separately. Maker shadow cache has 10 dates and is never a sole EDGE basis.

## Artifacts
- `research/freebuff_runs/fbq744_podcast_alpha_3_nba_full_2pa_3pa_fta_points_decomposition_pmf.py`
- `research/freebuff_runs/fbq744_podcast_alpha_3_nba_full_2pa_3pa_fta_points_decomposition_pmf.json`
- `research/freebuff_runs/fbq744_podcast_alpha_3_nba_full_2pa_3pa_fta_points_decomposition_pmf.md`
- Per-row OOS prediction dumps deleted per non-winner hygiene; compact JSON/MD/script retained.
